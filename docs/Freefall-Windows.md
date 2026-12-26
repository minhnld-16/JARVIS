> **Tài liệu lưu trữ trước Bước 2.** Bảng điều khiển và lệnh cài đặt dưới đây đã ngừng sử dụng. Xem [hướng dẫn điều khiển hiện tại](jarvis-desktop-core-vi.md).

# Freefall trong Jarvis trên Windows

## Dùng giọng nói

Khi Jarvis đang nghe, nói thẳng yêu cầu. Jarvis có thể gọi Freefall, tự chọn chế độ và chạy ẩn. Bạn không cần mở bảng hay bấm **Chạy**. Nếu muốn chỉ định công cụ, bắt đầu bằng “Jarvis, dùng Freefall…”.

| Câu lệnh | Chế độ dự kiến |
|---|---|
| Jarvis, dùng Freefall chạy mô phỏng ngoại tuyến. | Mô phỏng bằng ảnh mẫu |
| Chỉ cho tôi nút lưu trong Word. | Hướng dẫn |
| Lập kế hoạch thao tác, không bấm gì. | Xem kế hoạch |
| Gõ “Xin chào” trong Notepad đang mở ở chế độ nền. | Thao tác nền |
| Chuyển sang Chrome rồi cuộn xuống. | Drive |
| Jarvis, bật chế độ Live của Freefall. | Live |

Khi Jarvis hỏi quyền chia sẻ hoặc điều khiển, nói **Xác nhận** hoặc **Hủy bỏ** trong 45 giây. Nói **Dừng Freefall** để ngắt. Lệnh từ xa và lệnh gõ không được tự khởi chạy theo cơ chế thoại. Các tác vụ nền cần có ứng dụng đích đang mở. Nếu Jarvis chọn nhầm, hãy nói dừng rồi nêu rõ mục đích và tên ứng dụng.

Để tự chỉnh thông số, nói “Mở bảng điều khiển Freefall”, chọn **FREEFALL** trong ngăn công cụ hoặc nhấn **Ctrl+Alt+F** khi Jarvis có tiêu điểm. Bảng thủ công vẫn có nút **Chạy**.

## Chọn chế độ

| Chế độ | Hoạt động |
| --- | --- |
| Mô phỏng ngoại tuyến | Dùng ảnh dựng sẵn và kịch bản mẫu. Không chụp desktop. |
| Xem kế hoạch | Chụp màn hình hoặc ứng dụng chỉ định. Lập kế hoạch nhưng không bấm, gõ. |
| Hướng dẫn | Phản hồi bằng chữ và hình vẽ trên lớp phủ xuyên chuột. Dùng **Xóa nét vẽ** để xóa ngay. |
| Thao tác nền | Cần tên tiến trình như `notepad`. Dùng UI Automation và gửi thao tác tới cửa sổ đích. Nếu có nhiều cửa sổ cùng tên, kiểm tra kỹ cửa sổ được chọn. |
| Live | Truyền liên tục micro và hình ảnh tới dịch vụ Live đã chọn. Bản Live nền thao tác trong ứng dụng được chỉ định. |
| MCP | Mở phiên rồi kết nối **freefall** trong **MCP HOST**. Chế độ MCP nền cần ứng dụng đích. Đóng phiên để ngừng cấp quyền. |
| Drive | Dùng Python và Windows SendInput để điều khiển chuột và bàn phím sau bước xác nhận bổ sung. |
| Micro và WAV | Nhận lệnh giọng nói và lập kế hoạch. Chỉ lựa chọn Micro điều khiển thật mới gửi thao tác. |
| Quy trình | Sau thao tác nền đủ điều kiện, bấm **Lưu quy trình**. Chọn chế độ phát lại và kiểm tra tệp JSON. Nếu phần tử thay đổi, Freefall có thể chuyển lại cho mô hình lập kế hoạch. |

Dùng **Dừng** hoặc bấm **Esc hai lần trong một giây**. Hook có thể không nhận Esc khi cửa sổ quản trị viên có tiêu điểm. Khi gặp tình huống đó, quay lại Jarvis và chọn Dừng. Phiên Live và MCP giới hạn 30 phút. Phiên lệnh đơn trên trình khách Rust giới hạn 3 phút.

## Dữ liệu và cấu hình

- Xem kế hoạch vẫn có thể gửi nội dung màn hình cho mô hình từ xa. Dùng tên tiến trình để thu hẹp phạm vi khi có thể. Chế độ Drive, Micro và WAV dùng toàn màn hình đã chọn và không có lớp che cửa sổ quản lý mật khẩu của trình khách Rust. Hãy đóng nội dung nhạy cảm trước khi chạy.
- Bốn mô hình nhận dạng cục bộ nằm tại `%USERPROFILE%\.freefall\models`. Chọn Whisper Small hoặc Turbo để dùng với tiếng Việt. Nhận dạng cục bộ vẫn có thể chuyển văn bản và ảnh sang mô hình lập kế hoạch từ xa.
- Freefall dùng khóa Gemini qua `core.gemini`. Các nhà cung cấp khác dùng cấu hình riêng của Freefall. Không nhập khóa vào ô mô hình. Có thể nhập tên theo dạng `vendor:model`. Tùy chọn **Thử kết nối** gửi một yêu cầu văn bản ngắn có thể tính phí.
- Phiên màn hình dùng WebSocket loopback cổng 18765 cùng mã xác minh riêng. MCP chỉ truy cập phiên được mở ở chế độ MCP. Chín công cụ gồm observe, run_task, task_status, tasks, act, point, decide, stop và set_mode. Point cần ứng dụng đích cùng máy chủ Dexter riêng.
- Nhật ký phiên nằm tại `cache/freefall-runs`. Ghi chú ứng dụng, lịch sử, thông tin chấp thuận và cơ sở dữ liệu Freefall mặc định nằm trong `%USERPROFILE%\.freefall`. Có thể có tiêu đề và nội dung yêu cầu trong dữ liệu này.
- **Kiểm tra phiên bản** sẽ thông báo nếu thiếu khóa xác minh. ZIP 0.3.0 cung cấp danh sách khóa trống. Không cài cập nhật chưa xác minh.

## Kiểm thử và khôi phục

Chạy ở thư mục gốc Jarvis với PowerShell. Bộ cài dùng môi trường Python 3.13 riêng và yêu cầu Rust MSVC cùng Visual Studio C++ Build Tools khi biên dịch lại. Đóng phiên Freefall đang chạy trước khi dựng lại.

```powershell
.\tools\setup_freefall.ps1
python -X utf8 tests/smoke_freefall.py
python -X utf8 tests/smoke_freefall_voice.py
python -m unittest discover -s tests -p 'test_freefall_runtime.py'
.\cache\freefall\Scripts\python.exe -I -X utf8 -m freefall speech-model status
```

Bộ cài khôi phục Whisper Small mặc định. Các mô hình khác có thể tải từ bảng Freefall. Mã Freefall, tài liệu gốc và giấy phép MIT nằm trong `vendor/freefall`. Chạy pytest của Freefall từ thư mục này bằng Python của môi trường riêng. Thêm Git for Windows usr/bin và mingw64/bin vào PATH của tiến trình thử nghiệm để chạy kiểm thử tập lệnh sh. Mỗi kiểm thử Windows E2E cần chạy ở một tiến trình riêng vì backend khởi tạo COM và DPI một lần. Các kiểm thử đó chụp ảnh và có thể gửi phím thật. Chỉ chạy trên desktop thử nghiệm dành riêng.

Bản Windows dùng giao diện Qt của Jarvis. Ứng dụng Swift, ScreenCaptureKit, Apple Accessibility, tiện ích macOS và benchmark cần FixtureApp.app không chạy trực tiếp trên Windows. Hiệu ứng vẽ và thẻ câu trả lời trong Qt đơn giản hơn phiên bản Swift. ChatGPT qua Codex CLI vẫn bị Freefall từ chối trên Windows do thiếu cơ chế xác minh chủ sở hữu tệp tương ứng.
