"""ARSLAN TOOLS BOT - upgraded single-file edition.
Requires the existing config.py (BOT_TOKEN, ADMIN_ID, optional DB_PATH, OWNER_USERNAME).
Compatible with python-telegram-bot 21.x/22.x. Existing categories/tools/users data is preserved.
"""
import logging, sqlite3, secrets, string, time, os
from html import escape
from urllib.parse import urlparse

try:
    import config
except ImportError:
    # Environment variables can be used when no config.py file is present.
    class config:
        pass
from telegram import Update, ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.constants import ParseMode
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, ContextTypes, filters

BOT_TOKEN = (os.getenv("BOT_TOKEN", "").strip() or str(getattr(config, "BOT_TOKEN", "")).strip())
OWNER_ID = int(os.getenv("ADMIN_ID", str(getattr(config, "ADMIN_ID", 9260949324))).strip())
DB = os.getenv("DB_PATH", getattr(config, 'DB_PATH', 'arslan_tools.db'))
OWNER_USERNAME = os.getenv("OWNER_USERNAME", str(getattr(config, 'OWNER_USERNAME', ''))).strip().lstrip('@')
logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')
log = logging.getLogger('arslan-tools')

# Exact user menu requested by the owner. All buttons have handlers below.
MENU = [
    [KeyboardButton('📂 Browse Files'), KeyboardButton('🔎 Search Files')],
    [KeyboardButton('👤 My Profile'), KeyboardButton('🎁 Refer & Earn')],
    [KeyboardButton('🎉 Bonus'), KeyboardButton('👛 Wallet')],
    [KeyboardButton('📜 My History'), KeyboardButton('🧾 My Orders')],
    [KeyboardButton('📊 Store Stats')],
    [KeyboardButton('📞 Support'), KeyboardButton('ℹ️ Help')],
    [KeyboardButton('🎟️ Redeem Code')],
]
ADMIN_MENU = [
    [InlineKeyboardButton('➕ Add Tool', callback_data='a:add'), InlineKeyboardButton('🛠 Manage Tools', callback_data='a:tools')],
    [InlineKeyboardButton('📂 Add Category', callback_data='a:category')],
    [InlineKeyboardButton('🗑 Delete Tool', callback_data='a:delete'), InlineKeyboardButton('✏️ Edit Tool', callback_data='a:edit')],
    [InlineKeyboardButton('👮 Add Admin', callback_data='a:addadmin'), InlineKeyboardButton('➖ Remove Admin', callback_data='a:deladmin')],
    [InlineKeyboardButton('👥 All Users', callback_data='a:users'), InlineKeyboardButton('🚫 Ban/Unban', callback_data='a:ban')],
    [InlineKeyboardButton('💰 Add Points', callback_data='a:addbal'), InlineKeyboardButton('➖ Deduct Points', callback_data='a:deduct')],
    [InlineKeyboardButton('🎟 Create Redeem', callback_data='a:redeem'), InlineKeyboardButton('🎁 Referral Settings', callback_data='a:ref')],
    [InlineKeyboardButton('🎉 Bonus Settings', callback_data='a:bonus'), InlineKeyboardButton('📞 Support Settings', callback_data='a:support')],
    [InlineKeyboardButton('📢 Broadcast', callback_data='a:broadcast'), InlineKeyboardButton('🔒 Force Join', callback_data='a:force')],
    [InlineKeyboardButton('🟢 Bot ON/OFF', callback_data='a:toggle'), InlineKeyboardButton('📊 Statistics', callback_data='a:stats')],
    [InlineKeyboardButton('🏠 Close', callback_data='a:close')],
]

# Conversation-like prompt state is stored per admin/user in context.user_data.
def db():
    con = sqlite3.connect(DB, timeout=30)
    con.row_factory = sqlite3.Row
    return con

def init_db():
    with db() as c:
        c.execute('CREATE TABLE IF NOT EXISTS categories(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT NOT NULL UNIQUE)')
        c.execute('''CREATE TABLE IF NOT EXISTS tools(id INTEGER PRIMARY KEY AUTOINCREMENT,category_id INTEGER,name TEXT NOT NULL,description TEXT NOT NULL,url TEXT NOT NULL)''')
        c.execute('''CREATE TABLE IF NOT EXISTS users(user_id INTEGER PRIMARY KEY,first_name TEXT,username TEXT,joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
        # Migrations keep the original data intact.
        additions = {
            'tools': [('price_points','INTEGER NOT NULL DEFAULT 0'),('file_id','TEXT'),('file_type','TEXT')],
            'users': [('points','INTEGER NOT NULL DEFAULT 0'),('referrer_id','INTEGER'),('is_banned','INTEGER NOT NULL DEFAULT 0'),('bonus_claimed','INTEGER NOT NULL DEFAULT 0')],
        }
        for table, cols in additions.items():
            have = {r['name'] for r in c.execute(f'PRAGMA table_info({table})')}
            for name, typ in cols:
                if name not in have: c.execute(f'ALTER TABLE {table} ADD COLUMN {name} {typ}')
        c.execute('CREATE TABLE IF NOT EXISTS admins(user_id INTEGER PRIMARY KEY,added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)')
        c.execute('CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INTEGER,tool_id INTEGER,tool_name TEXT,points INTEGER,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)')
        c.execute('CREATE TABLE IF NOT EXISTS point_history(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INTEGER,amount INTEGER,reason TEXT,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)')
        c.execute('CREATE TABLE IF NOT EXISTS referrals(referrer_id INTEGER, referred_id INTEGER UNIQUE, reward INTEGER,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)')
        c.execute('CREATE TABLE IF NOT EXISTS redeem_codes(code TEXT PRIMARY KEY,points INTEGER NOT NULL,max_uses INTEGER NOT NULL DEFAULT 1,uses INTEGER NOT NULL DEFAULT 0,expires_at INTEGER,active INTEGER NOT NULL DEFAULT 1)')
        c.execute('CREATE TABLE IF NOT EXISTS redemptions(code TEXT,user_id INTEGER,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,PRIMARY KEY(code,user_id))')
        c.execute('CREATE TABLE IF NOT EXISTS force_channels(chat TEXT PRIMARY KEY,invite_url TEXT)')
        c.execute("CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT NOT NULL)")
        for k,v in [('bot_enabled','1'),('referral_points','10'),('support','Not configured yet'),('bonus_points','5')]:
            c.execute('INSERT OR IGNORE INTO settings(key,value) VALUES(?,?)',(k,v))
        c.execute('INSERT OR IGNORE INTO admins(user_id) VALUES(?)',(OWNER_ID,))
        for name in ['Video Editing','AI Tools','YouTube Tools','Photo Editing','PDF & Productivity']:
            c.execute('INSERT OR IGNORE INTO categories(name) VALUES(?)',(name,))
        if c.execute('SELECT COUNT(*) FROM tools').fetchone()[0] == 0:
            seeds=[('Video Editing','CapCut','Official CapCut editor and resources.','https://www.capcut.com/'),('Video Editing','VN Video Editor','Official VN video editor website.','https://www.vlognow.me/'),('Video Editing','Canva Video','Create videos and designs with Canva.','https://www.canva.com/'),('AI Tools','ChatGPT','AI assistant for writing, learning and ideas.','https://chatgpt.com/'),('AI Tools','Adobe Firefly',"Adobe's official generative AI tools.",'https://firefly.adobe.com/'),('YouTube Tools','YouTube Studio','Manage your YouTube channel.','https://studio.youtube.com/'),('Photo Editing','remove.bg','Remove image backgrounds online.','https://www.remove.bg/'),('PDF & Productivity','iLovePDF','Online PDF tools.','https://www.ilovepdf.com/')]
            for cat,n,d,u in seeds:
                cid=c.execute('SELECT id FROM categories WHERE name=?',(cat,)).fetchone()[0]
                c.execute('INSERT INTO tools(category_id,name,description,url) VALUES(?,?,?,?)',(cid,n,d,u))

def is_admin(uid):
    if uid == OWNER_ID: return True
    with db() as c: return c.execute('SELECT 1 FROM admins WHERE user_id=?',(uid,)).fetchone() is not None

def setting(key, default=''):
    with db() as c:
        r=c.execute('SELECT value FROM settings WHERE key=?',(key,)).fetchone()
        return r['value'] if r else default

def set_setting(key,value):
    with db() as c: c.execute('INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',(key,str(value)))

def remember(u, ref=None):
    if not u: return
    with db() as c:
        exists=c.execute('SELECT user_id FROM users WHERE user_id=?',(u.id,)).fetchone()
        if not exists:
            c.execute('INSERT INTO users(user_id,first_name,username,referrer_id) VALUES(?,?,?,?)',(u.id,u.first_name or '',u.username or '',ref if ref and ref!=u.id else None))
            if ref and ref != u.id:
                reward=int(setting('referral_points','10'))
                inviter=c.execute('SELECT user_id FROM users WHERE user_id=?',(ref,)).fetchone()
                if inviter:
                    c.execute('UPDATE users SET points=points+? WHERE user_id=?',(reward,ref))
                    c.execute('INSERT INTO referrals(referrer_id,referred_id,reward) VALUES(?,?,?)',(ref,u.id,reward))
                    c.execute('INSERT INTO point_history(user_id,amount,reason) VALUES(?,?,?)',(ref,reward,'Referral reward'))
        else:
            c.execute('UPDATE users SET first_name=?,username=? WHERE user_id=?',(u.first_name or '',u.username or '',u.id))

def user_row(uid):
    with db() as c: return c.execute('SELECT * FROM users WHERE user_id=?',(uid,)).fetchone()

def add_points(uid, amount, reason):
    with db() as c:
        cur=c.execute('UPDATE users SET points=MAX(0,points+?) WHERE user_id=?',(amount,uid))
        if cur.rowcount == 0: raise ValueError('User not found. Ask the user to /start the bot first.')
        actual=int(c.execute('SELECT points FROM users WHERE user_id=?',(uid,)).fetchone()['points'])
        c.execute('INSERT INTO point_history(user_id,amount,reason) VALUES(?,?,?)',(uid,amount,reason))

def main_kb(): return ReplyKeyboardMarkup(MENU, resize_keyboard=True)
def admin_markup(): return InlineKeyboardMarkup(ADMIN_MENU)
def valid_url(s):
    try:
        p=urlparse(s); return p.scheme in ('http','https') and bool(p.netloc)
    except Exception: return False

async def send_home(update, text='⚡ <b>Arslan Tools</b>\nWelcome! Choose an option below.'):
    await update.effective_message.reply_text(text,parse_mode=ParseMode.HTML,reply_markup=main_kb())

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    ref=None
    if context.args:
        try: ref=int(context.args[0].replace('ref_',''))
        except ValueError: pass
    remember(update.effective_user,ref)
    await send_home(update)

async def admin_cmd(update,context):
    remember(update.effective_user)
    if not is_admin(update.effective_user.id): return await update.message.reply_text('⛔ Admin only.')
    await update.message.reply_text('👑 <b>ARSLAN TOOLS ADMIN PANEL</b>\nAll admins have full access.',parse_mode=ParseMode.HTML,reply_markup=admin_markup())

async def myid(update,context): await update.message.reply_text(f'Your ID: <code>{update.effective_user.id}</code>',parse_mode=ParseMode.HTML)

async def require_join(uid, context):
    with db() as c: channels=c.execute('SELECT chat,invite_url FROM force_channels').fetchall()
    missing=[]
    for r in channels:
        try:
            m=await context.bot.get_chat_member(r['chat'],uid)
            if m.status not in ('member','administrator','creator'): missing.append((r['chat'],r['invite_url']))
        except Exception: missing.append((r['chat'],r['invite_url']))
    return missing

async def gate(update,context):
    uid=update.effective_user.id
    missing=await require_join(uid,context)
    if not missing: return True
    rows=[]
    for chat,url in missing:
        if url: rows.append([InlineKeyboardButton('Join '+chat,url=url)])
    rows.append([InlineKeyboardButton('✅ Joined - Check',callback_data='checkjoin')])
    await update.effective_message.reply_text('🔒 Please join the required channel(s) to use this bot.',reply_markup=InlineKeyboardMarkup(rows))
    return False

async def browse(update,context):
    with db() as c: cats=c.execute('SELECT id,name FROM categories ORDER BY name').fetchall()
    rows=[[InlineKeyboardButton('📦 All files',callback_data='files:all')]]
    rows += [[InlineKeyboardButton('📁 '+r['name'],callback_data=f"files:cat:{r['id']}")] for r in cats]
    await update.message.reply_text('Choose a category:',reply_markup=InlineKeyboardMarkup(rows))

async def show_tools(q, category=None, search=None):
    with db() as c:
        if search:
            items=c.execute('SELECT id,name,description,price_points FROM tools WHERE name LIKE ? ORDER BY name LIMIT 30',('%'+search+'%',)).fetchall()
        elif category:
            items=c.execute('SELECT id,name,description,price_points FROM tools WHERE category_id=? ORDER BY name',(category,)).fetchall()
        else: items=c.execute('SELECT id,name,description,price_points FROM tools ORDER BY name LIMIT 50').fetchall()
    if not items: return await q.message.reply_text('No files found.')
    rows=[[InlineKeyboardButton(f"{r['name'][:35]} · {r['price_points']} pts",callback_data=f"file:{r['id']}")] for r in items]
    await q.message.reply_text('Select a file:',reply_markup=InlineKeyboardMarkup(rows))

async def callback(update,context):
    q=update.callback_query; await q.answer(); uid=q.from_user.id; data=q.data
    # Re-check access on every inline-button action; buttons can outlive the message.
    if data != 'checkjoin' and not is_admin(uid):
        row=user_row(uid)
        if row and row['is_banned']:
            return await q.answer('⛔ You are banned from using this bot.', show_alert=True)
        if setting('bot_enabled','1') != '1':
            return await q.answer('🔴 Bot is temporarily OFF.', show_alert=True)
        missing=await require_join(uid,context)
        if missing:
            rows=[[InlineKeyboardButton('Join '+chat,url=url)] for chat,url in missing if url]
            rows.append([InlineKeyboardButton('✅ Joined - Check',callback_data='checkjoin')])
            return await q.message.reply_text('🔒 Join all required channels first.',reply_markup=InlineKeyboardMarkup(rows))
    if data=='checkjoin':
        row=user_row(uid)
        if row and row['is_banned'] and not is_admin(uid): return await q.answer('⛔ You are banned.',show_alert=True)
        if setting('bot_enabled','1')!='1' and not is_admin(uid): return await q.answer('🔴 Bot is OFF.',show_alert=True)
        if await require_join(uid,context): return await q.message.reply_text('❌ You still need to join all required channels.')
        return await q.message.reply_text('✅ Membership verified.',reply_markup=main_kb())
    if data.startswith('files:'):
        if data=='files:all': return await show_tools(q)
        if data.startswith('files:cat:'): return await show_tools(q,category=int(data.split(':')[2]))
    if data.startswith('file:'):
        tid=int(data.split(':')[1])
        with db() as c: t=c.execute('SELECT * FROM tools WHERE id=?',(tid,)).fetchone()
        if not t: return await q.message.reply_text('File not found.')
        kb=InlineKeyboardMarkup([[InlineKeyboardButton('🛒 Buy / Get file',callback_data=f'buy:{tid}')]])
        desc=f"📦 <b>{escape(t['name'])}</b>\n{escape(t['description'])}\n\nPrice: <b>{t['price_points']} points</b>"
        if t['url']: desc+='\n\n'+escape(t['url'])
        return await q.message.reply_text(desc,parse_mode=ParseMode.HTML,reply_markup=kb)
    if data.startswith('buy:'):
        tid=int(data.split(':')[1])
        with db() as c:
            c.execute('BEGIN IMMEDIATE')
            t=c.execute('SELECT * FROM tools WHERE id=?',(tid,)).fetchone(); u=c.execute('SELECT points FROM users WHERE user_id=?',(uid,)).fetchone()
            if not t or not u: return await q.message.reply_text('Item/user not found.')
            price=int(t['price_points'])
            already=c.execute('SELECT 1 FROM orders WHERE user_id=? AND tool_id=?',(uid,tid)).fetchone()
            if already: return await q.message.reply_text('You already purchased this file. Check My Orders.')
            if u['points']<price: return await q.message.reply_text(f"Not enough points. Your balance: {u['points']} pts")
            # Reserve the order and points in the same write transaction.
            c.execute('UPDATE users SET points=points-? WHERE user_id=?',(price,uid))
            c.execute('INSERT INTO orders(user_id,tool_id,tool_name,points) VALUES(?,?,?,?)',(uid,tid,t['name'],price))
            order_id=c.execute('SELECT last_insert_rowid()').fetchone()[0]
            c.execute('INSERT INTO point_history(user_id,amount,reason) VALUES(?,?,?)',(uid,-price,'Purchase: '+t['name']))
        if t['file_id']:
            typ=t['file_type'] or 'document'
            try:
                if typ=='photo': await context.bot.send_photo(uid,t['file_id'],caption='✅ Purchase successful: '+t['name'])
                elif typ=='video': await context.bot.send_video(uid,t['file_id'],caption='✅ Purchase successful: '+t['name'])
                elif typ=='audio': await context.bot.send_audio(uid,t['file_id'],caption='✅ Purchase successful: '+t['name'])
                else: await context.bot.send_document(uid,t['file_id'],caption='✅ Purchase successful: '+t['name'])
            except Exception:
                log.exception('File delivery failed; refunding purchase')
                with db() as c:
                    c.execute('BEGIN IMMEDIATE')
                    c.execute('DELETE FROM orders WHERE id=?',(order_id,))
                    c.execute('UPDATE users SET points=points+? WHERE user_id=?',(price,uid))
                    c.execute('INSERT INTO point_history(user_id,amount,reason) VALUES(?,?,?)',(uid,price,'Refund: delivery failed'))
                return await q.message.reply_text('❌ File delivery failed. Your points have been refunded; please contact support if it happens again.')
        else:
            await q.message.reply_text('✅ Purchase recorded. Open the link shown in the item details if provided.')
        return
    if data.startswith('a:'):
        if not is_admin(uid): return await q.answer('Admin only',show_alert=True)
        action=data.split(':',1)[1]
        if action=='close': return await q.message.reply_text('Admin panel closed.',reply_markup=main_kb())
        if action=='stats':
            with db() as c:
                vals=[c.execute('SELECT COUNT(*) FROM users').fetchone()[0],c.execute('SELECT COUNT(*) FROM tools').fetchone()[0],c.execute('SELECT COUNT(*) FROM orders').fetchone()[0],c.execute('SELECT COALESCE(SUM(points),0) FROM users').fetchone()[0],c.execute('SELECT COUNT(*) FROM admins').fetchone()[0]]
            return await q.message.reply_text(f'📊 Stats\nUsers: {vals[0]}\nTools: {vals[1]}\nOrders: {vals[2]}\nWallet points: {vals[3]}\nAdmins: {vals[4]}')
        prompts={'add':'Send tool details in this order: name | description | points | category ID (or 0) . Then send the file/document or URL.','tools':'Current tools:','delete':'Send tool ID to delete.','edit':'Send: tool_id | new_name | new_description | points','addadmin':'Send Telegram numeric user ID to add as admin.','deladmin':'Send Telegram numeric user ID to remove from admins.','users':'Recent users:','ban':'Send: user_id | ban OR user_id | unban','addbal':'Send: user_id | points to add','deduct':'Send: user_id | points to deduct','redeem':'Send: CODE | POINTS | MAX_USES | EXPIRY_DAYS (0 = no expiry)','ref':'Send referral reward points as a number.','broadcast':'Send the message/photo/video/document you want broadcast.','force':'Add: @channel | https://t.me/channel\nRemove: REMOVE | @channel. Bot must be admin in each required channel.', 'category':'Send the new category name.','toggle':'Send ON or OFF.','bonus':'Send welcome bonus points (0 or more).','support':'Send the support message or Telegram link.'}
        if action=='tools':
            with db() as c: ts=c.execute('SELECT id,name,price_points FROM tools ORDER BY id').fetchall()
            return await q.message.reply_text('\n'.join(f"{t['id']}. {t['name']} — {t['price_points']} pts" for t in ts) or 'No tools')
        if action=='users':
            with db() as c: us=c.execute('SELECT user_id,first_name,points,is_banned FROM users ORDER BY joined_at DESC LIMIT 50').fetchall()
            return await q.message.reply_text('\n'.join(f"{u['user_id']} | {u['first_name']} | {u['points']} pts | {'BANNED' if u['is_banned'] else 'active'}" for u in us) or 'No users')
        context.user_data['admin_action']=action
        return await q.message.reply_text(prompts.get(action,'Send details.'))

async def text_router(update,context):
    u=update.effective_user; remember(u)
    msg=update.message; text=msg.text.strip() if msg.text else ''
    if is_admin(u.id) and context.user_data.get('admin_action'):
        action=context.user_data.pop('admin_action')
        try:
            if action=='add':
                parts=[x.strip() for x in text.split('|')]
                if len(parts)!=4: raise ValueError('Use: name | description | points | category ID')
                name,desc,pts,cat=parts; pts=int(pts); cat=int(cat) or None
                if not name or not desc: raise ValueError('Name and description are required')
                if pts<0: raise ValueError('Points cannot be negative')
                if cat is not None:
                    with db() as c:
                        if not c.execute('SELECT 1 FROM categories WHERE id=?',(cat,)).fetchone(): raise ValueError('Category ID does not exist. Use 0 for uncategorized.')
                context.user_data['pending_tool']={'name':name,'desc':desc,'pts':pts,'cat':cat}
                return await msg.reply_text('Now upload the file/document/photo/video/audio, or send an https:// URL.')
            if action in ('delete','addadmin','deladmin','ref','toggle','force','redeem','ban','addbal','deduct','edit','category','bonus','support'):
                p=[x.strip() for x in text.split('|')]
                if action=='delete':
                    with db() as c: c.execute('DELETE FROM tools WHERE id=?',(int(text),))
                elif action=='addadmin':
                    with db() as c: c.execute('INSERT OR IGNORE INTO admins(user_id) VALUES(?)',(int(text),))
                elif action=='deladmin':
                    target=int(text)
                    if target==OWNER_ID: raise ValueError('Configured owner cannot be removed.')
                    with db() as c: c.execute('DELETE FROM admins WHERE user_id=?',(target,))
                elif action=='ref':
                    n=int(text)
                    if n<0: raise ValueError('Points must be zero or more')
                    set_setting('referral_points',n)
                elif action=='bonus':
                    n=int(text)
                    if n<0: raise ValueError('Points must be zero or more')
                    set_setting('bonus_points',n)
                elif action=='support':
                    if not text: raise ValueError('Support text cannot be empty')
                    set_setting('support',text)
                elif action=='toggle':
                    v=text.upper()
                    if v not in ('ON','OFF'): raise ValueError('Send ON or OFF')
                    set_setting('bot_enabled','1' if v=='ON' else '0')
                elif action=='force':
                    if len(p)==2 and p[0].upper()=='REMOVE':
                        with db() as c: c.execute('DELETE FROM force_channels WHERE chat=?',(p[1],))
                    else:
                        if len(p)!=2: raise ValueError('Use: @channel | https://t.me/channel OR REMOVE | @channel')
                        with db() as c:
                            count=c.execute('SELECT COUNT(*) FROM force_channels').fetchone()[0]
                            if count>=20 and not c.execute('SELECT 1 FROM force_channels WHERE chat=?',(p[0],)).fetchone(): raise ValueError('Maximum 20 channels allowed.')
                            c.execute('INSERT OR REPLACE INTO force_channels(chat,invite_url) VALUES(?,?)',(p[0],p[1]))
                elif action=='category':
                    if not text: raise ValueError('Category name cannot be empty')
                    with db() as c: c.execute('INSERT INTO categories(name) VALUES(?)',(text,))
                elif action=='redeem':
                    if len(p)!=4: raise ValueError('Use: CODE | POINTS | MAX_USES | EXPIRY_DAYS')
                    code=p[0].upper(); points=int(p[1]); uses=int(p[2]); days=int(p[3]); expiry=int(time.time()+days*86400) if days else None
                    if points<=0 or uses<=0: raise ValueError('Points and uses must be positive')
                    with db() as c: c.execute('INSERT INTO redeem_codes(code,points,max_uses,expires_at) VALUES(?,?,?,?)',(code,points,uses,expiry))
                elif action=='ban':
                    if len(p)!=2 or p[1].lower() not in ('ban','unban'): raise ValueError('Use: user_id | ban OR user_id | unban')
                    with db() as c: c.execute('UPDATE users SET is_banned=? WHERE user_id=?',(1 if p[1].lower()=='ban' else 0,int(p[0])))
                elif action in ('addbal','deduct'):
                    if len(p)!=2: raise ValueError('Use: user_id | points')
                    target,amount=int(p[0]),int(p[1]); amount=abs(amount)
                    add_points(target,amount if action=='addbal' else -amount,'Admin balance adjustment')
                elif action=='edit':
                    if len(p)!=4: raise ValueError('Use: tool_id | name | description | points')
                    with db() as c: c.execute('UPDATE tools SET name=?,description=?,price_points=? WHERE id=?',(p[1],p[2],int(p[3]),int(p[0])))
            elif action=='broadcast':
                with db() as c: ids=[r['user_id'] for r in c.execute('SELECT user_id FROM users WHERE is_banned=0')]
                ok=bad=0
                for target in ids:
                    try: await msg.copy(chat_id=target); ok+=1
                    except Exception: bad+=1
                return await msg.reply_text(f'Broadcast finished. Sent: {ok}, failed: {bad}')
            return await msg.reply_text('✅ Done.')
        except Exception as e:
            return await msg.reply_text('❌ '+str(e))
    if context.user_data.get('pending_tool'):
        d=context.user_data['pending_tool']; fid=ftype=None; url=''
        if msg.document: fid=msg.document.file_id; ftype='document'
        elif msg.photo: fid=msg.photo[-1].file_id; ftype='photo'
        elif msg.video: fid=msg.video.file_id; ftype='video'
        elif msg.audio: fid=msg.audio.file_id; ftype='audio'
        elif msg.text and valid_url(text): url=text
        else: return await msg.reply_text('Upload a document/photo/video/audio or send a valid http(s) URL.')
        with db() as c: c.execute('INSERT INTO tools(category_id,name,description,url,price_points,file_id,file_type) VALUES(?,?,?,?,?,?,?)',(d['cat'],d['name'],d['desc'],url,d['pts'],fid,ftype))
        context.user_data.pop('pending_tool',None)
        return await msg.reply_text('✅ Tool/file added successfully.')
    if not setting('bot_enabled','1')=='1' and not is_admin(u.id): return await msg.reply_text('🔴 Bot is temporarily OFF. Please try later.')
    if user_row(u.id) and user_row(u.id)['is_banned'] and not is_admin(u.id): return await msg.reply_text('⛔ You are banned from using this bot.')
    if not await gate(update,context): return
    if text=='📂 Browse Files': return await browse(update,context)
    if text=='🔎 Search Files': context.user_data['await_search']=True; return await msg.reply_text('Send the file/tool name to search:')
    if context.user_data.pop('await_search',False):
        with db() as c: rows=c.execute('SELECT id,name,price_points FROM tools WHERE name LIKE ? LIMIT 30',('%'+text+'%',)).fetchall()
        if not rows: return await msg.reply_text('No matching files found.')
        return await msg.reply_text('Search results:',reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton(f"{r['name']} · {r['price_points']} pts",callback_data=f"file:{r['id']}")] for r in rows]))
    if text=='👤 My Profile':
        r=user_row(u.id); return await msg.reply_text(f"👤 {escape(u.full_name)}\nID: <code>{u.id}</code>\nPoints: <b>{r['points']}</b>",parse_mode=ParseMode.HTML)
    if text=='🎁 Refer & Earn':
        link=f'https://t.me/{context.bot.username}?start={u.id}'; return await msg.reply_text(f'🎁 Invite friends and earn {setting("referral_points","10")} points for each new user.\n\nYour link:\n{link}')
    if text=='🎉 Bonus':
        with db() as c:
            r=c.execute('SELECT bonus_claimed FROM users WHERE user_id=?',(u.id,)).fetchone()
            if r['bonus_claimed']: return await msg.reply_text('You have already claimed your welcome bonus.')
            pts=int(setting('bonus_points','5')); c.execute('UPDATE users SET points=points+?,bonus_claimed=1 WHERE user_id=?',(pts,u.id)); c.execute('INSERT INTO point_history(user_id,amount,reason) VALUES(?,?,?)',(u.id,pts,'Welcome bonus'))
        return await msg.reply_text(f'🎉 Bonus claimed: +{pts} points!')
    if text=='👛 Wallet': return await msg.reply_text(f"👛 Your balance: {user_row(u.id)['points']} points")
    if text=='📜 My History':
        with db() as c: rows=c.execute('SELECT amount,reason,created_at FROM point_history WHERE user_id=? ORDER BY id DESC LIMIT 15',(u.id,)).fetchall()
        return await msg.reply_text('\n'.join(f"{r['amount']:+} pts — {r['reason']} ({r['created_at']})" for r in rows) or 'No history yet.')
    if text=='🧾 My Orders':
        with db() as c: rows=c.execute('SELECT tool_name,points,created_at FROM orders WHERE user_id=? ORDER BY id DESC LIMIT 20',(u.id,)).fetchall()
        return await msg.reply_text('\n'.join(f"{r['tool_name']} — {r['points']} pts ({r['created_at']})" for r in rows) or 'No orders yet.')
    if text=='📊 Store Stats':
        with db() as c: n=c.execute('SELECT COUNT(*) FROM tools').fetchone()[0]; users=c.execute('SELECT COUNT(*) FROM users').fetchone()[0]
        return await msg.reply_text(f'📊 Store Statistics\nFiles: {n}\nUsers: {users}')
    if text=='📞 Support': return await msg.reply_text(setting('support','Not configured yet.'))
    if text=='ℹ️ Help': return await msg.reply_text('Use Browse Files to view products, Search Files to find a tool, Wallet to check points, and Redeem Code to claim a code. Use /admin for admin panel.')
    if text=='🎟️ Redeem Code': context.user_data['await_redeem']=True; return await msg.reply_text('Send your redeem code:')
    if context.user_data.pop('await_redeem',False):
        code=text.upper()
        with db() as c:
            c.execute('BEGIN IMMEDIATE')
            r=c.execute('SELECT * FROM redeem_codes WHERE code=? AND active=1',(code,)).fetchone()
            if not r: return await msg.reply_text('❌ Invalid redeem code.')
            if r['expires_at'] and r['expires_at']<int(time.time()): return await msg.reply_text('⌛ This code has expired.')
            if r['uses']>=r['max_uses']: return await msg.reply_text('❌ This code has reached its usage limit.')
            if c.execute('SELECT 1 FROM redemptions WHERE code=? AND user_id=?',(code,u.id)).fetchone(): return await msg.reply_text('You already used this code.')
            c.execute('INSERT INTO redemptions(code,user_id) VALUES(?,?)',(code,u.id)); c.execute('UPDATE redeem_codes SET uses=uses+1 WHERE code=?',(code,)); c.execute('UPDATE users SET points=points+? WHERE user_id=?',(r['points'],u.id)); c.execute('INSERT INTO point_history(user_id,amount,reason) VALUES(?,?,?)',(u.id,r['points'],'Redeem code: '+code))
        return await msg.reply_text(f"✅ Redeemed! {r['points']} points added to your wallet.")
    if is_admin(u.id) and text=='/admin': return await admin_cmd(update,context)
    return await msg.reply_text('Choose an option from the menu below.',reply_markup=main_kb())

async def error_handler(update,context):
    log.exception('Unhandled error',exc_info=context.error)

async def main():
    if not BOT_TOKEN:
        raise RuntimeError('BOT_TOKEN missing: set BOT_TOKEN in hosting Environment Variables or config.py')
    if OWNER_ID <= 0:
        raise RuntimeError('ADMIN_ID must be a positive numeric Telegram user ID')
    init_db()
    app=Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler('start',start))
    app.add_handler(CommandHandler('admin',admin_cmd))
    app.add_handler(CommandHandler('myid',myid))
    app.add_handler(CallbackQueryHandler(callback))
    app.add_handler(MessageHandler(filters.ALL & ~filters.COMMAND, text_router))
    app.add_error_handler(error_handler)
    log.info('Arslan Tools Bot starting...')
    await app.initialize(); await app.start(); await app.updater.start_polling(allowed_updates=Update.ALL_TYPES)
    try:
        import asyncio
        await asyncio.Event().wait()
    finally:
        await app.updater.stop(); await app.stop(); await app.shutdown()

if __name__=='__main__':
    import asyncio
    asyncio.run(main())
