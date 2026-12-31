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

   `date` là bắt buộc. Khi sửa nội dung bài cũ, thêm `updated` với đúng ngày sửa: ngày này hiện trên bài và trong dữ liệu Article cho Google. Schema Article và BreadcrumbList được tạo tự động cho mọi bài.

4. Bấm **Commit changes**. Khoảng 1–2 phút sau bài sẽ lên trang.

## Trang Deals (product feed của Awin)
Trang `getsreview.com/deals/` tự lấy sản phẩm đang giảm giá từ product feed. Mỗi cửa hàng có trang riêng, ví dụ `/deals/stylevana/`. Khi chưa có deal nào, trang không hiện trên menu. Có hai cách nạp feed:

1. **Tải file lên:** trong Awin vào Toolbox → Create-a-Feed, tải file CSV (nén gzip), rồi tải file đó vào thư mục `feeds/` trên GitHub.
2. **Tự động mỗi ngày:** sao chép link tải feed ở bước cuối của Create-a-Feed, rồi lưu vào Settings → Secrets and variables → Actions với tên `AWIN_FEED_URLS` (mỗi dòng một link). Link này chứa mã riêng, không đưa vào file trong repo vì repo công khai.

Khi tạo feed nhớ chọn đủ các cột (Select All). Sản phẩm chỉ được hiện khi có giá gốc cao hơn giá bán. Mức giảm tối thiểu, loại tiền, cửa hàng loại trừ nằm ở mục `deals` trong `site.yml`.

## Thêm trang đánh giá cửa hàng (Store Reviews)
Mỗi cửa hàng là một file trong `content/stores/`, ví dụ `yesstyle.md` sẽ thành `getsreview.com/stores/yesstyle/`. Cách nhanh nhất là chép một file có sẵn rồi sửa.

- `category`: nhóm ngành hàng, chọn một `slug` trong mục `store_categories` của `site.yml` (ví dụ `beauty`, `watches`, `home-kitchen`). Muốn có nhóm mới, thêm vào mục đó; nhóm chưa có cửa hàng sẽ không hiện.
- `verdict`: `good` (Good option), `care` (Buy with care) hoặc `skip` (Not recommended). Trang `skip` không có nút mua hàng và không hiện deal.
- `deals_store`: tên cửa hàng đúng như trên trang Deals, để tự nối hai trang với nhau.
- `awin_id`: mã advertiser trên Awin, dùng cho nút "Visit".
- `coupons` (tuỳ chọn): một deal hoặc mã giảm giá còn hạn (mỗi bài chỉ hiện một ưu đãi, là dòng đầu tiên còn hạn), dạng `{offer: "$10 off orders over $50", code: SAVE10, note: "...", ends: 2027-01-31}`. `code`, `note`, `ends` có thể bỏ; hết ngày `ends` thì tự ẩn. Phải có `coupons_checked` là ngày đã xem. **Chỉ dùng mã mà điều khoản Awin của cửa hàng cho phép**: nhiều cửa hàng (ví dụ CanvasChamp) cấm đăng mã không được cung cấp qua Awin và có thể huỷ hoa hồng. Cửa hàng không có ưu đãi thì bỏ cả hai, khối coupon sẽ không hiện.
- Khung "How we review" bên trái bài tự hiện. Các bước nằm ở `REVIEW_STEPS` trong `build.py`, chỉ ghi việc thật sự làm. Ngày lấy từ `updated` (hoặc `date`) và `trustpilot.checked`.
- `facts`, `pros`, `cons`, `sources`, `trustpilot`: chỉ ghi thông tin có nguồn kiểm chứng được.
- Ảnh: `python tools/fetch_photo.py content/stores/ten-cua-hang.md <mã ảnh Pexels>`

### Bài đánh giá cửa hàng hằng ngày
`plan/stores.csv` là danh sách cửa hàng Awin đã chấp nhận, chờ viết. Mỗi ngày một bài được viết theo dòng `planned` đầu tiên, rồi đổi thành `published`; cửa hàng không đủ thông tin kiểm chứng thì ghi `skipped` kèm lý do. Muốn ưu tiên cửa hàng nào, đưa dòng đó lên trên.

## Banner quảng cáo (Awin)
Danh sách banner nằm trong `banners.yml`, mỗi dòng một cửa hàng. Trang chủ có dải banner chạy ngang; bài viết và bài đánh giá có ô bên trên, bên trái, bên phải, mỗi lần mở trang chọn ngẫu nhiên. Bài mới tự có các ô này.

- Lấy mã ở Awin → Toolbox → My Creative → View Details. Trong đoạn mã, số sau `s=` là mã banner, số sau `v=` là `awin_id`, số sau `q=` là mã nhóm.
- Kích thước: `box` 300x250, `top` 728x90, `side` 160x600, `wide` khoảng 1924x624 (ô cuối trang chủ; Awin không có đúng cỡ này nên lấy banner tỉ lệ gần 3:1, rộng từ 1900px). Cửa hàng thiếu cỡ nào thì bỏ cỡ đó.
- Tránh banner theo mùa hoặc có hạn, vì chúng không tự gỡ. Cửa hàng bị đánh giá `skip` tự động không hiện.

## Hồ sơ tác giả
Tác giả khai báo ở mục `authors` trong `site.yml` (tên, vai trò, ảnh, giới thiệu, link). Mỗi tác giả có trang riêng, ví dụ `getsreview.com/authors/team/`, và khung giới thiệu ở cuối mỗi bài viết và bài đánh giá cửa hàng.

- Bài không ghi tác giả sẽ dùng `default_author`. Muốn chọn người khác, thêm `author: <slug>` vào phần đầu bài.
- Ảnh vuông, lưu tại `static/images/authors/<slug>.jpg`. Không có ảnh thì hiện chữ cái đầu của tên.
- Chỉ ghi tên, ảnh và kinh nghiệm có thật.
- Khi đổi địa chỉ hồ sơ, ghi địa chỉ cũ vào `old_slugs` để link cũ tự chuyển sang trang mới.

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
- `deals.py`, `tools/fetch_feeds.py` — đọc và tải product feed cho trang Deals · `feeds/` — nơi tải file feed lên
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

## Từ khoá từ Google Trends
`python tools/trends.py` lấy các tìm kiếm "Top" và "Rising" (đang tăng) ở Mỹ cho các chủ đề của site, trong 7 ngày và 3 tháng gần nhất. Thêm chủ đề riêng: `python tools/trends.py "gift cards" "tax refund"`. Tác vụ viết bài hằng ngày dùng nó để chọn từ khoá đang lên trước, rồi mới tới `plan/keywords.csv`.
