#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Telegram Account Marketplace
# pip install pyrogram tgcrypto telethon phonenumbers

import asyncio
import html
import os
import random
import re
import sqlite3
import string
from datetime import datetime

try:
    import phonenumbers
except ImportError:
    phonenumbers = None

from pyrogram import Client, filters, idle, enums
from pyrogram.types import (
    Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton, ForceReply
)
from pyrogram.errors import MessageNotModified, ChatWriteForbidden, PeerIdInvalid, UserNotParticipant

from telethon import TelegramClient
from telethon.sessions import StringSession
from telethon.errors import (
    ApiIdInvalidError, PhoneNumberInvalidError, PhoneNumberUnoccupiedError,
    PhoneCodeInvalidError, PhoneCodeExpiredError, SessionPasswordNeededError,
    PasswordHashInvalidError, FloodWaitError,
)

BOT_TOKEN = "9002229317:AAFS_tEyx5cfsZmOZPQgGEBNOtl5H6OiBqE"
OWNER_ID = 9260949324
#added for telethon it shows this when user buys an account change it according to your need
API_ID = 34440640
API_HASH = "887ac606c327de5c331c0574fabb8fea"

DB = "shop.db"
STATE: dict[int, dict] = {}

PREMIUM = [
    "5357378493762015368", "5357389780936072326", "5357500762891000591",
    "5359595809283281043", "5357144031497328006", "5357337133226956222",
    "5251485082941676532", "5431862018472697868", "5431512292170688931",
    "5337156404752966663", "5357400874836594984", "5357270702967789452",
    "5357393736600953897",
]

DIAL = {"1": "USA/Canada", "7": "Russia", "20": "Egypt", "27": "South Africa",
        "33": "France", "34": "Spain", "39": "Italy", "44": "UK", "49": "Germany",
        "52": "Mexico", "55": "Brazil", "60": "Malaysia", "62": "Indonesia",
        "63": "Philippines", "66": "Thailand", "84": "Vietnam", "90": "Turkey",
        "91": "India", "92": "Pakistan", "94": "Sri Lanka", "95": "Myanmar",
        "98": "Iran", "212": "Morocco", "234": "Nigeria", "254": "Kenya",
        "351": "Portugal", "380": "Ukraine", "880": "Bangladesh", "977": "Nepal",
        "998": "Uzbekistan"}

PRICE_GUIDE = {"AL": 0.40, "AM": 0.45, "AR": 0.40, "AZ": 0.80, "CA": 0.18, "CG": 0.30,
               "CO": 0.20, "DZ": 0.30, "EG": 0.18, "ET": 0.19, "FR": 0.55, "GA": 0.50,
               "GF": 0.50, "GH": 0.30, "GL": 0.70, "HK": 0.35, "ID": 0.20, "IN": 0.16,
               "JO": 0.50, "KE": 0.22, "KG": 0.70, "KR": 1.40, "KZ": 0.50, "LK": 0.30,
               "LY": 0.35, "MA": 0.28, "MG": 0.15, "ML": 0.15, "MM": 0.20, "MN": 0.40,
               "MX": 0.50, "MY": 0.45, "NG": 0.18, "NL": 0.60, "NP": 0.30, "PG": 0.25,
               "PH": 0.20, "PK": 0.20, "PL": 0.38, "SA": 0.60, "SN": 0.25, "SY": 0.25,
               "TH": 0.25, "TR": 0.50, "UA": 1.00, "UZ": 0.40, "VE": 0.80, "YE": 0.35,
               "ZW": 0.20}


def pe(i: int, glyph: str) -> str:
    return f'<emoji id="{PREMIUM[i]}">{glyph}</emoji>'


# ── animated / fancy fonts ──────────────────────────────────────────────────
SMALL = {"a": "ᴀ", "b": "ʙ", "c": "ᴄ", "d": "ᴅ", "e": "ᴇ", "f": "ꜰ", "g": "ɢ", "h": "ʜ",
         "i": "ɪ", "j": "ᴊ", "k": "ᴋ", "l": "ʟ", "m": "ᴍ", "n": "ɴ", "o": "ᴏ", "p": "ᴘ",
         "q": "ǫ", "r": "ʀ", "s": "ꜱ", "t": "ᴛ", "u": "ᴜ", "v": "ᴠ", "w": "ᴡ", "x": "x",
         "y": "ʏ", "z": "ᴢ"}
OFF = {"bold": (0x1D400, 0x1D41A, 0x1D7CE), "italic": (0x1D434, 0x1D44E, 0x1D7CE),
       "mono": (0x1D670, 0x1D68A, 0x1D7F6), "double": (0x1D538, 0x1D552, 0x1D7D8),
       "sans": (0x1D5A0, 0x1D5BA, 0x1D7E2), "script": (0x1D49C, 0x1D4B6, 0x1D7CE)}
DECO = {"bold": ("⟦ ", " ⟧"), "small": ("▸ ", " ◂"), "mono": ("「 ", " 」"),
        "double": ("✦ ", " ✦"), "sans": ("◤ ", " ◥"), "full": ("【 ", " 】"),
        "script": ("✧ ", " ✧")}
SPIN = ["◐", "◓", "◑", "◒"]
CYCLE = ("bold", "small", "mono", "double", "full", "bold")


def fancy(t: str, style: str) -> str:
    if style == "full":
        return "".join(chr(ord(c) + 0xFEE0) if 33 <= ord(c) <= 126 else c for c in t)
    if style == "small":
        return "".join(SMALL.get(c.lower(), c) for c in t)
    u, l, d = OFF.get(style, OFF["bold"])
    out = []
    for c in t:
        o = ord(c)
        if 65 <= o <= 90:
            out.append(chr(u + o - 65))
        elif 97 <= o <= 122:
            out.append(chr(l + o - 97))
        elif 48 <= o <= 57:
            out.append(chr(d + o - 48))
        else:
            out.append(c)
    return "".join(out)


def deco(t: str, style: str) -> str:
    a, b = DECO.get(style, ("", ""))
    return a + fancy(t, style) + b


def fmt_code(code: str) -> str:
    return "#".join(list(re.sub(r"\D", "", code)))


def guess_country(phone: str) -> str:
    d = re.sub(r"\D", "", phone)
    for n in (3, 2, 1):
        if d[:n] in DIAL:
            return DIAL[d[:n]]
    return "Other"


def norm_country(v) -> str:
    return (v or "Other").strip()[:50] or "Other"


def offer(phone: str) -> tuple[str, float]:
    region = ""
    if phonenumbers is not None:
        try:
            num = phonenumbers.parse(phone, None)
            region = phonenumbers.region_code_for_number(num) or ""
        except Exception:
            region = ""
    label = region or guess_country(phone)
    price = PRICE_GUIDE.get(region, 0.20) if region else 0.20
    return label, price


def cid(d: str):
    """Numeric part of a `prefix:123` callback payload."""
    try:
        return int(str(d).split(":", 1)[1])
    except (IndexError, ValueError):
        return None


# ── animation helpers ───────────────────────────────────────────────────────
def styled(title: str, body: str) -> list[str]:
    head = deco(title.upper(), "bold")
    return [f"{deco(title.upper(), st)}\n\n{body}" for st in CYCLE] + [f"{head}\n\n{body}"]


async def flash(msg: Message, lines: list[str], kb=None,
                parse=enums.ParseMode.HTML):
    for i, t in enumerate(lines[:-1]):
        try:
            await msg.edit_text(t + "\n" + SPIN[i % 4], parse_mode=parse, reply_markup=kb)
        except MessageNotModified:
            pass
        except Exception:
            break
        await asyncio.sleep(0.22)
    try:
        await msg.edit_text(lines[-1], parse_mode=parse, reply_markup=kb)
    except Exception:
        pass


async def spin_until(msg: Message, title: str, work, back_kb=None,
                     parse=enums.ParseMode.HTML):
    """Spinner while `work()` runs, then render its (body, kb) result."""
    async def ticker():
        i = 0
        while True:
            try:
                await msg.edit_text(f"{deco(title.upper(), 'bold')}\n\n"
                                    f"{SPIN[i % 4]} <i>working…</i>", parse_mode=parse)
            except Exception:
                pass
            i += 1
            await asyncio.sleep(0.35)

    task = asyncio.create_task(ticker())
    try:
        body, kb = await work()
    except Exception as e:
        body, kb = f"{pe(4,'⚠️')} {html.escape(str(e))}", back_kb
    finally:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
    await flash(msg, styled(title, body), kb)


# ── coloured buttons (native) ───────────────────────────────────────────────
HAS_STYLE = False
try:
    InlineKeyboardButton(text="t", callback_data="c", style="success")
    HAS_STYLE = True
except TypeError:
    pass


def btn(text: str, data: str, style: str | None = None) -> InlineKeyboardButton:
    if HAS_STYLE and style:
        return InlineKeyboardButton(text=text, callback_data=data, style=style)
    return InlineKeyboardButton(text=text, callback_data=data)


def ubtn(text: str, url: str, style: str | None = None) -> InlineKeyboardButton:
    if HAS_STYLE and style:
        return InlineKeyboardButton(text=text, url=url, style=style)
    return InlineKeyboardButton(text=text, url=url)


# ── database ────────────────────────────────────────────────────────────────
def db() -> sqlite3.Connection:
    c = sqlite3.connect(DB, timeout=30)
    c.row_factory = sqlite3.Row
    try:
        c.execute("PRAGMA journal_mode=WAL")
        c.execute("PRAGMA busy_timeout=30000")
    except sqlite3.Error:
        pass
    return c


def q(sql: str, args=()):
    c = db()
    try:
        return [dict(r) for r in c.execute(sql, args).fetchall()]
    finally:
        c.close()


def x(sql: str, args=()):
    c = db()
    try:
        cur = c.execute(sql, args)
        c.commit()
        return cur.lastrowid
    finally:
        c.close()


def xr(sql: str, args=()) -> int:
    """Like x(), but returns affected rows so a transition can be claimed once."""
    c = db()
    try:
        cur = c.execute(sql, args)
        c.commit()
        return cur.rowcount
    finally:
        c.close()


def get(k: str, d: str = "") -> str:
    r = q("SELECT v FROM settings WHERE k=?", (k,))
    return r[0]["v"] if r else d


def setk(k: str, v: str):
    x("INSERT INTO settings(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", (k, v))


def init_db():
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY, v TEXT);
        CREATE TABLE IF NOT EXISTS users(uid INTEGER PRIMARY KEY, name TEXT, balance REAL DEFAULT 0,
            spent REAL DEFAULT 0, ref_by INTEGER, api_key TEXT, joined TEXT);
        CREATE TABLE IF NOT EXISTS sellers(uid INTEGER PRIMARY KEY, name TEXT, username TEXT, qr TEXT,
            earned REAL DEFAULT 0, active INTEGER DEFAULT 1, joined TEXT);
        CREATE TABLE IF NOT EXISTS accounts(id INTEGER PRIMARY KEY AUTOINCREMENT, seller_uid INTEGER,
            api_id INTEGER, api_hash TEXT, phone TEXT, price INTEGER, country TEXT, dc INTEGER,
            limited INTEGER DEFAULT 0, limit_reason TEXT, twofa TEXT, session TEXT,
            status TEXT DEFAULT 'draft', created TEXT);
        CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY AUTOINCREMENT, uid INTEGER,
            name TEXT, acc_id INTEGER, seller_uid INTEGER, ss TEXT, utr TEXT,
            status TEXT DEFAULT 'pay', created TEXT, updated TEXT);
        CREATE TABLE IF NOT EXISTS wishlist(uid INTEGER, acc_id INTEGER, UNIQUE(uid, acc_id));
        CREATE TABLE IF NOT EXISTS deposits(id INTEGER PRIMARY KEY AUTOINCREMENT, uid INTEGER,
            ss TEXT, amount REAL, status TEXT DEFAULT 'pending', created TEXT);
        CREATE TABLE IF NOT EXISTS withdrawals(id INTEGER PRIMARY KEY AUTOINCREMENT, uid INTEGER,
            amount REAL, method TEXT, status TEXT DEFAULT 'pending', created TEXT);
        """)
        for k, v in (("gc", ""), ("support", "@support"), ("fc", ""), ("fclink", ""),
                     ("sfc", ""), ("sfclink", ""), ("dep_qr", ""), ("cur", "$"), ("ref", "5"),
                     ("countries", "India, Bangladesh, Pakistan, Nepal, Indonesia"),
                     ("rules",
                      "1. Pay first, then send the screenshot.\n"
                      "2. Login codes stay valid for about 5 minutes.\n"
                      "3. No refunds once the code is delivered.\n"
                      "4. Limited accounts are sold in their own section.\n"
                      "5. Anything broken? Ping support before leaving feedback.")):
            c.execute("INSERT OR IGNORE INTO settings(k,v) VALUES(?,?)", (k, v))


SCHEMA = {
    "users": {"name": "TEXT", "balance": "REAL DEFAULT 0", "spent": "REAL DEFAULT 0",
              "ref_by": "INTEGER", "api_key": "TEXT", "joined": "TEXT"},
    "sellers": {"name": "TEXT", "username": "TEXT", "qr": "TEXT", "earned": "REAL DEFAULT 0",
                "active": "INTEGER DEFAULT 1", "joined": "TEXT"},
    "accounts": {"seller_uid": "INTEGER", "api_id": "INTEGER", "api_hash": "TEXT",
                 "phone": "TEXT", "price": "INTEGER DEFAULT 0", "country": "TEXT",
                 "dc": "INTEGER", "limited": "INTEGER DEFAULT 0", "limit_reason": "TEXT",
                 "twofa": "TEXT", "session": "TEXT",
                 "status": "TEXT DEFAULT 'draft'", "created": "TEXT"},
    "orders": {"uid": "INTEGER", "name": "TEXT", "acc_id": "INTEGER", "seller_uid": "INTEGER",
               "ss": "TEXT", "utr": "TEXT", "status": "TEXT DEFAULT 'pay'",
               "created": "TEXT", "updated": "TEXT"},
    "deposits": {"uid": "INTEGER", "ss": "TEXT", "amount": "REAL DEFAULT 0",
                 "status": "TEXT DEFAULT 'pending'", "created": "TEXT"},
    "withdrawals": {"uid": "INTEGER", "amount": "REAL DEFAULT 0", "method": "TEXT",
                    "status": "TEXT DEFAULT 'pending'", "created": "TEXT"},
}


def ensure_schema():
    c = db()
    try:
        for table, need in SCHEMA.items():
            have = {r["name"] for r in c.execute(f"PRAGMA table_info({table})")}
            if not have:
                continue
            for col, ddl in need.items():
                if col not in have:
                    c.execute(f"ALTER TABLE {table} ADD COLUMN {col} {ddl}")
        c.commit()
    finally:
        c.close()


def user(uid: int):
    r = q("SELECT * FROM users WHERE uid=?", (uid,))
    return r[0] if r else None


def ensure_user(uid: int, name: str = ""):
    if not user(uid):
        x("INSERT OR IGNORE INTO users(uid,name,joined) VALUES(?,?,?)",
          (uid, name, datetime.now().isoformat()))
    return user(uid)


def seller(uid: int):
    r = q("SELECT * FROM sellers WHERE uid=?", (uid,))
    return r[0] if r else None


def is_seller(uid: int) -> bool:
    return bool(q("SELECT 1 FROM sellers WHERE uid=? AND active=1", (uid,)))


def acc(aid: int):
    r = q("SELECT * FROM accounts WHERE id=?", (aid,))
    return r[0] if r else None


def bal(uid: int) -> float:
    u = user(uid)
    try:
        return float((u.get("balance") or 0) if u else 0)
    except (TypeError, ValueError):
        return 0.0


def rank(uid: int) -> str:
    u = user(uid)
    s = (u.get("spent") or 0) if u else 0
    for i, lim in enumerate((0, 50, 200, 500, 1500, 5000), start=1):
        if s < lim:
            return f"VIP{max(1, i - 1)}"
    return "VIP6"


def money(v) -> str:
    try:
        v = float(v or 0)
    except (TypeError, ValueError):
        v = 0.0
    return f"{get('cur','$')}{v:.2f}"


STATUS = {"pay": "🟠 awaiting payment", "review": "🔵 under review",
          "needcode": "🔵 manual code", "done": "🟢 delivered", "rejected": "🔴 rejected"}


# ── telethon account helpers ────────────────────────────────────────────────
def tg(api_id: int, api_hash: str, session: str = "") -> TelegramClient:
    return TelegramClient(
        StringSession(session or ""), int(api_id), api_hash,
        device_model="Samsung SM-G998B", system_version="SDK 33",
        app_version="10.2.0", lang_code="en", system_lang_code="en-US",
    )


def save_session(cl: TelegramClient) -> str:
    try:
        return StringSession.save(cl.session)
    except Exception:
        return ""


async def drop(cl) -> None:
    if cl is None:
        return
    try:
        await cl.disconnect()
    except Exception:
        pass


async def send_code(cl: TelegramClient, phone: str):
    for _ in range(3):
        try:
            return await cl.send_code_request(phone)
        except FloodWaitError as e:
            await asyncio.sleep(min(e.seconds + 2, 120))
    raise RuntimeError("flood wait")


async def set_twofa(cl: TelegramClient, old: str | None = None) -> str | None:
    new = str(random.randint(100000, 999999))
    try:
        if old:
            await cl.edit_2fa(current_password=old, new_password=new)
        else:
            await cl.edit_2fa(new_password=new)
        return new
    except Exception:
        return None


def reasons(me) -> list[str]:
    out = []
    for r in (getattr(me, "restriction_reason", None) or []):
        platform = getattr(r, "platform", "") or ""
        reason = getattr(r, "reason", "") or ""
        out.append(f"{platform}:{reason}" if platform else reason)
    if getattr(me, "restricted", False):
        out.append("restricted")
    if getattr(me, "scam", False):
        out.append("scam")
    return out


async def probe(cl: TelegramClient) -> tuple[int, str]:
    try:
        me = await cl.get_me()
    except Exception:
        return 0, ""
    if not me:
        return 0, ""
    r = reasons(me)
    return (1 if r else 0), ", ".join(r)[:200]


async def probe_account(a) -> tuple[int, str]:
    sess = a.get("session")
    if not sess:
        return int(a.get("limited") or 0), (a.get("limit_reason") or "")
    cl = tg(a["api_id"], a["api_hash"], sess)
    try:
        await cl.connect()
        return await probe(cl)
    except Exception:
        return int(a.get("limited") or 0), (a.get("limit_reason") or "")
    finally:
        await drop(cl)


async def grab_code(api_id: int, api_hash: str, phone: str, session: str):
    """Trigger a fresh login code, then read it from the account's Saved Messages."""
    if not session:
        return None
    cl = tg(api_id, api_hash, session)
    try:
        await cl.connect()
        try:
            await send_code(cl, phone)
        except Exception:
            pass
        for _ in range(7):
            await asyncio.sleep(2.5)
            try:
                msgs = await cl.get_messages(777000, limit=5)
            except Exception:
                continue
            for m in msgs:
                mm = re.search(r"\b(\d{5,6})\b", m.message or "")
                if mm:
                    return mm.group(1)
    except Exception:
        return None
    finally:
        await drop(cl)
    return None


# ── seller directory ────────────────────────────────────────────────────────
def top_sellers(limit: int = 20):
    return q(
        "SELECT s.uid, s.name, s.username, s.earned,"
        " (SELECT COUNT(*) FROM orders o WHERE o.seller_uid=s.uid AND o.status='done') AS sold,"
        " (SELECT COUNT(*) FROM accounts a WHERE a.seller_uid=s.uid"
        "  AND a.status IN ('available','limited')) AS stock"
        " FROM sellers s WHERE s.active=1"
        " ORDER BY sold DESC, s.earned DESC LIMIT ?", (limit,))


def seller_handle(s) -> str:
    if not s:
        return "-"
    if s.get("username"):
        return f"@{s['username']}"
    return str(s["uid"])


def find_seller(key: str):
    key = (key or "").strip().lstrip("@")
    if not key:
        return None
    if key.isdigit():
        r = q("SELECT * FROM sellers WHERE uid=? AND active=1", (int(key),))
    else:
        r = q("SELECT * FROM sellers WHERE LOWER(username)=? AND active=1", (key.lower(),))
    return r[0] if r else None


def settings_view() -> str:
    def mark(v):
        return f"<code>{html.escape(v)}</code>" if v else "<i>not set</i>"
    return (f"{pe(11,'📣')} Sales channel: {mark(get('gc'))}\n"
            f"{pe(10,'🚪')} Force join: {mark(get('fc'))}\n"
            f"{pe(2,'🛒')} Seller join: {mark(get('sfc'))}\n"
            f"{pe(3,'💬')} Support: {mark(get('support'))}\n"
            f"{pe(7,'💳')} Deposit QR: {mark('set' if get('dep_qr') else '')}\n"
            f"{pe(1,'💱')} Currency: <code>{html.escape(get('cur','$'))}</code>\n"
            f"{pe(5,'📈')} Referral: <code>{html.escape(get('ref','5'))}%</code>\n"
            f"{pe(6,'🌍')} Countries: {mark(get('countries'))}")


# ── menus ───────────────────────────────────────────────────────────────────
def header(u) -> str:
    return (f"{pe(8,'👤')} <b>Hey {html.escape((u.get('name') if u else '') or 'user')}</b> "
            f"<code>(~{rank(u['uid'])})</code>\n"
            f"{pe(9,'🆔')} <code>{u['uid']}</code>\n"
            f"{pe(7,'💵')} Balance: <b>{money(u.get('balance'))}</b>\n"
            f"{pe(6,'👑')} Rank: <b>{rank(u['uid'])}</b>\n"
            f"━━━━━━━━━━━━━━\n"
            f"{pe(11,'📌')} <i>Tap an option to continue</i>")


def welcome(u) -> str:
    return (f"<i>Telegram numbers, codes and sessions — one tap away.</i>\n"
            f"━━━━━━━━━━━━━━\n"
            f"{pe(1,'💎')} <b>Why buy here</b>\n"
            f"{pe(0,'✅')} Codes delivered automatically, no waiting on a human\n"
            f"{pe(10,'🛡')} Balance is only spent when you press pay\n"
            f"{pe(3,'📱')} Filter by country, by seller, or by number\n"
            f"{pe(7,'💵')} Top up once, buy whenever\n"
            f"{pe(5,'🎁')} Referral bonus on every purchase you bring\n"
            f"━━━━━━━━━━━━━━\n"
            f"{pe(2,'🚀')} <b>Selling?</b> <i>Add numbers, set a price, get paid.</i>\n"
            f"━━━━━━━━━━━━━━\n"
            f"{header(u)}")


def main_menu(uid: int) -> InlineKeyboardMarkup:
    rows = [
        [btn("📦 Buy Accounts", "buy", "success"), btn("📥 Sell Accounts", "sell", "primary")],
        [btn("💳 Top Up", "topup"), btn("🏦 Withdrawal", "withdraw")],
        [btn("👑 Profile", "profile"), btn("🤝 Referrals", "refs")],
        [btn("🔑 API Key", "apikey"), btn("⭐ Wishlist", "wish")],
        [btn("📱 SMS Activations", "sms"), btn("🌍 Countries We Buy", "countries")],
        [btn("🔥 More", "more"), btn("📣 Sales Channel", "channel")],
    ]
    if uid == OWNER_ID:
        rows.append([btn("⚙️ Owner Panel", "op", "danger")])
    return InlineKeyboardMarkup(rows)


def back(cb: str = "home") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[btn("🔙 Back", cb)]])


def seller_menu(uid: int) -> InlineKeyboardMarkup:
    rows = [
        [btn("🟢 Pending Orders", "sp_orders", "success")],
        [btn("➕ Add Account", "sp_add", "primary"), btn("📦 My Stock", "sp_stock")],
        [btn("🖼 My QR", "sp_qr"), btn("🗑 Delete Account", "dellist", "danger")],
        [btn("🔄 Re-check Limits", "sp_check"), btn("📊 Earnings", "sp_stats")],
        [btn("🔙 Back", "home")],
    ]
    s = seller(uid)
    if not (s and s.get("qr")):
        rows.insert(0, [btn("⚠️ Set QR First", "sp_qr", "danger")])
    return InlineKeyboardMarkup(rows)


def owner_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [btn("📣 Sales Channel", "op_gc", "primary"), btn("💬 Support", "op_sup")],
        [btn("🚪 Force Join", "op_fc", "primary"), btn("🛒 Seller Join", "op_sfc", "primary")],
        [btn("💳 Deposit QR", "op_dep"), btn("💱 Currency", "op_cur")],
        [btn("📈 Referral %", "op_ref"), btn("🌍 Countries", "op_countries")],
        [btn("📜 Rules", "op_rules"), btn("🧾 Settings", "op_view")],
        [btn("💸 Deposits", "op_deps", "success"), btn("🏦 Withdrawals", "op_wds", "success")],
        [btn("📋 Orders", "op_orders"), btn("📊 Stats", "op_stats")],
        [btn("🧑‍💼 Sellers", "op_sellers"), btn("👤 Find User", "op_find")],
        [btn("📢 Broadcast", "op_bc"), btn("🔙 Back", "home")],
    ])


def review_kb(oid: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [btn("✅ Confirm", f"apr:{oid}", "success")],
        [btn("🔑 Send Code Manually", f"mcode:{oid}", "primary")],
        [btn("❌ Reject", f"rej:{oid}", "danger")],
    ])


def stock_groups(limited: bool = False):
    st = "limited" if limited else "available"
    rows = q("SELECT * FROM accounts WHERE status=? ORDER BY price ASC", (st,))
    groups: dict[str, list] = {}
    for r in rows:
        groups.setdefault(norm_country(r.get("country")), []).append(r)
    return sorted(groups.items(), key=lambda kv: (-len(kv[1]), kv[0]))


def acc_kb(rows, back_cb: str) -> InlineKeyboardMarkup:
    kb = []
    for r in rows[:20]:
        s = seller(r["seller_uid"])
        flag = "⚠️ " if r.get("limited") else "📱 "
        kb.append([btn(f"{flag}{r['phone']} — {money(r['price'])} — "
                       f"{(s.get('name') if s else '-')[:10]}",
                       f"acc:{r['id']}", "danger" if r.get("limited") else "success")])
    kb.append([btn("🔙 Back", back_cb)])
    return InlineKeyboardMarkup(kb)


async def joined(uid: int) -> bool:
    fc = get("fc")
    if not fc:
        return True
    try:
        await bot.get_chat_member(int(fc), uid)
        return True
    except UserNotParticipant:
        return False
    except Exception:
        return True


async def seller_joined(uid: int) -> bool:
    sc = get("sfc")
    if not sc:
        return True
    try:
        await bot.get_chat_member(int(sc), uid)
        return True
    except UserNotParticipant:
        return False
    except Exception:
        return True


def join_kb() -> InlineKeyboardMarkup:
    rows = []
    if get("fclink"):
        rows.append([ubtn("🚪 Join Channel", get("fclink"), "primary")])
    rows.append([btn("✅ Verify", "verify", "success")])
    return InlineKeyboardMarkup(rows)


def seller_join_kb() -> InlineKeyboardMarkup:
    rows = []
    if get("sfclink"):
        rows.append([ubtn("🚪 Join Sellers Channel", get("sfclink"), "primary")])
    rows.append([btn("✅ Verify", "sverify", "success")])
    return InlineKeyboardMarkup(rows)


# ── bot ─────────────────────────────────────────────────────────────────────
bot = Client("market_bot", bot_token=BOT_TOKEN, api_id=API_ID,
             api_hash=API_HASH, in_memory=True, workers=12)


@bot.on_message(filters.command("start") & filters.private)
async def cmd_start(_, m: Message):
    uid = m.from_user.id
    STATE.pop(uid, None)
    if not user(uid):
        ref = None
        if len(m.command) > 1 and m.command[1].isdigit():
            cand = int(m.command[1])
            if cand != uid:
                ref = cand
        x("INSERT OR IGNORE INTO users(uid,name,ref_by,joined) VALUES(?,?,?,?)",
          (uid, m.from_user.first_name or "", ref, datetime.now().isoformat()))
    else:
        x("UPDATE users SET name=? WHERE uid=?", (m.from_user.first_name or "", uid))

    u = ensure_user(uid, m.from_user.first_name or "")
    if is_seller(uid):
        x("UPDATE sellers SET username=?, name=? WHERE uid=?",
          (m.from_user.username or "", m.from_user.first_name or "", uid))

    if not await joined(uid):
        return await m.reply_text(
            f"{pe(10,'🛡')} <b>One step before the store</b>\n"
            f"<i>Join the channel, then tap verify.</i>",
            parse_mode=enums.ParseMode.HTML, reply_markup=join_kb())

    lines = styled("Account Market", welcome(u))
    msg = await m.reply_text(lines[0], parse_mode=enums.ParseMode.HTML,
                             reply_markup=main_menu(uid))
    await flash(msg, lines[1:], main_menu(uid))


@bot.on_message(filters.command("cancel") & filters.private)
async def cmd_cancel(_, m: Message):
    st = STATE.pop(m.from_user.id, None)
    await drop(st.get("cl") if st else None)
    ensure_user(m.from_user.id, m.from_user.first_name or "")
    await m.reply_text(f"{pe(4,'⚡')} Cancelled — nothing was charged.",
                       parse_mode=enums.ParseMode.HTML,
                       reply_markup=main_menu(m.from_user.id))


@bot.on_message(filters.command("id") & filters.private)
async def cmd_id(_, m: Message):
    gc = m.forward_from_chat.id if m.forward_from_chat else m.chat.id
    await m.reply_text(f"`{gc}`", parse_mode=enums.ParseMode.MARKDOWN)


@bot.on_message(filters.command("panel") & filters.private)
async def cmd_panel(_, m: Message):
    if is_seller(m.from_user.id):
        if not await seller_joined(m.from_user.id):
            return await m.reply_text(
                f"{pe(2,'🚀')} <b>Sellers channel required</b>\n"
                f"<i>Join, then verify to open your panel.</i>",
                parse_mode=enums.ParseMode.HTML, reply_markup=seller_join_kb())
        return await m.reply_text(f"{pe(1,'💎')} <b>Seller Panel</b>",
                                  parse_mode=enums.ParseMode.HTML,
                                  reply_markup=seller_menu(m.from_user.id))
    if m.from_user.id == OWNER_ID:
        await m.reply_text("Owner panel.", reply_markup=owner_menu())


# ── callbacks ───────────────────────────────────────────────────────────────
@bot.on_callback_query()
async def on_cb(_, cb: CallbackQuery):
    uid = cb.from_user.id
    d = cb.data or ""
    u = ensure_user(uid, cb.from_user.first_name or "")
    if is_seller(uid) and cb.from_user.username:
        x("UPDATE sellers SET username=? WHERE uid=?", (cb.from_user.username, uid))

    if d == "verify":
        if await joined(uid):
            await flash(cb.message, styled("Account Market", welcome(u)), main_menu(uid))
            return await cb.answer("Verified")
        return await cb.answer("Not joined yet.", show_alert=True)

    if d == "sverify":
        if not await seller_joined(uid):
            return await cb.answer("Join the sellers channel first.", show_alert=True)
        if not is_seller(uid):
            x("INSERT OR IGNORE INTO sellers(uid,name,username,joined) VALUES(?,?,?,?)",
              (uid, cb.from_user.first_name or "", cb.from_user.username or "",
               datetime.now().isoformat()))
        STATE.pop(uid, None)
        await flash(cb.message, styled(
            "Seller panel",
            f"{pe(2,'🚀')} <b>You are in.</b>\n\n"
            f"{pe(3,'🖼')} Upload your payment QR first\n"
            f"{pe(4,'➕')} Add numbers with one tap\n"
            f"{pe(0,'✅')} Confirm payments — the bot releases the code\n\n"
            f"<i>Limited numbers are flagged automatically and listed separately.</i>"),
            seller_menu(uid))
        return await cb.answer("Verified")

    if d == "home":
        STATE.pop(uid, None)
        await flash(cb.message, styled("Account Market", welcome(u)), main_menu(uid))
        return await cb.answer()

    if d == "channel":
        gc = get("gc")
        if not gc:
            return await cb.answer("Channel not set.", show_alert=True)
        try:
            chat = await bot.get_chat(int(gc))
            link = chat.invite_link or (f"https://t.me/{chat.username}" if chat.username else "")
        except Exception:
            link = ""
        if not link:
            return await cb.answer("No public link.", show_alert=True)
        await cb.message.reply_text(f"{pe(11,'📣')} {link}", reply_markup=back())
        return await cb.answer()

    if d == "more":
        await flash(cb.message, styled(
            "More",
            f"{pe(3,'💬')} Support: {get('support')}\n"
            f"{pe(11,'📣')} Channel: {'set' if get('gc') else 'not set'}\n\n"
            f"{pe(4,'📖')} <b>House rules</b>\n{html.escape(get('rules'))}\n\n"
            f"{pe(10,'🛡')} <i>Nothing is charged until you press pay, and the code "
            f"only leaves once the seller confirms.</i>"), back())
        return await cb.answer()

    if d == "countries":
        await flash(cb.message, styled(
            "Countries we buy",
            f"{html.escape(get('countries'))}\n\n"
            f"{pe(3,'📱')} <i>Stock is grouped by country in Buy Accounts.</i>"), back())
        return await cb.answer()

    if d == "sms":
        groups = stock_groups()
        if not groups:
            return await cb.answer("No numbers in stock.", show_alert=True)
        body = "\n".join(f"{pe(3,'📱')} {c} — <b>{len(v)}</b> ready" for c, v in groups)
        await flash(cb.message, styled("SMS activations",
                                       f"{body}\n\n{pe(4,'⚡')} <i>Pick a country to start.</i>"),
                    back("buy"))
        return await cb.answer()

    if d == "profile":
        done = q("SELECT COUNT(*) c FROM orders WHERE uid=? AND status='done'", (uid,))[0]["c"]
        refs = q("SELECT COUNT(*) c FROM users WHERE ref_by=?", (uid,))[0]["c"]
        await flash(cb.message, styled(
            "Profile",
            f"{pe(8,'👤')} <b>{html.escape(u.get('name') or '')}</b>\n"
            f"{pe(9,'🆔')} <code>{uid}</code>\n"
            f"{pe(7,'💵')} Balance: <b>{money(u.get('balance'))}</b>\n"
            f"{pe(6,'👑')} Rank: <b>{rank(uid)}</b>\n"
            f"{pe(5,'📦')} Purchases: <b>{done}</b>\n"
            f"{pe(1,'🤝')} Referrals: <b>{refs}</b>\n"
            f"{pe(2,'📈')} Spent: <b>{money(u.get('spent'))}</b>"), back())
        return await cb.answer()

    if d == "refs":
        link = f"https://t.me/{(await bot.get_me()).username}?start={uid}"
        cnt = q("SELECT COUNT(*) c FROM users WHERE ref_by=?", (uid,))[0]["c"]
        await flash(cb.message, styled(
            "Referrals",
            f"{pe(5,'🎁')} Invite link:\n<code>{link}</code>\n\n"
            f"{pe(8,'👥')} Joined: <b>{cnt}</b>\n"
            f"{pe(7,'💵')} Commission: <b>{get('ref')}%</b> of every purchase\n\n"
            f"<i>Bonus lands in your balance the moment a deal closes.</i>"), back())
        return await cb.answer()

    if d == "apikey":
        if not u.get("api_key"):
            key = "".join(random.choices(string.ascii_letters + string.digits, k=32))
            x("UPDATE users SET api_key=? WHERE uid=?", (key, uid))
            u = ensure_user(uid)
        await flash(cb.message, styled(
            "API key",
            f"{pe(9,'🔑')} <code>{u['api_key']}</code>\n\n"
            f"<i>Treat it like a password.</i>"), back())
        return await cb.answer()

    if d == "wish":
        rows = q("SELECT a.* FROM wishlist w JOIN accounts a ON a.id=w.acc_id"
                 " WHERE w.uid=? AND a.status IN ('available','limited')", (uid,))
        if not rows:
            return await cb.answer("Wishlist empty.", show_alert=True)
        kb = [[btn(f"#{r['id']} • {r['phone']} • {money(r['price'])}", f"acc:{r['id']}")]
              for r in rows]
        kb.append([btn("🔙 Back", "home")])
        await flash(cb.message, styled(
            "Wishlist", f"{pe(1,'⭐')} {len(rows)} number(s) saved for later."),
            InlineKeyboardMarkup(kb))
        return await cb.answer()

    if d == "topup":
        if not get("dep_qr"):
            return await cb.answer("Deposit QR not set.", show_alert=True)
        STATE[uid] = {"step": "dep_ss"}
        await cb.message.reply_photo(
            get("dep_qr"),
            caption=f"{pe(7,'💳')} <b>Top up</b>\n\n"
                    f"{pe(0,'1️⃣')} Pay any amount to the QR above\n"
                    f"{pe(3,'2️⃣')} Send the <b>screenshot</b> here\n"
                    f"{pe(4,'⚡')} <i>Credit lands after a quick review.</i>",
            parse_mode=enums.ParseMode.HTML)
        return await cb.answer()

    if d == "withdraw":
        s = seller(uid)
        if not s:
            return await cb.answer("Sellers only.", show_alert=True)
        if (s.get("earned") or 0) < 1:
            return await cb.answer("Minimum 1.00 to withdraw.", show_alert=True)
        STATE[uid] = {"step": "wd_amt"}
        await flash(cb.message, styled(
            "Withdrawal",
            f"{pe(7,'💵')} Available: <b>{money(s.get('earned'))}</b>\n\n"
            f"<i>Send the amount you want out.</i>"), back())
        return await cb.answer()

    if d == "sell":
        if not is_seller(uid):
            if not await seller_joined(uid):
                STATE[uid] = {"step": "sjoin"}
                await flash(cb.message, styled(
                    "Become a seller",
                    f"{pe(2,'🚀')} <b>Sellers channel required</b>\n"
                    f"{pe(3,'📱')} Add numbers, set prices, get paid on every sale\n"
                    f"{pe(1,'💎')} Withdrawals from 1.00, straight from your balance\n\n"
                    f"<i>Join the sellers channel, then tap verify.</i>"),
                    seller_join_kb())
                return await cb.answer()
            x("INSERT OR IGNORE INTO sellers(uid,name,username,joined) VALUES(?,?,?,?)",
              (uid, cb.from_user.first_name or "", cb.from_user.username or "",
               datetime.now().isoformat()))
            await flash(cb.message, styled(
                "Seller panel",
                f"{pe(2,'🚀')} <b>You are in.</b>\n\n"
                f"{pe(3,'🖼')} Upload your payment QR first\n"
                f"{pe(4,'➕')} Add numbers with one tap\n"
                f"{pe(0,'✅')} Confirm payments — the bot releases the code\n\n"
                f"<i>Limited numbers are flagged automatically and listed separately.</i>"),
                seller_menu(uid))
            return await cb.answer("Welcome seller")
        await flash(cb.message, styled(
            "Seller panel",
            f"{pe(1,'💎')} <i>Stock, orders and payouts in one place.</i>"),
            seller_menu(uid))
        return await cb.answer()

    # ── buying ──
    if d == "buy":
        groups = stock_groups()
        lim = q("SELECT COUNT(*) c FROM accounts WHERE status='limited'")[0]["c"]
        if not groups and not lim:
            return await cb.answer("Out of stock.", show_alert=True)
        kb = [[btn(f"🌍 {c} • {len(v)}", f"bc:{c}", "success")] for c, v in groups]
        if lim:
            kb.append([btn(f"⚠️ Limited numbers • {lim}", "bcl", "danger")])
        kb.append([btn("🏆 Top Sellers", "tops", "primary"), btn("🔎 Search Seller", "ssearch")])
        kb.append([btn("🔎 Search by Number", "find")])
        kb.append([btn("🔙 Back", "home")])
        total = sum(len(v) for _, v in groups) + lim
        await flash(cb.message, styled(
            "Buy accounts",
            f"{pe(3,'🌍')} Pick a country, open a top seller, or search a number.\n"
            f"{pe(1,'💎')} <i>{total - lim} clean · {lim} limited in stock</i>\n"
            f"{pe(10,'🛡')} <i>Nothing is charged until you press pay.</i>"),
            InlineKeyboardMarkup(kb))
        return await cb.answer()

    if d == "tops":
        rows = top_sellers()
        if not rows:
            return await cb.answer("No sellers yet.", show_alert=True)
        kb = []
        for i, r in enumerate(rows, 1):
            kb.append([btn(f"#{i} {(r.get('name') or 'seller')[:12]} · "
                           f"{seller_handle(r)} · {r['sold']} sold",
                           f"tsel:{r['uid']}", "success")])
        kb.append([btn("🔎 Search Seller", "ssearch", "primary")])
        kb.append([btn("🔙 Back", "buy")])
        await flash(cb.message, styled(
            "Top sellers",
            f"{pe(6,'🏆')} Ranked by completed sales.\n"
            f"<i>Tap a name to open their stock.</i>"),
            InlineKeyboardMarkup(kb))
        return await cb.answer()

    if d.startswith("tsel:"):
        sid = cid(d)
        if not sid:
            return await cb.answer("Bad link.", show_alert=True)
        s = seller(sid)
        if not s:
            return await cb.answer("Seller gone.", show_alert=True)
        rows = q("SELECT * FROM accounts WHERE seller_uid=? AND status IN ('available','limited')"
                 " ORDER BY price ASC", (sid,))
        if not rows:
            return await cb.answer("That seller has no stock.", show_alert=True)
        await flash(cb.message, styled(
            f"{s.get('name') or 'seller'}",
            f"{pe(8,'👤')} {seller_handle(s)}\n"
            f"{pe(9,'🆔')} <code>{sid}</code>\n\n"
            f"{pe(3,'📱')} {len(rows)} number(s) — tap to buy."),
            acc_kb(rows, "tops"))
        return await cb.answer()

    if d == "ssearch":
        STATE[uid] = {"step": "ssrch"}
        await flash(cb.message, styled(
            "Search seller",
            f"{pe(8,'👤')} Send the seller's @username or numeric id.\n"
            f"<i>Only verified sellers are returned.</i>"), back("buy"))
        return await cb.answer()

    if d == "bcl":
        rows = q("SELECT * FROM accounts WHERE status='limited' ORDER BY price ASC")
        if not rows:
            return await cb.answer("No limited numbers.", show_alert=True)
        await flash(cb.message, styled(
            "Limited numbers",
            f"{pe(4,'⚠️')} Telegram spam-limited these.\n"
            f"{pe(0,'✅')} Login still works\n"
            f"{pe(3,'📱')} First messages to strangers may be slow\n\n"
            f"<i>Cheaper for a reason — tap to buy.</i>"), acc_kb(rows, "buy"))
        return await cb.answer()

    if d.startswith("bc:"):
        country = d[3:] or "Other"
        rows = [r for r in q("SELECT * FROM accounts WHERE status='available' ORDER BY price ASC")
                if norm_country(r.get("country")) == country]
        if not rows:
            return await cb.answer("Sold out.", show_alert=True)
        await flash(cb.message, styled(country, f"{pe(3,'📱')} {len(rows)} number(s) — tap to buy."),
                    acc_kb(rows, "buy"))
        return await cb.answer()

    if d == "find":
        STATE[uid] = {"step": "find"}
        await flash(cb.message, styled(
            "Search by number",
            f"{pe(3,'📱')} Send at least 4 digits — country code first, spaces optional."),
            back("buy"))
        return await cb.answer()

    if d.startswith("acc:"):
        aid = cid(d)
        a = acc(aid) if aid else None
        if not a or a["status"] not in ("available", "limited"):
            return await cb.answer("Already taken.", show_alert=True)
        s = seller(a["seller_uid"])
        if not s or not s.get("qr"):
            return await cb.answer("Seller QR missing.", show_alert=True)
        if xr("UPDATE accounts SET status='locked' WHERE id=? AND status IN ('available','limited')",
              (aid,)) == 0:
            return await cb.answer("Already taken.", show_alert=True)
        oid = x("INSERT INTO orders(uid,name,acc_id,seller_uid,status,created,updated)"
                " VALUES(?,?,?,?,'pay',?,?)",
                (uid, cb.from_user.first_name or "", aid, a["seller_uid"],
                 datetime.now().isoformat(), datetime.now().isoformat()))
        kb = [[btn("⭐ Wishlist", f"wl:{aid}")], [btn("🔙 Menu", "home")]]
        warn = (f"\n{pe(4,'⚠️')} <b>Limited account</b> — first messages may be slow.\n"
                if a.get("limited") else "")
        await cb.message.reply_photo(
            s["qr"],
            caption=(f"{pe(7,'💳')} <b>Order #{oid}</b>\n\n"
                     f"{pe(3,'📱')} <code>{a['phone']}</code>\n"
                     f"🌍 {html.escape(norm_country(a.get('country')))}\n"
                     f"{pe(7,'💵')} Amount: <b>{money(a['price'])}</b>\n"
                     f"{pe(8,'👤')} Seller: {html.escape(s.get('name') or '')} · {seller_handle(s)}\n"
                     f"{warn}\n"
                     f"{pe(0,'1️⃣')} Pay the exact amount\n"
                     f"{pe(3,'2️⃣')} Send the <b>screenshot</b> here\n"
                     f"{pe(4,'⚡')} <i>Code arrives once the seller confirms.</i>"),
            parse_mode=enums.ParseMode.HTML, reply_markup=InlineKeyboardMarkup(kb))
        if bal(uid) >= (a.get("price") or 0):
            STATE[uid] = {"step": "choose_pay", "oid": oid}
            await cb.message.reply_text(
                f"{pe(5,'💰')} Balance: <b>{money(bal(uid))}</b> — enough to skip the wait.",
                parse_mode=enums.ParseMode.HTML,
                reply_markup=InlineKeyboardMarkup([[
                    btn("⚡ Pay with Balance", f"balpay:{oid}", "success")]]))
        else:
            STATE[uid] = {"step": "ss", "oid": oid}
        return await cb.answer()

    if d.startswith("wl:"):
        aid = cid(d)
        if not aid:
            return await cb.answer("Bad link.", show_alert=True)
        if q("SELECT 1 FROM wishlist WHERE uid=? AND acc_id=?", (uid, aid)):
            x("DELETE FROM wishlist WHERE uid=? AND acc_id=?", (uid, aid))
            return await cb.answer("Removed from wishlist")
        x("INSERT OR IGNORE INTO wishlist(uid,acc_id) VALUES(?,?)", (uid, aid))
        return await cb.answer("Added to wishlist")

    if d.startswith("balpay:"):
        oid = cid(d)
        o = q("SELECT * FROM orders WHERE id=? AND uid=?", (oid, uid)) if oid else []
        if not o or o[0]["status"] != "pay":
            return await cb.answer("Invalid order.", show_alert=True)
        a = acc(o[0]["acc_id"])
        if not a:
            return await cb.answer("Account gone.", show_alert=True)
        price = a.get("price") or 0
        if bal(uid) < price:
            return await cb.answer("Balance too low.", show_alert=True)
        if xr("UPDATE orders SET status='review', utr='BALANCE', updated=?"
              " WHERE id=? AND status='pay'", (datetime.now().isoformat(), oid)) == 0:
            return await cb.answer("Already paid.", show_alert=True)
        x("UPDATE users SET balance=balance-?, spent=spent+? WHERE uid=?", (price, price, uid))
        STATE.pop(uid, None)
        await cb.message.edit_reply_markup(back())
        await cb.message.reply_text(
            f"{pe(4,'⚡')} <b>Paid with balance</b> — {money(price)} deducted.\n"
            f"{pe(7,'💵')} Balance now: <b>{money(bal(uid))}</b>\n"
            f"{pe(3,'📩')} Sending your number and OTP now…",
            parse_mode=enums.ParseMode.HTML)
        await do_confirm(oid)
        return await cb.answer()

    if d == "myorders":
        rows = q("SELECT * FROM orders WHERE uid=? ORDER BY id DESC LIMIT 10", (uid,))
        if not rows:
            return await cb.answer("No orders.", show_alert=True)
        body = "\n".join(f"#{r['id']} — {STATUS.get(r['status'], r['status'])}" for r in rows)
        await flash(cb.message, styled("Your orders", body), back())
        return await cb.answer()

    # ── order review (seller only) ──
    if d.startswith(("apr:", "rej:", "mcode:")):
        oid = cid(d)
        o = q("SELECT * FROM orders WHERE id=?", (oid,)) if oid else []
        if not o:
            return await cb.answer("Gone.", show_alert=True)
        o = o[0]
        if uid not in (o["seller_uid"], OWNER_ID):
            return await cb.answer("Not your order.", show_alert=True)
        if d.startswith("apr"):
            await cb.answer("Confirming...")
            await do_confirm(oid)
            return
        if d.startswith("mcode"):
            STATE[uid] = {"step": "mcode", "oid": oid}
            await cb.message.reply_text(
                f"{pe(9,'🔑')} Send the login code for #{oid} (digits only).",
                parse_mode=enums.ParseMode.HTML)
            return await cb.answer()
        if o["status"] == "done":
            return await cb.answer("Already delivered.", show_alert=True)
        x("UPDATE orders SET status='rejected', updated=? WHERE id=?",
          (datetime.now().isoformat(), oid))
        x("UPDATE accounts SET status=CASE WHEN limited=1 THEN 'limited' ELSE 'available' END"
          " WHERE id=?", (o["acc_id"],))
        try:
            await bot.send_message(o["uid"], f"❌ Order #{oid} rejected. Support: {get('support')}")
        except Exception:
            pass
        await cb.message.edit_reply_markup(InlineKeyboardMarkup(
            [[btn("♻️ Approve anyway", f"apr:{oid}", "success")]]))
        return await cb.answer("Rejected")

    if d.startswith("depok:") or d.startswith("depno:"):
        if uid != OWNER_ID:
            return await cb.answer("Owner only.", show_alert=True)
        did = cid(d)
        dep = q("SELECT * FROM deposits WHERE id=?", (did,)) if did else []
        if not dep:
            return await cb.answer("Gone.", show_alert=True)
        dep = dep[0]
        if d.startswith("depok"):
            if xr("UPDATE deposits SET status='ok' WHERE id=? AND status='pending'", (did,)) == 0:
                return await cb.answer("Already handled.", show_alert=True)
            x("UPDATE users SET balance=balance+? WHERE uid=?", (dep["amount"], dep["uid"]))
            try:
                await bot.send_message(dep["uid"],
                                       f"{pe(0,'✅')} Deposit {money(dep['amount'])} credited.",
                                       parse_mode=enums.ParseMode.HTML)
            except Exception:
                pass
        else:
            if xr("UPDATE deposits SET status='no' WHERE id=? AND status='pending'", (did,)) == 0:
                return await cb.answer("Already handled.", show_alert=True)
        await cb.message.edit_reply_markup(InlineKeyboardMarkup(
            [[btn("✅ Credited" if d.startswith("depok") else "❌ Declined", "noop")]]))
        return await cb.answer("Done")

    if d.startswith("wdok:") or d.startswith("wdno:"):
        if uid != OWNER_ID:
            return await cb.answer("Owner only.", show_alert=True)
        wid = cid(d)
        w = q("SELECT * FROM withdrawals WHERE id=?", (wid,)) if wid else []
        if not w:
            return await cb.answer("Gone.", show_alert=True)
        w = w[0]
        if d.startswith("wdok"):
            if xr("UPDATE withdrawals SET status='ok' WHERE id=? AND status='pending'", (wid,)) == 0:
                return await cb.answer("Already handled.", show_alert=True)
            x("UPDATE sellers SET earned=earned-? WHERE uid=?", (w["amount"], w["uid"]))
            msg = f"{pe(0,'✅')} Withdrawal {money(w['amount'])} paid."
        else:
            if xr("UPDATE withdrawals SET status='no' WHERE id=? AND status='pending'", (wid,)) == 0:
                return await cb.answer("Already handled.", show_alert=True)
            msg = f"❌ Withdrawal {money(w['amount'])} declined."
        try:
            await bot.send_message(w["uid"], msg, parse_mode=enums.ParseMode.HTML)
        except Exception:
            pass
        await cb.message.edit_reply_markup(InlineKeyboardMarkup([[btn("Handled", "noop")]]))
        return await cb.answer("Done")

    if d == "noop":
        return await cb.answer()

    # ── seller: add method / country / suggested price ──
    if d in ("sa_phone", "sa_api", "sco") or d.startswith(("sc:", "use_price:")):
        if not is_seller(uid):
            return await cb.answer("Sellers only.", show_alert=True)
        st = STATE.get(uid)
        if not st:
            return await cb.answer("Start again from Add Account.", show_alert=True)

        if d == "sa_phone":
            st.update(api_id=API_ID, api_hash=API_HASH, step="s_phone", own_api=False)
            STATE[uid] = st
            await cb.message.edit_text(
                f"{pe(3,'📱')} <b>Step 1/3</b> · send the <b>phone number</b> with "
                f"country code:\n"
                f"{pe(4,'⚡')} <i>Using the store's API — nothing else needed.</i>",
                parse_mode=enums.ParseMode.HTML,
                reply_markup=ForceReply(placeholder="+919876543210"))
            return await cb.answer()
        if d == "sa_api":
            st["step"] = "s_api_id"
            STATE[uid] = st
            await cb.message.edit_text(
                f"{pe(9,'🆔')} <b>Step 1/4</b> · send the account's <b>API ID</b>:\n"
                f"{pe(10,'🛡')} <i>Your own API is safer for large batches.</i>",
                parse_mode=enums.ParseMode.HTML,
                reply_markup=ForceReply(placeholder="12345678"))
            return await cb.answer()

        if d.startswith("use_price:"):
            aid = cid(d) or st.get("aid")
            if not aid:
                return await cb.answer("Start again from Add Account.", show_alert=True)
            a = acc(aid)
            if not a:
                return await cb.answer("Account gone.", show_alert=True)
            if a["seller_uid"] != uid:
                return await cb.answer("Not yours.", show_alert=True)
            price = max(1, int(round((st.get("suggest") or 0.20) * 100)))
            status = "limited" if a.get("limited") else "available"
            x("UPDATE accounts SET price=?, status=? WHERE id=?", (price, status, aid))
            STATE.pop(uid, None)
            a = acc(aid)
            warn = (f"\n\n{pe(4,'⚠️')} <b>Listed under Limited</b> — spam-limited numbers "
                    f"sell in their own section." if a and a.get("limited") else "")
            await cb.message.edit_text(
                f"{pe(0,'✅')} <b>Account #{aid} is live</b>\n\n"
                f"{pe(3,'📱')} <code>{a['phone'] if a else '-'}</code>\n"
                f"🌍 {html.escape(norm_country(a.get('country') if a else None))}\n"
                f"{pe(7,'💵')} {money(a['price'] if a else 0)}{warn}",
                parse_mode=enums.ParseMode.HTML, reply_markup=seller_menu(uid))
            return await cb.answer("Listed")

        if st.get("step") not in ("s_country", "s_country_txt"):
            return await cb.answer("Start again from Add Account.", show_alert=True)
        if d == "sco":
            st["step"] = "s_country_txt"
            STATE[uid] = st
            await cb.message.edit_text(
                f"🌍 <b>{st['phone']}</b>\n\n{pe(3,'📱')} Send the country name:",
                parse_mode=enums.ParseMode.HTML, reply_markup=back("sell"))
            return await cb.answer()
        idx = cid(d)
        names = st.get("clist") or []
        if idx is None or idx >= len(names):
            return await cb.answer("Pick again.", show_alert=True)
        st["country"] = norm_country(names[idx])
        await cb.message.edit_text(
            f"🌍 <b>{html.escape(st['country'])}</b> · <code>{st['phone']}</code>\n"
            f"{pe(4,'⚡')} Requesting the code…",
            parse_mode=enums.ParseMode.HTML)
        await begin_login(cb.message, uid, st)
        return await cb.answer()

    # ── seller panel ──
    if d.startswith("sp"):
        if not is_seller(uid):
            return await cb.answer("Sellers only.", show_alert=True)
        if d == "sp":
            await flash(cb.message, styled(
                "Seller panel", f"{pe(1,'💎')} <i>Stock, orders and payouts in one place.</i>"),
                seller_menu(uid))
            return await cb.answer()
        if d == "sp_qr":
            STATE[uid] = {"step": "s_qr"}
            await cb.message.edit_text(
                f"{pe(3,'🖼')} Send your payment QR as a photo:\n"
                f"{pe(4,'⚡')} <i>Buyers pay this exact QR.</i>",
                parse_mode=enums.ParseMode.HTML, reply_markup=back("sell"))
            return await cb.answer()
        if d == "sp_add":
            s = seller(uid)
            if not (s and s.get("qr")):
                return await cb.answer("Set your QR first.", show_alert=True)
            STATE[uid] = {"step": "s_method"}
            await cb.message.edit_text(
                f"{pe(4,'➕')} <b>Add account</b>\n\n"
                f"{pe(3,'📱')} Send only the number and use the store's API\n"
                f"{pe(9,'🔑')} Or bring your own API ID and hash\n\n"
                f"{pe(10,'🛡')} <i>Own API is safer for batches.</i>",
                parse_mode=enums.ParseMode.HTML,
                reply_markup=InlineKeyboardMarkup([
                    [btn("📱 Just the number", "sa_phone", "success")],
                    [btn("🔑 API ID + HASH", "sa_api", "primary")],
                    [btn("🔙 Back", "sell")]]))
            return await cb.answer()
        if d == "sp_stock":
            rows = q("SELECT * FROM accounts WHERE seller_uid=? ORDER BY id DESC LIMIT 15", (uid,))
            if not rows:
                return await cb.answer("No accounts.", show_alert=True)
            body = "\n".join(
                f"#{r['id']} • {r['phone']} • {html.escape(norm_country(r.get('country')))}"
                f" • {money(r['price'])} • {'⚠️ limited' if r.get('limited') else r['status']}"
                for r in rows)
            await flash(cb.message, styled("Your stock", f"{pe(5,'📦')} {body}"), back("sell"))
            return await cb.answer()
        if d == "sp_check":
            rows = q("SELECT * FROM accounts WHERE seller_uid=? AND status IN ('available','limited')"
                     " ORDER BY id DESC LIMIT 10", (uid,))
            if not rows:
                return await cb.answer("Nothing to check.", show_alert=True)
            await cb.answer("Checking...")
            note = await cb.message.reply_text(f"🔄 Re-checking {len(rows)} account(s)…")
            moved = 0
            for r in rows:
                lim, reason = await probe_account(r)
                if lim != int(r.get("limited") or 0):
                    moved += 1
                x("UPDATE accounts SET limited=?, limit_reason=?,"
                  " status=CASE WHEN ?=1 THEN 'limited' ELSE 'available' END WHERE id=?",
                  (lim, reason, lim, r["id"]))
                await asyncio.sleep(1.2)
            return await note.edit_text(
                f"{pe(0,'🔄')} Done. {moved} account(s) moved between clean and limited.",
                parse_mode=enums.ParseMode.HTML, reply_markup=seller_menu(uid))
        if d == "sp_stats":
            done = q("SELECT COUNT(*) c FROM orders WHERE seller_uid=? AND status='done'", (uid,))[0]["c"]
            await flash(cb.message, styled(
                "Earnings",
                f"{pe(5,'📊')} Sold: <b>{done}</b>\n"
                f"{pe(7,'💰')} Earned: <b>{money((seller(uid) or {}).get('earned'))}</b>"),
                back("sell"))
            return await cb.answer()
        if d == "sp_orders":
            rows = q("SELECT * FROM orders WHERE seller_uid=? AND status IN ('review','needcode')"
                     " ORDER BY id ASC LIMIT 15", (uid,))
            if not rows:
                return await cb.answer("Nothing pending.", show_alert=True)
            kb = [[btn(f"#{r['id']} {STATUS.get(r['status'], r['status'])}", f"ord:{r['id']}")]
                  for r in rows]
            kb.append([btn("🔙 Back", "sell")])
            await flash(cb.message, styled(
                "Pending orders", f"{pe(4,'⚡')} {len(rows)} waiting on you."),
                InlineKeyboardMarkup(kb))
            return await cb.answer()

    # ── seller: delete account ──
    if d == "dellist":
        if not is_seller(uid):
            return await cb.answer("Sellers only.", show_alert=True)
        rows = q("SELECT * FROM accounts WHERE seller_uid=?"
                 " AND status IN ('draft','available','limited') ORDER BY id DESC LIMIT 20", (uid,))
        if not rows:
            return await cb.answer("Nothing to delete.", show_alert=True)
        kb = [[btn(f"🗑 #{r['id']} • {r['phone']} • {money(r['price'])}",
                   f"del:{r['id']}", "danger")] for r in rows]
        kb.append([btn("🔙 Back", "sell")])
        await flash(cb.message, styled(
            "Delete account",
            f"{pe(1,'🗑')} {len(rows)} listing(s) can be removed.\n"
            f"<i>Locked or sold ones cannot.</i>"), InlineKeyboardMarkup(kb))
        return await cb.answer()

    if d.startswith("del:"):
        aid = cid(d)
        a = acc(aid) if aid else None
        if not a or a["seller_uid"] != uid:
            return await cb.answer("Not yours.", show_alert=True)
        if a["status"] not in ("draft", "available", "limited"):
            return await cb.answer("Locked or sold — cannot delete.", show_alert=True)
        await cb.message.reply_text(
            f"{pe(1,'🗑')} <b>Delete #{aid}?</b>\n\n"
            f"{pe(3,'📱')} <code>{a['phone']}</code>\n"
            f"🌍 {html.escape(norm_country(a.get('country')))}\n"
            f"{pe(7,'💵')} {money(a['price'])}",
            parse_mode=enums.ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([[
                btn("🗑 Delete", f"delyes:{aid}", "danger"),
                btn("🔙 Keep", "dellist")]]))
        return await cb.answer()

    if d.startswith("delyes:"):
        aid = cid(d)
        a = acc(aid) if aid else None
        if not a or a["seller_uid"] != uid:
            return await cb.answer("Not yours.", show_alert=True)
        if xr("DELETE FROM accounts WHERE id=?"
              " AND status IN ('draft','available','limited')", (aid,)) == 0:
            return await cb.answer("Locked or sold.", show_alert=True)
        x("DELETE FROM wishlist WHERE acc_id=?", (aid,))
        await cb.message.edit_text(f"{pe(0,'🗑')} Account #{aid} deleted.",
                                   parse_mode=enums.ParseMode.HTML,
                                   reply_markup=seller_menu(uid))
        return await cb.answer("Deleted")

    if d.startswith("ord:"):
        oid = cid(d)
        o = q("SELECT * FROM orders WHERE id=?", (oid,)) if oid else []
        if not o:
            return await cb.answer("Gone.", show_alert=True)
        o = o[0]
        if uid not in (o["seller_uid"], OWNER_ID):
            return await cb.answer("Not yours.", show_alert=True)
        a = acc(o["acc_id"])
        txt = (f"<b>Order #{oid}</b> — {STATUS.get(o['status'])}\n"
               f"Buyer: <code>{o['uid']}</code>\nAccount: <code>{a['phone'] if a else '-'}</code>\n"
               f"Country: {html.escape(norm_country(a.get('country') if a else None))}\n"
               f"Limit: {'⚠️ limited' if (a and a.get('limited')) else '✅ clean'}\n"
               f"Price: <b>{money(a['price'] if a else 0)}</b>\nUTR: <code>{o['utr'] or '-'}</code>")
        if o.get("ss"):
            await cb.message.reply_photo(o["ss"], caption=txt, parse_mode=enums.ParseMode.HTML,
                                         reply_markup=review_kb(oid))
        else:
            await cb.message.reply_text(txt, parse_mode=enums.ParseMode.HTML,
                                        reply_markup=review_kb(oid))
        return await cb.answer()

    # ── owner panel ──
    if not d.startswith(("op", "seller:", "stoggle:", "user:", "uadd:", "usub:")):
        return await cb.answer()
    if uid != OWNER_ID:
        return await cb.answer("Owner only.", show_alert=True)

    if d == "op":
        await flash(cb.message, styled(
            "Owner panel",
            f"{pe(6,'⚙️')} <i>Everything about the store, in one place.</i>"),
            owner_menu())
        return await cb.answer()

    for key, step, text in (
        ("op_gc", "o_gc", "Forward from the sales channel, or send `-100...`:"),
        ("op_fc", "o_fc", "Forward from the force-join channel, or send `-100...`:"),
        ("op_sfc", "o_sfc", "Forward from the **sellers** channel, or send `-100...`:"),
        ("op_sup", "o_sup", "Send the support username:"),
        ("op_dep", "o_dep", "Send the deposit QR as a photo:"),
        ("op_cur", "o_cur", "Send the currency symbol, e.g. `$` or `₹`:"),
        ("op_ref", "o_ref", "Send the referral percent, 0-50:"),
        ("op_countries", "o_countries", "Send the country list, comma separated:"),
        ("op_rules", "o_rules", "Send the new rules text:"),
        ("op_find", "o_find", "Send the numeric user id:"),
    ):
        if d == key:
            STATE[uid] = {"step": step}
            await cb.message.edit_text(text, parse_mode=enums.ParseMode.MARKDOWN,
                                       reply_markup=back("op"))
            return await cb.answer()

    if d == "op_view":
        await flash(cb.message, styled(
            "Settings", settings_view() +
            f"\n\n{pe(4,'⚡')} <i>Tap a field in the panel to change it.</i>"),
            InlineKeyboardMarkup([
                [btn("🚪 Clear force join", "op_fcclear", "danger"),
                 btn("🛒 Clear seller join", "op_sfcclear", "danger")],
                [btn("🔙 Back", "op")]]))
        return await cb.answer()

    if d == "op_fcclear":
        setk("fc", "")
        setk("fclink", "")
        await cb.message.edit_text(f"{pe(0,'✅')} Force join cleared.",
                                   parse_mode=enums.ParseMode.HTML, reply_markup=owner_menu())
        return await cb.answer("Cleared")

    if d == "op_sfcclear":
        setk("sfc", "")
        setk("sfclink", "")
        await cb.message.edit_text(f"{pe(0,'✅')} Seller force join cleared.",
                                   parse_mode=enums.ParseMode.HTML, reply_markup=owner_menu())
        return await cb.answer("Cleared")

    if d == "op_deps":
        rows = q("SELECT * FROM deposits WHERE status='pending'")
        if not rows:
            return await cb.answer("No pending deposits.", show_alert=True)
        for r in rows:
            if not r.get("ss"):
                continue
            await cb.message.reply_photo(
                r["ss"], caption=f"{pe(7,'💳')} Deposit #{r['id']} — <code>{r['uid']}</code> — "
                                 f"{money(r['amount'])}",
                parse_mode=enums.ParseMode.HTML,
                reply_markup=InlineKeyboardMarkup([[
                    btn("✅ Credit", f"depok:{r['id']}", "success"),
                    btn("❌ Decline", f"depno:{r['id']}", "danger")]]))
        return await cb.answer()

    if d == "op_wds":
        rows = q("SELECT * FROM withdrawals WHERE status='pending'")
        if not rows:
            return await cb.answer("No pending withdrawals.", show_alert=True)
        body = "\n".join(f"#{r['id']} — <code>{r['uid']}</code> — {money(r['amount'])} — {r['method']}"
                         for r in rows)
        kb = []
        for r in rows:
            kb.append([btn(f"✅ #{r['id']}", f"wdok:{r['id']}", "success"),
                       btn(f"❌ #{r['id']}", f"wdno:{r['id']}", "danger")])
        kb.append([btn("🔙 Back", "op")])
        await flash(cb.message, styled("Withdrawals", body), InlineKeyboardMarkup(kb))
        return await cb.answer()

    if d == "op_stats":
        await cb.answer()

        async def work():
            u_ = q("SELECT COUNT(*) c FROM users")[0]["c"]
            done = q("SELECT COUNT(*) c FROM orders WHERE status='done'")[0]["c"]
            stock = q("SELECT COUNT(*) c FROM accounts WHERE status='available'")[0]["c"]
            lim = q("SELECT COUNT(*) c FROM accounts WHERE status='limited'")[0]["c"]
            sl = q("SELECT COUNT(*) c FROM sellers")[0]["c"]
            vol = q("SELECT COALESCE(SUM(a.price),0) s FROM orders o JOIN accounts a ON a.id=o.acc_id"
                    " WHERE o.status='done'")[0]["s"]
            body = (f"{pe(8,'👥')} Users: <b>{u_}</b>\n{pe(1,'🧑‍💼')} Sellers: <b>{sl}</b>\n"
                    f"{pe(5,'📦')} Stock: <b>{stock}</b>\n{pe(4,'⚠️')} Limited: <b>{lim}</b>\n"
                    f"{pe(0,'✅')} Sold: <b>{done}</b>\n{pe(7,'💰')} Volume: <b>{money(vol)}</b>")
            return body, back("op")

        await spin_until(cb.message, "Store stats", work, back("op"))
        return

    if d == "op_orders":
        rows = q("SELECT * FROM orders ORDER BY id DESC LIMIT 10")
        if not rows:
            return await cb.answer("No orders.", show_alert=True)
        kb = [[btn(f"#{r['id']} {STATUS.get(r['status'], r['status'])}", f"ord:{r['id']}")]
              for r in rows]
        kb.append([btn("🔙 Back", "op")])
        await flash(cb.message, styled("Latest orders", f"{pe(5,'📦')} {len(rows)} shown."),
                    InlineKeyboardMarkup(kb))
        return await cb.answer()

    if d == "op_sellers":
        rows = q("SELECT * FROM sellers ORDER BY earned DESC")
        if not rows:
            return await cb.answer("No sellers.", show_alert=True)
        kb = [[btn(f"{'✅' if r['active'] else '🚫'} {(r.get('name') or 'seller')[:12]} · "
                   f"{seller_handle(r)}", f"seller:{r['uid']}",
                   "success" if r["active"] else "danger")] for r in rows[:20]]
        kb.append([btn("🔙 Back", "op")])
        await flash(cb.message, styled(
            "Sellers", f"{pe(1,'🧑‍💼')} {len(rows)} registered."), InlineKeyboardMarkup(kb))
        return await cb.answer()

    if d.startswith("seller:"):
        sid = cid(d)
        s = seller(sid) if sid else None
        if not s:
            return await cb.answer("Gone.", show_alert=True)
        done = q("SELECT COUNT(*) c FROM orders WHERE seller_uid=? AND status='done'", (sid,))[0]["c"]
        stock = q("SELECT COUNT(*) c FROM accounts WHERE seller_uid=?"
                  " AND status IN ('available','limited')", (sid,))[0]["c"]
        await cb.message.reply_text(
            f"{pe(1,'🧑‍💼')} <b>{html.escape(s.get('name') or '')}</b>\n"
            f"{pe(9,'🆔')} <code>{sid}</code> · {seller_handle(s)}\n"
            f"{pe(0,'✅')} Sold: <b>{done}</b> · {pe(5,'📦')} Stock: <b>{stock}</b>\n"
            f"{pe(7,'💰')} Earned: <b>{money(s.get('earned'))}</b>\n"
            f"{pe(10,'🖼')} QR: {'set' if s.get('qr') else 'missing'}",
            parse_mode=enums.ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([
                [btn("🚫 Deactivate" if s["active"] else "✅ Activate",
                     f"stoggle:{sid}", "danger" if s["active"] else "success")],
                [btn("🔙 Back", "op_sellers")]]))
        return await cb.answer()

    if d.startswith("stoggle:"):
        sid = cid(d)
        s = seller(sid) if sid else None
        if not s:
            return await cb.answer("Gone.", show_alert=True)
        new = 0 if s["active"] else 1
        x("UPDATE sellers SET active=? WHERE uid=?", (new, sid))
        await cb.message.edit_text(
            f"{pe(1,'🧑‍💼')} <b>{html.escape(s.get('name') or '')}</b>\n\n"
            f"{'🚫 Deactivated' if not new else '✅ Activated'}",
            parse_mode=enums.ParseMode.HTML, reply_markup=back("op_sellers"))
        return await cb.answer("Saved")

    if d.startswith("user:"):
        sid = cid(d)
        t = user(sid) if sid else None
        if not t:
            return await cb.answer("No such user.", show_alert=True)
        orders = q("SELECT COUNT(*) c FROM orders WHERE uid=?", (sid,))[0]["c"]
        await cb.message.reply_text(
            f"{pe(8,'👤')} <b>{html.escape(t.get('name') or '')}</b>\n"
            f"{pe(9,'🆔')} <code>{sid}</code>\n"
            f"{pe(7,'💵')} Balance: <b>{money(t.get('balance'))}</b>\n"
            f"{pe(2,'📈')} Spent: <b>{money(t.get('spent'))}</b>\n"
            f"{pe(5,'📦')} Orders: <b>{orders}</b>\n"
            f"{pe(1,'🤝')} Referred by: <code>{t.get('ref_by') or '-'}</code>\n"
            f"{pe(11,'📅')} Joined: {html.escape((t.get('joined') or '')[:10])}",
            parse_mode=enums.ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([
                [btn("➕ Credit", f"uadd:{sid}", "success"),
                 btn("➖ Debit", f"usub:{sid}", "danger")],
                [btn("🔙 Back", "op_find")]]))
        return await cb.answer()

    if d.startswith(("uadd:", "usub:")):
        sid = cid(d)
        if not sid or not user(sid):
            return await cb.answer("No such user.", show_alert=True)
        STATE[uid] = {"step": "o_add" if d.startswith("uadd") else "o_sub", "target": sid}
        await cb.message.reply_text(
            f"{pe(7,'💵')} Amount to {'credit' if d.startswith('uadd') else 'debit'} "
            f"<code>{sid}</code>:",
            parse_mode=enums.ParseMode.HTML, reply_markup=ForceReply(placeholder="5"))
        return await cb.answer()

    if d == "op_bc":
        STATE[uid] = {"step": "o_bc"}
        await cb.message.edit_text("Send the broadcast text:", reply_markup=back("op"))
        return await cb.answer()


# ── photos ──────────────────────────────────────────────────────────────────
@bot.on_message(filters.private & filters.photo)
async def on_photo(_, m: Message):
    uid = m.from_user.id
    st = STATE.get(uid)
    if not st:
        return
    step = st.get("step")

    if step == "s_qr" and is_seller(uid):
        x("UPDATE sellers SET qr=? WHERE uid=?", (m.photo.file_id, uid))
        STATE.pop(uid, None)
        return await m.reply_text(f"{pe(0,'✅')} QR saved — you can add accounts now.",
                                  parse_mode=enums.ParseMode.HTML,
                                  reply_markup=seller_menu(uid))

    if step == "o_dep" and uid == OWNER_ID:
        setk("dep_qr", m.photo.file_id)
        STATE.pop(uid, None)
        return await m.reply_text("Deposit QR saved.", reply_markup=owner_menu())

    if step == "ss":
        x("UPDATE orders SET ss=? WHERE id=?", (m.photo.file_id, st.get("oid")))
        st["step"] = "utr"
        return await m.reply_text(
            f"{pe(0,'✅')} Screenshot saved. Send the <b>UTR / transaction id</b>:",
            parse_mode=enums.ParseMode.HTML,
            reply_markup=ForceReply(placeholder="UTR"))

    if step == "dep_ss":
        st["ss"] = m.photo.file_id
        st["step"] = "dep_amt"
        return await m.reply_text(f"{pe(0,'✅')} Screenshot saved. Send the <b>amount</b>:",
                                  parse_mode=enums.ParseMode.HTML,
                                  reply_markup=ForceReply(placeholder="5"))


TEXT_STEPS = {"o_gc", "o_sup", "o_dep", "o_fc", "o_sfc", "o_bc", "o_cur", "o_ref",
              "o_countries", "o_rules", "o_find", "o_add", "o_sub", "mcode", "s_api_id",
              "s_api_hash", "s_phone", "s_country_txt", "s_code", "s_2fa", "s_price",
              "utr", "dep_amt", "wd_amt", "find", "ssrch"}


# ── text router ─────────────────────────────────────────────────────────────
@bot.on_message(filters.private & filters.text & ~filters.regex(r"^/"))
async def router(_, m: Message):
    uid = m.from_user.id
    st = STATE.get(uid)
    if not st:
        return
    step, txt = st.get("step"), m.text.strip()
    if step not in TEXT_STEPS:
        return

    # owner
    if step.startswith("o_") and uid == OWNER_ID:
        if step in ("o_gc", "o_fc", "o_sfc"):
            gid = m.forward_from_chat.id if m.forward_from_chat else txt
            try:
                int(gid)
            except (TypeError, ValueError):
                return await m.reply_text("Invalid. Forward from the channel.")
            if step == "o_gc":
                setk("gc", str(gid))
                try:
                    chat = await bot.get_chat(int(gid))
                    if chat.invite_link:
                        setk("fclink", chat.invite_link)
                except Exception:
                    pass
            elif step == "o_sfc":
                setk("sfc", str(gid))
                try:
                    chat = await bot.get_chat(int(gid))
                    if chat.invite_link:
                        setk("sfclink", chat.invite_link)
                except Exception:
                    pass
            else:
                setk("fc", str(gid))
            STATE.pop(uid, None)
            return await m.reply_text(f"Saved: `{gid}`", reply_markup=owner_menu())
        if step == "o_sup":
            setk("support", txt)
            STATE.pop(uid, None)
            return await m.reply_text("Support updated.", reply_markup=owner_menu())
        if step == "o_cur":
            setk("cur", txt[:3])
            STATE.pop(uid, None)
            return await m.reply_text(f"Currency set to `{txt[:3]}`.",
                                      parse_mode=enums.ParseMode.MARKDOWN,
                                      reply_markup=owner_menu())
        if step == "o_ref":
            if not txt.isdigit() or int(txt) > 50:
                return await m.reply_text("Send a number between 0 and 50.")
            setk("ref", str(int(txt)))
            STATE.pop(uid, None)
            return await m.reply_text(f"Referral set to {int(txt)}%.",
                                      reply_markup=owner_menu())
        if step == "o_countries":
            setk("countries", txt)
            STATE.pop(uid, None)
            return await m.reply_text("Country list updated.", reply_markup=owner_menu())
        if step == "o_rules":
            setk("rules", txt)
            STATE.pop(uid, None)
            return await m.reply_text("Rules updated.", reply_markup=owner_menu())
        if step == "o_find":
            if not txt.isdigit():
                return await m.reply_text("Numeric id only.")
            t = user(int(txt))
            if not t:
                return await m.reply_text("No such user.")
            STATE.pop(uid, None)
            orders = q("SELECT COUNT(*) c FROM orders WHERE uid=?", (int(txt),))[0]["c"]
            return await m.reply_text(
                f"{pe(8,'👤')} <b>{html.escape(t.get('name') or '')}</b>\n"
                f"{pe(9,'🆔')} <code>{t['uid']}</code>\n"
                f"{pe(7,'💵')} Balance: <b>{money(t.get('balance'))}</b>\n"
                f"{pe(2,'📈')} Spent: <b>{money(t.get('spent'))}</b>\n"
                f"{pe(5,'📦')} Orders: <b>{orders}</b>\n"
                f"{pe(1,'🤝')} Referred by: <code>{t.get('ref_by') or '-'}</code>",
                parse_mode=enums.ParseMode.HTML,
                reply_markup=InlineKeyboardMarkup([
                    [btn("➕ Credit", f"uadd:{t['uid']}", "success"),
                     btn("➖ Debit", f"usub:{t['uid']}", "danger")],
                    [btn("🔙 Back", "op")]]))
        if step in ("o_add", "o_sub"):
            try:
                amt = float(txt)
            except ValueError:
                return await m.reply_text("Numbers only.")
            if amt <= 0:
                return await m.reply_text("Amount must be positive.")
            sid = st.get("target")
            if not sid or not user(sid):
                STATE.pop(uid, None)
                return await m.reply_text("User gone.")
            if step == "o_sub" and bal(sid) < amt:
                return await m.reply_text("Balance would go negative.")
            delta = amt if step == "o_add" else -amt
            x("UPDATE users SET balance=balance+? WHERE uid=?", (delta, sid))
            STATE.pop(uid, None)
            try:
                await bot.send_message(
                    sid, f"{pe(7,'💵')} Balance {'credited' if delta > 0 else 'debited'}: "
                         f"{money(abs(delta))}\nNew balance: <b>{money(bal(sid))}</b>",
                    parse_mode=enums.ParseMode.HTML)
            except Exception:
                pass
            return await m.reply_text(
                f"{pe(0,'✅')} <code>{sid}</code> → {money(bal(sid))}",
                parse_mode=enums.ParseMode.HTML, reply_markup=owner_menu())
        if step == "o_bc":
            STATE.pop(uid, None)
            users = q("SELECT uid FROM users")
            note = await m.reply_text(f"Sending to {len(users)}...")
            sent = 0
            for u_ in users:
                try:
                    await bot.send_message(u_["uid"], txt)
                    sent += 1
                    await asyncio.sleep(0.06)
                except Exception:
                    pass
            return await note.edit_text(f"Done. {sent}/{len(users)}")

    if step == "mcode":
        o = q("SELECT * FROM orders WHERE id=?", (st["oid"],))
        if not o or uid not in (o[0]["seller_uid"], OWNER_ID):
            STATE.pop(uid, None)
            return
        digits = re.sub(r"\D", "", txt)
        if len(digits) < 4:
            return await m.reply_text("Digits only.")
        STATE.pop(uid, None)
        await deliver(st["oid"], digits)
        return await m.reply_text(f"{pe(0,'✅')} Delivered for #{st['oid']}.",
                                  parse_mode=enums.ParseMode.HTML)

    # buyer: seller search
    if step == "ssrch":
        s = find_seller(txt)
        STATE.pop(uid, None)
        if not s:
            return await m.reply_text("No seller with that username or id.",
                                      reply_markup=back("buy"))
        rows = q("SELECT * FROM accounts WHERE seller_uid=? AND status IN ('available','limited')"
                 " ORDER BY price ASC", (s["uid"],))
        if not rows:
            return await m.reply_text(f"👤 {html.escape(s.get('name') or '')} · "
                                      f"{seller_handle(s)} has no stock.",
                                      parse_mode=enums.ParseMode.HTML, reply_markup=back("buy"))
        await m.reply_text(
            f"{pe(8,'👤')} <b>{html.escape(s.get('name') or '')}</b> · {seller_handle(s)}\n"
            f"{pe(9,'🆔')} <code>{s['uid']}</code>\n\n{len(rows)} number(s) — tap to buy:",
            parse_mode=enums.ParseMode.HTML, reply_markup=acc_kb(rows, "buy"))
        return

    # buyer: number search
    if step == "find":
        digs = re.sub(r"\D", "", txt)
        if len(digs) < 4:
            return await m.reply_text("At least 4 digits.")
        rows = q("SELECT * FROM accounts WHERE status IN ('available','limited')"
                 " AND REPLACE(phone,'+','') LIKE ? ORDER BY price ASC LIMIT 20", (f"%{digs}%",))
        if not rows:
            return await m.reply_text(f"{pe(4,'🔎')} Nothing matched <code>{digs}</code>.",
                                      parse_mode=enums.ParseMode.HTML, reply_markup=back("buy"))
        await m.reply_text(f"{pe(4,'🔎')} <b>Matches for {digs}</b> — tap to buy:",
                           parse_mode=enums.ParseMode.HTML, reply_markup=acc_kb(rows, "buy"))
        return

    # seller: add account
    if step.startswith("s_") and is_seller(uid):
        if step == "s_api_id":
            if not txt.isdigit():
                return await m.reply_text("Numbers only.")
            st["api_id"] = int(txt)
            st["step"] = "s_api_hash"
            return await m.reply_text(f"{pe(9,'🆔')} <b>Step 2/4</b> · send the <b>API HASH</b>:",
                                      parse_mode=enums.ParseMode.HTML,
                                      reply_markup=ForceReply(placeholder="32 hex"))
        if step == "s_api_hash":
            if not re.fullmatch(r"[0-9a-fA-F]{32}", txt):
                return await m.reply_text("Invalid hash.")
            st["api_hash"] = txt
            st["step"] = "s_phone"
            return await m.reply_text(
                f"{pe(3,'📱')} <b>Step 3/4</b> · send the <b>phone number</b> with country code:",
                parse_mode=enums.ParseMode.HTML,
                reply_markup=ForceReply(placeholder="+919876543210"))
        if step == "s_phone":
            phone = "+" + txt.replace(" ", "").lstrip("+")
            if not re.fullmatch(r"\+\d{7,15}", phone):
                return await m.reply_text("Invalid number. Example: <code>+919876543210</code>",
                                          parse_mode=enums.ParseMode.HTML)
            region, price = offer(phone)
            st["phone"] = phone
            st["suggest"] = price
            names = [region]
            for c in [c.strip() for c in get("countries").split(",") if c.strip()]:
                if c not in names:
                    names.append(c)
            st["clist"] = names
            st["step"] = "s_country"
            kb = [[btn(("✅ " if n == region else "🌍 ") + n, f"sc:{i}")]
                  for i, n in enumerate(names[:8])]
            kb.append([btn("✏️ Type another country", "sco")])
            kb.append([btn("🔙 Back", "sell")])
            return await m.reply_text(
                f"{pe(3,'🌍')} <code>{phone}</code>\n"
                f"{pe(1,'💎')} Detected: <b>{html.escape(region)}</b> · suggested "
                f"<b>{money(price)}</b>\n\nPick the country:",
                parse_mode=enums.ParseMode.HTML, reply_markup=InlineKeyboardMarkup(kb))
        if step == "s_country_txt":
            st["country"] = norm_country(txt)
            await m.reply_text(f"🌍 {html.escape(st['country'])} — requesting the code…")
            return await begin_login(m, uid, st)
        if step == "s_code":
            cl = st.get("cl")
            if cl is None:
                STATE.pop(uid, None)
                return await m.reply_text("Session lost. Add again.",
                                          reply_markup=seller_menu(uid))
            code = re.sub(r"\D", "", txt)
            try:
                await cl.sign_in(phone=st["phone"], code=code,
                                 phone_code_hash=st.get("hash"))
            except PhoneCodeInvalidError:
                return await m.reply_text("Wrong code.")
            except PhoneCodeExpiredError:
                STATE.pop(uid, None)
                await drop(cl)
                x("DELETE FROM accounts WHERE id=?", (st["aid"],))
                return await m.reply_text("Expired. Add again.")
            except SessionPasswordNeededError:
                st["step"] = "s_2fa"
                return await m.reply_text(f"{pe(10,'🔐')} 2FA is on. Send the password:",
                                          parse_mode=enums.ParseMode.HTML)
            except FloodWaitError as e:
                return await m.reply_text(f"Flood wait {e.seconds}s. Try the code again.")
            except Exception as e:
                return await m.reply_text(f"Failed: {e}")
            return await after_login(m, st, cl)
        if step == "s_2fa":
            cl = st.get("cl")
            if cl is None:
                STATE.pop(uid, None)
                return await m.reply_text("Session lost. Add again.",
                                          reply_markup=seller_menu(uid))
            try:
                await cl.sign_in(password=txt)
            except PasswordHashInvalidError:
                return await m.reply_text("Wrong password.")
            except Exception as e:
                return await m.reply_text(f"Failed: {e}")
            st["old2fa"] = txt
            return await after_login(m, st, cl)
        if step == "s_price":
            if not txt.isdigit() or int(txt) < 1:
                return await m.reply_text("Numbers only.")
            a = acc(st.get("aid"))
            if not a:
                STATE.pop(uid, None)
                return await m.reply_text("Account gone.", reply_markup=seller_menu(uid))
            status = "limited" if a.get("limited") else "available"
            x("UPDATE accounts SET price=?, status=? WHERE id=?", (int(txt), status, a["id"]))
            STATE.pop(uid, None)
            a = acc(a["id"])
            warn = (f"\n\n{pe(4,'⚠️')} <b>Listed under Limited</b> — spam-limited numbers "
                    f"sell in their own section." if a and a.get("limited") else "")
            return await m.reply_text(
                f"{pe(0,'✅')} <b>Account #{a['id'] if a else '-'} is live</b>\n\n"
                f"{pe(3,'📱')} <code>{a['phone'] if a else '-'}</code>\n"
                f"🌍 {html.escape(norm_country(a.get('country') if a else None))}\n"
                f"{pe(7,'💵')} {money(a['price'] if a else 0)}{warn}",
                parse_mode=enums.ParseMode.HTML, reply_markup=seller_menu(uid))

    # buyer
    if step == "utr":
        utr = re.sub(r"\s", "", txt)
        if len(utr) < 6:
            return await m.reply_text("UTR too short.")
        if xr("UPDATE orders SET utr=?, status='review', updated=?"
              " WHERE id=? AND status='pay'",
              (utr, datetime.now().isoformat(), st["oid"])) == 0:
            return await m.reply_text("Already submitted.")
        STATE.pop(uid, None)
        await m.reply_text(
            f"{pe(0,'✅')} Submitted. Order #{st['oid']} is with the seller now — "
            f"the code lands here after confirmation.",
            parse_mode=enums.ParseMode.HTML)
        await notify_review(st["oid"])

    if step == "dep_amt":
        try:
            amt = float(txt)
        except ValueError:
            return await m.reply_text("Numbers only.")
        if amt <= 0:
            return await m.reply_text("Amount must be positive.")
        did = x("INSERT INTO deposits(uid,ss,amount,created) VALUES(?,?,?,?)",
                (uid, st.get("ss"), amt, datetime.now().isoformat()))
        STATE.pop(uid, None)
        await m.reply_text(f"{pe(0,'✅')} Deposit sent for approval.",
                           parse_mode=enums.ParseMode.HTML)
        try:
            await bot.send_photo(OWNER_ID, st["ss"],
                                 caption=f"💳 Deposit #{did} — <code>{uid}</code> — {money(amt)}",
                                 parse_mode=enums.ParseMode.HTML,
                                 reply_markup=InlineKeyboardMarkup([[
                                     btn("✅ Credit", f"depok:{did}", "success"),
                                     btn("❌ Decline", f"depno:{did}", "danger")]]))
        except Exception:
            pass

    if step == "wd_amt":
        try:
            amt = float(txt)
        except ValueError:
            return await m.reply_text("Numbers only.")
        s = seller(uid)
        if not s or amt > (s.get("earned") or 0) or amt < 1:
            return await m.reply_text("Amount invalid.")
        wid = x("INSERT INTO withdrawals(uid,amount,method,created) VALUES(?,?,?,?)",
                (uid, amt, get("support"), datetime.now().isoformat()))
        STATE.pop(uid, None)
        await m.reply_text(f"{pe(0,'✅')} Withdrawal requested.",
                           parse_mode=enums.ParseMode.HTML)
        try:
            await bot.send_message(OWNER_ID, f"🏦 Withdrawal #{wid} — <code>{uid}</code> — {money(amt)}",
                                   parse_mode=enums.ParseMode.HTML,
                                   reply_markup=InlineKeyboardMarkup([[
                                       btn("✅ Paid", f"wdok:{wid}", "success"),
                                       btn("❌ Decline", f"wdno:{wid}", "danger")]]))
        except Exception:
            pass


async def begin_login(msg: Message, uid: int, st: dict):
    aid = x("INSERT INTO accounts(seller_uid,api_id,api_hash,phone,price,country,status,created)"
            " VALUES(?,?,?,?,0,?,'draft',?)",
            (uid, st["api_id"], st["api_hash"], st["phone"],
             norm_country(st.get("country")), datetime.now().isoformat()))
    st["aid"] = aid
    cl = tg(st["api_id"], st["api_hash"])
    try:
        await cl.connect()
        sent = await send_code(cl, st["phone"])
    except PhoneNumberInvalidError:
        await drop(cl)
        x("DELETE FROM accounts WHERE id=?", (aid,))
        STATE.pop(uid, None)
        return await msg.reply_text("Number rejected. Add again.", reply_markup=seller_menu(uid))
    except PhoneNumberUnoccupiedError:
        await drop(cl)
        x("DELETE FROM accounts WHERE id=?", (aid,))
        STATE.pop(uid, None)
        return await msg.reply_text("Number is not on Telegram. Add again.",
                                    reply_markup=seller_menu(uid))
    except ApiIdInvalidError:
        await drop(cl)
        x("DELETE FROM accounts WHERE id=?", (aid,))
        STATE.pop(uid, None)
        return await msg.reply_text("API ID / HASH invalid. Add again.",
                                    reply_markup=seller_menu(uid))
    except FloodWaitError as e:
        await drop(cl)
        x("DELETE FROM accounts WHERE id=?", (aid,))
        STATE.pop(uid, None)
        return await msg.reply_text(f"Flood wait {e.seconds}s. Try again later.",
                                    reply_markup=seller_menu(uid))
    except Exception as e:
        await drop(cl)
        x("DELETE FROM accounts WHERE id=?", (aid,))
        STATE.pop(uid, None)
        return await msg.reply_text(f"Failed: {e}", reply_markup=seller_menu(uid))
    st.update(step="s_code", cl=cl, hash=sent.phone_code_hash)
    STATE[uid] = st
    await msg.reply_text(
        f"{pe(4,'⚡')} Code sent to <code>{st['phone']}</code>.\n"
        f"{pe(3,'📩')} Send it here:",
        parse_mode=enums.ParseMode.HTML, reply_markup=ForceReply(placeholder="12345"))


async def after_login(m: Message, st: dict, cl: TelegramClient):
    lim, reason = await probe(cl)
    twofa = await set_twofa(cl, st.get("old2fa"))
    sess = save_session(cl)
    dc = None
    try:
        dc = cl.session.dc_id
    except Exception:
        pass
    x("UPDATE accounts SET session=?, dc=?, limited=?, limit_reason=?, twofa=? WHERE id=?",
      (sess, dc, lim, reason, twofa, st["aid"]))
    await drop(cl)
    st.pop("cl", None)
    st["step"] = "s_price"
    STATE[m.from_user.id] = st

    head = (f"{pe(4,'⚠️')} <b>Logged in — spam-limited</b>\n"
            f"<i>It goes to the Limited section, not normal stock.</i>\n" if lim else
            f"{pe(0,'✅')} <b>Logged in — clean account</b>\n")
    if twofa:
        head += f"{pe(10,'🔐')} 2FA rotated to <code>{twofa}</code>\n"
    price = max(1, int(round((st.get("suggest") or 0.20) * 100)))
    await m.reply_text(
        f"{head}\n{pe(7,'💵')} Suggested price: <b>{money(price)}</b>\n"
        f"Tap to accept, or just type your own price:",
        parse_mode=enums.ParseMode.HTML,
        reply_markup=InlineKeyboardMarkup([[
            btn(f"✅ Use {money(price)}", f"use_price:{st['aid']}", "success")]]))


async def notify_review(oid: int):
    """Payment proof goes to the seller's DM only."""
    o = q("SELECT * FROM orders WHERE id=?", (oid,))
    if not o:
        return
    o = o[0]
    a = acc(o["acc_id"])
    cap = (f"{pe(3,'🛒')} <b>New payment — order #{oid}</b>\n\n"
           f"{pe(8,'👤')} {html.escape(o.get('name') or '')} <code>{o['uid']}</code>\n"
           f"{pe(3,'📱')} <code>{a['phone'] if a else '-'}</code>\n"
           f"{pe(7,'💵')} {money(a['price'] if a else 0)}\n"
           f"{pe(9,'🔑')} UTR: <code>{o['utr']}</code>\n\n"
           f"{pe(4,'⚡')} <i>Confirm to release the code.</i>")
    try:
        if o.get("ss"):
            await bot.send_photo(o["seller_uid"], o["ss"], caption=cap,
                                 parse_mode=enums.ParseMode.HTML, reply_markup=review_kb(oid))
        else:
            await bot.send_message(o["seller_uid"], cap, parse_mode=enums.ParseMode.HTML,
                                   reply_markup=review_kb(oid))
    except Exception:
        pass


async def send_credentials(o, a):
    warn = (f"\n{pe(4,'⚠️')} <i>Limited account — first outgoing messages may be slow.</i>\n"
            if a.get("limited") else "")
    msg = (f"{pe(0,'🔓')} <b>Order #{o['id']} paid</b>\n\n"
           f"{pe(3,'📱')} Number: <code>{a['phone']}</code>\n"
           f"🌍 {html.escape(norm_country(a.get('country')))}\n")
    if a.get("twofa"):
        msg += f"{pe(10,'🔐')} 2FA: <code>{a['twofa']}</code>\n"
    msg += (f"{pe(9,'🆔')} API ID: <code>{a['api_id']}</code>\n"
            f"{pe(9,'🔑')} API HASH: <code>{a['api_hash']}</code>\n")
    if a.get("session"):
        msg += f"\n<blockquote>💎 Session:\n<code>{a['session']}</code></blockquote>"
    msg += warn + f"\n{pe(3,'📩')} OTP follows in a moment."
    try:
        await bot.send_message(o["uid"], msg, parse_mode=enums.ParseMode.HTML)
    except Exception:
        pass


async def do_confirm(oid: int):
    o = q("SELECT * FROM orders WHERE id=?", (oid,))
    if not o:
        return
    o = o[0]
    if o["status"] == "done":
        return
    a = acc(o["acc_id"])
    if not a:
        return
    await send_credentials(o, a)
    code = await grab_code(a["api_id"], a["api_hash"], a["phone"], a.get("session") or "")
    if not code:
        x("UPDATE orders SET status='needcode', updated=? WHERE id=? AND status<>'done'",
          (datetime.now().isoformat(), oid))
        try:
            await bot.send_message(o["seller_uid"], f"{pe(4,'⚠️')} Auto fetch failed for #{oid}.",
                                   parse_mode=enums.ParseMode.HTML,
                                   reply_markup=review_kb(oid))
        except Exception:
            pass
        return
    await deliver(oid, code)


async def deliver(oid: int, code: str):
    o = q("SELECT * FROM orders WHERE id=?", (oid,))
    if not o:
        return
    o = o[0]
    if o["status"] == "done":
        return
    a = acc(o["acc_id"])
    if not a:
        return
    price = a.get("price") or 0
    pretty = fmt_code(code)
    if xr("UPDATE orders SET status='done', updated=? WHERE id=? AND status<>'done'",
          (datetime.now().isoformat(), oid)) == 0:
        return
    x("UPDATE accounts SET status='sold' WHERE id=?", (o["acc_id"],))
    x("UPDATE sellers SET earned=earned+? WHERE uid=?", (price, o["seller_uid"]))
    if (o.get("utr") or "") != "BALANCE":
        x("UPDATE users SET spent=spent+? WHERE uid=?", (price, o["uid"]))
    u = user(o["uid"])
    if u and u.get("ref_by"):
        pct = int(get("ref", "5") or 0)
        if pct:
            x("UPDATE users SET balance=balance+? WHERE uid=?",
              (price * pct / 100, u["ref_by"]))

    msg = (f"{pe(0,'✅')} <b>Order #{oid} confirmed</b>\n\n"
           f"{pe(3,'📱')} <code>{a['phone']}</code>\n"
           f"{pe(9,'🔑')} Code: <code>{pretty}</code>\n"
           f"<i>valid ~5 minutes</i>\n"
           f"{pe(5,'🎁')} Enter the digits without # in Telegram.")
    try:
        await bot.send_message(o["uid"], msg, parse_mode=enums.ParseMode.HTML)
    except Exception:
        pass
    await announce(o, a, pretty)


def frames(o, a, code: str):
    s = seller(o["seller_uid"])
    sid = o["id"]
    rest = "\n".join([
        "",
        f"{pe(8,'👤')} Buyer: {html.escape(o.get('name') or '')} <code>{o['uid']}</code>",
        f"{pe(3,'📱')} <code>{a['phone']}</code>",
        f"🌍 {html.escape(norm_country(a.get('country')))}",
        f"{pe(9,'🔑')} <code>{code}</code>",
        f"{pe(10,'🔐')} 2FA: <code>{a['twofa']}</code>" if a.get("twofa") else "",
        f"{pe(7,'💵')} {money(a.get('price'))} • seller "
        f"{html.escape((s.get('name') if s else '-') or '-')} · {seller_handle(s)}",
        f"📦 {datetime.now():%d-%m-%Y %H:%M}",
        "",
        f"{pe(4,'⚡')} <i>Payment confirmed · delivered</i>",
    ])
    return [f"{pe(0,'✅')} <b>{deco('SOLD #' + str(sid), st)}</b>\n{rest}" for st in CYCLE]


async def announce(o, a, code: str):
    gc = get("gc")
    if not gc:
        return
    fr = frames(o, a, code)
    try:
        msg = await bot.send_message(int(gc), fr[0], parse_mode=enums.ParseMode.HTML)
        for i, f in enumerate(fr[1:]):
            await asyncio.sleep(0.45)
            try:
                await msg.edit_text(f + "\n" + SPIN[i % 4], parse_mode=enums.ParseMode.HTML)
            except MessageNotModified:
                pass
        await asyncio.sleep(0.3)
        await msg.edit_text(fr[-1], parse_mode=enums.ParseMode.HTML)
    except (ChatWriteForbidden, PeerIdInvalid):
        pass
    except Exception:
        pass


async def main():
    init_db()
    ensure_schema()
    await bot.start()
    try:
        await bot.send_message(OWNER_ID, "✅ max market is now running.")
    except Exception:
        pass
    await idle()
    await bot.stop()


if __name__ == "__main__":
    bot.run(main())
