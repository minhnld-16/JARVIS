# Jarvis Mark 60 trên Windows

Khởi động lại Jarvis bằng cách thường dùng để nạp bản mới. Không cần chạy trình cài đặt trong ZIP.

## Giao diện

- Mở **LOOK → CENTRE** để chọn một trong 14 kiểu HUD. Kéo để xoay SPHERE, cuộn để phóng to và nhấp đúp để chọn kho Obsidian.
- Trong **LOOK → EFFECTS**, bật **START-UP** và **CINEMA** để dùng màn khởi động mới. Bật **AIR PRO** để dùng bộ cử chỉ mới. Khởi động lại để áp dụng. Trong GESTURES, dùng Ctrl+Alt+G để tạm dừng, Ctrl+Alt+H để đổi giữa tay và đầu, Ctrl+Alt+C để khoanh vùng bằng cử chỉ.
- Nhấn **LENS** để bật hoặc tắt. Giữ Shift phải rồi kéo để khoanh vùng. F9 tạm dừng, Esc xóa nét. Local OCR dùng Windows và không tải ảnh lên mạng. Google Lens chỉ mở trang web. Khi dùng Ask, Quiz hoặc Guide, nhà cung cấp AI có thể nhận ảnh toàn màn hình kèm vùng đã chọn.
- **RADAR** đọc bộ nhớ đệm ARP của máy. Nhấp để làm mới, cuộn để xem danh sách hoặc nhấp phải để sao chép. Danh sách có thể thiếu thiết bị hoặc chứa thiết bị đã ngắt kết nối.
- **3D BRAIN** hiển thị ghi chú Markdown, liên kết và bộ nhớ Jarvis. Dùng Choose Vault để chọn thư mục.
- **MCP HOST** quản lý máy chủ MCP. Mục **MCP SERVERS** cũ vẫn còn. Chỉ thêm máy chủ và lệnh khởi động mà bạn tin cậy.

## Plugin và tác vụ

Trong **PLUGINS**, tìm screen_lens, netradar, obsidian_brain, live_web_builder, study_protocol, pw_controller, paper_trading, power_profile, usage_report và yara_scanner.

- **Study Protocol** dùng tiêu đề cửa sổ và kiểm tra webcam định kỳ khi bắt đầu học. Tiêu đề không rõ nội dung có thể được gửi tới AI. Dùng stop để kết thúc.
- **Physics Wallah** có thể mở trang học. Điều khiển video cần thẻ PW có kết nối CDP cục bộ. Danh mục khóa học cần mã truy cập của bạn trong cài đặt plugin. Jarvis không lấy token từ trình duyệt.
- **Paper Trading** dùng tiền mô phỏng. Báo giá cần máy chủ MCP yahoo_finance cùng công cụ yfinance_get_ticker_info.
- **Power Profile** có chế độ lite và full. **Usage Report** đọc thời lượng và trạng thái các lần chạy plugin. **YARA** có 12.807 quy tắc theo danh mục và cần yara-python để quét thực tế.
- Tác vụ nền mặc định chọn chuyên gia tự động. Dùng background_tasks với action=agents và query để tìm chuyên gia. Có 81 hồ sơ tổng cộng và 6 kỹ năng trong skills. Hồ sơ Secrets & Credential Hygiene Engineer được viết bổ sung vì ZIP chỉ có tên trong danh mục.

## Giọng nói

- Trong **CALL**, Smart interruption lọc âm ngắn khi Jarvis đang nói. Proactive calls cho phép gọi tới số cấu hình trong chế độ lịch gọi. Cả hai mặc định tắt. Tính năng gọi chủ động có thể gửi tiêu đề cửa sổ hiện tại tới AI. Camera cho cuộc gọi chủ động mặc định tắt.
- Để dùng trình khởi động vỗ tay thay thế, thoát trình khởi động cũ từ khay hệ thống rồi chạy `python clap_launcher.pyw --mark60`. Không có cờ này, Jarvis tiếp tục dùng trình khởi động hiện tại. Nhận dạng trực tuyến dự phòng chỉ dùng khi thêm `--online-speech`.
- Voice Lock dùng mẫu do chính bạn đăng ký bằng `python enroll_owner_voice.py`. Cần Resemblyzer để tạo và đối chiếu mẫu. Silero VAD là tùy chọn, khi thiếu sẽ dùng mức âm thanh. Khởi động lại sau khi đăng ký. Đây là bộ lọc giọng nói và không thay thế xác thực tài khoản.

## Phạm vi và kiểm tra

Không nhập dữ liệu cá nhân, cấu hình thiết bị, mẫu giọng nói, bản biên dịch YARA hoặc lịch sử trong ZIP vào Jarvis. Các bản sao đổi tên của tính năng điều khiển thiết bị và lập trình dùng lại chức năng hiện tại. Không tích hợp bộ trinh sát mục tiêu OSINT, kiểm thử xâm nhập, trích xuất thông tin đăng nhập hoặc vượt DRM.

Chạy các lệnh sau từ thư mục dự án.

```powershell
python -m unittest discover -s tests
python -m unittest core._mark60_tests
python tests/verify_agents_pack.py
python tests/smoke_mark60_ui.py
python tests/smoke_mark60_dependencies.py
```

Kiểm tra giao diện chạy ngoài màn hình và dùng dữ liệu giả cho Radar. Bài kiểm tra thư viện quét tệp tạm bằng 5 chế độ YARA rồi dùng giọng tổng hợp trên Windows để thử Silero VAD và Resemblyzer. Bài kiểm tra không ghi âm và không thay mẫu giọng của bạn. Dự án dùng PyTorch 2.9.1 vì bản 2.16 không đọc được tệp mô hình đi kèm Resemblyzer 0.1.4.

Các dịch vụ cần tài khoản, camera thực, cuộc gọi đi và máy chủ MCP bên ngoài cần kiểm tra riêng.
