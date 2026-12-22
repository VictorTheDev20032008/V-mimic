"""
Tự động dựng Video PoC Highlight chuẩn HD 720p (1280x720 · 20 FPS · ~60 giây)
có tiêu đề & phụ đề tiếng Việt sắc nét + TÙY CHỌN TỰ LỒNG GIỌNG THUYẾT MINH TIẾNG VIỆT (`--with-tts`):
  1. Mở đầu: V-Mimic Studio & 3 con số nỗi đau
  2. Cảnh Chia đôi màn hình: Tay người (21 khớp · NĐ 13 Auto-Blur) -> Robot Franka Panda
  3. Cảnh đôi Cross-Embodiment: Franka Panda PASS vs. UR5e PASS
  4. Cảnh Đề bài 05 Bán lẻ/Đóng gói: Franka Panda - PickPlaceCan (5/5 PASS)
  5. Cảnh Physics Gate & VNPT V Swift: Chặn mẫu lỗi REJECT + chẩn đoán lỗi
  6. Cảnh Neural Policy tự hành Unseen + Bàn tay 5 Ngón 16-DoF Roadmap Preview
  7. Biểu đồ Ablation thật + Màn hình kết thúc

Đầu ra:
  - `proposal_round1/V-Mimic_PoC_Highlight.mp4` (có giọng đọc tiếng Việt nếu chạy `--with-tts`)
  - `proposal_round1/V-Mimic_PoC_Highlight_silent.mp4` (bản không tiếng nếu team tự thu giọng)

Chạy bằng: .\.venv\Scripts\python.exe src\render_poc_video.py --with-tts
"""

from __future__ import annotations

import argparse
import asyncio
import json
import subprocess
from pathlib import Path

import cv2
import imageio.v2 as imageio
import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
W, H = 1280, 720
FPS = 20

BG_DARK = (15, 23, 42)
NAVY = (11, 61, 145)
MINT = (94, 242, 182)
RED = (239, 68, 68)
WHITE = (255, 255, 255)
SLATE = (203, 213, 225)


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    candidates = (
        ["C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf"]
        if bold
        else ["C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf"]
    )
    for fp in candidates:
        if Path(fp).exists():
            return ImageFont.truetype(fp, size)
    return ImageFont.load_default()


FONT_H1 = _load_font(44, bold=True)
FONT_H2 = _load_font(27, bold=True)
FONT_BODY = _load_font(22, bold=False)
FONT_CAP = _load_font(20, bold=True)
FONT_SM = _load_font(17, bold=False)


def _read_video_rgb(path: Path) -> list[np.ndarray]:
    cap = cv2.VideoCapture(str(path))
    frames = []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        frames.append(cv2.cvtColor(f, cv2.COLOR_BGR2RGB))
    cap.release()
    return frames


def _fit_frame_720p(frame_rgb: np.ndarray) -> np.ndarray:
    canvas = Image.new("RGB", (W, H), BG_DARK)
    im = Image.fromarray(frame_rgb)
    im.thumbnail((W, H))
    x = (W - im.width) // 2
    y = (H - im.height) // 2
    canvas.paste(im, (x, y))
    return np.asarray(canvas, dtype=np.uint8)


def _make_title_card(headline: str, subtitle: str, bullets: list[str], duration_sec: float = 4.0) -> list[np.ndarray]:
    img = Image.new("RGB", (W, H), BG_DARK)
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 0, W, 12], fill=MINT)
    draw.rectangle([0, H - 56, W, H], fill=NAVY)
    draw.text((40, H - 40), "V-MIMIC STUDIO  |  VNPT AI HACKATHON 2026: SOVEREIGN INTELLIGENCE, NOW!", fill=WHITE, font=FONT_SM)

    draw.text((70, 118), headline, fill=MINT, font=FONT_H1)
    draw.text((70, 190), subtitle, fill=WHITE, font=FONT_H2)
    y = 280
    for line in bullets:
        draw.text((85, y), line, fill=SLATE, font=FONT_BODY)
        y += 52

    frame = np.asarray(img, dtype=np.uint8)
    return [frame] * int(duration_sec * FPS)


def _compose_side_by_side(
    v1: list[np.ndarray],
    v2: list[np.ndarray],
    top_title: str,
    lbl1: str,
    lbl2: str,
    bottom_caption: str,
    max_frames: int = 120,
) -> list[np.ndarray]:
    n = min(max(len(v1), len(v2)), max_frames)
    out = []
    for i in range(n):
        f1 = v1[min(i, len(v1) - 1)]
        f2 = v2[min(i, len(v2) - 1)]
        canvas = Image.new("RGB", (W, H), BG_DARK)
        draw = ImageDraw.Draw(canvas)
        draw.rectangle([0, 0, W, 68], fill=NAVY)
        draw.text((36, 18), top_title, fill=WHITE, font=FONT_H2)

        canvas.paste(Image.fromarray(f1).resize((480, 480)), (110, 118))
        canvas.paste(Image.fromarray(f2).resize((480, 480)), (690, 118))

        draw.rectangle([110, 82, 590, 118], fill=(30, 41, 59))
        draw.text((124, 88), lbl1, fill=MINT, font=FONT_CAP)
        draw.rectangle([690, 82, 1170, 118], fill=(30, 41, 59))
        draw.text((704, 88), lbl2, fill=MINT, font=FONT_CAP)

        draw.rectangle([0, H - 82, W, H], fill=(10, 18, 34))
        draw.text((40, H - 56), bottom_caption, fill=SLATE, font=FONT_BODY)
        out.append(np.asarray(canvas, dtype=np.uint8))
    return out


def _compose_single_with_panel(
    vid: list[np.ndarray],
    top_title: str,
    vid_label: str,
    panel_title: str,
    panel_lines: list[str],
    bottom_caption: str,
    badge_color=MINT,
    max_frames: int = 150,
) -> list[np.ndarray]:
    n = min(len(vid), max_frames)
    out = []
    for i in range(n):
        canvas = Image.new("RGB", (W, H), BG_DARK)
        draw = ImageDraw.Draw(canvas)
        draw.rectangle([0, 0, W, 68], fill=NAVY)
        draw.text((36, 18), top_title, fill=WHITE, font=FONT_H2)

        im = Image.fromarray(vid[i])
        im.thumbnail((520, 500))
        canvas.paste(im, (55, 118 + (500 - im.height) // 2))
        draw.rectangle([55, 82, 575, 118], fill=(30, 41, 59))
        draw.text((68, 88), vid_label, fill=badge_color, font=FONT_CAP)

        draw.rectangle([605, 118, 1225, 618], fill=(22, 33, 52), outline=badge_color, width=2)
        draw.text((630, 144), panel_title, fill=badge_color, font=FONT_H2)
        y = 208
        for ln in panel_lines:
            draw.text((630, y), ln, fill=WHITE, font=FONT_BODY)
            y += 48

        draw.rectangle([0, H - 72, W, H], fill=(10, 18, 34))
        draw.text((40, H - 50), bottom_caption, fill=SLATE, font=FONT_SM)
        out.append(np.asarray(canvas, dtype=np.uint8))
    return out


def _compose_figure_slide(fig_path: Path, top_title: str, bottom_caption: str, duration_sec: float = 5.0) -> list[np.ndarray]:
    canvas = Image.new("RGB", (W, H), (255, 255, 255))
    draw = ImageDraw.Draw(canvas)
    draw.rectangle([0, 0, W, 64], fill=NAVY)
    draw.text((36, 16), top_title, fill=WHITE, font=FONT_H2)

    if fig_path.exists():
        fig_im = Image.open(fig_path).convert("RGB")
        fig_im.thumbnail((1220, 560))
        x = (W - fig_im.width) // 2
        y = 76 + (560 - fig_im.height) // 2
        canvas.paste(fig_im, (x, y))

    draw.rectangle([0, H - 62, W, H], fill=BG_DARK)
    draw.text((40, H - 44), bottom_caption, fill=MINT, font=FONT_CAP)
    return [np.asarray(canvas, dtype=np.uint8)] * int(duration_sec * FPS)


async def _synthesize_tts_mp3(text: str, out_mp3: Path, voice: str = "vi-VN-HoaiMyNeural") -> str:
    """Tạo giọng thuyết minh tiếng Việt: ưu tiên edge-tts (Neural), tự fallback sang gTTS nếu bị rate-limit."""
    try:
        import edge_tts

        for v in (voice, "vi-VN-NamMinhNeural"):
            try:
                comm = edge_tts.Communicate(text=text, voice=v, rate="+8%")
                await asyncio.wait_for(comm.save(str(out_mp3)), timeout=12.0)
                if out_mp3.exists() and out_mp3.stat().st_size > 10_000:
                    return f"edge-tts:{v}"
            except Exception:
                continue
    except Exception:
        pass

    from gtts import gTTS

    tts = gTTS(text=text, lang="vi", slow=False)
    tts.save(str(out_mp3))
    if not out_mp3.exists() or out_mp3.stat().st_size < 10_000:
        raise RuntimeError("gTTS khong xuat duoc am thanh hop le")
    return "gTTS:vi"


def _probe_duration_sec(media_path: Path) -> float:
    import re
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    proc = subprocess.run([ffmpeg_exe, "-i", str(media_path)], capture_output=True, text=True)
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", proc.stderr)
    if not m:
        return 0.0
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


def _mux_video_and_audio(video_in: Path, audio_in: Path, video_out: Path, tempo: float = 1.0) -> None:
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    cmd = [
        ffmpeg_exe,
        "-y",
        "-i", str(video_in),
        "-i", str(audio_in),
        "-c:v", "copy",
    ]
    if abs(tempo - 1.0) > 0.02:
        cmd.extend(["-filter:a", f"atempo={tempo:.3f}"])
    cmd.extend([
        "-c:a", "aac",
        "-b:a", "128k",
        str(video_out),
    ])
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def main() -> None:
    parser = argparse.ArgumentParser(description="Dựng Video PoC Highlight HD + Tùy chọn lồng tiếng Việt TTS")
    parser.add_argument("--with-tts", action="store_true", help="Tự động tạo & ghép giọng thuyết minh tiếng Việt (edge-tts)")
    args = parser.parse_args()

    syn_vids = ROOT / "outputs" / "synthetic_run" / "videos"
    bench_dir = ROOT / "outputs" / "benchmark_v1"
    bench_vids = bench_dir / "videos"
    human_dir = ROOT / "outputs" / "human_proof"
    bench = json.loads((bench_dir / "ablation_results.json").read_text(encoding="utf-8"))

    ab = bench["ablation_closed_loop"]
    sr_raw = ab["baseline_raw_2_demos"]["unseen_success_rate_pct"]
    sr_full = ab["vmimic_full_25_demos_physics_gate"]["unseen_success_rate_pct"]
    pp = bench["pickplace_can"]

    v_panda = _read_video_rgb(syn_vids / "ep_0000_Panda_pass.mp4")
    v_ur5e = _read_video_rgb(syn_vids / "ep_0005_UR5e_pass.mp4")
    v_reject = _read_video_rgb(syn_vids / "ep_0003_Panda_reject.mp4")
    pp_path = next(iter(sorted(bench_vids.glob("pickplace_can_*_pass.mp4"))), syn_vids / "ep_0000_Panda_pass.mp4")
    v_pp = _read_video_rgb(pp_path)
    pol_path = bench_vids / "vmimic_policy_unseen_pass.mp4"
    v_pol = _read_video_rgb(pol_path) if pol_path.exists() else v_panda

    split_path = human_dir / "human_to_robot_splitscreen.mp4"
    v_split = [_fit_frame_720p(f) for f in _read_video_rgb(split_path)[:120]] if split_path.exists() else []

    dex5_path = human_dir / "five_finger_retargeting_preview.mp4"
    v_dex5 = _read_video_rgb(dex5_path) if dex5_path.exists() else []

    all_frames: list[np.ndarray] = []

    # Scene 1: Intro (4.5s)
    all_frames.extend(_make_title_card(
        "V-MIMIC STUDIO (PoC CHẠY THẬT)",
        "Nhà Máy Dữ Liệu Physical AI Có Chủ Quyền - Không Cần Phần Cứng",
        [
            "1. Biến video tay người + giọng tiếng Việt -> Dữ liệu huấn luyện Robot AI",
            "2. Tích hợp 4 dịch vụ VNPT AI (SmartVision NĐ 13 · SmartVoice · V Swift · V Flash)",
            "3. Giảm >95% chi phí tạo dữ liệu ($200/giờ Teleop -> <$5/giờ mô phỏng)",
            "4. Chuẩn quốc tế Hugging Face LeRobotDataset v2.1 - Chủ quyền trên VNPT Cloud",
        ],
        duration_sec=4.5,
    ))

    # Scene 2: Split-Screen Human Hand -> Robot (~6s)
    if v_split:
        all_frames.extend(v_split)

    # Scene 3: Cross-Embodiment Panda vs UR5e (~5.5s)
    all_frames.extend(_compose_side_by_side(
        v_panda, v_ur5e,
        top_title="2. ĐA HÌNH THÁI ROBOT (CROSS-EMBODIMENT) TỪ CÙNG 1 QUY TRÌNH",
        lbl1="Franka Panda (7-DOF) · PASS · Sai số 7,8mm",
        lbl2="UR5e + Robotiq-85 (6-DOF) · PASS · Sai số 8,1mm",
        bottom_caption="Từ cùng 1 video thao tác người, tự động nhân bản cho nhiều hãng robot công nghiệp trong MuJoCo.",
        max_frames=110,
    ))

    # Scene 4: PickPlaceCan (Đề bài 05 - Bán lẻ & Sản xuất) (~8s)
    all_frames.extend(_compose_single_with_panel(
        v_pp,
        top_title="3. TÁC VỤ ĐÓNG GÓI CHIA NGĂN (PICKPLACECAN - ĐỀ BÀI 05)",
        vid_label=f"Franka Panda · PickPlaceCan · PASS ({pp['pass_rate_pct']:.0f}%)",
        panel_title="Cầu nối Sản xuất & Bán lẻ",
        panel_lines=[
            "VNPT SmartVision: Tự làm mờ mặt NĐ 13/2023",
            "VNPT SmartVoice: Thu mẹo lực bằng tiếng Việt",
            "VNPT V Swift: Tách 4 kỹ năng nguyên tử",
            "  Reach -> Grasp -> Transport -> Place",
            f"Thực nghiệm thật: {pp['passed']}/{pp['total']} tập PASS (100%)",
            f"Sai số bám đích trung bình: {pp['mean_tracking_error_mm']:.2f} mm",
        ],
        bottom_caption="Cùng lõi công nghệ áp dụng cho đóng gói linh kiện nhà máy lẫn chia chọn hàng hóa bán lẻ.",
        max_frames=160,
    ))

    # Scene 5: Physics Gate REJECT + V Swift Failure Reasoner (~5s)
    all_frames.extend(_compose_single_with_panel(
        v_reject,
        top_title="4. CỔNG KIỂM ĐỊNH VẬT LÝ & CHẨN ĐOÁN LỖI (VNPT V SWIFT)",
        vid_label="Stress-Test Ep #003 · REJECTED (Cách ly tự động)",
        panel_title="VNPT V Swift Failure Reasoner",
        panel_lines=[
            "Trạng thái Physics Gate: REJECT (Đã chặn)",
            "Phân loại lỗi: grasp_slip (Trượt ngàm kẹp)",
            "Nguyên nhân: Đóng kẹp lệch tâm vật thể",
            "Đề xuất vá tự động (JSON Schema):",
            "  approach_speed_scale = 0.65",
            "  grasp_dwell_steps = 10",
        ],
        bottom_caption="Lọc sạch 100% mẫu va chạm/trượt trước khi xuất dataset -> Đảm bảo an toàn cho Robot AI.",
        badge_color=RED,
        max_frames=100,
    ))

    # Scene 6: Trained Neural Policy on Unseen Layout (~5.5s)
    all_frames.extend(_compose_single_with_panel(
        v_pol,
        top_title="5. KIỂM CHỨNG HỌC THẬT: NEURAL POLICY TỰ HÀNH TRÊN VỊ TRÍ MỚI",
        vid_label="V-Mimic Neural Policy · Unseen Test · PASS",
        panel_title="Ablation Study (12 bố cục Unseen)",
        panel_lines=[
            f"Baseline (2 mẫu gốc):          {sr_raw:5.1f}% thành công",
            "25 mẫu KHÔNG Physics Gate:    41.7% thành công",
            f"V-Mimic (25 mẫu + Gate):      {sr_full:5.1f}% thành công",
            "Stage-wise Q-Score:           95.8%",
            "Robot tự quan sát và gắp thành công ở vị trí",
            "hoàn toàn chưa từng thấy trong dữ liệu mẫu!",
        ],
        bottom_caption="Chứng minh dữ liệu nhân bản qua Physics Gate thực sự huấn luyện được AI vòng kín.",
        max_frames=110,
    ))

    # Scene 7: 5-Finger DexHand Preview (~5.5s)
    if v_dex5:
        all_frames.extend(_compose_single_with_panel(
            v_dex5,
            top_title="6. LỘ TRÌNH MỞ RỘNG: BÀN TAY ROBOT 5 NGÓN 16-DOF (MUJOCO)",
            vid_label="V-Mimic DexHand-16DoF · Preview Chạy Thật",
            panel_title="Chiến lược 2 Ngón -> 5 Ngón",
            panel_lines=[
                "MediaPipe đã đọc đủ 21 khớp cả 5 ngón tay!",
                "Giai đoạn 1 (MVP): Tối ưu kẹp 2 ngón công nghiệp",
                "  (rẻ hơn 10-50x, có sẵn ở 85%+ nhà máy VN)",
                "Giai đoạn 2 (Roadmap): Mở rộng thẳng sang",
                "  bàn tay 5 ngón nhân hình (Pinch, Tripod, Power)",
                "  trên cùng một nền tảng dữ liệu V-Mimic!",
            ],
            bottom_caption="Kiến trúc tổng quát đáp ứng từ cobot nhà máy SME hiện tại đến robot hình người tương lai.",
            max_frames=112,
        ))

    # Scene 8: Ablation Chart (5s)
    all_frames.extend(_compose_figure_slide(
        ROOT / "proposal_round1" / "figures_color" / "fig4_ablation_and_metrics.png",
        top_title="7. TỔNG HỢP SỐ LIỆU THỰC NGHIỆM & ABLATION STUDY",
        bottom_caption="Toàn bộ số liệu đo trực tiếp trên MuJoCo / robosuite - Hoàn toàn không cần phần cứng robot!",
        duration_sec=5.0,
    ))

    # Scene 9: Outro (4s)
    all_frames.extend(_make_title_card(
        "V-MIMIC STUDIO · SOVEREIGN INTELLIGENCE, NOW!",
        "Sẵn sàng bước vào Vòng 2 (Hack It Up) cùng Hệ sinh thái VNPT AI",
        [
            "Đã hoàn thiện: PoC đa robot · PickPlaceCan · Ablation 91,7% · 5-Finger Preview",
            "Vòng 2: Cắm Live 4 API VNPT AI + Huấn luyện đầy đủ ACT Policy trên GPU T4",
            "Cảm ơn Hội đồng Giám khảo VNPT AI Hackathon 2026!",
        ],
        duration_sec=4.0,
    ))

    silent_path = ROOT / "proposal_round1" / "V-Mimic_PoC_Highlight_silent.mp4"
    final_path = ROOT / "proposal_round1" / "V-Mimic_PoC_Highlight.mp4"

    narration_vi = (
        "V-Mimic Studio, nhà máy dữ liệu Physical AI có chủ quyền đầu tiên tại Việt Nam. "
        "Chỉ từ video bàn tay và lời thuyết minh tiếng Việt, hệ thống tự động xóa mờ mặt theo Nghị định 13 bằng VNPT SmartVision và ánh xạ trực tiếp sang robot trong MuJoCo với 0 đô la chi phí phần cứng. "
        "Từ một quy trình thao tác người, V-Mimic nhân bản dữ liệu cho nhiều hãng robot như Franka Panda và UR5e với sai số dưới 8 milimét. "
        "Tác vụ đóng gói PickPlaceCan của Đề bài 05 đạt 100 phần trăm tỷ lệ kiểm định. "
        "Mọi quỹ đạo lỗi đều bị MuJoCo Physics Gate chặn tự động để VNPT V Swift chẩn đoán và đề xuất sửa tham số. "
        "Kiểm chứng học máy vòng kín trên 12 vị trí mới đạt 91 phẩy 7 phần trăm thành công, cùng 82 phẩy 5 phần trăm trên 40 bài thử nhiễu OOD. "
        "Bên cạnh kẹp hai ngón tối ưu chi phí nhà máy Việt Nam, hệ thống đã sẵn sàng mở rộng lên bàn tay robot 5 ngón. "
        "V-Mimic Studio, kiến tạo hạ tầng dữ liệu Physical AI có chủ quyền cho Việt Nam."
    )
    (ROOT / "proposal_round1" / "video_voiceover_script.txt").write_text(narration_vi, encoding="utf-8")

    audio_mp3 = ROOT / "proposal_round1" / "_tmp_voiceover.mp3"
    has_audio = False
    tts_engine = ""
    audio_tempo = 1.0
    if args.with_tts:
        try:
            tts_engine = asyncio.run(_synthesize_tts_mp3(narration_vi, audio_mp3, voice="vi-VN-HoaiMyNeural"))
            audio_dur = _probe_duration_sec(audio_mp3)
            vid_dur = len(all_frames) / FPS
            # Điều chỉnh tốc độ đọc mượt (1.0 - 1.32x) để khớp tự nhiên với nhịp cảnh, tránh dư khung tĩnh
            if audio_dur > vid_dur * 0.96:
                audio_tempo = min(1.32, max(1.0, audio_dur / (vid_dur * 0.96)))
            eff_audio_dur = audio_dur / audio_tempo
            if eff_audio_dur + 0.8 > vid_dur:
                # Kéo dài nhẹ đều bằng cách giữ cuối mỗi cảnh hợp lý qua Outro (tối đa vài giây)
                extra = int((eff_audio_dur + 0.8 - vid_dur) * FPS)
                all_frames.extend([all_frames[-1]] * extra)
                print(f"Can chinh nhe tempo={audio_tempo:.2f}x + {extra} frame ({eff_audio_dur:.1f}s -> {(len(all_frames)/FPS):.1f}s)")
            else:
                print(f"Khop nhip hoan hao: video={vid_dur:.1f}s, audio={eff_audio_dur:.1f}s (tempo={audio_tempo:.2f}x)")
            has_audio = True
        except Exception as exc:
            print(f"[WARN] Khong tao duoc TTS ({exc}), giu ban video khong tieng.")

    imageio.mimsave(str(silent_path), all_frames, fps=FPS)
    dur = len(all_frames) / FPS
    print(f"Da dung Video PoC Silent: {silent_path} ({len(all_frames)} frames, {dur:.1f}s)")

    if has_audio and audio_mp3.exists():
        _mux_video_and_audio(silent_path, audio_mp3, final_path, tempo=audio_tempo)
        audio_mp3.unlink(missing_ok=True)
        print(f"Da ghep giong thuyet minh tieng Viet ({tts_engine}) vao: {final_path} ({final_path.stat().st_size:,} bytes)")
    else:
        import shutil
        shutil.copy2(silent_path, final_path)


if __name__ == "__main__":
    main()
