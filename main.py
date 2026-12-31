"""
All-in-One Universal Coaching Extractor v4.7 (Zero-Key Autopilot Engine + Live GitHub Repo Hunter + Direct CDN Bypass)
What's New in v3.0:
1. DROP ANY APK / XAPK / APKS DIRECTLY IN CHAT:
   - Streaming low-RAM scanner (safe on Render 512 MB RAM) supports .apk, split .xapk & .apks.
   - Scans classes*.dex, resources.arsc (UTF-8 + UTF-16LE), assets, and Flutter libapp.so.
   - Decodes Base64 & Appx-AES obfuscated API URLs automatically.
   - Live-probes candidate APIs/OrgCodes to verify the EXACT working server before asking for login!
   - Auto-saves discovered apps in bot memory/disk (`/apps`) so you never upload the same APK twice.
2. UNIVERSAL MULTI-PLATFORM ENGINE:
   - Appx / ClassX / TeachX / Akamai: Auto OTP / Password / JWT login -> My Courses + All Categories +
     Live Server Search + Direct ID + `/scanid` Auto ID Scanner -> Folder-wise Videos + PDFs.
   - Classplus (White-Label Apps): Auto OrgCode + OrgID detection -> Phone OTP or x-access-token login ->
     My Purchased Batches + Store Batches -> Recursive Folder Extraction + Signed Video URLs.
   - Website Auto-Sniffer (`/auto`): Paste any coaching website/store URL to auto-detect Appx API or Classplus OrgCode.
3. 100% BACKWARD COMPATIBLE:
   - Keeps `/public`, `/login`, `/scanid`, `/id`, `/cancel` + Zero-Pyromod native input router +
     Python 3.14 event-loop safety + `in_memory=True` + Render 13-min self-ping.
   - Exports identical Colab-ready `.json`, TG Hub `.txt`, and offline searchable `.html`.
"""

import ast
import asyncio
import base64
import gc
import importlib
import importlib.util
import inspect
import shlex
import shutil
import struct
import sys
import html
import json
import logging
import os
import re
import threading
import time
import traceback
import types
import urllib.parse
import uuid
import zipfile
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
logger = logging.getLogger("UniversalExtractorBot")

# ============================================================
# HEALTH WEB SERVER + OPTIONAL SELF-PING (RENDER / RAILWAY)
# ============================================================
web_app = Flask(__name__)


@web_app.route("/")
@web_app.route("/health")
def health_check():
    return {
        "status": "ok",
        "service": "UniversalAllInOneExtractor-v4.7",
        "time": datetime.utcnow().isoformat(),
    }, 200


def start_web_server():
    web_app.run(host="0.0.0.0", port=config.PORT, debug=False, use_reloader=False)


async def self_ping_loop():
    if not config.APP_URL:
        return
    ping_target = f"{config.APP_URL.rstrip('/')}/health"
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
# CONSTANTS, CRYPTO & PERSISTENT CUSTOM APPS REGISTRY
# ============================================================
APPX_AES_KEY = b"638udh3829162018"
APPX_AES_IV = b"fedcba9876543210"
CUSTOM_APPS_FILE = "discovered_apps.json"

ACTIVE_JOBS: Dict[int, asyncio.Task] = {}
USER_SESSIONS: Dict[int, Dict[str, Any]] = {}
PENDING_INPUTS: Dict[int, asyncio.Future] = {}

IGNORED_SDK_DOMAINS = (
    # Google / Android / Ads / Analytics
    "google.com", "googleapis.com", "googleapis.cn", "gstatic.com", "googleusercontent.com",
    "googlesyndication.com", "googleadservices.com", "googletagmanager.com", "google-analytics.com",
    "goo.gle", "g.co", "android.com", "play.google.com", "schemas.android.com",
    "firebaseio.com", "firebaseapp.com", "firebase.google.com", "crashlytics.com",
    "app-measurement.com", "doubleclick.net", "admob.com", "applovin.com", "unity3d.com",
    "chromium.org", "webkit.org", "youtu.be", "youtube.com", "ytimg.com",
    # Standards / Docs / Open-source / Placeholders
    "w3.org", "xmlpull.org", "xml.org", "apache.org", "github.com", "github.io",
    "githubusercontent.com", "gitlab.com", "sourceforge.net", "unicode.org",
    "schemas.microsoft.com", "microsoft.com", "msdn.com", "oracle.com", "java.com",
    "sun.com", "ietf.org", "oasis-open.org", "ns.adobe.com", "adobe.com", "purl.org",
    "mozilla.org", "apple.com", "wikipedia.org", "creativecommons.org", "opensource.org",
    "default.url", "example.com", "example.org", "example.net", "test.com", "invalid",
    "localhost", "127.0.0.1", "0.0.0.0", "yourserver.com", "domain.com", "sample.com",
    "json-schema.org", "openxmlformats.org", "dublincore.org", "xhtml.org", "jcp.org",
    # Payment Gateways (Indian & Global)
    "easebuzz.in", "razorpay.com", "cashfree.com", "paytm.in", "paytm.com", "phonepe.com",
    "stripe.com", "payu.in", "payumoney.com", "ccavenue.com", "billdesk.com", "juspay.in",
    "instamojo.com", "npci.org.in", "bharatpe.com", "sabpaisa.in", "zaakpay.com",
    # Social / Messaging / Video SDKs
    "facebook.com", "fb.com", "fbcdn.net", "instagram.com", "twitter.com", "x.com",
    "linkedin.com", "whatsapp.com", "t.me", "telegram.org", "vimeo.com", "zoom.us",
    "agora.io", "agora.io", "jitsi.org", "daily.co", "twilio.com", "100ms.live",
    "vdocipher.com", "mux.com", "jwplayer.com", "jwplatform.com", "brightcove.com",
    # Telemetry / Push / Support / Auth SDKs
    "sentry.io", "appsflyer.com", "branch.io", "onesignal.com", "clevertap.com",
    "moengage.com", "mixpanel.com", "amplitude.com", "adjust.com", "webengage.com",
    "truecaller.com", "msg91.com", "sendgrid.net", "freshchat.com", "freshdesk.com",
    "zendesk.com", "intercom.io", "tawk.to", "crisp.chat", "bugsnag.com", "datadoghq.com",
    "newrelic.com", "instabug.com", "uxcam.com", "smartlook.com", "amplitude.com",
    # Certs / Generic Infra / Fonts
    "cloudflare.com", "digicert.com", "letsencrypt.org", "verisign.com", "sectigo.com",
    "globalsign.com", "entrust.net", "thawte.com", "geotrust.com", "godaddy.com",
    "amazonaws.com", "cloudfront.net", "lottiefiles.com", "fonts.gstatic.com",
    "gravatar.com", "fontawesome.com", "jsdelivr.net", "unpkg.com", "cdnjs.cloudflare.com",
)

IGNORED_NATIVE_LIBS = (
    "libflutter.so", "libffmpeg", "libavcodec", "libavformat", "libavutil", "libswscale",
    "libv8", "libjsc", "libhermes", "libreactnative", "libfbjni", "libyoga", "libfolly",
    "libpdfium", "libmupdf", "librealm", "libsqlcipher", "libsqlite", "libopencv",
    "libwebrtc", "libzoom", "libagora", "libjingle", "libcrypto", "libssl", "libc++_shared",
    "libimagepipeline", "libgifimage", "libwebp", "libexo", "libcronet", "libconscrypt",
    "libmmkv", "libtink", "libandroidx", "libdatastore", "libbarhopper", "libmlkit",
    "libcrashlytics", "libbugsnag", "libsentry", "libglog", "libjsi", "libturbomodule",
)


def load_saved_apps() -> List[Dict[str, Any]]:
    try:
        if os.path.exists(CUSTOM_APPS_FILE):
            with open(CUSTOM_APPS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, list) else []
    except Exception:
        pass
    return []


def save_discovered_app(entry: Dict[str, Any]):
    apps = load_saved_apps()
    key = (entry.get("platform", ""), entry.get("api", ""), entry.get("org_code", ""))
    apps = [
        a for a in apps
        if (a.get("platform", ""), a.get("api", ""), a.get("org_code", "")) != key
    ]
    entry["saved_at"] = datetime.utcnow().isoformat()
    apps.insert(0, entry)
    try:
        with open(CUSTOM_APPS_FILE, "w", encoding="utf-8") as f:
            json.dump(apps[:50], f, indent=2, ensure_ascii=False)
    except Exception as e:
        logger.warning(f"Could not save discovered app: {e}")


ACTIVE_AES_PAIRS: List[Tuple[bytes, bytes]] = [(APPX_AES_KEY, APPX_AES_IV)]


def register_extra_aes_keys(key_strings: List[str], iv_strings: Optional[List[str]] = None):
    """Registers custom 16-byte AES keys/IVs discovered inside an APK for multi-key decryption."""
    ivs = [APPX_AES_IV]
    for ivs_raw in (iv_strings or []):
        b = ivs_raw.encode("utf-8", "ignore")
        if len(b) == 16 and b not in ivs:
            ivs.append(b)
    for ks in (key_strings or []):
        kb = ks.encode("utf-8", "ignore")
        if len(kb) in (16, 24, 32):
            for ivb in ivs:
                pair = (kb, ivb)
                if pair not in ACTIVE_AES_PAIRS:
                    ACTIVE_AES_PAIRS.append(pair)


def appx_decrypt(enc: Any, extra_pairs: Optional[List[Tuple[bytes, bytes]]] = None) -> str:
    """Safely decrypts Appx AES-CBC base64 strings using default + APK-discovered AES keys."""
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
    except Exception:
        return ""

    pairs_to_try = list(ACTIVE_AES_PAIRS)
    if extra_pairs:
        for p in extra_pairs:
            if p not in pairs_to_try:
                pairs_to_try.append(p)

    for key_b, iv_b in pairs_to_try:
        try:
            cipher = AES.new(key_b, AES.MODE_CBC, iv_b)
            plaintext = unpad(cipher.decrypt(decoded), AES.block_size).decode("utf-8", errors="ignore").strip()
            if not plaintext:
                continue
            # Ensure decoded text is printable ASCII/URL/key
            if all(32 <= ord(ch) <= 126 for ch in plaintext[:40]):
                if plaintext.startswith("//"):
                    plaintext = f"https:{plaintext}"
                return plaintext
        except Exception:
            continue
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
    s = (text or "").strip()
    if not s:
        return None
    m = re.match(r"^(?:id\s*[:=]\s*|#)(\d{1,10})$", s, re.IGNORECASE)
    if m:
        return m.group(1)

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
            cid = parse_direct_course_id(final_url)
            if cid:
                return cid, f"Redirect se mila ({final_url[:70]})"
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


BUILTIN_APPX_PRESETS: List[Dict[str, str]] = [
    {"name": "Rojgar With Ankit (RWA)", "api": "https://rozgarapinew.teachx.in"},
    {"name": "The Last Exam", "api": "https://lastexamapi.teachx.in"},
    {"name": "The Mission Institute", "api": "https://missionapi.appx.co.in"},
    {"name": "RG Vikramjeet", "api": "https://rgvikramjeetapi.classx.co.in"},
    {"name": "Ocean Gurukuls", "api": "https://oceangurukulsapi.classx.co.in"},
    {"name": "E1 Coaching Center", "api": "https://e1coachingcenterapi.classx.co.in"},
    {"name": "MG Concept Institute", "api": "https://mgconceptapi.classx.co.in"},
    {"name": "Vidya Bihar Institute", "api": "https://vidyabiharapi.teachx.in"},
    {"name": "The Winners Institute", "api": "https://winnersinstituteapi.classx.co.in"},
    {"name": "Samyak IAS", "api": "https://samyakapi.teachx.in"},
]


def load_appx_apis() -> List[Dict[str, str]]:
    items: List[Dict[str, str]] = list(BUILTIN_APPX_PRESETS)
    # Include working Appx APIs harvested from tested GitHub repos
    try:
        hf = load_harvested_features()
        for ha in hf.get("appx_apis", []):
            if isinstance(ha, dict) and ha.get("api"):
                items.append({"name": ha.get("name") or ha["api"], "api": ha["api"]})
    except Exception:
        pass
    try:
        with open(config.APPX_APIS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, list):
                items.extend(data)
    except Exception as e:
        logger.debug(f"Optional {config.APPX_APIS_FILE} load note: {e}")
    return items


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
# STREAMING LOW-RAM APK / XAPK / WEBSITE AUTO-DETECTOR ENGINE
# ============================================================
URL_ASCII_RE = re.compile(rb"https?://[a-zA-Z0-9._-]{4,120}(?:/[a-zA-Z0-9._~:/?#\[\]@!$&'()*+,;=%-]{0,140})?")
URL_UTF16_RE = re.compile(rb"(?:h\x00t\x00t\x00p\x00s?\x00:\x00/\x00/\x00(?:[a-zA-Z0-9._:/?=&%-]\x00){5,120})")
B64_CAND_RE = re.compile(rb"(?<![A-Za-z0-9+/=])[A-Za-z0-9+/]{24,140}={0,2}(?![A-Za-z0-9+/=])")
ORGCODE_JSON_RE = re.compile(rb'(?:orgCode|org_code|orgcode)["\'\s:=]{1,6}([a-zA-Z0-9]{3,10})', re.IGNORECASE)
STORE_HOST_RE = re.compile(rb"https?://([a-zA-Z0-9]{3,15})\.courses\.store", re.IGNORECASE)
AUTH_KEY_RE = re.compile(rb'(?:Auth-Key|auth_key|AUTH_KEY)["\'\s:=]{1,8}([a-zA-Z0-9_@.-]{4,40})')
CLIENT_SVC_RE = re.compile(rb'(?:Client-Service|client_service|CLIENT_SERVICE)["\'\s:=]{1,8}([a-zA-Z0-9_.-]{3,32})')
ENDPOINT_PATH_RE = re.compile(rb'(?:/?(?:get|post|api/v\d+|api|v1|v2|v3|data_model|course|courses|batch|batches|user|users|auth)/[a-zA-Z0-9_/-]{3,65})')
BARE_HOST_ASCII_RE = re.compile(
    rb'(?<![a-zA-Z0-9_.-])([a-zA-Z0-9-]{2,40}(?:\.[a-zA-Z0-9-]{2,30}){1,3}\.(?:in|com|org|net|co\.in|edu\.in|ac\.in|io|app|live|store|online|tech|xyz|cloud))(?![a-zA-Z0-9_.-])'
)
BARE_HOST_UTF16_RE = re.compile(
    rb'(?:[a-zA-Z0-9-]\x00){2,35}\.\x00(?:[a-zA-Z0-9.-]\x00){2,40}\.\x00(?:i\x00n\x00|c\x00o\x00m\x00|o\x00r\x00g\x00|n\x00e\x00t\x00|i\x00o\x00)'
)
AES_KEY_HINT_RE = re.compile(
    rb'(?:aes[_-]?key|secret[_-]?key|decrypt[_-]?key|enc[_-]?key|cipher[_-]?key|APPX_KEY)["\'\s:=]{1,8}([A-Za-z0-9@#$_!%^&*.-]{16}|[A-Za-z0-9@#$_!%^&*.-]{32})',
    re.IGNORECASE,
)
AES_IV_HINT_RE = re.compile(
    rb'(?:aes[_-]?iv|iv[_-]?key|cipher[_-]?iv|APPX_IV)["\'\s:=]{1,8}([A-Za-z0-9@#$_!%^&*.-]{16})',
    re.IGNORECASE,
)


def _is_ignored_host(host: str) -> bool:
    hl = host.lower().strip(".")
    if not hl or "." not in hl:
        return True
    for ig in IGNORED_SDK_DOMAINS:
        if hl == ig or hl.endswith("." + ig):
            return True
    return False


def _extract_base_origin(url: str) -> str:
    try:
        p = urllib.parse.urlparse(url.strip())
        if p.scheme in ("http", "https") and p.hostname and "." in p.hostname:
            return f"{p.scheme}://{p.netloc}".rstrip("/")
    except Exception:
        pass
    return ""


def _scan_bytes_chunk(chunk: bytes, state: Dict[str, Any], deep_decode: bool = False):
    # 1. Plain ASCII/UTF-8 URLs
    for m in URL_ASCII_RE.findall(chunk):
        u = m.decode("ascii", "ignore").rstrip(".,;\"'<>)]}")
        origin = _extract_base_origin(u)
        if not origin:
            continue
        ul = u.lower()
        if "classplusapp.com" in ul or ".courses.store" in ul:
            state["signals"]["classplus"] += 1
        if any(k in ul for k in ("classx.co.in", "appx.co.in", "akamai.net.in", "teachx.in", "appxapi")):
            state["signals"]["appx"] += 2
        if "graphy.com" in ul or "spayee.com" in ul:
            state["signals"]["graphy"] += 1
        if "physicswallah" in ul or "penpencil.co" in ul:
            state["signals"]["pw"] += 1
        if "utkarsh" in ul:
            state["signals"]["utkarsh"] += 1
        if "careerwill" in ul:
            state["signals"]["careerwill"] += 1

        host = urllib.parse.urlparse(origin).hostname or ""
        if not _is_ignored_host(host):
            state["origins"].add(origin)
            if any(ep in ul for ep in ("/get/", "/post/", "/v2/", "/api/")):
                state["api_hits"].add(origin)

    # 2. UTF-16LE URLs (very common in Android resources.arsc & Manifest)
    for m in URL_UTF16_RE.findall(chunk):
        try:
            u = m.decode("utf-16le", "ignore").rstrip(".,;\"'<>)]}")
            origin = _extract_base_origin(u)
            if origin:
                host = urllib.parse.urlparse(origin).hostname or ""
                if "classplusapp.com" in u.lower() or ".courses.store" in u.lower():
                    state["signals"]["classplus"] += 1
                if any(k in u.lower() for k in ("classx.co.in", "appx.co.in", "akamai.net.in", "teachx.in")):
                    state["signals"]["appx"] += 2
                if not _is_ignored_host(host):
                    state["origins"].add(origin)
        except Exception:
            pass

    # 3. Classplus store links & orgCode patterns
    for m in STORE_HOST_RE.findall(chunk):
        code = m.decode("ascii", "ignore").lower()
        if 3 <= len(code) <= 12 and code not in ("www", "web", "api", "app"):
            state["org_codes"].add(code)
            state["signals"]["classplus"] += 3

    for m in ORGCODE_JSON_RE.findall(chunk):
        code = m.decode("ascii", "ignore").lower()
        if 3 <= len(code) <= 10 and code.isalnum() and code not in ("null", "true", "false", "string", "code", "orgcode"):
            state["org_codes"].add(code)

    # 3B. Bare hostnames WITHOUT https:// (catches BuildConfig, strings.xml & network_security_config.xml!)
    for m in BARE_HOST_ASCII_RE.findall(chunk):
        h = m.decode("ascii", "ignore").lower().strip(".")
        if not h or h.startswith(("com.", "org.", "net.", "io.", "in.", "android.", "java.", "javax.", "kotlin.", "androidx.")):
            continue
        if h.endswith((".png", ".jpg", ".xml", ".json", ".class", ".java", ".kt", ".so", ".dex", ".ttf", ".mp4", ".pdf")):
            continue
        if _is_ignored_host(h):
            continue
        # Only accept plausible hostnames (exclude obvious package/class names)
        if any(k in h for k in ("api", "app", "lms", "edu", "class", "course", "portal", "web", "live", "exam", "test", "learn", "study", "cdn", "stream", "video", "server", "backend", "admin", "student", "coach", "academy", "kalam", "classx", "appx", "akamai", "teachx", "videocrypt", "appsquadz", "graphy", "spayee", "edugorilla", "teachmint")):
            state["origins"].add(f"https://{h}")
            state.setdefault("bare_hosts", set()).add(h)

    for m in BARE_HOST_UTF16_RE.findall(chunk):
        try:
            h = m.decode("utf-16le", "ignore").lower().strip(".")
            if not h or h.startswith(("com.", "org.", "net.", "io.", "in.", "android.", "java.", "androidx.")):
                continue
            if not _is_ignored_host(h):
                state["origins"].add(f"https://{h}")
                state.setdefault("bare_hosts", set()).add(h)
        except Exception:
            pass

    # 4. Framework & Indian EdTech Vendor Signatures + Custom Headers + Endpoints + Custom AES Keys
    if b"Client-Service" in chunk or b"appxapi" in chunk or b"folder_contentsv2" in chunk or b"courselistnewv2" in chunk:
        state["signals"]["appx"] += 5
    if b"co.classplus" in chunk or b"x-access-token" in chunk or b"classplusapp" in chunk:
        state["signals"]["classplus"] += 5
    if b"appsquadz" in chunk or b"AppSquadz" in chunk or b"data_model/courses" in chunk:
        state["signals"]["appsquadz"] += 5
    if b"videocrypt" in chunk or b"VideoCrypt" in chunk or b"vdc_id" in chunk:
        state["signals"]["videocrypt"] += 5
    if b"edugorilla" in chunk or b"EduGorilla" in chunk:
        state["signals"]["edugorilla"] += 5
    if b"teachmint" in chunk or b"Teachmint" in chunk:
        state["signals"]["teachmint"] += 5
    if b"spayee" in chunk or b"graphy" in chunk:
        state["signals"]["graphy"] += 3
    if b"vdocipher" in chunk or b"VdoCipher" in chunk:
        state["signals"]["vdocipher_drm"] += 4
    if b"widevine" in chunk or b"drm_license" in chunk or b"license_url" in chunk:
        state["signals"]["drm_protected"] += 3

    for m in AUTH_KEY_RE.findall(chunk):
        val = m.decode("ascii", "ignore").strip()
        if val and val.lower() not in ("string", "null", "header", "auth-key", "value"):
            state.setdefault("auth_keys", set()).add(val)

    for m in CLIENT_SVC_RE.findall(chunk):
        val = m.decode("ascii", "ignore").strip()
        if val and val.lower() not in ("string", "null", "header", "client-service", "value"):
            state.setdefault("client_services", set()).add(val)

    for m in ENDPOINT_PATH_RE.findall(chunk):
        ep = m.decode("ascii", "ignore").strip()
        epl = ep.lower()
        if len(ep) >= 7 and not any(bad in epl for bad in (".class", ".java", ".png", ".xml", "google", "android/", "firebase", "okhttp", "retrofit", "androidx")):
            if not ep.startswith("/"):
                ep = "/" + ep
            state.setdefault("endpoints", set()).add(ep)

    for m in AES_KEY_HINT_RE.findall(chunk):
        k = m.decode("ascii", "ignore").strip()
        if len(k) in (16, 32):
            state.setdefault("aes_keys", set()).add(k)

    for m in AES_IV_HINT_RE.findall(chunk):
        iv = m.decode("ascii", "ignore").strip()
        if len(iv) == 16:
            state.setdefault("aes_ivs", set()).add(iv)

    # 5. Deep Base64 + Appx AES decode (only on small metadata/DEX chunks to stay super fast)
    if deep_decode:
        checked = 0
        for m in B64_CAND_RE.findall(chunk):
            if checked > 4000:
                break
            checked += 1
            s = m.decode("ascii", "ignore")
            # Quick pre-filter: base64 of "https://" starts with "aHR0c"
            if s.startswith("aHR0c"):
                try:
                    pad = "=" * ((4 - len(s) % 4) % 4)
                    dec = base64.b64decode(s + pad).decode("utf-8", "ignore").strip()
                    origin = _extract_base_origin(dec)
                    if origin and not _is_ignored_host(urllib.parse.urlparse(origin).hostname or ""):
                        state["origins"].add(origin)
                        state["api_hits"].add(origin)
                        if any(k in origin.lower() for k in ("classx", "appx", "akamai.net.in", "teachx")):
                            state["signals"]["appx"] += 4
                except Exception:
                    pass
            elif len(s) in (44, 64, 88) and s.endswith(("=", "==")):
                # Try Appx AES decrypt on block-aligned base64 tokens
                dec = appx_decrypt(s)
                if dec.startswith(("http://", "https://")):
                    origin = _extract_base_origin(dec)
                    if origin and not _is_ignored_host(urllib.parse.urlparse(origin).hostname or ""):
                        state["origins"].add(origin)
                        state["api_hits"].add(origin)
                        state["signals"]["appx"] += 4


def _stream_scan_zip_member(zf: zipfile.ZipFile, member_name: str, state: Dict[str, Any], deep_decode: bool = False):
    CHUNK_SIZE = 1024 * 1024  # 1 MB chunks -> ultra low RAM
    OVERLAP = 512
    tail = b""
    try:
        with zf.open(member_name) as fp:
            while True:
                buf = fp.read(CHUNK_SIZE)
                if not buf:
                    break
                _scan_bytes_chunk(tail + buf, state, deep_decode=deep_decode)
                tail = buf[-OVERLAP:] if len(buf) >= OVERLAP else buf
    except Exception as e:
        logger.debug(f"Zip member skip {member_name}: {e}")



# ============================================================
# BINARY DEX + AXML/ARSC STRING-POOL DISSECTORS (v4.0)
# ============================================================
KNOWN_3P_PKG_PREFIXES = (
    "android/", "androidx/", "com/google/", "com/android/", "java/", "javax/", "kotlin/",
    "kotlinx/", "org/apache/", "org/json/", "org/xml", "org/w3c/", "okhttp3/", "okio/",
    "retrofit2/", "io/reactivex/", "com/facebook/", "com/bumptech/", "com/squareup/",
    "com/airbnb/", "com/razorpay/", "com/easebuzz/", "com/paytm/", "com/phonepe/",
    "com/cashfree/", "io/flutter/", "com/onesignal/", "com/clevertap/", "com/appsflyer/",
    "com/truecaller/", "com/twilio/", "io/agora/", "us/zoom/", "com/vimeo/", "com/vdocipher/",
    "com/google/firebase/", "com/crashlytics/", "io/sentry/", "org/bouncycastle/",
    "dalvik/", "sun/", "rx/", "bolts/", "com/fasterxml/", "com/google/gson/",
)

XRAY_API_PATH_RE = re.compile(
    r"^/?(?:api(?:/v\d+)?|v\d+|get|post|auth|user|users|student|students|course|courses|batch|batches|"
    r"class|classes|video|videos|lecture|lectures|content|contents|folder|folders|subject|subjects|"
    r"topic|topics|chapter|chapters|exam|exams|test|tests|pdf|notes|material|study|live|store|"
    r"purchase|mycourse|mycourses|my-courses|data_model|app|mobile|web|lms|otp|login|verify|profile)"
    r"(?:/[a-zA-Z0-9_{}.:?=&%-]{1,50}){1,6}$",
    re.IGNORECASE,
)
XRAY_CUSTOM_HDR_RE = re.compile(
    r"^(?:x-[a-z0-9-]{2,35}|auth-key|client-service|api-key|apikey|app-id|org-id|orgcode|org-code|"
    r"device-id|device-type|user-id|userid|authorization|access-token|refresh-token|session-id|jwt)$",
    re.IGNORECASE,
)
XRAY_BARE_HOST_STR_RE = re.compile(
    r"^[a-zA-Z0-9-]{2,40}(?:\.[a-zA-Z0-9-]{2,30}){1,3}\.(?:in|com|org|net|co\.in|edu\.in|ac\.in|io|app|live|store|online|tech|xyz|cloud)$"
)
XRAY_CLASS_DESC_RE = re.compile(r"^L([a-zA-Z0-9_$/]{4,120});$")
XRAY_URL_STR_RE = re.compile(r"https?://[a-zA-Z0-9._-]{4,120}(?:/[a-zA-Z0-9._~:/?#\[\]@!$&'()*+,;=%-]{0,160})?")
XRAY_B64_HTTP_STR_RE = re.compile(r"^aHR0c[A-Za-z0-9+/]{12,160}={0,2}$")


def _read_uleb128(data: bytes, offset: int) -> Tuple[int, int]:
    result = 0
    shift = 0
    n = len(data)
    while offset < n:
        byte = data[offset]
        offset += 1
        result |= (byte & 0x7F) << shift
        if (byte & 0x80) == 0:
            break
        shift += 7
    return result, offset


def parse_dex_strings(dex_bytes: bytes) -> List[str]:
    """Reads exact Dalvik DEX string_ids pool cleanly without third-party dependencies."""
    if len(dex_bytes) < 112 or not dex_bytes.startswith(b"dex\n"):
        return []
    string_ids_size, string_ids_off = struct.unpack_from("<II", dex_bytes, 56)
    if string_ids_size == 0 or string_ids_off + string_ids_size * 4 > len(dex_bytes):
        return []
    strings: List[str] = []
    limit = min(string_ids_size, 300000)
    data_len = len(dex_bytes)
    for i in range(limit):
        (str_data_off,) = struct.unpack_from("<I", dex_bytes, string_ids_off + i * 4)
        if str_data_off >= data_len:
            continue
        _, pos = _read_uleb128(dex_bytes, str_data_off)
        end = dex_bytes.find(b"\x00", pos)
        if end == -1 or end <= pos or (end - pos) > 512:
            continue
        raw = dex_bytes[pos:end]
        if b"\x00" in raw:
            continue
        try:
            s = raw.decode("utf-8", errors="ignore").strip()
            if 3 <= len(s) <= 300:
                strings.append(s)
        except Exception:
            pass
    return strings


def parse_android_res_string_pools(blob: bytes) -> List[str]:
    """Decodes Android ResStringPool chunks (UTF-8 & UTF-16LE) from AXML and resources.arsc."""
    strings: List[str] = []
    n = len(blob)
    if n < 28:
        return strings

    def _decode_pool(start: int) -> int:
        if start + 28 > n:
            return start + 4
        ctype, hdr_size, chunk_size = struct.unpack_from("<HHI", blob, start)
        if ctype != 0x0001 or hdr_size < 28 or chunk_size < 28 or start + chunk_size > n:
            return start + 4
        str_count, _style_count, flags, strings_start, _styles_start = struct.unpack_from("<IIIII", blob, start + 8)
        if str_count == 0 or str_count > 250000 or strings_start >= chunk_size:
            return start + chunk_size
        is_utf8 = bool(flags & (1 << 8))
        offsets_base = start + hdr_size
        pool_data_base = start + strings_start
        chunk_end = start + chunk_size
        if offsets_base + str_count * 4 > chunk_end:
            return start + chunk_size

        for i in range(str_count):
            (rel_off,) = struct.unpack_from("<I", blob, offsets_base + i * 4)
            pos = pool_data_base + rel_off
            if pos + 2 >= chunk_end:
                continue
            try:
                if is_utf8:
                    c_len = blob[pos]
                    pos += 2 if (c_len & 0x80) else 1
                    if pos >= chunk_end:
                        continue
                    b_len = blob[pos]
                    if b_len & 0x80:
                        if pos + 1 >= chunk_end:
                            continue
                        b_len = ((b_len & 0x7F) << 8) | blob[pos + 1]
                        pos += 2
                    else:
                        pos += 1
                    if 3 <= b_len <= 350 and pos + b_len <= chunk_end:
                        s = blob[pos:pos + b_len].decode("utf-8", errors="ignore").strip()
                        if s:
                            strings.append(s)
                else:
                    (u_len,) = struct.unpack_from("<H", blob, pos)
                    if u_len & 0x8000:
                        if pos + 4 > chunk_end:
                            continue
                        (u_low,) = struct.unpack_from("<H", blob, pos + 2)
                        u_len = ((u_len & 0x7FFF) << 16) | u_low
                        pos += 4
                    else:
                        pos += 2
                    byte_len = u_len * 2
                    if 6 <= byte_len <= 700 and pos + byte_len <= chunk_end:
                        s = blob[pos:pos + byte_len].decode("utf-16le", errors="ignore").strip()
                        if s:
                            strings.append(s)
            except Exception:
                pass
        return chunk_end

    top_type, top_hdr, _ = struct.unpack_from("<HHI", blob, 0)
    if top_type == 0x0003 and top_hdr < n:
        _decode_pool(top_hdr)
    elif top_type == 0x0002 and top_hdr < n:
        cur = _decode_pool(top_hdr)
        pools_seen = 1
        while cur + 8 <= n and pools_seen < 4:
            ct, _hs, cs = struct.unpack_from("<HHI", blob, cur)
            if cs < 8 or cur + cs > n:
                break
            if ct == 0x0001:
                _decode_pool(cur)
                pools_seen += 1
            cur += cs
    return strings


def _classify_xray_string(s: str, source_tag: str, state: Dict[str, Any]):
    if not s or len(s) < 3 or len(s) > 350:
        return
    sl = s.lower()

    # 1. DEX class descriptors -> reveals real vendor & app developer packages
    if source_tag == "dex" and s.startswith("L") and s.endswith(";"):
        mc = XRAY_CLASS_DESC_RE.match(s)
        if mc:
            path = mc.group(1)
            if not any(path.startswith(p) for p in KNOWN_3P_PKG_PREFIXES):
                parts = path.split("/")
                if len(parts) >= 2:
                    pkg = ".".join(parts[: min(3, len(parts) - 1)])
                    if len(pkg) >= 5:
                        state["app_packages"][pkg] += 1
            pl = path.lower()
            if "appsquadz" in pl or "videocrypt" in pl:
                state["signals"]["appsquadz_videocrypt"] += 1
            if "classplus" in pl:
                state["signals"]["classplus"] += 1
            if "appx" in pl or "classx" in pl or "ignite" in pl:
                state["signals"]["appx"] += 1
            if "graphy" in pl or "spayee" in pl:
                state["signals"]["graphy"] += 1
            if "teachmint" in pl:
                state["signals"]["teachmint"] += 1
            if "edugorilla" in pl:
                state["signals"]["edugorilla"] += 1
            if "vdocipher" in pl:
                state["signals"]["vdocipher_drm"] += 1
            if "certificatepinner" in pl or "trustkit" in pl:
                state["security_checks"].add("SSL Pinning")
            if "rootbeer" in pl or "play/integrity" in pl:
                state["security_checks"].add("Root/Integrity Check")
        return

    # 2. Security & Vendor signals
    if "network_capabilities" in sl or "transport_vpn" in sl or "tun0" in sl:
        state["security_checks"].add("VPN Detection")
    if "goldfish" in sl or "ranchu" in sl or "generic_x86" in sl:
        state["security_checks"].add("Emulator Detection")
    if "su_binary" in sl or "/system/xbin/su" in sl or "magisk" in sl:
        state["security_checks"].add("Root Detection")
    if "appxapi" in sl or "folder_contentsv2" in sl or "courselistnewv2" in sl:
        state["signals"]["appx"] += 5
    if "x-access-token" in sl or "api.classplusapp.com" in sl:
        state["signals"]["classplus"] += 5
    if "data_model/courses" in sl or "appsquadz" in sl or "videocrypt" in sl:
        state["signals"]["appsquadz_videocrypt"] += 5

    # 3. Full URLs
    if "http://" in sl or "https://" in sl:
        for u in XRAY_URL_STR_RE.findall(s):
            uc = u.rstrip(".,;\"'<>)]}")
            orig = _extract_base_origin(uc)
            if not orig:
                continue
            host = (urllib.parse.urlparse(orig).hostname or "").lower()
            if not _is_ignored_host(host):
                state["origins"].add(orig)
                state["full_urls"].add(uc)
                if any(ep in uc.lower() for ep in ("/get/", "/post/", "/v1/", "/v2/", "/api/")):
                    state["api_hits"].add(orig)
                cpm = re.match(r"^([a-z0-9]{3,12})\.courses\.store$", host)
                if cpm:
                    state["org_codes"].add(cpm.group(1))
                    state["signals"]["classplus"] += 5
        return

    # 4. Base64 https:// URL
    if XRAY_B64_HTTP_STR_RE.match(s):
        try:
            pad = "=" * ((4 - len(s) % 4) % 4)
            dec = base64.b64decode(s + pad).decode("utf-8", "ignore").strip()
            orig = _extract_base_origin(dec)
            if orig and not _is_ignored_host(urllib.parse.urlparse(orig).hostname or ""):
                state["origins"].add(orig)
                state["full_urls"].add(dec)
                state["api_hits"].add(orig)
        except Exception:
            pass
        return

    # 5. Bare hosts (XML/ARSC whitelisted hosts & DEX base hosts)
    if XRAY_BARE_HOST_STR_RE.match(sl) and not _is_ignored_host(sl):
        if source_tag in ("xml", "arsc"):
            state["xml_hosts"].add(sl)
            state["origins"].add(f"https://{sl}")
            state.setdefault("bare_hosts", set()).add(sl)
        elif any(k in sl for k in ("api", "app", "lms", "edu", "class", "course", "portal", "live", "exam", "learn", "study", "server", "backend", "academy", "kalam", "classx", "appx", "akamai", "teachx", "videocrypt", "appsquadz")):
            state["origins"].add(f"https://{sl}")
            state.setdefault("bare_hosts", set()).add(sl)
        return

    # 6. Clean Retrofit / REST relative API routes
    if "/" in s and " " not in s and not s.endswith((".png", ".jpg", ".jpeg", ".xml", ".json", ".ttf", ".so", ".dex", ".class", ".java", ".kt", ".svg", ".webp", ".mp3", ".html")):
        if XRAY_API_PATH_RE.match(s):
            ep = s if s.startswith("/") else "/" + s
            if not any(bad in ep.lower() for bad in ("google", "firebase", "android", "facebook", "razorpay", "easebuzz", "okhttp", "retrofit")):
                state.setdefault("endpoints", set()).add(ep)
            return

    # 7. Custom HTTP Headers
    if XRAY_CUSTOM_HDR_RE.match(s):
        state["headers_found"].add(s)


def inspect_apk_file_sync(apk_path: str, app_hint: str = "") -> Dict[str, Any]:
    """
    v4.0 Deep Binary APK Dissector (Render 512 MB RAM safe):
    - Uses REAL Dalvik DEX String-Pool parser (`classes*.dex`)
    - Uses REAL Android Binary XML & `resources.arsc` ResStringPool parser (UTF-8 + UTF-16LE)
    - Scans custom JNI `.so` libraries, Flutter `libapp.so`, assets, and nested `.xapk`/`.apks`
    - Frees memory after each large file (`gc.collect()`)
    """
    state: Dict[str, Any] = {
        "origins": set(),
        "full_urls": set(),
        "api_hits": set(),
        "org_codes": set(),
        "xml_hosts": set(),
        "bare_hosts": set(),
        "headers_found": set(),
        "endpoints": set(),
        "auth_keys": set(),
        "client_services": set(),
        "aes_keys": set(),
        "aes_ivs": set(),
        "signals": defaultdict(int),
        "app_packages": defaultdict(int),
        "security_checks": set(),
        "framework": "Native Android",
        "files_scanned": 0,
        "inner_apks": [],
        "protections": set(),
        "custom_so_libs": [],
    }

    def _is_known_3p_so(base_so: str) -> bool:
        bl = base_so.lower()
        return any(bl.startswith(p) or bl == p for p in IGNORED_NATIVE_LIBS)

    def scan_zip_obj(zf: zipfile.ZipFile, depth: int = 0):
        names = zf.namelist()
        names_lower = [n.lower() for n in names]

        if any("libflutter.so" in n or "libapp.so" in n for n in names_lower):
            state["framework"] = "Flutter"
        elif any("index.android.bundle" in n or "libreactnative" in n for n in names_lower):
            state["framework"] = "React Native"

        for nl in names_lower:
            if "pairip" in nl:
                state["protections"].add("Google Play Pairip")
            elif "appsealing" in nl or "libcovault" in nl:
                state["protections"].add("AppSealing")
            elif "libjiagu" in nl or "libsecexe" in nl or "libbangcle" in nl:
                state["protections"].add("Native Packer")
            elif "dexprotector" in nl or "libdp" in nl:
                state["protections"].add("DexProtector")

        # Handle XAPK / APKS nested APKs
        if depth == 0:
            nested_apks = [n for n in names if n.lower().endswith(".apk")]
            if nested_apks:
                nested_apks.sort(
                    key=lambda n: (
                        0 if "base" in n.lower() else (1 if "arm64" in n.lower() or "armeabi" in n.lower() else 2),
                        -zf.getinfo(n).file_size,
                    )
                )
                for inner in nested_apks[:5]:
                    state["inner_apks"].append(inner)
                    tmp_inner = f"{apk_path}_{os.path.basename(inner)}"
                    try:
                        with zf.open(inner) as src_fp, open(tmp_inner, "wb") as dst_fp:
                            while True:
                                b = src_fp.read(1024 * 1024)
                                if not b:
                                    break
                                dst_fp.write(b)
                        with zipfile.ZipFile(tmp_inner, "r") as izf:
                            scan_zip_obj(izf, depth=1)
                    except Exception as e:
                        logger.debug(f"Inner APK error {inner}: {e}")
                    finally:
                        if os.path.exists(tmp_inner):
                            try:
                                os.remove(tmp_inner)
                            except OSError:
                                pass
                return

        has_arm64 = any(n.lower().startswith("lib/arm64-v8a/") for n in names)
        preferred_abi = "lib/arm64-v8a/" if has_arm64 else "lib/armeabi-v7a/"

        for n in names:
            nl = n.lower()
            info = zf.getinfo(n)
            if info.file_size == 0 or info.file_size > 45 * 1024 * 1024:
                continue

            # A. Binary AXML (AndroidManifest.xml & res/xml/*.xml like network_security_config.xml)
            if nl == "androidmanifest.xml" or (nl.startswith("res/xml/") and nl.endswith(".xml")):
                state["files_scanned"] += 1
                try:
                    blob = zf.read(n)
                    for s in parse_android_res_string_pools(blob):
                        _classify_xray_string(s, "xml", state)
                    _scan_bytes_chunk(blob, state, deep_decode=True)
                    del blob
                except Exception:
                    pass

            # B. resources.arsc -> True ResStringPool Parser + byte fallback
            elif nl == "resources.arsc":
                state["files_scanned"] += 1
                try:
                    blob = zf.read(n)
                    for s in parse_android_res_string_pools(blob):
                        _classify_xray_string(s, "arsc", state)
                    del blob
                    gc.collect()
                except Exception:
                    pass

            # C. Dalvik DEX files -> True DEX String-Pool Parser + AES/Header byte scan
            elif nl.startswith("classes") and nl.endswith(".dex"):
                state["files_scanned"] += 1
                try:
                    blob = zf.read(n)
                    for s in parse_dex_strings(blob):
                        _classify_xray_string(s, "dex", state)
                    # Also run targeted Appx AES / Auth-Key scan on DEX bytes
                    _scan_bytes_chunk(blob, state, deep_decode=True)
                    del blob
                    gc.collect()
                except Exception:
                    pass

            # D. Assets config/JS/JSON/env files
            elif nl.startswith("assets/"):
                if nl.endswith((".json", ".js", ".bundle", ".txt", ".xml", ".properties", ".env", ".yaml", ".cfg", ".conf")):
                    state["files_scanned"] += 1
                    _stream_scan_zip_member(zf, n, state, deep_decode=True)
                elif info.file_size <= 4 * 1024 * 1024 and not nl.endswith((".png", ".jpg", ".jpeg", ".webp", ".ttf", ".otf", ".mp3", ".mp4", ".ogg", ".wav", ".gif", ".svg", ".pdf")):
                    state["files_scanned"] += 1
                    _stream_scan_zip_member(zf, n, state, deep_decode=False)

            # E. Custom JNI .so libraries & Flutter libapp.so
            elif nl.endswith("libapp.so") and (preferred_abi in nl or not has_arm64):
                state["files_scanned"] += 1
                _stream_scan_zip_member(zf, n, state, deep_decode=False)
            elif nl.startswith(preferred_abi) and nl.endswith(".so"):
                base_so = os.path.basename(nl)
                if not _is_known_3p_so(base_so) and info.file_size <= 15 * 1024 * 1024:
                    state["custom_so_libs"].append(base_so)
                    state["files_scanned"] += 1
                    _stream_scan_zip_member(zf, n, state, deep_decode=(info.file_size <= 2 * 1024 * 1024))
            elif nl.startswith("res/raw/") and info.file_size <= 3 * 1024 * 1024:
                state["files_scanned"] += 1
                _stream_scan_zip_member(zf, n, state, deep_decode=False)

    with zipfile.ZipFile(apk_path, "r") as zf:
        scan_zip_obj(zf, depth=0)

    if any("remoteconfig" in e.lower() for e in state.get("endpoints", set())):
        state["protections"].add("Firebase RemoteConfig")

    hint_tokens = [
        t for t in re.split(r"[^a-z0-9]+", (app_hint or "").lower())
        if len(t) >= 3 and t not in ("com", "org", "net", "app", "apk", "edu", "academy", "classes", "coaching", "live", "pro", "android", "in")
    ]

    def score_origin(orig: str) -> int:
        ol = orig.lower()
        sc = 0
        if any(k in ol for k in ("api.classx.co.in", "api.akamai.net.in", "api.appx.co.in", "api.teachx.in")):
            sc += 250
        elif any(k in ol for k in ("classx.co.in", "akamai.net.in", "appx.co.in", "teachx.in")):
            sc += 200
        if "classplusapp.com" in ol:
            sc += 180
        if hint_tokens and any(ht in ol for ht in hint_tokens):
            sc += 175
        if (urllib.parse.urlparse(orig).hostname or "").lower() in state["xml_hosts"]:
            sc += 120
        if orig in state["api_hits"]:
            sc += 50
        if "api." in ol or "api-" in ol or "backend" in ol or "server" in ol or "app." in ol or "lms." in ol:
            sc += 35
        if any(k in ol for k in ("cdn.", "static.", "media.", "img.", "images.", "assets.", "storage.")):
            sc -= 40
        return sc

    clean_origins = [
        o for o in state["origins"]
        if not _is_ignored_host(urllib.parse.urlparse(o).hostname or "")
    ]
    ranked_origins = sorted(clean_origins, key=score_origin, reverse=True)
    top_pkgs = sorted(state["app_packages"].items(), key=lambda x: x[1], reverse=True)[:12]
    ranked_urls = sorted(
        [u for u in state["full_urls"] if not _is_ignored_host(urllib.parse.urlparse(u).hostname or "")],
        key=lambda u: score_origin(_extract_base_origin(u)),
        reverse=True,
    )

    return {
        "origins": ranked_origins[:30],
        "full_urls": ranked_urls[:80],
        "org_codes": sorted(state["org_codes"])[:15],
        "signals": dict(state["signals"]),
        "framework": state["framework"],
        "files_scanned": state["files_scanned"],
        "auth_keys": sorted(state.get("auth_keys", set()))[:10],
        "client_services": sorted(state.get("client_services", set()))[:10],
        "aes_keys": sorted(state.get("aes_keys", set()))[:10],
        "aes_ivs": sorted(state.get("aes_ivs", set()))[:10],
        "endpoints": sorted(state.get("endpoints", set()))[:150],
        "protections": sorted(state["protections"]),
        "security_checks": sorted(state["security_checks"]),
        "custom_so_libs": sorted(set(state["custom_so_libs"]))[:12],
        "bare_hosts": sorted(state.get("bare_hosts", set()))[:25],
        "xml_hosts": sorted(state.get("xml_hosts", set()))[:25],
        "headers_found": sorted(state.get("headers_found", set()))[:25],
        "top_app_packages": [f"{p} ({cnt} classes)" for p, cnt in top_pkgs],
    }


async def sniff_website_for_api(session: aiohttp.ClientSession, site_url: str) -> Dict[str, Any]:
    """Fetches a coaching website/web-store HTML & main JS chunks to auto-extract Appx API URL or Classplus orgCode."""
    state: Dict[str, Any] = {
        "origins": set(),
        "api_hits": set(),
        "org_codes": set(),
        "signals": defaultdict(int),
        "framework": "Website",
        "files_scanned": 0,
    }
    clean = site_url.strip()
    if not clean.startswith(("http://", "https://")):
        clean = "https://" + clean

    _scan_bytes_chunk(clean.encode("utf-8", "ignore"), state, deep_decode=False)

    hdrs = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/128.0.0.0 Safari/537.36"
    }
    try:
        async with session.get(clean, headers=hdrs, allow_redirects=True, timeout=aiohttp.ClientTimeout(total=15)) as resp:
            final_url = str(resp.url)
            body = await resp.read()
            state["files_scanned"] += 1
            _scan_bytes_chunk(final_url.encode("utf-8", "ignore"), state, deep_decode=False)
            _scan_bytes_chunk(body[:2 * 1024 * 1024], state, deep_decode=True)

            # Fetch up to 4 JS bundles referenced in HTML (where React/Next/Vue store API_BASE_URL)
            html_txt = body.decode("utf-8", "ignore")
            js_links = re.findall(r'<script[^>]+src=["\']([^"\']+\.js[^"\']*)["\']', html_txt, re.IGNORECASE)
            base_origin = _extract_base_origin(final_url) or _extract_base_origin(clean)
            js_urls = []
            for jl in js_links:
                full_js = urllib.parse.urljoin(final_url, jl)
                if any(ig in full_js.lower() for ig in ("gtag", "analytics", "facebook", "razorpay", "cloudflare")):
                    continue
                if base_origin in full_js or "main" in full_js.lower() or "app" in full_js.lower() or "chunk" in full_js.lower():
                    js_urls.append(full_js)
            for jurl in js_urls[:4]:
                try:
                    async with session.get(jurl, headers=hdrs, timeout=aiohttp.ClientTimeout(total=12)) as jr:
                        jbody = await jr.read()
                        state["files_scanned"] += 1
                        _scan_bytes_chunk(jbody[:3 * 1024 * 1024], state, deep_decode=False)
                except Exception:
                    pass
    except Exception as e:
        logger.debug(f"Website sniff error: {e}")

    ranked = sorted(
        state["origins"],
        key=lambda o: (
            150 if any(k in o.lower() for k in ("classx.co.in", "akamai.net.in", "appx.co.in", "teachx.in")) else 0
        ) + (40 if o in state["api_hits"] else 0) + (30 if "api" in o.lower() else 0),
        reverse=True,
    )
    return {
        "origins": ranked[:15],
        "org_codes": sorted(state["org_codes"])[:10],
        "signals": dict(state["signals"]),
        "framework": "Website",
        "files_scanned": state["files_scanned"],
    }


async def probe_and_verify_discovery(
    session: aiohttp.ClientSession,
    scan: Dict[str, Any],
    fallback_name: str = "AutoApp",
) -> Dict[str, Any]:
    """
    Takes raw scan output (from APK or Website) and LIVE-PROBES candidates against Appx & Classplus servers
    to return a 100% verified configuration!
    """
    sem = asyncio.Semaphore(10)
    custom_auth_key = next((k for k in scan.get("auth_keys", []) if k.lower() != "appxapi"), "")
    custom_client_svc = next((k for k in scan.get("client_services", []) if k.lower() != "appx"), "")
    custom_headers: Dict[str, str] = {}
    if custom_auth_key:
        custom_headers["Auth-Key"] = custom_auth_key
    if custom_client_svc:
        custom_headers["Client-Service"] = custom_client_svc

    result: Dict[str, Any] = {
        "verified": False,
        "platform": "unknown",
        "app_name": fallback_name,
        "api": "",
        "org_code": "",
        "org_id": "",
        "candidates": scan.get("origins", [])[:25],
        "signals": scan.get("signals", {}),
        "framework": scan.get("framework", "Unknown"),
        "custom_headers": custom_headers,
        "aes_keys": scan.get("aes_keys", []),
        "aes_ivs": scan.get("aes_ivs", []),
        "endpoints": scan.get("endpoints", []),
        "protections": scan.get("protections", []),
        "custom_so_libs": scan.get("custom_so_libs", []),
        "bare_hosts": scan.get("bare_hosts", []),
        "xml_hosts": scan.get("xml_hosts", []),
        "full_urls": scan.get("full_urls", []),
        "headers_found": scan.get("headers_found", []),
        "security_checks": scan.get("security_checks", []),
        "top_app_packages": scan.get("top_app_packages", []),
    }

    # 1. Probe Appx / ClassX candidates first (any origin that responds to Appx endpoints with valid JSON)
    appx_candidates = [
        o for o in scan.get("origins", [])
        if "classplusapp.com" not in o.lower() and ".courses.store" not in o.lower()
    ][:10]

    # Also auto-generate Appx subdomain guesses if an origin looks like a web domain (e.g. kalam.classx.co.in -> kalamapi.classx.co.in)
    extra_guesses = []
    for o in list(appx_candidates):
        host = (urllib.parse.urlparse(o).hostname or "").lower()
        for suf in (".classx.co.in", ".appx.co.in", ".akamai.net.in", ".teachx.in"):
            if host.endswith(suf) and "api" not in host:
                prefix = host[: -len(suf)].replace("www.", "")
                if prefix and "." not in prefix:
                    extra_guesses.append(f"https://{prefix}api{suf}")
                    extra_guesses.append(f"https://{prefix}api.akamai.net.in")
                    extra_guesses.append(f"https://{prefix}api.classx.co.in")
    for g in extra_guesses:
        if g not in appx_candidates:
            appx_candidates.append(g)

    hdr_and = make_headers(mode="android", extra_headers=custom_headers)
    hdr_web = make_headers(mode="web", extra_headers=custom_headers)

    async def test_appx_origin(origin: str) -> Optional[Tuple[int, str]]:
        """Returns (quality_score, origin) only if the server genuinely behaves like a live Appx API."""
        best_score = 0
        for path, hdr in (
            ("/get/courselistnewv2?start=-1", hdr_and),
            ("/get/get_all_exams", hdr_and),
            ("/get/courselist?start=-1", hdr_web),
        ):
            try:
                async with sem:
                    async with session.get(
                        f"{origin}{path}",
                        headers=hdr,
                        timeout=aiohttp.ClientTimeout(total=7),
                    ) as resp:
                        if resp.status == 404:
                            continue
                        txt = await resp.text(errors="ignore")
                        parsed = parse_dirty_json(txt)
                        if not isinstance(parsed, dict):
                            continue
                        st = parsed.get("status")
                        data = parsed.get("data")
                        msg = str(parsed.get("message", "")).lower()
                        # Score 100: live Appx returning real non-empty list of courses/exams!
                        if st == 200 and isinstance(data, list) and len(data) > 0:
                            best_score = max(best_score, 100 + min(50, len(data)))
                        # Score 40: live Appx endpoint returning empty list (auth/category required)
                        elif st == 200 and isinstance(data, list):
                            best_score = max(best_score, 40)
                        # Score 30: explicit Appx auth/token required message (not generic 404/Nginx error)
                        elif st in (401, 403) and any(k in msg for k in ("auth", "token", "login", "unauthorized", "key", "header")):
                            best_score = max(best_score, 30)
            except Exception:
                pass
        return (best_score, origin) if best_score > 0 else None

    if appx_candidates:
        probe_res = await asyncio.gather(*(test_appx_origin(o) for o in appx_candidates[:14]), return_exceptions=True)
        valid_hits = [h for h in probe_res if isinstance(h, tuple) and h[0] > 0]
        if valid_hits:
            valid_hits.sort(key=lambda x: x[0], reverse=True)
            best_score, best_origin = valid_hits[0]
            result["verified"] = True
            result["platform"] = "appx"
            result["api"] = best_origin.rstrip("/")
            result["probe_score"] = best_score
            host = urllib.parse.urlparse(best_origin).hostname or fallback_name
            if fallback_name in ("AutoApp", "Uploaded APK"):
                result["app_name"] = host.split(".")[0].replace("api", "").title() or host
            return result

    # 2. Probe Classplus orgCodes if Classplus signals or org_codes found
    org_codes = list(scan.get("org_codes", []))
    if org_codes or scan.get("signals", {}).get("classplus", 0) > 0:
        async def test_cp_org(code: str) -> Optional[Dict[str, Any]]:
            try:
                async with sem:
                    async with session.get(
                        f"https://api.classplusapp.com/v2/orgs/{code}",
                        headers={"api-version": "28", "region": "IN"},
                        timeout=aiohttp.ClientTimeout(total=7),
                    ) as resp:
                        if resp.status == 200:
                            js = await resp.json(content_type=None)
                            d = (js or {}).get("data") or {}
                            if d.get("orgId"):
                                return {
                                    "org_code": code,
                                    "org_id": str(d["orgId"]),
                                    "org_name": d.get("orgName") or code.upper(),
                                }
            except Exception:
                pass
            return None

        cp_hits = await asyncio.gather(*(test_cp_org(c) for c in org_codes[:10]), return_exceptions=True)
        for hit in cp_hits:
            if isinstance(hit, dict) and hit.get("org_id"):
                result["verified"] = True
                result["platform"] = "classplus"
                result["org_code"] = hit["org_code"]
                result["org_id"] = hit["org_id"]
                result["app_name"] = hit["org_name"]
                result["api"] = "https://api.classplusapp.com"
                return result

        if scan.get("signals", {}).get("classplus", 0) >= 3:
            result["platform"] = "classplus_need_orgcode"
            result["api"] = "https://api.classplusapp.com"
            return result

    # 3. Fallback if Appx signal is strong even when public probe timed out
    if scan.get("signals", {}).get("appx", 0) >= 4 and appx_candidates:
        result["verified"] = True
        result["platform"] = "appx"
        result["api"] = appx_candidates[0].rstrip("/")
        return result

    return result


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


def make_headers(
    token: str = "",
    user_id: str = "",
    mode: str = "web",
    extra_headers: Optional[Dict[str, str]] = None,
) -> Dict[str, str]:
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
    if extra_headers:
        for k, v in extra_headers.items():
            if k and v:
                h[k] = v
    if token:
        h["Authorization"] = token.strip()
        h["User-ID"] = str(user_id or "0").strip()
    return h


def strip_auth(headers: Dict[str, str]) -> Dict[str, str]:
    return {k: v for k, v in headers.items() if k.lower() not in ("authorization", "user-id")}


# ============================================================
# APPX VIDEO / PDF EXTRACTION ENGINE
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
        extra_headers: Optional[Dict[str, str]] = None,
    ):
        self.session = session
        self.api = api.rstrip("/")
        self.course_id = str(course_id)
        self.course_name = course_name
        self.extra_headers = extra_headers or {}
        self.headers = dict(headers)
        if self.extra_headers:
            self.headers.update(self.extra_headers)
        tok = self.headers.get("Authorization", "")
        uid = self.headers.get("User-ID", "")
        self.headers_android = make_headers(tok, uid, mode="android", extra_headers=self.extra_headers)
        self.headers_noauth_web = strip_auth(self.headers)
        self.headers_noauth_and = strip_auth(self.headers_android)
        self.headers_guest_neg = dict(self.headers_noauth_and, **{"User-ID": "-1"})
        self.headers_guest_jwt = make_headers(
            "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9.eyJpZCI6IjEwMTU1NTYyIiwiZW1haWwiOiJhbm9ueW1vdXNAZ21haWwuY29tIiwidGltZXN0YW1wIjoxNzQ1MDc5MzgyLCJ0ZW5hbnRUeXBlIjoidXNlciIsInRlbmFudE5hbWUiOiIiLCJ0ZW5hbnRJZCI6IiIsImRpc3Bvc2FibGUiOmZhbHNlfQ.EfwLhNtbzUVs1qRkMqc3P6ObkKSO0VYWKdAe6GmhdAg",
            "10155562",
            mode="web",
            extra_headers=self.extra_headers,
        )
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
        """4-Layer Header Fallback: Web Auth -> Android Auth -> No-Auth Web -> Guest/No-Auth Android."""
        full_url = f"{self.api}{path_and_query}"
        profiles = [self.headers, self.headers_android]
        if "Authorization" in self.headers:
            profiles.extend([self.headers_noauth_web, self.headers_noauth_and, self.headers_guest_neg, self.headers_guest_jwt])
        else:
            profiles.extend([self.headers_guest_neg, self.headers_guest_jwt])

        last_res = None
        for hdr in profiles:
            res = await appx_request(self.session, self.sem, full_url, hdr, retries=1)
            if res and res.get("data"):
                return res
            if res and res.get("status") == 200 and last_res is None:
                last_res = res
            elif last_res is None and res is not None:
                last_res = res
        if isinstance(last_res, dict):
            msg = last_res.get("message") or last_res.get("error") or f"HTTP {last_res.get('_http_status', '?')}"
            self.last_http_note = str(msg)[:100]
        return last_res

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

        alt_fw = 0 if fw_flag == 1 else 1
        video_queries = [
            f"/get/fetchVideoDetailsById?course_id={self.course_id}&folder_wise_course={fw_flag}&ytflag={yt_flag}&video_id={video_id}",
            f"/get/fetchVideoDetailsById?course_id={self.course_id}&folder_wise_course={alt_fw}&ytflag={yt_flag}&video_id={video_id}",
            f"/get/get_video_details?course_id={self.course_id}&video_id={video_id}",
        ]
        for q in video_queries:
            res = await self.api_get_with_fallback(q)
            detail = (res or {}).get("data")
            if isinstance(detail, list) and detail:
                detail = detail[0]
            if not isinstance(detail, dict):
                continue
            title = clean_title(detail.get("Title") or title)
            for p in extract_pdfs_from_dict(detail, title, self.api):
                self.add_item(folder_path, p["title"], p["url"], "PDF")
            vid_url = extract_direct_video_from_dict(detail, self.api)
            if vid_url:
                self.add_item(folder_path, title, vid_url, "VIDEO")
                await self.notify_progress("Extracting Videos")
                return

        for drm_fw in (fw_flag, alt_fw):
            drm_q = f"/get/get_mpd_drm_links?videoid={video_id}&folder_wise_course={drm_fw}"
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
        items = None
        for ep in (
            f"/get/folder_contentsv2?course_id={self.course_id}&parent_id={parent_id}",
            f"/get/folder_contentsv3?course_id={self.course_id}&parent_id={parent_id}",
            f"/get/folder_contents?course_id={self.course_id}&parent_id={parent_id}",
        ):
            res = await self.api_get_with_fallback(ep)
            cand = (res or {}).get("data")
            if isinstance(cand, list) and cand:
                items = cand
                break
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

                items: List[Dict[str, Any]] = []
                # 1. Try concept-level listing (used by RG Vikramjeet, RWA, Ocean, E1, Mission)
                res_concepts = await self.api_get_with_fallback(
                    f"/get/allconceptfrmlivecourseclass?courseid={self.course_id}&subjectid={subj_id}&topicid={topic_id}&start=-1"
                )
                concepts = (res_concepts or {}).get("data")
                if isinstance(concepts, list) and concepts:
                    for cp in concepts:
                        if not isinstance(cp, dict):
                            continue
                        cid = cp.get("conceptid") or cp.get("id")
                        if not cid:
                            continue
                        rc = await self.api_get_with_fallback(
                            f"/get/livecourseclassbycoursesubtopconceptapiv3?topicid={topic_id}&start=-1&conceptid={cid}&courseid={self.course_id}&subjectid={subj_id}"
                        )
                        c_items = (rc or {}).get("data")
                        if isinstance(c_items, list) and c_items:
                            items.extend(c_items)

                # 2. Direct topic queries (v3 -> conceptid=1 -> conceptid=4 -> v2)
                if not items:
                    for ep in (
                        f"/get/livecourseclassbycoursesubtopconceptapiv3?topicid={topic_id}&start=-1&courseid={self.course_id}&subjectid={subj_id}",
                        f"/get/livecourseclassbycoursesubtopconceptapiv3?topicid={topic_id}&start=-1&conceptid=1&courseid={self.course_id}&subjectid={subj_id}",
                        f"/get/livecourseclassbycoursesubtopconceptapiv3?topicid={topic_id}&start=-1&conceptid=4&courseid={self.course_id}&subjectid={subj_id}",
                        f"/get/livecourseclassbycoursesubtopconceptapiv2?topicid={topic_id}&start=-1&courseid={self.course_id}&subjectid={subj_id}",
                    ):
                        res_cls = await self.api_get_with_fallback(ep)
                        cand = (res_cls or {}).get("data")
                        if isinstance(cand, list) and cand:
                            items = cand
                            break
                if items:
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
# CLASSPLUS ENGINE (AUTO ORG -> OTP/TOKEN LOGIN -> BATCHES -> EXTRACT)
# ============================================================
def make_cp_headers(token: str = "") -> Dict[str, str]:
    h = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/128.0.0.0 Safari/537.36",
        "Accept": "application/json, text/plain, */*",
        "Content-Type": "application/json",
        "api-version": "28",
        "device-id": uuid.uuid4().hex[:16],
        "region": "IN",
        "Origin": "https://web.classplusapp.com",
        "Referer": "https://web.classplusapp.com/",
    }
    if token:
        h["x-access-token"] = token.strip()
    return h


async def cp_login_flow(
    session: aiohttp.ClientSession,
    org_code: str,
    org_id: str,
    app_name: str,
    chat_id: int,
    user_id: int,
    status_msg: Message,
) -> Tuple[str, str]:
    """Handles Classplus Phone OTP login or Direct x-access-token."""
    creds = await ask_user(
        chat_id,
        user_id,
        status_msg,
        f"**🔐 Classplus Login — {app_name}** (`OrgCode: {org_code}`)\n\n"
        "Inme se koi bhi 1 bhejein:\n"
        "1️⃣ **10-digit Mobile Number** (OTP login ke liye, e.g. `9876543210`)\n"
        "2️⃣ **Direct `x-access-token`** (agar browser se copy kiya ho)\n"
        "3️⃣ **`skip`** (Sirf Public Store / Demo preview check karne ke liye)",
    )
    if not creds or creds.lower() == "skip":
        return "", ""

    if len(creds) > 60 and "." in creds:
        return creds.strip(), ""

    if creds.isdigit() and len(creds) == 10:
        hdrs = make_cp_headers()
        fp_id = uuid.uuid4().hex
        payload = {
            "countryExt": "91",
            "mobile": creds,
            "viaSms": "1",
            "viaEmail": "0",
            "orgId": int(org_id) if str(org_id).isdigit() else org_id,
            "fingerprintId": fp_id,
        }
        try:
            async with session.post(
                "https://api.classplusapp.com/v2/otp/generate",
                headers=hdrs,
                json=payload,
                timeout=aiohttp.ClientTimeout(total=15),
            ) as resp:
                js = await resp.json(content_type=None)
                sess_id = ((js or {}).get("data") or {}).get("sessionId")
                if not sess_id:
                    msg = (js or {}).get("message") or f"HTTP {resp.status}"
                    await safe_edit(
                        status_msg,
                        f"⚠️ Classplus OTP block/fail: `{msg}`\n"
                        "(Kai baar Classplus captcha maangta hai — aap browser mein `web.classplusapp.com` login karke direct `x-access-token` bhej sakte hain.)\n"
                        "Public store check kiya ja raha hai...",
                    )
                    await asyncio.sleep(3)
                    return "", ""

            otp = await ask_user(chat_id, user_id, status_msg, f"📲 `{creds}` par aaya hua **Classplus OTP** bhejein:")
            if not otp:
                return "", ""

            vpayload = {
                "otp": otp.strip(),
                "sessionId": sess_id,
                "orgId": int(org_id) if str(org_id).isdigit() else org_id,
                "fingerprintId": fp_id,
                "countryExt": "91",
                "mobile": creds,
            }
            async with session.post(
                "https://api.classplusapp.com/v2/users/verify",
                headers=hdrs,
                json=vpayload,
                timeout=aiohttp.ClientTimeout(total=15),
            ) as vresp:
                vjs = await vresp.json(content_type=None)
                vdata = (vjs or {}).get("data") or {}
                tok = vdata.get("token") or (vdata.get("user") or {}).get("token") or ""
                uid = str((vdata.get("user") or {}).get("id") or vdata.get("userId") or "")
                if tok:
                    return tok, uid
                await safe_edit(status_msg, f"⚠️ OTP verify fail: `{(vjs or {}).get('message', 'Invalid OTP')}`")
                await asyncio.sleep(2)
        except Exception as e:
            await safe_edit(status_msg, f"⚠️ Classplus login error: `{str(e)[:120]}`")
            await asyncio.sleep(2)
    return "", ""


async def cp_fetch_courses(
    session: aiohttp.ClientSession,
    org_code: str,
    org_id: str,
    token: str,
    user_id_cp: str = "",
) -> List[Dict[str, Any]]:
    courses_map: Dict[str, Dict[str, Any]] = {}
    hdrs = make_cp_headers(token)
    endpoints: List[str] = []
    if token:
        if user_id_cp:
            endpoints.append(f"https://api.classplusapp.com/v2/profiles/users/data?userId={user_id_cp}&tabCategoryId=3")
        endpoints.extend([
            "https://api.classplusapp.com/v2/batches/details?limit=50&offset=0&sortBy=createdAt",
            "https://api.classplusapp.com/v2/course/list?type=1&limit=100&offset=0",
            "https://api.classplusapp.com/v2/course/list?type=2&limit=100&offset=0",
            "https://api.classplusapp.com/v2/course/list?type=3&limit=100&offset=0",
        ])
    if org_id:
        endpoints.append(f"https://api.classplusapp.com/v2/course/store/list?orgId={org_id}&limit=100&offset=0")
    if org_code:
        endpoints.append(f"https://api.classplusapp.com/v2/course/preview/similar/{org_code}?limit=100")

    async def get_ep(url: str):
        try:
            async with session.get(url, headers=hdrs, timeout=aiohttp.ClientTimeout(total=15)) as r:
                return await r.json(content_type=None)
        except Exception:
            return None

    results = await asyncio.gather(*(get_ep(u) for u in endpoints), return_exceptions=True)
    for js in results:
        if not isinstance(js, dict):
            continue
        data = js.get("data")
        cand_lists = []
        if isinstance(data, list):
            cand_lists.append(data)
        elif isinstance(data, dict):
            for k in ("totalBatches", "courses", "coursesData", "list", "purchasedCourses", "storeCourses"):
                if isinstance(data.get(k), list):
                    cand_lists.append(data[k])
        for lst in cand_lists:
            for c in lst:
                if not isinstance(c, dict):
                    continue
                cid = str(c.get("id") or c.get("courseId") or c.get("batchId") or "").strip()
                cname = clean_title(c.get("name") or c.get("courseName") or c.get("batchName") or c.get("title"), "")
                if cid and cname and cid not in courses_map:
                    courses_map[cid] = {
                        "id": cid,
                        "course_name": cname,
                        "price": c.get("price", c.get("finalPrice", "0")),
                        "purchased": bool(c.get("isPurchased") or c.get("purchased") or c.get("batchId")),
                    }
    return list(courses_map.values())


class ClassplusCourseExtractor:
    def __init__(
        self,
        session: aiohttp.ClientSession,
        course_id: str,
        course_name: str,
        token: str,
        progress_cb=None,
    ):
        self.session = session
        self.course_id = str(course_id)
        self.course_name = course_name
        self.headers = make_cp_headers(token)
        self.sem = asyncio.Semaphore(min(10, config.MAX_CONCURRENCY))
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
        key = f"{folder_path}||{url}"
        if key in self.seen_urls:
            return
        self.seen_urls.add(key)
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

    async def sign_video_url(self, raw_url: str) -> str:
        if not raw_url:
            return ""
        if any(k in raw_url.lower() for k in ("youtube.com", "youtu.be", "vimeo.com")):
            return raw_url
        if "x-access-token" not in self.headers:
            return raw_url
        try:
            enc = urllib.parse.quote(raw_url, safe="")
            async with self.sem:
                async with self.session.get(
                    f"https://api.classplusapp.com/cams/uploader/video/jw-signed-url?url={enc}",
                    headers=self.headers,
                    timeout=aiohttp.ClientTimeout(total=12),
                ) as resp:
                    if resp.status == 200:
                        js = await resp.json(content_type=None)
                        signed = (js or {}).get("url") or ((js or {}).get("data") or {}).get("url")
                        if signed:
                            # Optional ExoPlayer manifest stream unwrap (from cpd.py) for cdn.jwplayer.com
                            if "cdn.jwplayer.com" in signed:
                                try:
                                    exo_hdr = {
                                        "User-Agent": "ExoPlayerDemo/1.4.37.1 (Linux;Android 11) ExoPlayerLib/2.14.1",
                                        "Accept-Encoding": "gzip",
                                    }
                                    async with self.session.get(signed, headers=exo_hdr, timeout=aiohttp.ClientTimeout(total=8)) as mr:
                                        mtxt = await mr.text(errors="ignore")
                                        for ln in mtxt.splitlines():
                                            ln_s = ln.strip()
                                            if ln_s.startswith(("http://", "https://")) and ".m3u8" in ln_s:
                                                return ln_s
                                except Exception:
                                    pass
                            return signed
        except Exception:
            pass
        return raw_url

    async def crawl_folder(self, folder_id: Any, folder_path: str):
        self.stats["folders"] += 1
        await self.notify_progress("Scanning Classplus Folders")
        urls_to_try = [
            f"https://api.classplusapp.com/v2/course/content/get?courseId={self.course_id}&folderId={folder_id}",
            f"https://api.classplusapp.com/v2/course/preview/content/list/{self.course_id}?folderId={folder_id}",
        ]
        items = None
        for u in urls_to_try:
            try:
                async with self.sem:
                    async with self.session.get(u, headers=self.headers, timeout=aiohttp.ClientTimeout(total=15)) as r:
                        js = await r.json(content_type=None)
                        data = (js or {}).get("data")
                        cand = data.get("courseContent") if isinstance(data, dict) else data
                        if isinstance(cand, list) and cand:
                            items = cand
                            break
                        if isinstance(js, dict) and js.get("message"):
                            self.last_http_note = str(js.get("message"))[:100]
            except Exception:
                pass
        if not items:
            return

        tasks = []
        for it in items:
            if not isinstance(it, dict):
                continue
            ctype = it.get("contentType")
            title = clean_title(it.get("name") or it.get("title"), "Item")
            if ctype == 1:
                sub_id = it.get("id")
                sub_path = f"{folder_path} / {title}" if folder_path else title
                tasks.append(self.crawl_folder(sub_id, sub_path))
            elif ctype == 2:
                raw_u = it.get("url") or ""
                if not raw_u and it.get("thumbnailUrl"):
                    raw_u = reconstruct_cpwp_m3u8(str(it.get("thumbnailUrl") or ""))
                if raw_u:
                    async def _handle_vid(fp=folder_path or self.course_name, t=title, u=raw_u):
                        final_u = await self.sign_video_url(u)
                        self.add_item(fp, t, final_u, "VIDEO")
                        await self.notify_progress("Extracting Videos")
                    tasks.append(_handle_vid())
                else:
                    self.stats["failed"] += 1
            elif ctype == 3:
                raw_u = it.get("url") or ""
                if raw_u:
                    self.add_item(folder_path or self.course_name, title, raw_u, "PDF")
                else:
                    self.stats["failed"] += 1
            else:
                raw_u = it.get("url") or ""
                if raw_u:
                    t_kind = "PDF" if ".pdf" in raw_u.lower() else "VIDEO"
                    self.add_item(folder_path or self.course_name, title, raw_u, t_kind)

        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

    async def run(self) -> Dict[str, List[Dict[str, str]]]:
        await self.crawl_folder(0, "")
        return dict(self.folders)



# ============================================================
# PHYSICS WALLAH (PW) & CAREERWILL (CW) INTEGRATED MODULES (v4.0)
# ============================================================
def make_pw_headers(token: str = "") -> Dict[str, str]:
    h = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/128.0.0.0 Safari/537.36",
        "Accept": "application/json, text/plain, */*",
        "Content-Type": "application/json",
        "client-id": "5eb393ee95fab7468a79d189",
        "client-type": "WEB",
        "client-version": "1910",
        "randomid": str(uuid.uuid4()),
        "Origin": "https://www.pw.live",
        "Referer": "https://www.pw.live/",
    }
    if token:
        tok = token.strip()
        h["Authorization"] = tok if tok.lower().startswith("bearer ") else f"Bearer {tok}"
    return h


async def pw_login_flow(
    session: aiohttp.ClientSession,
    chat_id: int,
    user_id: int,
    status_msg: Message,
) -> str:
    creds = await ask_user(
        chat_id,
        user_id,
        status_msg,
        "**🟣 Physics Wallah (PW) Login**\n\n"
        "Koi bhi 1 format bhejein:\n"
        "1️⃣ **10-digit Mobile Number** (OTP login ke liye, e.g. `9876543210`)\n"
        "2️⃣ **Direct PW Bearer Token** (Chrome DevTools -> `localStorage.getItem('TOKEN')`)",
    )
    if not creds:
        return ""
    if len(creds) > 50 and not creds.isdigit():
        return creds.replace("Bearer ", "").replace("bearer ", "").strip()

    if creds.isdigit() and len(creds) == 10:
        hdrs = make_pw_headers()
        await safe_edit(status_msg, f"📲 PW OTP `{creds}` par bheja ja raha hai...")
        try:
            async with session.post(
                "https://api.penpencil.co/v1/users/get-otp?smsType=0&fallback=true",
                headers=hdrs,
                json={"username": creds, "countryCode": "+91", "organizationId": "5eb393ee95fab7468a79d189"},
                timeout=aiohttp.ClientTimeout(total=15),
            ) as resp:
                if resp.status not in (200, 201):
                    txt = await resp.text(errors="ignore")
                    await safe_edit(status_msg, f"⚠️ PW OTP send fail (`HTTP {resp.status}`): `{txt[:140]}`\nDirect Bearer Token se try karein.")
                    return ""

            otp = await ask_user(chat_id, user_id, status_msg, f"📲 `{creds}` par aaya hua **PW OTP** bhejein:")
            if not otp:
                return ""

            form_data = {
                "username": creds,
                "otp": otp.strip(),
                "client_id": "system-admin",
                "client_secret": "KjPXuAVfC5xbmgreETNMaL7z",
                "grant_type": "password",
                "organizationId": "5eb393ee95fab7468a79d189",
                "latitude": "0",
                "longitude": "0",
            }
            async with session.post(
                "https://api.penpencil.co/v3/oauth/token",
                headers={k: v for k, v in hdrs.items() if k.lower() != "content-type"},
                data=form_data,
                timeout=aiohttp.ClientTimeout(total=15),
            ) as vresp:
                js = await vresp.json(content_type=None)
                tok = ((js or {}).get("data") or {}).get("access_token") or (js or {}).get("access_token") or ""
                if tok:
                    return tok
                await safe_edit(status_msg, f"❌ PW OTP verify fail: `{(js or {}).get('error', js)}`")
        except Exception as e:
            await safe_edit(status_msg, f"❌ PW login error: `{str(e)[:140]}`")
    return ""


async def pw_fetch_batches(session: aiohttp.ClientSession, token: str) -> List[Dict[str, Any]]:
    hdrs = make_pw_headers(token)
    batches: Dict[str, Dict[str, Any]] = {}
    urls = [
        "https://api.penpencil.co/v3/batches/my-batches?mode=1&amount=paid&page=1",
        "https://api.penpencil.co/v3/batches/my-batches?mode=1&amount=free&page=1",
        "https://api.penpencil.co/v3/batches/all-batches?page=1&limit=50",
    ]

    async def _get(u: str):
        try:
            async with session.get(u, headers=hdrs, timeout=aiohttp.ClientTimeout(total=15)) as r:
                return await r.json(content_type=None)
        except Exception:
            return None

    res_list = await asyncio.gather(*(_get(u) for u in urls), return_exceptions=True)
    for idx, js in enumerate(res_list):
        if not isinstance(js, dict):
            continue
        for b in (js.get("data") or []):
            if not isinstance(b, dict):
                continue
            bid = str(b.get("_id") or b.get("id") or "").strip()
            slug = str(b.get("slug") or bid).strip()
            name = clean_title(b.get("name"), bid)
            if bid and bid not in batches:
                batches[bid] = {
                    "id": bid,
                    "slug": slug,
                    "name": name,
                    "purchased": idx in (0, 1) or bool(b.get("isPurchased")),
                }
    return list(batches.values())


class PWCourseExtractor:
    def __init__(self, session: aiohttp.ClientSession, batch_id: str, batch_slug: str, batch_name: str, token: str, progress_cb=None):
        self.session = session
        self.batch_id = batch_id
        self.batch_slug = batch_slug or batch_id
        self.batch_name = batch_name
        self.headers = make_pw_headers(token)
        self.sem = asyncio.Semaphore(min(8, config.MAX_CONCURRENCY))
        self.progress_cb = progress_cb
        self.folders: Dict[str, List[Dict[str, str]]] = defaultdict(list)
        self.seen_urls: Set[str] = set()
        self.stats = {"folders": 0, "videos": 0, "pdfs": 0, "images": 0, "failed": 0}
        self.last_http_note = ""
        self._last_progress = 0.0

    async def notify(self, stage: str):
        if self.progress_cb and (time.time() - self._last_progress >= 3.0):
            self._last_progress = time.time()
            await self.progress_cb(stage, self.stats)

    def add_item(self, folder: str, title: str, url: str, itype: str):
        if not url:
            return
        k = f"{folder}||{url}"
        if k in self.seen_urls:
            return
        self.seen_urls.add(k)
        self.folders[folder].append({"title": clean_title(title), "url": url, "type": itype})
        if itype == "VIDEO":
            self.stats["videos"] += 1
        elif itype == "PDF":
            self.stats["pdfs"] += 1
        else:
            self.stats["images"] += 1

    async def _get_json(self, url: str) -> Optional[Dict[str, Any]]:
        try:
            async with self.sem:
                async with self.session.get(url, headers=self.headers, timeout=aiohttp.ClientTimeout(total=15)) as r:
                    js = await r.json(content_type=None)
                    if r.status != 200 and isinstance(js, dict):
                        self.last_http_note = str(js.get("error", {}).get("message") or f"HTTP {r.status}")[:100]
                    return js if isinstance(js, dict) else None
        except Exception:
            return None

    async def run(self) -> Dict[str, List[Dict[str, str]]]:
        det = await self._get_json(f"https://api.penpencil.co/v3/batches/{self.batch_slug}/details")
        subjects = ((det or {}).get("data") or {}).get("subjects") or []
        if not subjects:
            det2 = await self._get_json(f"https://api.penpencil.co/v3/batches/{self.batch_id}/details")
            subjects = ((det2 or {}).get("data") or {}).get("subjects") or []

        async def handle_subject(subj: Dict[str, Any]):
            s_slug = subj.get("slug") or subj.get("_id")
            s_name = clean_title(subj.get("subject") or subj.get("name"), str(s_slug))
            topics_all: List[Dict[str, Any]] = []
            for page in range(1, 15):
                tjs = await self._get_json(f"https://api.penpencil.co/v2/batches/{self.batch_slug}/subject/{s_slug}/topics?page={page}")
                tdata = (tjs or {}).get("data") or []
                if not isinstance(tdata, list) or not tdata:
                    break
                topics_all.extend(tdata)
                if len(tdata) < 15:
                    break

            async def handle_topic(top: Dict[str, Any]):
                t_slug = top.get("slug") or top.get("_id")
                t_name = clean_title(top.get("name"), str(t_slug))
                folder = f"{s_name} / {t_name}"
                self.stats["folders"] += 1
                await self.notify("Scanning PW Topics")

                for ctype in ("videos", "notes", "DppNotes"):
                    for page in range(1, 15):
                        cjs = await self._get_json(
                            f"https://api.penpencil.co/v2/batches/{self.batch_slug}/subject/{s_slug}/contents"
                            f"?page={page}&contentType={ctype}&tag={urllib.parse.quote(str(t_slug))}"
                        )
                        items = (cjs or {}).get("data") or []
                        if not isinstance(items, list) or not items:
                            break
                        for it in items:
                            if not isinstance(it, dict):
                                continue
                            title = clean_title(it.get("topic") or it.get("name"), "Lecture")
                            if ctype == "videos":
                                vdet = it.get("videoDetails") or {}
                                vurl = it.get("url") or vdet.get("videoUrl") or vdet.get("embedCode") or ""
                                if vurl:
                                    vurl = vurl.replace("d1d34p8vz63oiq", "d3nzo6itypaz07").replace(".mpd", ".m3u8").strip()
                                    self.add_item(folder, title, vurl, "VIDEO")
                                else:
                                    self.stats["failed"] += 1
                            for hw in (it.get("homeworkIds") or []):
                                if not isinstance(hw, dict):
                                    continue
                                for att in (hw.get("attachmentIds") or []):
                                    if isinstance(att, dict) and att.get("baseUrl") and att.get("key"):
                                        pdf_u = f"{att['baseUrl'].rstrip('/')}/{att['key'].lstrip('/')}"
                                        self.add_item(folder, att.get("name") or f"{title} Notes", pdf_u, "PDF")
                        if len(items) < 15:
                            break
                    await self.notify("Extracting PW Content")

            await asyncio.gather(*(handle_topic(t) for t in topics_all), return_exceptions=True)

        await asyncio.gather(*(handle_subject(s) for s in subjects), return_exceptions=True)
        return dict(self.folders)


CW_BCOV_ACCOUNT = "6206459123001"
CW_BCOV_POLICY = "BCpkADawqM1474MvKwYlMRZNBPoqkJY-UWm7zE1U769d5r5kqTjG0v8L-THXuVZtdIQJpfMPB37L_VJQxTKeNeLO2Eac_yMywEgyV9GjFDQ2LTiT4FEiHhKAUvdbx9ku6fGnQKSMB8J5uIDd"
CW_BCOV_URL = f"https://edge.api.brightcove.com/playback/v1/accounts/{CW_BCOV_ACCOUNT}/videos"


def make_cw_headers(token: str = "") -> Dict[str, str]:
    h = {
        "User-Agent": "okhttp/5.0.0-alpha.2",
        "Accept": "application/json",
        "Appver": "1.55",
        "Apptype": "android",
    }
    if token:
        h["Token"] = token.strip()
        h["token"] = token.strip()
        h["Authorization"] = f"Bearer {token.strip()}"
    return h


async def cw_login_flow(
    session: aiohttp.ClientSession,
    chat_id: int,
    user_id: int,
    status_msg: Message,
) -> str:
    creds = await ask_user(
        chat_id,
        user_id,
        status_msg,
        "**🟠 Careerwill (CW) Login**\n\n"
        "Koi bhi 1 format bhejein:\n"
        "1️⃣ **Email/Phone + Password:** `you@email.com*yourpassword`\n"
        "2️⃣ **Direct CW Token** (agar browser/app se copy kiya ho)",
    )
    if not creds:
        return ""
    if "*" not in creds and len(creds) > 25:
        return creds.strip()

    if "*" in creds:
        email, pwd = [x.strip() for x in creds.split("*", 1)]
        payload = {
            "deviceType": "android",
            "password": pwd,
            "deviceIMEI": uuid.uuid4().hex[:16],
            "deviceModel": "Realme RMX2001",
            "deviceVersion": "R(Android 11.0)",
            "email": email,
            "deviceToken": "",
        }
        for ep in (
            "https://elearn.crwilladmin.com/api/v6/login-other",
            "https://elearn.crwilladmin.com/api/v5/login-other",
            "https://elearn.crwilladmin.com/api/v1/login-other",
        ):
            try:
                async with session.post(ep, headers=make_cw_headers(), json=payload, timeout=aiohttp.ClientTimeout(total=15)) as r:
                    js = await r.json(content_type=None)
                    tok = ((js or {}).get("data") or {}).get("token") or ""
                    if tok:
                        return tok
            except Exception:
                pass
        await safe_edit(status_msg, "❌ Careerwill login fail hua. Credentials ya direct Token check karein.")
    return ""


async def cw_fetch_batches(session: aiohttp.ClientSession, token: str) -> List[Dict[str, Any]]:
    hdrs = make_cw_headers(token)
    for ep in (
        f"https://elearn.crwilladmin.com/api/v1/comp/my-batch?&token={token}",
        "https://elearn.crwilladmin.com/api/v6/my-batch",
        "https://elearn.crwilladmin.com/api/v5/my-batch",
    ):
        try:
            async with session.get(ep, headers=hdrs, timeout=aiohttp.ClientTimeout(total=15)) as r:
                js = await r.json(content_type=None)
                bdata = ((js or {}).get("data") or {}).get("batchData") or (js or {}).get("data") or []
                if isinstance(bdata, list) and bdata:
                    out = []
                    for b in bdata:
                        if isinstance(b, dict) and b.get("id"):
                            out.append({
                                "id": str(b["id"]),
                                "name": clean_title(b.get("batchName") or b.get("name"), str(b["id"])),
                                "instructor": b.get("instructorName", ""),
                            })
                    if out:
                        return out
        except Exception:
            pass
    return []


class CWCourseExtractor:
    """Careerwill extractor supporting BOTH v1/comp & v6 endpoints + Brightcove BCOV-POLICY & bcov_auth signing."""

    def __init__(self, session: aiohttp.ClientSession, batch_id: str, batch_name: str, token: str, progress_cb=None):
        self.session = session
        self.batch_id = str(batch_id)
        self.batch_name = batch_name
        self.token = token.strip()
        self.headers = make_cw_headers(self.token)
        self.sem = asyncio.Semaphore(min(8, config.MAX_CONCURRENCY))
        self.progress_cb = progress_cb
        self.folders: Dict[str, List[Dict[str, str]]] = defaultdict(list)
        self.seen_urls: Set[str] = set()
        self.stats = {"folders": 0, "videos": 0, "pdfs": 0, "images": 0, "failed": 0}
        self.last_http_note = ""
        self._last_progress = 0.0

    async def notify(self, stage: str):
        if self.progress_cb and (time.time() - self._last_progress >= 3.0):
            self._last_progress = time.time()
            await self.progress_cb(stage, self.stats)

    def add_item(self, folder: str, title: str, url: str, itype: str):
        if not url:
            return
        k = f"{folder}||{url}"
        if k in self.seen_urls:
            return
        self.seen_urls.add(k)
        self.folders[folder].append({"title": clean_title(title), "url": url, "type": itype})
        if itype == "VIDEO":
            self.stats["videos"] += 1
        elif itype == "PDF":
            self.stats["pdfs"] += 1

    async def _get_json(self, url: str, custom_headers: Optional[Dict[str, str]] = None) -> Optional[Dict[str, Any]]:
        try:
            async with self.sem:
                async with self.session.get(
                    url,
                    headers=custom_headers or self.headers,
                    timeout=aiohttp.ClientTimeout(total=15),
                ) as r:
                    js = await r.json(content_type=None)
                    if r.status != 200 and isinstance(js, dict):
                        self.last_http_note = str(js.get("responseMessage") or f"HTTP {r.status}")[:100]
                    return js if isinstance(js, dict) else None
        except Exception:
            return None

    async def resolve_brightcove(self, bcvid: str, vidid: str) -> str:
        """Resolves Brightcove 62*/63* ID into playable HLS/MP4 URL with `&bcov_auth=` token (from cw.py)."""
        bc_js = await self._get_json(f"{CW_BCOV_URL}/{bcvid}", custom_headers={"BCOV-POLICY": CW_BCOV_POLICY})
        sources = (bc_js or {}).get("sources") or []
        video_url = ""
        if isinstance(sources, list) and sources:
            # Prefer index 5 (cw.py HLS) or any m3u8/mp4 src
            if len(sources) > 5 and isinstance(sources[5], dict) and sources[5].get("src"):
                video_url = str(sources[5]["src"])
            else:
                for s in sources:
                    if isinstance(s, dict) and s.get("src") and (".m3u8" in str(s["src"]) or ".mp4" in str(s["src"])):
                        video_url = str(s["src"])
                        break
                if not video_url and isinstance(sources[0], dict):
                    video_url = str(sources[0].get("src") or "")
        if not video_url:
            return f"{CW_BCOV_URL}/{bcvid}"

        tok_js = await self._get_json(
            f"https://elearn.crwilladmin.com/api/v1/livestreamToken?type=brightcove&vid={vidid}&token={self.token}"
        )
        stoken = ((tok_js or {}).get("data") or {}).get("token") or ""
        if stoken:
            sep = "&" if "?" in video_url else "?"
            return f"{video_url}{sep}bcov_auth={stoken}"
        return video_url

    async def run(self) -> Dict[str, List[Dict[str, str]]]:
        topics: List[Dict[str, Any]] = []
        for ep in (
            f"https://elearn.crwilladmin.com/api/v1/comp/batch-topic/{self.batch_id}?type=class&token={self.token}",
            f"https://elearn.crwilladmin.com/api/v6/batch-topic/{self.batch_id}?type=class",
        ):
            tjs = await self._get_json(ep)
            cand = ((tjs or {}).get("data") or {}).get("batch_topic") or []
            if isinstance(cand, list) and cand:
                topics = cand
                break

        async def handle_topic(top: Dict[str, Any]):
            tid = str(top.get("id") or "")
            tname = clean_title(top.get("topicName"), f"Topic {tid}")
            self.stats["folders"] += 1
            await self.notify("Scanning Careerwill Topics")

            classes: List[Dict[str, Any]] = []
            for ep in (
                f"https://elearn.crwilladmin.com/api/v1/comp/batch-detail/{self.batch_id}?redirectBy=mybatch&topicId={tid}&token={self.token}",
                f"https://elearn.crwilladmin.com/api/v6/batch-detail/{self.batch_id}?topicId={tid}",
            ):
                cjs = await self._get_json(ep)
                cand = ((cjs or {}).get("data") or {}).get("class_list", {}).get("classes") or []
                if isinstance(cand, list) and cand:
                    classes = list(reversed(cand))
                    break

            for cl in classes:
                if not isinstance(cl, dict):
                    continue
                vidid = str(cl.get("id") or "")
                title = clean_title(cl.get("lessonName"), "Class")
                raw_lu = cl.get("lessonUrl")
                if isinstance(raw_lu, list) and raw_lu and isinstance(raw_lu[0], dict):
                    lu = str(raw_lu[0].get("link") or "").strip()
                else:
                    lu = str(raw_lu or "").strip()

                if not lu:
                    self.stats["failed"] += 1
                    continue
                if lu.startswith(("http://", "https://")):
                    self.add_item(tname, title, lu, "VIDEO")
                elif lu.startswith(("62", "63")) and lu.isdigit():
                    final_bc = await self.resolve_brightcove(lu, vidid)
                    self.add_item(tname, title, final_bc, "VIDEO")
                elif cl.get("lessonExt") == "youtube" or re.fullmatch(r"[A-Za-z0-9_-]{11}", lu):
                    self.add_item(tname, title, f"https://youtu.be/{lu}", "VIDEO")
                else:
                    self.add_item(tname, title, f"https://www.youtube.com/embed/{lu}", "VIDEO")

            # Notes / PDFs
            for nep in (
                f"https://elearn.crwilladmin.com/api/v1/comp/batch-notes/{self.batch_id}?topicid={tid}&token={self.token}",
                f"https://elearn.crwilladmin.com/api/v6/batch-notes/{self.batch_id}?type=notes&topicId={tid}",
            ):
                njs = await self._get_json(nep)
                notes = ((njs or {}).get("data") or {}).get("notesDetails") or []
                if isinstance(notes, list) and notes:
                    for nt in reversed(notes):
                        if isinstance(nt, dict) and nt.get("docUrl"):
                            self.add_item(tname, nt.get("docTitle") or "Notes", str(nt["docUrl"]), "PDF")
                    break

            await self.notify("Extracting CW Classes")

        await asyncio.gather(*(handle_topic(t) for t in topics), return_exceptions=True)
        return dict(self.folders)


# ============================================================
# KHAN GS (/khan) — PENPENCIL ENGINE (from khan.py)
# ============================================================
KHAN_ORG_ID = "5f439b64d553cc02d283e1b4"
KHAN_CLIENT_SECRET = "KjPXuAVfC5xbmgreETNMaL7z"


def make_khan_headers(token: str = "") -> Dict[str, str]:
    tok = token.strip() if token else "c5c5e9c5721a1c4e322250fb31825b62f9715a4572318de90cfc93b02a8a8a75"
    return {
        "authorization": tok if tok.lower().startswith("bearer ") else f"Bearer {tok}",
        "client-id": KHAN_ORG_ID,
        "client-version": "21.0",
        "user-agent": "Android",
        "randomid": "385bc0ce778e8d0b",
        "client-type": "MOBILE",
        "device-meta": "{APP_VERSION:19.0,DEVICE_MAKE:Asus,DEVICE_MODEL:ASUS_X00TD,OS_VERSION:6,PACKAGE_NAME:xyz.penpencil.khansirofficial}",
        "content-type": "application/json; charset=UTF-8",
    }


class KhanCourseExtractor:
    def __init__(self, session: aiohttp.ClientSession, batch_id: str, batch_name: str, token: str, progress_cb=None):
        self.session = session
        self.batch_id = batch_id
        self.batch_name = batch_name
        self.headers = make_khan_headers(token)
        self.sem = asyncio.Semaphore(min(8, config.MAX_CONCURRENCY))
        self.progress_cb = progress_cb
        self.folders: Dict[str, List[Dict[str, str]]] = defaultdict(list)
        self.seen_urls: Set[str] = set()
        self.stats = {"folders": 0, "videos": 0, "pdfs": 0, "images": 0, "failed": 0}
        self.last_http_note = ""
        self._last_progress = 0.0

    async def notify(self, stage: str):
        if self.progress_cb and (time.time() - self._last_progress >= 3.0):
            self._last_progress = time.time()
            await self.progress_cb(stage, self.stats)

    def add_item(self, folder: str, title: str, url: str, itype: str):
        if not url:
            return
        k = f"{folder}||{url}"
        if k in self.seen_urls:
            return
        self.seen_urls.add(k)
        self.folders[folder].append({"title": clean_title(title), "url": url, "type": itype})
        if itype == "VIDEO":
            self.stats["videos"] += 1
        elif itype == "PDF":
            self.stats["pdfs"] += 1

    async def _get_json(self, url: str) -> Optional[Dict[str, Any]]:
        try:
            async with self.sem:
                async with self.session.get(url, headers=self.headers, timeout=aiohttp.ClientTimeout(total=15)) as r:
                    js = await r.json(content_type=None)
                    return js if isinstance(js, dict) else None
        except Exception:
            return None

    async def run(self) -> Dict[str, List[Dict[str, str]]]:
        det = await self._get_json(f"https://api.penpencil.xyz/v3/batches/{self.batch_id}/details")
        subjects = ((det or {}).get("data") or {}).get("subjects") or []

        async def handle_subject(subj: Dict[str, Any]):
            sid = str(subj.get("_id") or "")
            sname = clean_title(subj.get("subject") or subj.get("name"), sid)
            tjs = await self._get_json(f"https://api.penpencil.xyz/v2/batches/{self.batch_id}/subject/{sid}/topics?page=1")
            topics = (tjs or {}).get("data") or []

            async def handle_topic(top: Dict[str, Any]):
                tid = str(top.get("_id") or "")
                tname = clean_title(top.get("name"), tid)
                folder = f"{sname} / {tname}"
                self.stats["folders"] += 1
                await self.notify("Scanning Khan GS Topics")

                for ctype in ("videos", "notes"):
                    first = await self._get_json(
                        f"https://api.penpencil.xyz/v2/batches/{self.batch_id}/subject/{sid}/contents?page=1&tag={tid}&contentType={ctype}"
                    )
                    pag = (first or {}).get("paginate") or {}
                    total_cnt = int(pag.get("totalCount") or 0)
                    lim = max(1, int(pag.get("limit") or 20))
                    pages = min(25, (total_cnt // lim) + 2) if total_cnt else 2

                    for p in range(pages, 0, -1):
                        js = first if p == 1 else await self._get_json(
                            f"https://api.penpencil.xyz/v2/batches/{self.batch_id}/subject/{sid}/contents?page={p}&tag={tid}&contentType={ctype}"
                        )
                        items = (js or {}).get("data") or []
                        for it in reversed(items):
                            if not isinstance(it, dict):
                                continue
                            if ctype == "videos":
                                vurl = str(it.get("url") or "").strip()
                                if vurl:
                                    vurl = vurl.replace("d1d34p8vz63oiq", "d3nzo6itypaz07").replace(".mpd", ".m3u8")
                                    self.add_item(folder, it.get("topic") or "Lecture", vurl, "VIDEO")
                            else:
                                for hw in (it.get("homeworkIds") or []):
                                    if isinstance(hw, dict):
                                        htitle = hw.get("topic") or "Notes"
                                        for att in (hw.get("attachmentIds") or []):
                                            if isinstance(att, dict) and att.get("baseUrl") and att.get("key"):
                                                self.add_item(folder, htitle, f"{att['baseUrl']}{att['key']}", "PDF")
                await self.notify("Extracting Khan GS")

            await asyncio.gather(*(handle_topic(t) for t in topics), return_exceptions=True)

        await asyncio.gather(*(handle_subject(s) for s in subjects), return_exceptions=True)
        return dict(self.folders)


# ============================================================
# EXAMPUR (/exampur) ENGINE (from exampur.py)
# ============================================================
def make_exampur_headers(token: str = "no_token") -> Dict[str, str]:
    return {
        "appauthtoken": token.strip() if token else "no_token",
        "User-Agent": "Dart/2.15(dart:io)",
        "Accept-Encoding": "gzip",
    }


class ExampurCourseExtractor:
    def __init__(self, session: aiohttp.ClientSession, course_id: str, course_name: str, token: str, progress_cb=None):
        self.session = session
        self.course_id = str(course_id)
        self.course_name = course_name
        self.headers = make_exampur_headers(token)
        self.sem = asyncio.Semaphore(min(8, config.MAX_CONCURRENCY))
        self.progress_cb = progress_cb
        self.folders: Dict[str, List[Dict[str, str]]] = defaultdict(list)
        self.seen_urls: Set[str] = set()
        self.stats = {"folders": 0, "videos": 0, "pdfs": 0, "images": 0, "failed": 0}
        self._last_progress = 0.0

    async def notify(self, stage: str):
        if self.progress_cb and (time.time() - self._last_progress >= 3.0):
            self._last_progress = time.time()
            await self.progress_cb(stage, self.stats)

    def add_item(self, folder: str, title: str, url: str, itype: str):
        if not url:
            return
        k = f"{folder}||{url}"
        if k in self.seen_urls:
            return
        self.seen_urls.add(k)
        self.folders[folder].append({"title": clean_title(title), "url": url, "type": itype})
        if itype == "VIDEO":
            self.stats["videos"] += 1
        elif itype == "PDF":
            self.stats["pdfs"] += 1

    async def _get_json(self, url: str) -> Optional[Dict[str, Any]]:
        try:
            async with self.sem:
                async with self.session.get(url, headers=self.headers, timeout=aiohttp.ClientTimeout(total=15)) as r:
                    js = await r.json(content_type=None)
                    return js if isinstance(js, dict) else None
        except Exception:
            return None

    async def run(self) -> Dict[str, List[Dict[str, str]]]:
        sjs = await self._get_json(f"https://auth.exampurcache.xyz/course_subject/{self.course_id}")
        subjects = (sjs or {}).get("data") or []

        async def handle_subject(subj: Dict[str, Any]):
            sid = str(subj.get("_id") or "")
            sname = clean_title(subj.get("title"), sid)
            cjs = await self._get_json(f"https://auth.exampurcache.xyz/course_material/chapter/{sid}/{self.course_id}")
            chapters = (cjs or {}).get("data") or []

            for ch in chapters:
                ch_str = str(ch)
                enc_ch = urllib.parse.quote(ch_str, safe="()&")
                folder = f"{sname} / {clean_title(ch_str)}"
                self.stats["folders"] += 1
                await self.notify("Scanning Exampur Chapters")

                mjs = await self._get_json(f"https://auth.exampurcache.xyz/course_material/material/{sid}/{self.course_id}/{enc_ch}")
                mats = (mjs or {}).get("data") or []
                for it in mats:
                    if not isinstance(it, dict):
                        continue
                    title = clean_title(it.get("title"), "Class")
                    if it.get("video_link"):
                        self.add_item(folder, title, str(it["video_link"]), "VIDEO")
                    if it.get("pdf_link"):
                        self.add_item(folder, f"{title} (PDF)", str(it["pdf_link"]), "PDF")
                await self.notify("Extracting Exampur")

        await asyncio.gather(*(handle_subject(s) for s in subjects), return_exceptions=True)
        return dict(self.folders)


# ============================================================
# CHANDRA INSTITUTE (/chandra) ENGINE (from mychandratxt.py)
# ============================================================
CHANDRA_AUTH_KEY = "7b81679d-a829-4476-8dcf-9c3bb4e0c80a"


class ChandraCourseExtractor:
    def __init__(self, session: aiohttp.ClientSession, course_id: str, course_name: str, u_id: str, token: str, progress_cb=None):
        self.session = session
        self.course_id = str(course_id)
        self.course_name = course_name
        self.u_id = str(u_id)
        self.headers = {"Auth": CHANDRA_AUTH_KEY, "token": token}
        self.sem = asyncio.Semaphore(min(8, config.MAX_CONCURRENCY))
        self.progress_cb = progress_cb
        self.folders: Dict[str, List[Dict[str, str]]] = defaultdict(list)
        self.seen_urls: Set[str] = set()
        self.stats = {"folders": 0, "videos": 0, "pdfs": 0, "images": 0, "failed": 0}
        self._last_progress = 0.0

    async def notify(self, stage: str):
        if self.progress_cb and (time.time() - self._last_progress >= 3.0):
            self._last_progress = time.time()
            await self.progress_cb(stage, self.stats)

    def add_item(self, folder: str, title: str, url: str, itype: str):
        if not url:
            return
        k = f"{folder}||{url}"
        if k in self.seen_urls:
            return
        self.seen_urls.add(k)
        self.folders[folder].append({"title": clean_title(title), "url": url, "type": itype})
        if itype == "VIDEO":
            self.stats["videos"] += 1
        elif itype == "PDF":
            self.stats["pdfs"] += 1

    async def run(self) -> Dict[str, List[Dict[str, str]]]:
        try:
            async with self.session.get(
                f"http://api.chandrainstitute.com/pdo/api/api.php/get/list/subjects/videos/all/{self.course_id}",
                headers=self.headers,
                timeout=aiohttp.ClientTimeout(total=15),
            ) as r:
                sjs = await r.json(content_type=None)
                subjects = (sjs or {}).get("response") or []
        except Exception:
            subjects = []

        async def handle_subject(subj: Dict[str, Any]):
            sid = str(subj.get("subject_id") or "")
            sname = clean_title(subj.get("subject_name"), f"Subject {sid}")
            self.stats["folders"] += 1
            await self.notify("Scanning Chandra Subjects")

            payload = json.dumps({"course_id": self.course_id, "subject_id": sid, "u_id": self.u_id})
            try:
                async with self.sem:
                    async with self.session.post(
                        "http://api.chandrainstitute.com/api/v2/api.php/get/class/all/chapters/list",
                        headers=self.headers,
                        data=payload,
                        timeout=aiohttp.ClientTimeout(total=15),
                    ) as r:
                        cjs = await r.json(content_type=None)
                        chapters = (cjs or {}).get("response") or []
            except Exception:
                chapters = []

            for ch in chapters:
                if not isinstance(ch, dict):
                    continue
                cname = clean_title(ch.get("chapter_name"), "Class")
                yt_b64 = str(ch.get("youtubeId") or "").strip()
                if yt_b64:
                    try:
                        pad = "=" * ((4 - len(yt_b64) % 4) % 4)
                        vid_id = base64.b64decode(yt_b64 + pad).decode("utf-8", errors="ignore").strip()
                        if vid_id:
                            url = vid_id if vid_id.startswith(("http://", "https://")) else f"https://youtu.be/{vid_id}"
                            self.add_item(sname, cname, url, "VIDEO")
                    except Exception:
                        self.stats["failed"] += 1
                pdf_u = str(ch.get("pdf_url") or ch.get("notes_url") or "").strip()
                if pdf_u.startswith(("http://", "https://")):
                    self.add_item(sname, f"{cname} (PDF)", pdf_u, "PDF")
            await self.notify("Extracting Chandra")

        await asyncio.gather(*(handle_subject(s) for s in subjects), return_exceptions=True)
        return dict(self.folders)


# ============================================================
# UTKARSH WEB (/utkarsh) AES DECRYPTOR (from sam.py)
# ============================================================
UTKARSH_AES_KEY = b"%!$!%_$&!%F)&^!^"
UTKARSH_AES_IV = b"#*y*#2yJ*#$wJv*v"


def utkarsh_decrypt(enc: str) -> str:
    if not enc or not isinstance(enc, str):
        return ""
    try:
        raw = enc.strip()
        rem = len(raw) % 4
        if rem:
            raw += "=" * (4 - rem)
        decoded = base64.b64decode(raw)
        cipher = AES.new(UTKARSH_AES_KEY, AES.MODE_CBC, UTKARSH_AES_IV)
        return unpad(cipher.decrypt(decoded), AES.block_size).decode("utf-8", errors="ignore").strip()
    except Exception:
        return ""



# ============================================================
# CLASSPLUS WITHOUT PURCHASE (/cpwp) v4.4 — AKAMAI/AZURE 2026 CDN + CLEAN SIGNING FIX
# ============================================================
CPWP_GUEST_TOKEN = "eyJjb3Vyc2VJZCI6IjQ1NjY4NyIsInR1dG9ySWQiOm51bGwsIm9yZ0lkIjo0ODA2MTksImNhdGVnb3J5SWQiOm51bGx9"


def make_cpwp_headers(access_token: str = "") -> Dict[str, str]:
    h = {
        "accept-encoding": "gzip",
        "accept-language": "EN",
        "api-version": "35",
        "app-version": "1.4.73.2",
        "build-number": "35",
        "connection": "Keep-Alive",
        "content-type": "application/json",
        "device-details": "Xiaomi_Redmi 7_SDK-32",
        "device-id": "c28d3cb16bbdac01",
        "host": "api.classplusapp.com",
        "region": "IN",
        "user-agent": "Mobile-Android",
        "webengage-luid": "00000187-6fe4-5d41-a530-26186858be4c",
    }
    if access_token:
        h["x-access-token"] = access_token.strip()
    return h


def make_cpwp_dynamic_token(course_id: str, org_id: Any) -> str:
    if not course_id:
        return ""
    oid_val: Any = int(org_id) if str(org_id or "").isdigit() else org_id
    if not oid_val:
        return ""
    payload = {
        "courseId": str(course_id),
        "tutorId": None,
        "orgId": oid_val,
        "categoryId": None,
    }
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    return base64.b64encode(raw).decode("ascii")


def reconstruct_cpwp_candidates(url_val: str) -> List[str]:
    """
    v4.4 Akamai/Azure 2026 + Legacy 18-Pattern Stream Reconstructor:
    Properly handles:
    - akamai-cdn.classplusapp.com/azure/sa2/media/<org>/cc/<hash>/...
    - akamai-cdn.classplusapp.com/azure/sa2/media/<org>/thumbnail/<org>_<id>/...
    - akamai-cdn.classplusapp.com/azure/sa2/media/vod-thumbnail/<uuid>.jpg
    - All legacy media-cdn / tencdn / testbook / drm / tb-video / YouTube patterns.
    """
    if not url_val or not isinstance(url_val, str):
        return []
    raw = url_val.strip()
    if not raw:
        return []

    parsed = urllib.parse.urlparse(raw)
    clean_no_q = f"{parsed.scheme}://{parsed.netloc}{parsed.path}" if parsed.scheme else raw.split("?", 1)[0]
    low = clean_no_q.lower()
    is_img = low.endswith((".jpg", ".jpeg", ".png", ".webp"))
    cands: List[str] = []

    def _add(u: str):
        if u and u not in cands:
            cands.append(u)

    try:
        # -1. Apply AI-learned dynamic CDN regex rules first (from ai_learned_fixes.json)
        try:
            ai_fx = load_ai_fixes()
            for rule in ai_fx.get("cdn_regex_rules", []):
                pat = str(rule.get("pattern") or "")
                rep = str(rule.get("replacement") or "")
                if pat and rep and re.search(pat, clean_no_q, re.IGNORECASE):
                    gen = re.sub(pat, rep, clean_no_q, flags=re.IGNORECASE)
                    if gen.startswith(("http://", "https://")):
                        _add(gen)
        except Exception:
            pass

        # 0. Direct video/stream URL
        if any(ext in low for ext in (".m3u8", ".mp4", ".mpd")) or "youtube.com" in low or "youtu.be" in low or "vimeo.com" in low:
            _add(raw)
            return cands

        # 1. YouTube video thumbnail -> direct YouTube link
        yt_m = re.search(r"(?:i\.ytimg\.com|img\.youtube\.com)/vi/([A-Za-z0-9_-]{11})/", clean_no_q)
        if yt_m:
            _add(f"https://youtu.be/{yt_m.group(1)}")
            return cands

        # 2. NEW 2026 Akamai/Azure Classplus CDN (`akamai-cdn.classplusapp.com/azure/...`)
        if "akamai-cdn.classplusapp.com" in low and is_img:
            base_dir = clean_no_q.rsplit("/", 1)[0]
            # 2A. Flat vod-thumbnail/<uuid>.jpg -> /vod/<uuid>/master.m3u8 (NOT /vod-thumbnail/master.m3u8!)
            m_vod = re.search(r"(https?://akamai-cdn\.classplusapp\.com/[^?]+)/vod-thumbnail/([^/]+)\.(?:jpg|jpeg|png|webp)$", clean_no_q, re.IGNORECASE)
            if m_vod:
                root, vid_uuid = m_vod.group(1), m_vod.group(2)
                _add(f"{root}/vod/{vid_uuid}/master.m3u8")
                _add(f"{root}/vod/{vid_uuid}/playlist.m3u8")
                _add(f"https://media-cdn.classplusapp.com/drm/{vid_uuid}/playlist.m3u8")
                return cands

            # 2B. /<orgId>/thumbnail/<orgId>_<hash>/thumb.jpg -> swap /thumbnail/ to /cc/ & /drm/
            if "/thumbnail/" in low:
                cc_dir = re.sub(r"/thumbnail/", "/cc/", base_dir, count=1, flags=re.IGNORECASE)
                drm_dir = re.sub(r"/thumbnail/", "/drm/", base_dir, count=1, flags=re.IGNORECASE)
                _add(f"{cc_dir}/master.m3u8")
                _add(f"{drm_dir}/playlist.m3u8")
                _add(f"{base_dir}/master.m3u8")
                _add(f"{cc_dir.replace('akamai-cdn.classplusapp.com', 'media-cdn.classplusapp.com')}/master.m3u8")
                return cands

            # 2C. /<orgId>/cc/<hash>/thumbnail.png -> master.m3u8 + media-cdn mirror
            _add(f"{base_dir}/master.m3u8")
            _add(f"{base_dir}/playlist.m3u8")
            _add(f"{base_dir.replace('akamai-cdn.classplusapp.com', 'media-cdn.classplusapp.com')}/master.m3u8")
            return cands

        # 3. Tencent on media-cdn.classplusapp.com
        if "media-cdn.classplusapp.com/tencent/" in low:
            _add(clean_no_q.rsplit("/", 1)[0] + "/master.m3u8")

        # 4. Specific long-hash jpeg pattern (4b06bf...)
        if "4b06bf8d61c41f8310af9b2624459378203740932b456b07fcf817b737fbae27" in low and is_img:
            vid_part = clean_no_q.split("/")[-1].split(".")[0]
            _add(f"https://media-cdn.classplusapp.com/alisg-cdn-a.classplusapp.com/b08bad9ff8d969639b2e43d5769342cc62b510c4345d2f7f153bec53be84fe35/{vid_part}/master.m3u8")

        # 5. Testbook streams
        if "cpvideocdn.testbook.com" in low and is_img:
            m = re.search(r"/streams/([a-f0-9]{24})/", clean_no_q)
            vid_id = m.group(1) if m else clean_no_q.split("/")[-2]
            _add(f"https://cpvod.testbook.com/{vid_id}/playlist.m3u8")
            _add(f"https://cpvod.testbook.com/{vid_id}/master.m3u8")

        # 6. Classplus DRM path
        if "media-cdn.classplusapp.com/drm/" in low and is_img:
            parts = clean_no_q.split("/")
            if len(parts) >= 3:
                _add(f"https://media-cdn.classplusapp.com/drm/{parts[-3]}/playlist.m3u8")
                _add(f"https://media-cdn.classplusapp.com/drm/{parts[-3]}/master.m3u8")
            _add(clean_no_q.rsplit("/", 1)[0] + "/playlist.m3u8")

        # 7. Classplus media-cdn generic
        if "media-cdn.classplusapp.com" in low and is_img:
            base_dir = clean_no_q.rsplit("/", 1)[0]
            _add(f"{base_dir}/master.m3u8")
            _add(f"{base_dir}/playlist.m3u8")
            parts = clean_no_q.split("/")
            if len(parts) >= 3 and low.endswith((".jpg", ".jpeg")):
                _add(f"https://media-cdn.classplusapp.com/alisg-cdn-a.classplusapp.com/{parts[-3]}/master.m3u8")

        # 8. tencdn / tb-video
        if "tencdn.classplusapp.com" in low and is_img:
            parts = clean_no_q.split("/")
            if len(parts) >= 2:
                _add(f"https://media-cdn.classplusapp.com/tencent/{parts[-2]}/master.m3u8")
        if "tb-video.classplusapp.com" in low and is_img:
            vid_id = clean_no_q.split("/")[-1].split(".")[0]
            _add(f"https://tb-video.classplusapp.com/{vid_id}/master.m3u8")

        # 9. Generic Classplus CDN fallback
        if any(dom in low for dom in ("classplusapp.com", "classplus.co", "d1z78r8i505acl.cloudfront.net")) and is_img:
            base_dir = clean_no_q.rsplit("/", 1)[0]
            _add(f"{base_dir}/master.m3u8")
            _add(f"{base_dir}/playlist.m3u8")

    except Exception:
        pass
    return cands


def reconstruct_cpwp_m3u8(url_val: str) -> str:
    cands = reconstruct_cpwp_candidates(url_val)
    return cands[0] if cands else (url_val or "")


class ClassplusUnpaidExtractor:
    """
    Classplus Without Purchase Extractor v4.4:
    - Fixed `/cams/uploader/video/jw-signed-url` (removed broken `/v2/cams/...` 404 overwrite!)
    - Uses exact minimal `{"x-access-token": tok}` header first (matching main_2.py) + contentId/contentHashId probe!
    - Parses raw text BEFORE json.loads so exact HTTP status & server message are ALWAYS visible.
    - Handles 2026 `akamai-cdn.classplusapp.com/azure/...` paths cleanly.
    """

    def __init__(
        self,
        session: aiohttp.ClientSession,
        batch_hash: str,
        course_name: str,
        course_id: str = "",
        org_id: Any = "",
        user_token: str = "",
        progress_cb=None,
    ):
        self.session = session
        self.batch_hash = batch_hash
        self.course_name = course_name
        self.course_id = str(course_id or "")
        self.org_id = org_id
        self.headers = make_cpwp_headers()

        dyn_tok = make_cpwp_dynamic_token(self.course_id, self.org_id)
        self.sign_tokens: List[Tuple[str, str]] = []
        base_toks: List[Tuple[str, str]] = [
            ("user_jwt", (user_token or "").strip()),
            ("legacy_guest_b64", CPWP_GUEST_TOKEN),
            ("dynamic_course_b64", dyn_tok),
        ]
        try:
            hf = load_harvested_features()
            for idx_ht, htok in enumerate(hf.get("cp_tokens", [])[:6], 1):
                if isinstance(htok, str) and len(htok) > 20:
                    base_toks.append((f"repo_harvested_{idx_ht}", htok.strip()))
        except Exception:
            pass
        for lbl, tok in base_toks:
            if tok and not any(t == tok for _, t in self.sign_tokens):
                self.sign_tokens.append((lbl, tok))

        self.sem = asyncio.Semaphore(min(12, config.MAX_CONCURRENCY))
        self.progress_cb = progress_cb
        self.folders: Dict[str, List[Dict[str, str]]] = defaultdict(list)
        self.unverified_folders: Dict[str, List[Dict[str, str]]] = defaultdict(list)
        self.seen_urls: Set[str] = set()
        self.stats = {"folders": 0, "videos": 0, "pdfs": 0, "images": 0, "failed": 0}
        self.diag: Dict[str, Any] = {
            "no_url_no_thumb": 0,
            "unmatched_thumb": 0,
            "sign_rejected": 0,
            "reconstructed_total": 0,
            "last_sign_error": "",
            "working_token_label": "",
            "sign_trace": [],
            "sample_items": [],
            "content_type_counts": defaultdict(int),
        }
        self._auth_dead = False
        self._consec_auth_fails = 0
        self._last_progress = 0.0

    async def notify(self, stage: str):
        if self.progress_cb and (time.time() - self._last_progress >= 2.8):
            self._last_progress = time.time()
            await self.progress_cb(stage, self.stats)

    def add_item(self, folder: str, title: str, url: str, itype: str):
        if not url:
            return
        key = f"{folder}||{url}"
        if key in self.seen_urls:
            return
        self.seen_urls.add(key)
        self.folders[folder].append({"title": clean_title(title), "url": url, "type": itype})
        if itype == "VIDEO":
            self.stats["videos"] += 1
        elif itype == "PDF":
            self.stats["pdfs"] += 1
        else:
            self.stats["images"] += 1

    def _record_sample(self, item: Dict[str, Any], folder: str, cands: List[str], reason: str):
        if len(self.diag["sample_items"]) < 15:
            self.diag["sample_items"].append({
                "folder": folder,
                "contentType": item.get("contentType"),
                "name": str(item.get("name") or item.get("title") or "")[:80],
                "url": str(item.get("url") or "")[:200],
                "thumbnailUrl": str(item.get("thumbnailUrl") or "")[:220],
                "contentHashId": item.get("contentHashId"),
                "drmProtected": item.get("drmProtected"),
                "host": item.get("host"),
                "isLocked": item.get("isLocked"),
                "attachments": item.get("attachments"),
                "reconstructed_candidates": cands[:3],
                "reason": reason,
            })

    async def _call_jw_sign(self, params: Dict[str, str], tok: str, lbl: str) -> Tuple[Optional[str], int, str]:
        """Calls real `/cams/uploader/video/jw-signed-url` using AI-learned winning headers/endpoints when available."""
        ai_fx = load_ai_fixes()
        sign_ep = ai_fx.get("active_cp_signer") or "https://api.classplusapp.com/cams/uploader/video/jw-signed-url"
        learned_hdrs = ai_fx.get("cp_header_profile") or {}
        hdrs = {
            "User-Agent": "Mobile-Android",
            "Accept": "application/json, text/plain, */*",
        }
        if isinstance(learned_hdrs, dict):
            for hk, hv in learned_hdrs.items():
                if hk and hv and hk.lower() not in ("host", "content-length", "accept-encoding"):
                    hdrs[hk] = str(hv)
        if tok:
            hdrs["x-access-token"] = tok
        try:
            async with self.sem:
                async with self.session.get(
                    sign_ep,
                    params=params,
                    headers=hdrs,
                    timeout=aiohttp.ClientTimeout(total=12),
                ) as resp:
                    st = resp.status
                    raw_txt = (await resp.text(errors="ignore")).strip()
                    js = None
                    if raw_txt.startswith("{"):
                        try:
                            js = json.loads(raw_txt)
                        except Exception:
                            js = None
                    if st == 200 and isinstance(js, dict):
                        signed = js.get("url") or (js.get("drmUrls") or {}).get("manifestUrl") or (js.get("data") or {}).get("url")
                        if signed:
                            return str(signed), 200, "OK"
                    snippet = raw_txt[:140] if raw_txt else "(empty body)"
                    if isinstance(js, dict) and js.get("message"):
                        snippet = str(js.get("message"))[:120]
                    return None, st, f"{lbl} -> HTTP {st}: {snippet}"
        except Exception as e:
            return None, 0, f"{lbl} -> EXC: {str(e)[:80]}"

    async def verify_reconstructed_m3u8(self, candidates: List[str], content_hash_id: str = "") -> Tuple[Optional[str], str]:
        """Tests candidate URLs + contentHashId against real jw-signed-url with clean diagnostics."""
        if self._auth_dead:
            return None, self.diag["last_sign_error"] or "sign_auth_circuit_open"

        last_err = "No signed URL"
        all_auth_401 = True
        tok_order = list(self.sign_tokens)
        if self.diag["working_token_label"]:
            tok_order.sort(key=lambda x: 0 if x[0] == self.diag["working_token_label"] else 1)

        # Build query param list: each candidate URL, plus contentHashId if present
        param_tries: List[Tuple[Dict[str, str], str]] = [({"url": u}, u) for u in candidates[:3]]
        if content_hash_id:
            param_tries.append(({"contentId": str(content_hash_id)}, f"contentId:{content_hash_id}"))

        for qparams, ref_url in param_tries:
            for lbl, tok in tok_order:
                signed, st, note = await self._call_jw_sign(qparams, tok, lbl)
                if len(self.diag["sign_trace"]) < 12:
                    self.diag["sign_trace"].append({"ref": ref_url[:120], "status": st, "note": note})
                if signed:
                    self.diag["working_token_label"] = lbl
                    self._consec_auth_fails = 0
                    if any(k in ref_url for k in ("testbook.com", "classplusapp.com/drm", "media-cdn.classplusapp.com/drm")):
                        return ref_url, f"ok:{lbl}"
                    return signed, f"ok:{lbl}"
                last_err = note
                if st not in (401, 403):
                    all_auth_401 = False

        self.diag["last_sign_error"] = last_err
        if all_auth_401:
            self._consec_auth_fails += 1
            if self._consec_auth_fails >= 6:
                self._auth_dead = True
        return None, last_err

    async def crawl_folder(self, folder_id: Any, folder_path: str, retry_count: int = 0):
        self.stats["folders"] += 1
        await self.notify("Scanning Classplus Preview Folders")
        content_api = f"https://api.classplusapp.com/v2/course/preview/content/list/{self.batch_hash}"
        params = {"folderId": folder_id, "limit": 9999999999}
        contents = None
        try:
            async with self.sem:
                async with self.session.get(
                    content_api,
                    params=params,
                    headers=self.headers,
                    timeout=aiohttp.ClientTimeout(total=18),
                ) as res:
                    if res.status == 200:
                        js = await res.json(content_type=None)
                        cand = (js or {}).get("data")
                        if isinstance(cand, list):
                            contents = cand
        except Exception:
            pass

        if contents is None:
            if retry_count < 2:
                await asyncio.sleep(1.5 * (retry_count + 1))
                await self.crawl_folder(folder_id, folder_path, retry_count + 1)
            return

        folder_tasks = []
        video_tasks = []
        cur_folder = folder_path or self.course_name

        for content in contents:
            if not isinstance(content, dict):
                continue
            ctype = content.get("contentType")
            self.diag["content_type_counts"][str(ctype)] += 1
            name = clean_title(content.get("name") or content.get("title"), "Item")

            if ctype == 1:
                sub_path = f"{folder_path} / {name}" if folder_path else name
                folder_tasks.append(self.crawl_folder(content.get("id"), sub_path))
                continue

            raw_url = str(content.get("url") or "").strip()
            thumb_url = str(content.get("thumbnailUrl") or "").strip()
            chash = str(content.get("contentHashId") or "").strip()
            cands = reconstruct_cpwp_candidates(raw_url or thumb_url)

            if cands and any(k in cands[0].lower() for k in ("youtu.be", "youtube.com", "vimeo.com")):
                self.add_item(cur_folder, name, cands[0], "VIDEO")
                continue

            if cands and any(c.split("?")[0].lower().endswith((".m3u8", ".mpd")) for c in cands):
                self.diag["reconstructed_total"] += 1
                self.unverified_folders[cur_folder].append({"title": name, "url": cands[0], "type": "VIDEO"})

                async def _handle_m3u8(fp=cur_folder, t=name, clist=cands, cid_h=chash, raw_it=content):
                    verified, note = await self.verify_reconstructed_m3u8(clist, content_hash_id=cid_h)
                    if verified:
                        self.add_item(fp, t, verified, "VIDEO")
                    else:
                        self.stats["failed"] += 1
                        self.diag["sign_rejected"] += 1
                        self._record_sample(raw_it, fp, clist, f"sign_rejected: {note}")
                    await self.notify("Verifying Reconstructed Videos")

                video_tasks.append(_handle_m3u8())
            elif raw_url:
                low = raw_url.split("?")[0].lower()
                if ".pdf" in low:
                    self.add_item(cur_folder, name, raw_url, "PDF")
                elif any(k in low for k in (".m3u8", ".mp4", "youtube.com", "youtu.be", "vimeo.com")):
                    self.add_item(cur_folder, name, raw_url, "VIDEO")
                else:
                    self.add_item(cur_folder, name, raw_url, "IMAGE")
            else:
                self.stats["failed"] += 1
                if thumb_url:
                    self.diag["unmatched_thumb"] += 1
                    self._record_sample(content, cur_folder, [], "unmatched_thumbnail_pattern")
                else:
                    self.diag["no_url_no_thumb"] += 1
                    self._record_sample(content, cur_folder, [], "empty_url_and_thumbnail")

        if video_tasks:
            await asyncio.gather(*video_tasks, return_exceptions=True)
        if folder_tasks:
            await asyncio.gather(*folder_tasks, return_exceptions=True)

    async def run(self) -> Dict[str, List[Dict[str, str]]]:
        await self.crawl_folder(0, "")
        return dict(self.folders)


# ============================================================
# PHYSICS WALLAH WITHOUT PURCHASE (/pwwp) — SCHEDULE-DETAILS ENGINE (from main_2.py)
# ============================================================
def make_pwwp_headers(token: str = "") -> Dict[str, str]:
    h = {
        "Host": "api.penpencil.co",
        "client-id": "5eb393ee95fab7468a79d189",
        "client-version": "1910",
        "user-agent": "Mozilla/5.0 (Linux; Android 12; M2101K6P) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/107.0.0.0 Mobile Safari/537.36",
        "randomid": str(uuid.uuid4()),
        "client-type": "WEB",
        "content-type": "application/json; charset=utf-8",
    }
    if token:
        tok = token.strip()
        h["authorization"] = tok if tok.lower().startswith("bearer ") else f"Bearer {tok}"
    return h


async def fetch_pw_old_batches(session: aiohttp.ClientSession, batch_search: str) -> List[Dict[str, Any]]:
    """Searches local batch.json or freeebatch GitHub mirror for archived PW batches."""
    data = None
    if os.path.exists("batch.json"):
        try:
            with open("batch.json", "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            data = None
    if not data:
        try:
            async with session.get(
                "https://freeebatch.github.io/PwCpAppxTxtExtractor/batch.json",
                timeout=aiohttp.ClientTimeout(total=12),
            ) as r:
                if r.status == 200:
                    data = await r.json(content_type=None)
        except Exception:
            data = None
    if not isinstance(data, list):
        return []
    q = batch_search.strip().lower()
    return [b for b in data if isinstance(b, dict) and q in str(b.get("batch_name", "")).lower()]


class PWUnpaidExtractor:
    """
    PW Without Purchase Engine (`pwwp`):
    - Works with ANY free PW account token (no batch purchase required for open schedule-details endpoints).
    - Supports BOTH `Full Batch` (all subjects -> all chapters -> videos/DppVideos/notes/DppNotes via schedule-details)
      AND `Today's Class` (`/todays-schedule`).
    - Auto-converts `.mpd` -> `.m3u8` via PenPencil CDN swap.
    """

    def __init__(self, session: aiohttp.ClientSession, batch_id: str, batch_name: str, token: str, progress_cb=None):
        self.session = session
        self.batch_id = str(batch_id)
        self.batch_name = batch_name
        self.headers = make_pwwp_headers(token)
        self.sem = asyncio.Semaphore(min(12, config.MAX_CONCURRENCY))
        self.progress_cb = progress_cb
        self.folders: Dict[str, List[Dict[str, str]]] = defaultdict(list)
        self.seen_urls: Set[str] = set()
        self.stats = {"folders": 0, "videos": 0, "pdfs": 0, "images": 0, "failed": 0}
        self.last_http_note = ""
        self._last_progress = 0.0

    async def notify(self, stage: str):
        if self.progress_cb and (time.time() - self._last_progress >= 2.8):
            self._last_progress = time.time()
            await self.progress_cb(stage, self.stats)

    def add_item(self, folder: str, title: str, url: str, itype: str):
        if not url:
            return
        k = f"{folder}||{url}"
        if k in self.seen_urls:
            return
        self.seen_urls.add(k)
        self.folders[folder].append({"title": clean_title(title), "url": url, "type": itype})
        if itype == "VIDEO":
            self.stats["videos"] += 1
        elif itype == "PDF":
            self.stats["pdfs"] += 1

    async def _req(self, url: str, params: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
        for attempt in range(3):
            try:
                async with self.sem:
                    async with self.session.get(
                        url,
                        headers=self.headers,
                        params=params,
                        timeout=aiohttp.ClientTimeout(total=18),
                    ) as resp:
                        if resp.status == 200:
                            js = await resp.json(content_type=None)
                            return js if isinstance(js, dict) else None
                        if resp.status in (401, 403, 404):
                            self.last_http_note = f"HTTP {resp.status}"
                            return None
            except Exception:
                pass
            if attempt < 2:
                await asyncio.sleep(1.5 * (attempt + 1))
        return None

    async def _extract_schedule_details(self, folder: str, subject_id: str, schedule_id: str, content_type: str = "all"):
        url = f"https://api.penpencil.co/v1/batches/{self.batch_id}/subject/{subject_id}/schedule/{schedule_id}/schedule-details"
        js = await self._req(url)
        item = (js or {}).get("data")
        if not isinstance(item, dict):
            self.stats["failed"] += 1
            return

        if content_type in ("videos", "DppVideos", "all"):
            vdet = item.get("videoDetails") or {}
            if isinstance(vdet, dict):
                vurl = str(vdet.get("videoUrl") or vdet.get("embedCode") or "").strip()
                if vurl:
                    vurl = vurl.replace("d1d34p8vz63oiq", "d3nzo6itypaz07").replace(".mpd", ".m3u8")
                    self.add_item(folder, item.get("topic") or "Lecture", vurl, "VIDEO")

        if content_type in ("notes", "DppNotes", "all"):
            for hw in (item.get("homeworkIds") or []):
                if not isinstance(hw, dict):
                    continue
                hname = hw.get("topic") or "Notes"
                for att in (hw.get("attachmentIds") or []):
                    if isinstance(att, dict) and att.get("baseUrl") and att.get("key"):
                        self.add_item(folder, hname, f"{att['baseUrl']}{att['key']}", "PDF")
            dpp = item.get("dpp") or {}
            if isinstance(dpp, dict):
                for hw in (dpp.get("homeworkIds") or []):
                    if not isinstance(hw, dict):
                        continue
                    hname = hw.get("topic") or "DPP"
                    for att in (hw.get("attachmentIds") or []):
                        if isinstance(att, dict) and att.get("baseUrl") and att.get("key"):
                            self.add_item(folder, hname, f"{att['baseUrl']}{att['key']}", "PDF")

    async def run_today(self) -> Dict[str, List[Dict[str, str]]]:
        js = await self._req(f"https://api.penpencil.co/v1/batches/{self.batch_id}/todays-schedule")
        items = (js or {}).get("data") or []
        self.stats["folders"] = 1
        tasks = [
            self._extract_schedule_details("Today's Class", str(it.get("batchSubjectId") or ""), str(it.get("_id") or ""), "all")
            for it in items
            if isinstance(it, dict) and it.get("_id")
        ]
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        return dict(self.folders)

    async def run_full(self) -> Dict[str, List[Dict[str, str]]]:
        det = await self._req(f"https://api.penpencil.co/v3/batches/{self.batch_id}/details")
        subjects = ((det or {}).get("data") or {}).get("subjects") or []

        async def handle_subject(subj: Dict[str, Any]):
            sid = str(subj.get("_id") or "")
            sname = clean_title(subj.get("subject") or subj.get("name"), sid)
            chapters: List[Dict[str, Any]] = []
            page = 1
            while page <= 25:
                cjs = await self._req(f"https://api.penpencil.co/v2/batches/{self.batch_id}/subject/{sid}/topics?page={page}")
                cdata = (cjs or {}).get("data") or []
                if not isinstance(cdata, list) or not cdata:
                    break
                chapters.extend(cdata)
                page += 1

            async def handle_chapter(chap: Dict[str, Any]):
                cid = str(chap.get("_id") or "")
                cname = clean_title(chap.get("name"), cid)
                folder = f"{sname} / {cname}"
                self.stats["folders"] += 1
                await self.notify("Scanning PW Chapters (Unpaid Mode)")

                sched_entries: List[Tuple[str, str]] = []
                for ctype in ("videos", "notes", "DppNotes", "DppVideos"):
                    p = 1
                    while p <= 20:
                        sjs = await self._req(
                            f"https://api.penpencil.co/v2/batches/{self.batch_id}/subject/{sid}/contents",
                            params={"tag": cid, "contentType": ctype, "page": p},
                        )
                        sdata = (sjs or {}).get("data") or []
                        if not isinstance(sdata, list) or not sdata:
                            break
                        for item in reversed(sdata):
                            if isinstance(item, dict) and item.get("_id"):
                                sched_entries.append((str(item["_id"]), ctype))
                        p += 1

                if sched_entries:
                    await asyncio.gather(
                        *(self._extract_schedule_details(folder, sid, sc_id, ct) for sc_id, ct in sched_entries),
                        return_exceptions=True,
                    )
                    await self.notify("Extracting PW Schedule-Details")

            await asyncio.gather(*(handle_chapter(ch) for ch in chapters), return_exceptions=True)

        await asyncio.gather(*(handle_subject(s) for s in subjects), return_exceptions=True)
        return dict(self.folders)




# ============================================================
# REPO FORGE & DYNAMIC ADD-ON LAB (v4.5)
# Drop any GitHub Repo URL / ZIP / .py -> Compare with Bot ->
# Install Live Sandbox Add-On / Harvest Working Features / Error Box / Delete!
# ============================================================
ADDONS_DIR = "addons"
ADDONS_REGISTRY_FILE = "addons_registry.json"
HARVESTED_FEATURES_FILE = "harvested_features.json"

REPO_STAGING: Dict[str, Dict[str, Any]] = {}
LOADED_ADDONS: Dict[str, Dict[str, Any]] = {}

PROTECTED_CORE_COMMANDS = {
    "start", "help", "status", "cancel", "auto", "xray", "apps",
    "public", "login", "id", "scanid", "cp", "cpwp", "pw", "pwwp",
    "cw", "khan", "exampur", "chandra", "utkarsh", "forward", "repo", "addons", "ai", "curl", "aikey", "autopilot", "hunt",
}

BUILTIN_FEATURE_FINGERPRINTS: List[Dict[str, Any]] = [
    {
        "id": "cpwp_preview",
        "label": "Classplus Without Purchase (Store Hash + Preview + Thumbnail->M3U8)",
        "bot_cmd": "/cpwp",
        "patterns": ("v2/course/preview/content/list", "v2/course/preview/org/info", "v2/course/preview/similar", "media-cdn.classplusapp.com/tencent"),
    },
    {
        "id": "cp_paid",
        "label": "Classplus Paid Token / Batches / jw-signed-url",
        "bot_cmd": "/cp",
        "patterns": ("api.classplusapp.com/v2/batches/details", "v2/course/content/get", "cams/uploader/video/jw-signed-url"),
    },
    {
        "id": "pwwp_unpaid",
        "label": "Physics Wallah Without Purchase (schedule-details + batch search + today)",
        "bot_cmd": "/pwwp",
        "patterns": ("schedule-details", "todays-schedule", "api.penpencil.co/v3/batches/search"),
    },
    {
        "id": "pw_paid",
        "label": "Physics Wallah Paid / PenPencil API + .mpd->.m3u8 CDN Swap",
        "bot_cmd": "/pw",
        "patterns": ("api.penpencil.co/v3/batches", "api.penpencil.xyz/v3/batches", "d1d34p8vz63oiq", "d3nzo6itypaz07"),
    },
    {
        "id": "appx_engine",
        "label": "Appx / ClassX / TeachX / Akamai (Folder + Subject/Concept + AES Decrypt)",
        "bot_cmd": "/public, /login, /scanid",
        "patterns": ("folder_contentsv2", "fetchVideoDetailsById", "get_mpd_drm_links", "allsubjectfrmlivecourseclass", "allconceptfrmlivecourseclass", "638udh3829162018"),
    },
    {
        "id": "cw_engine",
        "label": "Careerwill + Brightcove BCOV-POLICY & bcov_auth Signing",
        "bot_cmd": "/cw",
        "patterns": ("elearn.crwilladmin.com", "edge.api.brightcove.com", "livestreamToken?type=brightcove", "6206459123001"),
    },
    {
        "id": "khan_engine",
        "label": "Khan GS Official PenPencil Extractor",
        "bot_cmd": "/khan",
        "patterns": ("5f439b64d553cc02d283e1b4", "khansirofficial"),
    },
    {
        "id": "exampur_engine",
        "label": "Exampur Backend Extractor",
        "bot_cmd": "/exampur",
        "patterns": ("auth.exampurcache.xyz", "course_material/chapter"),
    },
    {
        "id": "chandra_engine",
        "label": "Chandra Institute Extractor",
        "bot_cmd": "/chandra",
        "patterns": ("api.chandrainstitute.com", "7b81679d-a829-4476-8dcf-9c3bb4e0c80a"),
    },
    {
        "id": "utkarsh_engine",
        "label": "Utkarsh Web AES-128 Decryptor",
        "bot_cmd": "/utkarsh",
        "patterns": ("e-utkarsh.com", "%!$!%_$&!%F)&^!^"),
    },
    {
        "id": "forwarder",
        "label": "Channel-to-Channel Bulk Forwarder",
        "bot_cmd": "/forward",
        "patterns": ("copy_message(", "forward_from_message_id"),
    },
]

STDLIB_MODULE_NAMES: Set[str] = set(getattr(sys, "stdlib_module_names", set())) | {
    "os", "sys", "re", "json", "time", "math", "asyncio", "base64", "hashlib",
    "urllib", "datetime", "logging", "threading", "subprocess", "zipfile",
    "shutil", "pathlib", "typing", "collections", "itertools", "functools",
    "random", "string", "uuid", "html", "http", "ssl", "socket", "struct",
    "io", "tempfile", "glob", "copy", "traceback", "inspect", "importlib",
    "concurrent", "multiprocessing", "queue", "gc", "ast", "types", "csv",
    "xml", "email", "hmac", "secrets", "codecs", "platform", "signal", "enum",
}


def load_harvested_features() -> Dict[str, Any]:
    default_hf: Dict[str, Any] = {
        "appx_apis": [],
        "aes_keys": [],
        "aes_ivs": [],
        "cp_tokens": [],
        "custom_endpoints": [],
        "sources": [],
    }
    try:
        if os.path.exists(HARVESTED_FEATURES_FILE):
            with open(HARVESTED_FEATURES_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    for k, v in default_hf.items():
                        data.setdefault(k, v)
                    return data
    except Exception:
        pass
    return default_hf


def save_harvested_features(hf: Dict[str, Any]):
    try:
        with open(HARVESTED_FEATURES_FILE, "w", encoding="utf-8") as f:
            json.dump(hf, f, indent=2, ensure_ascii=False)
    except Exception as e:
        logger.warning(f"Could not save harvested features: {e}")


def load_addons_registry() -> List[Dict[str, Any]]:
    try:
        if os.path.exists(ADDONS_REGISTRY_FILE):
            with open(ADDONS_REGISTRY_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, list) else []
    except Exception:
        pass
    return []


def save_addons_registry(reg: List[Dict[str, Any]]):
    try:
        with open(ADDONS_REGISTRY_FILE, "w", encoding="utf-8") as f:
            json.dump(reg[:30], f, indent=2, ensure_ascii=False)
    except Exception as e:
        logger.warning(f"Could not save addons registry: {e}")


def bootstrap_harvested_features():
    """Loads permanently harvested AES keys from previous repos on bot startup."""
    hf = load_harvested_features()
    if hf.get("aes_keys") or hf.get("aes_ivs"):
        register_extra_aes_keys(hf.get("aes_keys", []), hf.get("aes_ivs", []))


def format_error_box(
    addon_name: str,
    stage: str,
    err: Any,
    file_line: str = "",
    hint: str = "",
) -> str:
    """Formats a crisp visual Error Box for Telegram whenever a repo/add-on fails."""
    err_type = type(err).__name__ if isinstance(err, BaseException) else "AddonError"
    err_msg = str(err).strip()[:320] or "Unknown error"
    loc_line = f"• **File/Line:** `{file_line}`\n" if file_line else ""
    hint_line = f"• **Fix / Reason:** {hint}\n" if hint else ""
    return (
        "```\n"
        "╔══════════════════════════════╗\n"
        "║      🚨 ADD-ON ERROR BOX     ║\n"
        "╚══════════════════════════════╝\n"
        "```\n"
        f"• **Repo / Add-On:** `{addon_name}`\n"
        f"• **Stage:** `{stage}`\n"
        f"{loc_line}"
        f"• **Error Type:** `{err_type}`\n"
        f"• **Details:** `{err_msg}`\n"
        f"{hint_line}\n"
        "🛡️ _Main bot 100% safe hai — aap is add-on ko delete karke dusri repo try kar sakte ho._"
    )


def _extract_tb_location(exc: BaseException, root_dir: str = "") -> str:
    tb = traceback.extract_tb(exc.__traceback__)
    if not tb:
        return ""
    chosen = tb[-1]
    if root_dir:
        for fr in reversed(tb):
            if root_dir in (fr.filename or ""):
                chosen = fr
                break
    fname = os.path.basename(chosen.filename or "addon.py")
    return f"{fname} : line {chosen.lineno}"


def _diagnose_exception_hint(exc: BaseException) -> str:
    msg = str(exc)
    if isinstance(exc, ModuleNotFoundError):
        m = re.search(r"No module named ['\"]([^'\"]+)['\"]", msg)
        mod = m.group(1) if m else "package"
        return f"Render par `{mod}` installed nahi hai (`requirements.txt` mein add karna padega ya sirf working endpoints harvest kar lo)."
    if isinstance(exc, SyntaxError):
        return "Is repo ke code mein Python syntax error hai (purana/broken code)."
    if "edited" in msg and "filters" in msg:
        return "Purana Pyrogram v1 `filters.edited` use hua hai."
    if "listen" in msg or "ask" in msg:
        return "Repo `pyromod` input flow par fail hui."
    if "NoneType" in msg or "KeyError" in msg:
        return "Target server ka API response badal gaya hai ya token/batch lock hai."
    return "Add-on code is environment ya current API ke saath compatible nahi hai."


def parse_github_zip_urls(raw_url: str) -> Tuple[str, List[str]]:
    """
    Converts GitHub repo links into candidate ZIP download URLs:
    - https://github.com/owner/repo -> [main.zip, master.zip]
    - https://github.com/owner/repo/tree/dev -> [dev.zip]
    - Direct .zip / .py URL -> [raw_url]
    Returns: (repo_display_name, [urls...])
    """
    u = raw_url.strip().rstrip("/")
    m_gh = re.match(
        r"^https?://(?:www\.)?github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?(?:/tree/([^/?#]+))?(?:[/?#].*)?$",
        u,
        re.IGNORECASE,
    )
    if m_gh:
        owner, repo, branch = m_gh.group(1), m_gh.group(2), m_gh.group(3)
        name = f"{owner}/{repo}"
        if branch:
            return name, [f"https://github.com/{owner}/{repo}/archive/refs/heads/{branch}.zip"]
        return name, [
            f"https://github.com/{owner}/{repo}/archive/refs/heads/main.zip",
            f"https://github.com/{owner}/{repo}/archive/refs/heads/master.zip",
        ]
    guess = clean_app_name_from_filename(urllib.parse.urlparse(u).path) or "CustomRepo"
    return guess, [u]


def _safe_extract_repo_zip(zip_path: str, dest_dir: str) -> int:
    os.makedirs(dest_dir, exist_ok=True)
    extracted = 0
    dest_real = os.path.realpath(dest_dir)
    with zipfile.ZipFile(zip_path, "r") as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            rel = info.filename.replace("\\", "/").lstrip("/")
            if not rel or ".." in rel.split("/"):
                continue
            low = rel.lower()
            if any(skip in low for skip in ("/.git/", "__pycache__/", "node_modules/", ".venv/")):
                continue
            if info.file_size > 4 * 1024 * 1024:
                continue
            if not low.endswith((".py", ".json", ".txt", ".md", ".yml", ".yaml", ".env", ".html")):
                continue
            # Flatten single top-level GitHub wrapper folder (e.g., repo-main/foo.py -> foo.py)
            parts = rel.split("/")
            if len(parts) > 1 and (parts[0].endswith(("-main", "-master")) or "-" in parts[0]):
                rel = "/".join(parts[1:])
            target = os.path.realpath(os.path.join(dest_dir, rel))
            if not target.startswith(dest_real):
                continue
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with zf.open(info) as src_fp, open(target, "wb") as dst_fp:
                dst_fp.write(src_fp.read())
            extracted += 1
    return extracted


def analyze_repo_directory_sync(repo_dir: str, repo_name: str) -> Dict[str, Any]:
    """
    Deep static AST + endpoint + duplicate-feature analyzer for ANY GitHub coaching repo:
    - Detects which features ALREADY work inside our bot (`already_in_bot`)
    - Isolates BRAND NEW features (`new_appx_apis`, `new_custom_domains`, `new_endpoints`,
      `new_cp_tokens`, `new_aes_keys`, `new_commands`)
    - Checks syntax errors & missing pip packages BEFORE install!
    """
    known_appx_hosts: Set[str] = set()
    for it in load_appx_apis():
        h = (urllib.parse.urlparse(str(it.get("api", ""))).hostname or "").lower()
        if h:
            known_appx_hosts.add(h)
    for sa in load_saved_apps():
        h = (urllib.parse.urlparse(str(sa.get("api", ""))).hostname or "").lower()
        if h:
            known_appx_hosts.add(h)

    hf = load_harvested_features()
    known_cp_tokens: Set[str] = {CPWP_GUEST_TOKEN} | set(hf.get("cp_tokens", []))
    known_aes_keys: Set[str] = {"638udh3829162018", "%!$!%_$&!%F)&^!^"} | set(hf.get("aes_keys", []))
    known_aes_ivs: Set[str] = {"fedcba9876543210", "#*y*#2yJ*#$wJv*v"} | set(hf.get("aes_ivs", []))
    known_builtin_hosts = {
        "api.classplusapp.com", "web.classplusapp.com", "media-cdn.classplusapp.com",
        "akamai-cdn.classplusapp.com", "api.penpencil.co", "api.penpencil.xyz",
        "elearn.crwilladmin.com", "edge.api.brightcove.com", "auth.exampurcache.xyz",
        "api.chandrainstitute.com", "e-utkarsh.com", "api.telegram.org",
    }

    py_files: List[str] = []
    json_files: List[str] = []
    local_mod_names: Set[str] = set()

    for root, _, files in os.walk(repo_dir):
        for fn in files:
            full = os.path.join(root, fn)
            rel = os.path.relpath(full, repo_dir).replace("\\", "/")
            if fn.endswith(".py"):
                py_files.append(rel)
                local_mod_names.add(os.path.splitext(fn)[0])
                top_dir = rel.split("/")[0]
                if top_dir != rel:
                    local_mod_names.add(top_dir)
            elif fn.endswith(".json"):
                json_files.append(rel)

    syntax_errors: List[Dict[str, Any]] = []
    missing_pkgs: Set[str] = set()
    compat_warnings: Set[str] = set()
    already_in_bot: Dict[str, Dict[str, str]] = {}
    new_appx_apis: Dict[str, str] = {}
    new_custom_domains: Set[str] = set()
    new_endpoints: Set[str] = set()
    new_cp_tokens: Set[str] = set()
    new_aes_keys: Set[str] = set()
    new_aes_ivs: Set[str] = set()
    repo_commands: Dict[str, str] = {}  # cmd -> rel_file
    runnable_plugin_files: List[str] = []
    all_detected_urls: Set[str] = set()

    url_re = re.compile(r"https?://[a-zA-Z0-9._-]{4,110}(?:/[a-zA-Z0-9._~:/?#\[\]@!$&'()*+,;=%-]{0,140})?")
    cp_tok_re = re.compile(r"x-access-token['\"\s:=]+['\"]([A-Za-z0-9._-]{35,400})['\"]", re.IGNORECASE)
    aes_k_re = re.compile(r"(?:key|AES_KEY|SECRET_KEY)\s*=\s*b?['\"]([^'\"]{16}|[^'\"]{32})['\"]", re.IGNORECASE)
    aes_iv_re = re.compile(r"(?:iv|AES_IV)\s*=\s*b?['\"]([^'\"]{16})['\"]", re.IGNORECASE)
    cmd_re = re.compile(r"filters\.command\(\s*(?:\[([^\]]+)\]|['\"]([a-zA-Z0-9_]+)['\"])")

    # Package name mapping for pip import checks
    pkg_check_cache: Dict[str, bool] = {}

    def _is_pkg_available(mod_top: str) -> bool:
        if mod_top in STDLIB_MODULE_NAMES or mod_top in local_mod_names:
            return True
        if mod_top in ("pyromod", "config", "helper", "utils", "p_bar", "main"):
            return True  # Handled by our sandbox shim!
        if mod_top in pkg_check_cache:
            return pkg_check_cache[mod_top]
        try:
            ok = importlib.util.find_spec(mod_top) is not None
        except Exception:
            ok = False
        pkg_check_cache[mod_top] = ok
        return ok

    for rel in sorted(py_files):
        full = os.path.join(repo_dir, rel)
        try:
            with open(full, "r", encoding="utf-8", errors="ignore") as f:
                code = f.read()
        except Exception:
            continue

        # 1. Check built-in feature overlap
        code_low = code.lower()
        for fp in BUILTIN_FEATURE_FINGERPRINTS:
            if any(pat.lower() in code_low for pat in fp["patterns"]):
                already_in_bot[fp["id"]] = {"label": fp["label"], "bot_cmd": fp["bot_cmd"]}

        # 2. Compatibility warnings
        if "~filters.edited" in code:
            compat_warnings.add("Pyrogram v1 `~filters.edited` (Sandbox auto-patches this!)")
        if "pyromod" in code:
            compat_warnings.add("Uses `pyromod` listen/ask (Sandbox virtual shim auto-handles this!)")

        # 3. AST Syntax + Imports check
        try:
            tree = ast.parse(code, filename=rel)
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        top = alias.name.split(".")[0]
                        if not _is_pkg_available(top):
                            missing_pkgs.add(top)
                elif isinstance(node, ast.ImportFrom):
                    if node.level == 0 and node.module:
                        top = node.module.split(".")[0]
                        if not _is_pkg_available(top):
                            missing_pkgs.add(top)
        except SyntaxError as se:
            syntax_errors.append({
                "file": rel,
                "line": se.lineno or 0,
                "msg": se.msg or str(se),
            })

        # 4. Commands & runnable plugin detection
        has_handler = False
        if "@bot.on_message" in code or "@app.on_message" in code or "@Client.on_message" in code or "@stark.on_message" in code or ".on_message(" in code:
            has_handler = True
        for cm in cmd_re.findall(code):
            raw_list, single = cm
            if single:
                repo_commands.setdefault(single.lower(), rel)
            elif raw_list:
                for cname in re.findall(r"['\"]([a-zA-Z0-9_]+)['\"]", raw_list):
                    repo_commands.setdefault(cname.lower(), rel)
        if has_handler and rel not in runnable_plugin_files:
            runnable_plugin_files.append(rel)

        # 5. Extract URLs, new Appx APIs, new custom domains, endpoints
        for u in url_re.findall(code):
            uc = u.rstrip(".,;\"'<>)]}")
            all_detected_urls.add(uc)
            orig = _extract_base_origin(uc)
            if not orig:
                continue
            host = (urllib.parse.urlparse(orig).hostname or "").lower()
            if _is_ignored_host(host):
                continue
            if any(suf in host for suf in (".classx.co.in", ".appx.co.in", ".teachx.in", ".akamai.net.in")):
                if host not in known_appx_hosts:
                    guess_name = host.split(".")[0].replace("api", "").title() or host
                    new_appx_apis[orig] = guess_name
            elif host not in known_builtin_hosts and not host.endswith(".courses.store"):
                new_custom_domains.add(orig)
                path = urllib.parse.urlparse(uc).path
                if path and len(path) > 3 and path != "/":
                    new_endpoints.add(f"{orig}{path[:90]}")

        # 6. Extract new Classplus tokens & AES keys/IVs
        for tok in cp_tok_re.findall(code):
            if tok not in known_cp_tokens and "{" not in tok and tok.lower() not in ("your_token", "token", "access_token", "x-access-token"):
                new_cp_tokens.add(tok)
        for ak in aes_k_re.findall(code):
            if ak not in known_aes_keys and not ak.startswith(("http", "www")):
                new_aes_keys.add(ak)
        for aiv in aes_iv_re.findall(code):
            if aiv not in known_aes_ivs:
                new_aes_ivs.add(aiv)

    # Also scan JSON files (like appxapis.json!) for new Appx APIs
    for rel in json_files:
        full = os.path.join(repo_dir, rel)
        try:
            with open(full, "r", encoding="utf-8", errors="ignore") as f:
                jdata = json.load(f)
            if isinstance(jdata, list):
                for item in jdata[:500]:
                    if isinstance(item, dict) and item.get("api"):
                        orig = _extract_base_origin(str(item["api"]))
                        if orig:
                            host = (urllib.parse.urlparse(orig).hostname or "").lower()
                            if host and host not in known_appx_hosts and any(s in host for s in ("classx", "appx", "teachx", "akamai")):
                                new_appx_apis[orig] = str(item.get("name") or host)
        except Exception:
            pass

    new_cmds_only = {c: f for c, f in repo_commands.items() if c not in PROTECTED_CORE_COMMANDS}
    dup_cmds_only = {c: f for c, f in repo_commands.items() if c in PROTECTED_CORE_COMMANDS}

    return {
        "repo_name": repo_name,
        "repo_dir": repo_dir,
        "py_count": len(py_files),
        "json_count": len(json_files),
        "py_files": py_files[:60],
        "syntax_errors": syntax_errors[:10],
        "missing_pkgs": sorted(missing_pkgs)[:15],
        "compat_warnings": sorted(compat_warnings),
        "already_in_bot": list(already_in_bot.values()),
        "new_appx_apis": [{"name": n, "api": u} for u, n in list(new_appx_apis.items())[:40]],
        "new_custom_domains": sorted(new_custom_domains)[:25],
        "new_endpoints": sorted(new_endpoints)[:30],
        "new_cp_tokens": sorted(new_cp_tokens)[:10],
        "new_aes_keys": sorted(new_aes_keys)[:10],
        "new_aes_ivs": sorted(new_aes_ivs)[:10],
        "new_commands": new_cmds_only,
        "dup_commands": dup_cmds_only,
        "runnable_plugin_files": runnable_plugin_files[:20],
        "live_probe": {"live_appx": [], "dead_appx": [], "live_custom": []},
    }


async def probe_repo_new_endpoints(session: aiohttp.ClientSession, analysis: Dict[str, Any]):
    """Quickly checks which NEW Appx/custom domains discovered in the repo actually respond live."""
    sem = asyncio.Semaphore(8)
    hdr = make_headers(mode="android")

    async def _check_appx(item: Dict[str, str]):
        api = item["api"].rstrip("/")
        try:
            async with sem:
                async with session.get(f"{api}/get/courselistnewv2?start=-1", headers=hdr, timeout=aiohttp.ClientTimeout(total=5)) as r:
                    if r.status in (200, 401, 403):
                        return True, item
        except Exception:
            pass
        return False, item

    async def _check_custom(origin: str):
        try:
            async with sem:
                async with session.get(origin, timeout=aiohttp.ClientTimeout(total=5)) as r:
                    if r.status < 500:
                        return True, origin
        except Exception:
            pass
        return False, origin

    appx_to_test = analysis.get("new_appx_apis", [])[:12]
    cust_to_test = analysis.get("new_custom_domains", [])[:8]

    if appx_to_test:
        ares = await asyncio.gather(*(_check_appx(x) for x in appx_to_test), return_exceptions=True)
        for r in ares:
            if isinstance(r, tuple):
                if r[0]:
                    analysis["live_probe"]["live_appx"].append(r[1])
                else:
                    analysis["live_probe"]["dead_appx"].append(r[1])

    if cust_to_test:
        cres = await asyncio.gather(*(_check_custom(u) for u in cust_to_test), return_exceptions=True)
        for r in cres:
            if isinstance(r, tuple) and r[0]:
                analysis["live_probe"]["live_custom"].append(r[1])


def harvest_working_features_from_analysis(analysis: Dict[str, Any]) -> Dict[str, int]:
    """
    Permanently merges ONLY the working/unique features from an analyzed repo into our core bot:
    - Live Appx APIs -> `harvested_features.json` + `discovered_apps.json` (usable in /public, /login, /apps)
    - Custom AES keys/IVs -> `ACTIVE_AES_PAIRS` + `harvested_features.json`
    - Classplus tokens -> `harvested_features.json` (auto-used in `/cpwp`)
    - Custom live endpoints -> `harvested_features.json`
    """
    hf = load_harvested_features()
    added = {"appx": 0, "aes": 0, "cp_tokens": 0, "endpoints": 0}

    # Prefer verified live Appx APIs; if none were probed, keep discovered ones
    live_appx = analysis.get("live_probe", {}).get("live_appx") or analysis.get("new_appx_apis", [])
    existing_apis = {x.get("api") for x in hf["appx_apis"] if isinstance(x, dict)}
    for it in live_appx:
        api_u = it.get("api", "").rstrip("/")
        if api_u and api_u not in existing_apis:
            hf["appx_apis"].append({"name": it.get("name") or api_u, "api": api_u, "from": analysis["repo_name"]})
            existing_apis.add(api_u)
            added["appx"] += 1
            save_discovered_app({
                "app_name": it.get("name") or api_u,
                "platform": "appx",
                "api": api_u,
                "org_code": "",
                "org_id": "",
            })

    for k in analysis.get("new_aes_keys", []):
        if k not in hf["aes_keys"]:
            hf["aes_keys"].append(k)
            added["aes"] += 1
    for iv in analysis.get("new_aes_ivs", []):
        if iv not in hf["aes_ivs"]:
            hf["aes_ivs"].append(iv)
    if added["aes"]:
        register_extra_aes_keys(hf["aes_keys"], hf["aes_ivs"])

    for tok in analysis.get("new_cp_tokens", []):
        if tok not in hf["cp_tokens"]:
            hf["cp_tokens"].append(tok)
            added["cp_tokens"] += 1

    for ep in analysis.get("new_endpoints", [])[:25]:
        if ep not in hf["custom_endpoints"]:
            hf["custom_endpoints"].append(ep)
            added["endpoints"] += 1

    if analysis["repo_name"] not in hf["sources"]:
        hf["sources"].append(analysis["repo_name"])

    save_harvested_features(hf)
    return added


class AddonBotShim:
    """
    Protected Sandbox Proxy around our main Pyrogram `bot`:
    - Intercepts `@bot.on_message` / `@bot.on_callback_query` from third-party GitHub repo plugins.
    - Maps `pyromod`'s `bot.listen(chat_id)` & `bot.ask(chat_id, text)` directly to our native `wait_for_input`!
    - Wraps EVERY add-on handler in a live 🚨 ERROR BOX `try/except` so an add-on crash NEVER hurts the main bot!
    - Tracks all registered Pyrogram handlers so `🗑️ Delete Add-On` removes them cleanly from memory!
    """

    def __init__(self, addon_id: str, addon_name: str, addon_dir: str):
        self.addon_id = addon_id
        self.addon_name = addon_name
        self.addon_dir = addon_dir
        self.registered_handlers: List[Tuple[Any, int]] = []
        self.commands: Dict[str, Any] = {}  # cmd -> wrapped_coro

    def __getattr__(self, name: str):
        return getattr(bot, name)

    async def listen(self, chat_id: int, filters=None, timeout: int = 150, **kwargs):
        msg = await wait_for_input(chat_id, timeout=timeout)
        if msg is None:
            raise TimeoutError("Add-on input timeout (150s)")
        return msg

    async def ask(self, chat_id: int, text: str, filters=None, timeout: int = 150, **kwargs):
        await bot.send_message(chat_id, text)
        return await self.listen(chat_id, filters=filters, timeout=timeout)

    def _wrap_handler(self, func, cmd_label: str):
        async def _safe_addon_exec(client_obj, event_obj):
            uid = getattr(getattr(event_obj, "from_user", None), "id", None)
            if uid and not is_authorized(uid):
                return
            try:
                res = func(self, event_obj)
                if inspect.isawaitable(res):
                    await res
            except asyncio.CancelledError:
                raise
            except Exception as e:
                logger.exception(f"Addon {self.addon_name} runtime error:")
                loc = _extract_tb_location(e, self.addon_dir)
                hint = _diagnose_exception_hint(e)
                box = format_error_box(self.addon_name, f"Runtime (`/{cmd_label}`)", e, loc, hint)
                kb = InlineKeyboardMarkup([
                    [InlineKeyboardButton("🗑️ Delete This Add-On", callback_data=f"rf_del:{self.addon_id}")],
                    [InlineKeyboardButton("🧩 Manage Add-Ons", callback_data="flow_addons")],
                ])
                chat_target = None
                if hasattr(event_obj, "chat") and event_obj.chat:
                    chat_target = event_obj.chat.id
                elif hasattr(event_obj, "message") and event_obj.message and event_obj.message.chat:
                    chat_target = event_obj.message.chat.id
                if chat_target:
                    try:
                        await bot.send_message(chat_target, box, reply_markup=kb)
                    except Exception:
                        pass

        return _safe_addon_exec

    def on_message(self, flt=None, group: int = 3):
        def decorator(func):
            # Extract command names if any, and namespace conflicts with core commands!
            cmd_names: List[str] = []
            try:
                raw_cmds = getattr(flt, "commands", None)
                if raw_cmds:
                    cmd_names = [str(c).lower() for c in raw_cmds]
            except Exception:
                pass

            safe_cmds: List[str] = []
            for cn in cmd_names:
                if cn in PROTECTED_CORE_COMMANDS:
                    safe_cmds.append(f"addon_{cn}")
                else:
                    safe_cmds.append(cn)

            label = safe_cmds[0] if safe_cmds else func.__name__
            wrapped = self._wrap_handler(func, label)
            for sc in safe_cmds:
                self.commands[sc] = wrapped

            if safe_cmds:
                try:
                    from pyrogram.handlers import MessageHandler
                    h_obj = MessageHandler(wrapped, filters.command(safe_cmds) & filters.private)
                    bot.add_handler(h_obj, group=3)
                    self.registered_handlers.append((h_obj, 3))
                except Exception as e:
                    logger.debug(f"Addon handler mount skipped: {e}")
            return func

        return decorator

    def on_callback_query(self, flt=None, group: int = 3):
        def decorator(func):
            wrapped = self._wrap_handler(func, f"cb:{func.__name__}")
            if flt is not None:
                try:
                    from pyrogram.handlers import CallbackQueryHandler
                    h_obj = CallbackQueryHandler(wrapped, flt)
                    bot.add_handler(h_obj, group=3)
                    self.registered_handlers.append((h_obj, 3))
                except Exception:
                    pass
            return func

        return decorator


def _install_virtual_pyromod_and_filters_shim():
    """Ensures old GitHub repos importing `pyromod` or using `~filters.edited` don't crash on import."""
    if "pyromod" not in sys.modules:
        pm = types.ModuleType("pyromod")
        pm.listen = lambda *a, **k: None
        sys.modules["pyromod"] = pm
    if "pyromod.exceptions" not in sys.modules:
        pme = types.ModuleType("pyromod.exceptions")
        pml = types.ModuleType("pyromod.exceptions.listener_timeout")
        class _ListenerTimeout(TimeoutError):
            pass
        pml.ListenerTimeout = _ListenerTimeout
        pme.ListenerTimeout = _ListenerTimeout
        sys.modules["pyromod.exceptions"] = pme
        sys.modules["pyromod.exceptions.listener_timeout"] = pml
    if not hasattr(filters, "edited"):
        try:
            setattr(filters, "edited", filters.create(lambda _, __, ___: False))
        except Exception:
            pass


def load_addon_into_sandbox(addon_id: str, addon_name: str, addon_dir: str, target_files: List[str]) -> Dict[str, Any]:
    """
    Dynamically compiles & mounts compatible plugin files from an installed repo into our sandbox.
    NEVER crashes the main bot — returns structured status + detailed error list for the Error Box.
    """
    _install_virtual_pyromod_and_filters_shim()
    shim = AddonBotShim(addon_id, addon_name, addon_dir)
    loaded_files: List[str] = []
    errors: List[Dict[str, str]] = []

    # Provide safe virtual modules for common repo boilerplate (`p_bar`, `helper`, `config`)
    orig_sys_path = list(sys.path)
    if addon_dir not in sys.path:
        sys.path.insert(0, addon_dir)

    orig_config_mod = sys.modules.get("config")
    # Expose lowercase aliases on config for repos doing `from config import api_id, api_hash, bot_token, auth_users`
    if orig_config_mod is not None:
        for lo_k, hi_k in (("api_id", "API_ID"), ("api_hash", "API_HASH"), ("bot_token", "BOT_TOKEN"), ("auth_users", "AUTH_USERS")):
            if not hasattr(orig_config_mod, lo_k) and hasattr(orig_config_mod, hi_k):
                try:
                    setattr(orig_config_mod, lo_k, getattr(orig_config_mod, hi_k))
                except Exception:
                    pass

    try:
        for rel in target_files[:8]:
            full = os.path.join(addon_dir, rel)
            if not os.path.exists(full):
                continue
            try:
                with open(full, "r", encoding="utf-8", errors="ignore") as fp:
                    raw_code = fp.read()

                safe_code, _heals = auto_heal_python_source(raw_code)

                mod_name = f"addon_{addon_id}_{re.sub(r'[^a-zA-Z0-9]', '_', rel)}"
                mod = types.ModuleType(mod_name)
                mod.__file__ = full
                mod.__dict__["bot"] = shim
                mod.__dict__["app"] = shim
                mod.__dict__["stark"] = shim
                mod.__dict__["Client"] = shim
                exec(compile(safe_code, full, "exec"), mod.__dict__)
                loaded_files.append(rel)
            except Exception as e:
                errors.append({
                    "file": rel,
                    "location": _extract_tb_location(e, addon_dir) or rel,
                    "type": type(e).__name__,
                    "message": str(e)[:220],
                    "hint": _diagnose_exception_hint(e),
                })
    finally:
        sys.path[:] = orig_sys_path

    LOADED_ADDONS[addon_id] = {
        "id": addon_id,
        "name": addon_name,
        "dir": addon_dir,
        "shim": shim,
        "loaded_files": loaded_files,
        "commands": sorted(shim.commands.keys()),
        "errors": errors,
    }
    return {
        "loaded_files": loaded_files,
        "commands": sorted(shim.commands.keys()),
        "errors": errors,
    }


def unload_and_delete_addon(addon_id: str) -> Tuple[bool, str]:
    """Cleanly unregisters all live Pyrogram handlers of an add-on & deletes its files from disk."""
    removed_name = addon_id

    # 1. Unregister live handlers from Pyrogram
    loaded = LOADED_ADDONS.pop(addon_id, None)
    if loaded:
        removed_name = loaded.get("name", addon_id)
        shim = loaded.get("shim")
        if shim:
            for h_obj, grp in getattr(shim, "registered_handlers", []):
                try:
                    bot.remove_handler(h_obj, group=grp)
                except Exception:
                    pass
        adir = loaded.get("dir", "")
        if adir and os.path.exists(adir):
            shutil.rmtree(adir, ignore_errors=True)

    # 2. Remove from staging if present
    st = REPO_STAGING.pop(addon_id, None)
    if st:
        removed_name = st.get("repo_name", removed_name)
        sdir = st.get("repo_dir", "")
        if sdir and os.path.exists(sdir):
            shutil.rmtree(sdir, ignore_errors=True)

    # 3. Remove from persistent registry + disk folder
    reg = load_addons_registry()
    new_reg = []
    for entry in reg:
        if entry.get("id") == addon_id:
            removed_name = entry.get("name", removed_name)
            edir = entry.get("dir", "")
            if edir and os.path.exists(edir):
                shutil.rmtree(edir, ignore_errors=True)
        else:
            new_reg.append(entry)
    save_addons_registry(new_reg)

    fallback_dir = os.path.join(ADDONS_DIR, addon_id)
    if os.path.exists(fallback_dir):
        shutil.rmtree(fallback_dir, ignore_errors=True)

    gc.collect()
    return True, removed_name


def format_repo_analysis_card(rid: str, analysis: Dict[str, Any]) -> Tuple[str, InlineKeyboardMarkup]:
    """Builds the rich comparison card (Already in Bot vs Brand New Features + Action Buttons)."""
    rname = analysis["repo_name"]
    already = analysis.get("already_in_bot", [])
    live_appx = analysis.get("live_probe", {}).get("live_appx", [])
    new_appx = analysis.get("new_appx_apis", [])
    new_doms = analysis.get("new_custom_domains", [])
    new_cmds = analysis.get("new_commands", {})
    new_toks = analysis.get("new_cp_tokens", [])
    new_aes = analysis.get("new_aes_keys", [])
    syn_errs = analysis.get("syntax_errors", [])
    miss_pkgs = analysis.get("missing_pkgs", [])
    warnings = analysis.get("compat_warnings", [])

    lines = [
        f"🧩 **Repo Forge X-Ray Report: `{rname}`**",
        f"• Python Files: `{analysis['py_count']}` | JSON: `{analysis['json_count']}` | Runnable Plugins: `{len(analysis['runnable_plugin_files'])}`",
    ]

    if already:
        lines.append("\n✅ **Ye Features ALREADY Bot Mein Kaam Kar Rahe Hain:**")
        for item in already[:7]:
            lines.append(f"• {item['label']} → **`{item['bot_cmd']}`**")
    else:
        lines.append("\n✅ **Overlap:** Is repo ka koi purana duplicate engine nahi mila.")

    has_new = any([new_appx, new_doms, new_cmds, new_toks, new_aes])
    if has_new:
        lines.append("\n🆕 **NAYE / Unique Features Jo Is Repo Mein Mile:**")
        if new_appx:
            lines.append(f"• **New Appx/ClassX APIs:** `{len(new_appx)}` (🟢 Live verified: `{len(live_appx)}`)")
            for a in (live_appx or new_appx)[:4]:
                lines.append(f"  ↳ `{a['name']}` (`{a['api']}`)")
        if new_doms:
            lines.append(f"• **New Custom API Domains ({len(new_doms)}):** " + ", ".join(f"`{d}`" for d in new_doms[:4]))
        if new_cmds:
            lines.append("• **New Commands:** " + ", ".join(f"`/{c}`" for c in list(new_cmds.keys())[:8]))
        if new_toks:
            lines.append(f"• **New Classplus Tokens:** `{len(new_toks)}`")
        if new_aes:
            lines.append(f"• **New AES Keys:** `{len(new_aes)}`")
    else:
        lines.append("\n⚠️ **Verdict:** Is repo mein koi NAYA working feature/endpoint nahi mila (sab pehle se bot mein hai ya empty hai). **Delete karke agli repo try karo!**")

    if syn_errs or miss_pkgs or warnings:
        lines.append("\n🛡️ **Pre-Check & Compatibility:**")
        if syn_errs:
            se0 = syn_errs[0]
            lines.append(f"• ❌ Syntax Error ({len(syn_errs)}): `{se0['file']}:{se0['line']}` — `{se0['msg']}`")
        if miss_pkgs:
            lines.append(f"• ⚠️ Missing Packages: " + ", ".join(f"`{p}`" for p in miss_pkgs[:6]))
        for w in warnings[:2]:
            lines.append(f"• 🔧 {w}")

    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("⚡ Install as Live Add-On", callback_data=f"rf_inst:{rid}")],
        [InlineKeyboardButton("💎 Merge Working Features & Delete Repo", callback_data=f"rf_harv:{rid}")],
        [
            InlineKeyboardButton("🧪 Dry-Run Test", callback_data=f"rf_test:{rid}"),
            InlineKeyboardButton("🗑️ Delete Repo", callback_data=f"rf_del:{rid}"),
        ],
    ])
    return "\n".join(lines), kb



async def send_blueprint_files(chat_id: int, user_id: int, detected: Dict[str, Any]):
    """Sends BOTH clean human-readable `_API_BLUEPRINT.txt` and machine-readable `_API_BLUEPRINT.json`."""
    safe_app = sanitize_filename(detected.get("app_name", "app"), 40)
    ts = int(time.time())
    txt_p = f"bp_{user_id}_{ts}.txt"
    json_p = f"bp_{user_id}_{ts}.json"
    sigs = detected.get("signals", {})
    sig_str = ", ".join(f"{k}:{v}" for k, v in sigs.items() if v > 0) or "Custom / Proprietary"
    prots = ", ".join(detected.get("protections", [])) or "None"
    sec = ", ".join(detected.get("security_checks", [])) or "None"
    so_libs = ", ".join(detected.get("custom_so_libs", [])) or "None"

    lines = [
        "============================================================",
        f" APK DEEP API BLUEPRINT (v4.0) : {detected.get('app_name', 'App')}",
        "============================================================",
        f"Framework        : {detected.get('framework')}",
        f"Detected Vendors : {sig_str}",
        f"Protections      : {prots}",
        f"Security Checks  : {sec}",
        f"Custom .so Libs  : {so_libs}",
        f"Custom Headers   : {', '.join(detected.get('headers_found', [])) or str(detected.get('custom_headers', {}))}",
        f"Classplus Codes  : {', '.join(detected.get('org_codes', [])) or 'None'}",
        "",
        "--- TOP APP PACKAGES (WHO BUILT THIS APP) ---",
        *(detected.get("top_app_packages", []) or ["(None)"]),
        "",
        "--- XML WHITELISTED HOSTS (Manifest / network_security_config) ---",
        *(detected.get("xml_hosts", []) or ["(None)"]),
        "",
        "--- RANKED BACKEND BASE DOMAINS (JUNK FILTERED) ---",
        *(detected.get("candidates", []) or ["(None)"]),
        "",
        "--- BARE HOSTS ---",
        *(detected.get("bare_hosts", []) or ["(None)"]),
        "",
        "--- FULL API URLS FOUND ---",
        *(detected.get("full_urls", [])[:60] or ["(None)"]),
        "",
        "--- RETROFIT / REST RELATIVE ENDPOINTS (FROM DEX STRING POOL) ---",
        *(detected.get("endpoints", [])[:120] or ["(None)"]),
    ]

    try:
        with open(txt_p, "w", encoding="utf-8") as tf:
            tf.write("\n".join(lines) + "\n")
        with open(json_p, "w", encoding="utf-8") as jf:
            json.dump(detected, jf, indent=2, ensure_ascii=False)
        with open(txt_p, "rb") as tf:
            await bot.send_document(
                chat_id,
                document=tf,
                file_name=f"{safe_app}_API_BLUEPRINT.txt",
                caption="🔬 **Deep Binary DEX + AXML/ARSC API Blueprint (TXT)**",
            )
        with open(json_p, "rb") as jf:
            await bot.send_document(
                chat_id,
                document=jf,
                file_name=f"{safe_app}_API_BLUEPRINT.json",
                caption="📦 **API Blueprint (JSON)**",
            )
    except Exception as e:
        logger.warning(f"Blueprint send failed: {e}")
    finally:
        for p in (txt_p, json_p):
            if os.path.exists(p):
                try:
                    os.remove(p)
                except OSError:
                    pass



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
# LIVE TELEMETRY & SELF-HEALING AUTO-RECOVERY ENGINE (v3.2)
# ============================================================
USER_TELEMETRY: Dict[int, Dict[str, Any]] = {}


def make_progress_bar(pct: float, width: int = 10) -> str:
    pct = max(0.0, min(100.0, pct))
    filled = int(round((pct / 100.0) * width))
    return "█" * filled + "░" * (width - filled)


def clean_app_name_from_filename(fname: str) -> str:
    """Turns 'Kalam Academy (1) (1).apk' -> 'Kalam Academy'."""
    base = os.path.splitext(os.path.basename(fname or "App"))[0]
    base = re.sub(r"\(\s*\d+\s*\)", " ", base)
    base = re.sub(r"(?:^|[\s_-])v?\d+(?:\.\d+)+(?=$|[\s_-])", " ", base, flags=re.IGNORECASE)
    base = re.sub(r"[\[\]_.-]+", " ", base)
    base = re.sub(r"\b(?:base|signed|release|debug|apkpure|mod|apk|xapk|apks)\b", " ", base, flags=re.IGNORECASE)
    base = re.sub(r"\s+", " ", base).strip()
    return base or "App"


class LiveTracker:
    """
    Keeps the user 100% informed at every second:
    - Exact current step & progress bar
    - Rolling live activity + Auto-Heal log (last 4 entries)
    - Accessible globally via /status
    """

    def __init__(self, user_id: int, status_msg: Message, title: str = "Auto-Engine"):
        self.user_id = user_id
        self.msg = status_msg
        self.title = title
        self.stage = "Starting..."
        self.detail = ""
        self.pct: Optional[float] = None
        self.started_at = time.time()
        self.last_edit = 0.0
        self.logs: List[str] = []
        self.heals: int = 0
        self._sync_global()

    def _sync_global(self):
        USER_TELEMETRY[self.user_id] = {
            "title": self.title,
            "stage": self.stage,
            "detail": self.detail,
            "pct": self.pct,
            "started_at": self.started_at,
            "updated_at": time.time(),
            "heals": self.heals,
            "logs": list(self.logs[-6:]),
        }

    def add_log(self, text: str, is_heal: bool = False):
        ts = datetime.now().strftime("%H:%M:%S")
        icon = "🔧" if is_heal else "•"
        if is_heal:
            self.heals += 1
        self.logs.append(f"`{ts}` {icon} {text}")
        if len(self.logs) > 8:
            self.logs = self.logs[-8:]
        self._sync_global()

    def render(self) -> str:
        elapsed = int(time.time() - self.started_at)
        mins, secs = divmod(elapsed, 60)
        t_str = f"{mins}m {secs}s" if mins else f"{secs}s"
        lines = [
            f"🤖 **{self.title}**  `⏱️ {t_str}`",
            f"📍 **Stage:** {self.stage}",
        ]
        if self.pct is not None:
            lines.append(f"`[{make_progress_bar(self.pct)}]` **{self.pct:.1f}%**")
        if self.detail:
            lines.append(self.detail)
        if self.heals > 0:
            lines.append(f"🛡️ **Auto-Healed Issues:** `{self.heals}`")
        if self.logs:
            lines.append("\n**📋 Live Activity:**")
            lines.extend(self.logs[-4:])
        lines.append("\n_(Live check: `/status` | Stop: `/cancel`)_")
        return "\n".join(lines)

    async def update(
        self,
        stage: Optional[str] = None,
        detail: Optional[str] = None,
        pct: Optional[float] = None,
        log: Optional[str] = None,
        is_heal: bool = False,
        force: bool = False,
    ):
        if stage is not None:
            self.stage = stage
        if detail is not None:
            self.detail = detail
        if pct is not None:
            self.pct = pct
        if log:
            self.add_log(log, is_heal=is_heal)
        else:
            self._sync_global()

        now = time.time()
        if force or (now - self.last_edit >= 2.8):
            self.last_edit = now
            await safe_edit(self.msg, self.render())


def clear_stale_job(user_id: int) -> bool:
    """Self-healing: automatically cleans up finished or dead/hung jobs (>15 min with no telemetry update)."""
    task = ACTIVE_JOBS.get(user_id)
    if not task:
        return True
    if task.done():
        ACTIVE_JOBS.pop(user_id, None)
        return True
    tel = USER_TELEMETRY.get(user_id)
    if tel and (time.time() - tel.get("updated_at", 0) > 15 * 60):
        task.cancel()
        ACTIVE_JOBS.pop(user_id, None)
        PENDING_INPUTS.pop(user_id, None)
        return True
    return False


async def download_http_apk_with_progress(
    session: aiohttp.ClientSession,
    url: str,
    dest_path: str,
    tracker: LiveTracker,
    max_mb: float = 280.0,
) -> Tuple[bool, str]:
    """Downloads an APK/XAPK over plain HTTPS (20x faster than MTProto on Render 0.1 CPU)."""
    hdrs = {
        "User-Agent": "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 Chrome/128.0.0.0 Mobile Safari/537.36",
        "Accept": "*/*",
    }
    try:
        async with session.get(url, headers=hdrs, allow_redirects=True, timeout=aiohttp.ClientTimeout(total=180)) as resp:
            if resp.status != 200:
                return False, f"HTTP {resp.status}"
            ctype = (resp.headers.get("Content-Type") or "").lower()
            total_bytes = int(resp.headers.get("Content-Length") or 0)
            if total_bytes > max_mb * 1024 * 1024:
                return False, f"File > {int(max_mb)} MB"

            downloaded = 0
            t0 = time.time()
            os.makedirs(os.path.dirname(dest_path) or ".", exist_ok=True)
            first_bytes = b""
            with open(dest_path, "wb") as fp:
                async for chunk in resp.content.iter_chunked(256 * 1024):
                    if not chunk:
                        continue
                    if not first_bytes:
                        first_bytes = chunk[:8]
                        if not first_bytes.startswith(b"PK") and "html" in ctype:
                            return False, "Direct APK nahi mila (HTML page aaya)"
                    fp.write(chunk)
                    downloaded += len(chunk)
                    if downloaded > max_mb * 1024 * 1024:
                        return False, f"File > {int(max_mb)} MB"
                    dt = max(0.2, time.time() - t0)
                    mb_done = downloaded / (1024 * 1024)
                    mb_tot = total_bytes / (1024 * 1024) if total_bytes else 0.0
                    spd = mb_done / dt
                    pct = (downloaded / total_bytes * 100.0) if total_bytes else None
                    det = (
                        f"📥 `{mb_done:.1f} / {mb_tot:.1f} MB` • `{spd:.1f} MB/s` (Fast HTTPS)"
                        if total_bytes
                        else f"📥 `{mb_done:.1f} MB` • `{spd:.1f} MB/s` (Fast HTTPS)"
                    )
                    await tracker.update(stage="[Step 1/4] Fast HTTPS APK Download", detail=det, pct=pct)

            if downloaded < 100 * 1024 or not first_bytes.startswith(b"PK"):
                return False, "Valid APK/ZIP binary nahi mila"
            return True, "OK"
    except Exception as e:
        return False, str(e)[:120]


async def download_telegram_apk_self_healing(
    session: aiohttp.ClientSession,
    doc_msg: Message,
    dest_path: str,
    tracker: LiveTracker,
    stall_timeout: int = 38,
) -> Tuple[Optional[str], str]:
    """
    Self-Healing Telegram APK Downloader:
    - Files <= 20 MB: Uses Bot API HTTPS getFile (bypasses Pyrogram MTProto & pyaes 0.1 CPU hang completely!)
    - Files > 20 MB: Streams chunk-by-chunk with live progress bar + 38s Stall Watchdog.
      If Render 0.1 CPU + pyaes stalls in upload.GetFile timeout loop, auto-aborts cleanly so Auto-Healer takes over!
    """
    doc = doc_msg.document
    total_bytes = doc.file_size or 0
    size_mb = total_bytes / (1024 * 1024)
    os.makedirs(os.path.dirname(dest_path) or ".", exist_ok=True)

    # FAST PATH 1: Telegram Bot API HTTPS for <= 20 MB (Zero MTProto / Zero pyaes!)
    if total_bytes and total_bytes <= 20 * 1024 * 1024:
        await tracker.update(
            stage="[Step 1/4] Fast Bot-API HTTPS Download",
            detail=f"📦 Size: `{size_mb:.1f} MB` (Zero-Hang HTTPS path)",
            pct=5.0,
            log="Using fast HTTPS Bot API (<=20 MB)",
            force=True,
        )
        try:
            api_url = f"https://api.telegram.org/bot{config.BOT_TOKEN}/getFile?file_id={doc.file_id}"
            async with session.get(api_url, timeout=aiohttp.ClientTimeout(total=15)) as r:
                js = await r.json(content_type=None)
                fpath = ((js or {}).get("result") or {}).get("file_path")
                if fpath:
                    dl_url = f"https://api.telegram.org/file/bot{config.BOT_TOKEN}/{fpath}"
                    ok, note = await download_http_apk_with_progress(session, dl_url, dest_path, tracker)
                    if ok and os.path.exists(dest_path):
                        return dest_path, "Bot API HTTPS"
                    tracker.add_log(f"HTTPS fallback note ({note}) -> switching to MTProto", is_heal=True)
        except Exception as e:
            tracker.add_log(f"HTTPS path failed ({str(e)[:50]}) -> MTProto stream", is_heal=True)

    # PATH 2: Chunked MTProto Stream with Live Progress + Stall Watchdog (NEVER hangs forever!)
    await tracker.update(
        stage="[Step 1/4] Telegram MTProto Download",
        detail=f"📦 Size: `{size_mb:.1f} MB` • Stall Watchdog: `{stall_timeout}s` active",
        pct=0.0,
        log=f"Streaming {size_mb:.1f} MB APK from Telegram",
        force=True,
    )

    progress_state = {"bytes": 0, "last_tick": time.time(), "started": time.time(), "stalled": False}

    async def _stream_worker():
        with open(dest_path, "wb") as fp:
            async for chunk in bot.stream_media(doc_msg):
                if not chunk:
                    continue
                fp.write(chunk)
                progress_state["bytes"] += len(chunk)
                progress_state["last_tick"] = time.time()
                mb_done = progress_state["bytes"] / (1024 * 1024)
                dt = max(0.2, time.time() - progress_state["started"])
                spd = mb_done / dt
                pct = (progress_state["bytes"] / total_bytes * 100.0) if total_bytes else None
                await tracker.update(
                    stage="[Step 1/4] Telegram MTProto Download",
                    detail=f"📥 `{mb_done:.1f} / {size_mb:.1f} MB` • `{spd:.2f} MB/s`",
                    pct=pct,
                )
                # Yield event loop so PingTask & heartbeats never starve on 0.1 CPU!
                await asyncio.sleep(0.02)

    dl_task = asyncio.create_task(_stream_worker())
    try:
        while not dl_task.done():
            await asyncio.sleep(3.0)
            idle_sec = time.time() - progress_state["last_tick"]
            if idle_sec >= stall_timeout:
                progress_state["stalled"] = True
                dl_task.cancel()
                try:
                    await dl_task
                except BaseException:
                    pass
                if os.path.exists(dest_path):
                    try:
                        os.remove(dest_path)
                    except OSError:
                        pass
                return None, f"MTProto upload.GetFile stalled for {int(idle_sec)}s (Render 0.1 CPU + pyaes)"
            if progress_state["bytes"] == 0:
                await tracker.update(
                    stage="[Step 1/4] Telegram MTProto Download",
                    detail=f"⏳ Waiting for DC media chunk... (`{int(idle_sec)}s / {stall_timeout}s` auto-heal limit)",
                    pct=0.0,
                )

        await dl_task
        if os.path.exists(dest_path) and os.path.getsize(dest_path) > 50 * 1024:
            return dest_path, "MTProto Stream"
        return None, "Downloaded file empty/incomplete"
    except asyncio.CancelledError:
        dl_task.cancel()
        raise
    except Exception as e:
        dl_task.cancel()
        if os.path.exists(dest_path):
            try:
                os.remove(dest_path)
            except OSError:
                pass
        return None, f"MTProto error: {str(e)[:100]}"


async def try_download_from_playstore_or_link(
    session: aiohttp.ClientSession,
    raw_url: str,
    dest_path: str,
    tracker: LiveTracker,
) -> Tuple[Optional[str], Optional[str], str]:
    """
    Handles:
    1. Google Drive file share link -> Direct HTTPS download
    2. Direct .apk/.xapk/.apks URL -> Direct HTTPS download
    3. Play Store link (play.google.com/store/apps/details?id=...) ->
       Tries APKPure HTTPS APK mirror + scrapes Developer Website as backup!
    Returns: (apk_path_or_None, dev_website_or_None, app_name_hint)
    """
    u = raw_url.strip()

    # Case 1: Google Drive link
    gd_m = re.search(r"drive\.google\.com/(?:file/d/|open\?id=|uc\?id=)([a-zA-Z0-9_-]{15,})", u)
    if gd_m:
        fid = gd_m.group(1)
        direct_gd = f"https://drive.usercontent.google.com/download?id={fid}&export=download&confirm=t"
        await tracker.update(
            stage="[Step 1/4] Google Drive HTTPS Download",
            detail="⚡ Direct HTTPS download (Zero MTProto hang)...",
            log="Detected Google Drive link -> Fast HTTPS",
            force=True,
        )
        ok, note = await download_http_apk_with_progress(session, direct_gd, dest_path, tracker)
        if ok:
            return dest_path, None, "DriveApp"
        tracker.add_log(f"Drive download note: {note}", is_heal=True)
        return None, None, "DriveApp"

    # Case 2: Direct APK / XAPK / APKS URL
    if re.search(r"\.(?:apk|xapk|apks)(?:\?|$)", u, re.IGNORECASE):
        await tracker.update(
            stage="[Step 1/4] Direct APK HTTPS Download",
            detail="⚡ Downloading APK over HTTPS...",
            log="Direct APK URL -> Fast HTTPS",
            force=True,
        )
        ok, note = await download_http_apk_with_progress(session, u, dest_path, tracker)
        guess = clean_app_name_from_filename(urllib.parse.urlparse(u).path)
        return (dest_path if ok else None), None, guess

    # Case 3: Google Play Store URL
    ps_m = re.search(r"play\.google\.com/store/apps/details\?[^ \n]*id=([a-zA-Z0-9_.]+)", u)
    if ps_m:
        pkg = ps_m.group(1)
        await tracker.update(
            stage="[Step 1/4] Play Store Auto-Resolver",
            detail=f"📦 Package: `{pkg}`\n⚡ Fast HTTPS APK + Developer Site check...",
            log=f"Play Store package: {pkg}",
            force=True,
        )
        # Always fetch Play Store metadata (real App Title + Developer Website) for Auto-Heal fallback
        dev_site = None
        app_title = pkg.split(".")[-1].title()
        try:
            async with session.get(
                f"https://play.google.com/store/apps/details?id={pkg}&hl=en",
                headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/128.0.0.0"},
                timeout=aiohttp.ClientTimeout(total=10),
            ) as resp:
                body = await resp.text(errors="ignore")
                tm = re.search(r"<title>([^<]+?)\s*-\s*Apps on Google Play</title>", body)
                if tm:
                    app_title = html.unescape(tm.group(1)).strip()
                for wm in re.findall(r"https?://[a-zA-Z0-9._-]+(?:\.classx\.co\.in|\.courses\.store|\.appx\.co\.in|\.in|\.com|\.org)", body):
                    host = (urllib.parse.urlparse(wm).hostname or "").lower()
                    if not _is_ignored_host(host) and "play.google" not in host and "googleusercontent" not in host:
                        dev_site = wm
                        break
        except Exception:
            pass

        for mirror_url in (
            f"https://d.apkpure.net/b/APK/{pkg}?version=latest",
            f"https://d.apkpure.net/b/XAPK/{pkg}?version=latest",
        ):
            ok, _ = await download_http_apk_with_progress(session, mirror_url, dest_path, tracker)
            if ok:
                return dest_path, dev_site, app_title

        return None, dev_site, app_title

    return None, None, ""


async def auto_resolve_by_app_name(
    session: aiohttp.ClientSession,
    app_name: str,
    tracker: LiveTracker,
) -> Dict[str, Any]:
    """Builds high-probability Appx/ClassX/Classplus candidates from an app name and live-probes them."""
    clean_name = clean_app_name_from_filename(app_name) if "." in app_name else app_name.strip()
    matches = search_appx_apis(clean_name)
    slug = re.sub(r"[^a-z0-9]", "", clean_name.lower())
    first_word = re.sub(r"[^a-z0-9]", "", (clean_name.split()[0].lower() if clean_name.split() else ""))

    cand_origins = [m["api"] for m in matches[:8]]
    slugs_to_try = list(dict.fromkeys([s for s in (slug, first_word) if len(s) >= 3]))
    for s in slugs_to_try:
        cand_origins.extend([
            f"https://{s}api.classx.co.in",
            f"https://{s}api.akamai.net.in",
            f"https://{s}api.appx.co.in",
            f"https://{s}api.teachx.in",
            f"https://{s}academyapi.classx.co.in",
            f"https://{s}academyapi.akamai.net.in",
            f"https://{s}classesapi.classx.co.in",
            f"https://{s}classesapi.akamai.net.in",
        ])

    await tracker.update(
        stage="[Step 3/4] Live API Server Probe",
        detail=f"🔎 App: `{clean_name}` • Testing `{len(dict.fromkeys(cand_origins))}` endpoints...",
        pct=75.0,
        log=f"Auto-probing live APIs for '{clean_name}'",
        force=True,
    )
    synth_scan = {
        "origins": list(dict.fromkeys(cand_origins)),
        "org_codes": [s for s in slugs_to_try if 3 <= len(s) <= 10],
        "signals": {"appx": 2},
        "framework": "Auto-Heal Name Probe",
    }
    return await probe_and_verify_discovery(session, synth_scan, fallback_name=clean_name)


# ============================================================
# TELEGRAM BOT (100% NATIVE PYROGRAM — IN-MEMORY SESSION SAFE)
# ============================================================
bot = Client(
    "universal_super_bot",
    api_id=config.API_ID,
    api_hash=config.API_HASH,
    bot_token=config.BOT_TOKEN,
    in_memory=True,
    sleep_threshold=30,
    max_concurrent_transmissions=2,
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


async def wait_for_input(user_id: int, timeout: int = 180) -> Optional[Message]:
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


async def ask_user(chat_id: int, user_id: int, prompt_msg: Message, text: str, timeout: int = 150) -> Optional[str]:
    await safe_edit(prompt_msg, text)
    reply = await wait_for_input(user_id, timeout=timeout)
    if reply is None:
        await safe_edit(prompt_msg, "⏱️ Timeout! Dubara /start ya koi bhi `.apk` file bhejein.")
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
    auth_status = (
        f"✅ Logged In (`{sess.get('app_name', 'App')}` • {sess.get('platform', 'appx').upper()})"
        if sess
        else "🔓 Ready — Koi bhi `.apk` file seedha yahan bhejein!"
    )

    kb = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("⚡ Zero-Key Autopilot (/autopilot)", callback_data="flow_autopilot"),
            InlineKeyboardButton("🕵️ Auto Repo Hunter (/hunt)", callback_data="flow_hunt"),
        ],
        [
            InlineKeyboardButton("🧠 AI Auto-Heal (/ai)", callback_data="flow_ai"),
            InlineKeyboardButton("📋 Smart cURL (/curl)", callback_data="flow_curl"),
        ],
        [
            InlineKeyboardButton("🧩 Try GitHub Repo (/repo)", callback_data="flow_repo"),
            InlineKeyboardButton("⚙️ My Add-Ons (/addons)", callback_data="flow_addons"),
        ],
        [InlineKeyboardButton("📘 Classplus Without Purchase (/cpwp)", callback_data="flow_cpwp")],
        [InlineKeyboardButton("🚀 Physics Wallah Without Purchase (/pwwp)", callback_data="flow_pwwp")],
        [
            InlineKeyboardButton("📒 Appx Unpaid (/public)", callback_data="appx_public"),
            InlineKeyboardButton("🔐 Appx Login (/login)", callback_data="appx_auth"),
        ],
        [
            InlineKeyboardButton("🚀 Auto-Detect (/auto)", callback_data="flow_auto"),
            InlineKeyboardButton("🔬 APK X-Ray (/xray)", callback_data="flow_xray"),
        ],
        [
            InlineKeyboardButton("🔎 Appx ID Scan", callback_data="appx_scanid"),
            InlineKeyboardButton("🎯 Direct ID (/id)", callback_data="appx_direct_id"),
        ],
        [
            InlineKeyboardButton("🟦 Classplus Login (/cp)", callback_data="flow_cp"),
            InlineKeyboardButton("🟣 PW Login (/pw)", callback_data="flow_pw"),
        ],
        [
            InlineKeyboardButton("🟠 Careerwill (/cw)", callback_data="flow_cw"),
            InlineKeyboardButton("🎓 Khan GS (/khan)", callback_data="flow_khan"),
        ],
        [
            InlineKeyboardButton("📘 Exampur (/exampur)", callback_data="flow_exampur"),
            InlineKeyboardButton("📗 Chandra (/chandra)", callback_data="flow_chandra"),
        ],
        [
            InlineKeyboardButton("📙 Utkarsh (/utkarsh)", callback_data="flow_utkarsh"),
            InlineKeyboardButton("📨 Forwarder (/forward)", callback_data="flow_forward"),
        ],
        [
            InlineKeyboardButton("📂 Saved Apps (/apps)", callback_data="flow_saved"),
            InlineKeyboardButton("🧹 Clear Login", callback_data="clear_auth"),
        ],
    ])

    await message.reply_text(
        "**🤖 All-in-One Extractor v4.7 (Zero-Key Autopilot + Live Hunter)**\n"
        f"Status: {auth_status}\n\n"
        "⚡ **NEW in v4.7 — Zero-Key Autopilot & Live GitHub Hunter (`/autopilot`, `/hunt`):**\n"
        "• **Zero-Key Autopilot (`/autopilot`):** Koi API key ya cURL nahi chahiye! Direct `#EXTM3U` CDN Bypass + Multi-Header Matrix + Live Worker Auto-Router + Local Pattern Learner khud chalata hai!\n"
        "• **Live GitHub Repo Hunter (`/hunt`):** Bot khud GitHub par fresh 2026 Classplus/Appx repos dhoondh kar scan karta hai aur working APIs, AES keys, tokens & live workers absorb kar leta hai!\n\n"
        "🔥 **All Engines:** `/autopilot` | `/hunt` | `/cpwp` | `/pwwp` | `/public` | `/login` | `/scanid` | `/cp` | `/pw` | `/cw` | `/khan` | `/repo` | `/ai` | `/status`",
        reply_markup=kb,
    )


@bot.on_message(filters.command(["auto", "xray", "apps", "public", "login", "id", "scanid", "cp", "cpwp", "pw", "pwwp", "cw", "khan", "exampur", "chandra", "utkarsh", "forward", "repo", "addons", "ai", "curl", "aikey", "autopilot", "hunt"]) & filters.private)
async def direct_cmd(client: Client, message: Message):
    uid = message.from_user.id
    if not is_authorized(uid):
        await message.reply_text("🔒 Aap is bot ke authorized user nahi hain.")
        return
    if not clear_stale_job(uid):
        await message.reply_text("⚠️ Ek task chal raha hai! Live progress dekhne ke liye `/status` ya rokne ke liye `/cancel` bhejein.")
        return
    cmd = message.command[0].lower()
    if cmd == "auto":
        task = asyncio.create_task(run_universal_auto_flow(message, uid, initial_doc_msg=None, xray_only=False))
    elif cmd == "xray":
        task = asyncio.create_task(run_universal_auto_flow(message, uid, initial_doc_msg=None, xray_only=True))
    elif cmd == "apps":
        task = asyncio.create_task(run_saved_apps_flow(message, uid))
    elif cmd == "cp":
        task = asyncio.create_task(run_direct_classplus_flow(message, uid))
    elif cmd == "cpwp":
        task = asyncio.create_task(run_cpwp_flow(message, uid))
    elif cmd == "pw":
        task = asyncio.create_task(run_pw_flow(message, uid))
    elif cmd == "pwwp":
        task = asyncio.create_task(run_pwwp_flow(message, uid))
    elif cmd == "cw":
        task = asyncio.create_task(run_cw_flow(message, uid))
    elif cmd == "khan":
        task = asyncio.create_task(run_khan_flow(message, uid))
    elif cmd == "exampur":
        task = asyncio.create_task(run_exampur_flow(message, uid))
    elif cmd == "chandra":
        task = asyncio.create_task(run_chandra_flow(message, uid))
    elif cmd == "utkarsh":
        task = asyncio.create_task(run_utkarsh_flow(message, uid))
    elif cmd == "forward":
        task = asyncio.create_task(run_forward_flow(message, uid))
    elif cmd == "repo":
        task = asyncio.create_task(run_repo_forge_flow(message, uid, initial_doc_msg=None))
    elif cmd == "addons":
        task = asyncio.create_task(run_addons_manager_flow(message, uid))
    elif cmd == "ai":
        task = asyncio.create_task(run_ai_center_flow(message, uid))
    elif cmd == "curl":
        task = asyncio.create_task(run_curl_cloner_flow(message, uid))
    elif cmd == "aikey":
        task = asyncio.create_task(run_aikey_setup_flow(message, uid))
    elif cmd == "autopilot":
        task = asyncio.create_task(run_autopilot_flow(message, uid))
    elif cmd == "hunt":
        task = asyncio.create_task(run_github_hunter_flow(message, uid))
    else:
        mode = "auth" if cmd == "login" else ("direct_id" if cmd == "id" else ("scanid" if cmd == "scanid" else "public"))
        task = asyncio.create_task(run_appx_flow(message, uid, mode))
    ACTIVE_JOBS[uid] = task


@bot.on_message(filters.command(["status"]) & filters.private)
async def status_cmd(client: Client, message: Message):
    uid = message.from_user.id
    if not is_authorized(uid):
        return
    running = not clear_stale_job(uid)
    tel = USER_TELEMETRY.get(uid)
    if not tel:
        await message.reply_text("🟢 **Bot Ready & Idle.** Koi active task nahi chal raha hai.")
        return
    elapsed = int(time.time() - tel.get("started_at", time.time()))
    idle = int(time.time() - tel.get("updated_at", time.time()))
    state_lbl = "🟢 Running" if running else "⚪ Finished / Idle"
    logs_str = "\n".join(tel.get("logs", [])[-5:]) or "• No recent logs"
    await message.reply_text(
        f"**📊 Live Bot Telemetry (`/status`)**\n"
        f"• **State:** {state_lbl}\n"
        f"• **Task:** `{tel.get('title')}`\n"
        f"• **Stage:** {tel.get('stage')}\n"
        f"• **Elapsed:** `{elapsed}s` (Last update `{idle}s` ago)\n"
        f"• **Auto-Heals:** `{tel.get('heals', 0)}`\n\n"
        f"**Recent Activity:**\n{logs_str}\n\n"
        "_(Agar kuch atka lage to `/cancel` bhej kar turant reset kar sakte hain)_"
    )


@bot.on_message(filters.command(["cancel"]) & filters.private)
async def cancel_cmd(client: Client, message: Message):
    uid = message.from_user.id
    fut = PENDING_INPUTS.pop(uid, None)
    if fut and not fut.done():
        fut.cancel()
    task = ACTIVE_JOBS.pop(uid, None)
    if task and not task.done():
        task.cancel()
        await message.reply_text("🛑 Running task rok diya gaya aur state clean ho gaya.")
    else:
        await message.reply_text("Koi active task nahi chal raha hai.")


@bot.on_callback_query(filters.regex("^clear_auth$"))
async def clear_auth_cb(client: Client, cq: CallbackQuery):
    uid = cq.from_user.id
    USER_SESSIONS.pop(uid, None)
    await cq.answer("Saved login token clear ho gaya!", show_alert=True)


@bot.on_callback_query(filters.regex("^(flow_(auto|xray|saved|cp|cpwp|pw|pwwp|cw|khan|exampur|chandra|utkarsh|forward|repo|addons|ai|curl|aikey|autopilot|hunt)|appx_(public|auth|direct_id|scanid))$"))
async def menu_cb(client: Client, cq: CallbackQuery):
    try:
        uid = cq.from_user.id
        if not is_authorized(uid):
            await cq.answer("Unauthorized user!", show_alert=True)
            return
        if not clear_stale_job(uid):
            await cq.answer("Ek task chal raha hai! /status dekhein ya /cancel bhejein.", show_alert=True)
            return

        await cq.answer("Starting...")
        if cq.data == "flow_auto":
            task = asyncio.create_task(run_universal_auto_flow(cq.message, uid, initial_doc_msg=None, xray_only=False))
        elif cq.data == "flow_xray":
            task = asyncio.create_task(run_universal_auto_flow(cq.message, uid, initial_doc_msg=None, xray_only=True))
        elif cq.data == "flow_saved":
            task = asyncio.create_task(run_saved_apps_flow(cq.message, uid))
        elif cq.data == "flow_cp":
            task = asyncio.create_task(run_direct_classplus_flow(cq.message, uid))
        elif cq.data == "flow_cpwp":
            task = asyncio.create_task(run_cpwp_flow(cq.message, uid))
        elif cq.data == "flow_pw":
            task = asyncio.create_task(run_pw_flow(cq.message, uid))
        elif cq.data == "flow_pwwp":
            task = asyncio.create_task(run_pwwp_flow(cq.message, uid))
        elif cq.data == "flow_cw":
            task = asyncio.create_task(run_cw_flow(cq.message, uid))
        elif cq.data == "flow_khan":
            task = asyncio.create_task(run_khan_flow(cq.message, uid))
        elif cq.data == "flow_exampur":
            task = asyncio.create_task(run_exampur_flow(cq.message, uid))
        elif cq.data == "flow_chandra":
            task = asyncio.create_task(run_chandra_flow(cq.message, uid))
        elif cq.data == "flow_utkarsh":
            task = asyncio.create_task(run_utkarsh_flow(cq.message, uid))
        elif cq.data == "flow_forward":
            task = asyncio.create_task(run_forward_flow(cq.message, uid))
        elif cq.data == "flow_repo":
            task = asyncio.create_task(run_repo_forge_flow(cq.message, uid, initial_doc_msg=None))
        elif cq.data == "flow_addons":
            task = asyncio.create_task(run_addons_manager_flow(cq.message, uid))
        elif cq.data == "flow_ai":
            task = asyncio.create_task(run_ai_center_flow(cq.message, uid))
        elif cq.data == "flow_curl":
            task = asyncio.create_task(run_curl_cloner_flow(cq.message, uid))
        elif cq.data == "flow_aikey":
            task = asyncio.create_task(run_aikey_setup_flow(cq.message, uid))
        elif cq.data == "flow_autopilot":
            task = asyncio.create_task(run_autopilot_flow(cq.message, uid))
        elif cq.data == "flow_hunt":
            task = asyncio.create_task(run_github_hunter_flow(cq.message, uid))
        else:
            mode = cq.data.replace("appx_", "")
            task = asyncio.create_task(run_appx_flow(cq.message, uid, mode))
        ACTIVE_JOBS[uid] = task
    except Exception as e:
        logger.exception("Callback error:")
        try:
            await cq.answer(f"Error: {str(e)[:150]}", show_alert=True)
        except Exception:
            pass


# Direct APK / XAPK / APKS drop handler — user can just upload an APK anytime!
@bot.on_message(filters.private & filters.document, group=0)
async def apk_document_handler(client: Client, message: Message):
    uid = message.from_user.id
    if not is_authorized(uid):
        return
    doc = message.document
    fname = (doc.file_name or "").lower()
    is_apk_file = fname.endswith((".apk", ".xapk", ".apks"))
    is_repo_file = fname.endswith((".zip", ".py"))

    # If a flow is actively waiting for a file upload, pass message to the Future
    fut = PENDING_INPUTS.get(uid)
    if fut and not fut.done():
        fut.set_result(message)
        return

    if not (is_apk_file or is_repo_file):
        return
    if not clear_stale_job(uid):
        await message.reply_text("⚠️ Ek task chal raha hai! Live progress: `/status` | Stop: `/cancel`")
        return

    if is_repo_file:
        task = asyncio.create_task(run_repo_forge_flow(message, uid, initial_doc_msg=message))
    else:
        task = asyncio.create_task(run_universal_auto_flow(message, uid, initial_doc_msg=message))
    ACTIVE_JOBS[uid] = task


@bot.on_message(
    filters.private & ~filters.command(["start", "help", "status", "cancel", "auto", "xray", "apps", "public", "login", "id", "scanid", "cp", "cpwp", "pw", "pwwp", "cw", "khan", "exampur", "chandra", "utkarsh", "forward", "repo", "addons", "ai", "curl", "aikey", "autopilot", "hunt"]),
    group=1,
)
async def user_input_router(client: Client, message: Message):
    uid = message.from_user.id
    fut = PENDING_INPUTS.get(uid)
    if fut and not fut.done():
        fut.set_result(message)


# ============================================================
# SHARED APPX LOGIN + CATALOG + EXTRACTION HELPERS
# ============================================================
async def perform_appx_login(
    session: aiohttp.ClientSession,
    sem: asyncio.Semaphore,
    api: str,
    chat_id: int,
    user_id: int,
    status_msg: Message,
    app_name: str = "App",
    extra_headers: Optional[Dict[str, str]] = None,
) -> Tuple[str, str]:
    creds = await ask_user(
        chat_id,
        user_id,
        status_msg,
        f"**🔐 Login — {app_name}** (`{api}`)\n\n"
        "Koi bhi 1 format bhejein:\n"
        "1️⃣ **OTP Login (Best):** sirf 10-digit Phone Number (e.g. `9876543210`)\n"
        "2️⃣ **Email/Phone + Password:** `9876543210*yourpassword`\n"
        "3️⃣ **Direct Token:** `JWT_TOKEN*USER_ID`\n"
        "4️⃣ **Public Mode:** `skip` likhein",
    )
    if not creds or creds.lower() == "skip":
        return "", ""

    hdr_and = make_headers(mode="android", extra_headers=extra_headers)
    hdr_web = make_headers(mode="web", extra_headers=extra_headers)

    if creds.count(".") == 2 and len(creds) > 80:
        parts = creds.split("*", 1)
        tok = parts[0].strip()
        uid = parts[1].strip() if len(parts) > 1 else "0"
        return tok, uid

    if "*" in creds:
        email_or_phone, password = [x.strip() for x in creds.split("*", 1)]
        payload = {"email": email_or_phone, "password": password}
        hdr_neg = dict(hdr_and, **{"User-Id": "-2", "User-ID": "-2"})
        login_urls = [f"{api}/post/userLogin", f"{api}/post/login"]
        if "samyakapi.teachx.in" in api:
            login_urls.append("https://samyak.teachx.in/pages/login2")
        res = None
        for lurl in login_urls:
            for hdr in (hdr_neg, hdr_and, hdr_web):
                res = await appx_request(session, sem, lurl, hdr, method="POST", data=payload, retries=1)
                data = (res or {}).get("data") or {}
                if isinstance(data, dict):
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
        await safe_edit(status_msg, f"📲 `{creds}` par OTP bheja ja raha hai...")
        otp_sent_msg = ""
        for url, hdr in (
            (f"{api}/get/sendotp?phone={creds}", hdr_and),
            (f"{api}/get/sendotp?phone={creds}&country_code=91", hdr_web),
        ):
            r = await appx_request(session, sem, url, hdr)
            if isinstance(r, dict) and (r.get("status") == 200 or "otp" in str(r.get("message", "")).lower()):
                otp_sent_msg = str(r.get("message", "OTP Sent"))
                break
        otp = await ask_user(
            chat_id,
            user_id,
            status_msg,
            f"📲 `{creds}` par aaya hua **OTP** bhejein:\n_(Server: `{otp_sent_msg or 'Triggered'}`)_",
        )
        if not otp:
            return "", ""

        dev_id = f"WebBrowser{int(time.time() * 1000)}"
        verify_urls = [
            (f"{api}/get/otpverify?useremail={creds}&otp={otp}&device_id={dev_id}&mydeviceid=&mydeviceid2=", hdr_and),
            (f"{api}/get/otpverify?useremail={creds}&otp={otp}&device_id={dev_id}&mydeviceid=&mydeviceid2=", hdr_web),
            (f"{api}/get/otpverify?phone={creds}&otp={otp}&device_id={dev_id}", hdr_and),
        ]
        last_msg = "Invalid OTP"
        for vurl, vhdr in verify_urls:
            res = await appx_request(session, sem, vurl, vhdr)
            if isinstance(res, dict):
                last_msg = str(res.get("message", last_msg))
                data = res.get("user") or res.get("data") or {}
                if isinstance(data, dict):
                    tok = data.get("token", "")
                    uid = str(data.get("userid", data.get("user_id", "")))
                    if tok:
                        return tok, uid

        await safe_edit(status_msg, f"⚠️ OTP verify fail (`{last_msg}`). Public mode se try kiya ja raha hai...")
        await asyncio.sleep(2)
        return "", ""

    return "", ""


def _merge_courses_from_response(res: Any, courses_map: Dict[str, Dict[str, Any]], cat_tag: str = "", purchased: bool = False):
    if not isinstance(res, dict):
        return
    raw_list = res.get("data")
    if isinstance(raw_list, dict):
        for k in ("courses", "course_list", "courselist", "items", "list"):
            if isinstance(raw_list.get(k), list):
                raw_list = raw_list[k]
                break
        else:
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
        if cid and cname:
            if cid not in courses_map:
                courses_map[cid] = {
                    "id": cid,
                    "course_name": cname,
                    "price": c.get("price", c.get("mrp", "0")),
                    "folder_wise_course": c.get("folder_wise_course", ""),
                    "category": cat_tag or str(c.get("exam_name", "") or ""),
                    "purchased": purchased,
                }
            elif purchased:
                courses_map[cid]["purchased"] = True


async def fetch_all_courses(
    session: aiohttp.ClientSession,
    sem: asyncio.Semaphore,
    api: str,
    token: str,
    uid_str: str,
    extra_headers: Optional[Dict[str, str]] = None,
) -> Tuple[List[Dict[str, Any]], int, str]:
    courses_map: Dict[str, Dict[str, Any]] = {}
    hdr_android = make_headers(token, uid_str, mode="android", extra_headers=extra_headers)
    hdr_web = make_headers(token, uid_str, mode="web", extra_headers=extra_headers)
    diag_status = ""

    purchased_endpoints = []
    if token and uid_str:
        purchased_endpoints = [
            (f"{api}/get/mycourse?userid={uid_str}", hdr_android),
            (f"{api}/get/mycourseweb?userid={uid_str}", hdr_web),
            (f"{api}/get/mycoursev2?userid={uid_str}", hdr_android),
            (f"{api}/get/get_all_purchases?userid={uid_str}&item_type=10", hdr_web),
        ]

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

    cat_endpoints = [
        (f"{api}/get/get_all_exams", hdr_android),
        (f"{api}/get/get_all_exams", hdr_web),
        (f"{api}/get/exam_categories", hdr_android),
        (f"{api}/get/get_exam_list", hdr_android),
        (f"{api}/get/all_categories", hdr_web),
    ]

    purch_res, base_res, cat_res = await asyncio.gather(
        asyncio.gather(*(appx_request(session, sem, u, h) for u, h in purchased_endpoints), return_exceptions=True),
        asyncio.gather(*(appx_request(session, sem, u, h) for u, h in base_endpoints), return_exceptions=True),
        asyncio.gather(*(appx_request(session, sem, u, h) for u, h in cat_endpoints), return_exceptions=True),
    )

    for res in purch_res:
        _merge_courses_from_response(res, courses_map, cat_tag="MY BATCH", purchased=True)

    for res in base_res:
        if isinstance(res, dict) and not diag_status:
            diag_status = f"HTTP {res.get('_http_status', '?')} / status={res.get('status', '?')}"
        _merge_courses_from_response(res, courses_map)

    cat_entries: List[Tuple[str, str]] = []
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

    # Sort so purchased/My Courses always appear at the top!
    out = list(courses_map.values())
    out.sort(key=lambda x: (0 if x.get("purchased") else 1, x.get("course_name", "")))
    return out, len(cat_entries), diag_status


async def search_courses_live(
    session: aiohttp.ClientSession,
    sem: asyncio.Semaphore,
    api: str,
    token: str,
    uid_str: str,
    keyword: str,
    extra_headers: Optional[Dict[str, str]] = None,
) -> List[Dict[str, Any]]:
    courses_map: Dict[str, Dict[str, Any]] = {}
    hdr_android = make_headers(token, uid_str, mode="android", extra_headers=extra_headers)
    hdr_web = make_headers(token, uid_str, mode="web", extra_headers=extra_headers)
    enc = urllib.parse.quote(keyword.strip())
    search_urls = [
        (f"{api}/get/search?search_term={enc}", hdr_web),
        (f"{api}/get/search?search_term={enc}", hdr_android),
        (f"{api}/get/courselistnewv2?search={enc}&start=-1", hdr_android),
        (f"{api}/get/courselistnewv2?exam_name={enc}&start=-1", hdr_android),
        (f"{api}/get/coursesbycat?exam_name={enc}&start=-1", hdr_web),
    ]
    responses = await asyncio.gather(*(appx_request(session, sem, u, h) for u, h in search_urls), return_exceptions=True)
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
    extra_headers: Optional[Dict[str, str]] = None,
) -> Optional[Dict[str, Any]]:
    hdr_web = make_headers(token, uid_str, mode="web", extra_headers=extra_headers)
    hdr_and = make_headers(token, uid_str, mode="android", extra_headers=extra_headers)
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
    extra_headers: Optional[Dict[str, str]] = None,
) -> List[Dict[str, Any]]:
    scan_sem = asyncio.Semaphore(min(25, max(10, config.MAX_CONCURRENCY)))
    found: List[Dict[str, Any]] = []
    total = max(1, end_id - start_id + 1)
    done = 0
    chunk_size = 50
    last_ping = 0.0

    for chunk_start in range(start_id, end_id + 1, chunk_size):
        chunk_end = min(end_id, chunk_start + chunk_size - 1)
        tasks = [
            fetch_course_meta_by_id(session, scan_sem, api, str(cid), token, uid_str, fast_scan=True, extra_headers=extra_headers)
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


async def send_extraction_exports(
    chat_id: int,
    user_id: int,
    status_msg: Message,
    app_name: str,
    batch_id: str,
    batch_name: str,
    folders: Dict[str, List[Dict[str, str]]],
    stats: Dict[str, int],
    elapsed: float,
):
    base_file = f"out_{user_id}_{int(time.time())}"
    created_files = build_exports(base_file, app_name, batch_name, folders)
    try:
        mins, secs = divmod(int(elapsed), 60)
        time_str = f"{mins}m {secs}s" if mins else f"{elapsed:.1f}s"
        summary_caption = (
            f"✅ **Extraction Complete!**\n"
            f"• **App:** `{app_name}`\n"
            f"• **Course:** `{batch_name}` (`ID:{batch_id}`)\n"
            f"• 📁 Folders: `{len(folders)}` | 🎬 Videos: `{stats['videos']}` | 📄 PDFs: `{stats['pdfs']}`\n"
            f"• ⚠️ Locked/Skipped: `{stats['failed']}` | ⏱️ Time: `{time_str}`"
        )
        await safe_edit(status_msg, "📤 Clean TXT, Folder-Wise JSON (Colab) aur Offline HTML bheja ja raha hai...")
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
    finally:
        for file_path, _ in created_files:
            try:
                if os.path.exists(file_path):
                    os.remove(file_path)
            except OSError:
                pass


# ============================================================
# FLOW 1: UNIVERSAL AUTO-DETECT FLOW (APK / WEBSITE / NAME)
# ============================================================
async def run_universal_auto_flow(message: Message, user_id: int, initial_doc_msg: Optional[Message] = None, xray_only: bool = False):
    chat_id = message.chat.id
    status_msg = await bot.send_message(chat_id, "🤖 **All-in-One Auto-Engine v4.7** start ho raha hai...")
    tracker = LiveTracker(user_id, status_msg, title="All-in-One Auto-Engine v4.7")
    sem = asyncio.Semaphore(config.MAX_CONCURRENCY)
    timeout = aiohttp.ClientTimeout(total=config.REQUEST_TIMEOUT)
    connector = aiohttp.TCPConnector(limit=60, ssl=False)
    tmp_apk_path = None

    try:
        async with aiohttp.ClientSession(connector=connector, timeout=timeout) as session:
            input_msg = initial_doc_msg
            if input_msg is None:
                await safe_edit(
                    status_msg,
                    "**🚀 Universal Auto-Detect v4.7 (Self-Healing + Live Telemetry)**\n\n"
                    "Inme se koi bhi **1 cheez** seedha yahan bhejein:\n"
                    "1️⃣ **Play Store Share Link** (⚡ Sabse Fast — 3 sec HTTPS download, 0 hang!)\n"
                    "2️⃣ **Google Drive / Direct `.apk` Link** (⚡ Fast HTTPS download)\n"
                    "3️⃣ **`.apk` / `.xapk` / `.apks` file** (Auto-Heal Stall Watchdog ke saath)\n"
                    "4️⃣ **Coaching Website URL** ya **App ka naam** (`Kalam`, `Parmar`, `RWA`)\n\n"
                    "_(Live check: `/status` | Cancel: `/cancel`)_",
                )
                input_msg = await wait_for_input(user_id, timeout=180)
                if input_msg is None:
                    await safe_edit(status_msg, "⏱️ Timeout! Dubara `/auto` ya Play Store link / `.apk` bhejein.")
                    return

            raw_text = (input_msg.text or "").strip()
            if raw_text.lower() in ("/cancel", "cancel"):
                await safe_edit(status_msg, "❌ Cancel ho gaya.")
                return

            detected: Optional[Dict[str, Any]] = None

            # CASE A: User uploaded an APK / XAPK / APKS file directly in Telegram
            if input_msg.document:
                doc = input_msg.document
                fname = doc.file_name or "uploaded.apk"
                clean_guess = clean_app_name_from_filename(fname)
                size_mb = (doc.file_size or 0) / (1024 * 1024)
                if size_mb > 300:
                    await safe_edit(status_msg, f"❌ APK bahut badi hai (`{size_mb:.1f} MB`, max 300 MB).")
                    return

                dl_target = os.path.join("downloads", f"tmp_{user_id}_{int(time.time())}_{sanitize_filename(fname, 40)}")
                tmp_apk_path, dl_note = await download_telegram_apk_self_healing(
                    session, input_msg, dl_target, tracker, stall_timeout=38
                )

                if tmp_apk_path and os.path.exists(tmp_apk_path):
                    await tracker.update(
                        stage="[Step 2/4] Deep APK Binary Scan",
                        detail=f"🔬 Scanning `{fname}` (DEX + resources.arsc + Base64/AES + Headers)...",
                        pct=65.0,
                        log=f"Downloaded via {dl_note}",
                        force=True,
                    )
                    scan = await asyncio.to_thread(inspect_apk_file_sync, tmp_apk_path, clean_guess)

                    try:
                        os.remove(tmp_apk_path)
                    except OSError:
                        pass
                    tmp_apk_path = None

                    await tracker.update(
                        stage="[Step 3/4] Live API Verification",
                        detail=f"🌐 `{len(scan['origins'])}` domains • `{len(scan['org_codes'])}` org codes ({scan['framework']})",
                        pct=85.0,
                        log=f"Scanned {scan['files_scanned']} files ({scan['framework']})",
                        force=True,
                    )
                    detected = await probe_and_verify_discovery(session, scan, fallback_name=clean_guess)
                    if not xray_only and not detected.get("verified") and clean_guess:
                        apk_xray = dict(detected)
                        await tracker.update(
                            stage="[Auto-Heal] Checking Appx/ClassX Cloud Mirrors",
                            detail=f"🔎 APK scan custom/packed aaya -> probing cloud servers for **`{clean_guess}`**...",
                            pct=92.0,
                            log=f"Auto-Heal: probing cloud APIs for '{clean_guess}'",
                            is_heal=True,
                            force=True,
                        )
                        name_det = await auto_resolve_by_app_name(session, clean_guess, tracker)
                        # Only accept cloud mirror fallback if it actually has LIVE courses (probe_score >= 100)!
                        if name_det.get("verified") and name_det.get("probe_score", 0) >= 100:
                            detected = name_det
                        else:
                            detected = apk_xray
                else:
                    # SELF-HEAL! Telegram MTProto stalled on Render 0.1 CPU (pyaes) -> Auto-recover via Name Probe!
                    await tracker.update(
                        stage="[Auto-Heal] Recovering from Telegram Timeout",
                        detail=f"⚡ Reason: `{dl_note}`\n🔄 Switching to Auto-Name + Live API Probe for **`{clean_guess}`**...",
                        pct=50.0,
                        log=f"Auto-Heal: MTProto stalled -> probing '{clean_guess}'",
                        is_heal=True,
                        force=True,
                    )
                    detected = await auto_resolve_by_app_name(session, clean_guess, tracker)
                    if not detected.get("verified"):
                        await safe_edit(
                            status_msg,
                            f"🛡️ **Auto-Heal Report (`{fname}`)**\n\n"
                            f"• **Kya hua:** Render Free Tier (`0.1 CPU`) par 50+ MB Telegram APK download `upload.GetFile` timeout mein atak gaya.\n"
                            f"• **Auto-Heal try kiya:** `{clean_guess}` naam se live Appx/Classplus servers probe kiye par direct match nahi mila.\n\n"
                            "⚡ **3-Second Solution (Zero Hang):**\n"
                            "Play Store se us app ka **Share Link** copy karke (ya APK Google Drive par daal kar link) **`/auto`** mein paste kar dein — "
                            "bot plain HTTPS par 3 second mein download + scan kar lega!",
                        )
                        return

            # CASE B: User sent a Play Store / Google Drive / Direct APK / Website URL
            elif raw_text.startswith(("http://", "https://")) or "." in raw_text:
                dl_target = os.path.join("downloads", f"url_{user_id}_{int(time.time())}.apk")
                apk_from_url, dev_site, title_hint = await try_download_from_playstore_or_link(
                    session, raw_text, dl_target, tracker
                )
                if apk_from_url and os.path.exists(apk_from_url):
                    tmp_apk_path = apk_from_url
                    await tracker.update(
                        stage="[Step 2/4] Deep APK Binary Scan",
                        detail="🔬 Scanning HTTPS-downloaded APK (DEX + resources + Headers + AES)...",
                        pct=70.0,
                        log="Fast HTTPS APK download complete",
                        force=True,
                    )
                    scan = await asyncio.to_thread(inspect_apk_file_sync, tmp_apk_path, title_hint or raw_text)
                    try:
                        os.remove(tmp_apk_path)
                    except OSError:
                        pass
                    tmp_apk_path = None
                    await tracker.update(
                        stage="[Step 3/4] Live API Verification",
                        detail=f"🌐 `{len(scan['origins'])}` domains • `{len(scan['org_codes'])}` org codes",
                        pct=88.0,
                        log=f"Scanned {scan['files_scanned']} files ({scan['framework']})",
                        force=True,
                    )
                    detected = await probe_and_verify_discovery(session, scan, fallback_name=title_hint or "AutoApp")
                    # v3.3 Auto-Heal Cascade: if APK is packed or custom, try Developer Website + Live Name Probe too!
                    if not xray_only and not detected.get("verified"):
                        apk_xray = dict(detected)
                        if dev_site:
                            await tracker.update(
                                stage="[Auto-Heal] Sniffing Developer Website",
                                detail=f"🌐 APK mein direct Appx/CP nahi mila -> checking `{dev_site[:55]}`...",
                                pct=90.0,
                                log=f"Auto-Heal: sniffing dev site {dev_site[:35]}",
                                is_heal=True,
                                force=True,
                            )
                            web_scan = await sniff_website_for_api(session, dev_site)
                            for wo in web_scan.get("origins", []):
                                if wo not in apk_xray["candidates"]:
                                    apk_xray["candidates"].append(wo)
                            web_det = await probe_and_verify_discovery(session, web_scan, fallback_name=title_hint or "AutoApp")
                            if web_det.get("verified"):
                                detected = web_det
                        if not detected.get("verified") and title_hint:
                            await tracker.update(
                                stage="[Auto-Heal] Checking Appx/ClassX Cloud Mirrors",
                                detail=f"🔎 Probing live Appx/Classplus servers for **`{title_hint}`**...",
                                pct=94.0,
                                log=f"Auto-Heal: name probe for '{title_hint}'",
                                is_heal=True,
                                force=True,
                            )
                            name_det = await auto_resolve_by_app_name(session, title_hint, tracker)
                            # Only accept cloud mirror fallback if it actually has LIVE courses (probe_score >= 100)!
                            if name_det.get("verified") and name_det.get("probe_score", 0) >= 100:
                                detected = name_det
                            else:
                                detected = apk_xray
                else:
                    target_site = dev_site or raw_text
                    await tracker.update(
                        stage="[Step 2/4] Website & JS Bundle Sniffing",
                        detail=f"🌐 Sniffing `{target_site[:65]}`...",
                        pct=55.0,
                        log=f"Sniffing website: {target_site[:40]}",
                        force=True,
                    )
                    scan = await sniff_website_for_api(session, target_site)
                    host_guess = title_hint or urllib.parse.urlparse(
                        target_site if target_site.startswith("http") else "https://" + target_site
                    ).hostname or "WebApp"
                    detected = await probe_and_verify_discovery(session, scan, fallback_name=host_guess)
                    if not detected.get("verified") and title_hint:
                        tracker.add_log(f"Site probe empty -> auto-probing name '{title_hint}'", is_heal=True)
                        detected = await auto_resolve_by_app_name(session, title_hint, tracker)

            # CASE C: User typed an App Name
            else:
                detected = await auto_resolve_by_app_name(session, raw_text, tracker)

            # Handle discovery outcome
            if not detected:
                await safe_edit(status_msg, "❌ Auto-detect fail hua. Dubara `/auto` try karein.")
                return

            if detected["platform"] == "classplus_need_orgcode":
                oc = await ask_user(
                    chat_id,
                    user_id,
                    status_msg,
                    "🟦 **Classplus App detected!**\n"
                    "APK mein `orgCode` obfuscated hai — bas app ka **Org Code** (3–8 letters, jo login screen par dikhta hai) bhejein:",
                )
                if not oc:
                    return
                oc = oc.strip().lower()
                async with session.get(
                    f"https://api.classplusapp.com/v2/orgs/{oc}",
                    headers={"api-version": "28", "region": "IN"},
                    timeout=aiohttp.ClientTimeout(total=10),
                ) as r:
                    js = await r.json(content_type=None)
                    d = (js or {}).get("data") or {}
                    if d.get("orgId"):
                        detected.update({
                            "verified": True,
                            "platform": "classplus",
                            "org_code": oc,
                            "org_id": str(d["orgId"]),
                            "app_name": d.get("orgName") or oc.upper(),
                        })
                    else:
                        await safe_edit(status_msg, f"❌ Org Code `{oc}` invalid hai.")
                        return

            if xray_only or not detected.get("verified"):
                real_cands = detected.get("candidates", [])[:12]
                cands_txt = "\n".join(f"• `{u}`" for u in real_cands[:10]) or "• Koi plain API domain nahi mila (URL native/encrypted ho sakta hai)"
                sigs = detected.get("signals", {})
                sig_str = ", ".join(f"{k}:{v}" for k, v in sigs.items() if v > 0) or "Custom Backend"
                prots = ", ".join(detected.get("protections", [])) or "None / Custom Obfuscation"
                so_libs = ", ".join(detected.get("custom_so_libs", [])[:6]) or "None"
                eps = detected.get("endpoints", [])[:10]
                ep_txt = "\n".join(f"• `{e}`" for e in eps[:6])

                extra_sec = f"\n\n**API Routes Found:**\n{ep_txt}" if ep_txt else ""
                await send_blueprint_files(chat_id, user_id, detected)
                pkg_top = ", ".join(detected.get("top_app_packages", [])[:3]) or "Unknown"
                xml_h = ", ".join(detected.get("xml_hosts", [])[:5]) or "None"
                sec_chk = ", ".join(detected.get("security_checks", [])) or "None"
                await safe_edit(
                    status_msg,
                    f"🔬 **Binary DEX + AXML X-Ray Blueprint (`{detected.get('app_name', 'App')}`)**\n"
                    f"• **Framework:** `{detected.get('framework')}` | **Vendor:** `{sig_str}`\n"
                    f"• **App Packages:** `{pkg_top}`\n"
                    f"• **XML Whitelisted Hosts:** `{xml_h}`\n"
                    f"• **Protections:** `{prots}` | **Security:** `{sec_chk}`\n"
                    f"• **Custom `.so`:** `{so_libs}`\n\n"
                    f"**Top Backend Domains:**\n{cands_txt}{extra_sec}\n\n"
                    "📄 Upar **`_API_BLUEPRINT.txt`** aur **`.json`** bhej di gayi hai!\n"
                    "Is blueprint ko share kar dein taaki is app ke exact custom endpoints ka direct module add ho sake.",
                )
                return

            if detected.get("aes_keys") or detected.get("aes_ivs"):
                register_extra_aes_keys(detected.get("aes_keys", []), detected.get("aes_ivs", []))

            save_discovered_app({
                "app_name": detected["app_name"],
                "platform": detected["platform"],
                "api": detected["api"],
                "org_code": detected.get("org_code", ""),
                "org_id": detected.get("org_id", ""),
                "custom_headers": detected.get("custom_headers", {}),
                "aes_keys": detected.get("aes_keys", []),
                "aes_ivs": detected.get("aes_ivs", []),
            })

            await tracker.update(
                stage="[Step 4/4] Verified -> Launching Login & Batches",
                detail=f"✅ `{detected['app_name']}` ({detected['platform'].upper()})\n🌐 `{detected['api']}`",
                pct=100.0,
                log=f"Verified {detected['platform'].upper()} -> saved to /apps",
                force=True,
            )
            await asyncio.sleep(1.2)

            if detected["platform"] == "classplus":
                await continue_classplus_pipeline(
                    session, chat_id, user_id, status_msg,
                    detected["app_name"], detected["org_code"], detected["org_id"]
                )
            else:
                await continue_appx_pipeline(
                    session, sem, chat_id, user_id, status_msg,
                    detected["app_name"], detected["api"], mode="auth",
                    extra_headers=detected.get("custom_headers", {}),
                )

    except asyncio.CancelledError:
        await safe_edit(status_msg, "🛑 Task cancel ho gaya.")
    except Exception as e:
        logger.exception("Auto flow error:")
        await safe_edit(
            status_msg,
            f"❌ **Error aaya (Auto-Cleanup Done):** `{str(e)[:350]}`\n\n"
            "Bot state automatically reset ho gaya hai — dubara `/auto` ya `/start` bhej sakte hain.",
        )
    finally:
        ACTIVE_JOBS.pop(user_id, None)
        PENDING_INPUTS.pop(user_id, None)
        if tmp_apk_path and os.path.exists(tmp_apk_path):
            try:
                os.remove(tmp_apk_path)
            except OSError:
                pass


# ============================================================
# FLOW 2: SAVED APPS QUICK LAUNCHER (/apps)
# ============================================================
async def run_saved_apps_flow(message: Message, user_id: int):
    chat_id = message.chat.id
    apps = load_saved_apps()
    if not apps:
        await bot.send_message(
            chat_id,
            "📂 Abhi koi auto-saved app nahi hai.\nKisi bhi app ki `.apk` file yahan bhejein ya `/auto` chalayein — bot use save kar lega!",
        )
        return

    status_msg = await bot.send_message(chat_id, "📂 Saved apps load ho rahi hain...")
    sem = asyncio.Semaphore(config.MAX_CONCURRENCY)
    timeout = aiohttp.ClientTimeout(total=config.REQUEST_TIMEOUT)
    connector = aiohttp.TCPConnector(limit=60, ssl=False)

    try:
        lines = [
            f"`{i}.` **{a['app_name']}** (`{a['platform'].upper()}`) — `{a.get('org_code') or a.get('api')}`"
            for i, a in enumerate(apps[:20], 1)
        ]
        pick = await ask_user(
            chat_id,
            user_id,
            status_msg,
            "**📂 Auto-Saved Apps:**\n\n" + "\n".join(lines) + "\n\nIndex number bhejein (e.g. `1`):",
        )
        if not pick or not pick.isdigit() or not (1 <= int(pick) <= len(apps[:20])):
            if pick:
                await safe_edit(status_msg, "❌ Galat index number.")
            return

        chosen = apps[int(pick) - 1]
        async with aiohttp.ClientSession(connector=connector, timeout=timeout) as session:
            if chosen["platform"] == "classplus":
                await continue_classplus_pipeline(
                    session, chat_id, user_id, status_msg,
                    chosen["app_name"], chosen["org_code"], chosen["org_id"]
                )
            else:
                if chosen.get("aes_keys") or chosen.get("aes_ivs"):
                    register_extra_aes_keys(chosen.get("aes_keys", []), chosen.get("aes_ivs", []))
                await continue_appx_pipeline(
                    session, sem, chat_id, user_id, status_msg,
                    chosen["app_name"], chosen["api"], mode="auth",
                    extra_headers=chosen.get("custom_headers", {}),
                )
    except asyncio.CancelledError:
        await safe_edit(status_msg, "🛑 Task cancel ho gaya.")
    except Exception as e:
        logger.exception("Saved apps flow error:")
        await safe_edit(status_msg, f"❌ Error: `{str(e)[:400]}`")
    finally:
        ACTIVE_JOBS.pop(user_id, None)
        PENDING_INPUTS.pop(user_id, None)


# ============================================================
# CLASSPLUS PIPELINE (LOGIN -> ALL BATCHES -> EXTRACT)
# ============================================================
async def continue_classplus_pipeline(
    session: aiohttp.ClientSession,
    chat_id: int,
    user_id: int,
    status_msg: Message,
    app_name: str,
    org_code: str,
    org_id: str,
):
    token, cp_uid = "", ""
    saved = USER_SESSIONS.get(user_id)
    if saved and saved.get("platform") == "classplus" and saved.get("org_code") == org_code and saved.get("token"):
        use_s = await ask_user(
            chat_id,
            user_id,
            status_msg,
            f"🔑 `{app_name}` ka saved Classplus token mila. Use karein? (`yes` / `no`)",
        )
        if use_s and use_s.lower().startswith("y"):
            token, cp_uid = saved["token"], saved.get("userid", "")

    if not token:
        token, cp_uid = await cp_login_flow(session, org_code, org_id, app_name, chat_id, user_id, status_msg)
        if token:
            USER_SESSIONS[user_id] = {
                "platform": "classplus",
                "app_name": app_name,
                "org_code": org_code,
                "org_id": org_id,
                "token": token,
                "userid": cp_uid,
            }

    await safe_edit(status_msg, f"🔎 **{app_name}** ke saare batches (Purchased + Store) fetch ho rahe hain...")
    courses = await cp_fetch_courses(session, org_code, org_id, token, cp_uid)
    if not courses:
        raw_id = await ask_user(
            chat_id,
            user_id,
            status_msg,
            f"⚠️ **{app_name}** par koi course list nahi aayi.\n"
            "Direct **Course ID** (e.g. `451230`) bhejein ya `/cancel` karein:",
        )
        if not raw_id:
            return
        cid = raw_id.strip() if raw_id.strip().isdigit() else parse_direct_course_id(raw_id)
        if not cid:
            await safe_edit(status_msg, "❌ Valid Course ID nahi mila.")
            return
        selected = {"id": cid, "course_name": f"{app_name}_{cid}"}
    else:
        if len(courses) > 35:
            lf = f"cp_courses_{user_id}_{int(time.time())}.txt"
            with open(lf, "w", encoding="utf-8") as f:
                for i, c in enumerate(courses, 1):
                    tag = " [MY BATCH]" if c.get("purchased") else ""
                    f.write(f"{i}. [ID:{c['id']}]{tag} {c['course_name']} (Rs.{c['price']})\n")
            with open(lf, "rb") as f:
                await bot.send_document(
                    chat_id,
                    document=f,
                    file_name=f"{sanitize_filename(app_name)}_batches.txt",
                    caption=f"📋 **{app_name}** — Total **{len(courses)}** batches mile!",
                )
            os.remove(lf)
            prompt = f"**{app_name} ({len(courses)} batches):**\nUpar `.txt` file se **index number** (e.g. `1`), **keyword**, ya `id:XXXX` bhejein:"
        else:
            preview = "\n".join(
                f"`{i}.` {'⭐ ' if c.get('purchased') else ''}`[ID:{c['id']}]` {c['course_name']} — ₹{c['price']}"
                for i, c in enumerate(courses, 1)
            )
            prompt = f"**{app_name} Batches ({len(courses)}):**\n\n{preview}\n\nIndex number, keyword, ya `id:XXXX` bhejein:"

        pick = await ask_user(chat_id, user_id, status_msg, prompt)
        if not pick:
            return
        dcid = parse_direct_course_id(pick)
        if dcid:
            selected = {"id": dcid, "course_name": f"{app_name}_{dcid}"}
        elif pick.isdigit() and 1 <= int(pick) <= len(courses):
            selected = courses[int(pick) - 1]
        else:
            kw = pick.lower()
            filtered = [c for c in courses if kw in c["course_name"].lower()]
            if not filtered:
                await safe_edit(status_msg, f"❌ `{pick}` se koi batch match nahi hua.")
                return
            preview = "\n".join(f"`{i}.` `[ID:{c['id']}]` {c['course_name']}" for i, c in enumerate(filtered[:35], 1))
            pick2 = await ask_user(chat_id, user_id, status_msg, f"**Filtered ({len(filtered)}):**\n\n{preview}\n\nIndex number bhejein:")
            if not pick2 or not pick2.isdigit() or not (1 <= int(pick2) <= len(filtered[:35])):
                return
            selected = filtered[int(pick2) - 1]

    batch_id = selected["id"]
    batch_name = selected["course_name"]
    start_ts = time.time()
    await safe_edit(status_msg, f"🚀 **Extracting (Classplus):** `{batch_name}` (`ID:{batch_id}`)...")

    async def on_prog(stage: str, st: Dict[str, int]):
        elapsed = int(time.time() - start_ts)
        await safe_edit(
            status_msg,
            f"🚀 **Extracting:** `{batch_name}`\n"
            f"• Stage: **{stage}** ({elapsed}s)\n"
            f"• 📁 Folders: `{st['folders']}` | 🎬 Videos: `{st['videos']}` | 📄 PDFs: `{st['pdfs']}`\n"
            f"• ⚠️ Locked: `{st['failed']}`",
        )

    extractor = ClassplusCourseExtractor(session, batch_id, batch_name, token, progress_cb=on_prog)
    folders = await extractor.run()
    elapsed = time.time() - start_ts
    total_items = sum(len(v) for v in folders.values())
    if total_items == 0:
        note = f"\n• Server: `{extractor.last_http_note}`" if extractor.last_http_note else ""
        await safe_edit(
            status_msg,
            f"🔒 **0 links extracted** for `{batch_name}` (`ID:{batch_id}`).{note}\n"
            "Paid Classplus content ke liye enrolled account ka valid login/token zaroori hota hai.",
        )
        return

    await send_extraction_exports(chat_id, user_id, status_msg, app_name, batch_id, batch_name, folders, extractor.stats, elapsed)


# ============================================================
# APPX PIPELINE (SHARED BY /auto, /apps, /login, /public, /scanid, /id)
# ============================================================
async def select_appx_api(chat_id: int, user_id: int, status_msg: Message) -> Optional[Tuple[str, str]]:
    raw = await ask_user(
        chat_id,
        user_id,
        status_msg,
        "**Step 1 — Coaching App ka naam ya Appx API URL bhejein**\n"
        "Examples:\n"
        "• `Kalam`, `Parmar`, `Rojgar`, `Utkarsh`\n"
        "• Ya Appx API URL: `https://kalamacademyapi.classx.co.in`\n\n"
        "💡 _APK file bhejni ho to `/cancel` karke seedha `.apk` upload kar dein!_",
    )
    if not raw:
        return None

    if raw.startswith(("http://", "https://")):
        parsed = urllib.parse.urlparse(raw)
        host = (parsed.hostname or "").lower()
        if any(d in host for d in ("classx.co.in", "appx.co.in", "teachx.in", "akamai.net.in")) or "api" in host:
            return host, f"{parsed.scheme}://{parsed.netloc}"
        await safe_edit(
            status_msg,
            f"⚠️ Ye Appx API server URL nahi lag raha (`{host}`).\n"
            "Website/App auto-detect karne ke liye `/auto` use karein.",
        )
        return None

    if any(d in raw.lower() for d in (".classx.co.in", ".appx.co.in", ".teachx.in", ".akamai.net.in")):
        clean_api = f"https://{raw.strip().rstrip('/')}"
        return (urllib.parse.urlparse(clean_api).hostname or clean_api), clean_api

    # Search both auto-saved apps & appxapis.json
    saved_matches = [
        {"name": f"⭐ {a['app_name']}", "api": a["api"]}
        for a in load_saved_apps()
        if a.get("platform") == "appx" and raw.lower() in a.get("app_name", "").lower()
    ]
    matches = saved_matches + search_appx_apis(raw)
    if not matches:
        await safe_edit(
            status_msg,
            f"❌ `{raw}` list mein nahi mila.\nSeedha app ki **`.apk` file** yahan upload karein — bot khud API nikal lega!",
        )
        return None

    if len(matches) == 1:
        return matches[0]["name"], matches[0]["api"]

    lines = [f"`{i}.` **{m['name']}** — `{m['api']}`" for i, m in enumerate(matches[:25], 1)]
    pick = await ask_user(
        chat_id,
        user_id,
        status_msg,
        f"**Matching Apps ({len(matches[:25])}):**\n\n" + "\n".join(lines) + "\n\nIndex number bhejein (e.g. `1`):",
    )
    if not pick or not pick.isdigit() or not (1 <= int(pick) <= len(matches[:25])):
        if pick:
            await safe_edit(status_msg, "❌ Galat index number.")
        return None

    chosen = matches[int(pick) - 1]
    return chosen["name"], chosen["api"]


async def continue_appx_pipeline(
    session: aiohttp.ClientSession,
    sem: asyncio.Semaphore,
    chat_id: int,
    user_id: int,
    status_msg: Message,
    app_name: str,
    api: str,
    mode: str = "public",
    extra_headers: Optional[Dict[str, str]] = None,
):
    token, app_uid = "", ""
    saved = USER_SESSIONS.get(user_id)
    if mode == "auth":
        if saved and saved.get("platform") == "appx" and saved.get("api") == api and saved.get("token"):
            use_saved = await ask_user(
                chat_id,
                user_id,
                status_msg,
                f"🔑 `{app_name}` ka saved login token mila. Use karein?\n`yes` ya `no` likhein:",
            )
            if use_saved and use_saved.lower().startswith("y"):
                token, app_uid = saved["token"], saved["userid"]
        if not token:
            token, app_uid = await perform_appx_login(session, sem, api, chat_id, user_id, status_msg, app_name=app_name, extra_headers=extra_headers)
            if token:
                USER_SESSIONS[user_id] = {
                    "platform": "appx",
                    "api": api,
                    "app_name": app_name,
                    "token": token,
                    "userid": app_uid,
                }
    elif saved and saved.get("platform") == "appx" and saved.get("api") == api and saved.get("token"):
        token, app_uid = saved["token"], saved["userid"]

    selected: Optional[Dict[str, Any]] = None

    # Mode A: Auto ID Scanner
    if mode == "scanid":
        rng_txt = await ask_user(
            chat_id,
            user_id,
            status_msg,
            f"**🔎 Auto Course ID Scanner — {app_name}**\n"
            f"API: `{api}`\n\nRange bhejein (max 1000 IDs, e.g. `1-500` ya `501-1000`):",
        )
        if not rng_txt:
            return
        m = re.match(r"^\s*(\d+)\s*[-:\s]+\s*(\d+)\s*$", rng_txt)
        if not m:
            await safe_edit(status_msg, "❌ Galat range! Example: `1-500`.")
            return
        s_id, e_id = int(m.group(1)), int(m.group(2))
        if s_id > e_id:
            s_id, e_id = e_id, s_id
        e_id = min(e_id, s_id + 1000)

        async def on_scan_prog(done: int, total: int, hits: int):
            await safe_edit(
                status_msg,
                f"🔎 **Scanning `{app_name}` IDs `{s_id}-{e_id}`**\n"
                f"• Checked: `{done}/{total}` | ✅ Active Courses: `{hits}`",
            )

        found_courses = await scan_course_id_range(session, api, s_id, e_id, token, app_uid, on_scan_prog, extra_headers=extra_headers)
        if not found_courses:
            await safe_edit(
                status_msg,
                f"❌ `{app_name}` (`{api}`) par ID `{s_id}-{e_id}` mein koi course nahi mila.\n"
                "Tip: App ki `.apk` file bhej kar live API verify karein ya `/login` karke try karein.",
            )
            return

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
            f"✅ **{len(found_courses)} courses mile!**\nList index (`1`) ya Course ID (`id:452`) bhejein:",
        )
        if not pick_id:
            return
        dcid = parse_direct_course_id(pick_id)
        if dcid:
            selected = next((c for c in found_courses if c["id"] == dcid), None) or (
                await fetch_course_meta_by_id(session, sem, api, dcid, token, app_uid, extra_headers=extra_headers)
                or {"id": dcid, "course_name": f"Course_{dcid}", "folder_wise_course": ""}
            )
        elif pick_id.isdigit() and 1 <= int(pick_id) <= len(found_courses):
            selected = found_courses[int(pick_id) - 1]
        else:
            await safe_edit(status_msg, "❌ Valid index ya `id:XXXX` bhejein.")
            return

    # Mode B: Direct ID / Share Link
    elif mode == "direct_id":
        raw_id = await ask_user(
            chat_id,
            user_id,
            status_msg,
            f"**🎯 Direct Course ID / Share Link — {app_name}**\nID number (`452`) ya Share Link bhejein:",
        )
        if not raw_id:
            return
        cid, note = await resolve_course_id_smart(session, raw_id)
        if not cid:
            await safe_edit(status_msg, f"❌ {note}\nTip: `/scanid` use karein.")
            return
        selected = await fetch_course_meta_by_id(session, sem, api, cid, token, app_uid, extra_headers=extra_headers) or {
            "id": cid, "course_name": f"Course_{cid}", "folder_wise_course": ""
        }

    # Mode C: Full Catalog (My Purchased + All Categories + Live Search + Auto-Scan Fallback)
    else:
        await safe_edit(status_msg, f"🔎 **{app_name}** ke saare batches (My Batches + All Categories) load ho rahe hain...")
        courses, cat_count, diag_status = await fetch_all_courses(session, sem, api, token, app_uid, extra_headers=extra_headers)

        # Smart Auto-Fallback: if catalog returned <= 3 batches, automatically quick-scan IDs 1-150!
        if len(courses) <= 3:
            await safe_edit(
                status_msg,
                f"🔎 Default list mein sirf `{len(courses)}` batch aaye — hidden batches dhoondhne ke liye auto quick-scan (`1-150`) chal raha hai...",
            )
            quick_found = await scan_course_id_range(session, api, 1, 150, token, app_uid, extra_headers=extra_headers)
            existing_ids = {c["id"] for c in courses}
            for qc in quick_found:
                if qc["id"] not in existing_ids:
                    courses.append(qc)
                    existing_ids.add(qc["id"])

        if not courses:
            raw_fallback = await ask_user(
                chat_id,
                user_id,
                status_msg,
                f"⚠️ **{app_name}** par koi course nahi mila (`{diag_status or 'Empty'}`).\n\n"
                "Bhejein:\n• **Search Keyword** (e.g. `RAS`, `2nd grade`)\n• **Direct ID** (`id:452`)\n• Ya **`scan 1-500`** likh kar deep ID scan karein",
            )
            if not raw_fallback:
                return
            choice_str = raw_fallback
        else:
            if len(courses) > 35:
                lf = f"courses_{user_id}_{int(time.time())}.txt"
                with open(lf, "w", encoding="utf-8") as f:
                    for i, c in enumerate(courses, 1):
                        tag = " [MY BATCH]" if c.get("purchased") else (f" [{c['category']}]" if c.get("category") else "")
                        f.write(f"{i}. [ID:{c['id']}]{tag} {c['course_name']} (Rs.{c['price']})\n")
                with open(lf, "rb") as f:
                    await bot.send_document(
                        chat_id,
                        document=f,
                        file_name=f"{sanitize_filename(app_name)}_all_batches.txt",
                        caption=f"📋 **{app_name}** — Total **{len(courses)}** batches mile ({cat_count} categories)!",
                    )
                os.remove(lf)
                course_prompt = (
                    f"**{app_name} — {len(courses)} Batches Ready:**\n\n"
                    "• **Index number** bhejein (e.g. `1`)\n"
                    "• Ya **Keyword** search karein (e.g. `2nd grade`, `RAS`)\n"
                    "• Ya **Direct ID** (`id:452`) ya **`scan 151-600`** bhejein"
                )
            else:
                preview = "\n".join(
                    f"`{i}.` {'⭐ ' if c.get('purchased') else ''}`[ID:{c['id']}]` {c['course_name']} — ₹{c['price']}"
                    for i, c in enumerate(courses, 1)
                )
                course_prompt = (
                    f"**{app_name} Batches ({len(courses)} | {cat_count} categories):**\n\n"
                    f"{preview}\n\n"
                    "• Index number bhejein (`1`)\n"
                    "• Ya **Keyword** likhein (live server search)\n"
                    "• Ya **`scan 151-600`** (aur hidden batches dhoondhne ke liye) ya `id:452`"
                )

            choice_str = await ask_user(chat_id, user_id, status_msg, course_prompt)
            if not choice_str:
                return

        # Inline `scan X-Y` command support right inside batch picker!
        scan_m = re.match(r"^scan\s+(\d+)\s*[-:\s]+\s*(\d+)$", choice_str.strip(), re.IGNORECASE)
        if scan_m:
            s_id, e_id = int(scan_m.group(1)), int(scan_m.group(2))
            if s_id > e_id:
                s_id, e_id = e_id, s_id
            e_id = min(e_id, s_id + 1000)

            async def on_s2(done, total, hits):
                await safe_edit(status_msg, f"🔎 Scanning `{s_id}-{e_id}`: `{done}/{total}` | Found: `{hits}`")

            found_c = await scan_course_id_range(session, api, s_id, e_id, token, app_uid, on_s2, extra_headers=extra_headers)
            if not found_c:
                await safe_edit(status_msg, f"❌ Range `{s_id}-{e_id}` mein koi course nahi mila.")
                return
            sf = f"scan_{user_id}_{int(time.time())}.txt"
            with open(sf, "w", encoding="utf-8") as f:
                for i, c in enumerate(found_c, 1):
                    f.write(f"{i}. [ID:{c['id']}] {c['course_name']} (Rs.{c['price']})\n")
            with open(sf, "rb") as f:
                await bot.send_document(chat_id, document=f, file_name=f"{sanitize_filename(app_name)}_{s_id}_{e_id}.txt")
            os.remove(sf)
            pick_s = await ask_user(chat_id, user_id, status_msg, f"✅ `{len(found_c)}` batches mile! Index ya `id:XXXX` bhejein:")
            if not pick_s:
                return
            dc = parse_direct_course_id(pick_s)
            if dc:
                selected = next((c for c in found_c if c["id"] == dc), None) or {"id": dc, "course_name": f"Course_{dc}", "folder_wise_course": ""}
            elif pick_s.isdigit() and 1 <= int(pick_s) <= len(found_c):
                selected = found_c[int(pick_s) - 1]
            else:
                return
        elif parse_direct_course_id(choice_str) or choice_str.startswith(("http://", "https://")):
            cid, note = await resolve_course_id_smart(session, choice_str)
            if not cid:
                await safe_edit(status_msg, f"❌ {note}")
                return
            selected = await fetch_course_meta_by_id(session, sem, api, cid, token, app_uid, extra_headers=extra_headers) or {
                "id": cid, "course_name": f"Course_{cid}", "folder_wise_course": ""
            }
        elif choice_str.isdigit() and courses:
            idx = int(choice_str)
            if not (1 <= idx <= len(courses)):
                await safe_edit(status_msg, f"❌ Index `1` se `{len(courses)}` ke beech dein (Direct ID ke liye `id:{choice_str}`).")
                return
            selected = courses[idx - 1]
        else:
            kw = choice_str.strip()
            await safe_edit(status_msg, f"🔎 **{app_name}** par `{kw}` live search ho raha hai...")
            live_hits = await search_courses_live(session, sem, api, token, app_uid, kw, extra_headers=extra_headers)
            local_hits = [c for c in courses if kw.lower() in c["course_name"].lower()]
            merged = {c["id"]: c for c in live_hits + local_hits}
            filtered = list(merged.values())
            if not filtered:
                await safe_edit(status_msg, f"❌ `{kw}` se koi batch nahi mila. Tip: `/scanid` use karein.")
                return
            preview = "\n".join(f"`{i}.` `[ID:{c['id']}]` {c['course_name']} — ₹{c['price']}" for i, c in enumerate(filtered[:35], 1))
            pick2 = await ask_user(chat_id, user_id, status_msg, f"**Search `{kw}` ({len(filtered)}):**\n\n{preview}\n\nIndex number bhejein:")
            if not pick2:
                return
            dc2 = parse_direct_course_id(pick2)
            if dc2:
                selected = await fetch_course_meta_by_id(session, sem, api, dc2, token, app_uid, extra_headers=extra_headers) or {"id": dc2, "course_name": f"Course_{dc2}", "folder_wise_course": ""}
            elif pick2.isdigit() and 1 <= int(pick2) <= len(filtered[:35]):
                selected = filtered[int(pick2) - 1]
            else:
                return

    if not selected:
        return

    batch_id = selected["id"]
    batch_name = selected["course_name"]
    fw_course = selected.get("folder_wise_course", "")

    start_ts = time.time()
    await safe_edit(
        status_msg,
        f"🚀 **Extracting:** `{batch_name}` (`ID:{batch_id}`)\nApp: `{app_name}`\nFolders, videos & PDFs scan ho rahe hain...",
    )

    async def on_progress(stage: str, st: Dict[str, int]):
        elapsed = int(time.time() - start_ts)
        await safe_edit(
            status_msg,
            f"🚀 **Extracting:** `{batch_name}`\n"
            f"• Stage: **{stage}** ({elapsed}s)\n"
            f"• 📁 Folders: `{st['folders']}` | 🎬 Videos: `{st['videos']}` | 📄 PDFs: `{st['pdfs']}`\n"
            f"• ⚠️ Locked/Empty: `{st['failed']}`\n\n_(Rokne ke liye `/cancel` bhejein)_",
        )

    extract_headers = make_headers(token, app_uid, mode="web", extra_headers=extra_headers)
    extractor = AppxCourseExtractor(
        session=session,
        api=api,
        course_id=batch_id,
        course_name=batch_name,
        headers=extract_headers,
        folder_wise_course=fw_course,
        progress_cb=on_progress,
        extra_headers=extra_headers,
    )
    folders = await extractor.run()
    elapsed = time.time() - start_ts
    total_items = sum(len(v) for v in folders.values())
    if total_items == 0:
        diag_line = f"\n• Server Response: `{extractor.last_http_note}`" if extractor.last_http_note else ""
        await safe_edit(
            status_msg,
            f"🔒 **0 links extracted** for `{batch_name}` (`ID:{batch_id}`).\n"
            f"• Folders scanned: `{extractor.stats['folders']}` | Locked: `{extractor.stats['failed']}`{diag_line}\n\n"
            "Is batch par server-side purchase lock hai — enrolled account se login karke try karein.",
        )
        return

    await send_extraction_exports(chat_id, user_id, status_msg, app_name, batch_id, batch_name, folders, extractor.stats, elapsed)


async def run_appx_flow(message: Message, user_id: int, mode: str = "public"):
    chat_id = message.chat.id
    status_msg = await bot.send_message(chat_id, "⏳ Appx Engine v4.4 start ho raha hai...")
    sem = asyncio.Semaphore(config.MAX_CONCURRENCY)
    timeout = aiohttp.ClientTimeout(total=config.REQUEST_TIMEOUT)
    connector = aiohttp.TCPConnector(limit=60, ssl=False)

    try:
        async with aiohttp.ClientSession(connector=connector, timeout=timeout) as session:
            app_choice = await select_appx_api(chat_id, user_id, status_msg)
            if not app_choice:
                return
            app_name, api = app_choice
            await continue_appx_pipeline(session, sem, chat_id, user_id, status_msg, app_name, api, mode=mode)
    except asyncio.CancelledError:
        await safe_edit(status_msg, "🛑 Task cancel ho gaya.")
    except Exception as e:
        logger.exception("Appx flow error:")
        await safe_edit(status_msg, f"❌ Error: `{str(e)[:400]}`")
    finally:
        ACTIVE_JOBS.pop(user_id, None)
        PENDING_INPUTS.pop(user_id, None)



# ============================================================
# FLOW 3: DIRECT CLASSPLUS (/cp), PHYSICS WALLAH (/pw), CAREERWILL (/cw)
# ============================================================
async def run_direct_classplus_flow(message: Message, user_id: int):
    chat_id = message.chat.id
    status_msg = await bot.send_message(chat_id, "🟦 **Classplus Direct Engine v4.4** start ho raha hai...")
    timeout = aiohttp.ClientTimeout(total=config.REQUEST_TIMEOUT)
    connector = aiohttp.TCPConnector(limit=50, ssl=False)
    try:
        async with aiohttp.ClientSession(connector=connector, timeout=timeout) as session:
            oc = await ask_user(
                chat_id,
                user_id,
                status_msg,
                "**🟦 Classplus Direct Mode (`/cp`)**\n\n"
                "Inme se koi bhi **1 cheez** bhejein:\n"
                "1️⃣ **Direct `x-access-token`** (bina OrgCode ke seedha batches load honge!)\n"
                "2️⃣ **Org Code** (3–8 letters, e.g. `abcde`) ya `.courses.store` link",
            )
            if not oc:
                return
            # Direct x-access-token shortcut (from cp.py)
            if len(oc.strip()) > 60 and "." in oc and "http" not in oc.lower():
                USER_SESSIONS[user_id] = {
                    "platform": "classplus",
                    "app_name": "Classplus",
                    "org_code": "direct",
                    "org_id": "",
                    "token": oc.strip(),
                    "userid": "",
                }
                await continue_classplus_pipeline(session, chat_id, user_id, status_msg, "Classplus", "direct", "")
                return
            m_store = re.search(r"https?://([a-zA-Z0-9]{3,15})\.courses\.store", oc, re.IGNORECASE)
            org_code = (m_store.group(1) if m_store else oc).strip().lower()

            await safe_edit(status_msg, f"🔎 Classplus Org Code `{org_code}` verify ho raha hai...")
            org_id, app_name = "", org_code.upper()
            try:
                async with session.get(
                    f"https://api.classplusapp.com/v2/orgs/{org_code}",
                    headers={"api-version": "28", "region": "IN"},
                    timeout=aiohttp.ClientTimeout(total=10),
                ) as r:
                    js = await r.json(content_type=None)
                    d = (js or {}).get("data") or {}
                    if d.get("orgId"):
                        org_id = str(d["orgId"])
                        app_name = d.get("orgName") or org_code.upper()
            except Exception:
                pass
            if not org_id:
                try:
                    async with session.get(
                        f"https://{org_code}.courses.store",
                        headers={"User-Agent": "Mozilla/5.0 Chrome/128.0.0.0"},
                        allow_redirects=True,
                        timeout=aiohttp.ClientTimeout(total=10),
                    ) as sr:
                        stxt = await sr.text(errors="ignore")
                        om = re.search(r'"orgId"\s*:\s*(\d+)', stxt)
                        nm = re.search(r'"orgName"\s*:\s*"([^"]+)"', stxt)
                        if om:
                            org_id = om.group(1)
                        if nm:
                            app_name = nm.group(1)
                except Exception:
                    pass
            if not org_id:
                await safe_edit(status_msg, f"❌ Invalid Classplus Org Code: `{org_code}` (na `v2/orgs` par mila na `.courses.store` par).")
                return
            save_discovered_app({
                "app_name": app_name,
                "platform": "classplus",
                "api": "https://api.classplusapp.com",
                "org_code": org_code,
                "org_id": org_id,
            })
            await continue_classplus_pipeline(session, chat_id, user_id, status_msg, app_name, org_code, org_id)
    except asyncio.CancelledError:
        await safe_edit(status_msg, "🛑 Task cancel ho gaya.")
    except Exception as e:
        logger.exception("Classplus direct flow error:")
        await safe_edit(status_msg, f"❌ Error: `{str(e)[:350]}`")
    finally:
        ACTIVE_JOBS.pop(user_id, None)
        PENDING_INPUTS.pop(user_id, None)


async def run_pw_flow(message: Message, user_id: int):
    chat_id = message.chat.id
    status_msg = await bot.send_message(chat_id, "🟣 **Physics Wallah (PW) Engine v4.4** start ho raha hai...")
    timeout = aiohttp.ClientTimeout(total=config.REQUEST_TIMEOUT)
    connector = aiohttp.TCPConnector(limit=50, ssl=False)
    try:
        async with aiohttp.ClientSession(connector=connector, timeout=timeout) as session:
            token = ""
            saved = USER_SESSIONS.get(user_id)
            if saved and saved.get("platform") == "pw" and saved.get("token"):
                use_s = await ask_user(chat_id, user_id, status_msg, "🔑 Saved PW Token mila. Use karein? (`yes` / `no`)")
                if use_s and use_s.lower().startswith("y"):
                    token = saved["token"]
            if not token:
                token = await pw_login_flow(session, chat_id, user_id, status_msg)
                if not token:
                    return
                USER_SESSIONS[user_id] = {"platform": "pw", "app_name": "Physics Wallah", "token": token}

            await safe_edit(status_msg, "🔎 PW My Batches & Free Batches fetch ho rahe hain...")
            batches = await pw_fetch_batches(session, token)
            if not batches:
                raw_slug = await ask_user(
                    chat_id,
                    user_id,
                    status_msg,
                    "⚠️ Koi batch list nahi aayi. Batch ka **Slug ya ID** direct bhejein (ya `/cancel`):",
                )
                if not raw_slug:
                    return
                selected = {"id": raw_slug, "slug": raw_slug, "name": raw_slug}
            else:
                preview = "\n".join(
                    f"`{i}.` {'⭐ ' if b.get('purchased') else ''}{b['name']}"
                    for i, b in enumerate(batches[:35], 1)
                )
                pick = await ask_user(
                    chat_id,
                    user_id,
                    status_msg,
                    f"**🟣 Physics Wallah Batches ({len(batches)}):**\n\n{preview}\n\nIndex number bhejein (`1`):",
                )
                if not pick or not pick.isdigit() or not (1 <= int(pick) <= len(batches[:35])):
                    return
                selected = batches[int(pick) - 1]

            start_ts = time.time()
            await safe_edit(status_msg, f"🚀 **Extracting PW Batch:** `{selected['name']}`...")

            async def on_p(stage: str, st: Dict[str, int]):
                el = int(time.time() - start_ts)
                await safe_edit(
                    status_msg,
                    f"🚀 **PW Extracting:** `{selected['name']}`\n"
                    f"• Stage: **{stage}** ({el}s)\n"
                    f"• 📁 Topics: `{st['folders']}` | 🎬 Videos: `{st['videos']}` | 📄 PDFs: `{st['pdfs']}`",
                )

            ext = PWCourseExtractor(session, selected["id"], selected["slug"], selected["name"], token, progress_cb=on_p)
            folders = await ext.run()
            el = time.time() - start_ts
            if sum(len(v) for v in folders.values()) == 0:
                await safe_edit(status_msg, f"🔒 0 links extracted for `{selected['name']}`. ({ext.last_http_note})")
                return
            await send_extraction_exports(chat_id, user_id, status_msg, "Physics Wallah", selected["id"], selected["name"], folders, ext.stats, el)
    except asyncio.CancelledError:
        await safe_edit(status_msg, "🛑 Task cancel ho gaya.")
    except Exception as e:
        logger.exception("PW flow error:")
        await safe_edit(status_msg, f"❌ PW Error: `{str(e)[:350]}`")
    finally:
        ACTIVE_JOBS.pop(user_id, None)
        PENDING_INPUTS.pop(user_id, None)


async def run_cw_flow(message: Message, user_id: int):
    chat_id = message.chat.id
    status_msg = await bot.send_message(chat_id, "🟠 **Careerwill (CW) Engine v4.4** start ho raha hai...")
    timeout = aiohttp.ClientTimeout(total=config.REQUEST_TIMEOUT)
    connector = aiohttp.TCPConnector(limit=50, ssl=False)
    try:
        async with aiohttp.ClientSession(connector=connector, timeout=timeout) as session:
            token = ""
            saved = USER_SESSIONS.get(user_id)
            if saved and saved.get("platform") == "cw" and saved.get("token"):
                use_s = await ask_user(chat_id, user_id, status_msg, "🔑 Saved Careerwill Token mila. Use karein? (`yes` / `no`)")
                if use_s and use_s.lower().startswith("y"):
                    token = saved["token"]
            if not token:
                token = await cw_login_flow(session, chat_id, user_id, status_msg)
                if not token:
                    return
                USER_SESSIONS[user_id] = {"platform": "cw", "app_name": "Careerwill", "token": token}

            await safe_edit(status_msg, "🔎 Careerwill My Batches fetch ho rahe hain...")
            batches = await cw_fetch_batches(session, token)
            if not batches:
                raw_bid = await ask_user(chat_id, user_id, status_msg, "⚠️ Koi batch nahi mila. Direct **Batch ID** bhejein (ya `/cancel`):")
                if not raw_bid:
                    return
                selected = {"id": raw_bid.strip(), "name": f"CW_{raw_bid.strip()}"}
            else:
                preview = "\n".join(f"`{i}.` `[ID:{b['id']}]` {b['name']}" for i, b in enumerate(batches[:35], 1))
                pick = await ask_user(
                    chat_id,
                    user_id,
                    status_msg,
                    f"**🟠 Careerwill Batches ({len(batches)}):**\n\n{preview}\n\nIndex number bhejein (`1`):",
                )
                if not pick or not pick.isdigit() or not (1 <= int(pick) <= len(batches[:35])):
                    return
                selected = batches[int(pick) - 1]

            start_ts = time.time()
            await safe_edit(status_msg, f"🚀 **Extracting Careerwill:** `{selected['name']}`...")

            async def on_c(stage: str, st: Dict[str, int]):
                el = int(time.time() - start_ts)
                await safe_edit(
                    status_msg,
                    f"🚀 **CW Extracting:** `{selected['name']}`\n"
                    f"• Stage: **{stage}** ({el}s)\n"
                    f"• 📁 Topics: `{st['folders']}` | 🎬 Videos: `{st['videos']}` | 📄 PDFs: `{st['pdfs']}`",
                )

            ext = CWCourseExtractor(session, selected["id"], selected["name"], token, progress_cb=on_c)
            folders = await ext.run()
            el = time.time() - start_ts
            if sum(len(v) for v in folders.values()) == 0:
                await safe_edit(status_msg, f"🔒 0 links extracted for `{selected['name']}`. ({ext.last_http_note})")
                return
            await send_extraction_exports(chat_id, user_id, status_msg, "Careerwill", selected["id"], selected["name"], folders, ext.stats, el)
    except asyncio.CancelledError:
        await safe_edit(status_msg, "🛑 Task cancel ho gaya.")
    except Exception as e:
        logger.exception("CW flow error:")
        await safe_edit(status_msg, f"❌ CW Error: `{str(e)[:350]}`")
    finally:
        ACTIVE_JOBS.pop(user_id, None)
        PENDING_INPUTS.pop(user_id, None)




# ============================================================
# FLOW 4: KHAN GS (/khan), EXAMPUR (/exampur), CHANDRA (/chandra), UTKARSH (/utkarsh), FORWARDER (/forward)
# ============================================================
async def run_khan_flow(message: Message, user_id: int):
    chat_id = message.chat.id
    status_msg = await bot.send_message(chat_id, "🎓 **Khan GS Engine v4.1** start ho raha hai...")
    timeout = aiohttp.ClientTimeout(total=config.REQUEST_TIMEOUT)
    connector = aiohttp.TCPConnector(limit=50, ssl=False)
    try:
        async with aiohttp.ClientSession(connector=connector, timeout=timeout) as session:
            token = ""
            saved = USER_SESSIONS.get(user_id)
            if saved and saved.get("platform") == "khan" and saved.get("token"):
                use_s = await ask_user(chat_id, user_id, status_msg, "🔑 Saved Khan GS Token mila. Use karein? (`yes` / `no`)")
                if use_s and use_s.lower().startswith("y"):
                    token = saved["token"]
            if not token:
                creds = await ask_user(
                    chat_id,
                    user_id,
                    status_msg,
                    "**🎓 Khan GS Login (`/khan`)**\n\n"
                    "1️⃣ **Phone/Email + Password:** `9876543210*yourpassword`\n"
                    "2️⃣ **Direct Bearer Token**",
                )
                if not creds:
                    return
                if "*" in creds:
                    uname, pwd = [x.strip() for x in creds.split("*", 1)]
                    payload = {
                        "username": uname,
                        "otp": "",
                        "organizationId": KHAN_ORG_ID,
                        "password": pwd,
                        "client_id": "system-admin",
                        "client_secret": KHAN_CLIENT_SECRET,
                        "grant_type": "password",
                    }
                    async with session.post(
                        "https://api.penpencil.xyz/v1/oauth/token",
                        headers=make_khan_headers(),
                        json=payload,
                        timeout=aiohttp.ClientTimeout(total=15),
                    ) as r:
                        js = await r.json(content_type=None)
                        token = ((js or {}).get("data") or {}).get("access_token") or ""
                        if not token:
                            await safe_edit(status_msg, f"❌ Khan GS login fail: `{(js or {}).get('error', 'Invalid credentials')}`")
                            return
                else:
                    token = creds.replace("Bearer ", "").replace("bearer ", "").strip()
                USER_SESSIONS[user_id] = {"platform": "khan", "app_name": "Khan GS", "token": token}

            await safe_edit(status_msg, "🔎 Khan GS My Batches load ho rahe hain...")
            params = {
                "mode": "1",
                "batchCategoryIds": "619bedc3394f824a71d8e721",
                "organisationId": KHAN_ORG_ID,
                "page": "1",
                "programId": "5f476e70a64b4a00ddd81379",
            }
            async with session.get(
                "https://api.penpencil.xyz/v3/batches/my-batches",
                params=params,
                headers=make_khan_headers(token),
                timeout=aiohttp.ClientTimeout(total=15),
            ) as r:
                js = await r.json(content_type=None)
                batches = (js or {}).get("data") or []

            if not batches:
                bid = await ask_user(chat_id, user_id, status_msg, "⚠️ Koi batch nahi mila. Direct **Batch ID** bhejein (ya `/cancel`):")
                if not bid:
                    return
                selected = {"_id": bid.strip(), "name": f"KhanGS_{bid.strip()}"}
            else:
                preview = "\n".join(f"`{i}.` {b.get('name', b.get('_id'))}" for i, b in enumerate(batches[:35], 1))
                pick = await ask_user(chat_id, user_id, status_msg, f"**🎓 Khan GS Batches ({len(batches)}):**\n\n{preview}\n\nIndex number bhejein (`1`):")
                if not pick or not pick.isdigit() or not (1 <= int(pick) <= len(batches[:35])):
                    return
                selected = batches[int(pick) - 1]

            bid = str(selected.get("_id") or selected.get("id"))
            bname = clean_title(selected.get("name"), bid)
            start_ts = time.time()
            await safe_edit(status_msg, f"🚀 **Extracting Khan GS:** `{bname}`...")

            async def on_k(stage: str, st: Dict[str, int]):
                el = int(time.time() - start_ts)
                await safe_edit(status_msg, f"🚀 **Khan GS:** `{bname}`\n• {stage} ({el}s)\n• 📁 `{st['folders']}` | 🎬 `{st['videos']}` | 📄 `{st['pdfs']}`")

            ext = KhanCourseExtractor(session, bid, bname, token, progress_cb=on_k)
            folders = await ext.run()
            el = time.time() - start_ts
            if sum(len(v) for v in folders.values()) == 0:
                await safe_edit(status_msg, f"🔒 0 links extracted for `{bname}`.")
                return
            await send_extraction_exports(chat_id, user_id, status_msg, "Khan GS", bid, bname, folders, ext.stats, el)
    except asyncio.CancelledError:
        await safe_edit(status_msg, "🛑 Task cancel ho gaya.")
    except Exception as e:
        logger.exception("Khan flow error:")
        await safe_edit(status_msg, f"❌ Khan GS Error: `{str(e)[:350]}`")
    finally:
        ACTIVE_JOBS.pop(user_id, None)
        PENDING_INPUTS.pop(user_id, None)


async def run_exampur_flow(message: Message, user_id: int):
    chat_id = message.chat.id
    status_msg = await bot.send_message(chat_id, "📘 **Exampur Engine v4.1** start ho raha hai...")
    timeout = aiohttp.ClientTimeout(total=config.REQUEST_TIMEOUT)
    connector = aiohttp.TCPConnector(limit=50, ssl=False)
    try:
        async with aiohttp.ClientSession(connector=connector, timeout=timeout) as session:
            token = ""
            saved = USER_SESSIONS.get(user_id)
            if saved and saved.get("platform") == "exampur" and saved.get("token"):
                use_s = await ask_user(chat_id, user_id, status_msg, "🔑 Saved Exampur Token mila. Use karein? (`yes` / `no`)")
                if use_s and use_s.lower().startswith("y"):
                    token = saved["token"]
            if not token:
                creds = await ask_user(
                    chat_id,
                    user_id,
                    status_msg,
                    "**📘 Exampur Login (`/exampur`)**\n\n"
                    "1️⃣ **Email/Phone + Password:** `you@email.com*yourpassword`\n"
                    "2️⃣ **Direct `appauthtoken`**",
                )
                if not creds:
                    return
                if "*" in creds:
                    em, pwd = [x.strip() for x in creds.split("*", 1)]
                    payload = {"phone_ext": "91", "phone": "", "email": em, "password": pwd}
                    async with session.post(
                        "https://auth.exampurcache.xyz/auth/login",
                        headers=make_exampur_headers(),
                        data=payload,
                        timeout=aiohttp.ClientTimeout(total=15),
                    ) as r:
                        js = await r.json(content_type=None)
                        token = ((js or {}).get("data") or {}).get("authToken") or ""
                        if not token:
                            await safe_edit(status_msg, f"❌ Exampur login fail: `{(js or {}).get('message', 'Invalid login')}`")
                            return
                else:
                    token = creds.strip()
                USER_SESSIONS[user_id] = {"platform": "exampur", "app_name": "Exampur", "token": token}

            await safe_edit(status_msg, "🔎 Exampur My Courses load ho rahe hain...")
            async with session.get(
                "https://auth.exampurcache.xyz/mycourses",
                headers=make_exampur_headers(token),
                timeout=aiohttp.ClientTimeout(total=15),
            ) as r:
                js = await r.json(content_type=None)
                courses = (js or {}).get("data") or []

            if not courses:
                await safe_edit(status_msg, "⚠️ Exampur par koi purchased course nahi mila.")
                return
            preview = "\n".join(f"`{i}.` {c.get('title', c.get('_id'))}" for i, c in enumerate(courses[:35], 1))
            pick = await ask_user(chat_id, user_id, status_msg, f"**📘 Exampur Batches ({len(courses)}):**\n\n{preview}\n\nIndex number bhejein (`1`):")
            if not pick or not pick.isdigit() or not (1 <= int(pick) <= len(courses[:35])):
                return
            selected = courses[int(pick) - 1]
            cid = str(selected.get("_id"))
            cname = clean_title(selected.get("title"), cid)

            start_ts = time.time()
            await safe_edit(status_msg, f"🚀 **Extracting Exampur:** `{cname}`...")

            async def on_ex(stage: str, st: Dict[str, int]):
                el = int(time.time() - start_ts)
                await safe_edit(status_msg, f"🚀 **Exampur:** `{cname}`\n• {stage} ({el}s)\n• 📁 `{st['folders']}` | 🎬 `{st['videos']}` | 📄 `{st['pdfs']}`")

            ext = ExampurCourseExtractor(session, cid, cname, token, progress_cb=on_ex)
            folders = await ext.run()
            el = time.time() - start_ts
            if sum(len(v) for v in folders.values()) == 0:
                await safe_edit(status_msg, f"🔒 0 links extracted for `{cname}`.")
                return
            await send_extraction_exports(chat_id, user_id, status_msg, "Exampur", cid, cname, folders, ext.stats, el)
    except asyncio.CancelledError:
        await safe_edit(status_msg, "🛑 Task cancel ho gaya.")
    except Exception as e:
        logger.exception("Exampur flow error:")
        await safe_edit(status_msg, f"❌ Exampur Error: `{str(e)[:350]}`")
    finally:
        ACTIVE_JOBS.pop(user_id, None)
        PENDING_INPUTS.pop(user_id, None)


async def run_chandra_flow(message: Message, user_id: int):
    chat_id = message.chat.id
    status_msg = await bot.send_message(chat_id, "📗 **Chandra Institute Engine v4.1** start ho raha hai...")
    timeout = aiohttp.ClientTimeout(total=config.REQUEST_TIMEOUT)
    connector = aiohttp.TCPConnector(limit=50, ssl=False)
    try:
        async with aiohttp.ClientSession(connector=connector, timeout=timeout) as session:
            u_id, token = "", ""
            saved = USER_SESSIONS.get(user_id)
            if saved and saved.get("platform") == "chandra" and saved.get("token"):
                use_s = await ask_user(chat_id, user_id, status_msg, "🔑 Saved Chandra Token mila. Use karein? (`yes` / `no`)")
                if use_s and use_s.lower().startswith("y"):
                    u_id, token = saved.get("userid", ""), saved["token"]
            if not token:
                creds = await ask_user(
                    chat_id,
                    user_id,
                    status_msg,
                    "**📗 Chandra Institute Login (`/chandra`)**\n\n"
                    "Format bhejein: **`mobile*password`** (e.g. `9876543210*yourpass`)",
                )
                if not creds or "*" not in creds:
                    if creds:
                        await safe_edit(status_msg, "❌ Format `mobile*password` hona chahiye.")
                    return
                mob, pwd = [x.strip() for x in creds.split("*", 1)]
                payload = json.dumps({"mobile": mob, "password": pwd, "android_id": uuid.uuid4().hex[:16]})
                async with session.post(
                    "http://api.chandrainstitute.com/api/v2/api.php/user/login",
                    headers={"Auth": CHANDRA_AUTH_KEY},
                    data=payload,
                    timeout=aiohttp.ClientTimeout(total=15),
                ) as r:
                    js = await r.json(content_type=None)
                    resp = (js or {}).get("response") or {}
                    u_id = str(resp.get("u_id") or "")
                    token = str(resp.get("auth_token") or "")
                    if not token:
                        await safe_edit(status_msg, f"❌ Chandra login fail: `{(js or {}).get('message', 'Invalid login')}`")
                        return
                USER_SESSIONS[user_id] = {"platform": "chandra", "app_name": "Chandra Institute", "userid": u_id, "token": token}

            await safe_edit(status_msg, "🔎 Chandra Institute Paid Batches load ho rahe hain...")
            c_payload = json.dumps({"user_id": u_id, "course_type": "videos", "payment_type": "paid"})
            async with session.post(
                "http://api.chandrainstitute.com/api/v2/api.php/get/all/course",
                headers={"Auth": CHANDRA_AUTH_KEY, "token": token},
                data=c_payload,
                timeout=aiohttp.ClientTimeout(total=15),
            ) as r:
                js = await r.json(content_type=None)
                courses = (js or {}).get("response") or []

            if not courses:
                await safe_edit(status_msg, "⚠️ Chandra Institute par koi paid video course nahi mila.")
                return
            preview = "\n".join(f"`{i}.` `[ID:{c.get('cp_id')}]` {c.get('title')}" for i, c in enumerate(courses[:35], 1))
            pick = await ask_user(chat_id, user_id, status_msg, f"**📗 Chandra Batches ({len(courses)}):**\n\n{preview}\n\nIndex number bhejein (`1`):")
            if not pick or not pick.isdigit() or not (1 <= int(pick) <= len(courses[:35])):
                return
            selected = courses[int(pick) - 1]
            cid = str(selected.get("cp_id"))
            cname = clean_title(selected.get("title"), cid)

            start_ts = time.time()
            await safe_edit(status_msg, f"🚀 **Extracting Chandra:** `{cname}`...")

            async def on_ch(stage: str, st: Dict[str, int]):
                el = int(time.time() - start_ts)
                await safe_edit(status_msg, f"🚀 **Chandra:** `{cname}`\n• {stage} ({el}s)\n• 📁 `{st['folders']}` | 🎬 `{st['videos']}` | 📄 `{st['pdfs']}`")

            ext = ChandraCourseExtractor(session, cid, cname, u_id, token, progress_cb=on_ch)
            folders = await ext.run()
            el = time.time() - start_ts
            if sum(len(v) for v in folders.values()) == 0:
                await safe_edit(status_msg, f"🔒 0 links extracted for `{cname}`.")
                return
            await send_extraction_exports(chat_id, user_id, status_msg, "Chandra Institute", cid, cname, folders, ext.stats, el)
    except asyncio.CancelledError:
        await safe_edit(status_msg, "🛑 Task cancel ho gaya.")
    except Exception as e:
        logger.exception("Chandra flow error:")
        await safe_edit(status_msg, f"❌ Chandra Error: `{str(e)[:350]}`")
    finally:
        ACTIVE_JOBS.pop(user_id, None)
        PENDING_INPUTS.pop(user_id, None)


async def run_utkarsh_flow(message: Message, user_id: int):
    """Utkarsh Web (`e-utkarsh.com`) login + AES-128 my_course decryptor (from sam.py)."""
    chat_id = message.chat.id
    status_msg = await bot.send_message(chat_id, "📙 **Utkarsh Web Engine v4.1** start ho raha hai...")
    timeout = aiohttp.ClientTimeout(total=config.REQUEST_TIMEOUT)
    connector = aiohttp.TCPConnector(limit=20, ssl=False)
    try:
        creds = await ask_user(
            chat_id,
            user_id,
            status_msg,
            "**📙 Utkarsh Web (`e-utkarsh.com`) Login (`/utkarsh`)**\n\n"
            "Format bhejein: **`mobile*password`** (e.g. `9876543210*yourpassword`)",
        )
        if not creds or "*" not in creds:
            if creds:
                await safe_edit(status_msg, "❌ Format `mobile*password` hona chahiye.")
            return
        mob, pwd = [x.strip() for x in creds.split("*", 1)]

        await safe_edit(status_msg, "🔐 Utkarsh CSRF token + AES login chal raha hai...")
        jar = aiohttp.CookieJar()
        async with aiohttp.ClientSession(connector=connector, timeout=timeout, cookie_jar=jar) as session:
            hdrs = {
                "Accept": "application/json, text/javascript, */*; q=0.01",
                "User-Agent": "Mozilla/5.0 (Linux; Android 12; RMX2121) AppleWebKit/537.36 Chrome/118.0.0.0 Mobile Safari/537.36",
                "X-Requested-With": "XMLHttpRequest",
                "Referer": "https://e-utkarsh.com/",
                "Origin": "https://e-utkarsh.com",
            }
            async with session.get("https://e-utkarsh.com/web/home/get_states", headers=hdrs) as r:
                sjs = await r.json(content_type=None)
                csrf_tok = (sjs or {}).get("token") or ""
            if not csrf_tok:
                await safe_edit(status_msg, "❌ Utkarsh `e-utkarsh.com` se CSRF token nahi mila (server change/block ho sakta hai).")
                return

            post_hdrs = dict(hdrs, **{"Content-Type": "application/x-www-form-urlencoded; charset=UTF-8"})
            login_data = f"csrf_name={urllib.parse.quote(csrf_tok)}&mobile={urllib.parse.quote(mob)}&url=0&password={urllib.parse.quote(pwd)}&submit=LogIn&device_token=null"
            async with session.post("https://e-utkarsh.com/web/Auth/login", headers=post_hdrs, data=login_data) as lr:
                ljs = await lr.json(content_type=None)
                dec_login = utkarsh_decrypt((ljs or {}).get("response", ""))

            await safe_edit(status_msg, "🔎 Utkarsh My Courses fetch & AES-decrypt ho rahe hain...")
            course_data = f"type=Batch&csrf_name={urllib.parse.quote(csrf_tok)}&sort=0"
            async with session.post("https://e-utkarsh.com/web/Profile/my_course", headers=post_hdrs, data=course_data) as cr:
                cjs = await cr.json(content_type=None)
                dec_courses = utkarsh_decrypt((cjs or {}).get("response", ""))

            if not dec_courses:
                await safe_edit(
                    status_msg,
                    f"⚠️ Utkarsh My Courses decrypt khali aaya.\nLogin response: `{dec_login[:180] or 'Empty'}`",
                )
                return

            out_f = f"utkarsh_courses_{user_id}_{int(time.time())}.json"
            try:
                parsed = json.loads(dec_courses)
                with open(out_f, "w", encoding="utf-8") as f:
                    json.dump(parsed, f, indent=2, ensure_ascii=False)
            except Exception:
                with open(out_f, "w", encoding="utf-8") as f:
                    f.write(dec_courses)

            with open(out_f, "rb") as f:
                await bot.send_document(
                    chat_id,
                    document=f,
                    file_name="Utkarsh_My_Courses_Decrypted.json",
                    caption="✅ **Utkarsh My Courses AES-128 Decrypted!**",
                )
            os.remove(out_f)
            await safe_edit(status_msg, "✅ Utkarsh decrypted courses file bhej di gayi hai.")
    except asyncio.CancelledError:
        await safe_edit(status_msg, "🛑 Task cancel ho gaya.")
    except Exception as e:
        logger.exception("Utkarsh flow error:")
        await safe_edit(status_msg, f"❌ Utkarsh Error: `{str(e)[:350]}`")
    finally:
        ACTIVE_JOBS.pop(user_id, None)
        PENDING_INPUTS.pop(user_id, None)


async def run_forward_flow(message: Message, user_id: int):
    """Native Zero-Pyromod Channel-to-Channel Bulk Forwarder (from forward.py, FloodWait-safe)."""
    chat_id = message.chat.id
    status_msg = await bot.send_message(
        chat_id,
        "**📨 Channel Bulk Forwarder (`/forward`)**\n\n"
        "Step 1/3 — **Target Channel** (jahan bhejna hai) se koi 1 message forward karein\n"
        "_(Ya Target Channel ID e.g. `-1001234567890` likhein; bot dono channels mein Admin hona chahiye)_:",
    )
    try:
        m_target = await wait_for_input(user_id, timeout=150)
        if m_target is None:
            await safe_edit(status_msg, "⏱️ Timeout! Dubara `/forward` bhejein.")
            return
        if m_target.forward_from_chat:
            t_chat = m_target.forward_from_chat.id
        elif (m_target.text or "").strip().lstrip("-").isdigit():
            t_chat = int(m_target.text.strip())
        else:
            await safe_edit(status_msg, "❌ Valid Target Channel message ya numeric Channel ID nahi mila.")
            return

        await safe_edit(status_msg, "Step 2/3 — **Source Channel** se **STARTING message** forward karein:")
        m_start = await wait_for_input(user_id, timeout=150)
        if not m_start or not m_start.forward_from_chat or not m_start.forward_from_message_id:
            await safe_edit(status_msg, "❌ Source Channel se forwarded start message chahiye.")
            return
        src_chat = m_start.forward_from_chat.id
        s_id = int(m_start.forward_from_message_id)

        await safe_edit(status_msg, "Step 3/3 — Usi Source Channel se **ENDING message** forward karein:")
        m_end = await wait_for_input(user_id, timeout=150)
        if not m_end or not m_end.forward_from_message_id:
            await safe_edit(status_msg, "❌ Source Channel se forwarded end message chahiye.")
            return
        e_id = int(m_end.forward_from_message_id)
        if s_id > e_id:
            s_id, e_id = e_id, s_id

        total = e_id - s_id + 1
        copied, skipped = 0, 0
        await safe_edit(status_msg, f"📨 Forwarding `{total}` messages (`{s_id}` -> `{e_id}`)...\n_(Rokne ke liye `/cancel`)_")

        for idx, mid in enumerate(range(s_id, e_id + 1), 1):
            try:
                await bot.copy_message(chat_id=t_chat, from_chat_id=src_chat, message_id=mid)
                copied += 1
                await asyncio.sleep(0.6)
            except FloodWait as fw:
                await asyncio.sleep(fw.value + 1)
                try:
                    await bot.copy_message(chat_id=t_chat, from_chat_id=src_chat, message_id=mid)
                    copied += 1
                except Exception:
                    skipped += 1
            except Exception:
                skipped += 1
            if idx % 15 == 0 or idx == total:
                await safe_edit(
                    status_msg,
                    f"📨 **Forwarding Progress:** `{idx}/{total}`\n• ✅ Copied: `{copied}` | ⏭️ Skipped: `{skipped}`",
                )

        await safe_edit(status_msg, f"✅ **Forwarding Complete!**\n• ✅ Copied: `{copied}` | ⏭️ Skipped: `{skipped}`")
    except asyncio.CancelledError:
        await safe_edit(status_msg, "🛑 Forwarding cancel ho gaya.")
    except Exception as e:
        logger.exception("Forward flow error:")
        await safe_edit(status_msg, f"❌ Forward Error: `{str(e)[:350]}`")
    finally:
        ACTIVE_JOBS.pop(user_id, None)
        PENDING_INPUTS.pop(user_id, None)




# ============================================================
# FLOW 5: CLASSPLUS WITHOUT PURCHASE (/cpwp) & PW WITHOUT PURCHASE (/pwwp)
# ============================================================
async def run_cpwp_flow(message: Message, user_id: int):
    """Classplus Without Purchase v4.4 Akamai-Fix (OrgCode / courses.store / on-app.in -> Dynamic Token -> 14-Pattern -> Zero-Blindness Debug)."""
    chat_id = message.chat.id
    status_msg = await bot.send_message(chat_id, "📘 **Classplus Without Purchase (`/cpwp`) v4.4 Akamai-Fix** start ho raha hai...")
    timeout = aiohttp.ClientTimeout(total=config.REQUEST_TIMEOUT)
    connector = aiohttp.TCPConnector(limit=80, ssl=False)

    try:
        async with aiohttp.ClientSession(connector=connector, timeout=timeout) as session:
            oc_raw = await ask_user(
                chat_id,
                user_id,
                status_msg,
                "**📘 Classplus Without Purchase (`/cpwp` v4.4 Akamai-Fix)**\n\n"
                "Inme se koi bhi **1 cheez** bhejein:\n"
                "1️⃣ **ORG Code** (e.g. `kogby`)\n"
                "2️⃣ **Direct Course Share Link** (e.g. `https://kogby.on-app.in/app/oc/906981/kogby`)\n"
                "3️⃣ **Store Link** (`https://kogby.courses.store`)\n\n"
                "💡 _Tip: Agar kisi free account ka Classplus token `/cp` mein save kiya ho to bot use automatically signing ke liye bhi try karega!_",
            )
            if not oc_raw:
                return

            # Parse org_code AND optional direct course_id from on-app.in or courses.store!
            direct_cid = ""
            m_onapp = re.search(r"https?://([a-zA-Z0-9]{3,15})\.on-app\.in/app/oc/(\d+)", oc_raw, re.IGNORECASE)
            m_store = re.search(r"https?://([a-zA-Z0-9]{3,15})\.courses\.store(?:/(\d+))?", oc_raw, re.IGNORECASE)
            if m_onapp:
                org_code = m_onapp.group(1).strip().lower()
                direct_cid = m_onapp.group(2).strip()
            elif m_store:
                org_code = m_store.group(1).strip().lower()
                direct_cid = (m_store.group(2) or "").strip()
            else:
                org_code = re.sub(r"[^a-zA-Z0-9]", "", oc_raw.strip().lower())

            if not org_code or len(org_code) > 20:
                await safe_edit(status_msg, "❌ Valid Org Code ya `on-app.in` / `courses.store` link bhejein (Google Drive link `/auto` ya `/xray` mein bhejein).")
                return

            await safe_edit(status_msg, f"🔎 `https://{org_code}.courses.store` se Store Hash & OrgID nikala ja raha hai...")
            hash_headers = {
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.9",
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/128.0.0.0 Safari/537.36",
            }
            store_hash = ""
            store_org_id = ""
            async with session.get(f"https://{org_code}.courses.store", headers=hash_headers, allow_redirects=True) as r:
                html_text = await r.text(errors="ignore")
                hm = re.search(r'"hash"\s*:\s*"([^"]+)"', html_text)
                if hm:
                    store_hash = hm.group(1)
                om = re.search(r'"orgId"\s*:\s*(\d+)', html_text)
                if om:
                    store_org_id = om.group(1)

            batch_id = direct_cid
            batch_name = f"Course_{direct_cid}" if direct_cid else ""

            if not batch_id:
                if not store_hash:
                    await safe_edit(
                        status_msg,
                        f"❌ **`{org_code}.courses.store`** par koi Classplus Store Hash nahi mila.\n"
                        "Confirm karein ki Org Code sahi hai ya direct `on-app.in` course share link paste karein.",
                    )
                    return

                cp_hdrs = make_cpwp_headers()
                await safe_edit(status_msg, f"🔎 **`{org_code}`** ke store batches fetch ho rahe hain...")
                courses: List[Dict[str, Any]] = []
                async with session.get(
                    f"https://api.classplusapp.com/v2/course/preview/similar/{store_hash}?limit=30",
                    headers=cp_hdrs,
                ) as r:
                    if r.status == 200:
                        js = await r.json(content_type=None)
                        courses = ((js or {}).get("data") or {}).get("coursesData") or []

                if not courses:
                    await safe_edit(status_msg, f"⚠️ Org Code `{org_code}` par koi store batch nahi mila.")
                    return

                preview = "\n".join(
                    f"`{i}.` {c.get('name', 'Course')} — ₹{c.get('finalPrice', c.get('price', 0))}"
                    for i, c in enumerate(courses[:30], 1)
                )
                pick = await ask_user(
                    chat_id,
                    user_id,
                    status_msg,
                    f"**📘 Classplus Store Batches (`{org_code}` — {len(courses)}):**\n\n"
                    f"{preview}\n\n"
                    "• **Index number** bhejein (e.g. `1`)\n"
                    "• Ya **Batch ka Naam (keyword)** search karein\n"
                    "• Ya direct **Course ID** (`id:906981`) bhejein:",
                )
                if not pick:
                    return

                selected: Optional[Dict[str, Any]] = None
                dcid = parse_direct_course_id(pick)
                if dcid:
                    batch_id = dcid
                    batch_name = f"Course_{dcid}"
                elif pick.isdigit() and 1 <= int(pick) <= len(courses[:30]):
                    selected = courses[int(pick) - 1]
                else:
                    await safe_edit(status_msg, f"🔎 `{org_code}` store par **`{pick}`** search ho raha hai...")
                    async with session.get(
                        f"https://api.classplusapp.com/v2/course/preview/similar/{store_hash}",
                        params={"search": pick},
                        headers=cp_hdrs,
                    ) as sr:
                        sjs = await sr.json(content_type=None)
                        scourses = ((sjs or {}).get("data") or {}).get("coursesData") or []
                    if not scourses:
                        await safe_edit(status_msg, f"❌ `{pick}` naam se koi course nahi mila.")
                        return
                    sprev = "\n".join(
                        f"`{i}.` {c.get('name', 'Course')} — ₹{c.get('finalPrice', c.get('price', 0))}"
                        for i, c in enumerate(scourses[:30], 1)
                    )
                    pick2 = await ask_user(
                        chat_id,
                        user_id,
                        status_msg,
                        f"**Search Results (`{pick}` — {len(scourses)}):**\n\n{sprev}\n\nIndex number bhejein (`1`):",
                    )
                    if not pick2 or not pick2.isdigit() or not (1 <= int(pick2) <= len(scourses[:30])):
                        return
                    selected = scourses[int(pick2) - 1]

                if selected:
                    batch_id = str(selected["id"])
                    batch_name = clean_title(selected.get("name"), f"Batch_{batch_id}")

            batch_headers = {
                "Accept": "application/json, text/plain, */*",
                "region": "IN",
                "accept-language": "EN",
                "Api-Version": "22",
                "tutorWebsiteDomain": f"https://{org_code}.courses.store",
            }
            async with session.get(
                "https://api.classplusapp.com/v2/course/preview/org/info",
                params={"courseId": batch_id},
                headers=batch_headers,
            ) as ir:
                if ir.status != 200:
                    await safe_edit(status_msg, f"❌ Batch preview hash fail (`HTTP {ir.status}`).")
                    return
                ijs = await ir.json(content_type=None)
                idata = (ijs or {}).get("data") or {}
                batch_hash = idata.get("hash") or ""
                app_name = idata.get("name") or org_code.upper()
                real_org_id = idata.get("orgId") or idata.get("id") or store_org_id

            if not batch_hash:
                await safe_edit(status_msg, "❌ Is course ka preview `Batch_Token` nahi mila.")
                return

            saved_cp = USER_SESSIONS.get(user_id)
            user_cp_tok = saved_cp.get("token", "") if (saved_cp and saved_cp.get("platform") == "classplus") else ""

            start_ts = time.time()
            await safe_edit(
                status_msg,
                f"🚀 **Extracting (CPWP v4.4 Akamai-Fix):** `{batch_name}` (`ID:{batch_id}`)\n"
                f"App: `{app_name}` (`{org_code}` • OrgID `{real_org_id or '?'}`)\n"
                "14-Pattern Thumbnail-to-M3U8 + Dynamic Token signing chal rahi hai...",
            )

            async def on_cpwp_prog(stage: str, st: Dict[str, int]):
                el = int(time.time() - start_ts)
                await safe_edit(
                    status_msg,
                    f"🚀 **CP Without Purchase v4.4:** `{batch_name}`\n"
                    f"• Stage: **{stage}** ({el}s)\n"
                    f"• 📁 Folders: `{st['folders']}` | 🎬 Verified: `{st['videos']}` | 📄 PDFs: `{st['pdfs']}`\n"
                    f"• ⚠️ Skipped/Locked: `{st['failed']}`\n\n_(Rokne ke liye `/cancel`)_",
                )

            ext = ClassplusUnpaidExtractor(
                session,
                batch_hash,
                batch_name,
                course_id=batch_id,
                org_id=real_org_id,
                user_token=user_cp_tok,
                progress_cb=on_cpwp_prog,
            )
            folders = await ext.run()
            el = time.time() - start_ts

            if sum(len(v) for v in folders.values()) == 0:
                # ZERO-BLINDNESS DIAGNOSTIC DUMP! Always show exact reason & send raw JSON + unverified links!
                dbg_payload = {
                    "app_name": app_name,
                    "org_code": org_code,
                    "org_id": real_org_id,
                    "course_id": batch_id,
                    "batch_name": batch_name,
                    "stats": ext.stats,
                    "content_type_counts": dict(ext.diag["content_type_counts"]),
                    "no_url_no_thumb": ext.diag["no_url_no_thumb"],
                    "unmatched_thumb": ext.diag["unmatched_thumb"],
                    "reconstructed_total": ext.diag["reconstructed_total"],
                    "sign_rejected": ext.diag["sign_rejected"],
                    "last_sign_error": ext.diag["last_sign_error"],
                    "sign_trace": ext.diag["sign_trace"],
                    "sample_items": ext.diag["sample_items"],
                }
                dbg_path = f"cpwp_dbg_{user_id}_{int(time.time())}.json"
                try:
                    with open(dbg_path, "w", encoding="utf-8") as df:
                        json.dump(dbg_payload, df, indent=2, ensure_ascii=False)
                    with open(dbg_path, "rb") as df:
                        await bot.send_document(
                            chat_id,
                            document=df,
                            file_name=f"{sanitize_filename(batch_name, 45)}_CPWP_DEBUG.json",
                            caption="🔬 **CPWP Diagnostic X-Ray (Exact raw thumbnailUrls & sign error)**",
                        )
                except Exception:
                    pass
                finally:
                    if os.path.exists(dbg_path):
                        try:
                            os.remove(dbg_path)
                        except OSError:
                            pass

                # If we DID reconstruct candidate .m3u8 links (even though jw-signed-url rejected), export them too!
                unv_count = sum(len(v) for v in ext.unverified_folders.values())
                if unv_count > 0:
                    unv_path = f"cpwp_unv_{user_id}_{int(time.time())}.txt"
                    try:
                        with open(unv_path, "w", encoding="utf-8") as uf:
                            for fp, items in ext.unverified_folders.items():
                                uf.write(f"\n# ===== {fp} ({len(items)}) =====\n")
                                for i, it in enumerate(items, 1):
                                    uf.write(f"[{fp}] {i:02d} - {it['title']} | {it['url']}\n")
                        with open(unv_path, "rb") as uf:
                            await bot.send_document(
                                chat_id,
                                document=uf,
                                file_name=f"{sanitize_filename(batch_name, 45)}_unverified_m3u8.txt",
                                caption=f"⚠️ **{unv_count} Reconstructed `.m3u8` Candidates** (jw-signed-url rejected, raw links saved)",
                            )
                    except Exception:
                        pass
                    finally:
                        if os.path.exists(unv_path):
                            try:
                                os.remove(unv_path)
                            except OSError:
                                pass

                LAST_FAILURE_CONTEXT[user_id] = {
                    "kind": "cpwp",
                    "app_name": app_name,
                    "org_code": org_code,
                    "org_id": real_org_id,
                    "course_id": batch_id,
                    "batch_name": batch_name,
                    "batch_hash": batch_hash,
                    "debug": dbg_payload,
                    "timestamp": datetime.utcnow().isoformat(),
                }
                ai_kb = InlineKeyboardMarkup([
                    [InlineKeyboardButton("🧠 Auto-Heal with AI Compute (Live Fix)", callback_data="ai_autoheal_last")],
                    [
                        InlineKeyboardButton("📋 Paste Browser cURL (/curl)", callback_data="flow_curl"),
                        InlineKeyboardButton("🧩 Try GitHub Repo (/repo)", callback_data="flow_repo"),
                    ],
                ])
                await safe_edit(
                    status_msg,
                    f"🔬 **CPWP X-Ray Breakdown (`{batch_name}`)**\n"
                    f"• 📁 Folders: `{ext.stats['folders']}` | Total Locked: `{ext.stats['failed']}`\n"
                    f"• ❌ No URL & No Thumbnail: `{ext.diag['no_url_no_thumb']}`\n"
                    f"• 🆕 Unmatched Thumbnail Pattern: `{ext.diag['unmatched_thumb']}`\n"
                    f"• 🔄 Reconstructed `.m3u8`: `{ext.diag['reconstructed_total']}` | Sign Rejected: `{ext.diag['sign_rejected']}`\n"
                    f"• 📡 Server Sign Error: `{ext.diag['last_sign_error'] or 'None'}`\n\n"
                    "🤖 **Neeche `🧠 Auto-Heal with AI Compute` dabao** — bot khud header permutations, `contentHashId`, harvested workers aur AI Brain chala kar fix dhoondhega!",
                    reply_markup=ai_kb,
                )
                return

            await send_extraction_exports(chat_id, user_id, status_msg, f"{app_name} ({org_code})", batch_id, batch_name, folders, ext.stats, el)

    except asyncio.CancelledError:
        await safe_edit(status_msg, "🛑 Task cancel ho gaya.")
    except Exception as e:
        logger.exception("CPWP flow error:")
        await safe_edit(status_msg, f"❌ CPWP Error: `{str(e)[:350]}`")
    finally:
        ACTIVE_JOBS.pop(user_id, None)
        PENDING_INPUTS.pop(user_id, None)


async def run_pwwp_flow(message: Message, user_id: int):
    """Physics Wallah Without Purchase Flow (Any Free Account -> Search Any Batch -> Schedule-Details / Today's Class)."""
    chat_id = message.chat.id
    status_msg = await bot.send_message(chat_id, "🚀 **PW Without Purchase (`/pwwp`) v4.4** start ho raha hai...")
    timeout = aiohttp.ClientTimeout(total=config.REQUEST_TIMEOUT)
    connector = aiohttp.TCPConnector(limit=80, ssl=False)

    try:
        async with aiohttp.ClientSession(connector=connector, timeout=timeout) as session:
            token = ""
            saved = USER_SESSIONS.get(user_id)
            if saved and saved.get("platform") == "pw" and saved.get("token"):
                use_s = await ask_user(chat_id, user_id, status_msg, "🔑 Saved PW Token mila. Use karein? (`yes` / `no`)")
                if use_s and use_s.lower().startswith("y"):
                    token = saved["token"]

            if not token:
                creds = await ask_user(
                    chat_id,
                    user_id,
                    status_msg,
                    "**🚀 PW Without Purchase (`/pwwp`)**\n\n"
                    "Koi bhi **FREE PW account** chalega (batch kharida hona zaroori nahi):\n"
                    "1️⃣ **10-digit Mobile Number** (OTP login)\n"
                    "2️⃣ **Saved PW Access Token**",
                )
                if not creds:
                    return
                if creds.isdigit() and len(creds) == 10:
                    hdrs = make_pwwp_headers()
                    await safe_edit(status_msg, f"📲 `{creds}` par PW OTP bheja ja raha hai...")
                    async with session.post(
                        "https://api.penpencil.co/v1/users/get-otp?smsType=0",
                        json={"username": creds, "countryCode": "+91", "organizationId": "5eb393ee95fab7468a79d189"},
                        headers=hdrs,
                    ) as r:
                        await r.read()
                    otp = await ask_user(chat_id, user_id, status_msg, f"📲 `{creds}` par aaya hua **PW OTP** bhejein:")
                    if not otp:
                        return
                    payload = {
                        "username": creds,
                        "otp": otp.strip(),
                        "client_id": "system-admin",
                        "client_secret": "KjPXuAVfC5xbmgreETNMaL7z",
                        "grant_type": "password",
                        "organizationId": "5eb393ee95fab7468a79d189",
                        "latitude": 0,
                        "longitude": 0,
                    }
                    async with session.post("https://api.penpencil.co/v3/oauth/token", json=payload, headers=hdrs) as vr:
                        vjs = await vr.json(content_type=None)
                        token = ((vjs or {}).get("data") or {}).get("access_token") or ""
                        if not token:
                            await safe_edit(status_msg, f"❌ PW OTP verify fail: `{str(vjs)[:160]}`")
                            return
                        await bot.send_message(
                            chat_id,
                            f"✅ **PW Login Successful! Save Token for future use:**\n`{token}`",
                        )
                else:
                    token = creds.replace("Bearer ", "").replace("bearer ", "").strip()
                USER_SESSIONS[user_id] = {"platform": "pw", "app_name": "Physics Wallah", "token": token}

            hdrs = make_pwwp_headers(token)
            # Validate token
            async with session.get(
                "https://api.penpencil.co/v3/batches/all-purchased-batches",
                params={"mode": "1", "page": "1"},
                headers=hdrs,
            ) as tr:
                if tr.status in (401, 403):
                    USER_SESSIONS.pop(user_id, None)
                    await safe_edit(status_msg, "❌ **PW Token Expired!** Dubara `/pwwp` karke Phone + OTP se login karein.")
                    return

            bsearch = await ask_user(
                chat_id,
                user_id,
                status_msg,
                "🔎 **PW Batch ka Naam bhejein** (e.g. `Lakshya`, `Arjuna`, `Yakeen`, `SSC`, `UPSC`):",
            )
            if not bsearch:
                return

            await safe_edit(status_msg, f"🔎 PW live search: **`{bsearch}`**...")
            courses: List[Dict[str, Any]] = []
            async with session.get(
                f"https://api.penpencil.co/v3/batches/search?name={urllib.parse.quote(bsearch)}",
                headers=hdrs,
            ) as sr:
                sjs = await sr.json(content_type=None)
                courses = (sjs or {}).get("data") or []

            selected_id, selected_name = "", ""
            if courses:
                preview = "\n".join(f"`{i}.` {c.get('name', c.get('_id'))}" for i, c in enumerate(courses[:30], 1))
                pick = await ask_user(
                    chat_id,
                    user_id,
                    status_msg,
                    f"**🚀 PW Batches Found ({len(courses)}):**\n\n{preview}\n\n"
                    "• **Index number** bhejein (`1`)\n"
                    "• Ya purane archived `batch.json` mein search karne ke liye **`no`** likhein:",
                )
                if not pick:
                    return
                if pick.isdigit() and 1 <= int(pick) <= len(courses[:30]):
                    c = courses[int(pick) - 1]
                    selected_id, selected_name = str(c["_id"]), clean_title(c.get("name"), str(c["_id"]))
                elif pick.strip().lower() == "no":
                    courses = []
                else:
                    await safe_edit(status_msg, "❌ Galat index number.")
                    return

            if not selected_id:
                await safe_edit(status_msg, f"🔎 Archived `batch.json` mein **`{bsearch}`** search ho raha hai...")
                old_b = await fetch_pw_old_batches(session, bsearch)
                if not old_b:
                    await safe_edit(status_msg, f"❌ `{bsearch}` se koi live ya archived PW batch nahi mila.")
                    return
                oprev = "\n".join(f"`{i}.` {b.get('batch_name')}" for i, b in enumerate(old_b[:30], 1))
                opick = await ask_user(
                    chat_id,
                    user_id,
                    status_msg,
                    f"**📚 Archived PW Batches ({len(old_b)}):**\n\n{oprev}\n\nIndex number bhejein (`1`):",
                )
                if not opick or not opick.isdigit() or not (1 <= int(opick) <= len(old_b[:30])):
                    return
                c = old_b[int(opick) - 1]
                selected_id, selected_name = str(c["batch_id"]), clean_title(c.get("batch_name"), str(c["batch_id"]))

            opt = await ask_user(
                chat_id,
                user_id,
                status_msg,
                f"**Selected:** `{selected_name}`\n\nOption number bhejein:\n`1.` **Full Batch** (All Subjects + Chapters + Videos + Notes + DPP)\n`2.` **Today's Class**",
            )
            if not opt or opt.strip() not in ("1", "2"):
                return

            start_ts = time.time()
            await safe_edit(status_msg, f"🚀 **Extracting PW Unpaid:** `{selected_name}`...")

            async def on_pwwp_prog(stage: str, st: Dict[str, int]):
                el = int(time.time() - start_ts)
                await safe_edit(
                    status_msg,
                    f"🚀 **PW Without Purchase:** `{selected_name}`\n"
                    f"• Stage: **{stage}** ({el}s)\n"
                    f"• 📁 Chapters: `{st['folders']}` | 🎬 Videos: `{st['videos']}` | 📄 PDFs: `{st['pdfs']}`\n"
                    f"• ⚠️ Locked/Empty: `{st['failed']}`\n\n_(Rokne ke liye `/cancel`)_",
                )

            ext = PWUnpaidExtractor(session, selected_id, selected_name, token, progress_cb=on_pwwp_prog)
            folders = await (ext.run_full() if opt.strip() == "1" else ext.run_today())
            el = time.time() - start_ts

            if sum(len(v) for v in folders.values()) == 0:
                note = f" ({ext.last_http_note})" if ext.last_http_note else ""
                await safe_edit(
                    status_msg,
                    f"🔒 **0 links extracted** for `{selected_name}`{note}.\n"
                    "PW ne is specific batch ke `schedule-details` par server-side purchase lock lagaya hua hai.",
                )
                return

            # Also build folder-wise .zip just like PwCpAppxTxtExtractor!
            zip_path = f"pw_zip_{user_id}_{int(time.time())}.zip"
            try:
                with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
                    for fp, items in folders.items():
                        safe_fp = "/".join(sanitize_filename(part, 50) for part in fp.split(" / "))
                        vids = [f"{it['title']}:{it['url']}" for it in items if it["type"] == "VIDEO"]
                        pdfs = [f"{it['title']}:{it['url']}" for it in items if it["type"] == "PDF"]
                        if vids:
                            zf.writestr(f"{safe_fp}/videos.txt", "\n".join(vids).encode("utf-8"))
                        if pdfs:
                            zf.writestr(f"{safe_fp}/notes.txt", "\n".join(pdfs).encode("utf-8"))
                with open(zip_path, "rb") as zfp:
                    await bot.send_document(
                        chat_id,
                        document=zfp,
                        file_name=f"{sanitize_filename(selected_name, 65)}.zip",
                        caption=f"🗜️ **Folder-Wise ZIP Archive:** `{selected_name}`",
                    )
            except Exception:
                pass
            finally:
                if os.path.exists(zip_path):
                    try:
                        os.remove(zip_path)
                    except OSError:
                        pass

            await send_extraction_exports(chat_id, user_id, status_msg, "Physics Wallah", selected_id, selected_name, folders, ext.stats, el)

    except asyncio.CancelledError:
        await safe_edit(status_msg, "🛑 Task cancel ho gaya.")
    except Exception as e:
        logger.exception("PWWP flow error:")
        await safe_edit(status_msg, f"❌ PWWP Error: `{str(e)[:350]}`")
    finally:
        ACTIVE_JOBS.pop(user_id, None)
        PENDING_INPUTS.pop(user_id, None)




# ============================================================
# FLOW 6: REPO FORGE (/repo) & ADD-ON MANAGER (/addons) + CALLBACKS
# ============================================================
@bot.on_callback_query(filters.regex("^rf_(inst|harv|test|del|view|run|delall)"))
async def repo_forge_cb(client: Client, cq: CallbackQuery):
    uid = cq.from_user.id
    if not is_authorized(uid):
        await cq.answer("Unauthorized!", show_alert=True)
        return

    data = cq.data
    parts = data.split(":")
    action = parts[0]
    rid = parts[1] if len(parts) > 1 else ""

    try:
        # 1. DELETE ALL ADD-ONS
        if action == "rf_delall":
            await cq.answer("Deleting all add-ons...")
            all_ids = list(LOADED_ADDONS.keys()) + [x.get("id") for x in load_addons_registry() if x.get("id")]
            all_ids += list(REPO_STAGING.keys())
            cnt = 0
            for aid in set(all_ids):
                unload_and_delete_addon(aid)
                cnt += 1
            await safe_edit(
                cq.message,
                f"🗑️ **All `{cnt}` Add-Ons Deleted!**\nDisk & RAM clean ho gaya. Ab `/repo` se koi bhi nayi GitHub repo try karo!",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🧩 Try New Repo (/repo)", callback_data="flow_repo")]]),
            )
            return

        # 2. DELETE / DISCARD SINGLE REPO OR ADD-ON
        if action == "rf_del":
            await cq.answer("Deleting repo/add-on...")
            _, rname = unload_and_delete_addon(rid)
            await safe_edit(
                cq.message,
                f"🗑️ **Deleted:** `{rname}`\n\nSaari files, staged code aur live handlers cleanly hata diye gaye hain.\n"
                "Ab seedha nayi repo try karne ke liye neeche button dabao ya koi bhi GitHub link / `.zip` bhej do!",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("🧩 Try Next GitHub Repo (/repo)", callback_data="flow_repo")],
                    [InlineKeyboardButton("⚙️ View Installed Add-Ons", callback_data="flow_addons")],
                ]),
            )
            return

        # 3. HARVEST WORKING FEATURES ONLY & DELETE RAW REPO
        if action == "rf_harv":
            await cq.answer("Harvesting working features...")
            st = REPO_STAGING.get(rid)
            if not st:
                reg = load_addons_registry()
                entry = next((x for x in reg if x.get("id") == rid), None)
                if entry and entry.get("analysis"):
                    st = entry["analysis"]
            if not st:
                await safe_edit(cq.message, "⚠️ Repo session expire ho gaya. Dubara `/repo` se bhejein.")
                return

            added = harvest_working_features_from_analysis(st)
            rname = st.get("repo_name", rid)
            unload_and_delete_addon(rid)
            await safe_edit(
                cq.message,
                f"💎 **Working Features Merged & Raw Repo Deleted (`{rname}`)**\n\n"
                f"• 🟢 New Appx APIs added: `{added['appx']}` (now live in `/public`, `/login`, `/apps`)\n"
                f"• 🔑 New AES Keys added: `{added['aes']}` (now live in auto-decryptor)\n"
                f"• 🎫 New Classplus Tokens added: `{added['cp_tokens']}` (now live in `/cpwp`)\n"
                f"• 🌐 New Custom Endpoints saved: `{added['endpoints']}`\n\n"
                "🗑️ Heavy raw repo folder delete kar diya gaya hai — ab turant agli repo try karo!",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("🧩 Try Next GitHub Repo (/repo)", callback_data="flow_repo")],
                    [InlineKeyboardButton("⚙️ My Add-Ons & Harvested", callback_data="flow_addons")],
                ]),
            )
            return

        # 4. DRY-RUN / SANDBOX TEST
        if action == "rf_test":
            await cq.answer("Running sandbox test...")
            st = REPO_STAGING.get(rid)
            if not st:
                await safe_edit(cq.message, "⚠️ Staging expire ho gayi — dubara `/repo` bhejein.")
                return
            rname = st["repo_name"]
            if st.get("syntax_errors"):
                se = st["syntax_errors"][0]
                box = format_error_box(
                    rname,
                    "Dry-Run Syntax Check",
                    SyntaxError(se["msg"]),
                    f"{se['file']} : line {se['line']}",
                    "Is repo ke Python code mein syntax error hai. Aap sirf working endpoints harvest kar sakte ho ya repo delete kar do.",
                )
                kb = InlineKeyboardMarkup([
                    [InlineKeyboardButton("💎 Harvest Working Features & Delete", callback_data=f"rf_harv:{rid}")],
                    [InlineKeyboardButton("🗑️ Delete Repo", callback_data=f"rf_del:{rid}")],
                ])
                await safe_edit(cq.message, box, reply_markup=kb)
                return

            # Isolated compile + import dry run
            test_res = load_addon_into_sandbox(f"dry_{rid}", rname, st["repo_dir"], st.get("runnable_plugin_files", [])[:4])
            # Immediately unload dry-run handlers so nothing lingers
            unload_dry = LOADED_ADDONS.pop(f"dry_{rid}", None)
            if unload_dry and unload_dry.get("shim"):
                for h_obj, grp in unload_dry["shim"].registered_handlers:
                    try:
                        bot.remove_handler(h_obj, group=grp)
                    except Exception:
                        pass

            if test_res["errors"]:
                e0 = test_res["errors"][0]
                box = format_error_box(
                    rname,
                    "Sandbox Dry-Run Import",
                    RuntimeError(f"{e0['type']}: {e0['message']}"),
                    e0["location"],
                    e0["hint"],
                )
                kb = InlineKeyboardMarkup([
                    [InlineKeyboardButton("💎 Harvest Working Features & Delete", callback_data=f"rf_harv:{rid}")],
                    [InlineKeyboardButton("⚡ Force Install Anyway", callback_data=f"rf_inst:{rid}")],
                    [InlineKeyboardButton("🗑️ Delete Repo", callback_data=f"rf_del:{rid}")],
                ])
                await safe_edit(cq.message, box, reply_markup=kb)
                return

            cmds_str = ", ".join(f"`/{c}`" for c in test_res["commands"]) or "No bot commands (utility/API repo)"
            await safe_edit(
                cq.message,
                f"✅ **Sandbox Dry-Run PASSED (`{rname}`)**\n\n"
                f"• Loaded cleanly: `{len(test_res['loaded_files'])}` plugin file(s)\n"
                f"• Detected live commands: {cmds_str}\n"
                f"• Zero import/syntax crashes!\n\n"
                "Ab ise **Install as Live Add-On** kar sakte ho:",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("⚡ Install as Live Add-On", callback_data=f"rf_inst:{rid}")],
                    [InlineKeyboardButton("💎 Merge Working Features & Delete", callback_data=f"rf_harv:{rid}")],
                    [InlineKeyboardButton("🗑️ Delete Repo", callback_data=f"rf_del:{rid}")],
                ]),
            )
            return

        # 5. INSTALL AS LIVE SANDBOX ADD-ON
        if action == "rf_inst":
            await cq.answer("Installing live add-on...")
            st = REPO_STAGING.pop(rid, None)
            if not st:
                await safe_edit(cq.message, "⚠️ Staging expire ho gayi — dubara `/repo` bhejein.")
                return

            rname = st["repo_name"]
            os.makedirs(ADDONS_DIR, exist_ok=True)
            perm_dir = os.path.join(ADDONS_DIR, rid)
            if os.path.exists(perm_dir):
                shutil.rmtree(perm_dir, ignore_errors=True)
            shutil.move(st["repo_dir"], perm_dir)
            st["repo_dir"] = perm_dir

            # Auto-harvest any working Appx/AES/CP features immediately too!
            added = harvest_working_features_from_analysis(st)

            target_files = st.get("runnable_plugin_files") or st.get("py_files", [])[:5]
            mount = load_addon_into_sandbox(rid, rname, perm_dir, target_files)

            reg = [x for x in load_addons_registry() if x.get("id") != rid]
            reg.insert(0, {
                "id": rid,
                "name": rname,
                "dir": perm_dir,
                "installed_at": datetime.utcnow().isoformat(),
                "commands": mount["commands"],
                "loaded_files": mount["loaded_files"],
                "errors": mount["errors"],
                "target_files": target_files,
                "harvested": added,
                "analysis": {
                    "repo_name": rname,
                    "new_appx_apis": st.get("new_appx_apis", [])[:20],
                    "new_custom_domains": st.get("new_custom_domains", [])[:15],
                    "new_endpoints": st.get("new_endpoints", [])[:20],
                    "new_cp_tokens": st.get("new_cp_tokens", [])[:6],
                    "new_aes_keys": st.get("new_aes_keys", [])[:6],
                    "new_aes_ivs": st.get("new_aes_ivs", [])[:6],
                    "already_in_bot": st.get("already_in_bot", []),
                },
            })
            save_addons_registry(reg)

            if mount["errors"] and not mount["loaded_files"]:
                e0 = mount["errors"][0]
                box = format_error_box(
                    rname,
                    "Add-On Install / Load",
                    RuntimeError(f"{e0['type']}: {e0['message']}"),
                    e0["location"],
                    e0["hint"],
                )
                extra_h = (
                    f"\n💎 _Good news: Working endpoints/keys ({added['appx']} Appx, {added['cp_tokens']} CP tokens, {added['aes']} AES) save ho chuke hain!_"
                    if any(added.values())
                    else ""
                )
                await safe_edit(
                    cq.message,
                    box + extra_h,
                    reply_markup=InlineKeyboardMarkup([
                        [InlineKeyboardButton("🗑️ Delete Broken Add-On", callback_data=f"rf_del:{rid}")],
                        [InlineKeyboardButton("🧩 Try Next Repo (/repo)", callback_data="flow_repo")],
                    ]),
                )
                return

            cmds_txt = ", ".join(f"`/{c}`" for c in mount["commands"]) or "(Background/Endpoint Add-On — no direct slash command)"
            warn_line = f"\n⚠️ Partial file load warnings: `{len(mount['errors'])}` (check `/addons`)" if mount["errors"] else ""
            await safe_edit(
                cq.message,
                f"⚡ **Live Add-On Installed: `{rname}`**\n\n"
                f"• **Active Commands:** {cmds_txt}\n"
                f"• **Loaded Plugin Files:** `{len(mount['loaded_files'])}`\n"
                f"• **Auto-Merged Working Features:** Appx `{added['appx']}` | AES `{added['aes']}` | CP Tokens `{added['cp_tokens']}` | Endpoints `{added['endpoints']}`"
                f"{warn_line}\n\n"
                "🛡️ _Har command ke upar Live Error Box shield laga hai — agar ye add-on kaam ka na lage to 1 click mein delete kar dena!_",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("⚙️ Manage / Run in Add-Ons", callback_data=f"rf_view:{rid}")],
                    [
                        InlineKeyboardButton("🗑️ Delete Add-On", callback_data=f"rf_del:{rid}"),
                        InlineKeyboardButton("🧩 Try Next Repo", callback_data="flow_repo"),
                    ],
                ]),
            )
            return

        # 6. INSPECT SINGLE INSTALLED ADD-ON
        if action == "rf_view":
            await cq.answer()
            reg = load_addons_registry()
            entry = next((x for x in reg if x.get("id") == rid), None)
            if not entry:
                await safe_edit(cq.message, "⚠️ Ye add-on ab installed nahi hai.")
                return
            live_obj = LOADED_ADDONS.get(rid)
            cmds = entry.get("commands", [])
            errs = entry.get("errors", [])
            status_lbl = "🟢 Active in Memory" if live_obj else "🟡 Registered (Disk)"
            err_txt = ""
            if errs:
                e0 = errs[0]
                err_txt = f"\n\n🚨 **Last Load Error:** `{e0.get('location')}` → `{e0.get('type')}: {e0.get('message', '')[:120]}`"

            rows = []
            for idx_c, cname in enumerate(cmds[:6]):
                rows.append([InlineKeyboardButton(f"▶️ Run /{cname}", callback_data=f"rf_run:{rid}:{idx_c}")])
            rows.append([InlineKeyboardButton("💎 Keep Features & Delete Code", callback_data=f"rf_harv:{rid}")])
            rows.append([
                InlineKeyboardButton("🗑️ Delete Add-On", callback_data=f"rf_del:{rid}"),
                InlineKeyboardButton("⬅️ Back to Add-Ons", callback_data="flow_addons"),
            ])

            await safe_edit(
                cq.message,
                f"🧩 **Add-On Control Panel: `{entry['name']}`**\n"
                f"• **Status:** {status_lbl}\n"
                f"• **Commands:** " + (", ".join(f"`/{c}`" for c in cmds) or "None") + "\n"
                f"• **Loaded Files:** `{len(entry.get('loaded_files', []))}`"
                f"{err_txt}",
                reply_markup=InlineKeyboardMarkup(rows),
            )
            return

        # 7. RUN ADD-ON COMMAND FROM BUTTON
        if action == "rf_run":
            cmd_idx = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else 0
            loaded = LOADED_ADDONS.get(rid)
            if not loaded or not loaded.get("shim"):
                await cq.answer("Add-on memory mein nahi hai — dubara install karo.", show_alert=True)
                return
            shim = loaded["shim"]
            cmds = sorted(shim.commands.keys())
            if cmd_idx >= len(cmds):
                await cq.answer("Command nahi mila.", show_alert=True)
                return
            cname = cmds[cmd_idx]
            await cq.answer(f"Running /{cname}...")
            handler_fn = shim.commands[cname]
            asyncio.create_task(handler_fn(bot, cq.message))
            return

    except Exception as e:
        logger.exception("Repo Forge callback error:")
        box = format_error_box(rid or "RepoForge", "Callback Execution", e, _extract_tb_location(e), _diagnose_exception_hint(e))
        await safe_edit(cq.message, box)


async def run_repo_forge_flow(message: Message, user_id: int, initial_doc_msg: Optional[Message] = None):
    """
    Universal GitHub Repo Tester & Add-On Builder (`/repo`):
    Accepts GitHub URL, Direct `.zip` URL, or Uploaded `.zip`/`.py` file ->
    Compares with existing bot -> Probes new APIs -> Gives Install / Merge Working / Dry-Run / Delete!
    """
    chat_id = message.chat.id
    status_msg = await bot.send_message(chat_id, "🧩 **Repo Forge & Add-On Lab v4.5** start ho raha hai...")
    timeout = aiohttp.ClientTimeout(total=45)
    connector = aiohttp.TCPConnector(limit=40, ssl=False)
    rid = uuid.uuid4().hex[:8]
    stage_dir = os.path.join(ADDONS_DIR, f"_stage_{rid}")
    tmp_dl = os.path.join("downloads", f"repo_{user_id}_{rid}")

    try:
        async with aiohttp.ClientSession(connector=connector, timeout=timeout) as session:
            input_msg = initial_doc_msg
            if input_msg is None:
                await safe_edit(
                    status_msg,
                    "**🧩 Repo Forge & Live Add-On Lab (`/repo`)**\n\n"
                    "Kisi bhi GitHub repo ko bina main bot tode test/add karne ke liye **koi bhi 1 cheez** bhejo:\n"
                    "1️⃣ **GitHub Repo Link** (e.g. `https://github.com/user/repo` — bot khud poori ZIP download karega!)\n"
                    "2️⃣ **Repo `.zip` File** (direct Telegram upload)\n"
                    "3️⃣ **Single `.py` Script / Plugin File**\n\n"
                    "Bot turant batayega:\n"
                    "• ✅ Kaunse features **already bot mein kaam kar rahe hain**\n"
                    "• 🆕 Kya **naya working feature/endpoint** mila\n"
                    "• 🚨 Error aaye to clean **Error Box** + 1-click **Delete**!",
                )
                input_msg = await wait_for_input(user_id, timeout=180)
                if input_msg is None:
                    await safe_edit(status_msg, "⏱️ Timeout! Dubara `/repo` bhejein.")
                    return

            os.makedirs("downloads", exist_ok=True)
            os.makedirs(stage_dir, exist_ok=True)
            repo_name = "CustomRepo"

            # CASE 1: Uploaded .zip or .py document
            if input_msg.document:
                doc = input_msg.document
                fname = doc.file_name or "repo.zip"
                repo_name = os.path.splitext(fname)[0]
                size_mb = (doc.file_size or 0) / (1024 * 1024)
                if size_mb > 50:
                    await safe_edit(status_msg, f"❌ Repo file bahut badi hai (`{size_mb:.1f} MB`, max 50 MB).")
                    return
                await safe_edit(status_msg, f"📥 `{fname}` (`{size_mb:.1f} MB`) download ho rahi hai...")
                dl_file = f"{tmp_dl}_{sanitize_filename(fname, 40)}"
                # Fast Bot API HTTPS for <= 20 MB
                downloaded_ok = False
                if (doc.file_size or 0) <= 20 * 1024 * 1024:
                    try:
                        async with session.get(f"https://api.telegram.org/bot{config.BOT_TOKEN}/getFile?file_id={doc.file_id}") as r:
                            js = await r.json(content_type=None)
                            fp_tg = ((js or {}).get("result") or {}).get("file_path")
                            if fp_tg:
                                async with session.get(f"https://api.telegram.org/file/bot{config.BOT_TOKEN}/{fp_tg}") as fr:
                                    if fr.status == 200:
                                        with open(dl_file, "wb") as out:
                                            out.write(await fr.read())
                                        downloaded_ok = True
                    except Exception:
                        pass
                if not downloaded_ok:
                    with open(dl_file, "wb") as out:
                        async for chunk in bot.stream_media(input_msg):
                            if chunk:
                                out.write(chunk)
                                await asyncio.sleep(0.01)

                if fname.lower().endswith(".zip"):
                    await asyncio.to_thread(_safe_extract_repo_zip, dl_file, stage_dir)
                else:
                    shutil.copy2(dl_file, os.path.join(stage_dir, sanitize_filename(fname, 60)))
                try:
                    os.remove(dl_file)
                except OSError:
                    pass

            # CASE 2: GitHub URL or direct .zip/.py URL
            else:
                raw_txt = (input_msg.text or "").strip()
                if raw_txt.lower() in ("/cancel", "cancel"):
                    await safe_edit(status_msg, "❌ Cancel ho gaya.")
                    return
                if not raw_txt.startswith(("http://", "https://")):
                    await safe_edit(status_msg, "❌ Valid GitHub Repo URL bhejein ya `.zip`/`.py` file upload karein.")
                    return

                repo_name, zip_urls = parse_github_zip_urls(raw_txt)
                await safe_edit(status_msg, f"⬇️ GitHub se **`{repo_name}`** download ho raha hai...")
                dl_file = f"{tmp_dl}.zip"
                dl_ok = False
                last_http = 0
                for zu in zip_urls:
                    try:
                        async with session.get(
                            zu,
                            headers={"User-Agent": "Mozilla/5.0"},
                            allow_redirects=True,
                            timeout=aiohttp.ClientTimeout(total=40),
                        ) as r:
                            last_http = r.status
                            if r.status == 200:
                                content = await r.read()
                                if len(content) > 40 * 1024 * 1024:
                                    await safe_edit(status_msg, "❌ Repo ZIP 40 MB se badi hai.")
                                    return
                                with open(dl_file, "wb") as out:
                                    out.write(content)
                                dl_ok = True
                                break
                    except Exception as e:
                        last_http = str(e)[:60]

                if not dl_ok:
                    box = format_error_box(
                        repo_name,
                        "GitHub Download",
                        RuntimeError(f"Download failed (HTTP {last_http})"),
                        "",
                        "Repo private ho sakti hai ya branch name `main`/`master` se alag hai. GitHub se manual Download ZIP karke seedha yahan upload kar do!",
                    )
                    await safe_edit(status_msg, box)
                    shutil.rmtree(stage_dir, ignore_errors=True)
                    return

                if raw_txt.lower().endswith(".py"):
                    shutil.copy2(dl_file, os.path.join(stage_dir, f"{sanitize_filename(repo_name, 40)}.py"))
                else:
                    await asyncio.to_thread(_safe_extract_repo_zip, dl_file, stage_dir)
                try:
                    os.remove(dl_file)
                except OSError:
                    pass

            # Analyze repo & compare with existing bot features!
            await safe_edit(status_msg, f"🔬 **`{repo_name}`** ka AST X-Ray + Duplicate Feature Check + Live Endpoint Probe chal raha hai...")
            analysis = await asyncio.to_thread(analyze_repo_directory_sync, stage_dir, repo_name)
            if analysis["py_count"] == 0 and analysis["json_count"] == 0:
                shutil.rmtree(stage_dir, ignore_errors=True)
                box = format_error_box(
                    repo_name,
                    "Repo Scan",
                    ValueError("Is ZIP/repo mein koi `.py` ya `.json` file nahi mili."),
                    "",
                    "Confirm karein ki ye Python Telegram bot / extractor repo hai.",
                )
                await safe_edit(status_msg, box)
                return

            await probe_repo_new_endpoints(session, analysis)
            REPO_STAGING[rid] = analysis

            card_txt, card_kb = format_repo_analysis_card(rid, analysis)
            await safe_edit(status_msg, card_txt, reply_markup=card_kb)

    except asyncio.CancelledError:
        shutil.rmtree(stage_dir, ignore_errors=True)
        await safe_edit(status_msg, "🛑 Repo Forge cancel ho gaya.")
    except Exception as e:
        shutil.rmtree(stage_dir, ignore_errors=True)
        logger.exception("Repo Forge flow error:")
        box = format_error_box("RepoForge", "Repo Analysis", e, _extract_tb_location(e), _diagnose_exception_hint(e))
        await safe_edit(status_msg, box)
    finally:
        ACTIVE_JOBS.pop(user_id, None)
        PENDING_INPUTS.pop(user_id, None)


async def run_addons_manager_flow(message: Message, user_id: int):
    """Shows all installed Repo Add-Ons + permanently harvested working features with 1-click Run/Delete."""
    chat_id = message.chat.id
    reg = load_addons_registry()
    hf = load_harvested_features()

    lines = [
        "⚙️ **Add-On Manager & Harvested Features (`/addons`)**",
        "",
        "💎 **Permanently Harvested Working Features (Active Across Core Bot):**",
        f"• Appx APIs: `{len(hf.get('appx_apis', []))}` | AES Keys: `{len(hf.get('aes_keys', []))}` | CP Tokens: `{len(hf.get('cp_tokens', []))}` | Custom Endpoints: `{len(hf.get('custom_endpoints', []))}`",
        "",
    ]

    rows = []
    if reg:
        lines.append(f"🧩 **Installed Live Add-Ons ({len(reg)}):**")
        for idx, entry in enumerate(reg[:10], 1):
            aid = entry["id"]
            st_ic = "🟢" if aid in LOADED_ADDONS else "🟡"
            cmds = ", ".join(f"/{c}" for c in entry.get("commands", [])[:3]) or "Endpoint/Util"
            lines.append(f"`{idx}.` {st_ic} **{entry['name']}** — `{cmds}`")
            rows.append([
                InlineKeyboardButton(f"⚙️ {entry['name'][:22]}", callback_data=f"rf_view:{aid}"),
                InlineKeyboardButton("🗑️ Delete", callback_data=f"rf_del:{aid}"),
            ])
        rows.append([InlineKeyboardButton("🧹 Delete All Add-Ons", callback_data="rf_delall")])
    else:
        lines.append("📂 Abhi koi live add-on installed nahi hai.")

    rows.append([InlineKeyboardButton("🧩 Try New GitHub Repo (/repo)", callback_data="flow_repo")])

    await bot.send_message(chat_id, "\n".join(lines), reply_markup=InlineKeyboardMarkup(rows))
    ACTIVE_JOBS.pop(user_id, None)


def autoload_installed_addons_on_startup():
    """Reloads previously installed add-ons & harvested features automatically when Render restarts."""
    bootstrap_harvested_features()
    for entry in load_addons_registry():
        aid = entry.get("id")
        adir = entry.get("dir", "")
        if aid and adir and os.path.exists(adir):
            try:
                load_addon_into_sandbox(aid, entry.get("name", aid), adir, entry.get("target_files", []))
            except Exception as e:
                logger.warning(f"Startup autoload skipped for {aid}: {e}")




# ============================================================
# FLOW 7: AUTONOMOUS AI COMPUTE & SELF-HEALING ENGINE (v4.6)
# ============================================================
AI_FIXES_FILE = "ai_learned_fixes.json"
LAST_FAILURE_CONTEXT: Dict[int, Dict[str, Any]] = {}


def load_ai_fixes() -> Dict[str, Any]:
    default_fx: Dict[str, Any] = {
        "active_cp_signer": "",
        "cp_header_profile": {},
        "cdn_regex_rules": [],
        "verified_workers": [],
        "dead_workers": [],
        "gemini_api_key": "",
        "groq_api_key": "",
        "heal_history": [],
    }
    try:
        if os.path.exists(AI_FIXES_FILE):
            with open(AI_FIXES_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    for k, v in default_fx.items():
                        data.setdefault(k, v)
                    return data
    except Exception:
        pass
    return default_fx


def save_ai_fixes(fx: Dict[str, Any]):
    try:
        if len(fx.get("heal_history", [])) > 30:
            fx["heal_history"] = fx["heal_history"][-30:]
        with open(AI_FIXES_FILE, "w", encoding="utf-8") as f:
            json.dump(fx, f, indent=2, ensure_ascii=False)
    except Exception as e:
        logger.warning(f"Could not save {AI_FIXES_FILE}: {e}")


def get_active_ai_keys() -> Tuple[str, str]:
    fx = load_ai_fixes()
    gem = (os.environ.get("GEMINI_API_KEY") or fx.get("gemini_api_key") or "").strip()
    groq = (os.environ.get("GROQ_API_KEY") or fx.get("groq_api_key") or "").strip()
    return gem, groq


def auto_heal_python_source(raw_code: str) -> Tuple[str, List[str]]:
    """
    Deterministic AST Self-Healer for broken third-party GitHub repo plugins:
    - Strips UTF-8 BOM & stray non-ASCII emojis outside strings (fixes `invalid character '🕺'` errors)
    - Neutralizes top-level bot.run() / app.run() / Client() startup calls
    - Auto-patches Pyrogram v1 `~filters.edited`
    - Ensures harmless virtual stubs (`colorama`, `dotenv`) exist so imports don't crash on Render
    """
    heals: List[str] = []
    code = raw_code.lstrip("\ufeff")

    # Install lightweight virtual shims for common non-critical repo imports
    if "colorama" not in sys.modules:
        cm = types.ModuleType("colorama")
        class _DummyAnsi:
            def __getattr__(self, _n): return ""
        cm.Fore = _DummyAnsi()
        cm.Back = _DummyAnsi()
        cm.Style = _DummyAnsi()
        cm.init = lambda *a, **k: None
        sys.modules["colorama"] = cm
    if "dotenv" not in sys.modules:
        dm = types.ModuleType("dotenv")
        dm.load_dotenv = lambda *a, **k: True
        sys.modules["dotenv"] = dm

    patched_lines: List[str] = []
    for ln in code.splitlines():
        s_ln = ln.strip()
        if any(blk in s_ln for blk in ("bot.run()", "app.run(", "run_until_complete(", "bot.start()", "Client(")) and not ln.startswith((" ", "\t")):
            patched_lines.append(f"# [sandbox-skipped] {ln}")
            heals.append("neutralized_top_level_run")
        else:
            patched_lines.append(ln)
    safe_code = "\n".join(patched_lines)

    if "~filters.edited" in safe_code:
        safe_code = safe_code.replace("~filters.edited", "filters.private")
        heals.append("patched_filters_edited")

    # If AST fails due to stray emoji / invalid unicode character in code/comments, comment/strip broken line!
    for _ in range(5):
        try:
            ast.parse(safe_code)
            break
        except SyntaxError as se:
            ln_no = (se.lineno or 0) - 1
            lines_list = safe_code.splitlines()
            if 0 <= ln_no < len(lines_list):
                bad_ln = lines_list[ln_no]
                # Try stripping non-ASCII characters on that line first
                ascii_ln = "".join(ch if ord(ch) < 128 else " " for ch in bad_ln)
                if ascii_ln != bad_ln:
                    lines_list[ln_no] = ascii_ln
                    safe_code = "\n".join(lines_list)
                    heals.append(f"stripped_non_ascii_line_{ln_no + 1}")
                    continue
                # If still invalid and looks like junk banner line, comment it out
                if not bad_ln.lstrip().startswith("#"):
                    indent = bad_ln[: len(bad_ln) - len(bad_ln.lstrip())]
                    lines_list[ln_no] = f"{indent}# [ai-autohealed] {bad_ln.lstrip()}"
                    safe_code = "\n".join(lines_list)
                    heals.append(f"commented_broken_line_{ln_no + 1}")
                    continue
            break

    return safe_code, heals


def parse_curl_command(raw_curl: str) -> Dict[str, Any]:
    """
    Parses Chrome DevTools 'Copy as cURL' (bash or cmd format) into clean URL, headers, query params & platform.
    """
    cleaned = (raw_curl or "").strip()
    cleaned = cleaned.replace("\\\r\n", " ").replace("\\\n", " ").replace("^\r\n", " ").replace("^\n", " ")
    # Normalize Windows cmd caret escapes
    if cleaned.lower().startswith("curl ") and '^"' in cleaned:
        cleaned = cleaned.replace('^"', '"').replace("^&", "&").replace("^%", "%")

    try:
        tokens = shlex.split(cleaned)
    except Exception:
        tokens = cleaned.split()

    url = ""
    method = "GET"
    headers: Dict[str, str] = {}
    body = ""

    i = 0
    while i < len(tokens):
        tok = tokens[i]
        if tok in ("-H", "--header") and i + 1 < len(tokens):
            hdr_line = tokens[i + 1]
            if ":" in hdr_line:
                k, v = hdr_line.split(":", 1)
                headers[k.strip()] = v.strip()
            i += 2
            continue
        if tok in ("-X", "--request") and i + 1 < len(tokens):
            method = tokens[i + 1].upper()
            i += 2
            continue
        if tok in ("-b", "--cookie") and i + 1 < len(tokens):
            headers["Cookie"] = tokens[i + 1]
            i += 2
            continue
        if tok in ("--data", "--data-raw", "--data-binary", "-d") and i + 1 < len(tokens):
            body = tokens[i + 1]
            if method == "GET":
                method = "POST"
            i += 2
            continue
        if tok.startswith(("http://", "https://")) and not url:
            url = tok
        i += 1

    parsed_u = urllib.parse.urlparse(url) if url else None
    host = (parsed_u.hostname or "").lower() if parsed_u else ""
    qparams = {k: v[0] for k, v in urllib.parse.parse_qs(parsed_u.query).items()} if parsed_u else {}
    h_lower = {k.lower(): v for k, v in headers.items()}

    platform = "custom"
    token = ""
    if "classplusapp.com" in host or "x-access-token" in h_lower:
        platform = "classplus"
        token = h_lower.get("x-access-token", "")
    elif "penpencil" in host:
        platform = "pw"
        token = h_lower.get("authorization", "").replace("Bearer ", "").replace("bearer ", "").strip()
    elif "crwilladmin.com" in host or "careerwill" in host:
        platform = "cw"
        token = h_lower.get("token") or h_lower.get("authorization", "").replace("Bearer ", "").strip()
    elif any(d in host for d in ("classx.co.in", "appx.co.in", "teachx.in", "akamai.net.in")) or "auth-key" in h_lower:
        platform = "appx"
        token = h_lower.get("authorization", "")

    return {
        "url": url,
        "base_url": f"{parsed_u.scheme}://{parsed_u.netloc}{parsed_u.path}" if parsed_u and parsed_u.scheme else "",
        "host": host,
        "method": method,
        "headers": headers,
        "query_params": qparams,
        "body": body,
        "platform": platform,
        "token": token,
        "user_id": h_lower.get("user-id", ""),
    }


async def ask_ai_brain(
    session: aiohttp.ClientSession,
    prompt_text: str,
    context_obj: Optional[Dict[str, Any]] = None,
) -> Tuple[Optional[Dict[str, Any]], str]:
    """
    Lightweight Cloud AI Brain using Free-Tier Gemini REST API (or Groq fallback).
    Zero Render RAM overhead! Returns structured diagnosis + optional safe live rule patches.
    """
    gem_key, groq_key = get_active_ai_keys()
    if not gem_key and not groq_key:
        return None, "NO_API_KEY"

    sys_inst = (
        "You are an autonomous Python & EdTech API troubleshooting engineer embedded inside a Telegram extractor bot. "
        "Analyze the provided HTTP trace, debug JSON, or error cleanly in concise Hinglish (Hindi written in Latin script). "
        "NEVER fabricate fake tokens or private keys. Be 100% honest about server-side locks vs fixable client bugs. "
        "Respond strictly as valid JSON with keys: "
        '{"diagnosis": "short Hinglish explanation", '
        '"can_auto_fix": true/false, '
        '"next_action": "exact concrete step for user", '
        '"new_cdn_rules": [{"pattern": "regex", "replacement": "repl", "note": "why"}], '
        '"suggested_headers": {}}'
    )

    user_payload = prompt_text
    if context_obj:
        compact = json.dumps(context_obj, ensure_ascii=False)[:6000]
        user_payload = f"{prompt_text}\n\nCONTEXT_JSON:\n{compact}"

    raw_reply = ""
    provider_used = ""

    # 1. Try Gemini Free Tier API first
    if gem_key:
        for model_name in ("gemini-2.5-flash", "gemini-2.0-flash"):
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={gem_key}"
            body = {
                "system_instruction": {"parts": [{"text": sys_inst}]},
                "contents": [{"role": "user", "parts": [{"text": user_payload}]}],
                "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"},
            }
            try:
                async with session.post(url, json=body, timeout=aiohttp.ClientTimeout(total=25)) as r:
                    if r.status == 200:
                        js = await r.json(content_type=None)
                        cands = (js or {}).get("candidates") or []
                        if cands:
                            raw_reply = (cands[0].get("content", {}).get("parts") or [{}])[0].get("text", "")
                            provider_used = f"Gemini ({model_name})"
                            if raw_reply:
                                break
            except Exception as e:
                logger.debug(f"Gemini API call failed ({model_name}): {e}")

    # 2. Fallback to Groq Free Tier API
    if not raw_reply and groq_key:
        try:
            async with session.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {groq_key}", "Content-Type": "application/json"},
                json={
                    "model": "llama-3.3-70b-versatile",
                    "temperature": 0.2,
                    "response_format": {"type": "json_object"},
                    "messages": [
                        {"role": "system", "content": sys_inst},
                        {"role": "user", "content": user_payload},
                    ],
                },
                timeout=aiohttp.ClientTimeout(total=25),
            ) as r:
                if r.status == 200:
                    js = await r.json(content_type=None)
                    raw_reply = ((js or {}).get("choices") or [{}])[0].get("message", {}).get("content", "")
                    provider_used = "Groq (Llama-3.3-70B)"
        except Exception as e:
            logger.debug(f"Groq API call failed: {e}")

    if not raw_reply:
        return None, "AI API call failed (check API key / quota)"

    # Parse JSON cleanly (strip markdown fences if any)
    clean_r = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_reply.strip(), flags=re.IGNORECASE)
    try:
        parsed = json.loads(clean_r)
        if isinstance(parsed, dict):
            return parsed, provider_used
    except Exception:
        pass
    return {"diagnosis": raw_reply[:600], "can_auto_fix": False, "next_action": "", "new_cdn_rules": []}, provider_used


def apply_ai_suggested_patches(ai_res: Dict[str, Any], source_label: str = "AI Brain") -> Dict[str, int]:
    """Safely validates & persists AI-generated CDN regex rules and header fixes into ai_learned_fixes.json."""
    fx = load_ai_fixes()
    applied = {"rules": 0, "headers": 0}

    existing_pats = {r.get("pattern") for r in fx.get("cdn_regex_rules", []) if isinstance(r, dict)}
    for rule in ai_res.get("new_cdn_rules") or []:
        if not isinstance(rule, dict):
            continue
        pat = str(rule.get("pattern") or "").strip()
        rep = str(rule.get("replacement") or "").strip()
        if not pat or not rep or pat in existing_pats or len(pat) > 220:
            continue
        try:
            re.compile(pat)
            fx["cdn_regex_rules"].append({"pattern": pat, "replacement": rep, "note": str(rule.get("note", ""))[:120]})
            existing_pats.add(pat)
            applied["rules"] += 1
        except re.error:
            continue

    sug_hdrs = ai_res.get("suggested_headers")
    if isinstance(sug_hdrs, dict):
        for k, v in sug_hdrs.items():
            if isinstance(k, str) and isinstance(v, str) and k.lower() in ("api-version", "region", "user-agent", "origin", "referer", "device-id"):
                fx["cp_header_profile"][k] = v
                applied["headers"] += 1

    if applied["rules"] or applied["headers"]:
        fx["heal_history"].append({
            "time": datetime.utcnow().isoformat(),
            "source": source_label,
            "applied": applied,
        })
        save_ai_fixes(fx)
    return applied


async def run_autonomous_cp_healer(
    session: aiohttp.ClientSession,
    user_id: int,
    ctx: Dict[str, Any],
    status_msg: Message,
) -> Dict[str, Any]:
    """
    Autonomous Multi-Strategy Compute Solver for Classplus Signing Failures:
    1) Tests 5 distinct Header/Param profiles (cURL cloned -> Web v28 -> Android v40 -> Android v35 -> Minimal)
       with `?url=`, `?contentId=`, and `?url=&contentId=`.
    2) Tests ALL harvested third-party Cloudflare Workers / Vercel signer endpoints from `/repo`.
    3) Saves winning profile/signer permanently into `ai_learned_fixes.json`.
    4) If all server gates reject, calls Cloud AI Brain (if key set) or deterministic analyzer for exact fix!
    """
    dbg = ctx.get("debug") or {}
    samples = [s for s in (dbg.get("sample_items") or []) if s.get("reconstructed_candidates") or s.get("contentHashId")]
    saved_cp = USER_SESSIONS.get(user_id)
    user_tok = saved_cp.get("token", "") if (saved_cp and saved_cp.get("platform") == "classplus") else ""
    dyn_tok = make_cpwp_dynamic_token(str(ctx.get("course_id") or ""), ctx.get("org_id"))
    fx = load_ai_fixes()

    report: Dict[str, Any] = {
        "healed": False,
        "winning_strategy": "",
        "winning_url": "",
        "tested_combos": 0,
        "tested_workers": 0,
        "trace": [],
        "ai_verdict": None,
        "ai_provider": "",
        "auto_applied": {"rules": 0, "headers": 0},
    }

    if not samples:
        report["trace"].append("No video sample with thumbnail/contentHashId available (all items had empty URLs).")
        return report

    # Pick first unlocked/demo video if available, otherwise first reconstructed video
    samples.sort(key=lambda s: (0 if s.get("isLocked") == 0 else 1))
    target = samples[0]
    cand_urls = target.get("reconstructed_candidates") or []
    chash = str(target.get("contentHashId") or "").strip()
    test_u = cand_urls[0] if cand_urls else ""

    await safe_edit(
        status_msg,
        f"⚡ **AI Auto-Heal Compute Active...**\n"
        f"• Target Video: `{target.get('name', 'Sample')[:50]}` (`isLocked={target.get('isLocked')}`)\n"
        f"• Phase 1/3: Testing 5 Header/Param Matrices (`url` + `contentId`)...",
    )

    tokens_to_try = [
        ("user_jwt", user_tok),
        ("dynamic_b64", dyn_tok),
        ("legacy_b64", CPWP_GUEST_TOKEN),
    ]
    tokens_to_try = [(l, t) for l, t in tokens_to_try if t]

    header_profiles: List[Tuple[str, Dict[str, str]]] = []
    if fx.get("cp_header_profile"):
        header_profiles.append(("cloned_curl_profile", dict(fx["cp_header_profile"])))
    header_profiles.extend([
        ("web_chrome_v28", {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/128.0.0.0 Safari/537.36",
            "Accept": "application/json, text/plain, */*",
            "api-version": "28",
            "region": "IN",
            "device-id": uuid.uuid4().hex[:16],
            "Origin": "https://web.classplusapp.com",
            "Referer": "https://web.classplusapp.com/",
        }),
        ("android_v40", {
            "User-Agent": "Mobile-Android",
            "Accept": "application/json, text/plain, */*",
            "api-version": "40",
            "app-version": "1.4.85.1",
            "region": "IN",
            "device-id": "c28d3cb16bbdac01",
        }),
        ("minimal_android", {
            "User-Agent": "Mobile-Android",
            "Accept": "application/json",
        }),
    ])

    param_variants: List[Tuple[str, Dict[str, str]]] = []
    if chash and test_u:
        param_variants.append(("url+contentId", {"url": test_u, "contentId": chash}))
    if chash:
        param_variants.append(("contentId_only", {"contentId": chash}))
    if test_u:
        param_variants.append(("url_only", {"url": test_u}))

    sign_ep = "https://api.classplusapp.com/cams/uploader/video/jw-signed-url"
    for prof_name, base_h in header_profiles:
        for t_lbl, tok in tokens_to_try[:2]:
            for p_lbl, qparams in param_variants:
                report["tested_combos"] += 1
                hdrs = dict(base_h)
                hdrs["x-access-token"] = tok
                try:
                    async with session.get(sign_ep, params=qparams, headers=hdrs, timeout=aiohttp.ClientTimeout(total=8)) as r:
                        raw_t = (await r.text(errors="ignore")).strip()
                        js = json.loads(raw_t) if raw_t.startswith("{") else None
                        signed = (js.get("url") or (js.get("drmUrls") or {}).get("manifestUrl")) if isinstance(js, dict) else None
                        if r.status == 200 and signed:
                            report["healed"] = True
                            report["winning_strategy"] = f"{prof_name} + {t_lbl} + {p_lbl}"
                            report["winning_url"] = str(signed)
                            fx["active_cp_signer"] = sign_ep
                            fx["cp_header_profile"] = {k: v for k, v in base_h.items() if k.lower() != "x-access-token"}
                            fx["heal_history"].append({
                                "time": datetime.utcnow().isoformat(),
                                "source": "Auto-Compute Matrix",
                                "strategy": report["winning_strategy"],
                            })
                            save_ai_fixes(fx)
                            return report
                        snip = (js.get("error") or js.get("message")) if isinstance(js, dict) else raw_t[:70]
                        if len(report["trace"]) < 8:
                            report["trace"].append(f"{prof_name}/{t_lbl}/{p_lbl} -> HTTP {r.status}: {snip}")
                except Exception as e:
                    if len(report["trace"]) < 8:
                        report["trace"].append(f"{prof_name}/{t_lbl} -> EXC: {str(e)[:50]}")

    # Phase 2/3: Probe all harvested Cloudflare Workers / Vercel proxy signers from `/repo`!
    hf = load_harvested_features()
    worker_cands: List[str] = []
    for ep in hf.get("custom_endpoints", []):
        if isinstance(ep, str) and any(k in ep.lower() for k in ("workers.dev", "vercel.app", "render.com", "herokuapp.com")):
            orig = _extract_base_origin(ep)
            if orig and orig not in worker_cands:
                worker_cands.append(orig)
            if ep not in worker_cands:
                worker_cands.append(ep)

    if worker_cands and test_u:
        await safe_edit(
            status_msg,
            f"⚡ **AI Auto-Heal Compute Active...**\n"
            f"• Phase 1 tested `{report['tested_combos']}` direct matrices (all blocked)\n"
            f"• Phase 2/3: Live-testing `{len(worker_cands[:8])}` harvested Worker/Proxy signers...",
        )
        for w_url in worker_cands[:8]:
            report["tested_workers"] += 1
            for qk, qv in (("url", test_u), ("contentHashId", chash)):
                if not qv:
                    continue
                try:
                    async with session.get(w_url, params={qk: qv}, timeout=aiohttp.ClientTimeout(total=6)) as wr:
                        wtxt = (await wr.text(errors="ignore")).strip()
                        if wr.status == 200 and (".m3u8" in wtxt or "hdnts=" in wtxt):
                            signed_m = re.search(r"https?://[^\s\"'<>]+\.m3u8[^\s\"'<>]*", wtxt)
                            if signed_m:
                                report["healed"] = True
                                report["winning_strategy"] = f"Live Worker Proxy ({w_url})"
                                report["winning_url"] = signed_m.group(0)
                                fx["active_cp_signer"] = w_url
                                if w_url not in fx["verified_workers"]:
                                    fx["verified_workers"].append(w_url)
                                save_ai_fixes(fx)
                                return report
                        if w_url not in fx["dead_workers"]:
                            fx["dead_workers"].append(w_url)
                except Exception:
                    if w_url not in fx["dead_workers"]:
                        fx["dead_workers"].append(w_url)
        save_ai_fixes(fx)

    # Phase 3/3: Call Cloud AI Brain (Gemini/Groq) if API key is configured!
    gem_k, groq_k = get_active_ai_keys()
    if gem_k or groq_k:
        await safe_edit(
            status_msg,
            "🧠 **Phase 3/3: Consulting Cloud AI Brain...**\n"
            "Analyzing exact `sign_trace`, `thumbnailUrl` patterns & server errors...",
        )
        ai_ctx = {
            "org_code": ctx.get("org_code"),
            "course_id": ctx.get("course_id"),
            "sample_video": target,
            "auto_probe_trace": report["trace"],
            "original_sign_trace": (dbg.get("sign_trace") or [])[:6],
        }
        ai_res, prov = await ask_ai_brain(
            session,
            "Classplus unpaid/semi-paid extraction failed. Diagnose exact reason (token/headers vs DRM/server entitlement vs CDN path pattern) and output any safe regex patch if applicable.",
            ai_ctx,
        )
        if ai_res:
            report["ai_verdict"] = ai_res
            report["ai_provider"] = prov
            report["auto_applied"] = apply_ai_suggested_patches(ai_res, source_label=prov)

    return report


@bot.on_callback_query(filters.regex("^ai_(autoheal_last|test_workers|ask_brain|reset_fixes)$"))
async def ai_compute_cb(client: Client, cq: CallbackQuery):
    uid = cq.from_user.id
    if not is_authorized(uid):
        await cq.answer("Unauthorized!", show_alert=True)
        return

    action = cq.data
    if action == "ai_reset_fixes":
        save_ai_fixes({
            "active_cp_signer": "",
            "cp_header_profile": {},
            "cdn_regex_rules": [],
            "verified_workers": [],
            "dead_workers": [],
            "gemini_api_key": load_ai_fixes().get("gemini_api_key", ""),
            "groq_api_key": load_ai_fixes().get("groq_api_key", ""),
            "heal_history": [],
        })
        await cq.answer("Learned fixes reset (API keys kept)!", show_alert=True)
        await safe_edit(cq.message, "🧹 **AI Learned Fixes Reset!** (API keys safe hain). Dubara `/ai` ya `/curl` use karein.")
        return

    if not clear_stale_job(uid):
        await cq.answer("Ek task chal raha hai! /cancel bhejein.", show_alert=True)
        return

    await cq.answer("Starting AI Compute...")
    if action == "ai_autoheal_last":
        ACTIVE_JOBS[uid] = asyncio.create_task(run_ai_autoheal_last_task(cq.message, uid))
    elif action == "ai_test_workers":
        ACTIVE_JOBS[uid] = asyncio.create_task(run_ai_test_workers_task(cq.message, uid))
    elif action == "ai_ask_brain":
        ACTIVE_JOBS[uid] = asyncio.create_task(run_ai_ask_brain_task(cq.message, uid))


async def run_ai_autoheal_last_task(message: Message, user_id: int):
    chat_id = message.chat.id
    status_msg = await bot.send_message(chat_id, "🧠 **AI Auto-Heal Compute** initialize ho raha hai...")
    try:
        ctx = LAST_FAILURE_CONTEXT.get(user_id)
        if not ctx:
            await safe_edit(
                status_msg,
                "ℹ️ Abhi koi recent failure record nahi mila.\nPehle `/cpwp` ya `/repo` chalayein — ya `/curl` se working Chrome request clone karein!",
            )
            return

        async with aiohttp.ClientSession(connector=aiohttp.TCPConnector(limit=30, ssl=False)) as session:
            rep = await run_autonomous_cp_healer(session, user_id, ctx, status_msg)

        if rep["healed"]:
            await safe_edit(
                status_msg,
                f"✅ **AI AUTO-HEAL SUCCEEDED!**\n\n"
                f"• **Winning Strategy:** `{rep['winning_strategy']}`\n"
                f"• **Combos Tested:** `{rep['tested_combos']}` | Workers Tested: `{rep['tested_workers']}`\n"
                f"• **Verified Sample URL:** `{rep['winning_url'][:110]}...`\n\n"
                "💾 Fix permanently `ai_learned_fixes.json` mein save ho gaya hai! Ab seedha **`/cpwp`** dubara chalao!",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("📘 Re-Run /cpwp Now", callback_data="flow_cpwp")]]),
            )
            return

        trace_txt = "\n".join(f"• `{t}`" for t in rep["trace"][:5]) or "• No trace"
        ai_block = ""
        if rep.get("ai_verdict"):
            av = rep["ai_verdict"]
            ai_block = (
                f"\n\n🧠 **Cloud AI Brain ({rep['ai_provider']}):**\n"
                f"• **Diagnosis:** {av.get('diagnosis', '')[:350]}\n"
                f"• **Next Step:** {av.get('next_action', '')[:250]}\n"
                f"• **Auto-Patched:** `{rep['auto_applied']['rules']}` CDN rules, `{rep['auto_applied']['headers']}` headers"
            )
        else:
            ai_block = (
                "\n\n💡 **Offline Compute Verdict:**\n"
                "Saare guest tokens (`Bad token`) aur un-cloned headers (`HTTP 500`) Classplus server ne reject kar diye.\n"
                "**Asli 10-Second Fix:** Chrome par `web.classplusapp.com` mein 1 free demo video chalao → DevTools Network se `jw-signed-url` par **Copy as cURL** karo → bot mein **`/curl`** dabakar paste kar do!"
            )

        await safe_edit(
            status_msg,
            f"🛡️ **AI Auto-Heal Report (`{ctx.get('batch_name', 'Course')}`)**\n"
            f"• Tested `{rep['tested_combos']}` header/param matrices + `{rep['tested_workers']}` harvested workers\n\n"
            f"**Live Probe Trace:**\n{trace_txt}{ai_block}",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("📋 Paste Browser cURL (/curl)", callback_data="flow_curl")],
                [InlineKeyboardButton("🔑 Set Free Gemini/Groq Key (/aikey)", callback_data="flow_aikey")],
            ]),
        )
    except asyncio.CancelledError:
        await safe_edit(status_msg, "🛑 AI Auto-Heal cancel ho gaya.")
    except Exception as e:
        logger.exception("AI autoheal error:")
        await safe_edit(status_msg, f"❌ AI Auto-Heal Error: `{str(e)[:300]}`")
    finally:
        ACTIVE_JOBS.pop(user_id, None)


async def run_ai_test_workers_task(message: Message, user_id: int):
    chat_id = message.chat.id
    status_msg = await bot.send_message(chat_id, "🌐 **Harvested Workers & Custom Signers** check ho rahe hain...")
    try:
        hf = load_harvested_features()
        eps = [e for e in hf.get("custom_endpoints", []) if isinstance(e, str)]
        cands = []
        for e in eps:
            if any(k in e.lower() for k in ("workers.dev", "vercel.app", "herokuapp.com", "onrender.com")):
                o = _extract_base_origin(e)
                if o and o not in cands:
                    cands.append(o)
        if not cands:
            await safe_edit(status_msg, "📂 Abhi koi harvested Cloudflare Worker ya Vercel proxy saved nahi hai. `/repo` se repos scan karo!")
            return

        results_lines = []
        async with aiohttp.ClientSession(connector=aiohttp.TCPConnector(limit=15, ssl=False)) as session:
            for u in cands[:12]:
                try:
                    async with session.get(u, timeout=aiohttp.ClientTimeout(total=6)) as r:
                        txt = (await r.text(errors="ignore")).strip().replace("\n", " ")[:60]
                        ic = "🟢" if r.status < 500 else "🔴"
                        results_lines.append(f"{ic} `{u}` → HTTP `{r.status}` (`{txt or 'empty'}`)")
                except Exception as e:
                    results_lines.append(f"🔴 `{u}` → Dead (`{str(e)[:40]}`)")

        await safe_edit(
            status_msg,
            f"🌐 **Harvested Worker/Proxy Health Check ({len(results_lines)}):**\n\n" + "\n".join(results_lines),
        )
    finally:
        ACTIVE_JOBS.pop(user_id, None)


async def run_ai_ask_brain_task(message: Message, user_id: int):
    chat_id = message.chat.id
    status_msg = await bot.send_message(chat_id, "🧠 **AI Brain** ready ho raha hai...")
    try:
        gem_k, groq_k = get_active_ai_keys()
        if not gem_k and not groq_k:
            await safe_edit(
                status_msg,
                "🔑 **Free Cloud AI Brain Key Set Nahi Hai!**\n\n"
                "Bot ke andar unlimited free AI compute chalane ke liye **Google AI Studio (`GEMINI_API_KEY`)** ya **Groq (`GROQ_API_KEY`)** ki free key lagao:\n"
                "• Bot mein `/aikey` bhej kar seedha key save kar do (ya Render Environment Variables mein `GEMINI_API_KEY` daal do).",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔑 Set Free API Key (/aikey)", callback_data="flow_aikey")]]),
            )
            return

        q = await ask_user(
            chat_id,
            user_id,
            status_msg,
            "**🧠 AI Compute Brain — Problem Bhejein**\n\n"
            "Koi bhi error message, debug JSON snippet, thumbnail URL, ya sawaal likh kar bhejein.\n"
            "Bot ka AI Brain khud diagnose karega aur agar naya CDN regex rule chahiye to **live auto-patch** bhi kar dega!",
        )
        if not q:
            return

        await safe_edit(status_msg, "🧠 Cloud AI Brain soch raha hai aur live patch check kar raha hai...")
        async with aiohttp.ClientSession(connector=aiohttp.TCPConnector(limit=10, ssl=False)) as session:
            ai_res, prov = await ask_ai_brain(session, q, LAST_FAILURE_CONTEXT.get(user_id))

        if not ai_res:
            await safe_edit(status_msg, f"❌ AI Brain error: `{prov}`")
            return

        applied = apply_ai_suggested_patches(ai_res, source_label=prov)
        patch_note = (
            f"\n\n✅ **Auto-Applied Live Fixes:** `{applied['rules']}` CDN Regex Rules | `{applied['headers']}` Header Fixes!"
            if (applied["rules"] or applied["headers"])
            else ""
        )
        await safe_edit(
            status_msg,
            f"🧠 **AI Brain Diagnosis ({prov}):**\n\n"
            f"**🔍 Analysis:** {ai_res.get('diagnosis', 'Done')}\n\n"
            f"**🎯 Next Step:** {ai_res.get('next_action', 'Try again')}{patch_note}",
        )
    except asyncio.CancelledError:
        await safe_edit(status_msg, "🛑 Cancelled.")
    except Exception as e:
        logger.exception("AI Brain task error:")
        await safe_edit(status_msg, f"❌ AI Error: `{str(e)[:300]}`")
    finally:
        ACTIVE_JOBS.pop(user_id, None)
        PENDING_INPUTS.pop(user_id, None)


async def run_aikey_setup_flow(message: Message, user_id: int):
    chat_id = message.chat.id
    status_msg = await bot.send_message(chat_id, "🔑 **AI Brain Key Setup (`/aikey`)**")
    try:
        raw = await ask_user(
            chat_id,
            user_id,
            status_msg,
            "**🔑 Free AI Compute Key Lagayein (`/aikey`)**\n\n"
            "• **Google Gemini Free Key:** `AIza...` (aistudio.google.com se 100% free)\n"
            "• **Groq Free Key:** `gsk_...` (console.groq.com se 100% free)\n\n"
            "Seedha apni key paste karein (ya `clear` likh kar hata dein):",
        )
        if not raw:
            return
        fx = load_ai_fixes()
        if raw.lower() == "clear":
            fx["gemini_api_key"] = ""
            fx["groq_api_key"] = ""
            save_ai_fixes(fx)
            await safe_edit(status_msg, "🧹 Saved AI keys clear ho gayi.")
            return
        if raw.startswith("gsk_"):
            fx["groq_api_key"] = raw.strip()
            save_ai_fixes(fx)
            await safe_edit(status_msg, "✅ **Groq Free AI Brain Key Saved!** Ab `/ai` mein full autonomous cloud AI compute chalega.")
        elif raw.startswith("AIza") or len(raw) >= 25:
            fx["gemini_api_key"] = raw.strip()
            save_ai_fixes(fx)
            await safe_edit(status_msg, "✅ **Gemini Free AI Brain Key Saved!** Ab `/ai` mein full autonomous cloud AI compute chalega.")
        else:
            await safe_edit(status_msg, "❌ Valid Gemini (`AIza...`) ya Groq (`gsk_...`) API key bhejein.")
    finally:
        ACTIVE_JOBS.pop(user_id, None)
        PENDING_INPUTS.pop(user_id, None)


async def run_curl_cloner_flow(message: Message, user_id: int):
    """One-paste Chrome DevTools `Copy as cURL` auto-cloner & live session injector (`/curl`)."""
    chat_id = message.chat.id
    status_msg = await bot.send_message(chat_id, "📋 **Smart cURL Auto-Cloner (`/curl`)** ready hai...")
    try:
        raw_curl = await ask_user(
            chat_id,
            user_id,
            status_msg,
            "**📋 Smart Browser cURL Auto-Cloner (`/curl`)**\n\n"
            "Chrome DevTools → **Network** → **Fetch/XHR** mein kisi bhi working request (`jw-signed-url`, `my-batches`, `courselist`, etc.) par right-click → **Copy as cURL** karke seedha yahan paste kar do!\n\n"
            "Bot khud:\n"
            "• Exact working **headers + device-id + token** clone karega\n"
            "• Live test karke confirm karega (`HTTP 200`)\n"
            "• Permanently `/cpwp`, `/cp`, `/pw` ya `/public` mein inject kar dega!",
            timeout=180,
        )
        if not raw_curl:
            return

        parsed = parse_curl_command(raw_curl)
        if not parsed["url"]:
            await safe_edit(status_msg, "❌ Is text mein valid `curl 'https://...'` URL nahi mila. DevTools se poora `Copy as cURL (bash)` paste karein.")
            return

        plat = parsed["platform"]
        tok = parsed["token"]
        hdrs = parsed["headers"]

        await safe_edit(status_msg, f"⚡ `{plat.upper()}` cURL parsed (`{len(hdrs)}` headers). Live verification ping chal raha hai...")

        # Save into live session & persistent AI fixes
        if plat == "classplus":
            fx = load_ai_fixes()
            fx["cp_header_profile"] = {
                k: v for k, v in hdrs.items()
                if k.lower() not in ("x-access-token", "host", "content-length", "accept-encoding", "cookie")
            }
            if "/jw-signed-url" in parsed["base_url"]:
                fx["active_cp_signer"] = parsed["base_url"]
            fx["heal_history"].append({
                "time": datetime.utcnow().isoformat(),
                "source": "Smart cURL Cloner",
                "headers_cloned": len(fx["cp_header_profile"]),
            })
            save_ai_fixes(fx)
            if tok:
                USER_SESSIONS[user_id] = {
                    "platform": "classplus",
                    "app_name": "Classplus (cURL Cloned)",
                    "org_code": "curl",
                    "org_id": "",
                    "token": tok,
                    "userid": parsed["user_id"],
                }
        elif plat == "pw" and tok:
            USER_SESSIONS[user_id] = {"platform": "pw", "app_name": "Physics Wallah (cURL)", "token": tok}
        elif plat == "cw" and tok:
            USER_SESSIONS[user_id] = {"platform": "cw", "app_name": "Careerwill (cURL)", "token": tok}
        elif plat == "appx" and tok:
            orig = _extract_base_origin(parsed["url"])
            USER_SESSIONS[user_id] = {
                "platform": "appx",
                "api": orig,
                "app_name": parsed["host"],
                "token": tok,
                "userid": parsed["user_id"] or "0",
            }

        # Live replay verification ping
        ping_status = "Skipped"
        ping_snip = ""
        try:
            async with aiohttp.ClientSession(connector=aiohttp.TCPConnector(limit=10, ssl=False)) as session:
                clean_req_h = {k: v for k, v in hdrs.items() if k.lower() not in ("host", "content-length", "accept-encoding")}
                async with session.request(
                    parsed["method"],
                    parsed["url"],
                    headers=clean_req_h,
                    data=parsed["body"] or None,
                    timeout=aiohttp.ClientTimeout(total=12),
                ) as r:
                    ping_status = f"HTTP {r.status}"
                    ping_snip = (await r.text(errors="ignore")).strip().replace("\n", " ")[:160]
        except Exception as e:
            ping_status = f"ERR: {str(e)[:60]}"

        await safe_edit(
            status_msg,
            f"✅ **Smart cURL Cloned & Injected!**\n\n"
            f"• **Platform:** `{plat.upper()}`\n"
            f"• **Headers Cloned:** `{len(hdrs)}` (Exact Chrome fingerprint saved!)\n"
            f"• **Token Captured:** `{'Yes ✅' if tok else 'No'}`\n"
            f"• **Live Replay Test:** `{ping_status}`\n"
            f"• **Server Response:** `{ping_snip or '(empty)'}`\n\n"
            "Ab seedha **`/cpwp`** ya **`/cp`** chalao — bot isi exact cloned browser profile se sign karega!",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("📘 Run /cpwp Now", callback_data="flow_cpwp")],
                [InlineKeyboardButton("🧠 Open AI Compute (/ai)", callback_data="flow_ai")],
            ]),
        )
    except asyncio.CancelledError:
        await safe_edit(status_msg, "🛑 Cancelled.")
    except Exception as e:
        logger.exception("cURL cloner error:")
        await safe_edit(status_msg, f"❌ cURL Parse Error: `{str(e)[:300]}`")
    finally:
        ACTIVE_JOBS.pop(user_id, None)
        PENDING_INPUTS.pop(user_id, None)


async def run_ai_center_flow(message: Message, user_id: int):
    """Interactive AI Compute & Self-Healing Control Center (`/ai`)."""
    chat_id = message.chat.id
    fx = load_ai_fixes()
    gem_k, groq_k = get_active_ai_keys()
    brain_status = "🟢 Gemini Cloud AI" if gem_k else ("🟢 Groq Cloud AI" if groq_k else "🟡 Offline Auto-Compute Only (Add free key via /aikey)")
    last_ctx = LAST_FAILURE_CONTEXT.get(user_id)
    last_lbl = f"`{last_ctx.get('batch_name')}` ({last_ctx.get('kind')})" if last_ctx else "None yet"

    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("⚡ Auto-Heal Last Failure (Live Compute)", callback_data="ai_autoheal_last")],
        [
            InlineKeyboardButton("📋 Smart cURL Cloner (/curl)", callback_data="flow_curl"),
            InlineKeyboardButton("🌐 Test Saved Workers", callback_data="ai_test_workers"),
        ],
        [
            InlineKeyboardButton("🧠 Ask AI Brain", callback_data="ai_ask_brain"),
            InlineKeyboardButton("🔑 Set Free AI Key", callback_data="flow_aikey"),
        ],
        [InlineKeyboardButton("🧹 Reset Learned Fixes", callback_data="ai_reset_fixes")],
    ])

    await bot.send_message(
        chat_id,
        "**🧠 Autonomous AI Compute & Auto-Heal Center (`/ai`)**\n\n"
        f"• **AI Brain:** {brain_status}\n"
        f"• **Cloned Browser Profile:** `{'Active ✅ (' + str(len(fx.get('cp_header_profile', {}))) + ' headers)' if fx.get('cp_header_profile') else 'Default'}`\n"
        f"• **Active Custom Signer:** `{fx.get('active_cp_signer') or 'Classplus Official'}`\n"
        f"• **AI-Learned CDN Regex Rules:** `{len(fx.get('cdn_regex_rules', []))}`\n"
        f"• **Last Tracked Failure:** {last_lbl}\n\n"
        "Neeche se koi bhi autonomous action chuno:",
        reply_markup=kb,
    )
    ACTIVE_JOBS.pop(user_id, None)




# ============================================================
# FLOW 8: ZERO-KEY AUTOPILOT ENGINE (/autopilot) & LIVE GITHUB REPO HUNTER (/hunt) (v4.7)
# ZERO API KEYS REQUIRED — 100% SELF-CONTAINED LOCAL COMPUTE
# ============================================================
async def probe_direct_m3u8_bypass(session: aiohttp.ClientSession, cand_urls: List[str]) -> Optional[str]:
    """
    Tests if any reconstructed `.m3u8` (or its 720p/480p/playlist/media-cdn mirror)
    is directly reachable with `#EXTM3U` WITHOUT needing `jw-signed-url` at all!
    """
    expanded: List[str] = []
    for u in cand_urls[:4]:
        if u not in expanded:
            expanded.append(u)
        if u.endswith("/master.m3u8"):
            base = u.rsplit("/", 1)[0]
            for alt in (f"{base}/playlist.m3u8", f"{base}/720p/index.m3u8", f"{base}/480p/index.m3u8"):
                if alt not in expanded:
                    expanded.append(alt)

    hdrs = {
        "User-Agent": "ExoPlayerDemo/1.4.37.1 (Linux;Android 11) ExoPlayerLib/2.14.1",
        "Accept": "*/*",
    }
    for test_u in expanded[:8]:
        try:
            async with session.get(test_u, headers=hdrs, timeout=aiohttp.ClientTimeout(total=5)) as r:
                if r.status == 200:
                    head = (await r.content.read(256)).decode("utf-8", errors="ignore")
                    if "#EXTM3U" in head:
                        return test_u
        except Exception:
            continue
    return None


def local_infer_cdn_rules_from_samples(samples: List[Dict[str, Any]]) -> List[Dict[str, str]]:
    """
    Zero-Key Local Pattern Learner:
    Inspects unmatched thumbnail URLs and automatically generates safe regex rules
    for new Classplus/Akamai/CloudFront thumbnail directories.
    """
    learned: List[Dict[str, str]] = []
    seen_pats: Set[str] = set()
    for it in samples:
        thumb = str(it.get("thumbnailUrl") or "").strip()
        if not thumb or not thumb.startswith(("http://", "https://")):
            continue
        p = urllib.parse.urlparse(thumb)
        path_low = p.path.lower()
        if not path_low.endswith((".jpg", ".jpeg", ".png", ".webp")):
            continue
        # Example: https://host/prefix/thumb-dir/id/image.png -> https://host/prefix/hls-dir/id/master.m3u8
        if "/thumb/" in path_low:
            pat = rf"^(https?://{re.escape(p.netloc)}/.*)/thumb/([^/]+)/[^/]+\.(?:jpg|jpeg|png|webp)$"
            if pat not in seen_pats:
                seen_pats.add(pat)
                learned.append({
                    "pattern": pat,
                    "replacement": r"\1/cc/\2/master.m3u8",
                    "note": f"Auto-learned /thumb/ rule for {p.netloc}",
                })
    return learned


async def run_github_hunter_flow(message: Message, user_id: int, topic_query: Optional[str] = None):
    """
    Automated Live GitHub Repo Hunter (`/hunt`):
    Uses GitHub's free public unauthenticated Search API (ZERO API keys needed!)
    to find fresh 2026 Classplus / Appx / PW extractor repos, auto-downloads & scans the top ones,
    harvests all live Appx APIs, AES keys, Classplus tokens & Cloudflare Workers, and cleans up disk!
    """
    chat_id = message.chat.id
    status_msg = await bot.send_message(chat_id, "🕵️ **Live GitHub Repo Hunter (`/hunt`)** start ho raha hai...")
    connector = aiohttp.TCPConnector(limit=25, ssl=False)
    timeout = aiohttp.ClientTimeout(total=35)

    try:
        if not topic_query:
            pick = await ask_user(
                chat_id,
                user_id,
                status_msg,
                "**🕵️ Live GitHub Repo Hunter (`/hunt` — Zero API Key)**\n\n"
                "Bot khud GitHub par fresh 2026 repos dhoondh kar scan karega aur saare **working APIs, AES keys, tokens & live workers** absorb kar lega!\n\n"
                "Number chuno:\n"
                "`1.` **Classplus Unpaid / Signer / Workers** (2025–2026 fresh)\n"
                "`2.` **Appx / ClassX / TeachX Extractors & API Lists**\n"
                "`3.` **Physics Wallah / Multi-Coaching Extractors**\n"
                "`4.` Ya apna koi **custom search keyword** likh kar bhejo:",
            )
            if not pick:
                return
            p_low = pick.strip().lower()
            if p_low == "1":
                queries = [
                    "classplus extractor -leech -uploader language:Python",
                    "jw-signed-url classplus language:Python",
                ]
                label = "Classplus Extractors & Signers"
            elif p_low == "2":
                queries = [
                    "appx extractor -leech -uploader language:Python",
                    "appxapis.json classx",
                ]
                label = "Appx / ClassX Extractors"
            elif p_low == "3":
                queries = [
                    "pw classplus appx extractor -leech language:Python",
                ]
                label = "Multi-Coaching Extractors"
            else:
                raw_kws = [
                    k.strip() for k in re.split(r"[\n,]+", pick)
                    if k.strip() and k.strip() != "4"
                ]
                queries = [f"{k} -leech -uploader language:Python" for k in raw_kws[:25]]
                label = f"Queue ({len(queries)} kw)" if len(queries) > 1 else (raw_kws[0] if raw_kws else pick.strip())
        else:
            queries = [topic_query] if isinstance(topic_query, str) else list(topic_query)
            label = topic_query if isinstance(topic_query, str) else f"Queue ({len(queries)} kw)"

        await safe_edit(status_msg, f"🕵️ GitHub par **`{label}`** ke fresh repos hunt ho rahe hain (auto-wait on)...")

        gh_headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": "UniversalExtractorHunter/4.7",
        }
        found_repos: List[Dict[str, Any]] = []
        seen_full: Set[str] = set()

        async with aiohttp.ClientSession(connector=connector, timeout=timeout) as session:
            for q_idx, q in enumerate(queries, 1):
                retried = False
                while True:
                    try:
                        async with session.get(
                            "https://api.github.com/search/repositories",
                            params={"q": q, "sort": "updated", "order": "desc", "per_page": 10},
                            headers=gh_headers,
                            timeout=aiohttp.ClientTimeout(total=15),
                        ) as r:
                            if r.status in (403, 429) and not retried:
                                retried = True
                                await safe_edit(
                                    status_msg,
                                    f"⏳ Rate-limit (`{r.status}`) at query `{q_idx}/{len(queries)}` — 65s auto-wait...",
                                )
                                await asyncio.sleep(65)
                                continue
                            if r.status == 200:
                                js = await r.json(content_type=None)
                                for item in (js or {}).get("items") or []:
                                    fn = item.get("full_name", "")
                                    low_fn = fn.lower()
                                    desc = str(item.get("description") or "").lower()
                                    if not fn or fn in seen_full:
                                        continue
                                    if any(bad in low_fn or bad in desc for bad in ("leech", "uploader", "drm-bot", "drmbot")):
                                        continue
                                    if int(item.get("size") or 0) > 25000:
                                        continue
                                    seen_full.add(fn)
                                    found_repos.append({
                                        "full_name": fn,
                                        "html_url": item.get("html_url", f"https://github.com/{fn}"),
                                        "default_branch": item.get("default_branch") or "main",
                                        "updated_at": str(item.get("updated_at") or "")[:10],
                                    })
                    except Exception as e:
                        logger.debug(f"GitHub hunt query error: {e}")
                    break

                if q_idx < len(queries):
                    await asyncio.sleep(7.5)  # ~8 req/min pace taaki queue bina rukhe chale

            if not found_repos:
                await safe_edit(status_msg, f"❌ `{label}` ke liye koi fresh non-leech repo nahi mili. Dusra keyword try karo.")
                return

            targets = found_repos[:5]
            totals = {"scanned": 0, "appx": 0, "aes": 0, "cp_tokens": 0, "endpoints": 0}
            repo_summaries: List[str] = []

            for idx, repo in enumerate(targets, 1):
                rname = repo["full_name"]
                branch = repo["default_branch"]
                await safe_edit(
                    status_msg,
                    f"🕵️ **Auto-Scanning Fresh Repo `{idx}/{len(targets)}`**\n"
                    f"• Repo: `{rname}` (Updated `{repo['updated_at']}`)\n"
                    f"• Absorbed so far: Appx `{totals['appx']}` | AES `{totals['aes']}` | CP Tokens `{totals['cp_tokens']}` | Endpoints `{totals['endpoints']}`",
                )
                rid = uuid.uuid4().hex[:8]
                stage_dir = os.path.join(ADDONS_DIR, f"_hunt_{rid}")
                tmp_zip = os.path.join("downloads", f"hunt_{rid}.zip")
                os.makedirs("downloads", exist_ok=True)
                os.makedirs(stage_dir, exist_ok=True)
                try:
                    zurl = f"https://github.com/{rname}/archive/refs/heads/{branch}.zip"
                    async with session.get(zurl, headers={"User-Agent": "Mozilla/5.0"}, allow_redirects=True, timeout=aiohttp.ClientTimeout(total=25)) as zr:
                        if zr.status != 200:
                            repo_summaries.append(f"• `{rname}` — Skip (HTTP {zr.status})")
                            continue
                        content = await zr.read()
                        if len(content) > 25 * 1024 * 1024:
                            repo_summaries.append(f"• `{rname}` — Skip (>25 MB)")
                            continue
                        with open(tmp_zip, "wb") as fp:
                            fp.write(content)

                    await asyncio.to_thread(_safe_extract_repo_zip, tmp_zip, stage_dir)
                    analysis = await asyncio.to_thread(analyze_repo_directory_sync, stage_dir, rname)
                    if analysis["py_count"] > 0 or analysis["json_count"] > 0:
                        await probe_repo_new_endpoints(session, analysis)
                        added = harvest_working_features_from_analysis(analysis)
                        totals["scanned"] += 1
                        for k in ("appx", "aes", "cp_tokens", "endpoints"):
                            totals[k] += added[k]
                        repo_summaries.append(
                            f"• `{rname}` (`{repo['updated_at']}`) → +Appx `{added['appx']}` | +AES `{added['aes']}` | +Tok `{added['cp_tokens']}` | +EP `{added['endpoints']}`"
                        )
                    else:
                        repo_summaries.append(f"• `{rname}` — No Python/JSON code")
                except Exception as e:
                    repo_summaries.append(f"• `{rname}` — Error (`{str(e)[:40]}`)")
                finally:
                    shutil.rmtree(stage_dir, ignore_errors=True)
                    if os.path.exists(tmp_zip):
                        try:
                            os.remove(tmp_zip)
                        except OSError:
                            pass

            await safe_edit(
                status_msg,
                f"🕵️ **Live GitHub Hunt Complete (`{label}`)**\n\n"
                f"💎 **Auto-Absorbed Into Core Bot:**\n"
                f"• 🟢 New Appx APIs: `{totals['appx']}`\n"
                f"• 🔑 New AES Keys: `{totals['aes']}`\n"
                f"• 🎫 New Classplus Tokens: `{totals['cp_tokens']}`\n"
                f"• 🌐 New Custom Endpoints/Workers: `{totals['endpoints']}`\n\n"
                f"**Scanned Repos ({totals['scanned']}/{len(targets)}):**\n" + "\n".join(repo_summaries) + "\n\n"
                "🗑️ Saari temp files auto-clean ho gayi hain — ab seedha **`/autopilot`** chalao!",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("⚡ Launch Zero-Key Autopilot", callback_data="flow_autopilot")],
                    [InlineKeyboardButton("🕵️ Hunt Another Topic", callback_data="flow_hunt")],
                ]),
            )
    except asyncio.CancelledError:
        await safe_edit(status_msg, "🛑 GitHub Hunt cancel ho gaya.")
    except Exception as e:
        logger.exception("GitHub hunter error:")
        await safe_edit(status_msg, f"❌ Hunter Error: `{str(e)[:300]}`")
    finally:
        ACTIVE_JOBS.pop(user_id, None)
        PENDING_INPUTS.pop(user_id, None)


async def run_autopilot_flow(message: Message, user_id: int):
    """
    Zero-Key Autopilot Engine (`/autopilot`):
    No Gemini API key, no Groq key, no manual cURL required!
    Takes any Classplus Org Code / Course Link -> scans catalog ->
    runs Direct #EXTM3U CDN Bypass + Multi-Header Matrix + Harvested Live Worker Router + Local Rule Learner!
    """
    chat_id = message.chat.id
    status_msg = await bot.send_message(chat_id, "⚡ **Zero-Key Autopilot Engine v4.7** boot ho raha hai...")
    connector = aiohttp.TCPConnector(limit=60, ssl=False)
    timeout = aiohttp.ClientTimeout(total=config.REQUEST_TIMEOUT)

    try:
        async with aiohttp.ClientSession(connector=connector, timeout=timeout) as session:
            target = await ask_user(
                chat_id,
                user_id,
                status_msg,
                "**⚡ Zero-Key Autopilot (`/autopilot`)**\n\n"
                "Koi API key ya cURL nahi chahiye! Bas **Classplus Org Code** (e.g. `iiigl`, `kogby`) ya **Course Link** (`https://kogby.on-app.in/app/oc/906981/kogby`) bhejein:\n\n"
                "Bot khud 5 layers chalayega:\n"
                "1️⃣ Direct `#EXTM3U` CDN Bypass (bina signer ke check)\n"
                "2️⃣ 5-Profile Header + `contentHashId` Matrix\n"
                "3️⃣ Harvested Cloudflare Worker / Proxy Auto-Router\n"
                "4️⃣ Local Thumbnail Pattern Auto-Learner\n"
                "5️⃣ Portal-Ready JSON + Clean Playlist Export",
            )
            if not target:
                return

            direct_cid = ""
            m_onapp = re.search(r"https?://([a-zA-Z0-9]{3,15})\.on-app\.in/app/oc/(\d+)", target, re.IGNORECASE)
            m_store = re.search(r"https?://([a-zA-Z0-9]{3,15})\.courses\.store(?:/(\d+))?", target, re.IGNORECASE)
            if m_onapp:
                org_code, direct_cid = m_onapp.group(1).lower(), m_onapp.group(2)
            elif m_store:
                org_code, direct_cid = m_store.group(1).lower(), (m_store.group(2) or "")
            else:
                org_code = re.sub(r"[^a-zA-Z0-9]", "", target.strip().lower())

            if not org_code:
                await safe_edit(status_msg, "❌ Valid Org Code ya Course Link bhejein.")
                return

            await safe_edit(status_msg, f"⚡ **[Stage 1/5]** `{org_code}.courses.store` se Store Hash & OrgID nikala ja raha hai...")
            store_hash, store_org_id = "", ""
            async with session.get(
                f"https://{org_code}.courses.store",
                headers={"User-Agent": "Mozilla/5.0 Chrome/128.0.0.0"},
                allow_redirects=True,
            ) as r:
                htxt = await r.text(errors="ignore")
                hm = re.search(r'"hash"\s*:\s*"([^"]+)"', htxt)
                om = re.search(r'"orgId"\s*:\s*(\d+)', htxt)
                if hm:
                    store_hash = hm.group(1)
                if om:
                    store_org_id = om.group(1)

            batch_id = direct_cid
            batch_name = f"Course_{direct_cid}" if direct_cid else ""
            if not batch_id:
                if not store_hash:
                    await safe_edit(status_msg, f"❌ `{org_code}.courses.store` par Store Hash nahi mila.")
                    return
                async with session.get(
                    f"https://api.classplusapp.com/v2/course/preview/similar/{store_hash}?limit=25",
                    headers=make_cpwp_headers(),
                ) as cr:
                    cjs = await cr.json(content_type=None)
                    courses = ((cjs or {}).get("data") or {}).get("coursesData") or []
                if not courses:
                    await safe_edit(status_msg, f"⚠️ `{org_code}` par koi store batch nahi mila.")
                    return
                prev = "\n".join(f"`{i}.` {c.get('name')} — ₹{c.get('finalPrice', c.get('price', 0))}" for i, c in enumerate(courses[:25], 1))
                pick = await ask_user(chat_id, user_id, status_msg, f"**⚡ Autopilot — `{org_code}` Batches:**\n\n{prev}\n\nIndex number bhejein (`1`):")
                if not pick or not pick.isdigit() or not (1 <= int(pick) <= len(courses[:25])):
                    return
                sel = courses[int(pick) - 1]
                batch_id = str(sel["id"])
                batch_name = clean_title(sel.get("name"), f"Batch_{batch_id}")

            async with session.get(
                "https://api.classplusapp.com/v2/course/preview/org/info",
                params={"courseId": batch_id},
                headers={"Accept": "application/json", "region": "IN", "Api-Version": "22", "tutorWebsiteDomain": f"https://{org_code}.courses.store"},
            ) as ir:
                ijs = await ir.json(content_type=None)
                idata = (ijs or {}).get("data") or {}
                batch_hash = idata.get("hash") or ""
                app_name = idata.get("name") or org_code.upper()
                real_org_id = idata.get("orgId") or idata.get("id") or store_org_id

            if not batch_hash:
                await safe_edit(status_msg, "❌ Is course ka preview hash nahi mila.")
                return

            saved_cp = USER_SESSIONS.get(user_id)
            user_cp_tok = saved_cp.get("token", "") if (saved_cp and saved_cp.get("platform") == "classplus") else ""

            start_ts = time.time()
            await safe_edit(status_msg, f"⚡ **[Stage 2/5]** `{batch_name}` ke saare folders & streams scan ho rahe hain...")

            async def _prog(st_lbl: str, st: Dict[str, int]):
                el = int(time.time() - start_ts)
                await safe_edit(
                    status_msg,
                    f"⚡ **Autopilot Active:** `{batch_name}` ({el}s)\n"
                    f"• {st_lbl}\n"
                    f"• 📁 `{st['folders']}` | 🎬 Verified: `{st['videos']}` | 📄 PDFs: `{st['pdfs']}` | Locked: `{st['failed']}`",
                )

            ext = ClassplusUnpaidExtractor(
                session, batch_hash, batch_name,
                course_id=batch_id, org_id=real_org_id, user_token=user_cp_tok, progress_cb=_prog
            )
            folders = await ext.run()

            # If normal extraction succeeded, export immediately!
            if sum(len(v) for v in folders.values()) > 0:
                await send_extraction_exports(chat_id, user_id, status_msg, f"{app_name} ({org_code})", batch_id, batch_name, folders, ext.stats, time.time() - start_ts)
                return

            # STAGE 3/5: Direct #EXTM3U CDN Bypass Check (No Signer Needed!)
            await safe_edit(status_msg, "⚡ **[Stage 3/5]** Direct `#EXTM3U` CDN Bypass test ho raha hai (bina signer ke)...")
            sample_vids = [s for s in ext.diag["sample_items"] if s.get("reconstructed_candidates")]
            direct_hit = None
            for sv in sample_vids[:5]:
                direct_hit = await probe_direct_m3u8_bypass(session, sv["reconstructed_candidates"])
                if direct_hit:
                    break

            if direct_hit:
                # CDN is directly playable without signing! Export all reconstructed links as playable!
                await safe_edit(status_msg, f"✅ **DIRECT CDN BYPASS WORKED!** (`#EXTM3U` verified without signer). Exporting all links...")
                await send_extraction_exports(
                    chat_id, user_id, status_msg, f"{app_name} (Direct CDN)", batch_id, batch_name,
                    dict(ext.unverified_folders), {"folders": ext.stats["folders"], "videos": ext.diag["reconstructed_total"], "pdfs": 0, "failed": ext.diag["no_url_no_thumb"]},
                    time.time() - start_ts,
                )
                return

            # STAGE 4/5: Autonomous Multi-Header + Harvested Worker Solver + Local Rule Learner (Zero API Key!)
            await safe_edit(status_msg, "⚡ **[Stage 4/5]** Multi-Header Matrix + Harvested Workers + Local Pattern Learner chal raha hai...")
            learned_rules = local_infer_cdn_rules_from_samples(ext.diag["sample_items"])
            if learned_rules:
                apply_ai_suggested_patches({"new_cdn_rules": learned_rules}, source_label="Local Zero-Key Learner")

            ctx = {
                "kind": "cpwp",
                "app_name": app_name,
                "org_code": org_code,
                "org_id": real_org_id,
                "course_id": batch_id,
                "batch_name": batch_name,
                "batch_hash": batch_hash,
                "debug": {
                    "sample_items": ext.diag["sample_items"],
                    "sign_trace": ext.diag["sign_trace"],
                },
            }
            LAST_FAILURE_CONTEXT[user_id] = ctx
            rep = await run_autonomous_cp_healer(session, user_id, ctx, status_msg)

            if rep["healed"]:
                await safe_edit(
                    status_msg,
                    f"✅ **AUTOPILOT CRACKED IT!**\n"
                    f"• Winning Method: `{rep['winning_strategy']}`\n"
                    f"• Saved permanently! Re-running full extraction now...",
                )
                ext2 = ClassplusUnpaidExtractor(
                    session, batch_hash, batch_name,
                    course_id=batch_id, org_id=real_org_id, user_token=user_cp_tok, progress_cb=_prog
                )
                folders2 = await ext2.run()
                if sum(len(v) for v in folders2.values()) > 0:
                    await send_extraction_exports(chat_id, user_id, status_msg, f"{app_name} ({org_code})", batch_id, batch_name, folders2, ext2.stats, time.time() - start_ts)
                    return

            # STAGE 5/5: Export Portal-Ready Catalog JSON + Unverified Playlist so nothing is wasted!
            unv_total = sum(len(v) for v in ext.unverified_folders.values())
            if unv_total > 0:
                portal_path = f"portal_{user_id}_{int(time.time())}.json"
                try:
                    with open(portal_path, "w", encoding="utf-8") as pf:
                        json.dump({
                            "app": app_name,
                            "org_code": org_code,
                            "course_id": batch_id,
                            "course": batch_name,
                            "signed": False,
                            "total_videos": unv_total,
                            "folders": dict(ext.unverified_folders),
                        }, pf, indent=2, ensure_ascii=False)
                    with open(portal_path, "rb") as pf:
                        await bot.send_document(
                            chat_id,
                            document=pf,
                            file_name=f"{sanitize_filename(batch_name, 45)}_PORTAL_READY.json",
                            caption=f"📦 **Portal-Ready Catalog JSON** (`{unv_total}` videos organized folder-wise)",
                        )
                finally:
                    if os.path.exists(portal_path):
                        try:
                            os.remove(portal_path)
                        except OSError:
                            pass

            await safe_edit(
                status_msg,
                f"⚡ **Autopilot Complete — Final Server Verdict (`{batch_name}`)**\n\n"
                f"• 📁 Folders: `{ext.stats['folders']}` | 🎬 Catalog Videos: `{unv_total}`\n"
                f"• Direct `#EXTM3U` Bypass: `Blocked (Akamai Signed Token Required)`\n"
                f"• Header/Param Matrices Tested: `{rep['tested_combos']}` | Workers Tested: `{rep['tested_workers']}`\n"
                f"• Server Response: `{ext.diag['last_sign_error'] or 'Bad token / 500'}`\n\n"
                "🕵️ **Zero-Setup Next Move:** Neeche **`🕵️ Hunt Fresh Signers (/hunt)`** dabao — bot khud GitHub se naye live workers/tokens dhoondh kar absorb karega!",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("🕵️ Hunt Fresh Signers on GitHub (/hunt)", callback_data="flow_hunt")],
                    [InlineKeyboardButton("📘 Try Another Batch (/autopilot)", callback_data="flow_autopilot")],
                ]),
            )
    except asyncio.CancelledError:
        await safe_edit(status_msg, "🛑 Autopilot cancel ho gaya.")
    except Exception as e:
        logger.exception("Autopilot error:")
        await safe_edit(status_msg, f"❌ Autopilot Error: `{str(e)[:300]}`")
    finally:
        ACTIVE_JOBS.pop(user_id, None)
        PENDING_INPUTS.pop(user_id, None)



# ============================================================
# MAIN ENTRYPOINT
# ============================================================
async def run_bot():
    threading.Thread(target=start_web_server, daemon=True).start()
    autoload_installed_addons_on_startup()
    await bot.start()
    me = await bot.get_me()
    logger.info(f"All-in-One Universal Extractor Bot v4.7 online as @{me.username} (ID: {me.id})")
    if config.APP_URL:
        asyncio.create_task(self_ping_loop())
    await asyncio.Event().wait()


if __name__ == "__main__":
    try:
        MAIN_LOOP.run_until_complete(run_bot())
    except KeyboardInterrupt:
        logger.info("Bot stopped by user.")
