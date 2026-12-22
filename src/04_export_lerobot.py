"""
V-Mimic Studio — Module 04: Export Hugging Face LeRobotDataset v2.1
-------------------------------------------------------------------
Chuyển đổi toàn bộ các tập quỹ đạo ĐÃ ĐẠT CHUẨN Physics Verification Gate
từ `outputs/synthetic_run` thành cấu trúc chuẩn quốc tế Hugging Face LeRobot:
  lerobot_dataset/
  ├── data/chunk-000/episode_000000.parquet
  ├── videos/chunk-000/observation.images.front/episode_000000.mp4
  └── meta/
      ├── info.json
      ├── tasks.jsonl
      ├── episodes.jsonl
      └── episodes_stats.jsonl

Bộ dữ liệu xuất ra có thể nạp thẳng lên Google Colab (`src/colab_train_act.ipynb`)
để huấn luyện mạng neural ACT Policy bằng 1 dòng lệnh `lerobot-train`!
"""

from __future__ import annotations

import argparse
import json
import zipfile
from pathlib import Path
from typing import Any

import imageio.v2 as imageio
import numpy as np
import pandas as pd


def export_to_lerobot_v21(
    synthetic_run_dir: str | Path,
    output_dir: str | Path,
    robot_filter: str | None = None,
    fps: int = 20,
    make_zip: bool = True,
) -> dict[str, Any]:
    """Xuất các tập PASS sang định dạng chuẩn Hugging Face LeRobotDataset v2.1."""
    run_dir = Path(synthetic_run_dir)
    out_dir = Path(output_dir)
    manifest_path = run_dir / "manifest.json"
    if not manifest_path.exists():
        raise FileNotFoundError(f"Không tìm thấy manifest.json tại {run_dir}")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    passed_eps = [
        ep for ep in manifest["episodes"]
        if ep["status"] == "PASS"
        and ep.get("npz_file")
        and (robot_filter is None or ep["robot"] == robot_filter)
    ]
    if not passed_eps:
        raise RuntimeError("Không có episode nào vượt qua Physics Gate để xuất!")

    data_dir = out_dir / "data" / "chunk-000"
    video_dir = out_dir / "videos" / "chunk-000" / "observation.images.front"
    meta_dir = out_dir / "meta"
    for d in (data_dir, video_dir, meta_dir):
        d.mkdir(parents=True, exist_ok=True)

    task_name = manifest["task"]
    subtasks = manifest.get("subtask_segmentation", {}).get("subtasks", [])
    task_instruction = (
        subtasks[0]["instruction_en"]
        if subtasks
        else f"Complete industrial manipulation task {task_name}"
    )

    episodes_meta: list[dict[str, Any]] = []
    episodes_stats: list[dict[str, Any]] = []
    total_frames = 0
    state_dim = 0
    action_dim = 0
    img_shape = [256, 256, 3]

    for new_idx, ep in enumerate(passed_eps):
        npz = np.load(run_dir / ep["npz_file"])
        states = npz["states"].astype(np.float32)
        actions = npz["actions"].astype(np.float32)
        frames = npz["frames"]

        n_steps = len(actions)
        if n_steps == 0:
            continue

        state_dim = states.shape[1]
        action_dim = actions.shape[1]

        # 1. Ghi file Parquet chuẩn LeRobot cho từng episode
        rows = {
            "observation.state": [row.tolist() for row in states],
            "action": [row.tolist() for row in actions],
            "episode_index": [new_idx] * n_steps,
            "frame_index": list(range(n_steps)),
            "timestamp": [round(i / fps, 4) for i in range(n_steps)],
            "next.done": [False] * (n_steps - 1) + [True],
            "index": list(range(total_frames, total_frames + n_steps)),
            "task_index": [0] * n_steps,
        }
        df = pd.DataFrame(rows)
        parquet_path = data_dir / f"episode_{new_idx:06d}.parquet"
        df.to_parquet(parquet_path, index=False)

        # 2. Ghi video góc nhìn camera chuẩn LeRobot
        if frames.ndim == 4 and len(frames) > 0:
            img_shape = list(frames.shape[1:])
            mp4_path = video_dir / f"episode_{new_idx:06d}.mp4"
            imageio.mimsave(str(mp4_path), list(frames), fps=fps)

        # 3. Lưu metadata & thống kê chuẩn hóa (normalization stats cho ACT/Diffusion Policy)
        episodes_meta.append({
            "episode_index": new_idx,
            "tasks": [task_instruction],
            "length": n_steps,
            "source_robot": ep["robot"],
            "physics_gate_verified": True,
        })
        episodes_stats.append({
            "episode_index": new_idx,
            "stats": {
                "observation.state": {
                    "min": states.min(axis=0).tolist(),
                    "max": states.max(axis=0).tolist(),
                    "mean": states.mean(axis=0).tolist(),
                    "std": states.std(axis=0).tolist(),
                },
                "action": {
                    "min": actions.min(axis=0).tolist(),
                    "max": actions.max(axis=0).tolist(),
                    "mean": actions.mean(axis=0).tolist(),
                    "std": actions.std(axis=0).tolist(),
                },
            },
        })
        total_frames += n_steps

    # 4. Ghi bộ file meta chuẩn LeRobot v2.1
    info_json = {
        "codebase_version": "v2.1",
        "robot_type": robot_filter or "multi_embodiment_robosuite",
        "total_episodes": len(episodes_meta),
        "total_frames": total_frames,
        "total_tasks": 1,
        "total_videos": len(episodes_meta),
        "total_chunks": 1,
        "chunks_size": 1000,
        "fps": fps,
        "splits": {"train": f"0:{len(episodes_meta)}"},
        "data_path": "data/chunk-{episode_chunk:03d}/episode_{episode_index:06d}.parquet",
        "video_path": "videos/chunk-{episode_chunk:03d}/{video_key}/episode_{episode_index:06d}.mp4",
        "features": {
            "observation.state": {"dtype": "float32", "shape": [state_dim]},
            "action": {"dtype": "float32", "shape": [action_dim]},
            "observation.images.front": {"dtype": "video", "shape": img_shape},
            "timestamp": {"dtype": "float32", "shape": [1]},
            "frame_index": {"dtype": "int64", "shape": [1]},
            "episode_index": {"dtype": "int64", "shape": [1]},
            "index": {"dtype": "int64", "shape": [1]},
            "task_index": {"dtype": "int64", "shape": [1]},
        },
        "sovereign_metadata": {
            "platform": "V-Mimic Studio (VNPT AI Hackathon 2026)",
            "decree_13_compliant": True,
            "qa_report": manifest.get("qa_report", {}),
            "subtasks": subtasks,
        },
    }

    (meta_dir / "info.json").write_text(json.dumps(info_json, indent=2, ensure_ascii=False), encoding="utf-8")
    (meta_dir / "tasks.jsonl").write_text(
        json.dumps({"task_index": 0, "task": task_instruction}, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    (meta_dir / "episodes.jsonl").write_text(
        "\n".join(json.dumps(e, ensure_ascii=False) for e in episodes_meta) + "\n",
        encoding="utf-8",
    )
    (meta_dir / "episodes_stats.jsonl").write_text(
        "\n".join(json.dumps(s, ensure_ascii=False) for s in episodes_stats) + "\n",
        encoding="utf-8",
    )

    zip_path = None
    if make_zip:
        zip_path = out_dir.with_suffix(".zip")
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for file in out_dir.rglob("*"):
                if file.is_file():
                    zf.write(file, arcname=file.relative_to(out_dir))

    summary = {
        "output_dir": str(out_dir),
        "zip_path": str(zip_path) if zip_path else None,
        "total_episodes": len(episodes_meta),
        "total_frames": total_frames,
        "state_dim": state_dim,
        "action_dim": action_dim,
    }
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="V-Mimic Module 04: Export LeRobotDataset v2.1")
    parser.add_argument("--input-dir", default="outputs/synthetic_run")
    parser.add_argument("--output-dir", default="outputs/lerobot_dataset")
    parser.add_argument("--robot", default=None, help="Lọc riêng 1 loại robot (VD: Panda) để train policy đồng nhất")
    args = parser.parse_args()

    export_to_lerobot_v21(args.input_dir, args.output_dir, robot_filter=args.robot)


if __name__ == "__main__":
    main()
