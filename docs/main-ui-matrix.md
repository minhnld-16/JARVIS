# Đợt 1 qua giao diện main.py (Computer Use First)

Chỉ tính khi nhập mục tiêu ở khung `Command` của `main.py`, để phiên Gemini Live (`vision_only=True`) tự chọn từng bước và kiểm chứng trạng thái độc lập qua Windows UI Automation / clipboard. Dấu `—` là chưa chạy qua `main.py`. Không chuyển điểm từ `live_desktop.py` hay unit test.

## Các lỗi gốc chung đã sửa trong phiên này

1. **`core/local_turn.py`**: Mở rộng nhận diện câu lệnh Computer Use First (thêm thao tác web/media/chat/popup/dialog và tách mệnh đề vị trí ở đầu câu như `"Trong ô chat ChatGPT, ..."`, `"Trên YouTube, ..."`, `"Ở GitHub, ..."`) trong khi giữ nguyên câu hỏi (`cách ...`, `tại sao ...`).
2. **`core/desktop.py`**:
   - Cho phép `type` trong ô chat khi người dùng yêu cầu gõ/sửa/Shift+Enter (không chặn nhầm bằng `"Chat submission was not requested"`).
   - Giữ dấu tiếng Việt cho `gửi`/`hỏi` và loại trừ `đã gửi`/`vừa gửi`/`đã hỏi` để `"hội thoại"` và `"sửa prompt đã gửi"` không bị hiểu nhầm là yêu cầu gửi.
   - Hỗ trợ `Shift+Enter` nhiều dòng trong chế độ soạn nháp (`multiline_requested`) mà không khóa các dòng tiếp theo.
   - Chuẩn hóa cú pháp `press` (`press "enter"`, `press "Shift + Enter"`, `arrow_left`...) và chuyển lỗi cú pháp lẻ sang phản hồi có thể tự sửa thay vì dừng cả phiên (tối đa 3 lần liên tiếp).
   - Thu hẹp `self.guide` để các câu ràng buộc an toàn như `"Không bấm Cho phép"` hay `"Không bấm vào quảng cáo / mua Premium"` không bị ép sang chế độ chỉ hướng dẫn.
   - Mở rộng chặn nút cấp quyền Chrome tiếng Việt/Anh (`Cho phép lần này`, `Cho phép mỗi khi...`, `Không bao giờ cho phép`).
   - Đổi `rejected_control` thành tập `rejected_controls` và log rõ `(expected, got)` khi `Target mismatch`.
   - Phát hiện **không có thay đổi màn hình + controls** ở chế độ tiền cảnh để cảnh báo và chặn lặp vô hạn (giải quyết vòng lặp `press escape` 27 lần).
   - Bỏ qua tham số `window` thừa khi đang ở chế độ tiền cảnh (vẫn giữ nghiêm ngặt ở chế độ nền).
   - Hỗ trợ `@ID` 3 chữ số (`@1`–`@999`) và thêm `STOP_GENERATING_LABELS`.
   - Chặn `finish` sớm 1 lần nếu chưa thực hiện hành động nào trên yêu cầu mới (sau khi vừa bị discard một lệnh chưa grounded).
   - Thêm `make_jsonl_tracer()` ghi trace che nội dung `type` vào `cache/desktop-steps.jsonl` (tách riêng khỏi `audit` harness).
3. **`core/desktop_uia.py`**:
   - Thay `root.descendants()` bằng duyệt **BFS có giới hạn thời gian `2.2s`** và cắt nhánh ngoài viewport: trên `Hà Nội – Wikipedia tiếng Việt` giảm từ **`3.89s` (quá giờ → `0` nút)** xuống còn **`0.22s` (`64` nút, nhanh gấp 17.7×)**.
   - Bổ sung vai trò `Slider`, `RadioButton`, `ToggleButton`, `SplitButton`, `TreeItem`, trạng thái `(focused)/(selected)/(checked)/(on)/(expanded)/(collapsed)`, ưu tiên control tương tác lên tối đa 80 mục.
   - Mở rộng dò cha tối đa 4 cấp trong `query()` cho `Text/Image/Group/Custom/Pane`.
4. **`core/desktop_windows.py`**:
   - Sửa deadlock `fresh()` trên video đang phát / giao diện động: cho phép nền đổi pixel khi `verified_control=True` (đã xác nhận cùng tên UIA) hoặc khi nhấn phím trong cùng cửa sổ tiền cảnh (`max_screen_diff=45`).
   - Cho phép phím chuyển cửa sổ (`alt+tab`, `alt+shift+tab`, `win`, `alt+esc`) thoát khỏi cửa sổ chính JARVIS.
   - Tăng timeout UIA lên `4.5s`.
5. **`main.py`**:
   - Gắn tracer `cache/desktop-steps.jsonl`, mở rộng tập tool cạnh tranh bị chuyển hướng về `operate_screen` (`open_app`, `browser_control`, `computer_control`, `desktop_control`, `window_control`, `youtube_controller`, `pw_controller`).
   - Ghi log và trả kèm `frame` hiện tại khi từ chối batch nhiều lệnh `operate_screen`.
   - Không xóa `_local_typed_turn` của lệnh mới vừa gõ khi `turn_complete` của lượt cũ vừa tới.

Kiểm thử tự động sau sửa: **47/47 unit test** (`tests/test_desktop_core.py`, `tests/test_desktop_routines.py`) và `tests/smoke_desktop.py` đều đạt.

## Bảng kết quả Đợt 1 qua `main.py`

| Nhóm | Trang | Mục | AI tự chọn bước | Kịch bản | Ghi chú bằng chứng |
|---|---|---|---|---|---|
| 1 | ChatGPT | Gửi và chờ hoàn tất | Đạt 3/3 | — | `CGPT503`, `CGPT504`, `CGPT505` (5 bước/lượt, `matches=2`, `stop_btn=False`) |
| 1 | ChatGPT | Dừng tạo | Đạt 2/3 | — | `stop_801` (`END801=False`, `stopped=True`), `stop_802` (`END802=False`), `stop_803` (`stopped=True` nhưng cần kiểm tra riêng đoạn reply không chứa từ khóa trong prompt) |
| 1 | ChatGPT | Tạo lại | — | — | Chưa thấy nút tạo lại độc lập ở lượt thử |
| 1 | ChatGPT | Sao chép | Đạt 3/3 | — | 3 lượt × 3 bước, clipboard đổi sang 555 ký tự trả lời |
| 1 | ChatGPT | Sửa prompt (mở & hủy) | Đạt 3/3 | — | 3 lượt × 3 bước, mở `Chỉnh sửa tin nhắn` & đóng bằng `Hủy` |
| 1 | ChatGPT | Ẩn sidebar | Đạt 3/3 | — | 3 lượt × 3 bước, nút đổi sang `Hiện thanh bên` |
| 1 | ChatGPT | Hiện sidebar | Đạt 3/3 | — | 3 lượt × 3 bước, nút đổi sang `Ẩn thanh bên` |
| 1 | ChatGPT | Chat mới | Đạt 2/3 | — | `newchat2`, `newchat3` (3 bước/lượt, `url=chatgpt.com`) |
| 1 | ChatGPT | Tìm chat thử | Đạt 1/3 | — | Mở `Mã CGPT201` (3 bước) |
| 1 | ChatGPT | Đổi model / chế độ | Đạt 1/3 | — | Bấm nút `Suy luận` (3 bước, chưa đối chiếu trạng thái chip) |
| 1 | ChatGPT | Đính kèm tệp / ảnh (mở menu `+`) | Đạt 1/3 | — | 3 bước, hiện `Thêm hình & tệp`, `Thêm từ thư viện`, `Tạo ảnh` |
| 1 | ChatGPT | Chọn công cụ | Đạt 1/3 | — | Chèn `Tìm kiếm trên mạng` vào ô chat (verified qua UIA) |
| 1 | ChatGPT | Shift+Enter | Đạt 3/3 | — | `DongMot\nDongHai`, `LineA1\nLineB1`, `DòngMột\nDòngHai` (`newlines=1`, không gửi) |
| 1 | ChatGPT | Đóng menu bằng Escape | Đạt 1/3 | — | Đóng menu `+` (`ctrls=72 → 65`, 3 bước) |
| 1 | ChatGPT | Đóng popup xin quyền bằng X | Đạt 2/3 | — | Không bấm `Cho phép`, 3–4 bước |
| 1 | ChatGPT | Mở menu trợ giúp / hồ sơ | Chưa đạt | — | Lượt thử bấm nhầm nút `Bạn` của Chrome |
| 1 | ChatGPT | Nhập giọng nói / Tab / Cuộn | — | — | Chưa chạy |
| 1 | Gemini | Gửi và chờ hoàn tất | Đạt 3/3 | — | `GEM101`, `GEM102`, `GEM103` (`matches=2`, `stop_btn=False`, tự chờ) |
| 1 | Gemini | Dừng tạo | Đạt 3/3 | — | `GSTOP1–3` (6 bước/lượt, `stopped_msg=True`, `stop_btn=False`) |
| 1 | Gemini | Sao chép | Đạt 3/3 | — | 3 lượt × 3 bước, clipboard = `GEM103` |
| 1 | Gemini | Sửa prompt (mở & hủy) | Đạt 3/3 | — | 3 lượt × 3 bước, `cancel_btn=True` & đóng bằng `Huỷ` |
| 1 | Gemini | Ẩn sidebar | Đạt 3/3 | — | Verified qua UIA (`cache/main-ui6.log`) |
| 1 | Gemini | Hiện sidebar | Đạt 3/3 | — | Verified qua UIA (`cache/main-ui6.log`) |
| 1 | Gemini | Chat mới | Đạt 3/3 | — | `gem_new_1–3` (3–4 bước/lượt) |
| 1 | Gemini | Shift+Enter | Đạt 3/3 | — | `gem_se_1–3` (6 bước/lượt, `newlines` 1 → 2 → 3, không gửi) |
| 1 | Gemini | Đổi model (mở menu) | Đạt 1/3 | — | 3 bước (`ctrls=24 → 28`) & Escape đóng (`ctrls=28 → 24`) |
| 1 | Gemini | Chọn công cụ (mở menu `+`) | Đạt 1/3 | — | 3 bước (`ctrls=24 → 30`) & Escape đóng (`ctrls=30 → 24`) |
| 1 | Gemini | Tạo lại / Tìm chat / Đính kèm / Giọng nói / Trợ giúp / Tab / Cuộn | — | — | Chưa chạy |
| 2 | YouTube | Tìm kiếm & mở video | Đạt 1/3 | — | Mở `Big Buck Bunny` (`watch?v=YE7VzlLtp-4`) |
| 2 | YouTube | Tắt tiếng / Bật tiếng | Đạt 2/3 | — | 5/5 lượt click sau sửa `fresh()` (3 bước/lượt, slider `Âm lượng: 0.0`) |
| 2 | YouTube | Chế độ rạp (bật/tắt) | Đạt 2/3 | — | 6/6 lượt 3 bước sau sửa `fresh()` (cần đối chiếu thêm nhãn nút khi bật) |
| 2 | YouTube | Mở menu Cài đặt (Tốc độ/Chất lượng) | Đạt 1/3 | — | 3 bước (`ctrls=49 → 57`) |
| 2 | YouTube | Mô tả (`thêm`) | Đạt 1/3 | — | 3 bước (`ctrls=49 → 51`) |
| 2 | YouTube | Đọc bình luận (cuộn xuống) | Đạt 1/3 | — | 3 bước (`scroll 150 490 0 400`, `ctrls=51 → 52`) |
| 2 | YouTube | Quay lại kết quả | Đạt 1/3 | — | 3 bước (`results?search_query=Big+Buck+Bunny`) |
| 2 | YouTube | Lọc tìm kiếm | Đạt 1/3 | — | 3 bước (`ctrls=55 → 80`) |
| 2 | YouTube | Tua | Chưa đạt | — | Bấm nhầm `@38` thay vì `press l` |
| 2 | YouTube | Phát / Tạm dừng / Âm lượng / Phụ đề / Toàn màn hình / Thu nhỏ / Tiếp theo / Bỏ qua QC | — | — | Cần chạy lại đủ 3/3 sau sửa `fresh()` |
| 3 | Google | Enter tìm kiếm | Đạt 1/3 | — | `google.com/search?q=python+programming` (6 bước) |
| 3 | Google | Hình ảnh | Đạt 1/3 | — | `udm=2` (3 bước; lượt 2–3 dính lỗi `finish` sớm vừa được sửa) |
| 3 | Google | Video | Đạt 2/3 | — | `udm=vids` (3 bước & 8 bước tự `ctrl+l`) |
| 3 | Google | Tin tức | Đạt 1/3 | — | `tbm=nws` (3 bước) |
| 3 | Google | Mở kết quả | Đạt 1/3 | — | `python.org` (3 bước) |
| 3 | Google | Quay lại | Đạt 1/3 | — | Quay lại trang kết quả (3 bước) |
| 3 | Bing | Enter tìm kiếm | Đạt 1/3 | — | `bing.com/search?q=openai` (5 bước) |
| 3 | DuckDuckGo | Enter tìm kiếm | Đạt 1/3 | — | `duckduckgo.com/?...&q=rust+language` (5 bước) |
| 3 | Wikipedia | Enter tìm kiếm | Đạt 1/3 | — | `en.wikipedia.org/wiki/Hanoi` (5 bước) |
| 3 | Wikipedia | Đổi ngôn ngữ | Đạt 1/3 | — | `vi.wikipedia.org/wiki/Hà_Nội` (4 bước) |
| 3 | Google/Bing/DDG/Wiki | Các mục còn lại | — | — | Chưa chạy đủ |
| 4 | GitHub | Mở repo | Đạt 1/3 | — | `github.com/python/cpython` (5 bước) |
| 4 | GitHub | Issues | Đạt 3/3 | — | 3 lượt (`github.com/python/cpython/issues`) |
| 4 | GitHub | Code (quay lại tab Code) | Đạt 3/3 | — | 3 lượt (`github.com/python/cpython`) |
| 4 | GitHub | Pull requests | Đạt 1/3 | — | Lượt 1 đạt (`/pulls`, 3 bước); lượt 2–3 click tọa độ chưa trúng trên trang Issues |
| 4 | GitHub | Sao chép link clone | Đạt 1/3 | — | Tự khôi phục bằng `ctrl+c`, clipboard = `https://github.com/python/cpython.git` |
| 4 | GitHub | Mở file | Chưa đạt | — | Dừng sau khi cuộn danh sách file |
| 4 | Perplexity | Gửi câu hỏi | Đạt 1/3 | — | `perplexity.ai/session/...` (5 bước) |
| 4 | Perplexity | Hỏi tiếp | Đạt 1/3 | — | `has_print=True` (9 bước, tự né popup cookie đè nút Gửi) |
| 4 | Perplexity | Tạo luồng mới | Đạt 1/3 | — | `perplexity.ai` (3 bước) |
| 4 | Perplexity | Mở nguồn / Sao chép | — | — | Chưa chạy |
