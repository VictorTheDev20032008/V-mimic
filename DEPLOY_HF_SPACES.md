# Hướng Dẫn Deploy Trực Tiếp V-Mimic Studio 3D (MuJoCo + Webcam + Skill Factory) Lên Hugging Face Spaces (Miễn Phí 16 GB RAM)

Vì **V-Mimic Studio** chạy mô phỏng vật lý C++ **MuJoCo + MediaPipe + OpenCV** và hỗ trợ **Webcam trình duyệt thời gian thực qua WebSocket (`/ws/camera`)**, nền tảng cloud miễn phí phù hợp nhất là **Hugging Face Spaces (Docker · 2 vCPU · 16 GB RAM · HTTPS sẵn có)**.

## Cách Deploy Trong 2 Phút (0 USD)

1. Đăng nhập [huggingface.co/new-space](https://huggingface.co/new-space):
   * **Space name:** `v-mimic-studio`
   * **Space SDK:** chọn **Docker** → chọn mẫu **Blank**
   * **Hardware:** chọn **CPU basic · 2 vCPU · 16 GB RAM (Free)**
   * **Visibility:** **Public** → bấm **Create Space**

2. Đẩy thẳng kho code `V-mimic` lên Space (chạy 2 lệnh trên PowerShell tại máy bạn):
   ```powershell
   Set-Location -LiteralPath "D:\[Project] VNPT-AI"
   git remote add hf https://huggingface.co/spaces/<TEN_USER_HF>/v-mimic-studio
   git push hf main
   ```
   *(Khi hỏi mật khẩu Git trên Hugging Face, dán **Access Token quyền Write** tạo tại `huggingface.co/settings/tokens`.)*

3. Chờ Hugging Face tự build `Dockerfile` (~3–5 phút lần đầu):
   * Mở `https://<ten-user-hf>-v-mimic-studio.hf.space` — bạn sẽ thấy **nguyên bản V-Mimic Studio v7.1** (3 tab: *Studio Capture*, *Thư viện Simulation*, *Báo cáo & Benchmarks*), **Always-On 3D 2 Tay Shadow 48-DOF**, **5 Map 3D**, **Khóa cẳng tay**, và **Webcam Trình duyệt (Cloud)** hoạt động trực tiếp trên cả Laptop lẫn Điện thoại qua HTTPS!

4. **Gắn nút mở Live Studio ngay trên trang Vercel Showcase:**
   * Mở file `web_showcase/studio_config.js`, dán link `https://<ten-user-hf>-v-mimic-studio.hf.space` vào biến `window.VMIMIC_STUDIO_URL` rồi `git push origin main` — Vercel sẽ tự cập nhật nút **⚡ Mở Live Studio 3D (48-DOF)** trên trang bìa trong 5 giây!
