# Bước 1 · Cập nhật FREEFALL trong JARVIS

## Phiên bản và phạm vi

- Nguồn [walidboulanouar/freefall](https://github.com/walidboulanouar/freefall), nhánh main. Đã kiểm tra lại HEAD sau khi cập nhật.
- Bản nền suy ra từ nội dung là [1f002b4](https://github.com/walidboulanouar/freefall/commit/1f002b4324009c5ab8632d7c0649e4be8cd14788), phiên bản 0.3.0. Thư mục vendor/freefall ban đầu không có lịch sử Git riêng và chưa được kho JARVIS theo dõi. Đã đối chiếu 81 commit và loại khác biệt xuống dòng, tệp sinh tự động và dữ liệu chạy. Không thể quy tác giả từng thay đổi cho một cá nhân.
- Đích [37d747d](https://github.com/walidboulanouar/freefall/commit/37d747d110e1093595deb28cd495682382e15e0a), phiên bản 0.3.1 tại đầu nhánh, có các thay đổi sau commit phát hành. [So sánh 15 commit](https://github.com/walidboulanouar/freefall/compare/1f002b4...37d747d) gồm 224 tệp thêm, 199 tệp sửa, không xóa tệp nguồn.
- Gộp ba chiều trong cache/ff-review-37d747d, giữ bản gốc và kiểm tra tệp trước khi thay thế. Đã đối chiếu 1.020 tệp với cây sau gộp và đối chiếu ứng dụng Windows với bản vừa biên dịch. Python 3.13 của FREEFALL và metadata cùng báo 0.3.1. Không đổi môi trường Python chính hoặc khóa API của JARVIS.

## Thay đổi đáng chú ý và rủi ro tương thích

| Phạm vi | Điều thay đổi | Tác động với JARVIS |
|---|---|---|
| Danh sách tác vụ | CLI nhận nhiều giá trị --text, hỗ trợ danh sách đánh số hoặc gạch đầu dòng, tối đa 20 mục. Mỗi mục được kiểm tra riêng. | Văn bản nhiều dòng có thể được tách thành nhiều tác vụ. Đã sửa kênh JARVIS_DRIVE để kết quả cuối không che kết quả lỗi hoặc mục chưa chạy. Điểm của cả danh sách là điểm thấp nhất khi tất cả mục đều đạt ngưỡng 0,8. |
| Phản hồi màn hình | Bộ quyết định chờ tải trang, hộp thoại và chuyển động. Có thể thử kiểm tra lại kết quả khi ảnh chưa ổn định. | Thời gian chờ có thể khác. Quy trình đã lưu cần ảnh mới sau thao tác trước, thiếu ảnh thì dừng. |
| Windows | Sửa mất cú bấm đầu, lấy lại tiêu điểm sau xác nhận, chụp cửa sổ, nhập nền, phím tắt và chuỗi Unicode có dấu hoặc emoji. | Biên dịch lại client Rust cùng phiên bản giao thức và kiểm tra ánh xạ tọa độ. |
| Quyền và dừng | Tăng kiểm tra khi gửi lại, chia sẻ dữ liệu cá nhân, trường nhạy cảm và tác vụ thiếu xác nhận. Esc hai lần kết thúc dưới trạng thái đã dừng. | Có thể hỏi lại hoặc dừng sớm hơn. Giữ xác nhận của JARVIS và kiểm tra chủ phiên. |
| Server và MCP | Chỉ báo sẵn sàng sau khi mở cổng thành công, dọn yêu cầu đang chờ khi đóng phiên, giới hạn 10 giây cho một số truy vấn chỉ đọc. | Tránh mở client khi cổng bị chiếm. MCP chỉ hoạt động khi người dùng mở phiên tương ứng. |
| Mô hình và tiếng nói | Khởi động trước kết nối, sửa Gemini Live, xử lý âm thanh, WAV, nhận dạng lệnh và đồng bộ phiên Codex. | Không tự bật dịch vụ, không cấp thêm quyền và không thay nhà cung cấp đã chọn. |
| Nền tảng khác | Có cập nhật macOS, Linux, tài liệu và công cụ đánh giá. | Chỉ kiểm thử trên Windows. |

## Đối chiếu toàn bộ 15 tệp tùy biến

Đường dẫn tính từ vendor/freefall. Tám tệp cùng được hai phía sửa, năm tệp trong số đó cần giải quyết xung đột thủ công.

| Tệp | Nội dung đã bảo toàn hoặc cách gộp |
|---|---|
| clients/core/src/consent.rs | Đưa câu hỏi đồng ý lên Qt qua kênh riêng. Đầu vào trống không được xem là đồng ý. |
| clients/core/src/runner.rs | Giữ kết nối Live và MCP, tiếp tục nhận ảnh và sự kiện khi không có lệnh đầu vào. |
| clients/core/src/session.rs | Chuyển yêu cầu xác nhận thao tác về JARVIS, lược nội dung gõ khỏi thông báo. |
| src/freefall/act/executor.py | Di chuyển con trỏ theo từng bước và hủy trước khi bấm nếu người dùng giành quyền. |
| src/freefall/cli.py | Gộp thủ công bộ tạo tác vụ mới với ngưỡng Vision, tốc độ chuột, dừng, cổng riêng và trả kết quả. Theo dõi tác vụ hiện hành khi chuyển mục. |
| src/freefall/jarvis_prompt.py | Giữ kênh trả lời có mã riêng, hủy khi mất tiến trình cha và bổ sung tổng hợp kết quả danh sách. |
| src/freefall/mcp/__init__.py | Không tự tạo phiên khác khi chưa có phiên chia sẻ từ JARVIS. |
| src/freefall/safety/terminal.py | Chuyển câu hỏi từ terminal sang JARVIS. |
| src/freefall/server/__init__.py | Gộp thủ công tín hiệu sẵn sàng khi mở cổng, kiểm soát MCP và theo dõi tiến trình cha. |
| src/freefall/server/dispatch.py | Gộp thủ công điều phối vẽ Qt và giới hạn lệnh mới. |
| src/freefall/server/jarvis.py | Giữ cầu nối âm thanh, vẽ, xác nhận hiển thị, quy trình và kết quả. |
| src/freefall/server/session.py | Gộp thủ công khởi tạo phiên đã xác thực, âm thanh, ảnh và đóng các yêu cầu đang chờ. |
| src/freefall/tasks/routines.py | Đã đối chiếu đủ 11 vai trò Windows trong ACTIONABLE mới. Dùng danh sách chung và giữ bộ lọc hộp thoại mới. Bản vá cũ vẫn có trong bản sao. |
| tests/test_jarvis_drive.py | Giữ kiểm thử tọa độ, ngắt chuột và bổ sung trường hợp danh sách chỉ thành công ở mục cuối. |
| tests/test_jarvis_windows.py | Giữ kiểm thử âm thanh, dọn phiên và quyền tải quy trình. |

Các điểm tích hợp hiện có bên ngoài thư mục vendor như main.py, ui.py, core/freefall_runtime.py, core/freefall_voice.py, gui/freefall_panel.py, gui/freefall_ink.py, plugins/freefall.py và plugins/_spotify_desktop.py được giữ nguyên trong bước này.

## Sao lưu

Thư mục cache/ff-before-37d747d chứa freefall-0.3.0.zip đã kiểm tra CRC, freefall-windows.exe cũ, jarvis-local.patch so với 1f002b4, jarvis-0.3.1.patch so với 37d747d, danh sách tệp cập nhật và nhật ký. Đây là bộ nhớ đệm cục bộ. Không dọn thư mục này nếu còn cần bản khôi phục. Nếu cần quay lại, phải đồng bộ cả mã Python, metadata cài đặt và client Rust. Không giải nén đè lên thư mục đang hoạt động vì sẽ sót các tệp mới.

## Đề xuất Bước 2, chưa triển khai

1. **Giữ** JarvisLive trong main.py làm nơi duy nhất nhận yêu cầu, duy trì ngữ cảnh và ra quyết định. Dùng lại core/gemini.py, core/confirm.py, core/tool_runtime.py, bộ nhớ và cấu hình của JARVIS. Qt tiếp tục là nơi duy nhất cập nhật giao diện.
2. **Gộp** chụp ảnh, xác định cửa sổ, UI Automation, ánh xạ tọa độ, điều khiển chuột và bàn phím, dừng khẩn cấp, chờ giao diện và xác minh thành các hàm gọi trực tiếp. Mỗi hàm chỉ làm một việc có giới hạn và trả quan sát về vòng suy luận JARVIS. Không phát sinh phiên nói chuyện hay bộ nhớ thứ hai.
3. **Bỏ khỏi đường chạy** plugin ra lệnh cho FREEFALL, lệnh run/serve, prompt và vòng Brain.run riêng, lưu tác vụ riêng, giọng nói và nhãn FREEFALL trên giao diện. Chỉ bỏ từng thành phần sau khi có kiểm thử tương đương. Giữ giấy phép và thông tin tác giả trong mã nguồn.
4. **Đối chiếu trước khi chuyển hẳn** các ca điều khiển nhiều cửa sổ, mất tiêu điểm, hộp thoại, hủy, đổi yêu cầu, lệnh từ xa, thiếu ảnh, kiểm tra kết quả và các luồng Spotify. Tách tiến trình kỹ thuật nếu cần cho COM hoặc hủy thao tác treo, không cho tiến trình đó tự suy luận.

## Kết quả kiểm thử Bước 1

| Nhóm | Kết quả |
|---|---|
| Biên dịch Rust release trên Windows, kiểm tra các gói Python | Thành công. 54 gói tương thích. |
| Rust client-core và Windows, kiểm thử thư viện | 76 + 102 đạt, không lỗi. |
| Python FREEFALL, nhóm mở rộng | 3.473 đạt, 11 bỏ qua, không lỗi. |
| Python bổ sung, gồm kiểm tra ảnh mới, chờ giao diện, tác vụ và thay đổi ở cầu nối JARVIS | 211 đạt, 6 bỏ qua vì bộ kiểm tra Codex chưa hỗ trợ Windows. Có phần trùng với nhóm trên. |
| JARVIS định tuyến và môi trường FREEFALL | 9 đạt. |
| Hồi quy Spotify | 51 đạt. Không phát nhạc thật trong đợt cập nhật. |
| Kiểm tra tích hợp | smoke_startup, smoke_freefall và smoke_freefall_voice đạt. Đã khởi tạo 66 action và 108 plugin, chạy client Windows với ảnh mẫu, thử hủy trước khi chụp, kiểm tra MCP, vẽ Qt, nhận lệnh nói mô phỏng, gõ, đổi lệnh và xác minh kết quả. |

Giới hạn của kiểm thử tích hợp: công cụ point trả lỗi không có mô hình định vị riêng trong cấu hình mô phỏng. Kịch bản cho phép phản hồi này. Không xác nhận khả năng định vị bằng Dexter, micro thực, API thị giác trả phí hoặc điều khiển chuột thật qua nhiều ứng dụng trong lượt nâng cấp này. Không chạy các bài E2E có thể gửi phím lên desktop đang dùng.
