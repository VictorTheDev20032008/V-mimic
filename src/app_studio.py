"""
V-Mimic Studio — Module 05: Interactive Sovereign Physical AI Web Studio (MVP Vòng 2)
-------------------------------------------------------------------------------------
Giao diện Web Studio cho Ban Giám Khảo & Kỹ sư vận hành:
  - Tab 1: Thu thập & Ẩn danh dữ liệu (Upload Video MP4 / Chế độ mẫu 1-click · VNPT SmartVision Auto-Blur NĐ 13 · VNPT SmartVoice Think-Aloud)
  - Tab 2: Phân rã kỹ năng & Duyệt Human-in-the-Loop (VNPT V Swift 120B Multimodal · Chỉnh sửa nhãn VLA & giới hạn lực)
  - Tab 3: Nhà máy Mô phỏng Đa Robot & Physics Gate (Cross-Embodiment Panda + UR5e trong MuJoCo · Xem Video Pass/Reject + V Swift Failure Reasoner)
  - Tab 4: Xuất LeRobotDataset v2.1 & Báo cáo QA Kinh tế (VNPT V Flash · Tải gói ZIP nạp thẳng Google Colab train ACT Policy)

Chạy bằng lệnh:
    .\.venv\Scripts\streamlit.exe run src\app_studio.py
"""

from __future__ import annotations

import importlib.util
import json
import tempfile
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT_DIR = Path(__file__).resolve().parent.parent
SRC_DIR = Path(__file__).resolve().parent
OUTPUT_ROOT = ROOT_DIR / "outputs" / "studio_run"


import sys


def _load_mod(filename: str, name: str):
    spec = importlib.util.spec_from_file_location(name, SRC_DIR / filename)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


vnpt_mod = _load_mod("01_privacy_and_vnpt_adapter.py", "vnpt_adapter_ui")
mult_mod = _load_mod("03_synthetic_multiplier.py", "mult_ui")
exp_mod = _load_mod("04_export_lerobot.py", "exp_ui")


st.set_page_config(
    page_title="V-Mimic Studio · Sovereign Physical AI Data Factory",
    page_icon="🤖",
    layout="wide",
)

# Custom clean industrial dark-accent header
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
      }
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("🤖 V-Mimic Studio — Sovereign Physical AI Data Factory")
st.markdown(
    '<span class="badge-sovereign">🛡️ NĐ 13/2023 PRIVACY SHIELD</span>'
    '<span class="badge-vnpt">⚡ POWERED BY VNPT AI (SmartVision · SmartVoice · V Swift · V Flash)</span>',
    unsafe_allow_html=True,
)
st.caption(
    "Biến chuyển động thao tác tự nhiên & tri thức tiếng Việt của con người thành dữ liệu huấn luyện "
    "Robot AI đã kiểm định vật lý chuẩn LeRobot — 0 chi phí phần cứng, 100% chủ quyền tại Việt Nam."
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
        f"{'🟢 LIVE API' if adapter.live_mode else '🟡 DEMO/SCHEMA READY (chờ gắn API Key BTC)'}"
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

tab1, tab2, tab3, tab4 = st.tabs([
    "1️⃣ Thu thập & Ẩn danh (NĐ 13)",
    "2️⃣ Phân rã Kỹ năng & HITL (V Swift)",
    "3️⃣ Mô phỏng Đa Robot & Physics Gate",
    "4️⃣ Xuất LeRobotDataset & Báo cáo QA",
])

# ---------------------------------------------------------------------------
# TAB 1: Privacy Shield + Think-Aloud Voice Capture
# ---------------------------------------------------------------------------
with tab1:
    col_l, col_r = st.columns([1.2, 1.0])
    with col_l:
        st.subheader("🎥 Đầu vào Video Thao tác Người (Camera AI / Smartphone)")
        uploaded_video = st.file_uploader(
            "Tải lên video thao tác bàn tay (MP4/MOV) hoặc dùng bộ dữ liệu mẫu 1-click ở Tab 3",
            type=["mp4", "mov", "avi"],
        )
        if uploaded_video is not None:
            with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as tmp_in:
                tmp_in.write(uploaded_video.read())
                in_path = Path(tmp_in.name)
            masked_path = OUTPUT_ROOT / "masked_input.mp4"
            with st.spinner("Đang chạy VNPT SmartVision Privacy Shield (ẩn danh khuôn mặt NĐ 13/2023)..."):
                privacy_report = vnpt_mod.anonymize_video_decree13(in_path, masked_path)
            st.success("Hoàn tất ẩn danh video theo Nghị định 13/2023/NĐ-CP!")
            st.json(privacy_report.model_dump())
            if masked_path.exists():
                st.video(str(masked_path))
        else:
            st.info(
                "💡 **Mẹo Demo nhanh:** Bạn có thể tải video quay bàn tay bằng điện thoại tại đây để chạy "
                "làm mờ khuôn mặt thực tế, HOẶC chuyển thẳng sang Tab 3 bấm **Chạy Nhà Máy Dữ Liệu** với 1 click!"
            )

    with col_r:
        st.subheader("🎙️ VNPT SmartVoice — Think-Aloud Tiếng Việt")
        custom_voice = st.text_area(
            "Lời thuyết minh tri thức ngầm của công nhân lành nghề (nhập hoặc để mặc định theo tác vụ):",
            value="",
            height=120,
            placeholder="VD: Cầm sát thân hộp, bóp kẹp nhẹ vừa đủ lực tránh móp vỏ, nâng qua vách rồi đặt chậm vào ô đích...",
        )
        if st.button("Phân tích Giọng nói & Sinh Subtasks bằng VNPT V Swift", type="primary"):
            transcript = adapter.transcribe_think_aloud(task_choice, custom_voice or None)
            seg = adapter.segment_subtasks_v_swift(task_choice, transcript)
            st.session_state["transcript"] = transcript.model_dump()
            st.session_state["segmentation"] = seg.model_dump()
            st.success("Đã trích xuất tri thức ngầm & phân rã kỹ năng nguyên tử thành công!")

        if "transcript" in st.session_state:
            st.markdown("**Transcript (VNPT SmartVoice):**")
            st.write(st.session_state["transcript"]["full_text_vi"])
            st.dataframe(pd.DataFrame(st.session_state["transcript"]["segments"]), use_container_width=True)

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

        # Video Showcase (Side-by-side Cross-Embodiment!)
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

        # VNPT V Swift Failure Reasoner Panel
        diags = manifest.get("failure_diagnoses", [])
        if diags:
            st.markdown("#### 🔍 VNPT `V Swift` Failure Reasoner — Chẩn Đoán Tự Động Các Mẫu Bị Loại")
            for d in diags:
                with st.expander(f"Episode #{d['episode_id']} · Lỗi: `{d['failure_category']}`"):
                    st.write(f"**Nguyên nhân gốc:** {d['root_cause_vi']}")
                    st.write(f"**Đề xuất hiệu chỉnh tự động:** {d['recommended_fix_vi']}")
                    st.json(d["suggested_param_patch"])
    else:
        st.warning("Chưa có phiên chạy nào. Nhấn nút **🚀 Chạy Nhân Bản Đa Robot** ở trên để sinh dữ liệu trực tiếp!")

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
        st.info("Hãy chạy bước mô phỏng ở Tab 3 trước khi xuất bộ dữ liệu chuẩn LeRobot.")
