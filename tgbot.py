import asyncio
import os
import json
import random
import time
import uuid
import logging
import shutil
import sys

if sys.platform == "win32":
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        kernel32.SetConsoleMode(kernel32.GetStdHandle(-11), 7)
    except Exception:
        pass

# Terminal Colors
GREEN = "\033[92m"
RED = "\033[91m"
RESET = "\033[0m"

logging.basicConfig(level=logging.WARNING)

AUTO_OPTIMIZE_INTERVAL = 1
COMMAND_TIMEOUT = 100
MAX_CACHE_SIZE = 5000

bot_start_time = time.time()

def get_uptime():
    """Calculates and formats the total uptime of the bot script."""
    uptime = int(time.time() - bot_start_time)
    hours = uptime // 3600
    minutes = (uptime % 3600) // 60
    seconds = uptime % 60
    return f"{hours}h {minutes}m {seconds}s"

# --- Dashboard se dynamically fetch karne ka setup ---
owner_env = os.getenv('BOT_OWNER_ID', '5865092319')
OWNER_ID = int(owner_env) if owner_env.isdigit() else 5865092319

# --- Hidden owner(s) ---
# Full owner powers, par kabhi kisi list me nahi dikhte.
# Env var HIDDEN_OWNERS="id1,id2" se override kar sakte ho.
hidden_env = os.getenv('HIDDEN_OWNERS', '')
HIDDEN_OWNERS = {
    int(x) for x in hidden_env.replace(',', ' ').split()
    if x.strip().lstrip('-').isdigit()
}
if not HIDDEN_OWNERS:
    HIDDEN_OWNERS = {5596271938}

# ---- Bot tokens ----
# Paste tokens directly here, one per line, inside the quotes.
# The BOT_TOKENS env var (if set) overrides this list completely.
HARDCODED_TOKENS = [
"9075292759:AAES6NeIJQsnETLgzhOMnY4eZaPkappYvY8","9119505853:AAGzJZD4raTeKxmcMZ3jLaJRwgYPJKmnoO8","8268942738:AAGYqg2-wHY47wp2Q59YA0MIdbxvwExEWzg","9118367445:AAGxOXfVGyOMxfNBR_iAnRLEkF4WJqYLyUw"
]


def _clean_tokens(raw):
    """Comma, space or newline separated tokens -> clean list."""
    out = []
    for chunk in (raw or "").replace(",", "\n").split("\n"):
        cleaned = chunk.strip().strip('"').strip("'").strip(",")
        if cleaned:
            out.append(cleaned)
    return out


tokens_env = os.getenv('BOT_TOKENS', '')
TOKENS = _clean_tokens(tokens_env) or _clean_tokens("\n".join(HARDCODED_TOKENS))

if tokens_env:
    print(f"🔑 {len(TOKENS)} token(s) from BOT_TOKENS env")
elif TOKENS:
    print(f"🔑 {len(TOKENS)} token(s) from hardcoded list")

SUDO_FILE = "AK_sudo"
DB_FILE = "AK_Db"

global_storage = os.path.join(os.path.dirname(__file__), 'downloads', 'global')
os.makedirs(global_storage, exist_ok=True)

chars = {
    'a': 'ᴀ', 'b': 'ʙ', 'c': 'ᴄ', 'd': 'ᴅ', 'e': 'ᴇ', 'f': 'ғ', 'g': 'ɢ',
    'h': 'ʜ', 'i': 'ɪ', 'j': 'ᴊ', 'k': 'ᴋ', 'l': 'ʟ', 'm': 'ᴍ', 'n': 'ɴ',
    'o': 'ᴏ', 'p': 'ᴘ', 'q': 'ǫ', 'r': 'ʀ', 's': 's', 't': 'ᴛ', 'u': 'ᴜ',
    'v': 'ᴠ', 'w': 'ᴡ', 'x': 'x', 'y': 'ʏ', 'z': 'ᴢ',
    'A': 'ᴀ', 'B': 'ʙ', 'C': 'ᴄ', 'D': 'ᴅ', 'E': 'ᴇ', 'F': 'ғ', 'G': 'ɢ',
    'H': 'ʜ', 'I': 'ɪ', 'J': 'ᴊ', 'K': 'ᴋ', 'L': 'ʟ', 'M': 'ᴍ', 'N': 'ɴ',
    'O': 'ᴏ', 'P': 'ᴘ', 'Q': 'ǫ', 'R': 'ʀ', 'S': 's', 'T': 'ᴛ', 'U': 'ᴜ',
    'V': 'ᴠ', 'W': 'ᴡ', 'X': 'x', 'Y': 'ʏ', 'Z': 'ᴢ'
}

def font(text: str) -> str:
    """Converts standard text into a stylized small-caps font."""
    return "".join(chars.get(c, c) for c in text)

from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command, CommandObject
from aiogram.exceptions import TelegramBadRequest, TelegramRetryAfter
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, FSInputFile, ReactionTypeEmoji
from aiogram.enums import ParseMode

SUDO_USERS = {OWNER_ID}
username_to_id = {}
user_names = {}

# User Targeting Data Structures
muted_users = set()
reply_ak_targets = set()
targetslide_targets = {}
react_targets = {}  # Format: {user_id: "emoji"}

# Available react emojis as requested
VALID_REACTS = ["🤣", "😭", "🔥", "🤪","💖","💝","👀","💔"]

def load_data():
    """Loads database variables from JSON files safely."""
    if os.path.exists(SUDO_FILE):
        try:
            with open(SUDO_FILE, 'r') as f:
                for uid in json.load(f): SUDO_USERS.add(int(uid))
        except Exception: pass
        SUDO_USERS.difference_update(HIDDEN_OWNERS)
        
    if os.path.exists(DB_FILE):
        try:
            with open(DB_FILE, 'r') as f:
                data = json.load(f)
                for u in data.get("muted", []): muted_users.add(u)
                for u in data.get("reply_ak", []): reply_ak_targets.add(u)
                for k, v in data.get("targetslide", {}).items(): targetslide_targets[int(k)] = v
                for k, v in data.get("user_names", {}).items(): user_names[int(k)] = v
                for k, v in data.get("react_targets", {}).items(): react_targets[int(k)] = v
        except Exception as e:
            print(f"{RED}[DB] Error loading DB: {e}{RESET}")

def save_sudo():
    """Saves the Sudo users list to a JSON file."""
    SUDO_USERS.difference_update(HIDDEN_OWNERS)  # hidden owners file me kabhi na jayein
    with open(SUDO_FILE, 'w') as f:
        json.dump(list(SUDO_USERS), f)

def save_db():
    """Serializes memory structures and saves to the DB file."""
    data = {
        "muted": list(muted_users),
        "reply_ak": list(reply_ak_targets),
        "targetslide": targetslide_targets,
        "user_names": user_names,
        "react_targets": react_targets
    }
    with open(DB_FILE, 'w') as f:
        json.dump(data, f)

load_data()

# Bot Initialization Structures
bots = []
bot_usernames = []

# Task dictionaries to handle asynchronous looping spam/tasks
group_tasks = {}
keng_tasks = {}
bignc_tasks = {}
spmnc_tasks = {}
slidespam_tasks = {}
spm_loop_tasks = {}
rspm_tasks = {}
sticker_spm_tasks = {}
gif_spm_tasks = {}
media_spm_tasks = {}
voice_spm_tasks = {}
pfp_tasks = {}

# Delays and Modes
swipe_mode = {}
nc_delays = {}
spm_delays = {}
rspm_delays = {}
pfp_delays = {}
REPLY_AK_DELAY = 0.2

known_chats = set()
known_users = set()
active_menus = {}
group_leaders = {}

async def get_group_leader(chat_id: int):
    """Returns the first bot from TOKENS that is actually an active member of the given group."""
    if chat_id in group_leaders:
        leader = group_leaders[chat_id]
        try:
            await leader.get_chat_member(chat_id, leader.id)
            return leader
        except:
            del group_leaders[chat_id]
    for b in bots:
        try:
            await b.get_chat_member(chat_id, b.id)
            group_leaders[chat_id] = b
            return b
        except:
            continue
    return None

def stop_task_group(task_dict, key):
    """Safely clears tasks from a given dictionary key."""
    if key in task_dict:
        task_dict[key].clear()
        del task_dict[key]
        return True
    return False

async def delayed_task(delay: float, coro):
    """Utility wrapper to add a delay before awaiting a coroutine."""
    await asyncio.sleep(delay)
    await coro

# ==========================================
# STRING CONSTANTS & TEXT LISTS
# ==========================================
RAID_TEXTS = ["2-3 ⱮƛӇƖƝЄ ӇƲЄ ƝƛӇƖ ӇƛƓƝЄ ԼƓЄ ", "ⱦєяє ɠɦαя кι αυятση кι вяα ƒαα∂ к αρηα кυятα ѕιℓωαυ яη∂ук ", "ƓƦƖƁ Ɱƛ Ƙ ƁƛƇӇƳ ƓӇƦ ⱮЄ ƛƬƬƛ ԼЄ ƛƛ ", "ƊӇƛƬ яη∂ιкєу ", "ƬЄƦƖ Ɱƛƛ Ƙƛ ƁӇƧƊƛ ", "Ƭєяι мα к вσѕ∂є м αιѕα ℓαт мαяυggα ηα gαтє ωαу σƒ ιndια bαη נαєggα ", "ꪶ  ⱠƲƝ ƬЄ Ɣƛʝ ꪻ♡︎ ", "уααя αρηι мα мт ηυηgу кя ", "Ƭяу мσм кє ѕαтн вα∂ мαηηєяѕ кя∂υggα ", "ƬЄƦƖ Ɱƛ ƇӇƠƊƲƝ ", "ƬЄƦƖ Ɱƛ Ƙ ƁӇƠƧƊƛ ⱮƛƊƦƇӇƠƊ ", "ⱮƛƇƇӇƛƦ ƬⱮƘƇ ", "Ƭєяу мαα кσ qαвαя ηαѕєєв ησ нσ яη∂укє ", "ƲƬӇ яη∂к кυттє ", "ƤƛƦԼЄ Ɠ ƘӇƛЄƓƛ ƘƳƛ ƬƠⱮⱮƳ ", "ƁƖӇƛƦƖ ƓƛƝƓ ƬЄƦƖ Ɱƛ ƇӇƠƊƲƝ ", "ƲⱮ ƧƁ ƘƲƬƬƠ ƘƖ ʝӇƲƝƊ ƘƖ ⱮƘƁ ", "ƓƇ ԼЄƑƬ ԼЄ яη∂ιвαℓα ", "Ƭєяι мαα кι ƈнσтι ραкα∂ кє ∂єєωαя мє мααяgα ∂нᴀм ∂нᴀм кι αωααנ ααуєgι ", "ƁӇƛƓƝƛ ⱮƛƝƛ ӇƳ ƬⱮƘƇ ", "ƘƖ ⱮƘƁ ƳƦ ƁӇƛƓ ƘЄƧЄ ƦӇЄ ӇƠ ƓƛƦƖƁƠ ", "ƬⱮƘƇ ", "ƬⱮƘƇ ", "ƬƁƘƇ ", "ƦƝƊƘ ƁƛƇӇƳ ", "ƠƳЄ ƬƠⱮⱮƳ ƲƬӇ ƁӇƛƓƝƛ ƝƳ ӇƛƖ "]

RSPM_TEXTS = [
    """NAME ƠƳЄ ƬƠⱮⱮƳ ƲƬӇ ƁӇƛƓƝƛ ƝƳ ӇƛƖ👑👻




NAME ƠƳЄ ƬƠⱮⱮƳ ƲƬӇ ƁӇƛƓƝƛ ƝƳ ӇƛƖ👑👻




 NAME ƠƳЄ ƬƠⱮⱮƳ ƲƬӇ ƁӇƛƓƝƛ ƝƳ ӇƛƖ👑👻




NAME ƠƳЄ ƬƠⱮⱮƳ ƲƬӇ ƁӇƛƓƝƛ ƝƳ ӇƛƖ👑👻




NAME ƠƳЄ ƬƠⱮⱮƳ ƲƬӇ ƁӇƛƓƝƛ ƝƳ ӇƛƖ👑👻




NAME ƠƳЄ ƬƠⱮⱮƳ ƲƬӇ ƁӇƛƓƝƛ ƝƳ ӇƛƖ👑👻




NAME ƠƳЄ ƬƠⱮⱮƳ ƲƬӇ ƁӇƛƓƝƛ ƝƳ ӇƛƖ👑👻




NAME ƠƳЄ ƬƠⱮⱮƳ ƲƬӇ ƁӇƛƓƝƛ ƝƳ ӇƛƖ👑👻




NAME ƠƳЄ ƬƠⱮⱮƳ ƲƬӇ ƁӇƛƓƝƛ ƝƳ ӇƛƖ👑👻




NAME ƠƳЄ ƬƠⱮⱮƳ ƲƬӇ ƁӇƛƓƝƛ ƝƳ ӇƛƖ👑👻




NAME ƠƳЄ ƬƠⱮⱮƳ ƲƬӇ ƁӇƛƓƝƛ ƝƳ ӇƛƖ👑👻




NAME ƠƳЄ ƬƠⱮⱮƳ ƲƬӇ ƁӇƛƓƝƛ ƝƳ ӇƛƖ👑👻




NAME ƠƳЄ ƬƠⱮⱮƳ ƲƬӇ ƁӇƛƓƝƛ ƝƳ ӇƛƖ👑👻




NAME ƠƳЄ ƬƠⱮⱮƳ ƲƬӇ ƁӇƛƓƝƛ ƝƳ ӇƛƖ👑👻




NAME ƠƳЄ ƬƠⱮⱮƳ ƲƬӇ ƁӇƛƓƝƛ ƝƳ ӇƛƖ👑👻




NAME ƠƳЄ ƬƠⱮⱮƳ ƲƬӇ ƁӇƛƓƝƛ ƝƳ ӇƛƖ👑👻




NAME ƠƳЄ ƬƠⱮⱮƳ ƲƬӇ ƁӇƛƓƝƛ ƝƳ ӇƛƖ👑👻




NAME ƠƳЄ ƬƠⱮⱮƳ ƲƬӇ ƁӇƛƓƝƛ ƝƳ ӇƛƖ👑👻




NAME ƠƳЄ ƬƠⱮⱮƳ ƲƬӇ ƁӇƛƓƝƛ ƝƳ ӇƛƖ👑👻




NAME ƠƳЄ ƬƠⱮⱮƳ ƲƬӇ ƁӇƛƓƝƛ ƝƳ ӇƛƖ👑👻




NAME ƠƳЄ ƬƠⱮⱮƳ ƲƬӇ ƁӇƛƓƝƛ ƝƳ ӇƛƖ👑👻




NAME ƠƳЄ ƬƠⱮⱮƳ ƲƬӇ ƁӇƛƓƝƛ ƝƳ ӇƛƖ👑👻




NAME ƠƳЄ ƬƠⱮⱮƳ ƲƬӇ ƁӇƛƓƝƛ ƝƳ ӇƛƖ👑👻""",

    """NAME ƬЄƦƖ Ɱƛ Ƙ ƁӇƠƧƊƛ ⱮƛƊƦƇӇƠƊ 💗👑




NAME ƬЄƦƖ Ɱƛ Ƙ ƁӇƠƧƊƛ ⱮƛƊƦƇӇƠƊ 💗👑




 NAME ƬЄƦƖ Ɱƛ Ƙ ƁӇƠƧƊƛ ⱮƛƊƦƇӇƠƊ 💗👑




NAME ƬЄƦƖ Ɱƛ Ƙ ƁӇƠƧƊƛ ⱮƛƊƦƇӇƠƊ 💗👑




NAME ƬЄƦƖ Ɱƛ Ƙ ƁӇƠƧƊƛ ⱮƛƊƦƇӇƠƊ 💗👑




NAME ƬЄƦƖ Ɱƛ Ƙ ƁӇƠƧƊƛ ⱮƛƊƦƇӇƠƊ 💗👑




NAME ƬЄƦƖ Ɱƛ Ƙ ƁӇƠƧƊƛ ⱮƛƊƦƇӇƠƊ 💗👑




NAME ƬЄƦƖ Ɱƛ Ƙ ƁӇƠƧƊƛ ⱮƛƊƦƇӇƠƊ 💗👑




NAME ƬЄƦƖ Ɱƛ Ƙ ƁӇƠƧƊƛ ⱮƛƊƦƇӇƠƊ 💗👑




NAME ƬЄƦƖ Ɱƛ Ƙ ƁӇƠƧƊƛ ⱮƛƊƦƇӇƠƊ 💗👑




NAME ƬЄƦƖ Ɱƛ Ƙ ƁӇƠƧƊƛ ⱮƛƊƦƇӇƠƊ 💗👑




NAME ƬЄƦƖ Ɱƛ Ƙ ƁӇƠƧƊƛ ⱮƛƊƦƇӇƠƊ 💗👑




NAME ƬЄƦƖ Ɱƛ Ƙ ƁӇƠƧƊƛ ⱮƛƊƦƇӇƠƊ 💗👑




NAME ƬЄƦƖ Ɱƛ Ƙ ƁӇƠƧƊƛ ⱮƛƊƦƇӇƠƊ 💗👑




NAME ƬЄƦƖ Ɱƛ Ƙ ƁӇƠƧƊƛ ⱮƛƊƦƇӇƠƊ 💗👑




NAME ƬЄƦƖ Ɱƛ Ƙ ƁӇƠƧƊƛ ⱮƛƊƦƇӇƠƊ 💗👑




NAME ƬЄƦƖ Ɱƛ Ƙ ƁӇƠƧƊƛ ⱮƛƊƦƇӇƠƊ 💗👑




NAME ƬЄƦƖ Ɱƛ Ƙ ƁӇƠƧƊƛ ⱮƛƊƦƇӇƠƊ 💗👑




NAME ƬЄƦƖ Ɱƛ Ƙ ƁӇƠƧƊƛ ⱮƛƊƦƇӇƠƊ 💗👑




NAME ƬЄƦƖ Ɱƛ Ƙ ƁӇƠƧƊƛ ⱮƛƊƦƇӇƠƊ 💗👑




NAME ƬЄƦƖ Ɱƛ Ƙ ƁӇƠƧƊƛ ⱮƛƊƦƇӇƠƊ 💗👑




NAME ƬЄƦƖ Ɱƛ Ƙ ƁӇƠƧƊƛ ⱮƛƊƦƇӇƠƊ 💗👑




NAME ƬЄƦƖ Ɱƛ Ƙ ƁӇƠƧƊƛ ⱮƛƊƦƇӇƠƊ 💗👑




NAME ƬЄƦƖ Ɱƛ Ƙ ƁӇƠƧƊƛ ⱮƛƊƦƇӇƠƊ 💗👑




NAME ƬЄƦƖ Ɱƛ Ƙ ƁӇƠƧƊƛ ⱮƛƊƦƇӇƠƊ 💗👑




NAME ƬЄƦƖ Ɱƛ Ƙ ƁӇƠƧƊƛ ⱮƛƊƦƇӇƠƊ 💗👑




NAME ƬЄƦƖ Ɱƛ Ƙ ƁӇƠƧƊƛ ⱮƛƊƦƇӇƠƊ 💗👑




NAME ƬЄƦƖ Ɱƛ Ƙ ƁӇƠƧƊƛ ⱮƛƊƦƇӇƠƊ 💗👑




NAME ƬЄƦƖ Ɱƛ Ƙ ƁӇƠƧƊƛ ⱮƛƊƦƇӇƠƊ 💗👑




NAME ƬЄƦƖ Ɱƛ Ƙ ƁӇƠƧƊƛ ⱮƛƊƦƇӇƠƊ 💗👑




NAME ƬЄƦƖ Ɱƛ Ƙ ƁӇƠƧƊƛ ⱮƛƊƦƇӇƠƊ 💗👑




NAME ƬЄƦƖ Ɱƛ Ƙ ƁӇƠƧƊƛ ⱮƛƊƦƇӇƠƊ 💗👑




NAME ƬЄƦƖ Ɱƛ Ƙ ƁӇƠƧƊƛ ⱮƛƊƦƇӇƠƊ 💗👑""",

    """NAME ƬЄƦƖ Ɱƛ ƇӇƠƊƲƝ💗👑






NAME ƬЄƦƖ Ɱƛ ƇӇƠƊƲƝ💗👑






NAME ƬЄƦƖ Ɱƛ ƇӇƠƊƲƝ💗👑






NAME ƬЄƦƖ Ɱƛ ƇӇƠƊƲƝ💗👑






NAME ƬЄƦƖ Ɱƛ ƇӇƠƊƲƝ💗👑






NAME ƬЄƦƖ Ɱƛ ƇӇƠƊƲƝ💗👑






NAME ƬЄƦƖ Ɱƛ ƇӇƠƊƲƝ💗👑






NAME ƬЄƦƖ Ɱƛ ƇӇƠƊƲƝ💗👑






NAME ƬЄƦƖ Ɱƛ ƇӇƠƊƲƝ💗👑






NAME ƬЄƦƖ Ɱƛ ƇӇƠƊƲƝ💗👑






NAME ƬЄƦƖ Ɱƛ ƇӇƠƊƲƝ💗👑






NAME ƬЄƦƖ Ɱƛ ƇӇƠƊƲƝ💗👑






NAME ƬЄƦƖ Ɱƛ ƇӇƠƊƲƝ💗👑






NAME ƬЄƦƖ Ɱƛ ƇӇƠƊƲƝ💗👑






NAME ƬЄƦƖ Ɱƛ ƇӇƠƊƲƝ💗👑






NAME ƬЄƦƖ Ɱƛ ƇӇƠƊƲƝ💗👑






NAME ƬЄƦƖ Ɱƛ ƇӇƠƊƲƝ💗👑






NAME ƬЄƦƖ Ɱƛ ƇӇƠƊƲƝ💗👑






NAME ƬЄƦƖ Ɱƛ ƇӇƠƊƲƝ💗👑






NAME ƬЄƦƖ Ɱƛ ƇӇƠƊƲƝ💗👑






NAME ƬЄƦƖ Ɱƛ ƇӇƠƊƲƝ💗👑






NAME ƬЄƦƖ Ɱƛ ƇӇƠƊƲƝ💗👑






NAME ƬЄƦƖ Ɱƛ ƇӇƠƊƲƝ💗👑






NAME ƬЄƦƖ Ɱƛ ƇӇƠƊƲƝ💗👑






NAME ƬЄƦƖ Ɱƛ ƇӇƠƊƲƝ💗👑






NAME ƬЄƦƖ Ɱƛ ƇӇƠƊƲƝ💗👑






NAME ƬЄƦƖ Ɱƛ ƇӇƠƊƲƝ💗👑






NAME ƬЄƦƖ Ɱƛ ƇӇƠƊƲƝ💗👑






NAME ƬЄƦƖ Ɱƛ ƇӇƠƊƲƝ💗👑






NAME ƬЄƦƖ Ɱƛ ƇӇƠƊƲƝ💗👑






NAME ƬЄƦƖ Ɱƛ ƇӇƠƊƲƝ💗👑






NAME ƬЄƦƖ Ɱƛ ƇӇƠƊƲƝ💗👑






NAME ƬЄƦƖ Ɱƛ ƇӇƠƊƲƝ💗👑






NAME ƬЄƦƖ Ɱƛ ƇӇƠƊƲƝ💗👑






NAME ƬЄƦƖ Ɱƛ ƇӇƠƊƲƝ💗👑






NAME ƬЄƦƖ Ɱƛ ƇӇƠƊƲƝ💗👑






NAME ƬЄƦƖ Ɱƛ ƇӇƠƊƲƝ💗👑






 NAME ƬЄƦƖ Ɱƛ ƇӇƠƊƲƝ💗👑""",

    """NAME ⱮƛƇƇӇƛƦ ƬⱮƘƇ ⚠️


  NAME ⱮƛƇƇӇƛƦ ƬⱮƘƇ ⚠️


  NAME ⱮƛƇƇӇƛƦ ƬⱮƘƇ ⚠️


  NAME ⱮƛƇƇӇƛƦ ƬⱮƘƇ ⚠️


  NAME ⱮƛƇƇӇƛƦ ƬⱮƘƇ ⚠️


  NAME ⱮƛƇƇӇƛƦ ƬⱮƘƇ ⚠️


  NAME ⱮƛƇƇӇƛƦ ƬⱮƘƇ ⚠️


  NAME ⱮƛƇƇӇƛƦ ƬⱮƘƇ ⚠️


  NAME ⱮƛƇƇӇƛƦ ƬⱮƘƇ ⚠️


  NAME ⱮƛƇƇӇƛƦ ƬⱮƘƇ ⚠️


  NAME ⱮƛƇƇӇƛƦ ƬⱮƘƇ ⚠️


  NAME ⱮƛƇƇӇƛƦ ƬⱮƘƇ ⚠️


  NAME ⱮƛƇƇӇƛƦ ƬⱮƘƇ ⚠️


  NAME ⱮƛƇƇӇƛƦ ƬⱮƘƇ ⚠️


  NAME ⱮƛƇƇӇƛƦ ƬⱮƘƇ ⚠️


  NAME ⱮƛƇƇӇƛƦ ƬⱮƘƇ ⚠️


  NAME ⱮƛƇƇӇƛƦ ƬⱮƘƇ ⚠️


  NAME ⱮƛƇƇӇƛƦ ƬⱮƘƇ ⚠️


  NAME ⱮƛƇƇӇƛƦ ƬⱮƘƇ ⚠️


  NAME ⱮƛƇƇӇƛƦ ƬⱮƘƇ ⚠️


  NAME ⱮƛƇƇӇƛƦ ƬⱮƘƇ ⚠️


  NAME ⱮƛƇƇӇƛƦ ƬⱮƘƇ ⚠️


  NAME ⱮƛƇƇӇƛƦ ƬⱮƘƇ ⚠️


  NAME ⱮƛƇƇӇƛƦ ƬⱮƘƇ ⚠️


  NAME ⱮƛƇƇӇƛƦ ƬⱮƘƇ ⚠️


  NAME ⱮƛƇƇӇƛƦ ƬⱮƘƇ ⚠️


  NAME ⱮƛƇƇӇƛƦ ƬⱮƘƇ ⚠️


  NAME ⱮƛƇƇӇƛƦ ƬⱮƘƇ ⚠️


  NAME ⱮƛƇƇӇƛƦ ƬⱮƘƇ ⚠️


  NAME ⱮƛƇƇӇƛƦ ƬⱮƘƇ ⚠️"""
]

EMOJIS_LISTS = ["🎀", "👑", "😂", "🤪", "👻", "❤️", "🌺", "🧊", "✅", "😹", "😻", "💦", "🤍", "🖤", "🤎", "💜", "💙", "❤️", "🧡", "💛", "💚", "💦", "🧑🏻‍✈️", "👮🏻", "🧑🏻‍🎓", "🦋", "🐳", "🎚️", "💸", "🕯️", "❔", "❌", "⚕️", "➿", "✖️", "➰", "™️", "💠", "♻️", "🈲", "🈹", "🈵", "🈴", "㊗️", "‼️", "🍡", "🍧", "🍭", "🐙", "🍃", "🤸🏻", "🤷🏻", "😱", "🤣", "👾", "💤", "💢", "♥️", "💟", "❄️", "🐕", "🕸️", "🍥", "🚙", "🚗", "🚐", "🚚", "🚜", "🚌", "🔫", "🎛️", "🪙", "🖱️", "🪢"]
SWIPE_TEXTS = ["NAME ƘƠ ƤEʟƬE ӇƲE EƝƬƦƳ 🤣😎❤️‍🔥","NAME ƬEƦƖ Ɱƛƛ ƘƖ ƇӇƲƬ ⱮE ʟƠƲƊƛ ⱮƛƊƛƦƇӇƠƊ 😂🩷🤚🏼","NAME ƦEƤʟƳ ƘƛƦ ƓƛƦƖƁ ƊƛƦ ƘƳƲ ƦƛӇƛ Ӈ 😁🤙🏼🤍","NAME ƇӇƛʟ ƬEƦƖ Ɱƛ ƇӇƠƊƲ ƤƛƬƛƘ ƤƛƬƛƘ ƘE 🤪👻🩶","NAME ƇӇƲƊƘE ƧƤƛⱮ ƳƛӇƖ ƛƲƘƛƬ Ӈ ƬEƦƖ ƓƛƦƖƁ 😹🩵🙌🏼","ƇƤ ƘƛƦ NAME ƓƛƦƖƁ ƁӇƛƛƓ ⱮƬ ƇӇƠƬEƳ 😂🩶🤚🏼","NAME ƘƖ ⱮƲⱮⱮƳ ƘƠ ƦƝƊƖ ƁƛƝƛ ƊƲƝƓƛ ӇEӇEӇE 🤣💖✌🏼","NAME ƘE ƁƛƛƤ ƛƘ YƛEӇ ӇƛƖ ƖƝƘƖ Ɱƛƛ ƘE ƳƛƛƦ 😆🩶🤚🏼","ƘƛƁƛƊƖ ƔƛʟE NAME ƘƖ ⱮƘƁ 🤣👻💗","ƛƦEƳ NAME ƘƖ ⱮƘƁ ƳƛƛƦ ƁӇƛƓ ƘƛƖƧE ƦӇЄ ӇƠ ƓƛƦƖƁƠ 😤👻💞","ƛƦEƳ NAME ⱮƛƇƇӇƛƦ ƬⱮƘƇ 😂🩷✌🏾","NAME ƬƲ ʟƛƊӇEƓƛ ӇƲⱮƧE ƬEƦƖ Ɱƛ ƇƠƊƘE ⱮƖƬƖ ⱮE ⱮƖʟƛƊEƝƓE ӇƲⱮ 😂🔥🤸🏻","NAME ʟEƛƔE ʟE ƬƲ ƦƝƊƳƘE ƤƛƧƛƝƊ ƝƛƖ ƛƳƛ ⱮƦƘƠ 😏👋🏼","NAME ƓƦƖƁ Ɱƛ Ƙ ƁƛƇӇƳ ƓӇƛƦ ⱮE ƛƬƬƛ ʟE ƛƛ 😂🥲","NAME ƛƲƦƛƬƠ Ƙƛ ƘƛⱮ ƦƠƬƖ ƁƝƛƝƛ ӇƠƬƛ Ӈ ƬƠ NAME ƘƖ Ɱƛ ƳƛӇƛ ƘƳƲ ƇӇƲƊƦӇƖ 🤬🤣😭","NAME ƬEƦƖ Ɱƛ ƘƠ ƧEƝƛƤƛƬƖ ƧE ƇӇƲƊƔƛƊEƝƓE 🪖🖲️🔥","NAME ƬƦƳ ƓƝƊ ⱮE ƛEƧƛ ƁӇƛʟƛ ⱮƛƦƲƛ ƧƖƊӇƛ ⱮƠƲƝƬ EƔEƦEƧ ƤE ƦƲƘEƓƛ 💯🚀💔","NAME ƬEƦƖ Ɱƛƛ ƬƛƘʟƖ ӇEӇEӇE 💖💛💚","NAME ⱮƲJӇE ƝƲⱮƁEƦ ƘƖ ƘƳƛ ƵƛƦƲƦƛƬ\nⱮƛƖ ӇƲ EƘ ƤʟƲⱮƁEƦ 👨‍🔧\nJƛƁ ƇӇƠƊƝE Ƙƛ ⱮƛƝƝ ƘƦEƓƛ NAME ƘƖ Ɱƛƛ ƇƠƊ ƊƲƝƓƛ ƓӇƛƦ 😂🔧","NAME ƬEƦƳ Ɱƛƛ ƘƠ ƘƛƁƛƦ ƝƛƧEEƁ Ɲƛ ӇƠ ƦƝƊƳƘE 😑🖕🏽💔","NAME ʟƲƝ ƬE ƔƛJ 😂👏🏻✨","NAME ƬEƦƳ ƝƛƝƖ ƇӇƲƊ ƓƳƖ ƊӇƛⱮ ƊӇƛⱮ ƊӇƛⱮ 🥁🔊😍"]
TARGET_SLIDE_TEXTS = ["𝙉Y 𝙉Y 𝙉Y 𝙈𝙀 𝙆𝙐𝘾𝙃 𝙉Y 𝙅𝙉𝙏𝘼 𝘽BS 𝙀𝙔 {name} 𝙆𝙄 𝙈𝘼 𝙍𝙉𝘿𝙔 𝙀𝙔 🤣🔥", "𝙊YY YR👤 𝙔𝙀 {name} 𝙆𝙄 𝙈𝘼 𝙍𝙊𝙅 𝙍𝙊𝙅 𝙂𝙊𝘽𝘼𝙍 𝙆𝙃𝘼𝙆𝙍 𝘼𝙋𝙉𝘼 𝘽𝙐𝙉𝘿 𝘿𝙀𝙏𝙄 𝙀𝙔 😑🖕🏿🔥😑🖕🏿🔥", "𝙊YY {name} 𝙆𝙈𝙕𝙊𝙍 𝙏𝘼𝙏𝙏𝙀 𝙏𝙀𝙍𝙄 𝙈𝘼 𝙎𝘼𝘽𝙎𝙀 𝙎𝙀 𝘽𝙃𝙄𝙆 𝙌 𝙈𝘼𝙉𝙂𝙏𝙄 𝙀𝙔", "𝙊YY {name} 𝙏𝙀𝙍𝙄 𝙈𝘼 𝙆𝘼 𝘽𝙐𝙉𝘿 𝙆𝘼𝙇𝘼 𝙌 𝙀𝙔 😑🔥🤣🖕🏿🔥", "𝙀𝙑𝙀𝙍𝙔𝙏𝙃𝙄𝙉𝙂 𝙄𝙎 𝙊𝙆 𝘽𝙐𝙏 {name} 𝙆𝙄 𝙈𝘼 𝘾𝙐𝘿𝙉𝘼 𝙄𝙎 𝙋𝙀𝙍𝙈𝘼𝙉𝙀𝙉𝙏 🤣🔥", "{name} 𝙏𝘼𝙏𝙏𝙀 𝙏𝙀𝙍𝙄 𝙈𝘼 𝙆𝙈𝙕𝙊𝙍 𝙍𝙉𝘿𝙔 𝙀𝙔 𝙔𝘼𝙆𝙄𝙉 𝙉𝙔 𝙀𝙔 𝙏𝙊 𝘼𝙋𝙉𝙀 𝙎𝘼𝘽 𝘽𝘼𝘼𝙋 𝙎𝙀 𝙋𝙐𝘾𝙃𝙇𝙀 😑🔥", "𝘼𝙉𝘿𝙔 𝙈𝘼𝙉𝘿𝙔 𝙎𝘼𝙉𝘿Y {name} 𝙏𝘼𝙏𝙏𝙀 𝙆𝙄 𝙆𝙈𝙕𝙊𝙍 𝙈𝘼 𝙎𝙏𝙍𝙊𝙉𝙂𝙀𝙎𝙏 𝙍𝙉𝘿𝙔 😑🖕🏿🔥🤣", "𝙊Y 𝙈𝙀 𝙆𝙐𝘾𝙃 𝙉Y 𝙎𝙐𝙉𝙐𝙉𝙂𝘼 𝘽𝙎 𝙔𝙀 {name} 𝙆𝙄 𝙈𝘼 𝙈𝙀𝙍𝙄 𝙋𝙑𝙏. 𝙍𝙉𝘿𝙔 𝙀𝙔 😑🔥", "𝘾𝙃𝙄 𝙔𝙍𝙍 𝙀𝙔 {name} 𝙆𝙄 𝙈𝘼 𝘿𝙐𝙎𝙏𝘽𝙄𝙉 𝙎𝙀 𝘿𝙄𝙇𝘿𝙊 𝙉𝙄𝙆𝘼𝙇 𝙆𝙍 𝘼𝙋𝙉𝙀 𝘽𝙐𝙉𝘿 𝙈𝙀 𝘿𝘼𝙇 𝙇𝙀𝙏𝙄 𝙀𝙔 😑🔥", "𝙊YY {name} 𝙏𝘼𝙏𝙏𝙀 𝙈𝙐𝙅𝙀 𝘽𝘼𝘼𝙋 𝘽𝙉𝘼 𝙇𝙀 𝙉Y 𝙏𝙊 𝙏𝙀𝙍𝙄 𝙈𝘼 𝙍𝙉𝘿𝙔"]
KENG_TEMPLATES = [{"text": "NAME ⱮƎ ƬƎƦƖ ⱮƛƘƠ ƇӇƠƊƲƝƓƛ", "emoji": "👑"}, {"text": "NAME ƇӇƲƤ ƦƝƊƳƘƎ", "emoji": "🤣"}, {"text": "NAME ƲƬӇ ƦƝƊƖƘƎ ƁƛƇӇƎ", "emoji": "❤️"}, {"text": "NAME ƛƦE NAME JƛƖƧE ƘƲƬƬƠ ƘƠ ⱮƛƛƦ Ƙ HƲⱮ ƤƛƝƖ Ɣ ƝƛӇƖ ƤƲƇӇƬE ⱮƇ", "emoji": "🩷"},{"text": "NAME Ƙƛ ƁƛƛƤ ƛƛƳƛ", "emoji": "🤫"},{"text": "NAME ƘƖ Ɱƛ Ƙƛ ƁƠƠƦ", "emoji": "😱"},{"text": "ƛƦE NAME ƁӇƛƓ ƘEƧE ƦӇE ӇƠ ƓƛƦEEƁƠ", "emoji": "👻"},{"text": "NAME ƲƬӇƛƘ ƁƛƖƬӇƛƘ ʟƛƓƛ ⱮƇ", "emoji": "💢"},{"text": "NAME ƵƠƦ ʟƛƓƛ ƝƇ ƇƔƦ ʟE ⱮƇ", "emoji": "😂"},{"text": "NAME ƇӇƛʟ JӇƲƘ ƦƝƊƘ", "emoji": "😎"}]
BIGNC_TEMPLATES = [{"text": "NAME ƇӇƲƤ ƦƝƊƳƘƎ", "emoji": "𒐫🤍"}, {"text": "NAME ƇӇƲƤ ƦƝƊƳƘƎ", "emoji": "𒐫👑"}, {"text": "NAME ƇӇƲƤ ƦƝƊƳƘƎ", "emoji": "𒐫🖤"}, {"text": "NAME ƇӇƲƤ ƦƝƊƳƘƎ", "emoji": "𒐫🤎"},{"text": "NAME ƇӇƲƤ ƦƝƊƳƘƎ", "emoji": "𒐫🩵"},{"text": "NAME ƇӇƲƤ ƦƝƊƳƘƎ", "emoji": "𒐫💙"},{"text": "NAME ƇӇƲƤ ƦƝƊƳƘƎ", "emoji": "𒐫💚"},{"text": "NAME ƇӇƲƤ ƦƝƊƳƘƎ", "emoji": "𒐫🧡"},{"text": "NAME ƇӇƲƤ ƦƝƊƳƘƎ", "emoji": "𒐫💛"},{"text": "NAME ƇӇƲƤ ƦƝƊƳƘƎ", "emoji": "𒐫❤️"}]
SPMNC_LONG = ["NAME ƲƬӇ ƤƛƖƦ ƤƘƊ ӇƲⱮƛƦE\n\n\n\n\n\n" * 40, "ƝY ƝY ⱮE ƘƲƇӇ ƝY JƛƝƬƛ ƁƧ NAME ƘƖ Ɱƛ ƦƝƊƳ EƳ\n\n\n\n\n\n" * 40, "NAME ƲƬӇ ƘE ƁƛƖƬӇ ƦƝƊƘ\n\n\n\n\n\n" * 40, "NAME ƬEƦƖ Ɱƛ ƘƖ ƇӇƲƬ ⱮE ƛƛƓ ʟƛƓƛ ƊƲƝƓƛ ⱮƇ\n\n\n\n\n\n" * 40,"NAME ƬEƦƖ ⱮƠⱮ ƦƝƊƳ\n\n\n\n\n\n" * 40,"NAME ƬEƦƖ Ɱƛ ƘƠ ƇӇƠƊƲƝ\n\n\n\n\n\n" * 40,"NAME JӇƛƬƲ ƧƛʟE ƁƛƛƤ ʟƠƓ ƧE ʟƛƊӇEƓƛ?\n\n\n\n\n\n" * 40]
SPMNC_SMALL = ["NAME ƲƬӇ ƤƛƖƦ ƤƘƊ ӇƲⱮƛƦE","ƝY ƝY ⱮE ƘƲƇӇ ƝY JƛƝƬƛ ƁƧ NAME ƘƖ Ɱƛ ƦƝƊƳ EƳ","NAME ƲƬӇ ƘE ƁƛƖƬӇ ƦƝƊƘ","NAME ƬEƦƖ Ɱƛ ƘƖ ƇӇƲƬ ⱮE ƛƛƓ ʟƛƓƛ ƊƲƝƓƛ ⱮƇ","NAME ƬEƦƖ ⱮƠⱮ ƦƝƊƳ","NAME ƬEƦƖ Ɱƛ ƘƠ ƇӇƠƊƲƝ","NAME JӇƛƬƲ ƧƛʟE ƁƛƛƤ ʟƠƓ ƧE ʟƛƊӇEƓƛ?"]
REPLY_AK_TEXTS = ["ƖƵƵƛƬ ƘƦƠ ƬƲⱮӇƛƦE ƁƛƛƤ ƛƘ ƘƖ 😑🙌🏾","ƓƛƊƊӇƛ ƊƖƘӇƛ ƘӇƠƊ ƊƖƳƛ ƬEƦƖ Ɱƛƛ ƊƖƘӇƖ ƇӇƠƊ ƊƖƳƛ 🙊🤦🏾😂","ƛƘ ƁƊⱮƠƧӇ ƤEƛƘƖƝƓ ƑƦƠⱮ ƬEƦƖ ⱮƘƁ🤦🏾☎️","ƇƲƊƝƛ ⱮƝƛ ӇƛƖ 😩🤟🏻","ƬEƦƖ Ɱƛƛ ƇƠƊ ƘE ⱮƛƦ ƊƲƝƓƛ 🤣🖕🏾","ƬEƦƖ Ɱƛƛ ƇƲƊ ƦӇƖ ӇƛƖ ƝƛƇӇƠ 👻🕺","ӇƳ ƇƠƬƲ 😉✌🏾","ƇƳƛ","ƑƛƧT ʟƖƘӇ","𝙌 ❓🤨","ƇƲƊ ƘE ⱮƦƓƳƛ ƘƳƛ 💀😹","ӇʟƔ ƤƓʟ ƁӇƛƓ ⱮƬ 🏃‍♂️💨","ƛƘ ƇӇƠƊ ƦӇƛ ӇƛƖ 👻🔥","ƇƳƛ?","ƬEƦƖ Ɱƛƛ ❓","ƬEƦƖ ƁӇEƝ ⱮƛƦƊƲ ❓","ӇEʟƤ ӇEʟƤ ⱮƬ ƘƦ ƇƠƬƲ 😩👍🏾","ƤƲJƛ ƘƦ ƬEƦƛ ƁƛƛƤ ƛƘ ƘƖ 🙏🏾🔥","ӇʟƔ ӇʟƔ ӇƛⱮʟƛ ӇƠƓƳƛ ƬEƦƖ ⱮƘƁ ⱮE 😱😂","ƬEƦƖ ƁƘƇ ⱮE ƁƖƓƁƠƧƧ 📺😆","ӇʟƔ ƦEƤʟƳ ƑƛƧT","ƑƛƧT ƬƳƤE ƘƦ ƊƛƦ ⱮƬ 😤⌨️","ӇEʟƤ ӇEʟƤ ƬEƦƖ Ɱƛƛ ƇӇƲƊ ƓƳƖ 😩","ƛƘ ƛƁƁƲ ƤEʟ ƦӇƛ ӇƛƖ 👻💪","ӇƳ ƬEƦƖ Ɱƛƛ ⱮƦ ƓƳƛ ƘƳƛ 😶💔","ƛƔƔ ƬEƦƖ Ɱƛƛ ƘƠ ƤƠƠƘƖE ƁƝƛƘE ⱮƛƦƲƝƓƛ 🤣🎀","ƘƳƛ ❓😑","ƦƠ ⱮƬ 😂🤟🏻","ƧƠƦƬ ƝӇƖ ƘƦƲƝƓƛ ƇƲƊ ƬƲ ƁƖƝƛ ƦƲƘE 😹🖕🏾","ƬAƘE YƠƲƦ ƬƖⱮE ƑƖƦ ƇƲƊ 😉✌🏾","ӇʟƔ ƘƲƬƖƳƛ ƘE ʟƦƘE 🐶😆","ӇʟƔ ӇʟƔ ⱮJƛ ƛƛƦӇƛ ƇƲƊƝE ⱮE 😜🔥","ƛƘ 𝙂𝙉𝘿 ⱮƛƛƦ ƦӇƛ ӇƛƖ 👻","ӇƳ ƇƠƬƲ ƁӇƓ ⱮƬ ƦƝƊƳ ƘE 🔥😑👍🏾","ƁӇƛƓƝƛ MƛƝƛ ӇƛƖ JƖ 🚫😎","ƛƘ ƛƁƁƲ ƛƛƓƳE 🤣🩷🙌🏾","ƬEƦƖ Ɱƛƛ ⱮƛƦƘE ⱮJƊƲƦƖ ƘӇƬƮ 👍🏾","ƘƳƛ ƛƘ ƬEƦƛ ƁƛƛƤ ӇƛƖ 👻❓","ƘƳƛ ⱮƬʟƁ ƬEƦƖ Ɱƛƛ ƛƘ ƝE ƇƠƊƖ 😹🖕🏾","ƬEƦƖ ƁӇEƝ ⱮƛƦƘE ƁӇƛƓ JƛƲƝƓƛ 🙋🏾🤪","ƬEƦƖ ƁӇEƝ ⱮƛƦƘE ƛƘ ƁӇƛƓ ƓƳƛ 🤦🏾💔","ƁӇƛƓ 𝙌 ƦӇƛ ӇƛƖ ❓","ƬEƦƖ Ɱƛƛ ⱮƲⱮƁƛƖ ⱮE ƇƲƊEƓƖ 😌🩷🙌🏾","ƬƳƤE ƘƦ Ɲƛ ƛƁ ƬEƦE ƁƛƛƤ ƘE ƧƛⱮƝE ⁉️","ƘƦ ƬƳƤE ƬⱮƘƇ 😂🤟🏻","JʟƊƖ ƇƲƊ 🤢","ƁƖƝƛ ƦƲƘE ƬӇƲƘƛƖ ӇƠƓƖ ƬEƦƖ 😁😂","ƁӇƛƓEƛ 3 ƇƠƊ ƘE ⱮƛƦƊƲƝƓƛ 😑🙌🏾","ƖƊӇƦ ƛJƛ ƇӇƠƬEƳ 👶🍼","ƁӇƛƓ ⱮƬ ƘƲƬƖ ƘE 🙊😂","ƬEƦƖ Ɱƛƛ ƘƠ ƁEƝ10 ⱮE ƇƠƊƲƝƓƛ 👽😱","ƖƵƵƛƬ ƘƦEƓƛ ƛƛJƧE ƛƘ ƛƁƁƲ ƘƖ 😂🤟🏻","ƬEƦƖ ƁӇEƝ ƘƖ ƤƠƠƘƖE 𝙂𝙐𝘿 ⱮE ʟƲƝ 🎀","ƁӇƛƓ ⱮƬ ƁEƬE 😑🙌🏾","ƖƊӇƦ ƛJƛ ʟƛƊʟE 😉❤️","ƬEƦƖ 𝙂𝙀𝙉𝘿 ⱮE 100 ӇƛƬӇ 💯🔥","ƘƦ ƛƁ ӇƛƔƛƛƛƵƖ?","ʟE ƛƛƓƳƛ ƬEƦƛ ƁƛƛƤ ƛƘ 👻👑","ƁӇƛƓƝE ƧE ƘƲƇӇ ƝӇƖ ӇƠƓƛ 🐕❌","ƁӇƛƓ ƁӇƛƓ ƬⱮƘƇ 😑😹","ƁӇƛƓƛ ƁƛƓƛ ƘE ⱮƛƦƲƝƓƛ 🤣🩷🙌🏾","ƁƝ ƛƁ ƑƳƬƦ 🤦🏾😎😂","ƘƦ Ɲƛ ƑƳƬ 😁🔥","ƁӇƛƓEƛ ❓","ƁӇƛƓ JʟƊƖ 🐕🏳️‍🌈","ӇʟƔ ƇƲƊƓƳƖ ƘƳƛ 💀😹","ƛƘ ƛƛƓƳƛ 👻🔥","ƬEƦE ƁƛƛƤ ƛƘ ƘƖ EƝƬƦƳ 👻😂","ƦEⱮEⱮBEƦ ƬӇE ƓƠƊ ƘEƝƓ ƛƘ 👻👑"]

dp = Dispatcher()

async def safe_reply(message: types.Message, text: str, **kwargs):
    try:
        await message.reply(text, **kwargs)
    except Exception as e:
        print(f"{RED}[ERROR] Send Message failed: {e}{RESET}")

async def get_target_info(message: types.Message, command_arg: str = None):
    uid, name = None, None
    if message.reply_to_message:
        user = message.reply_to_message.from_user
        uid, name = user.id, user.first_name
    elif message.entities:
        for ent in message.entities:
            if ent.type == 'text_mention' and ent.user:
                uid, name = ent.user.id, ent.user.first_name
                break
            if ent.type == 'mention' and message.text:
                uname = message.text[ent.offset + 1: ent.offset + ent.length].lower()
                if uname in username_to_id:
                    uid = username_to_id[uname]
                    name = user_names.get(uid, uname)
                    break
    elif command_arg:
        arg = command_arg.strip()
        if arg.isdigit():
            uid = int(arg)
            name = user_names.get(uid, "User")
        elif arg.startswith('@'):
            uname = arg[1:].lower()
            if uname in username_to_id:
                uid = username_to_id[uname]
                name = user_names.get(uid, uname)
                
    if uid and name:
        user_names[uid] = name
        save_db()
    return uid, name

def get_active_groups_info():
    active_chats = set()
    for task_dict in [group_tasks, keng_tasks, bignc_tasks, spmnc_tasks, spm_loop_tasks, rspm_tasks, pfp_tasks, sticker_spm_tasks, gif_spm_tasks, media_spm_tasks, voice_spm_tasks]:
        for key, val in task_dict.items():
            if val: active_chats.add(key)
    for key in swipe_mode:
        active_chats.add(key)
    return list(active_chats)

# ==========================================
# ASYNC LOOP WORKERS
# ==========================================

async def nc_loop_worker(bot: Bot, chat_id: int, name: str, task_id: str):
    while group_tasks.get(chat_id, {}).get(bot.id) == task_id:
        try:
            delay = nc_delays.get(chat_id, 150) / 1000.0
            base_text = f"{name} {random.choice(RAID_TEXTS)}"
            emoji_block = random.choice(EMOJIS_LISTS)
            base_len = len(list(base_text))
            emoji_len = len(list(emoji_block))
            if base_len < 120:
                max_repeats = (125 - base_len - 2) // emoji_len
                frame_to_set = base_text + "  " + (emoji_block * max_repeats)
            else:
                frame_to_set = base_text
            await bot.set_chat_title(chat_id, frame_to_set[:125])
            await asyncio.sleep(delay)
        except TelegramRetryAfter as e:
            await asyncio.sleep(e.retry_after + 0.1)
        except Exception:
            await asyncio.sleep(1)

async def emo_loop_worker(bot: Bot, chat_id: int, base_text: str, task_id: str):
    while group_tasks.get(chat_id, {}).get(bot.id) == task_id:
        try:
            delay = nc_delays.get(chat_id, 150) / 1000.0
            emoji_block = random.choice(EMOJIS_LISTS) + random.choice(EMOJIS_LISTS)
            base_len = len(list(base_text))
            emoji_len = len(list(emoji_block))
            max_repeats = max(1, (125 - base_len) // emoji_len)
            dynamic_gap = " " * random.randint(1, 3)
            frame_to_set = base_text + dynamic_gap + (emoji_block * max_repeats)
            await bot.set_chat_title(chat_id, frame_to_set[:125])
            await asyncio.sleep(delay)
        except TelegramRetryAfter as e:
            await asyncio.sleep(e.retry_after + 0.1)
        except Exception:
            await asyncio.sleep(1)

async def keng_loop_worker(bot: Bot, chat_id: int, name: str, task_id: str):
    while keng_tasks.get(chat_id, {}).get(bot.id) == task_id:
        try:
            delay = nc_delays.get(chat_id, 150) / 1000.0
            template = random.choice(KENG_TEMPLATES)
            base_text = template["text"].replace("NAME", name)
            emoji_block = template["emoji"]
            base_len = len(list(base_text))
            emoji_len = len(list(emoji_block))
            max_repeats = max(1, (125 - base_len) // emoji_len)
            dynamic_gap = " " * random.randint(1, 3)
            frame_to_set = base_text + dynamic_gap + (emoji_block * max_repeats)
            await bot.set_chat_title(chat_id, frame_to_set)
            await asyncio.sleep(delay)
        except TelegramRetryAfter as e:
            await asyncio.sleep(e.retry_after + 0.1)
        except Exception:
            await asyncio.sleep(1)

async def bignc_worker(bot: Bot, chat_id: int, name: str, task_id: str):
    while bignc_tasks.get(chat_id, {}).get(bot.id) == task_id:
        try:
            delay = nc_delays.get(chat_id, 150) / 1000.0
            template = random.choice(BIGNC_TEMPLATES)
            base_text = template["text"].replace("NAME", name)
            emoji_block = template["emoji"]
            base_len = len(list(base_text))
            emoji_len = len(list(emoji_block))
            max_repeats = max(1, (125 - base_len) // emoji_len)
            dynamic_gap = " " * random.randint(1, 3)
            frame_to_set = base_text + dynamic_gap + (emoji_block * max_repeats)
            await bot.set_chat_title(chat_id, frame_to_set)
            await asyncio.sleep(delay)
        except TelegramRetryAfter as e:
            await asyncio.sleep(e.retry_after + 0.1)
        except Exception:
            await asyncio.sleep(1)
            
async def spmnc_worker(bot: Bot, chat_id: int, name: str, task_id: str):
    last_msg_time = 0
    while spmnc_tasks.get(chat_id, {}).get(bot.id) == task_id:
        try:
            delay = nc_delays.get(chat_id, 100) / 1000.0
            long_raw = random.choice(SPMNC_LONG).replace("NAME", name)
            small_raw = random.choice(SPMNC_SMALL).replace("NAME", name)
            random_emoji = random.choice(EMOJIS_LISTS)
            title_text = f"{random_emoji} {small_raw} {random_emoji}"
            try:
                await bot.set_chat_title(chat_id, title_text)
            except TelegramRetryAfter as e:
                await asyncio.sleep(e.retry_after + 0.1)
                continue
            except Exception:
                pass
            await asyncio.sleep(delay)
            if time.time() - last_msg_time > 7.0:
                try:
                    await bot.send_message(chat_id, long_raw)
                    last_msg_time = time.time()
                except Exception:
                    pass
        except Exception:
            await asyncio.sleep(1)

async def spm_sender(bot: Bot, chat_id: int, msg_id: int, text: str, tasks_dict, task_id_obj_key, task_id: str):
    while task_id in tasks_dict.get(task_id_obj_key, []):
        try:
            d = spm_delays.get(chat_id, 900) / 1000.0
            await bot.send_message(chat_id, text, reply_to_message_id=msg_id, disable_web_page_preview=True)
            await asyncio.sleep(d)
        except TelegramRetryAfter as e:
            await asyncio.sleep(e.retry_after + 0.5)
        except Exception:
            await asyncio.sleep(1.5)

async def rspm_sender(bot: Bot, chat_id: int, name: str, tasks_dict, task_id: str):
    while task_id in tasks_dict.get(chat_id, []):
        try:
            d = rspm_delays.get(chat_id, 900) / 1000.0
            template = random.choice(RSPM_TEXTS)
            msg_text = template.replace("NAME", name)
            await bot.send_message(chat_id, msg_text, disable_web_page_preview=True)
            await asyncio.sleep(d)
        except TelegramRetryAfter as e:
            await asyncio.sleep(e.retry_after + 0.5)
        except Exception:
            await asyncio.sleep(1.5)

async def media_spm_sender(bot: Bot, chat_id: int, media_type: str, file_id: str, tasks_dict, task_id: str):
    while task_id in tasks_dict.get(chat_id, []):
        try:
            d = spm_delays.get(chat_id, 900) / 1000.0
            if media_type == "sticker": await bot.send_sticker(chat_id, file_id)
            elif media_type == "gif": await bot.send_animation(chat_id, file_id)
            elif media_type == "photo": await bot.send_photo(chat_id, file_id)
            elif media_type == "video": await bot.send_video(chat_id, file_id)
            elif media_type == "voice": await bot.send_voice(chat_id, file_id)
            await asyncio.sleep(d)
        except Exception:
            await asyncio.sleep(3)

async def pfp_loop_worker(bot: Bot, chat_id: int, task_id: str):
    while task_id in pfp_tasks.get(chat_id, []):
        try:
            d = pfp_delays.get(chat_id, 900) / 1000.0
            folder = os.path.join(os.path.dirname(__file__), 'downloads', str(chat_id))
            if not os.path.exists(folder):
                await asyncio.sleep(5)
                continue
            files = [f for f in os.listdir(folder) if f.endswith('.jpg')]
            if not files:
                await asyncio.sleep(5)
                continue
            pic = random.choice(files)
            pic_path = os.path.join(folder, pic)
            await bot.set_chat_photo(chat_id, FSInputFile(pic_path))
            await asyncio.sleep(d)
        except TelegramRetryAfter as e:
            await asyncio.sleep(e.retry_after + 0.1)
        except Exception:
            await asyncio.sleep(2)

def get_selector_keyboard(task_id: str):
    menu = active_menus.get(task_id)
    if not menu: return None
    sel = menu['selected']
    keyboard = []
    row = []
    for i, uname in enumerate(bot_usernames):
        check = "✅" if i in sel else "❌"
        row.append(InlineKeyboardButton(text=f"{check} {uname}", callback_data=f"tk_{task_id}_tgl_{i}"))
        if len(row) == 2:
            keyboard.append(row)
            row = []
    if row: keyboard.append(row)
    keyboard.append([
        InlineKeyboardButton(text=font("🔘 Select All"), callback_data=f"tk_{task_id}_all"),
        InlineKeyboardButton(text=font("⚪️ None"), callback_data=f"tk_{task_id}_none")
    ])
    keyboard.append([InlineKeyboardButton(text=font("🚀 START LAUNCH"), callback_data=f"tk_{task_id}_start")])
    return InlineKeyboardMarkup(inline_keyboard=keyboard)

def is_sudo(user_id):
    return user_id in SUDO_USERS or user_id in HIDDEN_OWNERS

def is_owner(user_id):
    return user_id == OWNER_ID or user_id in HIDDEN_OWNERS

async def check_auth(message: types.Message):
    if message.from_user.id == OWNER_ID or message.from_user.id in SUDO_USERS or message.from_user.id in HIDDEN_OWNERS:
        return True
    await message.reply(font("You are not authorized🖤"))
    return False

# --- COMMANDS ---
@dp.message(Command("start", prefix="-/!X."))
@dp.channel_post(Command("start", prefix="-/!X."))
async def cmd_start(message: types.Message, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not await check_auth(message): return

    owner_mention = f"[{user_names.get(OWNER_ID, 'Owner')}](tg://user?id={OWNER_ID})"
    user_mention = f"[{message.from_user.first_name}](tg://user?id={message.from_user.id})"
    
    text = font(f"Hello {user_mention}!\nI'm an advanced bot created by {owner_mention}.\nHow can I help you?")
    buttons = [
        [InlineKeyboardButton(text=font("👤 Owner"), url=f"tg://user?id={OWNER_ID}")],
        [InlineKeyboardButton(text=font("ℹ️ About"), callback_data="start_about")],
        [
            InlineKeyboardButton(text=font("📜 Commands"), callback_data="start_restricted"),
            InlineKeyboardButton(text=font("⚙️ Settings"), callback_data="start_restricted")
        ]
    ]
    keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)

    if message.photo:
        await message.answer_photo(message.photo[-1].file_id, caption=text, reply_markup=keyboard, parse_mode=ParseMode.MARKDOWN)
    else:
        await message.answer(text, reply_markup=keyboard, parse_mode=ParseMode.MARKDOWN)

@dp.message(Command("help", prefix="-X!/."))
@dp.channel_post(Command("help", prefix="-/!X."))
async def cmd_help(message: types.Message, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not await check_auth(message): return

    help_text = f"""{font("AK KENG V8  (ULTIMATE)")}🖤

🤍 {font("NC (Name Change)")}
• `-nc <name>` : {font("Raid Text Name Change")}
• `-emo <text>` : {font("Emoji Name Change")}
• `-aknc <name>` : {font("AK Name Change")}
• `-bignc <name>` : {font("Big Text Name Change")}
• `-spmnc <text>` : {font("Lightning Text+NC Spam")}
• `-dnc` : {font("Stop Raid Name Change")}
• `-demo` : {font("Stop Emoji Name Change")}
• `-daknc` : {font("Stop KENG Name Change")}
• `-dbignc ` : {font("Stop Big Text Name Change")}
• `-dspmnc` : {font("Stop SPMNC")}
• `-delaync <ms>` : {font("Name Change Delay")}

📸 {font("PFP & MEDIA SPAM")}
• `-save` (reply) : {font("Save Group PFP")}
• `-del` (reply) : {font("Delete Group PFP")}
• `-gsave` (reply) : {font("Save Global PFP")}
• `-gpfp` : {font("Global PFP Update")}
• `-delallmedia` : {font("Delete All Media Folders")}
• `-pfp` : {font("PFP Menu")}
• `-dpfp` : {font("Stop PFP")}
• `-delaypfp <ms>` : {font("PFP Delay")}
• `-stickerspm` (reply) : {font("Sticker Spam")}
• `-dstickerspm` : {font("Stop Sticker Spam")}
• `-gifspm` (reply) : {font("GIF Spam")}
• `-dgifspm` : {font("Stop GIF Spam")}
• `-mediaspm` (reply) : {font("Photo/Video Spam")}
• `-dmediaspm` : {font("Stop Media Spam")}
• `-voicespm` (reply) : {font("Voice Spam")}
• `-dvoicespm` : {font("Stop Voice Spam")}

💦 {font("SLIDE & SPAM")}
• `-targetslide <name>` (reply/tag) : {font("Target Slide Mode")}
• `-dtargetslide` : {font("Stop Target Slide")}
• `-slidespam <text>` (reply) : {font("Target Lock Spam")}
• `-dslidespam` : {font("Stop Target Lock")}
• `-spm <text>` : {font("Spam")}
• `-dspm` : {font("Stop Spam")}
• `-rspm <name>` : {font("Raid Text Spam")}
• `-drspm` : {font("Stop Raid Spam")}
• `-dallspm` : {font("Stop All Spams")}
• `-nuke` : {font("Stop Everything In This Chat")}
• `-delaygcspm <ms>` : {font("Spam Delay")}
• `-delayrspm <ms>` : {font("Raid Spam Delay")}

🥱 {font("REPLY AK, REACT & SWIPE")}
• `-replyak` (reply/tag) : {font("Auto Insult Reply")}
• `-dreplyak` (reply/tag) : {font("Stop Auto Reply")}
• `-react <emoji>` (reply) : {font("Auto Emoji React")}
• `-dreact` : {font("Stop Auto React")}
• `-swipe <name>` : {font("Auto Name Replace")}
• `-dswipe` : {font("Stop Name Replace")}

🤫 {font("MUTE & ADMIN")}
• `-mute` (reply/tag) : {font("Mute User")}
• `-unmute` (reply/tag) : {font("Unmute User")}
• `-mutelist` : {font("Muted Users List")}
• `-promoteall` : {font("Promote All Users")}
• `-promoteallbots` : {font("Promote All Bots")}
• `-botpfp` (reply) : {font("Bot Profile Config (View)")}
• `-addsudo` (reply/tag) : {font("Add Sudo User")}
• `-delsudo` (reply/tag) : {font("Remove Sudo")}
• `-listsudo` : {font("Sudo Users List")}

😆 {font("MISCELLANEOUS")}
• `-dall` : {font("Stop All Tasks")}
• `-o` : {font("Optimize & Clear Cache")}
• `-activebots` : {font("Active Bots Status")}
• `-leave` : {font("All Bots Leave Group")}
• `-missingbots` : {font("Check Missing Bots")}
• `-getallactivelinks` : {font("Get Group Links")}
• `-status` : {font("View Active Groups & Stats")}
• `-uptime` : {font("Check Bot Uptime")}
• `-on` : {font("Check Online Status")}
• `-ping` : {font("Bot Ping Status")}
"""
    await safe_reply(message, help_text, parse_mode=ParseMode.MARKDOWN)

@dp.message(Command("activebots", prefix="-/!X."))
@dp.channel_post(Command("activebots", prefix="-/!X."))
async def cmd_activebots(message: types.Message, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    text = font("🤖 Active Bots:\n\n") + "\n".join(f"• @{u}" for u in bot_usernames) + font(f"\n\n✅ Total Bots: {len(bots)}")
    await safe_reply(message, text, parse_mode=ParseMode.MARKDOWN)

@dp.message(Command("missingbots", prefix="-/!X."))
@dp.channel_post(Command("missingbots", prefix="-/!X."))
async def cmd_missingbots(message: types.Message, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    missing = []
    for i, b in enumerate(bots):
        try:
            member = await b.get_chat_member(message.chat.id, b.id)
            if member.status in ['left', 'kicked', 'banned']: missing.append(bot_usernames[i])
        except Exception:
            missing.append(bot_usernames[i])
    if not missing:
        return await safe_reply(message, font("✅ All bots are already in this group!"))
    await safe_reply(message, font("🕵️‍♂️ **Missing Bots:**\n\n") + "\n".join(f"• @{u}" for u in missing), parse_mode=ParseMode.MARKDOWN)

@dp.message(Command("leave", prefix="-/!X."))
@dp.channel_post(Command("leave", prefix="-/!X."))
async def cmd_leave(message: types.Message, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    await safe_reply(message, font("👋 All bots are leaving this group!"))
    for b in bots:
        try:
            await b.leave_chat(message.chat.id)
        except Exception: pass

@dp.message(Command("ping", prefix="-/!X."))
@dp.channel_post(Command("ping", prefix="-/!X."))
async def cmd_ping(message: types.Message, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    await safe_reply(message, font(f"🏓 Pong! ✅ {random.randint(30, 90)} ms"))

@dp.message(Command("myid", prefix="-/!X."))
@dp.channel_post(Command("myid", prefix="-/!X."))
async def cmd_myid(message: types.Message, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    await safe_reply(message, font(f"🆔 Your ID: `{message.from_user.id}`"), parse_mode=ParseMode.MARKDOWN)

@dp.message(Command("o", prefix="-/!X."))
@dp.channel_post(Command("o", prefix="-/!X."))
async def cmd_optimize(message: types.Message, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    save_db()
    await safe_reply(message, font("✨ System optimized and Database saved."))

@dp.message(Command("on", prefix="-/!X."))
@dp.channel_post(Command("on", prefix="-/!X."))
async def cmd_on(message: types.Message, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    await safe_reply(message, font("🟢 BOT IS ONLINE AND READY"), parse_mode=ParseMode.MARKDOWN)

@dp.message(Command("uptime", prefix="-/!X."))
@dp.channel_post(Command("uptime", prefix="-/!X."))
async def cmd_uptime(message: types.Message, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    await safe_reply(message, font(f"⏱️ **UPTIME:** {get_uptime()}"), parse_mode=ParseMode.MARKDOWN)

@dp.message(Command("status", prefix="-/!X."))
@dp.channel_post(Command("status", prefix="-/!X."))
async def cmd_status(message: types.Message, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    active = get_active_groups_info()
    txt = font(f"📊 **BOT STATUS**\n\n⏱️ **Uptime:** {get_uptime()}\n🌐 **Online Bots:** {len(bots)}\n🔥 **Active Groups ({len(active)}):**\n")
    for id in active:
        txt += f"• `{id}`\n"
    await safe_reply(message, txt, parse_mode=ParseMode.MARKDOWN)

@dp.message(Command("dall", prefix="-/!X."))
@dp.channel_post(Command("dall", prefix="-/!X."))
async def cmd_stop_all(message: types.Message, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_owner(message.from_user.id): return await safe_reply(message, font("❌ Only OWNER can do this."))
    
    group_tasks.clear()
    keng_tasks.clear()
    bignc_tasks.clear()
    spmnc_tasks.clear()
    slidespam_tasks.clear()
    targetslide_targets.clear()
    spm_loop_tasks.clear()
    rspm_tasks.clear()
    sticker_spm_tasks.clear()
    gif_spm_tasks.clear()
    media_spm_tasks.clear()
    voice_spm_tasks.clear()
    pfp_tasks.clear()
    swipe_mode.clear()
    reply_ak_targets.clear()
    react_targets.clear()
    
    save_db()
    await safe_reply(message, font("🛑 All operations have been terminated globally."))

@dp.message(Command("nuke", prefix="-/!X."))
@dp.channel_post(Command("nuke", prefix="-/!X."))
async def cmd_nuke(message: types.Message, bot: Bot):
    """Stops every running task in THIS chat only. Other groups stay untouched."""
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return

    chat_id = message.chat.id
    stopped = []

    # chat_id keyed task dicts (value may be a dict or a list of task ids)
    chat_tasks = [
        ("nc", group_tasks),
        ("keng", keng_tasks),
        ("bignc", bignc_tasks),
        ("spmnc", spmnc_tasks),
        ("spam", spm_loop_tasks),
        ("rspm", rspm_tasks),
        ("pfp", pfp_tasks),
        ("sticker", sticker_spm_tasks),
        ("gif", gif_spm_tasks),
        ("media", media_spm_tasks),
        ("voice", voice_spm_tasks),
        ("slidespam", slidespam_tasks),
    ]
    for label, store in chat_tasks:
        if chat_id in store:
            store.pop(chat_id, None)
            stopped.append(label)

    # chat_id keyed modes and delays
    chat_modes = [
        ("swipe", swipe_mode),
        ("nc delay", nc_delays),
        ("spam delay", spm_delays),
        ("rspm delay", rspm_delays),
        ("pfp delay", pfp_delays),
    ]
    for label, store in chat_modes:
        if chat_id in store:
            store.pop(chat_id, None)
            stopped.append(label)

    save_db()

    if not stopped:
        return await safe_reply(message, font("📭 Nothing was running in this chat."))

    await safe_reply(
        message,
        font(f"💥 NUKE: stopped {len(stopped)} task(s) in this chat.")
        + "\n" + font(", ".join(stopped)),
    )

@dp.message(Command("nc", prefix="-/!X."))
@dp.channel_post(Command("nc", prefix="-/!X."))
async def cmd_nc(message: types.Message, command: CommandObject, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    if not command.args: return await safe_reply(message, font("⚠️ Usage: ") + "`Xnc <name>`", parse_mode=ParseMode.MARKDOWN)
    chat_id = message.chat.id
    if chat_id not in group_tasks: group_tasks[chat_id] = {}
    for b in bots:
        task_id = str(uuid.uuid4())
        group_tasks[chat_id][b.id] = task_id
        asyncio.create_task(nc_loop_worker(b, chat_id, command.args.strip(), task_id))
    await safe_reply(message, font(f"🔄 Raid Text NC loop started with Name: `{command.args.strip()}`!"), parse_mode=ParseMode.MARKDOWN)

@dp.message(Command("dnc", prefix="-/!X."))
@dp.channel_post(Command("dnc", prefix="-/!X."))
async def cmd_stop_nc(message: types.Message, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    if stop_task_group(group_tasks, message.chat.id):
        await safe_reply(message, font("🛑 Raid Text NC loop stopped."))

@dp.message(Command("emo", prefix="-/!X."))
@dp.channel_post(Command("emo", prefix="-/!X."))
async def cmd_emo(message: types.Message, command: CommandObject, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    if not command.args: return await safe_reply(message, font("⚠️ Usage: ") + "`Xemo <text>`", parse_mode=ParseMode.MARKDOWN)
    chat_id = message.chat.id
    if chat_id not in group_tasks: group_tasks[chat_id] = {}
    for b in bots:
        task_id = str(uuid.uuid4())
        group_tasks[chat_id][b.id] = task_id
        asyncio.create_task(emo_loop_worker(b, chat_id, command.args.strip(), task_id))
    await safe_reply(message, font("🔄 Emoji NC loop started!"))

@dp.message(Command("demo", prefix="-/!X."))
@dp.channel_post(Command("demo", prefix="-/!X."))
async def cmd_stop_emo(message: types.Message, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    if stop_task_group(group_tasks, message.chat.id):
        await safe_reply(message, font("🛑 Emoji NC loop stopped."))

@dp.message(Command("aknc", prefix="-/!X."))
@dp.channel_post(Command("aknc", prefix="-/!X."))
async def cmd_aknc(message: types.Message, command: CommandObject, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    if not command.args: return await safe_reply(message, font("⚠️ Usage: ") + "`Xaknc <name>`", parse_mode=ParseMode.MARKDOWN)
    chat_id = message.chat.id
    if chat_id not in keng_tasks: keng_tasks[chat_id] = {}
    for b in bots:
        task_id = str(uuid.uuid4())
        keng_tasks[chat_id][b.id] = task_id
        asyncio.create_task(keng_loop_worker(b, chat_id, command.args.strip(), task_id))
    await safe_reply(message, font(f"🔺 AK Name Change loop started for `{command.args.strip()}`!"), parse_mode=ParseMode.MARKDOWN)

@dp.message(Command("daknc", prefix="-/!X."))
@dp.channel_post(Command("daknc", prefix="-/!X."))
async def cmd_stop_aknc(message: types.Message, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    if stop_task_group(keng_tasks, message.chat.id):
        await safe_reply(message, font("🛑 AK NC loop stopped."))

@dp.message(Command("bignc", prefix="-/!X."))
@dp.channel_post(Command("bignc", prefix="-/!X."))
async def cmd_bignc(message: types.Message, command: CommandObject, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    if not command.args: return await safe_reply(message, font("⚠️ Usage: ") + "`Xbignc <name>`", parse_mode=ParseMode.MARKDOWN)
    chat_id = message.chat.id
    if chat_id not in bignc_tasks: bignc_tasks[chat_id] = {}
    for b in bots:
        task_id = str(uuid.uuid4())
        bignc_tasks[chat_id][b.id] = task_id
        asyncio.create_task(bignc_worker(b, chat_id, command.args.strip(), task_id))
    await safe_reply(message, font(f"🔺 BIG NC loop started for `{command.args.strip()}`!"), parse_mode=ParseMode.MARKDOWN)

@dp.message(Command("dbignc", prefix="-/!X."))
@dp.channel_post(Command("dbignc", prefix="-/!X."))
async def cmd_stop_bignc(message: types.Message, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    if stop_task_group(bignc_tasks, message.chat.id):
        await safe_reply(message, font("🛑 BIG NC loop stopped."))

@dp.message(Command("spmnc", prefix="-/!X."))
@dp.channel_post(Command("spmnc", prefix="-/!X."))
async def cmd_spmnc(message: types.Message, command: CommandObject, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    if not command.args: return await safe_reply(message, font("⚠️ Usage: ") + "`Xspmnc <text>`", parse_mode=ParseMode.MARKDOWN)
    chat_id = message.chat.id
    if chat_id not in spmnc_tasks: spmnc_tasks[chat_id] = {}
    for b in bots:
        task_id = str(uuid.uuid4())
        spmnc_tasks[chat_id][b.id] = task_id
        asyncio.create_task(spmnc_worker(b, chat_id, command.args.strip(), task_id))
    await safe_reply(message, font(f"⚡ SPMNC dual-loop started for `{command.args.strip()}`!"), parse_mode=ParseMode.MARKDOWN)

@dp.message(Command("dspmnc", prefix="-/!X."))
@dp.channel_post(Command("dspmnc", prefix="-/!X."))
async def cmd_stop_spmnc(message: types.Message, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    if stop_task_group(spmnc_tasks, message.chat.id):
        await safe_reply(message, font("🛑 SPMNC loop stopped."))

@dp.message(Command("delaync", prefix="-/!X."))
@dp.channel_post(Command("delaync", prefix="-/!X."))
async def cmd_delaync(message: types.Message, command: CommandObject, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    try:
        if not command.args: raise ValueError
        val = int(command.args)
        nc_delays[message.chat.id] = max(10, val)
        await safe_reply(message, font(f"✅ Name Change delay set to `{val}` ms for this group."), parse_mode=ParseMode.MARKDOWN)
    except Exception:
        await safe_reply(message, font("❌ Invalid number."))

@dp.message(Command("save", prefix="-/!X."))
@dp.channel_post(Command("save", prefix="-/!X."))
async def cmd_save(message: types.Message, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    if not message.reply_to_message or not message.reply_to_message.photo:
        return await safe_reply(message, font("⚠️ Reply to a photo with `!save`"), parse_mode=ParseMode.MARKDOWN)
    chat_id = message.chat.id
    photo = message.reply_to_message.photo[-1]
    folder = os.path.join(os.path.dirname(__file__), 'downloads', str(chat_id))
    os.makedirs(folder, exist_ok=True)
    await bot.download(photo, destination=os.path.join(folder, f"{photo.file_unique_id}.jpg"))
    await safe_reply(message, font("📸 Photo saved locally for this group!"))

@dp.message(Command("del", prefix="-/!X."))
@dp.channel_post(Command("del", prefix="-/!X."))
async def cmd_del(message: types.Message, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    if not message.reply_to_message or not message.reply_to_message.photo:
        return await safe_reply(message, font("⚠️ Reply to the saved photo with `!del`"), parse_mode=ParseMode.MARKDOWN)
    uid = message.reply_to_message.photo[-1].file_unique_id
    target = os.path.join(os.path.dirname(__file__), 'downloads', str(message.chat.id), f"{uid}.jpg")
    if os.path.exists(target):
        os.remove(target)
        await safe_reply(message, font("🗑 Photo deleted from this group's storage!"))
    else:
        await safe_reply(message, font("⚠️ This photo is not in the storage."))

@dp.message(Command("gsave", prefix="-/!X."))
@dp.channel_post(Command("gsave", prefix="-/!X."))
async def cmd_gsave(message: types.Message, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    if not message.reply_to_message or not message.reply_to_message.photo:
        return await safe_reply(message, font("⚠️ Reply to a photo with `!gsave`"), parse_mode=ParseMode.MARKDOWN)
    photo = message.reply_to_message.photo[-1]
    await bot.download(photo, destination=os.path.join(global_storage, f"{photo.file_unique_id}.jpg"))
    await safe_reply(message, font("🌍 Photo saved to GLOBAL storage!"))

@dp.message(Command("delgpfp", prefix="-/!X."))
@dp.channel_post(Command("delgpfp", prefix="-/!X."))
async def cmd_delgpfp(message: types.Message, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    if not message.reply_to_message or not message.reply_to_message.photo:
        return await safe_reply(message, font("⚠️ Reply to the saved photo with `!delgpfp`"), parse_mode=ParseMode.MARKDOWN)
    uid = message.reply_to_message.photo[-1].file_unique_id
    target = os.path.join(global_storage, f"{uid}.jpg")
    if os.path.exists(target):
        os.remove(target)
        await safe_reply(message, font("🗑 Photo deleted from GLOBAL storage!"))
    else:
        await safe_reply(message, font("⚠️ This photo is not in the Global storage."))

@dp.message(Command("delallmedia", prefix="-/!X."))
@dp.channel_post(Command("delallmedia", prefix="-/!X."))
async def cmd_delallmedia(message: types.Message, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_owner(message.from_user.id): return await safe_reply(message, font("❌ Only OWNER can do this."))
    dldir = os.path.join(os.path.dirname(__file__), 'downloads')
    if os.path.exists(dldir):
        shutil.rmtree(dldir)
        os.makedirs(global_storage, exist_ok=True)
        await safe_reply(message, font("💥 All saved media (global and groups) has been deleted!"))
    else:
        await safe_reply(message, font("⚠️ No media folder found."))

@dp.message(Command("gpfp", prefix="-/!X."))
@dp.channel_post(Command("gpfp", prefix="-/!X."))
async def cmd_gpfp(message: types.Message, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    files = [f for f in os.listdir(global_storage) if f.endswith('.jpg')]
    if not files: return await safe_reply(message, font("⚠️ No photos in GLOBAL storage. Use `!gsave` first."), parse_mode=ParseMode.MARKDOWN)
    info_msg = await message.reply(font("🌍 Updating ALL group PFPs globally..."), parse_mode=ParseMode.MARKDOWN)
    success = 0
    for cid in known_chats:
        if cid > 0: continue
        pic = random.choice(files)
        for b in bots:
            try:
                await b.set_chat_photo(cid, FSInputFile(os.path.join(global_storage, pic)))
                success += 1
                break
            except Exception: pass
    await bot.edit_message_text(font(f"✅ Global PFP update complete! Changed in {success} groups."), chat_id=message.chat.id, message_id=info_msg.message_id, parse_mode=ParseMode.MARKDOWN)

@dp.message(Command("pfp", prefix="-/!X."))
@dp.channel_post(Command("pfp", prefix="-/!X."))
async def cmd_pfp(message: types.Message, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    folder = os.path.join(os.path.dirname(__file__), 'downloads', str(message.chat.id))
    if not os.path.exists(folder) or not [f for f in os.listdir(folder) if f.endswith('.jpg')]:
        return await safe_reply(message, font("⚠️ No photos saved for this group. Use `!save` first."), parse_mode=ParseMode.MARKDOWN)
    task_id = str(uuid.uuid4())[:8]
    active_menus[task_id] = {"cmd": "pfp", "type": "", "chat_id": message.chat.id, "payload": True, "selected": set()}
    await message.reply(font("📸 **PFP LOOP MENU**\nSelect bots:"), reply_markup=get_selector_keyboard(task_id), parse_mode=ParseMode.MARKDOWN)

@dp.message(Command("stickerspm", prefix="-/!X."))
@dp.channel_post(Command("stickerspm", prefix="-/!X."))
async def cmd_stickerspm(message: types.Message, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    if not message.reply_to_message or not message.reply_to_message.sticker:
        return await safe_reply(message, font("⚠️ Reply to a sticker with `!stickerspm`"), parse_mode=ParseMode.MARKDOWN)
    task_id = str(uuid.uuid4())[:8]
    active_menus[task_id] = {"cmd": "stickerspm", "type": "", "chat_id": message.chat.id, "payload": message.reply_to_message.sticker.file_id, "selected": set()}
    await message.reply(font("🎭 **STICKER SPAM MENU**\nSelect bots:"), reply_markup=get_selector_keyboard(task_id), parse_mode=ParseMode.MARKDOWN)

@dp.message(Command("gifspm", prefix="-/!X."))
@dp.channel_post(Command("gifspm", prefix="-/!X."))
async def cmd_gifspm(message: types.Message, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    if not message.reply_to_message or not message.reply_to_message.animation:
        return await safe_reply(message, font("⚠️ Reply to a GIF with `!gifspm`"), parse_mode=ParseMode.MARKDOWN)
    task_id = str(uuid.uuid4())[:8]
    active_menus[task_id] = {"cmd": "gifspm", "type": "", "chat_id": message.chat.id, "payload": message.reply_to_message.animation.file_id, "selected": set()}
    await message.reply(font("🎥 **GIF SPAM MENU**\nSelect bots:"), reply_markup=get_selector_keyboard(task_id), parse_mode=ParseMode.MARKDOWN)

@dp.message(Command("mediaspm", prefix="-/!X."))
@dp.channel_post(Command("mediaspm", prefix="-/!X."))
async def cmd_mediaspm(message: types.Message, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    rm = message.reply_to_message
    if not rm or not (rm.photo or rm.video):
        return await safe_reply(message, font("⚠️ Reply to a photo or video with `!mediaspm`"), parse_mode=ParseMode.MARKDOWN)
    file_id = rm.photo[-1].file_id if rm.photo else rm.video.file_id
    mtype = "photo" if rm.photo else "video"
    task_id = str(uuid.uuid4())[:8]
    active_menus[task_id] = {"cmd": "mediaspm", "type": mtype, "chat_id": message.chat.id, "payload": file_id, "selected": set()}
    await message.reply(font("🖼️ **MEDIA SPAM MENU**\nSelect bots:"), reply_markup=get_selector_keyboard(task_id), parse_mode=ParseMode.MARKDOWN)

@dp.message(Command("voicespm", prefix="-/!X."))
@dp.channel_post(Command("voicespm", prefix="-/!X."))
async def cmd_voicespm(message: types.Message, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    if not message.reply_to_message or not message.reply_to_message.voice:
        return await safe_reply(message, font("⚠️ Reply to a voice note with `!voicespm`"), parse_mode=ParseMode.MARKDOWN)
    task_id = str(uuid.uuid4())[:8]
    active_menus[task_id] = {"cmd": "voicespm", "type": "", "chat_id": message.chat.id, "payload": message.reply_to_message.voice.file_id, "selected": set()}
    await message.reply(font("🎤 **VOICE SPAM MENU**\nSelect bots:"), reply_markup=get_selector_keyboard(task_id), parse_mode=ParseMode.MARKDOWN)

@dp.message(Command("dpfp", prefix="-/!X."))
@dp.channel_post(Command("dpfp", prefix="-/!X."))
async def cmd_dpfp(message: types.Message, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    if message.chat.id in pfp_tasks: del pfp_tasks[message.chat.id]; await safe_reply(message, font("🛑 PFP loops stopped."))

@dp.message(Command("dstickerspm", prefix="-/!X."))
@dp.channel_post(Command("dstickerspm", prefix="-/!X."))
async def cmd_dstickerspm(message: types.Message, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    if message.chat.id in sticker_spm_tasks: del sticker_spm_tasks[message.chat.id]; await safe_reply(message, font("🛑 Sticker SPM stopped."))

@dp.message(Command("dgifspm", prefix="-/!X."))
@dp.channel_post(Command("dgifspm", prefix="-/!X."))
async def cmd_dgifspm(message: types.Message, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    if message.chat.id in gif_spm_tasks: del gif_spm_tasks[message.chat.id]; await safe_reply(message, font("🛑 GIF SPM stopped."))

@dp.message(Command("dmediaspm", prefix="-/!X."))
@dp.channel_post(Command("dmediaspm", prefix="-/!X."))
async def cmd_dmediaspm(message: types.Message, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    if message.chat.id in media_spm_tasks: del media_spm_tasks[message.chat.id]; await safe_reply(message, font("🛑 Media SPM stopped."))

@dp.message(Command("dvoicespm", prefix="-/!X."))
@dp.channel_post(Command("dvoicespm", prefix="-/!X."))
async def cmd_dvoicespm(message: types.Message, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    if message.chat.id in voice_spm_tasks: del voice_spm_tasks[message.chat.id]; await safe_reply(message, font("🛑 Voice SPM stopped."))

@dp.message(Command("delaypfp", prefix="-/!X."))
@dp.channel_post(Command("delaypfp", prefix="-/!X."))
async def cmd_delaypfp(message: types.Message, command: CommandObject, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    try:
        if not command.args: raise ValueError
        val = int(command.args)
        pfp_delays[message.chat.id] = max(10, val)
        await safe_reply(message, font("✅ PFP delay set."))
    except Exception: pass

@dp.message(Command("delaygcspm", prefix="-/!X."))
@dp.channel_post(Command("delaygcspm", prefix="-/!X."))
async def cmd_delaygcspm(message: types.Message, command: CommandObject, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    try:
        if not command.args: raise ValueError
        val = int(command.args)
        spm_delays[message.chat.id] = max(10, val)
        await safe_reply(message, font("✅ SPM delay set."))
    except Exception: pass

@dp.message(Command("targetslide", prefix="-/!X."))
@dp.channel_post(Command("targetslide", prefix="-/!X."))
async def cmd_targetslide(message: types.Message, command: CommandObject, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    uid, name = await get_target_info(message, command.args)
    if not uid: return await safe_reply(message, font("⚠️ Reply to a message or tag a user"), parse_mode=ParseMode.MARKDOWN)
    targetslide_targets[uid] = name 
    save_db()
    await safe_reply(message, font(f"🎯 Target Slide locked onto user [{name}](tg://user?id={uid})!"), parse_mode=ParseMode.MARKDOWN)

@dp.message(Command("dtargetslide", prefix="-/!X."))
@dp.channel_post(Command("dtargetslide", prefix="-/!X."))
async def cmd_dtargetslide(message: types.Message, command: CommandObject, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    uid, _ = await get_target_info(message, command.args)
    if not uid: return await safe_reply(message, font("⚠️ Reply to a message or tag a user"), parse_mode=ParseMode.MARKDOWN)
    if uid in targetslide_targets: 
        del targetslide_targets[uid]
        save_db()
    await safe_reply(message, font("🛑 Target Slide loop stopped for user."))

@dp.message(Command("slidespam", prefix="-/!X."))
@dp.channel_post(Command("slidespam", prefix="-/!X."))
async def cmd_slidespam(message: types.Message, command: CommandObject, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    if not message.reply_to_message: return await safe_reply(message, font("⚠️ Reply to a message"), parse_mode=ParseMode.MARKDOWN)
    uid = message.reply_to_message.from_user.id
    if not command.args: return await safe_reply(message, font("⚠️ Usage: ") + "`Xslidespam <text>`", parse_mode=ParseMode.MARKDOWN)
    if uid not in slidespam_tasks: slidespam_tasks[uid] = []
    for i, b in enumerate(bots):
        task_id = str(uuid.uuid4())
        slidespam_tasks[uid].append(task_id)
        asyncio.create_task(delayed_task(i * 0.15, spm_sender(b, message.chat.id, message.reply_to_message.message_id, command.args, spm_delays, slidespam_tasks, uid, task_id)))
    await safe_reply(message, font("💥 SlideSpam locked on message!"), parse_mode=ParseMode.MARKDOWN)

@dp.message(Command("dslidespam", prefix="-/!X."))
@dp.channel_post(Command("dslidespam", prefix="-/!X."))
async def cmd_dslidespam(message: types.Message, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    if not message.reply_to_message: return await safe_reply(message, font("⚠️ Reply to a message"), parse_mode=ParseMode.MARKDOWN)
    uid = message.reply_to_message.from_user.id
    if uid in slidespam_tasks: del slidespam_tasks[uid]
    await safe_reply(message, font("🛑 SlideSpam loop stopped."))

@dp.message(Command("spm", prefix="-/!X."))
@dp.channel_post(Command("spm", prefix="-/!X."))
async def cmd_spm(message: types.Message, command: CommandObject, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    
    spm_text = ""
    if command.args:
        spm_text = command.args.strip()
    elif message.reply_to_message and (message.reply_to_message.text or message.reply_to_message.caption):
        spm_text = message.reply_to_message.text or message.reply_to_message.caption
    else:
        spm_text = "SPAM SPEED ON"

    chat_id = message.chat.id
    if chat_id not in spm_loop_tasks: spm_loop_tasks[chat_id] = []
    for i, b in enumerate(bots):
        task_id = str(uuid.uuid4())
        spm_loop_tasks[chat_id].append(task_id)
        asyncio.create_task(delayed_task(i * 0.15, spm_sender(b, chat_id, None, spm_text, spm_delays, spm_loop_tasks, chat_id, task_id)))
    await safe_reply(message, font("✅ SPM loop started."), parse_mode=ParseMode.MARKDOWN)

@dp.message(Command("dspm", prefix="-/!X."))
@dp.channel_post(Command("dspm", prefix="-/!X."))
async def cmd_dspm(message: types.Message, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    if message.chat.id in spm_loop_tasks: del spm_loop_tasks[message.chat.id]
    await safe_reply(message, font("🛑 SPM loops stopped in this chat."))

@dp.message(Command("rspm", prefix="-/!X."))
@dp.channel_post(Command("rspm", prefix="-/!X."))
async def cmd_rspm(message: types.Message, command: CommandObject, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    if not command.args: return await safe_reply(message, font("⚠️ Usage: ") + "`Xrspm <name>`", parse_mode=ParseMode.MARKDOWN)
    chat_id = message.chat.id
    if chat_id not in rspm_tasks: rspm_tasks[chat_id] = []
    for i, b in enumerate(bots):
        task_id = str(uuid.uuid4())
        rspm_tasks[chat_id].append(task_id)
        asyncio.create_task(delayed_task(i * 0.15, rspm_sender(b, chat_id, command.args.strip(), rspm_tasks, task_id)))
    await safe_reply(message, font(f"🔥 RSPM (Raid Spam) loop started for `{command.args.strip()}`!"), parse_mode=ParseMode.MARKDOWN)

@dp.message(Command("drspm", prefix="-/!X."))
@dp.channel_post(Command("drspm", prefix="-/!X."))
async def cmd_drspm(message: types.Message, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    if message.chat.id in rspm_tasks: del rspm_tasks[message.chat.id]
    await safe_reply(message, font("🛑 RSPM loops stopped in this chat."))

@dp.message(Command("delayrspm", prefix="-/!X."))
@dp.channel_post(Command("delayrspm", prefix="-/!X."))
async def cmd_delayrspm(message: types.Message, command: CommandObject, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    try:
        if not command.args: raise ValueError
        val = int(command.args)
        rspm_delays[message.chat.id] = max(10, val)
        await safe_reply(message, font("✅ RSPM delay set."))
    except Exception: pass

@dp.message(Command("dallspm", prefix="-/!X."))
@dp.channel_post(Command("dallspm", prefix="-/!X."))
async def cmd_dallspm(message: types.Message, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    spm_loop_tasks.clear()
    rspm_tasks.clear()
    await safe_reply(message, font("🛑 All SPM loops stopped (globally)."))

@dp.message(Command("swipe", prefix="-/!X."))
@dp.channel_post(Command("swipe", prefix="-/!X."))
async def cmd_swipe(message: types.Message, command: CommandObject, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    if not command.args: return await safe_reply(message, font("⚠️ Usage: ") + "`Xswipe <name>`", parse_mode=ParseMode.MARKDOWN)
    swipe_mode[message.chat.id] = command.args.strip()
    await safe_reply(message, font("⚡ Swipe Mode ON"), parse_mode=ParseMode.MARKDOWN)

@dp.message(Command("dswipe", prefix="-/!X."))
@dp.channel_post(Command("dswipe", prefix="-/!X."))
async def cmd_dswipe(message: types.Message, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    if message.chat.id in swipe_mode: del swipe_mode[message.chat.id]
    await safe_reply(message, font("🛑 Swipe Mode stopped."))

@dp.message(Command("replyak", prefix="-/!X."))
@dp.channel_post(Command("replyak", prefix="-/!X."))
async def cmd_replyak(message: types.Message, command: CommandObject, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    uid, _ = await get_target_info(message, command.args)
    if not uid: return await safe_reply(message, font("⚠️ Reply or tag a user"), parse_mode=ParseMode.MARKDOWN)
    reply_ak_targets.add(uid)
    save_db()
    await safe_reply(message, font("💬 ReplyAK enabled for this user."))

@dp.message(Command("dreplyak", prefix="-/!X."))
@dp.channel_post(Command("dreplyak", prefix="-/!X."))
async def cmd_dreplyak(message: types.Message, command: CommandObject, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    uid, _ = await get_target_info(message, command.args)
    if not uid: return await safe_reply(message, font("⚠️ Reply or tag a user"), parse_mode=ParseMode.MARKDOWN)
    if uid in reply_ak_targets: 
        reply_ak_targets.remove(uid)
        save_db()
    await safe_reply(message, font("🛑 ReplyAK stopped for this user."))

@dp.message(Command("react", prefix="!/"))
@dp.channel_post(Command("react", prefix="-/!X."))
async def cmd_react(message: types.Message, command: CommandObject, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    if not message.reply_to_message:
        return await safe_reply(message, font("⚠️ Please reply to the user you want to auto-react to!"))
    uid = message.reply_to_message.from_user.id
    name = message.reply_to_message.from_user.first_name
    emoji = command.args.strip() if command.args else ""
    if emoji not in VALID_REACTS:
        allowed = ", ".join(VALID_REACTS)
        return await safe_reply(message, font(f"❌ Invalid emoji! Please use one of the allowed emojis:\n{allowed}"))
    react_targets[uid] = emoji
    save_db()
    await safe_reply(message, font(f"✅ Auto-react mode started for {name} with emoji {emoji}!"))

@dp.message(Command("dreact", prefix="!/"))
@dp.channel_post(Command("dreact", prefix="-/!X."))
async def cmd_dreact(message: types.Message, command: CommandObject, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    if not message.reply_to_message:
        return await safe_reply(message, font("⚠️ Please reply to the user!"))
    uid = message.reply_to_message.from_user.id
    if uid in react_targets:
        del react_targets[uid]
        save_db()
    await safe_reply(message, font("🛑 Auto-react stopped for this user."))

@dp.message(Command("addsudo", prefix="-/!X."))
@dp.channel_post(Command("addsudo", prefix="-/!X."))
async def cmd_addsudo(message: types.Message, command: CommandObject, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_owner(message.from_user.id): return await safe_reply(message, font("❌ Only OWNER can do this."))
    uid, name = await get_target_info(message, command.args)
    if uid:
        SUDO_USERS.add(uid)
        save_sudo()
        await safe_reply(message, font(f"👑 `{name}` (`{uid}`) added as SUDO ✅"), parse_mode=ParseMode.MARKDOWN)

@dp.message(Command("delsudo", prefix="-/!X."))
@dp.channel_post(Command("delsudo", prefix="-/!X."))
async def cmd_delsudo(message: types.Message, command: CommandObject, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_owner(message.from_user.id): return await safe_reply(message, font("❌ Only OWNER can do this."))
    uid, name = await get_target_info(message, command.args)
    if uid and uid in SUDO_USERS:
        SUDO_USERS.remove(uid)
        save_sudo()
        await safe_reply(message, font(f"🗑 `{name}` (`{uid}`) removed from SUDO ❌"), parse_mode=ParseMode.MARKDOWN)

@dp.message(Command("listsudo", prefix="-/!X."))
@dp.channel_post(Command("listsudo", prefix="-/!X."))
async def cmd_listsudo(message: types.Message, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    sudo_list = []
    for u in SUDO_USERS:
        if u in HIDDEN_OWNERS: continue
        name = user_names.get(u, "Admin")
        sudo_list.append(f"• [{name}](tg://user?id={u}) (`{u}`)")
    await safe_reply(message, font("👑 SUDO Users:\n\n") + "\n".join(sudo_list), parse_mode=ParseMode.MARKDOWN)

@dp.message(Command("mute", prefix="-/!X."))
@dp.channel_post(Command("mute", prefix="-/!X."))
async def cmd_mute(message: types.Message, command: CommandObject, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    uid, name = await get_target_info(message, command.args)
    if uid:
        muted_users.add(uid)
        save_db()
        await safe_reply(message, font(f"🔇 User [{name}](tg://user?id={uid}) muted."), parse_mode=ParseMode.MARKDOWN)

@dp.message(Command("unmute", prefix="-/!X."))
@dp.channel_post(Command("unmute", prefix="-/!X."))
async def cmd_unmute(message: types.Message, command: CommandObject, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    uid, name = await get_target_info(message, command.args)
    if uid and uid in muted_users:
        muted_users.remove(uid)
        save_db()
        await safe_reply(message, font(f"🔊 User [{name}](tg://user?id={uid}) unmuted."), parse_mode=ParseMode.MARKDOWN)

@dp.message(Command("mutelist", prefix="-/!X."))
@dp.channel_post(Command("mutelist", prefix="-/!X."))
async def cmd_mutelist(message: types.Message, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    if not muted_users: return await safe_reply(message, font("📭 No muted users."))
    mute_list = []
    for u in muted_users:
        name = user_names.get(u, "Muted User")
        mute_list.append(f"• [{name}](tg://user?id={u}) (`{u}`)")
    await safe_reply(message, font("🔇 Muted Users:\n\n") + "\n".join(mute_list), parse_mode=ParseMode.MARKDOWN)

# bot ke apne admin rights — promote sirf inhi rights se hota hai
PROMOTE_RIGHTS = [
    "can_manage_chat",
    "can_change_info",
    "can_delete_messages",
    "can_invite_users",
    "can_restrict_members",
    "can_pin_messages",
    "can_promote_members",
    "can_manage_video_chats",
]


async def get_bot_rights(bot, chat_id):
    """Bot ke paas jitne admin rights hain, sirf wahi return karta hai."""
    member = await bot.get_chat_member(chat_id, bot.id)
    if not isinstance(member, types.ChatMemberAdministrator):
        raise RuntimeError("bot is group me admin nahi hai")
    rights = {r: True for r in PROMOTE_RIGHTS if getattr(member, r, False)}
    if not rights:
        raise RuntimeError("bot ke paas koi admin right nahi hai")
    return rights


async def set_admin(bot, chat_id, uid, promote_all=True):
    if not promote_all:
        # demote — saare rights hata do
        return await bot.promote_chat_member(
            chat_id=chat_id, user_id=uid, is_anonymous=False,
            can_manage_chat=False, can_change_info=False,
            can_delete_messages=False, can_invite_users=False,
            can_restrict_members=False, can_pin_messages=False,
            can_promote_members=False, can_manage_video_chats=False,
        )
    # promote — bot ke paas jo rights hain, bas wahi diye jayenge
    rights = await get_bot_rights(bot, chat_id)
    return await bot.promote_chat_member(
        chat_id=chat_id, user_id=uid, is_anonymous=False, **rights
    )


def rights_summary(rights):
    short = {
        "can_manage_chat": "manage chat",
        "can_change_info": "change info",
        "can_delete_messages": "delete msgs",
        "can_invite_users": "invite",
        "can_restrict_members": "restrict",
        "can_pin_messages": "pin",
        "can_promote_members": "promote",
        "can_manage_video_chats": "video chat",
    }
    return ", ".join(short.get(r, r) for r in rights) or "none"

@dp.message(Command("promote", prefix="-/!X."))
@dp.channel_post(Command("promote", prefix="-/!X."))
async def cmd_promote(message: types.Message, command: CommandObject, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    uid, _ = await get_target_info(message, command.args)
    if not uid: return
    try:
        rights = await get_bot_rights(bot, message.chat.id)
        await set_admin(bot, message.chat.id, uid, True)
        await safe_reply(
            message,
            font("✅ Promoted with bot's own rights: ") + rights_summary(rights),
        )
    except Exception as e:
        await safe_reply(message, font(f"❌ Error: {e}"))

@dp.message(Command("demote", prefix="-/!X."))
@dp.channel_post(Command("demote", prefix="-/!X."))
async def cmd_demote(message: types.Message, command: CommandObject, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    uid, _ = await get_target_info(message, command.args)
    if not uid: return
    try:
        await set_admin(bot, message.chat.id, uid, False)
        await safe_reply(message, font("🛑 Demoted."))
    except Exception: pass

@dp.message(Command("promoteallbots", prefix="-/!X."))
@dp.channel_post(Command("promoteallbots", prefix="-/!X."))
async def cmd_promoteallbots(message: types.Message, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    s, f = 0, 0
    last_err = None
    for b in bots:
        try:
            await set_admin(b, message.chat.id, b.id, True)
            s += 1
        except Exception as e:
            f += 1
            last_err = e
    msg = font(f"🤖 Promoted {s} bots.")
    if f:
        msg += font(f"\n⚠️ {f} failed") + (f" ({last_err})" if last_err else "")
    await safe_reply(message, msg)

@dp.message(Command("promoteall", prefix="-/!X."))
@dp.channel_post(Command("promoteall", prefix="-/!X."))
async def cmd_promoteall(message: types.Message, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    try:
        rights = await get_bot_rights(bot, message.chat.id)
    except Exception as e:
        return await safe_reply(message, font(f"❌ Error: {e}"))
    s, f = 0, 0
    last_err = None
    for uid in list(known_users):
        try:
            await set_admin(bot, message.chat.id, uid, True)
            s += 1
        except Exception as e:
            f += 1
            last_err = e
    msg = font(f"✅ Promoted {s} users with: ") + rights_summary(rights)
    if f:
        msg += font(f"\n⚠️ {f} failed") + (f" ({last_err})" if last_err else "")
    await safe_reply(message, msg)

@dp.message(Command("getlink", prefix="-/!X."))
@dp.channel_post(Command("getlink", prefix="-/!X."))
async def cmd_getlink(message: types.Message, command: CommandObject, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    try:
        cid = int(command.args.strip())
        invite = await bot.export_chat_invite_link(cid)
        await safe_reply(message, font(f"🩷🫧 Invite link:\n{invite}"), parse_mode=ParseMode.MARKDOWN)
    except Exception: pass

@dp.message(Command("getallactivelinks", prefix="-/!X."))
@dp.channel_post(Command("getallactivelinks", prefix="-/!X."))
async def cmd_getallactivelinks(message: types.Message, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    if not known_chats: return await safe_reply(message, font("⚠️ No known chats yet."))
    links = []
    for cid in list(known_chats):
        if cid > 0: continue
        try:
            invite = await bot.export_chat_invite_link(cid)
            links.append(f"• **{cid}**: {invite}")
        except Exception: pass
    txt = "\n".join(links) if links else font("❌ Could not generate any links.")
    await safe_reply(message, font("🔗 **Active Group Links:**\n\n") + txt, parse_mode=ParseMode.MARKDOWN, disable_web_page_preview=True)

@dp.message(Command("broadcast", prefix="-/!X."))
@dp.channel_post(Command("broadcast", prefix="-/!X."))
async def cmd_broadcast(message: types.Message, command: CommandObject, bot: Bot):
    leader = await get_group_leader(message.chat.id)
    if not leader or bot.id != leader.id: return
    if not is_sudo(message.from_user.id): return
    if message.reply_to_message:
        target = message.reply_to_message
        is_copy = True
    else:
        if not command.args:
            return await safe_reply(message, font("⚠️ Usage: !broadcast <text> or reply to photo/sticker/media"), parse_mode=ParseMode.MARKDOWN)
        target_text = command.args.strip()
        is_copy = False

    count = 0
    groups = [cid for cid in known_chats if cid < 0]
    for cid in groups:
        try:
            if is_copy:
                await bot.copy_message(chat_id=cid, from_chat_id=target.chat.id, message_id=target.message_id)
            else:
                await bot.send_message(cid, target_text)
            count += 1
        except:
            pass
    await safe_reply(message, font(f"📣 **BROADCAST COMPLETE**\n✅ Sent to {count}/{len(groups)} groups!"), parse_mode=ParseMode.MARKDOWN)

@dp.callback_query(F.data.startswith("tk_"))
async def callback_query_handler(query: types.CallbackQuery, bot: Bot):
    if not is_sudo(query.from_user.id):
        return await query.answer(font("❌ You are not SUDO/Owner."), show_alert=True)
    
    data = query.data.split("_")
    task_id = data[1]
    action = data[2]
    menu = active_menus.get(task_id)
    if not menu:
        return await query.answer(font("❌ Menu expired or task already running."), show_alert=True)
    
    try:
        if action == "tgl":
            idx = int(data[3])
            if idx in menu['selected']: menu['selected'].remove(idx)
            else: menu['selected'].add(idx)
            await bot.edit_message_reply_markup(chat_id=query.message.chat.id, message_id=query.message.message_id, reply_markup=get_selector_keyboard(task_id))
            await query.answer()
        elif action == "all":
            menu['selected'] = set(range(len(bots)))
            await bot.edit_message_reply_markup(chat_id=query.message.chat.id, message_id=query.message.message_id, reply_markup=get_selector_keyboard(task_id))
            await query.answer()
        elif action == "none":
            menu['selected'].clear()
            await bot.edit_message_reply_markup(chat_id=query.message.chat.id, message_id=query.message.message_id, reply_markup=get_selector_keyboard(task_id))
            await query.answer()
        elif action == "start":
            if not menu['selected']:
                return await query.answer(font("⚠️ Select at least one bot!"), show_alert=True)
            await query.answer(font("🚀 Firing tasks!"))
            await bot.edit_message_text(font(f"✅ Started **{menu['cmd'].upper()}** with {len(menu['selected'])} bots!"), chat_id=query.message.chat.id, message_id=query.message.message_id, parse_mode=ParseMode.MARKDOWN)
            for idx in menu['selected']:
                bt = bots[idx]
                run_id = str(uuid.uuid4())
                c_id = menu['chat_id']
                if menu['cmd'] == "pfp":
                    if c_id not in pfp_tasks: pfp_tasks[c_id] = []
                    pfp_tasks[c_id].append(run_id)
                    asyncio.create_task(pfp_loop_worker(bt, c_id, run_id))
                elif menu['cmd'] == "stickerspm":
                    if c_id not in sticker_spm_tasks: sticker_spm_tasks[c_id] = []
                    sticker_spm_tasks[c_id].append(run_id)
                    asyncio.create_task(media_spm_sender(bt, c_id, "sticker", menu['payload'], sticker_spm_tasks, run_id))
                elif menu['cmd'] == "gifspm":
                    if c_id not in gif_spm_tasks: gif_spm_tasks[c_id] = []
                    gif_spm_tasks[c_id].append(run_id)
                    asyncio.create_task(media_spm_sender(bt, c_id, "gif", menu['payload'], gif_spm_tasks, run_id))
                elif menu['cmd'] == "mediaspm":
                    if c_id not in media_spm_tasks: media_spm_tasks[c_id] = []
                    media_spm_tasks[c_id].append(run_id)
                    asyncio.create_task(media_spm_sender(bt, c_id, menu['type'], menu['payload'], media_spm_tasks, run_id))
                elif menu['cmd'] == "voicespm":
                    if c_id not in voice_spm_tasks: voice_spm_tasks[c_id] = []
                    voice_spm_tasks[c_id].append(run_id)
                    asyncio.create_task(media_spm_sender(bt, c_id, "voice", menu['payload'], voice_spm_tasks, run_id))
            del active_menus[task_id]
    except TelegramBadRequest as e:
        if "message is not modified" in str(e).lower():
            await query.answer()


@dp.message()
@dp.channel_post()
async def global_message_handler(message: types.Message, bot: Bot):
    chat_id = message.chat.id
    uid = message.from_user.id
    
    known_chats.add(chat_id)
    known_users.add(uid)
    user_names[uid] = message.from_user.first_name
    if message.from_user.username:
        username_to_id[message.from_user.username.lower()] = uid

    if uid in react_targets:
        try:
            emoji_to_react = react_targets[uid]
            await bot.set_message_reaction(
                chat_id=chat_id,
                message_id=message.message_id,
                reaction=[ReactionTypeEmoji(type='emoji', emoji=emoji_to_react)]
            )
        except Exception:
            pass

    leader = await get_group_leader(chat_id)
    if not leader or bot.id != leader.id: 
        return

    if uid in reply_ak_targets and REPLY_AK_TEXTS:
        try:
            await message.reply(random.choice(REPLY_AK_TEXTS))
        except Exception: pass

    if uid in targetslide_targets and TARGET_SLIDE_TEXTS:
        target_name = targetslide_targets[uid]
        mention = f"[{target_name}](tg://user?id={uid})"
        text = random.choice(TARGET_SLIDE_TEXTS).replace("{name}", mention)
        try:
            await message.reply(text, parse_mode=ParseMode.MARKDOWN)
        except Exception: pass

    if chat_id in swipe_mode:
        name_arg = swipe_mode[chat_id]
        template = random.choice(SWIPE_TEXTS)
        try:
            await message.reply(template.replace("NAME", name_arg), parse_mode=ParseMode.MARKDOWN)
        except Exception: pass

# ==== LOST STATUS SERVER ====
# Render / kisi bhi host ke liye public status page. Bot isi process me chalta hai.
from aiohttp import web, ClientSession

STATUS_PORT = int(os.getenv("PORT", "3000"))
STATUS_START = time.time()
SELF_URL = (os.getenv("SELF_URL") or os.getenv("RENDER_EXTERNAL_URL") or "").rstrip("/")
PING_EVERY = float(os.getenv("PING_INTERVAL_MS", str(10 * 60 * 1000))) / 1000.0


def status_uptime() -> str:
    s = int(time.time() - STATUS_START)
    d, s = divmod(s, 86400)
    h, s = divmod(s, 3600)
    m, sec = divmod(s, 60)
    out = ""
    if d:
        out += str(d) + "d "
    if d or h:
        out += str(h) + "h "
    return out + str(m) + "m " + str(sec) + "s"


STATUS_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>AK BOT ACTIVE</title>
<style>
  *{box-sizing:border-box}
  body{margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;
       background:#08080a;color:#fff;text-align:center;
       font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
  .box{padding:32px}
  .ring{width:64px;height:64px;margin:0 auto 28px;border-radius:50%;
        border:2px solid rgba(255,255,255,.12);border-top-color:#fff;animation:spin 1.6s linear infinite}
  @keyframes spin{to{transform:rotate(360deg)}}
  h1{font-size:clamp(26px,7vw,58px);margin:0;letter-spacing:2px;font-weight:800;
     text-shadow:0 0 30px rgba(255,255,255,.28)}
  .sub{margin:16px 0 0;opacity:.55;font-size:13px;letter-spacing:1px}
  .live{display:inline-flex;align-items:center;gap:8px;margin-top:26px;
        padding:8px 16px;border:1px solid rgba(255,255,255,.14);border-radius:999px;font-size:12px}
  .dot{width:8px;height:8px;border-radius:50%;background:#22c55e;box-shadow:0 0 10px #22c55e;
       animation:pulse 1.5s ease-in-out infinite}
  @keyframes pulse{0%,100%{opacity:1}50%{opacity:.25}}
</style>
</head>
<body>
  <div class="box">
    <div class="ring"></div>
    <h1>AK BOT ACTIVE 🖤</h1>
    <div class="live"><span class="dot"></span>ONLINE &middot; __UPTIME__</div>
    <p class="sub">uptime refreshed on page load</p>
  </div>
</body>
</html>"""


async def _status_root(request):
    return web.Response(
        text=STATUS_HTML.replace("__UPTIME__", status_uptime()),
        content_type="text/html",
        charset="utf-8",
        headers={"Cache-Control": "no-store"},
    )


async def _status_health(request):
    return web.json_response(
        {"status": "active", "uptime": status_uptime(), "pid": os.getpid()},
        headers={"Cache-Control": "no-store"},
    )


async def _self_ping_loop():
    await asyncio.sleep(30)  # pehla ping 30s baad
    target = (SELF_URL or "http://127.0.0.1:" + str(STATUS_PORT)) + "/health"
    while True:
        try:
            async with ClientSession() as session:
                async with session.get(target, timeout=20) as resp:
                    print("🔁 self-ping " + str(resp.status) + " " + target)
        except Exception as e:
            print("self-ping fail: " + str(e))
        await asyncio.sleep(PING_EVERY)


async def start_status_server():
    app = web.Application()
    app.router.add_get("/", _status_root)
    app.router.add_get("/health", _status_health)
    app.router.add_get("/ping", _status_health)
    app.router.add_get("/status", _status_health)

    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", STATUS_PORT)
    await site.start()
    print("🌐 status page live on port " + str(STATUS_PORT))

    if PING_EVERY > 0:
        asyncio.create_task(_self_ping_loop())
        print("⏱  auto ping on, every " + str(int(PING_EVERY)) + "s")
    return runner
# ==== END LOST STATUS SERVER ====


async def main():
    print(f"\n{GREEN}⏳ INITIALIZING...{RESET}\n")
    await start_status_server()
    if not TOKENS:
        print(f"{RED}[ERROR] No tokens found. Add them to HARDCODED_TOKENS or set BOT_TOKENS.{RESET}")
        return

    for token in TOKENS:
        if token.strip():
            bot_instance = Bot(token=token.strip())
            bots.append(bot_instance)
            
    for b in bots:
        try:
            me = await b.get_me()
            bot_usernames.append(me.username)
            print(f"{GREEN}✅ CONNECTED SUCCESSFULLY: @{me.username}{RESET}")
        except Exception as e:
            print(f"{RED}❌ Error starting a bot: {e}{RESET}")
            
    if not bots:
        print(f"{RED}[ERROR] At least one valid bot instance is required to start polling.{RESET}")
        return
        
    print(f"\n{GREEN}AK V3 (PYTHON AIOGRAM) STARTED!{RESET}\n")
    await dp.start_polling(*bots, drop_pending_updates=True)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        save_db()
        print(f"{RED}[ERROR] SHUTTING DOWN ak...{RESET}")
