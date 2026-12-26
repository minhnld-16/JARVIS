"""Read enrolled courses using a token supplied by the user in plugin settings."""
from datetime import datetime, timedelta, timezone
import requests
from memory.config_manager import get_plugin_setting

BASE_URL = "https://api.penpencil.co"


def _api_req(method, path, params=None, base_url=BASE_URL):
    token = str(get_plugin_setting("pw_controller", "access_token", "") or "").strip()
    if not token:
        return False, "Configure your Physics Wallah access token in Plugins."
    if base_url != BASE_URL:
        return False, "Invalid course server."
    try:
        response = requests.request(method, BASE_URL + path, params=params, timeout=5,
                                    allow_redirects=False, headers={
            "Authorization": "Bearer " + token.removeprefix("Bearer "),
            "client-id": "5eb393ee95fab7468a79d189", "client-type": "WEB"})
        if response.status_code != 200:
            return False, f"PW returned HTTP {response.status_code}."
        return True, response.json()
    except Exception:
        return False, "Could not load courses from PW."


def list_batches(page: int = 1, base_url: str = BASE_URL) -> str:
    ok, data = _api_req("GET", "/batch-service/v1/batches/purchased-batches", {"page": page}, base_url=base_url)
    if not ok:
        return str(data)
    items = data.get("data") or []
    if not items:
        return "Koi enrolled PW batch nahi mila."
    lines = ["Your Enrolled PW Batches:"]
    for i, b in enumerate(items[:12], 1):
        name = b.get("name") or b.get("slug") or "Batch"
        bid = b.get("_id") or ""
        lines.append(f"{i}. {name} (batch_id: {bid})")
    return "\n".join(lines)


def batch_subjects(batch_id: str, base_url: str = BASE_URL) -> str:
    if not batch_id:
        return "batch_subjects ke liye batch_id chahiye (pehle 'list_batches' chalao)."
    ok, data = _api_req("GET", f"/v3/batches/{batch_id}/details", base_url=base_url)
    if not ok:
        return str(data)
    subs = (data.get("data") or {}).get("subjects") or []
    if not subs:
        return "Is batch mein koi subject nahi mila."
    lines = [f"Subjects in Batch {batch_id}:"]
    for i, s in enumerate(subs, 1):
        sname = s.get("subject") or s.get("slug") or "Subject"
        sid = s.get("_id") or ""
        lecs = s.get("lectureCount") or 0
        lines.append(f"{i}. {sname} — {lecs} lectures (sub_id: {sid})")
    return "\n".join(lines)


def subject_chapters(batch_id: str, sub_id: str, page: int = 1, base_url: str = BASE_URL) -> str:
    if not batch_id or not sub_id:
        return "subject_chapters ke liye batch_id aur sub_id dono chahiye."
    ok, data = _api_req("GET", f"/v2/batches/{batch_id}/subject/{sub_id}/topics", {"page": page}, base_url=base_url)
    if not ok:
        return str(data)
    topics = data.get("data") or []
    if not topics:
        return "Is subject mein koi chapter nahi mila."
    lines = ["Chapters:"]
    for i, ch in enumerate(topics[:20], 1):
        lines.append(
            f"{i}. {ch.get('name')} | Videos: {ch.get('lectureVideos', 0)} | Notes: {ch.get('notes', 0)} "
            f"(chapter_id: {ch.get('_id')})"
        )
    return "\n".join(lines)


def chapter_contents(
    batch_id: str,
    sub_id: str,
    chapter_id: str,
    content_type: str = "notes",
    limit: int = 15,
    base_url: str = BASE_URL,
) -> str:
    if not batch_id or not sub_id or not chapter_id:
        return "chapter_contents ke liye batch_id, sub_id aur chapter_id chahiye."
    ctype = (content_type or "notes").lower().strip()
    if ctype == "dpp":
        ok, data = _api_req(
            "GET",
            "/v3/test-service/tests/new-dpp-list",
            {"page": 1, "limit": limit, "batchId": batch_id, "batchSubjectId": sub_id, "chapterId": chapter_id, "dppType": "ALL"},
            base_url=base_url,
        )
    else:
        ok, data = _api_req(
            "GET",
            f"/batch-service/v3/batch-subject-schedules/{batch_id}/subject/{sub_id}/contents",
            {"skip": 0, "limit": limit, "contentType": ctype.upper(), "tagId": chapter_id, "contentFilter": "ALL"},
            base_url=base_url,
        )
    if not ok:
        return str(data)
    items = data.get("data") or []
    if not items:
        return f"Is chapter mein koi '{ctype}' content nahi mila."
    lines = [f"Chapter {ctype.upper()} ({len(items)} items):"]
    for i, item in enumerate(items[:12], 1):
        inner = item.get("data") if isinstance(item.get("data"), dict) else item
        title = inner.get("topic") or inner.get("name") or inner.get("title") or f"Item {i}"
        hw = (inner.get("homeworkIds") or [{}])[0] if inner.get("homeworkIds") else {}
        atts = hw.get("attachmentIds") or []
        url = (atts[-1].get("baseUrl", "") + atts[-1].get("key", "")) if atts else ""
        lines.append(f"{i}. {title}" + (f" -> {url}" if url else ""))
    return "\n".join(lines)


def get_announcements(batch_id: str, page: int = 1, base_url: str = BASE_URL) -> str:
    if not batch_id:
        return "Announcement ke liye batch_id chahiye (pehle 'list_batches' chalao)."
    ok, data = _api_req("GET", f"/v1/batches/{batch_id}/announcement/v2", {"page": page}, base_url=base_url)
    if not ok:
        return str(data)
    items = data.get("data") or []
    if not items:
        return "Is batch mein koi announcement nahi hai."
    lines = ["Latest PW Announcements:"]
    for i, a in enumerate(items[:5], 1):
        head = a.get("heading") or ""
        txt = str(a.get("announcement") or "").strip().replace("\n", " ")[:140]
        lines.append(f"{i}. {head + ': ' if head else ''}{txt}")
    return "\n".join(lines)


def get_dashboard_stats(batch_id: str, base_url: str = BASE_URL) -> str:
    if not batch_id:
        return "Stats ke liye batch_id chahiye (pehle 'list_batches' chalao)."
    ok, data = _api_req("GET", "/v3/performance/lecture", {"batchId": batch_id}, base_url=base_url)
    if not ok:
        return str(data)
    d = data.get("data") or {}
    return (
        f"PW Batch Stats: Chapters Done={d.get('completedChapter', 0)}, "
        f"Lectures Done={d.get('completedLectures', 0)}/{d.get('totalLectures', 0)}, "
        f"Watch Time={d.get('totalWatchTime', 0)}"
    )


def get_recent_lectures(days: int = 7, base_url: str = BASE_URL) -> str:
    since = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%S.000")
    ok, data = _api_req("GET", "/v3/video-stats/recent-watch", {"modifiedAt": since}, base_url=base_url)
    if not ok:
        return str(data)
    items = data.get("data") or []
    if not items:
        return f"Pichle {days} din mein koi recent PW lecture nahi mila."
    lines = ["Recent Watched PW Lectures:"]
    for i, lec in enumerate(items[:5], 1):
        topic = lec.get("topic") or lec.get("title") or lec.get("typeId") or "Lecture"
        batch = (lec.get("batchDetail") or {}).get("name") or ""
        lines.append(f"{i}. {topic}" + (f" ({batch})" if batch else ""))
    return "\n".join(lines)


