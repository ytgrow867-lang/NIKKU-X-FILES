#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SRF SELLING — Telegram Store Bot
UI: @Vc_StoreBot jaisa (reply keyboard + inline flows)
Stock: Telegram accounts (No Spam / Spam) + OTP auto delivery
No SMM service.
"""

import asyncio
import io
import json
import os
import random
import re
import string
import threading
import time
import traceback
from datetime import datetime, timedelta, timezone
from pathlib import Path

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
    BotCommand,
)
from telegram.constants import ParseMode, ChatAction
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

# ============================================================
#                    CONFIG  (EDIT HERE)
# ============================================================
BOT_TOKEN = os.environ.get("BOT_TOKEN", "9008138164:AAHAjDAp64417cRwZSKahjD_HZHOqlGZ9AM")

ADMIN_IDS = [9238475810, 9238475810]
OWNER_USERNAME = "@Ruz_X_NIKKU"
OWNER_LINK = "https://t.me/Ruz_X_NIKKU"

BRAND = "𝐒𝐑𝐅 𝐒𝐄𝐋𝐋𝐈𝐍𝐆"
BRAND_PLAIN = "SRF SELLING"
TAGLINE = "⚡ Fast, reliable, automated purchases."

LOG_CHANNEL_ID = int(os.environ.get("LOG_CHANNEL_ID", "-1005728556028"))
UPDATE_CHANNEL_URL = os.environ.get("UPDATE_CHANNEL_URL", "https://t.me/workingwithpremeuim")

# Force join channels (username without @)
FORCE_CHANNELS = [
    {"name": "SRF VOUCES", "username": "SRFVOUCES", "link": "https://t.me/Cheap_api"},
    {"name": "Ladke Mao", "username": "ladkemeao", "link": "https://t.me/CHEAP_API_PAYOUT"},
]

# OTP (Telethon) — sessions banane wale API se match hona chahiye
OTP_API_ID = int(os.environ.get("OTP_API_ID", "31848286"))
OTP_API_HASH = os.environ.get("OTP_API_HASH", "7043911bed9e002f74316acf5464d90d")

BASE_DIR = Path(__file__).resolve().parent
DATA_FILE = BASE_DIR / "store_data.json"
SESSIONS_DIR = BASE_DIR / "otp_sessions"
SESSIONS_DIR.mkdir(exist_ok=True)

IST = timezone(timedelta(hours=5, minutes=30))

DEFAULT_SETTINGS = {
    "usdt_rate": 94.0,
    "payee_name": "SRF SELLING",
    "upi_id": "babita.8743@ptaxis",
    "qr_file_id": "",
    "support": OWNER_USERNAME,
    "maintenance": False,
    "min_deposit": 20,
    "refer_reward": 5,
    "force_channels": FORCE_CHANNELS,
}

DEFAULT_DB = {
    "settings": dict(DEFAULT_SETTINGS),
    "users": {},        # uid(str) -> {name, username, balance, banned, joined_at, spent, ref_by, ref_count}
    "accounts": {},     # acc_id -> {phone, session, twofa, category, country, year, price, added_at, sold, sold_to, sold_at}
    "orders": [],       # {id, user_id, acc_id, phone, price, ts, status}
    "deposits": [],     # {id, user_id, amount, utr, status, ts, file_id}
    "redeems": {},      # code -> {amount, uses, used, created_by, ts}
    "admins": list(ADMIN_IDS),
    "stats": {"revenue": 0.0, "sold": 0, "deposits_total": 0.0},
}

DB_LOCK = threading.RLock()
DB = {}


# ============================================================
#                     DATABASE
# ============================================================
def _merge(target: dict, defaults: dict):
    for k, v in defaults.items():
        if k not in target:
            target[k] = v
        elif isinstance(v, dict) and isinstance(target.get(k), dict):
            _merge(target[k], v)


def load_db():
    global DB
    if DATA_FILE.exists():
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                DB = json.load(f)
        except Exception:
            DB = json.loads(json.dumps(DEFAULT_DB))
    else:
        DB = json.loads(json.dumps(DEFAULT_DB))
    _merge(DB, DEFAULT_DB)
    save_db()


def save_db():
    tmp = str(DATA_FILE) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(DB, f, ensure_ascii=False, indent=1)
    os.replace(tmp, DATA_FILE)


def now_ts() -> float:
    return time.time()


def now_str() -> str:
    return datetime.now(IST).strftime("%d %b %Y, %I:%M %p")


def today_str() -> str:
    return datetime.now(IST).strftime("%Y-%m-%d")


# ============================================================
#                     USER HELPERS
# ============================================================
def get_settings() -> dict:
    return DB.setdefault("settings", dict(DEFAULT_SETTINGS))


def is_admin(user_id) -> bool:
    try:
        return int(user_id) in [int(x) for x in DB.get("admins", [])]
    except Exception:
        return False


def get_user(user_id) -> dict:
    uid = str(user_id)
    with DB_LOCK:
        u = DB["users"].get(uid)
        if u is None:
            u = {
                "name": "",
                "username": "",
                "balance": 0.0,
                "banned": False,
                "joined_at": now_ts(),
                "spent": 0.0,
                "ref_by": None,
                "ref_count": 0,
                "last_bonus": "",
            }
            DB["users"][uid] = u
            save_db()
        return u


def touch_user(tg_user) -> dict:
    u = get_user(tg_user.id)
    name = (tg_user.first_name or "") + (" " + tg_user.last_name if tg_user.last_name else "")
    changed = False
    if name.strip() and u.get("name") != name.strip():
        u["name"] = name.strip()
        changed = True
    un = tg_user.username or ""
    if un and u.get("username") != un:
        u["username"] = un
        changed = True
    if changed:
        with DB_LOCK:
            save_db()
    return u


def get_balance(user_id) -> float:
    return float(get_user(user_id).get("balance", 0) or 0)


def add_balance(user_id, amount: float):
    with DB_LOCK:
        u = get_user(user_id)
        u["balance"] = round(float(u.get("balance", 0) or 0) + float(amount), 2)
        save_db()
    return u["balance"]


def display_name(user_id) -> str:
    u = get_user(user_id)
    n = (u.get("name") or "").strip()
    return n if n else f"User {user_id}"


def status_label(user_id) -> str:
    u = get_user(user_id)
    if u.get("banned"):
        return "🚫 Banned"
    if float(u.get("spent", 0) or 0) >= 500:
        return "👑 VIP"
    return "✅ Verified"


def money(v) -> str:
    v = float(v or 0)
    if v == int(v):
        return f"₹{int(v)}"
    return f"₹{v:.2f}"


def usdt(v) -> str:
    rate = float(get_settings().get("usdt_rate", 94) or 94)
    return f"${(float(v or 0) / rate):.2f}"


def order_id() -> str:
    return "SRF" + "".join(random.choices(string.digits, k=8))


def gen_acc_id() -> str:
    return "A" + "".join(random.choices(string.ascii_uppercase + string.digits, k=7))


def esc(t) -> str:
    s = str(t if t is not None else "")
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


# ============================================================
#                     UI HELPERS
# ============================================================
def btn(text, cb=None, url=None, style=None):
    d = {"text": text}
    if cb:
        d["callback_data"] = cb
    if url:
        d["url"] = url
    if style in ("success", "danger", "primary"):
        d["style"] = style
    return InlineKeyboardButton(**d)


async def send_or_edit(update: Update, text: str, markup=None, force_new=False):
    """Edit the current inline message if possible, else send new."""
    q = update.callback_query if update else None
    try:
        if q and not force_new:
            try:
                await q.edit_message_text(
                    text, reply_markup=markup, parse_mode=ParseMode.HTML,
                    disable_web_page_preview=True,
                )
                return None
            except Exception as e:
                if "not modified" in str(e).lower():
                    return None
        msg = update.effective_message
        return await msg.reply_text(
            text, reply_markup=markup, parse_mode=ParseMode.HTML,
            disable_web_page_preview=True,
        )
    except Exception:
        traceback.print_exc()
        return None


def main_menu_kb(user_id=None) -> ReplyKeyboardMarkup:
    rows = [
        [KeyboardButton("🤖 Store"), KeyboardButton("💵 Add Funds")],
        [KeyboardButton("👤 Profile"), KeyboardButton("📦 Orders History")],
        [KeyboardButton("🔍 Order Status"), KeyboardButton("🎁 Redeem Code")],
        [KeyboardButton("📢 Selling Logs")],
        [KeyboardButton("🎧 Support")],
        [KeyboardButton("📣 Updates")],
    ]
    if user_id and is_admin(user_id):
        rows.append([KeyboardButton("🛡️ Admin Panel")])
    return ReplyKeyboardMarkup(rows, resize_keyboard=True, is_persistent=True)


def welcome_text(user_id) -> str:
    u = get_user(user_id)
    bal = float(u.get("balance", 0) or 0)
    return (
        f"💎 <b>{BRAND}</b> — Cheapest Store\n"
        f"🚀 Welcome back, <b>{esc(display_name(user_id))}</b> •• 💎⚡\n"
        f"<blockquote>"
        f"💰 <b>Balance:</b> {money(bal)} (💎 {usdt(bal)}) ‼️\n"
        f"🆔 <b>UID:</b> <code>{user_id}</code>\n"
        f"👑 <b>Status:</b> {status_label(user_id)}"
        f"</blockquote>\n"
        f"{TAGLINE}"
    )


# ============================================================
#                FORCE JOIN
# ============================================================
def force_join_channels() -> list:
    return get_settings().get("force_channels") or []


def force_join_kb() -> InlineKeyboardMarkup:
    rows = []
    for ch in force_join_channels():
        rows.append([btn(f"📢 Join {ch.get('name') or ch.get('username')}", url=ch.get("link"))])
    rows.append([btn("✅ Verify Joined", "verify_join", style="success")])
    return InlineKeyboardMarkup(rows)


async def check_channels(bot, user_id) -> list:
    """Return list of channels the user has NOT joined. Fail-open on errors."""
    missing = []
    for ch in force_join_channels():
        ident = ch.get("username") or ""
        if not ident:
            continue
        if not ident.startswith("@"):
            ident = "@" + ident
        try:
            m = await bot.get_chat_member(ident, user_id)
            st = str(getattr(m, "status", "")).lower()
            if st in ("left", "kicked"):
                missing.append(ch)
        except Exception:
            # bot not admin / channel invalid -> fail open, don't block user
            continue
    return missing


JOIN_CACHE = {}


async def force_join_gate(update: Update, context) -> bool:
    """True = user allowed to proceed."""
    user = update.effective_user
    if not user:
        return True
    if is_admin(user.id):
        return True
    cached = JOIN_CACHE.get(user.id)
    if cached and (time.time() - cached[1]) < 120:
        return cached[0]
    missing = await check_channels(context.bot, user.id)
    JOIN_CACHE[user.id] = (not missing, time.time())
    if not missing:
        return True
    names = "\n".join(f"• {esc(c.get('name') or c.get('username'))}" for c in missing)
    text = (
        f"🔒 <b>Join Required</b>\n\n"
        f"Bot use karne ke liye pehle ye channels join karo:\n\n{names}\n\n"
        f"Join karne ke baad ✅ <b>Verify Joined</b> dabao."
    )
    if update.callback_query:
        try:
            await update.callback_query.answer("Pehle channels join karo!", show_alert=True)
        except Exception:
            pass
    try:
        await context.bot.send_message(
            user.id, text, reply_markup=force_join_kb(), parse_mode=ParseMode.HTML
        )
    except Exception:
        pass
    return False


# ============================================================
#                LOGGING TO CHANNEL
# ============================================================
async def log_to_channel(bot, title: str, lines: list):
    if not LOG_CHANNEL_ID:
        return
    body = "\n".join(lines)
    text = f"{title}\n\n{body}\n\n🕒 {now_str()}\n{BOT_FOOTER}"
    try:
        await bot.send_message(
            LOG_CHANNEL_ID, text, parse_mode=ParseMode.HTML, disable_web_page_preview=True
        )
    except Exception as e:
        print(f"[LOG] failed: {e}")


BOT_FOOTER = f"💎 {BRAND} | {OWNER_USERNAME}"


# ============================================================
#              OTP ENGINE  (Telethon)
# ============================================================
_otp_import_err = None
try:
    from telethon import TelegramClient as OTPClient
    from telethon.sessions import StringSession
    from telethon.errors import (
        SessionPasswordNeededError,
        PhoneCodeInvalidError,
        PhoneCodeExpiredError,
        FloodWaitError,
        PasswordHashInvalidError,
    )
except Exception as e:  # pragma: no cover
    _otp_import_err = e
    OTPClient = None
    StringSession = None
    SessionPasswordNeededError = PhoneCodeInvalidError = PhoneCodeExpiredError = Exception
    FloodWaitError = PasswordHashInvalidError = Exception

OTP_CLIENTS = {}
OTP_LOCK = asyncio.Lock()


def normalize_phone(raw: str) -> str:
    p = re.sub(r"[^\d+]", "", (raw or "").strip())
    if not p.startswith("+"):
        p = "+" + p.lstrip("+")
    return p


_DIGIT_MAP = {}
for _rng in (
    (0x0660, 0x0669),  # Arabic-Indic
    (0x06F0, 0x06F9),  # Eastern Arabic-Indic
    (0x0966, 0x096F),  # Devanagari
    (0x09E6, 0x09EF),  # Bengali
    (0x0A66, 0x0A6F),  # Gurmukhi
    (0x0AE6, 0x0AEF),  # Gujarati
    (0x0BE6, 0x0BEF),  # Tamil
    (0x0C66, 0x0C6F),  # Telugu
    (0x0CE6, 0x0CEF),  # Kannada
    (0x0D66, 0x0D6F),  # Malayalam
    (0xFF10, 0xFF19),  # Fullwidth
):
    for _i in range(10):
        _DIGIT_MAP[_rng[0] + _i] = str(_i)


def extract_otp_code(raw: str) -> str:
    """Pull the real login code out of whatever the admin typed.

    Handles: plain "12345", "123 45", "Login code: 12345. Do not give…",
    fullwidth / Arabic-Indic / Indic digits, Telegram's 5-digit format and
    older 6-digit codes. Returns "" when there is nothing usable, so we never
    call SignInRequest with an empty code (PhoneCodeEmptyError).
    """
    txt = (raw or "")
    txt = "".join(_DIGIT_MAP.get(ord(ch), ch) for ch in txt)
    for _ch in ("\u200b", "\u200c", "\u200d", "\u200e", "\u200f",
                "\u2066", "\u2067", "\u2068", "\u2069", "\ufeff"):
        txt = txt.replace(_ch, "")
    txt = txt.strip()
    if not txt:
        return ""
    runs = re.findall(r"\d+", txt)
    if not runs:
        return ""
    # code typed with spaces / dashes: "1 2 3 4 5" or "12-34-5"
    if re.fullmatch(r"[\d\s\-_.·]+", txt):
        joined = "".join(runs)
        if 4 <= len(joined) <= 8:
            return joined
    # a run that already looks like a Telegram code (5 digits, older 6)
    for _size in (5, 6, 4, 7, 8):
        for _r in runs:
            if len(_r) == _size:
                return _r
    # "login code: 12345" with words between
    _m = re.search(r"code\D{0,8}(\d[\d\s\-]{2,10}\d)", txt.lower())
    if _m:
        _j = re.sub(r"\D", "", _m.group(1))
        if 4 <= len(_j) <= 8:
            return _j
    joined = "".join(runs)
    if 4 <= len(joined) <= 8:
        return joined
    return max(runs, key=len)[:8]


def session_path(phone: str) -> str:
    safe = phone.replace("+", "").replace(" ", "")
    return str(SESSIONS_DIR / f"{safe}.session")


async def otp_send_code(phone: str):
    """Send login code. Returns (ok, message)."""
    if _otp_import_err or OTPClient is None:
        return False, "OTP engine available nahi hai (telethon missing)."
    phone = normalize_phone(phone)
    try:
        old = OTP_CLIENTS.pop(phone, None)
        if old:
            try:
                await old.disconnect()
            except Exception:
                pass
        client = OTPClient(session_path(phone), OTP_API_ID, OTP_API_HASH)
        await client.connect()
        if await client.is_user_authorized():
            me = await client.get_me()
            OTP_CLIENTS[phone] = client
            return True, f"ALREADY_AUTHORIZED|{getattr(me, 'id', '')}"
        sent = await client.send_code_request(phone)
        OTP_CLIENTS[phone] = client
        client._srf_hash = sent.phone_code_hash
        return True, sent.phone_code_hash
    except FloodWaitError as e:
        return False, f"Flood wait: {getattr(e, 'seconds', 60)}s. Thodi der baad try karo."
    except Exception as e:
        return False, f"{type(e).__name__}: {e}"


async def otp_submit_code(phone: str, code: str):
    """Returns (ok, 'OK' | 'NEED_PASSWORD' | 'NEED_CODE' | 'NO_CLIENT' | error)."""
    phone = normalize_phone(phone)
    code = extract_otp_code(code)
    if not code:
        # never reach SignInRequest with an empty code (PhoneCodeEmptyError)
        return False, "NEED_CODE"
    client = OTP_CLIENTS.get(phone)
    if client is None:
        return False, "NO_CLIENT"
    try:
        h = getattr(client, "_srf_hash", None)
        if h:
            await client.sign_in(phone=phone, code=code, phone_code_hash=h)
        else:
            await client.sign_in(phone=phone, code=code)
        return True, "OK"
    except SessionPasswordNeededError:
        return True, "NEED_PASSWORD"
    except PhoneCodeInvalidError:
        return False, "❌ Galat code. Dobara bhejo."
    except PhoneCodeExpiredError:
        return False, "EXPIRED"
    except FloodWaitError as e:
        return False, f"⏳ Flood wait {getattr(e, 'seconds', 60)}s. Thodi der baad try karo."
    except Exception as e:
        msg = f"{type(e).__name__}: {e}"
        if "PhoneCodeEmpty" in msg or "PHONE_CODE_EMPTY" in msg.upper():
            return False, "NEED_CODE"
        if "password" in msg.lower():
            return True, "NEED_PASSWORD"
        return False, msg


async def otp_submit_password(phone: str, password: str):
    phone = normalize_phone(phone)
    client = OTP_CLIENTS.get(phone)
    if client is None:
        return False, "Session expire ho gaya."
    try:
        await client.sign_in(password=password)
        return True, "OK"
    except PasswordHashInvalidError:
        return False, "❌ Galat 2FA password. Dobara bhejo."
    except Exception as e:
        return False, f"{type(e).__name__}: {e}"


async def otp_finalize(phone: str):
    phone = normalize_phone(phone)
    client = OTP_CLIENTS.get(phone)
    if client is None:
        return None
    try:
        if not await client.is_user_authorized():
            return None
        return StringSession.save(client.session)
    except Exception:
        return None
    finally:
        try:
            await client.disconnect()
        except Exception:
            pass
        OTP_CLIENTS.pop(phone, None)


async def otp_check_spam(session_str: str):
    """Ask @SpamBot for the account status. Returns (verdict, detail)."""

    if _otp_import_err or OTPClient is None or not session_str:
        return "unknown", "OTP engine available nahi"

    client = None

    try:
        client = OTPClient(
            StringSession(session_str),
            OTP_API_ID,
            OTP_API_HASH
        )

        await client.connect()

        if not await client.is_user_authorized():
            return "unknown", "session invalid"

        await client.send_message("SpamBot", "/start")

        await asyncio.sleep(4)

        msgs = await client.get_messages("SpamBot", limit=6)

        txt = ""

        for m in msgs:
            if getattr(m, "out", False):
                continue

            if getattr(m, "message", ""):
                txt += "\n" + m.message

        low = txt.lower()

        if "no limits" in low or "good news" in low or "free as a bird" in low:
            return "clean", txt.strip()[:700]

        if "limited" in low or "spam" in low:
            return "spam", txt.strip()[:700]

        return "unknown", (
            txt.strip()[:700] or "SpamBot ne jawab nahi diya"
        )

    except Exception as e:
        return "unknown", f"{type(e).__name__}: {e}"

    finally:
        if client:
            try:
                await client.disconnect()
            except Exception as e:
    print(f"Error: {e}")
