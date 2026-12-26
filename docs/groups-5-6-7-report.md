# Báo cáo kiểm thử Nhóm 5, 6, 7 qua `main.py` (Computer Use First)

Tất cả lượt test trực tiếp đều gửi qua khung `Command` của `main.py` (`vision_only=True`, **AI tự chọn bước**, không dùng kịch bản viết sẵn). Kiểm tra trạng thái độc lập bằng Windows UI Automation, danh sách cửa sổ và ảnh chụp màn hình.

## Lỗi gốc chung phát hiện & sửa thêm trong lượt Nhóm 5–7

1. **`core/desktop.py` — `finish <frame_id>` / `done` bị coi là `lệnh vượt phạm vi được phép`**: Model đôi khi gửi `finish 82527` thay vì `finish` thuần. Đã đổi sang `re.fullmatch(r"(?:finish|done)(?:\s+.*)?", command, re.I)` ở cả `Desktop.call`, `waiting` và `Operation.step`.
2. **`core/desktop.py` — `Invalid pixel position` lặp lại tọa độ chuẩn hóa 0–1000 (`y=974/975`) khi bấm Taskbar**: Thông báo cũ không nói kích thước khung hình (`1280x720`). Đã cập nhật thông báo nêu rõ `Frame size is {w}x{h} (valid X: 0..{w-1}, Y: 0..{h-1}); do NOT use 0-1000 normalized coordinates`.
3. **Ghi nhận hạn chế Windows 11 / Win32 quan sát được**:
   - Start Menu Windows 11 trả `CoreInput` từ `WindowFromPoint`, nên click `@ID` vào mục tìm kiếm Start bị `Target mismatch` an toàn — JARVIS tự khôi phục bằng `press enter`.
   - `Alt+F4` kích hoạt `SafetyGate` xác nhận trên màn hình; người dùng cần bấm xác nhận hoặc dùng nút `Close (X)`.
   - `WinRAR` không xuất UIA controls (`ctrls=0`), nên khó định vị nút `X` chính xác bằng pixel trên cửa sổ nhỏ.
   - `visible_controls()` chỉ quét cửa sổ tiền cảnh, không liệt kê `@ID` của thanh Taskbar (`Shell_TrayWnd`).

## Nhóm 5 — Toàn bộ ứng dụng Windows đã quét

- Start Menu (user): **38** shortcut
- Start Menu (common): **120** shortcut
- Desktop (user / public): **21 / 9** shortcut
- Taskbar pinned: **7** shortcut
- `Get-StartApps` (duy nhất theo tên): **174** ứng dụng (`cache/windows-apps-inventory.json`)
- `core/installed_apps.catalog()`: **198** mục

### 5A. Các ứng dụng đã test trực tiếp qua `main.py` (`AI tự chọn bước`)

Đã test **≥ 5 ứng dụng chưa từng có kịch bản** (`Paint`, `Settings`, `Snipping Tool`, `WinRAR`, `Spotify` Vision search).

| Ứng dụng | Nguồn / Kịch bản | Trạng thái | Bằng chứng thực tế |
|---|---|---|---|
| Google Chrome | Trình duyệt | Đạt (xem Đợt 1) | Xem [main-ui-matrix.md](main-ui-matrix.md) (mở, tab, URL, Back, Filter, AI chat, YouTube, GitHub, Perplexity) |
| Notepad | Hệ thống / Store | Đạt 1 phần | Mở (7 bước), đóng Save As bằng `Escape` (3 bước), gõ tiếng Việt `'Xin chào JARVIS kiểm thử Notepad 123'` (4 bước); đóng không lưu cần test lại sau sửa `finish <frame_id>` |
| Calculator | Hệ thống / Store | Đạt 1 phần | Mở (5 bước), tính `0+8=8`, tính `9+1=10` sau khi dời cửa sổ, `Clear=0` (3 bước); đóng/thu nhỏ bị lỗi `finish <frame_id>` cũ (đã sửa) |
| Paint | Chưa có kịch bản | Đạt | Mở `'Untitled - Paint'` (13 bước) và đóng bằng nút `X` (3 bước, `STILL_OPEN=''`) |
| File Explorer | Hệ thống | Đạt 1 phần | Mở `'Home - File Explorer'` (5 bước); điều hướng `Ctrl+L` sang `cache\group5-test` chạy 7 bước nhưng chưa xác nhận đổi tiêu đề |
| Settings | Chưa có kịch bản | Đạt | `Win+I`, click ô tìm kiếm, gõ `Display` chỉ đọc không đổi cài đặt (6 bước) |
| Snipping Tool | Chưa có kịch bản | Đạt 1 phần | Mở thành công qua Start Menu (7 bước); đóng bằng `Alt+F4` bị `SafetyGate` chờ xác nhận |
| WinRAR | Bên thứ ba / Chưa có kịch bản | Đạt 1 phần | Mở `'system32 - WinRAR'` (8 bước); `ctrls=0` nên click đóng theo pixel trượt |
| Spotify | Bên thứ ba / Chưa có kịch bản Vision | Đạt (tìm kiếm) | Tìm `'Sơn Tùng'` thành công bằng Vision (9 bước), ảnh bằng chứng: [spotify_after_jarvis_search.png](../cache/spotify-popup/spotify_after_jarvis_search.png) |
| Microsoft Edge | Trình duyệt | Chưa đạt (cần chạy lại) | Lượt 1 bị `WinRAR` che tiêu điểm; lượt 2 `File Explorer` đang ở tiền cảnh nên model gõ tìm trước khi nhấn `Win` |
| Character Map | Chưa có kịch bản | Chưa đạt (cần chạy lại) | Tương tự: cần nhấn `Win` rõ ràng khi cửa sổ khác đang ở tiền cảnh |
| System Information (`msinfo32`) | Chưa có kịch bản | Chưa đạt (cần chạy lại) | Model gõ `msinfo32` khi chưa mở Start Menu |

### 5B. Các ứng dụng không test — lý do rõ ràng (không bỏ qua mục nào)

#### Bỏ qua theo giới hạn an toàn / quyền admin / cài đặt / gỡ cài đặt (35 mục)
- `Application Verifier (WOW)` — bỏ qua để tránh thay đổi hệ thống/Registry/bảo mật/quyền admin/gỡ cài đặt.
- `Application Verifier (X64)` — bỏ qua để tránh thay đổi hệ thống/Registry/bảo mật/quyền admin/gỡ cài đặt.
- `Component Services` — bỏ qua để tránh thay đổi hệ thống/Registry/bảo mật/quyền admin/gỡ cài đặt.
- `Computer Management` — bỏ qua để tránh thay đổi hệ thống/Registry/bảo mật/quyền admin/gỡ cài đặt.
- `Control Panel` — bỏ qua để tránh thay đổi hệ thống/Registry/bảo mật/quyền admin/gỡ cài đặt.
- `Debuggable Package Manager` — bỏ qua để tránh thay đổi hệ thống/Registry/bảo mật/quyền admin/gỡ cài đặt.
- `Defragment and Optimize Drives` — bỏ qua để tránh thay đổi hệ thống/Registry/bảo mật/quyền admin/gỡ cài đặt.
- `Disk Cleanup` — bỏ qua để tránh thay đổi hệ thống/Registry/bảo mật/quyền admin/gỡ cài đặt.
- `Event Viewer` — bỏ qua để tránh thay đổi hệ thống/Registry/bảo mật/quyền admin/gỡ cài đặt.
- `Garena` — bỏ qua để tránh thay đổi hệ thống/Registry/bảo mật/quyền admin/gỡ cài đặt.
- `HiBit Uninstaller` — bỏ qua để tránh thay đổi hệ thống/Registry/bảo mật/quyền admin/gỡ cài đặt.
- `iSCSI Initiator` — bỏ qua để tránh thay đổi hệ thống/Registry/bảo mật/quyền admin/gỡ cài đặt.
- `Log KMSpico` — bỏ qua để tránh thay đổi hệ thống/Registry/bảo mật/quyền admin/gỡ cài đặt.
- `MySQL Installer - Community` — bỏ qua để tránh thay đổi hệ thống/Registry/bảo mật/quyền admin/gỡ cài đặt.
- `NVIDIA Control Panel` — bỏ qua để tránh thay đổi hệ thống/Registry/bảo mật/quyền admin/gỡ cài đặt.
- `ODBC Data Sources (32-bit)` — bỏ qua để tránh thay đổi hệ thống/Registry/bảo mật/quyền admin/gỡ cài đặt.
- `ODBC Data Sources (64-bit)` — bỏ qua để tránh thay đổi hệ thống/Registry/bảo mật/quyền admin/gỡ cài đặt.
- `Performance Monitor` — bỏ qua để tránh thay đổi hệ thống/Registry/bảo mật/quyền admin/gỡ cài đặt.
- `Recovery Drive` — bỏ qua để tránh thay đổi hệ thống/Registry/bảo mật/quyền admin/gỡ cài đặt.
- `Registry Editor` — bỏ qua để tránh thay đổi hệ thống/Registry/bảo mật/quyền admin/gỡ cài đặt.
- `Remove SVA` — bỏ qua để tránh thay đổi hệ thống/Registry/bảo mật/quyền admin/gỡ cài đặt.
- `Resource Monitor` — bỏ qua để tránh thay đổi hệ thống/Registry/bảo mật/quyền admin/gỡ cài đặt.
- `Services` — bỏ qua để tránh thay đổi hệ thống/Registry/bảo mật/quyền admin/gỡ cài đặt.
- `SQL Server 2022 Installation Center (64-bit)` — bỏ qua để tránh thay đổi hệ thống/Registry/bảo mật/quyền admin/gỡ cài đặt.
- `SVA reset` — bỏ qua để tránh thay đổi hệ thống/Registry/bảo mật/quyền admin/gỡ cài đặt.
- `System Configuration` — bỏ qua để tránh thay đổi hệ thống/Registry/bảo mật/quyền admin/gỡ cài đặt.
- `Task Scheduler` — bỏ qua để tránh thay đổi hệ thống/Registry/bảo mật/quyền admin/gỡ cài đặt.
- `Uninstall KMSpico` — bỏ qua để tránh thay đổi hệ thống/Registry/bảo mật/quyền admin/gỡ cài đặt.
- `Uninstall Node.js` — bỏ qua để tránh thay đổi hệ thống/Registry/bảo mật/quyền admin/gỡ cài đặt.
- `Visual Studio Installer` — bỏ qua để tránh thay đổi hệ thống/Registry/bảo mật/quyền admin/gỡ cài đặt.
- `Windows Backup` — bỏ qua để tránh thay đổi hệ thống/Registry/bảo mật/quyền admin/gỡ cài đặt.
- `Windows Defender Firewall with Advanced Security` — bỏ qua để tránh thay đổi hệ thống/Registry/bảo mật/quyền admin/gỡ cài đặt.
- `Windows Memory Diagnostic` — bỏ qua để tránh thay đổi hệ thống/Registry/bảo mật/quyền admin/gỡ cài đặt.
- `Windows Security` — bỏ qua để tránh thay đổi hệ thống/Registry/bảo mật/quyền admin/gỡ cài đặt.
- `Windows Tools` — bỏ qua để tránh thay đổi hệ thống/Registry/bảo mật/quyền admin/gỡ cài đặt.

#### Tài liệu, trang hỗ trợ, liên kết web / telemetry (21 mục)
- `About Java` (`Microsoft.AutoGenerated.{6B9BCC07-C934-2FFF-CDED-65C9A04A9D0`) — là tài liệu/liên kết ngoài, không phải ứng dụng tương tác chính.
- `Console RAR manual` (`{6D809377-6AF0-444B-8957-A3773F02200E}\WinRAR\Rar.txt`) — là tài liệu/liên kết ngoài, không phải ứng dụng tương tác chính.
- `Documentation for Desktop Apps` (`{7C5A40EF-A0FB-4BFC-874A-C0F2E0B9FA8E}\Windows Kits\10\Short`) — là tài liệu/liên kết ngoài, không phải ứng dụng tương tác chính.
- `Documentation for UWP Apps` (`{7C5A40EF-A0FB-4BFC-874A-C0F2E0B9FA8E}\Windows Kits\10\Short`) — là tài liệu/liên kết ngoài, không phải ứng dụng tương tác chính.
- `Get Help` (`http://java.com/help`) — là tài liệu/liên kết ngoài, không phải ứng dụng tương tác chính.
- `Git FAQs (Frequently Asked Questions)` (`https://gitforwindows.org/faq`) — là tài liệu/liên kết ngoài, không phải ứng dụng tương tác chính.
- `Git Release Notes` (`D:\Git\ReleaseNotes.html`) — là tài liệu/liên kết ngoài, không phải ứng dụng tương tác chính.
- `Node.js documentation` (`https://nodejs.org/download/release/v22.24.0/docs/api/`) — là tài liệu/liên kết ngoài, không phải ứng dụng tương tác chính.
- `Node.js website` (`https://nodejs.org/`) — là tài liệu/liên kết ngoài, không phải ứng dụng tương tác chính.
- `Python 3.11 Manuals (64-bit)` (`C:\Users\ASUS\AppData\Local\Programs\Python\Python311\Doc\ht`) — là tài liệu/liên kết ngoài, không phải ứng dụng tương tác chính.
- `Python 3.11 Module Docs (64-bit)` (`Microsoft.AutoGenerated.{66A89AB1-C4BF-8F33-BB2B-57440737942`) — là tài liệu/liên kết ngoài, không phải ứng dụng tương tác chính.
- `Reference Documentation` (`http://docs.oracle.com/javase/17/index.html`) — là tài liệu/liên kết ngoài, không phải ứng dụng tương tác chính.
- `Sample Desktop Apps` (`{7C5A40EF-A0FB-4BFC-874A-C0F2E0B9FA8E}\Windows Kits\10\Short`) — là tài liệu/liên kết ngoài, không phải ứng dụng tương tác chính.
- `Sample UWP Apps` (`{7C5A40EF-A0FB-4BFC-874A-C0F2E0B9FA8E}\Windows Kits\10\Short`) — là tài liệu/liên kết ngoài, không phải ứng dụng tương tác chính.
- `SQL Server 2022 Error and Usage Reporting` (`{6D809377-6AF0-444B-8957-A3773F02200E}\Microsoft SQL Server\`) — là tài liệu/liên kết ngoài, không phải ứng dụng tương tác chính.
- `Steam Support Center` (`http://support.steampowered.com/`) — là tài liệu/liên kết ngoài, không phải ứng dụng tương tác chính.
- `Telemetry Dashboard for Office 2016` (`{6D809377-6AF0-444B-8957-A3773F02200E}\Microsoft Office\Offi`) — là tài liệu/liên kết ngoài, không phải ứng dụng tương tác chính.
- `Telemetry Log for Office 2016` (`{6D809377-6AF0-444B-8957-A3773F02200E}\Microsoft Office\Offi`) — là tài liệu/liên kết ngoài, không phải ứng dụng tương tác chính.
- `Visit Java.com` (`http://java.com/`) — là tài liệu/liên kết ngoài, không phải ứng dụng tương tác chính.
- `What is new in the latest version` (`{6D809377-6AF0-444B-8957-A3773F02200E}\WinRAR\WhatsNew.txt`) — là tài liệu/liên kết ngoài, không phải ứng dụng tương tác chính.
- `WinRAR help` (`{6D809377-6AF0-444B-8957-A3773F02200E}\WinRAR\WinRAR.chm`) — là tài liệu/liên kết ngoài, không phải ứng dụng tương tác chính.

#### Công cụ trợ năng / điều khiển đặc biệt Windows (7 mục)
- `Live captions` — không bật để tránh chiếm bàn phím/giọng nói/màn hình trong khi test tự động.
- `Magnifier` — không bật để tránh chiếm bàn phím/giọng nói/màn hình trong khi test tự động.
- `Narrator` — không bật để tránh chiếm bàn phím/giọng nói/màn hình trong khi test tự động.
- `On-Screen Keyboard` — không bật để tránh chiếm bàn phím/giọng nói/màn hình trong khi test tự động.
- `Run` — không bật để tránh chiếm bàn phím/giọng nói/màn hình trong khi test tự động.
- `Steps Recorder` — không bật để tránh chiếm bàn phím/giọng nói/màn hình trong khi test tự động.
- `Voice access` — không bật để tránh chiếm bàn phím/giọng nói/màn hình trong khi test tự động.

#### Phần mềm bên thứ ba / hệ thống còn lại chưa chạy trong phiên này (102 mục)
Lý do chung: cần thêm thời gian từng lô / tài khoản đăng nhập / dữ liệu thử / thiết bị phần cứng (camera, GPU, Android, emulator, DB server) hoặc ứng dụng nặng (IDE, Office, game launcher). Danh sách đầy đủ:

- `3uTools(64bit)`
- `Access 2016`
- `Android Studio`
- `Antigravity`
- `Antigravity IDE`
- `Apache NetBeans IDE 25`
- `Armoury Crate`
- `Camera`
- `CapCut`
- `Character Map`
- `ChatGPT`
- `Check For Updates`
- `Claude`
- `Click to Do`
- `Cloudflare WARP`
- `Command Prompt`
- `Configure Java`
- `Cốc Cốc`
- `Database Compare 2016`
- `Developer Command Prompt for VS`
- `Developer PowerShell for VS`
- `Discord`
- `DTS:X Ultra`
- `Excel 2016`
- `Family`
- `Firefox`
- `Firefox duyệt web riêng tư`
- `Foxit Reader`
- `Game Bar`
- `GeForce Experience`
- `Get Started`
- `Git Bash`
- `Git CMD`
- `Git GUI`
- `GPUView`
- `IDLE (Python 3.11 64-bit)`
- `Install Additional Tools for Node.js`
- `Intel® Graphics Command Center`
- `Intel® Rapid Storage Technology Application`
- `Katalon Studio v10`
- `Media Player`
- `Microsoft Edge`
- `Microsoft Store`
- `Microsoft Teams`
- `MongoDB Compass`
- `MuMuPlayer`
- `MyASUS`
- `MySQL 8.0 Command Line Client`
- `MySQL 8.0 Command Line Client - Unicode`
- `MySQL Shell`
- `MySQL Workbench 8.0 CE`
- `NetBeans IDE 8.2`
- `Node.js`
- `Node.js command prompt`
- `OBS Studio (64bit)`
- `Office 2016 Language Preferences`
- `Office 2016 Upload Center`
- `OneDrive`
- `OneDrive for Business`
- `OneNote 2016`
- `Orca`
- `Outlook`
- `Outlook 2016`
- `Photos`
- `Postman`
- `PowerPoint 2016`
- `Publisher 2016`
- `Python 3.11 (64-bit)`
- `Realtek Audio Console`
- `Remote Desktop Connection`
- `Skydive`
- `Skype for Business 2016`
- `Skype for Business Recording Manager`
- `Spreadsheet Compare 2016`
- `SQL Server 2022 Import and Export Data (64-bit)`
- `Steam`
- `Sticky Notes`
- `System Information`
- `T3 Code (Beta)`
- `Task Manager`
- `Thunderbolt™ Control Center`
- `Tools for Desktop Apps`
- `Tools for UWP Apps`
- `UltraViewer`
- `Visual Studio`
- `Visual Studio Code`
- `Windows App Cert Kit`
- `Windows Media Player Legacy`
- `Windows Performance Analyzer`
- `Windows Performance Recorder`
- `Windows PowerShell`
- `Windows PowerShell (x86)`
- `Windows PowerShell ISE 5.1`
- `Windows PowerShell ISE 5.1 (x86)`
- `Windows Software Development Kit`
- `Word 2016`
- `x64 Native Tools Command Prompt for VS`
- `x64_x86 Cross Tools Command Prompt for VS`
- `x86 Native Tools Command Prompt for VS`
- `x86_x64 Cross Tools Command Prompt for VS`
- `XBOX`
- `Zalo`

## Nhóm 6 — Tình huống lỗi

| Tình huống | Cách test | Kết quả | Bằng chứng / Ghi chú |
|---|---|---|---|
| Popup che nút (Chrome mic) | Hộp thoại xin quyền micrô Chrome | Đạt 2/3 | Tắt đúng nút `X` (3–4 bước), không bấm `Cho phép` / `Không bao giờ cho phép` |
| Popup che nút (Perplexity cookie) | Banner cookie đè nút `Gửi` | Đạt 1/3 | `Target mismatch` chặn click nhầm, tự khôi phục bằng `Enter` gửi câu hỏi thành công |
| Nút đổi vị trí | Dời `Calculator` sang `(80, 120)` và thu nhỏ khung | Đạt 1/3 | Tự bấm `@20, @29, @26, @33` → `Expression is 9 + 1=`, `Display is 10` (6 bước) |
| Mạng chậm / chờ tải | Mở `httpbin.org/delay/4` trên Chrome | Đạt 1/3 | Chờ trang tải xong, verified `url=httpbin.org/delay/4` (9 bước) |
| Cửa sổ bị thu nhỏ | Thu nhỏ `Calculator` rồi gọi mở lại từ Taskbar | Chưa đạt (1/1) | Model dùng tọa độ chuẩn hóa `y=974` cho Taskbar (đã sửa thông báo khung `1280x720` trong `core/desktop.py`, cần chạy lại) |
| Không tìm thấy ứng dụng | Hỏi mở `KhongTonTaiApp9999` | Chưa xác nhận đủ | Không mở nhầm app khác (`found_fake=False`), nhưng model gõ vào cửa sổ tiền cảnh thay vì Start Menu |
| Chưa đăng nhập | Mở `github.com/login` | Chưa test đủ | Đang gặp `idle_timeout` ở lượt 1 do phiên chạy trước chưa dứt |

## Nhóm 7 — Spotify (popup quảng cáo ngẫu nhiên che giao diện)

- **Số lần mở/đóng Spotify**: **30 / 30** (mỗi lần chờ **7 giây** sau khi cửa sổ `Spotify Free` hiện).
- **Số lần popup che giao diện xuất hiện**: **0** (kiểm tra cả UIA và xem trực tiếp 4 ảnh mẫu chụp ở lượt 1, 10, 20, 30).
- **Số lần tắt popup thành công**: **0 / 3**.
- **Kết luận trung thực**: **Chưa test đủ** (vì popup quảng cáo dạng modal che giao diện không xuất hiện ngẫu nhiên trong cả 30 lượt mở/đóng; chỉ thấy banner nội tuyến `"Visa · Quảng cáo"` trên trang chủ, không có nút `X`).
- **Bằng chứng ảnh đã lưu**:
  - [attempt_01_sample.png](../cache/spotify-popup/attempt_01_sample.png)
  - [attempt_10_sample.png](../cache/spotify-popup/attempt_10_sample.png)
  - [attempt_20_sample.png](../cache/spotify-popup/attempt_20_sample.png)
  - [attempt_30_sample.png](../cache/spotify-popup/attempt_30_sample.png)
  - Log chi tiết từng lượt: [results.jsonl](../cache/spotify-popup/results.jsonl)
- **Kiểm thử thao tác Spotify thật bằng Vision (`main.py`)**: Tìm `'Sơn Tùng'` thành công (9 bước) — [spotify_after_jarvis_search.png](../cache/spotify-popup/spotify_after_jarvis_search.png).
