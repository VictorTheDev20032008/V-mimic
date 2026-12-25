# Hướng Dẫn Triển Khai V-Mimic Studio 3D Live (0 USD · Không Cần Thẻ Tín Dụng)

**V-Mimic Studio (25/12/2026 — `v10.1` + `Parcel Sorting` + nền `v9.0`)** chạy mô phỏng vật lý C++ **MuJoCo** trên CPU/OSMesa gồm **Trạm thiết bị VNPT `v10.1`** (tab `Trạm VNPT (v10.1)`), **Parcel Sorting Franka Panda** (`/static/parcel.html`) và **2 Tay Shadow Hand 48-DOF** (`v9.0` · `/ws/camera` · `Web Speech API vi-VN` · `Experience Vault`). Endpoint `/health` trả về `version: "9.0"`, `v10_engine_version: "10.1.0"`, `v10_ready` và `parcel_ready`. Vì Vercel không hỗ trợ thư viện C++ nặng, dự án cung cấp sẵn **3 cách triển khai MIỄN PHÍ 100% (không cần thẻ tín dụng)**:

> **Cảnh báo Docker/Linux (25/12/2026):** `Dockerfile` hiện chưa cài gói font (`fonts-dejavu-core`) nên `src/parcel_sorting/textures.py` sẽ báo lỗi HTTP 500 khi mở `/static/parcel.html` trên container sạch cho tới khi bổ sung font hoặc fallback `ImageFont.load_default()`. Ngoài ra `src/requirements.txt` thiếu `torch` nên cần cài từ **`src/requirements-v10-cpu.txt`**.

**Trạm Parcel Sorting** (`/static/parcel.html`) hiện nên chạy bằng Cách 1. Lý do nằm ở [bảng cuối trang](#parcel-sorting-chạy-được-ở-cách-nào).

---

## Cách 1 (Nhanh nhất & Mượt nhất · 30 FPS · 10 giây): 1-Click Cloudflare Tunnel từ máy bạn

**Phù hợp nhất khi:** Thuyết trình trước Ban Giám Khảo, gửi link demo cho bạn bè/GVHD thử trực tiếp từ xa hoặc mở trên điện thoại (iPhone/Android).

1. Bấm đúp file **[`start_public_studio.bat`](./start_public_studio.bat)** trong thư mục dự án (hoặc chạy `powershell -ExecutionPolicy Bypass -File .\launch_public_studio.ps1`).
2. Script tự động:
   * Tải `cloudflared.exe` chính chủ từ Cloudflare (chỉ 1 lần, không cần đăng ký tài khoản).
   * Khởi chạy `V-Mimic Studio` tại `http://127.0.0.1:8000`.
   * Xuất ra link HTTPS công khai dạng **`https://xxxx.trycloudflare.com`** và **tự copy sẵn vào Clipboard** (`Ctrl + V` gửi ngay!).
3. Mở link HTTPS đó trên Laptop hoặc Điện thoại → chọn **Chế độ Webcam: `Trình duyệt (Cloud)`** → chọn `Cam Trước (Laptop)` hoặc `Cam Sau (Điện thoại)` → bấm **Kết nối Camera** để điều khiển 2 tay 48-DOF siêu mượt ở **30 FPS**!

---

## Cách 2 (Cloud Miễn Phí 12,7 GB RAM · Không cần bật laptop): 1-Click Google Colab

**Phù hợp nhất khi:** Bạn muốn chạy **Skill Factory 100–300 lượt mô phỏng** và Live Studio 3D trên máy chủ Cloud của Google mà không cần bật máy cá nhân.

1. Bấm thẳng đường dẫn này trên trình duyệt:
   **[▶ Mở V-Mimic Studio trên Google Colab (0 USD · 12,7 GB RAM)](https://colab.research.google.com/github/VictorTheDev20032008/V-mimic/blob/main/deploy_colab_live_studio.ipynb)**
2. Bấm menu **Runtime → Run all** (`Ctrl + F9`) và chờ ~90 giây.
3. Bấm vào nút xanh **⚡ Mở V-Mimic Studio 3D Live** hiện ra ở ô số 2 (link `https://xxxx.trycloudflare.com` có thể gửi cho bất kỳ ai mở trong suốt phiên Colab).

---

## Cách 3 (Link Cố Định 24/7 gắn thẳng lên trang Vercel): Render.com Free Docker Blueprint

**Phù hợp nhất khi:** Cần một link cố định `https://v-mimic-studio.onrender.com` luôn sống 24/7 để gắn cố định vào nút **⚡ Mở Live Studio 3D (48-DOF)** trên trang Vercel Showcase.

* Dự án đã cấu hình sẵn **[`render.yaml`](./render.yaml)** bật tự động chế độ **`VMIMIC_CLOUD_LITE=1`** (giảm độ phân giải render MuJoCo còn `320×236`, chạy Skill Factory 1 luồng tuần tự và giải phóng RAM chủ động) giúp vừa khít gói **Render Free (512 MB RAM · 0 USD · không cần thẻ)**.

### Các bước bấm chuột trên Render.com (2 phút)
1. Đăng nhập **[dashboard.render.com](https://dashboard.render.com)** bằng tài khoản GitHub (không yêu cầu thẻ tín dụng).
2. Bấm nút **New +** góc trên bên phải → chọn **Blueprint**.
3. Chọn kho **`VictorTheDev20032008/V-mimic`** → Render tự đọc file `render.yaml` → bấm **Apply**.
4. Chờ Render build `Dockerfile` lần đầu (~5–7 phút). Khi trạng thái chuyển xanh **Live**, copy link **`https://v-mimic-studio.onrender.com`** (hoặc tên Render cấp).
5. Dán link đó vào dòng `window.VMIMIC_STUDIO_URL = "https://...";` trong file **[`web_showcase/studio_config.js`](./web_showcase/studio_config.js)** rồi `git push origin main` — nút **⚡ Mở Live Studio 3D (48-DOF)** trên trang Vercel của bạn sẽ mở thẳng Live Studio!

> **Lưu ý về Mic lời nói tiếng Việt (`v9.0`) & gói Free của Render:** Tính năng nhận giọng nói trực tiếp (`Web Speech API vi-VN`) hoạt động ngay trên **Chrome / Edge** qua kết nối HTTPS (`trycloudflare.com`, `onrender.com`) hoặc `http://127.0.0.1:8000` (máy cục bộ). Với Render Free, container tự ngủ sau 15 phút không có người truy cập (lần bấm mở lại chờ ~45–60 giây để đánh thức) và có CPU 0.1 vCPU nên tốc độ khung hình ở mức preview (~4–6 FPS). Khi demo trực tiếp trước BGK, hãy dùng **Cách 1 (30 FPS)** hoặc **Cách 2 (12,7 GB RAM)** để đạt trải nghiệm mượt nhất!

---

## Parcel Sorting chạy được ở cách nào

| Cách | Trạng thái | Cần làm |
| :--- | :--- | :--- |
| 1. Cloudflare Tunnel | Nên dùng: server chạy trên chính máy bạn. Hình trực tiếp qua tunnel chưa thử | Thêm `/static/parcel.html` vào sau link `trycloudflare.com`. Mở thử từ điện thoại trước buổi demo |
| 2. Google Colab | Chưa thử | Notebook hiện mang nhãn `v7.2`, tải mã từ `main` trên GitHub và **thiếu cả `'robosuite>=1.4.1,<1.6.0'` (cho Parcel Sorting, thiếu sẽ trả 503) lẫn `torch` CPU (cho `v10.1` ACT-mini — có thể cài `src/requirements-v10-cpu.txt`)**. |
| 3. Render Free (512 MB) | Không nên | Server dùng tới 1.355 MB RAM khi đo trên Windows ngày 25/12/2026. Hãy chọn gói từ 2 GB. Chưa thử trên Render |

- Ai có link công khai cũng điều khiển được trạm và tiêu quota Gemini của bạn. Tắt tunnel ngay sau buổi demo.
- Trên cloud, đặt `GEMINI_API_KEY` trong phần biến môi trường của dịch vụ. Đừng đưa vào mã nguồn hay notebook.
- Cách chạy và kịch bản: [V_MIMIC_DEMO_GUIDE.md](./V_MIMIC_DEMO_GUIDE.md).
