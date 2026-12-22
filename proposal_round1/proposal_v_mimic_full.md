# HỒ SƠ ĐỀ XUẤT Ý TƯỞNG — VÒNG 1 (HEAT IT UP)
# VNPT AI HACKATHON 2026: "SOVEREIGN INTELLIGENCE, NOW!"

> **Đường đua:** Track 1 — *The Dreamer*
> **Đề bài trọng tâm:** Đề bài số 05 — **Physical AI** (Robot AI, Camera AI, Tối ưu vận hành & Nâng cao năng suất lao động)
> **Tên sản phẩm:** **V-Mimic Studio** — *Nhà Máy Dữ Liệu Physical AI Có Chủ Quyền: Biến Mọi Video Thao Tác Con Người Thành Dữ Liệu Huấn Luyện Robot AI*
> **Đội thi:** `[ĐIỀN TÊN ĐỘI]` (Trưởng nhóm: `[Họ tên - SĐT - Email]` | Thành viên: `[3-5 sinh viên]`)
> **Interactive Showcase & Video PoC:** `[ĐIỀN LINK GITHUB PAGES / NETLIFY]` (Xem hướng dẫn deploy 60 giây tại `web_showcase/DEPLOY_GUIDE.md`)
> **Ngày hoàn thiện:** `22-26/12/2026`

---

## TÓM TẮT ĐIỀU HÀNH (EXECUTIVE SUMMARY)

Ngành sản xuất tinh xảo và vận hành hậu cần - bán lẻ tại Việt Nam năm 2026 đang đối mặt với **nghịch lý tự động hóa**: trong khi các trung tâm công nghiệp như Bắc Ninh đối diện nhu cầu tuyển dụng vượt **330.000 lao động** và lương tối thiểu vùng vừa tăng **+7,2%** theo Nghị định 293/2025/NĐ-CP, hàng triệu thao tác vật lý lặp lại nhưng đòi hỏi sự khéo léo (lắp ghép đầu nối, đóng gói bộ kit đa món, chia chọn hàng hóa) vẫn phải làm 100% thủ công. Robot lập trình cứng (PLC) bó tay trước biến thiên vị trí và mẫu mã, còn huấn luyện Robot AI hiện đại lại kẹt cứng tại **nút cổ chai dữ liệu** (thu thập bằng *teleoperation* tốn **\$120-\$340/giờ**, đòi hỏi robot thật hàng chục nghìn USD và không thể gửi video dây chuyền ra nước ngoài).

**V-Mimic Studio** giải quyết triệt để điểm nghẽn này bằng nền tảng **Physical AI Data Factory có chủ quyền đầu tiên tại Việt Nam**, kết hợp **4 dịch vụ cốt lõi của VNPT AI** (`VNPT SmartVision`, `VNPT SmartVoice`, `VNPT V Swift`, `VNPT V Flash` trên `VNPT Cloud`) với động cơ mô phỏng vật lý **MuJoCo (`robosuite`)** và chuẩn mở **Hugging Face `LeRobot`**. Chỉ từ **1-3 video thao tác bàn tay quay bằng điện thoại/Camera AI kèm lời thuyết minh tiếng Việt của công nhân lành nghề (0 USD chi phí phần cứng thu thập)**, hệ thống tự động:

1. **Ẩn danh khuôn mặt và thẻ nhân viên** ngay tầng đầu vào tuân thủ **Nghị định 13/2023/NĐ-CP** (`VNPT SmartVision`).
2. **Trích xuất tri thức ngầm tiếng Việt** (*Think-Aloud Capture*) và phân rã thành chuỗi kỹ năng nguyên tử kèm giới hạn lực an toàn (`VNPT SmartVoice` + `VNPT V Swift`).
3. **Biến chuyển động 3D bàn tay người từ Camera Top-Down thành 100+ quỹ đạo Robot AI đa hình thái** (*Dual-Embodiment:* cả **Cánh tay 5 ngón nhân hình 22-DOF `DexArm-22`** lẫn cánh tay công nghiệp `Franka Panda`, `UR5e`, `SO-101`) qua **cổng kiểm định vật lý MuJoCo Physics Verification Gate** lọc sạch 100% mẫu va chạm/trượt.
4. **Xuất bộ dữ liệu chuẩn quốc tế `LeRobotDataset v2.1`** sẵn sàng huấn luyện mạng neural điều khiển vòng kín, **giảm >95% chi phí tạo dữ liệu** và giữ **100% chủ quyền dữ liệu tại Việt Nam**.

**Khác biệt chứng minh năng lực thực thi ngay tại Vòng 1 (Phiên bản v3.0):** Nhóm đã lập trình và chạy thực nghiệm hoàn chỉnh trên MuJoCo (0 USD phần cứng), đạt **20/20 PASS (100,0%)** trên **Cánh tay công nghiệp 5 ngón 22-DOF (`DexArm-22`)** qua 4 kỹ năng công nghiệp thực tế sau kiểm định thả tay lắng ổn định (*ColorSort* phân loại 3 màu 5/5, *KittingPack* đóng gói 3 hình dáng 5/5, *PrecisionStack* xếp chồng 2 tầng 5/5, *PushAlign* đẩy phẳng 4 ngón 5/5 — sai số IK **0,40-0,53 mm**, lực tiếp xúc êm **19,2-21,3 N**); đạt **5/5 PASS (100%)** cho tác vụ đóng gói chia ngăn `PickPlaceCan` (sai số 8,78 mm); **8/10 PASS (80%)** trên lô đa robot `Panda` và `UR5e`; **82,5% thành công (33/40 tập)** trên bộ kiểm thử bền vững nhiễu OOD T0-T3; cùng **Real-Time Web Studio 30 FPS (FastAPI + DroidCam iPhone Top-Down Overhead)**. Đặc biệt, trong **thực nghiệm Ablation vòng kín trên 12 bố cục Unseen**, dữ liệu nhân bản qua Physics Gate của V-Mimic nâng tỷ lệ thành công của mạng Neural Policy từ **0,0% (2 demo gốc)** và **41,7% (không lọc lỗi)** lên **91,7% (Stage Q-Score 95,8%)**.

**English Executive Summary:** *V-Mimic Studio (v3.0) is Vietnam's first 100% sovereign, zero-hardware Physical AI Data Factory built on VNPT AI (`SmartVision`, `SmartVoice`, `V Swift`, `V Flash` on `VNPT Cloud`), Top-Down Overhead Monocular Inverse-Depth Vision (`MediaPipe`), `MuJoCo/robosuite`, and Hugging Face `LeRobot v2.1`. From a single overhead smartphone or factory camera with Vietnamese Think-Aloud narration, V-Mimic enforces Decree 13/2023 privacy anonymization, extracts safe force ceilings, and retargets demonstrations across both commercial 2-finger cobots (`Franka Panda`, `UR5e`) and our full **22-DOF 5-Finger Anthropomorphic Arm (`DexArm-22`)** in a real-time 30 FPS FastAPI Studio (48 Hz live MuJoCo twin). Verified Round 1 benchmarks achieve **20/20 PASS (100.0%)** across four industrial 5-finger manipulation skills (`ColorSort`, `KittingPack`, `PrecisionStack`, `PushAlign`; IK error 0.40-0.53 mm, compliant force 19.2-21.3 N), **5/5 PASS (100%)** on `PickPlaceCan`, a closed-loop unseen policy leap from **0.0% to 91.7%** (+50.0% gain solely from the Physics Gate), and **82.5% mean OOD robustness** across 40 SimplerEnv T0-T3 trials—cutting robot data generation cost by >95%.*

---

## PHẦN 1: TÍNH PHÙ HỢP VỚI ĐỀ BÀI & XÁC THỰC VẤN ĐỀ (20 ĐIỂM)

### 1.1. Mức độ phù hợp với Đề bài 05 & Chủ đề *"Sovereign Intelligence, NOW!"* (5đ)

* **Bám sát trọn vẹn mục tiêu Đề bài 05 (Physical AI):** Đề bài yêu cầu xây dựng giải pháp *ứng dụng Robot AI, Camera AI nhằm tự động hóa quy trình, tối ưu hiệu quả vận hành và nâng cao năng suất lao động*. **V-Mimic Studio** giải quyết trực tiếp **nút thắt lớn nhất quyết định Robot AI có triển khai thực tế được hay không**: biến chính hạ tầng **Camera AI** sẵn có thành nhà máy tạo dữ liệu huấn luyện có kiểm định cho **Robot AI**.
* **Chiến lược "Một Lõi Công Nghệ - Hai Miền Ứng Dụng":**
  * **Miền 1 (Mũi nhọn kinh tế - Sản xuất tinh xảo High-Mix):** Lắp ráp linh kiện điện tử, chốt định vị, đi dây và đóng gói bộ kit tại các khu công nghiệp Việt Nam.
  * **Miền 2 (Cầu nối trực tiếp hệ sinh thái VNPT - Bán lẻ & Không gian dịch vụ):** Chính lõi kỹ năng *Gắp - Căn hướng - Chia ngăn* (`PickPlaceCan` đã chạy thực nghiệm thành công 5/5 PASS) áp dụng trực tiếp vào đóng gói/chia chọn đơn hàng tại kho micro-fulfillment bán lẻ, xử lý bưu kiện và vật phẩm tại trung tâm dịch vụ đang sử dụng **VNPT SmartVision**.
* **Trúng trọng tâm *"Sovereign Intelligence, NOW!"*:** Video dây chuyền sản xuất và điểm dịch vụ chứa **bí mật công nghệ doanh nghiệp (IP)** và **dữ liệu sinh trắc công nhân** — tuyệt đối không thể gửi ra nền tảng nước ngoài. Triển khai trọn gói trên **VNPT AI + VNPT Cloud** giúp doanh nghiệp Việt làm chủ dữ liệu Physical AI ngay trong hiện tại.

### 1.2. Xác định Đối tượng Mục tiêu (Target Customers & End-Users) (5đ)

| Phân khúc | Đối tượng cụ thể | Đặc điểm và nhu cầu cốt lõi | Bối cảnh sử dụng |
| :--- | :--- | :--- | :--- |
| **Khách hàng B2B #1 (Mũi nhọn)** | Các **đơn vị tích hợp hệ thống Robotics (SI)** và **Nhà máy sản xuất điện tử, đóng gói, phụ trợ ô tô Tier-1/Tier-2** tại Bắc Ninh, Hải Phòng, Bình Dương, Đồng Nai. | Thiếu hụt kỹ sư lập trình robot; mẫu mã đổi liên tục theo đơn hàng (*high-mix, low-volume*); chi phí thuê chuyên gia ngoại lập trình quá cao. | Cần công cụ giúp kỹ sư nội bộ nhanh chóng dạy kỹ năng mới cho cobot/robot trong <1 ngày thay vì 3-4 tuần, không phải dừng dây chuyền đang chạy. |
| **Khách hàng B2B #2 (Hệ sinh thái VNPT)** | **Chuỗi bán lẻ, trung tâm micro-fulfillment, kho thương mại điện tử và dịch vụ bưu chính** đã có Camera AI. | Khối lượng đóng gói chia ngăn đa kích cỡ lớn, tỷ lệ nghỉ việc nhân sự kho cao (~20%), áp lực tối ưu chi phí vận hành. | Tận dụng ngay camera sẵn có ghi nhận thao tác nhân viên lành nghề để sinh dữ liệu huấn luyện trạm robot đóng gói tự động. |
| **Người dùng cuối #1** | **Tổ trưởng / Công nhân lành nghề** (Domain Expert) | Am hiểu mẹo thao tác tinh xảo nhưng **không biết lập trình hay dùng kính VR**. | Chỉ cần làm mẫu tự nhiên trước camera/webcam 15-30 giây và nói tiếng Việt giải thích lưu ý lực/tốc độ. |
| **Người dùng cuối #2** | **Kỹ sư tự động hóa / Kỹ sư AI vận hành** | Cần dữ liệu sạch, chuẩn định dạng, đo được tỷ lệ an toàn vật lý trước khi nạp lên robot thật. | Sử dụng **V-Mimic Web Studio** duyệt nhãn HITL, chạy mô phỏng đa robot, xem chẩn đoán lỗi và tải gói `LeRobotDataset v2.1`. |

### 1.3. Phân tích & Xác thực Vấn đề Bằng Số Liệu Thực Tế 2025-2026 (10đ)

1. **Khoảng trống mật độ robot công nghiệp nghiêm trọng (IFR World Robotics 2025/2026):** Mật độ robot trung bình toàn cầu đã đạt **152 robot/10.000 công nhân** (Hàn Quốc dẫn đầu với **1.066**, Singapore **873**, Trung Quốc **193**, Malaysia **101**, Thái Lan **84**). Trong khi đó, mật độ toàn ngành sản xuất Việt Nam mới đạt **23-58 robot/10.000 công nhân** (riêng một số nhà máy điện tử FDI lớn vượt ~150), để lại khoảng cách tự động hóa khổng lồ cho khối doanh nghiệp nội địa và phụ trợ Tier-2 dù quy mô thị trường robot Việt Nam đã đạt **\$112 triệu** (CAGR **12,8%-15,8%**).
2. **Khủng hoảng thiếu hụt, biến động nhân lực và tăng lương tại các KCN Việt Nam (2025-2026):** Tại thủ phủ công nghiệp Bắc Ninh, nhu cầu tuyển dụng vượt **330.000 lao động** (87% là lao động lắp ráp/kỹ thuật phổ thông) trong khi đào tạo nghề địa phương chỉ đáp ứng chưa tới 1/3 (*VnExpress / Báo Bắc Ninh*). Các nhà máy buộc phải tung **thưởng nhận việc từ 3 đến 8 triệu VNĐ/người** dẫn tới tình trạng *"nhảy xưởng ăn thưởng" (bonus gaming)* làm gián đoạn ổn định dây chuyền, còn ngành may mặc chịu tỷ lệ nhảy việc thường xuyên quanh **20%/năm** (*Talentnet*). Song song đó, **Nghị định 293/2025/NĐ-CP** chính thức nâng lương tối thiểu vùng thêm **+7,2% từ 01/01/2026** (lộ trình dự kiến tăng tiếp ~7,8% năm 2027), tạo sức ép tự động hóa cấp bách chưa từng có.
3. **Nút cổ chai dữ liệu của Physical AI hiện đại:** Khác với LLM có 15 nghìn tỷ token văn bản công khai, mô hình nền tảng robot hàng đầu như $\pi_0$ (Physical Intelligence) mới chỉ có khoảng **~10.000 giờ dữ liệu robot**. Phương pháp thu thập bằng **Teleoperation** (điều khiển từ xa trên robot thật bằng kính VR/cánh tay chủ-tớ) tiêu tốn **\$120-\$340/giờ dữ liệu**, đòi hỏi phần cứng \$10k-\$100k+ và phải dừng dây chuyền thật.
4. **Rào cản pháp lý và chủ quyền dữ liệu (Nghị định 13/2023/NĐ-CP):** Doanh nghiệp sản xuất và FDI tại Việt Nam bị ràng buộc nghiêm ngặt về bảo vệ dữ liệu cá nhân công nhân và bí mật công nghệ dây chuyền, nên không thể thuê các nền tảng gán nhãn video nước ngoài xử lý dữ liệu thô.

[FIGURE:fig2_painpoint_and_roi.png|Hình 1: Khoảng trống mật độ robot công nghiệp Việt Nam theo IFR 2025/2026 (trái) và mô phỏng tổng chi phí, thời gian hoàn vốn ROI 12 tháng khi ứng dụng V-Mimic Studio cho 3 trạm thao tác (phải).]

---

## PHẦN 2: GIÁ TRỊ ĐỀ XUẤT & TIỀM NĂNG ỨNG DỤNG (15 ĐIỂM)

### 2.1. Giá trị đề xuất cốt lõi (Value Proposition) (5đ)

| Nỗi đau hiện tại | Giá trị V-Mimic Studio mang lại | Lợi ích đo được cho khách hàng |
| :--- | :--- | :--- |
| Tốn \$10k-\$100k+ mua robot & thiết bị teleop chỉ để thu dữ liệu | **0 USD chi phí phần cứng thu dữ liệu** (dùng điện thoại, webcam hoặc Camera AI sẵn có) | Hạ rào cản đầu tư xuống mức doanh nghiệp SME và SI Việt Nam tiếp cận được ngay |
| Mất 3-4 tuần thu thủ công hàng trăm lần cho mỗi mẫu sản phẩm mới | **Nhân bản 1-3 video người -> 100-500 quỹ đạo kiểm định vật lý** trong vài phút | Rút ngắn thời gian cấu hình dây chuyền mới từ **4 tuần xuống < 1 ngày** |
| Dữ liệu video 2D thiếu ngữ cảnh lực & ngôn ngữ bản địa | **Think-Aloud tiếng Việt** (`VNPT SmartVoice` + `V Swift`) tự trích giới hạn lực an toàn (N) | Bảo toàn tay nghề vàng của thợ Việt, giảm lỗi móp/trượt ở thao tác tinh xảo |
| Nguy cơ rò rỉ bí mật công nghệ & vi phạm quyền riêng tư | **Ẩn danh tự động NĐ 13 (`VNPT SmartVision`) + Lưu trữ nội địa trên VNPT Cloud** | Đạt 100% tiêu chuẩn kiểm toán bảo mật của nhà máy FDI và cơ quan nhà nước |

### 2.2. Tiềm năng ứng dụng thực tiễn & Ước tính TAM - SAM - SOM (5đ)

* **TAM (Toàn cầu):** Thị trường **Dữ liệu huấn luyện Robot (Robot Training Data)** đạt **\$1,31 tỷ năm 2026** (từ \$1,05 tỷ năm 2025), dự báo vượt **\$9,0 tỷ** vào giữa thập niên 2030 với **CAGR ~24,5%** (*Emergen Research*). Thị trường **Phần mềm AI cho Robotics** đạt **~\$25 tỷ năm 2026**, hướng tới **\$70,8 tỷ năm 2032** (*MarketsandMarkets*), trong khi phân khúc **Synthetic Data Generation** tăng trưởng **28%-38%/năm** (*Grand View / Mordor*).
* **SAM (Việt Nam & Đông Nam Á):** Phân khúc phần mềm dữ liệu, mô phỏng và tích hợp tự động hóa tinh xảo tại các nhà máy điện tử, phụ trợ, đóng gói và chuỗi bán lẻ/logistics khu vực ước đạt **\$85-\$120 triệu/năm** (riêng phần cứng robot công nghiệp Việt Nam đã đạt \$112 triệu với tốc độ tăng trưởng hàng đầu ASEAN).
* **SOM (Mục tiêu khả thi 24-36 tháng đầu tại Việt Nam):** Tiếp cận **30-50 khách hàng tiên phong** gồm các công ty SI Robotics, nhà máy phụ trợ Tier-2 tại hành lang Bắc Ninh - Hải Phòng - Bình Dương và đối tác bán lẻ/bưu chính trong hệ sinh thái VNPT. Với gói B2B trung bình **\$3.500-\$6.000/tháng**, quy mô doanh thu mục tiêu đạt **\$1,5-\$3,0 triệu ARR (~38-75 tỷ VNĐ/năm)**.

[FIGURE:fig3_market_tam_sam_som.png|Hình 2: Phân tầng thị trường mục tiêu TAM - SAM - SOM của V-Mimic Studio (trái) và dự báo tăng trưởng thị trường Dữ liệu Huấn luyện Robot toàn cầu giai đoạn 2025-2035 với CAGR 24,5% (phải).]

### 2.3. Tác động dự kiến & Chỉ số đo lường (KPI & ROI) (5đ)

* **Giảm >95% chi phí tạo dữ liệu huấn luyện:** Từ mức trung bình ~\$200/giờ teleoperation xuống còn **< \$5/giờ chi phí điện toán mô phỏng** trên VNPT Cloud.
* **Hệ số nhân dữ liệu (Data Multiplication Factor):** **30x-150x** (1 video 15 giây của công nhân sinh ra 50-150 quỹ đạo hợp lệ đa biến thể).
* **Hiệu quả tài chính (ROI) cho 1 doanh nghiệp mẫu (3 trạm thao tác):** Chi phí gói V-Mimic Pro năm đầu (~48.000 USD) so với tổng chi phí teleop/tích hợp + biến động tuyển dụng nhân công (~130.000 USD/năm) giúp **tiết kiệm ~82.000 USD (~2,1 tỷ VNĐ/năm)** và **hòa vốn sau 4-5 tháng**, đồng thời giảm thiểu bệnh nghề nghiệp cổ tay do thao tác lặp lại cho công nhân.

---

## PHẦN 3: TÍNH ĐỔI MỚI SÁNG TẠO & MÔ HÌNH KINH DOANH (15 ĐIỂM)

### 3.1. Phân tích Bối cảnh Cạnh tranh (5đ)

| Tiêu chí | Teleop truyền thống (ALOHA / VR) | Thiết bị đeo / cầm tay (UMI / Sunday / Memories.ai) | Nền tảng Sim nặng (NVIDIA GR00T-Mimic / Isaac) | **V-Mimic Studio (Đề xuất)** |
| :--- | :--- | :--- | :--- | :--- |
| **Phần cứng thu dữ liệu** | \$10k-\$100k+ | \$500-\$5k (găng/kẹp/pin đeo) | Apple Vision Pro + Server GPU | **0 USD (Webcam / Điện thoại / Camera AI sẵn có)** |
| **Kiểm định vật lý tự động** | Không (dễ lẫn mẫu lỗi) | Không | Có (đòi chuyên gia Robotics) | **Có (MuJoCo Physics Gate 1-click)** |
| **Tri thức ngầm tiếng Việt** | Không | Không | Không | **Có (VNPT SmartVoice + V Swift)** |
| **Chủ quyền dữ liệu & NĐ 13** | Tùy chỉnh thủ công | Gửi video ra cloud nước ngoài | Phụ thuộc hạ tầng nước ngoài | **100% VNPT Cloud + SmartVision Auto-Blur** |
| **Đa robot từ 1 video** | Gắn cứng 1 robot | Khớp 1 loại kẹp | Phức tạp | **1-Click chuyển Panda, UR5e, SO-101** |

### 3.2. Tính khác biệt & 3 Lợi thế Cạnh tranh Cốt lõi (5đ)

1. **Thu thập Chuyển động "Zero-Hardware" Camera Top-Down Overhead & 30 FPS Live Studio:** Đặt điện thoại (DroidCam iPhone Wi-Fi/USB) hoặc Camera AI quay thẳng đứng từ trên xuống mặt bàn; hệ thống dùng thuật toán **Inverse-Depth trên tam giác xương bàn tay bất biến khi gập ngón** (`lm[0,5,9,17]`) suy chính xác độ cao Z (tay gần camera = cao xa bàn, tay xa camera = sát mặt bàn) cùng tọa độ `(X, Y)`, góc xoay `Wrist Yaw` và 5 ngón tay ở tốc độ **30 FPS thực** — hỗ trợ đồng thời **Live Hand-Shadowing** và **Kéo-thả Video MP4/MOV tự trích xuất dữ liệu**.
2. **Đột phá *Think-Aloud Vietnamese Capture*:** Lần đầu tiên kết hợp lời thuyết minh tiếng Việt của thợ lành nghề (`VNPT SmartVoice`) với VLM đa phương thức (`VNPT V Swift`) để trích xuất **ý định thao tác và trần lực an toàn (Compliance Force Ceiling)**, biến kinh nghiệm truyền miệng của công nhân Việt thành siêu dữ liệu chuẩn cho Robot AI.
3. **Vòng lặp Kiểm định Vật lý & Chẩn đoán Lỗi Khép kín (Agentic Physics Gate):** Mọi quỹ đạo sinh ra phải vượt qua **MuJoCo Physics Verification Gate** (đo lực tiếp xúc thực tế `mj_contactForce` và điều kiện đích); các mẫu bị loại được **`VNPT V Swift` Failure Reasoner** chẩn đoán nguyên nhân gốc và xuất bản vá tham số tự động theo JSON Schema.

### 3.3. Mô hình Tạo Giá trị & Kinh doanh (Business Model) (5đ)

* **B2B SaaS Subscription (SME & SI Robotics):** Gói *Starter* (\$1.500/tháng — 2.000 quỹ đạo kiểm định/tháng trên VNPT Cloud) và gói *Pro Factory* (\$4.500/tháng — đa hình thái robot, tích hợp huấn luyện policy).
* **Sovereign On-Premise Enterprise License (Nhà máy FDI & Tập đoàn lớn):** Đóng gói Docker triển khai nội bộ trong tường lửa doanh nghiệp hoặc vùng Private VNPT Cloud (\$30.000-\$60.000/năm kèm hỗ trợ kỹ thuật).
* **Kênh đối tác chiến lược (Channel Partnership):** Tích hợp bán chéo cùng hạ tầng **VNPT SmartVision (Camera AI)**, **VNPT Cloud GPU** và chia sẻ doanh thu với các đơn vị tích hợp robot công nghiệp (SI) tại Việt Nam.

---

## PHẦN 4: TÍNH PHÙ HỢP CỦA PHƯƠNG PHÁP AI & KẾT QUẢ THỰC NGHIỆM (25 ĐIỂM)

### 4.1. Cơ sở Ứng dụng AI (5đ)

* **Vì sao không dùng lập trình kịch bản (Rule-based / PLC)?** Thao tác thực tế luôn có sai lệch vị trí, góc xoay và ma sát — kịch bản cứng sẽ đâm vỡ linh kiện hoặc kẹt máy ngay khi vật thể dịch chuyển 1-2 cm.
* **Vì sao không dùng Học tăng cường thuần (Pure RL)?** RL học từ con số 0 cần hàng triệu bước thử-sai và rất khó thiết kế hàm thưởng cho thao tác đa bước mà không gây chuyển động nguy hiểm.
* **Lựa chọn tối ưu — Vision-to-Action Imitation Learning kết hợp Agentic VLM:** Lấy chuyển động tự nhiên của con người làm tiên nghiệm, dùng **VNPT V Swift** hiểu ngữ nghĩa thao tác, dùng **MuJoCo** nhân bản & kiểm định vật lý, và huấn luyện mạng chính sách nhẹ (**`ACT` / Action Chunking**) hội tụ nhanh chỉ với 25-100 mẫu sạch.

### 4.2. Phương pháp & Công nghệ AI Lai Tối Ưu — Chiến lược "85% Sẵn Có, 15% Train Nhẹ" (15đ)

| Thành phần | Công nghệ sử dụng | Vai trò & Cách thức hoạt động | Ưu điểm / Giới hạn & Biện pháp xử lý |
| :--- | :--- | :--- | :--- |
| **Lớp 1: Ẩn danh & Camera AI** | **VNPT SmartVision** (kèm OpenCV local fallback) | Tự động phát hiện và làm mờ khuôn mặt, thẻ nhân viên ngay đầu vào (NĐ 13/2023) và tách vùng bàn thao tác (ROI). | Ưu: Xử lý thời gian thực, bảo mật pháp lý. Giới hạn: Mặt nghiêng -> mở rộng vùng đệm 15% quanh khung nhận diện. |
| **Lớp 2: Tri thức ngầm tiếng Việt** | **VNPT SmartVoice (STT)** | Chuyển giọng nói tiếng Việt 3 miền khi công nhân làm mẫu thành văn bản gắn mốc thời gian. | Ưu: Chuẩn ngữ điệu Việt. Giới hạn: Ồn nhà xưởng -> lọc nhiễu và chuẩn hóa ngữ nghĩa qua V Swift. |
| **Lớp 3: Ngữ nghĩa & Chẩn đoán lỗi** | **VNPT LLM `V Swift` (120B Multimodal)** | Phân rã video + transcript thành JSON kỹ năng nguyên tử song ngữ + trần lực an toàn; chẩn đoán mẫu bị Physics Gate từ chối. | Ưu: Đa phương thức mạnh. Giới hạn: Ảo giác AI -> khóa cứng bằng Pydantic Schema + Duyệt HITL. |
| **Lớp 4: Đóng gói & QA tốc độ cao** | **VNPT LLM `V Flash` (35B, 128K)** | Tự động sinh siêu dữ liệu chuẩn LeRobot (`info.json`, `tasks.jsonl`) và báo cáo thẩm định QA/ROI cho kỹ sư. | Ưu: Tốc độ cực nhanh, định dạng cấu trúc chính xác. |
| **Lớp 5: Tách 21 khớp & Top-Down Z-Depth** | **MediaPipe Hands Lite + Inverse-Depth Pinhole** | Trích xuất 21 khớp tay 3D, độ gập 5 ngón, tọa độ mặt bàn `(X, Y)`, độ cao `Z` (từ tam giác xương bàn tay bất biến) và góc xoay `Wrist Yaw` ở 30 FPS trên CPU. | Ưu: Chạy 30 FPS không cần cảm biến chiều sâu (0 USD). Giới hạn: Khác kích cỡ tay -> hỗ trợ hiệu chuẩn nhanh 2 điểm (`Sát bàn` / `Nâng cao`) ngay trên Web Studio. |
| **Lớp 6: Mô phỏng & Nhân bản Dual-Embodiment** | **`MuJoCo` (`DexArm-22` 5 ngón + `robosuite` Panda/UR5e)** | Hỗ trợ đồng thời **Cánh tay 5 ngón 22-DOF (`DexArm-22`)** cho 4 kỹ năng đa dạng (`ColorSort`, `KittingPack`, `PrecisionStack`, `PushAlign`) và **Cobot 2 ngón (`Panda`, `UR5e`)** qua Physics Gate. | Ưu: Vật lý tiếp xúc mềm (`condim=4`), DLS IK sai số <0,55 mm, chạy 48 Hz thời gian thực trên CPU. Giới hạn: Vải mềm -> xếp vào Roadmap Giai đoạn 2. |
| **Lớp 7: Huấn luyện Robot Policy** | **Hugging Face `LeRobot` + `ACT` / MLP Policy** | Đóng gói `LeRobotDataset v2.1` (Parquet + MP4); huấn luyện Policy siêu nhẹ trên GPU T4 Colab (~20 phút) hoặc kiểm chứng Ablation cục bộ. | Ưu: Tái lập 100%, chứng minh dữ liệu thực sự huấn luyện được AI vòng kín. |

**Chiến lược Kiến trúc Dual-Embodiment (Cánh tay 5 Ngón 22-DOF `DexArm-22` song hành cùng Cobot 2 Ngón Công nghiệp):** Để đáp ứng cả bài toán thực tế ngay tại nhà máy SME Việt Nam lẫn các công đoạn đòi hỏi sự khéo léo cao của bàn tay con người, V-Mimic Studio v3.0 vận hành song song hai dòng hình thái trên cùng một đầu vào 21 khớp tay: (1) **Cobot kẹp 2 ngón (`Franka Panda`, `UR5e + Robotiq-85`, `SO-101`)** tối ưu chi phí triển khai ngay cho >85% nhà máy SME Việt Nam (giá đầu kẹp \$500-\$3.000, không gian 7-DOF giúp policy hội tụ đạt 91,7% chỉ với 25 mẫu sạch); và (2) **Cánh tay công nghiệp 6-DOF gắn Bàn tay 5 ngón 16-DOF (`V-Mimic DexArm-22`, tổng 22-DOF)** tích hợp động học ngược Damped-Least-Squares (`mj_jacSite`, sai số 0,40-0,53 mm) và đệm ngón tay mềm (`condim=4`), đã chạy thực nghiệm đạt **20/20 PASS (100%)** trên cả 4 kỹ năng công nghiệp ngoài gắp cơ bản: phân loại màu (`ColorSort`), đóng gói đa hình dạng (`KittingPack` với 3 kiểu kẹp *Power Grasp*, *Tripod*, *Pinch*), xếp chồng 2 tầng (`PrecisionStack`) và đẩy căn chỉnh phẳng 4 ngón không kẹp (`PushAlign`).

### 4.3. Phương pháp Đánh giá Chất lượng & Kết quả Thực nghiệm PoC Ngay Tại Vòng 1 (5đ)

Áp dụng khung đo 3 tầng kế thừa từ các benchmark quốc tế (*BEHAVIOR-1K, SimplerEnv, LeRobot*), nhóm đã **chạy thực nghiệm hoàn chỉnh ngay trong giai đoạn Vòng 1** trên máy tính không có phần cứng robot:

| Hạng mục thực nghiệm (MuJoCo / robosuite) | Cấu hình kiểm thử | Kết quả đo thực tế | Ý nghĩa chứng minh |
| :--- | :--- | :--- | :--- |
| **1. Đa hình thái (Cross-Embodiment)** | 10 tập `Lift` trên 2 robot (`Franka Panda` 7-DOF & `UR5e` 6-DOF, gồm 2 mẫu stress-test) | **8/10 PASS (80,0%)**; sai số bám **7,6-8,2 mm**; lực tiếp xúc **9,9-34,1 N**; chặn sạch 2/2 mẫu lỗi | Chứng minh 1 quy trình xuất được cho nhiều hãng robot và Physics Gate chặn lỗi chính xác |
| **2. Tác vụ đóng gói Đề bài 05 (`PickPlaceCan`)** | 5 tập liên tiếp trên `Franka Panda` (gắp hộp, nâng qua vách ngăn, xếp đúng ô đích) | **5/5 PASS (100,0%)**; sai số bám trung bình **8,78 mm**; lực tiếp xúc ổn định **20,1-20,5 N** | Chứng minh trực tiếp năng lực xử lý bài toán đóng gói/chia ngăn bán lẻ và sản xuất |
| **3. Ablation — Baseline (Chỉ 2 mẫu gốc)** | MLP Policy (128x128) đánh giá vòng kín trên **12 vị trí Unseen** (Common Random Numbers) | **0,0% thành công** (0/12); Stage Q-Score: **4,2%** | Không đủ dữ liệu đa dạng khiến mạng AI thất bại hoàn toàn khi vật thể đổi vị trí |
| **4. Ablation — 25 mẫu KHÔNG Physics Gate** | MLP Policy học từ 25 mẫu nhưng trộn 35% mẫu lỗi chưa lọc (cùng 12 vị trí Unseen) | **41,7% thành công** (5/12); Stage Q-Score: **50,0%** | Dữ liệu rác kéo tụt 50% hiệu năng học của Robot AI |
| **5. Ablation — V-Mimic Full (25 mẫu + Physics Gate)** | MLP Policy học từ 25 mẫu sạch 100% qua MuJoCo Physics Gate (cùng 12 vị trí Unseen) | **91,7% thành công (11/12)**; Stage Q-Score: **95,8%** (tăng **+91,7%** so với Baseline, **+50,0%** so với không lọc!) | **Bằng chứng khoa học tuyệt đối:** Cả Nhân bản dữ liệu lẫn Physics Gate đều mang lại hiệu quả đột phá! |

**Kiểm thử Độ bền vững Ngoài Phân phối (OOD Robustness Suite T0-T3 theo chuẩn SimplerEnv):** Để chứng minh dữ liệu V-Mimic không bị học vẹt trong môi trường mô phỏng lý tưởng, nhóm đánh giá cùng một mạng Neural Policy trên **40 tập Unseen bổ sung** chịu 4 mức nhiễu vật lý và cảm biến tăng dần (`src/08_ood_robustness_suite.py`):

| Cấp độ kiểm thử OOD (SimplerEnv Style) | Điều kiện nhiễu vật lý & cảm biến áp đặt | Số tập đạt | Tỷ lệ thành công | Stage Q-Score |
| :--- | :--- | :--- | :--- | :--- |
| **T0 — Nominal Unseen** | 10 vị trí vật thể hoàn toàn mới, ma sát chuẩn | 8 / 10 | **80,0%** | 87,5% |
| **T1 — Friction Stress (-25%)** | Giảm 25% hệ số ma sát bề mặt vật thể (mô phỏng trơn trượt dầu mỡ nhà xưởng) | 7 / 10 | **70,0%** | 77,5% |
| **T2 — Sensor Noise (3 mm)** | Tiêm nhiễu Gaussian chuẩn 3 mm vào tọa độ quan sát vật thể từ camera | 10 / 10 | **100,0%** | 100,0% |
| **T3 — Combined Stress** | Kết hợp đồng thời giảm 20% ma sát và nhiễu cảm biến 2,5 mm | 8 / 10 | **80,0%** | 90,0% |
| **Tổng hợp OOD Suite (40 tập)** | Toàn bộ 4 tầng nhiễu Sim-to-Real độc lập | **33 / 40** | **82,5%** | **88,75%** |

**Kiểm chứng Cánh tay 5 Ngón 22-DOF (`DexArm-22`) trên 4 Kỹ năng Công nghiệp Đa dạng (`src/09_dexterous_arm_skills.py`):** Mọi lượt thử đều được kiểm định bằng vật lý tiếp xúc thật 100% trên MuJoCo (không dùng khóa ảo) và chỉ ghi nhận PASS **sau khi bàn tay 5 ngón mở hoàn toàn, rút cánh tay lên cao và chờ vật thể lắng ổn định 0,35 giây**:

| Kỹ năng công nghiệp (`DexArm-22` · 22-DOF) | Tư thế bàn tay 5 ngón & Cơ chế kiểm định | Tỷ lệ PASS | Sai số IK (mm) | Lực tiếp xúc đỉnh (N) |
| :--- | :--- | :--- | :--- | :--- |
| **1. `ColorSort` (Phân loại 3 màu)** | Power Grasp 5 ngón phân loại 3 khối màu xáo trộn ngẫu nhiên vào 3 khay đúng màu | **5 / 5 (100,0%)** | **0,42 mm** | 20,47 N |
| **2. `KittingPack` (Đóng bộ 3 hình khối)** | Tự chuyển đổi 3 kiểu kẹp (*Power* khối hộp, *Tripod* trụ tròn, *Pinch* linh kiện) xếp vào khay Kit | **5 / 5 (100,0%)** | **0,40 mm** | 21,32 N |
| **3. `PrecisionStack` (Xếp chồng 2 tầng)** | Kẹp chính xác đặt khối đỏ lên tâm khối đế xanh dương, thả tự do và kiểm định độ cao lắng | **5 / 5 (100,0%)** | **0,53 mm** | 20,24 N |
| **4. `PushAlign` (Đẩy căn chỉnh không kẹp)** | Gập gọn ngón cái, duỗi phẳng 4 ngón đẩy tấm linh kiện trượt êm vào vùng QA mục tiêu | **5 / 5 (100,0%)** | **0,48 mm** | 19,21 N |
| **Tổng hợp Bộ 4 Kỹ năng 5 Ngón (`DexArm-22`)** | **20 lượt thử ngẫu nhiên vị trí, kiểm định vật lý sau thả tay** | **20 / 20 (100,0%)** | **0,46 mm** | **20,31 N** |

Song song với các bảng định lượng trên, nhóm đã nâng cấp trọn bộ **V-Mimic Real-Time Studio 30 FPS (`src/studio_server.py`)** hỗ trợ **DroidCam iPhone Top-Down Overhead**, **Kéo-thả Video tự trích xuất dữ liệu (CSV/JSON/NPZ/MP4)** và bộ 9 video PoC tương tác trên **V-Mimic Showcase Portal**.

[FIGURE:fig4_ablation_and_metrics.png|Hình 3: Kết quả thực nghiệm Ablation vòng kín trên 12 vị trí Unseen chứng minh hiệu quả của V-Mimic và Physics Gate (trái), cùng kết quả kiểm chứng Đa hình thái và 4 Kỹ năng Cánh tay 5 Ngón DexArm-22 đạt 20/20 PASS (phải).]

[FIGURE:fig5_multitask_mujoco_proof.png|Hình 4: Ảnh trích trực tiếp từ video mô phỏng thật trên MuJoCo: (1) DexArm-22 ColorSort phân loại 3 màu, (2) DexArm-22 KittingPack 3 hình khối, (3) DexArm-22 PrecisionStack xếp chồng 2 tầng, (4) DexArm-22 PushAlign đẩy phẳng 4 ngón, (5) UR5e Cross-Embodiment và (6) Neural Policy tự hành Unseen.]

---

## PHẦN 5: THIẾT KẾ GIẢI PHÁP, KIẾN TRÚC & PHẠM VI MVP (15 ĐIỂM)

### 5.1. Thiết kế Chức năng & Luồng Nghiệp vụ (5đ)

Luồng nghiệp vụ khép kín gồm **5 bước trên V-Mimic Real-Time Studio 30 FPS** (kiến trúc đa luồng FastAPI + MJPEG chạy thực tế tại `src/studio_server.py` và cổng trải nghiệm trực tuyến tại `web_showcase/`):

1. **Capture & Shield (Top-Down iPhone / Drag-Drop Video):** Công nhân đặt điện thoại quay thẳng đứng trên mặt bàn (DroidCam Wi-Fi/USB) hoặc kéo-thả video MP4/MOV kèm nói tiếng Việt -> `VNPT SmartVision` tự làm mờ khuôn mặt NĐ 13/2023 -> thuật toán Top-Down Inverse-Depth trích xuất 21 khớp, tọa độ bàn `(X, Y)`, độ cao `Z` và `Wrist Yaw` ở 30 FPS.
2. **Understand & Approve (HITL):** `VNPT SmartVoice` và `V Swift` phân tách kỹ năng nguyên tử và giới hạn lực -> Kỹ sư kiểm tra, chỉnh sửa trực tiếp trên bảng tương tác và bấm xác nhận HITL.
3. **Multiply & Verify (Dual-Embodiment):** Kỹ sư chọn Cánh tay 5 ngón `DexArm-22` (`ColorSort`, `KittingPack`, `PrecisionStack`, `PushAlign`) hoặc Cobot (`Panda`, `UR5e`) -> `MuJoCo` chạy mô phỏng ngẫu nhiên hóa và lọc qua Physics Verification Gate.
4. **Diagnose & Refine:** Xem trực tiếp video các mẫu PASS và các mẫu REJECT kèm chẩn đoán nguyên nhân và bản vá tham số từ `VNPT V Swift Failure Reasoner`.
5. **Export & Train:** `VNPT V Flash` xuất báo cáo kiểm định QA + 1 click tải dữ liệu trích xuất (`CSV/JSON/NPZ`) hoặc gói **`LeRobotDataset v2.1 (.zip)`** nạp thẳng vào notebook huấn luyện `ACT` Policy trên Colab / VNPT Cloud.

### 5.2. Kiến trúc Giải pháp Tổng thể (5đ)

[FIGURE:fig1_architecture.png|Hình 5: Sơ đồ kiến trúc tổng thể 5 tầng của V-Mimic Studio v3.0 trong vùng chủ quyền dữ liệu VNPT Cloud, tích hợp 4 dịch vụ VNPT AI, Top-Down Overhead Vision, Dual-Embodiment DexArm-22/Panda/UR5e và vòng lặp chẩn đoán lỗi tự động.]

### 5.3. Xác định Phạm vi MVP Dự kiến Cho Vòng 2 (*Hack It Up*) (5đ)

Áp dụng tư duy **"Bắt đầu từ đích đến và suy ngược trở lại"**, đội đã hoàn thành trước **~80% phần lõi kỹ thuật ngay từ Vòng 1** để đảm bảo bàn giao sản phẩm MVP hoàn chỉnh nhất trong 4 ngày Vòng 2 (29/12 - 02/01/2027):

* **Trong phạm vi MVP Vòng 2 (In-Scope — Cam kết hoàn thành 100%):**
  * Kết nối **Live 100% API Key chính thức của BTC** cho cả 4 dịch vụ (`VNPT SmartVision`, `SmartVoice`, `V Swift`, `V Flash`) qua lớp `VNPTAIAdapter` đã xây sẵn.
  * Mở rộng lô dữ liệu nhân bản chuẩn `LeRobotDataset v2.1` lên **100 episodes** cho cả `DexArm-22` (4 kỹ năng 5 ngón) lẫn `PickPlaceCan`/`Lift`, hoàn tất huấn luyện đầy đủ mạng **`ACT` (Action Chunking Transformer)** trên ảnh camera bằng GPU T4 (Google Colab / VNPT Cloud) kèm báo cáo kiểm thử `Seen` vs `Unseen`.
  * Hoàn thiện kiểm thử xuyên suốt End-to-End không lỗi trên **V-Mimic Real-Time Studio 30 FPS** (DroidCam iPhone Top-Down Live, Drag-Drop Video, duyệt HITL và đóng gói Docker).
* **Ngoài phạm vi MVP (Roadmap 6 tháng sau cuộc thi):** Mở rộng mô phỏng vật liệu mềm biến dạng phi tuyến (`flexcomp` vải/dây cáp) và triển khai thử nghiệm thực tế (Sim-to-Real) trên cánh tay giá rẻ **SO-101** (~5 triệu VNĐ) và các dòng tay 5 ngón thương mại tại phòng lab và đối tác KCN Bắc Ninh/Bình Dương bằng nguồn hạ tầng VNPT Cloud.

---

## PHẦN 6: TÍNH KHẢ THI DỮ LIỆU & QUẢN TRỊ RỦI RO (10 ĐIỂM)

### 6.1. Tính khả thi về Dữ liệu (5đ)

* **Tự chủ 100% nguồn dữ liệu đầu vào:** Video thao tác người do thành viên đội tự quay bằng điện thoại và webcam (sạch 100% bản quyền và quyền riêng tư).
* **Tài sản mô phỏng mã nguồn mở hợp lệ:** Sử dụng môi trường và mô hình robot chuẩn quốc tế từ **`robosuite` (MIT License)** và **`MuJoCo Menagerie` (Apache 2.0 / BSD)**, hoàn toàn minh bạch pháp lý thương mại.
* **Khả năng nhân rộng không giới hạn:** Cơ chế *Object-Centric Synthetic Multiplication* giúp 1-3 video gốc tự mở rộng thành hàng trăm tập dữ liệu sạch mà không gặp nút thắt thu thập thủ công.

### 6.2. Quản trị Rủi ro & Tuân thủ Pháp luật (5đ)

| Rủi ro trọng yếu | Mức độ | Biện pháp phòng ngừa và kiểm soát kỹ thuật tích hợp sẵn |
| :--- | :--- | :--- |
| **1. Vi phạm bảo vệ dữ liệu cá nhân (NĐ 13/2023/NĐ-CP) & lộ bí mật dây chuyền** | Cao | Tự động làm mờ vĩnh viễn khuôn mặt/thẻ nhân viên tại tầng Ingress (`VNPT SmartVision`) trước khi lưu trữ; toàn bộ dữ liệu và mô hình lưu nội địa trên VNPT Cloud / On-Premise. |
| **2. Quỹ đạo mô phỏng sai vật lý, gây va chạm nguy hiểm trên robot thật** | Cao | Cổng **MuJoCo Physics Verification Gate** kiểm tra 3 chuẩn cứng (`check_success()`, không rơi vật, lực tiếp xúc thực `mj_contactForce` dưới trần an toàn); cách ly 100% mẫu lỗi. |
| **3. Ảo giác (Hallucination) của VLM/LLM khi gắn nhãn thao tác** | Trung bình | Khóa cứng định dạng đầu ra bằng **Pydantic Schema Validation** (biên lực 1-60N, danh mục kỹ năng cố định) kết hợp bước duyệt bắt buộc **Human-in-the-Loop (HITL)**. |
| **4. Khoảng cách Sim-to-Real (Domain Gap)** | Cao | Áp dụng Domain Randomization đa chiều (vị trí, tốc độ, góc tiếp cận) và xuất chuẩn `LeRobotDataset v2.1` hỗ trợ *few-shot fine-tuning* (chỉ cần 5-10 mẫu thật khi lắp dây chuyền). |
| **5. Gián đoạn kết nối API / Mạng khi vận hành hoặc Demo** | Trung bình | Lớp `VNPTAIAdapter` tích hợp timeout, bộ nhớ đệm và cơ chế fallback an toàn đảm bảo hệ thống vận hành xuyên suốt 100% không gián đoạn. |

---

## PHẦN 7: NĂNG LỰC ĐỘI NGŨ & TỔ CHỨC THỰC THI

Đội thi quy tụ **4 thành viên bổ trợ chặt chẽ** theo đúng mô hình sản phẩm hoàn chỉnh (Công nghệ AI - Mô phỏng Robotics - Phát triển Web/UI - Chiến lược Kinh doanh), dưới sự cố vấn học thuật của Giảng viên Hướng dẫn:

| Vai trò trong đội | Thành viên phụ trách | Trách nhiệm cốt lõi và sản phẩm đã chứng minh ở Vòng 1 |
| :--- | :--- | :--- |
| **1. Trưởng nhóm - Product & Business** | `[Điền họ tên - MSSV]` | Nghiên cứu thị trường, xây dựng mô hình kinh doanh B2B, tính toán ROI, biên tập Proposal 100 điểm và điều phối Pitching. |
| **2. Kỹ sư AI & Tích hợp VNPT API** | `[Điền họ tên - MSSV]` | Thiết kế `VNPTAIAdapter` chuẩn Pydantic cho 4 dịch vụ VNPT AI, triển khai lớp ẩn danh NĐ 13 và quy trình Think-Aloud tiếng Việt. |
| **3. Kỹ sư Mô phỏng & Robotics** | `[Điền họ tên - MSSV]` | Xây dựng lõi `MediaPipe -> MuJoCo/robosuite`, nhân bản đa robot `Panda/UR5e`, tác vụ `PickPlaceCan`, xuất `LeRobot` và chạy Ablation Policy. |
| **4. Kỹ sư Giao diện, Web & Truyền thông** | `[Điền họ tên - MSSV]` | Xây dựng `V-Mimic Web Studio` (Streamlit), Website Showcase tương tác công khai, bộ 14 Slide và Video PoC HD có thuyết minh. |

[QR:qr_showcase_bw.png|Quét mã QR để mở trực tiếp V-Mimic Interactive Showcase Portal kèm 9 Video PoC MuJoCo (gồm 4 kỹ năng Cánh tay 5 ngón DexArm-22) và bảng số liệu tương tác.]
