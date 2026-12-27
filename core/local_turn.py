"""Routing for local voice and keyboard commands. Tool arguments never establish their origin."""
import contextvars
import re
import threading
import time
import unicodedata

current = contextvars.ContextVar("local_utterance", default=None)

def fold(text):
    text = unicodedata.normalize("NFKD", text.casefold().replace("đ", "d"))
    return " ".join(re.findall(r"[a-z0-9]+", "".join(c for c in text if not unicodedata.combining(c))))


def is_stop(text):
    if re.search(r"\bdùng\b", text.casefold()):
        return False
    if re.fullmatch(r"(?:hey )?(?:jarvis )?(?:dung lai|stop|dung ngay)", fold(text)):
        return True
    return bool(re.fullmatch(r"(?:hey )?(?:jarvis )?(?:dung|tat|huy|stop)(?: lai)? (?:dieu khien|thao tac|chuot|may tinh|jarvis|free ?fall|free fol)(?: ngay| di)?", fold(text)))


def desktop_request(text):
    """Conservative fallback for direct UI imperatives, never quoted instructions."""
    if re.match(r"^(?:jarvis[, ]+)?(?:free ?fall|dieu khien|điều khiển|desktop)\s*:\s*\S", text.strip(), re.I):
        return True
    if re.match(r"^(?:hey )?(?:jarvis[, ]+)?(?:mô |mơ |mồ |mộ )", text.casefold().strip()):
        return False
    if is_stop(text):
        return True
    orig_words = re.sub(r"^(?:hey )?(?:jarvis (?:oi )?)?(?:hay |vui long |toi muon |giup toi |please )*", "", fold(text))
    orig_words = re.sub(r"^jarvis ", "", orig_words)
    # Strip leading location context like "Trong ô chat ChatGPT, ..." or "Trên YouTube, ...".
    stripped_raw = re.sub(r"^(?:hey )?(?:jarvis[, ]+)?(?:hãy |vui lòng |tôi muốn |giúp tôi |please )*",
                          "", text.strip().casefold())
    loc_stripped_raw = re.sub(
        r"^(?:trong|trên|ở|tại|bên trong|khi đang ở|với|on|in|at)\s+[^,;:]{1,70},\s*",
        "", stripped_raw,
    )
    if loc_stripped_raw != stripped_raw:
        intent = loc_stripped_raw
        words = fold(loc_stripped_raw)
    else:
        intent = stripped_raw
        words = orig_words
    # Never auto-arm on questions asking how/why something works.
    if re.search(r"\b(?:the nao|lam sao|nhu the nao|la gi|tai sao|vi sao|khong duoc)\b\s*$", words):
        return False
    if re.match(r"^(?:cach|tai sao|vi sao|lam sao|giai thich|how to|why does|what is)\b", words):
        return False
    ui_objects = (
        r"\b(?:thanh ben|sidebar|side bar|thanh cong cu|menu|bang dieu khien|"
        r"thanh dieu huong|khung chat|o chat|tab|the|phu de|captions|subtitles|"
        r"toan man hinh|fullscreen|trinh phat|player|rap|theater|mini ?player|"
        r"thanh tim kiem|search bar|toolbar|panel|ngon ngu|language|model|mo hinh|"
        r"cong cu|tool|che do|mode|toc do|speed|chat luong|quality|am luong|volume|"
        r"tieng|mute|mo ta|description|binh luan|comment|bo loc|filter|nguon|source|"
        r"nhanh|branch|lich su|history|issues|pull request|clone|quang cao|ad|"
        r"tep|file|anh|image|giong noi|voice|goi y|suggestion|ket qua|result|"
        r"trang sau|trang tiep|next page|cua so|window|ung dung|app|phan mem|"
        r"hop thoai|dialog|popup|pop up|thong bao|bang chon)\b"
    )
    if (re.match(r"^(?:ẩn|hiện|hiển thị|thu gọn|mở rộng|đóng|bật|tắt|đổi|chỉnh|chuyển|"
                 r"phóng to|thu nhỏ|khôi phục|mở lại|đính kèm|tải lên|lưu|xuất|dừng|ngừng|"
                 r"tạm dừng|phát|tua|bỏ qua|tiếp tục|mở|xem|đọc|lọc|tìm|"
                 r"hide|show|toggle|expand|collapse|maximize|minimize|restore|reopen|"
                 r"attach|upload|save|pause|play|seek|skip|stop|resume|switch|change|open)\s", intent)
            and re.search(ui_objects, words)):
        if re.match(r"^(?:mo|open) (?:bai|nhac|playlist|radio|den|dieu hoa|camera|micro|khoa|"
                    r"bluetooth|wifi|am luong|che do live|ta|phong|hinh|dau)\b", words):
            return False
        if re.match(r"^mo ta\b", words):
            return False
        return True
    if re.match(r"^(?:dong|tat|thu nho|phong to|khoi phuc|close|minimize|maximize|restore) "
                r"(?:bot |cac |lai )?(?:tab|the|ung dung|app|phan mem|cua so|trinh duyet|chrome|coc ?coc|cc|edge|firefox|calculator|caculator|calc|paint|notepad|notepd|np|spotify|spotfy|sp|file explorer|settings)\b", words):
        return True
    if re.match(r"^(?:tao lai|thu lai|regenerate|sao chep|chep|copy|dan|paste|"
                r"sua (?:prompt|tin nhan|cau hoi|van ban)|edit (?:prompt|message)|"
                r"dung tao|ngung tao|stop generating|hoi tiep|follow up|"
                r"tam dung|pause|phat tiep|phat nhac|tua (?:toi|lui|den|video)|seek|"
                r"bo qua quang cao|skip ad|video tiep theo|next video|quay lai|go back|"
                r"sang trang|next page|tim trong trang|luu (?:file|tep|thanh)|"
                r"nhan (?:enter|shift enter|esc|escape|tab|phim)|shift enter|xuong dong|them dong|"
                r"chuyen (?:tab|sang)|tat tieng|bat tieng|mute|unmute)\b", words):
        return True
    if re.match(r"^(?:vao|len|qua|sang|chuyen qua|nho|hoi|tinh)\s+\S", words):
        if re.search(
            r"\b(?:chrome|coc ?coc|cc|edge|firefox|chatgpt|chatgbt|gpt|gemini|youtube|youtobe|yt|"
            r"google|gg|bing|duckduckgo|ddg|wikipedia|wikipeda|wiki|github|gh|perplexity|"
            r"spotify|spotfy|sp|notepad|notepd|np|calculator|caculator|calc|paint|settings|"
            r"file explorer|explorer|tab|trinh duyet|ung dung|app|may tinh)\b",
            orig_words,
        ):
            return True
    if re.match(r"^(?:gui|send|submit) (?:cau hoi|prompt|tin nhan|loi nhac|yeu cau)\b", words):
        return True
    if re.match(r"^(?:gui|send) .+\b(?:cho|doi|wait|tren|trong|vao|chatgpt|chatgbt|gemini|perplexity|chrome|coc ?coc)\b", words):
        return True
    if re.match(r"^tim (?:kiem )?(?:video )?.*\byou ?tube\b", words):
        return True
    if re.match(r"^tim\b.*\b(?:google|gg|bing|duckduckgo|ddg|wikipedia|wikipeda|wiki|github|gh|perplexity|youtube|youtobe|yt|spotify|spotfy|chrome|coc ?coc|trinh duyet)\b", orig_words):
        return True
    if re.match(r"^(?:mo|open|launch|khoi dong|truy cap) \S", words):
        if re.search(r"\b(?:bang chuot|thanh tim kiem|cuon man hinh)\b", words):
            return True
        return not re.match(r"^(?:mo|open) (?:bai|nhac|playlist|radio|video|den|dieu hoa|camera|micro|khoa|"
                            r"bluetooth|wifi|am luong|che do|live|ta|phong|hinh|dau)\b", words)
    if re.match(r"^(?:bat|vao|chay) (?:ung dung|phan mem|app|trang web|chrome|coc ?coc|cc|edge|firefox|google|gg|chatgpt|chatgbt|gpt|gemini|youtube|youtobe|yt|bing|duckduckgo|ddg|wikipedia|wikipeda|wiki|github|gh|perplexity|spotify|spotfy|sp|notepad|notepd|np|calculator|caculator|calc|paint|settings|file explorer|explorer)\b", words):
        return True
    if re.match(r"^(?:dung |su dung )?free ?fall (?:de )?(?:mo|dieu khien|nhin|tim|click|"
                r"lam|thao tac|doi lenh|chuyen|viet|soan|go|nhap|bam|cuon|keo|sao chep)\b", words):
        return True
    if re.match(r"^(?:doi lenh|trong nen|chay nen|thao tac nen|in the background)\b", words):
        return True
    if re.match(r"^(?:dung chuot|su dung chuot|cuon man hinh|operate screen)\b", words):
        return True
    if re.match(r"^(?:xem ke hoach|lap ke hoach|chay thu|mo phong|khong thao tac)\b", words):
        return bool(re.search(r"\b(?:thao tac|man hinh|free ?fall|bam|click|go|nhap)\b", words))
    if re.match(r"^(?:dieu khien (?:may tinh|chuot)|nhin man hinh|bam|click|cuon|"
                r"nhap lieu|dien (?:bieu mau|form)|keo tha|chuyen (?:sang|cua so)|"
                r"nhan (?:phim|nut)|khoanh|tro vao|click on|scroll|switch to)\b", words):
        return True
    return bool(re.match(r"^(?:go|nhap|chon|dien|sao chep|dan|huong dan|chi cho|chi toi|"
                         r"tim|type|copy|paste|select|show me)\b", words)
                and re.search(r"\b(?:trong|tren|vao|sang|tu|man hinh|nut|o nhap|o chat|khung chat|cua so|"
                              r"in|into|from|on screen|button|thanh tim kiem|bang chuot)\b", orig_words))


class VoiceTurn:
    """Shared by Live's receive task and the tool worker for exactly one turn."""
    def __init__(self, *, typed=False):
        self.typed = typed
        self.text = ""
        self.when = 0
        self.done = threading.Event()
        self.lock = threading.Lock()
        self.claimed = False
        self.tool_requested = False

    def update(self, text, finished=False):
        with self.lock:
            self.text = text.strip()
            self.when = time.monotonic()
            if finished:
                self.done.set()

    def cancel(self):
        with self.lock:
            self.claimed = True
            self.done.set()

    def claim(self):
        # Some Live engines deliver a tool before finishing transcription.
        self.done.wait(1.2)
        with self.lock:
            if self.claimed or not self.text or time.monotonic() - self.when > 30:
                return ""
            self.claimed = True
            return self.text
