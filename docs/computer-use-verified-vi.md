# Kiểm tra Computer Use trên Windows

JARVIS đã tự điều khiển Windows bằng chuột và bàn phím của bộ thực thi tích hợp. Không có bước bấm, nhập hoặc xác nhận hộ trong những lượt đạt dưới đây. Trình thử không thay bộ thực thi, trình chụp ảnh, bộ theo dõi đầu vào hay cổng xác nhận. Không dùng Selenium, Playwright, CDP hoặc API của trang để nhập liệu.

## Cách vận hành

Với lệnh được nhận diện, JARVIS dùng ảnh màn hình và Windows UI Automation để tìm vị trí thật, kiểm tra cửa sổ và trạng thái nhập. Trước mỗi thao tác, lõi kiểm tra ảnh còn phù hợp, tiêu điểm và quyền thực hiện. Sau thao tác, JARVIS kiểm tra lại kết quả từ giao diện. Không có tọa độ cố định.

Các bước quen thuộc nằm trong [core/desktop_routines.py](../core/desktop_routines.py). Đây là các thao tác xác định theo điều kiện, không phải một AI riêng. Khi dùng Live, JARVIS nhận ảnh kết quả và trạng thái xác minh trong cùng phiên. Những yêu cầu khác dùng khả năng quan sát và chọn từng thao tác của JARVIS. Mức độ ổn định trên ứng dụng chưa thử có thể khác.

## Kiểm thử thực tế

| Đích | Bằng chứng quan sát được |
|---|---|
| ChatGPT | JARVIS Live nhận lệnh gõ, hiện Desktop, nhấp đúp Google Chrome, gõ địa chỉ, bấm ô chat, tới cuối bản nháp thử nghiệm, nhập thêm câu và so sánh toàn bộ văn bản. Live nhận ảnh kết quả và gọi finish. Không gửi. |
| Gemini | Gõ “Gợi ý ba cách học từ vựng tiếng Anh.” và đọc lại đúng trong ô chat. Không gửi. |
| YouTube | Tự tìm “Hệ Mặt Trời”, cuộn và mở “Hệ Mặt Trời Kỳ Lạ Đến Khó Tin! 10 Sự Thật Kinh Ngạc”. Xác minh đúng mã video, vị trí phát tăng từ 3 lên 16 giây, dùng Alt+Trái và kiểm tra đúng truy vấn cùng các liên kết kết quả. Thử lại câu tìm kiếm không dấu ngoặc kép cũng đạt. |
| Google | Nhập “hành tinh Sao Hỏa” vào ô tìm kiếm và đọc lại đúng. |
| Wikipedia | Nhập “Solar System” và đọc lại đúng. |
| Bing | Nhập “Moon phases” và đọc lại đúng. |
| DuckDuckGo | Nhập “solar eclipse” và đọc lại đúng. |
| GitHub, Perplexity | Xác nhận địa chỉ và tài liệu web đã tải trong Chrome. Chưa thử nhập hay đăng nhập trên hai trang này. |
| Shortcut Desktop | Nhấp đúp đúng biểu tượng Google Chrome và Antigravity. Xác minh tiến trình sở hữu cửa sổ phía trước. Máy có cả Antigravity và Antigravity IDE. |
| Không có shortcut | Mở Start, gõ Calculator và Paint, chọn đúng hàng App, kiểm tra cửa sổ. Paint cũng đạt từ lệnh gõ qua JARVIS Live. |
| Tắt bớt tab | Một lượt giảm từ 4 còn 3. Lượt tiếp theo mở hai tab mới rồi đóng lần lượt từ 3 còn 2 rồi còn 1. So sánh mã tab trước và sau để giữ các tab khác. |
| Cửa sổ thu nhỏ | Hai lượt tìm đúng cửa sổ Paint trống ở trạng thái thu nhỏ, khôi phục, bấm nút đóng và xác minh cửa sổ cũ không còn. Không ép dừng tiến trình. |

Bản nháp ChatGPT kiểm tra được là “Mô tả ngắn gọn về lỗ đen. Cho một ví dụ dễ hiểu. Dùng ngôn ngữ đơn giản.” Chrome giữ lại bản nháp ban đầu trên các tab mới. JARVIS dừng khi phát hiện có chữ. Trong bài thử nối thêm, JARVIS chỉ nhập khi văn bản có sẵn trùng chính xác với bản nháp thử nghiệm đã biết.

## Những lỗi đã gặp và cách xử lý

- Trang tải lại làm ô nhập di chuyển. Đợi ô ổn định trước khi bấm, sau đó xác nhận lại tên và tiêu điểm.
- YouTube dùng ComboBox cho ô tìm kiếm. Đọc cả Edit lẫn ComboBox. Chờ đúng truy vấn và tiêu đề thay vì lấy nội dung cũ khi địa chỉ vừa đổi.
- Thanh tua trên máy dùng nhãn tiếng Việt “Thanh trượt tìm kiếm”. Đã nhận diện nhãn này, di chuột để hiện điều khiển và lấy hai số đo trước khi báo đã phát. Nếu không kiểm chứng được, vẫn quay lại khi đúng video còn ở phía trước và chưa bị ngắt.
- Start có tiêu đề trùng tên ứng dụng trong ô xem trước. JARVIS chỉ bấm mục App có tên chính xác, không bấm tiêu đề hay kết quả web.
- Khi người dùng giành quyền hoặc Chrome mất tiêu điểm, một số lượt dừng an toàn. Các lượt thử lại sau khi máy rảnh đã đạt. Không bỏ qua bảo vệ trong lúc thử.
- Trên Windows, khi không tìm được cửa sổ phù hợp, đường đóng cũ không còn gọi terminate để kết thúc tiến trình. Với nhiều cửa sổ trùng ứng dụng, luồng trực quan dừng để tránh đóng nhầm. Không tự bỏ qua lời nhắc lưu tài liệu.

## Thử lại

Các câu có thể nói hoặc gõ trực tiếp trong JARVIS

- Mở ứng dụng Antigravity
- Mở Paint
- Đóng ứng dụng Paint đang thu nhỏ
- Mở ChatGPT trên Chrome và nhập “Gợi ý ba cách học tiếng Anh.” vào ô chat, không gửi
- Tìm video “Hệ Mặt Trời” trên YouTube rồi cuộn, phát video và quay lại
- Tắt bớt tab trong trình duyệt

Ctrl+Alt+F trong JARVIS mở thiết lập. Chế độ tự động đang bật trên máy thử. Có thể giành lại quyền bằng chuột hoặc dừng bằng Esc. Chế độ dọn tab chỉ đóng tab trống trong cửa sổ Chrome đang hoạt động, tối đa năm tab mỗi lệnh và giữ ít nhất một tab. Không tự thay nội dung có sẵn, xử lý đăng nhập hay chấp nhận yêu cầu lưu thay người dùng.

[tests/live_desktop.py](../tests/live_desktop.py) chỉ chạy khi có cờ --live. Cờ --session chạy thêm đường nhận lệnh gõ JarvisLive và gửi ảnh kết quả vào phiên AI cấu hình trên máy. Bộ thử dùng giao diện ghi log thay cho HUD và không thu micro. Các ca khác gọi công cụ lõi trực tiếp với bộ thực thi Windows thật. Không kiểm thử nhận dạng tiếng nói qua micro.

Đợt hồi quy đạt 101 kiểm thử gồm 17 lõi, 11 thao tác Windows, 8 công cụ lập trình, 10 kho bí mật và 55 Spotify. Hai bài khởi động giao diện và chuyển ảnh sang Live cũng đã đạt.
