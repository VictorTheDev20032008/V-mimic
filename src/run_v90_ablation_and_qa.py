"""
V-Mimic Studio v9.0 — Quantitative Ablation & Visual Before/After QA Runner
---------------------------------------------------------------------------
Chứng minh bằng thực nghiệm vật lý MuJoCo thật cho cả 2 vòng lặp:
  1. Kịch bản A (`say_hi_broken_cv`): CV nhận sai cụp 3 ngón + nghiêng cổ tay 54° -> Voice-Guided AI Repair
     khôi phục 5 ngón xòe vẫy chuẩn -> Lưu Kho Kinh Nghiệm -> Thử đưa sóng vẫy nhiễu mới vào `LiveSkillRecognizer`
     (tự nhận diện >= 80%) & test âm tính tay nắm đấm / xòe đứng yên (0 false positive!).
  2. Kịch bản B (`ball_sorting_miss`): Lệch độ sâu webcam 5.5 cm ngang & 4.5 cm cao -> Bản gốc 0/20 PASS
     vs Voice-Guided AI Repair -> >= 75% PASS + cập nhật `global_cv_bias`.
  3. Xuất bảng số liệu `outputs/benchmark_v1/v90_repair_and_recall_ablation.json`
     và ảnh contact sheet 2x4 `v90_before_after_repair_qa.png` để kiểm định bằng mắt!
"""

from __future__ import annotations

import importlib.util
import json
import math
import shutil
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
ART_OUT = Path(r"C:\Users\DINH PHU\.gemini\antigravity\brain\595dc85f-1b05-4485-8cf4-dd9541c11625\v90_before_after_repair_qa.png")


def _load(fn: str, mn: str):
    if mn in sys.modules:
        return sys.modules[mn]
    spec = importlib.util.spec_from_file_location(mn, SRC / fn)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mn] = mod
    spec.loader.exec_module(mod)
    return mod


def _font(sz: int, bold: bool = False):
    cands = ["C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf"] if bold else ["C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf"]
    for p in cands:
        if Path(p).exists():
            return ImageFont.truetype(p, sz)
    return ImageFont.load_default()


def _sample_video_4(mp4_path: Path) -> list[np.ndarray]:
    cap = cv2.VideoCapture(str(mp4_path))
    all_f = []
    while True:
        ok, im = cap.read()
        if not ok:
            break
        all_f.append(cv2.cvtColor(im, cv2.COLOR_BGR2RGB))
    cap.release()
    if not all_f:
        return [np.zeros((240, 320, 3), dtype=np.uint8)] * 4
    idxs = [int(len(all_f) * p) for p in (0.12, 0.36, 0.62, 0.88)]
    return [cv2.resize(all_f[min(i, len(all_f) - 1)], (320, 220)) for i in idxs]


def _draw_row(title: str, sub: str, frames: list[np.ndarray], col_rgb: tuple[int, int, int]) -> np.ndarray:
    im = Image.new("RGB", (1340, 290), (8, 9, 13))
    dr = ImageDraw.Draw(im)
    dr.rectangle([0, 0, 1340, 4], fill=col_rgb)
    dr.text((20, 12), title, fill=col_rgb, font=_font(20, bold=True))
    dr.text((20, 38), sub, fill=(210, 214, 224), font=_font(15))
    labels = ["1. Start", "2. Contact / Wave 1", "3. Move / Wave 2", "4. Finish / Settle"]
    for i, f in enumerate(frames):
        x = 20 + i * 328
        im.paste(Image.fromarray(f), (x, 62))
        dr.rectangle([x, 62, x + 320, 62 + 220], outline=col_rgb, width=2)
        dr.rectangle([x + 6, 68, x + 138, 90], fill=(8, 9, 13))
        dr.text((x + 12, 70), labels[i], fill=(240, 244, 250), font=_font(13, bold=True))
    return np.asarray(im, dtype=np.uint8)


def main() -> None:
    sf = _load("13_skill_factory_engine.py", "qa_sf")
    rep = _load("14_voice_intent_repair.py", "qa_rep")
    vault = _load("15_experience_vault.py", "qa_vault")

    created_ids: list[str] = []
    rows_img: list[np.ndarray] = []

    with tempfile.TemporaryDirectory() as tmp_v:
        vdir = Path(tmp_v)
        try:
            # ---------------- SCENARIO A: SAY HI (BROKEN CV) ----------------
            rec_hi = rep.create_broken_demo_recording("say_hi_broken_cv")
            card_hi_raw = sf.process_recorded_skill(
                rec_hi,
                skill_name="QA Say Hi Raw",
                voice_transcript="Vẫy tay chào Say Hi bằng tay phải",
                num_rollouts=12,
                auto_repair=False,
                save_to_vault=False,
                vault_dir=vdir,
            )
            created_ids.append(card_hi_raw["skill_id"])

            card_hi_rep = sf.process_recorded_skill(
                rec_hi,
                skill_name="Vẫy tay chào Say Hi",
                voice_transcript="Vẫy tay chào Say Hi bằng tay phải",
                num_rollouts=20,
                auto_repair=True,
                save_to_vault=True,
                vault_dir=vdir,
            )
            created_ids.append(card_hi_rep["skill_id"])

            # Live Skill Recognizer Test (positive noisy wave vs negative static open palm & fist!)
            recog = vault.LiveSkillRecognizer(vault_dir=vdir, threshold=0.80, hysteresis=5)
            rng = np.random.default_rng(123)
            g_hi = vault.load_golden_trajectory(card_hi_rep["vault_id"], vault_dir=vdir)
            pos_hit = None
            for t in range(len(g_hi["arm_r"])):
                ar = g_hi["arm_r"][t] + rng.normal(0.0, 0.004, 6).astype(np.float32)
                hr = g_hi["hand_r"][t] + rng.normal(0.0, 0.025, 20).astype(np.float32)
                m = recog.push_and_match(g_hi["arm_l"][t], g_hi["hand_l"][t], ar, hr, "PALM UP", "free_sandbox", "fixed_bench")
                if m.get("triggered"):
                    pos_hit = m
                    break

            recog.reset()
            neg_open = False
            for _ in range(24):
                m = recog.push_and_match(np.zeros(6), np.zeros(20), np.zeros(6), rep.CANONICAL_EMOTES_20["open_palm"], "PALM UP", "free_sandbox", "fixed_bench")
                if m.get("triggered"):
                    neg_open = True

            recog.reset()
            neg_fist = False
            for _ in range(24):
                m = recog.push_and_match(np.zeros(6), np.zeros(20), np.zeros(6), rep.CANONICAL_EMOTES_20["fist_power"], "PALM UP", "free_sandbox", "fixed_bench")
                if m.get("triggered"):
                    neg_fist = True

            out_root = ROOT / "outputs"
            f_hi_before = _sample_video_4(out_root / card_hi_rep["files"]["before_raw_video"])
            f_hi_after = _sample_video_4(out_root / card_hi_rep["files"]["best_video"])
            rows_img.append(_draw_row(
                "SCENARIO A · SAY HI — BEFORE (RAW BROKEN CV)",
                f"PASS: {card_hi_raw['passed_rollouts']}/{card_hi_raw['num_rollouts']} ({card_hi_raw['pass_rate_pct']}%) | {card_hi_rep['repair_report']['raw_error_metric']}",
                f_hi_before,
                (248, 113, 113),
            ))
            rows_img.append(_draw_row(
                "SCENARIO A · SAY HI — AFTER (VOICE-GUIDED AI REPAIR + VAULT)",
                f"PASS: {card_hi_rep['passed_rollouts']}/{card_hi_rep['num_rollouts']} ({card_hi_rep['pass_rate_pct']}%) | Score {card_hi_rep['best_quality_score']}/100 | Recall={pos_hit['confidence'] if pos_hit else 0:.2f}",
                f_hi_after,
                (52, 211, 153),
            ))

            # ---------------- SCENARIO B: BALL SORTING (5.5 CM DEPTH ERROR) ----------------
            rec_ball = rep.create_broken_demo_recording("ball_sorting_miss")
            card_b_raw = sf.process_recorded_skill(
                rec_ball,
                skill_name="QA Ball Raw",
                voice_transcript="Gắp quả bóng đỏ bỏ vào rổ đỏ bên trái, nhớ thả nhẹ tay",
                num_rollouts=12,
                auto_repair=False,
                save_to_vault=False,
                vault_dir=vdir,
            )
            created_ids.append(card_b_raw["skill_id"])

            card_b_rep = sf.process_recorded_skill(
                rec_ball,
                skill_name="Gắp bóng đỏ bỏ vào rổ đỏ",
                voice_transcript="Gắp quả bóng đỏ bỏ vào rổ đỏ bên trái, nhớ thả nhẹ tay",
                num_rollouts=20,
                auto_repair=True,
                save_to_vault=True,
                vault_dir=vdir,
            )
            created_ids.append(card_b_rep["skill_id"])
            bias_after = vault.get_global_cv_bias(vault_dir=vdir)

            f_b_before = _sample_video_4(out_root / card_b_rep["files"]["before_raw_video"])
            f_b_after = _sample_video_4(out_root / card_b_rep["files"]["best_video"])
            rows_img.append(_draw_row(
                "SCENARIO B · BALL SORT — BEFORE (5.5cm LATERAL + 4.5cm HEIGHT MISS)",
                f"PASS: {card_b_raw['passed_rollouts']}/{card_b_raw['num_rollouts']} ({card_b_raw['pass_rate_pct']}%) | {card_b_rep['repair_report']['raw_error_metric']}",
                f_b_before,
                (248, 113, 113),
            ))
            rows_img.append(_draw_row(
                "SCENARIO B · BALL SORT — AFTER (VOICE-GUIDED AI REPAIR + x20 CLONING)",
                f"PASS: {card_b_rep['passed_rollouts']}/{card_b_rep['num_rollouts']} ({card_b_rep['pass_rate_pct']}%) | Style {card_b_rep['repair_report']['style_preservation_pct']}% | Score {card_b_rep['best_quality_score']}/100",
                f_b_after,
                (52, 211, 153),
            ))

            sheet = np.vstack(rows_img)
            ART_OUT.parent.mkdir(parents=True, exist_ok=True)
            cv2.imwrite(str(ART_OUT), cv2.cvtColor(sheet, cv2.COLOR_RGB2BGR))

            ablation = {
                "version": "v9.0",
                "scenario_a_say_hi_broken_cv": {
                    "raw_no_repair": {
                        "passed": card_hi_raw["passed_rollouts"],
                        "total": card_hi_raw["num_rollouts"],
                        "pass_rate_pct": card_hi_raw["pass_rate_pct"],
                        "error_metric": card_hi_rep["repair_report"]["raw_error_metric"],
                    },
                    "voice_guided_ai_repair": {
                        "passed": card_hi_rep["passed_rollouts"],
                        "total": card_hi_rep["num_rollouts"],
                        "pass_rate_pct": card_hi_rep["pass_rate_pct"],
                        "best_quality_score": card_hi_rep["best_quality_score"],
                        "style_preservation_pct": card_hi_rep["repair_report"]["style_preservation_pct"],
                        "error_metric": card_hi_rep["repair_report"]["repaired_error_metric"],
                    },
                    "live_skill_recall": {
                        "noisy_wave_triggered": bool(pos_hit is not None),
                        "noisy_wave_confidence": pos_hit["confidence"] if pos_hit else 0.0,
                        "static_open_palm_false_positive": bool(neg_open),
                        "static_closed_fist_false_positive": bool(neg_fist),
                    },
                },
                "scenario_b_ball_sorting_depth_error": {
                    "raw_no_repair": {
                        "passed": card_b_raw["passed_rollouts"],
                        "total": card_b_raw["num_rollouts"],
                        "pass_rate_pct": card_b_raw["pass_rate_pct"],
                        "error_metric": card_b_rep["repair_report"]["raw_error_metric"],
                    },
                    "voice_guided_ai_repair": {
                        "passed": card_b_rep["passed_rollouts"],
                        "total": card_b_rep["num_rollouts"],
                        "pass_rate_pct": card_b_rep["pass_rate_pct"],
                        "best_quality_score": card_b_rep["best_quality_score"],
                        "repair_iterations": card_b_rep["repair_report"]["repair_iterations"],
                        "style_preservation_pct": card_b_rep["repair_report"]["style_preservation_pct"],
                        "error_metric": card_b_rep["repair_report"]["repaired_error_metric"],
                    },
                    "cv_calibration_learned": bias_after,
                },
            }
            out_json = ROOT / "outputs" / "benchmark_v1" / "v90_repair_and_recall_ablation.json"
            out_json.parent.mkdir(parents=True, exist_ok=True)
            out_json.write_text(json.dumps(ablation, indent=2, ensure_ascii=False), encoding="utf-8")
            print(json.dumps(ablation, indent=2, ensure_ascii=False))
            print("Saved QA sheet:", ART_OUT)
        finally:
            for sid in created_ids:
                sf.delete_library_skill(sid)


if __name__ == "__main__":
    main()
