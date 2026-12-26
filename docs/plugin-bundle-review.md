# Kiểm tra ZIP plugin ngày 10/12/2026

Nguồn: `C:/Users/ASUS/Downloads/Jarvis-Plugins-main.zip` (13 plugin, 16 tệp ZIP), file Earth được gửi và [Mark-LVIII](https://github.com/FatihMakes/Mark-LVIII), snapshot `87ae1c6`.

Đã phân tích AST và giải nén base64/zlib của helper để so mã thực tế. Không chạy loader nhúng của ZIP. Bundle lớn hơn không đồng nghĩa nhiều chức năng hơn.

| Plugin | Quyết định | Lý do |
|---|---|---|
| build_guide | Giữ hiện tại | Logic và _build_diagram giống hệt |
| disk_map | Giữ hiện tại | Logic và hai helper giống hệt |
| excel_writer | Giữ hiện tại | Nội dung giống hệt |
| face_lock | Giữ hiện tại | Logic và helper giống hệt |
| holo_desk | Giữ hiện tại | Logic và ba helper giống hệt; giữ layout |
| printer_control | Giữ hiện tại | Logic và helper giống hệt |
| video_summarizer | Giữ hiện tại | Logic và helper giống hệt |
| media_downloader | Giữ tùy chỉnh | Bản ZIP quay lại clipboard ctypes; bản hiện tại có timeout |
| telegram_remote | Giữ tùy chỉnh | Giữ /spotify, nonce theo chat, xác nhận từ xa và các sửa trước |
| google-workspace | Thêm facade | Helper giống hiện tại; bổ sung lệnh gom và dùng chung OAuth |
| radio | Thêm plugin và màn hình | Radio Browser, tìm/lọc, favorite, volume và tuner HUD |
| stream | Thêm plugin và màn hình | IPTV, FM, movies, custom M3U và player trong HUD |
| task_killer | Thêm plugin | Phát hiện cửa sổ Windows hung, đóng cưỡng bức, thống kê RAM |

## Thực hiện

- Adapter `plugins/radio.py`, `stream.py` không tạo widget. UI nằm trong `gui/media_radio.py`, `gui/media_stream.py`. Worker gọi `player.dispatch_ui` → `MainWindow._ui_job_sig`; chỉ Qt thread tạo/cập nhật widget.
- `gui/ui_jobs.py` chờ tối đa 3 giây, trả lỗi và bỏ yêu cầu đã hết hạn. Dùng QApplication hiện có. Thêm nút RADIO HUD và IPTV / MEDIA STREAM trong SETUP cuộn được.
- Dùng palette C và font từ gui/style.py. Tên đài/nội dung ở giữa vòng radio được elide theo bề rộng. Chuyển Radio/IPTV đóng view cũ; đóng media khôi phục mic.
- Plugin Google tên `google_workspace_mail_calendar` để không đụng action `google_workspace`. Giữ Gmail/Calendar cũ, namespace/token và helper; cấu hình chung là `google_workspace`. Không ghi config khi import.
- Task Killer bắt lỗi, bảo vệ process lõi/Jarvis, từ chối tên dưới 3 ký tự, xác minh process thoát trước khi báo thành công. Kiểm thử dùng process giả.
- Không đưa bundle finder vào sys.meta_path hoặc ghi đè helper bằng payload nhúng. MIT license được giữ ở `docs/licenses/Jarvis-Plugins.LICENSE`.

## Earth còn thiếu renderer

File `earth_hologram.py` được gửi là router Earth Suite. Nó cần module gốc `_earth_hologram.py`/`earth_hologram.py` để có Street View, Solar, Universe, day/night và layer holographic/OSM. ZIP không chứa module đó.

Đã kiểm tra main và lịch sử công khai Mark-LVIII: main chỉ có `plugins/__init__.py`, `plugins/_template.py`; không thấy đường dẫn earth/planet/solar/universe trong lịch sử.

Router được giữ ở `plugins/_earth_suite.py`, chưa đăng ký tool. Planet Watch hiện tại vẫn cung cấp globe/map, động đất, vệ tinh/ISS, route và cử chỉ. Khi có renderer gốc: kiểm tra code, chuyển UI vào gui/, nối signal/MainWindow/JarvisUI, sau đó kích hoạt Earth Suite và xử lý trùng công cụ Planet Watch. Chưa có màn hình Solar/Universe hoặc mô phỏng N-body để xác nhận hoạt động.

## Sử dụng và kiểm tra

SETUP → RADIO HUD hoặc IPTV / MEDIA STREAM. Có thể yêu cầu “Mở radio”, “Tìm đài VOV”, “Mở IPTV Việt Nam”, “Phát URL này trong stream”. Plugin Settings có Radio, Stream và Google Workspace; Gmail/Calendar cần OAuth của người dùng.

Task Killer dùng cho lệnh rõ tên ứng dụng hoặc liệt kê RAM. Đóng cưỡng bức có thể mất dữ liệu chưa lưu.

```powershell
python -X utf8 -m unittest discover -s tests
python -X utf8 tests/smoke_extra_panels.py
python -X utf8 tests/smoke_startup.py
```

Smoke xác minh worker → Qt, mở/chuyển/đóng hai panel và phục hồi mic, không gọi mạng. Kiểm tra mạng riêng trả 3 đài Radio và parse được 112 kênh từ playlist Việt Nam; chưa phát audio/video thật, đăng nhập OAuth, gửi email, mở webcam hoặc đóng process thật.
