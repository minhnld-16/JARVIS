# Lập trình bằng giọng nói trên Windows

Mở lại Jarvis sau khi cập nhật. Với dự án có sẵn, kéo thư mục vào Jarvis hoặc đọc đường dẫn đầy đủ. Xóa thư mục khỏi ô tải lên trước khi yêu cầu tạo dự án riêng trong Desktop\JarvisProjects.

| Câu lệnh | Kết quả dự kiến |
| --- | --- |
| Xây dựng ứng dụng quản lý kho bằng Flutter và SQLite. | Codex tạo dự án và kiểm tra theo công nghệ đã chọn. |
| Sử dụng Antigravity để code ứng dụng theo đề cương. | Jarvis đọc văn bản và bảng từ DOCX đang đính kèm rồi gửi yêu cầu cho Antigravity. |
| Dùng Claude Code tạo API bằng Go. | Claude Code tạo dự án sau khi đăng nhập. |
| Jarvis, sửa lỗi đăng nhập và chạy lại test. | Codex thực hiện trong thư mục dự án. |
| Dùng Antigravity chạy test, chỉ báo cáo, đừng sửa mã. | Antigravity nhận yêu cầu chỉ kiểm thử. |
| Dùng Claude Code viết thêm test cho hàm tính tổng. | Claude Code nhận việc nếu đã đăng nhập. |
| Tác vụ lập trình đến đâu rồi? | Jarvis đọc trạng thái gần nhất của phiên. |

Mỗi lệnh mới mặc định dùng Codex. Nếu công cụ được chọn lỗi, Jarvis báo lỗi và không chuyển công cụ. Jarvis xử lý một dự án tại một thời điểm. Giới hạn mỗi lượt là 30 phút. Khi hết thời gian hoặc gặp lỗi, các thay đổi đã ghi có thể còn trên đĩa. Nên lưu phiên bản trước khi giao việc.

CLI chạy trực tiếp trong thư mục dự án và có thể gửi nội dung liên quan cho nhà cung cấp tương ứng. Chỉ chọn dự án tin cậy, phù hợp để chia sẻ. Quyền thực thi tùy CLI và tài khoản. Yêu cầu chỉ kiểm thử là hướng dẫn cho mô hình. Báo cáo dựa trên đầu ra CLI. Trạng thái reported nghĩa là đã có báo cáo, hãy xem kết quả từng test trong đó.

Khi CLI khởi chạy, bảng tiến độ hiển thị PID, thời gian và đường dẫn. Jarvis cập nhật khoảng 15 giây một lần. Với yêu cầu tạo ứng dụng, Jarvis kiểm tra có file đầu ra mới hoặc đã sửa. Khả năng biên dịch và chạy test phụ thuộc vào SDK, thư viện và quyền trên máy.

## Cài lại nếu mất thư mục cache

Trên Windows x64 với npm, chạy .\tools\setup_coding_tools.ps1 từ thư mục Jarvis để khôi phục Antigravity CLI và Claude Code. Codex dùng bản có trong PATH hoặc ứng dụng Codex đã cài. Đăng nhập Claude Code bằng tools\login-claude.cmd. Nếu Antigravity yêu cầu đăng nhập, chạy .\cache\coding-tools\agy.exe login.

## Thêm CLI

Trong core/coding_tools.py, thêm một mục vào TOOLS với khóa riêng và Adapter gồm tên hiển thị, các cách đọc, đường dẫn tệp thực thi, tham số cố định và hàm phân tích báo cáo nếu cần. Mặc định CLI nhận UTF-8 qua stdin. Với CLI nhận câu lệnh ở đối số cuối, đặt prompt_arg=True. Hàm phân tích cần báo lỗi khi thiếu quyền, thiếu đăng nhập hoặc kết quả không hợp lệ. Danh sách công cụ trong hướng dẫn giọng nói được tạo từ TOOLS. Mở lại Jarvis để nạp thay đổi.

Chạy python -m unittest discover -s tests -p test_coding_tools.py để kiểm tra ngoại tuyến. Lệnh python tests/smoke_coding_voice.py mô phỏng bản chép lời, gọi các CLI thật trên dự án tạm và có thể dùng hạn mức tài khoản.
