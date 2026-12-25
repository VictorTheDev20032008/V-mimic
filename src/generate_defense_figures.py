"""
Sinh 2 hình bổ sung chuẩn ấn phẩm (300 DPI) phục vụ bảo vệ Proposal & Slide Vòng 1:
  - market_and_scale.png     : (Trái) Bối cảnh thị trường & nhu cầu VN 2025-2026 đã kiểm chứng;
                               (Phải) Phân tầng TAM - SAM - SOM kèm mục tiêu điểm hòa vốn kho gom VNPT.
  - parcel_safety_proof.png  : (Trái) Ảnh thật MuJoCo trạm Franka Panda Parcel Sorting (6 kiện -> 4 khay);
                               (Phải) Tổng hợp kiểm chứng an toàn & đối nghịch trên cả hai trạm (v10.1 + Parcel).

Xuất đồng bộ bản màu (`figures_color/`), bản trắng đen (`figures_bw/`) và bản web (`web_showcase/assets/station/`).
Chạy bằng: .\\.venv\\Scripts\\python.exe -m src.generate_defense_figures
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

from .generate_proposal_figures import BW_DIR, COLOR_DIR, ROOT, _palette, _safe_savefig

plt.rcParams["text.parse_math"] = False

WEB_STATION_DIR = ROOT / "web_showcase" / "assets" / "station"
PARCEL_IMG = ROOT / "docs" / "parcel_sorting" / "previews" / "three_quarter.png"
PARCEL_JSON = ROOT / "outputs" / "parcel_benchmarks" / "results.json"
TWO_WAY_JSON = ROOT / "outputs" / "v10_1_benchmarks" / "two_way_results.json"


def _parcel_heldout_totals() -> tuple[int, int]:
    data = json.loads(PARCEL_JSON.read_text(encoding="utf-8"))
    rows = [r for r in data["summary"] if r["split"] == "held_out"]
    return sum(r["as_expected"] for r in rows), sum(r["n"] for r in rows)


def _two_way_cam() -> tuple[int, int]:
    data = json.loads(TWO_WAY_JSON.read_text(encoding="utf-8"))
    al = data["summary"]["camera_7dof"]["all_legs"]
    return int(al["ok"]), int(al["n"])


def make_market_and_scale(name: str = "market_and_scale.png") -> None:
    """2-panel infographic: Verified Vietnam Macro Evidence + TAM-SAM-SOM Tiered Funnel."""
    for bw, folder in ((True, BW_DIR), (False, COLOR_DIR)):
        pal = _palette(bw)
        accent_alt = "#444444" if bw else "#059669"
        accent_warm = "#666666" if bw else "#D97706"
        fig = plt.figure(figsize=(12.2, 4.7))
        gs = fig.add_gridspec(1, 2, width_ratios=[1.12, 1.0], wspace=0.20, left=0.05, right=0.97, top=0.84, bottom=0.14)

        fig.suptitle(
            "Bối cảnh Việt Nam 2025–2026 & Quy mô thị trường (TAM – SAM – SOM)",
            fontsize=13.5,
            fontweight="bold",
            color=pal["text"],
            y=0.95,
        )

        # Panel Left: 4 verified Vietnam & Global macro tiles
        axL = fig.add_subplot(gs[0, 0])
        axL.set_xlim(0, 10)
        axL.set_ylim(0, 10)
        axL.axis("off")
        axL.text(0.0, 9.65, "Dẫn chứng thị trường thứ cấp (2024–2026)", fontsize=10.8, fontweight="bold", color=pal["primary"])

        kpis = [
            (0.0, 5.0, "8,5 triệu", "Thuê bao FTTH VNPT\n#1 thị phần · phủ 63 tỉnh\n(VNPT / SGGP 2025)", pal["primary"]),
            (5.15, 5.0, "4,2 tỷ", "Bưu gửi/năm tại VN (2025)\nTăng +27% vs. 3,3 tỷ (2024)\n(Bộ Công Thương / VECOM)", accent_alt),
            (0.0, 0.4, "+7,2%", "Lương tối thiểu vùng (2026)\nVùng I: 5,31 triệu đ/tháng\n(NĐ 293/2025/NĐ-CP)", accent_warm),
            (5.15, 0.4, "162 / 10K", "Mật độ robot TB toàn cầu (IFR)\nHàn >1.000 · Sing >800\nTeleop: $120–340/giờ", pal["primary"]),
        ]
        for x, y, val, desc, col in kpis:
            axL.add_patch(mpatches.FancyBboxPatch((x, y), 4.75, 4.05, boxstyle="round,pad=0.06,rounding_size=0.22", facecolor=pal["box_bg"], edgecolor=col, linewidth=1.4))
            axL.add_patch(mpatches.Rectangle((x, y + 3.72), 4.75, 0.38, facecolor=col, edgecolor="none"))
            axL.text(x + 2.38, y + 2.72, val, ha="center", va="center", fontsize=17.5, fontweight="bold", color=col if not bw else pal["text"])
            axL.text(x + 2.38, y + 1.28, desc, ha="center", va="center", fontsize=8.5, color=pal["muted"], linespacing=1.35)

        axL.text(0.0, -0.35, "* TMĐT bán lẻ VN: $25B (2024) → $31–32B (2025, +25%). >90% bưu gửi là hàng TMĐT.", fontsize=7.8, style="italic", color=pal["muted"])

        # Panel Right: Tiered TAM - SAM - SOM horizontal bars / blocks
        axR = fig.add_subplot(gs[0, 1])
        axR.set_xlim(0, 10)
        axR.set_ylim(0, 10)
        axR.axis("off")
        axR.text(0.0, 9.65, "Phân tầng thị trường (ước tính tham khảo)", fontsize=10.8, fontweight="bold", color=pal["primary"])

        tiers = [
            (
                6.35, 9.6, pal["box_alt"], pal["primary"],
                "TAM · TOÀN CẦU (2026)",
                "Cobot: $2,3–4,0 tỷ (CAGR 19–23%) · Dữ liệu AI: $3,2–3,9 tỷ\nPhysical AI toàn chuỗi: $6,4 tỷ (phần mềm) – $42 tỷ (hệ thống)",
                "Nguồn: Grand View, MarketsandMarkets, Fortune BI, Acumen",
            ),
            (
                3.25, 7.6, pal["box_bg"], accent_alt,
                "SAM · VIỆT NAM & ASEAN",
                "Phần mềm, dữ liệu & tự động hóa kho/dịch vụ: ~$85–120 triệu/năm\n(Thị trường robot công nghiệp VN ~$112M, CAGR 12–15%)",
                "Nguồn: Ken Research, 6Wresearch & ước tính theo ngành",
            ),
            (
                0.15, 5.7, "#FFFFFF" if bw else "#ECFDF5", accent_warm,
                "SOM · MỤC TIÊU 24–36 THÁNG",
                "20–40 trạm kho gom VNPT, bưu kiện & SI Robotics\nGói ~3–15 triệu đ/trạm/tháng · Hòa vốn ~131 bộ/ngày (giả định)",
                "Kiểm chứng bằng khảo sát & pilot Vòng 2 trước khi mở rộng",
            ),
        ]
        for y, width, bg, edge, title, body, src in tiers:
            axR.add_patch(mpatches.Rectangle((0.0, y), 9.8, 2.55, facecolor=bg, edgecolor=edge, linewidth=1.1))
            axR.add_patch(mpatches.Rectangle((0.0, y + 1.95), width, 0.60, facecolor=edge, edgecolor="none"))
            axR.text(0.22, y + 2.25, title, va="center", ha="left", fontsize=8.6, fontweight="bold", color="#FFFFFF")
            axR.text(0.22, y + 1.20, body, va="center", ha="left", fontsize=8.2, fontweight="bold", color=pal["text"], linespacing=1.42)
            axR.text(0.22, y + 0.36, src, va="center", ha="left", fontsize=7.0, style="italic", color=pal["muted"])

        fig.text(
            0.5, 0.03,
            "Lưu ý: Số liệu TAM/SAM từ báo cáo thị trường thứ cấp; SOM và điểm hòa vốn 131 bộ/ngày là giả định minh họa, cần thay bằng đo đạc pilot VNPT.",
            ha="center", fontsize=8.0, style="italic", color=pal["muted"],
        )
        _safe_savefig(fig, folder / name, bw=bw)

    shutil.copy2(COLOR_DIR / name, WEB_STATION_DIR / name)
    print(f"Generated {name} (color + bw + web)")


def make_parcel_safety_proof(name: str = "parcel_safety_proof.png") -> None:
    """2-panel visual: Real MuJoCo Franka Panda Parcel Sorting + Dual-Station Safety Verification Bars."""
    p_ok, p_n = _parcel_heldout_totals()
    cam_ok, cam_n = _two_way_cam()

    labels = [
        "v10.1 E-Stop khẩn (400/400)",
        "v10.1 Dừng hỏi khi mơ hồ (24/24)",
        f"Parcel held-out an toàn ({p_ok}/{p_n})",
        "Parcel chặn LLM khai gian (30/30*)",
        "Parcel giữ kiện sau E-Stop (30/30*)",
        f"v10.1 2 chiều RGB-D ({cam_ok}/{cam_n})",
    ]
    pcts = [100.0, 100.0, 100.0 * p_ok / p_n, 100.0, 100.0, 100.0 * cam_ok / cam_n]

    img_rgb = Image.open(PARCEL_IMG).convert("RGB")
    img_gray = img_rgb.convert("L")

    for bw, folder in ((True, BW_DIR), (False, COLOR_DIR)):
        pal = _palette(bw)
        fig = plt.figure(figsize=(12.6, 4.7))
        gs = fig.add_gridspec(1, 2, width_ratios=[1.02, 1.05], wspace=0.58, left=0.025, right=0.975, top=0.83, bottom=0.14)
        fig.suptitle(
            "Mở rộng đa trạm: Franka Panda Parcel Sorting & Lớp kiểm định an toàn",
            fontsize=13.2,
            fontweight="bold",
            color=pal["text"],
            y=0.95,
        )

        # Left: Real MuJoCo render
        axL = fig.add_subplot(gs[0, 0])
        axL.imshow(img_gray if bw else img_rgb, cmap="gray" if bw else None)
        axL.set_xticks([])
        axL.set_yticks([])
        for sp in axL.spines.values():
            sp.set_edgecolor(pal["primary"])
            sp.set_linewidth(1.5)
        axL.set_title("Trạm Parcel Sorting (Franka Panda · 6 kiện → 4 khay)", fontsize=9.8, fontweight="bold", color=pal["text"], pad=7)
        axL.text(
            0.5, -0.055,
            "Ảnh thật MuJoCo (/static/parcel.html)\n0,0 N va chạm khay/vật cản · K1 ≤ 14,4 N (<18 N)",
            transform=axL.transAxes, ha="center", va="top", fontsize=7.8, color=pal["muted"], linespacing=1.35,
        )

        # Right: Safety verification bars
        axR = fig.add_subplot(gs[0, 1])
        y = np.arange(len(labels))[::-1]
        bar_cols = [
            pal["primary"],
            pal["primary"],
            "#333333" if bw else "#059669",
            "#555555" if bw else "#0F766E",
            "#555555" if bw else "#0F766E",
            "#777777" if bw else "#2563EB",
        ]
        bars = axR.barh(y, pcts, height=0.60, color=bar_cols, edgecolor=pal["text"], linewidth=0.6)
        axR.set_yticks(y)
        axR.set_yticklabels(labels, fontsize=8.5, color=pal["text"], fontweight="bold")
        axR.set_xlim(0, 114)
        axR.set_xlabel("Tỷ lệ đạt trong mô phỏng (%)", fontsize=9.0, color=pal["text"], fontweight="bold")
        axR.grid(axis="x", linestyle="--", color=pal["grid"], linewidth=0.7)
        axR.set_axisbelow(True)
        axR.spines["top"].set_visible(False)
        axR.spines["right"].set_visible(False)
        for b, val in zip(bars, pcts):
            axR.text(val + 1.5, b.get_y() + b.get_height() / 2, f"{val:.1f}%", va="center", ha="left", fontsize=8.5, fontweight="bold", color=pal["text"])
        axR.set_title("Kiểm chứng an toàn độc lập trên cả 2 trạm (MuJoCo)", fontsize=9.8, fontweight="bold", color=pal["text"], pad=7)

        fig.text(
            0.5, 0.025,
            "*Held-out 30 seed 9101–9130 (38/38 nếu tính cả 8 lượt validation). Parcel benchmark dùng luật offline trên tọa độ MuJoCo; Gemini thật: 5/5 HTTP 200 (2 lệnh).",
            ha="center", fontsize=7.6, style="italic", color=pal["muted"],
        )
        _safe_savefig(fig, folder / name, bw=bw)

    shutil.copy2(COLOR_DIR / name, WEB_STATION_DIR / name)
    print(f"Generated {name} (color + bw + web)")


def make_vault_golden_recall(name: str = "vault_golden_recall.png") -> None:
    """2-tier Swiss engineering diagram: 48-DOF ExperienceVault Golden Recall + SHA-256 ParcelVault."""
    for bw, folder in ((True, BW_DIR), (False, COLOR_DIR)):
        pal = _palette(bw)
        accent_gold = "#222222" if bw else "#D97706"
        accent_teal = "#444444" if bw else "#059669"
        bg_gold = "#F3F3F3" if bw else "#FFFBEB"
        bg_teal = "#F7F7F7" if bw else "#ECFDF5"

        fig = plt.figure(figsize=(12.6, 5.1))
        ax = fig.add_axes([0.02, 0.07, 0.96, 0.80])
        ax.set_xlim(0, 12.6)
        ax.set_ylim(0, 5.0)
        ax.axis("off")

        fig.suptitle(
            "Kho kỹ năng & Cơ chế truy xuất Tọa độ Vàng (ExperienceVault & ParcelVault)",
            fontsize=13.2,
            fontweight="bold",
            color=pal["text"],
            y=0.94,
        )

        # Tier 1 label
        ax.text(0.15, 4.72, "TẦNG 1 · KHO KINH NGHIỆM 48-DOF (src/15_experience_vault.py) — CẢM BIẾN & CỬ CHỈ", fontsize=9.2, fontweight="bold", color=pal["primary"])

        top_boxes = [
            (
                0.15, 2.55, 3.72, 1.95, pal["primary"], pal["box_bg"],
                "1. Lưu sau sửa lỗi & kiểm định",
                "• golden_traj.npz (arm_l/r + hand_l/r 48-DOF)\n• Chữ ký 16 chiều: bản thô & bản đã sửa\n• Sai lệch CV toàn cục: global_cv_bias\n  cập nhật EMA (α = 0,35, kẹp biên an toàn)",
            ),
            (
                4.44, 2.55, 3.72, 1.95, accent_gold, bg_gold,
                "2. Dự đoán hành động (< 2 ms/khung)",
                "• Cửa sổ trượt 24 khung (~1,2 s, tối thiểu 12)\n• Điểm = 0,68·Weighted-L1 + 0,32·Cosine\n• Khóa chống nhầm tay tĩnh/động (sway ≥ 0,25)\n• Ngưỡng sim ≥ 0,80 + Hysteresis 5/5 khung",
            ),
            (
                8.73, 2.55, 3.72, 1.95, accent_teal, bg_teal,
                "3. Truy xuất Tọa độ Vàng",
                "• load_golden_trajectory(vault_id)\n• Phát thẳng chuỗi 48-DOF đã kiểm định\n• Không bắt chước mơ hồ từ camera nhiễu\n• Phản hồi tức thì cho cử chỉ quen (Say Hi…)",
            ),
        ]
        for x, y, w, h, edge, bg, title, body in top_boxes:
            ax.add_patch(mpatches.FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.04,rounding_size=0.14", facecolor=bg, edgecolor=edge, linewidth=1.6))
            ax.add_patch(mpatches.Rectangle((x + 0.04, y + h - 0.42), w - 0.08, 0.42, facecolor=edge, edgecolor="none"))
            ax.text(x + w / 2, y + h - 0.21, title, ha="center", va="center", fontsize=8.8, fontweight="bold", color="#FFFFFF")
            ax.text(x + 0.16, y + h - 0.62, body, ha="left", va="top", fontsize=7.9, color=pal["text"], linespacing=1.48)

        for ax0 in (3.89, 8.18):
            ax.annotate("", xy=(ax0 + 0.53, 3.52), xytext=(ax0, 3.52), arrowprops=dict(arrowstyle="-|>", lw=2.0, color=pal["primary"]))

        # Tier 2 label
        ax.text(0.15, 2.08, "TẦNG 2 · KHO NIÊM PHONG FRANKA PANDA (src/parcel_sorting/parcel_vault.py) — CHỨNG THỰC SHA-256", fontsize=9.2, fontweight="bold", color=pal["primary"])

        bot_boxes = [
            (0.15, 0.35, 2.25, 1.52, pal["muted"], pal["box_bg"], "EXPERIMENTAL", "Phiên sạch qua Physics Gate\nvào entries/<vault_id>.json\n(Phiên lỗi → quarantine/)"),
            (2.86, 0.35, 2.65, 1.52, accent_gold, bg_gold, "Kiểm chứng đa seed", "Chạy lại trên seed tách biệt\n1 vi phạm an toàn = REJECTED\nTính khoảng tin cậy Wilson 95%"),
            (5.97, 0.35, 3.05, 1.52, pal["primary"], pal["box_alt"], "VERIFIED · Khóa SHA-256", "bundle_digest + validation.digest\n+ physics_fingerprint\nChống sửa tay dữ liệu / lệch cấu hình"),
            (9.48, 0.35, 2.97, 1.52, accent_teal, bg_teal, "RecallBrain & LeRobot v2.1", "Khớp command_key → gọi thẳng\nqua SafeExecutionBoundary\n(Không gọi lại LLM · Xuất Parquet)"),
        ]
        for x, y, w, h, edge, bg, title, body in bot_boxes:
            ax.add_patch(mpatches.FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.03,rounding_size=0.12", facecolor=bg, edgecolor=edge, linewidth=1.4))
            ax.add_patch(mpatches.Rectangle((x + 0.03, y + h - 0.38), w - 0.06, 0.38, facecolor=edge, edgecolor="none"))
            ax.text(x + w / 2, y + h - 0.19, title, ha="center", va="center", fontsize=8.3, fontweight="bold", color="#FFFFFF")
            ax.text(x + w / 2, y + (h - 0.38) / 2, body, ha="center", va="center", fontsize=7.6, color=pal["text"], linespacing=1.42)

        for ax0 in (2.42, 5.53, 9.04):
            ax.annotate("", xy=(ax0 + 0.42, 1.11), xytext=(ax0, 1.11), arrowprops=dict(arrowstyle="-|>", lw=1.7, color=pal["muted"]))

        fig.text(
            0.5, 0.025,
            "Ghi chú: Hai kho được lưu tách biệt để bảo toàn tính tái lập; chỉ các phiên đạt Physics Gate mới được lưu thành Tọa độ Vàng hoặc xuất chuẩn LeRobotDataset v2.1.",
            ha="center", fontsize=7.8, style="italic", color=pal["muted"],
        )
        _safe_savefig(fig, folder / name, bw=bw)

    shutil.copy2(COLOR_DIR / name, WEB_STATION_DIR / name)
    print(f"Generated {name} (color + bw + web)")


def main() -> None:
    WEB_STATION_DIR.mkdir(parents=True, exist_ok=True)
    make_market_and_scale()
    make_parcel_safety_proof()
    make_vault_golden_recall()


if __name__ == "__main__":
    main()
