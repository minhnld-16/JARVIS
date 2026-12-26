# Mục 7 · Spotify — Kiểm thử popup & toàn bộ nút giao diện qua `main.py`

Mọi lượt thao tác dưới đây đều gửi qua khung `Command` của `main.py` (`vision_only=True`, **AI tự chọn bước**, không kịch bản, không code cứng tọa độ). Trạng thái được kiểm chứng độc lập bằng ảnh chụp trước/sau (`cache/spotify-ui/`), độ lệch vùng ảnh (`box_diff`), tiêu đề cửa sổ theo **PID `Spotify.exe`** (vì khi phát nhạc Spotify đổi tiêu đề từ `"Spotify Free"` sang `"<Nghệ sĩ> - <Tên bài>"`), và `GetWindowPlacement`.

## 1. Popup quảng cáo ngẫu nhiên che giao diện

- **Số lần mở/đóng Spotify**: **30 / 30** (mỗi lần chờ 7 giây).
- **Số lần popup che giao diện xuất hiện**: **0** (kiểm tra cả UIA lẫn xem trực quan 4 ảnh mẫu `attempt_01/10/20/30_sample.png` — chỉ có banner `"Visa · Quảng cáo"` nội tuyến trên trang chủ, không có popup modal kèm nút `X`).
- **Số lần tắt popup thành công**: **0 / 3**.
- **Trạng thái**: **Chưa test đủ**.
- **Bằng chứng**: [results.jsonl](../cache/spotify-popup/results.jsonl), [attempt_01_sample.png](../cache/spotify-popup/attempt_01_sample.png), [attempt_10_sample.png](../cache/spotify-popup/attempt_10_sample.png), [attempt_20_sample.png](../cache/spotify-popup/attempt_20_sample.png), [attempt_30_sample.png](../cache/spotify-popup/attempt_30_sample.png).

## 2. Phát hiện kỹ thuật quan trọng về Spotify Desktop

- Lúc mới mở khi chưa quét sâu, UIA chỉ thấy khung `CefBasicLabelButtonView`/`CefMenuButtonView`. Khi bộ quét BFS `core/desktop_uia.py` chạy trực tiếp trên cửa sổ foreground của `Spotify.exe`, Spotify trả về **66–80 điều khiển `@ID` tương tác** (`ctrls=66..80`), giúp JARVIS thao tác rất nhanh (3–4 bước/lượt).
- Khi nhạc đang phát, tiêu đề cửa sổ đổi từ `"Spotify Free"` sang `"<Nghệ sĩ> - <Tên bài>"`, nên phải nhận diện cửa sổ theo **PID tiến trình `Spotify.exe`** chứ không theo chuỗi `"spotify"`.
- Phát hiện 2 lỗi vặt của model trên đường Vision thuần:
  1. Thỉnh thoảng gửi `press media_play_pause` (chưa có trong `keys.py`) — hệ thống chặn an toàn và model tự chuyển sang bấm `@66`.
  2. Trên `miniplayer_open`, model thêm dấu `@` trước tọa độ pixel (`click @1096`) — hệ thống trả `Unknown control` an toàn.

## 3. Bảng kết quả toàn bộ nút Spotify (`AI tự chọn bước`)

### Trình phát

| Nút / chức năng | Trạng thái | Bằng chứng |
|---|---|---|
| Bài tiếp (`Next`) | **Đạt 3/3** | `'Spotify Free' → 'CoolKid - Quá Đủ Rồi' → 'BigDaddy - LẠI NÓI VỚI EM' → 'tlinh - cho phép yeu'` (`diff=13.2–17.9`, 3–4 bước/lượt) |
| Phát ngẫu nhiên (`Shuffle`) | **Đạt 3/3** | `click @64` ×3 (`box_diff=2.31, 6.77, 2.26`, xác nhận biểu tượng xanh có chấm) |
| Lặp lại (`Repeat`) | **Đạt 3/3** | `click @68` ×3 (`box_diff=1.43, 6.48, 3.23`, xác nhận biểu tượng xanh có chấm) |
| Tắt tiếng (`Mute`) | **Đạt 3/3** | `mute_1/2/3` (`box_diff=13.22, 13.92, 5.75`, ảnh [mute_1_after.png](../cache/spotify-ui/player/mute_1_after.png) loa `X`, thanh 0%, tooltip `"Hủy tắt tiếng"`) |
| Bật tiếng (`Unmute`) | **Đạt 3/3** | `unmute_1/2/3` (`box_diff=12.43, 5.75, 5.75`, ảnh [unmute_1_after.png](../cache/spotify-ui/player/unmute_1_after.png) thanh xanh 100%) |
| Phát / Tạm dừng (`Play/Pause`) | Đạt 2/3 | `click @66` đổi `'Spotify Free' ↔ 'Osad - Như Một Người Rưng'` 4 lượt (`pause_1, play_1, play_2, play_3`); còn `pause_2` rỗng & `pause_3` bị ngắt |
| Bài trước (`Previous`) | Đạt 1/3 | `click @65` (`box_diff=2.90`, 3 bước) |
| Tua (`Seek`) | Đạt 1/3 | Tự sửa `click 497 916 → click 497 634` (`box_diff=0.86`, 4 bước) |
| Âm lượng (`Volume`) | Chưa đạt | `volume_1` bấm `click 1200 644` bị dừng sớm |

### Điều hướng & Thanh bên

| Nút / chức năng | Trạng thái | Bằng chứng |
|---|---|---|
| Trang chủ (`Home`) | **Đạt 3/3** | `home_2, home_3, home_4` (`box_diff=32.42, 34.33, 34.33`, 3–4 bước/lượt) |
| Duyệt xem (`Browse`) | **Đạt 3/3** | `browse_1, browse_2, browse_3` (`box_diff=54.58, 69.43, 57.82`, 3–4 bước/lượt) |
| Thu gọn Thư viện (ẩn thanh bên) | **Đạt 3/3** | `lib_collapse_1/2/3` (`box_diff=39.35, 38.66, 38.70`, 3 bước/lượt) |
| Mở lại Thư viện (hiện thanh bên) | **Đạt 3/3** | `lib_expand_1/2/3` (`box_diff=39.43, 38.71, 38.70`, 3–4 bước/lượt) |
| Tìm kiếm (`Search`) | Đạt 2/3 | `"Sơn Tùng"` ([spotify_after_jarvis_search.png](../cache/spotify-popup/spotify_after_jarvis_search.png)) + `nav/search_1` (`box_diff=14.94`) |
| Quay lại (`Back`) | Đạt 1/3 | `click 25 26` (`box_diff=1.33`, 3 bước) |
| Tiến tới (`Forward`) | Đạt 1/3 | `click 51 26` (`box_diff=10.54`, 4 bước) |
| Lọc `Album` trong Thư viện | Đạt 1/3 | `click @20` (`box_diff=9.78`, 4 bước) |
| Lọc `Playlist` trong Thư viện | — | Chưa thực hiện click |

### Nội dung & Playlist mới (không đụng playlist cũ, không xóa, không chia sẻ)

| Nút / chức năng | Trạng thái | Bằng chứng |
|---|---|---|
| Tạo playlist mới (`+ Tạo`) | Đạt 1/3 | Tạo `Danh sách phát của tôi #3` ([create_playlist_after.png](../cache/spotify-ui/playlist_content/create_playlist_after.png)), không chạm playlist hiện có |
| Mở playlist / album | Đạt 1/3 | `open_playlist_existing` (`click @19`, `diff=1.15`, 3 bước) |
| Thích / Lưu bài (`+`) | Đạt 1/3 | `like_add` (`diff=3.32`), `like_menu` (`click @69`, `box_diff=2.80`) |
| Mở bài hát / nghệ sĩ / thêm vào hàng đợi / menu 3 chấm của bài | — | `open_search_artist` dừng sớm do batch 2 lệnh song song |

### Bảng phụ

| Nút / chức năng | Trạng thái | Bằng chứng |
|---|---|---|
| Hàng đợi (`Queue`) | **Đạt 3/3** | `queue_1/2/3` (`box_diff=40.18, 11.36, 37.78`), ảnh [queue_1_after.png](../cache/spotify-ui/panels/queue_1_after.png) |
| Thiết bị (`Connect`) | **Đạt 3/3** | `devices_1/2/3` (`box_diff=36.07, 34.68, 34.68`), ảnh [devices_1_after.png](../cache/spotify-ui/panels/devices_1_after.png) |
| Lời bài hát (`Lyrics`) | Đạt 2/3 | `lyrics_1` (`box_diff=50.56`, [lyrics_1_after.png](../cache/spotify-ui/panels/lyrics_1_after.png)), `lyrics_2` (`box_diff=38.79`); `lyrics_3` dừng ở `observe` |
| Đang phát (`Now Playing`) | Đạt 1/3 | `click @18` (`box_diff=40.25`, 3 bước) |
| Đóng bảng thiết bị bằng `Escape` | Đạt 1/3 | `devices_esc` (`diff=33.29`, 4 bước) |
| Trình phát thu nhỏ (`Miniplayer`) | Chưa đạt | Model gửi `click @1096/@1123/@1070` (nhầm tiền tố `@` cho tọa độ pixel) |
| Toàn màn hình (`Fullscreen`) | — | Chưa chạy được (bị ảnh hưởng từ lượt miniplayer trước) |

### Cửa sổ & Tài khoản

| Nút / chức năng | Trạng thái | Bằng chứng |
|---|---|---|
| Menu hồ sơ | Đạt 1/3 | [profile_menu_after.png](../cache/spotify-ui/account_window/profile_menu_after.png) (không bấm `Nâng cấp lên Premium`) |
| Cài đặt (`Settings`, chỉ xem) | Đạt 1/3 | [settings_open_after.png](../cache/spotify-ui/account_window/settings_open_after.png) (không đổi cài đặt) |
| Menu ba chấm góc trên trái (`...`) | Đạt 1/3 | [menu_dots_after.png](../cache/spotify-ui/account_window/menu_dots_after.png) (`Tệp`, `Sửa`, `Xem`, `Phát lại`, `Trợ giúp`) & đóng (`menu_dots_esc`) |
| Khôi phục cửa sổ (`Restore`) | Đạt 1/3 | `win_restore_2` tự dùng `alt+space` → `click 31 16` (`max: True → False`, `diff=40.20`, 6 bước) |
| Phóng to / Thu nhỏ / Đóng | Chưa đạt / Chưa đủ | `win_maximize_2` `diff=51.54` nhưng `max: False → False`; `win_minimize` bấm trượt góc trên phải; chưa chạy `Đóng` |

## 4. Dữ liệu log thô

- `cache/spotify-ui/player_results.json` (20 lượt)
- `cache/spotify-ui/nav_results.json` (10 lượt)
- `cache/spotify-ui/panels_results.json` (7 lượt)
- `cache/spotify-ui/account_window_results.json` (8 lượt)
- `cache/spotify-ui/playlist_content_results.json` (3 lượt)
- `cache/spotify-ui/completion_results.json` (22 lượt)
