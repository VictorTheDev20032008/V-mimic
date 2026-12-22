# 🎤 DÀN Ý 14 SLIDE VÒNG 1 & KỊCH BẢN VIDEO PoC (2,5 PHÚT) — V-MIMIC STUDIO

> Bám sát 100% bảng điểm Vòng 1 (*Heat It Up*) và tối ưu cho phong cách trình bày sắc nét, giàu hình ảnh trực quan (ít chữ, nhiều số liệu & ảnh chạy thật từ `src/`).

---

## 📊 PHẦN A: DÀN Ý 14 SLIDE THUYẾT TRÌNH (`.pptx` / Canva)

| Slide | Tiêu đề Slide | Nội dung cốt lõi cần hiển thị | Tiêu chí ăn điểm |
| :---: | :--- | :--- | :---: |
| **01** | **Trang bìa — V-Mimic Studio** | Tagline: *"Sovereign Human-to-Robot Data Factory — Biến Mọi Video Thao Tác Con Người Thành Dữ Liệu Huấn Luyện Robot AI"*. Logo VNPT AI Hackathon 2026 · Track 1 The Dreamer · Đề bài 05 Physical AI. | Tạo ấn tượng ngay 5 giây đầu |
| **02** | **Nghịch Lý Tự Động Hóa Tại Việt Nam** | 3 con số lớn: Mật độ robot VN chỉ **23–58 / 10k công nhân** (vs. Malaysia 101); Thu dữ liệu robot bằng Teleop tốn **\$120–\$340/giờ**; $\pi_0$ mới có ~10k giờ dữ liệu. Hình minh họa thao tác lắp ghép/đóng gói thủ công. | **1.3 (10đ)** |
| **03** | **Khớp Đề Bài 05 & Chủ Đề Sovereign AI** | Sơ đồ **"1 Lõi Công Nghệ — 2 Miền Ứng Dụng"**: Camera AI + Robot AI giải bài toán năng suất cho cả **Sản xuất tinh xảo** (lắp ghép, kitting) & **Vận hành kho bán lẻ/dịch vụ VNPT**. Nhấn mạnh dữ liệu công nghiệp không thể gửi ra nước ngoài (NĐ 13/2023). | **1.1 (5đ)** |
| **04** | **Đối Tượng Mục Tiêu & Chân Dung Người Dùng** | 2 khách hàng B2B (Nhà máy Tier-1/2 & SI Robotics · Kho bán lẻ/logistics) + 2 người dùng cuối (*Công nhân lành nghề* không cần biết code · *Kỹ sư vận hành* cần dữ liệu sạch). | **1.2 (5đ)** |
| **05** | **Giải Pháp: V-Mimic Studio** | Giới thiệu luồng 4 bước bằng icon siêu trực quan: **Quay Video + Nói Tiếng Việt (\$0 phần cứng)** → **Ẩn danh NĐ 13 + Tách Kỹ Năng** → **Nhân Bản 100x Trong MuJoCo + Lọc Vật Lý** → **Xuất `LeRobotDataset` & Train Policy**. | **2.1 (5đ)** |
| **06** | **3 Điểm Đột Phá Khác Biệt (Why Us?)** | (1) **Zero-Hardware Dual-Mode** (Live Webcam Hand-Shadowing + Video MP4); (2) **Think-Aloud Vietnamese Capture** (`VNPT SmartVoice` + `V Swift` bắt tri thức ngầm & giới hạn lực); (3) **Cross-Embodiment + Physics Gate** (1 video → nhiều robot `Panda`/`UR5e`, lọc 100% mẫu lỗi). | **3.2 (5đ)** |
| **07** | **Tích Hợp Sâu Hệ Sinh Thái VNPT AI** | Bảng 4 cột đẹp mắt cho **VNPT SmartVision**, **VNPT SmartVoice**, **VNPT `V Swift` (120B)**, **VNPT `V Flash` (35B)** + **VNPT Cloud** — nêu rõ input/output thật, không gượng ép. | **4.2 (15đ)** |
| **08** | **Kiến Trúc Hệ Thống 5 Tầng & Tách Bạch Phần Train** | Chèn sơ đồ Mermaid 5 tầng + hộp nổi bật: **"85% Pre-trained & VNPT AI · Chỉ train 1 lệnh `ACT` siêu nhẹ (~20 phút trên T4 GPU)"** → chứng minh tính khả thi tuyệt đối! | **4.1, 4.2, 5.2** |
| **09** | **Bằng Chứng PoC Chạy Thật Ngay Ở Vòng 1!** | Chụp ảnh màn hình thật từ `V-Mimic Studio` (Tab 3 Multi-Robot `Panda` + `UR5e`, số liệu thật từ lần chạy `03_synthetic_multiplier.py`, bảng PASS/REJECT & chẩn đoán của `V Swift`)! | **5.1, 5.3 (10đ)** *(Vũ khí vượt xa đối thủ chỉ vẽ slide!)* |
| **10** | **Khung Đo Lường Hiệu Quả 3 Tầng** | 3 cột KPI: (1) Động học (`Tracking Error mm`, `Peak Force N`); (2) Chất lượng dữ liệu (`Physical Validity Rate %`); (3) Hiệu năng học (`Closed-Loop Success Rate %` trên bố cục Unseen & Variant Aggregation kiểu SimplerEnv). | **4.3 (5đ)** |
| **11** | **Thị Trường TAM – SAM – SOM & Tác Động ROI** | Biểu đồ 3 vòng tròn đồng tâm: **TAM \$1,31B (Data) / \$25B (Software)** → **SAM \$85–120M (VN & ASEAN)** → **SOM \$1,5–3M ARR (30–50 KH)**. Hộp ROI: Giảm **>95% chi phí dữ liệu**, hòa vốn **3–6 tháng**. | **2.2, 2.3 (10đ)** |
| **12** | **Bối Cảnh Cạnh Tranh & Mô Hình Kinh Doanh** | Bảng so sánh 4 nhóm đối thủ (*Teleop, UMI/Sunday/Memories.ai, NVIDIA GR00T, V-Mimic*) + 3 dòng doanh thu (*B2B SaaS · Sovereign On-Premise · Kênh đối tác SI & VNPT*). | **3.1, 3.3 (10đ)** |
| **13** | **Quản Trị Rủi Ro, NĐ 13/2023 & Phạm Vi MVP Vòng 2** | 5 lá chắn rủi ro (*SmartVision Auto-Blur, Physics Gate, Pydantic + HITL, Domain Randomization, Adapter Fallback*) + Cam kết danh mục tính năng hoàn thành ngày **02/01/2027**. | **5.3, 6.1, 6.2 (15đ)** |
| **14** | **Đội Ngũ & Thông Điệp Chốt Hạ** | Giới thiệu 3–5 thành viên (vai trò rõ ràng) + Lời kết: *"Từ người dùng AI đến người kiến tạo nhà máy dữ liệu Physical AI có chủ quyền cho Việt Nam — Ngay hôm nay!"* | Chốt cảm xúc BGK |

---

## 🎬 PHẦN B: KỊCH BẢN VIDEO THUYẾT MINH PoC VÒNG 1 (2 PHÚT 30 GIÂY)

*(Tuy BTC ghi Video Vòng 1 là "không bắt buộc", nộp 1 video quay màn hình PoC chạy thật sẽ tạo cách biệt cực lớn để chắc suất Top 20!)*

* **[0:00 – 0:25] Mở bài gây chú ý:**
  * *Hình ảnh:* Cảnh công nhân thao tác lắp ghép/đóng gói tinh xảo + đồ họa 3 con số (*\$120–\$340/giờ teleop · 23–58 robot/10k công nhân · Cấm gửi video dây chuyền ra nước ngoài*).
  * *Lời bình:* "Để dạy một con robot làm những công việc khéo léo lặp lại, doanh nghiệp phải bỏ hàng chục nghìn đô mua thiết bị teleoperation và gửi dữ liệu nhạy cảm ra nước ngoài. Đội chúng em xây dựng **V-Mimic Studio** — biến chính camera thường và giọng nói tiếng Việt của công nhân thành nhà máy dữ liệu huấn luyện Robot AI có chủ quyền ngay trên phần mềm."
* **[0:25 – 0:55] Minh họa Tầng 1 & 2 (VNPT AI + Ẩn danh NĐ 13):**
  * *Hình ảnh:* Quay màn hình `V-Mimic Studio` (Tab 1 & Tab 2): tải video tay người → hiện khung xanh **`ND13 MASKED`** làm mờ khuôn mặt (`VNPT SmartVision`) → hiện lời thuyết minh tiếng Việt (`VNPT SmartVoice`) → hiện bảng 4 kỹ năng nguyên tử + trần lực an toàn (`VNPT V Swift`) → bấm tick **HITL Sign-off**.
* **[0:55 – 1:45] Cao trào thị giác — PoC Chạy Thật Đa Robot & Physics Gate (Tab 3):**
  * *Hình ảnh:* Bấm nút **🚀 Chạy Nhân Bản Đa Robot** → hiện 2 video chạy song song: **cánh tay `Franka Panda` và `UR5e`** cùng thực hiện tác vụ trong MuJoCo trên các vị trí ngẫu nhiên hóa → chỉ vào bảng PASS (xanh) và 1 mẫu REJECT (đỏ) kèm khung **`VNPT V Swift Failure Reasoner`** giải thích lý do trượt và cách sửa!
  * *(Bonus cực mạnh nếu kịp quay)*: Chèn 15 giây cảnh 1 thành viên giơ tay trước webcam laptop chạy `02_hand_to_robosuite.py --mode webcam` điều khiển trực tiếp cánh tay robot ảo!
* **[1:45 – 2:15] Xuất Chuẩn Quốc Tế `LeRobotDataset v2.1` & Lộ Trình Vòng 2 (Tab 4):**
  * *Hình ảnh:* Hiện báo cáo QA sinh bởi `VNPT V Flash` → bấm tải file `lerobot_export_Panda.zip` → chiếu lướt file `colab_train_act.ipynb` sẵn sàng huấn luyện `ACT` Policy trên GPU T4 ở Vòng 2.
* **[2:15 – 2:30] Chốt hạ:**
  * *Lời bình:* "**0 phần cứng thu dữ liệu · Giảm >95% chi phí · 100% Chủ quyền Việt Nam trên hệ sinh thái VNPT AI.** Hẹn gặp Ban Giám Khảo tại Vòng 2 với bản MVP hoàn chỉnh!"
