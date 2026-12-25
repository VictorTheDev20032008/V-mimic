# 🧰 06. Cẩm Nang Dự Án Mã Nguồn Mở, Cài Đặt Windows & Hướng Dẫn Huấn Luyện (Chuẩn SV Năm 1)

> [!NOTE]
> **Tài liệu nghiên cứu nền giai đoạn khởi động (22/12/2026).** `src/app_studio.py` (Streamlit cổng `8501`) **đã xóa ở `v7.0`**; Shadow Hand 48/24-DOF đã tích hợp làm nền `v9.0`. Cài đặt đầy đủ hiện tại dùng **`src/requirements-v10-cpu.txt`** và chạy **`FastAPI`** cổng **`8000`** (`README.md`, `HANDOVER_A_TO_Z_FOR_NON_TECH_LEAD.md`, `team_docs/03`).

> Tài liệu hướng dẫn thực hành trực tiếp cho đội **sinh viên năm 1** chạy trên **Windows (RTX 4050 6GB + 16GB RAM)** và **Google Colab miễn phí**, tổng hợp đầy đủ các repo Physical AI mã nguồn mở tham khảo và quy trình 1-click train policy không cần kiến thức sâu về Deep Learning.

---

## 1. Danh Sách Dự Án Physical AI Mã Nguồn Mở Đã Kiểm Chứng

| Dự án / Repo | Link GitHub / Hub | Giấy phép | Dùng làm gì trong `V-Mimic Studio`? |
| :--- | :--- | :---: | :--- |
| **`advaithdasu/hand-control-robot`** | `github.com/advaithdasu/hand-control-robot` | MIT | Tham khảo cách ánh xạ **21 điểm tay MediaPipe → điều khiển cánh tay 6-DOF trong MuJoCo** theo thời gian thực qua webcam. |
| **`ARISE-Initiative/robosuite`** | `github.com/ARISE-Initiative/robosuite` | MIT | **Lõi mô phỏng chính:** Cung cấp sẵn cánh tay `Panda`, `UR5e`, `IIWA`, bộ điều khiển `OSC_POSE`, các tác vụ công nghiệp (`PickPlaceCan`, `NutAssemblyRound`, `Lift`) và hàm kiểm định `env._check_success()`. |
| **`google-deepmind/mujoco_menagerie`** | `github.com/google-deepmind/mujoco_menagerie` | Apache 2.0 / BSD | Kho mô hình chuẩn vật lý cho robot thực tế (bao gồm `trs_so_arm100` / **SO-101**, `franka_emika_panda`, `universal_robots_ur5e`). |
| **`SinfonIAUniandes/lerobot_robot_so101_mujoco`** | `github.com/SinfonIAUniandes/lerobot_robot_so101_mujoco` | Apache 2.0 | Tham khảo chuẩn kết nối cánh tay giá rẻ **SO-101** trong MuJoCo với hệ sinh thái Hugging Face `LeRobot` (lộ trình Sim-to-Real sau cuộc thi). |
| **`huggingface/lerobot`** | `github.com/huggingface/lerobot` | Apache 2.0 | Chuẩn hóa đầu ra `LeRobotDataset v2.1` (Parquet + MP4 + `meta/`) và công cụ CLI 1 dòng `lerobot-train` huấn luyện **`ACT` Policy**. |
| **`NVlabs/mimicgen`** | `github.com/NVlabs/mimicgen` | NVIDIA Source | Tham khảo nguyên lý **Object-Centric Data Multiplication**: ghi quỹ đạo theo hệ quy chiếu tương đối của vật thể → nhân bản ra hàng trăm vị trí mới → chỉ giữ mẫu vượt qua Physics Gate. |
| **`huangwl18/ReKep`** | `github.com/huangwl18/ReKep` | MIT | Tham khảo kiến trúc dùng **VLM (`VNPT V Swift`)** tách quy trình dài thành chuỗi giai đoạn/ràng buộc không gian–thời gian. |

### 🚫 Các Công Nghệ Đội NÊN TRÁNH Trong Khung 10 Ngày (Dễ Kẹt Lỗi)
* ❌ **NVIDIA Isaac Sim / Omniverse:** Nặng 50GB+, yêu cầu VRAM cao, rất dễ kẹt lỗi driver CUDA/Vulkan trên laptop 6GB VRAM.
* ❌ **ROS 2 trên Windows:** Cấu hình phức tạp, không cần thiết cho bài thi không có phần cứng.
* ❌ **Bàn tay 5 ngón 20 khớp (Shadow Hand) & Vải/Dây mềm (`flexcomp`):** Cực khó cân chỉnh vật lý tiếp xúc trong thời gian ngắn — chỉ đưa vào **Roadmap Giai đoạn 2**.
* ❌ **Fine-tune VLA cỡ lớn (OpenVLA 7B, GR00T N1) trên máy cá nhân:** Vượt xa giới hạn 6GB VRAM; thay vào đó dùng **`ACT` (~50M params)** trên Colab T4 miễn phí.

---

## 2. Hướng Dẫn Cài Đặt Môi Trường Sạch Lỗi Trên Windows (Dùng `uv`)

Thay vì cài đặt phức tạp bằng Anaconda hay cài đè Python hệ thống, đội dùng **`uv`** để tạo môi trường ảo **Python 3.10** biệt lập trong thư mục `.venv`:

```powershell
# 1. Di chuyển vào thư mục dự án
Set-Location -LiteralPath "d:\[Project] VNPT-AI"

# 2. Tạo môi trường ảo Python 3.10 (uv tự tải Python 3.10 gọn sạch)
uv venv --python 3.10 .venv

# 3. Cài đặt toàn bộ thư viện PoC/MVP
uv pip install --python .\.venv\Scripts\python.exe -r src\requirements.txt

# 4. Chạy kiểm thử môi trường
.\.venv\Scripts\python.exe -m pytest tests\ -v
```

### Khắc phục 2 lỗi kinh điển của `robosuite` trên Windows:
1. **Lỗi thiếu thư mục log `C:\tmp\robosuite.log`:** Mã nguồn của đội (`src/02_hand_to_robosuite.py` & `src/03_synthetic_multiplier.py`) đã tự xử lý bằng cách gán biến môi trường/chuyển hướng log hợp lệ trước khi import `robosuite`.
2. **Lỗi OpenGL khi render offscreen không cửa sổ:** Đặt `$env:MUJOCO_GL = "glfw"` (mặc định Windows dùng WGL/GLFW mượt trên RTX 4050).

---

## 3. Hướng Dẫn Chạy Nhanh Từng Module Trong `src/`

| Lệnh chạy | Tác dụng |
| :--- | :--- |
| `.\.venv\Scripts\python.exe src\01_privacy_and_vnpt_adapter.py --demo` | Kiểm thử lớp **VNPT AI Adapter** (4 dịch vụ: SmartVision Auto-Blur NĐ 13, SmartVoice STT, V Swift Subtask & Failure Reasoner, V Flash Metadata QA) ở chế độ mô phỏng/API thật. |
| `.\.venv\Scripts\python.exe src\02_hand_to_robosuite.py --mode synthetic_demo --task Lift --robot Panda` | Chạy nhanh bản ghi quỹ đạo mẫu tự động trong `robosuite` (không cần mở webcam) để kiểm chứng & lưu quỹ đạo chuẩn. |
| `.\.venv\Scripts\python.exe src\02_hand_to_robosuite.py --mode webcam --task PickPlaceCan --robot Panda` | **Chế độ Live Webcam Hand-Shadowing:** Đưa bàn tay thật trước webcam laptop để điều khiển trực tiếp cánh tay robot ảo trong MuJoCo! |
| `.\.venv\Scripts\python.exe src\03_synthetic_multiplier.py --task Lift --robots Panda UR5e --n-episodes 20` | **Synthetic Multiplier + Cross-Embodiment + Physics Gate:** Nhân bản từ quỹ đạo mẫu thành 20 tập biến thiên ngẫu nhiên cho cả 2 robot (`Panda` & `UR5e`), tự lọc mẫu Pass/Reject và xuất video MP4 + báo cáo định lượng. |
| `.\.venv\Scripts\python.exe src\04_export_lerobot.py --input-dir outputs\synthetic_run --output-dir outputs\lerobot_dataset` | Chuyển đổi toàn bộ tập quỹ đạo đã qua kiểm định vật lý sang **chuẩn công nghiệp Hugging Face `LeRobotDataset v2.1`** (`data/*.parquet`, `videos/*.mp4`, `meta/info.json`, `meta/tasks.jsonl`, `meta/episodes.jsonl`). |
| `.\.venv\Scripts\streamlit.exe run src\app_studio.py` | Khởi chạy giao diện **V-Mimic Web Studio** trực quan trên trình duyệt (`http://localhost:8501`) để demo E2E cho BGK! |

---

## 4. Hướng Dẫn Huấn Luyện `ACT` Policy Trên Google Colab Miễn Phí (20–30 Phút)

Đội **không cần tự viết code mạng neural**. Toàn bộ bước huấn luyện ở Vòng 2 gói gọn trong file [colab_train_act.ipynb](file:///d:/%5BProject%5D%20VNPT-AI/src/colab_train_act.ipynb):

1. Chạy `03_synthetic_multiplier.py` sinh **50–100 episodes đạt chuẩn Physics Gate** (khuyến nghị `Lift` hoặc `PickPlaceCan`), sau đó chạy `04_export_lerobot.py` và nén thư mục `outputs\lerobot_dataset` thành `lerobot_dataset.zip`.
2. Mở [colab.research.google.com](https://colab.research.google.com), upload file `src\colab_train_act.ipynb` và chọn **Runtime → Change runtime type → T4 GPU**.
3. Upload `lerobot_dataset.zip` lên Google Drive (hoặc đẩy thẳng lên Hugging Face Hub).
4. Chạy tuần tự các ô lệnh trong notebook:
   * Cài `lerobot` + `robosuite` + `mujoco`.
   * Chạy **1 lệnh huấn luyện `ACT`** (~10.000–20.000 bước, mất ~20–30 phút trên T4 GPU).
   * Chạy script đánh giá **Closed-Loop Evaluation** trên 20–50 vị trí vật thể mới (`Unseen`) → xuất biểu đồ **Success Rate %** và video MP4 robot tự điều khiển đưa thẳng vào Slide & Web Studio!

---

## 5. Cách Cắm API Key Chính Thức Của VNPT AI Khi Vào Vòng 2 (29/12)

Toàn bộ giao tiếp với hệ sinh thái VNPT AI nằm tập trung tại **1 file duy nhất**: `src/01_privacy_and_vnpt_adapter.py`. Khi BTC cấp API Key ngày 29/12, đội chỉ cần tạo file `.env` ở thư mục gốc:

```env
VNPT_API_BASE_URL=https://<gateway-url-do-btc-cap>
VNPT_API_KEY=<api-key-cua-doi>
VNPT_TOKEN_ID=<token-id-neu-co>
VNPT_TOKEN_KEY=<token-key-neu-co>
VNPT_MODEL_SWIFT=v-swift
VNPT_MODEL_FLASH=v-flash
VNPT_DEMO_MODE=false
```

Hệ thống tự động chuyển từ chế độ `mock/local` (Vòng 1) sang gọi **trực tiếp API VNPT AI** (Vòng 2) với đầy đủ kiểm tra schema JSON (Pydantic) và fallback an toàn chống crash lúc Live Demo!
