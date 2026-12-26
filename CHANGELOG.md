# Nhật Ký Cập Nhật Dự Án — V-Mimic Studio (CHANGELOG)

> **VNPT AI Hackathon 2026 ("Sovereign Intelligence, NOW!") — Track 1: The Dreamer (Đề bài 05: Physical AI)**
> Tài liệu theo dõi tiến độ chính thức dành cho toàn bộ thành viên đội thi và Giảng viên Hướng dẫn.

---

## Chuẩn hóa Vòng 1 & Thiết kế lại 12 Slide tối giản VNPT Deep-Blue (26/12/2026)
* **Đặt VNPT AI làm ưu tiên số 1 trong chế độ `auto` (`src/parcel_sorting/llm_client.py`, `config.py`, `.env.example`):** Đổi thứ tự `LLM_LABELS` thành `("vnpt", "local", "gemini")` đúng chủ đề *"Sovereign Intelligence, NOW!"* và bổ sung bài test tự động `test_auto_mode_prioritizes_vnpt_ai_over_local_and_gemini` (tổng kho đạt **`268/268` ca pytest PASS**).
* **Thống nhất điều hướng 1 nền tảng (`src/studio_ui/index.html`, `parcel.html`):** Phân rõ 3 phân hệ (*Trạm VNPT Lõi v10.1*, *Điều phối Đa kiện · Khiên Vật Lý*, *Lab 5 Ngón R&D*).
* **Thiết kế lại toàn bộ 12 Slide tối giản, thuần tiếng Việt (`src/export_pitch_pptx.py` → `Slide_V-Mimic_Studio_VNPT_AI_2026.pptx` & `.pdf`):** Cắt giảm ~65% chữ, nền VNPT Deep-Blue, đồ họa dữ liệu tối giản, bổ sung đủ bảng So sánh cạnh tranh (Slide 3), `LeRobot v2.1` (Slide 5), kết quả 2 chiều `109/115` + `85/115` sạch & thanh trung thực giới hạn (Slide 7), `400/400` E-Stop & `42/50` sự cố (Slide 8), Khiên Panda `420/420` & `0,0 N` (Slide 9), MVP gói 3 món (Slide 10), và `TAM–SAM–SOM` + `131 bộ/ngày` + Lab 5 ngón (Slide 11).
* **Đồng bộ tuyệt đối số liệu & tài sản Vòng 1 (26/12/2026):** Đồng bộ `100%` số liệu giữa Proposal VI/EN, 12 Slide VNPT Deep-Blue, `web_showcase/index.html`, `README.md`, `HANDOVER`, `team_docs/01..06` (`~8,5 triệu` FTTH VNPT, `4,2 tỷ` bưu gửi/năm, IFR `162/10k`, TAM Cobot `\$2,3–4,0 tỷ` / Physical AI `\$6,4–42 tỷ`, SOM `20–40 trạm`, `268/268` pytest, thứ tự ưu tiên **VNPT AI #1**); giữ thống nhất bản video trạm 36,4s stereo có nhạc nền `V-Mimic_Station_Demo.mp4` trên cả `proposal_round1/` và `web_showcase/`, và dọn bỏ 2 file video dư (`V-Mimic_Station_Demo_Voiced.mp4`, `V-Mimic_PoC_Highlight_silent.mp4`).

---

## Parcel Sorting (25/12/2026): ra lệnh bằng tiếng Việt cho Franka Panda, LLM chọn từng bước
* **Trang mới `/static/parcel.html`:** trạm giao nhận mô phỏng với 6 kiện, 4 khay, cánh tay Franka Panda, 4 góc camera. Mở từ link **Parcel Sorting** trong Studio.
* **LLM tự quyết từng bước** (`src/parcel_sorting/`): Gemini, LLM cục bộ, VNPT, hoặc bộ luật offline khi không có mạng. Màn hình luôn ghi ai đang quyết định.
* **Ba lớp LLM không vượt được:** Physics Envelope chặn hoặc siết lệnh nguy hiểm, E-Stop không đi qua LLM, Physics Gate đo để biết đã xong thật chưa.
* **Experience Vault riêng:** chỉ nhớ phiên sạch, chỉ dùng lại sau khi chạy thử đạt trên 6 bàn khác nhau.
* **Kiểm chứng:** 145/145 test đạt. Benchmark 532 lượt, 14 kịch bản: 420/420 lượt held-out đúng kỳ vọng, 0 lượt nguy hiểm. Chi tiết và kết quả âm: [V_MIMIC_PARCEL_BENCHMARK.md](./V_MIMIC_PARCEL_BENCHMARK.md).
* **Không đổi** trạm v10/v10.1, Studio v9.0 và số liệu đã đóng băng. Nhật ký v10/v10.1 nằm trong [docs/overnight_upgrade/](./docs/overnight_upgrade/) và [docs/v10.1_upgrade/](./docs/v10.1_upgrade/).

---

## Bản v10.1, cập nhật 25/12/2026 — Chạy hai chiều, hỏi lại trước khi đổi quy tắc
* **Sửa lỗi đánh rơi đồ:** giới hạn tốc độ mang ở 0,35 m/s.
* **Sửa hai lỗi nhìn:** tay robot dời khỏi khung hình trước khi nhìn; góc xoay của hộp cáp gần vuông tính theo cạnh hộp.
* **Studio hỏi lại:** câu lệnh trái bài đã dạy phải được xác nhận, trong lúc chờ robot không chạy. Kiểm định lại dùng đúng quy tắc mới.
* **Sửa nút dạy mặc định:** câu mẫu "khay đỏ bên trái" từng bị coi là mâu thuẫn, làm kỹ năng bị loại 0/5. Giờ hai cách tả cùng một khay được chấp nhận.
* **Studio ổn định hơn:** sửa lỗi sập khi vẽ hình và lỗi ghi hình trước khi cảnh sẵn sàng.
* **Hiểu câu "từ khay A sang khay B":** khay sau chữ "từ" là nguồn, không phải đích.
* **Sửa lỗi ném rơi đồ khi bị chặn đường hoặc khay bị dời:** tay lùi lại quá nhanh nên văng món đang cầm; giờ nhấc lên chậm và giữ nguyên góc. Khi bị quấy giữa chừng, robot hoàn thành 44/50 lượt (trước là 31/50), nhìn bằng camera 42/50.
* **Đo lại hai chiều:** 112/115 (tay 7 bậc), 109/113 (tay 6 bậc), 109/115 (camera mô phỏng).
* **Ra lệnh bằng lời nói ở trạm robot:** bật micro rồi nói "chuyển modem sang khay xanh", "chuyển nó sang khay đỏ", "làm ngược lại". Robot nhắc lại điều nó hiểu và chỉ chạy khi được đồng ý. Nói "dừng" thì dừng khẩn cấp ngay, kể cả khi robot đang chạy. Micro tạm dùng dịch vụ nhận giọng nói của trình duyệt.
* **Chỉ tay để chọn món và khay:** webcam nhìn từ trước mặt hoặc nhìn xuống tấm lót A3 in từ Studio. Giữ yên ngón trỏ để chọn, rồi nói "bỏ cái này vào đây". Hai món sát nhau thì robot hỏi lại. Ảnh webcam xử lý trên máy chạy Studio, không lưu.
* **Robot nhớ nhiều món:** dạy món mới không làm mất món cũ; món chưa dạy thì robot từ chối. Chạy xong, tay robot dời ra để camera nhìn rõ bàn.
* **Đo phần chỉ tay bằng bàn tay dựng 3D:** 92/120 lần trúng món hoặc khay, 28 lần không đọc được tay, không lần nào nhầm. Chưa thử với người thật, webcam thật và giọng nói thật. Ở trạm robot chưa trả được món về mặt bàn, chỉ chuyển giữa hai khay.
* **Bản thử gói thiết bị (chưa có trong Studio):** xếp modem, hộp cáp và nguồn vào một hộp rồi trả về chỗ cũ. Nhìn bằng camera mô phỏng: đủ gói 24/25, trả đủ 18/24. Đây là phần nền cho MVP Vòng 2 "tạo gói bằng cách nói và chỉ tay".
* **Studio cho xem robot chuyển động** trong lúc chạy, thay vì chỉ hiện hình cuối.
* **Sửa giao diện Studio:** dòng nhật ký dài không còn đẩy rộng trang, thông báo không còn hiện ký tự lạ `&quot;`, ô xuất dữ liệu không còn lộ đường dẫn thư mục của máy.
* **Video đủ tính năng** `proposal_round1/V-Mimic_Full_Demo.mp4`, quay bằng `src/record_feature_demo.py`: bấm Studio thật, chỗ nào tua nhanh đều có ghi trên hình.
* **Hồ sơ Vòng 1 viết lại** theo điểm giao dịch, song ngữ; trang giới thiệu và video mô phỏng mới.
* **Kiểm thử tự động `v10.1/v9.0`:** **`122/122` bài pytest** (`48` bài ngày 24/12 + `28` bài sửa lỗi trạm + `46` bài nói & chỉ tay). Cộng với `145` bài `Parcel Sorting` là **`267/267`** theo hồ sơ hợp nhất *(lưu ý `test_v60` từng trượt trên Python 3.12 Windows — xem `docs/parcel_sorting/BLOCKERS.md`)*.

---

## Phiên bản v10.1 (24/12/2026) — Nâng Cấp Theo Kiểm Toán Độc Lập Codex (`I1–I17`)
* **Xử lý / ghi nhận trọn bộ 17 phát hiện kiểm toán `I1–I17` (`docs/v10.1_upgrade/`):** `SafeExecutionBoundary` thống nhất; E-stop không khóa `threading.Event` (**`400/400`**, `0` lệnh sau latch, `0` tick, `14` cảnh báo `QACC`); cổng bundle bất biến SHA-256 chặn HTTP `409`; tách `ACT-mini` (`190.373` tham số) theo nguyên episode (`zero_episode_overlap=true`, `val_loss 0,4119 → 0,1785`); dừng an toàn không tự đổi khay (**`40/40`** đối nghịch đúng, **`24/24`** ca xung đột/thiếu khay/JSON lỗi dừng); kiểm chứng hình thức Python BFS `P1–P7` (`32` quy tắc, `325` trạng thái, `814` chuyển tiếp; `verifyta` chưa cài); gắn nhãn nguồn VNPT theo từng request (`LIVE_VNPT` / `LOCAL_HEURISTIC` / `MOCK_CONTRACT`).
* **Kết quả kiểm toán 24/12 (`v10_1_27e9317779`):** `48/48` pytest PASS, đối soát `480/480` dòng JSONL (`0` lệch). Lần đo 1 chiều trước bản vá tốc độ mang `0,35 m/s` có `clean_completion = 2,5%–5,0%`; `ACT-mini` & Failure Memory chưa vượt planner cố định (`McNemar p = 1,0`).

---

## Phiên bản v10.0 (24/12/2026) — Trạm Chuẩn Bị Thiết Bị Internet VNPT & Kiến Trúc 2 Tầng
* **Chuyển trục Hero MVP sát Đề bài 05:** dựng Trạm chuẩn bị thiết bị VNPT (`vnpt_modem`, `power_adapter`, `cable_pack`, `sim_kit`, `vnpt_arm_7dof` & `compact_arm_6dof`), nhận thức RGB-D (`1,46 mm`), Object-Centric Skill, ACT-mini, phục hồi BT, Safety Monitor, Verified Vault và Active Clarifier (`33/33` pytest PASS).
* Đóng băng dữ liệu gốc tại `outputs/v10_benchmarks/` và lưu hồ sơ tại `docs/overnight_upgrade/` *(ghi chú kiểm toán: các số `95%/100%` cũ của `v10.0` đã được thay bằng chuẩn đánh giá nghiêm ngặt hơn ở `v10.1`)*.

---

## Phiên bản v9.0 (23/12/2026) — Sửa Sai Quỹ Đạo Bằng Lời Nói, Kho Kinh Nghiệm Tự Học (`Experience Vault`) & Tự Nhận Diện Live Recall (`< 2 ms`)
* *(Ghi chú kiểm toán 24/12/2026: xem `docs/overnight_upgrade/AUDIT_REPORT.md` — phát hiện lỗ hổng ở fallback VNPT, export 0-pass và `14_voice_intent_repair.py` bỏ qua demo gốc ở nhánh `pick_and_place`, đã được khắc phục từ `v10.0`/`v10.1`.)*
* **Hoàn thiện kiến trúc 2 vòng lặp khép kín *Talk · Show · Heal · Remember · Recall*:**
  * **Vòng lặp 1 (Dạy + Lời nói → Tự sửa sai → Nhân bản → Ghi nhớ):** Thu lời nói tiếng Việt song song lúc quay (`Web Speech API vi-VN` + cổng **`VNPT SmartVoice STT`**) → **`VNPT V Swift (120B)`** phân giải mục đích thật (`VoiceIntentSpec`, hỗ trợ cả *Emote 5 ngón* lẫn *thao tác vật lý công nghiệp*) → Chạy lại bản gốc trong MuJoCo để chẩn đoán lỗi CV/độ sâu webcam → **`14_voice_intent_repair.py`** tự sửa quỹ đạo bảo toàn phong cách người (Sim-in-the-Loop + render video **`before_raw.mp4`** đối chiếu Trước/Sau) → Nhân bản song song `30–300` lượt với **piecewise MimicGen** → **`VNPT V Flash (35B)` AI Critic 5 Trục** chọn Best-of-N & xuất gói **`LeRobotDataset v2.1`** kèm `meta/voice_intent.json`.
  * **Vòng lặp 2 (Nhớ & Tự chạy chuẩn ở các lần sau):** **`15_experience_vault.py`** lưu **Quỹ Đạo Vàng 48-DOF** (`golden_traj.npz`), **Chữ Ký CV 16 Chiều** (bản thô lẫn bản sửa chuẩn), và cập nhật dần **sai lệch hệ thống của webcam (`global_cv_bias`, EMA `α=0,35`)**. Lần sau người dùng làm lại cử chỉ đã học (như vẫy tay *"Say Hi"*), **`LiveSkillRecognizer`** (`< 2 ms/frame`, chống rung **Hysteresis 5 khung hình**) tự nhận diện và gọi thẳng Quỹ Đạo Vàng mượt mà mà không cần bắt chước mơ hồ.
* **Nâng cấp thao tác kẹp 5 ngón thật *Thumb-Backstop-First Pick-Lift-Drop* (`src/14_voice_intent_repair.py`)** tự động chặn ngón cái trước → kẹp cúp 5 ngón → nhấc `11,5 cm` vượt thành rổ `4,6 cm` → thả đúng tâm rổ đích, kết hợp **piecewise MimicGen** (`w=1.0` tới `t=0.60`, chuyển mượt về `0.0` tại `t=0.82`).
* **Kiểm chứng thực nghiệm Ablation thật trên MuJoCo (`outputs/benchmark_v1/v90_repair_and_recall_ablation.json`):**
  * **Kịch bản A (`Say Hi` bị CV lỗi cụp ngón 57° + lật cổ tay 54°):** Bản thô **`0/12 (0,0%)`** → AI Sửa Sai **`20/20 PASS (100,0%)`**, điểm **`94,3/100`**, sai số ngón giảm **`57° → 8°`**, bảo toàn phong cách **`87,1%`**, **`LiveSkillRecognizer` tự nhận diện sóng vẫy nhiễu mới `94,0%` (`0` nhận nhầm trên tay xòe đứng yên & nắm đấm)**.
  * **Kịch bản B (`Gắp bóng đỏ bỏ rổ đỏ` bị lệch độ sâu webcam `5,5 cm` ngang & `4,5 cm` cao):** Bản thô **`0/12 (0,0%)` (`12,3 cm`)** → AI Sửa Sai **`13/20 PASS (65,0%)`** dưới nhiễu DR gắt (`±2,6 cm XY`, `±20% ma sát`, `±15% khối lượng`), điểm **`86,1/100`**, **`1,1 cm` chính giữa lòng rổ đỏ**, bảo toàn phong cách **`95,2%`**.
* **Nâng cấp Backend FastAPI (`src/studio_server.py`, `/health v9.0`), Giao diện Studio (`src/studio_ui/`) & Web Showcase (`web_showcase/`):**
  * Bổ sung endpoint `/api/voice/transcribe`, `/api/vault`, `/api/vault/toggle_recall`, `/api/vault/trigger/{vault_id}`, `DELETE /api/vault/{vault_id}`.
  * Thêm **Mic lời nói `vi-VN` live**, thanh phụ đề trực tiếp, **4 chip câu mẫu 1-click**, badge nổi **`RECALL ĐÃ HỌC`**, khu vực **Kho Kinh Nghiệm Tự Học** (`▶ Chạy trên Tay 3D`), và công tắc xem video **`Sau AI Sửa (Best)` / `Trước Sửa (Bản Gốc)`** ngay trong Thư viện Simulation.
* **Kiểm thử tự động mở rộng lên 21/21 PASS (`tests/test_pipeline.py`).**
* **Đồng bộ toàn bộ tài liệu & hồ sơ nộp Vòng 1 lên `v9.0` (24/12/2026):** `README.md`, `HANDOVER_A_TO_Z_FOR_NON_TECH_LEAD.md`, `proposal_v_mimic_full.md` & `Proposal_V-Mimic_Studio_VNPT_AI_2026.docx` (thuần trắng đen), `Slide_V-Mimic_Studio_VNPT_AI_2026.pptx` (12 Slide Keynote), `team_docs/01..05` & `zalo_update_message.txt`, `CHECKLIST_NOP_BAI_VONG_1.md`, `slide_outline_and_script.md`, `DEPLOY_FREE_CLOUD.md` và `web_showcase/DEPLOY_GUIDE.md`.

## Phiên bản v8.1 (23/12/2026) — Video Thuyết Minh 3D Full HD 1080p & 4 Video Đồ Họa Chuyển Động Trực Tiếp Trên Web
* **Dựng mới toàn diện Video Thuyết Trình Full HD 1080p có thuyết minh giọng Việt Neural TTS (`proposal_round1/V-Mimic_PoC_Highlight.mp4`, `src/render_poc_video.py`, `95,3 giây · 8 Hồi · 1920×1080 · 30 FPS`):**
  * Kết hợp phong cách điện ảnh **Obsidian Minimalist + Kinetic Typography (đếm số động)** + **Animation 3D MuJoCo CAD thật** + **Video rollout vật lý thật (`22/30 PASS` 48-DOF, 4 kỹ năng Shadow-24, Physics Gate & Ablation `+91,7%`)**.
  * Thuyết minh giọng Việt tự nhiên **`vi-VN-NamMinhNeural`** khớp trọn từng phân cảnh kèm nhạc nền ambient êm (`-22 dB`) và đóng gói chuẩn phát trực tiếp (`H.264 yuv420p + AAC + faststart`).
  * Bổ sung bản tối ưu web 720p (`web_showcase/assets/videos/V-Mimic_PoC_Highlight.mp4`) nhúng trực tiếp thành khung **Official Pitch Reel** ngay trên trang Showcase Vercel.
* **Thay thế hoàn toàn 4 ảnh bản vẽ tĩnh bằng 4 Video Đồ Họa Chuyển Động 3D lặp mượt (`src/generate_motion_graphics.py`, đồng bộ vào `proposal_round1/motion_graphics/` & `web_showcase/assets/motion/`):**
  * `motion_01_shadow_cad_turntable.mp4`: Xoay 360° CAD thật **Shadow Hand E3M5** kèm tự chuyển 5 tư thế (`Open · OK Pinch · Peace V · Power Grasp`) & thanh đo gập 5 ngón trực tiếp.
  * `motion_02_video_to_motion_pipeline.mp4`: Đồ họa chuyển động 5 tầng từ khung xương 21 khớp 0 USD → SO(3) ±180° → MuJoCo 48-DOF → lưới nhân bản ×300 & Physics Gate → LeRobot v2.1.
  * `motion_03_palm_flip_180_animation.mp4`: Animation 3D song song (Front Cam + Top-Down Cam) chứng minh xoay liên tục **Tay Ngửa 0° ↔ Nghiêng 90° ↔ Tay Úp 180°** kèm khớp độc lập MCP Hook ↔ PIP Claw.
  * `motion_04_5maps_flythrough.mp4`: Bay 3D qua trọn 5 bản đồ tác vụ công nghiệp của Zero-Code Skill Factory.
* **Nâng cấp Website Showcase (`web_showcase/`) hỗ trợ phát vòng lặp `<video autoplay loop muted playsinline>` + Lightbox video toàn màn hình** (vẫn giữ nút `PNG CAD ↗` mở bản vẽ tĩnh 1920×1080 cho in ấn Proposal/Slide).
* **Kiểm thử tự động đạt 20/20 PASS (`tests/test_pipeline.py`)** xác minh đầy đủ 4 video đồ họa 3D, bản Master 1080p và bản Web Pitch Reel.

## Phiên bản v8.0 (23/12/2026) — Phân Biệt Tay Ngửa ↔ Úp Đủ ±180°, Giao Diện Obsidian Minimalist & 4 Bản Vẽ CAD / Cơ Chế Trực Quan
* **Khắc phục triệt để lỗi không phân biệt được Tay Úp ↔ Tay Ngửa (cả Front Cam lẫn Top-Down Cam):**
  * Mở rộng biên xoay cẳng tay (`arm_l/r_jyaw` ở `fixed_bench`, `arm_l/r_jroll` ở `anchored_reach`, `base_jroll/jyaw` ở `ShadowHand24`) từ `±40°` lên toàn dải **`±195°` (`±3.40 rad`)** kèm giải gói góc liên tục (`_unwrap`) tránh giật qua biên `±180°`.
  * Tách đúng 2 góc tham chiếu `forearm_roll_up` (0° = Tay Ngửa trên `fixed_bench`) và `forearm_roll_down` (0° = Tay Úp gắp vật trên bàn `anchored_reach`, ±180° = Lật ngửa hoàn toàn!), giảm ngưỡng MediaPipe xuống `0.38` giúp quay từ trên xuống nhận tốt cả tay úp lẫn tay ngửa, đồng thời hiển thị badge trực tiếp **`NGỬA · 0°` ↔ `NGHIÊNG · 90°` ↔ `ÚP · 180°`** trên Studio Capture!
* **Thiết kế lại toàn diện UI/UX theo phong cách Obsidian Minimalist hiện đại (đồng bộ phong cách Portfolio Robotics):**
  * Thiết kế lại **`web_showcase/`** nền đen Obsidian `#030305` kèm nền bokeh starfield, thanh điều hướng Floating Pill căn giữa có chấm trắng active, bảng thông số hairline Key-Value, 4 bản vẽ kỹ thuật có phóng to Lightbox toàn màn hình.
  * Nâng cấp **`src/studio_ui/`** đồng nhất phong cách Obsidian + JetBrains Mono + Floating Pill Tabs + badge hướng tay Ngửa/Úp thời gian thực.
* **Bộ 4 Bản vẽ CAD Tay Robot Thật & Cơ chế Hoạt động độ phân giải cao (`1920×1080`, `src/generate_engineering_plates.py`):**
  * `plate_01_shadow_hand_cad_blueprint.png`: Bản vẽ 4 góc nhìn CAD STL thật của Shadow Hand E3M5 kèm chú thích khớp & xúc giác.
  * `plate_02_video_to_motion_mechanism.png`: Sơ đồ trực quan 5 tầng từ Video 0 USD → SO(3) IK → MuJoCo 48-DOF → Nhân bản ×300 & Physics Gate → LeRobot v2.1.
  * `plate_03_palm_flip_and_phalanx_proof.png`: Kiểm chứng vật lý thật lật tay Ngửa ↔ Úp 180° (Front & Top-Down) + MCP/PIP độc lập.
  * `plate_04_bimanual_5maps_industrial.png`: 5 bản đồ tác vụ công nghiệp 3D của Zero-Code Skill Factory.
  * Nhúng trực tiếp vào **12 Slide Keynote (`Slide_V-Mimic_Studio_VNPT_AI_2026.pptx`)**, **Proposal Word trắng đen (`Proposal_V-Mimic_Studio_VNPT_AI_2026.docx`)** và **Website Showcase** (hạn chế chữ, tối đa trực quan cho BGK).
* **Kiểm thử tự động mở rộng lên 20/20 PASS (`tests/test_pipeline.py`)** (thêm bài test `test_v80_full_180_palm_up_palm_down_and_engineering_plates`).

## Phiên bản v7.3 (23/12/2026) — Sửa Triệt Để Theo Dõi Trái↔Phải, Lên↕Xuống & Khớp Ngón Tay Trên Webcam Thật
* **Khắc phục triệt để lỗi bàn tay robot không di chuyển Trái↔Phải / Lên↕Xuống (`src/12_bimanual_shadow_workstation.py` + `src/studio_server.py`):**
  * Nâng cấp chế độ mặc định **`Khóa cẳng tay (fixed_bench)`** từ khóa cứng `5 mm` thành **Ray trượt titan cố định trên bàn** cho phép trượt mượt **Trái↔Phải**, **Lên↕Xuống**, **Gần↔Xa** & xoay cổ tay trực tiếp theo vị trí bàn tay trên Webcam mà vẫn giữ 2 tay gọn gàng trong khung hình, không bay lung tung hay va chéo nhau!
  * Nâng cấp chế độ **`2 Tay vươn gắp (anchored_reach)`** & **`1 Tay Cận 24-DOF`**: tự căn tâm `cx_ref = 0.50` khi chỉ giơ 1 tay giúp quét trọn toàn bộ mặt bàn dễ dàng; hiển thị thanh trượt **`Độ nhạy lên / xuống (Z)`** ở mọi chế độ.
* **Khắc phục lỗi đảo trục `x_axis` trên Tay Phải qua Webcam lật gương & nâng cấp bắt chước từng ngón tay (`SingleHandPhalanxRetargeter`):**
  * Sửa lỗi tính `x_axis = cross(y_dorsal, z_axis)` làm đảo ngược trục ngang ngón cái/dạng ngón trên mọi **Tay Phải khi bật Mirror** — thay bằng trực giao hóa `+x_thumb` chuẩn xác (đã kiểm chứng hình ảnh thực 6 tư thế: **Trái + Xòe rộng, Phải + Nắm đấm, Lên + Peace V, Xuống + OK Pinch, Co riêng 1 ngón trỏ, 2 tay đồng thời Thumbs Up + Rock On**).
  * Chống đảo dấu gập MCP khi MediaPipe lật chiều sâu Z hoặc nghiêng góc tay, tăng tốc phản hồi `OneEuroFilter(6.0, 0.55)`.
* **Tối ưu luồng Camera & Browser Webcam (`src/studio_server.py` + `src/studio_ui/app.js`):**
  * Đồng bộ theo sự kiện khung hình mới (`_raw_frame_seq` + `_frame_event`) giúp không chạy thừa MediaPipe trên khung lặp, đánh thức MuJoCo tức thì (`_robot_wake.set()`), bọc `try/except` chống chết luồng Vision và tự động chuyển mượt sang fallback HTTP nếu WebSocket `/ws/camera` bị ngắt bởi proxy Cloud.

## Phiên bản v7.2 (23/12/2026) — Bộ 3 Triển Khai Miễn Phí 0 USD (Cloudflare 1-Click 30 FPS · Google Colab 12,7 GB · Render 24/7 Cloud Lite)
* **Chế độ tiết kiệm RAM `VMIMIC_CLOUD_LITE=1` + Blueprint [`render.yaml`](./render.yaml) cho Render.com Free (512 MB · 0 USD · Link 24/7):**
  * Tự động hạ độ phân giải render OSMesa (`320×236` / JPEG `q=66`), giãn chu kỳ idle (`180 ms`), gọi `gc.collect()` khi chuyển mô hình và chạy **Skill Factory** tuần tự 1 luồng (`n_workers=1`, render Top-1 `360×260`) giúp tránh OOM trên container miễn phí 512 MB RAM.
  * Bổ sung trường `cloud_lite` trong `GET /health` (`version: "7.2"`) và thêm `libgomp1` vào `Dockerfile`.
* **1-Click Public HTTPS 30 FPS từ máy cá nhân ([`start_public_studio.bat`](./start_public_studio.bat) + [`launch_public_studio.ps1`](./launch_public_studio.ps1)):**
  * Tự động tải `cloudflared.exe` chính chủ (không cần tài khoản/thẻ), bật FastAPI MuJoCo 48-DOF, mở đường hầm HTTPS `https://xxxx.trycloudflare.com` và tự copy link vào Clipboard trong 10 giây.
* **1-Click Google Colab Live Studio ([`deploy_colab_live_studio.ipynb`](./deploy_colab_live_studio.ipynb)):**
  * Khởi chạy nguyên bản V-Mimic Studio trên Cloud miễn phí **12,7 GB RAM · 2 vCPU** của Google Colab kèm nút mở link HTTPS công khai trực tiếp.
* **Cập nhật hướng dẫn [`DEPLOY_FREE_CLOUD.md`](./DEPLOY_FREE_CLOUD.md), nút CTA trên Vercel Showcase & mở rộng `tests/test_pipeline.py` kiểm chứng cả 3 cấu hình deploy + `VMIMIC_CLOUD_LITE`.**

## Phiên bản v7.1 (23/12/2026) — Live Studio trên Cloud (Browser Webcam WebSocket + Hugging Face Spaces Docker)
* **Webcam trực tiếp qua Trình duyệt trên Cloud HTTPS (`src/studio_server.py` + `src/studio_ui/`):**
  * Bổ sung chế độ mặc định **`Trình duyệt (Cloud)`** (`getUserMedia` → `480×360` JPEG → WebSocket **`/ws/camera`** kèm ACK 1-byte chống dồn lag và fallback `POST /api/camera/frame`) hỗ trợ cả **Cam Trước (Laptop)** lẫn **Cam Sau (Điện thoại)** mà không cần cài OpenCV cục bộ hay DroidCam.
  * Bổ sung endpoint **`GET /health`** và header chống đệm proxy **`X-Accel-Buffering: no`** cho luồng MJPEG `/api/stream/camera` & `/api/stream/robot`.
* **Đóng gói chuẩn triển khai miễn phí trên Hugging Face Spaces (2 vCPU · 16 GB RAM · 0 USD) & Kết nối Vercel Showcase:**
  * Nâng cấp `Dockerfile` sang `python:3.10-slim-bookworm` (đảm bảo `libosmesa6-dev` cho MuJoCo headless), tạo non-root `user` (UID `1000`), mở cổng `7860`, bổ sung `websockets>=12.0` vào `src/requirements.txt` và cấu hình YAML Docker trên `README.md` kèm hướng dẫn 2 phút `DEPLOY_HF_SPACES.md` *(tệp này hiện không còn trên kho — đã thay bằng `DEPLOY_FREE_CLOUD.md`)*.
  * Giữ `vercel.json` triển khai trang Showcase siêu nhẹ (`web_showcase/`) kèm nút **`⚡ Mở Live Studio 3D (48-DOF)`** cấu hình nhanh qua `web_showcase/studio_config.js`.
* **Kiểm thử tự động mở rộng lên 18/18 PASS (`tests/test_pipeline.py`)** (thêm bài test end-to-end `/health`, `browser_webcam`, WebSocket `/ws/camera` nhận khung JPEG + trả ACK và HTTP fallback `/api/camera/frame`).

## Phiên bản v7.0 (23/12/2026) — 3D Digital Twin Luôn Sống (Always-On), Bắt Chước Ngón Tay 1.0x Thời Gian Thực & Tinh Gọn Sản Phẩm
* **Khắc phục triệt để lỗi không chọn được Map / Tay / Khóa cẳng tay & trình duyệt lưu cache cũ (`src/studio_server.py` + `src/studio_ui/`):**
  * **Always-On Live 3D MuJoCo Digital Twin:** Tách biệt luồng MuJoCo 3D khỏi luồng Camera để mô hình 3D chạy ngay từ giây đầu tiên mở trang web (`~20 Hz` chế độ Preview / `30 Hz` chế độ Live), đánh thức tức thì (`_robot_wake`) khi bấm đổi bất kỳ **Map 3D (5 Map)**, **Chọn Tay (`2 Tay 48-DOF` ↔ `1 Tay Cận 24-DOF`)**, **Khóa cẳng tay ↔ 2 Tay vươn gắp**, **`↺ Reset Map`** hay **kéo xoay 3D Orbit** — không còn cần kết nối camera mới thấy thay đổi!
  * Bổ sung middleware **`Cache-Control: no-store`** cho `/` & `/static/*` cùng cache-buster `?v=7.0` để triệt tiêu 100% tình trạng trình duyệt tải nhầm bản JS/CSS cũ.
* **Xóa sổ hiện tượng ngón tay "đơ / chậm" trên Webcam thật (`src/12_bimanual_shadow_workstation.py` + `src/10_shadow_dexpilot_retargeting.py`):**
  * **Vật lý đúng tốc độ 1.0× thời gian thực (tăng tốc phản hồi 3,3×):** Nâng bước thời gian mô phỏng lên `dt=0.004 × 8 substeps = 0.032s/frame` kết hợp servo ngón phản hồi sắc nét (`kp=8.5, kv=0.35`, 0 rung lắc) và `OneEuroFilter(min_cutoff=4.8, beta=0.38)` — nắm chặt toàn bộ 5 ngón đạt hết biên độ chỉ sau **4 khung hình (128 ms)**!
  * **Hợp nhất giải phẫu 3D + Bù nén chiều sâu 2D (`2D+3D Per-Phalanx Fusion`):** Khắc phục hoàn toàn lỗi MediaPipe webcam đơn kính bị bẹt trục Z khi co ngón hướng về camera (đã kiểm chứng giả lập bẹt 70% trục Z vẫn phân biệt rạch ròi **Peace V, OK Pinch, MCP Hook 90/0/0, PIP Claw 5/90/70, Thumbs Up, Rock On, Wide Splay, Full Fist**).
  * **Khắc phục lỗi lệch site `mid_*` & tăng tốc IK:** Sửa vị trí site khớp giữa về đúng khớp PIP và chỉ kích hoạt Jacobian DexPilot Pinch khi kẹp gần (`< 4.4 cm`), giữ nguyên 100% góc từng đốt ngón. Nhờ servo 1.0× chuẩn xác, tỷ lệ PASS của bài mẫu **Sắp xếp Bóng Đỏ 2 Tay 48-DOF** tăng vọt từ `10/30 (33,3%)` lên **`22/30 PASS (73,3%)` · Điểm `98,4/100` · `1.410 frames` chuẩn `LeRobotDataset v2.1`**!
* **Tinh gọn sản phẩm & cắt bỏ toàn bộ tính năng lỗi thời (Nhẹ & Sắc nét chuẩn Production):**
  * **Xóa bỏ hẳn** ứng dụng Streamlit cũ (`src/app_studio.py`), gỡ `streamlit` khỏi `src/requirements.txt`, đồng bộ `Dockerfile` (bổ sung `COPY assets/` cho Shadow Hand CAD và cổng `8000`).
  * **Lazy-load toàn bộ module nặng (`robosuite`, `02..04`, `07`, `09`, `11`):** Máy chủ khởi động không nạp `robosuite` lúc boot, giảm mạnh RAM và loại bỏ cảnh báo rác.
  * **Rút gọn Web Studio từ 4 tab cồng kềnh xuống 3 tab tinh gọn (`Studio Capture` · `Thư viện Simulation` · `Báo cáo & Benchmarks`):** Bỏ dropdown 7 robot cũ, bỏ tab `Subtasks` thủ công thừa (VNPT V Swift chạy tự động trong Skill Factory), bỏ thanh mô phỏng Panda/DexArm cũ — giảm gần **50% dung lượng HTML/JS** (`index.html` & `app.js`).
* **Kiểm thử tự động mở rộng lên 17/17 PASS (`tests/test_pipeline.py`)** (thêm bài kiểm chứng Always-On 3D switching 0-cam & Webcam 70% Flat-Z 128ms step response) và đồng bộ 100% Proposal Word, Tài liệu Team/GVHD, Cẩm nang A-Z & Website Showcase (**15 video**).

## Phiên bản v6.0 (23/12/2026) — Bàn Thao Tác 2 Tay Cố Định Shadow Hand 48-DOF, 5 Map 3D & Nhà Máy Kỹ Năng Zero-Code (`Simulation Library`)
* **Bàn thao tác 2 tay cố định chuẩn thị trường `Shadow Dexterous Hand E3M5` Trái + Phải (`src/12_bimanual_shadow_workstation.py`, tổng 48-DOF CAD chính hãng `left_hand.xml` + `right_hand.xml`, 12 cảm biến xúc giác `<touch>`):**
  * **2 chế độ gắn cố định trên mặt bàn chuyển tức thì 1 nút bấm:**
    * **`Khóa cẳng tay (fixed_bench)`:** 2 cẳng tay bắt vít cố định vào giá đỡ titan trên bàn (triệt tiêu 100% hiện tượng tay bay lung tung), tập trung hoàn toàn độ mượt & chính xác vào cổ tay và 44 khớp đốt ngón tay.
    * **`2 Tay vươn gắp (anchored_reach)`:** 2 chân đế ray gắn cố định ở 2 góc sau mặt bàn vươn chéo mượt vào vùng thao tác (không che vật thể), tích hợp **2 vòng laser định vị bóng chiếu trên mặt bàn** ngay dưới lòng bàn tay giúp căn độ sâu gắp bóng cực dễ.
  * **Nâng cấp thuật toán bắt chước từng đốt ngón độc lập (`SingleHandPhalanxRetargeter`):** Tối ưu hóa đồng thời **5 đầu ngón (`tip_*`) + 5 đốt giữa (`mid_*`) + DexPilot Pinch** qua Jacobian `mj_jacSite` thực cho cả Tay Trái và Tay Phải — phân biệt hoàn toàn gập riêng đốt gốc **MCP Hook (`90°/0°/0°`)**, riêng đốt giữa/đầu **PIP Claw (`5°/90°/70°`)**, **Peace V**, **OK Pinch**, **Thumbs Up**, **Rock On**, **Vòm ngón út LFJ5** (`~11–14 ms/tay`).
  * **5 Map 3D tương tác vật lý thật (không cần nhập skill có sẵn):** `Sắp xếp bóng màu (ball_sorting)`, `Đóng bộ linh kiện (kitting_bench)`, `Bảng van & nút bấm công nghiệp (control_panel)`, `Bàn rót mẫu Lab (pour_lab)` và `Bàn tự do (free_sandbox)` + nút **`↺ Reset Map`** tức thì.
* **Tự động nhận diện 1 tay hoặc 2 tay (`max_num_hands=2`), góc nhìn thuận mắt cho Webcam Laptop & BlazeFace NĐ 13 (`src/studio_server.py`):**
  * Khi chọn tab **`Webcam Laptop`**, giao diện tự chuyển sang góc nhìn công thái học **`laptop_front`** (Tay Trái bên trái, Tay Phải bên phải thuận mắt) + `Front` + `Mirror`.
  * Thay OpenCV Haar Cascade bằng **MediaPipe `FaceDetection` (BlazeFace)** giúp che mặt chuẩn Nghị định 13 kể cả khi ngược sáng cửa sổ mạnh.
* **Nhà máy Kỹ năng Zero-Code & Thư viện Simulation (`src/13_skill_factory_engine.py` + `src/studio_ui/`):**
  * Quy trình 3 bước hoàn toàn tự do: **Chọn Tay & Kiểu gắn + Chọn 1 trong 5 Map 3D + Chọn Camera → Bấm `● Record` tự thao tác → Đặt tên Skill bất kỳ → Chọn `30 / 100 / 300 lượt` → Bấm `⚡ AI Xử lý & Nhân bản`**.
  * **AI hậu xử lý & nhân bản song song đa luồng MuJoCo C:** Lọc mượt Savitzky-Golay + kẹp vận tốc an toàn `Shadow E3M5` → tự suy luận mục tiêu vật thể/van/nút/cử chỉ (kèm `VNPT V Swift`) → bù tọa độ vật thể kiểu `MimicGen` → chạy song song 30/100/300 mô phỏng ngẫu nhiên hóa vật lý → lọc **Physics Verification Gate** sau khi lắng → lưu thành quả tốt nhất vào **Thư viện Simulation** (`outputs/simulation_library/`).
  * **Dữ liệu đầu ra chuẩn thị trường sử dụng ngay:** Video HD **Best Rollout**, Báo cáo **Audit JSON**, và gói **`LeRobotDataset v2.1 (.zip)`** chứa Apache Arrow `.parquet` + `.mp4` + `meta/info.json` với **đúng tên khớp thương mại `Shadow Hand E3M5` (`lh_WRJ2..lh_THJ1`, `rh_WRJ2..rh_THJ1`)** + bảng ánh xạ sang `Inspire RH56DFX (Unitree G1)` / `LEAP Hand` + lệnh chạy thẳng `lerobot-train --policy.type=act`.
* **Kiểm thử tự động mở rộng lên 16/16 PASS** (`tests/test_pipeline.py`).

## Phiên bản v5.1 (23/12/2026) — Tương Tác Xoay 3D Digital Twin Tự Do, Fix Độ Nhạy Trục Z & Bắt Chước Toàn Vẹn Cử Chỉ Tay Thật
* **Tương tác xoay 3D trực tiếp trên Digital Twin (`#robotViewport` + `POST /api/camera/orbit`):**
  * Cho phép người dùng **kéo chuột trái / chạm 1 ngón** để xoay 360° mọi góc nhìn (`azimuth` / `elevation`), **cuộn chuột / chụm 2 ngón** để zoom gần–xa mượt, **giữ Shift + kéo / kéo chuột phải** để dịch chuyển tâm nhìn (`pan`) và **nhấp đúp / bấm nút `⟲`** để đặt lại góc nhìn trên cả 3 mô hình MuJoCo (`Shadow Hand 24-DOF`, `DexArm-22`, `DexHand-16`) ở tốc độ **30 FPS**.
  * Bổ sung HUD mini góc khung hình hiển thị góc thực (`Az · El · Dist`) cùng các nút `+`, `−`, `⟲` và đồng bộ mượt với 4 preset góc máy (`Cận cảnh`, `Hero 3/4`, `Top-Down`, `Mặt bên`).
* **Khắc phục triệt để độ nhạy lên/xuống (`Z`) — không còn phải đưa camera ra rất xa mới điều khiển được độ cao:**
  * **Chế độ `Front` (Webcam / Camera trước mặt):** Ánh xạ trực tiếp tọa độ dọc màn hình (`cy`) sang độ cao trục `Z` của robot (`±20 cm`) và tọa độ ngang (`cx`) sang trái/phải (`±20 cm`), đồng thời tự động bật `Front + Lật gương` khi chọn tab `Webcam`.
  * **Chế độ `Top-Down` (Camera thẳng đứng trên bàn):** Nâng chuẩn kích thước bàn tay thực tế trên bàn từ `[0.115..0.260]` lên **`[0.150..0.340]`** để không bị bão hòa ở khoảng cách tay tự nhiên `30–50 cm`.
  * Bổ sung thanh trượt **`Độ nhạy lên / xuống (Z)` (`0.6x–2.2x`, mặc định `1.2x`)** và công tắc **`Lật gương (Mirror)`** ngay trên bảng điều khiển.
* **Nâng cấp thuật toán bắt chước tay thật toàn vẹn (`src/10_shadow_dexpilot_retargeting.py` + `src/studio_server.py`):**
  * Nâng MediaPipe lên **`model_complexity=1`** (tọa độ 3D mét thực chính xác hơn) và đọc **`multi_handedness`** (phân biệt chính xác tay trái / tay phải / Webcam lật gương), xóa bỏ hoàn toàn lỗi ngược pháp tuyến lòng bàn tay khiến ngón tay bị đơ hoặc gập sai chiều.
  * Thay thế công thức Euler cũ bằng **phép biến đổi ma trận xoay 3D `SO(3)` chuẩn xác** (`SciRot.as_euler("XYZ")`, mở rộng biên độ cổ tay `±180°`) kết hợp **bù tay đòn cẳng tay tại tâm lòng bàn tay** giúp khi nghiêng 45°, lật mu bàn tay 180° hay úp tay Top-Down bàn tay robot xoay tại chỗ đẹp giữa khung hình.
  * Cải thiện dải gập toàn phần các khớp đốt ngón (`atan2` + góc 3D thực) giúp bắt chước trọn vẹn **Nắm chặt (`FIST`), Giơ ngón cái (`THUMBS UP`), `ROCK ON`, `PEACE V`, Kẹp `OK`, Chỉ trỏ, Kẹp từng ngón & xoay cổ tay 3D**.
  * Vá 3 lỗi chọn nút UI (`rot-btn` vs `sim-cam-btn`, `mini-btn` vs `cam-view-btn`, ID nút `precision_point` & `wrist_pour_3d`) và mở rộng bộ `pytest` lên **12/12 PASS**.

## Phiên bản v5.0 (23/12/2026) — Đột Phá Bàn Tay Giống Người 24-DOF (`Shadow Hand CAD`), DexPilot/AnyTeleop IK & 4 Kỹ Năng Tiếp Xúc Phức Tạp
* **Tích hợp chính thức Bàn tay giống người 24-DOF `Shadow Dexterous Hand E3M5` (Google DeepMind `mujoco_menagerie`, Apache-2.0, 14 mesh CAD thật trong `assets/shadow_hand/`) + Cổ tay 6-DOF SE(3) + 6 cảm biến xúc giác `<touch>` (`thumb, index, middle, ring, pinky, palm`):** Xóa bỏ hoàn toàn cảm giác "đơ / chỉ đóng-mở" nhờ 4 khớp dạng ngón độc lập (`FFJ4..LFJ4`), khớp vòm lòng bàn tay ngón út (`LFJ5`) và ngón cái 5-DOF đối ngẫu chuẩn giải phẫu người.
* **Xây dựng bộ giải Retargeting SOTA `ShadowDexPilotRetargeter` (`src/10_shadow_dexpilot_retargeting.py`):** Đọc trực tiếp tọa độ 3D mét thực **`multi_hand_world_landmarks`** của MediaPipe, khử rung thích nghi bằng **One-Euro Filter**, trích xuất góc cổ tay 3D (`Roll/Pitch/Yaw`) và tối ưu hóa 24-DOF bằng **AnyTeleop Keypoint-Vector + DexPilot Sigmoid Pinch-Distance-Preserving Projection** qua Jacobian `mj_jacSite` vector hóa (**8,4–12,8 ms/khung** trên CPU). Đã kiểm định trực quan 8/8 cử chỉ phức tạp (`Wide Splay`, `OK Pinch 23mm`, `Tripod`, `Peace V`, `Middle Pinch`, `Vòm Út LFJ5 26mm`, `Index Point`, `Wrist 3D Tilt`).
* **Kiểm chứng 4 kỹ năng thao tác tiếp xúc phức tạp chuẩn OpenAI Dactyl / DexJoCo (`src/11_shadow_dexterous_skills.py`, vật lý thật 100%, 0 khóa ảo, đo sau thả tay & lắng ổn định):**
  * **`InHandCubeRotate`** (Dùng khớp vòm ngón út `LFJ5` + ngón áp út lật khối lập phương 6 màu **124,6°** trong lòng bàn tay): **5/5 PASS (100%)** · Xúc giác `50,39 N`
  * **`ValveDialTurn`** (Dạng rộng 5 ngón cài khớp bánh răng vặn van công nghiệp 3 chấu **107,2°**, bù đồng trục 6-DOF): **4/5 PASS (80%)** · Xúc giác `23,83 N`
  * **`MicroPinchInsert`** (Kẹp chốt linh kiện 18 mm bằng riêng Ngón Cái + Ngón Trỏ, 3 ngón sau co gọn & cắm hốc đích sai số **12,8 mm**): **5/5 PASS (100%)** · Xúc giác `18,80 N`
  * **`BottleTiltPour`** (Ôm 5 ngón Power Wrap cốc rỗng 8 vách & xoay cổ tay 6-DOF vòng kín rót **3/3 viên bi** vào khay xanh): **4/5 PASS (80%)** · Xúc giác `72,91 N`
  * **Tổng Benchmark 20 lượt:** **18/20 PASS (90,0%)** · **OOD Gauntlet T1–T3:** **11/12 PASS (91,7%)** (`T2 +25% khối lượng: 4/4`, `T3 kết hợp: 4/4`) · **360° Studio Turntable** (`shadow_turntable_360.mp4`) · **Xuất `LeRobotDataset v2.1` gốc 26-DOF + 6 xúc giác** (`outputs/lerobot_shadow24.zip`, `action_dim=26, state_dim=32, 395 frames`).
* **Nâng cấp Real-Time Web Studio 30 FPS (`src/studio_server.py` + `src/studio_ui/`):** Đặt **`Shadow Hand 24-DOF (CAD · DexPilot)`** làm robot mặc định (chạy thực `27–30 Hz`), thêm **thanh 10 nút cử chỉ 1-Click** (`Auto 8-Pose`, `Xòe rộng`, `Kẹp OK`, `Tripod`, `Peace V`, `Cái–Giữa`, `Vòm Út LFJ5`, `Chỉ định vị`, `Nghiêng 3D`, `Lướt Piano`), **4 góc nhìn 3D** (`Cận cảnh`, `Hero 3/4`, `Top-Down`, `Mặt bên`), **Live Telemetry DexPilot IK + 3D Wrist RPY + 6 ô lực xúc giác (N)**, kho 4 kỹ năng Shadow Hand & xuất `LeRobot 26-DOF .ZIP`.
* **Đồng bộ toàn diện hồ sơ v5.0:** Website Showcase nâng lên **14 video**, 12 Slide Keynote (Slide 6, 7, 10, 11, 12), Video PoC 1080p 7 hồi với hình ảnh Shadow Hand 24-DOF mới nhất, Proposal Word & 5 tài liệu team chuẩn trắng đen, Cẩm nang A-Z và bộ `pytest`.

## Phiên bản v4.0 (23/12/2026) — Đại Tu Thẩm Mỹ Chuẩn BGK, Video Kể Chuyện 1080p & Nâng Cấp Sản Phẩm Robotics
* **Thiết kế lại toàn bộ 12 Slide chuẩn Keynote/Executive (`src/export_pitch_pptx.py`):** Cắt giảm >55% chữ thừa, loại bỏ 100% nhãn chấm điểm `"Tiêu chí X (10đ)"`, khắc phục triệt để lỗi đè chữ/tràn khung KPI, tạo mới 4 hình minh họa độc quyền (`proposal_round1/artworks/`), đan xen Dark Cinema Hero & Clean Swiss Light và kiểm duyệt trực quan từng slide qua Microsoft PowerPoint COM.
* **Dựng lại Video PoC Full HD `1920×1080` · 30 FPS kể chuyện 7 hồi (`src/render_poc_video.py`):** Khớp hình-tiếng 100% theo từng hồi, chuyển cảnh Crossfade mượt 0,35s, Ken Burns nhẹ, biểu đồ cột chạy động nền tối (0 chớp trắng) và nhạc nền ambient công nghệ ấm (`-22 dB`, sạch bản quyền).
* **Nâng cấp 3D Studio & Khép kín kiểm định Robotics (`src/09_dexterous_arm_skills.py`):** Nâng đồ họa `DexArm-22` lên bàn thao tác công nghiệp có khung thép, skybox gradient, sàn phản chiếu & đèn 3 điểm (`960×720` sạch HUD), thêm quay **360° Studio Turntable**, chạy **DexArm-22 OOD Gauntlet T1–T3 đạt 12/12 PASS (100%)** (ma sát -25%, khối lượng +25%, nhiễu 3mm) và xuất trực tiếp **`LeRobotDataset v2.1` cho 22-DOF** (`outputs/lerobot_dexarm22.zip`, 1.134 frames).
* **Nâng cấp Studio 30 FPS (`src/studio_server.py` + `src/studio_ui/`):** Thêm nút **1-Click `Chạy Demo Top-Down (0 Cam)`** (`mode="demo_sim"`) giúp BGK xem trực tiếp bàn tay 21 khớp điều khiển `DexArm-22` ngay cả khi chưa cắm camera + nút xuất `LeRobot 22-DOF .ZIP`.
* **Tinh gọn sắc bén Proposal & Thư mời GVHD (giữ 100% chuẩn trắng đen):** Rút Proposal từ 6.018 từ xuống **~3.400 từ** (bỏ nhãn điểm ở đề mục, xóa lặp ý); rút Thư mời GVHD từ 732 từ xuống **~330 từ** gọn 1 trang A4 đọc trong 30 giây; nâng Website Showcase lên **10 video** (thêm 360° Turntable).

## Phiên bản v3.0 (23/12/2026) — Cánh Tay 5 Ngón 22-DOF (`DexArm-22`), 4 Kỹ Năng Công Nghiệp & Camera Top-Down Overhead
* **Xây dựng hoàn chỉnh Cánh tay công nghiệp 6-DOF + Bàn tay 5 Ngón 16-DOF (`V-Mimic DexArm-22`, tổng 22-DOF) trong `src/09_dexterous_arm_skills.py`:**
  * Động học ngược Damped Least Squares (`mj_jacSite`, sai số **0,40–0,53 mm**), bù trọng lực `gravcomp="1"`, đệm đầu ngón tay mềm (`condim="4"`, `solref="0.025 1"`), vật lý tiếp xúc thật 100% (không khóa ảo) và chạy thời gian thực **48,1 FPS** trên CPU!
  * **Kiểm chứng 4 kỹ năng công nghiệp vượt xa gắp cơ bản (đo sau khi mở ngón thả tay, rút cánh tay và chờ vật lắng 0,35 giây) — Đạt 20/20 PASS (100,0%):**
    * **`ColorSort`** (Phân loại 3 khối màu ngẫu nhiên vào 3 khay đúng màu — Power Grasp): **5/5 PASS (100%)** · IK `0,42 mm` · Lực `20,47 N`
    * **`KittingPack`** (Đóng bộ 3 hình khối khác nhau: khối hộp *Power*, trụ tròn *Tripod*, linh kiện *Pinch*): **5/5 PASS (100%)** · IK `0,40 mm` · Lực `21,32 N`
    * **`PrecisionStack`** (Xếp chồng chính xác 2 tầng linh kiện): **5/5 PASS (100%)** · IK `0,53 mm` · Lực `20,24 N`
    * **`PushAlign`** (Thao tác phi kẹp *Non-Prehensile*: gập gọn ngón cái, duỗi phẳng 4 ngón đẩy linh kiện vào vùng QA xanh): **5/5 PASS (100%)** · IK `0,48 mm` · Lực `19,21 N`
* **Triển khai hình học Camera đặt thẳng đứng từ trên xuống mặt bàn (`Top-Down Overhead Inverse-Depth`) trong `src/06_human_to_robot_splitscreen.py` & `src/studio_server.py`:**
  * Tính độ cao Z từ tam giác xương bàn tay bất biến khi gập 5 ngón (`lm[0,5,9,17]`): **tay càng gần màn hình/camera -> độ cao Z càng cao (xa bàn); tay càng xa màn hình/camera -> độ cao Z càng thấp (sát bàn)**, đi kèm tọa độ mặt bàn `(X, Y)` và góc xoay cổ tay `Wrist Yaw`.
  * Tích hợp hiệu chuẩn độ cao Z nhanh 2 điểm (`Sát bàn` / `Nâng cao` / `Reset`) + chọn góc nhìn 3D (`Hero 3/4` / `Top-Down`) + hot-swap trực tiếp giữa `DexArm-22`, `DexHand-16`, `Panda`, `UR5e`, `IIWA` ngay trên **Real-Time Studio 30 FPS** (`src/studio_ui/`).
* **Đồng bộ toàn bộ hồ sơ & sản phẩm lên v3.0:** Cập nhật 10 biểu đồ 300 DPI (`fig1`, `fig4`, `fig5` 2×3 6 khung hình), Proposal Word thuần trắng đen (`Proposal_V-Mimic_Studio_VNPT_AI_2026.docx`), 14 Slide PowerPoint, Video PoC HD có thuyết minh tiếng Việt, Website Showcase 9 video, Cẩm nang Non-Tech Lead A-Z và trọn bộ `team_docs/01..05_*.docx`.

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
