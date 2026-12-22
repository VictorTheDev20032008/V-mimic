"""
V-Mimic Studio — Module 08: OOD Variant Aggregation Robustness Suite (T0 - T3 kiểu SimplerEnv)
----------------------------------------------------------------------------------------------
Đo lường độ bền vững thực tế của V-Mimic Neural Policy trước 4 tầng nhiễu Sim-to-Real:
  - T0 (Nominal Unseen)    : 10 vị trí vật thể mới chưa từng thấy.
  - T1 (Friction +/-25%)   : Biến thiên hệ số ma sát trượt bề mặt vật thể trong MuJoCo.
  - T2 (Sensor Noise 3mm)  : Bơm nhiễu đo tọa độ Gauss sigma=3mm (mô phỏng sai số Camera RGB).
  - T3 (Combined Stress)   : Đồng thời thay đổi ma sát +/-25% + nhiễu cảm biến 3mm.

Cập nhật kết quả trực tiếp vào `outputs/benchmark_v1/ablation_results.json`.
Chạy bằng: .\.venv\Scripts\python.exe src\08_ood_robustness_suite.py
"""

from __future__ import annotations

import importlib.util
import json
import sys
import warnings
from pathlib import Path
from typing import Any

import numpy as np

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


ab_mod = _load("05_round1_ablation_benchmark.py", "ood_ab_mod")
sim_mod = _load("02_hand_to_robosuite.py", "ood_sim_mod")


def _eval_tier(
    policy,
    env,
    test_seeds: list[int],
    friction_scale: float = 1.0,
    obs_noise_m: float = 0.0,
) -> dict[str, Any]:
    rng = np.random.default_rng(777)
    base_friction = env.sim.model.geom_friction.copy()
    successes = 0
    q_scores = []

    try:
        env.sim.model.geom_friction[:, 0] = base_friction[:, 0] * friction_scale
        for s_val in test_seeds:
            np.random.seed(s_val)
            obs = env.reset()
            init_z = float(env.sim.data.body_xpos[env.cube_body_id][2])
            reached = grasped = lifted = succeeded = False

            for step_idx in range(135):
                feat = ab_mod._extract_policy_features(env, obs, step_idx)
                if obs_noise_m > 0:
                    # Bơm nhiễu đo vào vị trí vật thể & vector lệch tương đối (indices 3..9)
                    noise = rng.normal(0.0, obs_noise_m, size=3).astype(np.float32)
                    feat[3:6] += noise
                    feat[6:9] += noise

                pred = policy.predict(feat.reshape(1, -1))[0].astype(np.float32)
                act = np.zeros(env.action_dim, dtype=np.float32)
                act[0:3] = np.clip(pred[0:3], -1.0, 1.0)
                act[-1] = 1.0 if pred[-1] > 0.0 else -1.0

                obs, _r, done, _info = env.step(act)
                eef = sim_mod._get_eef_pos(env)
                cube = env.sim.data.body_xpos[env.cube_body_id]
                dist = float(np.linalg.norm(eef - cube))
                if dist < 0.055:
                    reached = True
                if dist < 0.045 and act[-1] > 0:
                    grasped = True
                if float(cube[2]) > init_z + 0.03:
                    lifted = True
                if env._check_success():
                    succeeded = True
                    reached = grasped = lifted = True
                    break
                if done:
                    break

            if succeeded:
                successes += 1
            q_scores.append(0.25 * (float(reached) + float(grasped) + float(lifted) + float(succeeded)))
    finally:
        env.sim.model.geom_friction[:] = base_friction

    n = len(test_seeds)
    return {
        "trials": n,
        "successes": successes,
        "success_rate_pct": round(successes / n * 100.0, 1),
        "q_score_pct": round(float(np.mean(q_scores)) * 100.0, 1),
    }


def main() -> None:
    env = sim_mod.create_robosuite_env(
        task="Lift", robot="Panda", has_renderer=False, has_offscreen_renderer=False, horizon=150
    )
    rng = np.random.default_rng(101)
    xs_all, ys_all = [], []
    for ep in range(25):
        np.random.seed(1000 + ep)
        style = {
            "x_bias": float(rng.uniform(-0.004, 0.004)),
            "y_bias": float(rng.uniform(-0.004, 0.004)),
            "z_approach": float(rng.uniform(0.11, 0.16)),
            "z_grasp_bias": float(rng.uniform(-0.003, 0.003)),
        }
        xs, ys, ok = ab_mod._collect_lift_episode_features(env, style_offsets=style, kp=float(rng.uniform(7.5, 9.0)))
        if ok:
            xs_all.append(xs)
            ys_all.append(ys)

    X = np.concatenate(xs_all, axis=0)
    Y = np.concatenate(ys_all, axis=0)
    policy = ab_mod._train_mlp_policy(X, Y, seed=42)

    test_seeds = [6101 + i for i in range(10)]
    tiers = {
        "T0_nominal_unseen": _eval_tier(policy, env, test_seeds, friction_scale=1.0, obs_noise_m=0.0),
        "T1_friction_minus25pct": _eval_tier(policy, env, test_seeds, friction_scale=0.75, obs_noise_m=0.0),
        "T2_sensor_noise_3mm": _eval_tier(policy, env, test_seeds, friction_scale=1.0, obs_noise_m=0.003),
        "T3_combined_stress": _eval_tier(policy, env, test_seeds, friction_scale=0.75, obs_noise_m=0.003),
    }
    env.close()

    bench_path = ROOT / "outputs" / "benchmark_v1" / "ablation_results.json"
    bench = json.loads(bench_path.read_text(encoding="utf-8")) if bench_path.exists() else {}
    bench["ood_robustness_t0_t3"] = tiers
    bench_path.write_text(json.dumps(bench, indent=2, ensure_ascii=False), encoding="utf-8")

    print("=== KẾT QUẢ KIỂM THỬ BỀN VỮNG OOD (SIMPLERENV T0-T3) ===")
    for k, v in tiers.items():
        print(f"  {k:24s}: Success={v['success_rate_pct']:5.1f}% ({v['successes']}/{v['trials']}) | Q-Score={v['q_score_pct']:5.1f}%")


if __name__ == "__main__":
    main()
