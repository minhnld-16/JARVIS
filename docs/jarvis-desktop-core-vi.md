# Bước 2 · Điều khiển Windows trong JARVIS

## Kết quả mới nhất

Xem [báo cáo thử trực tiếp trên Windows](computer-use-verified-vi.md) cho chín trang web, hai cách mở ứng dụng, dọn tab và đóng cửa sổ thu nhỏ. Lượt kiểm tra mới dùng bộ điều khiển thật của JARVIS.

## Sử dụng

Sau khi khởi động lại JARVIS, dùng phiên hỗ trợ cả ảnh và công cụ. Nói hoặc gõ trực tiếp trong JARVIS. Ví dụ

- “Điều khiển máy tính, nhìn Calculator rồi bấm số 7.”
- “Khoanh nút tìm kiếm trên màn hình, không bấm.”
- “Trong nền, bấm nút số 7 trong Calculator.” Cửa sổ cần đang mở, chưa thu nhỏ và có tiêu đề khớp duy nhất.

Mở **Ctrl+Alt+F** để chọn tự động hoặc xác nhận từng yêu cầu. Trên máy này đã bật tùy chọn tự động theo yêu cầu. Khi bật, JARVIS nhận lệnh tại máy và gửi ảnh vào phiên AI mà không hỏi lại quyền chụp cho từng việc. Ở chế độ thông thường, ảnh toàn màn hình được chọn sẽ đi tới mô hình của phiên JARVIS hiện tại. Hãy đóng hoặc che thông tin riêng tư. Ctrl+Alt+F trong JARVIS mở lựa chọn tốc độ chuột và màn hình. Nút Dừng hoặc Esc hai lần kết thúc điều khiển. Khi điều khiển trực tiếp, người dùng di chuột hoặc dùng bàn phím cũng ngắt thao tác. Trong nền, chuột và bàn phím vẫn dành cho người dùng.

## Cập nhật Computer Use tự động

- Lệnh gõ tại máy đi cùng ảnh đầu tiên vào JarvisLive. Với giọng nói, nếu Live đề xuất mở phần mềm qua đường tắt, lõi chuyển yêu cầu điều khiển đã nhận diện sang quan sát màn hình. JARVIS giữ nguyên nội dung người dùng nói. Đối số tên ứng dụng do mô hình đoán không có quyền mở phiên.
- Trước đây, thao tác đầu tiên luôn mở Confirm và đoạn nhận dạng bất kỳ cũng có thể kích hoạt công cụ. Nay câu rời như “game màu trắng á” không tự cấp quyền. Chưa có bản ghi âm để kết luận tại sao nhận dạng thành câu này.
- Mỗi ảnh có mã năm chữ số. Khi Windows cung cấp thông tin hỗ trợ truy cập, JARVIS có thể chọn đúng điều khiển bằng mã trên ảnh hiện tại. Lõi ánh xạ tâm của điều khiển sang tọa độ, kiểm tra nhãn, ảnh và cửa sổ trước khi gửi thao tác. Những nơi không có nhãn vẫn dùng ảnh và tọa độ.
- Với yêu cầu soạn nháp, “không bấm Gửi” không còn vô hiệu hóa mọi thao tác. Lõi yêu cầu chọn vùng nhập, ngăn điền nháp vào thanh địa chỉ và ngăn gửi thêm thao tác sau khi nhập nháp.
- Lần thử ban đầu, trước khi bổ sung thao tác Windows tự động, dùng cửa sổ Chrome thật. Mô hình chọn thao tác và tạo nội dung. Bộ thử dùng Computer Use để thực hiện trên giao diện, có can thiệp khi tọa độ chưa đúng và ô chat chưa được chọn. Đã kiểm tra ô Hỏi ChatGPT chứa “Mô tả ngắn gọn về lỗ đen.” và không gửi. Sau sửa, mô hình chọn thẻ ChatGPT theo mã điều khiển, nhìn thấy bản nháp đã có và kết thúc. Lần thử mới sau đó đã chạy trọn luồng bằng bộ chuột và bàn phím của JARVIS.
- Kiểm thử mô phỏng xác nhận hướng đi cho cả lệnh gõ mở ChatGPT và lệnh thoại mở Antigravity khi mô hình đề xuất nhầm Antigravity IDE. Chưa xác minh mở Antigravity trực tiếp bằng giọng nói.

## Một vòng suy luận cho điều khiển máy tính

Trước đây, JARVIS chuyển yêu cầu sang plugin, bảng điều khiển và tiến trình Freefall riêng. Công cụ screen_agent cũng có vòng lập kế hoạch riêng. Việc JARVIS chuyển yêu cầu đi chưa chứng minh ứng dụng đã thực hiện đúng.

- main.py đăng ký operate_screen trực tiếp trong JarvisLive và nhận lệnh qua ngữ cảnh nói hoặc gõ tại máy. Cùng phiên quản lý mô hình, hội thoại, bộ nhớ và giọng nói. Không mở phiên AI thứ hai cho việc điều khiển.
- core/desktop_routines.py thực thi các thao tác có điều kiện kiểm tra rõ ràng như chọn shortcut, tìm ứng dụng qua Start, nhập nháp và đọc lại nội dung. Các thao tác này chạy trong công cụ lõi, không mở vòng suy luận mới.
- core/desktop.py nhận một lệnh mỗi lượt từ Live, quản lý sự đồng ý, mã ảnh, dừng và trả ảnh mới về chính phiên đang chạy. Các quy tắc rủi ro cục bộ không gọi AI. JARVIS quyết định thao tác tiếp theo và thời điểm kết thúc.
- core/desktop_windows.py dùng lại các hàm chụp, ánh xạ tọa độ và đo thay đổi của thư viện. Bộ thực thi, bộ theo dõi đầu vào và cơ chế ngắt đến từ bản nguồn đã cập nhật ở Bước 1. Mã nguồn và giấy phép gốc vẫn nằm trong vendor/freefall để bảo toàn các chỉnh sửa. JARVIS không khởi động CLI, máy chủ, mô hình, prompt hay bộ lập kế hoạch độc lập của thư viện.
- core/desktop_uia.py là tiến trình trợ giúp một lần để đọc Windows UI Automation hoặc gọi đúng nút, có thời hạn 5 giây. Cách này tránh để COM của ứng dụng đích làm kẹt phiên JARVIS. Không có mô hình hoặc bộ nhớ hội thoại trong tiến trình này.
- gui/window.py và gui/desktop_ink.py chỉ xử lý giao diện trên luồng Qt. Cấu hình nằm trong hệ thống cấu hình JARVIS. Đăng ký MCP cũ do ứng dụng tạo được giữ trên đĩa nhưng không còn hiện hay kết nối được qua MCP Host.
- Đã gỡ plugin screen_agent và vòng lặp cũ. Khi không có liên kết thêm vào giỏ, công cụ mua sắm mở trang sản phẩm cho người dùng và không tự bấm. Screen Lens độc lập vẫn giữ các tiện ích minh họa. Lệnh nhạc thông thường vẫn dùng spotify_control. Yêu cầu thao tác giao diện có thể dùng operate_screen.

## Kiểm thử trên máy Windows

Các bài thử dùng Calculator thật, không dùng micro. Bộ kiểm thử cho phép tự xác nhận duy nhất trong phạm vi bài thử với cửa sổ Calculator và chặn đầu vào ngoài dự kiến. Bài thử trực tuyến dùng JarvisLive với phiên Gemini Live chỉ đăng ký operate_screen và chỉ gửi ảnh Calculator. Bài thử nạp toàn bộ danh sách công cụ và giao diện Qt chạy riêng, ngoại tuyến.

| Thử nghiệm | Quan sát và kết quả |
|---|---|
| AI chọn nút trong nền | Lần đầu mô hình ước lượng tọa độ trúng nút nghịch đảo. Bộ kiểm thử chặn trước khi bấm. Đã đổi sang đối chiếu tên nút duy nhất qua UI Automation. Sau sửa, AI chọn Seven, Windows xác nhận 0 → 7. Một lần gọi lại với mã ảnh cũ bị chặn. |
| Chuột và bàn phím trực tiếp | Lệnh kiểm thử định sẵn, không gọi AI. Con trỏ di chuyển thật tới Eight rồi bấm, sau đó gửi phím 9. Windows xác nhận 7 → 78 → 789. |
| Thao tác nền lần hai | AI chọn Four, Windows xác nhận 789 → 7.894. JARVIS nhận ảnh sau thao tác và mô hình gọi finish. |
| AI đọc ảnh và gửi phím | Không đưa đáp án trong yêu cầu. Mô hình ban đầu đoán phím 0 với mã ảnh sai. Lõi không gửi phím. Khi nhận đúng ảnh, mô hình chọn 4, Windows xác nhận 7.894 → 78.944. Mô hình nhận ảnh mới và gọi finish. |

Đã đóng cửa sổ Calculator dùng cho thử nghiệm. Mã ảnh giảm nguy cơ phát lại lệnh cũ nhưng không đảm bảo mọi quyết định nhìn ảnh đều đúng.

## Kiểm thử tự động

| Phạm vi | Kết quả |
|---|---|
| tests/test_desktop_core.py | 17/17 |
| tests/test_desktop_routines.py | 11/11 |
| tests/test_coding_tools.py | 8/8 |
| tests/test_spotify_control.py | 51/51 |
| tests/test_upstream_integration.py lọc spotify | 4/4 |
| test_jarvis_drive.py, test_windows_input.py, test_windows_hook.py trong vendor | 30/30 |
| tests/smoke_desktop.py | Đạt. Kiểm tra khai báo duy nhất, chặn mô hình thiếu Vision, nhập chữ và bản chép giọng nói mô phỏng, chuyển ảnh, lớp hướng dẫn và nút dừng. |
| tests/smoke_startup.py | Đạt. Nạp 66 action, 106 plugin hoạt động. |

## Giới hạn cần biết

- Phiên điều khiển chỉ nhận yêu cầu tại máy, có thời hạn 180 giây và tối đa 40 lượt thao tác hoặc quan sát. Quyền chụp theo từng yêu cầu tùy thuộc cấu hình. Các thao tác bị nhận diện là nhạy cảm vẫn cần xác nhận.
- Chế độ nền chỉ bấm được nút có tên duy nhất hỗ trợ Invoke trong Windows UI Automation. Không tự chuyển sang gõ hoặc bấm chuột toàn hệ thống khi gặp ứng dụng không hỗ trợ.
- Chưa thử trực tiếp bằng giọng nói, chưa xác minh mọi phần mềm và chưa chạy lại Spotify thật trong Bước 2. [Báo cáo Spotify của lần trước](spotify-desktop-verification-vi.md) ghi kết quả từng bài. Pop-up quảng cáo chỉ được kiểm thử mô phỏng.
- Có bản sao các tệp cũ tại cache/before-desktop-core.zip trên máy này. Không dùng lại lệnh cài đặt hay bảng Freefall cũ.
