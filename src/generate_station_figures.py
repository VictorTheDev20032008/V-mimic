"""
Sinh hình của hồ sơ v10.1 (trạm chuẩn bị thiết bị VNPT), bản màu cho slide và bản trắng đen cho Word:
  - station_strip.png        : 4 khung hình thật từ một lần chạy mô phỏng (dạy 1 lần, chuyển đỏ -> xanh)
  - station_architecture.png : luồng xử lý và cổng an toàn
  - two_way_results.png      : tỷ lệ đặt đúng khay, đọc từ outputs/v10_1_benchmarks/two_way_results.json
  - V-Mimic_Station_Demo.mp4 : video ngắn có phụ đề, quay thẳng từ mô phỏng (chạy riêng với --video)

Chạy bằng: .\\.venv\\Scripts\\python.exe -m src.generate_station_figures [--video]
"""

from __future__ import annotations

import json
import shutil
import sys
import textwrap
from typing import Any

import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import imageio.v2 as imageio
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .generate_proposal_figures import BW_DIR, COLOR_DIR, ROOT, _palette, _safe_savefig
from .vmimic_v10.active_clarifier import ActiveSkillClarifier
from .vmimic_v10.goal_teaching import demo_language_question
from .vmimic_v10.object_centric_skill import collect_teacher_demo, extract_object_centric_skill
from .vmimic_v10.recovery_bt import AutonomousStationExecutive
from .vmimic_v10.vnpt_station_env import SceneConfig, VNPTStationEnv

RESULTS = ROOT / "outputs" / "v10_1_benchmarks" / "two_way_results.json"
VIDEO = ROOT / "proposal_round1" / "V-Mimic_Station_Demo.mp4"
FPS = 25


def _capture_strip() -> list[tuple[str, np.ndarray]]:
    env = VNPTStationEnv(SceneConfig(seed=1001, randomize=False, headless=True))
    try:
        skill = extract_object_centric_skill([collect_teacher_demo(env, "vnpt_modem", "tray_red")])
    finally:
        env.close()

    shots: list[tuple[str, np.ndarray]] = []
    env = VNPTStationEnv(SceneConfig(seed=5100, randomize=True, headless=False, camera_width=960, camera_height=720))
    try:
        shots.append(("1. Vị trí mới, chưa từng dạy\nNew, untaught layout", env.render_rgb("hero_cam")))
        carry: list[np.ndarray] = []

        def _grab(step_i: int, e: VNPTStationEnv) -> None:
            if not carry and e.is_object_grasped("vnpt_modem") and float(e.get_object_pose("vnpt_modem")[0][2]) > 0.10:
                carry.append(e.render_rgb("hero_cam"))

        for i, (tray, label) in enumerate((
            ("tray_red", "3. Đặt vào khay đỏ\nPlaced in the red tray"),
            ("tray_blue", "4. Đổi đích sang khay xanh, không dạy lại\nRe-targeted to blue, no re-teaching"),
        )):
            tr = AutonomousStationExecutive(env).execute_skill(
                skill,
                observation_mode="PRIVILEGED_SIM",
                target_tray_override=tray,
                record_to_memory=False,
                mid_step_disturbance=_grab,
            )
            if not tr.passed:
                raise RuntimeError(f"strip run failed at {tray}: {tr.failures_detected}")
            if i == 0:
                shots.append(("2. Robot tự gắp và mang đi\nRobot picks and carries", carry[0]))
            shots.append((label, env.render_rgb("hero_cam")))
    finally:
        env.close()
    return shots


def make_strip(shots: list[tuple[str, np.ndarray]], name: str) -> None:
    for bw, folder in ((True, BW_DIR), (False, COLOR_DIR)):
        # Slide: một hàng ngang. Bản in Word: lưới 2x2 để chữ và ảnh đủ lớn trên khổ A4.
        fig, axes = plt.subplots(2, 2, figsize=(8.0, 6.9)) if bw else plt.subplots(1, 4, figsize=(14.0, 3.3))
        for ax, (label, img) in zip(axes.flat, shots):
            ax.imshow(img)
            ax.set_xticks([])
            ax.set_yticks([])
            ax.set_title(label, fontsize=9.6, fontweight="bold", color=_palette(bw)["text"], pad=6)
        fig.tight_layout(pad=0.6, w_pad=0.8)
        _safe_savefig(fig, folder / name, bw=bw)
    plt.imsave(str(COLOR_DIR / "station_hero.png"), shots[1][1])  # ảnh bìa slide


def make_architecture(name: str) -> None:
    boxes = [
        ("1. Nghe và nhìn", "Hear and see", ["Lời nói tiếng Việt", "(VNPT SmartVoice)", "Camera RGB-D trên bàn", "Webcam nhận tay chỉ"]),
        ("2. Hiểu quy tắc", "Understand the rule", ["Lấy gì, từ đâu, đặt đâu", "(VNPT LLM + bộ luật nội bộ)", "Chỉ xuất quy tắc,", "không điều khiển động cơ"]),
        ("3. Hỏi lại khi mơ hồ", "Ask when unclear", ["Mâu thuẫn, phủ định,", "thiếu khay, độ tin thấp", "→ dừng và hỏi", "nhân viên"]),
        ("4. Kỹ năng đã dạy", "Taught skill", ["Dạy 1 lần theo vật thể", "Tự bám vị trí mới", "Giới hạn tốc độ mang", "0,35 m/s"]),
        ("5. Thực thi và phục hồi", "Execute and recover", ["Tự gắp lại khi trượt", "E-stop độc lập", "Kiểm tra vật đã nằm", "đúng khay"]),
    ]
    for bw, folder in ((True, BW_DIR), (False, COLOR_DIR)):
        pal = _palette(bw)
        fig, ax = plt.subplots(figsize=(12.0 if bw else 13.0, 3.7))  # bản in thu nhỏ nhiều hơn nên cần chữ to hơn
        ax.set_xlim(0, 13)
        ax.set_ylim(0, 3.7)
        ax.axis("off")
        w, gap = 2.32, 0.27
        for i, (vi, en, lines) in enumerate(boxes):
            x = 0.12 + i * (w + gap)
            ax.add_patch(mpatches.Rectangle((x, 0.95), w, 2.6, facecolor=pal["box_bg"], edgecolor=pal["primary"], linewidth=1.2))
            ax.add_patch(mpatches.Rectangle((x, 2.83), w, 0.72, facecolor=pal["primary"], edgecolor=pal["primary"]))
            ax.text(x + w / 2, 3.29, vi, ha="center", va="center", fontsize=10.2, fontweight="bold", color="#FFFFFF")
            ax.text(x + w / 2, 3.01, en, ha="center", va="center", fontsize=8.6, color="#FFFFFF")
            ax.text(x + w / 2, 1.88, "\n".join(lines), ha="center", va="center", fontsize=9.3, color=pal["text"], linespacing=1.5)
            if i < len(boxes) - 1:
                ax.annotate("", xy=(x + w + gap, 2.2), xytext=(x + w, 2.2), arrowprops={"arrowstyle": "-|>", "color": pal["primary"], "lw": 1.6})
        ax.add_patch(mpatches.Rectangle((0.12, 0.12), 12.68, 0.6, facecolor=pal["box_alt"], edgecolor=pal["secondary"], linewidth=1.2))
        ax.text(
            6.46, 0.42,
            "Cổng an toàn chung cho mọi lệnh: giới hạn lực, vùng làm việc, vật cản, dừng khẩn cấp  |  One safety gate for every command",
            ha="center", va="center", fontsize=9.6, fontweight="bold", color=pal["text"],
        )
        fig.tight_layout(pad=0.3)
        _safe_savefig(fig, folder / name, bw=bw)


def make_two_way_chart(res: dict[str, Any], name: str) -> None:
    setups = [
        ("privileged_7dof", "Tay 7 bậc, biết trước vị trí\n7-DOF arm, ground-truth poses"),
        ("privileged_6dof", "Tay 6 bậc, biết trước vị trí\n6-DOF arm, ground-truth poses"),
        ("camera_7dof", "Tay 7 bậc, nhìn bằng camera mô phỏng\n7-DOF arm, simulated camera"),
    ]
    legs = [
        ("table_to_red", "Bàn → khay đỏ (đã dạy)\nTable → red (taught)"),
        ("red_to_blue", "Đỏ → xanh (không dạy)\nRed → blue (not taught)"),
        ("blue_to_red", "Xanh → đỏ (không dạy)\nBlue → red (not taught)"),
    ]
    for bw, folder in ((True, BW_DIR), (False, COLOR_DIR)):
        pal = _palette(bw)
        fig, axes = plt.subplots(1, 3, figsize=(10.8 if bw else 13.0, 3.6), sharey=True)
        for ax, (key, title) in zip(axes, setups):
            by_leg = res["summary"][key]["by_leg"]
            for y, (leg, _) in enumerate(legs):
                r = by_leg[leg]
                pct = 100.0 * r["ok"] / max(1, r["n"])
                lo, hi = r["ci95"]
                ax.barh(y, pct, height=0.42, color=pal["primary"])
                ax.plot([lo, hi], [y + 0.33, y + 0.33], color=pal["mid"], lw=1.6, solid_capstyle="round")
                ax.text(2.5, y, f"{r['ok']}/{r['n']}", va="center", ha="left", fontsize=10.5, fontweight="bold", color="#FFFFFF")
            ax.set_title(title, fontsize=10, fontweight="bold", color=pal["text"], pad=8)
            ax.set_xlim(0, 101)
            ax.set_ylim(2.6, -0.5)
            ax.set_xticks([0, 25, 50, 75, 100], ["0", "25", "50", "75", "100%"], fontsize=9)
            ax.grid(axis="x", color=pal["grid"], lw=0.7)
            ax.set_axisbelow(True)
            ax.spines[["top", "right", "left"]].set_visible(False)
            ax.tick_params(axis="y", length=0)
        axes[0].set_yticks(range(3), [t for _, t in legs], fontsize=9.3)
        fig.text(
            0.995, 0.012,
            "Số trên cột: lượt đặt đúng khay / tổng lượt. Vạch mảnh: khoảng tin cậy 95%.  |  On bar: correct / attempted. Thin line: 95% CI.",
            ha="right", va="bottom", fontsize=8.4, color=pal["muted"],
        )
        fig.tight_layout(pad=0.6, rect=(0, 0.06, 1, 1), w_pad=1.6)
        _safe_savefig(fig, folder / name, bw=bw)


def _card(lines: list[tuple[str, int, str]], top: int = 170) -> np.ndarray:
    """Khung chữ 960x720 trên nền tối: (nội dung, cỡ chữ, màu)."""
    img = Image.new("RGB", (960, 720), "#0B1221")
    d = ImageDraw.Draw(img)
    y = top
    for text, size, color in lines:
        d.multiline_text((70, y), text, font=ImageFont.truetype("segoeuib.ttf" if size >= 30 else "segoeui.ttf", size), fill=color, spacing=8)
        y += int(size * 1.35) * (text.count("\n") + 1) + 16
    return np.asarray(img)


def _caption(frame: np.ndarray, vi: str, en: str) -> np.ndarray:
    img = Image.fromarray(frame)
    d = ImageDraw.Draw(img)
    d.rectangle((0, 628, 960, 720), fill="#0B1221")
    d.text((28, 638), vi, font=ImageFont.truetype("segoeuib.ttf", 26), fill="#FFFFFF")
    d.text((28, 678), en, font=ImageFont.truetype("segoeui.ttf", 20), fill="#CBD5E1")
    d.text((948, 10), "Mô phỏng MuJoCo / simulation", font=ImageFont.truetype("segoeuib.ttf", 18), fill="#FDE68A", anchor="ra")
    return np.asarray(img)


def make_demo_video() -> None:
    """Một lần chạy liền mạch: dạy vào khay đỏ, bố cục mới, đổi sang khay xanh bằng câu tiếng Việt, rồi quay lại."""
    res = json.loads(RESULTS.read_text(encoding="utf-8"))["summary"]
    said = "Lấy từ khay đỏ bỏ sang khay xanh"
    back = "Chuyển lại từ khay xanh sang khay đỏ"
    for text, want in ((said, "ALWAYS_COLOR_BLUE"), (back, "ALWAYS_COLOR_RED")):
        rule, conflict, _ = ActiveSkillClarifier().detect_language_rule_and_contradiction(text)
        if rule != want or conflict:
            raise RuntimeError(f"parser returned {rule}, conflict={conflict} for {text!r}")

    big = {"camera_width": 960, "camera_height": 720, "headless": False}
    with imageio.get_writer(str(VIDEO), fps=FPS, codec="libx264", quality=7, macro_block_size=8) as out:

        def _hold(img: np.ndarray, sec: float) -> None:
            for _ in range(int(sec * FPS)):
                out.append_data(img)

        def _film(env: VNPTStationEnv, vi: str, en: str) -> None:
            """Ghi hình mỗi 2 nhịp điều khiển (0,04 s), tức đúng tốc độ thật của mô phỏng."""
            real, count = VNPTStationEnv.step_eef.__get__(env), [0]

            def _step(*a: Any, **k: Any) -> Any:
                r = real(*a, **k)
                count[0] += 1
                if count[0] % 2 == 0:
                    out.append_data(_caption(env.render_rgb("hero_cam"), vi, en))
                return r

            env.step_eef = _step  # type: ignore[method-assign]
            _hold(_caption(env.render_rgb("hero_cam"), vi, en), 1.2)

        _hold(_card([
            ("V-Mimic", 64, "#34D399"),
            ("Dạy robot một lần,\nđổi việc bằng lời nói", 44, "#FFFFFF"),
            ("Teach a robot once, re-task it by talking", 26, "#CBD5E1"),
            ("Toàn bộ hình ảnh quay từ mô phỏng, chưa phải robot thật.\nAll footage is simulation, not a physical robot.", 20, "#CBD5E1"),
        ]), 3.5)

        env = VNPTStationEnv(SceneConfig(seed=1001, randomize=False, **big))
        try:
            _film(env, "1. Dạy một lần: modem vào khay đỏ (mẫu do chương trình tạo)", "Teach once: modem to the red tray (demo generated by a program)")
            skill = extract_object_centric_skill([collect_teacher_demo(env, "vnpt_modem", "tray_red")])
        finally:
            env.close()

        env = VNPTStationEnv(SceneConfig(seed=5100, randomize=True, **big))
        try:
            for tray, vi, en in (
                ("tray_red", "2. Đồ và khay đổi chỗ, robot vẫn làm đúng", "Items and trays moved; the robot still gets it right"),
                ("tray_blue", f"3. Câu lệnh: “{said}”", "Typed command: “Take it from the red tray, put it in the blue one”"),
                ("tray_red", f"4. Câu lệnh: “{back}”", "Typed command: “Move it back from blue to red”. No new teaching"),
            ):
                if tray == "tray_blue":
                    question = demo_language_question("tray_red", "ALWAYS_COLOR_BLUE")
                    _hold(_card([
                        ("Nhân viên gõ: “" + said + "”", 30, "#FFFFFF"),
                        ("Robot dừng và hỏi:", 30, "#34D399"),
                        ("\n".join(textwrap.wrap(question, 62)), 26, "#FFFFFF"),
                        ("Nhân viên chọn: theo lời nói", 30, "#FFFFFF"),
                        ("The command contradicts the demo, so the robot asks first.\nStaff choose: follow the command.", 20, "#CBD5E1"),
                    ], top=110), 6.0)
                _film(env, vi, en)
                tr = AutonomousStationExecutive(env).execute_skill(
                    skill, observation_mode="PRIVILEGED_SIM", target_tray_override=tray, record_to_memory=False
                )
                if not tr.passed:
                    raise RuntimeError(f"demo video run failed at {tray}: {tr.failures_detected}")
                _hold(_caption(env.render_rgb("hero_cam"), vi, en), 1.0)
        finally:
            env.close()

        k7, k6, c7 = (res[s]["all_legs"] for s in ("privileged_7dof", "privileged_6dof", "camera_7dof"))
        _hold(_card([
            ("Đặt đúng khay trên bố cục mới", 40, "#FFFFFF"),
            ("Correct placements in unseen layouts", 24, "#CBD5E1"),
            (f"{k7['ok']}/{k7['n']}  tay 7 bậc, biết trước vị trí", 32, "#34D399"),
            (f"{k6['ok']}/{k6['n']}  tay 6 bậc, biết trước vị trí", 32, "#34D399"),
            (f"{c7['ok']}/{c7['n']}  tay 7 bậc, nhìn bằng camera mô phỏng", 32, "#34D399"),
            ("4 món đồ, 3 chiều chuyển, 10 bố cục mỗi món. Đo trong mô phỏng.\n4 items, 3 directions, 10 layouts each. Measured in simulation.", 20, "#CBD5E1"),
        ]), 5.0)
    shutil.copyfile(VIDEO, ROOT / "web_showcase" / "assets" / "videos" / VIDEO.name)
    print(f"Da quay video mo phong: {VIDEO} ({VIDEO.stat().st_size:,} bytes)")


def main() -> None:
    if "--video" in sys.argv[1:]:
        make_demo_video()
        return
    make_strip(_capture_strip(), "station_strip.png")
    make_architecture("station_architecture.png")
    make_two_way_chart(json.loads(RESULTS.read_text(encoding="utf-8")), "two_way_results.png")
    web = ROOT / "web_showcase" / "assets" / "station"
    web.mkdir(parents=True, exist_ok=True)
    for name in ("station_hero.png", "station_strip.png", "station_architecture.png", "two_way_results.png"):
        img = Image.open(COLOR_DIR / name).convert("RGB")
        img.thumbnail((1800, 1800))
        img.save(web / name, optimize=True)
    print("Da sinh 3 hinh v10.1 (mau va trang den) va ban thu nho cho trang gioi thieu")


if __name__ == "__main__":
    main()
