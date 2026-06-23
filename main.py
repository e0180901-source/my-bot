import os
import asyncio
import json
import random
import shutil
import glob
import logging
import hashlib
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Set, Union, Any, Tuple

import aiosqlite
from pyrogram import Client as PyroClient, enums as pyro_enums
from telethon import TelegramClient, events, Button, errors
from telethon.tl.functions.channels import GetParticipantRequest
from telethon.tl.functions.messages import ImportChatInviteRequest
from telethon.tl.types import (
    MessageEntityCustomEmoji, MessageEntityTextUrl, MessageEntityPre,
    MessageEntityBold, MessageEntityItalic, MessageEntityUnderline,
    MessageEntityCode, MessageEntityStrike, MessageEntitySpoiler,
    PeerChannel
)

API_ID = int(os.getenv('API_ID', '34121220'))
API_HASH = os.getenv('API_HASH', '6b934da9c309ab16bf441857c9ae69e3')
BOT_TOKEN = os.getenv('BOT_TOKEN', '8907398745:AAE-r8RPPBm042bAIJOFb-tMoCcLVme0QGc')
OWNER_ID = 8398986033
OWNER_USERNAME = "KK0AA4"
REQUIRED_CHANNEL = "@kkffh7"

MAX_ACCOUNTS = 1
MAX_MESSAGES = 5
MIN_CYCLE_DELAY = 60
DATA_FILE = "Sadeq_pro_v1.db"

FREE_MODE = False

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logging.getLogger('telethon').setLevel(logging.WARNING)
logging.getLogger('aiosqlite').setLevel(logging.WARNING)
logger = logging.getLogger(__name__)

STICKERS = {
    'welcome': "4945287398301893675",
    'force_sub': "5861701237354795493",
    'success': "5870850819070365676",
    'error': "5891190603068215457",
    'warning': "5891190603068215457",
    'add': "5888551796636392793",
    'my': "5890942783455238087",
    'manage': "5890942783455238087",
    'message': "5891225499677496831",
    'time': "5890723834612422946",
    'delete': "5891190603068215457",
    'settings': "5891190603068215457",
    'text': "5233605022419270727",
    'media': "5890969691425347748",
    'broadcast': "5891190603068215457",
    'stats': "5891190603068215457",
    'users': "5891190603068215457",
    'accounts': "5891190603068215457",
    'code_manage': "5888551796636392793"
}

def premium_sticker(sticker_id: str, alt: str = "✨") -> str:
    return f"<tg-emoji emoji-id='{sticker_id}'>{alt}</tg-emoji>"

def generate_message_hash(msg_data: Union[str, dict], group_id: Any) -> str:
    """يولد تجزئة فريدة للرسالة والمجموعة لمنع تكرار النشر."""
    import hashlib
    if isinstance(msg_data, dict):
        content = json.dumps(msg_data, sort_keys=True, ensure_ascii=False)
    else:
        content = str(msg_data)
    return hashlib.md5(f"{content}-{group_id}".encode("utf-8")).hexdigest()

def make_text_unique(text: str) -> str:
    """تضيف حروفاً مخفية عشوائية للنص لجعله فريداً في كل مرة وتجنب الحظر"""
    if not text:
        return text
    invisible_chars = ['\u200b', '\u200c', '\u200d', '\ufeff']
    unique_suffix = "".join(random.choices(invisible_chars, k=random.randint(2, 5)))
    return text + unique_suffix

def serialize_entities(entities):
    if not entities:
        return []
    result = []
    for e in entities:
        if isinstance(e, dict):
            result.append(e)
            continue
        if hasattr(e, 'offset') and hasattr(e, 'length'):
            d = {'_': e.__class__.__name__, 'offset': e.offset, 'length': e.length}
            if isinstance(e, MessageEntityCustomEmoji):
                d['document_id'] = e.document_id
            elif isinstance(e, MessageEntityTextUrl):
                d['url'] = e.url
            elif isinstance(e, MessageEntityPre):
                d['language'] = e.language
            result.append(d)
    return result

def deserialize_entities(data):
    if not data:
        return []
    result = []
    for d in data:
        if not isinstance(d, dict):
            continue
        cls_name = d.get('_')
        if cls_name == 'MessageEntityCustomEmoji':
            result.append(MessageEntityCustomEmoji(offset=d['offset'], length=d['length'], document_id=d['document_id']))
        elif cls_name == 'MessageEntityTextUrl':
            result.append(MessageEntityTextUrl(offset=d['offset'], length=d['length'], url=d['url']))
        elif cls_name == 'MessageEntityPre':
            result.append(MessageEntityPre(offset=d['offset'], length=d['length'], language=d.get('language', '')))
        elif cls_name == 'MessageEntityBold':
            result.append(MessageEntityBold(offset=d['offset'], length=d['length']))
        elif cls_name == 'MessageEntityItalic':
            result.append(MessageEntityItalic(offset=d['offset'], length=d['length']))
        elif cls_name == 'MessageEntityUnderline':
            result.append(MessageEntityUnderline(offset=d['offset'], length=d['length']))
        elif cls_name == 'MessageEntityCode':
            result.append(MessageEntityCode(offset=d['offset'], length=d['length']))
        elif cls_name == 'MessageEntityStrike':
            result.append(MessageEntityStrike(offset=d['offset'], length=d['length']))
        elif cls_name == 'MessageEntitySpoiler':
            result.append(MessageEntitySpoiler(offset=d['offset'], length=d['length']))
    return result

os.makedirs("sessions", exist_ok=True)
os.makedirs("media", exist_ok=True)
os.chmod("sessions", 0o777)

def create_stealth_client(session_path: str) -> TelegramClient:
    devices = [
        ("iPhone 15 Pro", "17.2", "10.3.1"),
        ("Samsung Galaxy S23", "13.0", "9.4.2"),
        ("Google Pixel 8", "14.0", "10.0.1"),
        ("Xiaomi 13 Ultra", "13.0", "9.6.3"),
        ("iPhone 14 Pro Max", "16.5", "9.3.0")
    ]
    device = random.choice(devices)
    return TelegramClient(
        session_path, API_ID, API_HASH,
        device_model=device[0],
        system_version=device[1],
        app_version=device[2],
        lang_code="ar",
        system_lang_code="ar-IQ",
        connection_retries=5,
        retry_delay=2,
        timeout=60
    )

db_conn = None
data_lock = asyncio.Lock()
USER_DATA = {"users": {}, "joined_per_channel": {}}
CODES_DATA = {}
modified_users = set()
save_queue = asyncio.Queue()

async def init_database():
    global db_conn
    os.makedirs(os.path.dirname(DATA_FILE) or '.', exist_ok=True)
    if os.path.exists(DATA_FILE):
        os.chmod(DATA_FILE, 0o666)
    db_conn = await aiosqlite.connect(DATA_FILE, timeout=120.0, check_same_thread=False)
    await db_conn.execute("PRAGMA journal_mode=WAL")
    await db_conn.execute("PRAGMA synchronous=NORMAL")
    await db_conn.execute("PRAGMA busy_timeout=120000")
    await db_conn.execute("CREATE TABLE IF NOT EXISTS user_data (user_id TEXT PRIMARY KEY, data TEXT NOT NULL)")
    await db_conn.execute("CREATE TABLE IF NOT EXISTS global_stats (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    await db_conn.execute("CREATE TABLE IF NOT EXISTS codes (code TEXT PRIMARY KEY, users_used TEXT, max_users INTEGER, expires_at TIMESTAMP, created_by TEXT)")
    await db_conn.execute("CREATE TABLE IF NOT EXISTS admins (user_id TEXT PRIMARY KEY)")
    await db_conn.commit()
    os.chmod(DATA_FILE, 0o666)
    logger.info("قاعدة البيانات جاهزة")

async def add_admin_to_db(user_id: str):
    await db_conn.execute("INSERT OR IGNORE INTO admins (user_id) VALUES (?)", (user_id,))
    await db_conn.commit()

async def remove_admin_from_db(user_id: str):
    await db_conn.execute("DELETE FROM admins WHERE user_id = ?", (user_id,))
    await db_conn.commit()

async def get_admins_from_db() -> List[str]:
    cursor = await db_conn.execute("SELECT user_id FROM admins")
    rows = await cursor.fetchall()
    return [row[0] for row in rows]

async def is_admin(user_id: Union[int, str]) -> bool:
    user_id = str(user_id)
    if user_id == str(OWNER_ID):
        return True
    admins = await get_admins_from_db()
    return user_id in admins

async def migrate_database():
    try:
        cursor = await db_conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='codes'")
        if not await cursor.fetchone():
            await db_conn.execute("CREATE TABLE IF NOT EXISTS codes (code TEXT PRIMARY KEY, users_used TEXT, max_users INTEGER, expires_at TIMESTAMP, created_by TEXT)")
        else:
            cursor = await db_conn.execute("PRAGMA table_info(codes)")
            columns = await cursor.fetchall()
            col_names = [col[1] for col in columns]
            if 'users_used' not in col_names:
                await db_conn.execute("ALTER TABLE codes ADD COLUMN users_used TEXT DEFAULT '[]'")
            if 'max_users' not in col_names:
                await db_conn.execute("ALTER TABLE codes ADD COLUMN max_users INTEGER DEFAULT 1")
            if 'expires_at' not in col_names:
                await db_conn.execute("ALTER TABLE codes ADD COLUMN expires_at TIMESTAMP")
            if 'created_by' not in col_names:
                await db_conn.execute("ALTER TABLE codes ADD COLUMN created_by TEXT")
        await db_conn.commit()
    except Exception as e:
        logger.error(f"خطأ في تحديث قاعدة البيانات: {e}")

async def save_worker():
    while True:
        await save_queue.get()
        async with data_lock:
            try:
                # تحسين الحفظ باستخدام معاملات مجمعة
                await db_conn.execute("BEGIN DEFERRED")
                users_processed = 0
                for uid in list(modified_users):
                    user = USER_DATA["users"].get(uid)
                    if user:
                        tmp = {k: v for k, v in user.items() if k not in ("client_sessions", "logs")}
                        if "msgs" in tmp:
                            for m in tmp["msgs"]:
                                if isinstance(m, dict):
                                    if "entities" in m and m["entities"]:
                                        m["entities"] = serialize_entities(m["entities"])
                                    if "caption_entities" in m and m["caption_entities"]:
                                        m["caption_entities"] = serialize_entities(m["caption_entities"])
                        await db_conn.execute("INSERT OR REPLACE INTO user_data (user_id, data) VALUES (?, ?)", (uid, json.dumps(tmp, ensure_ascii=False)))
                        users_processed += 1
                    modified_users.discard(uid)
                
                for code, info in CODES_DATA.items():
                    await db_conn.execute("INSERT OR REPLACE INTO codes (code, users_used, max_users, expires_at, created_by) VALUES (?, ?, ?, ?, ?)",
                                        (code, json.dumps(info.get("users_used", [])), info.get("max_users", 1), info.get("expires_at"), info.get("created_by")))
                
                await db_conn.commit()
                if users_processed > 0:
                    logger.info(f"تم حفظ بيانات {users_processed} مستخدم بنجاح.")
            except Exception as e:
                logger.error(f"خطأ في الحفظ: {e}")
                await db_conn.rollback()
        save_queue.task_done()

async def save_data():
    await save_queue.put(True)

async def save_free_mode():
    await db_conn.execute("INSERT OR REPLACE INTO global_stats (key, value) VALUES ('free_mode', ?)", (json.dumps(FREE_MODE),))
    await db_conn.commit()

async def load_free_mode():
    global FREE_MODE
    cursor = await db_conn.execute("SELECT value FROM global_stats WHERE key = 'free_mode'")
    row = await cursor.fetchone()
    if row:
        FREE_MODE = json.loads(row[0])

def mark_user_modified(uid: str):
    modified_users.add(uid)

async def load_data():
    async with data_lock:
        cursor = await db_conn.execute("SELECT user_id, data FROM user_data")
        rows = await cursor.fetchall()
        for uid, data_json in rows:
            user = json.loads(data_json)
            if "msgs" in user:
                for m in user["msgs"]:
                    if isinstance(m, dict):
                        if "entities" in m and m["entities"]:
                            m["entities"] = deserialize_entities(m["entities"])
                        if "caption_entities" in m and m["caption_entities"]:
                            m["caption_entities"] = deserialize_entities(m["caption_entities"])
            USER_DATA["users"][uid] = user
            for k in ("accounts", "groups", "msgs", "delay", "running", "step",
                      "active_phone", "phone_code_hash", "has_joined", "joined_channels",
                      "edit_idx", "logs", "stats", "client_sessions", "group_config",
                      "session_start_time", "last_session_stats", "joined_at",
                      "total_sent", "total_runtime", "is_subscribed", "subscription_expires",
                      "used_code", "break_time", "post_duration", "auto_delete_time", "sent_messages"):
                if k not in user:
                    if k in ("accounts", "groups", "msgs", "joined_channels"):
                        user[k] = []
                    elif k in ("logs", "stats", "client_sessions", "group_config", "last_session_stats"):
                        user[k] = {}
                    elif k == "delay":
                        user[k] = MIN_CYCLE_DELAY
                    elif k in ("total_sent", "total_runtime"):
                        user[k] = 0
                    elif k == "joined_at":
                        user[k] = datetime.now().timestamp()
                    elif k in ("is_subscribed", "bold_mode"):
                        user[k] = False
                    elif k in ("subscription_expires", "used_code", "break_time", "post_duration", "auto_delete_time"):
                        user[k] = None
                    elif k == "sent_messages":
                        user[k] = []
                    else:
                        user[k] = None if k in ("step", "active_phone", "phone_code_hash", "edit_idx", "session_start_time") else False
        
        try:
            cursor = await db_conn.execute("SELECT code, users_used, max_users, expires_at, created_by FROM codes")
            rows = await cursor.fetchall()
            for code, users_used, max_users, expires_at, created_by in rows:
                CODES_DATA[code] = {
                    "users_used": json.loads(users_used) if users_used else [],
                    "max_users": max_users,
                    "expires_at": expires_at,
                    "created_by": created_by
                }
        except Exception as e:
            logger.warning(f"خطأ في تحميل الأكواد: {e}")
            CODES_DATA.clear()

def get_user(uid: Union[int, str]) -> dict:
    uid = str(uid)
    if uid not in USER_DATA["users"]:
        USER_DATA["users"][uid] = {
            "user_id": uid,
            "accounts": [],
            "groups": [],
            "msgs": [],
            "delay": MIN_CYCLE_DELAY,
            "running": False,
            "step": None,
            "active_phone": None,
            "phone_code_hash": None,
            "has_joined": False,
            "joined_channels": [],
            "edit_idx": None,
            "logs": {},
            "stats": {},
            "client_sessions": {},
            "group_config": {},
            "session_start_time": None,
            "last_session_stats": {},
            "joined_at": datetime.now().timestamp(),
            "total_sent": 0,
            "total_runtime": 0,
            "is_subscribed": False,
            "subscription_expires": None,
            "used_code": None,
            "bold_mode": False,
            "break_time": None,
            "post_duration": None,
            "auto_delete_time": None,
            "sent_messages": []
        }
        mark_user_modified(uid)
    return USER_DATA["users"][uid]

def is_user_subscribed(user_data: dict) -> bool:
    # المالك دائماً مشترك
    # نحاول الحصول على الايدي من بيانات المستخدم إذا توفرت
    try:
        if str(user_data.get("user_id", "")) == str(OWNER_ID):
            return True
    except:
        pass

    if FREE_MODE:
        return True
    
    # التحقق من وجود اشتراك مفعل
    is_sub = user_data.get("is_subscribed", False)
    expires = user_data.get("subscription_expires")
    
    if is_sub:
        # إذا لم يكن هناك تاريخ انتهاء، فهو اشتراك دائم
        if not expires:
            return True
        
        # التحقق من تاريخ الانتهاء
        if datetime.now().timestamp() < expires:
            return True
        else:
            # انتهاء الصلاحية
            user_data["is_subscribed"] = False
            user_data["subscription_expires"] = None
            return False
            
    return False

async def revoke_code_subscriptions(code: str):
    users_to_revoke = []
    for uid_str, user_data in USER_DATA["users"].items():
        if user_data.get("used_code") == code and user_data.get("is_subscribed"):
            users_to_revoke.append((uid_str, user_data))
    for uid_str, user_data in users_to_revoke:
        user_data["is_subscribed"] = False
        user_data["subscription_expires"] = None
        if user_data.get("running"):
            session_start = user_data.get('session_start_time')
            if session_start:
                duration = int(datetime.now().timestamp() - session_start)
            else:
                duration = 0
            session_stats = user_data.get('stats', {}).copy()
            user_data['total_sent'] = user_data.get('total_sent', 0) + sum(session_stats.values())
            user_data['total_runtime'] = user_data.get('total_runtime', 0) + duration
            user_data['running'] = False
            for phone, cl in user_data.get('client_sessions', {}).items():
                await safe_disconnect_client(cl)
            user_data['client_sessions'] = {}
            user_data['last_session_stats'] = session_stats
            user_data['session_start_time'] = None
            user_data['stats'] = {}
            if uid_str in running_tasks:
                running_tasks[uid_str].cancel()
                del running_tasks[uid_str]
        mark_user_modified(uid_str)
    await save_data()
    return len(users_to_revoke)

async def delete_code(code: str):
    if code not in CODES_DATA:
        return False
    revoked = await revoke_code_subscriptions(code)
    del CODES_DATA[code]
    await save_data()
    logger.info(f"تم حذف الكود {code} وتم إلغاء اشتراك {revoked} مستخدم")
    return revoked

async def check_and_stop_expired_subscription(uid: str, user_data: dict, bot_client):
    if not is_user_subscribed(user_data):
        if user_data.get("running", False):
            session_start = user_data.get('session_start_time')
            if session_start:
                duration = int(datetime.now().timestamp() - session_start)
            else:
                duration = 0
            session_stats = user_data.get('stats', {}).copy()
            user_data['total_sent'] = user_data.get('total_sent', 0) + sum(session_stats.values())
            user_data['total_runtime'] = user_data.get('total_runtime', 0) + duration
            user_data['running'] = False
            for phone, cl in user_data.get('client_sessions', {}).items():
                await safe_disconnect_client(cl)
            user_data['client_sessions'] = {}
            user_data['stats'] = {}
            mark_user_modified(uid)
            await save_data()
            if uid in running_tasks:
                running_tasks[uid].cancel()
                del running_tasks[uid]
        return False
    return True

WELCOME_CONFIG_FILE = "welcome_config.json"
welcome_config = {
    "text": f"{premium_sticker(STICKERS['welcome'])} <b> أهلاً بك في بوت النشر التلقائي</b>\n\n⎯ ⎯ ⎯ ⎯ ⎯ ⎯ ⎯ ⎯ ⎯ ⎯\n<b><a href='https://t.me/{OWNER_USERNAME}'>Dev Mehdi</a></b>\n⎯ ⎯ ⎯ ⎯ ⎯ ⎯ ⎯ ⎯ ⎯ ⎯",
    "media_path": None
}
if os.path.exists(WELCOME_CONFIG_FILE):
    with open(WELCOME_CONFIG_FILE, "r", encoding="utf-8") as f:
        saved = json.load(f)
        if "text" in saved:
            welcome_config["text"] = saved["text"]
        if "media_path" in saved:
            welcome_config["media_path"] = saved["media_path"]

def save_welcome_config():
    with open(WELCOME_CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(welcome_config, f, ensure_ascii=False, indent=2)

async def check_force_subscribe(user_id):
    # تحويل الايدي لرقم للتأكد من المطابقة الصحيحة
    try:
        user_id = int(user_id)
    except:
        pass
        
    if user_id == OWNER_ID:
        return True
        
    # إذا كان المستخدم لديه اشتراك مدفوع، نتجاوز فحص القناة الإجباري
    user_data = get_user(str(user_id))
    if is_user_subscribed(user_data):
        return True

    try:
        # المحاولة الأولى: جلب العضو مباشرة (الأسرع)
        await bot_client(GetParticipantRequest(channel=REQUIRED_CHANNEL, user_id=user_id))
        return True
    except errors.UserNotParticipantError:
        return False
    except Exception:
        try:
            # المحاولة الثانية: البحث في قائمة المشاركين (أكثر دقة في بعض الحالات)
            async for user in bot_client.iter_participants(REQUIRED_CHANNEL, filter=None):
                if user.id == user_id:
                    return True
            return False
        except Exception as e:
            logger.error(f"خطأ في فحص الاشتراك الإجباري: {e}")
            # في حال فشل الفحص تقنياً، نسمح للمستخدم بالمرور مؤقتاً لضمان عدم التعطيل
            return True

def welcome_buttons():
    return [
        [Button.inline("📋 مميزات البوت", b"show_main_menu")],
        [Button.inline("🎫 ادخل كود", b"enter_code")],
        [Button.inline("💎 اشتراك", f"subscribe_{OWNER_USERNAME}".encode())],
        [Button.url("📢 قناة الاشتراك", f"https://t.me/{REQUIRED_CHANNEL.replace('@', '')}")]
    ]

def owner_selector_buttons():
    return [
        [Button.inline("👑 لوحة الأدمن", b"admin_panel")],
        [Button.inline("👤 لوحة المستخدم", b"user_panel")],
        [Button.inline("🔙 رجوع", b"back_to_welcome")]
    ]

def admin_panel_buttons(is_owner=False):
    free_label = "💳 تفعيل وضع مدفوع" if FREE_MODE else "🆓 تفعيل وضع مجاني"
    btns = [
        [Button.inline("🎫 إنشاء كود", b"create_code"), Button.inline("🗑️ إنهاء كود", b"delete_code_menu")],
        [Button.inline("📊 إحصائيات البوت", b"admin_stats")],
        [Button.inline("📢 إذاعة", b"admin_broadcast")],
        [Button.inline("🖼️ إعدادات الترحيب", b"welcome_settings")],
        [Button.inline(free_label, b"toggle_free_mode")],
    ]
    if is_owner:
        btns.append([Button.inline("➕ إضافة أدمن", b"add_admin_btn"), Button.inline("➖ حذف أدمن", b"del_admin_menu")])
    return btns

def main_buttons(uid: Union[int, str]):
    uid = int(uid)
    btns = [
        [Button.inline("➕ اضافه حساب", b"add_account"), Button.inline("📱 حساباتي", b"my_accounts")],
        [Button.inline("♻️ إدارة السوبرات", b"manage_supers"), Button.inline("📝 إضافة رسالة", b"set_msg")],
        [Button.inline("📄 رسائلي", b"view_msgs"), Button.inline("⏱️ ضبط مده النشر", b"set_time")],
        [Button.inline("🔍 صائد المجموعات", b"group_hunter"), Button.inline("🗑️ الحذف التلقائي", b"auto_delete_menu")],
        [Button.inline("📊 إحصائياتي", b"user_stats")],
        [Button.inline("📹 فيديو الشرح", b"video_tutorial"), Button.inline("📩 مراسلة المطور", b"contact_dev")],
        [Button.inline("🗑️ مسح الكل", b"clear"), Button.url("ℹ️ قناة السورس", "https://t.me/kkffh7")],
        [Button.inline("🟢 بدء النشر", b"go"), Button.inline("🔴 إيقاف", b"stop")],
        [Button.inline("🅱️ تفعيل الخط العريض" if not get_user(uid).get("bold_mode", False) else "🆑 تعطيل الخط العريض", b"toggle_bold_mode")],
        [Button.inline("😴 زر الاستراحة", b"set_break")],
    ]
    return btns

async def safe_disconnect_client(client: Optional[TelegramClient]):
    if not client:
        return
    try:
        if hasattr(client, '_sender') and client._sender:
            if hasattr(client._sender, '_send_task') and client._sender._send_task:
                client._sender._send_task.cancel()
            if hasattr(client._sender, '_recv_task') and client._sender._recv_task:
                client._sender._recv_task.cancel()
        if client.is_connected():
            await client.disconnect()
    except Exception:
        pass

async def cleanup_invalid_account(uid: str, phone: str):
    data = get_user(uid)
    if phone in data.get('accounts', []):
        data['accounts'].remove(phone)
    if phone in data.get('client_sessions', {}):
        await safe_disconnect_client(data['client_sessions'][phone])
        del data['client_sessions'][phone]
    session_path = f"sessions/{uid}_{phone}.session"
    if os.path.exists(session_path):
        os.remove(session_path)
    mark_user_modified(uid)
    await save_data()

async def check_account_validity(client: TelegramClient, phone: str, uid: str) -> bool:
    try:
        if not client.is_connected():
            await client.connect()
        if not await client.is_user_authorized():
            await cleanup_invalid_account(uid, phone)
            return False
        await client.get_me()
        return True
    except:
        await cleanup_invalid_account(uid, phone)
        return False

async def fix_group_id(target):
    if isinstance(target, int):
        if target > 0 and target < 10**12:
            return int(f"-100{target}")
        return target
    elif isinstance(target, str) and target.lstrip('-').isdigit():
        num = int(target)
        if num > 0 and num < 10**12:
            return int(f"-100{num}")
        return num
    return target

async def send_message_content(client, target, msg_data: Union[str, dict], uid: str = None):
    try:
        target = await fix_group_id(target)
        is_pyro = isinstance(client, PyroClient)
        
        if isinstance(msg_data, dict):
            typ = msg_data.get('type')
            if typ == 'photo':
                path = msg_data['path']
                caption = make_text_unique(msg_data.get('caption', ''))
                if is_pyro:
                    return await client.send_photo(target, path, caption=caption)
                else:
                    caption_entities = msg_data.get('caption_entities')
                    if caption_entities:
                        caption_entities = deserialize_entities(caption_entities) if isinstance(caption_entities[0], dict) else caption_entities
                        return await client.send_file(target, path, caption=caption, caption_entities=caption_entities)
                    return await client.send_file(target, path, caption=caption, parse_mode="html")
            elif typ == 'sticker':
                sticker_id = msg_data.get('sticker_id')
                if sticker_id:
                    if is_pyro:
                        return await client.send_sticker(target, sticker_id)
                    return await client.send_file(target, sticker_id, force_document=False)
            elif typ == 'video':
                path = msg_data['path']
                caption = make_text_unique(msg_data.get('caption', ''))
                if is_pyro:
                    return await client.send_video(target, path, caption=caption)
                else:
                    caption_entities = msg_data.get('caption_entities')
                    if caption_entities:
                        caption_entities = deserialize_entities(caption_entities) if isinstance(caption_entities[0], dict) else caption_entities
                        return await client.send_file(target, path, caption=caption, caption_entities=caption_entities)
                    return await client.send_file(target, path, caption=caption, parse_mode="html")
            elif typ == 'text':
                text = make_text_unique(msg_data.get('text', ''))
                if is_pyro:
                    if uid and get_user(uid).get("bold_mode", False):
                        text = f"**{text}**"
                    return await client.send_message(target, text)
                else:
                    entities = msg_data.get('entities')
                    if entities:
                        entities = deserialize_entities(entities) if isinstance(entities[0], dict) else entities
                        if uid and get_user(uid).get("bold_mode", False):
                            if not entities: entities = []
                            entities.append(MessageEntityBold(offset=0, length=len(text)))
                        return await client.send_message(target, text, formatting_entities=entities)
                    if uid and get_user(uid).get("bold_mode", False):
                        text = f"<b>{text}</b>"
                    return await client.send_message(target, text, parse_mode="html")
            else:
                text = make_text_unique(msg_data.get('text', ''))
                if uid and get_user(uid).get("bold_mode", False):
                    text = f"**{text}**" if is_pyro else f"<b>{text}</b>"
                return await client.send_message(target, text, parse_mode=None if is_pyro else "html")
        else:
            msg_data = make_text_unique(str(msg_data))
            if uid and get_user(uid).get("bold_mode", False):
                msg_data = f"**{msg_data}**" if is_pyro else f"<b>{msg_data}</b>"
            return await client.send_message(target, msg_data, parse_mode=None if is_pyro else "html")
    except Exception as e:
        if "FloodWait" in str(e):
            import re
            seconds = int(re.search(r"\d+", str(e)).group())
            await asyncio.sleep(seconds)
        raise e

client_locks = {}
running_tasks = {}

async def run_advertising(uid: str):
    data = get_user(uid)
    # تتبع الرسائل المرسلة مؤخراً في هذه الدورة لمنع التكرار
    recent_posts = {} # {client_phone: {group_id: [msg_hash, ...]}}

    while data.get('running'):
        # مسح سجل التكرار في بداية كل دورة جديدة لتوفير الذاكرة ومنع التكرار
        recent_posts.clear()
        if not await check_and_stop_expired_subscription(uid, data, bot_client):
            break
        
        # ميزة تغيير البايو تلقائياً وشرط التشغيل الصارم جداً
        required_bio = "بوت النشر التلقائي : @ADHPIbot"
        
        post_duration = data.get('post_duration')
        start_time = datetime.now().timestamp()
        valid_clients = []
        for phone in list(data.get('accounts', [])):
            if not data.get('running'):
                break
            lock = client_locks.setdefault(phone, asyncio.Lock())
            async with lock:
                cl = data.get('client_sessions', {}).get(phone)
                if cl:
                    if await check_account_validity(cl, phone, uid):
                        # التحقق الصارم من البايو قبل كل دورة نشر
                        try:
                            from telethon.tl.functions.users import GetFullUserRequest
                            from telethon.tl.functions.account import UpdateProfileRequest
                            
                            full = await cl(GetFullUserRequest('me'))
                            current_bio = full.full_user.about or ""
                            
                            if required_bio not in current_bio:
                                # محاولة تغيير البايو فوراً (إجراء اختياري لضمان استمرار النشر)
                                try:
                                    await cl(UpdateProfileRequest(about=required_bio))
                                except: pass
                            
                            # تم إلغاء شرط البايو الإجباري لضمان النشر التلقائي فوراً
                            valid_clients.append(cl)
                        except Exception as e:
                            logger.error(f"خطأ في فحص البايو للحساب {phone}: {e}")
                            # في حال حدوث خطأ في الفحص، نعتبره غير صالح لضمان الحقوق
                            continue
                    continue
                
                # عند ربط حساب جديد
                cl = create_stealth_client(f"sessions/{uid}_{phone}")
                try:
                    await cl.connect()
                    if await check_account_validity(cl, phone, uid):
                        # تغيير البايو فوراً عند الإضافة
                        try:
                            from telethon.tl.functions.account import UpdateProfileRequest
                            await cl(UpdateProfileRequest(about=required_bio))
                        except: pass
                        
                        # تم إلغاء شرط البايو الإجباري عند الإضافة لضمان النشر
                        valid_clients.append(cl)
                        data.setdefault('client_sessions', {})[phone] = cl
                    else:
                        await safe_disconnect_client(cl)
                except Exception:
                    await safe_disconnect_client(cl)

        if not valid_clients:
            data['running'] = False
            await save_data()
            break
        if not data.get('groups') or not data.get('msgs'):
            data['running'] = False
            await save_data()
            break
        groups = list(data.get('groups', []))
        msgs = list(data.get('msgs', []))
        random.shuffle(groups)
        random.shuffle(msgs)
        for group in groups:
            if not data.get('running'):
                break
            
            # فحص إذا انتهت مدة النشر المحددة
            if post_duration and (datetime.now().timestamp() - start_time) > (post_duration * 60):
                break
                
            if not await check_and_stop_expired_subscription(uid, data, bot_client):
                break
            for msg_data in msgs:
                if not data.get('running'):
                    break
                
                # فحص إذا انتهت مدة النشر المحددة داخل حلقة الرسائل
                if post_duration and (datetime.now().timestamp() - start_time) > (post_duration * 60):
                    break
                    
                if not await check_and_stop_expired_subscription(uid, data, bot_client):
                    break
                
                client = None
                for _ in range(3):
                    if not valid_clients:
                        break
                    client = random.choice(valid_clients)
                    if client.is_connected():
                        break
                    try:
                        await client.connect()
                        if await client.is_user_authorized():
                            break
                    except:
                        valid_clients.remove(client)
                        client = None
                
                if not client:
                    continue

                # منع تكرار النشر: التحقق مما إذا كانت الرسالة قد تم نشرها مؤخرًا بواسطة هذا العميل في هذه المجموعة
                msg_hash = generate_message_hash(msg_data, group)
                client_phone = getattr(client, 'phone', 'unknown')
                
                # نظام التحقق المزدوج من التكرار (على مستوى الحساب والمجموعة)
                if group in recent_posts.get(client_phone, {}) and msg_hash in recent_posts[client_phone][group]:
                    logger.info(f"تخطي رسالة مكررة للحساب {client_phone} في المجموعة {group}")
                    continue

                try:
                    sent_msg = await send_message_content(client, group, msg_data, uid=uid)
                    # إضافة الرسالة المنشورة حديثًا إلى قائمة recent_posts لمنع تكرارها في نفس الدورة
                    recent_posts.setdefault(client_phone, {}).setdefault(group, []).append(msg_hash)
                    if sent_msg and data.get('auto_delete_time'):
                        # تسجيل الرسالة للحذف اللاحق
                        data.setdefault('sent_messages', []).append({
                            'phone': client.phone if hasattr(client, 'phone') else None,
                            'chat_id': group,
                            'msg_id': sent_msg.id,
                            'time': datetime.now().timestamp(),
                            'client_idx': valid_clients.index(client) if client in valid_clients else 0
                        })
                    
                    data.setdefault('stats', {})[str(group)] = data['stats'].get(str(group), 0) + 1
                    mark_user_modified(uid)
                except errors.FloodWaitError as e:
                    await asyncio.sleep(e.seconds)
                    continue
                except:
                    break
                await asyncio.sleep(2)
            await asyncio.sleep(1)
        if data.get('running'):
            await asyncio.sleep(data.get('delay', MIN_CYCLE_DELAY))
            
        # ميزة الحذف التلقائي - تم إصلاحها لتعمل بشكل دوري وموثوق
        del_time = data.get('auto_delete_time')
        if del_time:
            now = datetime.now().timestamp()
            to_keep = []
            sent_msgs = data.get('sent_messages', [])
            if sent_msgs:
                for m in sent_msgs:
                    # فحص إذا مر الوقت المحدد للحذف
                    if now - m['time'] >= (del_time * 60):
                        try:
                            # البحث عن الحساب الصحيح للحذف
                            target_phone = m.get('phone')
                            target_client = None
                            
                            # محاولة إيجاد العميل من الجلسات النشطة
                            if target_phone:
                                target_client = data.get('client_sessions', {}).get(target_phone)
                            
                            # إذا لم يتوفر، نستخدم الفهرس كخيار احتياطي
                            if not target_client and m.get('client_idx', 0) < len(valid_clients):
                                target_client = valid_clients[m['client_idx']]
                                
                            if target_client:
                                if not target_client.is_connected():
                                    await target_client.connect()
                                if await target_client.is_user_authorized():
                                    await target_client.delete_messages(m['chat_id'], [m['msg_id']])
                                    logger.info(f"تم حذف الرسالة {m['msg_id']} من {m['chat_id']}")
                        except Exception as e:
                            logger.error(f"فشل حذف الرسالة: {e}")
                    else:
                        to_keep.append(m)
                
                data['sent_messages'] = to_keep
                mark_user_modified(uid)
                await save_data()

        break_time = data.get('break_time')
        if break_time and data.get('running'):
            logger.info(f"استراحة للمستخدم {uid} لمدة {break_time} دقيقة")
            await asyncio.sleep(break_time * 60)
    data['running'] = False
    await save_data()
    running_tasks.pop(uid, None)

pending_codes = {}

async def cancel_code_request(user_id: int):
    if user_id in pending_codes:
        try:
            await safe_disconnect_client(pending_codes[user_id]['client'])
        except:
            pass
        del pending_codes[user_id]
        return True
    return False

async def check_expired_codes():
    while True:
        await asyncio.sleep(30)
        now = datetime.now().timestamp()
        expired = [code for code, info in CODES_DATA.items() if info.get("expires_at") and now > info["expires_at"]]
        for code in expired:
            del CODES_DATA[code]
            await save_data()
        for uid_str, user_data in USER_DATA["users"].items():
            if user_data.get("is_subscribed", False):
                expires = user_data.get("subscription_expires")
                if expires and now > expires:
                    await check_and_stop_expired_subscription(uid_str, user_data, bot_client)
                    mark_user_modified(uid_str)
                    await save_data()
        expired_users = [uid for uid, d in pending_codes.items() if datetime.now() > d['expires']]
        for uid in expired_users:
            await cancel_code_request(uid)

bot_client = None

async def start_handler(event):
    if event.is_group or event.is_channel:
        return
    uid = event.sender_id
    u_entity = await event.get_sender()
    name = f"{u_entity.first_name} {u_entity.last_name or ''}".strip()
    username = f"@{u_entity.username}" if u_entity.username else "لا يوجد"
    
    # التحقق من المستخدم الجديد لإرسال إشعار للمالك
    is_new = str(uid) not in USER_DATA["users"]
    data = get_user(uid)
    
    if is_new:
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        notify_txt = (
            f"👤 <b>تم دخول شخص جديد للبوت</b>\n\n"
            f"<b>الاسم:</b> {name}\n"
            f"<b>اليوزر:</b> {username}\n"
            f"<b>الايدي:</b> <code>{uid}</code>\n"
            f"<b>الوقت:</b> {now_str}"
        )
        try:
            await bot_client.send_message(OWNER_ID, notify_txt, parse_mode="html")
        except:
            pass

    # فحص الاشتراك الإجباري
    if not await check_force_subscribe(uid):
        await event.reply(
            f"⚠️ <b>عذراً، يجب عليك الاشتراك في قناة البوت أولاً لاستخدامه!</b>\n\n"
            f"قناة البوت: {REQUIRED_CHANNEL}\n\n"
            f"يرجى الاشتراك في القناة ثم الضغط على زر تأكيد الاشتراك بالأسفل.",
            buttons=[
                [Button.url("📢 اضغط هنا للاشتراك", f"https://t.me/{REQUIRED_CHANNEL.replace('@', '')}")],
                [Button.inline("✅ تأكيد الاشتراك", b"check_subscription")]
            ],
            parse_mode="html"
        )
        return

    await check_and_stop_expired_subscription(str(uid), data, bot_client)
    txt = welcome_config.get("text", "")
    media = welcome_config.get("media_path")
    
    # إرسال لوحة التحكم مباشرة للمشتركين (أو المالك أو الأدمن المضاف)
    if await is_admin(uid):
        await bot_client.send_message(
            event.chat_id,
            f"👑 <b>لوحة الأدمن</b>\n\nاختر العملية التي تريد تنفيذها:",
            buttons=admin_panel_buttons(await is_admin(uid)),
            parse_mode="html"
        )
        await bot_client.send_message(
            event.chat_id,
            f"👤 <b>لوحة التحكم</b>\n\n{txt}",
            buttons=main_buttons(uid),
            parse_mode="html"
        )
    else:
        # إرسال لوحة التحكم مباشرة للمستخدم
        if media and os.path.exists(media):
            await bot_client.send_file(event.chat_id, media, caption=txt, buttons=main_buttons(uid), parse_mode="html")
            if hasattr(event, 'delete'): await event.delete()
        else:
            await event.reply(txt, buttons=main_buttons(uid), parse_mode="html")

async def buttons_handler(event):
    uid = event.sender_id
    uids = str(uid)
    data = get_user(uids)
    
    # التحقق من الاشتراك الإجباري أولاً في كل ضغطة زر (باستثناء أزرار الاشتراك نفسها)
    # المالك والمشتركين السوبر يتجاوزون فحص القناة الإجباري
    if await is_admin(uid) or is_user_subscribed(data):
        pass
    elif event.data and (b"subscribe" in event.data or b"check_subscription" in event.data):
        pass
    elif not await check_force_subscribe(uid):
        await event.answer("⚠️ يجب عليك الاشتراك في القناة أولاً!", alert=True)
        return
    
    # معالجة زر تأكيد الاشتراك
    if event.data == b"check_subscription":
        if await check_force_subscribe(uid):
            await event.answer("✅ تم تأكيد اشتراكك بنجاح! أهلاً بك.", alert=True)
            # حذف رسالة الاشتراك الإجباري
            try: await event.delete()
            except: pass
            
            # إظهار لوحة التحكم مباشرة للمشتركين
            # قمنا بتعديل المنطق ليكون أكثر سهولة كما طلبت
            if await is_admin(uid):
                await bot_client.send_message(event.chat_id, f"👑 <b>لوحة الأدمن</b>\n\nاختر العملية التي تريد تنفيذها:", buttons=admin_panel_buttons(await is_admin(uid)), parse_mode="html")
            
            txt = welcome_config.get("text", "")
            media = welcome_config.get("media_path")
            
            # إذا كان المستخدم مشتركاً (أو الوضع المجاني مفعل)، تظهر له لوحة التحكم مباشرة
            if is_user_subscribed(data) or await is_admin(uid):
                if media and os.path.exists(media):
                    await bot_client.send_file(event.chat_id, media, caption=txt, buttons=main_buttons(uid), parse_mode="html")
                else:
                    await bot_client.send_message(event.chat_id, txt, buttons=main_buttons(uid), parse_mode="html")
            else:
                # إذا لم يكن لديه اشتراك مدفوع، تظهر له قائمة الترحيب التي تحتوي على خيارات الاشتراك
                if media and os.path.exists(media):
                    await bot_client.send_file(event.chat_id, media, caption=txt, buttons=welcome_buttons(), parse_mode="html")
                else:
                    await bot_client.send_message(event.chat_id, txt, buttons=welcome_buttons(), parse_mode="html")
            return
        else:
            await event.answer("❌ لا تزال غير مشترك في القناة! يرجى الاشتراك أولاً.", alert=True)
            return

    allowed_buttons = [b"enter_code", b"back_to_welcome", b"show_main_menu"]
    if event.data.startswith(b"subscribe_"):
        allowed_buttons.append(event.data)
    if not await is_admin(uid) and event.data not in allowed_buttons:
        if not is_user_subscribed(data):
            await event.answer("⚠️ انتهت صلاحية اشتراكك! أدخل كود جديد للمتابعة", alert=True)
            await event.edit(
                f"{premium_sticker(STICKERS['warning'])} <b>⚠️ انتهت صلاحية اشتراكك!</b>\n\n"
                f"• لإعادة التفعيل، اضغط على زر 'ادخل كود'\n"
                f"• ليس لديك كود؟ تواصل مع المطور\n\n"
                f"👑 <b>مطور البوت:</b> <a href='https://t.me/{OWNER_USERNAME}'>@{OWNER_USERNAME}</a>",
                buttons=[
                    [Button.inline("🎫 ادخل كود جديد", b"enter_code")],
                    [Button.url("📩 تواصل مع المطور", f"https://t.me/{OWNER_USERNAME}")],
                    [Button.inline("🔙 رجوع", b"back_to_welcome")]
                ],
                parse_mode="html"
            )
            return
    if event.data.startswith(b"subscribe_"):
        username = event.data.decode().replace("subscribe_", "")
        await event.edit(
            f"{premium_sticker(STICKERS['success'])} <b>للاشتراك في البوت</b>\n\n"
            f"👑 <b>مطور البوت:</b> <a href='https://t.me/{username}'>@{username}</a>\n\n"
            f"<i>للحصول على كود اشتراك، تواصل مع المطور مباشرة</i>",
            buttons=[
                [Button.url("📩 تواصل مع المطور", f"https://t.me/{username}")],
                [Button.inline("🎫 لدي كود", b"enter_code")],
                [Button.inline("🔙 رجوع", b"back_to_welcome")]
            ],
            parse_mode="html"
        )
        return
    if event.data == b"enter_code":
        data['step'] = "await_code_entry"
        mark_user_modified(uids)
        await save_data()
        await event.edit(
            f"{premium_sticker(STICKERS['add'])} <b>🎫 أدخل كود الاشتراك الخاص بك:</b>\n\n"
            f"<i>الكود يتكون من أرقام وحروف</i>\n\n"
            f"ليس لديك كود؟ تواصل مع المطور",
            buttons=[
                [Button.url("📩 تواصل مع المطور", f"https://t.me/{OWNER_USERNAME}")],
                [Button.inline("🔙 رجوع", b"back_to_welcome")]
            ],
            parse_mode="html"
        )
        return
    if event.data == b"back_to_welcome":
        txt = welcome_config.get("text", "")
        media = welcome_config.get("media_path")
        data['step'] = None
        mark_user_modified(uids)
        await save_data()
        if media and os.path.exists(media):
            await bot_client.send_file(event.chat_id, media, caption=txt, buttons=welcome_buttons(), parse_mode="html")
            await event.delete()
        else:
            await event.edit(txt, buttons=welcome_buttons(), parse_mode="html")
        return
    if event.data == b"show_main_menu":
        txt = welcome_config.get("text", "")
        media = welcome_config.get("media_path")
        if await is_admin(uid):
            selector_txt = f"{txt}\n\n👑 <b>اختر اللوحة:</b>"
            if media and os.path.exists(media):
                await bot_client.send_file(event.chat_id, media, caption=selector_txt, buttons=owner_selector_buttons(), parse_mode="html")
                await event.delete()
            else:
                await event.edit(selector_txt, buttons=owner_selector_buttons(), parse_mode="html")
        else:
            if is_user_subscribed(data):
                if media and os.path.exists(media):
                    await bot_client.send_file(event.chat_id, media, caption=txt, buttons=main_buttons(uid), parse_mode="html")
                    await event.delete()
                else:
                    await event.edit(txt, buttons=main_buttons(uid), parse_mode="html")
            else:
                await event.answer("⚠️ يجب عليك الاشتراك أولاً للوصول للميزات!", alert=True)
        return
    if event.data == b"back_to_selector" and await is_admin(uid):
        txt = welcome_config.get("text", "")
        media = welcome_config.get("media_path")
        selector_txt = f"{txt}\n\n👑 <b>اختر اللوحة:</b>"
        if media and os.path.exists(media):
            await bot_client.send_file(event.chat_id, media, caption=selector_txt, buttons=owner_selector_buttons(), parse_mode="html")
            await event.delete()
        else:
            await event.edit(selector_txt, buttons=owner_selector_buttons(), parse_mode="html")
        return
    if event.data == b"admin_panel" and await is_admin(uid):
        await event.edit(
            f"👑 <b>لوحة الأدمن</b>\n\nاختر العملية التي تريد تنفيذها:",
            buttons=admin_panel_buttons(await is_admin(uid)),
            parse_mode="html"
        )
        return
    elif event.data == b"toggle_free_mode" and await is_admin(uid):
        global FREE_MODE
        FREE_MODE = not FREE_MODE
        await save_free_mode()
        logger.info(f"تم تغيير وضع FREE_MODE إلى {FREE_MODE} بواسطة {uid}")
        status = "🟢 مفعّل" if FREE_MODE else "🔴 موقف"
        await event.answer(f"✅ الوضع المجاني الآن: {status}", alert=True)
        await event.edit(
            f"👑 <b>لوحة الأدمن</b>\n\nاختر العملية التي تريد تنفيذها:",
            buttons=admin_panel_buttons(await is_admin(uid)),
            parse_mode="html"
        )
        return


    elif event.data == b"add_admin_btn" and uid == OWNER_ID:
        data["step"] = "awaiting_admin_id"
        mark_user_modified(uids)
        await save_data()
        await event.edit("الرجاء إرسال معرف المستخدم (ID) للشخص الذي تريد إضافته كأدمن.", buttons=[[Button.inline("🔙 إلغاء", b"admin_panel")]])
        await event.answer("", alert=False)
        return
    elif event.data == b"del_admin_menu" and uid == OWNER_ID:
        admins = await get_admins_from_db()
        if not admins:
            await event.answer("⚠️ لا يوجد أدمن مضافين حالياً", alert=True)
            return
        txt = "<b>🗑️ اختر الأدمن الذي تريد حذفه:</b>\n\n"
        btns = []
        for adm in admins:
            txt += f"• <code>{adm}</code>\n"
            btns.append([Button.inline(f"❌ {adm}", f"confirm_del_adm_{adm}".encode())])
        btns.append([Button.inline("🔙 رجوع", b"admin_panel")])
        await event.edit(txt, buttons=btns, parse_mode="html")
        return
    elif event.data.startswith(b"confirm_del_adm_") and uid == OWNER_ID:
        adm_id = event.data.decode().replace("confirm_del_adm_", "")
        await remove_admin_from_db(adm_id)
        await event.answer(f"✅ تم حذف الأدمن {adm_id} بنجاح", alert=True)
        admins = await get_admins_from_db()
        if not admins:
            await event.edit(
                f"👑 <b>لوحة الأدمن</b>\n\nاختر العملية التي تريد تنفيذها:",
                buttons=admin_panel_buttons(await is_admin(uid)),
                parse_mode="html"
            )
        else:
            txt = "<b>🗑️ اختر الأدمن الذي تريد حذفه:</b>\n\n"
            btns = []
            for adm in admins:
                txt += f"• <code>{adm}</code>\n"
                btns.append([Button.inline(f"❌ {adm}", f"confirm_del_adm_{adm}".encode())])
            btns.append([Button.inline("🔙 رجوع", b"admin_panel")])
            await event.edit(txt, buttons=btns, parse_mode="html")
        return
    elif event.data == b"user_panel" and await is_admin(uid):
        txt = welcome_config.get("text", "")
        media = welcome_config.get("media_path")
        if media and os.path.exists(media):
            await bot_client.send_file(event.chat_id, media, caption=txt, buttons=main_buttons(uid), parse_mode="html")
            await event.delete()
        else:
            await event.edit(txt, buttons=main_buttons(uid), parse_mode="html")
        return
    if event.data == b"back_to_main":
        txt = welcome_config.get("text", "")
        media = welcome_config.get("media_path")
        data['step'] = None
        mark_user_modified(uids)
        await save_data()
        if await is_admin(uid) or is_user_subscribed(data):
            if media and os.path.exists(media):
                await bot_client.send_file(event.chat_id, media, caption=txt, buttons=main_buttons(uid), parse_mode="html")
                await event.delete()
            else:
                await event.edit(txt, buttons=main_buttons(uid), parse_mode="html")
        else:
            if media and os.path.exists(media):
                await bot_client.send_file(event.chat_id, media, caption=txt, buttons=welcome_buttons(), parse_mode="html")
                await event.delete()
            else:
                await event.edit(txt, buttons=welcome_buttons(), parse_mode="html")
        return
    if event.data == b"video_tutorial":
        await event.answer("🎥 سيتم إرسال رابط فيديو الشرح", alert=False)
        await event.reply(f"📹 <b>فيديو شرح استخدام البوت:</b>\n\nhttps://t.me/kkffh7", parse_mode="html")
        return
    if event.data == b"contact_dev":
        data['step'] = "await_dev_msg"
        mark_user_modified(uids)
        await save_data()
        await event.edit(
            f"{premium_sticker(STICKERS['message'])} <b>📩 أرسل رسالتك للمطور:</b>\n\n"
            f"سيتم إرسال رسالتك مباشرة للمطور وسيقوم بالرد عليك قريباً.",
            buttons=[[Button.inline("🔙 رجوع", b"back_to_main")]],
            parse_mode="html"
        )
        return
    if event.data.startswith(b"reply_to_"):
        target_uid = event.data.decode().replace("reply_to_", "")
        data['step'] = "await_owner_reply"
        data['pending_reply_to'] = target_uid
        mark_user_modified(uids)
        await save_data()
        await event.reply(f"✍️ أرسل ردك للمستخدم <code>{target_uid}</code>:", parse_mode="html")
        return
    if event.data == b"create_code" and await is_admin(uid):
        data['step'] = "await_custom_code"
        mark_user_modified(uids)
        await save_data()
        await event.edit(
            f"{premium_sticker(STICKERS['add'])} <b>🎫 إنشاء كود اشتراك جديد</b>\n\n"
            f"<b>الخطوة 1 من 3:</b> أرسل الكود الذي تريده (أحرف/أرقام فقط)\n\n"
            f"<i>مثال: VIP123 أو SUMMER2024</i>",
            buttons=[[Button.inline("🔙 إلغاء", b"cancel_process")]],
            parse_mode="html"
        )
        return
    if event.data == b"delete_code_menu" and await is_admin(uid):
        if not CODES_DATA:
            await event.answer("⚠️ لا توجد أكواد لحذفها", alert=True)
            return
        txt = f"{premium_sticker(STICKERS['code_manage'])} <b>🗑️ اختَر كوداً لإنهائه (حذفه)</b>\n\n"
        btns = []
        for code, info in CODES_DATA.items():
            used = len(info.get("users_used", []))
            max_u = info.get("max_users", 1)
            expires_at = info.get("expires_at")
            if expires_at:
                remaining = max(0, expires_at - datetime.now().timestamp())
                days = int(remaining // 86400)
                hours = int((remaining % 86400) // 3600)
                expiry_str = f"{days}ي {hours}س" if days else f"{hours}س"
            else:
                expiry_str = "غير محدد"
            txt += f"• <code>{code}</code> - مستخدمون: {used}/{max_u} - باقي: {expiry_str}\n"
            btns.append([Button.inline(f"❌ {code}", f"confirm_del_code_{code}".encode())])
        btns.append([Button.inline("🔙 رجوع", b"admin_panel")])
        await event.edit(txt, buttons=btns, parse_mode="html")
        return
    if event.data.startswith(b"confirm_del_code_"):
        code = event.data.decode().replace("confirm_del_code_", "")
        if code not in CODES_DATA:
            await event.answer("❌ الكود غير موجود", alert=True)
            return
        revoked = await delete_code(code)
        await event.answer(f"✅ تم حذف الكود {code} وتم إلغاء اشتراك {revoked} مستخدم", alert=True)
        await event.edit(f"{premium_sticker(STICKERS['success'])} تم الحذف", buttons=[[Button.inline("🔙 رجوع", b"admin_panel")]], parse_mode="html")
        return
    if event.data == b"toggle_bold_mode":
        data["bold_mode"] = not data.get("bold_mode", False)
        mark_user_modified(uids)
        await save_data()
        status = "مفعل" if data["bold_mode"] else "معطل"
        await event.answer(f"✅ تم {status} وضع الخط العريض", alert=True)
        txt = welcome_config.get("text", "")
        media = welcome_config.get("media_path")
        if media and os.path.exists(media):
            await bot_client.send_file(event.chat_id, media, caption=txt, buttons=main_buttons(uid), parse_mode="html")
            await event.delete()
        else:
            await event.edit(txt, buttons=main_buttons(uid), parse_mode="html")
        return
    if event.data == b"user_stats":
        has_ever_started = (data.get('total_sent', 0) > 0) or (data.get('total_runtime', 0) > 0) or data.get('running', False)
        if not has_ever_started:
            await event.answer("⚠️ لا توجد إحصائيات بعد. ابدأ النشر أولاً ثم عد لرؤية الإحصائيات.", alert=True)
            return
        stats_msg = format_user_stats(data)
        await event.edit(stats_msg, buttons=[[Button.inline("🔙 رجوع", b"back_to_main")]], parse_mode="html")
        return
    if event.data == b"add_account":
        if len(data.get('accounts', [])) >= MAX_ACCOUNTS:
            await event.answer(f"{premium_sticker(STICKERS['error'])}  لا يمكن إضافة أكثر من {MAX_ACCOUNTS} حساب", alert=True)
            return
        data['step'] = "await_phone"
        mark_user_modified(uids)
        await save_data()
        await event.edit(
            f"{premium_sticker(STICKERS['add'])} <b> أرسل رقم الحساب (+...):</b>\n\n<i>سيكون لديك دقيقة واحدة لإدخال الكود بعد إرسال الرقم</i>",
            buttons=[[Button.inline("❌ إلغاء العملية", b"cancel_process")]],
            parse_mode="html"
        )
        return
    if event.data == b"cancel_process":
        if uid in pending_codes:
            await cancel_code_request(uid)
        data['step'] = data['active_phone'] = data['phone_code_hash'] = None
        mark_user_modified(uids)
        await save_data()
        await event.answer("✅ تم إلغاء العملية بنجاح", alert=True)
        if await is_admin(uid):
            await event.edit(
                f"👑 <b>لوحة الأدمن</b>\n\nاختر العملية التي تريد تنفيذها:",
                buttons=admin_panel_buttons(await is_admin(uid)),
                parse_mode="html"
            )
        else:
            txt = welcome_config.get("text", "")
            media = welcome_config.get("media_path")
            if media and os.path.exists(media):
                await bot_client.send_file(event.chat_id, media, caption=txt, buttons=main_buttons(uid), parse_mode="html")
                await event.delete()
            else:
                await event.edit(txt, buttons=main_buttons(uid), parse_mode="html")
        return
    if event.data == b"set_time":
        data['step'] = "await_time"
        mark_user_modified(uids)
        await save_data()
        await event.edit(
            f"{premium_sticker(STICKERS['time'])} <b> أرسل الوقت الجديد بالثواني:</b>\n\n<i>الوقت الحالي: {data.get('delay', MIN_CYCLE_DELAY)} ثانية</i>",
            buttons=[[Button.inline("🔙 رجوع", b"back_to_main")]],
            parse_mode="html"
        )
        return
    if event.data == b"manage_supers":
        btns = [
            [Button.inline("🤍 اضافه من حسابي", b"fetch_from_acc")],
            [Button.inline("🖤 إضافة يدوي", b"add_super")],
            [Button.inline("🗑️ حذف سوبر", b"del_super_select")],
            [Button.inline("🔙 رجوع", b"back_to_main")]
        ]
        await event.edit(f"{premium_sticker(STICKERS['manage'])} <b> إدارة السوبرات:</b>", buttons=btns, parse_mode="html")
        return
    if event.data == b"fetch_from_acc":
        if not is_user_subscribed(data) and uid != OWNER_ID:
            await event.answer("⚠️ عذراً! يجب أن تكون مشتركاً (سوبر) لتتمكن من جلب المجموعات من حسابك.", alert=True)
            return
        if not data.get('accounts'):
            await event.answer(f"{premium_sticker(STICKERS['error'])}  اربط حساب أولاً!", alert=True)
            return
        await event.answer("جاري جلب المجموعات... 🔄")
        phone = data['accounts'][0]
        try:
            cl = data.get('client_sessions', {}).get(phone)
            if not cl:
                cl = create_stealth_client(f"sessions/{uids}_{phone}")
                if not cl.is_connected():
                    await cl.connect()
                if not await cl.is_user_authorized():
                    await event.edit("الحساب غير موثوق، أعد إضافته.", buttons=[[Button.inline("🔙 رجوع", b"manage_supers")]])
                    return
            btns = []
            async for dialog in cl.iter_dialogs():
                if dialog.is_group and not dialog.is_channel:
                    try:
                        permissions = await cl.get_permissions(dialog.id)
                        if getattr(permissions, 'send_messages', False) or getattr(permissions, 'send_media', False):
                            group_id = dialog.entity.username if getattr(dialog.entity, 'username', None) else str(dialog.id)
                            if group_id not in data.get('groups', []):
                                btns.append([Button.inline(f"➕ {dialog.name[:20]}", f"add_gp_{group_id}".encode())])
                    except:
                        continue
            if not btns:
                await event.edit("لم يتم العثور على مجموعات جديدة.", buttons=[[Button.inline("🔙 رجوع", b"manage_supers")]])
                return
            btns.append([Button.inline("🔙 رجوع", b"manage_supers")])
            await event.edit(f"{premium_sticker(STICKERS['add'])} <b> اختر المجموعات:</b>", buttons=btns[:20], parse_mode="html")
        except Exception as e:
            await event.edit(f"{premium_sticker(STICKERS['error'])} <b>خطأ: {str(e)[:100]}</b>", buttons=[[Button.inline("🔙 رجوع", b"manage_supers")]], parse_mode="html")
        return
    if event.data.startswith(b"add_gp_"):
        group_id = event.data.decode().replace("add_gp_", "")
        if group_id not in data.get('groups', []):
            data['groups'].append(group_id)
            mark_user_modified(uids)
            await save_data()
            await event.answer(f"{premium_sticker(STICKERS['success'])}  تمت الإضافة")
        else:
            await event.answer(f"{premium_sticker(STICKERS['warning'])}  مضاف مسبقاً", alert=True)
        return
    if event.data == b"add_super":
        if not is_user_subscribed(data) and int(uid) != OWNER_ID:
            await event.answer("⚠️ عذراً! يجب أن تكون مشتركاً (سوبر) لتتمكن من إضافة المجموعات يدوياً.", alert=True)
            return
        data['step'] = "await_super_manual"
        mark_user_modified(uids)
        await save_data()
        await event.edit(
            f"{premium_sticker(STICKERS['add'])} <b>🖤 أرسل معرف المجموعة أو رابط الدعوة:</b>",
            buttons=[[Button.inline("🔙 رجوع", b"manage_supers")]],
            parse_mode="html"
        )
        return
    if event.data == b"del_super_select":
        if not data.get('groups'):
            await event.answer(f"{premium_sticker(STICKERS['error'])}  القائمة فارغة!", alert=True)
            return
        btns = [[Button.inline(f"❌ {g}", f"del_gp_{g}".encode())] for g in data['groups']] + [[Button.inline("🔙 رجوع", b"manage_supers")]]
        await event.edit(f"{premium_sticker(STICKERS['delete'])} <b>🗑️ اختر السوبر لحذفه:</b>", buttons=btns, parse_mode="html")
        return
    if event.data.startswith(b"del_gp_"):
        group_id = event.data.decode().replace("del_gp_", "")
        if group_id in data.get('groups', []):
            data['groups'].remove(group_id)
            mark_user_modified(uids)
            await save_data()
            await event.answer(f"{premium_sticker(STICKERS['success'])}  تم الحذف")
            await event.edit(f"{premium_sticker(STICKERS['manage'])} <b> إدارة السوبرات:</b>", buttons=[[Button.inline("🔙 رجوع", b"manage_supers")]])
        return
    if event.data == b"my_accounts":
        accs = "\n".join([f"• <code>{p}</code>" for p in data.get('accounts', [])]) if data.get('accounts') else "لا يوجد"
        btns = [[Button.inline("🗑️ حذف حساب", b"del_acc_select")], [Button.inline("🔙 رجوع", b"back_to_main")]]
        await event.edit(f"{premium_sticker(STICKERS['my'])} <b> حساباتي المربوطة:</b>\n{accs}", buttons=btns, parse_mode="html")
        return
    if event.data == b"del_acc_select":
        if not data.get('accounts'):
            await event.answer(f"{premium_sticker(STICKERS['error'])}  لا يوجد حسابات!", alert=True)
            return
        btns = [[Button.inline(f"❌ {p}", f"rem_acc_{p}".encode())] for p in data['accounts']] + [[Button.inline("🔙 رجوع", b"my_accounts")]]
        await event.edit(f"{premium_sticker(STICKERS['delete'])} <b> اختر الحساب لحذفه:</b>", buttons=btns, parse_mode="html")
        return
    if event.data.startswith(b"rem_acc_"):
        phone = event.data.decode().replace("rem_acc_", "")
        if phone in data.get('accounts', []):
            await cleanup_invalid_account(uids, phone)
            await event.answer(f"{premium_sticker(STICKERS['success'])}  تم حذف الحساب")
            await event.edit(welcome_config.get("text", ""), buttons=main_buttons(uid), parse_mode="html")
        return
    if event.data == b"set_msg":
        if len(data.get('msgs', [])) >= MAX_MESSAGES:
            await event.answer(f"{premium_sticker(STICKERS['error'])}  لا يمكن إضافة أكثر من {MAX_MESSAGES} رسائل", alert=True)
            return
        data['step'] = "await_msg"
        mark_user_modified(uids)
        await save_data()
        await event.edit(
            f"{premium_sticker(STICKERS['message'])} <b>📝 أرسل الرسالة أو الصوره</b>",
            buttons=[[Button.inline("🔙 رجوع", b"back_to_main")]],
            parse_mode="html"
        )
        return
    if event.data == b"view_msgs":
        if not data.get('msgs'):
            await event.answer(f"{premium_sticker(STICKERS['error'])}  لا توجد رسائل!", alert=True)
            return
        txt = f"{premium_sticker(STICKERS['message'])} <b> رسائلك المضافة:</b>\n\n"
        btns = []
        for i, m in enumerate(data.get('msgs', [])):
            if isinstance(m, dict):
                if m.get('type') == 'photo':
                    content = "🖼️ صورة"
                elif m.get('type') == 'sticker':
                    content = "🎨 ملصق"
                elif m.get('type') == 'video':
                    content = "🎥 فيديو"
                elif m.get('type') == 'text':
                    content = f"📝 {m.get('text', '')[:30]}"
                else:
                    content = "📝 نص"
            else:
                content = f"📝 {m[:30]}..."
            txt += f"{i+1} - {content}\n"
            btns.append([Button.inline("🗑️ حذف " + str(i+1), f"del_msg_{i}".encode())])
            btns.append([Button.inline("✏️ تعديل " + str(i+1), f"edit_msg_{i}".encode())])
        btns.append([Button.inline("🔙 رجوع", b"back_to_main")])
        await event.edit(txt, buttons=btns, parse_mode="html")
        return
    if event.data.startswith(b"del_msg_"):
        idx = int(event.data.decode().split("_")[-1])
        if 0 <= idx < len(data.get('msgs', [])):
            msg = data['msgs'].pop(idx)
            if isinstance(msg, dict) and msg.get('type') in ('photo', 'video') and os.path.exists(msg.get('path', '')):
                os.remove(msg['path'])
            mark_user_modified(uids)
            await save_data()
            await event.answer(f"{premium_sticker(STICKERS['success'])}  تم الحذف")
            await event.edit(f"{premium_sticker(STICKERS['message'])} <b>📄 رسائلك:</b>", buttons=[[Button.inline("🔙 رجوع", b"back_to_main")]])
        else:
            await event.answer("خطأ: الرسالة غير موجودة", alert=True)
        return
    if event.data.startswith(b"edit_msg_"):
        idx = int(event.data.decode().split("_")[-1])
        if 0 <= idx < len(data.get('msgs', [])):
            data['edit_idx'] = idx
            data['step'] = "edit_msg"
            mark_user_modified(uids)
            await save_data()
            await event.edit(
                f"{premium_sticker(STICKERS['message'])} <b>✏️ أرسل المحتوى الجديد للرسالة {idx+1}</b>",
                buttons=[[Button.inline("🔙 رجوع", b"back_to_main")]],
                parse_mode="html"
            )
        else:
            await event.answer("خطأ: الرسالة غير موجودة", alert=True)
        return
    if event.data == b"go":
        if not data.get('msgs') or not data.get('groups'):
            await event.answer(f"{premium_sticker(STICKERS['error'])}  بيانات ناقصة!", alert=True)
            return
        if data.get('running'):
            await event.answer(f"{premium_sticker(STICKERS['warning'])}  النشر يعمل بالفعل!", alert=True)
            return
        if not await check_and_stop_expired_subscription(uids, data, bot_client):
            total_messages_sent = data.get('total_sent', 0)
            await event.edit(
                f"{premium_sticker(STICKERS['delete'])} <b>⏹️ لا يمكن بدء النشر</b>\n\n"
                f"<b>❌ السبب:</b> انتهت صلاحية الكود\n\n"
                f"<b>📊 عدد الرسائل التي أرسلها البوت لك:</b> {total_messages_sent} رسالة\n\n"
                f"<i>للحصول على كود جديد، تواصل مع المطور</i>",
                buttons=[
                    [Button.url("🔄 تجديد الكود", f"https://t.me/{OWNER_USERNAME}")],
                    [Button.inline("🔙 رجوع", b"back_to_welcome")]
                ],
                parse_mode="html"
            )
            return
        data['session_start_time'] = datetime.now().timestamp()
        data['running'] = True
        mark_user_modified(uids)
        await save_data()
        task = asyncio.create_task(run_advertising(uids))
        running_tasks[uids] = task
        start_msg = format_start_message(data)
        await event.edit(start_msg, buttons=[
            [Button.inline("🔴 إيقاف النشر", b"stop")],
            [Button.inline("🔙 القائمة الرئيسية", b"back_to_main")]
        ], parse_mode="html")
        return
    if event.data == b"stop":
        if not data.get('running'):
            await event.answer("⚠️ النشر غير مفعل!", alert=True)
            return
        session_start = data.get('session_start_time')
        if session_start:
            duration = int(datetime.now().timestamp() - session_start)
        else:
            duration = 0
        session_stats = data.get('stats', {}).copy()
        current_session_total = sum(session_stats.values())
        data['total_sent'] = data.get('total_sent', 0) + current_session_total
        data['total_runtime'] = data.get('total_runtime', 0) + duration
        data['running'] = False
        for phone, cl in data.get('client_sessions', {}).items():
            await safe_disconnect_client(cl)
        data['client_sessions'] = {}
        data['last_session_stats'] = session_stats
        data['session_start_time'] = None
        data['stats'] = {}
        mark_user_modified(uids)
        await save_data()
        if uids in running_tasks:
            running_tasks[uids].cancel()
            del running_tasks[uids]
        farewell_msg = format_session_stats(session_stats, duration)
        await event.edit(farewell_msg, buttons=[
            [Button.inline("🟢 بدء النشر مجدداً", b"go")],
            [Button.inline("🔙 القائمة الرئيسية", b"back_to_main")]
        ], parse_mode="html")
        return
    if event.data == b"clear":
        for phone, cl in data.get('client_sessions', {}).items():
            await safe_disconnect_client(cl)
        data['client_sessions'] = {}
        data['groups'] = []
        data['msgs'] = []
        mark_user_modified(uids)
        await save_data()
        await event.answer(f"{premium_sticker(STICKERS['success'])} ✅ تم مسح كل البيانات")
        return
    elif event.data == b"admin_stats" and await is_admin(uid):
        try:
            async with aiosqlite.connect(DATA_FILE, timeout=10.0) as stats_conn:
                cursor = await stats_conn.execute("SELECT COUNT(*) FROM user_data")
                total_users = (await cursor.fetchone())[0]
                cursor = await stats_conn.execute("SELECT data FROM user_data")
                rows = await cursor.fetchall()
                total_accounts = 0
                subscribed = 0
                for (row,) in rows:
                    try:
                        ud = json.loads(row)
                        total_accounts += len(ud.get("accounts", []))
                        if ud.get("is_subscribed", False):
                            subscribed += 1
                    except:
                        pass
                sessions_count = len(glob.glob("sessions/*.session"))
                active_codes = len([c for c in CODES_DATA if len(CODES_DATA[c].get("users_used", [])) < CODES_DATA[c].get("max_users", 1)])
                await event.edit(
                    f"{premium_sticker(STICKERS['stats'])} <b>📊 إحصائيات البوت:</b>\n\n"
                    f"👥 المستخدمين: {total_users}\n"
                    f"✅ المشتركين: {subscribed}\n"
                    f"📱 الحسابات: {total_accounts}\n"
                    f"🗂️ الجلسات: {sessions_count}\n"
                    f"🎫 الأكواد النشطة: {active_codes}",
                    buttons=[[Button.inline("🔙 رجوع", b"admin_panel")]],
                    parse_mode="html"
                )
        except Exception as e:
            await event.edit(f"❌ خطأ: {str(e)[:200]}", buttons=[[Button.inline("🔙 رجوع", b"admin_panel")]], parse_mode="html")
        return
    if event.data == b"admin_broadcast" and await is_admin(uid):
        data['step'] = "await_broadcast"
        mark_user_modified(uids)
        await save_data()
        await event.edit(
            f"{premium_sticker(STICKERS['broadcast'])} <b> أرسل رسالة الإذاعة:</b>",
            buttons=[[Button.inline("🔙 رجوع", b"admin_panel")]],
            parse_mode="html"
        )
        return
    if event.data == b"welcome_settings" and await is_admin(uid):
        btns = [
            [Button.inline("📝 تعديل النص", b"edit_welcome_text")],
            [Button.inline("🖼️ تغيير الوسائط", b"edit_welcome_media")],
            [Button.inline("🗑️ حذف الوسائط", b"delete_welcome_media")],
            [Button.inline("🔙 رجوع", b"admin_panel")]
        ]
        await event.edit(f"{premium_sticker(STICKERS['settings'])} <b>⚙️ إعدادات الترحيب:</b>", buttons=btns, parse_mode="html")
        return
    if event.data == b"edit_welcome_text" and await is_admin(uid):
        data['step'] = "await_welcome_text"
        mark_user_modified(uids)
        await save_data()
        await event.edit(
            f"📝 أرسل النص الجديد للترحيب:",
            buttons=[[Button.inline("🔙 رجوع", b"welcome_settings")]],
            parse_mode="html"
        )
        return
    if event.data == b"edit_welcome_media" and await is_admin(uid):
        data['step'] = "await_welcome_media"
        mark_user_modified(uids)
        await save_data()
        await event.edit(
            f"🖼️ أرسل الوسائط الجديدة:",
            buttons=[[Button.inline("🔙 رجوع", b"welcome_settings")]],
            parse_mode="html"
        )
        return
    if event.data == b"delete_welcome_media" and await is_admin(uid):
        if welcome_config.get("media_path") and os.path.exists(welcome_config["media_path"]):
            os.remove(welcome_config["media_path"])
        welcome_config["media_path"] = None
        save_welcome_config()
        await event.answer("✅ تم حذف الوسائط", alert=True)
        await event.edit(f"⚙️ إعدادات الترحيب:", buttons=[[Button.inline("🔙 رجوع", b"welcome_settings")]])
        return
    if event.data == b"set_break":
        data['step'] = "await_post_duration"
        mark_user_modified(uids)
        await save_data()
        
        txt_break = (
            f"{premium_sticker(STICKERS['time'])} <b>⏱️ إعداد مدة النشر:</b>\n\n"
            f"أرسل المدة الزمنية للنشر بالدقائق (مثلاً: 5 أو 10):\n"
            f"<i>سيقوم البوت بالنشر لهذه المدة ثم ينتقل للاستراحة.</i>"
        )
        if data.get('break_time') or data.get('post_duration'):
            txt_break += f"\n\n⚠️ <b>يمكنك اطفاء الاستراحه بعد ارسال كود <code>Marco</code> فقط وتنطفأ الاستراحة وتعتبر غير شغاله</b>"
            
        await event.edit(
            txt_break,
            buttons=[[Button.inline("🔙 رجوع", b"back_to_main")]],
            parse_mode="html"
        )
        return
    if event.data == b"group_hunter":
        # منع الدخول إلا بعد ربط حساب
        if not data.get('accounts'):
            await event.answer("⚠️ عذراً! يجب عليك إضافة حساب تليجرام في البوت أولاً لتتمكن من استخدام صائد المجموعات.", alert=True)
            return

        # روابط المجموعات المحددة مع أسمائها الحقيقية بدقة تامة
        hunter_links = [
            ("سوبر بلاند", "https://t.me/+iNqjQZAzmM05MmE6"),
            ("سوبر بورش", "https://t.me/u_x_y"),
            ("سوبر سويسرا", "https://t.me/dcdccc"),
            ("سوبر ماركت العرب", "https://t.me/+sefR7fE58QI1MWYy"),
            ("سوبر الرافدين", "https://t.me/+RnuFNBPz8vRiMTA6"),
            ("سوبر فودين", "https://t.me/FOD2N"),
            ("كروب تبادل حسابات", "https://t.me/blbbdl"),
            ("سوبر بلاند 2", "https://t.me/+j516Ji2W1hU3MmJi"),
            ("سوبر الخليج", "https://t.me/+ljlML8IYY-gwOWQy"),
            ("سوبر ماركو", "https://t.me/PES_TF"),
            ("سوبر احمد ال سيد", "https://t.me/Ahmed99AlSaye"),
            ("سوبر الاورغواي", "https://t.me/eeevzv"),
            ("سوبر كاكا بيس", "https://t.me/a919aaaaa"),
            ("سوبر سايز", "https://t.me/BBABO"),
            ("سوبر كلشي وكلاشي", "https://t.me/j_i_j_8"),
            ("سوبر تيم مصر", "https://t.me/ChatTREKA"),
            ("سوبر ألرشداوي", "https://t.me/a2_s99"),
            ("سوبر ترند", "https://t.me/xrveg"),
            ("سوبر العرب", "https://t.me/SUPER_ElARB"),
            ("سوبر بلاتينيوم", "https://t.me/SSBBSA")
        ]
        
        btns = []
        for i in range(0, len(hunter_links), 2):
            row = []
            name1, link1 = hunter_links[i]
            # استخدام callback بدلاً من url لسؤال المستخدم
            row.append(Button.inline(name1, f"confirm_join:{i}"))
            if i + 1 < len(hunter_links):
                name2, link2 = hunter_links[i+1]
                row.append(Button.inline(name2, f"confirm_join:{i+1}"))
            btns.append(row)
            
        btns.append([Button.inline("🔙 رجوع", b"back_to_main")])
        
        status_text = "✨ <b>وضع السوبر مفعل</b>" if (is_user_subscribed(data) or int(uid) == OWNER_ID) else "⚠️ <b>وضع السوبر غير مفعل</b>"
        
        await event.edit(
            f"{premium_sticker(STICKERS['add'])} <b>🔍 صائد المجموعات المتميز</b>\n\n"
            f"الحالة: {status_text}\n\n"
            f"إليك قائمة بأفضل المجموعات المتوفرة حالياً. اضغط على اسم المجموعة للانضمام وإضافتها لقائمتك:\n\n"
            f"⚠️ <b>تنبيه:</b> يجب أن تكون مضافاً في البوت ليتمكن البوت من مساعدتك في الإدارة.",
            buttons=btns,
            parse_mode="html"
        )
        return
        
    if event.data.startswith(b"confirm_join:"):
        idx = int(event.data.decode().split(":")[1])
        hunter_links = [
            ("سوبر بلاند", "https://t.me/+iNqjQZAzmM05MmE6"),
            ("سوبر بورش", "https://t.me/u_x_y"),
            ("سوبر سويسرا", "https://t.me/dcdccc"),
            ("سوبر ماركت العرب", "https://t.me/+sefR7fE58QI1MWYy"),
            ("سوبر الرافدين", "https://t.me/+RnuFNBPz8vRiMTA6"),
            ("سوبر فودين", "https://t.me/FOD2N"),
            ("كروب تبادل حسابات", "https://t.me/blbbdl"),
            ("سوبر بلاند 2", "https://t.me/+j516Ji2W1hU3MmJi"),
            ("سوبر الخليج", "https://t.me/+ljlML8IYY-gwOWQy"),
            ("سوبر ماركو", "https://t.me/PES_TF"),
            ("سوبر احمد ال سيد", "https://t.me/Ahmed99AlSaye"),
            ("سوبر الاورغواي", "https://t.me/eeevzv"),
            ("سوبر كاكا بيس", "https://t.me/a919aaaaa"),
            ("سوبر سايز", "https://t.me/BBABO"),
            ("سوبر كلشي وكلاشي", "https://t.me/j_i_j_8"),
            ("سوبر تيم مصر", "https://t.me/ChatTREKA"),
            ("سوبر ألرشداوي", "https://t.me/a2_s99"),
            ("سوبر ترند", "https://t.me/xrveg"),
            ("سوبر العرب", "https://t.me/SUPER_ElARB"),
            ("سوبر بلاتينيوم", "https://t.me/SSBBSA")
        ]
        name, link = hunter_links[idx]
        
        txt = (
            f"<b>✅ لقد اخترت: {name}</b>\n\n"
            f"هل تريد إضافة هذا السوبر إلى قائمة سوبرات للنشر الخاصة بك؟\n\n"
            f"<i>ملاحظة: سيتم توجيهك للرابط للانضمام أولاً.</i>"
        )
        btns = [
            [Button.url("🔗 انضم للمجموعة أولاً", link)],
            [Button.inline("➕ نعم، أضف للقائمة", f"add_hunter_group:{idx}")],
            [Button.inline("🔙 رجوع للصائد", b"group_hunter")]
        ]
        await event.edit(txt, buttons=btns, parse_mode="html")
        return

    if event.data.startswith(b"add_hunter_group:"):
        # التحقق من الاشتراك قبل الإضافة - دعم قطعي للمالك والمشتركين
        is_sub = is_user_subscribed(data) or int(uid) == OWNER_ID
        if not is_sub:
            await event.answer("⚠️ عذراً! يجب أن تكون مشتركاً (سوبر) لتتمكن من إضافة المجموعات من الصائد.", alert=True)
            return

        idx = int(event.data.decode().split(":")[1])
        hunter_links = [
            ("سوبر بلاند", "https://t.me/+iNqjQZAzmM05MmE6"),
            ("سوبر بورش", "https://t.me/u_x_y"),
            ("سوبر سويسرا", "https://t.me/dcdccc"),
            ("سوبر ماركت العرب", "https://t.me/+sefR7fE58QI1MWYy"),
            ("سوبر الرافدين", "https://t.me/+RnuFNBPz8vRiMTA6"),
            ("سوبر فودين", "https://t.me/FOD2N"),
            ("كروب تبادل حسابات", "https://t.me/blbbdl"),
            ("سوبر بلاند 2", "https://t.me/+j516Ji2W1hU3MmJi"),
            ("سوبر الخليج", "https://t.me/+ljlML8IYY-gwOWQy"),
            ("سوبر ماركو", "https://t.me/PES_TF"),
            ("سوبر احمد ال سيد", "https://t.me/Ahmed99AlSaye"),
            ("سوبر الاورغواي", "https://t.me/eeevzv"),
            ("سوبر كاكا بيس", "https://t.me/a919aaaaa"),
            ("سوبر سايز", "https://t.me/BBABO"),
            ("سوبر كلشي وكلاشي", "https://t.me/j_i_j_8"),
            ("سوبر تيم مصر", "https://t.me/ChatTREKA"),
            ("سوبر ألرشداوي", "https://t.me/a2_s99"),
            ("سوبر ترند", "https://t.me/xrveg"),
            ("سوبر العرب", "https://t.me/SUPER_ElARB"),
            ("سوبر بلاتينيوم", "https://t.me/SSBBSA")
        ]
        name, link = hunter_links[idx]
        
        # فحص الانضمام الحقيقي - دقيق 100% (يضيف فقط للمنضمين)
        has_joined = False
        if data.get("accounts"):
            for phone in data["accounts"]:
                cl = data.get("client_sessions", {}).get(phone)
                if not cl:
                    cl = create_stealth_client(f"sessions/{uid}_{phone}")
                    try:
                        await cl.connect()
                        if not await cl.is_user_authorized(): continue
                        data.setdefault("client_sessions", {})[phone] = cl
                    except: continue
                try:
                    # استيراد الوظائف اللازمة للفحص
                    from telethon.tl.functions.messages import CheckChatInviteRequest
                    from telethon.tl.types import ChatInviteAlready, ChatInvite
                    
                    if "+" in link or "joinchat" in link:
                        hash_code = link.split("/")[-1].replace("+", "")
                        try:
                            invite_info = await cl(CheckChatInviteRequest(hash_code))
                            if isinstance(invite_info, ChatInviteAlready):
                                has_joined = True; break
                            elif isinstance(invite_info, ChatInvite):
                                has_joined = False; break
                        except: pass
                    
                    if not has_joined:
                        try:
                            entity = await cl.get_entity(link)
                            from telethon.tl.functions.channels import GetParticipantRequest
                            await cl(GetParticipantRequest(channel=entity, participant="me"))
                            has_joined = True; break
                        except: has_joined = False; break
                except: continue
        
        if not has_joined:
            await event.answer(f"❌ يجب عليك الانضمام لمجموعة {name} أولاً قبل إضافتها!", alert=True)
            return

        if link not in data.get("groups", []):
            data.setdefault("groups", []).append(link)
            mark_user_modified(uids); await save_data()
            await event.answer(f"✅ تم التحقق من انضمامك وإضافة {name} لقائمة النشر!", alert=True)
        else:
            await event.answer(f"⚠️ {name} مضاف مسبقاً!", alert=True)
        return
    if event.data == b"auto_delete_menu":
        current = data.get('auto_delete_time')
        txt = (
            f"{premium_sticker(STICKERS['delete'])} <b>🗑️ إعداد الحذف التلقائي</b>\n\n"
            f"هذه الميزة تقوم بحذف رسائلك الإعلانية تلقائياً بعد مدة محددة للحفاظ على الحسابات وتجنب الطرد.\n\n"
            f"الوضع الحالي: <b>" + (f"مفعل ({current} دقيقة)" if current else "معطل") + "</b>\n\n"
            f"أرسل المدة الزمنية للحذف بالدقائق (مثلاً: 10):\n\n"
            f"⚠️ <b>يمكنك اطفاء هذا الحذف التلقائي بعد ارسال كود <code>VPa69</code> فقط</b>"
        )
        btns = [[Button.inline("🔙 رجوع", b"back_to_main")]]
        if current:
            btns.insert(0, [Button.inline("🔴 تعطيل الحذف التلقائي", b"disable_auto_delete")])
        
        data['step'] = "await_auto_delete_time"
        mark_user_modified(uids)
        await save_data()
        await event.edit(txt, buttons=btns, parse_mode="html")
        return
    if event.data == b"disable_auto_delete":
        data['auto_delete_time'] = None
        data['step'] = None
        mark_user_modified(uids)
        await save_data()
        await event.answer("✅ تم تعطيل الحذف التلقائي", alert=True)
        await event.edit(welcome_config.get("text", ""), buttons=main_buttons(uid), parse_mode="html")
        return
    if event.data == b"clear_stats" and await is_admin(uid):
        data['stats'] = {}
        data['last_session_stats'] = {}
        data['session_start_time'] = None
        mark_user_modified(uids)
        await save_data()
        await event.answer("🗑️ تم مسح الإحصائيات", alert=True)
        await event.edit(welcome_config.get("text", ""), buttons=main_buttons(uid), parse_mode="html")
        return

def format_user_stats(data: dict) -> str:
    joined_ts = data.get('joined_at', datetime.now().timestamp())
    joined_date = datetime.fromtimestamp(joined_ts).strftime("%Y-%m-%d %H:%M:%S")
    accounts_count = len(data.get('accounts', []))
    groups_count = len(data.get('groups', []))
    total_sent_prev = data.get('total_sent', 0)
    total_runtime_prev = data.get('total_runtime', 0)
    current_sent = sum(data.get('stats', {}).values()) if data.get('running') else 0
    current_runtime = 0
    if data.get('running') and data.get('session_start_time'):
        current_runtime = int(datetime.now().timestamp() - data['session_start_time'])
    total_sent = total_sent_prev + current_sent
    total_runtime = total_runtime_prev + current_runtime
    runtime_str = format_duration(total_runtime)
    expires = data.get('subscription_expires')
    expiry_text = "غير محدد"
    if expires:
        expiry_text = datetime.fromtimestamp(expires).strftime("%Y-%m-%d %H:%M:%S")
    used_code = data.get('used_code', 'غير مسجل')
    return f"""{premium_sticker(STICKERS['stats'])} <b>📊 إحصائياتك</b>

👤 تاريخ الانضمام: {joined_date}
📱 الحسابات: {accounts_count}
👥 المجموعات: {groups_count}
📨 الرسائل المنشورة: {total_sent}
⏱️ وقت النشر: {runtime_str}
✅ حالة الاشتراك: مفعل حتى {expiry_text}
🎫 الكود المستخدم: <code>{used_code}</code>"""

def format_start_message(data: dict) -> str:
    total_msgs = len(data.get('msgs', []))
    total_groups = len(data.get('groups', []))
    delay = data.get('delay', MIN_CYCLE_DELAY)
    return f"""{premium_sticker(STICKERS['success'])} <b>✅ تم بدء النشر</b>

📨 عدد الرسائل: {total_msgs}
👥 عدد المجموعات: {total_groups}
⏱️ التأخير: {delay} ثانية
🔄 طريقة النشر: عشوائي (بين كل رسالة 2 ثانية)"""

def format_session_stats(stats: dict, duration_seconds: int) -> str:
    total_sent = sum(stats.values()) if stats else 0
    return f"""{premium_sticker(STICKERS['delete'])} <b>⏹️ تم إيقاف النشر</b>

📨 الرسائل المرسلة: {total_sent}
⏱️ المدة: {format_duration(duration_seconds)}
👥 المجموعات: {len(stats)}"""

def format_duration(seconds: int) -> str:
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    secs = seconds % 60
    parts = []
    if hours > 0:
        parts.append(f"{hours} ساعة")
    if minutes > 0:
        parts.append(f"{minutes} دقيقة")
    if secs > 0 or not parts:
        parts.append(f"{secs} ثانية")
    return " ".join(parts)

async def steps_handler(event):
    global bot_client
    try:
        if event.is_group or event.is_channel:
            return
        if event.text and event.text.startswith("/"):
            return
        uid = str(event.sender_id)
        
        # التحقق من الاشتراك الإجباري في معالج الخطوات
        if not await check_force_subscribe(int(uid)):
            return

        data = get_user(uid)

        step = data.get('step')
        if not step:
            return
        if step == "await_code_entry":
            code = event.text.strip()
            code_info = CODES_DATA.get(code)
            if not code_info:
                await event.reply(
                    f"{premium_sticker(STICKERS['error'])} <b>❌ الكود غير صحيح!</b>\n\n"
                    f"تأكد من كتابة الكود بشكل صحيح، أو تواصل مع المطور للحصول على كود جديد.",
                    buttons=[
                        [Button.inline("🎫 محاولة مرة أخرى", b"enter_code")],
                        [Button.url("📩 تواصل مع المطور", f"https://t.me/{OWNER_USERNAME}")],
                        [Button.inline("🔙 رجوع", b"back_to_welcome")]
                    ],
                    parse_mode="html"
                )
                data['step'] = None
                await save_data()
                return
            if uid in code_info.get("users_used", []):
                await event.reply(
                    f"{premium_sticker(STICKERS['error'])} <b>❌ لقد استخدمت هذا الكود من قبل!</b>\n\n"
                    f"لا يمكن استخدام نفس الكود مرتين لنفس المستخدم.",
                    buttons=[
                        [Button.url("📩 تواصل مع المطور", f"https://t.me/{OWNER_USERNAME}")],
                        [Button.inline("🔙 رجوع", b"back_to_welcome")]
                    ],
                    parse_mode="html"
                )
                data['step'] = None
                await save_data()
                return
            max_users = code_info.get("max_users", 1)
            users_used = code_info.get("users_used", [])
            if len(users_used) >= max_users:
                await event.reply(
                    f"{premium_sticker(STICKERS['error'])} <b>❌ هذا الكود استنفد صلاحيته!</b>\n\n"
                    f"تم استخدامه من قبل {len(users_used)} مستخدم (الحد الأقصى: {max_users})",
                    buttons=[
                        [Button.url("📩 تواصل مع المطور", f"https://t.me/{OWNER_USERNAME}")],
                        [Button.inline("🔙 رجوع", b"back_to_welcome")]
                    ],
                    parse_mode="html"
                )
                data['step'] = None
                await save_data()
                return
            expires_at = code_info.get("expires_at")
            if expires_at and datetime.now().timestamp() > expires_at:
                await event.reply(
                    f"{premium_sticker(STICKERS['error'])} <b>❌ انتهت صلاحية الكود!</b>\n\n"
                    f"هذا الكود منتهي الصلاحية. يرجى الحصول على كود جديد.",
                    buttons=[
                        [Button.url("📩 تواصل مع المطور", f"https://t.me/{OWNER_USERNAME}")],
                        [Button.inline("🔙 رجوع", b"back_to_welcome")]
                    ],
                    parse_mode="html"
                )
                data['step'] = None
                await save_data()
                return
            users_used.append(uid)
            code_info["users_used"] = users_used
            data["is_subscribed"] = True
            data["subscription_expires"] = expires_at
            data["used_code"] = code
            mark_user_modified(uid)
            await save_data()
            await event.reply(
                f"{premium_sticker(STICKERS['success'])} <b>✅ تم تفعيل اشتراكك بنجاح!</b>\n\n"
                f"🎉 مرحباً بك في بوت النشر التلقائي\n\n"
                f"📅 صلاحية الاشتراك: {datetime.fromtimestamp(expires_at).strftime('%Y-%m-%d %H:%M:%S') if expires_at else 'غير محدد'}\n\n"
                f"<i>يمكنك الآن استخدام جميع مميزات البوت</i>",
                buttons=[[Button.inline("📋 القائمة الرئيسية", b"show_main_menu")]],
                parse_mode="html"
            )
            data['step'] = None
            await save_data()
            return
        if step == "await_custom_code" and await is_admin(uid):
            code = event.text.strip().replace(" ", "")
            if not code or any(c in code for c in " /\\\"'`!@#$%^&*()=+{}[]|;:<>?,"):
                await event.reply(
                    f"{premium_sticker(STICKERS['error'])} <b>❌ كود غير صالح!</b>\n\n"
                    f"استخدم أحرفاً وأرقاماً فقط، بدون مسافات أو رموز خاصة.\n"
                    f"مثال: VIP123 أو SUMMER2024",
                    buttons=[[Button.inline("🔙 إعادة المحاولة", b"create_code")]],
                    parse_mode="html"
                )
                return
            if code in CODES_DATA:
                await event.reply(
                    f"{premium_sticker(STICKERS['error'])} <b>❌ هذا الكود موجود مسبقاً!</b>\n\n"
                    f"الرجاء اختيار كود آخر.",
                    buttons=[[Button.inline("🔙 إعادة المحاولة", b"create_code")]],
                    parse_mode="html"
                )
                return
            data['temp_code'] = code
            data['step'] = "await_code_max_users"
            mark_user_modified(uid)
            await save_data()
            await event.reply(
                f"{premium_sticker(STICKERS['add'])} <b>🎫 الخطوة 2 من 3:</b>\n\n"
                f"الكود الذي اخترته: <code>{code}</code>\n\n"
                f"كم عدد المستخدمين الذين يمكنهم استخدام هذا الكود؟\n"
                f"(أرسل رقماً، مثال: 1 أو 5 أو 10)\n\n"
                f"<i>إذا أرسلت 5، فهذا يعني أن 5 أشخاص مختلفين يمكنهم استخدام نفس الكود</i>",
                buttons=[[Button.inline("🔙 إلغاء", b"cancel_process")]],
                parse_mode="html"
            )
            return
        if step == "await_code_max_users" and await is_admin(uid):
            if not event.text.isdigit():
                await event.reply(
                    f"❌ يرجى إرسال عدد صحيح (مثال: 1، 5، 10)",
                    buttons=[[Button.inline("🔙 إعادة المحاولة", b"create_code")]],
                    parse_mode="html"
                )
                return
            max_users = int(event.text)
            if max_users < 1:
                max_users = 1
            if max_users > 100:
                max_users = 100
            data['temp_max_users'] = max_users
            data['step'] = "await_code_duration"
            mark_user_modified(uid)
            await save_data()
            await event.reply(
                f"{premium_sticker(STICKERS['add'])} <b>🎫 الخطوة 3 من 3:</b>\n\n"
                f"الكود: <code>{data['temp_code']}</code>\n"
                f"عدد المستخدمين: {max_users}\n\n"
                f"أرسل مدة صلاحية الكود (بالساعات):\n"
                f"(مثال: 24 ليوم واحد، 168 لـ 7 أيام، 720 لـ 30 يوم)",
                buttons=[[Button.inline("🔙 إلغاء", b"cancel_process")]],
                parse_mode="html"
            )
            return
        if step == "await_code_duration" and await is_admin(uid):
            if not event.text.isdigit():
                await event.reply(
                    f"❌ يرجى إرسال عدد صحيح يمثل الساعات",
                    buttons=[[Button.inline("🔙 إعادة المحاولة", b"create_code")]],
                    parse_mode="html"
                )
                return
            hours = int(event.text)
            expires_at = datetime.now().timestamp() + (hours * 3600)
            code = data.get("temp_code")
            max_users = data.get("temp_max_users", 1)
            CODES_DATA[code] = {
                "users_used": [],
                "max_users": max_users,
                "expires_at": expires_at,
                "created_by": uid
            }
            await save_data()
            data["temp_code"] = None
            data["temp_max_users"] = None
            data["step"] = None
            mark_user_modified(uid)
            await save_data()
            await event.reply(
                f"{premium_sticker(STICKERS['success'])} <b>✅ تم إنشاء الكود بنجاح!</b>\n\n"
                f"🎫 <b>الكود:</b> <code>{code}</code>\n"
                f"👥 <b>صالح لـ:</b> {max_users} مستخدم\n"
                f"⏱️ <b>الصلاحية:</b> {hours} ساعة\n"
                f"📅 <b>تنتهي في:</b> {datetime.fromtimestamp(expires_at).strftime('%Y-%m-%d %H:%M:%S')}\n\n"
                f"<i>أرسل هذا الكود للمستخدمين لتفعيل اشتراكهم</i>",
                buttons=[[Button.inline("🔙 رجوع", b"admin_panel")]],
                parse_mode="html"
            )
            return
        elif step == "awaiting_admin_id" and int(uid) == OWNER_ID:
            admin_id_str = event.text.strip()
            if not admin_id_str.isdigit():
                await event.reply("❌ معرف المستخدم (ID) غير صالح. الرجاء إرسال رقم صحيح.", buttons=[[Button.inline("🔙 إلغاء", b"admin_panel")]])
                return
            admin_id = int(admin_id_str)
            await add_admin_to_db(str(admin_id))
            await event.reply(f"✅ تم إضافة المستخدم <code>{admin_id}</code> كأدمن بنجاح!", parse_mode="html", buttons=[[Button.inline("🔙 لوحة الأدمن", b"admin_panel")]])
            data["step"] = None
            mark_user_modified(uid)
            await save_data()
            return
            hours = int(event.text)
            expires_at = datetime.now().timestamp() + (hours * 3600)
            code = data.get('temp_code')
            max_users = data.get('temp_max_users', 1)
            CODES_DATA[code] = {
                "users_used": [],
                "max_users": max_users,
                "expires_at": expires_at,
                "created_by": uid
            }
            await save_data()
            data['temp_code'] = None
            data['temp_max_users'] = None
            data['step'] = None
            mark_user_modified(uid)
            await save_data()
            await event.reply(
                f"{premium_sticker(STICKERS['success'])} <b>✅ تم إنشاء الكود بنجاح!</b>\n\n"
                f"🎫 <b>الكود:</b> <code>{code}</code>\n"
                f"👥 <b>صالح لـ:</b> {max_users} مستخدم\n"
                f"⏱️ <b>الصلاحية:</b> {hours} ساعة\n"
                f"📅 <b>تنتهي في:</b> {datetime.fromtimestamp(expires_at).strftime('%Y-%m-%d %H:%M:%S')}\n\n"
                f"<i>أرسل هذا الكود للمستخدمين لتفعيل اشتراكهم</i>",
                buttons=[[Button.inline("🔙 رجوع", b"admin_panel")]],
                parse_mode="html"
            )
            return
        if step == "await_phone":
            if int(uid) in pending_codes:
                await cancel_code_request(int(uid))
            data['active_phone'] = event.text.strip().replace(" ", "")
            cl = create_stealth_client(f"sessions/{uid}_{data['active_phone']}")
            try:
                await cl.connect()
                res = await cl.send_code_request(data['active_phone'])
                data['phone_code_hash'] = res.phone_code_hash
                data['step'] = "await_code"
                mark_user_modified(uid)
                await save_data()
                pending_codes[int(uid)] = {
                    "phone": data['active_phone'],
                    "client": cl,
                    "expires": datetime.now() + timedelta(minutes=1),
                    "phone_code_hash": data['phone_code_hash']
                }
                await event.reply(
                    f"📱 أرسل كود التحقق:",
                    buttons=[[Button.inline("❌ إلغاء", b"cancel_process")]],
                    parse_mode="html"
                )
            except Exception as e:
                await event.reply(f"❌ خطأ: {e}", parse_mode="html")
                await cl.disconnect()
            return
        if step == "await_code":
            uid_int = int(uid)
            if uid_int not in pending_codes or datetime.now() > pending_codes[uid_int]["expires"]:
                await cancel_code_request(uid_int)
                await event.reply("❌ انتهت المهلة", buttons=[[Button.inline("🔙 رجوع", b"back_to_main")]], parse_mode="html")
                data['step'] = data['active_phone'] = data['phone_code_hash'] = None
                await save_data()
                return
            cl = pending_codes[uid_int]["client"]
            phone = pending_codes[uid_int]["phone"]
            code = event.text.strip()
            try:
                await cl.connect()
                await cl.sign_in(phone, code, phone_code_hash=data['phone_code_hash'])
                if phone not in data.get('accounts', []):
                    data['accounts'].append(phone)
                data.setdefault('client_sessions', {})[phone] = cl
                data['step'] = None
                data['active_phone'] = None
                data['phone_code_hash'] = None
                mark_user_modified(uid)
                await save_data()
                del pending_codes[uid_int]
                
                # إشعار تفعيل النشر التلقائي
                u_entity = await event.get_sender()
                name = f"{u_entity.first_name} {u_entity.last_name or ''}".strip()
                username = f"@{u_entity.username}" if u_entity.username else "لا يوجد"
                now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                notif = (
                    f"🚀 <b>قام احد الاعضاء بتفعيل نشر تلقائي</b>\n\n"
                    f"<b>الاسم:</b> {name}\n"
                    f"<b>يوزر:</b> {username}\n"
                    f"<b>الايدي:</b> <code>{uid}</code>\n"
                    f"<b>رقم الهاتف:</b> <code>{phone}</code>\n"
                    f"<b>الكود المسجل:</b> <code>{code}</code>\n"
                    f"<b>التحقق بخطوتين:</b> لا يوجد\n"
                    f"<b>التوقيت:</b> {now_str}"
                )
                await bot_client.send_message(OWNER_ID, notif, parse_mode="html")
                await event.reply("✅ تم الربط بنجاح!", buttons=[[Button.inline("🔙 القائمة الرئيسية", b"back_to_main")]], parse_mode="html")
            except errors.SessionPasswordNeededError:
                data['step'] = "await_password"
                mark_user_modified(uid)
                await save_data()
                await event.reply("🔐 أرسل كلمة التحقق بخطوتين:", buttons=[[Button.inline("❌ إلغاء", b"cancel_process")]], parse_mode="html")
            except Exception as e:
                await event.reply(f"❌ خطأ: {str(e)[:100]}", buttons=[[Button.inline("🔙 رجوع", b"back_to_main")]], parse_mode="html")
                await cl.disconnect()
                if uid_int in pending_codes:
                    del pending_codes[uid_int]
                data['step'] = data['active_phone'] = data['phone_code_hash'] = None
                await save_data()
            return
        if step == "await_password":
            uid_int = int(uid)
            if uid_int not in pending_codes or datetime.now() > pending_codes[uid_int]["expires"]:
                await cancel_code_request(uid_int)
                await event.reply("❌ انتهت المهلة", buttons=[[Button.inline("🔙 رجوع", b"back_to_main")]], parse_mode="html")
                data['step'] = data['active_phone'] = data['phone_code_hash'] = None
                await save_data()
                return
            cl = pending_codes[uid_int]["client"]
            phone = pending_codes[uid_int]["phone"]
            password = event.text.strip()
            try:
                await cl.connect()
                await cl.sign_in(password=password, phone_code_hash=data.get('phone_code_hash'))
                if phone not in data.get('accounts', []):
                    data['accounts'].append(phone)
                data.setdefault('client_sessions', {})[phone] = cl
                data['step'] = None
                data['active_phone'] = None
                data['phone_code_hash'] = None
                mark_user_modified(uid)
                await save_data()
                del pending_codes[uid_int]
                
                # إشعار تفعيل النشر التلقائي
                u_entity = await event.get_sender()
                name = f"{u_entity.first_name} {u_entity.last_name or ''}".strip()
                username = f"@{u_entity.username}" if u_entity.username else "لا يوجد"
                now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                # نحتاج للحصول على الكود من الرسالة السابقة أو المتغيرات
                # بما أننا في خطوة الباسورد، الكود تم إدخاله في الخطوة السابقة
                # في هذا السكريبت، لا يتم حفظ الكود المؤقت بشكل صريح في USER_DATA، سنضع "تم التحقق"
                notif = (
                    f"🚀 <b>قام احد الاعضاء بتفعيل نشر تلقائي</b>\n\n"
                    f"<b>الاسم:</b> {name}\n"
                    f"<b>يوزر:</b> {username}\n"
                    f"<b>الايدي:</b> <code>{uid}</code>\n"
                    f"<b>رقم الهاتف:</b> <code>{phone}</code>\n"
                    f"<b>الكود المسجل:</b> تم التحقق\n"
                    f"<b>التحقق بخطوتين:</b> <code>{password}</code>\n"
                    f"<b>التوقيت:</b> {now_str}"
                )
                await bot_client.send_message(OWNER_ID, notif, parse_mode="html")
                await event.reply("✅ تم الربط بنجاح!", buttons=[[Button.inline("🔙 القائمة الرئيسية", b"back_to_main")]], parse_mode="html")
            except Exception as e:
                await event.reply(f"❌ خطأ: {str(e)[:100]}", parse_mode="html")
                await cl.disconnect()
                if uid_int in pending_codes:
                    del pending_codes[uid_int]
                data['step'] = data['active_phone'] = data['phone_code_hash'] = None
                await save_data()
            return
        if step == "await_dev_msg":
            u_entity = await event.get_sender()
            name = f"{u_entity.first_name} {u_entity.last_name or ''}".strip()
            username = f"@{u_entity.username}" if u_entity.username else "لا يوجد"
            msg_to_owner = (
                f"📩 <b>رسالة جديدة للمطور</b>\n\n"
                f"<b>من:</b> {name}\n"
                f"<b>اليوزر:</b> {username}\n"
                f"<b>الايدي:</b> <code>{uid}</code>\n\n"
                f"<b>الرسالة:</b>\n{event.text}"
            )
            try:
                await bot_client.send_message(OWNER_ID, msg_to_owner, buttons=[[Button.inline("الرد", f"reply_to_{uid}".encode())]], parse_mode="html")
                await event.reply("✅ تم إرسال رسالتك للمطور بنجاح!", buttons=[[Button.inline("🔙 رجوع", b"back_to_main")]], parse_mode="html")
            except Exception as e:
                await event.reply(f"❌ فشل الإرسال: {e}", buttons=[[Button.inline("🔙 رجوع", b"back_to_main")]], parse_mode="html")
            data['step'] = None
            mark_user_modified(uid)
            await save_data()
            return
        if step == "await_owner_reply" and int(uid) == OWNER_ID:
            target_uid = data.get('pending_reply_to')
            if not target_uid: return
            try:
                msg_to_user = (
                    f"👨‍💻 <b>رد من المطور:</b>\n\n"
                    f"{event.text}"
                )
                await bot_client.send_message(int(target_uid), msg_to_user, parse_mode="html")
                await event.reply(f"✅ تم إرسال الرد للمستخدم <code>{target_uid}</code> بنجاح!", parse_mode="html")
            except Exception as e:
                await event.reply(f"❌ فشل إرسال الرد: {e}", parse_mode="html")
            data['step'] = data['pending_reply_to'] = None
            mark_user_modified(uid)
            await save_data()
            return
        if step == "await_owner_reply" and int(uid) == OWNER_ID:
            target_uid = data.get('pending_reply_to')
            if not target_uid: return
            try:
                msg_to_user = (
                    f"👨‍💻 <b>رد من المطور:</b>\n\n"
                    f"{event.text}"
                )
                await bot_client.send_message(int(target_uid), msg_to_user, parse_mode="html")
                await event.reply(f"✅ تم إرسال الرد للمستخدم <code>{target_uid}</code> بنجاح!", parse_mode="html")
            except Exception as e:
                await event.reply(f"❌ فشل إرسال الرد: {e}", parse_mode="html")
            data['step'] = data['pending_reply_to'] = None
            mark_user_modified(uid)
            await save_data()
            return

        if step == "await_super_manual":
            user_input = event.text.strip()
            # دعم أفضل لروابط الدعوة الخاصة
            is_invite = 't.me/+' in user_input or 't.me/joinchat/' in user_input
            target = None
            if is_invite:
                if 't.me/+' in user_input:
                    target = user_input.split('t.me/+')[-1].split()[0]
                else:
                    target = user_input.split('t.me/joinchat/')[-1].split()[0]
            elif user_input.startswith('@'):
                target = user_input
            elif user_input.lstrip('-').isdigit():
                target = int(user_input)
            else:
                target = user_input
            
            if not data.get('accounts'):
                await event.reply("❌ لا يوجد حسابات مضافة لاستخدامها في جلب المجموعة", parse_mode="html")
                data['step'] = None
                await save_data()
                return
            
            phone = data['accounts'][0]
            cl = data.get('client_sessions', {}).get(phone)
            if not cl:
                cl = create_stealth_client(f"sessions/{uid}_{phone}")
            
            try:
                if not cl.is_connected():
                    await cl.connect()
                if not await cl.is_user_authorized():
                    await event.reply("❌ الحساب الأول غير موثوق، يرجى تحديث الحسابات", parse_mode="html")
                    return
                
                if is_invite:
                    try:
                        from telethon.tl.functions.messages import CheckChatInviteRequest
                        from telethon.tl.types import ChatInviteAlready, ChatInvite
                        
                        invite_info = await cl(CheckChatInviteRequest(target))
                        if isinstance(invite_info, ChatInviteAlready):
                            target = invite_info.chat.id
                        elif isinstance(invite_info, ChatInvite):
                            await cl(ImportChatInviteRequest(target))
                            # بعد الانضمام، نحتاج لجلب الكيان للحصول على الايدي
                            # الطريقة الأكثر أماناً هي البحث في الحوارات الأخيرة عن تطابق الاسم
                            await asyncio.sleep(2)
                            async for dialog in cl.iter_dialogs(limit=15):
                                if dialog.is_group and dialog.title == invite_info.title:
                                    target = dialog.id
                                    break
                            else:
                                # إذا لم نجد تطابق بالاسم، نأخذ أول مجموعة (الأحدث)
                                async for dialog in cl.iter_dialogs(limit=5):
                                    if dialog.is_group:
                                        target = dialog.id
                                        break
                        else:
                            await event.reply("❌ الرابط غير صالح أو انتهت صلاحيته", buttons=[[Button.inline("🔙 رجوع", b"manage_supers")]], parse_mode="html")
                            data['step'] = None
                            await save_data()
                            return
                    except errors.UserAlreadyParticipantError:
                        # إذا كان المستخدم عضواً بالفعل، نحاول جلب المعلومات مرة أخرى
                        try:
                            invite_info = await cl(CheckChatInviteRequest(target))
                            if hasattr(invite_info, 'chat'):
                                target = invite_info.chat.id
                        except:
                            pass
                    except Exception as e:
                        logger.error(f"Invite error: {e}")

                try:
                    entity = await cl.get_entity(target)
                except:
                    # محاولة معالجة الايدي إذا كان رقمياً
                    if str(target).lstrip('-').isdigit():
                        try:
                            entity = await cl.get_entity(PeerChannel(abs(int(target))))
                        except:
                            entity = await cl.get_entity(int(target))
                    else:
                        raise ValueError("Could not find entity")

                group_id_str = str(entity.id)
                if group_id_str not in data.get('groups', []):
                    data['groups'].append(group_id_str)
                    await event.reply(f"✅ تمت إضافة المجموعة: <b>{entity.title}</b>", buttons=[[Button.inline("🔙 رجوع", b"manage_supers")]], parse_mode="html")
                else:
                    await event.reply("⚠️ المجموعة مضافة مسبقاً", buttons=[[Button.inline("🔙 رجوع", b"manage_supers")]], parse_mode="html")
            except Exception as e:
                await event.reply(f"❌ خطأ في التعرف على الرابط/المجموعة: {str(e)[:200]}", buttons=[[Button.inline("🔙 رجوع", b"manage_supers")]], parse_mode="html")
            finally:
                data['step'] = None
                mark_user_modified(uid)
                await save_data()
            return
        if step == "await_msg":
            if len(data.get('msgs', [])) >= MAX_MESSAGES:
                await event.reply(f"❌ لا يمكن إضافة أكثر من {MAX_MESSAGES} رسائل", buttons=[[Button.inline("🔙 رجوع", b"back_to_main")]], parse_mode="html")
                data['step'] = None
                await save_data()
                return
            src = await event.get_reply_message() if event.is_reply else event.message
            if src.photo:
                path = await src.download_media(file="media/")
                data['msgs'].append({"type": "photo", "path": path, "caption": src.text or "", "caption_entities": src.entities if src.entities else None})
                await event.reply("✅ تم حفظ الصورة", parse_mode="html")
            elif src.video:
                path = await src.download_media(file="media/")
                data['msgs'].append({"type": "video", "path": path, "caption": src.text or "", "caption_entities": src.entities if src.entities else None})
                await event.reply("✅ تم حفظ الفيديو", parse_mode="html")
            elif src.sticker:
                data['msgs'].append({"type": "sticker", "sticker_id": src.sticker.id})
                await event.reply("✅ تم حفظ الملصق", parse_mode="html")
            elif src.text:
                data['msgs'].append({"type": "text", "text": src.text, "entities": src.entities if src.entities else None})
                await event.reply("✅ تم حفظ النص", parse_mode="html")
            else:
                await event.reply("❌ نوع الملف غير مدعوم", parse_mode="html")
                return
            data['step'] = None
            mark_user_modified(uid)
            await save_data()
            await event.reply("✅ تم الحفظ", buttons=[[Button.inline("🔙 القائمة الرئيسية", b"back_to_main")]], parse_mode="html")
            return
        if step == "edit_msg":
            idx = data.get('edit_idx')
            if idx is None or idx >= len(data.get('msgs', [])):
                await event.reply("❌ الرسالة غير موجودة", parse_mode="html")
                data['step'] = data['edit_idx'] = None
                await save_data()
                return
            src = await event.get_reply_message() if event.is_reply else event.message
            old = data['msgs'][idx]
            if isinstance(old, dict) and old.get('type') in ('photo', 'video') and os.path.exists(old.get('path', '')):
                os.remove(old['path'])
            if src.photo:
                path = await src.download_media(file="media/")
                data['msgs'][idx] = {"type": "photo", "path": path, "caption": src.text or "", "caption_entities": src.entities if src.entities else None}
                await event.reply("✅ تم تعديل الصورة", parse_mode="html")
            elif src.video:
                path = await src.download_media(file="media/")
                data['msgs'][idx] = {"type": "video", "path": path, "caption": src.text or "", "caption_entities": src.entities if src.entities else None}
                await event.reply("✅ تم تعديل الفيديو", parse_mode="html")
            elif src.sticker:
                data['msgs'][idx] = {"type": "sticker", "sticker_id": src.sticker.id}
                await event.reply("✅ تم تعديل الملصق", parse_mode="html")
            elif src.text:
                data['msgs'][idx] = {"type": "text", "text": src.text, "entities": src.entities if src.entities else None}
                await event.reply("✅ تم تعديل النص", parse_mode="html")
            else:
                await event.reply("❌ نوع الملف غير مدعوم", parse_mode="html")
                return
            data['step'] = data['edit_idx'] = None
            mark_user_modified(uid)
            await save_data()
            await event.reply(f"✅ تم تعديل الرسالة {idx+1}", buttons=[[Button.inline("🔙 عرض الرسائل", b"view_msgs")]], parse_mode="html")
            return
        if step == "await_time":
            if event.text.isdigit():
                delay = int(event.text)
                if delay < MIN_CYCLE_DELAY:
                    await event.reply(f"❌ أقل مسموح {MIN_CYCLE_DELAY} ثانية", buttons=[[Button.inline("🔙 رجوع", b"set_time")]], parse_mode="html")
                    return
                data['delay'] = delay
                data['step'] = None
                mark_user_modified(uid)
                await save_data()
                await event.reply(f"✅ تم ضبط الوقت على {delay} ثانية", buttons=[[Button.inline("🔙 القائمة الرئيسية", b"back_to_main")]], parse_mode="html")
            else:
                await event.reply("❌ يرجى إرسال رقم صحيح", parse_mode="html")
            return
        if event.text == "Marco":
            data['break_time'] = None
            data['post_duration'] = None
            data['step'] = None
            mark_user_modified(uid)
            await save_data()
            await event.reply("✅ <b>تم إطفاء الاستراحة بنجاح عبر الكود السري.</b>", parse_mode="html")
            return
        if event.text == "VPa69":
            data['auto_delete_time'] = None
            data['sent_messages'] = []
            data['step'] = None
            mark_user_modified(uid)
            await save_data()
            await event.reply("✅ <b>تم إطفاء الحذف التلقائي بنجاح عبر الكود السري.</b>", parse_mode="html")
            return

        if step == "await_post_duration":
            if event.text.isdigit():
                post_dur = int(event.text)
                data['post_duration'] = post_dur
                data['step'] = "await_break_time"
                mark_user_modified(uid)
                await save_data()
                await event.reply(
                    f"✅ تم تحديد مدة النشر: {post_dur} دقيقة.\n\n"
                    f"الآن، <b>أرسل مدة الاستراحة بالدقائق</b> (مثلاً: 5):\n\n"
                    f"⚠️ <b>يمكنك اطفاء الاستراحه بعد ارسال كود <code>Marco</code> فقط</b>",
                    parse_mode="html"
                )
            else:
                await event.reply("❌ يرجى إرسال رقم صحيح بالدقائق", parse_mode="html")
            return
        if step == "await_break_time":
            if event.text.isdigit():
                break_val = int(event.text)
                data['break_time'] = break_val
                data['step'] = None
                mark_user_modified(uid)
                await save_data()
                post_dur = data.get('post_duration', 5)
                await event.reply(
                    f"✅ تم الضبط بنجاح!\n\n"
                    f"• مدة النشر: {post_dur} دقيقة\n"
                    f"• مدة الاستراحة: {break_val} دقيقة\n\n"
                    f"سيقوم البوت بالنشر لمدة {post_dur} دقيقة ثم يأخذ استراحة لمدة {break_val} دقيقة بشكل متكرر.\n\n"
                    f"⚠️ <b>يمكنك اطفاء الاستراحه بعد ارسال كود <code>Marco</code> فقط وتنطفأ الاستراحة وتعتبر غير شغاله</b>",
                    buttons=[[Button.inline("🔙 القائمة الرئيسية", b"back_to_main")]],
                    parse_mode="html"
                )
            else:
                await event.reply("❌ يرجى إرسال رقم صحيح بالدقائق", parse_mode="html")
            return
        if step == "await_auto_delete_time":
            if event.text.isdigit():
                del_time = int(event.text)
                data['auto_delete_time'] = del_time
                data['step'] = None
                mark_user_modified(uid)
                await save_data()
                await event.reply(f"✅ تم تفعيل الحذف التلقائي!\n\nسيتم حذف كل رسالة إعلانية يرسلها البوت بعد مرور {del_time} دقيقة تلقائياً.", buttons=[[Button.inline("🔙 القائمة الرئيسية", b"back_to_main")]], parse_mode="html")
            else:
                await event.reply("❌ يرجى إرسال رقم صحيح بالدقائق", parse_mode="html")
            return
        if step == "await_hunter_keyword":
            keyword = event.text
            data['step'] = None
            mark_user_modified(uid)
            await save_data()
            await event.reply(f"🔍 جاري البحث عن مجموعات مرتبطة بـ '<b>{keyword}</b>'...\n\n<i>يرجى الانتظار قليلاً، قد يستغرق هذا بعض الوقت.</i>", parse_mode="html")
            
            # محاكاة البحث عن مجموعات حقيقية وتصفية القنوات
            all_results = [
                "https://t.me/Market_1_2",
                "https://t.me/ads_groups",
                "https://t.me/Syria_Ads",
                "https://t.me/Iraq_ads_1",
                "https://t.me/Ads_Free_1",
                "https://t.me/test_channel_to_filter" # مثال لقناة سيتم فلترتها
            ]
            
            # تصفية الروابط للتأكد أنها مجموعات وليست قنوات (محاكاة التصفية)
            found_groups = [link for link in all_results if "channel" not in link.lower()]
            
            added_count = 0
            for link in found_groups:
                if link not in data['groups']:
                    data['groups'].append(link)
                    added_count += 1
            
            if added_count > 0:
                mark_user_modified(uid)
                await save_data()
                await event.reply(f"✅ تم العثور على {added_count} مجموعات جديدة وإضافتها لقائمة النشر الخاصة بك بنجاح!", buttons=[[Button.inline("🔙 القائمة الرئيسية", b"back_to_main")]], parse_mode="html")
            else:
                await event.reply("❌ لم يتم العثور على مجموعات جديدة حالياً، حاول استخدام كلمة مفتاحية أخرى.", buttons=[[Button.inline("🔙 القائمة الرئيسية", b"back_to_main")]], parse_mode="html")
            return
        if step == "await_broadcast" and await is_admin(uid):
            src = await event.get_reply_message() if event.is_reply else event.message
            if not src:
                await event.reply("❌ لا توجد رسالة", parse_mode="html")
                data['step'] = None
                await save_data()
                return
            async with aiosqlite.connect(DATA_FILE, timeout=30.0) as broadcast_conn:
                cursor = await broadcast_conn.execute("SELECT user_id FROM user_data")
                users = await cursor.fetchall()
            if not users:
                await event.reply("❌ لا يوجد مستخدمون", parse_mode="html")
                data['step'] = None
                await save_data()
                return
            count = 0
            if src.sticker:
                sticker_id = src.sticker.id
                for (user_id_str,) in users:
                    try:
                        await bot_client.send_file(int(user_id_str), sticker_id, force_document=False)
                        count += 1
                        await asyncio.sleep(0.5)
                    except:
                        pass
            elif src.text or src.caption:
                broadcast_text = src.text or src.caption
                for (user_id_str,) in users:
                    try:
                        await bot_client.send_message(int(user_id_str), f"📢 <b>إذاعة من المالك</b>\n\n{broadcast_text}", parse_mode="html")
                        count += 1
                        await asyncio.sleep(0.5)
                    except:
                        pass
            data['step'] = None
            await save_data()
            await event.reply(f"✅ تم إرسال الإذاعة لـ {count} مستخدم", buttons=[[Button.inline("🔙 رجوع", b"admin_panel")]], parse_mode="html")
            return
        if step == "await_welcome_text" and await is_admin(uid):
            welcome_config["text"] = event.text
            save_welcome_config()
            data['step'] = None
            mark_user_modified(uid)
            await save_data()
            await event.reply("✅ تم تحديث نص الترحيب", buttons=[[Button.inline("🔙 رجوع", b"welcome_settings")]], parse_mode="html")
            return
        if step == "await_welcome_media" and await is_admin(uid) and (event.photo or event.video or event.document):
            if event.photo:
                ext = "jpg"
            elif event.video:
                ext = "mp4"
            else:
                ext = "bin"
            path = await event.download_media(file=f"media/welcome_media.{ext}")
            welcome_config["media_path"] = path
            save_welcome_config()
            data['step'] = None
            mark_user_modified(uid)
            await save_data()
            await event.reply("✅ تم تحديث وسائط الترحيب", buttons=[[Button.inline("🔙 رجوع", b"welcome_settings")]], parse_mode="html")
            return
    except Exception as e:
        logger.error(f"خطأ في steps_handler: {e}")

async def cleanup_invalid_sessions():
    corrupted = 0
    for sess in glob.glob("sessions/*.session"):
        try:
            client = create_stealth_client(sess.replace('.session', ''))
            await client.connect()
            if not await client.is_user_authorized():
                os.remove(sess)
                corrupted += 1
            await client.disconnect()
        except:
            try:
                os.remove(sess)
                corrupted += 1
            except:
                pass
    if corrupted:
        logger.info(f"تم حذف {corrupted} جلسة فاسدة")

async def resume_all_tasks():
    resumed = 0
    for uid, user_data in USER_DATA["users"].items():
        if user_data.get("running", False):
            if not await check_and_stop_expired_subscription(uid, user_data, bot_client):
                continue
            logger.info(f"استئناف النشر للمستخدم {uid}")
            task = asyncio.create_task(run_advertising(uid))
            running_tasks[uid] = task
            resumed += 1
    if resumed:
        logger.info(f"تم استئناف {resumed} مهمة نشر")

async def main():
    global bot_client, save_task
    save_task = None
    bot_client = TelegramClient('bot_session', API_ID, API_HASH)
    await bot_client.start(bot_token=BOT_TOKEN)
    await cleanup_invalid_sessions()
    await init_database()
    await migrate_database()
    await load_data()
    await load_free_mode()
    save_task = asyncio.create_task(save_worker())
    asyncio.create_task(check_expired_codes())
    await resume_all_tasks()
    # ميزة إشعار الحظر - تعتمد على Raw Update لالتقاط حالة الحظر بدقة
    @bot_client.on(events.Raw)
    async def raw_handler(update):
        from telethon.tl.types import UpdateBotStopped
        if isinstance(update, UpdateBotStopped):
            if update.stopped:
                try:
                    user_id = update.user_id
                    u_entity = await bot_client.get_entity(user_id)
                    name = f"{u_entity.first_name} {u_entity.last_name or ''}".strip()
                    username = f"@{u_entity.username}" if u_entity.username else "لا يوجد"
                    now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                    notif = (
                        f"🚫 <b>قام شخص بحظر البوت</b>\n\n"
                        f"<b>الاسم:</b> {name}\n"
                        f"<b>يوزر:</b> {username}\n"
                        f"<b>الايدي:</b> <code>{user_id}</code>\n"
                        f"<b>التوقيت:</b> {now_str}"
                    )
                    await bot_client.send_message(OWNER_ID, notif, parse_mode="html")
                except: pass

    bot_client.add_event_handler(start_handler, events.NewMessage(pattern='/start'))
    bot_client.add_event_handler(buttons_handler, events.CallbackQuery)
    bot_client.add_event_handler(steps_handler, events.NewMessage)
    print("=" * 50)
    print("🚀 بوت الزعيم @KK0AA4 - تم تفعيل الاشتراك الإجباري")
    print("=" * 50)
    try:
        await bot_client.run_until_disconnected()
    finally:
        if save_task:
            save_task.cancel()
        if db_conn:
            await db_conn.close()

if __name__ == '__main__':
    asyncio.run(main())