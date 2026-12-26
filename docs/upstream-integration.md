# Tích hợp upstream Jarvis vào bản tùy chỉnh

## Trạng thái mã nguồn

- Upstream đã tích hợp: `61d9c3adce6629b8daac6b6f3f10239db0c1a369` (main của Maheshwar-labs/Jarvis-Mark-AI-Assistant).
- Mốc clone trước đó: `b9a2f9a40a93a184d035d114fd7a1eb6dd368fb0`.
- Nhánh đang làm việc: `codex/integrate-upstream`. 17 commit upstream mới sau c1e0084 đã fast-forward vào nhánh này; các tùy chỉnh và sửa tích hợp để ở working tree, chưa commit/push.
- Snapshot trước khi tích hợp: `_backup/pre-main-20261210-141827/workspace.zip`; bản vá tracked nằm cạnh ZIP. Git stash `pre-main-61d9c3a local customizations 2026-12-10` vẫn được giữ.
- ZIP có cấu hình cục bộ: chỉ giữ trên máy cá nhân, không đưa vào Git hoặc công khai.

## Những điểm đã sửa để tích hợp

1. Ghép toàn bộ main mới; giải quyết 9 tệp xung đột: .gitignore, clap_launcher.pyw, core/gemini.py, gui/window.py, holo_desk/layout.json, main.py, memory/config_manager.py, readme.md, setup.py. Giữ fullscreen, rearm/polling 1 giây và kiểm tra child đã thoát.
2. Thay các lambda handler bị bọc sai parameters hoặc gọi nhầm hàm phụ bằng handler đúng chữ ký loader. Bổ sung schema đầu vào thật; kết quả dict được chuyển thành chuỗi ở biên dispatch.
3. Giữ các plugin mặc định `calorie_counter`, `code_helper`, `flight_finder`, `game_updater`, `pushup_counter`. Bản action upstream tương ứng có hậu tố `_advanced` và chỉ dùng khi yêu cầu rõ biến thể đó.
4. Spotify Desktop mặc định vẫn là `spotify_control`, dùng UI Automation và không cần Spotify API. Cơ chế mới được đăng ký riêng là `spotify_mcp`; feature `features/spotify_mcp.py` cũng dùng đường MCP này.
5. Spotify MCP có timeout stdio, kiểm tra cancel/ESC, kill/reap tiến trình của chính nó; không tự retry hay mở Chrome phát nhạc khi kết quả chưa rõ. Không giết tiến trình khác để chiếm cổng 8888. OAuth helper chạy nền có thời hạn, không báo đã kết nối trước khi xong.
6. Giao diện MCP ghi Spotify credentials vào cùng `config/spotify-config.json` mà controller đọc. Không còn ghi nhầm sang thư mục source TypeScript.
7. `core/user_paths.py` dùng gốc dữ liệu Jarvis qua config_manager thay vì gốc BrahmaAI khác. API Keys và Discord token được ghi qua config_manager; bảo toàn các settings khác.
8. Giữ Gemini multi-key và Live key rotation; hợp nhất gemini_api_keys cũ và gemini_fallback_keys mới, lưu/xóa đồng bộ qua config_manager; giữ key hoạt động đến khi bị từ chối/hết quota. Thêm `core/model_compat.py` để các one-shot call kiểu SDK cũ/mới của action upstream đi qua `core.gemini`, có timeout và xử lý không có kết quả.
9. Giữ các tùy chỉnh Telegram/phonegate, Antigravity, clipboard, ESC/runtime và statusbar. Action clipboard mới cũng dùng reader có giới hạn trên Windows.
10. Khôi phục API theo dõi chủ đề của app cũ trong `actions/_topic_monitor.py`, đồng thời giữ monitor ngưỡng CPU/RAM/crypto/website mới. Bỏ việc monitor tự khởi chạy lúc import; hỗ trợ list/remove/check đúng dữ liệu app cũ.
11. Study Station dùng giao diện Qt native trong `gui/study_board.py`, không cần HTML/WebEngine còn thiếu trong upstream. Có lời giải từng bước, quiz, lật flashcard, mindmap dạng cây, chuyển trang và notepad. Worker chỉ phát signal; MainWindow tạo/cập nhật widget.
12. Sửa StudyGuard manager rỗng bằng timer học tập có start/pause/resume/stop/status. Upstream không cung cấp bộ phân loại tập trung bằng webcam: yêu cầu loại đó báo rõ chưa có, không báo giả đang theo dõi hay bịa focus score.
13. Circuit HUD được gọi qua signal trên Qt thread. Discord không tự cài thư viện khi import, có trạng thái connecting/online/error thật qua signal.
14. Thêm action `brahma_connect` để gọi gateway start/stop/status, danh sách, capabilities, pair/disconnect và execute. Sửa helper mobile autopilot tham chiếu module planner không tồn tại; dùng model gateway.
15. Bổ sung dependencies cần cho office, đồ thị, Discord, Instagram, network discovery, Kasa và brightness trong requirements.txt. Windows accessibility dùng bộ core.uia đã được upstream đưa vào.
16. Build Spotify MCP bằng Node 22.15.0; sửa yêu cầu engine cho phiên bản đã kiểm thử; cập nhật lockfile tương thích để npm audit không còn lỗi đã báo ở lock cũ.
17. Sửa updater mặc định trỏ đúng repository; không reset --hard, từ chối auto-update khi có local changes. Import boot_sentry không tự ghi đè source.
18. Sửa Smart Home đóng kết nối SQLite đúng cách để không giữ khóa tệp trên Windows. Bỏ các số đo tốc độ mạng giả trong fallback của feature speed test.

## Chức năng cần tài khoản hoặc phần cứng

Mã đã tích hợp không tự tạo tài khoản hay credentials. Chưa thử gửi tin nhắn thật, tắt máy, điều khiển thiết bị thật hoặc gọi dịch vụ trả phí trong quá trình kiểm thử.

- Spotify Desktop: ứng dụng cài trên Windows, đăng nhập một lần như trước.
- Spotify MCP: Node/npm, build server, Spotify developer credentials và OAuth. API có thể yêu cầu quyền tài khoản phù hợp với thao tác. Dùng Settings → MCP Servers để lưu, rồi yêu cầu authorize/auth. Nó không thay thế đường Desktop mặc định.
- Google Workspace: cần OAuth client và consent của người dùng; Gmail/Calendar tùy đường gọi có cấu hình riêng.
- Discord: cần bot token và quyền bot; Instagram cần đăng nhập/quyền dịch vụ.
- Brahma Connect: cần gateway đang chạy và thiết bị/agent đã ghép đôi. Smart Home cần thiết bị và account tương ứng.
- Antigravity: agy đã cài/đăng nhập nếu muốn ưu tiên account search; API/DDG vẫn là fallback.
- Gesture webcam/pushup: tùy tính năng cần webcam/MediaPipe/model đã cài; không tự bật camera trong smoke test. Voice wake ưu tiên openwakeword đã được cài/model sẵn; SpeechRecognition đã được cài và khai báo trong requirements cho wake-word/STT dự phòng.
- StudyGuard hiện hỗ trợ timer không camera. Không có số đo ngủ gật/điện thoại/focus-score bằng webcam trong snapshot upstream này.

Một số core module upstream là thư viện/hạ tầng cho các tính năng khác; việc có file trong repository không đồng nghĩa nó tự chạy nền hay đã được thử với dịch vụ thật.

## Kiểm thử

Chạy tại root bằng môi trường Python đã cài requirements:

```powershell
python -X utf8 -m unittest discover -s tests -v
python -X utf8 -m unittest core._telegram_tests -v
python -X utf8 -m core._clap_tests
python -X utf8 tests/smoke_startup.py
```

Spotify MCP:

```powershell
npm --prefix actions/spotify_mcp_server ci --ignore-scripts
npm --prefix actions/spotify_mcp_server test
npm --prefix actions/spotify_mcp_server audit
```

Kết quả cuối cùng được ghi trong logs/integration-*.log (logs không vào Git). Smoke startup dùng cấu hình account rỗng, không chạy phiên voice live hay worker/routines của người dùng; kiểm tra registry và các panel Qt ở chế độ offscreen.

Các test tích hợp đọc lại file Word/PDF/PPTX/XLSX thật sau khi tạo trong thư mục tạm, xác minh luồng Qt, schema SDK, key rotation, dispatch, giữ plugin mặc định và tiến trình MCP bị treo được dừng mà không gửi lại lệnh.

## Khởi chạy

`python main.py` khởi chạy bản tích hợp. Nếu Jarvis đang chạy từ trước khi sửa mã, cần đóng/mở lại để nạp module và schema mới. Không cần đổi API key hoặc ghép Telegram lại chỉ vì cập nhật này.

## Phần mới từ main ngày 10/12/2026

- Neural Air trong brahma/: bộ lọc con trỏ, pinch/click/drag, wrist volume, clutch và reticle. Sửa cờ dry_run để hotkey radial thực thi khi được gọi thật. Magnetic/radial là API phụ trợ trong snapshot upstream; chưa có cử chỉ mở menu riêng trong UI.
- HUD Stark/Quantum/Nova/Sun/Photo và nền mới; giữ lựa chọn giao diện hiện có.
- Launcher Omega v13 Pro, DSP/profile/voice wake mới; giữ fullscreen, rearm/polling 1 giây, phát hiện child thoát và các file profile cũ.
- Gemini stable-key/fallback mới: API Keys/Key Vault và Gemini Fallback đọc chung pool, lưu/xóa đồng bộ hai schema. Key Vault có 21 slot (primary + 20 fallback), tránh cắt mất key cuối.
- Giữ SETUP cuộn/kéo, API Keys, Smart Home, MCP Servers, Discord. Khôi phục 3 opener bị upstream xóa; thêm Gemini Fallback và Telegram Voice Call.
- Telegram call: cài Telethon, py-tgcalls/ntgcalls, Groq, miniaudio, gTTS, SpeechRecognition; Edge-TTS đã có. Cài FFmpeg Essentials 9.0.2 qua WinGet; bridge nhận user-scoped Links ngay trong ứng dụng đang mở.
- Sửa call_vad.py upstream thiếu dấu đóng dict gây SyntaxError. STT nhận ngôn ngữ được chọn, thêm vi; Groq key từ config. Lời gọi model qua core.gemini giữ router. Web search dùng Antigravity CLI → Gemini API → DDG.
- Worker JSON-lines tách khỏi log; stderr hiện trong console, đọc có timeout và bỏ log ngoài protocol. Đóng worker có kill/reap; panel giữ handle child thuộc bridge và dọn chúng khi Stop/Close. Lưu panel cuộc gọi giữ các trường nâng cao khác trong file.
- Giữ monitor/wake startup của tác giả. Không thêm lại response_guard hoặc bộ lọc hiển thị đã được yêu cầu undo.

## Xác minh ngày 10/12/2026

- 125 test Python trong tests/: đạt, gồm kiểm tra plugin bổ sung.
- 27 test Telegram, 23 tình huống clap cũ: đạt.
- 18 tình huống Omega v13 Pro và 16 tình huống Omega v17: đạt với âm thanh tổng hợp.
- pip check: không có dependency hỏng. Import thư viện voice bridge và chạy ffmpeg/ffprobe thành công.
- Startup offscreen: 64 action, 96 plugin, 0 rejected; fullscreen/API/Providers/MCP/Smart Home/Study/Gemini Fallback/Telegram Call khởi tạo được.
- Worker cuộc gọi thật: start → ping → local reply → shutdown với account/dispatcher được mock; không phát sinh cuộc gọi/tin nhắn.
- Radio/IPTV: worker → Qt signal, tạo widget đúng thread, chuyển/đóng/khôi phục mic; đã xem ảnh panel. Public directory trả 3 đài, playlist Việt Nam parse được 112 kênh; chưa phát audio/video thật.
- API config, engine keys, Holo layout và các file Spotify Desktop/Telegram/Antigravity/clipboard/runtime giữ nguyên byte so snapshot. Test đọc lại DOCX/PDF/PPTX/XLSX, Qt signal, kill/reap MCP child treo đều đạt.
- Spotify MCP TypeScript/Node không đổi trong đợt này; 70 test và npm audit 0 vulnerabilities là kết quả kiểm tra ở lần tích hợp trước.

Chi tiết ZIP và phần Earth còn thiếu: [plugin-bundle-review.md](plugin-bundle-review.md).

Chưa xác minh end-to-end bằng account/phần cứng thật: Telegram call, OAuth, email/tin nhắn, webcam, thiết bị Smart Home và lệnh tắt/restart máy.

