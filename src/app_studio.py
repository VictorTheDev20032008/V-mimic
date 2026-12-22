"""
V-Mimic Studio — Interactive Sovereign Physical AI Web Studio (v2.2: Auto-Extract & DroidCam iPhone)
----------------------------------------------------------------------------------------------------
Giao diện Web Studio trực quan cho Non-Tech Lead, Ban Giám Khảo & Kỹ sư vận hành:
  - Tab 1: Quăng Video (MP4/MOV) vào TỰ ĐỘNG trích xuất dữ liệu 21 khớp tay + 5 ngón + lệnh Robot MuJoCo
           & Kết nối trực tiếp DroidCam trên iPhone (Wi-Fi không dây hoặc USB Virtual Camera) + NĐ 13 Auto-Blur
  - Tab 2: Phân rã kỹ năng & Duyệt Human-in-the-Loop (VNPT V Swift 120B Multimodal · Chỉnh sửa nhãn VLA & trần lực)
  - Tab 3: Nhà máy Mô phỏng Đa Robot & Physics Gate (Cross-Embodiment Panda + UR5e trong MuJoCo · V Swift Failure Reasoner)
  - Tab 4: Xuất LeRobotDataset v2.1 & Báo cáo QA Kinh tế (VNPT V Flash · Tải gói ZIP nạp thẳng Google Colab train ACT Policy)

Chạy bằng lệnh:
    .\.venv\Scripts\streamlit.exe run src\app_studio.py
"""

from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT_DIR = Path(__file__).resolve().parent.parent
SRC_DIR = Path(__file__).resolve().parent
OUTPUT_ROOT = ROOT_DIR / "outputs" / "studio_run"


def _load_mod(filename: str, name: str):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, SRC_DIR / filename)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


vnpt_mod = _load_mod("01_privacy_and_vnpt_adapter.py", "vnpt_adapter_ui")
mult_mod = _load_mod("03_synthetic_multiplier.py", "mult_ui")
exp_mod = _load_mod("04_export_lerobot.py", "exp_ui")
cap_mod = _load_mod("06_human_to_robot_splitscreen.py", "capture_ui")


st.set_page_config(
    page_title="V-Mimic Studio · Sovereign Physical AI Data Factory",
    page_icon="🤖",
    layout="wide",
)

st.markdown(
    """
    <style>
      .badge-sovereign {
        display: inline-block;
        padding: 4px 12px;
        border-radius: 999px;
        background: #0d3b2e;
        color: #5ef2b6;
        border: 1px solid #1f8a65;
        font-size: 0.82rem;
        font-weight: 600;
        margin-right: 6px;
      }
      .badge-vnpt {
        display: inline-block;
        padding: 4px 12px;
        border-radius: 999px;
        background: #0c2c52;
        color: #79b8ff;
        border: 1px solid #2266b8;
        font-size: 0.82rem;
        font-weight: 600;
        margin-right: 6px;
      }
      .badge-cam {
        display: inline-block;
        padding: 4px 12px;
        border-radius: 999px;
        background: #3b1d5a;
        color: #e9d5ff;
        border: 1px solid #8b5cf6;
        font-size: 0.82rem;
        font-weight: 600;
      }
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("🤖 V-Mimic Studio — Sovereign Physical AI Data Factory")
st.markdown(
    '<span class="badge-sovereign">🛡️ NĐ 13/2023 PRIVACY SHIELD</span>'
    '<span class="badge-vnpt">⚡ VNPT AI (SmartVision · SmartVoice · V Swift · V Flash)</span>'
    '<span class="badge-cam">📱 DRAG-DROP VIDEO & DROIDCAM IPHONE READY</span>',
    unsafe_allow_html=True,
)
st.caption(
    "Quăng video quay tay vào hoặc kết nối trực tiếp DroidCam trên iPhone -> Tự động ẩn danh mặt NĐ 13, "
    "trích xuất 21 khớp tay + 5 ngón, ánh xạ sang robot MuJoCo và xuất gói dữ liệu huấn luyện chuẩn LeRobot v2.1."
)

# Sidebar Configuration
with st.sidebar:
    st.header("⚙️ Cấu hình Phiên Làm Việc")
    task_choice = st.selectbox(
        "Tác vụ mục tiêu (robosuite / MuJoCo)",
        options=["Lift", "PickPlaceCan", "NutAssemblyRound"],
        index=0,
        help="Lift: Gắp nâng linh kiện (tỷ lệ thành công cao nhất cho demo nhanh) | "
             "PickPlaceCan: Đóng gói chia ngăn bán lẻ/sản xuất | "
             "NutAssemblyRound: Lắp chốt định vị chính xác",
    )
    robots_choice = st.multiselect(
        "Hình thái Robot đích (Cross-Embodiment)",
        options=["Panda", "UR5e", "IIWA"],
        default=["Panda", "UR5e"],
    )
    n_episodes = st.slider("Số quỹ đạo nhân bản mỗi robot", min_value=2, max_value=20, value=4, step=1)
    st.divider()
    adapter = vnpt_mod.VNPTAIAdapter()
    st.info(
        f"**Trạng thái VNPT AI Gateway:**\n"
        f"{'🟢 LIVE API (BTC Key)' if adapter.live_mode else '🟡 DEMO/SCHEMA READY (đổi VNPT_DEMO_MODE=false trong .env khi có Key BTC)'}"
    )

# Initialize session state
if "manifest" not in st.session_state:
    default_manifest = ROOT_DIR / "outputs" / "synthetic_run" / "manifest.json"
    if default_manifest.exists():
        st.session_state["manifest"] = json.loads(default_manifest.read_text(encoding="utf-8"))
        st.session_state["run_dir"] = str(default_manifest.parent)
    else:
        st.session_state["manifest"] = None
        st.session_state["run_dir"] = str(OUTPUT_ROOT)


def _run_full_extraction_ui(
    source: int | str | Path,
    rotate_deg: int,
    mirror: bool,
    max_seconds: float,
    pinch_thresh: float,
    voice_note: str,
    run_full_factory: bool,
) -> None:
    """Thực thi trọn quy trình tự trích xuất dữ liệu từ Video / DroidCam iPhone / Webcam kèm hiển thị tiến độ trực tiếp."""
    extract_dir = OUTPUT_ROOT / "live_extracted"
    prog_bar = st.progress(0.0, text="Đang khởi động MediaPipe 21 khớp & phòng mô phỏng MuJoCo...")
    live_preview = st.empty()

    def _on_progress(frac: float, frame_rgb, msg: str) -> None:
        prog_bar.progress(min(1.0, max(0.0, frac)), text=msg)
        if frame_rgb is not None:
            live_preview.image(frame_rgb, caption=msg, use_container_width=True)

    primary_robot = robots_choice[0] if robots_choice else "Panda"
    sim_task = task_choice if task_choice in ("Lift", "PickPlaceCan") else "Lift"

    summary = cap_mod.extract_and_retarget_from_source(
        source=source,
        output_dir=extract_dir,
        task=sim_task,
        robot=primary_robot,
        max_seconds=max_seconds,
        rotate_deg=rotate_deg,
        mirror=mirror,
        pinch_threshold=pinch_thresh,
        show_cv_window=False,
        progress_callback=_on_progress,
    )
    prog_bar.progress(1.0, text="✅ Hoàn tất trích xuất 21 khớp tay + NĐ 13 + Ánh xạ Robot MuJoCo!")
    live_preview.empty()
    st.session_state["extracted_result"] = summary

    # Đồng bộ luôn VNPT SmartVoice & V Swift Subtasks
    transcript = adapter.transcribe_think_aloud(task_choice, voice_note or None)
    seg = adapter.segment_subtasks_v_swift(task_choice, transcript)
    st.session_state["transcript"] = transcript.model_dump()
    st.session_state["segmentation"] = seg.model_dump()

    if run_full_factory:
        target_robots = robots_choice or ["Panda"]
        with st.spinner(
            f"Đang tự động nhân bản đa robot ({', '.join(target_robots)}) + lọc Physics Gate + đóng gói LeRobotDataset v2.1..."
        ):
            manifest = mult_mod.run_synthetic_multiplication(
                task=task_choice,
                robots=target_robots,
                n_episodes_per_robot=n_episodes,
                output_dir=OUTPUT_ROOT,
            )
            st.session_state["manifest"] = manifest
            st.session_state["run_dir"] = str(OUTPUT_ROOT)
            exp_summary = exp_mod.export_to_lerobot_v21(
                OUTPUT_ROOT,
                OUTPUT_ROOT / f"lerobot_export_{target_robots[0]}",
                robot_filter=target_robots[0],
                make_zip=True,
            )
            st.session_state["export_summary"] = exp_summary


def _render_extracted_results() -> None:
    """Hiển thị toàn bộ kết quả tự trích xuất: KPI, Video chia đôi màn hình, Biểu đồ 21 khớp/5 ngón, Bảng CSV & Nút tải."""
    res = st.session_state.get("extracted_result")
    if not res:
        return

    st.divider()
    st.subheader(f"📊 Kết Quả Tự Động Trích Xuất Dữ Liệu — Nguồn: `{res['source']}`")

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Tổng khung hình trích xuất", f"{res['total_frames']} ({res['duration_sec']}s)")
    k2.metric("Tỷ lệ nhận diện 21 khớp tay", f"{res['hand_detection_rate_pct']}%")
    k3.metric("Số thao tác Kẹp/Gắp phát hiện", res["grasp_events_detected"])
    k4.metric("Khuôn mặt đã ẩn danh (NĐ 13)", res["privacy_nd13_faces_blurred_total"])

    vid_p = Path(res["outputs"]["splitscreen_video"])
    csv_p = Path(res["outputs"]["csv_data"])
    json_p = Path(res["outputs"]["json_data"])
    npz_p = Path(res["outputs"]["npz_episode"])

    v_col, c_col = st.columns([1.25, 1.0])
    with v_col:
        st.markdown("**🎬 Video Chia Đôi Màn Hình (Tay bạn + 21 khớp NĐ 13 | Robot MuJoCo làm theo)**")
        if vid_p.exists():
            st.video(str(vid_p))
    with c_col:
        df_tel = pd.DataFrame(res["frames_telemetry"])
        st.markdown("**📈 Quỹ đạo cổ tay 3D & Độ mở kẹp (MediaPipe EMA)**")
        if not df_tel.empty:
            st.line_chart(df_tel[["wrist_x", "wrist_y", "pinch_dist"]], height=200)
            st.markdown("**🖐️ Độ gập độc lập 5 ngón tay (Sẵn sàng cho 5-Finger DexHand)**")
            st.line_chart(df_tel[["thumb_curl", "index_curl", "middle_curl", "ring_curl", "pinky_curl"]], height=180)

    with st.expander("📋 Xem bảng dữ liệu số đã trích xuất từng khung hình (CSV / Telemetry)", expanded=False):
        st.dataframe(pd.DataFrame(res["frames_telemetry"]), use_container_width=True)

    d1, d2, d3, d4 = st.columns(4)
    if csv_p.exists():
        d1.download_button("⬇️ Tải CSV Quỹ Đạo (.csv)", csv_p.read_bytes(), file_name="v_mimic_extracted_hand.csv", mime="text/csv")
    if json_p.exists():
        d2.download_button("⬇️ Tải JSON 21 Khớp + NĐ 13", json_p.read_bytes(), file_name="v_mimic_extracted_21joints.json", mime="application/json")
    if npz_p.exists():
        d3.download_button("⬇️ Tải Episode Robot (.npz)", npz_p.read_bytes(), file_name="v_mimic_robot_episode.npz", mime="application/octet-stream")
    if vid_p.exists():
        d4.download_button("⬇️ Tải Video Split-Screen (.mp4)", vid_p.read_bytes(), file_name="v_mimic_splitscreen.mp4", mime="video/mp4")

    exp_s = st.session_state.get("export_summary")
    if exp_s and exp_s.get("zip_path") and Path(exp_s["zip_path"]).exists():
        zp = Path(exp_s["zip_path"])
        st.success(
            "✅ Đã đồng bộ tự động cả **Tab 2 (Subtasks)**, **Tab 3 (Nhân bản đa robot + Physics Gate)** "
            "và **Tab 4 (Gói chuẩn Hugging Face LeRobotDataset v2.1)**!"
        )
        st.download_button(
            "📦 Tải Ngay Gói Huấn Luyện LeRobotDataset v2.1 (.zip)",
            zp.read_bytes(),
            file_name=zp.name,
            mime="application/zip",
            type="primary",
        )


tab1, tab2, tab3, tab4 = st.tabs([
    "1️⃣ Quăng Video & DroidCam iPhone (Tự Trích Xuất)",
    "2️⃣ Phân rã Kỹ năng & HITL (V Swift)",
    "3️⃣ Mô phỏng Đa Robot & Physics Gate",
    "4️⃣ Xuất LeRobotDataset & Báo cáo QA",
])

# ---------------------------------------------------------------------------
# TAB 1: Drag-Drop Video Auto-Extract + DroidCam iPhone + Webcam + Think-Aloud
# ---------------------------------------------------------------------------
with tab1:
    col_l, col_r = st.columns([1.35, 0.95])

    with col_r:
        st.subheader("🎙️ Lời Thuyết Minh Tiếng Việt (Think-Aloud)")
        custom_voice = st.text_area(
            "Mô tả mẹo thao tác bằng tiếng Việt (VNPT SmartVoice + V Swift sẽ tách kỹ năng & trần lực an toàn):",
            value="",
            height=115,
            placeholder="VD: Cầm sát thân linh kiện, bóp kẹp nhẹ vừa đủ lực tránh móp vỏ, nâng qua vách rồi đặt chậm vào ô đích...",
        )
        st.subheader("🎛️ Tùy chỉnh trích xuất")
        max_sec = st.slider("Thời lượng tối đa trích xuất / ghi hình (giây)", min_value=5, max_value=30, value=12, step=1)
        rot_label = st.selectbox(
            "Xoay khung hình (nếu video dọc iPhone bị ngang)",
            options=["0° (Giữ nguyên)", "90° (Xoay phải)", "180° (Lật ngược)", "270° (Xoay trái)"],
            index=0,
        )
        rotate_deg = int(rot_label.split("°")[0])
        pinch_thresh = st.slider(
            "Độ nhạy đóng kẹp (khoảng cách ngón cái - ngón trỏ)",
            min_value=0.03,
            max_value=0.12,
            value=0.065,
            step=0.005,
        )
        run_full_factory = st.checkbox(
            "🚀 Tự động chạy trọn chuỗi (Nhân bản đa robot + Physics Gate + Xuất LeRobot .ZIP luôn)",
            value=True,
        )
        if st.button("Chỉ phân tích Lời nói bằng VNPT V Swift"):
            transcript = adapter.transcribe_think_aloud(task_choice, custom_voice or None)
            seg = adapter.segment_subtasks_v_swift(task_choice, transcript)
            st.session_state["transcript"] = transcript.model_dump()
            st.session_state["segmentation"] = seg.model_dump()
            st.success("Đã cập nhật Transcript & Subtasks sang Tab 2!")

        if "transcript" in st.session_state:
            with st.expander("Xem Transcript (VNPT SmartVoice)", expanded=False):
                st.write(st.session_state["transcript"]["full_text_vi"])
                st.dataframe(pd.DataFrame(st.session_state["transcript"]["segments"]), use_container_width=True)

    with col_l:
        st.subheader("🎥 Chọn Nguồn Dữ Liệu Thao Tác Tay Người (0 USD Phần Cứng)")
        input_mode = st.radio(
            "Chọn cách đưa chuyển động bàn tay vào V-Mimic:",
            options=[
                "📁 Quăng Video vào tự trích xuất (MP4 / MOV / AVI)",
                "📱 Kết nối DroidCam trên iPhone (Wi-Fi / USB)",
                "💻 Ghi trực tiếp từ Webcam Laptop",
            ],
            horizontal=False,
        )

        # ----- MODE A: DRAG & DROP VIDEO AUTO EXTRACTION -----
        if input_mode.startswith("📁"):
            uploaded_video = st.file_uploader(
                "Kéo thả hoặc chọn video quay bàn tay bằng iPhone / điện thoại (hỗ trợ .mp4, .mov, .avi, .mkv):",
                type=["mp4", "mov", "avi", "mkv", "webm"],
            )
            if uploaded_video is not None:
                st.caption(f"Đã nạp tệp: **`{uploaded_video.name}`** ({uploaded_video.size / 1024:.1f} KB)")
                if st.button("⚡ Tự Động Trích Xuất Dữ Liệu & Ánh Xạ Sang Robot Ngay", type="primary"):
                    suffix = Path(uploaded_video.name).suffix or ".mp4"
                    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp_in:
                        tmp_in.write(uploaded_video.getvalue())
                        in_path = Path(tmp_in.name)
                    try:
                        _run_full_extraction_ui(
                            source=in_path,
                            rotate_deg=rotate_deg,
                            mirror=False,
                            max_seconds=float(max_sec),
                            pinch_thresh=pinch_thresh,
                            voice_note=custom_voice,
                            run_full_factory=run_full_factory,
                        )
                    except Exception as exc:
                        st.error(f"Lỗi khi xử lý video: {exc}")
            else:
                st.info(
                    "💡 **Cách dùng cực dễ:** Quay 1 đoạn clip ngắn 5–15 giây cảnh bàn tay bạn nhặt/thả 1 đồ vật "
                    "bằng iPhone -> Kéo thả file `.mov` / `.mp4` vào ô trên -> Bấm nút **Tự Động Trích Xuất**!"
                )

        # ----- MODE B: DROIDCAM ON IPHONE (WI-FI OR USB VIRTUAL CAM) -----
        elif input_mode.startswith("📱"):
            with st.expander("📖 Hướng dẫn kết nối DroidCam trên iPhone trong 30 giây", expanded=True):
                st.markdown(
                    """
                    **Cách 1 — Qua Wi-Fi (Nhanh nhất, KHÔNG cần cài gì lên máy tính):**
                    1. Tải app **DroidCam Webcam & OBS Camera** trên App Store của iPhone.
                    2. Đảm bảo iPhone và máy tính đang bắt **cùng 1 mạng Wi-Fi** (hoặc phát Hotspot từ iPhone sang Laptop).
                    3. Mở app DroidCam trên iPhone -> nhìn dòng **Wi-Fi IP** (ví dụ `192.168.1.15`, cổng `4747`) rồi gõ thẳng vào ô bên dưới!

                    **Cách 2 — Qua Cáp USB Lightning/USB-C (Độ trễ gần bằng 0):**
                    1. Cài **DroidCam Client** trên Windows + cắm cáp nối iPhone với Laptop -> mở DroidCam kết nối USB.
                    2. Chọn mục **USB / Virtual Camera** bên dưới -> bấm **Quét Camera hệ thống** -> chọn `Camera 1` (hoặc `Camera 2`).
                    """
                )

            dc_type = st.radio(
                "Kiểu kết nối DroidCam iPhone:",
                options=["🌐 Wi-Fi IP trực tiếp (HTTP MJPEG)", "🔌 Cáp USB / DroidCam Client Virtual Camera"],
                horizontal=True,
            )

            dc_source: int | str | None = None
            if dc_type.startswith("🌐"):
                dc_ip = st.text_input(
                    "Nhập Wi-Fi IP hoặc URL từ app DroidCam trên iPhone:",
                    value=st.session_state.get("last_droidcam_ip", "192.168.1.15:4747"),
                    help="Bạn chỉ cần gõ IP (vd: 192.168.1.15) hoặc IP:port (192.168.1.15:4747) hoặc đủ link http://.../video — hệ thống tự thử /video và /mjpegfeed!",
                )
                st.session_state["last_droidcam_ip"] = dc_ip
                if dc_ip.strip():
                    cands = cap_mod.normalize_droidcam_candidates(dc_ip)
                    st.caption(f"URL sẽ kết nối tự động: `{cands[0]}` (dự phòng: `{cands[-1]}`)")
                    dc_source = dc_ip.strip()
            else:
                if st.button("🔍 Quét Camera hệ thống (Tìm DroidCam USB)"):
                    with st.spinner("Đang quét các cổng camera trên Windows..."):
                        st.session_state["probed_cams"] = cap_mod.probe_local_cameras(max_index=5)
                cams = st.session_state.get("probed_cams", [])
                if cams:
                    cam_labels = [c["label"] for c in cams]
                    chosen_lbl = st.selectbox("Chọn thiết bị Camera (DroidCam thường là Camera 1 hoặc 2):", cam_labels)
                    chosen_idx = cams[cam_labels.index(chosen_lbl)]["index"]
                    dc_source = int(chosen_idx)
                else:
                    dc_source = int(st.number_input("Hoặc nhập tay chỉ số Camera (DroidCam thường là 1 hoặc 2):", min_value=0, max_value=8, value=1))

            b_test, b_rec = st.columns(2)
            if b_test.button("📸 Test Kết Nối DroidCam (Xem thử 1 ảnh)") and dc_source is not None:
                with st.spinner("Đang kết nối tới DroidCam iPhone & kiểm tra nhận diện bàn tay..."):
                    try:
                        snap = cap_mod.test_camera_or_droidcam_frame(dc_source, rotate_deg=rotate_deg, mirror=False)
                        st.success(f"Kết nối thành công tới `{snap['resolved_source']}`!")
                        st.image(snap["preview_rgb"], caption=f"Khung hình trực tiếp từ iPhone (Ẩn danh NĐ 13: {snap['faces_masked']} mặt)", use_container_width=True)
                        if snap["hand_detected"]:
                            st.info(f"🖐️ Đã bắt được 21 khớp tay! Khoảng cách kẹp: `{snap['pinch_dist']}` | 5 ngón: `{snap['five_finger_curls']}`")
                        else:
                            st.warning("Kết nối hình ảnh OK nhưng chưa thấy bàn tay trong khung hình — hãy đưa tay vào giữa camera iPhone rồi thử lại!")
                    except Exception as exc:
                        st.error(str(exc))

            if b_rec.button("🔴 Ghi từ DroidCam iPhone & Tự Trích Xuất", type="primary") and dc_source is not None:
                try:
                    _run_full_extraction_ui(
                        source=dc_source,
                        rotate_deg=rotate_deg,
                        mirror=False,
                        max_seconds=float(max_sec),
                        pinch_thresh=pinch_thresh,
                        voice_note=custom_voice,
                        run_full_factory=run_full_factory,
                    )
                except Exception as exc:
                    st.error(str(exc))

        # ----- MODE C: LAPTOP WEBCAM -----
        else:
            cam_idx = int(st.number_input("Chỉ số Webcam Laptop (mặc định là 0):", min_value=0, max_value=5, value=0))
            w_test, w_rec = st.columns(2)
            if w_test.button("📸 Kiểm tra Webcam Laptop"):
                try:
                    snap = cap_mod.test_camera_or_droidcam_frame(cam_idx, rotate_deg=rotate_deg, mirror=True)
                    st.success(f"Mở thành công `{snap['resolved_source']}`!")
                    st.image(snap["preview_rgb"], caption="Khung hình Webcam (NĐ 13 Auto-Blur + 21 khớp)", use_container_width=True)
                except Exception as exc:
                    st.error(str(exc))
            if w_rec.button("🔴 Quay Webcam & Tự Trích Xuất Dữ Liệu", type="primary"):
                try:
                    _run_full_extraction_ui(
                        source=cam_idx,
                        rotate_deg=rotate_deg,
                        mirror=True,
                        max_seconds=float(max_sec),
                        pinch_thresh=pinch_thresh,
                        voice_note=custom_voice,
                        run_full_factory=run_full_factory,
                    )
                except Exception as exc:
                    st.error(str(exc))

    # Hiển thị bảng & biểu đồ kết quả tự trích xuất ngay phía dưới Tab 1
    _render_extracted_results()

# ---------------------------------------------------------------------------
# TAB 2: Subtask Segmentation + Human-in-the-Loop (HITL)
# ---------------------------------------------------------------------------
with tab2:
    st.subheader("🧠 Phân rã Kỹ năng Nguyên tử & Duyệt Human-in-the-Loop (Chống Hallucination)")
    seg_data = st.session_state.get("segmentation")
    if seg_data is None and st.session_state.get("manifest"):
        seg_data = st.session_state["manifest"].get("subtask_segmentation")
    if seg_data is None:
        t_tmp = adapter.transcribe_think_aloud(task_choice)
        seg_data = adapter.segment_subtasks_v_swift(task_choice, t_tmp).model_dump()
        st.session_state["segmentation"] = seg_data

    st.caption(f"Nguồn sinh nhãn: `{seg_data.get('provider', 'VNPT V Swift')}` — Kỹ sư có thể chỉnh sửa trực tiếp nhãn song ngữ & giới hạn lực trước khi nhân bản.")
    df_sub = pd.DataFrame(seg_data["subtasks"])
    edited_df = st.data_editor(
        df_sub,
        num_rows="dynamic",
        use_container_width=True,
        column_config={
            "verified_by_human": st.column_config.CheckboxColumn("Kỹ sư đã duyệt (HITL)"),
            "compliance_force_limit_n": st.column_config.NumberColumn("Trần lực an toàn (N)", min_value=1.0, max_value=60.0),
        },
    )
    if st.button("✅ Xác nhận duyệt nhãn (HITL Sign-off)"):
        edited_df["verified_by_human"] = True
        seg_data["subtasks"] = edited_df.to_dict(orient="records")
        st.session_state["segmentation"] = seg_data
        st.success("Đã lưu phê duyệt Human-in-the-Loop! Nhãn và giới hạn lực đã sẵn sàng đồng bộ xuống MuJoCo.")

# ---------------------------------------------------------------------------
# TAB 3: Multi-Robot Simulation + Physics Verification Gate + Failure Reasoner
# ---------------------------------------------------------------------------
with tab3:
    st.subheader("🏭 Nhà Máy Nhân Bản Dữ Liệu Vật Lý (Cross-Embodiment MuJoCo + Physics Gate)")
    if st.button("🚀 Chạy Nhân Bản Đa Robot & Kiểm Định Vật Lý Ngay", type="primary"):
        if not robots_choice:
            st.error("Hãy chọn ít nhất 1 loại robot ở thanh bên trái!")
        else:
            with st.spinner(
                f"Đang chạy mô phỏng MuJoCo ({task_choice}) cho {robots_choice} "
                f"({n_episodes} tập/robot) + lọc Physics Gate..."
            ):
                manifest = mult_mod.run_synthetic_multiplication(
                    task=task_choice,
                    robots=robots_choice,
                    n_episodes_per_robot=n_episodes,
                    output_dir=OUTPUT_ROOT,
                )
                st.session_state["manifest"] = manifest
                st.session_state["run_dir"] = str(OUTPUT_ROOT)
            st.success("Hoàn tất nhân bản dữ liệu & kiểm định vật lý!")

    manifest = st.session_state.get("manifest")
    if manifest:
        qa = manifest["qa_report"]
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Tổng quỹ đạo sinh ra", qa["total_generated"])
        m2.metric("Đạt Physics Gate (PASS)", qa["passed_physics_gate"], delta=f"{qa['physical_validity_rate_pct']}%")
        m3.metric("Đã cách ly lỗi (REJECT)", qa["rejected_physics_gate"])
        m4.metric("Tiết kiệm chi phí Teleop", f"${qa['estimated_teleop_cost_saved_usd']}")

        st.markdown("#### 📋 Bảng Kiểm Toán Từng Quỹ Đạo (Cross-Embodiment Audit)")
        df_eps = pd.DataFrame(manifest["episodes"])
        st.dataframe(
            df_eps[
                ["episode_id", "robot", "task", "status", "n_steps", "mean_tracking_error_mm", "peak_contact_force_n", "reject_reason"]
            ],
            use_container_width=True,
        )

        run_dir = Path(st.session_state["run_dir"])
        vids = [ep for ep in manifest["episodes"] if ep.get("video_file") and (run_dir / ep["video_file"]).exists()]
        if vids:
            st.markdown("#### 🎬 Trình Chiếu Video Mô Phỏng (So Sánh Đa Robot & Mẫu Lỗi)")
            cols = st.columns(min(3, len(vids)))
            for idx, ep in enumerate(vids[:3]):
                with cols[idx]:
                    badge = "✅ PASS" if ep["status"] == "PASS" else "❌ REJECT"
                    st.markdown(f"**Ep #{ep['episode_id']} · `{ep['robot']}` · {badge}**")
                    st.video(str(run_dir / ep["video_file"]))

        diags = manifest.get("failure_diagnoses", [])
        if diags:
            st.markdown("#### 🔍 VNPT `V Swift` Failure Reasoner — Chẩn Đoán Tự Động Các Mẫu Bị Loại")
            for d in diags:
                with st.expander(f"Episode #{d['episode_id']} · Lỗi: `{d['failure_category']}`"):
                    st.write(f"**Nguyên nhân gốc:** {d['root_cause_vi']}")
                    st.write(f"**Đề xuất hiệu chỉnh tự động:** {d['recommended_fix_vi']}")
                    st.json(d["suggested_param_patch"])
    else:
        st.warning("Chưa có phiên chạy nào. Nhấn nút **🚀 Chạy Nhân Bản Đa Robot** ở trên hoặc quăng Video ở Tab 1!")

# ---------------------------------------------------------------------------
# TAB 4: Export Hugging Face LeRobotDataset v2.1 + V Flash QA Report
# ---------------------------------------------------------------------------
with tab4:
    st.subheader("📦 Đóng Gói Chuẩn Hugging Face `LeRobotDataset v2.1` & Báo Cáo `VNPT V Flash`")
    manifest = st.session_state.get("manifest")
    if manifest:
        qa = manifest["qa_report"]
        st.success(f"🛡️ {qa['sovereign_compliance_badge']}")
        st.info(qa["executive_summary_vi"])

        avail_robots = sorted({ep["robot"] for ep in manifest["episodes"] if ep["status"] == "PASS"})
        export_robot = st.selectbox(
            "Chọn hình thái robot để xuất gói dữ liệu huấn luyện (nên lọc 1 robot đồng nhất khi train ACT):",
            options=["Tất cả (Multi-Embodiment)"] + avail_robots,
        )
        if st.button("📦 Xuất Chuẩn LeRobotDataset v2.1 (.ZIP)", type="primary"):
            r_filter = None if export_robot.startswith("Tất cả") else export_robot
            lerobot_out = Path(st.session_state["run_dir"]) / f"lerobot_export_{r_filter or 'all'}"
            with st.spinner("Đang chuyển đổi Parquet + MP4 + Metadata chuẩn LeRobot v2.1..."):
                summary = exp_mod.export_to_lerobot_v21(
                    st.session_state["run_dir"], lerobot_out, robot_filter=r_filter, make_zip=True
                )
            st.session_state["export_summary"] = summary
            st.success("Xuất gói LeRobotDataset v2.1 thành công! Sẵn sàng nạp lên Google Colab (`src/colab_train_act.ipynb`).")

        if "export_summary" in st.session_state:
            s = st.session_state["export_summary"]
            st.json(s)
            zip_p = Path(s["zip_path"]) if s.get("zip_path") else None
            if zip_p and zip_p.exists():
                st.download_button(
                    label="⬇️ Tải về gói LeRobotDataset.zip",
                    data=zip_p.read_bytes(),
                    file_name=zip_p.name,
                    mime="application/zip",
                )
    else:
        st.info("Hãy quăng Video ở Tab 1 hoặc chạy mô phỏng ở Tab 3 trước khi xuất bộ dữ liệu chuẩn LeRobot.")
