import os
import re
import html
import logging
import sqlite3
import secrets
from datetime import datetime, timezone, date

from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup,
    ReplyKeyboardMarkup, KeyboardButton
)
from telegram.constants import ParseMode
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    MessageHandler, ContextTypes, filters
)

# ======================== CONFIG ========================
BOT_TOKEN = os.getenv("BOT_TOKEN", "PASTE_BOT_TOKEN_HERE")
# Example: ADMIN_IDS=7431977992,9260949324
ADMIN_IDS_RAW = os.getenv("ADMIN_IDS", "7431977992")
DB_PATH = os.getenv("DB_PATH", "file_store.db")
SUPPORT_USERNAME = os.getenv("@H4XLEON", "@italyalachodhary")
REFERRAL_REWARD_DEFAULT = int(os.getenv("REFERRAL_REWARD", "5"))
DAILY_BONUS = int(os.getenv("DAILY_BONUS", "15"))
REFERRALS_FOR_UNLIMITED = 5
PAGE_SIZE = 8

logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    level=logging.INFO
)
log = logging.getLogger("file-store")


def parse_ids(raw):
    return {int(x.strip()) for x in raw.split(",") if x.strip().isdigit()}


BOOTSTRAP_ADMINS = parse_ids(ADMIN_IDS_RAW)


def db():
    con = sqlite3.connect(DB_PATH, timeout=30)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    return con


def stamp():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def init_db():
    with db() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS users(
            user_id INTEGER PRIMARY KEY, first_name TEXT DEFAULT '',
            username TEXT DEFAULT '', joined_at TEXT NOT NULL,
            credits INTEGER NOT NULL DEFAULT 0, banned INTEGER NOT NULL DEFAULT 0,
            referred_by INTEGER, unlimited INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS admins(
            user_id INTEGER PRIMARY KEY, added_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS files(
            id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL,
            description TEXT DEFAULT '', price INTEGER NOT NULL DEFAULT 0,
            file_id TEXT NOT NULL, file_type TEXT NOT NULL,
            file_name TEXT DEFAULT '', file_size INTEGER DEFAULT 0,
            added_by INTEGER NOT NULL, added_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS orders(
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
            file_id INTEGER, file_title TEXT NOT NULL,
            credits_charged INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL, created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS referrals(
            id INTEGER PRIMARY KEY AUTOINCREMENT, referrer_id INTEGER NOT NULL,
            referred_id INTEGER NOT NULL UNIQUE, reward INTEGER NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS bonus_claims(
            user_id INTEGER NOT NULL, claim_date TEXT NOT NULL,
            credits INTEGER NOT NULL, PRIMARY KEY(user_id, claim_date)
        );
        CREATE TABLE IF NOT EXISTS settings(
            key TEXT PRIMARY KEY, value TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS force_channels(
            channel TEXT PRIMARY KEY, invite_link TEXT NOT NULL DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS credit_log(
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
            amount INTEGER NOT NULL, reason TEXT NOT NULL, created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS redeem_codes(
            code TEXT PRIMARY KEY, credits INTEGER NOT NULL,
            max_uses INTEGER NOT NULL DEFAULT 1, uses INTEGER NOT NULL DEFAULT 0,
            expires_at TEXT DEFAULT '', created_by INTEGER NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS redeem_claims(
            code TEXT NOT NULL, user_id INTEGER NOT NULL,
            claimed_at TEXT NOT NULL, PRIMARY KEY(code,user_id)
        );
        """)
        # Safe migration for databases created by the earlier version.
        cols = {r["name"] for r in con.execute("PRAGMA table_info(users)")}
        if "unlimited" not in cols:
            con.execute("ALTER TABLE users ADD COLUMN unlimited INTEGER NOT NULL DEFAULT 0")
        channel_cols = {r["name"] for r in con.execute("PRAGMA table_info(force_channels)")}
        if "invite_link" not in channel_cols:
            con.execute("ALTER TABLE force_channels ADD COLUMN invite_link TEXT NOT NULL DEFAULT ''")

        for aid in BOOTSTRAP_ADMINS:
            con.execute(
                "INSERT OR IGNORE INTO admins(user_id,added_at) VALUES(?,?)",
                (aid, stamp())
            )
        defaults = {
            "bot_enabled": "1",
            "referral_reward": str(REFERRAL_REWARD_DEFAULT),
            "support_username": SUPPORT_USERNAME,
            "daily_bonus": str(DAILY_BONUS),
        }
        for key, value in defaults.items():
            con.execute(
                "INSERT OR IGNORE INTO settings(key,value) VALUES(?,?)",
                (key, value)
            )


def setting(key, default=""):
    with db() as con:
        row = con.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return row["value"] if row else default


def set_setting(key, value):
    with db() as con:
        con.execute(
            "INSERT INTO settings(key,value) VALUES(?,?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, str(value))
        )


def is_admin(uid):
    with db() as con:
        return con.execute(
            "SELECT 1 FROM admins WHERE user_id=?", (uid,)
        ).fetchone() is not None


def is_banned(uid):
    with db() as con:
        row = con.execute(
            "SELECT banned FROM users WHERE user_id=?", (uid,)
        ).fetchone()
    return bool(row and row["banned"])


def esc(value):
    return html.escape(str(value or ""))


def user_keyboard(uid):
    rows = [
        [KeyboardButton("📁 Browse Files"), KeyboardButton("🔎 Search Files")],
        [KeyboardButton("👤 My Profile"), KeyboardButton("🎁 Refer & Earn")],
        [KeyboardButton("🎉 Bonus"), KeyboardButton("👛 Wallet")],
        [KeyboardButton("🎟 Redeem Code"), KeyboardButton("🧾 My Orders")],
        [KeyboardButton("📜 My History"), KeyboardButton("📊 Store Stats")],
        [KeyboardButton("📞 Support"), KeyboardButton("ℹ️ Help")],
    ]
    if is_admin(uid):
        rows.append([KeyboardButton("🛠 Admin Panel")])
    return ReplyKeyboardMarkup(rows, resize_keyboard=True)


def admin_markup():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("➕ Add Tool", callback_data="adm:add"),
         InlineKeyboardButton("🗑 Delete Tool", callback_data="adm:manage")],
        [InlineKeyboardButton("✏️ Edit Tool Price", callback_data="adm:edit"),
         InlineKeyboardButton("📦 Manage Tools", callback_data="adm:manage")],
        [InlineKeyboardButton("👥 All Users", callback_data="adm:users"),
         InlineKeyboardButton("🚫 Ban User", callback_data="adm:ban")],
        [InlineKeyboardButton("🔓 Unban User", callback_data="adm:unban"),
         InlineKeyboardButton("👮 Add Admin", callback_data="adm:addadmin")],
        [InlineKeyboardButton("➖ Remove Admin", callback_data="adm:removeadmin"),
         InlineKeyboardButton("📊 Statistics", callback_data="adm:stats")],
        [InlineKeyboardButton("📢 Broadcast", callback_data="adm:broadcast"),
         InlineKeyboardButton("📡 Force Join", callback_data="adm:force")],
        [InlineKeyboardButton("🟢 Bot ON", callback_data="adm:boton"),
         InlineKeyboardButton("🔴 Bot OFF", callback_data="adm:botoff")],
        [InlineKeyboardButton("💳 Add Credits", callback_data="adm:addcredits"),
         InlineKeyboardButton("➖ Deduct Credits", callback_data="adm:deduct")],
        [InlineKeyboardButton("🎟 Create Redeem Code", callback_data="adm:redeem"),
         InlineKeyboardButton("📋 Redeem Codes", callback_data="adm:codes")],
        [InlineKeyboardButton("🎁 Referral Reward", callback_data="adm:reward"),
         InlineKeyboardButton("📞 Support Username", callback_data="adm:support")],
        [InlineKeyboardButton("🧾 Recent Orders", callback_data="adm:orders")],
    ])


async def save_user(update):
    u = update.effective_user
    with db() as con:
        con.execute("""
        INSERT INTO users(user_id,first_name,username,joined_at)
        VALUES(?,?,?,?)
        ON CONFLICT(user_id) DO UPDATE SET
        first_name=excluded.first_name, username=excluded.username
        """, (u.id, u.first_name or "", u.username or "", stamp()))


async def admin_notify(context, message):
    with db() as con:
        ids = [r["user_id"] for r in con.execute("SELECT user_id FROM admins")]
    for aid in ids:
        try:
            await context.bot.send_message(aid, message, parse_mode=ParseMode.HTML)
        except Exception as e:
            log.warning("Admin notification failed for %s: %s", aid, e)


async def check_force_join(user_id, context):
    with db() as con:
        channels = con.execute(
            "SELECT channel,invite_link FROM force_channels"
        ).fetchall()
    missing = []
    for row in channels:
        channel = row["channel"]
        try:
            member = await context.bot.get_chat_member(channel, user_id)
            if member.status in ("left", "kicked"):
                missing.append((channel, row["invite_link"]))
        except Exception:
            missing.append((channel, row["invite_link"]))
    return missing


async def gate(update, context):
    uid = update.effective_user.id
    if is_banned(uid) and not is_admin(uid):
        await update.effective_message.reply_text("🚫 Aapka access admin ne disable kiya hai.")
        return False
    if setting("bot_enabled", "1") != "1" and not is_admin(uid):
        await update.effective_message.reply_text("🔴 Bot maintenance mode mein hai.")
        return False
    if not is_admin(uid):
        missing = await check_force_join(uid, context)
        if missing:
            buttons = []
            for channel, invite in missing:
                link = invite or (
                    "https://t.me/" + channel.lstrip("@")
                    if channel.startswith("@") else ""
                )
                if link:
                    buttons.append([InlineKeyboardButton("📢 Join Channel", url=link)])
            buttons.append([InlineKeyboardButton("✅ Joined — Check Again", callback_data="checkjoin")])
            await update.effective_message.reply_text(
                "📡 Bot use karne ke liye pehle required channel join karein.",
                reply_markup=InlineKeyboardMarkup(buttons)
            )
            return False
    return True


def media_info(msg):
    if msg.document:
        m = msg.document
        return m.file_id, "document", m.file_name or "file", m.file_size or 0
    if msg.photo:
        m = msg.photo[-1]
        return m.file_id, "photo", "photo.jpg", m.file_size or 0
    if msg.video:
        m = msg.video
        return m.file_id, "video", m.file_name or "video", m.file_size or 0
    if msg.audio:
        m = msg.audio
        return m.file_id, "audio", m.file_name or "audio", m.file_size or 0
    if msg.animation:
        m = msg.animation
        return m.file_id, "animation", m.file_name or "animation", m.file_size or 0
    if msg.voice:
        m = msg.voice
        return m.file_id, "voice", "voice.ogg", m.file_size or 0
    return None


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await save_user(update)
    u = update.effective_user
    if context.args and context.args[0].startswith("ref"):
        raw = context.args[0][3:]
        if raw.isdigit() and int(raw) != u.id:
            referrer = int(raw)
            with db() as con:
                exists = con.execute(
                    "SELECT 1 FROM referrals WHERE referred_id=?", (u.id,)
                ).fetchone()
                valid = con.execute(
                    "SELECT 1 FROM users WHERE user_id=?", (referrer,)
                ).fetchone()
                if not exists and valid:
                    reward = int(setting("referral_reward", str(REFERRAL_REWARD_DEFAULT)))
                    con.execute(
                        "INSERT INTO referrals(referrer_id,referred_id,reward,created_at) VALUES(?,?,?,?)",
                        (referrer, u.id, reward, stamp())
                    )
                    con.execute(
                        "UPDATE users SET credits=credits+? WHERE user_id=?",
                        (reward, referrer)
                    )
                    con.execute(
                        "INSERT INTO credit_log(user_id,amount,reason,created_at) VALUES(?,?,?,?)",
                        (referrer, reward, "Referral reward", stamp())
                    )
                    count = con.execute(
                        "SELECT COUNT(*) FROM referrals WHERE referrer_id=?", (referrer,)
                    ).fetchone()[0]
                    if count >= REFERRALS_FOR_UNLIMITED:
                        con.execute(
                            "UPDATE users SET unlimited=1 WHERE user_id=?", (referrer,)
                        )
                    await admin_notify(
                        context,
                        f"🎁 Referral: <code>{referrer}</code> invited <code>{u.id}</code> "
                        f"(total: {count})"
                    )

    name = esc(u.first_name or "there")
    await update.message.reply_text(
        f"👋 Welcome to the File Store, <b>{name}</b>!\n\n"
        "📁 Browse Files — tools dekhein.\n"
        "🔎 Search Files — naam se search karein.\n"
        "👤 My Profile — account details.\n"
        "🎁 Refer & Earn — 5 referrals par permanent unlimited access.\n"
        "🎟 Redeem Code — code se credits hasil karein.\n"
        "🎉 Bonus — daily bonus claim karein.\n"
        "👛 Wallet — credits balance.\n"
        "🧾 My Orders — order details.\n"
        "📞 Support — owner se contact.",
        parse_mode=ParseMode.HTML,
        reply_markup=user_keyboard(u.id)
    )
    if not is_admin(u.id):
        missing = await check_force_join(u.id, context)
        if missing:
            buttons = []
            for channel, invite in missing:
                link = invite or ("https://t.me/" + channel.lstrip("@") if channel.startswith("@") else "")
                if link:
                    buttons.append([InlineKeyboardButton("📢 Join Channel", url=link)])
            buttons.append([InlineKeyboardButton("✅ Joined — Check Again", callback_data="checkjoin")])
            await update.message.reply_text(
                "📡 Bot use karne ke liye pehle channel join karein:",
                reply_markup=InlineKeyboardMarkup(buttons)
            )


async def help_command(update, context):
    if not await gate(update, context):
        return
    await update.effective_message.reply_text(
        "ℹ️ <b>HELP</b>\n\n"
        "• /start — main menu\n• /files — browse tools\n"
        "• /search keyword — search tools\n• /profile — profile\n"
        "• /orders — your orders\n• /admin — admin panel\n"
        "• /redeem CODE — redeem credits\n\n"
        "Tool select karne par file deliver hogi aur order history save hogi.",
        parse_mode=ParseMode.HTML, reply_markup=user_keyboard(update.effective_user.id)
    )


async def show_files(message, page=0, keyword=None, edit=False):
    offset = page * PAGE_SIZE
    with db() as con:
        if keyword:
            where = "WHERE title LIKE ? OR description LIKE ? OR file_name LIKE ?"
            args = (f"%{keyword}%",) * 3
            total = con.execute(f"SELECT COUNT(*) FROM files {where}", args).fetchone()[0]
            rows = con.execute(
                f"SELECT id,title,price FROM files {where} ORDER BY id DESC LIMIT ? OFFSET ?",
                args + (PAGE_SIZE, offset)
            ).fetchall()
        else:
            total = con.execute("SELECT COUNT(*) FROM files").fetchone()[0]
            rows = con.execute(
                "SELECT id,title,price FROM files ORDER BY id DESC LIMIT ? OFFSET ?",
                (PAGE_SIZE, offset)
            ).fetchall()
    if not rows:
        msg = "📭 Store abhi empty hai." if total == 0 else "Is page par tools nahi hain."
        await (message.edit_text(msg) if edit else message.reply_text(msg))
        return
    buttons = [[InlineKeyboardButton(
        f"📦 {r['title'][:32]} · {'Free' if r['price']==0 else str(r['price'])+' cr'}",
        callback_data=f"file:{r['id']}"
    )] for r in rows]
    nav = []
    if page:
        nav.append(InlineKeyboardButton("⬅️ Previous", callback_data=f"pg:{page-1}"))
    if (page + 1) * PAGE_SIZE < total:
        nav.append(InlineKeyboardButton("Next ➡️", callback_data=f"pg:{page+1}"))
    if nav:
        buttons.append(nav)
    title = "🔎 <b>SEARCH RESULTS</b>" if keyword else "📁 <b>BROWSE TOOLS</b>"
    body = f"{title}\nTotal tools: {total}\n\nTool select karein:"
    markup = InlineKeyboardMarkup(buttons)
    if edit:
        await message.edit_text(body, reply_markup=markup, parse_mode=ParseMode.HTML)
    else:
        await message.reply_text(body, reply_markup=markup, parse_mode=ParseMode.HTML)


async def deliver_file(message, row):
    caption = f"📦 {esc(row['title'])}"
    if row["description"]:
        caption += f"\n\n📝 {esc(row['description'])}"
    methods = {
        "document": message.reply_document,
        "photo": message.reply_photo,
        "video": message.reply_video,
        "audio": message.reply_audio,
        "animation": message.reply_animation,
        "voice": message.reply_voice,
    }
    method = methods.get(row["file_type"])
    if not method:
        raise ValueError("Unsupported file type")
    await method(row["file_id"], caption=caption, parse_mode=ParseMode.HTML)


async def profile(update, context):
    u = update.effective_user
    with db() as con:
        r = con.execute("SELECT * FROM users WHERE user_id=?", (u.id,)).fetchone()
        orders_n = con.execute("SELECT COUNT(*) FROM orders WHERE user_id=?", (u.id,)).fetchone()[0]
        refs = con.execute("SELECT COUNT(*) FROM referrals WHERE referrer_id=?", (u.id,)).fetchone()[0]
    unlimited = bool(r and r["unlimited"])
    await update.effective_message.reply_text(
        "👤 <b>MY PROFILE</b>\n\n"
        f"Name: {esc(u.first_name)}\nUsername: @{esc(u.username or '-')}\n"
        f"User ID: <code>{u.id}</code>\nWallet: <b>{r['credits'] if r else 0}</b> credits\n"
        f"Orders: {orders_n}\nReferrals: {refs}/5\n"
        f"Access: {'♾ Permanent Unlimited' if unlimited else 'Standard'}\n"
        f"Joined: {r['joined_at'][:10] if r else '-'}",
        parse_mode=ParseMode.HTML
    )


async def wallet(update, context):
    with db() as con:
        r = con.execute("SELECT credits,unlimited FROM users WHERE user_id=?",
                        (update.effective_user.id,)).fetchone()
    await update.effective_message.reply_text(
        f"👛 Wallet balance: <b>{r['credits'] if r else 0} credits</b>\n"
        f"Access: {'♾ Unlimited' if r and r['unlimited'] else 'Standard'}",
        parse_mode=ParseMode.HTML
    )


async def refer(update, context):
    u = update.effective_user
    me = await context.bot.get_me()
    with db() as con:
        count = con.execute(
            "SELECT COUNT(*) FROM referrals WHERE referrer_id=?", (u.id,)
        ).fetchone()[0]
        row = con.execute("SELECT unlimited FROM users WHERE user_id=?", (u.id,)).fetchone()
    link = f"https://t.me/{me.username}?start=ref{u.id}"
    reward = setting("referral_reward", str(REFERRAL_REWARD_DEFAULT))
    await update.effective_message.reply_text(
        "🎁 <b>REFER &amp; EARN</b>\n\n"
        f"Your link:\n<code>{link}</code>\n\n"
        f"Successful referrals: {count}/5\n"
        f"Reward per referral: {reward} credits\n"
        f"Permanent unlimited access: {'UNLOCKED ✅' if row and row['unlimited'] else 'Locked'}",
        parse_mode=ParseMode.HTML
    )


async def bonus(update, context):
    uid = update.effective_user.id
    amount = int(setting("daily_bonus", str(DAILY_BONUS)))
    if amount <= 0:
        await update.effective_message.reply_text("🎉 Daily bonus disabled hai.")
        return
    today = date.today().isoformat()
    try:
        with db() as con:
            con.execute(
                "INSERT INTO bonus_claims(user_id,claim_date,credits) VALUES(?,?,?)",
                (uid, today, amount)
            )
            con.execute("UPDATE users SET credits=credits+? WHERE user_id=?", (amount, uid))
            con.execute(
                "INSERT INTO credit_log(user_id,amount,reason,created_at) VALUES(?,?,?,?)",
                (uid, amount, "Daily bonus", stamp())
            )
    except sqlite3.IntegrityError:
        await update.effective_message.reply_text("⏳ Aaj ka bonus pehle hi claim kar chuke hain.")
        return
    await update.effective_message.reply_text(f"🎉 Bonus claimed: +{amount} credits!")


async def history(update, context):
    uid = update.effective_user.id
    with db() as con:
        orders = con.execute(
            "SELECT * FROM orders WHERE user_id=? ORDER BY id DESC LIMIT 20", (uid,)
        ).fetchall()
        credits = con.execute(
            "SELECT * FROM credit_log WHERE user_id=? ORDER BY id DESC LIMIT 20", (uid,)
        ).fetchall()
    lines = ["📜 <b>MY HISTORY</b>", "\n<b>🧾 Orders / Downloads</b>"]
    lines += [
        f"• #{r['id']} {esc(r['file_title'])} — {esc(r['status'])} ({r['created_at'][:10]})"
        for r in orders
    ] or ["• No orders yet."]
    lines.append("\n<b>💳 Credit activity</b>")
    lines += [
        f"• {r['amount']:+d} — {esc(r['reason'])} ({r['created_at'][:10]})"
        for r in credits
    ] or ["• No credit activity."]
    await update.effective_message.reply_text("\n".join(lines), parse_mode=ParseMode.HTML)


async def orders_command(update, context):
    uid = update.effective_user.id
    with db() as con:
        rows = con.execute(
            "SELECT * FROM orders WHERE user_id=? ORDER BY id DESC LIMIT 30", (uid,)
        ).fetchall()
    if not rows:
        await update.effective_message.reply_text("🧾 Abhi koi order nahi hai.")
        return
    lines = ["🧾 <b>MY ORDERS</b>"]
    for r in rows:
        lines.append(
            f"\n<b>Order #{r['id']}</b>\n{esc(r['file_title'])}\n"
            f"Status: {esc(r['status'])}\nDate: {r['created_at'][:10]}\n"
            f"Credits: {r['credits_charged']}"
        )
    await update.effective_message.reply_text("\n".join(lines), parse_mode=ParseMode.HTML)


async def redeem(update, context, code=None):
    if not await gate(update, context):
        return
    code = (code or (context.args[0] if context.args else "")).strip().upper()
    if not code:
        context.user_data["action"] = "redeem"
        await update.effective_message.reply_text("🎟 Apna redeem code bhejein:")
        return
    uid = update.effective_user.id
    with db() as con:
        row = con.execute("SELECT * FROM redeem_codes WHERE code=?", (code,)).fetchone()
        if not row:
            await update.effective_message.reply_text("❌ Invalid redeem code.")
            return
        if row["expires_at"] and row["expires_at"] < stamp():
            await update.effective_message.reply_text("⌛ Ye code expire ho chuka hai.")
            return
        if row["uses"] >= row["max_uses"]:
            await update.effective_message.reply_text("❌ Is code ki usage limit complete ho gayi.")
            return
        try:
            con.execute(
                "INSERT INTO redeem_claims(code,user_id,claimed_at) VALUES(?,?,?)",
                (code, uid, stamp())
            )
        except sqlite3.IntegrityError:
            await update.effective_message.reply_text("⚠️ Aap ye code pehle use kar chuke hain.")
            return
        con.execute("UPDATE redeem_codes SET uses=uses+1 WHERE code=?", (code,))
        con.execute("UPDATE users SET credits=credits+? WHERE user_id=?", (row["credits"], uid))
        con.execute(
            "INSERT INTO credit_log(user_id,amount,reason,created_at) VALUES(?,?,?,?)",
            (uid, row["credits"], f"Redeem code {code}", stamp())
        )
    context.user_data.pop("action", None)
    await update.effective_message.reply_text(
        f"✅ Code redeemed! +{row['credits']} credits wallet mein add ho gaye."
    )


async def add_order(user, row, context, charged):
    with db() as con:
        cur = con.execute(
            "INSERT INTO orders(user_id,file_id,file_title,credits_charged,status,created_at) "
            "VALUES(?,?,?,?,?,?)",
            (user.id, row["id"], row["title"], charged, "delivered", stamp())
        )
        oid = cur.lastrowid
    uname = "@" + user.username if user.username else "No username"
    await admin_notify(
        context,
        "🧾 <b>NEW ORDER / DOWNLOAD</b>\n"
        f"Order: <code>#{oid}</code>\nUser: {esc(user.first_name)} ({esc(uname)})\n"
        f"User ID: <code>{user.id}</code>\nTool: <b>{esc(row['title'])}</b>\n"
        f"Credits: {charged}\nStatus: ✅ Delivered"
    )


async def admin_panel(update, context):
    if not is_admin(update.effective_user.id):
        await update.effective_message.reply_text("⛔ Admin only.")
        return
    await update.effective_message.reply_text(
        "🛠 <b>ADMIN CONTROL PANEL</b>\nSelect an option:",
        parse_mode=ParseMode.HTML, reply_markup=admin_markup()
    )


async def admin_action(q, context):
    action = q.data.split(":", 1)[1]
    uid = q.from_user.id
    if not is_admin(uid):
        await q.answer("Admin only.", show_alert=True)
        return
    prompts = {
        "add": "Tool upload karne ke liye file bhejein. Agla message format: title | price | description",
        "delete": "Delete karne ke liye Tool ID bhejein:",
        "edit": "Tool ID aur new price bhejein: ID | PRICE",
        "addadmin": "Dost ka Telegram numeric User ID bhejein:",
        "removeadmin": "Remove karne ke liye admin ka numeric User ID bhejein:",
        "ban": "Ban karne ke liye user ID bhejein:",
        "unban": "Unban karne ke liye user ID bhejein:",
        "addcredits": "User ID aur credits bhejein: USER_ID | AMOUNT",
        "deduct": "User ID aur credits bhejein: USER_ID | AMOUNT",
        "broadcast": "Broadcast message bhejein:",
        "reward": "Har referral ka reward credits mein bhejein:",
        "support": "Support username bhejein, misal: @username",
        "force": "Channel add karein: @channel | https://t.me/channel\nRemove: remove @channel",
        "redeem": "Redeem code banayein: CREDITS | MAX_USES | DAYS\nExample: 50 | 100 | 30\nDAYS=0 means no expiry.",
    }
    if action in ("boton", "botoff"):
        set_setting("bot_enabled", "1" if action == "boton" else "0")
        await q.edit_message_text("✅ Bot ON." if action == "boton" else "🔴 Bot OFF.")
        return
    if action == "stats":
        with db() as con:
            users = con.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            tools = con.execute("SELECT COUNT(*) FROM files").fetchone()[0]
            orders = con.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
            codes = con.execute("SELECT COUNT(*) FROM redeem_codes").fetchone()[0]
        await q.edit_message_text(
            f"📊 <b>STATISTICS</b>\nUsers: {users}\nTools: {tools}\nOrders: {orders}\nRedeem codes: {codes}",
            parse_mode=ParseMode.HTML
        )
        return
    if action == "users":
        with db() as con:
            rows = con.execute(
                "SELECT user_id,first_name,username,credits,unlimited FROM users ORDER BY joined_at DESC LIMIT 30"
            ).fetchall()
        lines = ["👥 <b>RECENT USERS</b>"]
        lines += [
            f"• <code>{r['user_id']}</code> {esc(r['first_name'])} "
            f"@{esc(r['username'] or '-')} | {r['credits']} cr | "
            f"{'Unlimited' if r['unlimited'] else 'Standard'}"
            for r in rows
        ] or ["No users."]
        await q.edit_message_text("\n".join(lines), parse_mode=ParseMode.HTML)
        return
    if action == "manage":
        await show_admin_tools(q.message, page=0, edit=True)
        return
    if action == "orders":
        with db() as con:
            rows = con.execute("SELECT id,user_id,file_title,status FROM orders ORDER BY id DESC LIMIT 15").fetchall()
        lines = ["🧾 <b>RECENT ORDERS</b>"]
        lines += [f"#{r['id']} | {r['user_id']} | {esc(r['file_title'])} | {esc(r['status'])}" for r in rows] or ["No orders."]
        await q.edit_message_text("\n".join(lines), parse_mode=ParseMode.HTML)
        return
    if action == "codes":
        with db() as con:
            rows = con.execute("SELECT code,credits,uses,max_uses,expires_at FROM redeem_codes ORDER BY created_at DESC LIMIT 20").fetchall()
        lines = ["🎟 <b>RECENT REDEEM CODES</b>"]
        lines += [
            f"<code>{esc(r['code'])}</code> — {r['credits']} cr | "
            f"{r['uses']}/{r['max_uses']} uses | expiry: {esc(r['expires_at'] or 'Never')}"
            for r in rows
        ] or ["No codes."]
        await q.edit_message_text("\n".join(lines), parse_mode=ParseMode.HTML)
        return
    context.user_data["action"] = action
    await q.edit_message_text(prompts.get(action, "Input bhejein:"))


async def handle_admin_input(update, context, text):
    action = context.user_data.get("action")
    uid = update.effective_user.id
    if not action or not is_admin(uid):
        return False
    try:
        if action == "add":
            media = media_info(update.message)
            if not media:
                await update.message.reply_text("Pehle document/photo/video/audio bhejein.")
                return True
            context.user_data["pending_media"] = media
            context.user_data["action"] = "add_details"
            await update.message.reply_text("Ab title | price | description bhejein. Example: My Tool | 10 | Useful tool")
            return True
        if action == "add_details":
            media = context.user_data.pop("pending_media", None)
            parts = [x.strip() for x in text.split("|", 2)]
            if not media or len(parts) < 2 or not parts[1].isdigit():
                await update.message.reply_text("Format: title | price | description")
                return True
            with db() as con:
                con.execute(
                    "INSERT INTO files(title,description,price,file_id,file_type,file_name,file_size,added_by,added_at) "
                    "VALUES(?,?,?,?,?,?,?,?,?)",
                    (parts[0], parts[2] if len(parts) > 2 else "", int(parts[1]),
                     *media, uid, stamp())
                )
            context.user_data.pop("action", None)
            await update.message.reply_text("✅ Tool store mein add ho gaya.")
            return True
        if action == "delete":
            if not text.isdigit():
                raise ValueError()
            with db() as con:
                cur = con.execute("DELETE FROM files WHERE id=?", (int(text),))
            await update.message.reply_text("✅ Deleted." if cur.rowcount else "Tool ID nahi mila.")
        elif action == "edit":
            p = [x.strip() for x in text.split("|")]
            if len(p) != 2 or not all(x.isdigit() for x in p):
                raise ValueError()
            with db() as con:
                cur = con.execute("UPDATE files SET price=? WHERE id=?", (int(p[1]), int(p[0])))
            await update.message.reply_text("✅ Price updated." if cur.rowcount else "Tool ID nahi mila.")
        elif action in ("addadmin", "removeadmin", "ban", "unban"):
            if not text.isdigit():
                raise ValueError()
            target = int(text)
            if target == uid and action == "removeadmin":
                await update.message.reply_text("Aap apne aap ko remove nahi kar sakte.")
                return True
            with db() as con:
                if action == "addadmin":
                    con.execute("INSERT OR IGNORE INTO admins(user_id,added_at) VALUES(?,?)", (target, stamp()))
                    reply = f"✅ {target} admin ban gaya."
                elif action == "removeadmin":
                    con.execute("DELETE FROM admins WHERE user_id=?", (target,))
                    reply = f"✅ {target} admin list se remove ho gaya."
                elif action == "ban":
                    con.execute("UPDATE users SET banned=1 WHERE user_id=?", (target,))
                    reply = f"🚫 {target} banned."
                else:
                    con.execute("UPDATE users SET banned=0 WHERE user_id=?", (target,))
                    reply = f"✅ {target} unbanned."
            await update.message.reply_text(reply)
        elif action in ("addcredits", "deduct"):
            p = [x.strip() for x in text.split("|")]
            if len(p) != 2 or not all(x.isdigit() for x in p):
                raise ValueError()
            target, amount = int(p[0]), int(p[1])
            if amount <= 0:
                raise ValueError()
            delta = amount if action == "addcredits" else -amount
            with db() as con:
                con.execute("UPDATE users SET credits=MAX(0,credits+?) WHERE user_id=?", (delta, target))
                con.execute(
                    "INSERT INTO credit_log(user_id,amount,reason,created_at) VALUES(?,?,?,?)",
                    (target, delta, "Admin credit adjustment", stamp())
                )
            await update.message.reply_text("✅ Credits updated.")
        elif action == "broadcast":
            with db() as con:
                ids = [r["user_id"] for r in con.execute("SELECT user_id FROM users WHERE banned=0")]
            sent = 0
            for target in ids:
                try:
                    await context.bot.send_message(target, text)
                    sent += 1
                except Exception:
                    pass
            await update.message.reply_text(f"📢 Broadcast complete: {sent}/{len(ids)} sent.")
        elif action == "reward":
            if not text.isdigit():
                raise ValueError()
            set_setting("referral_reward", int(text))
            await update.message.reply_text("✅ Referral reward updated.")
        elif action == "support":
            if not text.startswith("@"):
                raise ValueError()
            set_setting("support_username", text)
            await update.message.reply_text("✅ Support username updated.")
        elif action == "force":
            if text.lower().startswith("remove "):
                channel = text[7:].strip()
                with db() as con:
                    con.execute("DELETE FROM force_channels WHERE channel=?", (channel,))
                await update.message.reply_text("✅ Force-join channel removed.")
            else:
                p = [x.strip() for x in text.split("|", 1)]
                channel = p[0]
                invite = p[1] if len(p) > 1 else (
                    "https://t.me/" + channel.lstrip("@") if channel.startswith("@") else ""
                )
                if not channel or not invite:
                    raise ValueError()
                with db() as con:
                    con.execute(
                        "INSERT INTO force_channels(channel,invite_link) VALUES(?,?) "
                        "ON CONFLICT(channel) DO UPDATE SET invite_link=excluded.invite_link",
                        (channel, invite)
                    )
                await update.message.reply_text(
                    "✅ Channel added. Bot ko channel ka admin banayein taake membership check ho sake."
                )
        elif action == "redeem":
            p = [x.strip() for x in text.split("|")]
            if len(p) != 3 or not all(x.isdigit() for x in p):
                raise ValueError()
            credits, max_uses, days = map(int, p)
            if credits <= 0 or max_uses <= 0 or days < 0:
                raise ValueError()
            code = secrets.token_hex(4).upper()
            expiry = ""
            if days:
                expiry = (datetime.now(timezone.utc).replace(microsecond=0)
                          + __import__("datetime").timedelta(days=days)).isoformat()
            with db() as con:
                con.execute(
                    "INSERT INTO redeem_codes(code,credits,max_uses,expires_at,created_by,created_at) "
                    "VALUES(?,?,?,?,?,?)",
                    (code, credits, max_uses, expiry, uid, stamp())
                )
            await update.message.reply_text(
                f"🎟 <b>Redeem code created</b>\nCode: <code>{code}</code>\n"
                f"Credits: {credits}\nMax uses: {max_uses}\nExpiry: {expiry or 'Never'}",
                parse_mode=ParseMode.HTML
            )
        context.user_data.pop("action", None)
        return True
    except (ValueError, sqlite3.Error):
        await update.message.reply_text("❌ Format ghalat hai. Admin Panel se dobara option select karein.")
        return True


async def on_callback(update, context):
    q = update.callback_query
    await q.answer()
    data = q.data
    uid = q.from_user.id
    if data == "checkjoin":
        missing = await check_force_join(uid, context)
        if missing:
            await q.answer("Abhi channel join complete nahi hua.", show_alert=True)
            return
        await q.message.reply_text("✅ Join verify ho gaya. Menu use karein.", reply_markup=user_keyboard(uid))
        return
    if data == "adm:back":
        await q.edit_message_text("🛠 <b>ADMIN CONTROL PANEL</b>\\nSelect an option:",
                                  parse_mode=ParseMode.HTML, reply_markup=admin_markup())
        return
    if data.startswith("admtools:"):
        if not is_admin(uid):
            await q.answer("Admin only.", show_alert=True)
            return
        await show_admin_tools(q.message, int(data.split(":")[1]), edit=True)
        return
    if data.startswith("tooldelete:"):
        if not is_admin(uid):
            await q.answer("Admin only.", show_alert=True)
            return
        tool_id = int(data.split(":")[1])
        with db() as con:
            row = con.execute("SELECT title FROM files WHERE id=?", (tool_id,)).fetchone()
        if not row:
            await q.answer("Tool pehle hi delete ho chuka hai.", show_alert=True)
            await show_admin_tools(q.message, 0, edit=True)
            return
        await q.edit_message_text(
            f"⚠️ Kya aap <b>{esc(row['title'])}</b> delete karna chahte hain?",
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("✅ Yes, Delete", callback_data=f"delconfirm:{tool_id}"),
                 InlineKeyboardButton("❌ Cancel", callback_data="delcancel")]
            ])
        )
        return
    if data.startswith("delconfirm:"):
        if not is_admin(uid):
            await q.answer("Admin only.", show_alert=True)
            return
        tool_id = int(data.split(":")[1])
        with db() as con:
            cur = con.execute("DELETE FROM files WHERE id=?", (tool_id,))
        await q.answer("Tool delete ho gaya." if cur.rowcount else "Tool nahi mila.")
        await show_admin_tools(q.message, 0, edit=True)
        return
    if data == "delcancel":
        if not is_admin(uid):
            await q.answer("Admin only.", show_alert=True)
            return
        await show_admin_tools(q.message, 0, edit=True)
        return
    if data.startswith("adm:"):
        await admin_action(q, context)
        return
    if data.startswith("pg:"):
        await show_files(q.message, int(data.split(":")[1]), edit=True)
        return
    if data.startswith("file:"):
        if not await gate(update, context):
            return
        fid = int(data.split(":")[1])
        with db() as con:
            row = con.execute("SELECT * FROM files WHERE id=?", (fid,)).fetchone()
            user = con.execute("SELECT credits,unlimited FROM users WHERE user_id=?", (uid,)).fetchone()
        if not row:
            await q.message.reply_text("Tool available nahi hai.")
            return
        price = int(row["price"])
        unlimited = bool(user and user["unlimited"])
        if price > 0 and not unlimited and (not user or user["credits"] < price):
            await q.message.reply_text(
                f"❌ Credits kam hain. Price: {price}, balance: {user['credits'] if user else 0}"
            )
            return
        try:
            await deliver_file(q.message, row)
            if price > 0 and not unlimited:
                with db() as con:
                    con.execute("UPDATE users SET credits=credits-? WHERE user_id=?", (price, uid))
                    con.execute(
                        "INSERT INTO credit_log(user_id,amount,reason,created_at) VALUES(?,?,?,?)",
                        (uid, -price, f"Purchase: {row['title']}", stamp())
                    )
            await add_order(q.from_user, row, context, 0 if unlimited else price)
        except Exception as e:
            log.exception("Delivery failed: %s", e)
            await q.message.reply_text("❌ File deliver nahi ho saki. Admin ko inform kar diya gaya hai.")
        return


async def text_router(update, context):
    if not update.message or not update.effective_user:
        return
    text = (update.message.text or "").strip()
    if context.user_data.get("action"):
        if await handle_admin_input(update, context, text):
            return
        if context.user_data.get("action") == "redeem":
            await redeem(update, context, text)
            return
    if text == "🛠 Admin Panel":
        await admin_panel(update, context)
    elif text == "📁 Browse Files":
        if await gate(update, context):
            await show_files(update.message)
    elif text == "🔎 Search Files":
        if await gate(update, context):
            context.user_data["action"] = "search"
            await update.message.reply_text("Search keyword bhejein:")
    elif context.user_data.get("action") == "search":
        context.user_data.pop("action", None)
        if await gate(update, context):
            await show_files(update.message, keyword=text)
    elif text == "👤 My Profile":
        if await gate(update, context):
            await profile(update, context)
    elif text == "🎁 Refer & Earn":
        if await gate(update, context):
            await refer(update, context)
    elif text == "🎉 Bonus":
        if await gate(update, context):
            await bonus(update, context)
    elif text == "👛 Wallet":
        if await gate(update, context):
            await wallet(update, context)
    elif text == "📜 My History":
        if await gate(update, context):
            await history(update, context)
    elif text == "🧾 My Orders":
        if await gate(update, context):
            await orders_command(update, context)
    elif text == "🎟 Redeem Code":
        await redeem(update, context)
    elif text == "📊 Store Stats":
        if await gate(update, context):
            with db() as con:
                tools = con.execute("SELECT COUNT(*) FROM files").fetchone()[0]
            await update.message.reply_text(f"📊 Available tools: {tools}")
    elif text == "📞 Support":
        support = setting("support_username", SUPPORT_USERNAME)
        await update.message.reply_text(f"📞 Support: {support}")
    elif text == "ℹ️ Help":
        await help_command(update, context)


async def search_command(update, context):
    if not await gate(update, context):
        return
    keyword = " ".join(context.args).strip()
    if not keyword:
        context.user_data["action"] = "search"
        await update.message.reply_text("Search keyword bhejein:")
    else:
        await show_files(update.message, keyword=keyword)


async def error_handler(update, context):
    log.exception("Unhandled error", exc_info=context.error)


def main():
    if not BOT_TOKEN or BOT_TOKEN == "PASTE_BOT_TOKEN_HERE":
        raise RuntimeError("BOT_TOKEN environment variable set karein.")
    init_db()
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("files", lambda u, c: show_files(u.message)))
    app.add_handler(CommandHandler("search", search_command))
    app.add_handler(CommandHandler("profile", profile))
    app.add_handler(CommandHandler("orders", orders_command))
    app.add_handler(CommandHandler("redeem", redeem))
    app.add_handler(CommandHandler("admin", admin_panel))
    app.add_handler(CallbackQueryHandler(on_callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_router))
    app.add_handler(MessageHandler(
        (filters.Document.ALL | filters.PHOTO | filters.VIDEO | filters.AUDIO |
         filters.ANIMATION | filters.VOICE) & filters.ChatType.PRIVATE,
        lambda u, c: handle_admin_input(u, c, "") if c.user_data.get("action") == "add" and is_admin(u.effective_user.id) else None
    ))
    app.add_error_handler(error_handler)
    log.info("File Store Bot started")
    app.run_polling()


if __name__ == "__main__":
    main()
