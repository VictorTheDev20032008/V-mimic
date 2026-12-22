# Nhật Ký Cập Nhật Dự Án — V-Mimic Studio (CHANGELOG)

> **VNPT AI Hackathon 2026 ("Sovereign Intelligence, NOW!") — Track 1: The Dreamer (Đề bài 05: Physical AI)**
> Tài liệu theo dõi tiến độ chính thức dành cho toàn bộ thành viên đội thi và Giảng viên Hướng dẫn.

---

## Phiên bản v2.3 (23/12/2026) — Nâng Cấp Real-Time 30 FPS Studio & Chuẩn Hóa Production UI/UX
* **Thay thế giao diện kéo-lại chậm bằng Real-Time Web Studio viết trên FastAPI (`src/studio_server.py` + `src/studio_ui/`):**
  * Kiến trúc 3 luồng tách biệt hoàn toàn: Luồng đọc khung hình mới nhất (`BUFFERSIZE=1`, triệt tiêu độ trễ đệm DroidCam iPhone), luồng Vision **MediaPipe Hands Lite (`model_complexity=0`) + cache hộp ẩn danh NĐ 13** phát trực tiếp **MJPEG 25–30 FPS**, và luồng **MuJoCo Robot Twin 20 Hz** độc lập chạy song song!
  * Giao diện dark-enterprise tối giản chuẩn production (`Capture` · `Subtasks` · `Simulation` · `Export & QA`): kéo thả video + nút xoay 0°/90°/180°/270° tức thì không tải lại trang, 5 thanh đo độ gập ngón tay thời gian thực và nút tải 1-click CSV/JSON/NPZ/MP4/LeRobot ZIP.
* **Rà soát loại bỏ hoàn toàn các ghi chú thừa & thông điệp nội bộ trên giao diện (`studio_ui/`, `web_showcase/`, `app_studio.py`, `01_privacy_and_vnpt_adapter.py`):** Bỏ sạch các dòng *"chờ API BTC"*, *"Mẹo Demo"*, *"Simulated Ready"*, nhãn chấm điểm rubric thừa trên Web Showcase; đồng bộ lại `Dockerfile` chạy trực tiếp `uvicorn src.studio_server:app`.

## Phiên bản v2.2 (23/12/2026) — Quăng Video Tự Trích Xuất Data & Kết Nối DroidCam iPhone
* **Quăng Video (MP4 / MOV / AVI từ iPhone) vào `V-Mimic Web Studio` tự động trích xuất trọn bộ dữ liệu (`src/app_studio.py` + `src/06_human_to_robot_splitscreen.py`):** Tự động làm mờ mặt NĐ 13, trích xuất 21 khớp tay 3D + độ gập độc lập 5 ngón + trạng thái kẹp (lọc mượt EMA), ánh xạ trực tiếp sang robot trong MuJoCo, vẽ biểu đồ trực quan và xuất 1-click **CSV**, **JSON 21 khớp**, **NPZ**, **Video chia đôi màn hình** và tùy chọn chạy nối tiếp sang **nhân bản đa robot + gói `LeRobotDataset v2.1 (.zip)`**.
* **Tích hợp kết nối trực tiếp DroidCam trên iPhone (cả Wi-Fi không dây HTTP MJPEG lẫn Cáp USB Virtual Camera):** Hỗ trợ nhập gọn Wi-Fi IP (`192.168.x.x:4747`, tự thử `/video` → `/mjpegfeed`), tự quét Camera Windows, xoay khung hình cho video dọc iPhone, chụp thử 1 khung hình kiểm tra 21 khớp trước khi ghi hình và ghi trực tiếp vào pipeline tự trích xuất.
* **Tối ưu tốc độ ẩn danh NĐ 13 thời gian thực (`src/01_privacy_and_vnpt_adapter.py`):** Cache bộ nhận diện khuôn mặt Haar Cascade ở cấp module giúp xử lý video & stream DroidCam mượt gấp 5–10 lần.
* **Mở rộng bộ kiểm thử tự động (`tests/test_pipeline.py`):** Thêm bài test chuẩn hóa URL DroidCam iPhone & luồng tự trích xuất dữ liệu từ video MP4 (**3/3 PASSED**).

## Phiên bản v2.1 (22/12/2026 — Đêm) — Hoàn Thiện Red-Team Audit & Mở Rộng 5 Ngón Tay
* **Bổ sung mô-đun chia đôi màn hình Tay người thật → Robot ảo (`src/06_human_to_robot_splitscreen.py`):** Hỗ trợ quay 15 giây webcam laptop hoặc nạp video điện thoại → tự làm mờ mặt NĐ 13 + vẽ 21 khớp tay MediaPipe song song với cánh tay `Franka Panda` trong MuJoCo.
* **Bổ sung bản trình diễn Bàn tay Robot 5 Ngón 16-DoF (`src/07_five_finger_retargeting_preview.py`):** Trình diễn 4 tư thế công nghiệp (*Mở tay, Kẹp tinh xảo 2 ngón, Kẹp 3 ngón cầm linh kiện, Nắm toàn lực 5 ngón*) ngay trong MuJoCo — giải thích chiến lược rõ ràng *"tại sao MVP tối ưu kẹp 2 ngón công nghiệp (rẻ hơn 10–50x, đạt 91,7% học thật) nhưng kiến trúc 21 khớp MediaPipe đã sẵn sàng mở rộng lên 5 ngón"*.
* **Chạy kiểm thử bền vững nhiễu OOD kiểu SimplerEnv (`src/08_ood_robustness_suite.py`):** Đo thực tế trên 40 tập Unseen với 4 cấp độ nhiễu — đạt trung bình **82,5% (33/40 tập, Q-Score 88,75%)**: `T0 chuẩn Unseen` **80,0%** (8/10), `T1 giảm ma sát 25%` **70,0%** (7/10), `T2 nhiễu cảm biến 3mm` **100,0%** (10/10), `T3 kết hợp stress` **80,0%** (8/10).
* **Nâng cấp Video PoC HD có lồng giọng thuyết minh tiếng Việt chuẩn phòng thu (`edge-tts`):** Xuất song bản có tiếng & bản không tiếng + kịch bản đọc riêng cho đội.
* **Nâng cấp Website Showcase (`web_showcase/`):** Thêm video mẫu lỗi `REJECT` cạnh chẩn đoán `VNPT V Swift`, thêm video `5-Finger DexHand` và video `Split-Screen Tay người → Robot` (**tổng 7 video tương tác**) + bảng định lượng OOD T0–T3.
* **Bổ sung công cụ chốt bài 1-lệnh (`src/finalize_submission.py` kèm tạo Mã QR trắng đen)**, `Dockerfile` (sẵn sàng triển khai Vòng 2) và `proposal_round1/CHECKLIST_NOP_BAI_VONG_1.md`.
* **Đồng bộ bộ tài liệu thuần trắng đen (`team_docs/01..04_*.docx`)** & tạo tin nhắn tóm tắt `team_docs/zalo_update_message.txt`.

## Phiên bản v2.0 (22/12/2026 — Tối muộn) — Nâng Cấp Thực Nghiệm, Biểu Đồ 300 DPI, Slide & Website
* **Chạy thực nghiệm thật `PickPlaceCan` (Đóng gói/Chia ngăn — Đề bài 05):** Đạt **5/5 PASS (100%)**, sai số bám trung bình **8,78 mm**, lực tiếp xúc **20,1–20,5 N**.
* **Chạy thực nghiệm 3-Way Closed-Loop Imitation Learning Ablation (12 bố cục Unseen):**
  * Baseline (2 mẫu gốc): **0,0% thành công** (Q-Score 4,2%)
  * 25 mẫu không lọc Physics Gate (trộn 35% lỗi): **41,7% thành công** (Q-Score 50,0%)
  * **V-Mimic Full (25 mẫu + MuJoCo Physics Gate): 91,7% thành công (11/12 · Q-Score 95,8%)**
* **Sinh bộ 10 hình 300 DPI (5 bản trắng đen thuần cho Word + 5 bản màu cho Slide & Web)** tích hợp số liệu mới nhất 2026 (Bắc Ninh thiếu 330.000 lao động, thưởng tuyển 3–8tr VNĐ, NĐ 293/2025 lương tối thiểu +7,2%, IFR mật độ robot).
* **Xuất hoàn chỉnh 14 Slide PowerPoint (`Slide_V-Mimic_Studio_VNPT_AI_2026.pptx`)**, **Video PoC HD (`V-Mimic_PoC_Highlight.mp4`)** và **Website Showcase tương tác (`web_showcase/index.html`)**.

## Phiên bản v1.0 (22/12/2026 — Tối) — Dựng Lõi PoC Chạy Thật & Chuẩn Hóa File Word Trắng Đen
* Cài đặt sạch môi trường ảo `.venv` Python 3.10.22 qua `uv` trên máy Windows RTX 4050 (97 gói).
* Hoàn thiện 5 mô-đun lõi `src/01..04` + Web Studio Streamlit (`src/app_studio.py`) + Notebook huấn luyện Google Colab (`src/colab_train_act.ipynb`).
* Chạy lô mô phỏng đa robot Cross-Embodiment (`Franka Panda` + `UR5e`): **8/10 PASS (80%, sai số 7,6–8,2 mm)**, xuất gói `outputs/lerobot_dataset.zip` chuẩn `LeRobotDataset v2.1`, kiểm thử `pytest` đạt **2/2 PASS**.
* Chuẩn hóa toàn bộ file Word sang định dạng **thuần trắng đen (`Times New Roman`, 0 màu, 0 bullet, 0 icon, 0 header/footer)**.

## Phiên bản v0.1 (22/12/2026 — Khởi động) — Nghiên Cứu Cuộc Thi & Định Hướng
* Hoàn thành bộ 6 tài liệu nghiên cứu gốc (`01` đến `06`): thể lệ VNPT AI 2026, thang điểm 100 từng tiểu mục, các cuộc thi Physical AI tương đồng, thị trường TAM–SAM–SOM, kiến trúc 5 tầng Zero-Hardware và lộ trình 16 ngày.
