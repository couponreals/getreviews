# GetsReview — getsreview.com

Website tĩnh về kiếm tiền, tiết kiệm và đồ miễn phí. Mỗi lần có thay đổi trên nhánh `main`, GitHub Actions tự build và đăng lên GitHub Pages.

## Thêm bài viết mới (làm ngay trên GitHub)
1. Vào thư mục `content/posts/` → **Add file → Create new file**.
2. Đặt tên file kiểu `ten-bai-viet.md`. Tên file sẽ thành đường dẫn: `getsreview.com/ten-bai-viet/`.
3. Dán mẫu dưới đây rồi viết nội dung bằng Markdown:

```markdown
---
title: "Tiêu đề bài viết"
description: "Một câu mô tả ngắn (hiện trên thẻ bài và Google)."
category: earn-money        # earn-money | save-money | free-stuff | store-guides
date: 2026-12-21
icon: "💡"                  # biểu tượng trên thẻ bài (tuỳ chọn)
featured: false             # true = bài nổi bật trên trang chủ
# updated: 2027-01-15       # ngày cập nhật (tuỳ chọn)
---

Nội dung bài... Dùng ## cho tiêu đề mục (sẽ tự tạo mục lục).
```

4. Bấm **Commit changes**. Khoảng 1–2 phút sau bài sẽ lên trang.

## Cài đặt chung
Sửa `site.yml`: tên site, email liên hệ, link mạng xã hội, link form newsletter (`newsletter_action`), tên và mô tả các chuyên mục.

Trang cố định (Giới thiệu, Chính sách…) nằm trong `content/pages/`.

## Build trên máy (tuỳ chọn)
```bash
pip install -r requirements.txt
python build.py          # kết quả nằm trong _site/
python -m http.server -d _site 8000
```

## Cấu trúc
- `build.py` — chương trình tạo website
- `static/` — CSS, JavaScript, favicon
- `content/posts/` — bài viết · `content/pages/` — trang cố định
- `.github/workflows/deploy.yml` — tự động build và đăng lên GitHub Pages

## Ảnh bìa bài viết
Mỗi bài dùng một ảnh thật từ [Pexels](https://www.pexels.com) (miễn phí dùng thương mại), lưu tại `static/images/<ten-bai>.jpg` cỡ 1200×630. Ảnh hiện ở đầu bài (kèm dòng "Photo via Pexels"), trên thẻ bài và khi chia sẻ lên Facebook/X. Tải ảnh cho bài mới bằng số ID ở cuối link ảnh Pexels:
```bash
python tools/fetch_photo.py content/posts/ten-bai-viet.md 4971951
```
Thêm `image_alt: "mô tả ảnh"` trong phần đầu bài.

## Kế hoạch từ khoá
`plan/keywords.csv` liệt kê từ khoá cho từng ngày. Mỗi ngày một bài được viết theo dòng `planned` sớm nhất, rồi đổi thành `published`.
