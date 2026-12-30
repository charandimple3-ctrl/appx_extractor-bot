"""
Appx / ClassX Super Extractor Bot v2.3 (Patched + Auto Course ID Scanner + Redirect Resolver)
Fixes & Upgrades over v2.2:
1. FIXED: `in_memory=True` on Pyrogram Client (prevents SQLite session lock hangs on Render restarts).
2. FIXED: Full `start=-1` + paginated (`start=0, 20, 40`) catalog fetch + category `id`/`cat_id`/`exam_id` queries
   (fixes apps returning only 2 default courses).
3. FIXED: Share-link validation in Step 1 (stops accidental paste of a course share link as an API base URL).
4. FIXED: Live HTTP Redirect + Deep-Link Resolver for short share links (e.g. Firebase `*.page.link`, redirects)
   in `/id` and Step 3.
5. NEW: Built-in `/scanid` Auto Course ID Scanner (scans sequential IDs e.g. `1-500` directly from Render server —
   ZERO VPN, ZERO Emulator, ZERO Root needed on your phone!).
6. NEW: Clear API Diagnostic feedback (shows actual HTTP status / server message instead of silent failure).
"""

import asyncio
import base64
import html
import json
import logging
import os
import re
import threading
import time
import urllib.parse
from collections import defaultdict
from datetime import datetime
from typing import Any, Dict, List, Optional, Set, Tuple

# Python 3.12 / 3.14 + Pyrogram 2.0.106 event-loop safety (MUST be before pyrogram import)
MAIN_LOOP = asyncio.new_event_loop()
asyncio.set_event_loop(MAIN_LOOP)

import aiohttp
from Crypto.Cipher import AES
from Crypto.Util.Padding import unpad
from flask import Flask
from pyrogram import Client, filters
from pyrogram.errors import FloodWait, MessageNotModified
from pyrogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

import config

# ============================================================
# LOGGING
# ============================================================
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger("AppxSuperBot")

# ============================================================
# HEALTH WEB SERVER + OPTIONAL SELF-PING (RENDER / RAILWAY)
# ============================================================
web_app = Flask(__name__)


@web_app.route("/")
@web_app.route("/health")
def health_check():
    return {"status": "ok", "service": "AppxSuperExtractor-v2.3", "time": datetime.utcnow().isoformat()}, 200


def start_web_server():
    web_app.run(host="0.0.0.0", port=config.PORT, debug=False, use_reloader=False)


async def self_ping_loop():
    if not config.APP_URL:
        return
    ping_target = f"{config.APP_URL}/health"
    logger.info(f"Self-ping active for {ping_target} (every 13 min)")
    while True:
        await asyncio.sleep(13 * 60)
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15)) as s:
                async with s.get(ping_target) as r:
                    logger.info(f"Self-ping status: {r.status}")
        except Exception as e:
            logger.warning(f"Self-ping failed: {e}")


# ============================================================
# APPX HARDENED CRYPTO & STATE
# ============================================================
APPX_AES_KEY = b"638udh3829162018"
APPX_AES_IV = b"fedcba9876543210"

ACTIVE_JOBS: Dict[int, asyncio.Task] = {}
USER_SESSIONS: Dict[int, Dict[str, Any]] = {}
PENDING_INPUTS: Dict[int, asyncio.Future] = {}


def appx_decrypt(enc: Any) -> str:
    """Safely decrypts Appx AES-CBC base64 strings without crashing on plain/invalid inputs."""
    if not enc or not isinstance(enc, str):
        return ""
    raw = enc.strip()
    if not raw:
        return ""
    if raw.startswith(("http://", "https://", "//")):
        return f"https:{raw}" if raw.startswith("//") else raw

    try:
        b64_part = raw.split(":")[0].strip()
        if not b64_part:
            return ""
        rem = len(b64_part) % 4
        if rem:
            b64_part += "=" * (4 - rem)
        decoded = base64.b64decode(b64_part)
        if len(decoded) == 0 or len(decoded) % 16 != 0:
            return ""
        cipher = AES.new(APPX_AES_KEY, AES.MODE_CBC, APPX_AES_IV)
        plaintext = unpad(cipher.decrypt(decoded), AES.block_size).decode("utf-8", errors="ignore").strip()
        if plaintext.startswith("//"):
            plaintext = f"https:{plaintext}"
        return plaintext
    except Exception:
        return ""


def normalize_url(val: Any, api_base: str = "") -> str:
    if not val or not isinstance(val, str):
        return ""
    s = val.strip()
    if not s:
        return ""
    if not s.startswith(("http://", "https://", "//")):
        dec = appx_decrypt(s)
        if dec:
            s = dec
    if s.startswith("//"):
        return f"https:{s}"
    if s.startswith(("http://", "https://")):
        return s
    if api_base and ("/" in s) and any(ext in s.lower() for ext in (".m3u8", ".mp4", ".mpd", ".pdf", ".mkv", ".webm")):
        return f"{api_base.rstrip('/')}/{s.lstrip('/')}"
    return ""


def sanitize_filename(name: str, max_len: int = 80) -> str:
    cleaned = re.sub(r'[\\/:*?"<>|\r\n]+', " ", str(name or "Course")).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    return (cleaned[:max_len] or "Course").strip()


def clean_title(title: Any, fallback: str = "Untitled") -> str:
    t = re.sub(r"[\r\n\t]+", " ", str(title or "")).strip()
    t = re.sub(r"\s+", " ", t)
    return t or fallback


def parse_direct_course_id(text: str) -> Optional[str]:
    """Extracts numeric course ID from `id:452`, `#452`, or URLs (including nested URL-encoded params)."""
    s = (text or "").strip()
    if not s:
        return None

    m = re.match(r"^(?:id\s*[:=]\s*|#)(\d{1,10})$", s, re.IGNORECASE)
    if m:
        return m.group(1)

    # Check both raw and URL-decoded versions (catches Firebase Dynamic Links ?link=https%3A%2F%2F...)
    variants = [s, urllib.parse.unquote(s), urllib.parse.unquote(urllib.parse.unquote(s))]
    patterns = (
        r"[?&](?:course_id|courseid|courseId|batch_id|batchId|cid|id)=(\d{1,10})(?:[&#]|$)",
        r"/(?:courses?|batch|new-courses|course-details|buy-course)/(\d{1,10})(?:[/?#-]|$)",
        r'"(?:course_id|courseId|batch_id)"\s*:\s*"?(\d{1,10})"?',
    )
    for v in variants:
        for pat in patterns:
            m2 = re.search(pat, v, re.IGNORECASE)
            if m2:
                return m2.group(1)
    return None


async def resolve_course_id_smart(session: aiohttp.ClientSession, raw_text: str) -> Tuple[Optional[str], str]:
    """
    Tries direct regex first; if input is a short/redirect URL (e.g. page.link or short share URL),
    follows HTTP redirects and inspects final URL + HTML metadata for a numeric Course ID.
    Returns (course_id_or_None, diagnostic_note).
    """
    s = (raw_text or "").strip()
    if s.isdigit():
        return s, "Direct numeric ID"

    cid = parse_direct_course_id(s)
    if cid:
        return cid, "Extracted directly from link"

    url_m = re.search(r"https?://\S+", s)
    if not url_m:
        return None, "Valid Course ID ya URL nahi mila."

    share_url = url_m.group(0).rstrip(".,);")
    try:
        hdrs = {
            "User-Agent": "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 Chrome/128.0.0.0 Mobile Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,*/*",
        }
        async with session.get(share_url, headers=hdrs, allow_redirects=True, timeout=aiohttp.ClientTimeout(total=15)) as resp:
            final_url = str(resp.url)
            # 1. Check final redirected URL
            cid = parse_direct_course_id(final_url)
            if cid:
                return cid, f"Redirect se mila ({final_url[:70]})"

            # 2. Check HTML body (meta refresh, og:url, deep links, JSON state)
            body = await resp.text(errors="ignore")
            cid = parse_direct_course_id(body[:50000])
            if cid:
                return cid, f"Page HTML se mila ({final_url[:70]})"

            return None, f"Redirect hua par numeric Course ID nahi mila (Final URL: `{final_url[:90]}`)"
    except Exception as e:
        return None, f"Link follow nahi ho paya: `{str(e)[:120]}`"


def is_authorized(user_id: int) -> bool:
    if not config.AUTH_USERS:
        return True
    return user_id in config.AUTH_USERS


def load_appx_apis() -> List[Dict[str, str]]:
    try:
        with open(config.APPX_APIS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, list) else []
    except Exception as e:
        logger.error(f"Could not load {config.APPX_APIS_FILE}: {e}")
        return []


def search_appx_apis(query: str) -> List[Dict[str, str]]:
    api_data = load_appx_apis()
    terms = [t.strip().lower() for t in query.split() if t.strip()]
    if not terms:
        return []

    scored: List[Tuple[int, Dict[str, str]]] = []
    seen: Set[str] = set()
    q_full = query.strip().lower()

    for item in api_data:
        name = str(item.get("name", ""))
        api_url = str(item.get("api", "")).rstrip("/")
        if not api_url or api_url in seen:
            continue
        nl, al = name.lower(), api_url.lower()
        score = 0
        if nl == q_full:
            score += 100
        elif nl.startswith(q_full):
            score += 60
        elif q_full in nl or q_full in al:
            score += 40
        else:
            matches = sum(1 for t in terms if t in nl or t in al)
            if matches == len(terms):
                score += 25
            elif matches > 0:
                score += matches * 5
        if score > 0:
            seen.add(api_url)
            scored.append((score, {"name": name, "api": api_url}))

    scored.sort(key=lambda x: x[0], reverse=True)
    return [x[1] for x in scored[:25]]


# ============================================================
# ASYNC HTTP ENGINE WITH JSON RECOVERY & DIAGNOSTICS
# ============================================================
def parse_dirty_json(text: str) -> Optional[Dict[str, Any]]:
    if not text:
        return None
    stripped = text.strip()
    try:
        parsed = json.loads(stripped)
        return parsed if isinstance(parsed, dict) else {"data": parsed}
    except json.JSONDecodeError:
        pass

    m = re.search(r'\{"status"\s*:', stripped) or re.search(r"\{", stripped)
    if not m:
        return None

    candidate = stripped[m.start():]
    depth = 0
    in_str = False
    esc = False
    for idx, ch in enumerate(candidate):
        if esc:
            esc = False
            continue
        if ch == "\\":
            esc = True
            continue
        if ch == '"':
            in_str = not in_str
            continue
        if not in_str:
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    try:
                        return json.loads(candidate[: idx + 1])
                    except json.JSONDecodeError:
                        return None
    return None


async def appx_request(
    session: aiohttp.ClientSession,
    sem: asyncio.Semaphore,
    url: str,
    headers: Dict[str, str],
    method: str = "GET",
    data: Optional[Dict[str, Any]] = None,
    retries: int = 2,
) -> Optional[Dict[str, Any]]:
    for attempt in range(retries):
        try:
            async with sem:
                if method.upper() == "POST":
                    async with session.post(url, headers=headers, data=data) as resp:
                        status_code = resp.status
                        text = await resp.text(errors="ignore")
                else:
                    async with session.get(url, headers=headers) as resp:
                        status_code = resp.status
                        text = await resp.text(errors="ignore")
            parsed = parse_dirty_json(text)
            if parsed is not None:
                parsed.setdefault("_http_status", status_code)
                return parsed
            if status_code in (401, 403, 404):
                return {"status": status_code, "_http_status": status_code, "message": f"HTTP {status_code}"}
        except asyncio.CancelledError:
            raise
        except Exception as e:
            logger.debug(f"Request error ({attempt + 1}/{retries}) {url}: {e}")

        if attempt < retries - 1:
            await asyncio.sleep(1.0 * (attempt + 1))
    return None


def make_headers(token: str = "", user_id: str = "", mode: str = "web") -> Dict[str, str]:
    if mode == "android":
        h = {
            "User-Agent": "okhttp/4.9.1",
            "Accept-Encoding": "gzip",
            "Client-Service": "Appx",
            "Auth-Key": "appxapi",
            "user_app_category": "",
            "language": "en",
            "device_type": "ANDROID",
        }
    else:
        h = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/128.0.0.0 Safari/537.36",
            "Accept": "application/json, text/plain, */*",
            "Client-Service": "Appx",
            "Auth-Key": "appxapi",
            "source": "website",
        }
    if token:
        h["Authorization"] = token.strip()
        h["User-ID"] = str(user_id or "0").strip()
    return h


def strip_auth(headers: Dict[str, str]) -> Dict[str, str]:
    return {k: v for k, v in headers.items() if k.lower() not in ("authorization", "user-id")}


# ============================================================
# VIDEO / PDF / ENCRYPTED_LINKS EXTRACTION LOGIC
# ============================================================
def extract_best_encrypted_link(item: Dict[str, Any], api_base: str) -> str:
    enc_links = item.get("encrypted_links")
    if isinstance(enc_links, str):
        try:
            enc_links = json.loads(enc_links)
        except Exception:
            enc_links = None
    if not isinstance(enc_links, list) or not enc_links:
        return ""

    candidates: List[Tuple[int, str]] = []
    for entry in enc_links:
        if not isinstance(entry, dict):
            continue
        raw_path = entry.get("path") or entry.get("url") or entry.get("link") or ""
        dec_url = normalize_url(raw_path, api_base)
        if not dec_url:
            continue
        dec_key = appx_decrypt(entry.get("key", "")) if entry.get("key") else ""
        final_url = f"{dec_url}*{dec_key}" if dec_key and "*" not in dec_url else dec_url

        qual_str = str(entry.get("quality", "")).lower()
        score = 10
        if "1080" in qual_str or "1080" in dec_url:
            score = 100
        elif "720" in qual_str or "720" in dec_url:
            score = 80
        elif "480" in qual_str or "480" in dec_url:
            score = 60
        elif "360" in qual_str or "360" in dec_url:
            score = 40
        elif ".m3u8" in dec_url.lower():
            score = 70
        elif ".mp4" in dec_url.lower():
            score = 50
        candidates.append((score, final_url))

    if not candidates:
        return ""
    candidates.sort(key=lambda x: x[0], reverse=True)
    return candidates[0][1]


def extract_direct_video_from_dict(data: Dict[str, Any], api_base: str) -> str:
    if not isinstance(data, dict):
        return ""

    best_enc = extract_best_encrypted_link(data, api_base)
    if best_enc:
        return best_enc

    video_fields = [
        "download_link", "video_url", "videoUrl", "hls_url", "hlsUrl",
        "stream_url", "streamUrl", "media_url", "mediaUrl", "mpd_url",
        "mpdUrl", "file_link", "video_link", "videoLink", "embed_url",
        "source_url", "sourceUrl", "url", "path", "link", "src",
    ]
    for field in video_fields:
        val = data.get(field)
        if not val or not isinstance(val, str):
            continue
        u = normalize_url(val, api_base)
        if u and not u.lower().endswith((".pdf", ".jpg", ".jpeg", ".png", ".webp")):
            return u

    yt_flag = str(data.get("ytFlag", data.get("ytflag", "0")))
    for yfield in ("youtube_id", "yt_id", "video_id", "embed_url", "file_link"):
        yval = data.get(yfield)
        if not yval or not isinstance(yval, str):
            continue
        ydec = appx_decrypt(yval) or yval.strip()
        if "youtube.com" in ydec or "youtu.be" in ydec:
            return ydec
        if yt_flag == "1" and re.fullmatch(r"[A-Za-z0-9_-]{11}", ydec):
            return f"https://youtu.be/{ydec}"

    return ""


def extract_pdfs_from_dict(data: Dict[str, Any], title: str, api_base: str) -> List[Dict[str, str]]:
    pdfs: List[Dict[str, str]] = []
    seen: Set[str] = set()

    pdf_pairs = [
        ("pdf_link", "is_pdf_encrypted", "pdf_encryption_key", ""),
        ("pdf_link2", "is_pdf2_encrypted", "pdf2_encryption_key", " (Notes 2)"),
        ("material_link", "is_pdf_encrypted", "pdf_encryption_key", ""),
    ]
    for link_key, enc_flag_key, key_field, suffix in pdf_pairs:
        raw_link = data.get(link_key)
        if not raw_link:
            continue
        url = normalize_url(raw_link, api_base)
        if not url:
            continue
        if ".pdf" not in url.lower() and data.get("material_type") not in ("PDF", "TEST"):
            continue
        is_enc = str(data.get(enc_flag_key, "0")) == "1"
        if is_enc and data.get(key_field):
            dec_key = appx_decrypt(data.get(key_field)) or str(data.get(key_field)).strip()
            if dec_key and "*" not in url:
                url = f"{url}*{dec_key}"
        if url not in seen:
            seen.add(url)
            pdfs.append({"title": f"{title}{suffix}", "url": url, "type": "PDF"})

    return pdfs


# ============================================================
# CORE EXTRACTOR CLASS (FOLDER-WISE + LIVE PROGRESS)
# ============================================================
class AppxCourseExtractor:
    def __init__(
        self,
        session: aiohttp.ClientSession,
        api: str,
        course_id: str,
        course_name: str,
        headers: Dict[str, str],
        folder_wise_course: Any,
        progress_cb=None,
    ):
        self.session = session
        self.api = api.rstrip("/")
        self.course_id = str(course_id)
        self.course_name = course_name
        self.headers = headers
        self.headers_noauth = strip_auth(headers)
        self.folder_wise_course = folder_wise_course
        self.sem = asyncio.Semaphore(config.MAX_CONCURRENCY)
        self.progress_cb = progress_cb

        self.folders: Dict[str, List[Dict[str, str]]] = defaultdict(list)
        self.seen_urls: Set[str] = set()
        self.stats = {"folders": 0, "videos": 0, "pdfs": 0, "images": 0, "failed": 0}
        self.last_http_note = ""
        self._last_progress = 0.0

    async def notify_progress(self, stage: str = "Scanning"):
        if not self.progress_cb:
            return
        now = time.time()
        if now - self._last_progress >= 3.0:
            self._last_progress = now
            await self.progress_cb(stage, self.stats)

    def add_item(self, folder_path: str, title: str, url: str, item_type: str):
        if not url:
            return
        dedup_key = f"{folder_path}||{url}"
        if dedup_key in self.seen_urls:
            return
        self.seen_urls.add(dedup_key)
        self.folders[folder_path].append({
            "title": clean_title(title),
            "url": url,
            "type": item_type,
        })
        if item_type == "VIDEO":
            self.stats["videos"] += 1
        elif item_type == "PDF":
            self.stats["pdfs"] += 1
        else:
            self.stats["images"] += 1

    async def api_get_with_fallback(self, path_and_query: str) -> Optional[Dict[str, Any]]:
        full_url = f"{self.api}{path_and_query}"
        res = await appx_request(self.session, self.sem, full_url, self.headers)
        if res and (res.get("status") == 200 or res.get("data")):
            return res
        if "Authorization" in self.headers:
            res2 = await appx_request(self.session, self.sem, full_url, self.headers_noauth)
            if res2 and (res2.get("status") == 200 or res2.get("data")):
                return res2
        if isinstance(res, dict):
            msg = res.get("message") or res.get("error") or f"HTTP {res.get('_http_status', '?')}"
            self.last_http_note = str(msg)[:100]
        return res

    async def resolve_video_details(self, folder_path: str, item: Dict[str, Any], fw_flag: int):
        title = clean_title(item.get("Title") or item.get("title"), f"Video {item.get('id', '')}")
        video_id = item.get("id")
        yt_flag = item.get("ytFlag", 0)

        for p in extract_pdfs_from_dict(item, title, self.api):
            self.add_item(folder_path, p["title"], p["url"], "PDF")

        direct_url = extract_direct_video_from_dict(item, self.api)
        if direct_url:
            self.add_item(folder_path, title, direct_url, "VIDEO")
            await self.notify_progress("Extracting Videos")
            return

        if not video_id:
            self.stats["failed"] += 1
            return

        q = (
            f"/get/fetchVideoDetailsById?course_id={self.course_id}"
            f"&folder_wise_course={fw_flag}&ytflag={yt_flag}&video_id={video_id}"
        )
        res = await self.api_get_with_fallback(q)
        detail = (res or {}).get("data")
        if isinstance(detail, list) and detail:
            detail = detail[0]
        if not isinstance(detail, dict):
            detail = {}

        if detail:
            title = clean_title(detail.get("Title") or title)
            for p in extract_pdfs_from_dict(detail, title, self.api):
                self.add_item(folder_path, p["title"], p["url"], "PDF")

            vid_url = extract_direct_video_from_dict(detail, self.api)
            if vid_url:
                self.add_item(folder_path, title, vid_url, "VIDEO")
                await self.notify_progress("Extracting Videos")
                return

        drm_q = f"/get/get_mpd_drm_links?videoid={video_id}&folder_wise_course={fw_flag}"
        res_drm = await self.api_get_with_fallback(drm_q)
        drm_data = (res_drm or {}).get("data")
        if isinstance(drm_data, list):
            for entry in drm_data:
                if not isinstance(entry, dict):
                    continue
                vid_url = extract_direct_video_from_dict(entry, self.api)
                if vid_url:
                    self.add_item(folder_path, title, vid_url, "VIDEO")
                    await self.notify_progress("Extracting Videos")
                    return

        self.stats["failed"] += 1
        await self.notify_progress("Extracting Videos")

    async def process_item_list(self, folder_path: str, items: List[Dict[str, Any]], fw_flag: int):
        tasks = []
        for item in items:
            if not isinstance(item, dict):
                continue
            mtype = str(item.get("material_type", "")).upper()
            title = clean_title(item.get("Title") or item.get("title"), "Item")

            if mtype == "FOLDER":
                sub_id = item.get("id")
                sub_path = f"{folder_path} / {title}" if folder_path else title
                tasks.append(self.crawl_folder_v2(sub_id, sub_path, fw_flag))
            elif mtype == "VIDEO":
                tasks.append(self.resolve_video_details(folder_path, item, fw_flag))
            elif mtype in ("PDF", "TEST", "NOTE", "NOTES"):
                for p in extract_pdfs_from_dict(item, title, self.api):
                    self.add_item(folder_path, p["title"], p["url"], "PDF")
            elif mtype == "IMAGE":
                thumb = normalize_url(item.get("thumbnail") or item.get("image_link") or "", self.api)
                if thumb:
                    self.add_item(folder_path, title, thumb, "IMAGE")
            else:
                for p in extract_pdfs_from_dict(item, title, self.api):
                    self.add_item(folder_path, p["title"], p["url"], "PDF")
                v_url = extract_direct_video_from_dict(item, self.api)
                if v_url:
                    self.add_item(folder_path, title, v_url, "VIDEO")

        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

    async def crawl_folder_v2(self, parent_id: Any, folder_path: str, fw_flag: int):
        self.stats["folders"] += 1
        await self.notify_progress("Scanning Folders")
        res = await self.api_get_with_fallback(
            f"/get/folder_contentsv2?course_id={self.course_id}&parent_id={parent_id}"
        )
        items = (res or {}).get("data")
        if isinstance(items, list) and items:
            await self.process_item_list(folder_path or self.course_name, items, fw_flag)

    async def crawl_subject_topic_mode(self):
        res_subj = await self.api_get_with_fallback(
            f"/get/allsubjectfrmlivecourseclass?courseid={self.course_id}&start=-1"
        )
        subjects = (res_subj or {}).get("data")
        if not isinstance(subjects, list) or not subjects:
            return

        async def handle_subject(subj: Dict[str, Any]):
            subj_id = subj.get("subjectid") or subj.get("id")
            subj_name = clean_title(subj.get("subject_name") or subj.get("Title"), f"Subject {subj_id}")
            res_topics = await self.api_get_with_fallback(
                f"/get/alltopicfrmlivecourseclass?courseid={self.course_id}&subjectid={subj_id}&start=-1"
            )
            topics = (res_topics or {}).get("data")
            if not isinstance(topics, list):
                return

            async def handle_topic(topic: Dict[str, Any]):
                topic_id = topic.get("topicid") or topic.get("id")
                topic_name = clean_title(topic.get("topic_name") or topic.get("Title"), f"Topic {topic_id}")
                folder_path = f"{subj_name} / {topic_name}"
                self.stats["folders"] += 1
                await self.notify_progress("Scanning Topics")

                res_cls = await self.api_get_with_fallback(
                    f"/get/livecourseclassbycoursesubtopconceptapiv3?topicid={topic_id}&start=-1&courseid={self.course_id}&subjectid={subj_id}"
                )
                items = (res_cls or {}).get("data")
                if not isinstance(items, list) or not items:
                    res_cls2 = await self.api_get_with_fallback(
                        f"/get/livecourseclassbycoursesubtopconceptapiv2?topicid={topic_id}&start=-1&courseid={self.course_id}&subjectid={subj_id}"
                    )
                    items = (res_cls2 or {}).get("data")
                if isinstance(items, list) and items:
                    await self.process_item_list(folder_path, items, fw_flag=0)

            await asyncio.gather(*(handle_topic(t) for t in topics), return_exceptions=True)

        await asyncio.gather(*(handle_subject(s) for s in subjects), return_exceptions=True)

    async def run(self) -> Dict[str, List[Dict[str, str]]]:
        fw = str(self.folder_wise_course).strip()
        if fw == "1":
            await self.crawl_folder_v2("-1", "", fw_flag=1)
            if not self.folders:
                await self.crawl_subject_topic_mode()
        elif fw == "0":
            await self.crawl_subject_topic_mode()
            if not self.folders:
                await self.crawl_folder_v2("-1", "", fw_flag=1)
        else:
            await self.crawl_folder_v2("-1", "", fw_flag=1)
            await self.crawl_subject_topic_mode()
        return dict(self.folders)


# ============================================================
# EXPORT GENERATORS (TXT + JSON + OFFLINE DARK HTML VIEWER)
# ============================================================
def build_exports(base_file: str, app_name: str, course_name: str, folders: Dict[str, List[Dict[str, str]]]) -> List[Tuple[str, str]]:
    created_files: List[Tuple[str, str]] = []
    safe_course = sanitize_filename(course_name, 70)

    txt_path = f"{base_file}.txt"
    with open(txt_path, "w", encoding="utf-8") as f:
        for folder_name, items in folders.items():
            f.write(f"\n# ===== {folder_name} ({len(items)}) =====\n")
            for idx, it in enumerate(items, 1):
                prefix = f"[{folder_name}] {idx:02d} - {it['title']}"
                f.write(f"{prefix} | {it['url']}\n")
    created_files.append((txt_path, f"{safe_course}.txt"))

    json_path = f"{base_file}.json"
    payload = {
        "app": app_name,
        "course": course_name,
        "exported_at": datetime.utcnow().isoformat(),
        "total_folders": len(folders),
        "folders": folders,
    }
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
    created_files.append((json_path, f"{safe_course}.json"))

    html_path = f"{base_file}.html"
    blocks = []
    for folder_name, items in folders.items():
        rows = []
        for idx, it in enumerate(items, 1):
            badge_cls = "vid" if it["type"] == "VIDEO" else ("pdf" if it["type"] == "PDF" else "img")
            t_esc = html.escape(it["title"])
            u_esc = html.escape(it["url"])
            rows.append(
                f'<div class="item" data-type="{it["type"]}" data-text="{t_esc.lower()} {html.escape(folder_name).lower()}">'
                f'<span class="badge {badge_cls}">{it["type"]}</span>'
                f'<a href="{u_esc}" target="_blank" rel="noopener">{idx:02d}. {t_esc}</a>'
                f'</div>'
            )
        blocks.append(
            f'<details open class="folder"><summary>📁 {html.escape(folder_name)} ({len(items)})</summary>'
            f'<div class="items">{"".join(rows)}</div></details>'
        )

    html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(course_name)}</title>
<style>
body{{margin:0;background:#0b1120;color:#f1f5f9;font-family:system-ui,-apple-system,sans-serif;padding:16px}}
.wrap{{max-width:960px;margin:0 auto}}
h1{{font-size:20px;color:#38bdf8;margin:0 0 4px}}
.meta{{color:#94a3b8;font-size:13px;margin-bottom:14px}}
.bar{{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:14px}}
input{{flex:1;min-width:200px;padding:9px 12px;border-radius:8px;border:1px solid #334155;background:#1e293b;color:#fff;font-size:14px}}
button{{padding:8px 12px;border-radius:8px;border:none;background:#334155;color:#fff;font-weight:600;cursor:pointer}}
button.active{{background:#0284c7}}
details.folder{{background:#111827;border:1px solid #1f2937;border-radius:10px;margin-bottom:10px;overflow:hidden}}
summary{{padding:11px 14px;background:#1e293b;font-weight:700;cursor:pointer;color:#7dd3fc}}
.item{{display:flex;align-items:center;gap:8px;padding:9px 14px;border-top:1px solid #1e293b}}
.item a{{color:#e2e8f0;text-decoration:none;word-break:break-word;font-size:14px}}
.item a:hover{{color:#38bdf8;text-decoration:underline}}
.badge{{font-size:10px;font-weight:800;padding:2px 7px;border-radius:99px;flex-shrink:0}}
.vid{{background:#065f46;color:#6ee7b7}}.pdf{{background:#7c2d12;color:#fdba74}}.img{{background:#1e3a8a;color:#93c5fd}}
</style>
</head>
<body><div class="wrap">
<h1>{html.escape(course_name)}</h1>
<div class="meta">App: {html.escape(app_name)} • Folders: {len(folders)}</div>
<div class="bar">
<input id="q" placeholder="Lecture ya folder search karein..." oninput="filterAll()">
<button class="active" onclick="setType('ALL',this)">All</button>
<button onclick="setType('VIDEO',this)">Videos</button>
<button onclick="setType('PDF',this)">PDFs</button>
</div>
{"".join(blocks)}
</div>
<script>
let curType='ALL';
function setType(t,btn){{curType=t;document.querySelectorAll('.bar button').forEach(b=>b.classList.remove('active'));btn.classList.add('active');filterAll();}}
function filterAll(){{
  const q=document.getElementById('q').value.trim().toLowerCase();
  document.querySelectorAll('.folder').forEach(f=>{{
    let vis=0;
    f.querySelectorAll('.item').forEach(it=>{{
      const ok=(curType==='ALL'||it.dataset.type===curType)&&(!q||it.dataset.text.includes(q));
      it.style.display=ok?'flex':'none';
      if(ok)vis++;
    }});
    f.style.display=vis?'block':'none';
  }});
}}
</script></body></html>"""

    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html_doc)
    created_files.append((html_path, f"{safe_course}.html"))

    return created_files


# ============================================================
# TELEGRAM BOT (100% NATIVE PYROGRAM — IN-MEMORY SESSION SAFE)
# ============================================================
bot = Client(
    "appx_super_bot",
    api_id=config.API_ID,
    api_hash=config.API_HASH,
    bot_token=config.BOT_TOKEN,
    in_memory=True,
)


async def safe_edit(msg: Message, text: str, reply_markup=None):
    try:
        await msg.edit_text(text, reply_markup=reply_markup)
    except MessageNotModified:
        pass
    except FloodWait as e:
        await asyncio.sleep(e.value + 1)
        try:
            await msg.edit_text(text, reply_markup=reply_markup)
        except Exception:
            pass
    except Exception:
        pass


async def wait_for_text(user_id: int, timeout: int = 120) -> Optional[Message]:
    loop = asyncio.get_running_loop()
    old_fut = PENDING_INPUTS.pop(user_id, None)
    if old_fut and not old_fut.done():
        old_fut.cancel()
    fut: asyncio.Future = loop.create_future()
    PENDING_INPUTS[user_id] = fut
    try:
        return await asyncio.wait_for(fut, timeout=timeout)
    except asyncio.TimeoutError:
        return None
    finally:
        if PENDING_INPUTS.get(user_id) is fut:
            PENDING_INPUTS.pop(user_id, None)


async def ask_user(chat_id: int, user_id: int, prompt_msg: Message, text: str, timeout: int = 120) -> Optional[str]:
    await safe_edit(prompt_msg, text)
    reply = await wait_for_text(user_id, timeout=timeout)
    if reply is None:
        await safe_edit(prompt_msg, "⏱️ Timeout! Dubara /start, /public ya /scanid bhejein.")
        return None
    val = (reply.text or "").strip()
    try:
        await reply.delete()
    except Exception:
        pass
    if val.lower() in ("/cancel", "cancel"):
        await safe_edit(prompt_msg, "❌ Operation cancel kar diya gaya.")
        return None
    return val


@bot.on_message(filters.command(["start", "help"]) & filters.private)
async def start_cmd(client: Client, message: Message):
    uid = message.from_user.id
    if not is_authorized(uid):
        await message.reply_text("🔒 Aap is bot ke authorized user nahi hain.")
        return

    sess = USER_SESSIONS.get(uid)
    auth_status = f"✅ Logged In (`{sess.get('app_name', 'Custom')}`)" if sess else "🔓 Public / No-Auth Mode"

    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("⚡ Appx Extract (All Categories / Public)", callback_data="appx_public")],
        [InlineKeyboardButton("🔐 Appx Extract (With Login / Token)", callback_data="appx_auth")],
        [InlineKeyboardButton("🔎 Auto Course ID Scanner (No VPN/Root)", callback_data="appx_scanid")],
        [InlineKeyboardButton("🎯 Direct Course ID / Share Link", callback_data="appx_direct_id")],
        [InlineKeyboardButton("🧹 Clear Saved Login Token", callback_data="clear_auth")],
    ])

    await message.reply_text(
        "**⚡ Appx / ClassX Super Extractor v2.3**\n"
        f"Status: {auth_status}\n\n"
        "• Commands: `/public` | `/login` | `/scanid` | `/id` | `/cancel`\n"
        "• **Auto Course ID Scanner (`/scanid`):** Server se direct `1-500` IDs scan karke saare hidden batches nikalta hai (bina VPN / Emulator / Root!)\n"
        "• **Smart Redirect Resolver:** Short share links follow karke Course ID nikalta hai\n"
        "• Exports: **TXT** (TG Hub), **JSON** (Colab), **Offline HTML**",
        reply_markup=kb,
    )


@bot.on_message(filters.command(["public", "login", "id", "scanid"]) & filters.private)
async def direct_cmd(client: Client, message: Message):
    uid = message.from_user.id
    if not is_authorized(uid):
        await message.reply_text("🔒 Aap is bot ke authorized user nahi hain.")
        return
    if uid in ACTIVE_JOBS and not ACTIVE_JOBS[uid].done():
        await message.reply_text("⚠️ Ek extraction pehle se chal raha hai! Rokne ke liye `/cancel` bhejein.")
        return
    cmd = message.command[0].lower()
    mode = "auth" if cmd == "login" else ("direct_id" if cmd == "id" else ("scanid" if cmd == "scanid" else "public"))
    task = asyncio.create_task(run_appx_flow(message, uid, mode))
    ACTIVE_JOBS[uid] = task


@bot.on_message(filters.command(["cancel"]) & filters.private)
async def cancel_cmd(client: Client, message: Message):
    uid = message.from_user.id
    fut = PENDING_INPUTS.pop(uid, None)
    if fut and not fut.done():
        fut.cancel()
    task = ACTIVE_JOBS.pop(uid, None)
    if task and not task.done():
        task.cancel()
        await message.reply_text("🛑 Running task rok diya gaya.")
    else:
        await message.reply_text("Koi active task nahi chal raha hai.")


@bot.on_callback_query(filters.regex("^clear_auth$"))
async def clear_auth_cb(client: Client, cq: CallbackQuery):
    uid = cq.from_user.id
    USER_SESSIONS.pop(uid, None)
    await cq.answer("Saved login token clear ho gaya!", show_alert=True)


@bot.on_callback_query(filters.regex("^appx_(public|auth|direct_id|scanid)$"))
async def appx_entry_cb(client: Client, cq: CallbackQuery):
    try:
        uid = cq.from_user.id
        if not is_authorized(uid):
            await cq.answer("Unauthorized user!", show_alert=True)
            return
        if uid in ACTIVE_JOBS and not ACTIVE_JOBS[uid].done():
            await cq.answer("Ek task pehle se chal raha hai! /cancel bhejein.", show_alert=True)
            return

        await cq.answer("Starting...")
        mode = cq.data.replace("appx_", "")
        task = asyncio.create_task(run_appx_flow(cq.message, uid, mode))
        ACTIVE_JOBS[uid] = task
    except Exception as e:
        logger.exception("Callback error:")
        try:
            await cq.answer(f"Error: {str(e)[:150]}", show_alert=True)
        except Exception:
            pass


@bot.on_message(
    filters.private & filters.text & ~filters.command(["start", "help", "cancel", "public", "login", "id", "scanid"]),
    group=1,
)
async def user_input_router(client: Client, message: Message):
    uid = message.from_user.id
    fut = PENDING_INPUTS.get(uid)
    if fut and not fut.done():
        fut.set_result(message)


async def select_appx_api(chat_id: int, user_id: int, status_msg: Message) -> Optional[Tuple[str, str]]:
    raw = await ask_user(
        chat_id,
        user_id,
        status_msg,
        "**Step 1 — Coaching App ka naam ya Appx API URL bhejein**\n"
        "Examples:\n"
        "• `Kalam`, `Parmar`, `Rojgar`, `Utkarsh`\n"
        "• Ya Appx API URL: `https://kalamacademyapi.classx.co.in`\n\n"
        "_(Yahan Course Share Link mat daalein — wo aage Step 3 / `/id` mein aayega)_",
    )
    if not raw:
        return None

    # Guard against accidentally pasting a non-API share link in Step 1
    if raw.startswith(("http://", "https://")):
        parsed = urllib.parse.urlparse(raw)
        host = (parsed.hostname or "").lower()
        if any(d in host for d in ("classx.co.in", "appx.co.in", "teachx.in", "akamai.net.in", "cloudfront.net")) or "api" in host:
            clean_api = f"{parsed.scheme}://{parsed.netloc}"
            return host, clean_api
        await safe_edit(
            status_msg,
            f"⚠️ Ye Appx API server URL nahi lag raha (`{host}`).\n"
            "Step 1 mein app ka **naam** (jaise `Kalam`) ya `...api.classx.co.in` URL bhejein.\n"
            "Dubara `/start` ya `/scanid` bhejein.",
        )
        return None

    if any(d in raw.lower() for d in (".classx.co.in", ".appx.co.in", ".teachx.in", ".akamai.net.in")):
        clean_api = f"https://{raw.strip().rstrip('/')}"
        host = urllib.parse.urlparse(clean_api).hostname or clean_api
        return host, clean_api

    matches = search_appx_apis(raw)
    if not matches:
        await safe_edit(
            status_msg,
            f"❌ `{raw}` naam se `appxapis.json` mein koi app nahi mila.\n"
            "Kripya direct Appx API URL (`https://...api.classx.co.in`) bhej kar dubara try karein.",
        )
        return None

    if len(matches) == 1:
        chosen = matches[0]
        return chosen["name"], chosen["api"]

    lines = [f"`{i}.` **{m['name']}** — `{m['api']}`" for i, m in enumerate(matches, 1)]
    pick = await ask_user(
        chat_id,
        user_id,
        status_msg,
        f"**Matching Apps ({len(matches)}):**\n\n" + "\n".join(lines) + "\n\nIndex number bhejein (e.g. `1`):",
    )
    if not pick:
        return None
    if not pick.isdigit() or not (1 <= int(pick) <= len(matches)):
        await safe_edit(status_msg, "❌ Galat index number. Dubara /start ya /public bhejein.")
        return None

    chosen = matches[int(pick) - 1]
    return chosen["name"], chosen["api"]


async def perform_appx_login(
    session: aiohttp.ClientSession,
    sem: asyncio.Semaphore,
    api: str,
    chat_id: int,
    user_id: int,
    status_msg: Message,
) -> Tuple[str, str]:
    creds = await ask_user(
        chat_id,
        user_id,
        status_msg,
        "**Step 2 — Appx Login Details bhejein (koi bhi 1 format):**\n\n"
        "1️⃣ **Email/Phone + Password:** `9876543210*yourpassword`\n"
        "2️⃣ **OTP Login:** sirf 10-digit Phone number `9876543210`\n"
        "3️⃣ **Direct Token:** `JWT_TOKEN*USER_ID` (ya sirf `JWT_TOKEN`)\n"
        "4️⃣ **Skip Login:** `skip` likhein (No-Auth mode)",
    )
    if not creds or creds.lower() == "skip":
        return "", ""

    base_headers = make_headers(mode="android")

    if creds.count(".") == 2 and len(creds) > 80:
        parts = creds.split("*", 1)
        tok = parts[0].strip()
        uid = parts[1].strip() if len(parts) > 1 else "0"
        return tok, uid

    if "*" in creds:
        email_or_phone, password = [x.strip() for x in creds.split("*", 1)]
        payload = {"email": email_or_phone, "password": password}
        res = await appx_request(session, sem, f"{api}/post/userLogin", base_headers, method="POST", data=payload)
        data = (res or {}).get("data") or {}
        tok = data.get("token", "")
        uid = str(data.get("userid", data.get("user_id", "")))
        if tok:
            return tok, uid
        await safe_edit(
            status_msg,
            f"⚠️ Password login fail: `{(res or {}).get('message', 'Invalid credentials')}`\n"
            "No-Auth mode se try kiya ja raha hai...",
        )
        await asyncio.sleep(2)
        return "", ""

    if creds.isdigit() and len(creds) == 10:
        await appx_request(session, sem, f"{api}/get/sendotp?phone={creds}", base_headers)
        otp = await ask_user(chat_id, user_id, status_msg, f"📲 `{creds}` par aaya hua **OTP** bhejein:")
        if not otp:
            return "", ""
        res = await appx_request(
            session,
            sem,
            f"{api}/get/otpverify?useremail={creds}&otp={otp}&device_id=WebBrowser17267591437616l&mydeviceid=&mydeviceid2=",
            base_headers,
        )
        data = (res or {}).get("user") or (res or {}).get("data") or {}
        tok = data.get("token", "")
        uid = str(data.get("userid", data.get("user_id", "")))
        if tok:
            return tok, uid
        await safe_edit(status_msg, "⚠️ OTP verify fail hua. No-Auth mode se try kiya ja raha hai...")
        await asyncio.sleep(2)
        return "", ""

    return "", ""


# ============================================================
# UPGRADED v2.3 COURSE CATALOG + PAGINATION + ID SCANNER
# ============================================================
def _merge_courses_from_response(res: Any, courses_map: Dict[str, Dict[str, Any]], cat_tag: str = ""):
    if not isinstance(res, dict):
        return
    raw_list = res.get("data")
    if isinstance(raw_list, dict):
        for k in ("courses", "course_list", "courselist", "items", "list"):
            if isinstance(raw_list.get(k), list):
                raw_list = raw_list[k]
                break
        else:
            # Single course dict (like from course_by_id)
            if raw_list.get("course_name") or raw_list.get("name"):
                raw_list = [raw_list]
    if not isinstance(raw_list, list):
        return

    for c in raw_list:
        if not isinstance(c, dict):
            continue
        if "coursedt" in c and isinstance(c["coursedt"], list) and c["coursedt"]:
            c = c["coursedt"][0]
        cid = str(c.get("id") or c.get("course_id") or "").strip()
        cname = clean_title(c.get("course_name") or c.get("name") or c.get("title"), "")
        if cid and cname and cid not in courses_map:
            courses_map[cid] = {
                "id": cid,
                "course_name": cname,
                "price": c.get("price", c.get("mrp", "0")),
                "folder_wise_course": c.get("folder_wise_course", ""),
                "category": cat_tag or str(c.get("exam_name", "") or ""),
            }


async def fetch_all_courses(
    session: aiohttp.ClientSession,
    sem: asyncio.Semaphore,
    api: str,
    token: str,
    uid_str: str,
) -> Tuple[List[Dict[str, Any]], int, str]:
    """Fetches default + paginated lists + discovers ALL exam categories (name & id)."""
    courses_map: Dict[str, Dict[str, Any]] = {}
    hdr_android = make_headers(token, uid_str, mode="android")
    hdr_web = make_headers(token, uid_str, mode="web")
    diag_status = ""

    base_endpoints = [
        (f"{api}/get/courselist?start=-1", hdr_android),
        (f"{api}/get/courselist?start=0", hdr_android),
        (f"{api}/get/courselistnewv2?start=-1", hdr_android),
        (f"{api}/get/courselistnewv2?start=-1", hdr_web),
        (f"{api}/get/courselistnewv2?start=0", hdr_android),
        (f"{api}/get/coursesbycat?start=-1", hdr_web),
        (f"{api}/get/get_all_courses?start=-1", hdr_web),
        (f"{api}/get/all_courses?start=-1", hdr_web),
    ]
    if token and uid_str:
        base_endpoints.insert(0, (f"{api}/get/mycourseweb?userid={uid_str}", hdr_web))
        base_endpoints.insert(1, (f"{api}/get/mycoursev2?userid={uid_str}", hdr_android))
        base_endpoints.insert(2, (f"{api}/get/get_all_purchases?userid={uid_str}&item_type=10", hdr_web))

    cat_endpoints = [
        (f"{api}/get/get_all_exams", hdr_android),
        (f"{api}/get/get_all_exams", hdr_web),
        (f"{api}/get/exam_categories", hdr_android),
        (f"{api}/get/get_exam_list", hdr_android),
        (f"{api}/get/all_categories", hdr_web),
    ]

    base_res, cat_res = await asyncio.gather(
        asyncio.gather(*(appx_request(session, sem, u, h) for u, h in base_endpoints), return_exceptions=True),
        asyncio.gather(*(appx_request(session, sem, u, h) for u, h in cat_endpoints), return_exceptions=True),
    )

    for res in base_res:
        if isinstance(res, dict) and not diag_status:
            diag_status = f"HTTP {res.get('_http_status', '?')} / status={res.get('status', '?')}"
        _merge_courses_from_response(res, courses_map)

    cat_entries: List[Tuple[str, str]] = []  # (cat_name, cat_id)
    seen_cats: Set[str] = set()
    for cres in cat_res:
        if not isinstance(cres, dict):
            continue
        cdata = cres.get("data")
        if not isinstance(cdata, list):
            continue
        for item in cdata:
            cname, cid = "", ""
            if isinstance(item, str):
                cname = item.strip()
            elif isinstance(item, dict):
                cname = str(
                    item.get("exam_name")
                    or item.get("category_name")
                    or item.get("name")
                    or item.get("exam_category")
                    or item.get("title")
                    or ""
                ).strip()
                cid = str(item.get("id") or item.get("exam_id") or item.get("cat_id") or "").strip()
            key = f"{cname.lower()}|{cid}"
            if (cname or cid) and key not in seen_cats:
                seen_cats.add(key)
                cat_entries.append((cname, cid))

    cat_tasks = []
    for cname, cid in cat_entries[:35]:
        if cname:
            enc = urllib.parse.quote(cname)
            cat_tasks.append((cname, appx_request(session, sem, f"{api}/get/courselistnewv2?exam_name={enc}&start=-1", hdr_android)))
            cat_tasks.append((cname, appx_request(session, sem, f"{api}/get/coursesbycat?exam_name={enc}&start=-1", hdr_web)))
            cat_tasks.append((cname, appx_request(session, sem, f"{api}/get/courselist?exam_name={enc}&start=-1", hdr_android)))
        if cid:
            cat_tasks.append((cname or cid, appx_request(session, sem, f"{api}/get/coursesbycat?exam_id={cid}&start=-1", hdr_web)))
            cat_tasks.append((cname or cid, appx_request(session, sem, f"{api}/get/get_all_course_by_category?cat_id={cid}&start=-1", hdr_web)))

    if cat_tasks:
        cat_results = await asyncio.gather(*(t for _, t in cat_tasks), return_exceptions=True)
        for (cname, _), res in zip(cat_tasks, cat_results):
            _merge_courses_from_response(res, courses_map, cat_tag=cname)

    return list(courses_map.values()), len(cat_entries), diag_status


async def search_courses_live(
    session: aiohttp.ClientSession,
    sem: asyncio.Semaphore,
    api: str,
    token: str,
    uid_str: str,
    keyword: str,
) -> List[Dict[str, Any]]:
    courses_map: Dict[str, Dict[str, Any]] = {}
    hdr_android = make_headers(token, uid_str, mode="android")
    hdr_web = make_headers(token, uid_str, mode="web")
    enc = urllib.parse.quote(keyword.strip())

    search_urls = [
        (f"{api}/get/search?search_term={enc}", hdr_web),
        (f"{api}/get/search?search_term={enc}", hdr_android),
        (f"{api}/get/courselistnewv2?search={enc}&start=-1", hdr_android),
        (f"{api}/get/courselistnewv2?exam_name={enc}&start=-1", hdr_android),
        (f"{api}/get/coursesbycat?exam_name={enc}&start=-1", hdr_web),
    ]
    responses = await asyncio.gather(
        *(appx_request(session, sem, u, h) for u, h in search_urls),
        return_exceptions=True,
    )
    for res in responses:
        _merge_courses_from_response(res, courses_map)
    return list(courses_map.values())


async def fetch_course_meta_by_id(
    session: aiohttp.ClientSession,
    sem: asyncio.Semaphore,
    api: str,
    course_id: str,
    token: str,
    uid_str: str,
    fast_scan: bool = False,
) -> Optional[Dict[str, Any]]:
    hdr_web = make_headers(token, uid_str, mode="web")
    hdr_and = make_headers(token, uid_str, mode="android")
    endpoints = (
        [(f"{api}/get/course_by_id?id={course_id}", hdr_web)]
        if fast_scan
        else [
            (f"{api}/get/course_by_id?id={course_id}", hdr_web),
            (f"{api}/get/course_by_id?id={course_id}", hdr_and),
            (f"{api}/get/coursedetails?course_id={course_id}", hdr_web),
            (f"{api}/get/course_details_by_id?course_id={course_id}", hdr_web),
        ]
    )
    for url, hdr in endpoints:
        res = await appx_request(session, sem, url, hdr, retries=1 if fast_scan else 2)
        data = (res or {}).get("data")
        if isinstance(data, list) and data:
            data = data[0]
        if isinstance(data, dict) and (data.get("course_name") or data.get("name")):
            return {
                "id": str(course_id),
                "course_name": clean_title(data.get("course_name") or data.get("name"), f"Course_{course_id}"),
                "price": data.get("price", data.get("mrp", "0")),
                "folder_wise_course": data.get("folder_wise_course", ""),
            }
    return None


async def scan_course_id_range(
    session: aiohttp.ClientSession,
    api: str,
    start_id: int,
    end_id: int,
    token: str,
    uid_str: str,
    progress_cb=None,
) -> List[Dict[str, Any]]:
    """
    Scans sequential numeric Course IDs directly against the Appx API server (Zero VPN / Emulator / Root!).
    Checks endpoint availability on first probe, then scans range in parallel chunks.
    """
    scan_sem = asyncio.Semaphore(min(25, max(10, config.MAX_CONCURRENCY)))
    found: List[Dict[str, Any]] = []
    total = max(1, end_id - start_id + 1)
    done = 0
    chunk_size = 50
    last_ping = 0.0

    for chunk_start in range(start_id, end_id + 1, chunk_size):
        chunk_end = min(end_id, chunk_start + chunk_size - 1)
        tasks = [
            fetch_course_meta_by_id(session, scan_sem, api, str(cid), token, uid_str, fast_scan=True)
            for cid in range(chunk_start, chunk_end + 1)
        ]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        for res in results:
            if isinstance(res, dict) and res.get("id"):
                found.append(res)
        done += (chunk_end - chunk_start + 1)

        now = time.time()
        if progress_cb and (now - last_ping >= 2.5 or done >= total):
            last_ping = now
            await progress_cb(done, total, len(found))

    found.sort(key=lambda x: int(x["id"]) if str(x["id"]).isdigit() else 0)
    return found


async def run_appx_flow(message: Message, user_id: int, mode: str = "public"):
    """mode: 'public' | 'auth' | 'direct_id' | 'scanid'"""
    chat_id = message.chat.id
    status_msg = await bot.send_message(chat_id, "⏳ Appx Super Engine v2.3 start ho raha hai...")
    sem = asyncio.Semaphore(config.MAX_CONCURRENCY)
    timeout = aiohttp.ClientTimeout(total=config.REQUEST_TIMEOUT)
    connector = aiohttp.TCPConnector(limit=60, ssl=False)

    created_files: List[Tuple[str, str]] = []
    try:
        async with aiohttp.ClientSession(connector=connector, timeout=timeout) as session:
            # 1. Select App / API
            app_choice = await select_appx_api(chat_id, user_id, status_msg)
            if not app_choice:
                return
            app_name, api = app_choice

            # 2. Optional Auth (used automatically if saved, or prompted in 'auth' mode)
            token, app_uid = "", ""
            saved = USER_SESSIONS.get(user_id)
            if mode == "auth":
                if saved and saved.get("api") == api and saved.get("token"):
                    use_saved = await ask_user(
                        chat_id,
                        user_id,
                        status_msg,
                        f"🔑 `{app_name}` ka saved token mila. Use karein?\n`yes` ya `no` likhein:",
                    )
                    if use_saved and use_saved.lower().startswith("y"):
                        token, app_uid = saved["token"], saved["userid"]
                if not token:
                    token, app_uid = await perform_appx_login(session, sem, api, chat_id, user_id, status_msg)
                    if token:
                        USER_SESSIONS[user_id] = {"api": api, "app_name": app_name, "token": token, "userid": app_uid}
            elif saved and saved.get("api") == api and saved.get("token"):
                token, app_uid = saved["token"], saved["userid"]

            selected: Optional[Dict[str, Any]] = None

            # 3A. Auto Course ID Scanner Mode (/scanid)
            if mode == "scanid":
                rng_txt = await ask_user(
                    chat_id,
                    user_id,
                    status_msg,
                    f"**🔎 Auto Course ID Scanner — {app_name}**\n"
                    f"API: `{api}`\n\n"
                    "Bina VPN / Emulator / Root ke server se saare hidden Course IDs scan honge.\n"
                    "Range bhejein (max 1000 IDs per scan):\n"
                    "• Example: `1-500` ya `501-1000` ya `1-300`",
                )
                if not rng_txt:
                    return
                m = re.match(r"^\s*(\d+)\s*[-:\s]+\s*(\d+)\s*$", rng_txt)
                if not m:
                    await safe_edit(status_msg, "❌ Galat range format! Example: `1-500`. Dubara `/scanid` bhejein.")
                    return
                s_id, e_id = int(m.group(1)), int(m.group(2))
                if s_id > e_id:
                    s_id, e_id = e_id, s_id
                if (e_id - s_id) > 1000:
                    e_id = s_id + 1000

                async def on_scan_prog(done: int, total: int, hits: int):
                    await safe_edit(
                        status_msg,
                        f"🔎 **Scanning `{app_name}` IDs `{s_id}-{e_id}`**\n"
                        f"• Checked: `{done}/{total}` | ✅ Active Courses Found: `{hits}`\n\n"
                        "_(Rokne ke liye `/cancel` bhejein)_",
                    )

                found_courses = await scan_course_id_range(session, api, s_id, e_id, token, app_uid, on_scan_prog)
                if not found_courses:
                    await safe_edit(
                        status_msg,
                        f"❌ `{app_name}` (`{api}`) par ID `{s_id}-{e_id}` mein koi course metadata nahi mila.\n\n"
                        "Iska matlab in 2 mein se ek hai:\n"
                        "1. Is app ka `course_by_id` endpoint login token maangta hai (`/login` karke try karein).\n"
                        "2. Ya app ka live API URL `appxapis.json` wale purane URL se badal chuka hai.",
                    )
                    return

                # Send discovered courses list & let user immediately pick one to extract!
                scan_file = f"scan_{user_id}_{int(time.time())}.txt"
                with open(scan_file, "w", encoding="utf-8") as f:
                    for i, c in enumerate(found_courses, 1):
                        f.write(f"{i}. [ID:{c['id']}] {c['course_name']} (Rs.{c['price']})\n")
                with open(scan_file, "rb") as f:
                    await bot.send_document(
                        chat_id,
                        document=f,
                        file_name=f"{sanitize_filename(app_name)}_IDs_{s_id}_{e_id}.txt",
                        caption=f"✅ **{app_name}** — Range `{s_id}-{e_id}` mein **{len(found_courses)}** courses mile!",
                    )
                os.remove(scan_file)

                pick_id = await ask_user(
                    chat_id,
                    user_id,
                    status_msg,
                    f"✅ **{len(found_courses)} courses mil gaye!**\n\n"
                    "Upar `.txt` file se jis batch ko extract karna ho uska **Course ID** (`id:452`) ya **list index** (`1`) bhejein\n"
                    "_(Ya band karne ke liye `/cancel` bhejein)_:",
                )
                if not pick_id:
                    return
                dcid = parse_direct_course_id(pick_id)
                if dcid:
                    selected = next((c for c in found_courses if c["id"] == dcid), None) or (
                        await fetch_course_meta_by_id(session, sem, api, dcid, token, app_uid)
                        or {"id": dcid, "course_name": f"Course_{dcid}", "folder_wise_course": ""}
                    )
                elif pick_id.isdigit():
                    num = int(pick_id)
                    if 1 <= num <= len(found_courses):
                        selected = found_courses[num - 1]
                    else:
                        selected = await fetch_course_meta_by_id(session, sem, api, pick_id, token, app_uid) or {
                            "id": pick_id, "course_name": f"Course_{pick_id}", "folder_wise_course": ""
                        }
                else:
                    await safe_edit(status_msg, "❌ Valid index ya `id:XXXX` bhejein.")
                    return

            # 3B. Direct Course ID / Share Link Mode (/id)
            elif mode == "direct_id":
                raw_id = await ask_user(
                    chat_id,
                    user_id,
                    status_msg,
                    f"**🎯 Direct Course ID / Share Link — {app_name}**\n\n"
                    "Course ka **ID number** (e.g. `452`) ya app ka **Share Link** paste karein:",
                )
                if not raw_id:
                    return
                await safe_edit(status_msg, "🔎 Link / Course ID resolve ho raha hai...")
                cid, note = await resolve_course_id_smart(session, raw_id)
                if not cid:
                    await safe_edit(
                        status_msg,
                        f"❌ {note}\n\n"
                        "Tip: Agar share link mein ID nahi mil rahi to **`/scanid`** chalakar bina VPN/Root ke saare Course IDs nikal lein.",
                    )
                    return
                await safe_edit(status_msg, f"🎯 Course ID `{cid}` mila ({note}). Details fetch ho rahi hain...")
                selected = await fetch_course_meta_by_id(session, sem, api, cid, token, app_uid) or {
                    "id": cid, "course_name": f"Course_{cid}", "folder_wise_course": ""
                }

            # 3C. Normal All-Categories + Live Search Mode (/public or /login)
            else:
                await safe_edit(status_msg, f"🔎 **{app_name}** (`{api}`) ki saari categories aur courses scan ho rahe hain...")
                courses, cat_count, diag_status = await fetch_all_courses(session, sem, api, token, app_uid)

                if not courses:
                    raw_fallback = await ask_user(
                        chat_id,
                        user_id,
                        status_msg,
                        f"⚠️ **{app_name}** par public catalog khali aaya (`{diag_status or 'No JSON'}`).\n\n"
                        "Aap niche se koi bhi ek bhej sakte hain:\n"
                        "• **Search Keyword** (e.g. `2nd grade`, `RAS`, `REET`)\n"
                        "• **Direct Course ID / Share Link** (e.g. `id:452`)\n"
                        "• Ya `/scanid` se ID range (`1-500`) scan karein, ya `/login` try karein.",
                    )
                    if not raw_fallback:
                        return
                    choice_str = raw_fallback
                else:
                    if len(courses) > 35:
                        list_txt_file = f"courses_{user_id}_{int(time.time())}.txt"
                        with open(list_txt_file, "w", encoding="utf-8") as f:
                            for i, c in enumerate(courses, 1):
                                cat_lbl = f" [{c['category']}]" if c.get("category") else ""
                                f.write(f"{i}. [ID:{c['id']}]{cat_lbl} {c['course_name']} (Rs.{c['price']})\n")
                        with open(list_txt_file, "rb") as f:
                            await bot.send_document(
                                chat_id,
                                document=f,
                                file_name=f"{sanitize_filename(app_name)}_courses.txt",
                                caption=f"📋 **{app_name}** — Total **{len(courses)}** courses mile ({cat_count} categories).",
                            )
                        os.remove(list_txt_file)
                        course_prompt = (
                            f"**Step 3 — {app_name} ({len(courses)} courses):**\n\n"
                            "• Index number bhejein (e.g. `1`)\n"
                            "• Ya **Search Keyword** bhejein (e.g. `2nd grade`, `RAS`)\n"
                            "• Ya **Direct Course ID / Share Link** (`id:452`)"
                        )
                    else:
                        preview = "\n".join(
                            f"`{i}.` `[ID:{c['id']}]` {c['course_name']} — ₹{c['price']}" for i, c in enumerate(courses, 1)
                        )
                        extra_tip = (
                            "\n\n💡 _Sirf kuch hi courses dikhe? `/scanid` chalakar poore server ke IDs (`1-500`) bina VPN/Root ke scan kar sakte ho!_"
                            if len(courses) <= 5
                            else ""
                        )
                        course_prompt = (
                            f"**Step 3 — {app_name} Courses ({len(courses)} | {cat_count} categories):**\n\n"
                            f"{preview}{extra_tip}\n\n"
                            "• Index number bhejein (`1`)\n"
                            "• Ya **Live Search Keyword** likhein (e.g. `2nd grade`, `RAS`)\n"
                            "• Ya **Direct Course ID / Share Link** (`id:452`)"
                        )

                    choice_str = await ask_user(chat_id, user_id, status_msg, course_prompt)
                    if not choice_str:
                        return

                # Check if user pasted a Direct ID or Share Link
                if parse_direct_course_id(choice_str) or choice_str.startswith(("http://", "https://")):
                    cid, note = await resolve_course_id_smart(session, choice_str)
                    if not cid:
                        await safe_edit(status_msg, f"❌ {note}")
                        return
                    await safe_edit(status_msg, f"🎯 Course ID `{cid}` ({note}) check ho raha hai...")
                    selected = await fetch_course_meta_by_id(session, sem, api, cid, token, app_uid) or {
                        "id": cid, "course_name": f"Course_{cid}", "folder_wise_course": ""
                    }
                elif choice_str.isdigit() and courses:
                    idx = int(choice_str)
                    if not (1 <= idx <= len(courses)):
                        await safe_edit(
                            status_msg,
                            f"❌ Index `1` se `{len(courses)}` ke beech hona chahiye (Direct ID ke liye `id:{choice_str}` likhein).",
                        )
                        return
                    selected = courses[idx - 1]
                else:
                    kw = choice_str.strip()
                    await safe_edit(status_msg, f"🔎 **{app_name}** server par `{kw}` live search ho raha hai...")
                    live_hits = await search_courses_live(session, sem, api, token, app_uid, kw)
                    local_hits = [c for c in courses if kw.lower() in c["course_name"].lower()]

                    merged_map: Dict[str, Dict[str, Any]] = {}
                    for c in live_hits + local_hits:
                        merged_map[c["id"]] = c
                    filtered = list(merged_map.values())

                    if not filtered:
                        await safe_edit(
                            status_msg,
                            f"❌ `{kw}` se server search par koi batch nahi mila.\n"
                            "Tip: **`/scanid`** se `1-500` scan karke direct Course ID nikal lein.",
                        )
                        return

                    if len(filtered) > 35:
                        list_txt_file = f"search_{user_id}_{int(time.time())}.txt"
                        with open(list_txt_file, "w", encoding="utf-8") as f:
                            for i, c in enumerate(filtered, 1):
                                f.write(f"{i}. [ID:{c['id']}] {c['course_name']} (Rs.{c['price']})\n")
                        with open(list_txt_file, "rb") as f:
                            await bot.send_document(
                                chat_id,
                                document=f,
                                file_name=f"{sanitize_filename(app_name)}_search.txt",
                                caption=f"🔎 `{kw}` — **{len(filtered)}** matching batches mile.",
                            )
                        os.remove(list_txt_file)
                        pick_prompt = f"Upar file se index number (1 se {len(filtered)}) ya `id:XXXX` bhejein:"
                    else:
                        preview = "\n".join(
                            f"`{i}.` `[ID:{c['id']}]` {c['course_name']} — ₹{c['price']}" for i, c in enumerate(filtered, 1)
                        )
                        pick_prompt = f"**Search Results for `{kw}` ({len(filtered)}):**\n\n{preview}\n\nAb index number bhejein:"

                    pick2 = await ask_user(chat_id, user_id, status_msg, pick_prompt)
                    if not pick2:
                        return
                    dcid2 = parse_direct_course_id(pick2)
                    if dcid2:
                        selected = await fetch_course_meta_by_id(session, sem, api, dcid2, token, app_uid) or {
                            "id": dcid2, "course_name": f"Course_{dcid2}", "folder_wise_course": ""
                        }
                    elif pick2.isdigit() and 1 <= int(pick2) <= len(filtered):
                        selected = filtered[int(pick2) - 1]
                    else:
                        await safe_edit(status_msg, "❌ Galat selection. Dubara /public ya /scanid bhejein.")
                        return

            if not selected:
                return

            batch_id = selected["id"]
            batch_name = selected["course_name"]
            fw_course = selected.get("folder_wise_course", "")

            # 4. Run Folder-Wise Extraction
            start_ts = time.time()
            await safe_edit(
                status_msg,
                f"🚀 **Extracting:** `{batch_name}` (`ID:{batch_id}`)\nApp: `{app_name}`\nFolders aur videos scan ho rahe hain...",
            )

            async def on_progress(stage: str, st: Dict[str, int]):
                elapsed = int(time.time() - start_ts)
                await safe_edit(
                    status_msg,
                    f"🚀 **Extracting:** `{batch_name}`\n"
                    f"• Stage: **{stage}** ({elapsed}s)\n"
                    f"• 📁 Folders: `{st['folders']}` | 🎬 Videos: `{st['videos']}`\n"
                    f"• 📄 PDFs: `{st['pdfs']}` | ⚠️ Locked/Empty: `{st['failed']}`\n\n"
                    "_(Rokne ke liye `/cancel` bhejein)_",
                )

            extract_headers = make_headers(token, app_uid, mode="web")
            extractor = AppxCourseExtractor(
                session=session,
                api=api,
                course_id=batch_id,
                course_name=batch_name,
                headers=extract_headers,
                folder_wise_course=fw_course,
                progress_cb=on_progress,
            )

            folders = await extractor.run()
            elapsed = time.time() - start_ts

            total_items = sum(len(v) for v in folders.values())
            if total_items == 0:
                diag_line = f"\n• Server Response: `{extractor.last_http_note}`" if extractor.last_http_note else ""
                await safe_edit(
                    status_msg,
                    f"🔒 **0 links extracted** for `{batch_name}` (`ID:{batch_id}`).\n"
                    f"• Folders scanned: `{extractor.stats['folders']}`\n"
                    f"• Locked/Server-blocked items: `{extractor.stats['failed']}`{diag_line}\n\n"
                    "Is batch par public bina-purchase access band hai — `/login` mode mein enrolled account se try karein.",
                )
                return

            base_file = f"out_{user_id}_{int(time.time())}"
            created_files = build_exports(base_file, app_name, batch_name, folders)

            mins, secs = divmod(int(elapsed), 60)
            time_str = f"{mins}m {secs}s" if mins else f"{elapsed:.1f}s"
            summary_caption = (
                f"✅ **Extraction Complete!**\n"
                f"• **App:** `{app_name}`\n"
                f"• **Course:** `{batch_name}` (`ID:{batch_id}`)\n"
                f"• 📁 Folders: `{len(folders)}` | 🎬 Videos: `{extractor.stats['videos']}` | 📄 PDFs: `{extractor.stats['pdfs']}`\n"
                f"• ⚠️ Locked/Skipped: `{extractor.stats['failed']}` | ⏱️ Time: `{time_str}`"
            )

            await safe_edit(status_msg, "📤 Clean TXT, Folder-Wise JSON aur HTML Viewer bheja ja raha hai...")
            for file_path, send_name in created_files:
                with open(file_path, "rb") as f:
                    await bot.send_document(
                        chat_id,
                        document=f,
                        file_name=send_name,
                        caption=summary_caption if send_name.endswith(".txt") else f"📦 `{send_name}`",
                    )

            try:
                await status_msg.delete()
            except Exception:
                pass

    except asyncio.CancelledError:
        await safe_edit(status_msg, "🛑 Task cancel ho gaya.")
    except Exception as e:
        logger.exception("Extraction flow error:")
        await safe_edit(status_msg, f"❌ Error: `{str(e)[:400]}`")
    finally:
        ACTIVE_JOBS.pop(user_id, None)
        PENDING_INPUTS.pop(user_id, None)
        for file_path, _ in created_files:
            try:
                if os.path.exists(file_path):
                    os.remove(file_path)
            except OSError:
                pass


# ============================================================
# MAIN ENTRYPOINT
# ============================================================
async def run_bot():
    threading.Thread(target=start_web_server, daemon=True).start()
    await bot.start()
    me = await bot.get_me()
    logger.info(f"Appx Super Bot v2.3 online as @{me.username} (ID: {me.id})")
    if config.APP_URL:
        asyncio.create_task(self_ping_loop())
    await asyncio.Event().wait()


if __name__ == "__main__":
    try:
        MAIN_LOOP.run_until_complete(run_bot())
    except KeyboardInterrupt:
        logger.info("Bot stopped by user.")
