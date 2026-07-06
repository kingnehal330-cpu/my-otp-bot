Python 3.13.14 (tags/v3.13.14:fd17997, Jun 10 2026, 13:03:48) [MSC v.1944 64 bit (AMD64)] on win32
Enter "help" below or click "Help" above for more information.
import asyncio
import httpx
import pycountry
import json
import os
import re
import urllib.parse
from datetime import datetime, timedelta
from collections import deque
from aiogram import Bot, Dispatcher, F, Router, BaseMiddleware
from aiogram.types import Message, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery, CopyTextButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.utils.keyboard import ReplyKeyboardBuilder, InlineKeyboardBuilder
from aiogram.filters import CommandStart, StateFilter
from aiogram.exceptions import TelegramBadRequest

# ================= কনফিগারেশন =================
BOT_TOKEN = "8930062311:AAGyiBJaOhq3IhotHiXPoiystVQr5IUbhx0"
MAIN_ADMIN = 6901413743
DB_FILE = "raj.json"

CUSTOM_EMOJIS = {
    "facebook": {"id": "5330470948854314862", "base": "📘"},
    "whatsapp": {"id": "5332656211034652890", "base": "📞"},
    "tiktok": {"id": "5330071645744807685", "base": "🕺"},
    "telegram": {"id": "5454365533979825405", "base": "✈️"},
    "google": {"id": "5456157115162839306", "base": "🔍"}
}

def get_service_emoji_html(srv_name):
    if not srv_name: return "<b>Unknown</b>"
    srv_lower = str(srv_name).lower()
    for key, data in CUSTOM_EMOJIS.items():
        if key in srv_lower:
            return f'<tg-emoji emoji-id="{data["id"]}">{data["base"]}</tg-emoji>'
    return f"<b>{srv_name.capitalize()}</b>"

def get_lang_prefix(text):
    if not text: return "EN"
    if re.search(r'[\u0980-\u09FF]', str(text)):
        return "BN"
    return "EN"

# ================= ডাটাবেজ ম্যানেজমেন্ট (পার্মানেন্ট) =================
def load_db():
    default_db = {
        "admins": [MAIN_ADMIN], "banned_users": [], "users": [], "users_data": {},
        "bot_state": {"is_on": True, "sub_on": True, "sub_free_on": False, "number_limit": 1},
        "api_key": None, "login_data": None, "services": [], "countries": {}, 
        "otp_groups": [], "channels": [], "broadcast_msg": "হ্যালো!\nএটি একটি অটো মেসেজ।",
        "subscriptions": {}, "payment_methods": {"BD": {}, "IND": {}, "Crypto": {}}, 
        "exchange_rates": {"IND": 1.2, "Crypto": 120}, "support_text": "অ্যাডমিনের সাথে যোগাযোগ করুন।", "support_link": "https://t.me/your_channel",
        "traffic_history": [], "active_numbers": {},
        "pending_subs": {}, "approved_subs_history": {},
        "manual_countries": {}, "manual_numbers": {}, 
        "delete_settings": {"is_on": False, "seconds": 60}
    }
    
    if os.path.exists(DB_FILE):
        with open(DB_FILE, "r", encoding="utf-8") as f:
            try:
                data = json.load(f)
                
                data["admins"] = set(data.get("admins", [MAIN_ADMIN]))
                data["banned_users"] = set(data.get("banned_users", []))
                data["users"] = set(data.get("users", []))
                
                if not isinstance(data.get("subscriptions"), dict): data["subscriptions"] = {}
                if not isinstance(data.get("exchange_rates"), dict): data["exchange_rates"] = {"IND": 1.2, "Crypto": 120}
                if not isinstance(data.get("otp_groups"), list): data["otp_groups"] = []
                if not isinstance(data.get("channels"), list): data["channels"] = [] 
                if "traffic_history" not in data: data["traffic_history"] = []
                if "active_numbers" not in data: data["active_numbers"] = {}
                if "bot_state" not in data: data["bot_state"] = default_db["bot_state"]
                if "number_limit" not in data["bot_state"]: data["bot_state"]["number_limit"] = 1
                
                if "pending_subs" not in data: data["pending_subs"] = {}
                if "approved_subs_history" not in data: data["approved_subs_history"] = {}
                if "manual_countries" not in data: data["manual_countries"] = {}
                if "manual_numbers" not in data: data["manual_numbers"] = {}
                if "delete_settings" not in data: data["delete_settings"] = {"is_on": False, "seconds": 60}
                
                if not isinstance(data.get("payment_methods"), dict): data["payment_methods"] = {"BD": {}, "IND": {}, "Crypto": {}}
                for cat in ["BD", "IND", "Crypto"]:
                    if not isinstance(data["payment_methods"].get(cat), dict):
                        data["payment_methods"][cat] = {}
        
                for key, val in default_db.items():
                    if key not in data: data[key] = val
                return data
            except Exception as e:
                print(f"DB Load Error: {e}")
                
    default_db["admins"] = set(default_db["admins"])
    default_db["banned_users"] = set(default_db["banned_users"])
    default_db["users"] = set(default_db["users"])
    return default_db

db = load_db()
seen_console_logs = deque(maxlen=10000)

def save_db():
    save_data = db.copy()
    save_data["admins"] = list(db["admins"])
    save_data["banned_users"] = list(db["banned_users"])
    save_data["users"] = list(db["users"])
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(save_data, f, indent=4)

DIAL_TO_ISO = {
    "1": "US", "7": "RU", "20": "EG", "27": "ZA", "30": "GR", "31": "NL", "32": "BE", "33": "FR", 
    "34": "ES", "36": "HU", "39": "IT", "40": "RO", "41": "CH", "43": "AT", "44": "GB", "45": "DK", 
    "46": "SE", "47": "NO", "48": "PL", "49": "DE", "51": "PE", "52": "MX", "53": "CU", "54": "AR", 
    "55": "BR", "56": "CL", "57": "CO", "58": "VE", "60": "MY", "61": "AU", "62": "ID", "63": "PH", 
    "64": "NZ", "65": "SG", "66": "TH", "81": "JP", "82": "KR", "84": "VN", "86": "CN", "90": "TR", 
    "91": "IN", "92": "PK", "93": "AF", "94": "LK", "95": "MM", "98": "IR", "211": "SS", "212": "MA", 
    "213": "DZ", "216": "TN", "218": "LY", "220": "GM", "221": "SN", "222": "MR", "223": "ML", 
    "224": "GN", "225": "CI", "226": "BF", "227": "NE", "228": "TG", "229": "BJ", "230": "MU", 
    "231": "LR", "232": "SL", "233": "GH", "234": "NG", "235": "TD", "236": "CF", "237": "CM", 
    "238": "CV", "239": "ST", "240": "GQ", "241": "GA", "242": "CG", "243": "CD", "244": "AO", 
    "245": "GW", "246": "IO", "247": "AC", "248": "SC", "249": "SD", "250": "RW", "251": "ET", 
    "252": "SO", "253": "DJ", "254": "KE", "255": "TZ", "256": "UG", "257": "BI", "258": "MZ", 
    "260": "ZM", "261": "MG", "262": "RE", "263": "ZW", "264": "NA", "265": "MW", "266": "LS", 
    "267": "BW", "268": "SZ", "269": "KM", "290": "SH", "291": "ER", "297": "AW", "298": "FO", 
    "299": "GL", "350": "GI", "351": "PT", "352": "LU", "353": "IE", "354": "IS", "355": "AL", 
    "356": "MT", "357": "CY", "358": "FI", "359": "BG", "370": "LT", "371": "LV", "372": "EE", 
    "373": "MD", "374": "AM", "375": "BY", "376": "AD", "377": "MC", "378": "SM", "379": "VA", 
    "380": "UA", "381": "RS", "382": "ME", "383": "XK", "385": "HR", "386": "SI", "387": "BA", 
    "389": "MK", "420": "CZ", "421": "SK", "423": "LI", "500": "FK", "501": "BZ", "502": "GT", 
    "503": "SV", "504": "HN", "505": "NI", "506": "CR", "507": "PA", "508": "PM", "509": "HT", 
    "590": "GP", "591": "BO", "592": "GY", "593": "EC", "594": "GF", "595": "PY", "596": "MQ", 
    "597": "SR", "598": "UY", "599": "CW", "670": "TL", "672": "AQ", "673": "BN", "674": "NR", 
    "675": "PG", "676": "TO", "677": "SB", "678": "VU", "679": "FJ", "680": "PW", "681": "WF", 
    "682": "CK", "683": "NU", "685": "WS", "686": "KI", "687": "NC", "688": "TV", "689": "PF", 
    "690": "TK", "691": "FM", "692": "MH", "850": "KP", "852": "HK", "853": "MO", "855": "KH", 
    "856": "LA", "880": "BD", "886": "TW", "960": "MV", "961": "LB", "962": "JO", "963": "SY", 
    "964": "IQ", "965": "KW", "966": "SA", "967": "YE", "968": "OM", "970": "PS", "971": "AE", 
    "972": "IL", "973": "BH", "974": "QA", "975": "BT", "976": "MN", "977": "NP", "992": "TJ", 
    "993": "TM", "994": "AZ", "995": "GE", "996": "KG", "998": "UZ", "1242": "BS", "1246": "BB", 
    "1264": "AI", "1268": "AG", "1284": "VG", "1340": "VI", "1345": "KY", "1441": "BM", 
    "1473": "GD", "1649": "TC", "1664": "MS", "1670": "MP", "1671": "GU", "1684": "AS", 
    "1721": "SX", "1758": "LC", "1767": "DM", "1784": "VC", "1868": "TT", "1869": "KN", "1876": "JM"
}

def get_iso_from_name(name):
    if not name: return "UN"
    name_map = {
        "ivory coast": "CI", "madagascar": "MG", "cameroon": "CM", "kyrgyzstan": "KG",
        "tajikistan": "TJ", "algeria": "DZ", "uganda": "UG", "benin": "BJ", "nepal": "NP",
        "russia": "RU", "vietnam": "VN", "south korea": "KR", "iran": "IR", "syria": "SY",
        "taiwan": "TW", "venezuela": "VE", "bolivia": "BO", "tanzania": "TZ", "moldova": "MD",
        "macedonia": "MK", "united kingdom": "GB", "usa": "US", "macau": "MO", "sierra leone": "SL",
        "cuba": "CU"
    }
    name_lower = name.strip().lower()
    if name_lower in name_map: return name_map[name_lower]
    try:
        c = pycountry.countries.get(name=name)
        if c: return c.alpha_2
    except: pass
    try:
        c = pycountry.countries.search_fuzzy(name)
        if c: return c[0].alpha_2
    except: pass
    return "UN"

# ================= Headers Configuration =================
def get_login_headers():
    return {
        "accept": "application/json, text/plain, */*",
        "content-type": "application/json",
        "sec-ch-ua-platform": '"Android"',
        "user-agent": "Mozilla/5.0 (Linux; Android 15; 23021RAAEG Build/AQ3A.240829.003) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/144.0.7559.132 Mobile Safari/537.36",
        "sec-ch-ua": '"Not(A:Brand";v="8", "Chromium";v="144", "Android WebView";v="144"',
        "sec-ch-ua-mobile": "?1",
        "origin": "https://stexsms.com",
        "x-requested-with": "mark.via.gp",
        "sec-fetch-site": "same-origin",
        "sec-fetch-mode": "cors",
        "sec-fetch-dest": "empty",
        "referer": "https://stexsms.com/mauth/login",
        "accept-language": "en-US,en;q=0.9"
    }

def get_stex_headers(token):
    return {
        "accept": "application/json, text/plain, */*",
        "content-type": "application/json",
        "mauthtoken": token,
        "sec-ch-ua-platform": '"Android"',
        "user-agent": "Mozilla/5.0 (Linux; Android 15; 23021RAAEG Build/AQ3A.240829.003) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/144.0.7559.132 Mobile Safari/537.36",
        "sec-ch-ua": '"Not(A:Brand";v="8", "Chromium";v="144", "Android WebView";v="144"',
        "sec-ch-ua-mobile": "?1",
        "origin": "https://stexsms.com",
        "x-requested-with": "mark.via.gp",
        "sec-fetch-site": "same-origin",
        "sec-fetch-mode": "cors",
        "sec-fetch-dest": "empty",
        "referer": "https://stexsms.com/mdashboard/access",
        "accept-language": "en-US,en;q=0.9",
        "cookie": f"mauthtoken={token}"
    }

def get_console_headers(token):
    return {
        "accept": "application/json, text/plain, */*",
        "mauthtoken": token,
        "sec-ch-ua-platform": '"Android"',
        "user-agent": "Mozilla/5.0 (Linux; Android 15; 23021RAAEG Build/AQ3A.240829.003) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/144.0.7559.132 Mobile Safari/537.36",
        "sec-ch-ua": '"Not(A:Brand";v="8", "Chromium";v="144", "Android WebView";v="144"',
        "sec-ch-ua-mobile": "?1",
        "origin": "https://stexsms.com",
        "x-requested-with": "mark.via.gp",
        "sec-fetch-site": "same-origin",
        "sec-fetch-mode": "cors",
        "sec-fetch-dest": "empty",
        "referer": "https://stexsms.com/mdashboard/console",
        "accept-language": "en-US,en;q=0.9",
        "cookie": f"mauthtoken={token}"
    }

# ================= FSM স্টেটস =================
class MenuState(StatesGroup):
    main = State()
    admin = State()
    setup = State()
    service = State()
    country = State()
    group = State()
    channels = State()
    broadcast = State()
    manage_sub = State()
    pay_method_menu = State()
    panel_menu = State()

class BotFSM(StatesGroup):
    waiting_for_ban_id = State()
    waiting_for_admin_id = State()
    waiting_for_login = State()
    waiting_for_api_key = State()
    waiting_for_acc_login = State()



    waiting_for_service_name = State()
    waiting_for_country_code = State()
    waiting_for_group_id = State()
    waiting_for_channel_id = State()
    waiting_for_broadcast_msg = State()
    waiting_for_set_sms = State()
    waiting_for_support_text = State()
    waiting_for_support_link = State()
    waiting_for_sub_name = State()
    waiting_for_sub_rate_amount = State()
    
    # Sub Updates
    waiting_for_add_sub_time_type = State()
    waiting_for_add_sub_val = State()
    waiting_for_rm_sub_time_type = State()
    waiting_for_rm_sub_val = State()
    
    waiting_for_search_user = State()
    waiting_for_pay_method_name = State()
    waiting_for_pay_number = State()
    waiting_for_exch_rate = State()
    
    # Payment Flow Updates
    waiting_for_trx_id = State()
    waiting_for_sub_screenshot = State()
    
    waiting_for_set_limit = State()
    waiting_for_manual_range = State()
    waiting_for_wa_number = State()
    
    # Panel States
    waiting_for_manual_country_code = State()
    waiting_for_manual_numbers = State()
    
    # Delete toggle
    waiting_for_delete_seconds = State()

ALL_BUTTONS = [
    "📱 Get Number", "🔍 Checker", "🎧 Support", "🚦 Traffic", "📊 Dashboard", "👑 Admin",
    "⚙️ Setup", "🛒 Service", "🌍 Country", "👥 Group", "📢 Channels", "🚫 Ban-Unban",
    "👮 Admin Add-Remove", "📡 Broadcast", "💳 Manage Subscription", "🔙 Back",
    "🔑 Login", "🔑 Acc Login", "🗝️ Set Key", "➕ Add", "➖ Remove", "✉️ Message",
 "📝 Set SMS", "🤖 Auto SMS",
    "🏷️ Subscription Name", "💳 Payment Method", "💲 Set Rate", "📈 Statistics", "➕ Add Sub",
    "➖ Remove Sub", "🔍 Search User", "🟢 Bot ON", "🔴 Bot OFF", "🟢 Sub ON", "🔴 Sub OFF",
    "🟢 Sub Free ON", "🔴 Sub Free OFF", "🔄 Verify", "🎧 Support ID", "🔗 Support Link", "💱 Exchange", "💳 Pay Number", "🔢 Set Limit",
    "➕ Add Range", "🎛️ Panel", "🟢 Delete ON", "🔴 Delete OFF"
]

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()
router = Router()

# ================= মিডলওয়্যার ও চেকিং =================
def check_sub_status(user_id):
    if db["bot_state"]["sub_free_on"]: return True
    end_time_str = db["users_data"].get(str(user_id), {}).get("sub_end", "")
    if not end_time_str: return False
    try: return datetime.now() < datetime.strptime(end_time_str, "%Y-%m-%d %H:%M:%S")
    except: return False

async def show_packages_for_sub(event_msg):
    text = "🔒 **You Must Need Subscription.**\nSelect Package-"
    ind_rate = float(db["exchange_rates"].get("IND", 1.2))
    crypto_rate = float(db["exchange_rates"].get("Crypto", 120))
    builder = InlineKeyboardBuilder()
    
    for s_name, s_data in db["subscriptions"].items():
        bdt = float(s_data["rate"])
        btn_text = f"{s_name} - {bdt:.2f} BDT | {(bdt/ind_rate):.2f} INR | {(bdt/crypto_rate):.2f} USD"
        builder.row(InlineKeyboardButton(text=btn_text, callback_data=f"buy_pkg_{s_name}"))
        
    await event_msg.answer(text, reply_markup=builder.as_markup(), parse_mode="Markdown")

class GlobalCheckMiddleware(BaseMiddleware):
    async def __call__(self, handler, event, data):
        if isinstance(event, Message):
            user_id = event.from_user.id
            str_uid = str(user_id)
            
            if str_uid not in db["users_data"]:
                db["users_data"][str_uid] = {
                    "lang": "BD", "balance": 0, "sub_end": "", 
                    "today_otp": 0, "total_otp": 0, "last_date": datetime.now().strftime("%Y-%m-%d"),
                    "name": event.from_user.full_name,
                    "username": event.from_user.username or "N/A",
                    "checker_on": False
                }
                db["users"].add(user_id)
                save_db()
            else:
                db["users_data"][str_uid]["name"] = event.from_user.full_name
                db["users_data"][str_uid]["username"] = event.from_user.username or "N/A"
                if "checker_on" not in db["users_data"][str_uid]:
                    db["users_data"][str_uid]["checker_on"] = False
                
                today = datetime.now().strftime("%Y-%m-%d")
                if db["users_data"][str_uid].get("last_date") != today:
                    db["users_data"][str_uid]["today_otp"] = 0
                    db["users_data"][str_uid]["last_date"] = today
                save_db()
            
            if user_id in db["banned_users"]: return 
            if not db["bot_state"]["is_on"] and user_id not in db["admins"]:
                lang = db["users_data"].get(str_uid, {}).get("lang", "BD")
                await event.answer(t("maintenance", lang))
                return
            
            # --- সমাধান: ইউজারের বর্তমান State চেক করা হচ্ছে ---
            state: FSMContext = data.get("state")
            current_state = await state.get_state() if state else None
            
            # যে স্টেটগুলোতে থাকলে সাবস্ক্রিপশন চেক করা হবে না (কারণ সে সাবস্ক্রিপশন কিনছে)
            payment_states =[BotFSM.waiting_for_trx_id.state, BotFSM.waiting_for_sub_screenshot.state]

            # সাবস্ক্রিপশন চেকিং লজিক
            if event.text and not event.text.startswith("/") and user_id not in db["admins"]:
                allowed_commands =["📊 Dashboard", "🎧 Support", "🔄 Verify"]
                
                # যদি ইউজার allowed_commands না দেয় এবং সে payment_states এ না থাকে, তবেই আটকাবে
                if event.text not in allowed_commands and current_state not in payment_states:
                    if not check_sub_status(user_id):
                        await show_packages_for_sub(event)
                        return

        elif isinstance(event, CallbackQuery):
            user_id = event.from_user.id
            if user_id in db["banned_users"]: return 
            if not db["bot_state"]["is_on"] and user_id not in db["admins"]:
                 lang = db["users_data"].get(str(user_id), {}).get("lang", "BD")
                 await event.answer(t("maintenance", lang), show_alert=True)
                 return
                 
            # সাবস্ক্রিপশন চেকিং লজিক কলব্যাকের জন্য
            allowed_prefixes =["buy_pkg_", "pm_cat_", "pm_meth_", "sub_send_proof", "sub_cancel", "close_inline", "dash_change_lang", "setlang_"]
            if not any(event.data.startswith(p) for p in allowed_prefixes) and user_id not in db["admins"]:
                if not check_sub_status(user_id):
                    await show_packages_for_sub(event.message)
                    return

        return await handler(event, data)

dp.message.middleware(GlobalCheckMiddleware())

def t(key, lang="BD"):
    texts = {
        "dash": {"BD": "📊 আপনার ড্যাশবোর্ড", "ENG": "📊 Your Dashboard", "HINDI": "📊 आपका डैशबोर्ड"},
        "bal": {"BD": "💰 ব্যালেন্স", "ENG": "💰 Balance", "HINDI": "💰 बैलेंस"},
        "sub_left": {"BD": "⏳ সাবস্ক্রিপশন বাকি", "ENG": "⏳ Sub Left", "HINDI": "⏳ सदस्यता शेष"},
        "free_mode": {"BD": "✅ ফ্রি মোড অন", "ENG": "✅ Free Mode ON", "HINDI": "✅ फ्री मोड चालू"},
        "maintenance": {"BD": "⚠️ বট বর্তমানে মেইনটেন্যান্সে আছে।", "ENG": "⚠️ Bot is under maintenance.", "HINDI": "⚠️ बॉट रखरखाव में है।"},
        "welcome": {"BD": "স্বাগতম!\nমেনু সিলেক্ট করুন:", "ENG": "Welcome! Select a menu:", "HINDI": "स्वागत है!\nमेनू चुनें:"},
        "verified": {"BD": "✅ ভেরিফিকেশন সফল! মেইন মেনু:", "ENG": "✅ Verification successful!\nMain Menu:", "HINDI": "✅ सत्यापन सफल! मुख्य मेनू:"},
        "no_method": {"BD": "⚠️ কোনো পেমেন্ট মেথড নেই।", "ENG": "⚠️ No payment method available.", "HINDI": "⚠️ कोई भुगतान विधि उपलब्ध नहीं है।"},
        "send_proof": {"BD": "Transaction ID দিন:", "ENG": "Send Transaction ID:", "HINDI": "Transaction ID भेजें:"},
        "send_photo": {"BD": "দয়া করে পেমেন্টের স্ক্রিনশট দিন।", "ENG": "Please send the payment screenshot.", "HINDI": "कृपया भुगतान का स्क्रीनशॉट भेजें।"},
        "sub_sent": {"BD": "✅ আপনার সাবস্ক্রিপশন রিকোয়েস্ট পাঠানো হয়েছে।", "ENG": "✅ Subscription request sent to admins.", "HINDI": "✅ आपका सदस्यता अनुरोध व्यवस्थापकों को भेज दिया गया है।"},
        "sub_disabled": {"BD": "⚠️ সাবস্ক্রিপশন কেনা বন্ধ আছে।", "ENG": "⚠️ Subscription disabled.", "HINDI": "⚠️ सदस्यता बंद है।"},
        "force_join": {"BD": "⚠️ বট ব্যবহার করতে চ্যানেলগুলোতে জয়েন করুন:", "ENG": "⚠️ Join channels to use the bot:", "HINDI": "⚠️ बॉट का उपयोग करने के लिए चैनल से जुड़ें:"},
        "traffic_title": {"BD": "🚦 ট্রাফিক আপডেট", "ENG": "🚦 Traffic Update", "HINDI": "🚦 ट्रैफिक अपडेट"},
        "no_traffic": {"BD": "কোনো ডেটা নেই।", "ENG": "No data available.", "HINDI": "कोई डेटा नहीं है।"},
        "no_service": {"BD": "⚠️ কোনো সার্ভিস উপলব্ধ নেই।", "ENG": "⚠️ No services available.", "HINDI": "⚠️ कोई सर्विस उपलब्ध नहीं है।"},
        "select_service": {"BD": "সার্ভিস সিলেক্ট করুন:", "ENG": "Select Service:", "HINDI": "सेवा चुनें:"},
        "no_country": {"BD": "⚠️ এই সার্ভিসের জন্য কোনো দেশ নেই।", "ENG": "⚠️ No countries for this service.", "HINDI": "⚠️ इस सर्विस के लिए कोई देश नहीं है।"},
        "select_country": {"BD": "দেশ সিলেক্ট করুন:", "ENG": "Select Country:", "HINDI": "देश चुनें:"},
        "wait_number": {"BD": "অপেক্ষা করুন, নাম্বার নেওয়া হচ্ছে... ⏳", "ENG": "Please wait, getting number... ⏳", "HINDI": "कृपया प्रतीक्षा करें, नंबर प्राप्त किया जा रहा है... ⏳"},
        "no_api_key": {"BD": "⚠️ API Key সেট করা নেই।", "ENG": "⚠️ API Key is not set.", "HINDI": "⚠️ एपीआई कुंजी सेट नहीं है।"},
        "country_not_found": {"BD": "⚠️ দেশ খুঁজে পাওয়া যায়নি।", "ENG": "⚠️ Country not found.", "HINDI": "⚠️ देश नहीं मिला।"},
        "no_range": {"BD": "⚠️ এই দেশের জন্য কোনো নাম্বার রেঞ্জ আপডেট হয়নি।", "ENG": "⚠️ No number range updated for this country.", "HINDI": "⚠️ इस देश के लिए कोई नंबर रेंज अपडेट नहीं की गई है।"},
        "no_number": {"BD": "❌ নাম্বার পাওয়া যায়নি।", "ENG": "❌ Number not found.", "HINDI": "❌ नंबर नहीं मिला।"},
        "dep_cancel_msg": {"BD": "❌ বাতিল করা হয়েছে।", "ENG": "❌ Cancelled.", "HINDI": "❌ रद्द कर दिया गया।"},
        "close": {"BD": "❌ বাতিল", "ENG": "❌ Cancel", "HINDI": "❌ रद्द करें"},
        "back": {"BD": "🔙 ব্যাক", "ENG": "🔙 Back", "HINDI": "🔙 वापस"},
        "admin_panel": {"BD": "এডমিন প্যানেল:", "ENG": "Admin Panel:", "HINDI": "एडमिन पैनल:"},
        "setup_menu": {"BD": "Setup মেনু:", "ENG": "Setup Menu:", "HINDI": "सेटअप मेनू:"},
        "service_menu": {"BD": "Service মেনু:", "ENG": "Service Menu:", "HINDI": "सर्विस मेनू:"},
        "country_menu": {"BD": "Country মেনু:", "ENG": "Country Menu:", "HINDI": "देश मेनू:"},
        "group_menu": {"BD": "Group মেনু:", "ENG": "Group Menu:", "HINDI": "ग्रुप मेनू:"},
        "channels_menu": {"BD": "Channels মেনু:", "ENG": "Channels Menu:", "HINDI": "चैनल मेनू:"},
        "broadcast_menu": {"BD": "Broadcast মেনু:", "ENG": "Broadcast Menu:", "HINDI": "ब्रॉडकास्ट मेनू:"},
        "manage_sub_menu": {"BD": "Manage Subscription:", "ENG": "Manage Subscription:", "HINDI": "सदस्यता प्रबंधित करें:"},
        "pay_method_menu": {"BD": "Payment Method Setup:", "ENG": "Payment Method Setup:", "HINDI": "भुगतान विधि सेटअप:"}
    }
    return texts.get(key, {}).get(lang, texts.get(key, {}).get("ENG", key))

# ================= কীবোর্ড বিল্ডার =================
def get_main_menu(user_id):
    builder = ReplyKeyboardBuilder()
    builder.row(KeyboardButton(text="📱 Get Number"), KeyboardButton(text="🔍 Checker"))
    builder.row(KeyboardButton(text="🎧 Support"), KeyboardButton(text="🚦 Traffic"))
    builder.row(KeyboardButton(text="📊 Dashboard"))
    if user_id in db["admins"]: builder.row(KeyboardButton(text="👑 Admin"))
    return builder.as_markup(resize_keyboard=True)

def get_admin_menu():
    builder = ReplyKeyboardBuilder()
    bot_btn = "🟢 Bot ON" if db["bot_state"]["is_on"] else "🔴 Bot OFF"
    del_btn = "🟢 Delete ON" if db.get("delete_settings", {}).get("is_on") else "🔴 Delete OFF"
    
    builder.row(KeyboardButton(text="⚙️ Setup"), KeyboardButton(text="🛒 Service"), KeyboardButton(text="🌍 Country"))
    builder.row(KeyboardButton(text="👥 Group"), KeyboardButton(text="📢 Channels"), KeyboardButton(text="🚫 Ban-Unban"))
    builder.row(KeyboardButton(text="👮 Admin Add-Remove"), KeyboardButton(text="📡 Broadcast"), KeyboardButton(text="🎧 Support ID"))
    builder.row(KeyboardButton(text="🔗 Support Link"), KeyboardButton(text="💳 Manage Subscription"), KeyboardButton(text="🎛️ Panel"))
    builder.row(KeyboardButton(text=bot_btn), KeyboardButton(text=del_btn), KeyboardButton(text="🔙 Back"))
    return builder.as_markup(resize_keyboard=True)

def get_panel_menu():
    builder = ReplyKeyboardBuilder()
    builder.row(KeyboardButton(text="➕ Add Country"), KeyboardButton(text="➖ Remove Country"))
    builder.row(KeyboardButton(text="➕ Add Number"), KeyboardButton(text="🔙 Back"))
    return builder.as_markup(resize_keyboard=True)

def get_setup_menu():
    builder = ReplyKeyboardBuilder()
    builder.row(KeyboardButton(text="🔑 Login"), KeyboardButton(text="🔑 Acc Login"))
    builder.row(KeyboardButton(text="🗝️ Set Key"), KeyboardButton(text="🔢 Set Limit"))
    builder.row(KeyboardButton(text="🔙 Back"))
    return builder.as_markup(resize_keyboard=True)

def get_add_remove_menu():
    builder = ReplyKeyboardBuilder()
    builder.row(KeyboardButton(text="➕ Add"), KeyboardButton(text="➖ Remove"))
    builder.row(KeyboardButton(text="🔙 Back"))
    return builder.as_markup(resize_keyboard=True)

def get_country_menu():
    builder = ReplyKeyboardBuilder()
    builder.row(KeyboardButton(text="➕ Add"), KeyboardButton(text="➖ Remove"))
    builder.row(KeyboardButton(text="➕ Add Range"), KeyboardButton(text="🔙 Back"))
    return builder.as_markup(resize_keyboard=True)

def get_broadcast_menu():
    builder = ReplyKeyboardBuilder()
    builder.row(KeyboardButton(text="✉️ Message"), KeyboardButton(text="📝 Set SMS"), KeyboardButton(text="🤖 Auto SMS"))
    builder.row(KeyboardButton(text="🔙 Back"))
    return builder.as_markup(resize_keyboard=True)

def get_subscription_menu():
    builder = ReplyKeyboardBuilder()
    sub_btn = "🟢 Sub ON" if db["bot_state"]["sub_on"] else "🔴 Sub OFF"
    free_sub_btn = "🟢 Sub Free ON" if db["bot_state"]["sub_free_on"] else "🔴 Sub Free OFF"
    builder.row(KeyboardButton(text="🏷️ Subscription Name"), KeyboardButton(text="💳 Payment Method"))
    builder.row(KeyboardButton(text="💲 Set Rate"), KeyboardButton(text="💱 Exchange"))
    builder.row(KeyboardButton(text="➕ Add Sub"), KeyboardButton(text="➖ Remove Sub"))
    builder.row(KeyboardButton(text="📈 Statistics"), KeyboardButton(text="🔍 Search User"))
    builder.row(KeyboardButton(text=sub_btn), KeyboardButton(text=free_sub_btn))
    builder.row(KeyboardButton(text="🔙 Back"))
    return builder.as_markup(resize_keyboard=True)

def get_pay_method_menu():
    builder = ReplyKeyboardBuilder()
    builder.row(KeyboardButton(text="➕ Add"), KeyboardButton(text="➖ Remove"))
    builder.row(KeyboardButton(text="💳 Pay Number"), KeyboardButton(text="🔙 Back"))
    return builder.as_markup(resize_keyboard=True)

def is_button_pressed(text): return text in ALL_BUTTONS

def get_flag_emoji(cc):
    try: return chr(ord(cc[0].upper()) + 127397) + chr(ord(cc[1].upper()) + 127397)
    except: return "🏳️"

def get_sub_left_text(user_id):
    if db["bot_state"]["sub_free_on"]: return "Free Access"
    end_time_str = db["users_data"].get(str(user_id), {}).get("sub_end", "")
    if not end_time_str: return "0 D, 0 H, 0 M"
    try:
        end_time = datetime.strptime(end_time_str, "%Y-%m-%d %H:%M:%S")
        if datetime.now() > end_time: return "0 D, 0 H, 0 M"
        diff = end_time - datetime.now()
        return f"{diff.days} D, {diff.seconds // 3600} H, {(diff.seconds % 3600) // 60} M"
    except: return "0 D, 0 H, 0 M"

async def check_force_join(message: Message) -> bool:
    if message.from_user.id in db["admins"]: return True
    missing = []
    for ch in db["channels"]:
        try:
            member = await bot.get_chat_member(ch["id"], message.from_user.id)
            if member.status in ['left', 'kicked', 'banned']: missing.append(ch)
        except: missing.append(ch)
            
    if missing:
        builder = InlineKeyboardBuilder()
        for ch in missing:
            url = f"https://t.me/c/{str(ch['id']).replace('-100', '')}/1" if str(ch['id']).startswith("-100") else f"https://t.me/{str(ch['id']).replace('@', '')}"
            builder.row(InlineKeyboardButton(text=f"Join: {ch['name']}", url=url))
        reply_kb = ReplyKeyboardBuilder()
        reply_kb.row(KeyboardButton(text="🔄 Verify"))
        lang = db["users_data"].get(str(message.from_user.id), {}).get("lang", "BD")
        await message.answer(t("force_join", lang), reply_markup=builder.as_markup())
        await message.answer("Verify:", reply_markup=reply_kb.as_markup(resize_keyboard=True))
        return False
    return True

# ================= Helper Functions =================
async def schedule_delete(chat_id, msg_id, delay):
    await asyncio.sleep(delay)
    try:
        await bot.delete_message(chat_id, msg_id)
    except: pass

async def check_wa_numbers(uid: str, numbers: list) -> dict:
    indicators = {}
    async with httpx.AsyncClient() as client:
        for num in numbers:
            try:
                res = await client.post("http://localhost:3000/check", json={"userId": uid, "number": num}, timeout=10.0)
                if res.status_code == 200:
                    data = res.json()
                    if "exists" in data:
                        indicators[num] = "🔴" if data["exists"] else "🟢"
                    else:
                        indicators[num] = "⚪"
                else:
                    indicators[num] = ""
            except:
                indicators[num] = ""
    return indicators

async def poll_login_success(message_obj: Message, uid: str, method: str):
    async with httpx.AsyncClient() as client:
        for _ in range(60): 
            await asyncio.sleep(3)
            try:
                endpoint = f"http://localhost:3000/{'qr' if method == 'qr' else 'code'}/{uid}"
                res = await client.get(endpoint, timeout=5.0)
                if res.status_code == 200:
                    status = res.json().get("status")
                    if status == "ready_or_processing":
                        try:
                            if method == 'qr':
                                await message_obj.edit_caption(caption="✅ লগিন সফল হয়েছে!", reply_markup=None)
                            else:
                                await message_obj.edit_text("✅ লগিন সফল হয়েছে!", reply_markup=None)
                        except: pass
                        return
                    elif status == "not_started":
                        try:
                            if method == 'qr':
                                await message_obj.edit_caption(caption="❌ সেশন বন্ধ হয়ে গেছে。\nআবার চেষ্টা করুন।", reply_markup=None)
                            else:
                                await message_obj.edit_text("❌ সেশন বন্ধ হয়ে গেছে। আবার চেষ্টা করুন।", reply_markup=None)
                        except: pass
                        return
            except:
                pass

# ================= গ্লোবাল Back Handler =================
@router.message(F.text == "🔙 Back")
async def go_back(message: Message, state: FSMContext):
    curr_state = await state.get_state()
    await state.clear()
    lang = db["users_data"].get(str(message.from_user.id), {}).get("lang", "BD")
    
    admin_sub_menus = [
        MenuState.setup.state, MenuState.service.state, MenuState.country.state, 
        MenuState.group.state, MenuState.channels.state, MenuState.broadcast.state, 
        MenuState.manage_sub.state, MenuState.panel_menu.state,
        BotFSM.waiting_for_ban_id.state, BotFSM.waiting_for_admin_id.state,
        BotFSM.waiting_for_support_text.state, BotFSM.waiting_for_support_link.state,
        BotFSM.waiting_for_delete_seconds.state
    ]
    
    setup_fsm = [BotFSM.waiting_for_login.state, BotFSM.waiting_for_acc_login.state, BotFSM.waiting_for_api_key.state, BotFSM.waiting_for_set_limit.state]
    service_fsm = [BotFSM.waiting_for_service_name.state]
    country_fsm = [BotFSM.waiting_for_country_code.state, BotFSM.waiting_for_manual_range.state]
    group_fsm = [BotFSM.waiting_for_group_id.state]
    channel_fsm = [BotFSM.waiting_for_channel_id.state]
    broadcast_fsm = [BotFSM.waiting_for_broadcast_msg.state, BotFSM.waiting_for_set_sms.state]
    
    manage_sub_fsm = [
        MenuState.pay_method_menu.state, BotFSM.waiting_for_sub_name.state, 
        BotFSM.waiting_for_sub_rate_amount.state, 
        BotFSM.waiting_for_add_sub_val.state, BotFSM.waiting_for_rm_sub_val.state, 
        BotFSM.waiting_for_search_user.state, BotFSM.waiting_for_exch_rate.state
    ]
    
    pay_method_fsm = [BotFSM.waiting_for_pay_method_name.state, BotFSM.waiting_for_pay_number.state]
    panel_fsm = [BotFSM.waiting_for_manual_country_code.state, BotFSM.waiting_for_manual_numbers.state]
    user_fsm = [BotFSM.waiting_for_wa_number.state]

    if curr_state in pay_method_fsm:
        await state.set_state(MenuState.pay_method_menu)
        await message.answer(t("pay_method_menu", lang), reply_markup=get_pay_method_menu())
    elif curr_state in panel_fsm:
        await state.set_state(MenuState.panel_menu)
        await message.answer("Panel Menu:", reply_markup=get_panel_menu())
    elif curr_state in manage_sub_fsm:
        await state.set_state(MenuState.manage_sub)
        await message.answer(t("manage_sub_menu", lang), reply_markup=get_subscription_menu())
    elif curr_state in setup_fsm:
        await state.set_state(MenuState.setup)
        await message.answer(t("setup_menu", lang), reply_markup=get_setup_menu())
    elif curr_state in service_fsm:
        await state.set_state(MenuState.service)
        await message.answer(t("service_menu", lang), reply_markup=get_add_remove_menu())
    elif curr_state in country_fsm:
        await state.set_state(MenuState.country)
        await message.answer(t("country_menu", lang), reply_markup=get_country_menu())
    elif curr_state in group_fsm:
        await state.set_state(MenuState.group)
        await message.answer(t("group_menu", lang), reply_markup=get_add_remove_menu())
    elif curr_state in channel_fsm:
        await state.set_state(MenuState.channels)
        await message.answer(t("channels_menu", lang), reply_markup=get_add_remove_menu())
    elif curr_state in broadcast_fsm:
        await state.set_state(MenuState.broadcast)
        await message.answer(t("broadcast_menu", lang), reply_markup=get_broadcast_menu())
    elif curr_state in admin_sub_menus:
        await state.set_state(MenuState.admin)
        await message.answer(t("admin_panel", lang), reply_markup=get_admin_menu())
    else:
        await state.set_state(MenuState.main)
        await message.answer(t("welcome", lang), reply_markup=get_main_menu(message.from_user.id))

@router.callback_query(F.data == "close_inline")
async def cb_close_inline(query: CallbackQuery, state: FSMContext):
    await state.clear()
    lang = db["users_data"].get(str(query.from_user.id), {}).get("lang", "BD")
    try: await query.message.edit_text(t("dep_cancel_msg", lang))
    except TelegramBadRequest: pass

# ================= Auto Buy Deep Linking Process =================
async def process_autobuy(message: Message, srv, iso, rng):
    uid = str(message.from_user.id)
    lang = db["users_data"].get(uid, {}).get("lang", "BD")
    if not check_sub_status(message.from_user.id): 
        return await show_packages_for_sub(message)
    
    limit = db["bot_state"].get("number_limit", 1)
    api_key = db.get("api_key")
    if not api_key and not rng.startswith("ACC-"):
        return await message.answer(t("no_api_key", lang))
    
    wait_msg = await message.answer(t("wait_number", lang))
    headers = {"mapikey": api_key, "Content-Type": "application/json"}
    allocated_numbers = []
    
    if "XXX" not in rng.upper(): rng += "XXX"
    
    async with httpx.AsyncClient() as client:
        async def fetch():
            if rng.startswith("ACC-"):
                acc_token = db.get("acchub_token")
                if not acc_token: return None
                parts = rng.split("-")
                if len(parts) >= 3:
                    cid, oid = parts[1], parts[2].replace("XXX", "")
                    acc_headers = {"Authorization": f"Bearer {acc_token}", "Content-Type": "application/json"}
                    acc_payload = {"country_id": int(cid), "mode": "single", "operator_id": int(oid), "number_format": "full"}
                    try:
                        resp = await client.post("https://sms.acchub.io/api/freelancer/get-page/get-number", headers=acc_headers, json=acc_payload, timeout=15.0)
                        if resp.status_code in [200, 201]:
                            return resp.json().get("data", {}).get("phone_number")
                    except Exception: pass
                return None
            else:
                try:
                    resp = await client.post("https://stexsms.com/mapi/v1/public/getnum/number", headers=headers, json={"range": rng, "is_national": False, "remove_plus": False}, timeout=15.0)
                    if resp.status_code == 200:
                        return resp.json().get("data", {}).get("full_number")
                except Exception: pass
                return None

        tasks = [fetch() for _ in range(limit)]
        results = await asyncio.gather(*tasks)
        for num in results:
            if num: allocated_numbers.append(num)
            
    if not allocated_numbers:
        kb = InlineKeyboardBuilder()
        kb.row(InlineKeyboardButton(text="🔙 Back", callback_data=f"gn_srv_{srv}"))
        return await wait_msg.edit_text(t("no_number", lang), reply_markup=kb.as_markup())
        
    if uid not in db["active_numbers"]: db["active_numbers"][uid] = []
    
    is_wa = "whatsapp" in srv.lower()
    checker_on = db["users_data"][uid].get("checker_on", False)
    indicators = {}
    if is_wa and checker_on and allocated_numbers:
        indicators = await check_wa_numbers(uid, allocated_numbers)
        
    c_name = "Unknown"
    for c in db.get("countries", {}).get(srv, []):
        if c["iso"] == iso:
            c_name = c["name"]
            break
    if c_name == "Unknown":
        try: c_name = pycountry.countries.get(alpha_2=iso).name
        except: pass
        
    msg_text = f"<b>{srv.capitalize()}</b> {get_flag_emoji(iso)} {c_name} [{iso}]\n<b>Checker:</b> {'ON' if checker_on else 'OFF'}"
    kb = InlineKeyboardBuilder()
    
    for num in allocated_numbers:
        db["active_numbers"][uid].append(num)
        asyncio.create_task(expire_number_task(uid, num))
        ind = indicators.get(num, "")
        btn_text = f"{get_flag_emoji(iso)} {num} {ind}".strip()
        kb.row(InlineKeyboardButton(text=btn_text, copy_text=CopyTextButton(text=f"+{num}")))
        
    kb.row(InlineKeyboardButton(text="🔙 Back", callback_data=f"gn_srv_{srv}"), InlineKeyboardButton(text="🔄 Refresh", callback_data=f"ref_rng_{srv}_{iso}_{rng}"))
    await wait_msg.edit_text(msg_text, reply_markup=kb.as_markup(), parse_mode="HTML")

# ================= Main Handlers =================
@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    if not await check_force_join(message): return
    
    if message.text and message.text.startswith("/start autobuy_"):
        parts = message.text.split(" ")[1].split("_")
        if len(parts) >= 4:
            srv = parts[1]
            iso = parts[2]
            range_val = parts[3]
            await process_autobuy(message, srv, iso, range_val)
            return
            
    await state.set_state(MenuState.main)
    lang = db["users_data"].get(str(message.from_user.id), {}).get("lang", "BD")
    await message.answer(t("welcome", lang), reply_markup=get_main_menu(message.from_user.id))

@router.message(F.text == "🔄 Verify")
async def verify_join(message: Message, state: FSMContext):
    if await check_force_join(message):
        await state.set_state(MenuState.main)
        lang = db["users_data"].get(str(message.from_user.id), {}).get("lang", "BD")
        await message.answer(t("verified", lang), reply_markup=get_main_menu(message.from_user.id))

@router.message(F.text == "📊 Dashboard")
async def show_dashboard(message: Message):
    uid = str(message.from_user.id)
    u_data = db["users_data"][uid]
    lang = u_data.get("lang", "BD")
    sub_left = t("free_mode", lang) if db["bot_state"]["sub_free_on"] else get_sub_left_text(message.from_user.id)
    
    safe_name = u_data.get('name', 'N/A').replace('<', '&lt;').replace('>', '&gt;')
    safe_user = u_data.get('username', 'N/A').replace('<', '&lt;').replace('>', '&gt;')
    
    text = f"<b>{t('dash', lang)}</b>\n\n👤 ID: <code>{uid}</code>\n👤 Name: {safe_name}\n🔗 Username: @{safe_user}\n📈 Today OTP: {u_data['today_otp']}\n📊 Total OTP: {u_data['total_otp']}\n{t('sub_left', lang)}: {sub_left}"
    
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="🌐 Change Language", callback_data="dash_change_lang"))
    await message.answer(text, reply_markup=builder.as_markup(), parse_mode="HTML")

@router.callback_query(F.data == "dash_change_lang")
async def cb_change_lang(query: CallbackQuery):
    lang = db["users_data"].get(str(query.from_user.id), {}).get("lang", "BD")
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="🇧🇩 BENGALI", callback_data="setlang_BD"), InlineKeyboardButton(text="🇬🇧 ENGLISH", callback_data="setlang_ENG"))
    builder.row(InlineKeyboardButton(text="🇮🇳 HINDI", callback_data="setlang_HINDI"))
    builder.row(InlineKeyboardButton(text=t("close", lang), callback_data="close_inline"))
    try: await query.message.edit_text("Select your language / ভাষা নির্বাচন করুন:", reply_markup=builder.as_markup())
    except TelegramBadRequest: pass

@router.callback_query(F.data.startswith("setlang_"))
async def cb_set_lang(query: CallbackQuery):
    lang = query.data.split("_")[1]
    db["users_data"][str(query.from_user.id)]["lang"] = lang
    save_db()
    try: await query.message.edit_text(f"✅ Language updated to {lang}!")
    except TelegramBadRequest: pass

@router.message(F.text == "🎧 Support")
async def show_support(message: Message):
    await message.answer(f"📞 Support Info:\n{db['support_text']}")

# ================= Subscription Payment Flow =================
@router.callback_query(F.data.startswith("buy_pkg_"))
async def cb_buy_pkg(query: CallbackQuery, state: FSMContext):
    pkg_name = query.data.replace("buy_pkg_", "")
    await state.update_data(sub_pkg=pkg_name)
    
    builder = InlineKeyboardBuilder()
    for cat in ["BD", "IND", "Crypto"]: 
        builder.row(InlineKeyboardButton(text=cat, callback_data=f"pm_cat_{cat}"))
    builder.row(InlineKeyboardButton(text="❌ Cancel", callback_data="sub_cancel"))
    
    try: await query.message.edit_text("Payment Category সিলেক্ট করুন:", reply_markup=builder.as_markup())
    except: pass

@router.callback_query(F.data.startswith("pm_cat_"))
async def cb_pm_cat(query: CallbackQuery, state: FSMContext):
    cat = query.data.replace("pm_cat_", "")
    methods = db["payment_methods"].get(cat, {})
    if not methods: 
        try: return await query.message.edit_text("⚠️ কোনো পেমেন্ট মেথড নেই।")
        except TelegramBadRequest: return
    
    await state.update_data(sub_cat=cat)
    builder = InlineKeyboardBuilder()
    for m_name in methods.keys(): 
        builder.row(InlineKeyboardButton(text=m_name, callback_data=f"pm_meth_{m_name}"))
    builder.row(InlineKeyboardButton(text="❌ Cancel", callback_data="sub_cancel"))
    
    try: await query.message.edit_text("পেমেন্ট মেথড সিলেক্ট করুন:", reply_markup=builder.as_markup())
    except TelegramBadRequest: pass

@router.callback_query(F.data.startswith("pm_meth_"))
async def cb_pm_meth(query: CallbackQuery, state: FSMContext):
    try:
        m_name = query.data.replace("pm_meth_", "")
        data = await state.get_data()
        cat = data.get("sub_cat")
        pkg = data.get("sub_pkg")
        
        if not cat or not pkg:
            return await query.answer("⚠️ সেশন এক্সপায়ার হয়েছে। দয়া করে আবার প্যাকেজ সিলেক্ট করুন।", show_alert=True)

        bdt_rate = float(db["subscriptions"][pkg]["rate"])
        if cat == "IND": pay_amount = bdt_rate / float(db["exchange_rates"].get("IND", 1.2))
        elif cat == "Crypto": pay_amount = bdt_rate / float(db["exchange_rates"].get("Crypto", 120))
        else: pay_amount = bdt_rate

        pay_number = db["payment_methods"][cat].get(m_name, "Unknown")

        uid = str(query.from_user.id)
        u_name = query.from_user.full_name.replace('<', '&lt;').replace('>', '&gt;')
        u_user = query.from_user.username or "N/A"
        u_user = u_user.replace('<', '&lt;').replace('>', '&gt;')

        summary = (
            f"🧾 <b>Payment Summary</b>\n"
            f"Name: {u_name}\n"
            f"Username: @{u_user}\n"
            f"UID: <code>{uid}</code>\n"
            f"Method: {m_name} ({cat})\n"
            f"Number: <code>{pay_number}</code>\n"
            f"Package Info: {pkg}\n"
            f"Amount: {pay_amount:.2f}"
        )

        await state.update_data(sub_method=m_name, sub_amount=pay_amount, sub_summary=summary)

        builder = InlineKeyboardBuilder()
        builder.row(InlineKeyboardButton(text="✅ Send Proof", callback_data="sub_send_proof"))
        builder.row(InlineKeyboardButton(text="❌ Cancel", callback_data="sub_cancel"))

        await query.message.edit_text(summary, reply_markup=builder.as_markup(), parse_mode="HTML")
        await query.answer()
        
    except Exception as e:
        print(f"Error in cb_pm_meth: {e}")
        try: await query.answer("⚠️ একটি সমস্যা হয়েছে, আবার চেষ্টা করুন।", show_alert=True)
        except: pass

@router.callback_query(F.data == "sub_cancel")
async def cb_sub_cancel(query: CallbackQuery, state: FSMContext):
    await state.clear()
    try: await query.message.edit_text("❌ বাতিল করা হয়েছে।")
    except TelegramBadRequest: pass

@router.callback_query(F.data == "sub_send_proof")
async def cb_sub_send_proof(query: CallbackQuery, state: FSMContext):
    lang = db["users_data"].get(str(query.from_user.id), {}).get("lang", "BD")
    try: await query.message.edit_text(t("send_proof", lang))
    except TelegramBadRequest: pass
    await state.set_state(BotFSM.waiting_for_trx_id)

@router.message(StateFilter(BotFSM.waiting_for_trx_id))
async def process_trx_id(message: Message, state: FSMContext):
    if is_button_pressed(message.text): return await state.clear()
    await state.update_data(sub_trx=message.text)
    lang = db["users_data"].get(str(message.from_user.id), {}).get("lang", "BD")
    await message.answer(t("send_photo", lang))
    await state.set_state(BotFSM.waiting_for_sub_screenshot)

@router.message(StateFilter(BotFSM.waiting_for_sub_screenshot), F.photo)
async def process_sub_screenshot(message: Message, state: FSMContext):
    lang = db["users_data"].get(str(message.from_user.id), {}).get("lang", "BD")
    data = await state.get_data()
    
    sub_id = f"{message.from_user.id}_{int(datetime.now().timestamp())}"
    uid = str(message.from_user.id)
    
    u_name = message.from_user.full_name.replace('<', '&lt;').replace('>', '&gt;')
    u_user = message.from_user.username or 'N/A'
    u_user = u_user.replace('<', '&lt;').replace('>', '&gt;')
    
    req_summary = (
        f"🔔 <b>Sub Request Summary</b>\n"
        f"Name: {u_name}\n"
        f"Username: @{u_user}\n"
        f"UID: <code>{uid}</code>\n"
        f"Method: {data.get('sub_method')} ({data.get('sub_cat')})\n"
        f"Transaction ID: <code>{data.get('sub_trx')}</code>\n"
        f"Package Info: {data.get('sub_pkg')}\n"
        f"Amount: {data.get('sub_amount'):.2f}"
    )
    
    db["pending_subs"][sub_id] = {
        "uid": uid,
        "name": message.from_user.full_name,
        "username": message.from_user.username or "N/A",
        "method": f"{data.get('sub_method')} ({data.get('sub_cat')})",
        "trx": data.get("sub_trx"),
        "pkg": data.get("sub_pkg"),
        "amount": f"{data.get('sub_amount'):.2f}"
    }
    save_db()
    
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="✅ Accept", callback_data=f"sub_acc_{sub_id}"), 
                InlineKeyboardButton(text="❌ Reject", callback_data=f"sub_rej_{sub_id}"))
    
    for admin_id in db["admins"]:
        try: await bot.send_photo(admin_id, photo=message.photo[-1].file_id, caption=req_summary, reply_markup=builder.as_markup(), parse_mode="HTML")
        except Exception as e: print(f"Admin request fail: {e}")
        
    await message.answer(t("sub_sent", lang))
    await state.clear()

@router.callback_query(F.data.startswith("sub_acc_"))
async def admin_sub_accept(query: CallbackQuery):
    if query.from_user.id not in db["admins"]: return
    sub_id = query.data.replace("sub_acc_", "")
    if sub_id not in db["pending_subs"]: 
        try: return await query.message.edit_caption(caption="⚠️ Already processed.")
        except TelegramBadRequest: return
    
    info = db["pending_subs"].pop(sub_id)
    uid = info["uid"]
    
    curr_end = db["users_data"].get(uid, {}).get("sub_end", "")
    try: dt = datetime.strptime(curr_end, "%Y-%m-%d %H:%M:%S")
    except: dt = datetime.now()
    if dt < datetime.now(): dt = datetime.now()
    
    # প্যাকেজের নাম থেকে দিন বা মাস বের করার ডায়নামিক লজিক
    pkg_name = info["pkg"].lower()
    days_to_add = 30 # যদি প্যাকেজের নামে কোনো সময় উল্লেখ না থাকে, তবে ডিফল্ট ৩০ দিন

    # রেগুলার এক্সপ্রেশন ব্যবহার করে নামের ভেতর থেকে সংখ্যা এবং একক (day/month/hour) বের করা
    match = re.search(r'(\d+)\s*(day|month|hr|hour)', pkg_name)
    if match:
        amount = int(match.group(1))
        unit = match.group(2)
        if 'day' in unit:
            days_to_add = amount
        elif 'month' in unit:
            days_to_add = amount * 30
        elif 'hr' in unit or 'hour' in unit:
            days_to_add = amount / 24 # ঘণ্টার জন্য হিসাব

    new_end = dt + timedelta(days=days_to_add)
    
    if uid not in db["users_data"]: db["users_data"][uid] = {"balance":0, "today_otp":0, "total_otp":0, "name":"Unknown", "username":"N/A", "checker_on": False}
    db["users_data"][uid]["sub_end"] = new_end.strftime("%Y-%m-%d %H:%M:%S")
    
    info["admin"] = query.from_user.full_name
    db["approved_subs_history"][sub_id] = info
    save_db()
    
    new_text = f"Admin {query.from_user.full_name} Accepted User {info['name']}'s Subscription request: {info['pkg']}"
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="📋 Details", callback_data=f"sub_details_{sub_id}"))
    
    try: await query.message.edit_caption(caption=new_text, reply_markup=builder.as_markup())
    except TelegramBadRequest: pass
    
    try: await bot.send_message(uid, f"✅ আপনার সাবস্ক্রিপশন ({info['pkg']}) অ্যাকসেপ্ট করা হয়েছে!")
    except: pass

@router.callback_query(F.data.startswith("sub_rej_"))
async def admin_sub_reject(query: CallbackQuery):
    if query.from_user.id not in db["admins"]: return
    sub_id = query.data.replace("sub_rej_", "")
    if sub_id in db["pending_subs"]:
        info = db["pending_subs"].pop(sub_id)
        
        info["admin"] = query.from_user.full_name
        db["approved_subs_history"][sub_id] = info
        save_db()
        
        new_text = f"Admin {query.from_user.full_name} Rejected User {info['name']}'s Subscription request: {info['pkg']}"
        builder = InlineKeyboardBuilder()
        builder.row(InlineKeyboardButton(text="📋 Details", callback_data=f"sub_details_{sub_id}"))
        
        try: await query.message.edit_caption(caption=new_text, reply_markup=builder.as_markup())
        except TelegramBadRequest: pass
        
        try: await bot.send_message(info["uid"], "❌ আপনার সাবস্ক্রিপশন রিকোয়েস্ট রিজেক্ট করা হয়েছে।")
        except: pass

@router.callback_query(F.data.startswith("sub_details_"))
async def cb_sub_details(query: CallbackQuery):
    sub_id = query.data.replace("sub_details_", "")
    info = db.get("approved_subs_history", {}).get(sub_id)
    if not info: return await query.answer("Details not found.", show_alert=True)
    
    text = (
        f"Package Info: {info['pkg']}\n"
        f"Method: {info['method']}\n"
        f"Amount: {info['amount']}\n"
        f"Handled by: {info['admin']}\n"
        f"User UID: {info['uid']}\n"
        f"Name: {info['name']}\n"
        f"Username: @{info['username']}"
    )
    await query.answer(text, show_alert=True)

# ================= Admin Panel & Setup =================
@router.message(F.text == "👑 Admin")
async def admin_panel(message: Message, state: FSMContext):
    if message.from_user.id in db["admins"]:
        await state.set_state(MenuState.admin)
        lang = db["users_data"].get(str(message.from_user.id), {}).get("lang", "BD")
        await message.answer(t("admin_panel", lang), reply_markup=get_admin_menu())

@router.message(F.text.in_(["🟢 Delete ON", "🔴 Delete OFF"]), StateFilter(MenuState.admin))
async def toggle_delete_settings(message: Message, state: FSMContext):
    if "ON" in message.text: # Currently ON, turning OFF
        db["delete_settings"]["is_on"] = False
        save_db()
        await message.answer("✅ Delete ফিচার অফ করা হয়েছে।", reply_markup=get_admin_menu())
    else: # Currently OFF, turning ON
        await message.answer("কত সেকেন্ড পর পর ডিলিট করতে চান? (সংখ্যা লিখুন):")
        await state.set_state(BotFSM.waiting_for_delete_seconds)

@router.message(StateFilter(BotFSM.waiting_for_delete_seconds))
async def process_delete_seconds(message: Message, state: FSMContext):
    if is_button_pressed(message.text): return
    if not message.text.isdigit(): return await message.answer("সঠিক সেকেন্ড সংখ্যা দিন।")
    db["delete_settings"]["is_on"] = True
    db["delete_settings"]["seconds"] = int(message.text)
    save_db()
    await message.answer(f"✅ Delete ফিচার ON করা হয়েছে ({message.text} সেকেন্ড)।")
    await state.set_state(MenuState.admin)
    await message.answer("Admin Panel:", reply_markup=get_admin_menu())

@router.message(F.text == "🎧 Support ID", StateFilter(MenuState.admin))
async def admin_support_id(message: Message, state: FSMContext):
    await message.answer("Support এর জন্য টেক্সট বা লিংক দিন:")
    await state.set_state(BotFSM.waiting_for_support_text)

@router.message(StateFilter(BotFSM.waiting_for_support_text))
async def process_support_text(message: Message, state: FSMContext):
    if is_button_pressed(message.text): return
    db["support_text"] = message.text
    save_db()
    await message.answer("✅ Support Info আপডেট হয়েছে।")
    await state.set_state(MenuState.admin)

@router.message(F.text == "🔗 Support Link", StateFilter(MenuState.admin))
async def admin_support_link(message: Message, state: FSMContext):
    await message.answer("Support বাটনের জন্য চ্যানেলের লিংক দিন (যেমন: https://t.me/your_channel):")
    await state.set_state(BotFSM.waiting_for_support_link)

@router.message(StateFilter(BotFSM.waiting_for_support_link))
async def process_support_link(message: Message, state: FSMContext):
    if is_button_pressed(message.text): return
    if not message.text.startswith("http"): return await message.answer("সঠিক লিংক দিন (http/https সহ)।")
    db["support_link"] = message.text
    save_db()
    await message.answer("✅ Support Link আপডেট হয়েছে।")
    await state.set_state(MenuState.admin)

@router.message(F.text.in_(["🟢 Bot ON", "🔴 Bot OFF"]))
async def toggle_bot(message: Message):
    if message.from_user.id in db["admins"]:
        db["bot_state"]["is_on"] = not db["bot_state"]["is_on"]
        save_db()
        await message.answer(f"✅ Bot {'ON' if db['bot_state']['is_on'] else 'OFF'} করা হয়েছে।", reply_markup=get_admin_menu())

@router.message(F.text == "⚙️ Setup")
async def setup_menu(message: Message, state: FSMContext):
    if message.from_user.id in db["admins"]:
        await state.set_state(MenuState.setup)
        lang = db["users_data"].get(str(message.from_user.id), {}).get("lang", "BD")
        await message.answer(t("setup_menu", lang), reply_markup=get_setup_menu())

@router.message(F.text == "🔑 Login", StateFilter(MenuState.setup))
async def prompt_login(message: Message, state: FSMContext):
    await message.answer("Email এবং Password দিন:\nemail|password", parse_mode="Markdown")
    await state.set_state(BotFSM.waiting_for_login)

@router.message(StateFilter(BotFSM.waiting_for_login))
async def process_login(message: Message, state: FSMContext):
    if is_button_pressed(message.text): return
    if "|" not in message.text: return await message.answer("ভুল ফরম্যাট!\nemail|password")
    email, password = message.text.split("|", 1)
    loading_msg = await message.answer("লগিন করা হচ্ছে... ⏳")
    headers = get_login_headers()
    try:
        async with httpx.AsyncClient(http2=True) as client:
            resp = await client.post("https://stexsms.com/mapi/v1/mauth/login", json={"email": email.strip(), "password": password.strip()}, headers=headers, timeout=15.0)
            if resp.status_code == 200:
                db["login_data"] = resp.json()
                db["login_creds"] = {"email": email.strip(), "password": password.strip()}
                if "mauthtoken" in resp.cookies:
                    db["saved_token"] = resp.cookies.get("mauthtoken")
                save_db()
                await loading_msg.edit_text("✅ লগিন সফল!")
            else:
                await loading_msg.edit_text(f"❌ লগিন ফেইল! Status: {resp.status_code}")
    except Exception as e: await loading_msg.edit_text(f"❌ লগিন ফেইল! Error: {str(e)}")
    await state.set_state(MenuState.setup)


@router.message(F.text == "🔑 Acc Login", StateFilter(MenuState.setup))
async def prompt_acc_login(message: Message, state: FSMContext):
    await message.answer("AccHub এ লগিন করার জন্য Username এবং Password দিন:\nusername|password", parse_mode="Markdown")
    await state.set_state(BotFSM.waiting_for_acc_login)

@router.message(StateFilter(BotFSM.waiting_for_acc_login))
async def process_acc_login(message: Message, state: FSMContext):
    if is_button_pressed(message.text): return
    if "|" not in message.text: return await message.answer("ভুল ফরম্যাট!\nusername|password এভাবে দিন।")
    
    username, password = message.text.split("|", 1)
    loading_msg = await message.answer("AccHub এ লগিন করা হচ্ছে... ⏳")
    
    login_url = "https://sms.acchub.io/auth/login"
    login_payload = {"username": username.strip(), "password": password.strip()}
    headers = {"Content-Type": "application/json"}
    
    try:
        async with httpx.AsyncClient(http2=True) as client:
            resp = await client.post(login_url, json=login_payload, headers=headers, timeout=15.0)
            if resp.status_code in [200, 201]:
                data = resp.json()
                if "access_token" in data:
                    db["acchub_token"] = data["access_token"]
                    db["acchub_creds"] = {"username": username.strip(), "password": password.strip()}
                    save_db()
                    await loading_msg.edit_text("✅ AccHub লগিন সফল এবং টোকেন সেভ হয়েছে!")
                else:
                    await loading_msg.edit_text("❌ লগিন ফেইল! রেসপন্সে টোকেন পাওয়া যায়নি।")
            else:
                await loading_msg.edit_text(f"❌ লগিন ফেইল! Status: {resp.status_code}")
    except Exception as e: 
        await loading_msg.edit_text(f"❌ লগিন ফেইল! Error: {str(e)}")
        
    await state.set_state(MenuState.setup)


@router.message(F.text == "🗝️ Set Key", StateFilter(MenuState.setup))
async def prompt_api_key(message: Message, state: FSMContext):
    await message.answer("আপনার API Key দিন:")
    await state.set_state(BotFSM.waiting_for_api_key)

@router.message(StateFilter(BotFSM.waiting_for_api_key))
async def process_api_key(message: Message, state: FSMContext):
    if is_button_pressed(message.text): return
    db["api_key"] = message.text
    save_db()
    await message.answer("✅ API Key সেভ হয়েছে।")
    await state.set_state(MenuState.setup)

@router.message(F.text == "🔢 Set Limit", StateFilter(MenuState.setup))
async def prompt_set_limit(message: Message, state: FSMContext):
    await message.answer("ইউজার একসাথে সর্বোচ্চ কয়টি নাম্বার নিতে পারবে তা লিখুন:")
    await state.set_state(BotFSM.waiting_for_set_limit)

@router.message(StateFilter(BotFSM.waiting_for_set_limit))
async def process_set_limit(message: Message, state: FSMContext):
    if is_button_pressed(message.text): return
    if not message.text.isdigit(): return await message.answer("সংখ্যা দিন।")
    db["bot_state"]["number_limit"] = int(message.text)
    save_db()
    await message.answer(f"✅ Limit সেট করা হয়েছে: {message.text}")
    await state.set_state(MenuState.setup)

@router.message(F.text == "🚫 Ban-Unban")
async def ban_unban_start(message: Message, state: FSMContext):
    if message.from_user.id in db["admins"]:
        await message.answer("ব্যান/আনব্যান করতে User ID দিন:")
        await state.set_state(BotFSM.waiting_for_ban_id)

@router.message(StateFilter(BotFSM.waiting_for_ban_id))
async def process_ban_id(message: Message, state: FSMContext):
    if is_button_pressed(message.text) or not message.text.isdigit(): return
    uid = int(message.text)
    if uid in db["admins"]: return await message.answer("❌ এডমিনকে ব্যান করা যাবে না।")
    if uid in db["banned_users"]: db["banned_users"].remove(uid); await message.answer(f"✅ User {uid} আনব্যান।")
    else: db["banned_users"].add(uid); await message.answer(f"✅ User {uid} ব্যান।")
    save_db()
    await state.set_state(MenuState.admin)

@router.message(F.text == "👮 Admin Add-Remove")
async def admin_add_remove_start(message: Message, state: FSMContext):
    if message.from_user.id in db["admins"]:
        await message.answer("এডমিন এড/রিমুভ করতে User ID দিন:")
        await state.set_state(BotFSM.waiting_for_admin_id)

@router.message(StateFilter(BotFSM.waiting_for_admin_id))
async def process_admin_id(message: Message, state: FSMContext):
    if is_button_pressed(message.text) or not message.text.isdigit(): return
    uid = int(message.text)
    if uid == MAIN_ADMIN: return await message.answer("❌ প্রধান এডমিনকে রিমুভ করা সম্ভব নয়।")
    if uid in db["admins"]: db["admins"].remove(uid); await message.answer(f"✅ User {uid} রিমুভ।")
    else: db["admins"].add(uid); await message.answer(f"✅ User {uid} এডমিন।")
    save_db()
    await state.set_state(MenuState.admin)

# ================= Panel & Manual Data =================
@router.message(F.text == "🎛️ Panel")
async def panel_menu(message: Message, state: FSMContext):
    if message.from_user.id in db["admins"]:
        await state.set_state(MenuState.panel_menu)
        await message.answer("Panel Menu:", reply_markup=get_panel_menu())

@router.message(F.text == "➕ Add Country", StateFilter(MenuState.panel_menu))
async def panel_add_country(message: Message):
    if not db["services"]: return await message.answer("প্রথমে Service এড করুন।")
    builder = InlineKeyboardBuilder()
    for srv in db["services"]: builder.row(InlineKeyboardButton(text=srv, callback_data=f"pnl_add_c_{srv}"))
    await message.answer("কোন সার্ভিসে ম্যানুয়াল কান্ট্রি এড করবেন?", reply_markup=builder.as_markup())

@router.callback_query(F.data.startswith("pnl_add_c_"))
async def cb_pnl_add_country(query: CallbackQuery, state: FSMContext):
    srv = query.data.replace("pnl_add_c_", "")
    await state.update_data(pnl_srv=srv)
    try: await query.message.edit_text(f"✅ {srv} সিলেক্টেড।\nকান্ট্রি কোড দিন (যেমন: 880, 91):")
    except TelegramBadRequest: pass
    await state.set_state(BotFSM.waiting_for_manual_country_code)

@router.message(StateFilter(BotFSM.waiting_for_manual_country_code))
async def process_pnl_country_code(message: Message, state: FSMContext):
    if is_button_pressed(message.text): return
    code = message.text.replace("+", "")
    iso_code = DIAL_TO_ISO.get(code, "UN")
    c_name = pycountry.countries.get(alpha_2=iso_code).name if iso_code != "UN" else f"+{code}"
    flag = get_flag_emoji(iso_code)
    
    srv = (await state.get_data()).get("pnl_srv")
    if srv not in db["manual_countries"]: db["manual_countries"][srv] = []
    
    new_country = {"code": code, "iso": iso_code, "name": c_name, "flag": flag}
    db["manual_countries"][srv].append(new_country)
    save_db()
    
    await message.answer(f"✅ {flag} {c_name} 2 (+{code}) {srv}-এ ম্যানুয়ালি এড করা হয়েছে।")
    await state.set_state(MenuState.panel_menu)

@router.message(F.text == "➖ Remove Country", StateFilter(MenuState.panel_menu))
async def panel_remove_country(message: Message):
    builder = InlineKeyboardBuilder()
    for srv in db["services"]: builder.row(InlineKeyboardButton(text=srv, callback_data=f"pnl_rm_c_srv_{srv}"))
    await message.answer("কোন সার্ভিসের ম্যানুয়াল কান্ট্রি রিমুভ করবেন?", reply_markup=builder.as_markup())

@router.callback_query(F.data.startswith("pnl_rm_c_srv_"))
async def cb_pnl_rm_country_srv(query: CallbackQuery):
    srv = query.data.replace("pnl_rm_c_srv_", "")
    countries = db.get("manual_countries", {}).get(srv, [])
    if not countries: 
        try: return await query.message.edit_text("এই সার্ভিসে ম্যানুয়াল কান্ট্রি নেই।")
        except TelegramBadRequest: return
    builder = InlineKeyboardBuilder()
    for i, c in enumerate(countries): 
        builder.row(InlineKeyboardButton(text=f"{c['flag']} {c['name']} 2", callback_data=f"pnl_rm_cid_{srv}_{c['iso']}"))
    try: await query.message.edit_text("ডিলিট করতে সিলেক্ট করুন:", reply_markup=builder.as_markup())
    except TelegramBadRequest: pass

@router.callback_query(F.data.startswith("pnl_rm_cid_"))
async def cb_pnl_rm_country_idx(query: CallbackQuery):
    _, _, _, srv, iso = query.data.split("_", 4)
    try:
        countries = db["manual_countries"].get(srv, [])
        db["manual_countries"][srv] = [c for c in countries if c["iso"] != iso]
        save_db()
        await query.message.edit_text(f"✅ ম্যানুয়াল কান্ট্রি মুছে ফেলা হয়েছে।")
    except TelegramBadRequest: pass
    except Exception: pass

@router.message(F.text == "➕ Add Number", StateFilter(MenuState.panel_menu))
async def panel_add_number(message: Message):
    builder = InlineKeyboardBuilder()
    for srv in db["services"]: builder.row(InlineKeyboardButton(text=srv, callback_data=f"pnl_addn_srv_{srv}"))
    if not builder.as_markup().inline_keyboard: return await message.answer("প্রথমে Service এড করুন।")
    await message.answer("কোন সার্ভিসে নাম্বার এড করবেন?", reply_markup=builder.as_markup())

@router.callback_query(F.data.startswith("pnl_addn_srv_"))
async def cb_pnl_addn_srv(query: CallbackQuery, state: FSMContext):
    srv = query.data.replace("pnl_addn_srv_", "")
    await state.update_data(pnl_n_srv=srv)
    countries = db.get("manual_countries", {}).get(srv, [])
    if not countries: 
        try: return await query.message.edit_text("প্রথমে ম্যানুয়াল কান্ট্রি এড করুন।")
        except TelegramBadRequest: return
        
    builder = InlineKeyboardBuilder()
    for c in countries: 
        builder.row(InlineKeyboardButton(text=f"{c['flag']} {c['name']} 2", callback_data=f"pnl_addn_cc_{c['iso']}"))
    
    try: await query.message.edit_text("ম্যানুয়াল কান্ট্রি সিলেক্ট করুন:", reply_markup=builder.as_markup())
    except TelegramBadRequest: pass

@router.callback_query(F.data.startswith("pnl_addn_cc_"))
async def cb_pnl_addn_cc(query: CallbackQuery, state: FSMContext):
    iso = query.data.replace("pnl_addn_cc_", "")
    await state.update_data(pnl_n_iso=iso)
    try: await query.message.edit_text("নাম্বারগুলো লিখে পাঠান অথবা .txt ফাইল আপলোড করুন:")
    except TelegramBadRequest: pass
    await state.set_state(BotFSM.waiting_for_manual_numbers)

@router.message(StateFilter(BotFSM.waiting_for_manual_numbers))
async def process_manual_numbers(message: Message, state: FSMContext):
    if message.text and is_button_pressed(message.text): return
    data = await state.get_data()
    srv = data.get("pnl_n_srv")
    iso = data.get("pnl_n_iso")
    
    raw_text = ""
    if message.document:
        try:
            file_info = await bot.get_file(message.document.file_id)
            file_path = file_info.file_path
            file = await bot.download_file(file_path)
            raw_text = file.read().decode('utf-8')
        except Exception as e:
            return await message.answer(f"ফাইল পড়তে সমস্যা হয়েছে: {e}")
    elif message.text:
        raw_text = message.text
        
    numbers = [n.strip() for n in raw_text.split() if n.strip().isdigit()]
    if not numbers: return await message.answer("কোনো ভ্যালিড নাম্বার পাওয়া যায়নি।")
    
    if srv not in db["manual_numbers"]: db["manual_numbers"][srv] = {}
    if iso not in db["manual_numbers"][srv]: db["manual_numbers"][srv][iso] = []
    
    db["manual_numbers"][srv][iso].extend(numbers)
    save_db()
    
    await message.answer(f"✅ সফলভাবে {len(numbers)} টি নাম্বার এড করা হয়েছে।")
    await state.set_state(MenuState.panel_menu)

# ================= Groups, Channels, Service, Country =================
@router.message(F.text == "🛒 Service")
async def service_menu(message: Message, state: FSMContext):
    if message.from_user.id in db["admins"]:
        await state.set_state(MenuState.service)
        lang = db["users_data"].get(str(message.from_user.id), {}).get("lang", "BD")
        await message.answer(t("service_menu", lang), reply_markup=get_add_remove_menu())

@router.message(F.text == "➕ Add", StateFilter(MenuState.service))
async def add_service(message: Message, state: FSMContext):
    await message.answer("নতুন সার্ভিসের নাম দিন:")
    await state.set_state(BotFSM.waiting_for_service_name)

@router.message(StateFilter(BotFSM.waiting_for_service_name))
async def process_service(message: Message, state: FSMContext):
    if is_button_pressed(message.text): return
    if message.text not in db["services"]: db["services"].append(message.text); save_db()
    await message.answer(f"✅ Service '{message.text}' এড করা হয়েছে।")
    await state.set_state(MenuState.service)

@router.message(F.text == "➖ Remove", StateFilter(MenuState.service))
async def remove_service(message: Message):
    if not db["services"]: return await message.answer("সার্ভিস নেই।")
    builder = InlineKeyboardBuilder()
    for srv in db["services"]: builder.row(InlineKeyboardButton(text=srv, callback_data=f"rm_srv_{srv}"))
    await message.answer("ডিলিট করতে ক্লিক করুন:", reply_markup=builder.as_markup())

@router.callback_query(F.data.startswith("rm_srv_"))
async def cb_remove_service(query: CallbackQuery):
    srv = query.data.replace("rm_srv_", "")
    if srv in db["services"]: db["services"].remove(srv); save_db()
    try: await query.message.edit_text(f"✅ '{srv}' মুছে ফেলা হয়েছে।")
    except TelegramBadRequest: pass

@router.message(F.text == "🌍 Country")
async def country_menu(message: Message, state: FSMContext):
    if message.from_user.id in db["admins"]:
        await state.set_state(MenuState.country)
        lang = db["users_data"].get(str(message.from_user.id), {}).get("lang", "BD")
        await message.answer(t("country_menu", lang), reply_markup=get_country_menu())

@router.message(F.text == "➕ Add", StateFilter(MenuState.country))
async def add_country_start(message: Message):
    if not db["services"]: return await message.answer("প্রথমে Service এড করুন।")
    builder = InlineKeyboardBuilder()
    for srv in db["services"]: builder.row(InlineKeyboardButton(text=srv, callback_data=f"cc_srv_{srv}"))
    await message.answer("কোন সার্ভিসে কান্ট্রি এড করবেন?", reply_markup=builder.as_markup())

@router.callback_query(F.data.startswith("cc_srv_"))
async def cb_select_srv_for_country(query: CallbackQuery, state: FSMContext):
    srv = query.data.replace("cc_srv_", "")
    await state.update_data(sel_srv=srv)
    try: await query.message.edit_text(f"✅ {srv} সিলেক্টেড।\nকান্ট্রি কোড দিন (যেমন: 880, 91):")
    except TelegramBadRequest: pass
    await state.set_state(BotFSM.waiting_for_country_code)

@router.message(StateFilter(BotFSM.waiting_for_country_code))
async def process_country_code(message: Message, state: FSMContext):
    if is_button_pressed(message.text): return
    code = message.text.replace("+", "")
    iso_code = DIAL_TO_ISO.get(code, "UN")
    c_name, flag = (pycountry.countries.get(alpha_2=iso_code).name if iso_code != "UN" else f"+{code}"), get_flag_emoji(iso_code)
    srv = (await state.get_data()).get("sel_srv")
    if srv not in db["countries"]: db["countries"][srv] = []
    
    new_country = {"code": code, "iso": iso_code, "name": c_name, "flag": flag, "ranges": []}
    db["countries"][srv].append(new_country)
    save_db()
    
    await message.answer(f"✅ {flag} {c_name} (+{code}) {srv}-এ এড করা হয়েছে।")
    await state.set_state(MenuState.country)

@router.message(F.text == "➕ Add Range", StateFilter(MenuState.country))
async def cntry_add_range_srv(message: Message, state: FSMContext):
    builder = InlineKeyboardBuilder()
    for srv in db["services"]: builder.row(InlineKeyboardButton(text=srv, callback_data=f"rngadd_srv_{srv}"))
    if not builder.as_markup().inline_keyboard: return await message.answer("আগে Service Add করুন!")
    await message.answer("সার্ভিস সিলেক্ট করুন:", reply_markup=builder.as_markup())

@router.callback_query(F.data.startswith("rngadd_srv_"))
async def cntry_add_range_cntry(query: CallbackQuery, state: FSMContext):
    srv = query.data.replace("rngadd_srv_", "")
    countries = db.get("countries", {}).get(srv, [])
    if not countries: return await query.answer("এই সার্ভিসে কোনো দেশ নেই!", show_alert=True)
    builder = InlineKeyboardBuilder()
    for c in countries: builder.row(InlineKeyboardButton(text=f"{c['flag']} {c['name']} (+{c['code']})", callback_data=f"rngadd_cnt_{srv}_{c['code']}"))
    await query.message.edit_text("দেশ সিলেক্ট করুন:", reply_markup=builder.as_markup())

@router.callback_query(F.data.startswith("rngadd_cnt_"))
async def cntry_add_range_input(query: CallbackQuery, state: FSMContext):
    _, _, srv, code = query.data.split("_", 3)
    await state.update_data(rng_srv=srv, rng_code=code)
    await query.message.edit_text(f"সার্ভিস: {srv} |\nকান্ট্রি: +{code}\nনতুন রেঞ্জ দিন (যেমন: 880182XXX):")
    await state.set_state(BotFSM.waiting_for_manual_range)

@router.message(StateFilter(BotFSM.waiting_for_manual_range))
async def cntry_save_manual_range(message: Message, state: FSMContext):
    data = await state.get_data()
    srv = data.get("rng_srv")
    code = data.get("rng_code")
    new_range = message.text.strip().upper()
    if "XXX" not in new_range: new_range += "XXX"
    
    countries = db.get("countries", {}).get(srv, [])
    for c in countries:
        if c["code"] == code:
            if "ranges" not in c: c["ranges"] = []
            c["ranges"].insert(0, new_range)
            if len(c["ranges"]) > 5:
                c["ranges"] = c["ranges"][:5]
            break
            
    save_db()
    await message.answer(f"✅ রেঞ্জ {new_range} সফলভাবে যুক্ত করা হয়েছে!")
    await state.set_state(MenuState.country)

@router.message(F.text == "➖ Remove", StateFilter(MenuState.country))
async def remove_country_start(message: Message):
    builder = InlineKeyboardBuilder()
    for srv in db["services"]: builder.row(InlineKeyboardButton(text=srv, callback_data=f"rm_c_srv_{srv}"))
    await message.answer("কোন সার্ভিসের কান্ট্রি রিমুভ করবেন?", reply_markup=builder.as_markup())

@router.callback_query(F.data.startswith("rm_c_srv_"))
async def cb_rm_country_srv(query: CallbackQuery):
    srv = query.data.replace("rm_c_srv_", "")
    countries = db["countries"].get(srv, [])
    if not countries: 
        try: return await query.message.edit_text("এই সার্ভিসে কান্ট্রি নেই।")
        except TelegramBadRequest: return
    builder = InlineKeyboardBuilder()
    for i, c in enumerate(countries): builder.row(InlineKeyboardButton(text=f"{c['flag']} {c['name']}", callback_data=f"rm_cid_{srv}_{c['iso']}"))
    try: await query.message.edit_text("ডিলিট করতে সিলেক্ট করুন:", reply_markup=builder.as_markup())
    except TelegramBadRequest: pass

@router.callback_query(F.data.startswith("rm_cid_"))
async def cb_rm_country_idx(query: CallbackQuery):
    _, _, srv, iso = query.data.split("_", 3)
    try:
        countries = db["countries"].get(srv, [])
        db["countries"][srv] = [c for c in countries if c["iso"] != iso]
        save_db()
        await query.message.edit_text(f"✅ কান্ট্রি মুছে ফেলা হয়েছে।")
    except TelegramBadRequest: pass
    except Exception: pass

@router.message(F.text == "📢 Channels")
async def channels_menu(message: Message, state: FSMContext):
    if message.from_user.id in db["admins"]:
        await state.set_state(MenuState.channels)
        lang = db["users_data"].get(str(message.from_user.id), {}).get("lang", "BD")
        await message.answer(t("channels_menu", lang), reply_markup=get_add_remove_menu())

@router.message(F.text == "➕ Add", StateFilter(MenuState.channels))
async def add_channel(message: Message, state: FSMContext):
    await message.answer("Channel আইডি দিন (যেমন: -10012345 অথবা @channel_username):")
    await state.set_state(BotFSM.waiting_for_channel_id)

@router.message(StateFilter(BotFSM.waiting_for_channel_id))
async def process_channel_id(message: Message, state: FSMContext):
    if is_button_pressed(message.text): return
    try:
        chat = await bot.get_chat(message.text)
        db["channels"].append({"id": message.text, "name": chat.title})
        save_db()
        await message.answer(f"✅ '{chat.title}' Force Join লিস্টে এড হয়েছে।")
    except Exception as e: await message.answer(f"❌ আইডি ভুল অথবা বট চ্যানেলের এডমিন নয়।")
    await state.set_state(MenuState.channels)

@router.message(F.text == "➖ Remove", StateFilter(MenuState.channels))
async def remove_channel_start(message: Message):
    if not db["channels"]: return await message.answer("কোনো চ্যানেল নেই।")
    builder = InlineKeyboardBuilder()
    for i, ch in enumerate(db["channels"]): builder.row(InlineKeyboardButton(text=ch["name"], callback_data=f"rm_ch_{i}"))
    await message.answer("ক্লিক করে রিমুভ করুন:", reply_markup=builder.as_markup())

@router.callback_query(F.data.startswith("rm_ch_"))
async def cb_remove_channel(query: CallbackQuery):
    idx = int(query.data.replace("rm_ch_", ""))
    try:
        name = db["channels"][idx]["name"]
        del db["channels"][idx]
        save_db()
        await query.message.edit_text(f"✅ '{name}' রিমুভ করা হয়েছে।")
    except TelegramBadRequest: pass
    except Exception: pass

@router.message(F.text == "👥 Group")
async def group_menu(message: Message, state: FSMContext):
    if message.from_user.id in db["admins"]:
        await state.set_state(MenuState.group)
        lang = db["users_data"].get(str(message.from_user.id), {}).get("lang", "BD")
        await message.answer(t("group_menu", lang), reply_markup=get_add_remove_menu())

@router.message(F.text == "➕ Add", StateFilter(MenuState.group))
async def add_group(message: Message, state: FSMContext):
    await message.answer("Group আইডি দিন (-100...):")
    await state.set_state(BotFSM.waiting_for_group_id)

@router.message(StateFilter(BotFSM.waiting_for_group_id))
async def process_group_id(message: Message, state: FSMContext):
    if is_button_pressed(message.text): return
    try:
        chat = await bot.get_chat(message.text)
        db["otp_groups"].append({"id": message.text, "name": chat.title})
        save_db()
        await message.answer(f"✅ '{chat.title}' এড হয়েছে।")
    except: await message.answer("❌ আইডি ভুল অথবা বট গ্রুপের এডমিন নয়।")
    await state.set_state(MenuState.group)

@router.message(F.text == "➖ Remove", StateFilter(MenuState.group))
async def remove_group_start(message: Message):
    if not db["otp_groups"]: return await message.answer("কোনো গ্রুপ নেই।")
    builder = InlineKeyboardBuilder()
    for i, grp in enumerate(db["otp_groups"]): builder.row(InlineKeyboardButton(text=grp["name"], callback_data=f"rm_grp_{i}"))
    await message.answer("ক্লিক করে রিমুভ করুন:", reply_markup=builder.as_markup())

@router.callback_query(F.data.startswith("rm_grp_"))
async def cb_remove_group(query: CallbackQuery):
    idx = int(query.data.replace("rm_grp_", ""))
    try:
        name = db["otp_groups"][idx]["name"]
        del db["otp_groups"][idx]
        save_db()
        await query.message.edit_text(f"✅ '{name}' রিমুভ করা হয়েছে।")
    except TelegramBadRequest: pass
    except Exception: pass

# ================= Broadcast =================
@router.message(F.text == "📡 Broadcast")
async def broadcast_menu(message: Message, state: FSMContext):
    if message.from_user.id in db["admins"]:
        await state.set_state(MenuState.broadcast)
        lang = db["users_data"].get(str(message.from_user.id), {}).get("lang", "BD")
        await message.answer(t("broadcast_menu", lang), reply_markup=get_broadcast_menu())

@router.message(F.text == "✉️ Message", StateFilter(MenuState.broadcast))
async def broadcast_msg_prompt(message: Message, state: FSMContext):
    await message.answer("সব ইউজারকে যে মেসেজ পাঠাতে চান তা লিখুন:")
    await state.set_state(BotFSM.waiting_for_broadcast_msg)

@router.message(StateFilter(BotFSM.waiting_for_broadcast_msg))
async def process_broadcast_msg(message: Message, state: FSMContext):
    if is_button_pressed(message.text): return
    success = 0
    for uid in db["users"]:
        try:
            await bot.send_message(uid, message.text)
            success += 1
        except: pass
    await message.answer(f"✅ ব্রডকাস্ট সম্পন্ন!\n{success} জন মেসেজ পেয়েছে।")
    await state.set_state(MenuState.broadcast)

@router.message(F.text == "📝 Set SMS", StateFilter(MenuState.broadcast))
async def set_sms_prompt(message: Message, state: FSMContext):
    await message.answer("Auto SMS এর জন্য টেক্সট লিখুন:")
    await state.set_state(BotFSM.waiting_for_set_sms)

@router.message(StateFilter(BotFSM.waiting_for_set_sms))
async def process_set_sms(message: Message, state: FSMContext):
    if is_button_pressed(message.text): return
    db["broadcast_msg"] = message.text
    save_db()
    await message.answer("✅ Auto SMS সেট করা হয়েছে।")
    await state.set_state(MenuState.broadcast)

@router.message(F.text == "🤖 Auto SMS", StateFilter(MenuState.broadcast))
async def send_auto_sms(message: Message):
    success = 0
    for uid in db["users"]:
        try:
            await bot.send_message(uid, db["broadcast_msg"])
            success += 1
        except: pass
    await message.answer(f"✅ Auto SMS ব্রডকাস্ট সম্পন্ন! {success} জন পেয়েছে।")

# ================= Manage Subscription & Payments =================
@router.message(F.text == "💳 Manage Subscription")
async def subscription_menu(message: Message, state: FSMContext):
    if message.from_user.id in db["admins"]:
        await state.set_state(MenuState.manage_sub)
        lang = db["users_data"].get(str(message.from_user.id), {}).get("lang", "BD")
        await message.answer(t("manage_sub_menu", lang), reply_markup=get_subscription_menu())

@router.message(F.text.in_(["🟢 Sub ON", "🔴 Sub OFF", "🟢 Sub Free ON", "🔴 Sub Free OFF"]), StateFilter(MenuState.manage_sub))
async def toggle_sub_settings(message: Message):
    if "Free" in message.text: db["bot_state"]["sub_free_on"] = not db["bot_state"]["sub_free_on"]
    else: db["bot_state"]["sub_on"] = not db["bot_state"]["sub_on"]
    save_db()
    await message.answer("✅ আপডেট করা হয়েছে।", reply_markup=get_subscription_menu())

@router.message(F.text == "🏷️ Subscription Name", StateFilter(MenuState.manage_sub))
async def sub_name_menu(message: Message, state: FSMContext):
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="➕ Add", callback_data="sub_opt_add"),
                InlineKeyboardButton(text="➖ Remove", callback_data="sub_opt_remove"))
    await message.answer("Subscription Name অপশন সিলেক্ট করুন:", reply_markup=builder.as_markup())

@router.callback_query(F.data == "sub_opt_add")
async def cb_sub_opt_add(query: CallbackQuery, state: FSMContext):
    try: await query.message.edit_text("Subscription Name লিখুন:")
    except TelegramBadRequest: pass
    await state.set_state(BotFSM.waiting_for_sub_name)

@router.callback_query(F.data == "sub_opt_remove")
async def cb_sub_opt_remove(query: CallbackQuery):
    if not db.get("subscriptions"):
        try: return await query.message.edit_text("কোনো সাবস্ক্রিপশন নেই।")
        except TelegramBadRequest: return
    builder = InlineKeyboardBuilder()
    for s_name in db["subscriptions"].keys():
        builder.row(InlineKeyboardButton(text=f"❌ {s_name}", callback_data=f"rm_sub_name_{s_name}"))
    try: await query.message.edit_text("ডিলিট করতে সিলেক্ট করুন:", reply_markup=builder.as_markup())
    except TelegramBadRequest: pass

@router.callback_query(F.data.startswith("rm_sub_name_"))
async def cb_rm_sub_name(query: CallbackQuery):
    s_name = query.data.replace("rm_sub_name_", "")
    if s_name in db.get("subscriptions", {}):
        del db["subscriptions"][s_name]
        save_db()
        try: await query.message.edit_text(f"✅ '{s_name}' মুছে ফেলা হয়েছে।")
        except TelegramBadRequest: pass

@router.message(StateFilter(BotFSM.waiting_for_sub_name))
async def process_sub_name(message: Message, state: FSMContext):
    if is_button_pressed(message.text): return
    db["subscriptions"][message.text] = {"rate": 0}
    save_db()
    await message.answer(f"✅ '{message.text}' তৈরি হয়েছে。\nSet Rate থেকে রেট বসান।")
    await state.set_state(MenuState.manage_sub)

@router.message(F.text == "💲 Set Rate", StateFilter(MenuState.manage_sub))
async def set_rate_start(message: Message, state: FSMContext):
    if not db["subscriptions"]: return await message.answer("আগে Subscription Name এড করুন।")
    builder = InlineKeyboardBuilder()
    for s_name in db["subscriptions"].keys(): builder.row(InlineKeyboardButton(text=s_name, callback_data=f"setrate_{s_name}"))
    await message.answer("প্যাকেজ সিলেক্ট করুন:", reply_markup=builder.as_markup())

@router.callback_query(F.data.startswith("setrate_"))
async def cb_set_rate(query: CallbackQuery, state: FSMContext):
    s_name = query.data.replace("setrate_", "")
    await state.update_data(sel_sub=s_name)
    try: await query.message.edit_text(f"✅ {s_name} এর জন্য রেট দিন (BDT):")
    except TelegramBadRequest: pass
    await state.set_state(BotFSM.waiting_for_sub_rate_amount)

@router.message(StateFilter(BotFSM.waiting_for_sub_rate_amount))
async def process_rate(message: Message, state: FSMContext):
    if is_button_pressed(message.text): return
    try: amt = float(message.text)
    except: return await message.answer("সঠিক সংখ্যা দিন।")
    s_name = (await state.get_data()).get("sel_sub")
    db["subscriptions"][s_name]["rate"] = amt
    save_db()
    await message.answer(f"✅ {s_name} রেট {amt} BDT সেট।")
    await state.set_state(MenuState.manage_sub)

@router.message(F.text == "💱 Exchange", StateFilter(MenuState.manage_sub))
async def exchange_menu(message: Message):
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="BD > IND", callback_data="exch_IND"), InlineKeyboardButton(text="BD > Crypto", callback_data="exch_Crypto"))
    await message.answer("Exchange Rate সেট করুন:", reply_markup=builder.as_markup())

@router.callback_query(F.data.startswith("exch_"))
async def cb_exchange(query: CallbackQuery, state: FSMContext):
    cat = query.data.split("_")[1]
    await state.update_data(exch_cat=cat)
    try: await query.message.edit_text(f"১ {cat} ইউনিট সমান কত BDT?")
    except TelegramBadRequest: pass
    await state.set_state(BotFSM.waiting_for_exch_rate)

@router.message(StateFilter(BotFSM.waiting_for_exch_rate))
async def process_exch_rate(message: Message, state: FSMContext):
    if is_button_pressed(message.text): return
    try: amt = float(message.text)
    except: return await message.answer("সংখ্যা দিন।")
    db["exchange_rates"][(await state.get_data()).get("exch_cat")] = amt
    save_db()
    await message.answer(f"✅ Exchange rate সেট হয়েছে।")
    await state.set_state(MenuState.manage_sub)

@router.message(F.text == "💳 Payment Method", StateFilter(MenuState.manage_sub))
async def payment_method_menu(message: Message, state: FSMContext):
    await state.set_state(MenuState.pay_method_menu)
    lang = db["users_data"].get(str(message.from_user.id), {}).get("lang", "BD")
    await message.answer(t("pay_method_menu", lang), reply_markup=get_pay_method_menu())

@router.message(F.text == "➕ Add", StateFilter(MenuState.pay_method_menu))
async def pm_add(message: Message):
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="BD", callback_data="addpmc_BD"), InlineKeyboardButton(text="IND", callback_data="addpmc_IND"), InlineKeyboardButton(text="Crypto", callback_data="addpmc_Crypto"))
    await message.answer("Category সিলেক্ট করুন:", reply_markup=builder.as_markup())

@router.callback_query(F.data.startswith("addpmc_"))
async def cb_addpmc(query: CallbackQuery, state: FSMContext):
    cat = query.data.split("_")[1]
    await state.update_data(pm_cat=cat)
    try: await query.message.edit_text(f"{cat} সিলেক্টেড。\nমেথডের নাম দিন (যেমন: bKash):")
    except TelegramBadRequest: pass
    await state.set_state(BotFSM.waiting_for_pay_method_name)

@router.message(StateFilter(BotFSM.waiting_for_pay_method_name))
async def process_pm_name(message: Message, state: FSMContext):
    if is_button_pressed(message.text): return
    cat = (await state.get_data()).get("pm_cat")
    if not cat: return await message.answer("❌ এরর। আবার চেষ্টা করুন।")
    if not isinstance(db["payment_methods"].get(cat), dict): db["payment_methods"][cat] = {} 
    
    db["payment_methods"][cat][message.text] = "Not Set"
    save_db()
    await message.answer(f"✅ {message.text} এড হয়েছে। 'Pay Number' সেট করুন।")
    await state.set_state(MenuState.pay_method_menu)

@router.message(F.text == "💳 Pay Number", StateFilter(MenuState.pay_method_menu))
async def pm_number(message: Message):
    builder = InlineKeyboardBuilder()
    for cat, methods in db["payment_methods"].items():
        for m_name in methods.keys(): builder.row(InlineKeyboardButton(text=f"{cat}: {m_name}", callback_data=f"setpmn_{cat}_{m_name}"))
    if not builder.as_markup().inline_keyboard: return await message.answer("আগে মেথড এড করুন।")
    await message.answer("কোন মেথডের নাম্বার সেট করবেন?", reply_markup=builder.as_markup())

@router.callback_query(F.data.startswith("setpmn_"))
async def cb_setpmn(query: CallbackQuery, state: FSMContext):
    _, cat, m_name = query.data.split("_", 2)
    await state.update_data(pm_cat=cat, m_name=m_name)
    try: await query.message.edit_text(f"✅ {m_name} এর জন্য নাম্বার দিন:")
    except TelegramBadRequest: pass
    await state.set_state(BotFSM.waiting_for_pay_number)

@router.message(StateFilter(BotFSM.waiting_for_pay_number))
async def process_pm_number(message: Message, state: FSMContext):
    if is_button_pressed(message.text): return
    data = await state.get_data()
    db["payment_methods"][data["pm_cat"]][data["m_name"]] = message.text
    save_db()
    await message.answer(f"✅ নাম্বার সেভ হয়েছে।")
    await state.set_state(MenuState.pay_method_menu)

@router.message(F.text == "➖ Remove", StateFilter(MenuState.pay_method_menu))
async def pm_remove(message: Message):
    builder = InlineKeyboardBuilder()
    for cat, methods in db["payment_methods"].items():
        for m_name in methods.keys(): builder.row(InlineKeyboardButton(text=f"❌ {cat}: {m_name}", callback_data=f"rmpmn_{cat}_{m_name}"))
    await message.answer("যেটা রিমুভ করবেন সিলেক্ট করুন:", reply_markup=builder.as_markup())

@router.callback_query(F.data.startswith("rmpmn_"))
async def cb_rmpmn(query: CallbackQuery):
    _, cat, m_name = query.data.split("_", 2)
    try: 
        del db["payment_methods"][cat][m_name]
        save_db()
        await query.message.edit_text("✅ মুছে ফেলা হয়েছে।")
    except TelegramBadRequest: pass
    except Exception: pass

@router.message(F.text == "➕ Add Sub", StateFilter(MenuState.manage_sub))
async def add_sub_start(message: Message, state: FSMContext):
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="Hours", callback_data="addsub_type_hours"),
                InlineKeyboardButton(text="Days", callback_data="addsub_type_days"))
    await message.answer("কীভাবে সাবস্ক্রিপশন এড করতে চান?", reply_markup=builder.as_markup())
    await state.set_state(BotFSM.waiting_for_add_sub_time_type)

@router.callback_query(F.data.startswith("addsub_type_"), StateFilter(BotFSM.waiting_for_add_sub_time_type))
async def cb_addsub_type(query: CallbackQuery, state: FSMContext):
    t_type = query.data.replace("addsub_type_", "")
    await state.update_data(add_sub_type=t_type)
    try: await query.message.edit_text(f"User ID এবং {t_type.capitalize()} দিন (যেমন: `1234567 10`):", parse_mode="Markdown")
    except TelegramBadRequest: pass
    await state.set_state(BotFSM.waiting_for_add_sub_val)

@router.message(StateFilter(BotFSM.waiting_for_add_sub_val))
async def process_add_sub_manual(message: Message, state: FSMContext):
    if is_button_pressed(message.text): return
    try:
        uid, value = message.text.split()
        uid, value = str(uid), int(value)
        t_type = (await state.get_data()).get("add_sub_type", "hours")
        
        curr_end = db["users_data"].get(uid, {}).get("sub_end", "")
        try: dt = datetime.strptime(curr_end, "%Y-%m-%d %H:%M:%S")
        except: dt = datetime.now()
        if dt < datetime.now(): dt = datetime.now()
        
        if uid not in db["users_data"]: db["users_data"][uid] = {"balance":0, "today_otp":0, "total_otp":0, "name":"Unknown", "username":"N/A", "checker_on": False}
        
        if t_type == "days": dt = dt + timedelta(days=value)
        else: dt = dt + timedelta(hours=value)
            
        db["users_data"][uid]["sub_end"] = dt.strftime("%Y-%m-%d %H:%M:%S")
        save_db()
        await message.answer(f"✅ User {uid} কে {value} {t_type} সাবস্ক্রিপশন দেওয়া হলো।")
    except: await message.answer("ভুল ফরম্যাট।")
    await state.set_state(MenuState.manage_sub)

@router.message(F.text == "➖ Remove Sub", StateFilter(MenuState.manage_sub))
async def rm_sub_start(message: Message, state: FSMContext):
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="Hours", callback_data="rmsub_type_hours"),
                InlineKeyboardButton(text="Days", callback_data="rmsub_type_days"))
    await message.answer("কীভাবে সাবস্ক্রিপশন রিমুভ করতে চান?", reply_markup=builder.as_markup())
    await state.set_state(BotFSM.waiting_for_rm_sub_time_type)

@router.callback_query(F.data.startswith("rmsub_type_"), StateFilter(BotFSM.waiting_for_rm_sub_time_type))
async def cb_rmsub_type(query: CallbackQuery, state: FSMContext):
    t_type = query.data.replace("rmsub_type_", "")
    await state.update_data(rm_sub_type=t_type)
    try: await query.message.edit_text(f"User ID এবং {t_type.capitalize()} দিন (যেমন: `1234567 10`):", parse_mode="Markdown")
    except TelegramBadRequest: pass
    await state.set_state(BotFSM.waiting_for_rm_sub_val)

@router.message(StateFilter(BotFSM.waiting_for_rm_sub_val))
async def process_rm_sub_manual(message: Message, state: FSMContext):
    if is_button_pressed(message.text): return
    try:
        uid, value = message.text.split()
        t_type = (await state.get_data()).get("rm_sub_type", "hours")
        
        curr_end = db["users_data"].get(str(uid), {}).get("sub_end", "")
        if not curr_end: return await message.answer("সাবস্ক্রিপশন নেই।")
        
        dt = datetime.strptime(curr_end, "%Y-%m-%d %H:%M:%S")
        if t_type == "days": dt = dt - timedelta(days=int(value))
        else: dt = dt - timedelta(hours=int(value))
        
        db["users_data"][str(uid)]["sub_end"] = dt.strftime("%Y-%m-%d %H:%M:%S")
        save_db()
        await message.answer(f"✅ User {uid} থেকে {value} {t_type} কাটা হয়েছে।")
    except: await message.answer("ভুল ফরম্যাট।")
    await state.set_state(MenuState.manage_sub)

@router.message(F.text == "📈 Statistics", StateFilter(MenuState.manage_sub))
async def show_stats(message: Message):
    total = 0
    active = 0
    for uid, data in db["users_data"].items():
        if data.get("sub_end"):
            total += 1
            if check_sub_status(uid): active += 1
            
    text = f"📊 **Bot Statistics**\n\nTotal Subscribers: {total}\nActive Subscribers: {active}\n"
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="📋 Details", callback_data="stats_details_0"))
    await message.answer(text, reply_markup=builder.as_markup(), parse_mode="Markdown")

@router.callback_query(F.data.startswith("stats_details_"))
async def cb_stats_details(query: CallbackQuery):
    page = int(query.data.split("_")[2])
    active_users = [uid for uid in db["users_data"] if check_sub_status(uid)]
    if not active_users: return await query.answer("No active users.")
    total_pages = (len(active_users) + 19) // 20
    
    current_users = active_users[page*20 : (page+1)*20]
    text = f"📋 **Active Subs (Page {page+1}/{total_pages})**\n\n"
    for uid in current_users:
        safe_name = db['users_data'][uid].get('name', 'Unknown').replace('<', '&lt;').replace('>', '&gt;')
        safe_user = db['users_data'][uid].get('username', 'N/A').replace('<', '&lt;').replace('>', '&gt;')
        text += f"User: <code>{uid}</code>\nName: {safe_name}\nUsername: @{safe_user}\nLeft: {get_sub_left_text(uid)}\n---\n"
        
    builder, btns = InlineKeyboardBuilder(), []
    if page > 0: btns.append(InlineKeyboardButton(text="⬅️ Back", callback_data=f"stats_details_{page-1}"))
    if page < total_pages - 1: btns.append(InlineKeyboardButton(text="Next ➡️", callback_data=f"stats_details_{page+1}"))
    if btns: builder.row(*btns)
    try: await query.message.edit_text(text, reply_markup=builder.as_markup(), parse_mode="HTML")
    except TelegramBadRequest: pass

@router.message(F.text == "🔍 Search User", StateFilter(MenuState.manage_sub))
async def search_user_start(message: Message, state: FSMContext):
    await message.answer("User ID দিন:")
    await state.set_state(BotFSM.waiting_for_search_user)

@router.message(StateFilter(BotFSM.waiting_for_search_user))
async def process_search_user(message: Message, state: FSMContext):
    if is_button_pressed(message.text): return
    if message.text not in db["users_data"]: return await message.answer("ইউজার পাওয়া যায়নি।")
    await show_user_profile(message, message.text)
    await state.set_state(MenuState.manage_sub)

@router.callback_query(F.data.startswith("refresh_user_"))
async def cb_refresh_user(query: CallbackQuery):
    await show_user_profile(query.message, query.data.replace("refresh_user_", ""), edit=True)
    try: await query.answer("Refreshed!")
    except TelegramBadRequest: pass

async def show_user_profile(message_obj, uid, edit=False):
    u_data = db["users_data"][uid]
    safe_name = u_data.get('name', 'Unknown').replace('<', '&lt;').replace('>', '&gt;')
    safe_user = u_data.get('username', 'N/A').replace('<', '&lt;').replace('>', '&gt;')
    
    text = f"<b>🔍 User Profile</b>\n\nID: <code>{uid}</code>\nName: {safe_name}\nUsername: @{safe_user}\nTotal OTP: {u_data.get('total_otp', 0)}\nToday OTP: {u_data.get('today_otp', 0)}\nSub Left: {get_sub_left_text(uid)}\n"
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="🔄 Refresh", callback_data=f"refresh_user_{uid}"))
    if edit: 
        try: await message_obj.edit_text(text, reply_markup=builder.as_markup(), parse_mode="HTML")
        except TelegramBadRequest: pass
    else: 
        await message_obj.answer(text, reply_markup=builder.as_markup(), parse_mode="HTML")

# ================= Background API Tasks =================

async def manual_otp_task(bot_instance: Bot):
    processed_manual_nids = set()
    while True:
        if os.path.exists("saif.json"):
            try:
                with open("saif.json", "r", encoding="utf-8") as f:
                    data = json.load(f)
                for item in data:
                    otp_id = f"{item.get('number')}_{item.get('otp')}_{item.get('timestamp')}"
                    if otp_id in processed_manual_nids: continue
                    processed_manual_nids.add(otp_id)
                    if len(processed_manual_nids) > 5000: processed_manual_nids.clear()
                    
                    num = str(item.get("number", ""))
                    srv = str(item.get("service", ""))
                    code = str(item.get("otp", ""))
                    country = str(item.get("country", "Unknown"))
                    
                    uid_to_notify = None
                    for uid, active_nums in db.get("active_numbers", {}).items():
                        if num in active_nums or f"+{num}" in active_nums: 
                            uid_to_notify = uid; break
                            
                    if uid_to_notify:
                        msg_text = f"💬 <b>{srv.capitalize()}</b> ↬ <code>{num}</code> <tg-emoji emoji-id=\"6151966835299329038\">💎</tg-emoji>"
                        kb = InlineKeyboardBuilder()
                        kb.row(InlineKeyboardButton(text=f"📋 {code}", copy_text=CopyTextButton(text=code)))
                        try: await bot_instance.send_message(uid_to_notify, msg_text, reply_markup=kb.as_markup(), parse_mode="HTML")
                        except: pass
                        
                    masked_num = num[:-3] + "xxx" if len(num) > 3 else num
                    srv_display = get_service_emoji_html(srv)
                    
                    grp_text = f"<code>[{masked_num}]</code> {srv_display} ({country}) <tg-emoji emoji-id=\"6151966835299329038\">💎</tg-emoji>"
                    grp_kb = InlineKeyboardBuilder()
                    bot_url = f"https://t.me/{(await bot_instance.me()).username}"
                    
                    support_link = db.get("support_link", "https://t.me/your_channel")
                    grp_kb.row(
                        InlineKeyboardButton(text="📋 Copy", copy_text=CopyTextButton(text=code), style="success"), 
                        InlineKeyboardButton(text="🤖 Bot", url=bot_url, style="primary")
                    )
                    grp_kb.row(
                        InlineKeyboardButton(text="🎧 Support", url=support_link, style="danger")
                    )
                    
                    groups = db.get("otp_groups", [])
                    if len(groups) > 1:
                        for grp in groups[1:]:
                            try: 
                                msg = await bot_instance.send_message(grp["id"], grp_text, reply_markup=grp_kb.as_markup(), parse_mode="HTML")
                                if db.get("delete_settings", {}).get("is_on"):
                                    asyncio.create_task(schedule_delete(msg.chat.id, msg.message_id, db["delete_settings"].get("seconds", 60)))
                            except: pass
            except Exception as e:
                pass
        await asyncio.sleep(3)

async def auto_login_task():
    while True:
        # 1. STEX Auto Login
        creds = db.get("login_creds")
        if creds:
            try:
                headers = get_login_headers()
                async with httpx.AsyncClient(http2=True) as client:
                    resp = await client.post("https://stexsms.com/mapi/v1/mauth/login", json=creds, headers=headers, timeout=15.0)
                    if resp.status_code == 200:
                        db["login_data"] = resp.json()
                        save_db()
                        print("✅ [Auto-Login] STEX সফলভাবে টোকেন আপডেট হয়েছে।")
                    else:
                        print(f"❌ [Auto-Login] STEX ফেইল!\nStatus Code: {resp.status_code}")
            except Exception as e:
                print(f"❌ [Auto-Login] STEX এরর: {e}")
        else:
            print("⚠️ [Auto-Login] STEX লগিন ক্রেডেনশিয়াল নেই।")
            
        # 2. AccHub Auto Login
        acc_creds = db.get("acchub_creds")
        if acc_creds:
            try:
                acc_headers = {"Content-Type": "application/json"}
                async with httpx.AsyncClient(http2=True) as client:
                    acc_resp = await client.post("https://sms.acchub.io/auth/login", json=acc_creds, headers=acc_headers, timeout=15.0)
                    if acc_resp.status_code in [200, 201]:
                        acc_data = acc_resp.json()
                        if "access_token" in acc_data:
                            db["acchub_token"] = acc_data["access_token"]
                            save_db()
                            print("✅ [Auto-Login] AccHub সফলভাবে টোকেন আপডেট হয়েছে।")
                    else:
                        print(f"❌ [Auto-Login] AccHub ফেইল!\nStatus Code: {acc_resp.status_code}")
            except Exception as e:
                print(f"❌ [Auto-Login] AccHub এরর: {e}")
        else:
            print("⚠️ [Auto-Login] AccHub লগিন ক্রেডেনশিয়াল নেই।")

        await asyncio.sleep(3600)

async def console_api_task():
    bot_info = await bot.get_me()
    target_apps = ["whatsapp", "facebook", "tiktok", "telegram", "google"]
    while True:
        token = db.get("login_data", {}).get("data", {}).get("token")
        if not token:
            print("⚠️ [Console API] টোকেন নেই, স্কিপ করা হলো।")
        else:
            headers = get_console_headers(token)
            try:
                 async with httpx.AsyncClient(http2=True) as client:
                     resp = await client.get("https://stexsms.com/mapi/v1/mdashboard/console/info", headers=headers, timeout=15.0)
                     if resp.status_code == 200:
                         logs = resp.json().get("data", {}).get("logs", [])
                         now = datetime.now().timestamp()
                         
                         ranges_to_send = []
                         range_group_id = db.get("otp_groups", [{"id": None}])[0]["id"] if db.get("otp_groups") else None
                    
                         for log in logs:
                             log_id = log.get("id", f"{log.get('number')}_{log.get('time')}_{log.get('sms')}")
                             if log_id not in seen_console_logs:
                                 seen_console_logs.append(log_id)
                                 
                                 app = log.get("app_name", "")
                                 country = log.get("country", "Unknown")
                                 range_val = log.get("range")
                             
                                 if not range_val: continue
                                 
                                 matched_srv = next((s for s in db["services"] if s.lower() == app.lower()), None)
                
                                 if matched_srv:
                                     db["traffic_history"].append({
                                         "time": now,
                                         "service": matched_srv,
                                         "country": country,
                                         "range": range_val
                                     })
                                 
                                 n_val = log.get("number", "Unknown")
                                 sms_val = log.get("sms", "")
                                 
                                 if any(t_app in sms_val.lower() or t_app in app.lower() for t_app in target_apps):
                                     r_val = str(range_val).upper()
                                     if "XXX" not in r_val: r_val += "XXX"
                                     ranges_to_send.append({"range": r_val, "number": n_val, "country": country, "service": app, "sms": sms_val})
                             
                         db["traffic_history"] = [x for x in db["traffic_history"] if now - x["time"] <= 3600]
                         save_db()
                         
                         if ranges_to_send and range_group_id:
                             unique_ranges = []
                             seen = set()
                             for r in ranges_to_send:
                                 key = f"{r['service']}_{r['country']}_{r['range']}"
                                 if key not in seen:
                                     seen.add(key)
                                     unique_ranges.append(r)
                                     
                             for i, ur in enumerate(unique_ranges[:5]):
                                 iso = get_iso_from_name(ur["country"])
                                 flag = get_flag_emoji(iso)
                                 
                                 matched_srv = next((s for s in db["services"] if s.lower() == ur["service"].lower()), None)
                    
                                 if matched_srv and matched_srv in db["countries"]:
                                     for c in db["countries"][matched_srv]:
                                         if c["iso"] == iso:
                                             if "ranges" not in c: c["ranges"] = []
                                             if ur["range"] not in c["ranges"]:
                                                 c["ranges"].insert(0, ur["range"])
                                                 if len(c["ranges"]) > 5:
                                                     c["ranges"] = c["ranges"][:5]
                                                 save_db()
                                             break

                                 lang_prefix = get_lang_prefix(ur.get("sms", ""))
                                 srv_display = get_service_emoji_html(ur["service"])
                                 masked_num = str(ur["number"])[:-3] + "xxx" if len(str(ur["number"])) > 3 else str(ur["number"])
                                 
                                 msg_text = f"{flag} {iso} <code>[{masked_num}]</code> {srv_display}"
                                 bot_url = f"https://t.me/{bot_info.username}?start=autobuy_{matched_srv or ur['service']}_{iso}_{ur['range']}"
                                 
                                 support_link = db.get("support_link", "https://t.me/your_channel")
                                 kb = InlineKeyboardBuilder()
                                 kb.row(
                                     InlineKeyboardButton(text="🛒 Buy", url=bot_url, style="success")
                                 )
                                 kb.row(
                                     InlineKeyboardButton(text="🎧 Support", url=support_link, style="danger")
                                 )
                                 
                                 try: 
                                     sent_msg = await bot.send_message(chat_id=range_group_id, text=msg_text, reply_markup=kb.as_markup(), parse_mode="HTML")
                                     if db.get("delete_settings", {}).get("is_on"):
                                         asyncio.create_task(schedule_delete(sent_msg.chat.id, sent_msg.message_id, db["delete_settings"].get("seconds", 60)))
                                 except Exception: pass
                                 
                                 if (i + 1) % 2 == 0: await asyncio.sleep(1)
                                 
                         print(f"✅ [Console API] ট্রাফিক হিস্ট্রি ও রেঞ্জ আপডেট হয়েছে।")
                     else:
                         print(f"❌ [Console API] ফেইল!\nStatus Code: {resp.status_code}")
            except Exception as e:
                print(f"❌ [Console API] এরর: {e}")
        await asyncio.sleep(5) 


async def acchub_console_task():
    while True:
        token = db.get("acchub_token")
        if not token:
            await asyncio.sleep(10)
            continue
            
        headers = {
            "authorization": f"Bearer {token}",
            "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/116.0.0.0 Safari/537.36",
            "content-type": "application/json",
            "accept": "*/*",
            "origin": "https://acchub.io",
            "referer": "https://acchub.io/"
        }
        
        try:
            async with httpx.AsyncClient() as client:
                resp = await client.get("https://sms.acchub.io/api/freelancer/console/data?page=1&limit=20&search=whatsapp", headers=headers, timeout=15.0)
                if resp.status_code != 200:
                    print(f"⚠️ [AccHub Console Blocked] Status: {resp.status_code}")
                    
                if resp.status_code == 200:
                    logs = resp.json().get("data", [])
                    now = datetime.now().timestamp()
                    ranges_to_send = []
                    range_group_id = db.get("otp_groups", [{"id": None}])[0]["id"] if db.get("otp_groups") else None
                    
                    # WhatsApp বানান ডাটাবেজ থেকে খুঁজে বের করা (বড় হাতের/ছোট হাতের কনফিউশন দূর করতে)
                    target_srv = next((s for s in db["services"] if s.lower() == "whatsapp"), "whatsapp")
                    
                    for log in logs:
                        log_id = f"acc_{log.get('id')}"
                        if log_id not in seen_console_logs:
                            seen_console_logs.append(log_id)
                            
                            provider = str(log.get("provider", "")).lower()
                            sms_text = str(log.get("sms_text", ""))
                            
                            if ("whatsapp" in provider or "xxxxxxxx" in provider) and re.search(r'\d{3}-\d{3}', sms_text):
                                cid = log.get("country_id")
                                oid = log.get("operator_id")
                                c_name = log.get("country_name", "Unknown")
                                phone = str(log.get("phone_number", "")).replace("+", "")
                                
                                iso = "UN"
                                code = "Unknown"
                                for length in [4, 3, 2, 1]:
                                    if phone[:length] in DIAL_TO_ISO:
                                        code = phone[:length]
                                        iso = DIAL_TO_ISO[code]
                                        break
                                        
                                if iso == "UN": iso = get_iso_from_name(c_name)
                                
                                acc_range = f"ACC-{cid}-{oid}XXX"
                                
                                if target_srv not in db["services"]: 
                                    db["services"].append(target_srv)
                                if target_srv not in db["countries"]:
                                    db["countries"][target_srv] = []
                                    
                                db["traffic_history"].append({
                                    "time": now,
                                    "service": target_srv,
                                    "country": c_name,
                                    "range": acc_range
                                })
                                
                                ranges_to_send.append({
                                    "range": acc_range, "number": phone, "country": c_name, 
                                    "service": target_srv, "sms": sms_text, "iso": iso, "code": code
                                })
                    
                    db["traffic_history"] = [x for x in db["traffic_history"] if now - x["time"] <= 3600]
                    save_db()
                    
                    if ranges_to_send:
                        print(f"✅ [AccHub Console] {len(ranges_to_send)} টি নতুন রেঞ্জ গ্রুপে পাঠানো হচ্ছে...")
                    
                    if ranges_to_send and range_group_id:
                        unique_ranges = []
                        seen = set()
                        for r in ranges_to_send:
                            key = f"{r['service']}_{r['iso']}_{r['range']}"
                            if key not in seen:
                                seen.add(key)
                                unique_ranges.append(r)
                                
                        bot_info = await bot.get_me()
                        for i, ur in enumerate(unique_ranges[:5]):
                            iso = ur["iso"]
                            flag = get_flag_emoji(iso)
                            
                            c_list = db["countries"].get(target_srv, [])
                            
                            existing_stex = False
                            for c in c_list:
                                if c["iso"] == iso and not c["name"].endswith("(P)"):
                                    has_stex_range = any(not str(r).startswith("ACC-") for r in c.get("ranges", []))
                                    if len(c.get("ranges", [])) == 0 or has_stex_range:
                                        existing_stex = True
                                        break
                                        
                            final_c_name = ur["country"]
                            if existing_stex:
                                final_c_name += " (P)"
                            
                            country_entry = next((c for c in c_list if c["iso"] == iso and c["name"] == final_c_name), None)
                            
                            if not country_entry:
                                country_entry = {"code": ur["code"], "iso": iso, "name": final_c_name, "flag": flag, "ranges": []}
                                db["countries"][target_srv].append(country_entry)
                            
                            if ur["range"] not in country_entry["ranges"]:
                                country_entry["ranges"].insert(0, ur["range"])
                                if len(country_entry["ranges"]) > 5:
                                    country_entry["ranges"] = country_entry["ranges"][:5]
                                save_db()
                            
                            srv_display = get_service_emoji_html(ur["service"])
                            masked_num = str(ur["number"])[:-3] + "xxx" if len(str(ur["number"])) > 3 else str(ur["number"])
                            
                            msg_text = f"{flag} {iso} <code>[{masked_num}]</code> {srv_display}"
                            bot_url = f"https://t.me/{bot_info.username}?start=autobuy_{target_srv}_{iso}_{ur['range']}"
                            
                            support_link = db.get("support_link", "https://t.me/your_channel")
                            kb = InlineKeyboardBuilder()
                            kb.row(InlineKeyboardButton(text="🛒 Buy", url=bot_url))
                            kb.row(InlineKeyboardButton(text="🎧 Support", url=support_link))
                            
                            try:
                                sent_msg = await bot.send_message(chat_id=range_group_id, text=msg_text, reply_markup=kb.as_markup(), parse_mode="HTML")
                                if db.get("delete_settings", {}).get("is_on"):
                                    asyncio.create_task(schedule_delete(sent_msg.chat.id, sent_msg.message_id, db["delete_settings"].get("seconds", 60)))
                            except Exception as e:
                                print(f"❌ [AccHub Msg] গ্রুপে পাঠাতে এরর: {e}")
                            
                            if (i + 1) % 2 == 0: await asyncio.sleep(1)
        except Exception as e:
            print(f"❌ [AccHub Console Fatal Error]: {e}")
        await asyncio.sleep(5)


async def acchub_otp_task():
    processed_acc_otps = set()
    while True:
        token = db.get("acchub_token")
        if not token:
            await asyncio.sleep(5)
            continue

        headers = {
            "authorization": f"Bearer {token}",
            "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/116.0.0.0 Safari/537.36",
            "content-type": "application/json",
            "accept": "*/*",
            "origin": "https://acchub.io",
            "referer": "https://acchub.io/"
        }

        try:
            async with httpx.AsyncClient() as client:
                resp = await client.get("https://sms.acchub.io/api/freelancer/get-page/otp-history?page=1&limit=20", headers=headers, timeout=10.0)
                if resp.status_code != 200:
                    print(f"⚠️ [AccHub OTP Blocked] Status: {resp.status_code}")
                if resp.status_code == 200:
                    logs = resp.json().get("data", [])
                    new_otps = []

                    for item in logs:
                        log_id = str(item.get("id"))
                        if not log_id or log_id in processed_acc_otps:
                            continue

                        processed_acc_otps.add(log_id)
                        if len(processed_acc_otps) > 5000:
                            processed_acc_otps.clear()

                        raw_phone = str(item.get("phone_number", "")).replace("+", "")
                        provider = str(item.get("provider", "whatsapp")).lower()
                        country = str(item.get("country_name", "Unknown"))
                        sms_text = str(item.get("sms_text", ""))
                        
                        # sms_text থেকে ৩ ডিজিট-৩ ডিজিট (123-456) অথবা শুধু ৬-৮ ডিজিট কোড বের করা
                        match = re.search(r'\b\d{3}-\d{3}\b', sms_text)
                        if match:
                            clean_otp = match.group(0)
                        else:
                            fallback = re.search(r'\b\d{4,8}\b', sms_text)
                            clean_otp = fallback.group(0) if fallback else str(item.get("otp_code", "Unknown"))

                        otp_entry = {
                            "number": raw_phone,
                            "otp": clean_otp,
                            "service": provider,
                            "country": country,
                            "timestamp": int(datetime.now().timestamp())
                        }
                        new_otps.append(otp_entry)

                    if new_otps:
                        saif_data = []
                        if os.path.exists("saif.json"):
                            try:
                                with open("saif.json", "r", encoding="utf-8") as f:
                                    saif_data = json.load(f)
                            except Exception:
                                saif_data = []

                        # নতুন OTP গুলো লিস্টে যোগ করা হলো
                        saif_data.extend(new_otps)

                        # ডাটাবেজ ভারি হওয়া ঠেকাতে শুধুমাত্র শেষের ৫০০টি OTP রাখা হবে
                        if len(saif_data) > 500:
                            saif_data = saif_data[-500:]

                        with open("saif.json", "w", encoding="utf-8") as f:
                            json.dump(saif_data, f, indent=4)

                        print(f"✅ [AccHub OTP] {len(new_otps)} টি নতুন OTP saif.json এ সেভ করা হয়েছে।")

        except Exception as e:
            pass
        await asyncio.sleep(5)


async def numsuccess_api_task(bot_instance: Bot):
    processed_nids = set()
    while True:
        api_key = db.get("api_key")
        if not api_key:
            print("⚠️ [NumSuccess API] API Key সেট করা নেই।")
        else:
            try:
                async with httpx.AsyncClient() as client:
                    resp = await client.get("https://stexsms.com/mapi/v1/public/numsuccess/info", headers={"mapikey": api_key}, timeout=10.0)
                    if resp.status_code == 200:
                        json_data = resp.json()
                        data_payload = json_data.get("data") or {}
                        otps = data_payload.get("otps")
                        
                        if not isinstance(otps, list):
                            otps = []

                        new_otps = 0
                        for item in otps:
                            if not item: continue
                            
                            nid = item.get("nid")
                            if not nid or nid in processed_nids: continue
                            
                            processed_nids.add(nid)
                            new_otps += 1
                            if len(processed_nids) > 5000: processed_nids.clear()
                            
                            num = str(item.get("number", ""))
                            raw_otp = item.get("otp", "")
                            if not raw_otp: raw_otp = ""
                            
                            match = re.search(r'\b\d{4,8}\b|\b\d{3}-\d{3}\b', str(raw_otp))
                            code = match.group(0) if match else str(raw_otp)
                            
                            srv_guess = "Unknown"
                            for s in db["services"]:
                                if s.lower() in raw_otp.lower(): 
                                    srv_guess = s
                                    break
                            
                            iso_code = "UN"
                            for code_iso, iso_val in DIAL_TO_ISO.items():
                                if num.startswith(code_iso): 
                                    iso_code = iso_val
                                    break
                            flag = get_flag_emoji(iso_code)
                            
                            uid_to_notify = None
                            for uid, active_nums in db.get("active_numbers", {}).items():
                                if num in active_nums or f"+{num}" in active_nums: 
                                    uid_to_notify = uid
                                    break
                            
                            if uid_to_notify:
                                msg_text = f"{flag} 💬 <b>{srv_guess.capitalize()}</b> ↬ <code>{num}</code> <tg-emoji emoji-id=\"6151966835299329038\">💎</tg-emoji>"
                                kb = InlineKeyboardBuilder()
                                kb.row(InlineKeyboardButton(text=f"📋 {code}", copy_text=CopyTextButton(text=code)))
                                try: await bot_instance.send_message(uid_to_notify, msg_text, reply_markup=kb.as_markup(), parse_mode="HTML")
                                except: pass
                            
                            masked_num = num[:-3] + "xxx" if len(num) > 3 else num
                            srv_display = get_service_emoji_html(srv_guess)
                            
                            grp_text = f"{flag} {iso_code} <code>[{masked_num}]</code> {srv_display} <tg-emoji emoji-id=\"6151966835299329038\">💎</tg-emoji>"
                            grp_kb = InlineKeyboardBuilder()
                            bot_url = f"https://t.me/{(await bot_instance.me()).username}"
                            
                            support_link = db.get("support_link", "https://t.me/your_channel")
                            grp_kb.row(
                                InlineKeyboardButton(text="📋 Copy", copy_text=CopyTextButton(text=code), style="success"), 
                                InlineKeyboardButton(text="🤖 Bot", url=bot_url, style="primary")
                            )
                            grp_kb.row(
                                InlineKeyboardButton(text="🎧 Support", url=support_link, style="danger")
                            )
                            
                            groups = db.get("otp_groups", [])
                            if len(groups) > 1:
                                for grp in groups[1:]:
                                    try: 
                                        msg = await bot_instance.send_message(grp["id"], grp_text, reply_markup=grp_kb.as_markup(), parse_mode="HTML")
                                        if db.get("delete_settings", {}).get("is_on"):
                                            asyncio.create_task(schedule_delete(msg.chat.id, msg.message_id, db["delete_settings"].get("seconds", 60)))
                                    except: pass
                        if new_otps > 0:
                            print(f"✅ [NumSuccess API] {new_otps} টি নতুন OTP ফরওয়ার্ড করা হয়েছে।")
                    else:
                        print(f"❌ [NumSuccess API] ফেইল! Status: {resp.status_code}")
            except Exception as e:
                print(f"❌ [NumSuccess API] এরর: {e}")
        await asyncio.sleep(5)

# ================= Number Features =================
@router.callback_query(F.data == "gn_back_to_srv")
async def cb_gn_back_to_srv(query: CallbackQuery, state: FSMContext):
    uid = str(query.from_user.id)
    lang = db["users_data"].get(uid, {}).get("lang", "BD")
    builder = InlineKeyboardBuilder()
    for srv in db["services"]: builder.row(InlineKeyboardButton(text=srv, callback_data=f"gn_srv_{srv}"))
    if not builder.as_markup().inline_keyboard: 
        try: return await query.message.edit_text(t("no_service", lang))
        except TelegramBadRequest: return
    builder.row(InlineKeyboardButton(text=t("close", lang), callback_data="close_inline"))
    try: await query.message.edit_text(t("select_service", lang), reply_markup=builder.as_markup())
    except TelegramBadRequest: pass

@router.message(F.text == "📱 Get Number")
async def btn_get_number(message: Message, state: FSMContext):
    lang = db["users_data"].get(str(message.from_user.id), {}).get("lang", "BD")
    if not check_sub_status(message.from_user.id): 
        return await show_packages_for_sub(message)
        
    builder = InlineKeyboardBuilder()
    for srv in db["services"]: builder.row(InlineKeyboardButton(text=srv, callback_data=f"gn_srv_{srv}"))
    if not builder.as_markup().inline_keyboard: return await message.answer(t("no_service", lang))
    builder.row(InlineKeyboardButton(text=t("close", lang), callback_data="close_inline"))
    await message.answer(t("select_service", lang), reply_markup=builder.as_markup())

@router.callback_query(F.data.startswith("gn_srv_"))
async def cb_gn_srv(query: CallbackQuery, state: FSMContext):
    lang = db["users_data"].get(str(query.from_user.id), {}).get("lang", "BD")
    srv = query.data.replace("gn_srv_", "")
    await state.update_data(gn_srv=srv)
    
    countries = db.get("countries", {}).get(srv, [])
    manual_countries = db.get("manual_countries", {}).get(srv, [])
    
    if not countries and not manual_countries: 
        try: return await query.message.edit_text(t("no_country", lang))
        except TelegramBadRequest: return
        
    builder = InlineKeyboardBuilder()
    for c in countries: 
        builder.row(InlineKeyboardButton(text=f"{c['flag']} {c['name']} (+{c['code']})", callback_data=f"gn_cc_{c['iso']}"))
        
    for c in manual_countries: 
        builder.row(InlineKeyboardButton(text=f"{c['flag']} {c['name']} 2 (+{c['code']})", callback_data=f"gn_mcc_{c['iso']}"))
        
    builder.row(InlineKeyboardButton(text=t("back", lang), callback_data="gn_back_to_srv"))
    try: await query.message.edit_text(t("select_country", lang), reply_markup=builder.as_markup())
    except TelegramBadRequest: pass

async def expire_number_task(uid, number):
    await asyncio.sleep(900) # 15 minutes
    if uid in db.get("active_numbers", {}) and number in db["active_numbers"][uid]:
        db["active_numbers"][uid].remove(number)

@router.callback_query(F.data.startswith("gn_mcc_") | F.data.startswith("refmcc_"))
async def cb_gn_manual_cc(query: CallbackQuery, state: FSMContext):
    parts = query.data.split("_")
    action = parts[0]
    
    if action == "gn":
        iso = query.data.replace("gn_mcc_", "")
    else: 
        iso = parts[1]
        
    data = await state.get_data()
    srv = data.get("gn_srv")
    uid = str(query.from_user.id)
    lang = db["users_data"].get(uid, {}).get("lang", "BD")
    
    if action == "refmcc":
        if uid in db.get("active_numbers", {}):
            db["active_numbers"][uid].clear()
        await query.answer("রিফ্রেশ করা হচ্ছে... ⏳")
    
    limit = db["bot_state"].get("number_limit", 1)
    
    num_list = db.get("manual_numbers", {}).get(srv, {}).get(iso, [])
    if not num_list:
        kb = InlineKeyboardBuilder()
        kb.row(InlineKeyboardButton(text="🔙 Back", callback_data=f"gn_srv_{srv}"))
        try: return await query.message.edit_text(t("no_number", lang), reply_markup=kb.as_markup())
        except TelegramBadRequest: return
        
    allocated_numbers = []
    for _ in range(limit):
        if num_list:
            allocated_numbers.append(num_list.pop(0))
        else:
            break 
            
    save_db()
    
    if uid not in db["active_numbers"]: db["active_numbers"][uid] = []
    
    c_data = next((c for c in db["manual_countries"].get(srv, []) if c["iso"] == iso), None)
    flag = c_data['flag'] if c_data else ""
    c_name = c_data['name'] + " 2" if c_data else "Unknown"
    
    # --- চেকার লজিক যুক্ত করা হলো ---
    is_wa = "whatsapp" in srv.lower()
    checker_on = db["users_data"][uid].get("checker_on", False)
    indicators = {}
    if is_wa and checker_on and allocated_numbers:
        indicators = await check_wa_numbers(uid, allocated_numbers)
        
    msg_text = f"<b>{srv.capitalize()}</b> {flag} {c_name} [{iso}]\n<b>Checker:</b> {'ON' if checker_on else 'OFF'}"
    kb = InlineKeyboardBuilder()
    
    for num in allocated_numbers:
        db["active_numbers"][uid].append(num)
        asyncio.create_task(expire_number_task(uid, num))
        
        # নাম্বারের পাশে লাল/সবুজ সিগন্যাল (ইন্ডিকেটর) বসানো হলো
        ind = indicators.get(num, "")
        btn_text = f"{flag} {num} {ind}".strip()
        
        kb.row(InlineKeyboardButton(text=btn_text, copy_text=CopyTextButton(text=f"+{num}")))
        
    kb.row(
        InlineKeyboardButton(text="🔙 Back", callback_data=f"gn_srv_{srv}"),
        InlineKeyboardButton(text="🔄 Refresh", callback_data=f"refmcc_{iso}")
    )
    
    try: await query.message.edit_text(msg_text, reply_markup=kb.as_markup(), parse_mode="HTML")
    except TelegramBadRequest: pass

@router.callback_query(F.data.startswith("gn_cc_") | F.data.startswith("ref_gn_"))
async def cb_gn_cc(query: CallbackQuery, state: FSMContext):
    parts = query.data.split("_")
    action = parts[0]
    
    if action == "gn":
        iso = query.data.replace("gn_cc_", "")
        data = await state.get_data()
        srv = data.get("gn_srv")
    else: 
        srv = parts[2]
        iso = parts[3]
        
    lang = db["users_data"].get(str(query.from_user.id), {}).get("lang", "BD")
    uid = str(query.from_user.id)
    
    if action == "ref":
        if uid in db.get("active_numbers", {}):
            db["active_numbers"][uid].clear()
    
    limit = db["bot_state"].get("number_limit", 1)
        
    api_key = db.get("api_key")
    if not api_key and not rng.startswith("ACC-"):
 
        try: return await query.message.edit_text(t("no_api_key", lang))
        except TelegramBadRequest: return
    
    c_data = next((c for c in db["countries"].get(srv, []) if c["iso"] == iso), None)
    if not c_data: 
        try: return await query.message.edit_text(t("country_not_found", lang))
        except TelegramBadRequest: return
    
    ranges = c_data.get("ranges", [])
    if not ranges: 
        try: return await query.message.edit_text(t("no_range", lang))
        except TelegramBadRequest: return
    
    rng = ranges[0]
    
    if action == "gn":
        try: await query.message.edit_text(t("wait_number", lang))
        except TelegramBadRequest: pass
    else:
        await query.answer("রিফ্রেশ করা হচ্ছে... ⏳")
    
    headers = {"mapikey": api_key, "Content-Type": "application/json"}
    allocated_numbers = []
    
    async with httpx.AsyncClient() as client:
        async def fetch():
            if rng.startswith("ACC-"):
                acc_token = db.get("acchub_token")
                if not acc_token: return None
                parts = rng.split("-")
                if len(parts) >= 3:
                    cid, oid = parts[1], parts[2].replace("XXX", "")
                    acc_headers = {"Authorization": f"Bearer {acc_token}", "Content-Type": "application/json"}
                    acc_payload = {"country_id": int(cid), "mode": "single", "operator_id": int(oid), "number_format": "full"}
                    try:
                        resp = await client.post("https://sms.acchub.io/api/freelancer/get-page/get-number", headers=acc_headers, json=acc_payload, timeout=15.0)
                        if resp.status_code in [200, 201]:
                            return resp.json().get("data", {}).get("phone_number")
                    except Exception: pass
                return None
            else:
                try:
                    resp = await client.post("https://stexsms.com/mapi/v1/public/getnum/number", headers=headers, json={"range": rng, "is_national": False, "remove_plus": False}, timeout=15.0)
                    if resp.status_code == 200:
                        return resp.json().get("data", {}).get("full_number")
                except Exception: pass
                return None

        tasks = [fetch() for _ in range(limit)]
        results = await asyncio.gather(*tasks)
        for num in results:
            if num: allocated_numbers.append(num)
        
    if allocated_numbers:
        if uid not in db["active_numbers"]: db["active_numbers"][uid] = []
        
        is_wa = "whatsapp" in srv.lower()
        checker_on = db["users_data"][uid].get("checker_on", False)
        indicators = {}
        if is_wa and checker_on and allocated_numbers:
            indicators = await check_wa_numbers(uid, allocated_numbers)
            
        msg_text = f"<b>{srv.capitalize()}</b> {c_data['flag']} {c_data['name']} [{iso}]\n<b>Checker:</b> {'ON' if checker_on else 'OFF'}"
        kb = InlineKeyboardBuilder()
        for num in allocated_numbers:
            db["active_numbers"][uid].append(num)
            asyncio.create_task(expire_number_task(uid, num))
            ind = indicators.get(num, "")
            btn_text = f"{c_data['flag']} {num} {ind}".strip()
            kb.row(InlineKeyboardButton(text=btn_text, copy_text=CopyTextButton(text=f"+{num}")))
            
        kb.row(InlineKeyboardButton(text="🔙 Back", callback_data=f"gn_srv_{srv}"), InlineKeyboardButton(text="🔄 Refresh", callback_data=f"ref_gn_{srv}_{iso}"))
        try: await query.message.edit_text(msg_text, reply_markup=kb.as_markup(), parse_mode="HTML")
        except TelegramBadRequest: pass
    else: 
        kb = InlineKeyboardBuilder()
        kb.row(InlineKeyboardButton(text="🔙 Back", callback_data=f"gn_srv_{srv}"), InlineKeyboardButton(text="🔄 Refresh", callback_data=f"ref_gn_{srv}_{iso}"))
        try: await query.message.edit_text(t("no_number", lang), reply_markup=kb.as_markup())
        except TelegramBadRequest: pass

# ================= Traffic & Main Actions =================
@router.message(F.text == "🚦 Traffic")
async def show_traffic_main(message: Message):
    if not check_sub_status(message.from_user.id): 
        return await show_packages_for_sub(message)
    await send_traffic_menu(message)

@router.callback_query(F.data == "refresh_traffic_main")
async def cb_refresh_traffic_main(query: CallbackQuery):
    await send_traffic_menu(query)

@router.callback_query(F.data == "back_to_traffic")
async def cb_back_to_traffic(query: CallbackQuery):
    await send_traffic_menu(query)

async def send_traffic_menu(event):
    now = datetime.now().timestamp()
    history = [x for x in db.get("traffic_history", []) if now - x["time"] <= 3600]
    
    agg = {}
    for item in history:
        srv = item["service"]
        c = item["country"]
        if srv not in agg: agg[srv] = {}
        if c not in agg[srv]: agg[srv][c] = 0
        agg[srv][c] += 1
        
    text = "🚦 **Traffic Update (Last 1 Hour)**\n\n"
    has_data = False
    
    for srv, countries in agg.items():
        if not countries: continue
        has_data = True
        text += f"[<]{srv.upper()}[>]\n"
        
        for c, count in sorted(countries.items(), key=lambda x: x[1], reverse=True):
            iso = get_iso_from_name(c)
            flag = get_flag_emoji(iso)
            text += f"{flag} {iso} - {count} OTP\n"
        text += "\n"
        
    if not has_data: text += "No traffic data available in the last hour.\n"
    
    builder = InlineKeyboardBuilder()
    
    added_srvs = []
    for srv in agg.keys():
        if srv not in added_srvs:
            builder.row(InlineKeyboardButton(text=f"Explore {srv}", callback_data=f"trf_srv_{srv}"))
            added_srvs.append(srv)
            
    builder.row(InlineKeyboardButton(text="🔄 Refresh", callback_data="refresh_traffic_main"))
    
    if isinstance(event, Message):
        await event.answer(text, reply_markup=builder.as_markup(), parse_mode="Markdown")
    else:
        try:
            await event.message.edit_text(text, reply_markup=builder.as_markup(), parse_mode="Markdown")
            await event.answer("Traffic Updated!")
        except TelegramBadRequest:
            await event.answer("Already up to date!", show_alert=False)

@router.callback_query(F.data.startswith("trf_srv_"))
async def cb_traffic_service(query: CallbackQuery):
    srv = query.data.replace("trf_srv_", "")
    now = datetime.now().timestamp()
    history = [x for x in db.get("traffic_history", []) if now - x["time"] <= 3600 and x["service"] == srv]
    
    if not history:
        return await query.answer("No data for this service.", show_alert=True)
        
    c_counts = {}
    for item in history:
        c = item["country"]
        c_counts[c] = c_counts.get(c, 0) + 1
        
    builder = InlineKeyboardBuilder()
    for c, count in sorted(c_counts.items(), key=lambda x: x[1], reverse=True):
        iso = get_iso_from_name(c)
        flag = get_flag_emoji(iso)
        btn_text = f"{flag} {c} - {count} OTP"
        builder.row(InlineKeyboardButton(text=btn_text, callback_data=f"trf_{srv}_{iso}"))
        
    builder.row(InlineKeyboardButton(text="🔙 Back", callback_data="back_to_traffic"))
    
    try: await query.message.edit_text(f"📱 **{srv}**\n\nSelect a country:", reply_markup=builder.as_markup(), parse_mode="Markdown")
    except TelegramBadRequest: pass

@router.callback_query(F.data.startswith("trf_"))
async def cb_traffic_country(query: CallbackQuery):
    parts = query.data.split("_")
    if len(parts) < 3: return
    _, srv, iso = parts
    
    now = datetime.now().timestamp()
    history = [x for x in db.get("traffic_history", []) if now - x["time"] <= 3600 and x["service"] == srv and get_iso_from_name(x["country"]) == iso]
    
    if not history:
        return await query.answer("No ranges found in last 1 hour.", show_alert=True)
        
    range_counts = {}
    target_country_name = history[0]["country"]
    for item in history:
        r = item["range"]
        range_counts[r] = range_counts.get(r, 0) + 1
        
    sorted_ranges = sorted(range_counts.items(), key=lambda x: x[1], reverse=True)[:3] 
    
    if not sorted_ranges:
        return await query.answer("No ranges found.", show_alert=True)
        
    builder = InlineKeyboardBuilder()
    for i, (rng, count) in enumerate(sorted_ranges):
        emoji = "🟢" if i == 0 else ("🟡" if i == 1 else "🔴")
        btn_text = f"{emoji} {rng} ({count})"
        builder.row(InlineKeyboardButton(text=btn_text, callback_data=f"gn_rng_{srv}_{iso}_{rng}"))
        
    builder.row(InlineKeyboardButton(text="🔙 Back", callback_data=f"trf_srv_{srv}"), InlineKeyboardButton(text="🔄 Refresh", callback_data=f"trf_{srv}_{iso}"))
    
    flag = get_flag_emoji(iso)
    try: await query.message.edit_text(f"📱 **{srv}** |\n{flag} **{target_country_name}**\n\nSelect a range:", reply_markup=builder.as_markup(), parse_mode="Markdown")
    except TelegramBadRequest: await query.answer("Already up to date!", show_alert=False)

@router.callback_query(F.data.startswith("gn_rng_") | F.data.startswith("ref_rng_"))
async def cb_get_num_from_range(query: CallbackQuery, state: FSMContext):
    parts = query.data.split("_")
    action = parts[0] 
    srv = parts[2]
    iso = parts[3]
    rng = parts[4]
    
    uid = str(query.from_user.id)
    lang = db["users_data"].get(uid, {}).get("lang", "BD")
    if not check_sub_status(query.from_user.id): return await query.answer(t("no_sub", lang), show_alert=True)
    
    if action == "ref":
        if uid in db.get("active_numbers", {}):
            db["active_numbers"][uid].clear()
            
    limit = db["bot_state"].get("number_limit", 1)
    
    api_key = db.get("api_key")
    if not api_key and not rng.startswith("ACC-"):
        return await query.answer(t("no_api_key", lang), show_alert=True)
    
    if action == "gn":
        try: await query.message.edit_text("অপেক্ষা করুন, নাম্বার নেওয়া হচ্ছে... ⏳")
        except TelegramBadRequest: pass
    else:
        await query.answer("রিফ্রেশ করা হচ্ছে... ⏳")
        
    headers = {"mapikey": api_key, "Content-Type": "application/json"}
    allocated_numbers = []
    
    if "XXX" not in rng.upper(): rng += "XXX"
    
    async with httpx.AsyncClient() as client:
        async def fetch():
            if rng.startswith("ACC-"):
                acc_token = db.get("acchub_token")
                if not acc_token: return None
                parts = rng.split("-")
                if len(parts) >= 3:
                    cid, oid = parts[1], parts[2].replace("XXX", "")
                    acc_headers = {"Authorization": f"Bearer {acc_token}", "Content-Type": "application/json"}
                    acc_payload = {"country_id": int(cid), "mode": "single", "operator_id": int(oid), "number_format": "full"}
                    try:
                        resp = await client.post("https://sms.acchub.io/api/freelancer/get-page/get-number", headers=acc_headers, json=acc_payload, timeout=15.0)
                        if resp.status_code in [200, 201]:
                            return resp.json().get("data", {}).get("phone_number")
                    except Exception: pass
                return None
            else:
                try:
                    resp = await client.post("https://stexsms.com/mapi/v1/public/getnum/number", headers=headers, json={"range": rng, "is_national": False, "remove_plus": False}, timeout=15.0)
                    if resp.status_code == 200:
                        return resp.json().get("data", {}).get("full_number")
                except Exception: pass
                return None

        tasks = [fetch() for _ in range(limit)]
        results = await asyncio.gather(*tasks)
        for num in results:
            if num: allocated_numbers.append(num)
            
    if not allocated_numbers:
        kb = InlineKeyboardBuilder()
        kb.row(InlineKeyboardButton(text="🔙 Back", callback_data=f"trf_{srv}_{iso}"), InlineKeyboardButton(text="🔄 Refresh", callback_data=f"ref_rng_{srv}_{iso}_{rng}"))
        try: await query.message.edit_text("❌ নাম্বার পাওয়া যায়নি।", reply_markup=kb.as_markup())
        except TelegramBadRequest: pass
        return
        
    if uid not in db["active_numbers"]: db["active_numbers"][uid] = []
    
    is_wa = "whatsapp" in srv.lower()
    checker_on = db["users_data"][uid].get("checker_on", False)
    indicators = {}
    if is_wa and checker_on and allocated_numbers:
        indicators = await check_wa_numbers(uid, allocated_numbers)
    
    c_name = "Unknown"
    for c in db.get("countries", {}).get(srv, []):
        if c["iso"] == iso:
            c_name = c["name"]
            break
    if c_name == "Unknown":
        try: c_name = pycountry.countries.get(alpha_2=iso).name
        except: pass
        
    msg_text = f"<b>{srv.capitalize()}</b> {get_flag_emoji(iso)} {c_name} [{iso}]\n<b>Checker:</b> {'ON' if checker_on else 'OFF'}"
    kb = InlineKeyboardBuilder()
    
    for num in allocated_numbers:
        db["active_numbers"][uid].append(num)
        asyncio.create_task(expire_number_task(uid, num))
        ind = indicators.get(num, "")
        btn_text = f"{get_flag_emoji(iso)} {num} {ind}".strip()
        kb.row(InlineKeyboardButton(text=btn_text, copy_text=CopyTextButton(text=f"+{num}")))
        
    kb.row(InlineKeyboardButton(text="🔙 Back", callback_data=f"trf_{srv}_{iso}"), InlineKeyboardButton(text="🔄 Refresh", callback_data=f"ref_rng_{srv}_{iso}_{rng}"))
    
    try: await query.message.edit_text(msg_text, reply_markup=kb.as_markup(), parse_mode="HTML")
    except TelegramBadRequest: pass

# ================= Checker Menu =================
@router.message(F.text == "🔍 Checker")
async def btn_checker_menu(message: Message):
    if not check_sub_status(message.from_user.id): 
        return await show_packages_for_sub(message)
        
    uid = str(message.from_user.id)
    is_on = db["users_data"][uid].get("checker_on", False)
    
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="🔑 Login", callback_data="chk_login"),
                InlineKeyboardButton(text="🚪 LogOut", callback_data="chk_logout"))
    
    status_text = "🟢 ON" if is_on else "🔴 OFF"
    builder.row(InlineKeyboardButton(text=f"Status: {status_text}", callback_data="chk_toggle"))
    
    await message.answer("🔍 Checker Menu:", reply_markup=builder.as_markup())

@router.callback_query(F.data == "chk_toggle")
async def cb_chk_toggle(query: CallbackQuery):
    uid = str(query.from_user.id)
    current = db["users_data"][uid].get("checker_on", False)
    
    if not current:
        async with httpx.AsyncClient() as client:
            try:
                res = await client.post("http://localhost:3000/check", json={"userId": uid, "number": "123456789"}, timeout=5.0)
                if "error" in res.json():
                    return await query.answer("⚠️ আগে Login করুন!\nSession Not Found.", show_alert=True)
            except:
                return await query.answer("❌ Checker Server Offline!", show_alert=True)
                
    db["users_data"][uid]["checker_on"] = not current
    save_db()
    
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="🔑 Login", callback_data="chk_login"),
                InlineKeyboardButton(text="🚪 LogOut", callback_data="chk_logout"))
    
    status_text = "🟢 ON" if not current else "🔴 OFF"
    builder.row(InlineKeyboardButton(text=f"Status: {status_text}", callback_data="chk_toggle"))
    
    try: await query.message.edit_reply_markup(reply_markup=builder.as_markup())
    except TelegramBadRequest: pass

@router.callback_query(F.data == "chk_login")
async def cb_chk_login(query: CallbackQuery, state: FSMContext):
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="📱 Code", callback_data="chk_method_code"),
                InlineKeyboardButton(text="🔳 QR Code", callback_data="chk_method_qr"))
    builder.row(InlineKeyboardButton(text="❌ Cancel", callback_data="close_inline"))
    try: await query.message.edit_text("লগিন মেথড সিলেক্ট করুন:", reply_markup=builder.as_markup())
    except: pass

@router.callback_query(F.data == "chk_method_qr")
async def cb_chk_method_qr(query: CallbackQuery):
    uid = str(query.from_user.id)
    try: await query.message.edit_text("অপেক্ষা করুন, সেশন তৈরি হচ্ছে... ⏳")
    except TelegramBadRequest: pass
    
    async with httpx.AsyncClient() as client:
        try:
            await client.post("http://localhost:3000/start", json={"userId": uid}, timeout=10.0)
        except Exception:
            try: return await query.message.edit_text("❌ Checker Server Offline!")
            except: return
            
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="🔄 Refresh", callback_data="chk_ref_qr"))
    builder.row(InlineKeyboardButton(text="❌ Close", callback_data="close_inline"))
    await query.message.edit_text("QR কোডের জন্য Refresh বাটনে চাপ দিন:", reply_markup=builder.as_markup())

@router.callback_query(F.data == "chk_ref_qr")
async def cb_chk_ref_qr(query: CallbackQuery):
    uid = str(query.from_user.id)
    async with httpx.AsyncClient() as client:
        try:
            res = await client.get(f"http://localhost:3000/qr/{uid}", timeout=10.0)
            data = res.json()
            status = data.get("status")
            if status == "qr_ready":
                qr_string = data.get("qr")
                qr_url = f"https://api.qrserver.com/v1/create-qr-code/?size=300x300&data={urllib.parse.quote(qr_string)}"
                
                builder = InlineKeyboardBuilder()
                builder.row(InlineKeyboardButton(text="🔄 Refresh", callback_data="chk_ref_qr"))
                
                try: await query.message.delete()
                except: pass
                
                msg = await query.message.answer_photo(photo=qr_url, caption="আপনার WhatsApp থেকে স্ক্যান করুন।", reply_markup=builder.as_markup())
                asyncio.create_task(poll_login_success(msg, uid, "qr"))
                
            elif status == "ready_or_processing":
                await query.answer("প্রসেসিং হচ্ছে বা অলরেডি কানেক্টেড!", show_alert=True)
            else:
                await query.answer("এখনও রেডি হয়নি。\nএকটু পর আবার চাপ দিন।", show_alert=True)
        except Exception as e:
            await query.answer(f"Error: Server Offline", show_alert=True)

@router.callback_query(F.data == "chk_method_code")
async def cb_chk_method_code(query: CallbackQuery, state: FSMContext):
    await query.message.edit_text("আপনার WhatsApp নাম্বার দিন (কান্ট্রি কোড সহ, যেমন: 8801...):")
    await state.set_state(BotFSM.waiting_for_wa_number)

@router.message(StateFilter(BotFSM.waiting_for_wa_number))
async def process_wa_number(message: Message, state: FSMContext):
    if is_button_pressed(message.text): return await state.clear()
    uid = str(message.from_user.id)
    number = message.text.strip()
    msg = await message.answer("অপেক্ষা করুন, কোড রিকোয়েস্ট করা হচ্ছে... ⏳")
    await state.clear()
    
    async with httpx.AsyncClient() as client:
        try:
            await client.post("http://localhost:3000/start", json={"userId": uid, "phoneNumber": number}, timeout=10.0)
        except Exception:
            return await msg.edit_text("❌ Checker Server Offline!")
            
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="🔄 Refresh", callback_data="chk_ref_code"))
    builder.row(InlineKeyboardButton(text="❌ Close", callback_data="close_inline"))
    await msg.edit_text("Pairing Code এর জন্য Refresh বাটনে চাপ দিন:", reply_markup=builder.as_markup())

@router.callback_query(F.data == "chk_ref_code")
async def cb_chk_ref_code(query: CallbackQuery):
    uid = str(query.from_user.id)
    async with httpx.AsyncClient() as client:
        try:
            res = await client.get(f"http://localhost:3000/code/{uid}", timeout=10.0)
            data = res.json()
            status = data.get("status")
            if status == "code_ready":
                code = data.get("code")
                builder = InlineKeyboardBuilder()
                builder.row(InlineKeyboardButton(text="🔄 Refresh", callback_data="chk_ref_code"))
                
                try:
                    await query.message.edit_text(f"আপনার Pairing Code:\n\n`{code}`\n\nWhatsApp এ গিয়ে কোডটি বসান।", reply_markup=builder.as_markup(), parse_mode="Markdown")
                except: pass
                asyncio.create_task(poll_login_success(query.message, uid, "code"))
                
            elif status == "ready_or_processing":
                await query.answer("প্রসেসিং হচ্ছে বা অলরেডি কানেক্টেড!", show_alert=True)
            else:
                await query.answer("এখনও রেডি হয়নি。\nএকটু পর আবার চাপ দিন।", show_alert=True)
        except Exception as e:
            await query.answer(f"Error: Server Offline", show_alert=True)

@router.callback_query(F.data == "chk_logout")
async def cb_chk_logout(query: CallbackQuery):
    uid = str(query.from_user.id)
    async with httpx.AsyncClient() as client:
        try:
            await client.post("http://localhost:3000/logout", json={"userId": uid}, timeout=5.0)
            db["users_data"][uid]["checker_on"] = False
            save_db()
            
            builder = InlineKeyboardBuilder()
            builder.row(InlineKeyboardButton(text="🔑 Login", callback_data="chk_login"),
                        InlineKeyboardButton(text="🚪 LogOut", callback_data="chk_logout"))
            builder.row(InlineKeyboardButton(text="Status: 🔴 OFF", callback_data="chk_toggle"))
            try: await query.message.edit_reply_markup(reply_markup=builder.as_markup())
            except: pass
            
            await query.answer("✅ Successfully logged out from Checker!", show_alert=True)
        except Exception:
            await query.answer("❌ Checker Server Offline!", show_alert=True)

@router.message(F.text == "/fix_subs")
async def cmd_fix_subs(message: Message):
...     # শুধুমাত্র এডমিন এই কমান্ড ব্যবহার করতে পারবে
...     if message.from_user.id not in db["admins"]: 
...         return
...     
...     fixed_count = 0
...     fixed_uids = set()
...     
...     # সাবস্ক্রিপশন হিস্ট্রি উল্টো করে সাজাচ্ছি যাতে সর্বশেষ কেনা প্যাকেজটা আগে পায়
...     sorted_history = sorted(db.get("approved_subs_history", {}).items(), key=lambda x: x[0], reverse=True)
...     
...     for sub_id, info in sorted_history:
...         uid = str(info.get("uid"))
...         # প্যাকেজের নাম বড় হাতের অক্ষরে (Uppercase) করে নিচ্ছি স্পেস মুছে
...         pkg = str(info.get("pkg")).strip().upper() 
...         
...         # এই ইউজারের সময় একবার ফিক্স করা হয়ে গেলে স্কিপ করবে
...         if uid in fixed_uids:
...             continue 
...         
...         curr_end_str = db["users_data"].get(uid, {}).get("sub_end", "")
...         if not curr_end_str:
...             continue
...             
...         try:
...             dt = datetime.strptime(curr_end_str, "%Y-%m-%d %H:%M:%S")
...             days_to_remove = 0
...             
...             # আপনি ঠিক যে নামগুলো বলেছেন, সেগুলোই চেক করা হচ্ছে (বানান ভুল থাকলেও যেন কাজ করে)
...             if "5 DAY SUBSCRIPTION" in pkg or "5 DAY SUB SCRIPTION" in pkg:
...                 days_to_remove = 25
...             elif "10 DAY SUBSCRIPTION" in pkg or "10 DAY SUB SCRIPTION" in pkg:
...                 days_to_remove = 20
... 
... 
... 
... 
... 
... 
            
            if days_to_remove > 0:
                dt = dt - timedelta(days=days_to_remove)
                db["users_data"][uid]["sub_end"] = dt.strftime("%Y-%m-%d %H:%M:%S")
                fixed_uids.add(uid)
                fixed_count += 1
        except Exception as e:
            pass
            
    save_db()
    await message.answer(f"✅ কাজ শেষ! সর্বমোট {fixed_count} জন ইউজারের সাবস্ক্রিপশন থেকে অতিরিক্ত সময় কেটে নেওয়া হয়েছে।")


async def main():
    dp.include_router(router)
    print("Bot is fully active with ALL features running flawlessly...")
    
    await bot.delete_webhook(drop_pending_updates=True)
    
    asyncio.create_task(auto_login_task())
    asyncio.create_task(console_api_task())
    asyncio.create_task(acchub_console_task())

    asyncio.create_task(acchub_otp_task())

    asyncio.create_task(numsuccess_api_task(bot))
    asyncio.create_task(manual_otp_task(bot))
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
KeyboardInterrupt
KeyboardInterrupt
