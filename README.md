# JARVIS
Just A Rather Very Intelligent System

> Local integration notes: [configuration, preserved customizations and checks](docs/upstream-integration.md).

## JARVIS Mark LIX - Maheshwar Edition

**The Ultimate Cross-Platform Personal AI Assistant & Neural-Air OS**  
**Created & Engineered by [Maheshwar](https://github.com/Maheshwar-labs)** *(Built on the Mark LIX (59) Base Architecture)*

[![License: MIT](https://img.shields.io/badge/License-MIT-cyan.svg)](#license)
[![Python 3.11-3.13](https://img.shields.io/badge/Python-3.11%20%7C%203.12%20%7C%203.13-blue.svg)](#requirements)

> **4-Second Demo Clip:** [Click here to watch `demo.mp4`](demo.mp4) *(opens directly in GitHub video viewer)*

A real-time multimodal voice and gesture AI assistant that can **hear, see, speak, track air-gestures, and autonomously control your computer**. Powered by the **Gemini Live API** with multi-provider fallback, local offline engines, and a custom **Neural-Air OS**.

## Industry-Grade Upgrades (Maheshwar Edition)
- **JARVIS Neural-Air OS (`brahma/`):** Spatial pointer engine with One-Euro + Kinematic filtering, Pointer FSM, Win32 input injection, and a click-through Stark HUD Reticle.
- **Maheshwar Omega Command Deck (`plugins/omega_deck.py`):** 5-in-1 lazy-imported HUD (3D Arc Reactor Lab, E.D.I.T.H. Face Scanner, 3D Digital Twin, Global War-Room, 64-Band Sound-Reactive Cyber Core).
- **Multi-Engine HUD Themes:** Live switchable Stark, Quantum, Nova, Sun, and Photo HUDs (`gui/`).
- **Omega DSP & Clap Engine:** Custom audio profiling (`core/omega_dsp.py`, `core/v13_omega_engine.py`) with mic diagnostic & benchmark suites (`tools/`).
- **Core Stability & Guardrails:** Awake-first startup briefing (with Wake Word ON), type-safe monitor alert spam guard, and multi-key fallback UI (`gui/key_fallback.py`).
- **Expanded Ecosystem:** 63+ bundled OS actions and 86+ active plugins including MCP bridges, autonomous dev agents, Telegram Remote, and WhatsApp Call/Guard.

## Mark LIX (59) Base Capabilities
- **Presence Detection:** Idle/lock-screen awareness (no camera) with held updates on return.
- **Conversation Memory:** Locally indexed, searchable chat history (`memory/conversations/`).
- **Background Tasks & Deep Research:** Checkpointed multi-step research with quote verification.
- **Routines, Quiet Hours, Real Undo & Irreversible-Action Gate.**
- **Pluggable Local/Cloud Engines:** Gemini Live, Ollama, Groq, OpenRouter, Whisper STT, and Piper TTS.

## Quick Start
```bash
python setup.py
python main.py
```

## Credits & License
- **Creator (Maheshwar Edition):** Maheshwar ([Maheshwar-labs](https://github.com/Maheshwar-labs))
- **Base Architecture:** Built upon Mark LIX (59) by PowerPlay / FatihMakes.
- **License:** Licensed under the **MIT License** (see `LICENSE`).

## All 63 Active Action Modules
| Tool | Description |
|---|---|
| `attention_monitor` | Brahma feature attention_monitor |
| `auto_heal_engine` | Brahma feature auto_heal_engine |
| `background_monitor` | Manage background system/price/activity monitors and alerts. |
| `background_tasks` | Long work that runs in the background on this computer while the conversation carries on: real research, reading and comparing many sources, writing a report, working through a list. For a quick answer the user is waiting for, use web_search instead. Not for something short you can write right now in your reply - a poem, a message, an email, a short summary: just write it. start = hand the task to an agent — agent 'researcher' for research (it plans, reads sources in full, checks every quote against the page and writes a cited report), 'general' for other work; task = the whole request, self-contained, in the user's words; minutes = the time budget when the user gives one ('research this for 10 minutes' -> 10); without one, 10 for research, more (20-40) when the user asks for something thorough or in depth; at = start later, 'YYYY-MM-DD HH:MM' or 'HH:MM' local time ('tonight at 2' -> '02:00'); file_path = a file to work from. After start, say in one short sentence that it is under way — the result is announced by itself when done. list = the tasks and their state; status = how one is going; result = a finished task's result; finish = stop now and write up what was found; cancel = stop without a result; steer = add an instruction to a running task (note); agents = the available agents. task_id may be left empty to mean the latest task. |
| `brahma_dev_agent` | Brahma feature brahma_dev_agent |
| `browser_control` | Controls the web browser and everything INSIDE a web page: open an address, search, click, type, scroll, read the page, manage tabs, go back and forward. Anything happening on a website is this tool - it reads the page itself, which nothing else in the assistant can do. NOT FOR PLAYING A VIDEO OR SONG - on YouTube too, and in Chrome or any browser: that is video_player (where='browser' for the user's own browser); it finds the video itself instead of leaving a page of results. 'close' and 'close_all' close only windows THIS tool opened; to close the user's own browser or its windows, use computer_control action='close_app'. THIS TOOL OPENS THE BROWSER ITSELF. Never call open_app for the browser first - doing both launches it twice, the second copy on a different profile with none of the user's sign-ins. 'Open Chrome and go to YouTube' is ONE call to this tool. NEVER INVENT AN ADDRESS. Only pass a url you actually know. Anything belonging to the user personally - their own channel, profile, account page, inbox or playlist - has an address you do NOT know, and guessing a path produces an error page that looks like a working one. When the exact address is not known: open the site's own address (youtube.com, instagram.com) and get to the rest with smart_click on what the page shows, or use action='search', or ask the user. A guessed path is never acceptable. TO CLICK OR TYPE ON A PAGE, PREFER action='smart_click' or action='smart_type' with a 'description' of what the thing SAYS on screen - the visible label, in the page's own language. They search the page by role, label, placeholder and text and find it. Plain 'click' with a 'selector' needs a CSS selector that is exactly right for that site's markup, which is not something to guess at; use it only when the selector is known. For a job on a page that takes several steps - open a site, then find and click something on it - call 'screen_agent' instead: it plans the steps, calls this tool for each of them, and checks after every one that it actually worked. Read the status it returns. 'done' means it was confirmed - for an open, the url reported back is the page's OWN address, so if it differs from what was asked for the site redirected and the user should be told. 'unverified' means the address was handed to a browser that does not report back: whether the page loaded, redirected or does not exist is unknown, so say it was opened but NOT confirmed and never that the page is up. 'failed' means nothing happened. |
| `calendar_scheduler` | Manage calendar events: add, list, check day, delete, upcoming. |
| `call_assistant` | Screen or proxy an incoming call with AI attendant. |
| `calorie_counter` | Brahma feature calorie_counter |
| `circuit_assembler` | Brahma feature circuit_assembler |
| `claude_code_bridge` | Brahma feature claude_code_bridge |
| `clipboard_processor` | Brahma feature clipboard_processor |
| `code_helper` | Assist with code explanation, debugging, refactoring, or generation. |
| `computer_control` | Direct computer control: type, click, hotkeys, scroll, move mouse, screenshots, find elements on screen, and CLOSE an application. Use action='close_app' with 'app_name' whenever the user asks to close, quit or exit a program - 'close Spotify', 'quit Chrome', 'Ferme Steam', 'Schließ Word', 'Discord'u kapat' - in any language. Closing a program is ALWAYS this tool, even when a plugin deals with that program (a game updater for Steam, a music plugin for Spotify): those plugins do their own jobs, they do not close the program. Always name the application in 'app_name'; there is no action that closes 'whatever is in front', because that is usually the assistant. To OPEN an application use the open_app tool instead. Read the status the tool returns: 'done' means it was confirmed, 'unverified' means it was requested and could NOT be confirmed - say so rather than claiming success - and 'ask' means nothing was done and the question must go to the user first. |
| `computer_settings` | Controls the computer: volume, mute, brightness, media playback (play/pause, next, previous, seek), window management, keyboard shortcuts, typing text on screen, fullscreen, dark mode, WiFi, restart, shutdown, scrolling, tab management, zoom, screenshots, lock screen, refresh/reload page. Use for ANY single computer control command. NUMBERS MATTER: a level the user names is volume_set / brightness_set with value = that level ('volume to 100', 'max' = 100, 'half' = 50); an amount to change by is volume_up / volume_down / brightness_up / brightness_down with value = the amount ('30 louder' = 30; no amount = 10). Never approximate a level with repeated up/down calls. For a key worth repeating (zoom_in, next_tab, go_back, page_down, undo...) pass `times`. Media keys reach music and video apps without focusing them; seek_forward / seek_backward take value = seconds and act on the app in front (for a video on the assistant's own display use video_player instead). restart, shutdown and toggle_wifi put a confirmation on the user's screen and do NOT happen until they press it — never claim they are done. Volume, mute, brightness and dark mode can be reversed with the `undo` tool. |
| `daily_briefing` | Deliver daily briefing with date/time, schedule, and headlines. |
| `desktop_control` | Controls the DESKTOP itself: the wallpaper, and tidying the files on it. Actions: wallpaper (needs 'path') | wallpaper_url (needs 'url') | wallpaper_search (needs 'query': what the picture should show, when the user describes one in words - 'a picture of mountains' - it finds one and sets it) | current_wallpaper | organize (needs 'mode': by_type or by_date) | clean | list | stats. For 'wallpaper', 'path' must be the real path of an existing image: copy it exactly from the tool that produced it (generate_image says where it saved), and if you do not have it, find the file with file_controller action='find' first. The change is reversible, so set it without asking first. It does ONLY those. For typing, clicking, hotkeys, screenshots or closing an application use computer_control; for opening one use open_app; for reading, moving or deleting files use file_controller. Read the status it returns: 'done' was confirmed, 'unverified' means it was requested and could not be checked - say that rather than claiming success - and 'ask' means nothing happened and the question goes to the user first. |
| `desktop_organizer_mcp` | Brahma feature desktop_organizer_mcp |
| `dev_agent` | The coding agent, running on the user's chosen coding model. mode='improve' changes an EXISTING project folder — the uploaded one or a path they name: fixes bugs, adds features, refactors. When a folder is uploaded, ANY request to add, create or change something is improve. Both modes run in the background with progress on screen. mode='build' creates a brand-new standalone project, only when no folder is meant. mode='status' reports what the coding agent is doing or did — use it whenever the user asks about the coding work. Before calling with improve or build, FIRST say one short sentence that you are handing it to the coding agent, then call it in the same turn. |
| `docx_tools` | Create, read, edit, or summarize Word (.docx) documents. |
| `file_controller` | Manages files and folders: list, create, delete, move, copy, rename, read, write, find, disk usage. |
| `file_processor` | Processes any file that the user has uploaded or dropped onto the interface. Use this when the user refers to an uploaded file and wants an action on it. Supports: images (describe/ocr/resize/compress/convert), PDFs (summarize/extract_text/to_word), Word docs & text files (summarize/fix/reformat/translate), CSV/Excel (analyze/stats/filter/sort/convert), JSON/XML (validate/format/analyze), code files (explain/review/fix/optimize/run/document/test), audio (transcribe/trim/convert/info), video (trim/extract_audio/extract_frame/compress/transcribe/info), archives (list/extract), presentations (summarize/extract_text). ALWAYS call this tool when a file has been uploaded and the user gives a command about it. If the user's command is ambiguous, pick the most logical action for that file type. |
| `flight_finder` | Search flights between origin and destination. |
| `game_sentinel` | Brahma feature game_sentinel |
| `game_updater` | List, update, or check Steam/Epic game downloads. |
| `geospatial_globe` | Brahma feature geospatial_globe |
| `google_workspace` | Creates, reads and edits Google Docs and Google Sheets in the user's own Google account. Use this whenever the user asks to make, open, read, add to, or update a document or spreadsheet — e.g. 'write this into a Google Doc', 'add a row to my sheet', 'what does my budget sheet say'. Pick action_type first, then fill only the fields that action needs. For the *_doc actions supply document_id (an ID or a full docs.google.com URL); for the *_sheet actions supply spreadsheet_id (an ID or a full sheets.google.com URL). To show the user a file in their browser ('open it', 'show me the sheet') use open_in_browser: it opens the given document_id / spreadsheet_id, or the most recently created or used file when none is given, under the signed-in Google account. POLISH IS THE DEFAULT. Whenever you design or fill a spreadsheet, make it polished and presentation-ready: pass the rows (header first) as create_sheet's values — it styles the new sheet automatically — or, for a sheet that already has data, call format_sheet afterwards. That gives a dark header with contrasting bold text, banded rows, borders, a frozen header row and fitted column widths. Use number_format + number_format_range for money or percentages (percent cells must hold fractions, 0.25 for 25%). Call add_sheet_chart when the user wants a chart or the data is naturally a comparison, trend or share. format_sheet and add_sheet_chart use the most recently used spreadsheet when none is named. In documents, write headings as lines starting '# ', '## ' or '### ' and bold as **text** — they become real Google Docs headings and bold. IMPORTANT: when the user refers to a file on disk, pass its path as source_file and leave content/text empty — the file is read from disk verbatim. Never retype or summarise a file's contents into content: long text copied by hand comes out truncated. |
| `google_workspace_mcp` | Interact with Gmail, Google Calendar, and Google Drive. |
| `image_generator` | Brahma feature image_generator |
| `instagram_mcp` | Jarvis Instagram MCP: read/send DMs, login, background DM listener, and chat takeover. |
| `jarvis_features_hub` | Run Jarvis utility features: cricket, crypto, stocks, market, speed_test, flowstate, iss. |
| `meeting_assistant` | Start or control live meeting assistant watch mode. |
| `mobile_autopilot` | Brahma feature mobile_autopilot |
| `net_sentinel` | Scan local network, connected devices, and check network security. |
| `office_builder` | Create PowerPoint presentations or Excel spreadsheets from templates. |
| `office_generator` | Generate PowerPoint presentation from a topic prompt. |
| `open_app` | Opens an application on this computer — and only that. Use it when the user wants a program opened and nothing more. When they also want something DONE in it after it opens (add a cube in Blender, make a playlist, change a setting, show them how to do something there), that is NOT this tool: call screen_agent once with the whole request — it opens the program itself and then does the rest by looking at the screen. Put the application's name in 'app_name' exactly as the user said it. This tool answers immediately and confirms the launch in the background: on status=started say only that it is opening, never that it is open. If it does not appear, you will be told separately - relay that plainly rather than claiming success. Never say you opened something without calling this tool. To CLOSE an application use computer_control with action='close_app', not this tool. DO NOT use this tool to reach a WEB PAGE. 'open Chrome and go to YouTube', 'open YouTube', 'search the web' are all browser_control alone - it opens the browser itself. Calling open_app for the browser first and browser_control after it launches the browser TWICE, the second copy on a different profile, which is what puts a 'Who's using Chrome?' picker on the screen. Use this tool only when the user wants the application and nothing in it. |
| `pdf_tools` | Create or convert PDF documents. |
| `playwright_mcp_client` | Check or initialize Playwright browser MCP client. |
| `presence` | Knowing whether the user is at the computer. leaving: the user says they are going away for a while ('I'm heading out', 'back in an hour', 'going to sleep') - you then hold anything unprompted and tell them when they are back. status: is the user considered here, what is being held, how it is noticed. settings: enabled (on/off), away_minutes (quiet minutes before away), greet (welcome back on/off). |
| `pushup_counter` | Brahma feature pushup_counter |
| `rea_mcp_client` | Initialize REA MCP client connection. |
| `recall_conversation` | Search what the user and you said in EARLIER conversations (kept on this computer). Call it whenever the user refers to something said before - 'what was that book I mentioned', 'what did we talk about yesterday', 'did I tell you about...', 'like I said last week' - and before saying you do not remember. Facts about the user are recall_memory; this is what was SAID. search: query = the key words (a name, a topic; leave empty to get the summaries of a time); date_from / date_to = YYYY-MM-DD, worked out from today's date for 'yesterday', 'last week', 'in March'. Answer from the result in your own words; never read it out. status: is it on, how much is kept. on / off: switch keeping conversations. keep_days: how long to keep them (days). forget: delete kept conversations - date_from/date_to, or everything=true; ONLY after the user confirmed, with confirmed=true. |
| `reminder` | Sets a timed reminder using Task Scheduler. |
| `reverse_engineer` | Analyze or inspect target URL, bundle, or binary. |
| `routines` | Routines — things the assistant does on its own when a moment comes. USE THIS, and do NOT perform the actions now, when the user describes what should happen at another time: 'change the opening brief / morning brief so that…', 'from now on when you start…', 'every morning…'. Changing the opening brief = action 'update', builtin 'briefing', news false to drop the news, extra = the whole instruction for what the briefing should do instead (e.g. 'turn the house light on, or change its colour if it is already on; show the weather on the live panel; ask which project we will work on; keep it short'). add: kind 'say' = speak a fixed reminder (text = the exact words, in the user's language); kind 'prompt' = carry out an instruction at that moment with your tools (text = the instruction, e.g. 'tell me the weather and my agenda'); kind 'task' = start a background task (text = the task, agent researcher|general, minutes). WHEN, one of: at 'YYYY-MM-DD HH:MM' (once) | time 'HH:MM' + optional days (numbers 1=Mon…7=Sun; weekdays = [1,2,3,4,5]) | monthly_day 1-31 + time | every_minutes + optional between 'HH:MM-HH:MM' | on 'startup' | on 'idle' + idle_minutes. The built-in routines are builtin 'briefing' (the opening briefing: news_topic, extra, news true/false), 'checkin' (unprompted check-ins: focuses = what they may be about) and 'news_watch' (the watched topics' headlines). list = all routines with ids; update = change one by id or builtin (enabled, when, text, and the options above); remove = delete by id; run_now = do it now; quiet_hours = 'HH:MM-HH:MM' when unprompted routines stay silent (empty turns it off). For a one-off reminder at a date and time, the reminder tool also shows a system notification. |
| `send_message` | Sends a text message via WhatsApp, Telegram, or another messaging platform. Write 'message_text' in the USER'S OWN LANGUAGE, exactly what they asked to be said. This tool answers immediately and sends in the background. On status=started say only that you are sending it, never that it is sent. The result follows separately: status=done means it was confirmed delivered to the conversation, status=unverified means the keystrokes went out and NOBODY can confirm it arrived - say exactly that - and status=failed means it did not go. Never tell the user a message was sent unless the result said status=done. |
| `spotify_controller` | Control Spotify playback, search songs, and manage playlists. |
| `study_generate_flashcards` | Generates interactive 3D flipping flashcards on the Study Board. Use this for quick memorization of formulas, key points, or definitions. |
| `study_generate_mindmap` | Generates a 2D branching concept tree mindmap on the Study Board. Use this when the user wants a visual breakdown, mindmap, or overview of a topic. |
| `study_generate_quiz` | Generates an interactive multiple-choice practice quiz (MCQ) on the Study Board. Features persistent keyboard controls (1-4, A-D, Enter, Space) and a single unified explanation card detailing conceptual reasoning, common traps, and admission test variations. |
| `study_guard` | Brahma feature study_guard |
| `study_solve_problem` | Solves academic syllabus problems, math derivations, concept questions, and explains code step-by-step on the Study Board. Formats clean visual cards with LaTeX equations. |
| `study_station_control` | Controls Study Station state: 'enter' to turn Study Mode ON, 'exit' to leave Study Mode and return to Normal HUD Mode, 'next' to advance cards/steps, 'prev' or 'back' to return to the previous step/question/card, 'restore' to restore active quiz/solution view, 'clear' to reset board, 'check_notes' to review notepad, 'export' to save notes, or 'review_mistakes'. |
| `system_diagnostics_mcp` | Brahma feature system_diagnostics_mcp |
| `system_manager` | Brahma feature system_manager |
| `unlock_device` | Brahma feature unlock_device |
| `upload_video` | Brahma feature upload_video |
| `video_player` | Puts a VIDEO or a PICTURE on the assistant's own display, where the avatar normally is - and closes it, mutes it or unmutes it. Use it whenever the user wants to watch a video or look at a picture or photo, whatever words or language they use for it. Not for facts shown as a panel - the weather, the computer's load: another tool draws those. 'source' accepts the full path of a file on this computer, a direct video URL, a YouTube link, or a description to search YouTube for. For a file, copy its path exactly from the tool that produced it; if you do not have the path, find the file with file_controller action='find' first - never invent one. Pictures are shown; videos play. Set 'source_type' from what the user MEANT: 'file' when it is something on their own computer, 'web' when they mean YouTube or something online, 'auto' when they did not say. Video always starts MUTED - only call action='unmute' when the user actually asks to hear it. action='stop' closes a picture as well. While a video is on the display: 'forward' / 'back' with seconds ('skip 30 seconds' -> forward, seconds=30; no amount = 10), 'seek_to' with position ('go to 1:20' -> position='1:20'), 'pause', 'resume'. When it answers 'status=opening', say in one short sentence that you are putting it on the display, and do not wait or call it again. THIS IS THE TOOL FOR PLAYING ANY VIDEO OR SONG, ON YOUTUBE TOO: never browser_control or a web search for that - they leave a page of results; this finds the video itself and plays it. Set 'where' to 'browser' when the user wants it in YouTube / their browser / Chrome, 'display' when they want it on the assistant's own display, and leave it out when they did not say (their setting decides). When it answers 'status=opened where=browser', the video was opened in the web browser, playing: say so in one short sentence. If it fails, report why; never open a browser instead unless the user asks for that. |
| `weather_report` | The real weather - now, today and the next days - for a city, from a weather service. Call it for ANY question about weather, temperature, rain, wind or the forecast, and answer only from what it returns; never state the weather without it. Without a city it uses the city the user lives in, if known. It holds the weather and the sun's rise and set only: any other time or schedule of a place or a day is web_search. |
| `web_search` | Searches the web. Use for anything that changes or that you are not sure of — news, events, results, prices, schedules, anything recent — always prefer this over guessing. Not for settled general knowledge you are sure of (a country's capital, a definition, history, arithmetic, a translation): answer that directly. Modes: 'search' (default), 'news' (latest headlines on a topic), 'research' (deep comprehensive answer), 'price' (product cost lookup), 'compare' (side-by-side comparison of items). |
| `window_control` | An application's WINDOWS, by the app's name: minimize, maximize, restore, snap_left / snap_right (half the screen), focus (bring to the front), move_to_monitor (monitor: 'next', 'previous' or a number, left to right), list (what is open). Also volume: ONE app's own sound (value 0-100, 'mute', 'unmute') - 'turn Spotify down', 'mute Discord'; the whole computer's volume is computer_settings. And close_others: close every open app except those in 'keep' ('close everything except Spotify') - it asks the user on screen first. Put the app in 'app' as the user said it; leave it out for 'this window' (the frontmost that is not the assistant). Use this - not keyboard shortcuts - for any window request. Opening an app is open_app; closing ONE app is computer_control action='close_app'. 'done' was checked on screen; 'failed' means it did not happen - say so. |
| `youtube_video` | Search, play, summarize, or inspect YouTube videos. |

*Prefer manual setup?* Run `pip install -r requirements.txt` and then `python main.py`.
*On first launch, enter your free Gemini API key (saved locally in `config/api_keys.json`), or switch to a 100% local engine inside **⚙ → ENGINE & PROVIDERS**.*

---

## 📋 Requirements

* **OS:** Windows 10/11, macOS, or Linux (X11 for full screen/input automation; Wayland supports voice, memory, web, and app launching).
* **Python:** 3.11, 3.12, or 3.13
* **Hardware:** Microphone & speakers. **No GPU required** — HUD, 3D reactor, avatar, Whisper, and Piper all run smoothly on CPU.

---

## Confirm by voice or Telegram

For a local pending confirmation, say **“Chấp nhận”**, **“OK”**, **“Đồng ý”**,
**“Xác nhận”**, **“Được”**, **“Tiến hành”** or **“Làm đi”** to proceed.
Say **“Không”**, **“Hủy bỏ”**, **“Dừng lại”** or **“Không đồng ý”** to cancel.
These are complete replies to an existing question; unrelated sentences containing
those words do not approve anything. The HUD buttons continue to work.

Requests from Telegram that require confirmation (including closing other apps)
show **Confirm / Cancel buttons in the requesting private Telegram chat**, rather
than requiring someone at the computer. A short text or voice-note reply in that
same chat also works. Each question expires after 60 seconds and can run only
once; another chat, replayed button, disabled remote control, or stopped bridge
cannot approve it. Local voice cannot approve a Telegram question.

## Spotify Desktop: voice and Telegram

Install **Spotify Desktop on Windows** and sign in to your normal Spotify account
once. When a music command arrives, Jarvis automatically opens Spotify if closed,
restores its minimized window if needed, waits for its player controls to load,
and then performs that command. It controls the application's visible controls directly. No Developer app,
Client ID, Client Secret or OAuth setup is needed. Restart Jarvis after updating
so its plugin schema and Telegram menu reload.

Search and playlist operations may bring Spotify to the foreground and change
its search field. Jarvis matches the requested song and artist within the same
result row, and confirms playback from Spotify's player bar. Playlist songs are
filtered inside that playlist. Spotify account restrictions and advertisements
still apply; the controller reports when it cannot verify a requested action.

| Request | Voice command |
| --- | --- |
| Song by artist | Jarvis, phát bài "tên bài hát" của "tên ca sĩ" trên Spotify. |
| Search without playing | Jarvis, tìm bài "tên bài hát" trên Spotify. |
| Favorite playlist | Jarvis, phát playlist iu đời iu cả emm <3. |
| Other playlist | Jarvis, phát playlist "tên playlist". |
| Song inside playlist | Jarvis, phát bài "tên bài hát" trong playlist "tên playlist". |
| Next / previous | Jarvis, chuyển bài. / Jarvis, bài trước. |
| Pause / resume | Jarvis, tạm dừng nhạc. / Jarvis, tiếp tục nhạc. |
| Current track | Jarvis, đang phát bài gì? |

On a paired Telegram chat with commands enabled, send the same request as text or
voice. For direct commands without the model, prefix the Vietnamese phrase with
`/spotify`, for example `/spotify phát bài "tên bài hát" của "tên ca sĩ"` or
`/spotify phát playlist iu đời iu cả emm <3`.
Shortcuts: `/spotify next`, `/spotify previous`, `/spotify pause`,
`/spotify resume`, `/spotify current`. When playlist names are duplicated, send
its Spotify link instead of a name. Saved playlist names also accept approximate
spoken forms, without case or accents: “Yêu Đời Yêu Cả Em” matches
“iu đời iu cả emm <3”. Jarvis asks when several saved names are too similar.
Telegram `/spotify` also accepts song requests without quotation marks.
Search does not start playback.
The voice plugin returns within about two seconds; slower desktop results appear in the
HUD and conversation when ready. Ask for Spotify status to retrieve the last
completed result, or use `/spotify status` on Telegram. Direct Telegram requests
wait on its existing background sender, leaving incoming messages responsive.
Windows UI Automation runs in a short-lived helper with a 24-second deadline.
ESC terminates and reaps that helper. If an action was already sent to Spotify,
its result is reported as uncertain until the interface confirms it; it is never
sent again automatically. The helper never closes Spotify itself.

Tools have a 90-second foreground deadline and at most eight active workers.
ESC requests a stop, clears the foreground wait, and cancels supported async or
cooperative work. Python cannot forcibly kill a stuck thread: the result says
when a worker is still running, and another call to the same tool is blocked
until that worker finishes. The session watchdog waits for foreground workers
before reconnecting; MCP transport errors never automatically replay a tool call.
The game updater's shutdown watcher also receives ESC cancellation.

---

## 🗂️ Project Structure

```text
Jarvis-Mark-AI-Assistant/
├── main.py               # Core loop — Live session, audio I/O, tool dispatch
├── ui.py                 # JarvisUI entry point & backward-compatible exports
├── clap_launcher.pyw     # Double-clap tray launcher
├── setup.py              # OS-aware dependency installer
├── actions/              # Core computer-control tools (browser, files, OS, tasks, routines)
├── plugins/              # Modular custom skills (OSINT, Cyber, Stark, Vision, MCP, Media, etc.)
├── core/                 # Engine internals (prompt, presence, memory, gemini ladder, undo, confirm)
├── gui/                  # 60fps HUD, 3D reactor, overlays, providers panel, metrics
├── providers/            # Optional local & third-party LLM / STT / TTS backends
├── agents/               # Background agent definitions (general.md, researcher.md)
├── dashboard/            # QR-paired local phone control server
├── memory/               # Local long-term memory, routines, and conversation logs (git-ignored)
└── config/               # Local API keys & certs (git-ignored)

```

---

## 🔒 Privacy & Local Data

Everything stays on your machine — no external telemetry, no required accounts.

* `config/api_keys.json`, `.env`, `memory/long_term.json`, `memory/conversations/`, and `memory/tasks/` are all listed in `.gitignore` to prevent accidental leaks.
* Run `python tools/make_release.py` anytime to package a clean public copy stripped of local keys, logs, and personal paths.

---

## 📄 License

This project is licensed under the **MIT License** — Copyright (c) 2026 **Maheshwar**. See the [LICENSE](https://www.google.com/search?q=LICENSE) file for details.

---

## 👤 Creator

**Maheshwar** — Student, aspiring software developer, and technology enthusiast focused on Artificial Intelligence, Python automation, cybersecurity, and next-gen personal assistant systems.

* **GitHub:** [Maheshwar-labs](https://www.google.com/search?q=https://github.com/Maheshwar-labs)
