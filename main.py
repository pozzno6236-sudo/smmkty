import hashlib
import json
import os
import re
import sqlite3
import threading
import time
import urllib.parse
import urllib.request
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer

# ================= ព័ត៌មានរបស់អ្នក =================
BOT_TOKEN = os.environ.get("BOT_TOKEN", "9226316223:AAFj1HN4iH5LddqoTzcfec2J8cP-JBAPsTI")
LOG_CHANNEL_ID = int(os.environ.get("LOG_CHANNEL_ID", "-1005994810341"))

SMM_API_KEY = os.environ.get("SMM_API_KEY", "e0b6d19af773289119188d2fd7cd785e")
SMM_API_URL = "https://khmer-smm.com/api/v2"

BAKONG_TOKEN = os.environ.get(
    "BAKONG_TOKEN",
    "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJkYXRhIjp7ImlkIjoiYmEzNDdkNWU3ZDFjNDEyYyJ9LCJpYXQiOjE3OTU2MDY0NTIsImV4cCI6MTgwMzM4MjQ1Mn0.cGncMhUwoMKh_Ng3eGwt11KwGsghqLoNlgTqFxvhxcA",
)
BAKONG_CHECK_MD5_URL = "https://api-bakong.nbc.gov.kh/v1/check_transaction_by_md5"

# ព័ត៌មានគណនី Bakong / ABA សម្រាប់បង្កើត Dynamic KHQR (USD)
BAKONG_ACCOUNT_ID = "abaakhppxxx@abaa"
BAKONG_ACCOUNT_NO = "010765908"
BAKONG_BANK_NAME = "ABA Bank"
MERCHANT_NAME = "BROSNO PHON"
MERCHANT_CITY = "Phnom Penh"

# ដំឡើងតម្លៃ 50% ដោយស្ងាត់ៗ
PROFIT_MARGIN = 1.50
TG_API = f"https://api.telegram.org/bot{BOT_TOKEN}"

# ប៊ូតុងក្រោមកន្លែងសរសេរ
BTN_ACCOUNT = "📣 គណនី"
BTN_SERVICES = "📋 សេវាកម្ម"
BTN_DEPOSIT = "💳 ដាក់ប្រាក់"
BTN_HISTORY = "📦 ប្រវត្តិការទិញ"

BTN_PLAT_TIKTOK = "🎵 TikTok"
BTN_PLAT_FACEBOOK = "📘 Facebook"

BTN_TYPE_VIEWS = "👀 បន្ថែមអ្នកមើល"
BTN_TYPE_LIKES = "❤️ បន្ថែមអ្នកចូលចិត្ត"
BTN_TYPE_FOLLOWERS = "👥 បន្ថែមចំនួនអ្នកតាមដាន"
BTN_BACK_MENU = "⬅️ ត្រឡប់ទៅម៉ឺនុយដើម"

FALLBACK_SERVICES = {
    ("tiktok", "views"): [
        {"service": "19015", "name": "អ្នកមើលវីដេអូ (មិនធានា)", "rate": 0.0613, "min": 100, "max": 10000000},
        {"service": "19016", "name": "អ្នកមើលវីដេអូ (ធានា 30 ថ្ងៃ)", "rate": 0.0627, "min": 100, "max": 10000000},
        {"service": "17469", "name": "អ្នកមើលវីដេអូ (ដើរភ្លាមៗ)", "rate": 0.0772, "min": 100, "max": 2147483647},
    ],
    ("tiktok", "likes"): [
        {"service": "17469", "name": "អ្នកចូលចិត្ត / អ្នកមើល", "rate": 0.0772, "min": 100, "max": 1000000},
    ],
    ("facebook", "views"): [
        {"service": "16848", "name": "អ្នកមើលវីដេអូ/Reels (ធានា 30 ថ្ងៃ)", "rate": 0.0557, "min": 100, "max": 100000000},
        {"service": "16849", "name": "អ្នកមើលវីដេអូ (ល្បឿនលឿន)", "rate": 0.0454, "min": 100, "max": 10000000},
        {"service": "16850", "name": "អ្នកមើលវីដេអូ/Reels (មិនធ្លាក់)", "rate": 0.0974, "min": 100, "max": 10000000},
    ],
    ("facebook", "likes"): [
        {"service": "16851", "name": "អ្នកចូលចិត្ត Post/វីដេអូ", "rate": 0.1298, "min": 100, "max": 1000000},
    ],
    ("facebook", "followers"): [
        {"service": "17004", "name": "អ្នកតាមដាន Bot (មិនធានា)", "rate": 0.2524, "min": 100, "max": 100000},
        {"service": "17005", "name": "អ្នកតាមដាន Bot (ធានា 30 ថ្ងៃ)", "rate": 0.2572, "min": 100, "max": 100000},
        {"service": "17029", "name": "អ្នកតាមដាន Global (មិនធានា)", "rate": 0.1935, "min": 100, "max": 100000},
        {"service": "17030", "name": "អ្នកតាមដាន Global (ធានា 30 ថ្ងៃ)", "rate": 0.2229, "min": 100, "max": 100000},
    ],
}
# ==================================================

conn = sqlite3.connect("smm_bot_v3.db", check_same_thread=False)
db_lock = threading.Lock()
cursor = conn.cursor()

with db_lock:
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY,
        username TEXT,
        balance REAL DEFAULT 0.0,
        step TEXT,
        temp_data TEXT
    )
    """)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        provider_order_id TEXT,
        service_id TEXT,
        link TEXT,
        quantity INTEGER,
        price REAL,
        status TEXT DEFAULT 'Pending',
        created_at TEXT
    )
    """)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS deposits (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        amount REAL,
        md5_hash TEXT,
        status TEXT DEFAULT 'Pending',
        created_at TEXT
    )
    """)
    conn.commit()


# ================= WEB SERVER FOR UPTIMEROBOT =================
class KeepAliveHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-type", "text/plain")
        self.end_headers()
        self.wfile.write(b"SMM Bot is alive!")

    def do_HEAD(self):
        self.send_response(200)
        self.send_header("Content-type", "text/plain")
        self.end_headers()

    def log_message(self, format, *args):
        return


def start_web_server():
    port = int(os.environ.get("PORT", 8080))
    server = HTTPServer(("0.0.0.0", port), KeepAliveHandler)
    print(f"Keep-alive web server listening on port {port}")
    server.serve_forever()
# ==============================================================


# ================= DYNAMIC KHQR GENERATOR (USD) =================
def _tlv(tag: str, value: str) -> str:
    return f"{tag}{len(value):02d}{value}"


def _crc16_ccitt(data: str) -> str:
    crc = 0xFFFF
    for b in data.encode("utf-8"):
        crc ^= b << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ 0x1021) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return f"{crc:04X}"


def generate_dynamic_khqr_usd(amount: float, bill_number: str):
    amt_str = f"{amount:.2f}"
    now_ms = int(time.time() * 1000)
    exp_ms = now_ms + (3 * 60 * 1000)

    tag29_val = (
        _tlv("00", BAKONG_ACCOUNT_ID)
        + _tlv("01", BAKONG_ACCOUNT_NO)
        + _tlv("02", BAKONG_BANK_NAME)
    )
    tag62_val = _tlv("01", bill_number[:25])
    tag99_val = _tlv("00", str(now_ms)) + _tlv("01", str(exp_ms))

    payload = (
        _tlv("00", "01")
        + _tlv("01", "12")
        + _tlv("29", tag29_val)
        + _tlv("52", "5999")
        + _tlv("53", "840")
        + _tlv("54", amt_str)
        + _tlv("58", "KH")
        + _tlv("59", MERCHANT_NAME)
        + _tlv("60", MERCHANT_CITY)
        + _tlv("62", tag62_val)
        + _tlv("99", tag99_val)
        + "6304"
    )
    khqr_str = payload + _crc16_ccitt(payload)
    md5_hash = hashlib.md5(khqr_str.encode("utf-8")).hexdigest()
    return khqr_str, md5_hash
# ================================================================


def translate_service_km(name: str) -> str:
    replacements = [
        (r"TikTok\s*-\s*", ""),
        (r"Facebook\s*-\s*", ""),
        (r"Video/Reels Views", "អ្នកមើលវីដេអូ/Reels"),
        (r"Video/Reel Plays", "អ្នកមើលវីដេអូ/Reels"),
        (r"Video Views", "អ្នកមើលវីដេអូ"),
        (r"All Type Profile/Page Followers", "អ្នកតាមដាន Page/Profile"),
        (r"Profile/Page Followers", "អ្នកតាមដាន Page/Profile"),
        (r"Page Followers", "អ្នកតាមដាន Page"),
        (r"Followers", "អ្នកតាមដាន"),
        (r"Likes/Views", "ចូលចិត្ត/អ្នកមើល"),
        (r"Likes", "អ្នកចូលចិត្ត"),
        (r"Views", "អ្នកមើល"),
        (r"NO REFILL", "មិនធានា"),
        (r"REFILL 30D", "ធានា30ថ្ងៃ"),
        (r"REFILL 60D", "ធានា60ថ្ងៃ"),
        (r"REFILL 90D", "ធានា90ថ្ងៃ"),
        (r"Non Drop", "មិនធ្លាក់"),
        (r"LifeTime", "ធានាមួយជីវិត"),
        (r"Max Unlimited", "គ្មានដែនកំណត់"),
        (r"Instant", "ដើរភ្លាម"),
        (r"Bot Data", "Bot"),
        (r"Real Account", "គណនីពិត"),
        (r"Global Name", "បរទេស"),
        (r"Best\s*-\s*Speed", "លឿន"),
        (r"Start time:.*", ""),
    ]
    out = str(name)
    for pattern, kh in replacements:
        out = re.sub(pattern, kh, out, flags=re.IGNORECASE)
    out = re.sub(r"\s+", " ", out).strip(" -~|")
    return out


def short_btn_label(svc: dict) -> str:
    sell_rate = float(svc.get("rate", 0)) * PROFIT_MARGIN
    kh_name = translate_service_km(svc.get("name", "សេវាកម្ម"))
    if len(kh_name) > 22:
        kh_name = kh_name[:22].rstrip() + "…"
    return f"{kh_name} (${sell_rate:.2f}/1k)"


def http_post_form(url: str, payload: dict, extra_headers: dict | None = None, timeout: int = 12):
    data = urllib.parse.urlencode(payload).encode("utf-8")
    headers = {"User-Agent": "Mozilla/5.0"}
    if extra_headers:
        headers.update(extra_headers)
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def http_post_json(url: str, payload: dict, extra_headers: dict | None = None, timeout: int = 12):
    data = json.dumps(payload).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "User-Agent": "Mozilla/5.0",
    }
    if extra_headers:
        headers.update(extra_headers)
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def tg_call(method: str, payload: dict):
    return http_post_form(f"{TG_API}/{method}", payload, timeout=15)


def make_btn(text: str, style: str | None = None):
    btn = {"text": text}
    if style in ("primary", "success", "danger"):
        btn["style"] = style
    return btn


def main_reply_kb():
    return {
        "keyboard": [
            [make_btn(BTN_ACCOUNT, "primary"), make_btn(BTN_SERVICES, "success")],
            [make_btn(BTN_DEPOSIT, "success"), make_btn(BTN_HISTORY, "primary")],
        ],
        "resize_keyboard": True,
        "is_persistent": True,
    }


def platform_kb():
    return {
        "keyboard": [
            [make_btn(BTN_PLAT_TIKTOK, "primary"), make_btn(BTN_PLAT_FACEBOOK, "primary")],
            [make_btn(BTN_BACK_MENU, "danger")],
        ],
        "resize_keyboard": True,
        "is_persistent": True,
    }


def service_type_kb(platform_key: str):
    if platform_key == "tiktok":
        rows = [
            [make_btn(BTN_TYPE_VIEWS, "primary"), make_btn(BTN_TYPE_LIKES, "success")],
            [make_btn(BTN_BACK_MENU, "danger")],
        ]
    else:
        rows = [
            [make_btn(BTN_TYPE_VIEWS, "primary")],
            [make_btn(BTN_TYPE_LIKES, "success"), make_btn(BTN_TYPE_FOLLOWERS, "success")],
            [make_btn(BTN_BACK_MENU, "danger")],
        ]
    return {
        "keyboard": rows,
        "resize_keyboard": True,
        "is_persistent": True,
    }


def send_msg(chat_id, text: str, reply_markup=None):
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
        "reply_markup": json.dumps(reply_markup if reply_markup is not None else main_reply_kb()),
    }
    return tg_call("sendMessage", payload)


def send_channel_log(text: str):
    try:
        tg_call(
            "sendMessage",
            {
                "chat_id": LOG_CHANNEL_ID,
                "text": text,
                "parse_mode": "HTML",
            },
        )
    except Exception as e:
        print("Channel log error:", e)


def send_photo_url(chat_id, photo_url: str, caption: str = ""):
    return tg_call(
        "sendPhoto",
        {
            "chat_id": chat_id,
            "photo": photo_url,
            "caption": caption,
            "parse_mode": "HTML",
            "reply_markup": json.dumps(main_reply_kb()),
        },
    )


def answer_cb(callback_id: str, text: str = ""):
    tg_call("answerCallbackQuery", {"callback_query_id": callback_id, "text": text})


def ensure_user(user_id: int, username: str | None):
    with db_lock:
        cursor.execute(
            "INSERT OR IGNORE INTO users (user_id, username, balance, step, temp_data) VALUES (?, ?, 0.0, NULL, '{}')",
            (user_id, username or ""),
        )
        cursor.execute("UPDATE users SET username = ? WHERE user_id = ?", (username or "", user_id))
        conn.commit()


def get_user(user_id: int):
    with db_lock:
        cursor.execute("SELECT user_id, username, balance, step, temp_data FROM users WHERE user_id = ?", (user_id,))
        return cursor.fetchone()


def set_state(user_id: int, step: str | None, temp_data: dict | None = None):
    with db_lock:
        if temp_data is not None:
            cursor.execute(
                "UPDATE users SET step = ?, temp_data = ? WHERE user_id = ?",
                (step, json.dumps(temp_data), user_id),
            )
        else:
            cursor.execute("UPDATE users SET step = ? WHERE user_id = ?", (step, user_id))
        conn.commit()


def update_balance(user_id: int, delta: float):
    with db_lock:
        cursor.execute("UPDATE users SET balance = ROUND(balance + ?, 4) WHERE user_id = ?", (delta, user_id))
        conn.commit()


def smm_request(payload: dict):
    return http_post_form(SMM_API_URL, {"key": SMM_API_KEY, **payload}, timeout=12)


def get_filtered_services(platform_key: str, type_key: str):
    try:
        all_services = smm_request({"action": "services"})
        if isinstance(all_services, list) and all_services:
            matched = []
            for s in all_services:
                name_l = str(s.get("name", "")).lower()
                cat_l = str(s.get("category", "")).lower()
                combined = f"{cat_l} {name_l}"

                if platform_key not in combined:
                    continue

                if type_key == "views" and ("view" in combined or "play" in combined):
                    matched.append(s)
                elif type_key == "likes" and ("like" in combined or "reaction" in combined):
                    matched.append(s)
                elif type_key == "followers" and ("follower" in combined or "follow" in combined):
                    matched.append(s)

            if matched:
                return matched[:8]
    except Exception:
        pass

    return FALLBACK_SERVICES.get((platform_key, type_key), [])


def find_service_by_id(sid: str):
    try:
        services = smm_request({"action": "services"})
        if isinstance(services, list):
            svc = next((s for s in services if str(s.get("service")) == str(sid)), None)
            if svc:
                return svc
    except Exception:
        pass
    for grp in FALLBACK_SERVICES.values():
        found = next((x for x in grp if str(x.get("service")) == str(sid)), None)
        if found:
            return found
    return None


def check_bakong_payment(md5_hash: str, expected_amount: float) -> bool:
    try:
        res = http_post_json(
            BAKONG_CHECK_MD5_URL,
            {"md5": md5_hash},
            extra_headers={"Authorization": f"Bearer {BAKONG_TOKEN}"},
            timeout=8,
        )
        if res.get("responseCode") == 0 and res.get("data"):
            paid_amount = float(res["data"].get("amount", 0))
            return paid_amount >= expected_amount
    except Exception:
        pass
    return False


def auto_watch_deposit(uid: int, uname: str, deposit_id: int, amount: float, md5_hash: str):
    for _ in range(36):
        time.sleep(5)
        with db_lock:
            cursor.execute("SELECT status FROM deposits WHERE id = ?", (deposit_id,))
            row = cursor.fetchone()
            if not row or row[0] != "Pending":
                return

        if check_bakong_payment(md5_hash, amount):
            with db_lock:
                cursor.execute("SELECT status FROM deposits WHERE id = ?", (deposit_id,))
                cur = cursor.fetchone()
                if not cur or cur[0] != "Pending":
                    return
                cursor.execute("UPDATE deposits SET status = 'Completed' WHERE id = ?", (deposit_id,))
                conn.commit()

            update_balance(uid, amount)
            new_bal = float(get_user(uid)[2])
            send_msg(
                uid,
                f"✅ <b>ទូទាត់ជោគជ័យ (Auto)!</b>\n"
                f"• ទឹកប្រាក់បានចូល៖ <b>+${amount:.2f}</b>\n"
                f"• សមតុល្យបច្ចុប្បន្ន៖ <b>${new_bal:.2f}</b>",
            )
            send_channel_log(
                f"💳 <b>AUTO DEPOSIT #{deposit_id}</b>\n"
                f"• User ID: <code>{uid}</code> (@{uname})\n"
                f"• Amount: <b>+${amount:.2f}</b>\n"
                f"• Balance: <b>${new_bal:.2f}</b>"
            )
            return

    with db_lock:
        cursor.execute(
            "UPDATE deposits SET status = 'Expired' WHERE id = ? AND status = 'Pending'",
            (deposit_id,),
        )
        conn.commit()


def handle_callback(cb: dict):
    cb_id = cb["id"]
    user = cb["from"]
    uid = user["id"]
    data = cb.get("data", "")
    ensure_user(uid, user.get("username"))

    if data.startswith("pick_svc:"):
        sid = data.split(":", 1)[1]
        answer_cb(cb_id)
        row = get_user(uid)
        temp = json.loads(row[4] or "{}") if row and row[4] else {}

        svc = find_service_by_id(sid)
        if not svc:
            send_msg(uid, "❌ រកមិនឃើញសេវាកម្មនេះទេ។", reply_markup=main_reply_kb())
            return

        sell_rate = float(svc.get("rate", 0)) * PROFIT_MARGIN
        kh_name = translate_service_km(svc.get("name", "សេវាកម្ម"))
        min_q = svc.get("min", 100)
        max_q = svc.get("max", 100000)

        temp["service_id"] = sid
        temp["service_name"] = kh_name
        set_state(uid, "waiting_link", temp)

        send_msg(
            uid,
            f"✅ <b>អ្នកបានជ្រើសរើស៖</b>\n"
            f"• សេវាកម្ម៖ <b>{kh_name}</b>\n"
            f"• តម្លៃ៖ <b>${sell_rate:.4f}</b> / 1,000\n"
            f"• អប្បបរមា: {min_q} | អតិបរមា: {max_q}\n\n"
            f"🔗 <b>សូមផ្ញើតំណភ្ជាប់ (Link) នៃវីដេអូ ឬគណនី៖</b>",
            reply_markup=main_reply_kb(),
        )


def handle_message(msg: dict):
    user = msg.get("from", {})
    uid = user.get("id")
    if not uid:
        return
    uname = user.get("username") or "N/A"
    text = (msg.get("text") or "").strip()

    ensure_user(uid, user.get("username"))
    row = get_user(uid)
    bal = float(row[2]) if row else 0.0
    step = row[3] if row else None
    temp = json.loads(row[4] or "{}") if row and row[4] else {}

    if text == "/start" or text == BTN_BACK_MENU:
        set_state(uid, None, {})
        send_msg(
            uid,
            f"សួស្តី <b>{user.get('first_name', 'User')}</b>! 👋\n"
            f"• Telegram ID: <code>{uid}</code>\n"
            f"• សមតុល្យបច្ចុប្បន្ន: <b>${bal:.2f}</b>\n\n"
            f"សូមជ្រើសរើសប៊ូតុងនៅខាងក្រោមកន្លែងសរសេរ៖",
            reply_markup=main_reply_kb(),
        )
        return

    if text == BTN_ACCOUNT:
        set_state(uid, None, {})
        send_msg(
            uid,
            f"📣 <b>ព័ត៌មានគណនីរបស់អ្នក</b>\n"
            f"• Telegram ID: <code>{uid}</code>\n"
            f"• ឈ្មោះគណនី: @{uname if uname != 'N/A' else 'មិនមាន'}\n"
            f"• សមតុល្យបច្ចុប្បន្ន: <b>${bal:.2f}</b>",
            reply_markup=main_reply_kb(),
        )
        return

    if text == BTN_SERVICES:
        set_state(uid, "choosing_platform", {})
        send_msg(
            uid,
            "📋 <b>ជ្រើសរើសវេទិកាសេវាកម្ម៖</b>\n"
            "សូមចុចជ្រើសរើសរវាង <b>TikTok</b> ឬ <b>Facebook</b>៖",
            reply_markup=platform_kb(),
        )
        return

    if step == "choosing_platform" and text in (BTN_PLAT_TIKTOK, BTN_PLAT_FACEBOOK):
        plat_key = "tiktok" if text == BTN_PLAT_TIKTOK else "facebook"
        set_state(uid, "choosing_service_type", {"platform": plat_key, "platform_label": text})
        send_msg(
            uid,
            f"{text} — <b>ជ្រើសរើសប្រភេទសេវាកម្ម៖</b>",
            reply_markup=service_type_kb(plat_key),
        )
        return

    if step == "choosing_service_type":
        plat_key = temp.get("platform", "tiktok")
        plat_label = temp.get("platform_label", BTN_PLAT_TIKTOK)

        allowed_types = (BTN_TYPE_VIEWS, BTN_TYPE_LIKES) if plat_key == "tiktok" else (BTN_TYPE_VIEWS, BTN_TYPE_LIKES, BTN_TYPE_FOLLOWERS)
        if text in allowed_types:
            if text == BTN_TYPE_VIEWS:
                type_key = "views"
            elif text == BTN_TYPE_LIKES:
                type_key = "likes"
            else:
                type_key = "followers"

            svcs = get_filtered_services(plat_key, type_key)

            inline_rows = []
            for s in svcs:
                sid = str(s.get("service"))
                inline_rows.append([{"text": short_btn_label(s), "callback_data": f"pick_svc:{sid}"}])

            set_state(uid, "picking_service_btn", {
                "platform": plat_key,
                "platform_label": plat_label,
                "type_key": type_key,
                "type_label": text,
            })

            send_msg(
                uid,
                f"<b>{plat_label} — {text}</b>\n👇 សូមចុចជ្រើសរើសសេវាកម្មខាងក្រោម៖",
                reply_markup={"inline_keyboard": inline_rows},
            )
            return

    if step == "waiting_link":
        temp["link"] = text
        set_state(uid, "waiting_quantity", temp)
        send_msg(uid, "📦 សូមបញ្ចូល <b>ចំនួន (Quantity)</b>៖", reply_markup=main_reply_kb())
        return

    if step == "waiting_quantity":
        try:
            qty = int(text)
            if qty <= 0:
                raise ValueError()
        except ValueError:
            send_msg(uid, "❌ សូមបញ្ចូលចំនួនជាលេខវិជ្ជមាន។", reply_markup=main_reply_kb())
            return

        sid = temp.get("service_id")
        link = temp.get("link")
        plat_label = temp.get("platform_label", "SMM")
        type_label = temp.get("type_label", "សេវាកម្ម")
        set_state(uid, None, {})

        try:
            svc = find_service_by_id(sid)
            if not svc:
                send_msg(uid, "❌ រកមិនឃើញសេវាកម្មនេះទេ។", reply_markup=main_reply_kb())
                return

            rate = float(svc.get("rate", 0))
            cost = round((qty / 1000.0) * rate * PROFIT_MARGIN, 4)
            if bal < cost:
                send_msg(
                    uid,
                    f"❌ សមតុល្យមិនគ្រប់គ្រាន់!\n"
                    f"• តម្លៃត្រូវបង់: <b>${cost:.4f}</b>\n"
                    f"• សមតុល្យបច្ចុប្បន្ន: <b>${bal:.2f}</b>",
                    reply_markup=main_reply_kb(),
                )
                return

            res = smm_request({"action": "add", "service": sid, "link": link, "quantity": qty})
            if "order" not in res:
                send_msg(uid, f"❌ ការបញ្ជាទិញបរាជ័យ៖ <code>{res}</code>", reply_markup=main_reply_kb())
                return

            oid = str(res["order"])
            update_balance(uid, -cost)

            with db_lock:
                cursor.execute(
                    "INSERT INTO orders (user_id, provider_order_id, service_id, link, quantity, price, status, created_at) VALUES (?, ?, ?, ?, ?, ?, 'Pending', ?)",
                    (uid, oid, sid, link, qty, cost, datetime.now().isoformat()),
                )
                conn.commit()

            new_bal = float(get_user(uid)[2])
            send_msg(
                uid,
                f"✅ <b>បញ្ជាទិញជោគជ័យ!</b>\n"
                f"• វេទិកា: <b>{plat_label}</b> ({type_label})\n"
                f"• លេខបញ្ជាទិញ: <code>{oid}</code>\n"
                f"• ចំនួន: <b>{qty}</b>\n"
                f"• ចំណាយ: <b>${cost:.4f}</b>\n"
                f"• សមតុល្យនៅសល់: <b>${new_bal:.2f}</b>",
                reply_markup=main_reply_kb(),
            )
            send_channel_log(
                f"🛒 <b>ការបញ្ជាទិញថ្មី (NEW ORDER)</b>\n"
                f"• User ID: <code>{uid}</code> (@{uname})\n"
                f"• វេទិកា: <b>{plat_label}</b> | {type_label}\n"
                f"• Order ID: <code>{oid}</code>\n"
                f"• Service: <code>{sid}</code> | ចំនួន: <b>{qty}</b>\n"
                f"• តម្លៃ: <b>${cost:.4f}</b>\n"
                f"• Link: {link}"
            )
        except Exception as e:
            send_msg(uid, f"⚠️ មានបញ្ហា៖ <code>{e}</code>", reply_markup=main_reply_kb())
        return

    if text == BTN_DEPOSIT:
        set_state(uid, "waiting_deposit_amount", {})
        send_msg(
            uid,
            "💳 <b>ដាក់ប្រាក់ស្វ័យប្រវត្តិ (Dynamic KHQR - USD)</b>\n"
            "សូមបញ្ចូល <b>ចំនួនទឹកប្រាក់ (USD)</b> (ឧទាហរណ៍៖ <code>2</code>)៖",
            reply_markup=main_reply_kb(),
        )
        return

    if step == "waiting_deposit_amount":
        try:
            amt = round(float(text), 2)
            if amt <= 0:
                raise ValueError()
        except ValueError:
            send_msg(uid, "❌ សូមបញ្ចូលចំនួនទឹកប្រាក់ជាលេខ (ឧទាហរណ៍៖ <code>2</code>)។", reply_markup=main_reply_kb())
            return

        set_state(uid, None, {})
        bill_no = f"SMM{uid}{int(time.time())}"
        khqr_str, md5_hash = generate_dynamic_khqr_usd(amt, bill_no)

        with db_lock:
            cursor.execute(
                "INSERT INTO deposits (user_id, amount, md5_hash, status, created_at) VALUES (?, ?, ?, 'Pending', ?)",
                (uid, amt, md5_hash, datetime.now().isoformat()),
            )
            conn.commit()
            dep_id = cursor.lastrowid

        qr_url = "https://quickchart.io/qr?size=300&text=" + urllib.parse.quote(khqr_str)
        caption = (
            f"🏦 <b>ABA / KHQR — {MERCHANT_NAME}</b>\n"
            f"• ចំនួនត្រូវបង់៖ <b>${amt:.2f} USD</b>\n"
            f"• លេខវិក្កយបត្រ៖ <code>{bill_no}</code>\n"
            f"• ស្កេនបង់រួច លុយនឹងចូលគណនី <b>ស្វ័យប្រវត្តិ (Auto)</b> ភ្លាមៗ!"
        )
        try:
            send_photo_url(uid, qr_url, caption)
        except Exception:
            send_msg(uid, caption + f"\n\n<code>{khqr_str}</code>", reply_markup=main_reply_kb())

        threading.Thread(
            target=auto_watch_deposit,
            args=(uid, uname, dep_id, amt, md5_hash),
            daemon=True,
        ).start()
        return

    if text == BTN_HISTORY:
        set_state(uid, None, {})
        with db_lock:
            cursor.execute(
                "SELECT provider_order_id, service_id, quantity, price, status FROM orders WHERE user_id = ? ORDER BY id DESC LIMIT 10",
                (uid,),
            )
            rows = cursor.fetchall()
        if not rows:
            send_msg(uid, "📭 អ្នកមិនទាន់មានប្រវត្តិការទិញនៅឡើយទេ។", reply_markup=main_reply_kb())
        else:
            lines = ["<b>📦 ប្រវត្តិការទិញរបស់អ្នក៖</b>\n"]
            for oid, sid, qty, price, st in rows:
                lines.append(f"• <code>{oid}</code> | កូដ:<code>{sid}</code> | ចំនួន:<b>{qty}</b> | <b>${price:.4f}</b> | <i>{st}</i>")
            send_msg(uid, "\n".join(lines), reply_markup=main_reply_kb())
        return


def poll_loop():
    offset = None
    print("SMM Bot (Dynamic KHQR USD) is running...")
    while True:
        try:
            params = {"timeout": 15}
            if offset is not None:
                params["offset"] = offset
            q = urllib.parse.urlencode(params)
            with urllib.request.urlopen(f"{TG_API}/getUpdates?{q}", timeout=25) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            if data.get("ok"):
                for upd in data.get("result", []):
                    offset = upd["update_id"] + 1
                    if "message" in upd:
                        handle_message(upd["message"])
                    elif "callback_query" in upd:
                        handle_callback(upd["callback_query"])
        except Exception as e:
            print("Loop error:", e)
            time.sleep(2)


if __name__ == "__main__":
    threading.Thread(target=start_web_server, daemon=True).start()
    poll_loop()
