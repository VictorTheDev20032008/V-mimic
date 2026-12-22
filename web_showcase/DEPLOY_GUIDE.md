# Hướng Dẫn Deploy Website Showcase Miễn Phí Trong 60 Giây (Gắn Link Vào Proposal & Slide)

Thư mục `web_showcase/` là một trang web tĩnh hoàn chỉnh (HTML + CSS + JS + video MP4 chạy thật) — **không cần máy chủ Python hay thẻ tín dụng** để đưa lên mạng công khai cho Ban Giám Khảo bấm xem!

## Cách 1: Xem thử ngay trên máy cá nhân (0 giây)
Chỉ cần mở trực tiếp file `web_showcase/index.html` bằng Chrome hoặc Edge (không bị lỗi CORS vì dữ liệu đã đóng gói sẵn trong `data.js`).

## Cách 2: Deploy miễn phí bằng Netlify Drop (Nhanh nhất — 30 giây!)
1. Truy cập [app.netlify.com/drop](https://app.netlify.com/drop) (đăng nhập miễn phí bằng GitHub hoặc Google).
2. **Kéo thả toàn bộ thư mục `web_showcase`** vào khung thả file trên trình duyệt.
3. Sau ~15 giây, Netlify sẽ cấp cho đội 1 đường link HTTPS công khai (VD: `https://v-mimic-vnpt-ai.netlify.app`).
4. Dán link đó vào trang bìa Proposal (`proposal_v_mimic_full.md` → xuất lại Word) và Slide 01 / Slide 14!

## Cách 3: Deploy miễn phí bằng GitHub Pages (Chuyên nghiệp & lâu dài)
1. Đẩy thư mục dự án lên một repository công khai trên GitHub.
2. Vào **Settings → Pages → Build and deployment → Deploy from a branch** → chọn nhánh `main`, thư mục `/web_showcase` (hoặc đặt làm root).
3. Nhận đường link `https://<ten-github>.github.io/<ten-repo>/`.
