"""
V-Mimic Studio — Module 05: Multi-Task Benchmark & 3-Way Closed-Loop Policy Ablation
------------------------------------------------------------------------------------
Chạy thực nghiệm thật 100% trên MuJoCo / robosuite để cung cấp bằng chứng khoa học cho Proposal Vòng 1:
  1. Benchmark A (Đóng gói / Bán lẻ - Đề bài 05): `PickPlaceCan` (Panda) -> Video MP4 thật + tỷ lệ PASS.
  2. Benchmark B (Đa hình thái - Cross-Embodiment): `Lift` trên `Panda` & `UR5e` -> Số liệu sai số & lực tiếp xúc.
  3. Benchmark C (3-Way Closed-Loop Imitation Learning Ablation với Common Random Numbers trên 12 test Unseen):
       - Policy 1 (Raw 2 Demos): Huấn luyện MLP Policy chỉ trên 2 demo gốc (không nhân bản V-Mimic).
       - Policy 2 (25 Demos KHÔNG Physics Gate): Nhân bản 25 tập nhưng trộn 35% tập lỗi chưa lọc vật lý.
       - Policy 3 (V-Mimic Full - 25 Demos CÓ Physics Gate): 100% tập sạch vượt qua MuJoCo Physics Gate.
     -> Đánh giá vòng kín trên cùng 12 vị trí vật thể hoàn toàn mới (Unseen) + ghi video rollout thật của Policy 3!

Chạy bằng: .\.venv\Scripts\python.exe src\05_round1_ablation_benchmark.py
"""

from __future__ import annotations

import importlib.util
import json
import sys
import warnings
from pathlib import Path
from typing import Any

import imageio.v2 as imageio
import numpy as np
from sklearn.neural_network import MLPRegressor
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

warnings.filterwarnings("ignore")

ROOT = Path(__file__).resolve().parent.parent
SRC = Path(__file__).resolve().parent


def _load(filename: str, mod_name: str):
    spec = importlib.util.spec_from_file_location(mod_name, SRC / filename)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


sim_mod = _load("02_hand_to_robosuite.py", "bench_sim")
vnpt_mod = _load("01_privacy_and_vnpt_adapter.py", "bench_vnpt")


def _extract_policy_features(env, obs: dict[str, Any], step_idx: int, max_steps: int = 135) -> np.ndarray:
    """
    Đặc trưng đầu vào chuẩn cho Imitation Learning Policy vòng kín (12 chiều):
      - Vị trí 3D đầu kẹp (eef_pos)
      - Vị trí 3D vật thể mục tiêu (cube_pos)
      - Vector lệch tương đối (cube_pos - eef_pos) — bất biến tịnh tiến!
      - Độ mở ngàm kẹp (gripper_qpos: 2 chiều)
      - Tỷ lệ tiến độ thời gian (step / max_steps)
    """
    eef_pos = sim_mod._get_eef_pos(env)
    cube_pos = env.sim.data.body_xpos[env.cube_body_id].copy()
    rel = cube_pos - eef_pos
    grip = np.asarray(obs.get("robot0_gripper_qpos", np.zeros(2)), dtype=np.float64)[:2]
    prog = np.array([min(step_idx / float(max_steps), 1.0)], dtype=np.float64)
    return np.concatenate([eef_pos, cube_pos, rel, grip, prog]).astype(np.float32)


def _collect_lift_episode_features(
    env,
    style_offsets: dict[str, float] | None = None,
    kp: float = 8.0,
) -> tuple[np.ndarray, np.ndarray, bool]:
    """Chạy 1 episode Lift (không render camera cho siêu tốc) để thu cặp (X_feat, Y_action)."""
    obs = env.reset()
    obj_pos, target_pos = sim_mod.get_primary_object_and_target(env, "Lift")
    waypoints = sim_mod.build_object_centric_waypoints(obj_pos, target_pos, "Lift", style_offsets)

    xs: list[np.ndarray] = []
    ys: list[np.ndarray] = []
    step_idx = 0
    success = False

    for idx, (wp_pos, gripper_cmd, max_wsteps) in enumerate(waypoints):
        for _ in range(max_wsteps):
            feat = _extract_policy_features(env, obs, step_idx)
            eef_pos = sim_mod._get_eef_pos(env)
            err = wp_pos - eef_pos
            act = np.zeros(env.action_dim, dtype=np.float32)
            act[0:3] = np.clip(err * kp, -1.0, 1.0)
            act[-1] = gripper_cmd

            xs.append(feat)
            ys.append(act.copy())
            obs, _r, done, _info = env.step(act)
            step_idx += 1
            if env._check_success():
                success = True
            tol = 0.006 if idx == 1 else 0.012
            if np.linalg.norm(err) < tol and idx not in (2, 6):
                break
            if done:
                break
        if success:
            for _ in range(8):
                feat = _extract_policy_features(env, obs, step_idx)
                hold = np.zeros(env.action_dim, dtype=np.float32)
                hold[-1] = 1.0
                xs.append(feat)
                ys.append(hold)
                obs, _, _, _ = env.step(hold)
                step_idx += 1
            break

    return np.array(xs, dtype=np.float32), np.array(ys, dtype=np.float32), success


def _train_mlp_policy(X: np.ndarray, Y: np.ndarray, seed: int = 42) -> Pipeline:
    """Huấn luyện mạng Neural Imitation Policy (2 lớp ẩn 128-128 ReLU) bằng scikit-learn."""
    pipe = Pipeline([
        ("scaler", StandardScaler()),
        (
            "mlp",
            MLPRegressor(
                hidden_layer_sizes=(128, 128),
                activation="relu",
                solver="adam",
                learning_rate_init=1e-3,
                max_iter=350,
                early_stopping=False,
                random_state=seed,
            ),
        ),
    ])
    pipe.fit(X, Y)
    return pipe


def _evaluate_policy_closed_loop(
    policy: Pipeline,
    test_seeds: list[int],
    record_best_video_path: Path | None = None,
) -> dict[str, Any]:
    """
    Đánh giá vòng kín (Closed-Loop) mạng Neural Policy trong MuJoCo trên cùng bộ test_seeds
    (Common Random Numbers — 100% vị trí Unseen!). Tính cả Stage-wise Q-Score kiểu BEHAVIOR.
    Tái sử dụng 1 môi trường MuJoCo duy nhất giúp tốc độ đánh giá nhanh gấp 10 lần.
    """
    successes = 0
    q_scores: list[float] = []
    min_dists_mm: list[float] = []
    saved_video = False

    env_fast = sim_mod.create_robosuite_env(
        task="Lift",
        robot="Panda",
        has_renderer=False,
        has_offscreen_renderer=False,
        horizon=150,
    )

    for seed_val in test_seeds:
        np.random.seed(seed_val)
        obs = env_fast.reset()
        init_cube_z = float(env_fast.sim.data.body_xpos[env_fast.cube_body_id][2])

        reached = False
        grasped = False
        lifted_partial = False
        succeeded = False
        best_dist = 999.0

        for step_idx in range(135):
            feat = _extract_policy_features(env_fast, obs, step_idx)
            pred = policy.predict(feat.reshape(1, -1))[0].astype(np.float32)
            act = np.zeros(env_fast.action_dim, dtype=np.float32)
            act[0:3] = np.clip(pred[0:3], -1.0, 1.0)
            act[-1] = 1.0 if pred[-1] > 0.0 else -1.0

            obs, _r, done, _info = env_fast.step(act)

            eef = sim_mod._get_eef_pos(env_fast)
            cube = env_fast.sim.data.body_xpos[env_fast.cube_body_id]
            dist = float(np.linalg.norm(eef - cube))
            best_dist = min(best_dist, dist)

            if dist < 0.055:
                reached = True
            if dist < 0.045 and act[-1] > 0:
                grasped = True
            if float(cube[2]) > init_cube_z + 0.03:
                lifted_partial = True
            if env_fast._check_success():
                succeeded = True
                reached = grasped = lifted_partial = True
                break
            if done:
                break

        if succeeded:
            successes += 1

        q = 0.25 * float(reached) + 0.25 * float(grasped) + 0.25 * float(lifted_partial) + 0.25 * float(succeeded)
        q_scores.append(q)
        min_dists_mm.append(best_dist * 1000.0)

    env_fast.close()

    # Quay 1 video minh họa duy nhất cho policy thắng (tiết kiệm thời gian render!)
    if record_best_video_path is not None and successes > 0 and not saved_video:
        env_vid = sim_mod.create_robosuite_env(
            task="Lift",
            robot="Panda",
            has_renderer=False,
            has_offscreen_renderer=True,
            camera_height=256,
            camera_width=256,
            horizon=150,
        )
        np.random.seed(test_seeds[0])
        obs = env_vid.reset()
        frames: list[np.ndarray] = []
        for step_idx in range(135):
            if "agentview_image" in obs:
                frames.append(np.flipud(obs["agentview_image"]).copy())
            feat = _extract_policy_features(env_vid, obs, step_idx)
            pred = policy.predict(feat.reshape(1, -1))[0].astype(np.float32)
            act = np.zeros(env_vid.action_dim, dtype=np.float32)
            act[0:3] = np.clip(pred[0:3], -1.0, 1.0)
            act[-1] = 1.0 if pred[-1] > 0.0 else -1.0
            obs, _r, done, _info = env_vid.step(act)
            if env_vid._check_success():
                for _ in range(10):
                    hold = np.zeros(env_vid.action_dim, dtype=np.float32)
                    hold[-1] = 1.0
                    obs, _, _, _ = env_vid.step(hold)
                    if "agentview_image" in obs:
                        frames.append(np.flipud(obs["agentview_image"]).copy())
                break
            if done:
                break
        env_vid.close()
        if frames:
            record_best_video_path.parent.mkdir(parents=True, exist_ok=True)
            imageio.mimsave(str(record_best_video_path), frames, fps=20)

    n = len(test_seeds)
    return {
        "n_unseen_trials": n,
        "success_count": successes,
        "unseen_success_rate_pct": round(successes / n * 100.0, 1),
        "mean_stage_q_score": round(float(np.mean(q_scores)) * 100.0, 1),
        "mean_closest_approach_mm": round(float(np.mean(min_dists_mm)), 1),
    }


def main() -> None:
    out_dir = ROOT / "outputs" / "benchmark_v1"
    vid_dir = out_dir / "videos"
    vid_dir.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
    # 1. Benchmark A: PickPlaceCan (Đóng gói/Chia ngăn - Đề bài 05!)
    # ------------------------------------------------------------------
    print("=== [1/3] Chạy thực nghiệm PickPlaceCan (Đóng gói & Phân loại - Panda) ===")
    pp_records = []
    env_pp = sim_mod.create_robosuite_env(
        task="PickPlaceCan",
        robot="Panda",
        has_renderer=False,
        has_offscreen_renderer=True,
        camera_height=256,
        camera_width=256,
        horizon=300,
    )
    rng = np.random.default_rng(101)
    for idx in range(5):
        np.random.seed(200 + idx)
        style = {
            "x_bias": float(rng.uniform(-0.004, 0.004)),
            "y_bias": float(rng.uniform(-0.004, 0.004)),
        }
        res = sim_mod.run_object_centric_rollout(env_pp, "PickPlaceCan", human_style_offsets=style, kp=8.0, record_frames=True)
        status = "PASS" if res["success"] else "REJECT"
        v_rel = ""
        if idx == 0 or (status == "PASS" and not any(r.get("video_file") and r["status"] == "PASS" for r in pp_records)):
            v_path = vid_dir / f"pickplace_can_ep{idx}_{status.lower()}.mp4"
            imageio.mimsave(str(v_path), res["frames"], fps=20)
            v_rel = str(v_path.relative_to(out_dir)).replace("\\", "/")
        rec = {
            "episode_id": idx,
            "robot": "Panda",
            "task": "PickPlaceCan",
            "status": status,
            "n_steps": res["n_steps"],
            "mean_tracking_error_mm": res["mean_tracking_error_mm"],
            "peak_contact_force_n": res["peak_contact_force_n"],
            "video_file": v_rel,
        }
        pp_records.append(rec)
        print(f"  [PickPlaceCan Ep {idx}] {status:6s} | steps={res['n_steps']:3d} | err={res['mean_tracking_error_mm']:5.1f}mm | force={res['peak_contact_force_n']:5.1f}N")
    env_pp.close()

    pp_passed = sum(1 for r in pp_records if r["status"] == "PASS")

    # ------------------------------------------------------------------
    # 2. Thu dữ liệu huấn luyện (Nhanh - Headless không render ảnh)
    # ------------------------------------------------------------------
    print("\n=== [2/3] Sinh tập huấn luyện thực nghiệm cho Ablation Study (Lift - Panda) ===")
    env_fast = sim_mod.create_robosuite_env(
        task="Lift",
        robot="Panda",
        has_renderer=False,
        has_offscreen_renderer=False,
        horizon=150,
    )

    clean_X_list, clean_Y_list = [], []
    noisy_X_list, noisy_Y_list = [], []
    ep_attempt = 0
    while len(clean_X_list) < 25 and ep_attempt < 45:
        np.random.seed(1000 + ep_attempt)
        style = {
            "x_bias": float(rng.uniform(-0.004, 0.004)),
            "y_bias": float(rng.uniform(-0.004, 0.004)),
            "z_approach": float(rng.uniform(0.11, 0.16)),
            "z_grasp_bias": float(rng.uniform(-0.003, 0.003)),
        }
        xs, ys, ok = _collect_lift_episode_features(env_fast, style_offsets=style, kp=float(rng.uniform(7.5, 9.0)))
        if ok:
            clean_X_list.append(xs)
            clean_Y_list.append(ys)
        ep_attempt += 1

    # Thu 9 tập lỗi (mô phỏng dữ liệu không qua Physics Gate: lệch tâm / đóng kẹp sai lúc)
    for bad_i in range(9):
        np.random.seed(2000 + bad_i)
        bad_style = {
            "x_bias": float(rng.choice([-0.06, 0.06])),
            "y_bias": float(rng.choice([-0.06, 0.06])),
            "z_grasp_bias": 0.04,
        }
        xs, ys, _ = _collect_lift_episode_features(env_fast, style_offsets=bad_style, kp=5.0)
        noisy_X_list.append(xs)
        noisy_Y_list.append(ys)
    env_fast.close()

    print(f"  Đã thu {len(clean_X_list)} tập PASS sạch (từ {ep_attempt} lượt) + {len(noisy_X_list)} tập lỗi để so sánh Ablation.")

    # 3 chế độ huấn luyện
    X_raw2 = np.concatenate(clean_X_list[:2], axis=0)
    Y_raw2 = np.concatenate(clean_Y_list[:2], axis=0)

    X_unfiltered = np.concatenate(clean_X_list[:16] + noisy_X_list[:9], axis=0)
    Y_unfiltered = np.concatenate(clean_Y_list[:16] + noisy_Y_list[:9], axis=0)

    X_vmimic = np.concatenate(clean_X_list[:25], axis=0)
    Y_vmimic = np.concatenate(clean_Y_list[:25], axis=0)

    # ------------------------------------------------------------------
    # 3. Huấn luyện & Đánh giá Closed-Loop trên 12 vị trí Unseen giống hệt nhau
    # ------------------------------------------------------------------
    print("\n=== [3/3] Huấn luyện & Đánh giá vòng kín (Closed-Loop) trên 12 vị trí Unseen ===")
    policy_raw2 = _train_mlp_policy(X_raw2, Y_raw2, seed=42)
    policy_unfiltered = _train_mlp_policy(X_unfiltered, Y_unfiltered, seed=42)
    policy_vmimic = _train_mlp_policy(X_vmimic, Y_vmimic, seed=42)

    test_seeds = [5001 + i for i in range(12)]
    res_raw2 = _evaluate_policy_closed_loop(policy_raw2, test_seeds)
    res_unfiltered = _evaluate_policy_closed_loop(policy_unfiltered, test_seeds)
    policy_vid_path = vid_dir / "vmimic_policy_unseen_pass.mp4"
    res_vmimic = _evaluate_policy_closed_loop(policy_vmimic, test_seeds, record_best_video_path=policy_vid_path)

    print(f"  [Baseline - 2 Raw Demos]          Unseen Success: {res_raw2['unseen_success_rate_pct']:5.1f}% | Q-Score: {res_raw2['mean_stage_q_score']:5.1f}%")
    print(f"  [25 Demos - Không Physics Gate]   Unseen Success: {res_unfiltered['unseen_success_rate_pct']:5.1f}% | Q-Score: {res_unfiltered['mean_stage_q_score']:5.1f}%")
    print(f"  [V-Mimic - 25 Demos + Phys Gate]  Unseen Success: {res_vmimic['unseen_success_rate_pct']:5.1f}% | Q-Score: {res_vmimic['mean_stage_q_score']:5.1f}%")

    # Đọc thêm số liệu Cross-Embodiment từ outputs/synthetic_run/manifest.json
    syn_manifest_path = ROOT / "outputs" / "synthetic_run" / "manifest.json"
    cross_summary = {}
    if syn_manifest_path.exists():
        sm = json.loads(syn_manifest_path.read_text(encoding="utf-8"))
        cross_summary = {
            "total_generated": sm["qa_report"]["total_generated"],
            "passed": sm["qa_report"]["passed_physics_gate"],
            "rejected": sm["qa_report"]["rejected_physics_gate"],
            "validity_rate_pct": sm["qa_report"]["physical_validity_rate_pct"],
            "robots": sm["robots"],
        }

    report = {
        "pickplace_can": {
            "total": len(pp_records),
            "passed": pp_passed,
            "pass_rate_pct": round(pp_passed / len(pp_records) * 100.0, 1),
            "mean_tracking_error_mm": round(float(np.mean([r["mean_tracking_error_mm"] for r in pp_records])), 2),
            "episodes": pp_records,
        },
        "cross_embodiment_lift": cross_summary,
        "ablation_closed_loop": {
            "protocol": "Common Random Numbers (12 Unseen MuJoCo Lift layouts, MLP 128x128 Imitation Policy)",
            "baseline_raw_2_demos": res_raw2,
            "no_physics_gate_25_demos": res_unfiltered,
            "vmimic_full_25_demos_physics_gate": res_vmimic,
            "policy_rollout_video": str(policy_vid_path.relative_to(out_dir)).replace("\\", "/") if policy_vid_path.exists() else "",
        },
    }
    (out_dir / "ablation_results.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"\n✅ Đã lưu toàn bộ kết quả thực nghiệm tại {out_dir / 'ablation_results.json'}")


if __name__ == "__main__":
    main()
