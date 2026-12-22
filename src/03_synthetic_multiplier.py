"""
V-Mimic Studio — Module 03: Synthetic Data Multiplier + Cross-Embodiment + Physics Gate
---------------------------------------------------------------------------------------
Lấy 1-3 demo gốc từ con người -> tự động nhân bản thành N quỹ đạo tổng hợp (MimicGen-style)
với biến thiên ngẫu nhiên (Domain Randomization) về:
  - Vị trí & góc đặt vật thể (tự động reset ngẫu nhiên trong robosuite)
  - Nhiễu phong cách tiếp cận / tốc độ / điểm kẹp
  - Đa hình thái robot (Cross-Embodiment): cùng 1 quy trình xuất dữ liệu cho cả Panda & UR5e!
Mọi quỹ đạo đều chạy qua MuJoCo Physics Verification Gate:
  - PASS   -> lưu vào kho dữ liệu sạch (để xuất LeRobotDataset & train ACT)
  - REJECT -> gửi telemetry cho VNPT V Swift Failure Reasoner chẩn đoán lỗi & đề xuất cách sửa!
"""

from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path
from typing import Any

import imageio.v2 as imageio
import numpy as np


import sys


def _load_sibling_module(module_filename: str, module_name: str):
    path = Path(__file__).resolve().parent / module_filename
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Không nạp được module: {path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = mod
    spec.loader.exec_module(mod)
    return mod


def run_synthetic_multiplication(
    task: str = "Lift",
    robots: list[str] | None = None,
    n_episodes_per_robot: int = 10,
    output_dir: str | Path = "outputs/synthetic_run",
    inject_stress_test_ratio: float = 0.2,
    seed: int = 42,
) -> dict[str, Any]:
    """
    Chạy nhân bản dữ liệu vật lý đa robot & tạo báo cáo kiểm định tự động bằng VNPT AI Adapter.
    """
    robots = robots or ["Panda", "UR5e"]
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    episodes_dir = out_dir / "episodes"
    episodes_dir.mkdir(parents=True, exist_ok=True)
    videos_dir = out_dir / "videos"
    videos_dir.mkdir(parents=True, exist_ok=True)

    vnpt_mod = _load_sibling_module("01_privacy_and_vnpt_adapter.py", "vnpt_adapter")
    sim_mod = _load_sibling_module("02_hand_to_robosuite.py", "hand_sim")

    adapter = vnpt_mod.VNPTAIAdapter()
    transcript = adapter.transcribe_think_aloud(task)
    segmentation = adapter.segment_subtasks_v_swift(task, transcript)

    rng = np.random.default_rng(seed)
    all_records: list[dict[str, Any]] = []
    failure_diagnoses: list[dict[str, Any]] = []
    ep_counter = 0

    for robot in robots:
        env = sim_mod.create_robosuite_env(
            task=task,
            robot=robot,
            has_renderer=False,
            has_offscreen_renderer=True,
            camera_height=256,
            camera_width=256,
        )
        for local_idx in range(n_episodes_per_robot):
            # Domain Randomization nhẹ quanh phong cách tay người; xen kẽ stress test biên độ lớn
            # để chứng minh Physics Gate thực sự bắt và loại mẫu nguy hiểm/trượt!
            is_stress = (local_idx > 0) and (rng.random() < inject_stress_test_ratio)
            if is_stress:
                style_offsets = {
                    "x_bias": float(rng.choice([-0.055, 0.055])),
                    "y_bias": float(rng.choice([-0.055, 0.055])),
                    "z_approach": 0.11,
                    "z_grasp_bias": 0.035,
                }
            else:
                style_offsets = {
                    "x_bias": float(rng.uniform(-0.005, 0.005)),
                    "y_bias": float(rng.uniform(-0.005, 0.005)),
                    "z_approach": float(rng.uniform(0.11, 0.16)),
                    "z_grasp_bias": float(rng.uniform(-0.004, 0.004)),
                }

            kp = float(rng.uniform(7.5, 9.0))
            res = sim_mod.run_object_centric_rollout(
                env,
                task=task,
                human_style_offsets=style_offsets,
                kp=kp,
                record_frames=True,
            )

            ep_id = ep_counter
            ep_counter += 1
            status = "PASS" if res["success"] else "REJECT"

            # Lưu video cho các mẫu tiêu biểu (tối đa 6 video đầu + mọi mẫu bị reject để audit)
            video_rel = ""
            if res["frames"] and (local_idx < 3 or status == "REJECT"):
                v_path = videos_dir / f"ep_{ep_id:04d}_{robot}_{status.lower()}.mp4"
                imageio.mimsave(str(v_path), res["frames"], fps=20)
                video_rel = str(v_path.relative_to(out_dir)).replace("\\", "/")

            # Chỉ lưu dữ liệu trạng thái-hành động cho các tập ĐẠT chuẩn Physics Gate
            npz_rel = ""
            if status == "PASS":
                npz_path = episodes_dir / f"ep_{ep_id:04d}_{robot}.npz"
                np.savez_compressed(
                    npz_path,
                    states=res["states"],
                    actions=res["actions"],
                    frames=np.array(res["frames"], dtype=np.uint8) if res["frames"] else np.empty((0,)),
                )
                npz_rel = str(npz_path.relative_to(out_dir)).replace("\\", "/")

            record = {
                "episode_id": ep_id,
                "robot": robot,
                "task": task,
                "status": status,
                "reject_reason": res["reject_reason"],
                "stress_test_case": is_stress,
                "n_steps": res["n_steps"],
                "stage_reached": res["stage_reached"],
                "total_stages": res["total_stages"],
                "mean_tracking_error_mm": res["mean_tracking_error_mm"],
                "peak_contact_force_n": res["peak_contact_force_n"],
                "final_reward": res["final_reward"],
                "npz_file": npz_rel,
                "video_file": video_rel,
            }
            all_records.append(record)

            if status == "REJECT":
                diag = adapter.diagnose_simulation_failure_v_swift(ep_id, record)
                failure_diagnoses.append(diag.model_dump())

            print(
                f"  [Ep {ep_id:03d} | {robot:5s}] {status:6s} | steps={res['n_steps']:3d} "
                f"| err={res['mean_tracking_error_mm']:5.1f}mm | force={res['peak_contact_force_n']:5.1f}N"
            )

        env.close()

    passed_count = sum(1 for r in all_records if r["status"] == "PASS")
    rejected_count = len(all_records) - passed_count
    qa_report = adapter.generate_qa_report_v_flash(
        dataset_name=f"v_mimic_{task.lower()}",
        total_generated=len(all_records),
        passed=passed_count,
        rejected=rejected_count,
    )

    manifest = {
        "task": task,
        "robots": robots,
        "think_aloud_transcript": transcript.model_dump(),
        "subtask_segmentation": segmentation.model_dump(),
        "qa_report": qa_report.model_dump(),
        "failure_diagnoses": failure_diagnoses,
        "episodes": all_records,
    }
    (out_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print("\n=== TỔNG KẾT SYNTHETIC DATA FACTORY ===")
    print(qa_report.model_dump_json(indent=2))
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description="V-Mimic Module 03: Synthetic Multiplier + Physics Gate")
    parser.add_argument("--task", choices=["Lift", "PickPlaceCan", "NutAssemblyRound"], default="Lift")
    parser.add_argument("--robots", nargs="+", default=["Panda", "UR5e"], help="Danh sách robot (Cross-Embodiment)")
    parser.add_argument("--n-episodes", type=int, default=6, help="Số tập nhân bản mỗi robot")
    parser.add_argument("--output-dir", type=str, default="outputs/synthetic_run")
    args = parser.parse_args()

    run_synthetic_multiplication(
        task=args.task,
        robots=args.robots,
        n_episodes_per_robot=args.n_episodes,
        output_dir=args.output_dir,
    )


if __name__ == "__main__":
    main()
