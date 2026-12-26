# Kiểm thử JARVIS với Spotify Desktop trên Windows

Đã gọi plugins.spotify_control.execute_sync và worker Python biệt lập của JARVIS trên Spotify Desktop đang đăng nhập. Không thử qua micro hoặc gửi lệnh Telegram thật. Worker dùng cây giao diện Windows UI Automation để đọc tên, vị trí và trạng thái. FREEFALL WindowsBackend điều khiển con trỏ, bấm, cuộn và gửi Enter. Ô tìm kiếm nhận văn bản qua UI Automation với đường dự phòng gõ Unicode. Không có bước phân tích ảnh bằng mô hình thị giác.

## Tìm kiếm chung

Mã cũ ở actions/spotify_controller.py mở trang tìm kiếm rồi bật/tắt trình phát bằng phím chung. Worker riêng đòi tên bài trên nút trong khi kết quả đầu có thể chỉ ghi “Phát”. Đã chuyển lệnh có tên bài sang worker, đối chiếu bài và nghệ sĩ cùng hàng, giới hạn nút “Phát” trong hàng có liên kết bài khớp. Chỉ báo thành công khi đúng bài, đúng nghệ sĩ được yêu cầu, trạng thái đang phát và thời gian tăng.

| Bài | Nghệ sĩ | Kết quả thực tế |
|---|---|---|
| Miên Man | Minh Huy | Đạt, gồm lệnh “mở bài Miên Man của ca sĩ Minh Huy trên Spotify” |
| Quá Đủ Rồi | CoolKid | Đạt |

## Pop-up

Mã cũ không kiểm tra hộp thoại. Worker kiểm tra trong quá trình chờ, tìm, cuộn và trước thao tác. Chỉ bấm nút từ chối hoặc đóng phù hợp trong hộp thoại, kiểm tra hộp thoại biến mất rồi tiếp tục. Nếu vẫn bị che, dừng để tránh bấm xuyên. Kiểm thử mô phỏng đạt với pop-up Premium trước nút Phát, hộp thoại không đóng được và hộp thoại ngoài phạm vi. Không có pop-up quảng cáo thật trong đợt thử, nên chưa xác minh trên giao diện quảng cáo thực. Không bỏ qua quảng cáo âm thanh.

## Playlist iu đời iu cả emm <3

Spotify hiển thị 215 bài. Khi rê chuột, số thứ tự có thể biến mất. Cây giao diện còn có hàng ngoài màn hình và bảng đề xuất. Worker giới hạn tìm trong bảng mang tên playlist, cuộn các vùng chồng lấn, đọc lại khi Spotify thay hàng và xác minh ngữ cảnh phát. Đã tăng thời gian chờ của worker và Telegram. Trong quá trình sửa đã gặp lỗi COM và bỏ sót bài đầu khi cuộn từ cuối. Đã bổ sung chờ về đầu và đọc lại khi hàng hết hiệu lực.

Kết quả lượt chạy liên tiếp sau sửa. Thời gian đo gồm khởi động worker và bước đọc lại trạng thái độc lập sau lệnh, có thêm 1,5 giây chờ. Mỗi bài đều có tiến trình tăng và thanh phát hiển thị đúng nghệ sĩ. Không dùng ô lọc playlist.

| Vị trí | Bài | Nghệ sĩ | Thời gian | Kết quả |
|---|---|---|---|---|
| 1 | Miên Man | Minh Huy | 7,9 giây | Đạt |
| 58 | Giá Như | CoolKid, Dangrangto | 9,5 giây | Đạt |
| 104 | Thanh Xuân | Da LAB | 18,0 giây | Đạt |
| 211 | Nghe Như Tình Yêu | HIEUTHUHAI | 25,6 giây | Đạt |
| 215 | Quá Đủ Rồi | CoolKid | 17,8 giây | Đạt |

Đã thử riêng Track 06 của Tyronee, VSTRA, Obito ở vị trí 3 và xác nhận phát đúng. Sau thử nghiệm đã tạm dừng nhạc. Không khôi phục bài và hàng chờ ban đầu.

## Kiểm thử tự động

- 51 kiểm thử trong tests/test_spotify_control.py đạt.
- 7 kiểm thử trong tests/test_freefall*.py đạt.
- 4 kiểm thử lọc theo spotify trong tests/test_upstream_integration.py đạt.
