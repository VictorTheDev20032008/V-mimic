# Hướng Dẫn Deploy Website Showcase Miễn Phí (Gắn Link Vào Proposal & Slide)

Thư mục `web_showcase/` là một trang web tĩnh **Obsidian Minimalist** hoàn chỉnh (HTML + CSS + JS + Official Pitch Reel 720p + **4 Video Đồ họa 3D** + **15+ Video MuJoCo**) — **không cần máy chủ Python hay thẻ tín dụng** để đưa lên mạng công khai cho Ban Giám Khảo bấm xem!

> Muốn triển khai thêm **Live Studio 3D `v9.0` (48-DOF + Mic tiếng Việt + Experience Vault)** đi kèm nút CTA trên trang này? Xem **[`../DEPLOY_FREE_CLOUD.md`](../DEPLOY_FREE_CLOUD.md)** và dán link backend vào `web_showcase/studio_config.js`.
>
> Trang này là web tĩnh, không chạy được trạm **Parcel Sorting**. Trạm đó cần server Python: xem **[`../V_MIMIC_DEMO_GUIDE.md`](../V_MIMIC_DEMO_GUIDE.md)**.

## Cách 1: Tự động Deploy bằng Vercel (Đã cấu hình sẵn trong `vercel.json`!)
1. Kho GitHub `VictorTheDev20032008/V-mimic` đã có sẵn **`vercel.json`** trỏ trực tiếp tới thư mục `web_showcase/`.
2. Đăng nhập [vercel.com](https://vercel.com), Import kho `V-mimic` → mỗi lần `git push origin main`, trang Showcase sẽ tự cập nhật sau ~20 giây.

## Cách 2: Xem thử ngay trên máy cá nhân (0 giây)
Chỉ cần mở trực tiếp file `web_showcase/index.html` bằng Chrome hoặc Edge (không bị lỗi CORS vì dữ liệu đã đóng gói sẵn trong `data.js`).

## Cách 3: Deploy miễn phí bằng Netlify Drop (Nhanh nhất — 30 giây!)
1. Truy cập [app.netlify.com/drop](https://app.netlify.com/drop) (đăng nhập miễn phí bằng GitHub hoặc Google).
2. **Kéo thả toàn bộ thư mục `web_showcase`** vào khung thả file trên trình duyệt.
3. Sau ~15 giây, Netlify cấp đường link HTTPS công khai (VD: `https://v-mimic-vnpt-ai.netlify.app`).
4. Chạy `src/finalize_submission.py --website-url "<link>"` để tự gắn link & tạo Mã QR trắng đen cho Proposal Word và **Slide 12**!

## Cách 4: Deploy miễn phí bằng GitHub Pages
1. Vào **Settings → Pages → Build and deployment → Deploy from a branch** → chọn nhánh `main`, thư mục `/web_showcase`.
2. Nhận đường link `https://<ten-github>.github.io/<ten-repo>/`.
