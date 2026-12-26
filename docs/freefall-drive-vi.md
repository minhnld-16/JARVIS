> **Tài liệu lưu trữ trước Bước 2.** Bảng điều khiển và lệnh cài đặt dưới đây đã ngừng sử dụng. Xem [hướng dẫn điều khiển hiện tại](jarvis-desktop-core-vi.md).

# Điều khiển ứng dụng Windows bằng FREEFALL

Nhập lệnh vào ô chat trên máy hoặc nói với JARVIS. Dùng tiền tố `Freefall:` trong ô chat để chọn rõ công cụ cho một tác vụ bất kỳ. Lệnh điều khiển trực tiếp dùng Drive. Phím Ctrl+Alt+F mở bảng chọn mô hình, màn hình và tốc độ di chuột.

| Mục đích | Lệnh ví dụ |
| --- | --- |
| Mở ứng dụng và gõ | Freefall: mở Notepad, gõ “Hẹn gặp lại” rồi kiểm tra dòng vừa gõ |
| Thao tác nhiều cửa sổ | Sao chép tiêu đề từ Chrome sang Notepad |
| Điều khiển Spotify bằng hình ảnh | Freefall: bấm ô tìm kiếm Spotify, tìm Miên Man của Minh Huy và phát bài |
| Chỉ hướng dẫn | Chỉ cho tôi nút lưu trong Word |
| Xem kế hoạch | Freefall: lập kế hoạch thao tác trong Excel, không bấm |
| Chạy nền | Gõ xin chào trong nền vào Notepad |
| Thay yêu cầu | Đổi lệnh Freefall, mở Paint |
| Dừng | Dừng Freefall |

## Trong phiên

- Drive xin phép chia sẻ ảnh **toàn màn hình đã chọn** và nội dung tác vụ với nhà cung cấp mô hình. Mặc định là Gemini. Ẩn thông tin riêng tư trước khi xác nhận. Mô hình có thể tính phí cho cả bước lập kế hoạch và kiểm tra hình ảnh. Xem kế hoạch cũng có thể gửi ảnh.
- Có thể nói hoặc gõ “Xác nhận”, “Hủy bỏ”, hoặc dùng nút trong JARVIS. Các bước nhạy cảm có thể yêu cầu xác nhận riêng.
- Di chuột để giành lại điều khiển, nhấn Esc hai lần trong một giây hoặc chọn DỪNG FREEFALL. Khi đang trả lời câu hỏi xác nhận, di chuột có thể dùng để chọn nút trả lời.
- Đổi lệnh sẽ kết thúc phiên cũ trước khi xin phép cho phiên mới. Thao tác đã thực hiện vẫn giữ nguyên.
- Drive sử dụng một màn hình mỗi phiên. Đặt các cửa sổ cần làm việc trên cùng màn hình. Không có đảm bảo hoạt động trong cửa sổ nâng quyền, màn hình bảo mật hay ứng dụng chặn chụp ảnh.
- Các yêu cầu nhạc thông thường vẫn có thể đi qua spotify_control. Muốn quan sát và thao tác bằng Vision, yêu cầu rõ thao tác trên giao diện hoặc gõ tiền tố Freefall.
- Với Drive, chỉ kết quả done có điểm xác minh từ 0,8 trở lên mới được báo đã kiểm tra. Đây là đánh giá của mô hình, không phải bảo đảm tuyệt đối.

## Kiểm thử

Đã kiểm tra khởi động JARVIS, lệnh nói mô phỏng qua Live, lệnh gõ qua ô chat, hủy, đổi yêu cầu và nhận kết quả từ tiến trình con. Kiểm thử bộ thực thi dùng đầu ra giả lập để kiểm tra tọa độ, chuyển động và ngắt giữa đường.

Trong phép thử riêng trên Windows Calculator, FREEFALL nhận ảnh cửa sổ thật và chọn tọa độ phím 7. Để không chiếm chuột đang được sử dụng, bộ kiểm thử chỉ cho phép thao tác trên phím 7 bằng UI Automation. Ảnh tiếp theo cho thấy 7 và bộ xác minh thị giác trả 1,0. Chưa kiểm chứng một phiên Drive tự thao tác trọn vẹn bằng chuột thật qua nhiều ứng dụng.
