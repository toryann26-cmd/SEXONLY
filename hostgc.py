# -*- coding: utf-8 -*-
import telebot
import subprocess
import os
import sys

os.environ["PYTHONIOENCODING"] = "utf-8"

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except:
    pass
    
import zipfile
import tempfile
import shutil
from telebot import types
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
import time
from datetime import datetime, timedelta
import psutil
import sqlite3
import json
import logging
import signal
import threading
import re
import atexit
import requests
import hashlib
import mimetypes
import struct
import urllib.request

# --- Flask Keep Alive ---
from flask import Flask
from threading import Thread

app = Flask('')

@app.route('/')
def home():
    return "bot is running...."

def run_flask():
    port = int(os.environ.get("PORT", 8080))
    app.run(host='0.0.0.0', port=port)

def keep_alive():
    t = Thread(target=run_flask)
    t.daemon = True
    t.start()
    print("Flask Keep-Alive server started.")
# --- End Flask Keep Alive ---

# --- Configuration ---
TOKEN = os.environ.get('BOT_TOKEN', '9056365347:AAFwT4KMf5HvGmsa0lmHntmFXvkSsc6kSPY')
OWNER_ID = int(os.environ.get('OWNER_ID', '8729846345'))
ADMIN_ID = 8729846345 #yeha koi admin ya tumhara chat id dalo
YOUR_USERNAME = '@impxsend' #yeha tumhra username dalna
UPDATE_CHANNEL = 'https://t.me/kengzura4' #yeha chnl link dalo

# --- OpenRouter AI Configuration ---
OPENROUTER_API_KEY = os.environ.get('OPENROUTER_API_KEY', '')
AI_SCAN_ENABLED = bool(OPENROUTER_API_KEY)
FORCE_JOIN_CHANNELS = {
    "@sexnote_gc": "🖇️ 𝐂ʜᴀᴛ 𝐆ᴄ",
}

# Folder setup - using absolute paths
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
UPLOAD_BOTS_DIR = os.path.join(BASE_DIR, 'upload_bots')
IROTECH_DIR = os.path.join(BASE_DIR, 'inf')
DATABASE_PATH = os.path.join(IROTECH_DIR, 'bot_data.db')

# File upload limits
FREE_USER_LIMIT = 2
SUBSCRIBED_USER_LIMIT = 350
ADMIN_LIMIT = 500
OWNER_LIMIT = float('inf')

# Create necessary directories
os.makedirs(UPLOAD_BOTS_DIR, exist_ok=True)
os.makedirs(IROTECH_DIR, exist_ok=True)

# Initialize bot
bot = telebot.TeleBot(TOKEN)

# --- Data structures ---
bot_scripts = {}
user_subscriptions = {}
user_files = {}
active_users = set()
admin_ids = {ADMIN_ID, OWNER_ID}
bot_locked = False
file_db = {}

# File Approval System
pending_files = {}

banned_users = set()
banned_usernames = set()
restricted_users = set()   # Users who cannot upload files (restricted by owner/admin)
maintenance_mode = False    # Maintenance mode - only owner/admin can use bot
custom_limits = {}          # Per-user custom file limits {user_id: limit}
ban_reasons = {}            # {user_id: reason}
restrict_reasons = {}       # {user_id: reason}
hosted_bots = {}            # {bot_token: {host_user_id, chat_id, bot_username}}

# --- Malware Detection Configuration ---
MALWARE_SIGNATURES = [
    b'MZ',  # Windows executable
    b'\x7fELF',  # Linux executable
    b'\xfe\xed\xfa',  # Mach-O binary
    b'\xce\xfa\xed\xfe',  # Mach-O binary (reverse)
    b'PK',  # ZIP archive (could be encrypted)
    b'Rar!',  # RAR archive
]

ENCRYPTED_FILE_INDICATORS = [
    b'openssl',
    b'encrypted',
    b'cipher',
    b'DES',
    b'RSA',
    b'GPG',
    b'PGP',
]

SUSPICIOUS_KEYWORDS = [
    b'ransomware',
    b'trojan',
    b'virus',
    b'malware',
    b'backdoor',
    b'exploit',
    b'payload',
    b'botnet',
    b'keylogger',
    b'rootkit',
]

# --- RDP & Privilege Escalation Detection ---
RDP_KEYWORDS = [
    # RDP enable/configure
    b'fDenyTSConnections',
    b'TerminalServices',
    b'EnableRDP',
    b'rdpclip',
    b'mstsc',
    b'Remote Desktop',
    b'TerminalServer',
    # Firewall/port open for RDP
    b'netsh firewall',
    b'netsh advfirewall',
    b'3389',
    # Password change via net user
    b'net user',
    b'net localgroup',
    b'net localgroup administrators',
    # Registry-based RDP changes
    b'reg add.*HKLM.*Terminal',
    b'CurrentControlSet\\\\Control\\\\Terminal',
    # Privilege escalation
    b'whoami /priv',
    b'SeDebugPrivilege',
    b'SeTakeOwnershipPrivilege',
    b'SeImpersonatePrivilege',
    # Add user to admin group (common RDP attack pattern)
    b'administrators',
    b'net user.*password',
    # PowerShell RDP commands
    b'Set-ItemProperty.*fDenyTSConnections',
    b'Enable-NetFirewallRule.*RemoteDesktop',
]

# File extensions that are always dangerous
ALWAYS_BLOCKED_EXTENSIONS = [
    '.exe', '.dll', '.bat', '.cmd', '.scr', '.com', '.pif',
    '.application', '.gadget', '.msi', '.msp', '.hta', '.cpl',
    '.msc', '.jar', '.bin', '.deb', '.rpm', '.apk', '.app',
    '.dmg', '.iso', '.img', '.vbs', '.wsf', '.ps1', '.psm1',
    '.psd1', '.reg', '.inf', '.sys', '.drv', '.lnk',
]

# --- Logging Setup ---
logging.basicConfig(level=logging.INFO,
                    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# --- Command Button Layouts (ReplyKeyboardMarkup) ---
COMMAND_BUTTONS_LAYOUT_USER_SPEC = [
    ["𝐔ᴘᴅᴀᴛᴇs 𝐂ʜᴀɴɴᴇʟ 🫶🏻😮‍💨"],
    ["𝐔ᴘʟᴏᴀᴅ 𝐅ɪʟᴇ 🗂", "𝐂ʜᴇᴄᴋ 𝐅ɪʟᴇ 📁"],
    ["𝐁ᴏᴛ 𝐒ᴘᴇᴇᴅ ⚡", "𝐒ᴛᴀᴛɪsᴛɪᴄs 📊"],
    ["𝐇ᴏsᴛ ᴀ 𝐁ᴏᴛ 🤖", "𝐌ʏ 𝐇ᴏsᴛᴇᴅ 𝐁ᴏᴛs 🤖"],
    ["𝐒ᴇɴᴅ 𝐂ᴏᴍᴍᴀɴᴅ 📥", "𝐂ᴏɴᴛᴀᴄᴛ 𝐎ᴡɴᴇʀ 📞"],
    ["𝐌ʏ 𝐈ɴꜰᴏ 🆔", "𝐇ᴇʟᴘ 🆘"],
    ["𝐀ʙᴏᴜᴛ 𝐁ᴏᴛ 🌐", "𝐆ᴇᴛ 𝐏ʀᴇᴍɪᴜᴍ ⭐"]
]
ADMIN_COMMAND_BUTTONS_LAYOUT_USER_SPEC = [
    ["𝐔ᴘᴅᴀᴛᴇs 𝐂ʜᴀɴɴᴇʟ 🫶🏻😮‍💨"],
    ["𝐔ᴘʟᴏᴀᴅ 𝐅ɪʟᴇ 🗂", "𝐂ʜᴇᴄᴋ 𝐅ɪʟᴇ 📁"],
    ["𝐁ᴏᴛ 𝐒ᴘᴇᴇᴅ ⚡", "𝐒ᴛᴀᴛɪsᴛɪᴄs 📊"],
    ["𝐇ᴏsᴛ ᴀ 𝐁ᴏᴛ 🤖", "𝐌ʏ 𝐇ᴏsᴛᴇᴅ 𝐁ᴏᴛs 🤖"],
    ["𝐒ᴜʙsᴄʀɪᴘᴛɪᴏɴs 💳", "𝐁ʀᴏᴀᴅᴄᴀsᴛ 📢"],
    ["𝐋ᴏᴄᴋ 𝐁ᴏᴛ 🔒", "𝐑ᴜɴɴɪɴɢ 𝐀ʟʟ 𝐂ᴏᴅᴇ 🟢"],
    ["𝐒ᴇɴᴅ 𝐂ᴏᴍᴍᴀɴᴅ 📥", "𝐀ᴅᴍɪɴ 𝐏ᴀɴᴇʟ 👑"],
    ["𝐁ᴀɴ 𝐔sᴇʀ 🚫", "𝐔ɴʙᴀɴ 𝐔sᴇʀ ✅"],
    ["𝐑ᴇsᴛʀɪᴄᴛ 𝐔sᴇʀ 🔇", "𝐔ɴʀᴇsᴛʀɪᴄᴛ 𝐔sᴇʀ 🔊"],
    ["𝐏ᴇɴᴅɪɴɢ 𝐅ɪʟᴇs 📋", "𝐒ᴇᴀʀᴄʜ 𝐔sᴇʀ 🔍"],
    ["𝐂ᴏɴᴛᴀᴄᴛ 𝐎ᴡɴᴇʀ 📞", "𝐇ᴇʟᴘ 🆘"]
]
OWNER_COMMAND_BUTTONS_LAYOUT = [
    ["𝐔ᴘᴅᴀᴛᴇs 𝐂ʜᴀɴɴᴇʟ 🫶🏻😮‍💨"],
    ["𝐔ᴘʟᴏᴀᴅ 𝐅ɪʟᴇ 🗂", "𝐂ʜᴇᴄᴋ 𝐅ɪʟᴇ 📁"],
    ["𝐁ᴏᴛ 𝐒ᴘᴇᴇᴅ ⚡", "𝐒ᴛᴀᴛɪsᴛɪᴄs 📊"],
    ["𝐇ᴏsᴛ ᴀ 𝐁ᴏᴛ 🤖", "𝐌ʏ 𝐇ᴏsᴛᴇᴅ 𝐁ᴏᴛs 🤖"],
    ["𝐒ᴜʙsᴄʀɪᴘᴛɪᴏɴs 💳", "𝐁ʀᴏᴀᴅᴄᴀsᴛ 📢"],
    ["𝐋ᴏᴄᴋ 𝐁ᴏᴛ 🔒", "𝐑ᴜɴɴɪɴɢ 𝐀ʟʟ 𝐂ᴏᴅᴇ 🟢"],
    ["𝐒ᴇɴᴅ 𝐂ᴏᴍᴍᴀɴᴅ 📥", "𝐀ᴅᴍɪɴ 𝐏ᴀɴᴇʟ 👑"],
    ["𝐁ᴀɴ 𝐔sᴇʀ 🚫", "𝐔ɴʙᴀɴ 𝐔sᴇʀ ✅"],
    ["𝐑ᴇsᴛʀɪᴄᴛ 𝐔sᴇʀ 🔇", "𝐔ɴʀᴇsᴛʀɪᴄᴛ 𝐔sᴇʀ 🔊"],
    ["𝐔sᴇʀ 𝐈ɴꜰᴏ 👁", "𝐀ʟʟ 𝐔sᴇʀs 📋"],
    ["𝐒ᴛᴏᴘ 𝐀ʟʟ 𝐒ᴄʀɪᴘᴛs 🛑", "𝐒ʏsᴛᴇᴍ 𝐈ɴꜰᴏ 💻"],
    ["𝐌ᴀɪɴᴛᴇɴᴀɴᴄᴇ 𝐌ᴏᴅᴇ 🏗", "𝐎ᴡɴᴇʀ 𝐏ᴀɴᴇʟ 🔧"],
    ["𝐏ᴇɴᴅɪɴɢ 𝐅ɪʟᴇs 📋", "𝐒ᴇᴀʀᴄʜ 𝐔sᴇʀ 🔍"],
    ["𝐀ʟʟ 𝐇ᴏsᴛᴇᴅ 𝐁ᴏᴛs 🤖", "𝐀𝐈 𝐒ᴇᴛᴛɪɴɢs ⚙️"],
    ["𝐂ᴏɴᴛᴀᴄᴛ 𝐎ᴡɴᴇʀ 📞", "𝐇ᴇʟᴘ 🆘"]
]

def send_force_join_msg(chat_id):
    markup = types.InlineKeyboardMarkup(row_width=1)

    for ch, name in FORCE_JOIN_CHANNELS.items():
        if str(ch).startswith("http://") or str(ch).startswith("https://"):
            url = str(ch)
        else:
            url = f"https://t.me/{str(ch).replace('@', '')}"
        markup.add(
            types.InlineKeyboardButton(
                text=name,
                url=url
            )
        )

    markup.add(
        types.InlineKeyboardButton(
            "✅ Joined All",
            callback_data="force_join_check"
        )
    )

    bot.send_message(
        chat_id,
        "𝐉𝐎𝐈𝐍 𝐆𝐂 𝐓𝐎 𝐔𝐒𝐄 𝐌𝐄 🤍🌙:",
        reply_markup=markup
    )


def is_user_joined_all(user_id):
    try:
        for ch in FORCE_JOIN_CHANNELS.keys():
            member = bot.get_chat_member(ch, user_id)

            if member.status not in [
                'member',
                'administrator',
                'creator'
            ]:
                return False

        return True

    except Exception as e:
        logger.warning(
            f"Force join check error for {user_id}: {e}"
        )
        return False

# --- Database Setup ---
def init_db():
    """Initialize the database with required tables"""
    logger.info(f"Initializing database at: {DATABASE_PATH}")
    try:
        conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
        c = conn.cursor()
        c.execute('''CREATE TABLE IF NOT EXISTS subscriptions
                     (user_id INTEGER PRIMARY KEY, expiry TEXT)''')
        c.execute('''CREATE TABLE IF NOT EXISTS user_files
                     (user_id INTEGER, file_name TEXT, file_type TEXT,
                      PRIMARY KEY (user_id, file_name))''')
        c.execute('''CREATE TABLE IF NOT EXISTS active_users
                     (user_id INTEGER PRIMARY KEY)''')
        c.execute('''CREATE TABLE IF NOT EXISTS admins
                     (user_id INTEGER PRIMARY KEY)''')
        c.execute('''CREATE TABLE IF NOT EXISTS banned_users
                     (user_id INTEGER PRIMARY KEY, reason TEXT, banned_by INTEGER, banned_at TEXT)''')
        c.execute('''CREATE TABLE IF NOT EXISTS restricted_users
                     (user_id INTEGER PRIMARY KEY, reason TEXT, restricted_by INTEGER, restricted_at TEXT)''')
        c.execute('''CREATE TABLE IF NOT EXISTS custom_limits
                     (user_id INTEGER PRIMARY KEY, file_limit INTEGER)''')
        c.execute('''CREATE TABLE IF NOT EXISTS hosted_bots
                     (host_user_id INTEGER, bot_token TEXT PRIMARY KEY, chat_id INTEGER,
                      bot_username TEXT, created_at TEXT)''')
        c.execute('INSERT OR IGNORE INTO admins (user_id) VALUES (?)', (OWNER_ID,))
        if ADMIN_ID != OWNER_ID:
            c.execute('INSERT OR IGNORE INTO admins (user_id) VALUES (?)', (ADMIN_ID,))
        conn.commit()
        conn.close()
        logger.info("Database initialized successfully.")
    except Exception as e:
        logger.error(f"❌ Database initialization error: {e}", exc_info=True)

def load_data():
    """Load data from database into memory"""
    logger.info("Loading data from database...")
    try:
        conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
        c = conn.cursor()

        # Load subscriptions
        c.execute('SELECT user_id, expiry FROM subscriptions')
        for user_id, expiry in c.fetchall():
            try:
                user_subscriptions[user_id] = {'expiry': datetime.fromisoformat(expiry)}
            except ValueError:
                logger.warning(f"⚠️ Invalid expiry date format for user {user_id}: {expiry}. Skipping.")

        # Load user files
        c.execute('SELECT user_id, file_name, file_type FROM user_files')
        for user_id, file_name, file_type in c.fetchall():
            if user_id not in user_files:
                user_files[user_id] = []
            user_files[user_id].append((file_name, file_type))

        # Load active users
        c.execute('SELECT user_id FROM active_users')
        active_users.update(user_id for (user_id,) in c.fetchall())

        # Load admins
        c.execute('SELECT user_id FROM admins')
        admin_ids.update(user_id for (user_id,) in c.fetchall())

        # Load banned users
        c.execute('SELECT user_id, reason FROM banned_users')
        for uid, reason in c.fetchall():
            banned_users.add(uid)
            if reason:
                ban_reasons[uid] = reason

        # Load restricted users
        c.execute('SELECT user_id, reason FROM restricted_users')
        for uid, reason in c.fetchall():
            restricted_users.add(uid)
            if reason:
                restrict_reasons[uid] = reason

        # Load custom limits
        c.execute('SELECT user_id, file_limit FROM custom_limits')
        for uid, limit in c.fetchall():
            custom_limits[uid] = limit

        # Load hosted bots
        c.execute('SELECT host_user_id, bot_token, chat_id, bot_username FROM hosted_bots')
        for host_uid, token, chat_id, bot_username in c.fetchall():
            hosted_bots[token] = {'host_user_id': host_uid, 'chat_id': chat_id, 'bot_username': bot_username}

        conn.close()
        logger.info(f"Data loaded: {len(active_users)} users, {len(user_subscriptions)} subscriptions, {len(admin_ids)} admins, {len(banned_users)} banned, {len(restricted_users)} restricted.")
    except Exception as e:
        logger.error(f"❌ Error loading data: {e}", exc_info=True)

# Initialize DB and Load Data at startup
init_db()
load_data()
# --- End Database Setup ---

# --- Malware Detection Functions ---
# Replace the magic import and is_suspicious_file function

def get_file_type(file_content):
    """Determine file type using magic numbers and mimetypes"""
    # Common file signatures
    signatures = {
        b'\x7fELF': 'application/x-executable',
        b'MZ': 'application/x-dosexec',
        b'\xfe\xed\xfa': 'application/x-mach-binary',
        b'\xce\xfa\xed\xfe': 'application/x-mach-binary',
        b'PK': 'application/zip',
        b'Rar!': 'application/x-rar',
    }
    
    for signature, mime_type in signatures.items():
        if file_content.startswith(signature):
            return mime_type
    
    # Fallback to extension-based detection or return unknown
    return 'application/octet-stream'

def is_suspicious_file(file_content, file_name):
    """
    Check if file contains malware signatures, encrypted content, or suspicious keywords.
    Returns (is_suspicious, reason)
    """
    file_lower = file_name.lower()
    
    # Check file extensions first (same as before)
    suspicious_extensions = ['.exe', '.dll', '.bat', '.cmd', '.scr', '.com', '.pif', '.application', '.gadget',
                            '.msi', '.msp', '.com', '.scr', '.hta', '.cpl', '.msc', '.jar', '.bin', '.deb', '.rpm',
                            '.apk', '.app', '.dmg', '.iso', '.img']
    
    if any(file_lower.endswith(ext) for ext in suspicious_extensions):
        return True, f"Suspicious file extension: {file_name}"
    
    # Check for malware signatures in file content
    for signature in MALWARE_SIGNATURES:
        if file_content.startswith(signature):
            return True, f"Malware signature detected: {signature}"
    
    # Check for encrypted file indicators
    sample_size = min(len(file_content), 4096)
    file_sample = file_content[:sample_size]
    
    for indicator in ENCRYPTED_FILE_INDICATORS:
        if indicator in file_sample:
            return True, f"Encrypted file indicator: {indicator.decode('utf-8', errors='ignore')}"
    
    # Check for suspicious keywords in first 8KB
    sample_text = file_sample.decode('utf-8', errors='ignore').lower()
    for keyword in SUSPICIOUS_KEYWORDS:
        if keyword.decode('utf-8').lower() in sample_text:
            return True, f"Suspicious keyword found: {keyword.decode('utf-8')}"
    
    # Check file type using our custom function instead of magic
    try:
        file_type = get_file_type(file_sample)
        if file_type in ['application/x-dosexec', 'application/x-executable', 'application/x-mach-binary']:
            return True, f"Executable file type detected: {file_type}"
    except Exception as e:
        logger.warning(f"Could not determine file type: {e}")
    
    return False, "File appears safe"

def check_rdp_patterns(file_content, file_name):
    """
    Scan file for RDP exploitation, password-change, and privilege-escalation patterns.
    Returns (is_dangerous, reason).
    """
    file_lower = file_name.lower()
    sample_size = min(len(file_content), 16384)  # scan first 16KB
    file_sample = file_content[:sample_size]
    sample_text_lower = file_sample.decode('utf-8', errors='ignore').lower()

    # Check always-blocked extensions
    if any(file_lower.endswith(ext) for ext in ALWAYS_BLOCKED_EXTENSIONS):
        return True, f"Blocked file extension detected: {file_lower}"

    # Check RDP keywords (bytes)
    for kw in RDP_KEYWORDS:
        kw_str = kw.decode('utf-8', errors='ignore').lower()
        if kw_str in sample_text_lower:
            return True, f"RDP/privilege-escalation pattern detected: '{kw_str}'"

    # Additional text-level checks for password manipulation and ownership changes
    dangerous_patterns = [
        ('net user', 'password manipulation via net user'),
        ('net localgroup administrators', 'adding user to administrators group'),
        ('reg add', 'registry modification (possible RDP backdoor)'),
        ('netsh', 'network/firewall manipulation'),
        ('sc config', 'service configuration manipulation'),
        ('wmic useraccount', 'user account manipulation via WMIC'),
        ('set-itemproperty', 'registry property manipulation (PowerShell)'),
        ('invoke-expression', 'code execution via Invoke-Expression'),
        ('downloadstring', 'remote code download'),
        ('iex (', 'PowerShell eval execution'),
        ('bypass executionpolicy', 'PowerShell execution policy bypass'),
        ('addprincipaltogroup', 'group membership manipulation'),
        ('takeown', 'ownership takeover command'),
        ('icacls', 'file permission manipulation'),
        ('cacls', 'legacy file permission manipulation'),
    ]
    for pattern, description in dangerous_patterns:
        if pattern in sample_text_lower:
            return True, f"Dangerous pattern detected: {description}"

    return False, "No RDP/privilege-escalation patterns found"


def ai_scan_file(file_content, file_name, user_id):
    """
    Use OpenRouter AI (deepseek/deepseek-v4-flash) to scan file content for malicious intent.
    Returns (is_safe, reason, ai_used).
    """
    if not AI_SCAN_ENABLED or not OPENROUTER_API_KEY:
        return True, "AI scan skipped (no API key)", False

    try:
        sample_size = min(len(file_content), 8192)  # send up to 8KB to AI
        code_sample = file_content[:sample_size].decode('utf-8', errors='replace')

        prompt = f"""You are a security expert analyzing code for malicious behavior.
Analyze the following code snippet and determine if it contains ANY of these threats:
1. RDP exploitation (enabling RDP, changing RDP settings)
2. Password modification (changing system/user passwords without authorization)
3. Privilege escalation (adding users to admin groups, changing file ownership)
4. Backdoors or remote access trojans
5. Malware behavior (keyloggers, ransomware, botnets, spyware)
6. Code that automatically grants ownership/admin rights to unauthorized users

File: {file_name}
Code:
```
{code_sample}
```

Respond with ONLY a JSON object:
{{"is_malicious": true/false, "reason": "brief explanation", "threat_type": "category or none"}}"""

        import urllib.request
        import json as _json
        payload = _json.dumps({
            "model": "deepseek/deepseek-v4-flash",
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0,
            "max_tokens": 300
        }).encode('utf-8')

        req = urllib.request.Request(
            "https://openrouter.ai/api/v1/chat/completions",
            data=payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {OPENROUTER_API_KEY}",
                "HTTP-Referer": "https://telegram-bot",
                "X-Title": "TelegramBotMalwareScan"
            },
            method="POST"
        )

        with urllib.request.urlopen(req, timeout=20) as resp:
            result = _json.loads(resp.read().decode('utf-8'))

        ai_response_text = result['choices'][0]['message']['content'].strip()
        # Strip markdown code fences if model wraps its JSON
        if ai_response_text.startswith('```'):
            ai_response_text = ai_response_text.split('```')[1]
            if ai_response_text.startswith('json'):
                ai_response_text = ai_response_text[4:]
        ai_result = _json.loads(ai_response_text.strip())
        is_malicious = ai_result.get('is_malicious', False)
        reason = ai_result.get('reason', 'No details')
        threat_type = ai_result.get('threat_type', 'unknown')

        if is_malicious:
            logger.warning(f"🤖 OpenRouter AI flagged {file_name} for user {user_id}: [{threat_type}] {reason}")
            return False, f"AI Security Alert [{threat_type}]: {reason}", True
        else:
            logger.info(f"🤖 OpenRouter AI scan passed for {file_name}: {reason}")
            return True, f"AI scan passed: {reason}", True

    except Exception as e:
        logger.warning(f"OpenRouter AI scan error for {file_name}: {e}")
        return True, f"AI scan unavailable (error): {e}", False


def scan_file_for_malware(file_content, file_name, user_id):
    """
    Comprehensive malware scan for uploaded files.
    Only owner can bypass these checks.
    Checks: magic-byte signatures, suspicious keywords, RDP patterns, AI scan.
    """
    if user_id == OWNER_ID:
        return True, "Owner bypassed security check"

    # 1. Basic signature + keyword scan
    is_suspicious, reason = is_suspicious_file(file_content, file_name)
    if is_suspicious:
        logger.warning(f"🚨 Malware detected in {file_name} from user {user_id}: {reason}")
        return False, f"Security violation: {reason}"

    # 2. RDP / privilege-escalation scan
    is_rdp_dangerous, rdp_reason = check_rdp_patterns(file_content, file_name)
    if is_rdp_dangerous:
        logger.warning(f"🚨 RDP/privilege threat in {file_name} from user {user_id}: {rdp_reason}")
        return False, f"RDP/Privilege-escalation threat: {rdp_reason}"

    # 3. AI-powered scan (if enabled)
    is_ai_safe, ai_reason, ai_used = ai_scan_file(file_content, file_name, user_id)
    if not is_ai_safe:
        return False, ai_reason

    scan_note = " (AI-verified)" if ai_used else ""
    return True, f"File passed security check{scan_note}"

# --- Helper Functions ---
def get_user_folder(user_id):
    """Get or create user's folder for storing files"""
    user_folder = os.path.join(UPLOAD_BOTS_DIR, str(user_id))
    os.makedirs(user_folder, exist_ok=True)
    return user_folder

def get_user_file_limit(user_id):
    """Get the file upload limit for a user"""
    if user_id == OWNER_ID: return OWNER_LIMIT
    if user_id in custom_limits: return custom_limits[user_id]
    if user_id in admin_ids: return ADMIN_LIMIT
    if user_id in user_subscriptions and user_subscriptions[user_id]['expiry'] > datetime.now():
        return SUBSCRIBED_USER_LIMIT
    return FREE_USER_LIMIT

def get_user_file_count(user_id):
    """Get the number of files uploaded by a user"""
    return len(user_files.get(user_id, []))

def is_bot_running(script_owner_id, file_name):
    """Check if a bot script is currently running for a specific user"""
    script_key = f"{script_owner_id}_{file_name}"
    script_info = bot_scripts.get(script_key)
    if script_info and script_info.get('process'):
        try:
            proc = psutil.Process(script_info['process'].pid)
            is_running = proc.is_running() and proc.status() != psutil.STATUS_ZOMBIE
            if not is_running:
                logger.warning(f"Process {script_info['process'].pid} for {script_key} found in memory but not running/zombie. Cleaning up.")
                if 'log_file' in script_info and hasattr(script_info['log_file'], 'close') and not script_info['log_file'].closed:
                    try:
                        script_info['log_file'].close()
                    except Exception as log_e:
                        logger.error(f"Error closing log file during zombie cleanup {script_key}: {log_e}")
                if script_key in bot_scripts:
                    del bot_scripts[script_key]
            return is_running
        except psutil.NoSuchProcess:
            logger.warning(f"Process for {script_key} not found (NoSuchProcess). Cleaning up.")
            if 'log_file' in script_info and hasattr(script_info['log_file'], 'close') and not script_info['log_file'].closed:
                try:
                    script_info['log_file'].close()
                except Exception as log_e:
                    logger.error(f"Error closing log file during cleanup of non-existent process {script_key}: {log_e}")
            if script_key in bot_scripts:
                del bot_scripts[script_key]
            return False
        except Exception as e:
            logger.error(f"Error checking process status for {script_key}: {e}", exc_info=True)
            return False
    return False

def kill_process_tree(process_info):
    """Kill a process and all its children, ensuring log file is closed."""
    pid = None
    log_file_closed = False
    script_key = process_info.get('script_key', 'N/A')

    try:
        if 'log_file' in process_info and hasattr(process_info['log_file'], 'close') and not process_info['log_file'].closed:
            try:
                process_info['log_file'].close()
                log_file_closed = True
                logger.info(f"Closed log file for {script_key} (PID: {process_info.get('process', {}).get('pid', 'N/A')})")
            except Exception as log_e:
                logger.error(f"Error closing log file during kill for {script_key}: {log_e}")

        process = process_info.get('process')
        if process and hasattr(process, 'pid'):
            pid = process.pid
            if pid:
                try:
                    parent = psutil.Process(pid)
                    children = parent.children(recursive=True)
                    logger.info(f"Attempting to kill process tree for {script_key} (PID: {pid}, Children: {[c.pid for c in children]})")

                    for child in children:
                        try:
                            child.terminate()
                            logger.info(f"Terminated child process {child.pid} for {script_key}")
                        except psutil.NoSuchProcess:
                            logger.warning(f"Child process {child.pid} for {script_key} already gone.")
                        except Exception as e:
                            logger.error(f"Error terminating child {child.pid} for {script_key}: {e}. Trying kill...")
                            try:
                                child.kill()
                                logger.info(f"Killed child process {child.pid} for {script_key}")
                            except Exception as e2:
                                logger.error(f"Failed to kill child {child.pid} for {script_key}: {e2}")

                    gone, alive = psutil.wait_procs(children, timeout=1)
                    for p in alive:
                        logger.warning(f"Child process {p.pid} for {script_key} still alive. Killing.")
                        try:
                            p.kill()
                        except Exception as e:
                            logger.error(f"Failed to kill child {p.pid} for {script_key} after wait: {e}")

                    try:
                        parent.terminate()
                        logger.info(f"Terminated parent process {pid} for {script_key}")
                        try:
                            parent.wait(timeout=1)
                        except psutil.TimeoutExpired:
                            logger.warning(f"Parent process {pid} for {script_key} did not terminate. Killing.")
                            parent.kill()
                            logger.info(f"Killed parent process {pid} for {script_key}")
                    except psutil.NoSuchProcess:
                        logger.warning(f"Parent process {pid} for {script_key} already gone.")
                    except Exception as e:
                        logger.error(f"Error terminating parent {pid} for {script_key}: {e}. Trying kill...")
                        try:
                            parent.kill()
                            logger.info(f"Killed parent process {pid} for {script_key}")
                        except Exception as e2:
                            logger.error(f"Failed to kill parent {pid} for {script_key}: {e2}")

                except psutil.NoSuchProcess:
                    logger.warning(f"Process {pid or 'N/A'} for {script_key} not found during kill. Already terminated?")
            else:
                logger.error(f"Process PID is None for {script_key}.")
        elif log_file_closed:
            logger.warning(f"Process object missing for {script_key}, but log file closed.")
        else:
            logger.error(f"Process object missing for {script_key}, and no log file. Cannot kill.")
    except Exception as e:
        logger.error(f"❌ Unexpected error killing process tree for PID {pid or 'N/A'} ({script_key}): {e}", exc_info=True)

# --- Automatic Package Installation & Script Running ---

def attempt_install_pip(module_name, message):

    package_name = TELEGRAM_MODULES.get(
        module_name.lower(),
        module_name
    )

    # PIL fix
    if module_name.lower() == "pil":
        package_name = "pillow"

    if package_name is None:
        logger.info(
            f"Module '{module_name}' is core. Skipping pip install."
        )
        return False

    try:

        bot.reply_to(
            message,
            f"🐍 Module `{module_name}` not found. Installing `{package_name}`...",
            parse_mode='Markdown'
        )

        command = [
            sys.executable,
            '-m',
            'pip',
            'install',
            package_name
        ]

        logger.info(f"Running install: {' '.join(command)}")

        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            check=False,
            encoding='utf-8',
            errors='replace',
            env={**os.environ, "PYTHONIOENCODING": "utf-8"}
        )

        if result.returncode == 0:

            logger.info(
                f"Installed {package_name}. Output:\n{result.stdout}"
            )

            bot.reply_to(
                message,
                f"✅ Package `{package_name}` (for `{module_name}`) installed.",
                parse_mode='Markdown'
            )

            return True

        else:

            error_msg = (
                f"❌ Failed to install `{package_name}` "
                f"for `{module_name}`.\n"
                f"Log:\n```\n"
                f"{result.stderr or result.stdout}\n```"
            )

            logger.error(error_msg)

            if len(error_msg) > 4000:
                error_msg = (
                    error_msg[:4000] +
                    "\n... (Log truncated)"
                )

            bot.reply_to(
                message,
                error_msg,
                parse_mode='Markdown'
            )

            return False

    except Exception as e:

        error_msg = (
            f"❌ Error installing `{package_name}`: {str(e)}"
        )

        logger.error(error_msg, exc_info=True)

        bot.reply_to(message, error_msg)

        return False

def attempt_install_npm(module_name, user_folder, message):

    try:

        bot.reply_to(
            message,
            f"🟠 Node package `{module_name}` not found. Installing locally...",
            parse_mode='Markdown'
        )

        command = [
            'npm',
            'install',
            module_name
        ]

        logger.info(
            f"Running npm install: {' '.join(command)} in {user_folder}"
        )

        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            check=False,
            cwd=user_folder,
            encoding='utf-8',
            errors='replace'
        )

        if result.returncode == 0:

            logger.info(
                f"Installed {module_name}. Output:\n{result.stdout}"
            )

            bot.reply_to(
                message,
                f"✅ Node package `{module_name}` installed locally.",
                parse_mode='Markdown'
            )

            return True

        else:

            error_msg = (
                f"❌ Failed to install Node package `{module_name}`.\n"
                f"Log:\n```\n"
                f"{result.stderr or result.stdout}\n```"
            )

            logger.error(error_msg)

            if len(error_msg) > 4000:
                error_msg = (
                    error_msg[:4000] +
                    "\n... (Log truncated)"
                )

            bot.reply_to(
                message,
                error_msg,
                parse_mode='Markdown'
            )

            return False

    except FileNotFoundError:

        error_msg = (
            "❌ Error: 'npm' not found. "
            "Ensure Node.js/npm are installed and in PATH."
        )

        logger.error(error_msg)

        bot.reply_to(message, error_msg)

        return False

    except Exception as e:

        error_msg = (
            f"❌ Error installing Node package "
            f"`{module_name}`: {str(e)}"
        )

        logger.error(error_msg, exc_info=True)

        bot.reply_to(message, error_msg)

        return False

def run_script(script_path, script_owner_id, user_folder, file_name, message_obj_for_reply, attempt=1):
    """Run Python script safely with UTF-8 support"""

    max_attempts = 2

    if attempt > max_attempts:
        bot.reply_to(
            message_obj_for_reply,
            f"❌ Failed to run '{file_name}' after {max_attempts} attempts."
        )
        return

    script_key = f"{script_owner_id}_{file_name}"

    logger.info(
        f"Attempt {attempt} to run Python script: "
        f"{script_path} (Key: {script_key})"
    )

    try:
        # ================= FILE EXISTS CHECK =================

        if not os.path.exists(script_path):

            bot.reply_to(
                message_obj_for_reply,
                f"❌ Script '{file_name}' not found!"
            )

            logger.error(f"Script not found: {script_path}")

            if script_owner_id in user_files:
                user_files[script_owner_id] = [
                    f for f in user_files.get(script_owner_id, [])
                    if f[0] != file_name
                ]

            remove_user_file_db(script_owner_id, file_name)
            return

        # ================= PRE CHECK =================

        if attempt == 1:

            check_command = [sys.executable, script_path]

            logger.info(
                f"Running Python pre-check: {' '.join(check_command)}"
            )

            check_proc = None

            try:

                check_proc = subprocess.Popen(
                    check_command,
                    cwd=user_folder,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    encoding='utf-8',
                    errors='replace',
                    env={
                        **os.environ,
                        "PYTHONIOENCODING": "utf-8"
                    }
                )

                stdout, stderr = check_proc.communicate(timeout=5)

                return_code = check_proc.returncode

                logger.info(
                    f"Python Pre-check RC: {return_code} | "
                    f"STDERR: {stderr[:200]}"
                )

                # ================= MODULE CHECK =================

                if return_code != 0 and stderr:

                    match_py = re.search(
                        r"ModuleNotFoundError: No module named '(.+?)'",
                        stderr
                    )

                    if match_py:

                        module_name = match_py.group(1).strip()

                        logger.info(
                            f"Detected missing Python module: {module_name}"
                        )

                        if attempt_install_pip(
                            module_name,
                            message_obj_for_reply
                        ):

                            bot.reply_to(
                                message_obj_for_reply,
                                f"🔄 Retrying '{file_name}'..."
                            )

                            time.sleep(2)

                            threading.Thread(
                                target=run_script,
                                args=(
                                    script_path,
                                    script_owner_id,
                                    user_folder,
                                    file_name,
                                    message_obj_for_reply,
                                    attempt + 1
                                )
                            ).start()

                            return

                        else:

                            bot.reply_to(
                                message_obj_for_reply,
                                f"❌ Install failed for '{module_name}'"
                            )

                            return

                    else:

                        error_summary = stderr[:500]

                        bot.reply_to(
                            message_obj_for_reply,
                            f"❌ Error in script pre-check:\n```{error_summary}```",
                            parse_mode='Markdown'
                        )

                        return

            except subprocess.TimeoutExpired:

                logger.info(
                    "Pre-check timeout -> imports likely OK"
                )

                if check_proc and check_proc.poll() is None:
                    check_proc.kill()
                    check_proc.communicate()

            except FileNotFoundError:

                logger.error(
                    f"Python interpreter not found: {sys.executable}"
                )

                bot.reply_to(
                    message_obj_for_reply,
                    f"❌ Python interpreter not found."
                )

                return

            except Exception as e:

                logger.error(
                    f"Pre-check error: {e}",
                    exc_info=True
                )

                bot.reply_to(
                    message_obj_for_reply,
                    f"❌ Pre-check error:\n{e}"
                )

                return

            finally:

                if check_proc and check_proc.poll() is None:

                    logger.warning(
                        f"Killing stuck pre-check process {check_proc.pid}"
                    )

                    check_proc.kill()
                    check_proc.communicate()

        # ================= START LONG RUN =================

        logger.info(
            f"Starting long-running Python process for {script_key}"
        )

        log_file_path = os.path.join(
            user_folder,
            f"{os.path.splitext(file_name)[0]}.log"
        )

        log_file = None
        process = None

        try:

            log_file = open(
                log_file_path,
                'w',
                encoding='utf-8',
                errors='replace'
            )

        except Exception as e:

            logger.error(
                f"Failed to open log file: {e}",
                exc_info=True
            )

            bot.reply_to(
                message_obj_for_reply,
                f"❌ Failed to open log file:\n{e}"
            )

            return

        try:

            startupinfo = None
            creationflags = 0

            if os.name == 'nt':

                startupinfo = subprocess.STARTUPINFO()

                startupinfo.dwFlags |= (
                    subprocess.STARTF_USESHOWWINDOW
                )

                startupinfo.wShowWindow = subprocess.SW_HIDE

            process = subprocess.Popen(
                [sys.executable, script_path],

                cwd=user_folder,

                stdout=log_file,
                stderr=log_file,

                stdin=subprocess.PIPE,

                startupinfo=startupinfo,
                creationflags=creationflags,

                text=True,

                encoding='utf-8',
                errors='replace',

                env={
                    **os.environ,
                    "PYTHONIOENCODING": "utf-8"
                }
            )

            logger.info(
                f"Started Python process {process.pid} "
                f"for {script_key}"
            )

            bot_scripts[script_key] = {
                'process': process,
                'log_file': log_file,
                'file_name': file_name,
                'chat_id': message_obj_for_reply.chat.id,
                'script_owner_id': script_owner_id,
                'start_time': datetime.now(),
                'user_folder': user_folder,
                'type': 'py',
                'script_key': script_key
            }

            bot.reply_to(
                message_obj_for_reply,
                f"✅ Python script '{file_name}' started!\n"
                f"🆔 PID: {process.pid}"
            )

        except FileNotFoundError:

            logger.error(
                f"Python interpreter not found for long run"
            )

            bot.reply_to(
                message_obj_for_reply,
                "❌ Python interpreter not found."
            )

            if log_file and not log_file.closed:
                log_file.close()

            if script_key in bot_scripts:
                del bot_scripts[script_key]

        except Exception as e:

            if log_file and not log_file.closed:
                log_file.close()

            logger.error(
                f"Error starting script: {e}",
                exc_info=True
            )

            bot.reply_to(
                message_obj_for_reply,
                f"❌ Failed to start script:\n{e}"
            )

            if process and process.poll() is None:

                kill_process_tree({
                    'process': process,
                    'log_file': log_file,
                    'script_key': script_key
                })

            if script_key in bot_scripts:
                del bot_scripts[script_key]

    except Exception as e:

        logger.error(
            f"Unexpected run_script error: {e}",
            exc_info=True
        )

        bot.reply_to(
            message_obj_for_reply,
            f"❌ Unexpected error:\n{e}"
        )

        if script_key in bot_scripts:

            kill_process_tree(
                bot_scripts[script_key]
            )

            del bot_scripts[script_key]

def run_js_script(script_path, script_owner_id, user_folder, file_name, message_obj_for_reply, attempt=1):
    """Run JS script safely with UTF-8 support"""

    max_attempts = 2

    if attempt > max_attempts:
        bot.reply_to(
            message_obj_for_reply,
            f"❌ Failed to run '{file_name}' after {max_attempts} attempts."
        )
        return

    script_key = f"{script_owner_id}_{file_name}"

    logger.info(
        f"Attempt {attempt} to run JS script: "
        f"{script_path} (Key: {script_key})"
    )

    try:

        # ================= FILE EXISTS CHECK =================

        if not os.path.exists(script_path):

            bot.reply_to(
                message_obj_for_reply,
                f"❌ Script '{file_name}' not found!"
            )

            logger.error(f"JS Script not found: {script_path}")

            if script_owner_id in user_files:
                user_files[script_owner_id] = [
                    f for f in user_files.get(script_owner_id, [])
                    if f[0] != file_name
                ]

            remove_user_file_db(script_owner_id, file_name)

            return

        # ================= PRE CHECK =================

        if attempt == 1:

            check_command = ['node', script_path]

            logger.info(
                f"Running JS pre-check: {' '.join(check_command)}"
            )

            check_proc = None

            try:

                check_proc = subprocess.Popen(
                    check_command,
                    cwd=user_folder,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    encoding='utf-8',
                    errors='replace',
                    env={
                        **os.environ,
                        "PYTHONIOENCODING": "utf-8"
                    }
                )

                stdout, stderr = check_proc.communicate(timeout=5)

                return_code = check_proc.returncode

                logger.info(
                    f"JS Pre-check RC: {return_code} | "
                    f"STDERR: {stderr[:200]}"
                )

                # ================= MODULE CHECK =================

                if return_code != 0 and stderr:

                    match_js = re.search(
                        r"Cannot find module '(.+?)'",
                        stderr
                    )

                    if match_js:

                        module_name = match_js.group(1).strip()

                        # Skip relative paths
                        if not module_name.startswith('.') and not module_name.startswith('/'):

                            logger.info(
                                f"Detected missing Node module: {module_name}"
                            )

                            if attempt_install_npm(
                                module_name,
                                user_folder,
                                message_obj_for_reply
                            ):

                                bot.reply_to(
                                    message_obj_for_reply,
                                    f"🔄 Retrying '{file_name}'..."
                                )

                                time.sleep(2)

                                threading.Thread(
                                    target=run_js_script,
                                    args=(
                                        script_path,
                                        script_owner_id,
                                        user_folder,
                                        file_name,
                                        message_obj_for_reply,
                                        attempt + 1
                                    )
                                ).start()

                                return

                            else:

                                bot.reply_to(
                                    message_obj_for_reply,
                                    f"❌ Failed to install '{module_name}'"
                                )

                                return

                    error_summary = stderr[:500]

                    bot.reply_to(
                        message_obj_for_reply,
                        f"❌ JS Script Error:\n```{error_summary}```",
                        parse_mode='Markdown'
                    )

                    return

            except subprocess.TimeoutExpired:

                logger.info(
                    "JS Pre-check timeout -> imports likely OK"
                )

                if check_proc and check_proc.poll() is None:
                    check_proc.kill()
                    check_proc.communicate()

            except FileNotFoundError:

                logger.error("Node.js not found")

                bot.reply_to(
                    message_obj_for_reply,
                    "❌ Node.js not installed."
                )

                return

            except Exception as e:

                logger.error(
                    f"JS pre-check error: {e}",
                    exc_info=True
                )

                bot.reply_to(
                    message_obj_for_reply,
                    f"❌ JS pre-check error:\n{e}"
                )

                return

            finally:

                if check_proc and check_proc.poll() is None:

                    logger.warning(
                        f"Killing stuck JS check process {check_proc.pid}"
                    )

                    check_proc.kill()
                    check_proc.communicate()

        # ================= START LONG RUN =================

        logger.info(
            f"Starting long-running JS process for {script_key}"
        )

        log_file_path = os.path.join(
            user_folder,
            f"{os.path.splitext(file_name)[0]}.log"
        )

        log_file = None
        process = None

        try:

            log_file = open(
                log_file_path,
                'w',
                encoding='utf-8',
                errors='replace'
            )

        except Exception as e:

            logger.error(
                f"Failed to open JS log file: {e}",
                exc_info=True
            )

            bot.reply_to(
                message_obj_for_reply,
                f"❌ Failed to open log file:\n{e}"
            )

            return

        try:

            startupinfo = None
            creationflags = 0

            if os.name == 'nt':

                startupinfo = subprocess.STARTUPINFO()

                startupinfo.dwFlags |= (
                    subprocess.STARTF_USESHOWWINDOW
                )

                startupinfo.wShowWindow = subprocess.SW_HIDE

            process = subprocess.Popen(
                ['node', script_path],

                cwd=user_folder,

                stdout=log_file,
                stderr=log_file,

                stdin=subprocess.PIPE,

                startupinfo=startupinfo,
                creationflags=creationflags,

                text=True,

                encoding='utf-8',
                errors='replace',

                env={
                    **os.environ,
                    "PYTHONIOENCODING": "utf-8"
                }
            )

            logger.info(
                f"Started JS process {process.pid} "
                f"for {script_key}"
            )

            bot_scripts[script_key] = {
                'process': process,
                'log_file': log_file,
                'file_name': file_name,
                'chat_id': message_obj_for_reply.chat.id,
                'script_owner_id': script_owner_id,
                'start_time': datetime.now(),
                'user_folder': user_folder,
                'type': 'js',
                'script_key': script_key
            }

            bot.reply_to(
                message_obj_for_reply,
                f"✅ JS script '{file_name}' started!\n"
                f"🆔 PID: {process.pid}"
            )

        except FileNotFoundError:

            logger.error("Node.js not found for long run")

            bot.reply_to(
                message_obj_for_reply,
                "❌ Node.js not installed."
            )

            if log_file and not log_file.closed:
                log_file.close()

            if script_key in bot_scripts:
                del bot_scripts[script_key]

        except Exception as e:

            if log_file and not log_file.closed:
                log_file.close()

            logger.error(
                f"Error starting JS script: {e}",
                exc_info=True
            )

            bot.reply_to(
                message_obj_for_reply,
                f"❌ Failed to start JS script:\n{e}"
            )

            if process and process.poll() is None:

                kill_process_tree({
                    'process': process,
                    'log_file': log_file,
                    'script_key': script_key
                })

            if script_key in bot_scripts:
                del bot_scripts[script_key]

    except Exception as e:

        logger.error(
            f"Unexpected run_js_script error: {e}",
            exc_info=True
        )

        bot.reply_to(
            message_obj_for_reply,
            f"❌ Unexpected JS error:\n{e}"
        )

        if script_key in bot_scripts:

            kill_process_tree(
                bot_scripts[script_key]
            )

            del bot_scripts[script_key]

# --- Map Telegram import names to actual PyPI package names ---
TELEGRAM_MODULES = {
    'telebot': 'pyTelegramBotAPI',
    'telegram': 'python-telegram-bot',
    'python_telegram_bot': 'python-telegram-bot',
    'aiogram': 'aiogram',
    'pyrogram': 'pyrogram',
    'telethon': 'telethon',
    'telethon.sync': 'telethon',
    'from telethon.sync import telegramclient': 'telethon',
    'telepot': 'telepot',
    'pytg': 'pytg',
    'tgcrypto': 'tgcrypto',
    'telegram_upload': 'telegram-upload',
    'telegram_send': 'telegram-send',
    'telegram_text': 'telegram-text',
    'mtproto': 'telegram-mtproto',
    'tl': 'telethon',
    'telegram_utils': 'telegram-utils',
    'telegram_logger': 'telegram-logger',
    'telegram_handlers': 'python-telegram-handlers',
    'telegram_redis': 'telegram-redis',
    'telegram_sqlalchemy': 'telegram-sqlalchemy',
    'telegram_payment': 'telegram-payment',
    'telegram_shop': 'telegram-shop-sdk',
    'pytest_telegram': 'pytest-telegram',
    'telegram_debug': 'telegram-debug',
    'telegram_scraper': 'telegram-scraper',
    'telegram_analytics': 'telegram-analytics',
    'telegram_nlp': 'telegram-nlp-toolkit',
    'telegram_ai': 'telegram-ai',
    'telegram_api': 'telegram-api-client',
    'telegram_web': 'telegram-web-integration',
    'telegram_games': 'telegram-games',
    'telegram_quiz': 'telegram-quiz-bot',
    'telegram_ffmpeg': 'telegram-ffmpeg',
    'telegram_media': 'telegram-media-utils',
    'telegram_2fa': 'telegram-twofa',
    'telegram_crypto': 'telegram-crypto-bot',
    'telegram_i18n': 'telegram-i18n',
    'telegram_translate': 'telegram-translate',
    'bs4': 'beautifulsoup4',
    'requests': 'requests',
    'pillow': 'Pillow',
    'cv2': 'opencv-python',
    'yaml': 'PyYAML',
    'dotenv': 'python-dotenv',
    'dateutil': 'python-dateutil',
    'pandas': 'pandas',
    'numpy': 'numpy',
    'flask': 'Flask',
    'django': 'Django',
    'sqlalchemy': 'SQLAlchemy',
    'asyncio': None,
    'json': None,
    'datetime': None,
    'os': None,
    'sys': None,
    're': None,
    'time': None,
    'math': None,
    'random': None,
    'logging': None,
    'threading': None,
    'subprocess': None,
    'zipfile': None,
    'tempfile': None,
    'shutil': None,
    'sqlite3': None,
    'psutil': 'psutil',
    'atexit': None
}
# --- End Automatic Package Installation & Script Running ---

# --- Database Operations ---
DB_LOCK = threading.Lock() 

def save_user_file(user_id, file_name, file_type='py'):
    with DB_LOCK:
        conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
        c = conn.cursor()
        try:
            c.execute('INSERT OR REPLACE INTO user_files (user_id, file_name, file_type) VALUES (?, ?, ?)',
                      (user_id, file_name, file_type))
            conn.commit()
            if user_id not in user_files: user_files[user_id] = []
            user_files[user_id] = [(fn, ft) for fn, ft in user_files[user_id] if fn != file_name]
            user_files[user_id].append((file_name, file_type))
            logger.info(f"Saved file '{file_name}' ({file_type}) for user {user_id}")
        except sqlite3.Error as e: logger.error(f"❌ SQLite error saving file for user {user_id}, {file_name}: {e}")
        except Exception as e: logger.error(f"❌ Unexpected error saving file for {user_id}, {file_name}: {e}", exc_info=True)
        finally: conn.close()

def remove_user_file_db(user_id, file_name):
    with DB_LOCK:
        conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
        c = conn.cursor()
        try:
            c.execute('DELETE FROM user_files WHERE user_id = ? AND file_name = ?', (user_id, file_name))
            conn.commit()
            if user_id in user_files:
                user_files[user_id] = [f for f in user_files[user_id] if f[0] != file_name]
                if not user_files[user_id]: del user_files[user_id]
            logger.info(f"Removed file '{file_name}' for user {user_id} from DB")
        except sqlite3.Error as e: logger.error(f"❌ SQLite error removing file for {user_id}, {file_name}: {e}")
        except Exception as e: logger.error(f"❌ Unexpected error removing file for {user_id}, {file_name}: {e}", exc_info=True)
        finally: conn.close()

def add_active_user(user_id):
    active_users.add(user_id) 
    with DB_LOCK:
        conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
        c = conn.cursor()
        try:
            c.execute('INSERT OR IGNORE INTO active_users (user_id) VALUES (?)', (user_id,))
            conn.commit()
            logger.info(f"Added/Confirmed active user {user_id} in DB")
        except sqlite3.Error as e: logger.error(f"❌ SQLite error adding active user {user_id}: {e}")
        except Exception as e: logger.error(f"❌ Unexpected error adding active user {user_id}: {e}", exc_info=True)
        finally: conn.close()

def save_subscription(user_id, expiry):
    with DB_LOCK:
        conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
        c = conn.cursor()
        try:
            expiry_str = expiry.isoformat()
            c.execute('INSERT OR REPLACE INTO subscriptions (user_id, expiry) VALUES (?, ?)', (user_id, expiry_str))
            conn.commit()
            user_subscriptions[user_id] = {'expiry': expiry}
            logger.info(f"Saved subscription for {user_id}, expiry {expiry_str}")
        except sqlite3.Error as e: logger.error(f"❌ SQLite error saving subscription for {user_id}: {e}")
        except Exception as e: logger.error(f"❌ Unexpected error saving subscription for {user_id}: {e}", exc_info=True)
        finally: conn.close()

def remove_subscription_db(user_id):
    with DB_LOCK:
        conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
        c = conn.cursor()
        try:
            c.execute('DELETE FROM subscriptions WHERE user_id = ?', (user_id,))
            conn.commit()
            if user_id in user_subscriptions: del user_subscriptions[user_id]
            logger.info(f"Removed subscription for {user_id} from DB")
        except sqlite3.Error as e: logger.error(f"❌ SQLite error removing subscription for {user_id}: {e}")
        except Exception as e: logger.error(f"❌ Unexpected error removing subscription for {user_id}: {e}", exc_info=True)
        finally: conn.close()

def add_admin_db(admin_id):
    with DB_LOCK:
        conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
        c = conn.cursor()
        try:
            c.execute('INSERT OR IGNORE INTO admins (user_id) VALUES (?)', (admin_id,))
            conn.commit()
            admin_ids.add(admin_id) 
            logger.info(f"Added admin {admin_id} to DB")
        except sqlite3.Error as e: logger.error(f"❌ SQLite error adding admin {admin_id}: {e}")
        except Exception as e: logger.error(f"❌ Unexpected error adding admin {admin_id}: {e}", exc_info=True)
        finally: conn.close()

def ban_user_db(user_id, reason="No reason given", banned_by=OWNER_ID):
    """Ban a user — persists to DB and memory"""
    if user_id == OWNER_ID:
        return False
    with DB_LOCK:
        conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
        c = conn.cursor()
        try:
            c.execute('INSERT OR REPLACE INTO banned_users (user_id, reason, banned_by, banned_at) VALUES (?, ?, ?, ?)',
                      (user_id, reason, banned_by, datetime.now().isoformat()))
            conn.commit()
            banned_users.add(user_id)
            ban_reasons[user_id] = reason
            logger.warning(f"User {user_id} banned by {banned_by}. Reason: {reason}")
            return True
        except Exception as e:
            logger.error(f"Error banning user {user_id}: {e}", exc_info=True)
            return False
        finally:
            conn.close()

def unban_user_db(user_id):
    """Unban a user — removes from DB and memory"""
    with DB_LOCK:
        conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
        c = conn.cursor()
        try:
            c.execute('DELETE FROM banned_users WHERE user_id = ?', (user_id,))
            conn.commit()
            banned_users.discard(user_id)
            ban_reasons.pop(user_id, None)
            logger.info(f"User {user_id} unbanned.")
            return True
        except Exception as e:
            logger.error(f"Error unbanning user {user_id}: {e}", exc_info=True)
            return False
        finally:
            conn.close()

def restrict_user_db(user_id, reason="No reason given", restricted_by=OWNER_ID):
    """Restrict a user from uploading files"""
    if user_id == OWNER_ID:
        return False
    with DB_LOCK:
        conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
        c = conn.cursor()
        try:
            c.execute('INSERT OR REPLACE INTO restricted_users (user_id, reason, restricted_by, restricted_at) VALUES (?, ?, ?, ?)',
                      (user_id, reason, restricted_by, datetime.now().isoformat()))
            conn.commit()
            restricted_users.add(user_id)
            restrict_reasons[user_id] = reason
            logger.warning(f"User {user_id} restricted by {restricted_by}. Reason: {reason}")
            return True
        except Exception as e:
            logger.error(f"Error restricting user {user_id}: {e}", exc_info=True)
            return False
        finally:
            conn.close()

def unrestrict_user_db(user_id):
    """Remove restriction from a user"""
    with DB_LOCK:
        conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
        c = conn.cursor()
        try:
            c.execute('DELETE FROM restricted_users WHERE user_id = ?', (user_id,))
            conn.commit()
            restricted_users.discard(user_id)
            restrict_reasons.pop(user_id, None)
            logger.info(f"User {user_id} unrestricted.")
            return True
        except Exception as e:
            logger.error(f"Error unrestricting user {user_id}: {e}", exc_info=True)
            return False
        finally:
            conn.close()

def set_custom_limit_db(user_id, limit):
    """Set a custom file upload limit for a specific user"""
    with DB_LOCK:
        conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
        c = conn.cursor()
        try:
            c.execute('INSERT OR REPLACE INTO custom_limits (user_id, file_limit) VALUES (?, ?)', (user_id, limit))
            conn.commit()
            custom_limits[user_id] = limit
            logger.info(f"Custom limit {limit} set for user {user_id}.")
            return True
        except Exception as e:
            logger.error(f"Error setting custom limit for {user_id}: {e}", exc_info=True)
            return False
        finally:
            conn.close()

def remove_custom_limit_db(user_id):
    """Remove custom file upload limit for a user"""
    with DB_LOCK:
        conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
        c = conn.cursor()
        try:
            c.execute('DELETE FROM custom_limits WHERE user_id = ?', (user_id,))
            conn.commit()
            custom_limits.pop(user_id, None)
            return True
        except Exception as e:
            logger.error(f"Error removing custom limit for {user_id}: {e}", exc_info=True)
            return False
        finally:
            conn.close()

def save_hosted_bot_db(host_user_id, bot_token, chat_id, bot_username):
    """Save a hosted bot to DB"""
    with DB_LOCK:
        conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
        c = conn.cursor()
        try:
            c.execute('INSERT OR REPLACE INTO hosted_bots (host_user_id, bot_token, chat_id, bot_username, created_at) VALUES (?, ?, ?, ?, ?)',
                      (host_user_id, bot_token, chat_id, bot_username, datetime.now().isoformat()))
            conn.commit()
            hosted_bots[bot_token] = {'host_user_id': host_user_id, 'chat_id': chat_id, 'bot_username': bot_username}
            logger.info(f"Saved hosted bot @{bot_username} for user {host_user_id}")
            return True
        except Exception as e:
            logger.error(f"Error saving hosted bot: {e}", exc_info=True)
            return False
        finally:
            conn.close()

def remove_hosted_bot_db(bot_token):
    """Remove a hosted bot from DB"""
    with DB_LOCK:
        conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
        c = conn.cursor()
        try:
            c.execute('DELETE FROM hosted_bots WHERE bot_token = ?', (bot_token,))
            conn.commit()
            hosted_bots.pop(bot_token, None)
            return True
        except Exception as e:
            logger.error(f"Error removing hosted bot: {e}", exc_info=True)
            return False
        finally:
            conn.close()

def validate_bot_token(token):
    """Validate a Telegram bot token and return bot info dict or None."""
    try:
        import urllib.request, json as _json
        url = f"https://api.telegram.org/bot{token}/getMe"
        with urllib.request.urlopen(url, timeout=10) as r:
            data = _json.loads(r.read().decode())
        if data.get('ok'):
            return data['result']
        return None
    except Exception as e:
        logger.warning(f"Token validation error: {e}")
        return None

def set_bot_profile_via_token(token, description, short_description):
    """Set bio/description of a bot using its token."""
    try:
        import urllib.request, urllib.parse, json as _json
        for endpoint, text_key, text_val in [
            ('setMyDescription', 'description', description),
            ('setMyShortDescription', 'short_description', short_description),
        ]:
            payload = _json.dumps({text_key: text_val}).encode('utf-8')
            req = urllib.request.Request(
                f"https://api.telegram.org/bot{token}/{endpoint}",
                data=payload,
                headers={"Content-Type": "application/json"},
                method="POST"
            )
            urllib.request.urlopen(req, timeout=10)
        logger.info(f"Set bio/description for hosted bot token ...{token[-8:]}")
        return True
    except Exception as e:
        logger.warning(f"Error setting hosted bot profile: {e}")
        return False

def remove_admin_db(admin_id):
    if admin_id == OWNER_ID:
        logger.warning("Attempted to remove OWNER_ID from admins.")
        return False 
    with DB_LOCK:
        conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
        c = conn.cursor()
        removed = False
        try:
            c.execute('SELECT 1 FROM admins WHERE user_id = ?', (admin_id,))
            if c.fetchone():
                c.execute('DELETE FROM admins WHERE user_id = ?', (admin_id,))
                conn.commit()
                removed = c.rowcount > 0 
                if removed: admin_ids.discard(admin_id); logger.info(f"Removed admin {admin_id} from DB")
                else: logger.warning(f"Admin {admin_id} found but delete affected 0 rows.")
            else:
                logger.warning(f"Admin {admin_id} not found in DB.")
                admin_ids.discard(admin_id)
            return removed
        except sqlite3.Error as e: logger.error(f"❌ SQLite error removing admin {admin_id}: {e}"); return False
        except Exception as e: logger.error(f"❌ Unexpected error removing admin {admin_id}: {e}", exc_info=True); return False
        finally: conn.close()
# --- End Database Operations ---

# --- Menu creation (Inline and ReplyKeyboards) ---
def create_main_menu_inline(user_id):
    markup = types.InlineKeyboardMarkup(row_width=2)
    buttons = [
        types.InlineKeyboardButton('𝐔ᴘᴅᴀᴛᴇs 𝐂ʜᴀɴɴᴇʟ 🫶🏻😮‍💨', url=UPDATE_CHANNEL),
        types.InlineKeyboardButton('𝐔ᴘʟᴏᴀᴅ 𝐅ɪʟᴇ 🗂', callback_data='upload'),
        types.InlineKeyboardButton('𝐂ʜᴇᴄᴋ 𝐅ɪʟᴇ 📁', callback_data='check_files'),
        types.InlineKeyboardButton('𝐁ᴏᴛ 𝐒ᴘᴇᴇᴅ ⚡', callback_data='speed'),
        types.InlineKeyboardButton('𝐒ᴇɴᴅ 𝐂ᴏᴍᴍᴀɴᴅ 📥', callback_data='send_command'),
        types.InlineKeyboardButton('𝐂ᴏɴᴛᴀᴄᴛ 𝐎ᴡɴᴇʀ 📞', url=f'https://t.me/{YOUR_USERNAME.replace("@", "")}'),
        types.InlineKeyboardButton('𝐒ᴛᴀᴛɪsᴛɪᴄs 📊', callback_data='stats'),
        types.InlineKeyboardButton('𝐌ʏ 𝐈ɴꜰᴏ 🆔', callback_data='my_info'),
        types.InlineKeyboardButton('𝐇ᴇʟᴘ 🆘', callback_data='help_menu'),
    ]

    # Shared buttons for all levels
    host_btn = types.InlineKeyboardButton('𝐇ᴏsᴛ ᴀ 𝐁ᴏᴛ 🤖', callback_data='host_bot_init')
    my_bots_btn = types.InlineKeyboardButton('𝐌ʏ 𝐇ᴏsᴛᴇᴅ 𝐁ᴏᴛs 🤖', callback_data='my_hosted_bots')
    about_btn = types.InlineKeyboardButton('𝐀ʙᴏᴜᴛ 𝐁ᴏᴛ 🌐', callback_data='about_bot')
    premium_btn = types.InlineKeyboardButton('𝐆ᴇᴛ 𝐏ʀᴇᴍɪᴜᴍ ⭐', callback_data='get_premium')

    if user_id == OWNER_ID:
        owner_buttons = [
            types.InlineKeyboardButton('𝐒ᴜʙsᴄʀɪᴘᴛɪᴏɴs 💳', callback_data='subscription'),
            types.InlineKeyboardButton('𝐋ᴏᴄᴋ 𝐁ᴏᴛ 🔒' if not bot_locked else '𝐔ɴʟᴏᴄᴋ 𝐁ᴏᴛ 🔓',
                                       callback_data='lock_bot' if not bot_locked else 'unlock_bot'),
            types.InlineKeyboardButton('𝐁ʀᴏᴀᴅᴄᴀsᴛ 📢', callback_data='broadcast'),
            types.InlineKeyboardButton('𝐀ᴅᴍɪɴ 𝐏ᴀɴᴇʟ 👑', callback_data='admin_panel'),
            types.InlineKeyboardButton('🟢 Run All User Scripts', callback_data='run_all_scripts'),
            types.InlineKeyboardButton('𝐎ᴡɴᴇʀ 𝐏ᴀɴᴇʟ 🔧', callback_data='owner_panel'),
            types.InlineKeyboardButton('𝐁ᴀɴ 𝐔sᴇʀ 🚫', callback_data='ban_user_init'),
            types.InlineKeyboardButton('𝐔ɴʙᴀɴ 𝐔sᴇʀ ✅', callback_data='unban_user_init'),
            types.InlineKeyboardButton('𝐑ᴇsᴛʀɪᴄᴛ 𝐔sᴇʀ 🔇', callback_data='restrict_user_init'),
            types.InlineKeyboardButton('𝐔ɴʀᴇsᴛʀɪᴄᴛ 𝐔sᴇʀ 🔊', callback_data='unrestrict_user_init'),
            types.InlineKeyboardButton('𝐔sᴇʀ 𝐈ɴꜰᴏ 👁', callback_data='userinfo_init'),
            types.InlineKeyboardButton('𝐀ʟʟ 𝐔sᴇʀs 📋', callback_data='list_all_users'),
            types.InlineKeyboardButton('𝐒ᴛᴏᴘ 𝐀ʟʟ 𝐒ᴄʀɪᴘᴛs 🛑', callback_data='stop_all_scripts'),
            types.InlineKeyboardButton('𝐒ʏsᴛᴇᴍ 𝐈ɴꜰᴏ 💻', callback_data='system_info'),
            types.InlineKeyboardButton('🏗 Maintenance', callback_data='toggle_maintenance'),
            types.InlineKeyboardButton('𝐏ᴇɴᴅɪɴɢ 𝐅ɪʟᴇs 📋', callback_data='pending_files'),
            types.InlineKeyboardButton('𝐀ʟʟ 𝐇ᴏsᴛᴇᴅ 𝐁ᴏᴛs 🤖', callback_data='all_hosted_bots'),
            types.InlineKeyboardButton('𝐀𝐈 𝐒ᴇᴛᴛɪɴɢs ⚙️', callback_data='ai_settings'),
        ]
        markup.add(buttons[0])
        markup.add(buttons[1], buttons[2])
        markup.add(buttons[3], buttons[6])
        markup.add(owner_buttons[0], owner_buttons[2])
        markup.add(owner_buttons[1], owner_buttons[4])
        markup.add(owner_buttons[6], owner_buttons[7])
        markup.add(owner_buttons[8], owner_buttons[9])
        markup.add(owner_buttons[10], owner_buttons[11])
        markup.add(owner_buttons[12], owner_buttons[13])
        markup.add(owner_buttons[15], owner_buttons[16])
        markup.add(owner_buttons[17])
        markup.add(host_btn, my_bots_btn)
        markup.add(buttons[4])
        markup.add(owner_buttons[3], owner_buttons[5])
        markup.add(owner_buttons[14])
        markup.add(buttons[7], buttons[8])
        markup.add(buttons[5])
    elif user_id in admin_ids:
        admin_buttons = [
            types.InlineKeyboardButton('𝐒ᴜʙsᴄʀɪᴘᴛɪᴏɴs 💳', callback_data='subscription'),
            types.InlineKeyboardButton('𝐋ᴏᴄᴋ 𝐁ᴏᴛ 🔒' if not bot_locked else '𝐔ɴʟᴏᴄᴋ 𝐁ᴏᴛ 🔓',
                                       callback_data='lock_bot' if not bot_locked else 'unlock_bot'),
            types.InlineKeyboardButton('𝐁ʀᴏᴀᴅᴄᴀsᴛ 📢', callback_data='broadcast'),
            types.InlineKeyboardButton('𝐀ᴅᴍɪɴ 𝐏ᴀɴᴇʟ 👑', callback_data='admin_panel'),
            types.InlineKeyboardButton('🟢 Run All User Scripts', callback_data='run_all_scripts'),
            types.InlineKeyboardButton('𝐁ᴀɴ 𝐔sᴇʀ 🚫', callback_data='ban_user_init'),
            types.InlineKeyboardButton('𝐔ɴʙᴀɴ 𝐔sᴇʀ ✅', callback_data='unban_user_init'),
            types.InlineKeyboardButton('𝐑ᴇsᴛʀɪᴄᴛ 𝐔sᴇʀ 🔇', callback_data='restrict_user_init'),
            types.InlineKeyboardButton('𝐔ɴʀᴇsᴛʀɪᴄᴛ 𝐔sᴇʀ 🔊', callback_data='unrestrict_user_init'),
            types.InlineKeyboardButton('𝐏ᴇɴᴅɪɴɢ 𝐅ɪʟᴇs 📋', callback_data='pending_files'),
            types.InlineKeyboardButton('𝐒ᴇᴀʀᴄʜ 𝐔sᴇʀ 🔍', callback_data='search_user_init'),
        ]
        markup.add(buttons[0])
        markup.add(buttons[1], buttons[2])
        markup.add(buttons[3], admin_buttons[0])
        markup.add(buttons[6], admin_buttons[2])
        markup.add(admin_buttons[1], admin_buttons[4])
        markup.add(admin_buttons[5], admin_buttons[6])
        markup.add(admin_buttons[7], admin_buttons[8])
        markup.add(admin_buttons[9], admin_buttons[10])
        markup.add(host_btn, my_bots_btn)
        markup.add(buttons[4])
        markup.add(admin_buttons[3])
        markup.add(buttons[7], buttons[8])
        markup.add(buttons[5])
    else:
        markup.add(buttons[0])
        markup.add(buttons[1], buttons[2])
        markup.add(buttons[3], buttons[6])
        markup.add(host_btn, my_bots_btn)
        markup.add(about_btn, premium_btn)
        markup.add(buttons[4])
        markup.add(buttons[7], buttons[8])
        markup.add(buttons[5])
    return markup

def create_reply_keyboard_main_menu(user_id):
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    if user_id == OWNER_ID:
        layout_to_use = OWNER_COMMAND_BUTTONS_LAYOUT
    elif user_id in admin_ids:
        layout_to_use = ADMIN_COMMAND_BUTTONS_LAYOUT_USER_SPEC
    else:
        layout_to_use = COMMAND_BUTTONS_LAYOUT_USER_SPEC
    for row_buttons_text in layout_to_use:
        markup.add(*[types.KeyboardButton(text) for text in row_buttons_text])
    return markup

def create_control_buttons(script_owner_id, file_name, is_running=True):
    markup = types.InlineKeyboardMarkup(row_width=2)
    if is_running:
        markup.row(
            types.InlineKeyboardButton("🔴 Stop", callback_data=f'stop_{script_owner_id}_{file_name}'),
            types.InlineKeyboardButton("🔄 Restart", callback_data=f'restart_{script_owner_id}_{file_name}')
        )
        markup.row(
            types.InlineKeyboardButton("🗑️ Delete", callback_data=f'delete_{script_owner_id}_{file_name}'),
            types.InlineKeyboardButton("📜 Logs", callback_data=f'logs_{script_owner_id}_{file_name}')
        )
    else:
        markup.row(
            types.InlineKeyboardButton("🟢 Start", callback_data=f'start_{script_owner_id}_{file_name}'),
            types.InlineKeyboardButton("🗑️ Delete", callback_data=f'delete_{script_owner_id}_{file_name}')
        )
        markup.row(
            types.InlineKeyboardButton("📜 View Logs", callback_data=f'logs_{script_owner_id}_{file_name}')
        )
    markup.add(types.InlineKeyboardButton("🔙 Back to Files", callback_data='check_files'))
    return markup

def create_admin_panel():
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.row(
        types.InlineKeyboardButton('➕ Add Admin', callback_data='add_admin'),
        types.InlineKeyboardButton('➖ Remove Admin', callback_data='remove_admin')
    )
    markup.row(types.InlineKeyboardButton('📋 List Admins', callback_data='list_admins'))
    markup.row(types.InlineKeyboardButton('🔙 Back to Main', callback_data='back_to_main'))
    return markup

def create_subscription_menu():
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.row(
        types.InlineKeyboardButton('➕ Add Subscription', callback_data='add_subscription'),
        types.InlineKeyboardButton('➖ Remove Subscription', callback_data='remove_subscription')
    )
    markup.row(types.InlineKeyboardButton('🔍 Check Subscription', callback_data='check_subscription'))
    markup.row(types.InlineKeyboardButton('🔙 Back to Main', callback_data='back_to_main'))
    return markup

def create_send_command_menu():
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.row(
        types.InlineKeyboardButton('📝 Send to Process', callback_data='send_to_process'),
        types.InlineKeyboardButton('🔍 View All Logs', callback_data='view_all_logs')
    )
    markup.row(types.InlineKeyboardButton('🔙 Back to Main', callback_data='back_to_main'))
    return markup

def create_owner_panel():
    """Owner-only panel with all owner commands"""
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.row(
        types.InlineKeyboardButton('𝐁ᴀɴ 𝐔sᴇʀ 🚫', callback_data='ban_user_init'),
        types.InlineKeyboardButton('𝐔ɴʙᴀɴ 𝐔sᴇʀ ✅', callback_data='unban_user_init')
    )
    markup.row(
        types.InlineKeyboardButton('𝐑ᴇsᴛʀɪᴄᴛ 𝐔sᴇʀ 🔇', callback_data='restrict_user_init'),
        types.InlineKeyboardButton('𝐔ɴʀᴇsᴛʀɪᴄᴛ 𝐔sᴇʀ 🔊', callback_data='unrestrict_user_init')
    )
    markup.row(
        types.InlineKeyboardButton('📋 Ban List', callback_data='ban_list'),
        types.InlineKeyboardButton('📋 Restrict List', callback_data='restrict_list')
    )
    markup.row(
        types.InlineKeyboardButton('𝐔sᴇʀ 𝐈ɴꜰᴏ 👁', callback_data='userinfo_init'),
        types.InlineKeyboardButton('𝐀ʟʟ 𝐔sᴇʀs 📋', callback_data='list_all_users')
    )
    markup.row(
        types.InlineKeyboardButton('𝐒ᴛᴏᴘ 𝐀ʟʟ 𝐒ᴄʀɪᴘᴛs 🛑', callback_data='stop_all_scripts'),
        types.InlineKeyboardButton('𝐒ʏsᴛᴇᴍ 𝐈ɴꜰᴏ 💻', callback_data='system_info')
    )
    markup.row(
        types.InlineKeyboardButton('🔢 Set User Limit', callback_data='set_limit_init'),
        types.InlineKeyboardButton('🧹 Clear User Files', callback_data='clearfiles_init')
    )
    markup.row(
        types.InlineKeyboardButton('🏗 Maintenance: ' + ('ON 🔴' if maintenance_mode else 'OFF 🟢'), callback_data='toggle_maintenance'),
    )
    markup.row(
        types.InlineKeyboardButton('➕ Add Admin', callback_data='add_admin'),
        types.InlineKeyboardButton('➖ Remove Admin', callback_data='remove_admin')
    )
    markup.row(types.InlineKeyboardButton('📋 List Admins', callback_data='list_admins'))
    markup.row(
        types.InlineKeyboardButton('𝐏ᴇɴᴅɪɴɢ 𝐅ɪʟᴇs 📋', callback_data='pending_files'),
        types.InlineKeyboardButton('𝐀ʟʟ 𝐇ᴏsᴛᴇᴅ 𝐁ᴏᴛs 🤖', callback_data='all_hosted_bots')
    )
    markup.row(types.InlineKeyboardButton('𝐀𝐈 𝐒ᴇᴛᴛɪɴɢs ⚙️', callback_data='ai_settings'))
    markup.row(types.InlineKeyboardButton('🔙 Back to Main', callback_data='back_to_main'))
    return markup

def create_ban_panel():
    """Ban management panel for admin/owner"""
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.row(
        types.InlineKeyboardButton('𝐁ᴀɴ 𝐔sᴇʀ 🚫', callback_data='ban_user_init'),
        types.InlineKeyboardButton('𝐔ɴʙᴀɴ 𝐔sᴇʀ ✅', callback_data='unban_user_init')
    )
    markup.row(
        types.InlineKeyboardButton('𝐑ᴇsᴛʀɪᴄᴛ 𝐔sᴇʀ 🔇', callback_data='restrict_user_init'),
        types.InlineKeyboardButton('𝐔ɴʀᴇsᴛʀɪᴄᴛ 𝐔sᴇʀ 🔊', callback_data='unrestrict_user_init')
    )
    markup.row(
        types.InlineKeyboardButton('📋 Ban List', callback_data='ban_list'),
        types.InlineKeyboardButton('📋 Restrict List', callback_data='restrict_list')
    )
    markup.row(types.InlineKeyboardButton('🔙 Back to Main', callback_data='back_to_main'))
    return markup

def create_user_mgmt_panel():
    """User management panel for owner/admin"""
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.row(
        types.InlineKeyboardButton('𝐔sᴇʀ 𝐈ɴꜰᴏ 👁', callback_data='userinfo_init'),
        types.InlineKeyboardButton('𝐀ʟʟ 𝐔sᴇʀs 📋', callback_data='list_all_users')
    )
    markup.row(
        types.InlineKeyboardButton('🔢 Set User Limit', callback_data='set_limit_init'),
        types.InlineKeyboardButton('🧹 Clear User Files', callback_data='clearfiles_init')
    )
    markup.row(
        types.InlineKeyboardButton('🛑 Stop User Scripts', callback_data='stop_user_scripts_init'),
        types.InlineKeyboardButton('📤 Msg to User', callback_data='msg_user_init')
    )
    markup.row(types.InlineKeyboardButton('🔙 Back to Owner Panel', callback_data='owner_panel'))
    return markup

def create_help_menu(user_id):
    """Help menu with available commands"""
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.row(
        types.InlineKeyboardButton('📤 Upload Help', callback_data='help_upload'),
        types.InlineKeyboardButton('📂 Files Help', callback_data='help_files')
    )
    if user_id in admin_ids:
        markup.row(
            types.InlineKeyboardButton('👑 Admin Help', callback_data='help_admin'),
            types.InlineKeyboardButton('💳 Sub Help', callback_data='help_sub')
        )
    if user_id == OWNER_ID:
        markup.row(types.InlineKeyboardButton('🔧 Owner Help', callback_data='help_owner'))
    markup.row(types.InlineKeyboardButton('🔙 Back to Main', callback_data='back_to_main'))
    return markup
# --- End Menu Creation ---

# --- File Handling with Malware Detection ---
def handle_zip_file(downloaded_file_content, file_name_zip, message):
    user_id = message.from_user.id
    user_folder = get_user_folder(user_id)
    temp_dir = None
    
    # Security check for ZIP files (except owner)
    if user_id != OWNER_ID:
        is_safe, reason = scan_file_for_malware(downloaded_file_content, file_name_zip, user_id)
        if not is_safe:
            bot.reply_to(message, f"🚨 Security Alert: {reason}\nOnly owner can upload this type of file.")
            return
    
    try:
        temp_dir = tempfile.mkdtemp(prefix=f"user_{user_id}_zip_")
        logger.info(f"Temp dir for zip: {temp_dir}")
        zip_path = os.path.join(temp_dir, file_name_zip)
        with open(zip_path, 'wb') as new_file:
            new_file.write(downloaded_file_content)
        
        # Open Zip to Extract
        with zipfile.ZipFile(zip_path, 'r') as zip_ref:
            # Additional security check on content
            if user_id != OWNER_ID:
                for member in zip_ref.infolist():
                    member_name_lower = member.filename.lower()
                    suspicious_extensions = ['.exe', '.dll', '.bat', '.cmd', '.scr', '.com']
                    if any(member_name_lower.endswith(ext) for ext in suspicious_extensions):
                        bot.reply_to(message, f"🚨 Security Alert: ZIP contains suspicious file: {member.filename}\nOnly owner can upload such files.")
                        return
                    
                    # Check for path traversal
                    member_path = os.path.abspath(os.path.join(temp_dir, member.filename))
                    if not member_path.startswith(os.path.abspath(temp_dir)):
                        raise zipfile.BadZipFile(f"Zip has unsafe path: {member.filename}")
            
            # Extract everything
            zip_ref.extractall(temp_dir)
            logger.info(f"Extracted zip to {temp_dir}")

        # --- FIX: Recursively find script if not in root (ignores __MACOSX) ---
        target_dir = temp_dir
        root_files = os.listdir(target_dir)
        
        # Check if script exists in root
        if not any(f.endswith(('.py', '.js')) for f in root_files):
            # Recursively search for a folder containing .py or .js
            for root, dirs, files in os.walk(temp_dir):
                # Ignore system/hidden folders like __MACOSX or .git
                dirs[:] = [d for d in dirs if not d.startswith('.') and not d.startswith('__')]
                
                if any(f.endswith(('.py', '.js')) for f in files):
                    target_dir = root
                    break
        
        # If the script is in a subdirectory, move everything up to temp_dir
        if target_dir != temp_dir:
            logger.info(f"Flattening extracted files from {target_dir} to {temp_dir}")
            for item in os.listdir(target_dir):
                s = os.path.join(target_dir, item)
                d = os.path.join(temp_dir, item)
                # Overwrite if exists (shouldn't happen often in this temp context)
                if os.path.exists(d):
                    if os.path.isdir(d): shutil.rmtree(d)
                    else: os.remove(d)
                shutil.move(s, d)
            # Refresh list after flattening
            extracted_items = os.listdir(temp_dir)
        else:
            extracted_items = root_files
        # --- END FIX ---

        py_files = [f for f in extracted_items if f.endswith('.py')]
        js_files = [f for f in extracted_items if f.endswith('.js')]
        req_file = 'requirements.txt' if 'requirements.txt' in extracted_items else None
        pkg_json = 'package.json' if 'package.json' in extracted_items else None

        if req_file:
            req_path = os.path.join(temp_dir, req_file)
            logger.info(f"requirements.txt found, installing: {req_path}")
            bot.reply_to(message, f"🔄 Installing Python deps from `{req_file}`...")
            try:
                command = [sys.executable, '-m', 'pip', 'install', '-r', req_path]
                result = subprocess.run(command, capture_output=True, text=True, check=True, encoding='utf-8', errors='ignore')
                logger.info(f"pip install from requirements.txt OK. Output:\n{result.stdout}")
                bot.reply_to(message, f"✅ Python deps from `{req_file}` installed.")
            except subprocess.CalledProcessError as e:
                error_msg = f"❌ Failed to install Python deps from `{req_file}`.\nLog:\n```\n{e.stderr or e.stdout}\n```"
                logger.error(error_msg)
                if len(error_msg) > 4000: error_msg = error_msg[:4000] + "\n... (Log truncated)"
                bot.reply_to(message, error_msg, parse_mode='Markdown'); return
            except Exception as e:
                 error_msg = f"❌ Unexpected error installing Python deps: {e}"
                 logger.error(error_msg, exc_info=True); bot.reply_to(message, error_msg); return

        if pkg_json:
            logger.info(f"package.json found, npm install in: {temp_dir}")
            bot.reply_to(message, f"🔄 Installing Node deps from `{pkg_json}`...")
            try:
                command = ['npm', 'install']
                result = subprocess.run(command, capture_output=True, text=True, check=True, cwd=temp_dir, encoding='utf-8', errors='ignore')
                logger.info(f"npm install OK. Output:\n{result.stdout}")
                bot.reply_to(message, f"✅ Node deps from `{pkg_json}` installed.")
            except FileNotFoundError:
                bot.reply_to(message, "❌ 'npm' not found. Cannot install Node deps."); return 
            except subprocess.CalledProcessError as e:
                error_msg = f"❌ Failed to install Node deps from `{pkg_json}`.\nLog:\n```\n{e.stderr or e.stdout}\n```"
                logger.error(error_msg)
                if len(error_msg) > 4000: error_msg = error_msg[:4000] + "\n... (Log truncated)"
                bot.reply_to(message, error_msg, parse_mode='Markdown'); return
            except Exception as e:
                 error_msg = f"❌ Unexpected error installing Node deps: {e}"
                 logger.error(error_msg, exc_info=True); bot.reply_to(message, error_msg); return

        main_script_name = None; file_type = None
        preferred_py = ['main.py', 'bot.py', 'app.py']; preferred_js = ['index.js', 'main.js', 'bot.js', 'app.js']
        for p in preferred_py:
            if p in py_files: main_script_name = p; file_type = 'py'; break
        if not main_script_name:
             for p in preferred_js:
                 if p in js_files: main_script_name = p; file_type = 'js'; break
        if not main_script_name:
            if py_files: main_script_name = py_files[0]; file_type = 'py'
            elif js_files: main_script_name = js_files[0]; file_type = 'js'
        if not main_script_name:
            bot.reply_to(message, "❌ No `.py` or `.js` script found in archive!"); return

        logger.info(f"Moving extracted files from {temp_dir} to {user_folder}")
        moved_count = 0
        for item_name in os.listdir(temp_dir):
            if item_name == file_name_zip: continue # Don't move the zip file itself if it's there
            src_path = os.path.join(temp_dir, item_name)
            dest_path = os.path.join(user_folder, item_name)
            if os.path.isdir(dest_path): shutil.rmtree(dest_path)
            elif os.path.exists(dest_path): os.remove(dest_path)
            shutil.move(src_path, dest_path); moved_count +=1
        logger.info(f"Moved {moved_count} items to {user_folder}")

        save_user_file(user_id, main_script_name, file_type)
        logger.info(f"Saved main script '{main_script_name}' ({file_type}) for {user_id} from zip.")
        main_script_path = os.path.join(user_folder, main_script_name)
        bot.reply_to(message, f"✅ Files extracted. Starting main script: `{main_script_name}`...", parse_mode='Markdown')

        if file_type == 'py':
             threading.Thread(target=run_script, args=(main_script_path, user_id, user_folder, main_script_name, message)).start()
        elif file_type == 'js':
             threading.Thread(target=run_js_script, args=(main_script_path, user_id, user_folder, main_script_name, message)).start()

    except zipfile.BadZipFile as e:
        logger.error(f"Bad zip file from {user_id}: {e}")
        bot.reply_to(message, f"❌ Error: Invalid/corrupted ZIP. {e}")
    except Exception as e:
        logger.error(f"❌ Error processing zip for {user_id}: {e}", exc_info=True)
        bot.reply_to(message, f"❌ Error processing zip: {str(e)}")
    finally:
        if temp_dir and os.path.exists(temp_dir):
            try: shutil.rmtree(temp_dir); logger.info(f"Cleaned temp dir: {temp_dir}")
            except Exception as e: logger.error(f"Failed to clean temp dir {temp_dir}: {e}", exc_info=True)
def handle_js_file(file_path, script_owner_id, user_folder, file_name, message):
    try:
        save_user_file(script_owner_id, file_name, 'js')
        threading.Thread(target=run_js_script, args=(file_path, script_owner_id, user_folder, file_name, message)).start()
    except Exception as e:
        logger.error(f"❌ Error processing JS file {file_name} for {script_owner_id}: {e}", exc_info=True)
        bot.reply_to(message, f"❌ Error processing JS file: {str(e)}")

def handle_py_file(file_path, script_owner_id, user_folder, file_name, message):
    try:
        save_user_file(script_owner_id, file_name, 'py')
        threading.Thread(target=run_script, args=(file_path, script_owner_id, user_folder, file_name, message)).start()
    except Exception as e:
        logger.error(f"❌ Error processing Python file {file_name} for {script_owner_id}: {e}", exc_info=True)
        bot.reply_to(message, f"❌ Error processing Python file: {str(e)}")

# --- Send Command and Enhanced Logs Functions ---
def _logic_send_command(message):
    """Handle send command functionality"""
    user_id = message.from_user.id
    if bot_locked and user_id not in admin_ids:
        bot.reply_to(message, "⚠️ Bot locked by admin.")
        return
        
    bot.reply_to(message, "📤 Send Command Options:", reply_markup=create_send_command_menu())

def send_to_process_init(message):
    """Initialize process for sending command to a running script"""
    user_id = message.from_user.id
    chat_id = message.chat.id
    
    # Get user's running processes
    user_running_scripts = []
    for script_key, script_info in bot_scripts.items():
        script_owner_id = script_info['script_owner_id']
        if (user_id == script_owner_id or user_id in admin_ids) and is_bot_running(script_owner_id, script_info['file_name']):
            user_running_scripts.append((script_key, script_info))
    
    if not user_running_scripts:
        bot.reply_to(message, "❌ No running scripts found.")
        return
    
    markup = types.InlineKeyboardMarkup(row_width=1)
    for script_key, script_info in user_running_scripts:
        btn_text = f"{script_info['file_name']} (User: {script_info['script_owner_id']})"
        markup.add(types.InlineKeyboardButton(btn_text, callback_data=f'sendcmd_select_{script_key}'))
    
    markup.add(types.InlineKeyboardButton("🔙 Back", callback_data='send_command'))
    bot.reply_to(message, "📝 Select a running script to send command to:", reply_markup=markup)

def process_send_command(message, script_key):
    """Process the actual command to send to the script"""
    user_id = message.from_user.id
    chat_id = message.chat.id
    
    if script_key not in bot_scripts:
        bot.reply_to(message, "❌ Script no longer running.")
        return
    
    script_info = bot_scripts[script_key]
    command_text = message.text
    
    try:
        process = script_info['process']
        if process and process.poll() is None:
            # Send command to process stdin
            process.stdin.write(command_text + '\n')
            process.stdin.flush()
            bot.reply_to(message, f"✅ Command sent to `{script_info['file_name']}`:\n`{command_text}`", parse_mode='Markdown')
            
            # Wait a bit and check if process is still running
            time.sleep(1)
            if process.poll() is not None:
                bot.reply_to(message, f"⚠️ Script `{script_info['file_name']}` stopped after receiving command.")
        else:
            bot.reply_to(message, f"❌ Script `{script_info['file_name']}` is not running.")
    except Exception as e:
        logger.error(f"Error sending command to {script_key}: {e}")
        bot.reply_to(message, f"❌ Error sending command: {str(e)}")

def view_all_logs(message):
    """Show all available logs for user"""
    user_id = message.from_user.id
    chat_id = message.chat.id
    
    user_logs = []
    
    # Get user's folder and all log files
    user_folder = get_user_folder(user_id)
    if os.path.exists(user_folder):
        for file in os.listdir(user_folder):
            if file.endswith('.log'):
                log_path = os.path.join(user_folder, file)
                file_size = os.path.getsize(log_path)
                user_logs.append((file, file_size, log_path))
    
    if not user_logs:
        bot.reply_to(message, "📜 No log files found.")
        return
    
    markup = types.InlineKeyboardMarkup(row_width=1)
    for log_file, size, log_path in sorted(user_logs):
        size_kb = size / 1024
        btn_text = f"{log_file} ({size_kb:.1f} KB)"
        markup.add(types.InlineKeyboardButton(btn_text, callback_data=f'viewlog_{user_id}_{log_file}'))
    
    markup.add(types.InlineKeyboardButton("🔙 Back", callback_data='send_command'))
    bot.reply_to(message, "📜 Available Log Files:", reply_markup=markup)

def send_log_file(message, log_path, log_filename):
    """Send log file as document"""
    try:
        file_size = os.path.getsize(log_path)
        if file_size > 50 * 1024 * 1024:  # 50MB limit
            bot.reply_to(message, f"❌ Log file too large ({file_size/1024/1024:.1f} MB). Maximum 50MB.")
            return
        
        with open(log_path, 'rb') as log_file:
            bot.send_document(message.chat.id, log_file, caption=f"📜 {log_filename}")
            
    except Exception as e:
        logger.error(f"Error sending log file {log_path}: {e}")
        bot.reply_to(message, f"❌ Error sending log file: {str(e)}")

# --- Logic Functions (called by commands and text handlers) ---
def _logic_send_welcome(message):
    user_id = message.from_user.id
    chat_id = message.chat.id
    user_name = message.from_user.first_name
    user_username = message.from_user.username

    logger.info(f"Welcome request from user_id: {user_id}, username: @{user_username}")

    # 🔒 Ban Check
    if user_id in banned_users and user_id != OWNER_ID:
        reason = ban_reasons.get(user_id, "No reason provided")
        bot.send_message(chat_id, f"🚫 You are banned from using this bot.\nReason: {reason}")
        return

    # 🔒 Maintenance Mode Check
    if maintenance_mode and user_id not in admin_ids:
        bot.send_message(chat_id, "🏗 Bot is under maintenance. Please try again later.")
        return

    # 🔒 Force Join Check
    if user_id not in admin_ids:
        if not is_user_joined_all(user_id):
            send_force_join_msg(chat_id)
            return

    if bot_locked and user_id not in admin_ids:
        bot.send_message(chat_id, "⚠️ Bot locked by admin. Try later.")
        return

    user_bio = "Could not fetch bio"; photo_file_id = None
    try: user_bio = bot.get_chat(user_id).bio or "No bio"
    except Exception: pass
    try:
        user_profile_photos = bot.get_user_profile_photos(user_id, limit=1)
        if user_profile_photos.photos: photo_file_id = user_profile_photos.photos[0][-1].file_id
    except Exception: pass

    if user_id not in active_users:
        add_active_user(user_id)
        try:
            owner_notification = (f"🎉 New user!\n👤 Name: {user_name}\n✳️ User: @{user_username or 'N/A'}\n"
                                  f"🆔 ID: `{user_id}`\n📝 Bio: {user_bio}")
            bot.send_message(OWNER_ID, owner_notification, parse_mode='Markdown')
            if photo_file_id: bot.send_photo(OWNER_ID, photo_file_id, caption=f"Pic of new user {user_id}")
        except Exception as e: logger.error(f"⚠️ Failed to notify owner about new user {user_id}: {e}")

    file_limit = get_user_file_limit(user_id)
    current_files = get_user_file_count(user_id)
    limit_str = str(file_limit) if file_limit != float('inf') else "Unlimited"
    expiry_info = ""
    if user_id == OWNER_ID: user_status = "🤍 Owner"
    elif user_id in admin_ids: user_status = "🌙 Admin"
    elif user_id in user_subscriptions:
        expiry_date = user_subscriptions[user_id].get('expiry')
        if expiry_date and expiry_date > datetime.now():
            user_status = "⭐ Premium"; days_left = (expiry_date - datetime.now()).days
            expiry_info = f"\n⏳ Subscription expires in: {days_left} days"
        else: user_status = "🆓 Free User (Expired Sub)"; remove_subscription_db(user_id)
    else: user_status = "🆓 Free User"

    welcome_msg_text = (f"〽️ Welcome, {user_name}!\n\n🆔 Your User ID: `{user_id}`\n"
                        f"✳️ Username: `@{user_username or 'Not set'}`\n"
                        f"🔰 Your Status: {user_status}{expiry_info}\n"
                        f"📁 Files Uploaded: {current_files} / {limit_str}\n\n"
                        f"🤖 Host & run Python (`.py`) or JS (`.js`) scripts.\n"
                        f"   Upload single scripts or `.zip` archives.\n\n"
                        f"👇 Use buttons or type commands.")
    main_reply_markup = create_reply_keyboard_main_menu(user_id)
    try:
        if photo_file_id: bot.send_photo(chat_id, photo_file_id)
        bot.send_message(chat_id, welcome_msg_text, reply_markup=main_reply_markup, parse_mode='Markdown')
    except Exception as e:
        logger.error(f"Error sending welcome to {user_id}: {e}", exc_info=True)
        try: bot.send_message(chat_id, welcome_msg_text, reply_markup=main_reply_markup, parse_mode='Markdown')
        except Exception as fallback_e: logger.error(f"Fallback send_message failed for {user_id}: {fallback_e}")

def _logic_updates_channel(message):
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton('𝐔ᴘᴅᴀᴛᴇs 𝐂ʜᴀɴɴᴇʟ 🫶🏻😮‍💨', url=UPDATE_CHANNEL))
    bot.reply_to(message, "Visit our Updates Channel:", reply_markup=markup)

def _logic_upload_file(message):
    user_id = message.from_user.id
    if bot_locked and user_id not in admin_ids:
        bot.reply_to(message, "⚠️ Bot locked by admin, cannot accept files.")
        return

    file_limit = get_user_file_limit(user_id)
    current_files = get_user_file_count(user_id)
    if current_files >= file_limit:
        limit_str = str(file_limit) if file_limit != float('inf') else "Unlimited"
        bot.reply_to(message, f"⚠️ File limit ({current_files}/{limit_str}) reached. Delete files first.")
        return
    bot.reply_to(message, "📤 Send your Python (`.py`), JS (`.js`), or ZIP (`.zip`) file.")

def _logic_check_files(message):
    user_id = message.from_user.id
    user_files_list = user_files.get(user_id, [])
    if not user_files_list:
        bot.reply_to(message, "📂 Your files:\n\n(No files uploaded yet)")
        return
    markup = types.InlineKeyboardMarkup(row_width=1)
    for file_name, file_type in sorted(user_files_list):
        is_running = is_bot_running(user_id, file_name)
        status_icon = "🟢 Running" if is_running else "🔴 Stopped"
        btn_text = f"{file_name} ({file_type}) - {status_icon}"
        markup.add(types.InlineKeyboardButton(btn_text, callback_data=f'file_{user_id}_{file_name}'))
    bot.reply_to(message, "📂 Your files:\nClick to manage.", reply_markup=markup, parse_mode='Markdown')

def _logic_bot_speed(message):
    user_id = message.from_user.id
    chat_id = message.chat.id
    start_time_ping = time.time()
    wait_msg = bot.reply_to(message, "🏃 Testing speed...")
    try:
        bot.send_chat_action(chat_id, 'typing')
        response_time = round((time.time() - start_time_ping) * 1000, 2)
        status = "🔓 Unlocked" if not bot_locked else "🔒 Locked"
        if user_id == OWNER_ID: user_level = "🤍 Owner"
        elif user_id in admin_ids: user_level = "🌙 Admin"
        elif user_id in user_subscriptions and user_subscriptions[user_id].get('expiry', datetime.min) > datetime.now(): user_level = "⭐ Premium"
        else: user_level = "🆓 Free User"
        speed_msg = (f"⚡ Bot Speed & Status:\n\n⏱️ API Response Time: {response_time} ms\n"
                     f"🚦 Bot Status: {status}\n"
                     f"👤 Your Level: {user_level}")
        bot.edit_message_text(speed_msg, chat_id, wait_msg.message_id)
    except Exception as e:
        logger.error(f"Error during speed test (cmd): {e}", exc_info=True)
        bot.edit_message_text("❌ Error during speed test.", chat_id, wait_msg.message_id)

def _logic_contact_owner(message):
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton('𝐂ᴏɴᴛᴀᴄᴛ 𝐎ᴡɴᴇʀ 📞', url=f'https://t.me/{YOUR_USERNAME.replace("@", "")}'))
    bot.reply_to(message, "Click to contact Owner:", reply_markup=markup)

# --- Admin Logic Functions ---
def _logic_subscriptions_panel(message):
    if message.from_user.id not in admin_ids:
        bot.reply_to(message, "⚠️ Admin permissions required.")
        return
    bot.reply_to(message, "💳 Subscription Management\nUse inline buttons from /start or admin command menu.", reply_markup=create_subscription_menu())

def _logic_statistics(message):
    user_id = message.from_user.id
    total_users = len(active_users)
    total_files_records = sum(len(files) for files in user_files.values())

    running_bots_count = 0
    user_running_bots = 0

    for script_key_iter, script_info_iter in list(bot_scripts.items()):
        s_owner_id, _ = script_key_iter.split('_', 1)
        if is_bot_running(int(s_owner_id), script_info_iter['file_name']):
            running_bots_count += 1
            if int(s_owner_id) == user_id:
                user_running_bots +=1

    stats_msg_base = (f"📊 Bot Statistics:\n\n"
                      f"👥 Total Users: {total_users}\n"
                      f"📂 Total File Records: {total_files_records}\n"
                      f"🟢 Total Active Bots: {running_bots_count}\n")

    if user_id in admin_ids:
        stats_msg_admin = (f"🔒 Bot Status: {'🔴 Locked' if bot_locked else '🟢 Unlocked'}\n"
                           f"🤖 Your Running Bots: {user_running_bots}")
        stats_msg = stats_msg_base + stats_msg_admin
    else:
        stats_msg = stats_msg_base + f"🤖 Your Running Bots: {user_running_bots}"

    bot.reply_to(message, stats_msg)

def _logic_broadcast_init(message):
    if message.from_user.id not in admin_ids:
        bot.reply_to(message, "⚠️ Admin permissions required.")
        return
    msg = bot.reply_to(message, "📢 Send message to broadcast to all active users.\n/cancel to abort.")
    bot.register_next_step_handler(msg, process_broadcast_message)

def _logic_toggle_lock_bot(message):
    if message.from_user.id not in admin_ids:
        bot.reply_to(message, "⚠️ Admin permissions required.")
        return
    global bot_locked
    bot_locked = not bot_locked
    status = "locked" if bot_locked else "unlocked"
    logger.warning(f"Bot {status} by Admin {message.from_user.id} via command/button.")
    bot.reply_to(message, f"🔒 Bot has been {status}.")

def _logic_admin_panel(message):
    if message.from_user.id not in admin_ids:
        bot.reply_to(message, "⚠️ Admin permissions required.")
        return
    bot.reply_to(message, "👑 Admin Panel\nManage admins. Use inline buttons from /start or admin menu.",
                 reply_markup=create_admin_panel())

def _logic_run_all_scripts(message_or_call):
    if isinstance(message_or_call, telebot.types.Message):
        admin_user_id = message_or_call.from_user.id
        admin_chat_id = message_or_call.chat.id
        reply_func = lambda text, **kwargs: bot.reply_to(message_or_call, text, **kwargs)
        admin_message_obj_for_script_runner = message_or_call
    elif isinstance(message_or_call, telebot.types.CallbackQuery):
        admin_user_id = message_or_call.from_user.id
        admin_chat_id = message_or_call.message.chat.id
        bot.answer_callback_query(message_or_call.id)
        reply_func = lambda text, **kwargs: bot.send_message(admin_chat_id, text, **kwargs)
        admin_message_obj_for_script_runner = message_or_call.message 
    else:
        logger.error("Invalid argument for _logic_run_all_scripts")
        return

    if admin_user_id not in admin_ids:
        reply_func("⚠️ Admin permissions required.")
        return

    reply_func("⏳ Starting process to run all user scripts. This may take a while...")
    logger.info(f"Admin {admin_user_id} initiated 'run all scripts' from chat {admin_chat_id}.")

    started_count = 0; attempted_users = 0; skipped_files = 0; error_files_details = []

    all_user_files_snapshot = dict(user_files)

    for target_user_id, files_for_user in all_user_files_snapshot.items():
        if not files_for_user: continue
        attempted_users += 1
        logger.info(f"Processing scripts for user {target_user_id}...")
        user_folder = get_user_folder(target_user_id)
def is_user_joined_all(user_id):
    """Check if user joined all required channels"""
    try:
        for ch in FORCE_JOIN_CHANNELS:
            member = bot.get_chat_member(ch, user_id)
            if member.status not in ['member', 'administrator', 'creator']:
                return False
        return True
    except Exception as e:
        logger.warning(f"Force join check error for {user_id}: {e}")
        return False

        for file_name, file_type in files_for_user:
            if not is_bot_running(target_user_id, file_name):
                file_path = os.path.join(user_folder, file_name)
                if os.path.exists(file_path):
                    logger.info(f"Admin {admin_user_id} attempting to start '{file_name}' ({file_type}) for user {target_user_id}.")
                    try:
                        if file_type == 'py':
                            threading.Thread(target=run_script, args=(file_path, target_user_id, user_folder, file_name, admin_message_obj_for_script_runner)).start()
                            started_count += 1
                        elif file_type == 'js':
                            threading.Thread(target=run_js_script, args=(file_path, target_user_id, user_folder, file_name, admin_message_obj_for_script_runner)).start()
                            started_count += 1
                        else:
                            logger.warning(f"Unknown file type '{file_type}' for {file_name} (user {target_user_id}). Skipping.")
                            error_files_details.append(f"`{file_name}` (User {target_user_id}) - Unknown type")
                            skipped_files += 1
                        time.sleep(0.7)
                    except Exception as e:
                        logger.error(f"Error queueing start for '{file_name}' (user {target_user_id}): {e}")
                        error_files_details.append(f"`{file_name}` (User {target_user_id}) - Start error")
                        skipped_files += 1
                else:
                    logger.warning(f"File '{file_name}' for user {target_user_id} not found at '{file_path}'. Skipping.")
                    error_files_details.append(f"`{file_name}` (User {target_user_id}) - File not found")
                    skipped_files += 1

    summary_msg = (f"✅ All Users' Scripts - Processing Complete:\n\n"
                   f"▶️ Attempted to start: {started_count} scripts.\n"
                   f"👥 Users processed: {attempted_users}.\n")
    if skipped_files > 0:
        summary_msg += f"⚠️ Skipped/Error files: {skipped_files}\n"
        if error_files_details:
             summary_msg += "Details (first 5):\n" + "\n".join([f"  - {err}" for err in error_files_details[:5]])
             if len(error_files_details) > 5: summary_msg += "\n  ... and more (check logs)."

    reply_func(summary_msg, parse_mode='Markdown')
    logger.info(f"Run all scripts finished. Admin: {admin_user_id}. Started: {started_count}. Skipped/Errors: {skipped_files}")

# ============================================================
# NEW LOGIC FUNCTIONS
# ============================================================

def _logic_my_info(message):
    """Show the user their own info"""
    user_id = message.from_user.id
    user_name = message.from_user.first_name
    user_username = message.from_user.username or "Not set"
    file_limit = get_user_file_limit(user_id)
    current_files = get_user_file_count(user_id)
    limit_str = str(file_limit) if file_limit != float('inf') else "Unlimited"

    # Status
    if user_id == OWNER_ID: user_status = "🤍 Owner"
    elif user_id in admin_ids: user_status = "🌙 Admin"
    elif user_id in user_subscriptions:
        expiry_date = user_subscriptions[user_id].get('expiry')
        if expiry_date and expiry_date > datetime.now():
            days_left = (expiry_date - datetime.now()).days
            user_status = f"⭐ Premium (expires in {days_left}d)"
        else: user_status = "🆓 Free (Expired Sub)"
    else: user_status = "🆓 Free User"

    # Running scripts count
    running_count = sum(1 for k, v in bot_scripts.items()
                        if str(user_id) in k and is_bot_running(user_id, v['file_name']))

    is_banned = "🚫 Yes" if user_id in banned_users else "✅ No"
    is_restricted = "🔇 Yes" if user_id in restricted_users else "✅ No"

    info_text = (
        f"👤 **User Info**\n\n"
        f"🆔 User ID: `{user_id}`\n"
        f"👋 Name: {user_name}\n"
        f"🔗 Username: @{user_username}\n"
        f"🔰 Status: {user_status}\n"
        f"📁 Files: {current_files} / {limit_str}\n"
        f"🟢 Running Scripts: {running_count}\n"
        f"🚫 Banned: {is_banned}\n"
        f"🔇 Restricted: {is_restricted}\n"
    )

    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton('🔙 Back to Main', callback_data='back_to_main'))

    # Try to send with profile photo
    try:
        user_profile_photos = bot.get_user_profile_photos(user_id, limit=1)
        if user_profile_photos.photos:
            photo_file_id = user_profile_photos.photos[0][-1].file_id
            bot.send_photo(message.chat.id, photo_file_id, caption=info_text,
                           reply_markup=markup, parse_mode='Markdown')
            return
    except Exception: pass

    bot.reply_to(message, info_text, reply_markup=markup, parse_mode='Markdown')

def _logic_help(message):
    """Show help menu"""
    user_id = message.from_user.id
    help_text = (
        "🆘 **Help Menu**\n\n"
        "**User Commands:**\n"
        "/start - Start the bot\n"
        "/myid - Show your User ID\n"
        "/myinfo - Show your info\n"
        "/checkfiles - View your uploaded files\n"
        "/botspeed - Check bot speed\n"
        "/statistics - View statistics\n"
        "/ping - Check bot latency\n"
        "/online - Check online status\n"
    )
    if user_id in admin_ids:
        help_text += (
            "\n**Admin Commands:**\n"
            "/ban <id> [reason] - Ban a user\n"
            "/unban <id> - Unban a user\n"
            "/restrict <id> [reason] - Restrict user\n"
            "/unrestrict <id> - Unrestrict user\n"
            "/banlist - List all banned users\n"
            "/restrictlist - List restricted users\n"
            "/broadcast - Broadcast a message\n"
            "/lockbot - Lock/Unlock the bot\n"
            "/adminpanel - Open admin panel\n"
            "/subscriptions - Manage subscriptions\n"
        )
    if user_id == OWNER_ID:
        help_text += (
            "\n**Owner Commands:**\n"
            "/panel - Open owner panel\n"
            "/userinfo <id> - Get user info\n"
            "/allusers - List all users\n"
            "/clearfiles <id> - Clear user's files\n"
            "/setlimit <id> <n> - Set custom file limit\n"
            "/stopall - Stop all running scripts\n"
            "/sysinfo - System information\n"
            "/maintenance - Toggle maintenance mode\n"
            "/msg <id> <text> - Message a user\n"
            "/promote <id> - Promote to admin\n"
            "/demote <id> - Demote from admin\n"
        )

    bot.reply_to(message, help_text, reply_markup=create_help_menu(user_id), parse_mode='Markdown')

def _logic_ban_user_init(message):
    """Start ban process"""
    if message.from_user.id not in admin_ids:
        bot.reply_to(message, "⚠️ Admin permissions required.")
        return
    msg = bot.reply_to(message, "🚫 Enter User ID to ban (optionally add reason after a space):\nExample: `12345678 Spam`\n/cancel to abort.", parse_mode='Markdown')
    bot.register_next_step_handler(msg, _process_ban_user)

def _process_ban_user(message):
    if message.from_user.id not in admin_ids: return
    if message.text.lower() == '/cancel':
        bot.reply_to(message, "❌ Ban cancelled."); return
    try:
        parts = message.text.strip().split(None, 1)
        target_id = int(parts[0])
        reason = parts[1] if len(parts) > 1 else "Banned by admin"
        if target_id == OWNER_ID:
            bot.reply_to(message, "⚠️ Cannot ban the owner!"); return
        if target_id in banned_users:
            bot.reply_to(message, f"⚠️ User `{target_id}` is already banned."); return
        if ban_user_db(target_id, reason, message.from_user.id):
            bot.reply_to(message, f"🚫 User `{target_id}` has been banned.\n📝 Reason: {reason}", parse_mode='Markdown')
            try: bot.send_message(target_id, f"🚫 You have been banned from this bot.\nReason: {reason}")
            except Exception: pass
        else:
            bot.reply_to(message, "❌ Failed to ban user.")
    except (ValueError, IndexError):
        bot.reply_to(message, "⚠️ Invalid format. Send: `<user_id> [reason]` or /cancel", parse_mode='Markdown')
        msg = bot.send_message(message.chat.id, "🚫 Try again or /cancel:")
        bot.register_next_step_handler(msg, _process_ban_user)

def _logic_unban_user_init(message):
    """Start unban process"""
    if message.from_user.id not in admin_ids:
        bot.reply_to(message, "⚠️ Admin permissions required.")
        return
    msg = bot.reply_to(message, "✅ Enter User ID to unban:\n/cancel to abort.", parse_mode='Markdown')
    bot.register_next_step_handler(msg, _process_unban_user)

def _process_unban_user(message):
    if message.from_user.id not in admin_ids: return
    if message.text.lower() == '/cancel':
        bot.reply_to(message, "❌ Unban cancelled."); return
    try:
        target_id = int(message.text.strip())
        if target_id not in banned_users:
            bot.reply_to(message, f"⚠️ User `{target_id}` is not banned.", parse_mode='Markdown'); return
        if unban_user_db(target_id):
            bot.reply_to(message, f"✅ User `{target_id}` has been unbanned.", parse_mode='Markdown')
            try: bot.send_message(target_id, "✅ You have been unbanned from this bot. You can use it again.")
            except Exception: pass
        else:
            bot.reply_to(message, "❌ Failed to unban user.")
    except ValueError:
        bot.reply_to(message, "⚠️ Invalid ID. Send a numeric ID or /cancel")
        msg = bot.send_message(message.chat.id, "✅ Try again or /cancel:")
        bot.register_next_step_handler(msg, _process_unban_user)

def _logic_restrict_user_init(message):
    """Start restrict process"""
    if message.from_user.id not in admin_ids:
        bot.reply_to(message, "⚠️ Admin permissions required.")
        return
    msg = bot.reply_to(message, "🔇 Enter User ID to restrict (optionally add reason):\nExample: `12345678 Spam`\n/cancel to abort.", parse_mode='Markdown')
    bot.register_next_step_handler(msg, _process_restrict_user)

def _process_restrict_user(message):
    if message.from_user.id not in admin_ids: return
    if message.text.lower() == '/cancel':
        bot.reply_to(message, "❌ Restriction cancelled."); return
    try:
        parts = message.text.strip().split(None, 1)
        target_id = int(parts[0])
        reason = parts[1] if len(parts) > 1 else "Restricted by admin"
        if target_id == OWNER_ID:
            bot.reply_to(message, "⚠️ Cannot restrict the owner!"); return
        if target_id in restricted_users:
            bot.reply_to(message, f"⚠️ User `{target_id}` is already restricted.", parse_mode='Markdown'); return
        if restrict_user_db(target_id, reason, message.from_user.id):
            bot.reply_to(message, f"🔇 User `{target_id}` has been restricted.\n📝 Reason: {reason}", parse_mode='Markdown')
            try: bot.send_message(target_id, f"🔇 You have been restricted from uploading files.\nReason: {reason}")
            except Exception: pass
        else:
            bot.reply_to(message, "❌ Failed to restrict user.")
    except (ValueError, IndexError):
        bot.reply_to(message, "⚠️ Invalid format. Send: `<user_id> [reason]` or /cancel", parse_mode='Markdown')
        msg = bot.send_message(message.chat.id, "🔇 Try again or /cancel:")
        bot.register_next_step_handler(msg, _process_restrict_user)

def _logic_unrestrict_user_init(message):
    """Remove restriction from a user"""
    if message.from_user.id not in admin_ids:
        bot.reply_to(message, "⚠️ Admin permissions required.")
        return
    msg = bot.reply_to(message, "🔊 Enter User ID to unrestrict:\n/cancel to abort.", parse_mode='Markdown')
    bot.register_next_step_handler(msg, _process_unrestrict_user)

def _process_unrestrict_user(message):
    if message.from_user.id not in admin_ids: return
    if message.text.lower() == '/cancel':
        bot.reply_to(message, "❌ Unrestriction cancelled."); return
    try:
        target_id = int(message.text.strip())
        if target_id not in restricted_users:
            bot.reply_to(message, f"⚠️ User `{target_id}` is not restricted.", parse_mode='Markdown'); return
        if unrestrict_user_db(target_id):
            bot.reply_to(message, f"🔊 User `{target_id}` has been unrestricted.", parse_mode='Markdown')
            try: bot.send_message(target_id, "🔊 Your restriction has been lifted. You can upload files again.")
            except Exception: pass
        else:
            bot.reply_to(message, "❌ Failed to unrestrict user.")
    except ValueError:
        bot.reply_to(message, "⚠️ Invalid ID. Send a numeric ID or /cancel")
        msg = bot.send_message(message.chat.id, "🔊 Try again or /cancel:")
        bot.register_next_step_handler(msg, _process_unrestrict_user)

def _logic_ban_list(message):
    """Show all banned users"""
    if message.from_user.id not in admin_ids:
        bot.reply_to(message, "⚠️ Admin permissions required."); return
    if not banned_users:
        bot.reply_to(message, "📋 No banned users.", reply_markup=create_ban_panel()); return
    lines = []
    for uid in sorted(banned_users):
        reason = ban_reasons.get(uid, "—")
        lines.append(f"• `{uid}` — {reason}")
    text = "🚫 **Banned Users:**\n\n" + "\n".join(lines[:50])
    if len(banned_users) > 50: text += f"\n... and {len(banned_users)-50} more"
    bot.reply_to(message, text, reply_markup=create_ban_panel(), parse_mode='Markdown')

def _logic_restrict_list(message):
    """Show all restricted users"""
    if message.from_user.id not in admin_ids:
        bot.reply_to(message, "⚠️ Admin permissions required."); return
    if not restricted_users:
        bot.reply_to(message, "📋 No restricted users.", reply_markup=create_ban_panel()); return
    lines = []
    for uid in sorted(restricted_users):
        reason = restrict_reasons.get(uid, "—")
        lines.append(f"• `{uid}` — {reason}")
    text = "🔇 **Restricted Users:**\n\n" + "\n".join(lines[:50])
    if len(restricted_users) > 50: text += f"\n... and {len(restricted_users)-50} more"
    bot.reply_to(message, text, reply_markup=create_ban_panel(), parse_mode='Markdown')

def _logic_owner_panel(message):
    """Show owner panel"""
    if message.from_user.id != OWNER_ID:
        bot.reply_to(message, "⚠️ Owner permissions required."); return
    running = sum(1 for k, v in bot_scripts.items() if is_bot_running(v.get('script_owner_id', -1), v.get('file_name', '')))
    text = (
        f"🔧 **Owner Panel**\n\n"
        f"👥 Total Users: {len(active_users)}\n"
        f"🚫 Banned: {len(banned_users)}\n"
        f"🔇 Restricted: {len(restricted_users)}\n"
        f"🟢 Running Scripts: {running}\n"
        f"🔒 Bot: {'Locked 🔒' if bot_locked else 'Unlocked 🔓'}\n"
        f"🏗 Maintenance: {'ON 🔴' if maintenance_mode else 'OFF 🟢'}\n"
    )
    bot.reply_to(message, text, reply_markup=create_owner_panel(), parse_mode='Markdown')

def _logic_user_info_init(message):
    """Get info about a specific user"""
    if message.from_user.id not in admin_ids:
        bot.reply_to(message, "⚠️ Admin permissions required."); return
    msg = bot.reply_to(message, "👁 Enter User ID to get info:\n/cancel to abort.")
    bot.register_next_step_handler(msg, _process_user_info)

def _process_user_info(message):
    if message.from_user.id not in admin_ids: return
    if message.text.lower() == '/cancel':
        bot.reply_to(message, "❌ Cancelled."); return
    try:
        target_id = int(message.text.strip())
        file_limit = get_user_file_limit(target_id)
        current_files = get_user_file_count(target_id)
        limit_str = str(file_limit) if file_limit != float('inf') else "Unlimited"

        if target_id == OWNER_ID: status = "🤍 Owner"
        elif target_id in admin_ids: status = "🌙 Admin"
        elif target_id in user_subscriptions:
            exp = user_subscriptions[target_id].get('expiry')
            if exp and exp > datetime.now(): status = f"⭐ Premium (exp: {exp:%Y-%m-%d})"
            else: status = "🆓 Free (Expired)"
        else: status = "🆓 Free User"

        running = sum(1 for k in bot_scripts if k.startswith(f"{target_id}_") and
                      is_bot_running(target_id, bot_scripts[k].get('file_name', '')))

        info = (
            f"👤 **User Info: `{target_id}`**\n\n"
            f"🔰 Status: {status}\n"
            f"📁 Files: {current_files}/{limit_str}\n"
            f"🟢 Running: {running}\n"
            f"🚫 Banned: {'Yes' if target_id in banned_users else 'No'}\n"
            f"🔇 Restricted: {'Yes' if target_id in restricted_users else 'No'}\n"
            f"👥 Active: {'Yes' if target_id in active_users else 'No'}\n"
        )
        if target_id in ban_reasons:
            info += f"📝 Ban reason: {ban_reasons[target_id]}\n"
        if target_id in restrict_reasons:
            info += f"📝 Restrict reason: {restrict_reasons[target_id]}\n"

        markup = types.InlineKeyboardMarkup(row_width=2)
        markup.row(
            types.InlineKeyboardButton('🚫 Ban', callback_data=f'quick_ban_{target_id}'),
            types.InlineKeyboardButton('✅ Unban', callback_data=f'quick_unban_{target_id}')
        )
        markup.row(
            types.InlineKeyboardButton('🔇 Restrict', callback_data=f'quick_restrict_{target_id}'),
            types.InlineKeyboardButton('🔊 Unrestrict', callback_data=f'quick_unrestrict_{target_id}')
        )
        markup.row(types.InlineKeyboardButton('🔙 Back to Owner Panel', callback_data='owner_panel'))

        # Try with profile photo
        try:
            photos = bot.get_user_profile_photos(target_id, limit=1)
            if photos.photos:
                bot.send_photo(message.chat.id, photos.photos[0][-1].file_id,
                               caption=info, reply_markup=markup, parse_mode='Markdown')
                return
        except Exception: pass
        bot.reply_to(message, info, reply_markup=markup, parse_mode='Markdown')

    except ValueError:
        bot.reply_to(message, "⚠️ Invalid ID. /cancel or try again.")
        msg = bot.send_message(message.chat.id, "👁 Enter User ID:")
        bot.register_next_step_handler(msg, _process_user_info)

def _logic_list_all_users(message):
    """List all active users"""
    if message.from_user.id not in admin_ids:
        bot.reply_to(message, "⚠️ Admin permissions required."); return
    if not active_users:
        bot.reply_to(message, "👥 No users yet."); return
    lines = [f"• `{uid}`" + (" 🚫" if uid in banned_users else "") + (" 🔇" if uid in restricted_users else "")
             for uid in sorted(active_users)]
    text = f"👥 **All Users ({len(active_users)}):**\n\n" + "\n".join(lines[:60])
    if len(active_users) > 60: text += f"\n... and {len(active_users)-60} more"
    text += "\n\n🚫=Banned  🔇=Restricted"
    bot.reply_to(message, text, parse_mode='Markdown')

def _logic_stop_all_scripts(message):
    """Stop all running scripts"""
    if message.from_user.id not in admin_ids:
        bot.reply_to(message, "⚠️ Admin permissions required."); return
    stopped = 0
    for key in list(bot_scripts.keys()):
        info = bot_scripts.get(key)
        if info:
            kill_process_tree(info)
            del bot_scripts[key]
            stopped += 1
    bot.reply_to(message, f"🛑 Stopped {stopped} running script(s).")

def _logic_system_info(message):
    """Show system information"""
    if message.from_user.id != OWNER_ID:
        bot.reply_to(message, "⚠️ Owner permissions required."); return
    try:
        cpu = psutil.cpu_percent(interval=1)
        mem = psutil.virtual_memory()
        disk = psutil.disk_usage('/')
        uptime_sec = time.time() - psutil.boot_time()
        uptime_str = str(timedelta(seconds=int(uptime_sec)))
        running = len([k for k, v in bot_scripts.items() if is_bot_running(v.get('script_owner_id',-1), v.get('file_name',''))])
        sysinfo = (
            f"💻 **System Info**\n\n"
            f"🖥 CPU Usage: {cpu}%\n"
            f"🧠 RAM: {mem.used/1024/1024:.0f} MB / {mem.total/1024/1024:.0f} MB ({mem.percent}%)\n"
            f"💾 Disk: {disk.used/1024/1024/1024:.1f} GB / {disk.total/1024/1024/1024:.1f} GB ({disk.percent}%)\n"
            f"⏱ Uptime: {uptime_str}\n"
            f"🐍 Python: {sys.version.split()[0]}\n"
            f"🟢 Running Scripts: {running}\n"
            f"👥 Total Users: {len(active_users)}\n"
        )
        bot.reply_to(message, sysinfo, parse_mode='Markdown')
    except Exception as e:
        bot.reply_to(message, f"❌ Error fetching system info: {e}")

def _logic_toggle_maintenance(message):
    """Toggle maintenance mode"""
    if message.from_user.id != OWNER_ID:
        bot.reply_to(message, "⚠️ Owner permissions required."); return
    global maintenance_mode
    maintenance_mode = not maintenance_mode
    status = "ON 🔴" if maintenance_mode else "OFF 🟢"
    bot.reply_to(message, f"🏗 Maintenance mode is now: **{status}**", parse_mode='Markdown')

def _logic_clear_user_files_init(message):
    """Init clear user files command"""
    if message.from_user.id != OWNER_ID:
        bot.reply_to(message, "⚠️ Owner permissions required."); return
    msg = bot.reply_to(message, "🧹 Enter User ID to clear all files:\n/cancel to abort.")
    bot.register_next_step_handler(msg, _process_clear_user_files)

def _process_clear_user_files(message):
    if message.from_user.id != OWNER_ID: return
    if message.text.lower() == '/cancel':
        bot.reply_to(message, "❌ Cancelled."); return
    try:
        target_id = int(message.text.strip())
        files_list = list(user_files.get(target_id, []))
        if not files_list:
            bot.reply_to(message, f"⚠️ User `{target_id}` has no files.", parse_mode='Markdown'); return
        removed = 0
        user_folder = get_user_folder(target_id)
        for fname, ftype in files_list:
            # Stop if running
            script_key = f"{target_id}_{fname}"
            if is_bot_running(target_id, fname):
                if script_key in bot_scripts: kill_process_tree(bot_scripts[script_key]); del bot_scripts[script_key]
            # Delete file
            fpath = os.path.join(user_folder, fname)
            if os.path.exists(fpath):
                try: os.remove(fpath)
                except Exception: pass
            remove_user_file_db(target_id, fname)
            removed += 1
        bot.reply_to(message, f"🧹 Cleared {removed} file(s) for user `{target_id}`.", parse_mode='Markdown')
    except ValueError:
        bot.reply_to(message, "⚠️ Invalid ID."); return

def _logic_set_limit_init(message):
    """Set custom file limit for a user"""
    if message.from_user.id != OWNER_ID:
        bot.reply_to(message, "⚠️ Owner permissions required."); return
    msg = bot.reply_to(message, "🔢 Enter `<user_id> <limit>` (e.g. `12345678 200`):\n/cancel to abort.", parse_mode='Markdown')
    bot.register_next_step_handler(msg, _process_set_limit)

def _process_set_limit(message):
    if message.from_user.id != OWNER_ID: return
    if message.text.lower() == '/cancel':
        bot.reply_to(message, "❌ Cancelled."); return
    try:
        parts = message.text.strip().split()
        if len(parts) != 2: raise ValueError("Wrong format")
        target_id = int(parts[0])
        limit = int(parts[1])
        if limit < 0: raise ValueError("Limit must be >= 0")
        set_custom_limit_db(target_id, limit)
        bot.reply_to(message, f"✅ Custom limit of `{limit}` files set for user `{target_id}`.", parse_mode='Markdown')
    except ValueError as e:
        bot.reply_to(message, f"⚠️ Invalid: {e}. Format: `<user_id> <limit>`", parse_mode='Markdown')

def _logic_msg_user_init(message):
    """Send a message to a specific user"""
    if message.from_user.id not in admin_ids:
        bot.reply_to(message, "⚠️ Admin permissions required."); return
    msg = bot.reply_to(message, "📤 Enter `<user_id> <your message>`:\nExample: `12345678 Hello!`\n/cancel to abort.", parse_mode='Markdown')
    bot.register_next_step_handler(msg, _process_msg_user)

def _process_msg_user(message):
    if message.from_user.id not in admin_ids: return
    if message.text.lower() == '/cancel':
        bot.reply_to(message, "❌ Cancelled."); return
    try:
        parts = message.text.strip().split(None, 1)
        if len(parts) < 2: raise ValueError("Provide message")
        target_id = int(parts[0])
        text = parts[1]
        bot.send_message(target_id, f"📨 **Message from Admin:**\n\n{text}", parse_mode='Markdown')
        bot.reply_to(message, f"✅ Message sent to user `{target_id}`.", parse_mode='Markdown')
    except ValueError as e:
        bot.reply_to(message, f"⚠️ Error: {e}. Format: `<user_id> <message>`", parse_mode='Markdown')
    except Exception as e:
        bot.reply_to(message, f"❌ Failed to send message: {e}")

def _logic_online(message):
    """Show running bots/online status"""
    running = 0
    scripts_info = []
    for k, v in list(bot_scripts.items()):
        if is_bot_running(v.get('script_owner_id', -1), v.get('file_name', '')):
            running += 1
            scripts_info.append(f"• `{v.get('file_name')}` (User: `{v.get('script_owner_id')}`)")
    text = f"🟢 **Online Status**\n\nRunning scripts: {running}\n"
    if message.from_user.id in admin_ids and scripts_info:
        text += "\n" + "\n".join(scripts_info[:20])
        if running > 20: text += f"\n... and {running-20} more"
    bot.reply_to(message, text, parse_mode='Markdown')

def _logic_my_id(message):
    """Show user's ID"""
    user_id = message.from_user.id
    bot.reply_to(message, f"🆔 Your User ID: `{user_id}`", parse_mode='Markdown')

# --- About Bot ---
def _logic_about_bot(message):
    text = (
        "🌐 **About This Bot**\n\n"
        "This bot allows you to host and run your Python/JS scripts directly from Telegram.\n\n"
        "✅ **Features:**\n"
        "• Upload & run `.py` / `.js` / `.zip` scripts\n"
        "• AI-powered malware & RDP threat scanning\n"
        "• Owner approval system for uploads\n"
        "• Script start, stop, restart & log viewing\n"
        "• Bot hosting — run your own bot with our branding\n"
        "• Subscription & admin management\n\n"
        f"📢 Updates: {UPDATE_CHANNEL}\n"
        f"👑 Owner: {YOUR_USERNAME}"
    )
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton('𝐔ᴘᴅᴀᴛᴇs 𝐂ʜᴀɴɴᴇʟ 🫶🏻😮‍💨', url=UPDATE_CHANNEL))
    markup.add(types.InlineKeyboardButton('🔙 Back', callback_data='back_to_main'))
    bot.reply_to(message, text, reply_markup=markup, parse_mode='Markdown')

def _logic_get_premium(message):
    text = (
        "⭐ **Get Premium**\n\n"
        "Upgrade to Premium for more file slots and faster support!\n\n"
        "🔹 Free: 2 files\n"
        "🔸 Premium: 350 files\n\n"
        f"Contact {YOUR_USERNAME} to purchase a subscription."
    )
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton('𝐂ᴏɴᴛᴀᴄᴛ 𝐎ᴡɴᴇʀ 📞', url=f'https://t.me/{YOUR_USERNAME.replace("@","")}'))
    markup.add(types.InlineKeyboardButton('🔙 Back', callback_data='back_to_main'))
    bot.reply_to(message, text, reply_markup=markup, parse_mode='Markdown')

# --- AI Settings (Owner only) ---
def _logic_ai_settings(message):
    global OPENROUTER_API_KEY, AI_SCAN_ENABLED
    if message.from_user.id != OWNER_ID:
        bot.reply_to(message, "⚠️ Owner only."); return
    status = "✅ Enabled" if AI_SCAN_ENABLED else "❌ Disabled (no API key set)"
    text = (
        f"⚙️ **AI Security Settings**\n\n"
        f"🤖 AI Scan: {status}\n"
        f"🔑 OpenRouter Key: {'Set ✅' if OPENROUTER_API_KEY else 'Not set ❌'}\n"
        f"🧠 Model: `deepseek/deepseek-v4-flash`\n\n"
        "AI scanning uses OpenRouter to detect malicious code:\n"
        "• RDP backdoors & exploits\n"
        "• Password modification attacks\n"
        "• Privilege escalation code\n"
        "• Keyloggers, ransomware, botnets\n"
        "• General malware patterns\n\n"
        "Use /setapikey to set your OpenRouter API key."
    )
    markup = types.InlineKeyboardMarkup(row_width=2)
    if OPENROUTER_API_KEY:
        markup.add(types.InlineKeyboardButton('🔴 Disable AI Scan', callback_data='disable_ai_scan'))
    else:
        markup.add(types.InlineKeyboardButton('🔑 Set OpenRouter Key', callback_data='set_openai_key_init'))
    markup.add(types.InlineKeyboardButton('🔙 Back to Owner Panel', callback_data='owner_panel'))
    bot.reply_to(message, text, reply_markup=markup, parse_mode='Markdown')

# --- Pending Files View (Admin/Owner) ---
def _logic_pending_files(message):
    if message.from_user.id not in admin_ids:
        bot.reply_to(message, "⚠️ Admin permissions required."); return
    if not pending_files:
        bot.reply_to(message, "📋 No pending file approvals."); return
    markup = types.InlineKeyboardMarkup(row_width=2)
    lines = []
    for req_id, fdata in list(pending_files.items()):
        lines.append(
            f"• `{fdata['file_name']}` — User `{fdata['user_id']}`"
        )
        markup.row(
            types.InlineKeyboardButton(f"✅ {fdata['file_name'][:15]}", callback_data=f"approve_{req_id}"),
            types.InlineKeyboardButton(f"❌ Reject", callback_data=f"reject_{req_id}")
        )
    markup.add(types.InlineKeyboardButton('🔙 Back', callback_data='back_to_main'))
    text = f"📋 **Pending File Approvals ({len(pending_files)}):**\n\n" + "\n".join(lines)
    bot.reply_to(message, text, reply_markup=markup, parse_mode='Markdown')

# --- Search User (Admin/Owner) ---
def _logic_search_user_init(message):
    if message.from_user.id not in admin_ids:
        bot.reply_to(message, "⚠️ Admin permissions required."); return
    msg = bot.reply_to(message, "🔍 Enter User ID or @username to search:\n/cancel to abort.")
    bot.register_next_step_handler(msg, _process_search_user)

def _process_search_user(message):
    if message.from_user.id not in admin_ids: return
    if message.text.lower() == '/cancel':
        bot.reply_to(message, "❌ Cancelled."); return
    query = message.text.strip()
    results = []
    try:
        # Try numeric ID first
        target_id = int(query)
        if target_id in active_users:
            results.append(target_id)
    except ValueError:
        # Try username search (we only have IDs, so this is limited)
        pass
    if results:
        for uid in results:
            status = "🤍 Owner" if uid == OWNER_ID else ("🌙 Admin" if uid in admin_ids else "🆓 User")
            markup = types.InlineKeyboardMarkup(row_width=2)
            markup.row(
                types.InlineKeyboardButton('🚫 Ban', callback_data=f'quick_ban_{uid}'),
                types.InlineKeyboardButton('✅ Unban', callback_data=f'quick_unban_{uid}')
            )
            markup.row(
                types.InlineKeyboardButton('🔇 Restrict', callback_data=f'quick_restrict_{uid}'),
                types.InlineKeyboardButton('🔊 Unrestrict', callback_data=f'quick_unrestrict_{uid}')
            )
            bot.reply_to(message,
                f"🔍 **User Found:**\n`{uid}` — {status}\n"
                f"🚫 Banned: {'Yes' if uid in banned_users else 'No'}\n"
                f"🔇 Restricted: {'Yes' if uid in restricted_users else 'No'}",
                reply_markup=markup, parse_mode='Markdown')
    else:
        bot.reply_to(message, f"🔍 No user found for: `{query}`", parse_mode='Markdown')

# --- All Hosted Bots (Owner) ---
def _logic_all_hosted_bots(message):
    if message.from_user.id != OWNER_ID:
        bot.reply_to(message, "⚠️ Owner only."); return
    if not hosted_bots:
        bot.reply_to(message, "🤖 No hosted bots yet."); return
    lines = []
    for token, info in hosted_bots.items():
        lines.append(f"• @{info.get('bot_username','?')} — Host: `{info['host_user_id']}` — Chat: `{info['chat_id']}`")
    text = f"🤖 **All Hosted Bots ({len(hosted_bots)}):**\n\n" + "\n".join(lines[:30])
    if len(hosted_bots) > 30: text += f"\n... and {len(hosted_bots)-30} more"
    bot.reply_to(message, text, parse_mode='Markdown')

# --- Bot Hosting Flow ---
def _logic_host_bot_init(message):
    """Start the bot hosting flow: ask for chat ID first."""
    user_id = message.from_user.id
    if user_id in banned_users and user_id != OWNER_ID:
        bot.reply_to(message, "🚫 You are banned."); return
    if user_id in restricted_users and user_id not in admin_ids:
        bot.reply_to(message, "🔇 You are restricted."); return
    msg = bot.reply_to(
        message,
        "🤖 **Host Your Bot**\n\n"
        "Step 1 of 2: Enter your **Chat ID** (the Telegram chat where your bot should be active).\n\n"
        "💡 You can get your chat ID by forwarding a message to @userinfobot\n\n"
        "/cancel to abort.",
        parse_mode='Markdown'
    )
    bot.register_next_step_handler(msg, _process_host_bot_chat_id)

def _process_host_bot_chat_id(message):
    user_id = message.from_user.id
    if message.text.lower() == '/cancel':
        bot.reply_to(message, "❌ Hosting cancelled."); return
    try:
        chat_id = int(message.text.strip())
    except ValueError:
        bot.reply_to(message, "⚠️ Invalid Chat ID. Enter a numeric ID.")
        msg = bot.send_message(message.chat.id, "Enter your Chat ID (numeric):\n/cancel to abort.")
        bot.register_next_step_handler(msg, _process_host_bot_chat_id)
        return
    msg = bot.reply_to(
        message,
        f"✅ Chat ID saved: `{chat_id}`\n\n"
        "Step 2 of 2: Enter your **Bot Token** (get it from @BotFather).\n\n"
        "⚠️ Your bot's bio and description will be set to match our bot.\n\n"
        "/cancel to abort.",
        parse_mode='Markdown'
    )
    bot.register_next_step_handler(msg, lambda m: _process_host_bot_token(m, chat_id))

def _process_host_bot_token(message, chat_id):
    user_id = message.from_user.id
    if message.text.lower() == '/cancel':
        bot.reply_to(message, "❌ Hosting cancelled."); return

    token = message.text.strip()
    # Basic token format check
    if ':' not in token or len(token) < 30:
        bot.reply_to(message, "⚠️ Invalid token format. Bot tokens look like: `123456:ABC-DEF...`", parse_mode='Markdown')
        msg = bot.send_message(message.chat.id, "Enter your Bot Token:\n/cancel to abort.")
        bot.register_next_step_handler(msg, lambda m: _process_host_bot_token(m, chat_id))
        return

    # Check if token already hosted
    if token in hosted_bots:
        bot.reply_to(message, "⚠️ This bot token is already being hosted."); return

    # Validate token with Telegram
    wait_msg = bot.reply_to(message, "⏳ Validating bot token...")
    bot_info = validate_bot_token(token)
    if not bot_info:
        bot.edit_message_text("❌ Invalid bot token! Make sure you copy the full token from @BotFather.",
                              message.chat.id, wait_msg.message_id)
        return

    bot_username = bot_info.get('username', 'unknown')
    bot_first_name = bot_info.get('first_name', 'Bot')
    bot.edit_message_text(f"✅ Bot validated: **@{bot_username}**\n⏳ Setting up profile...",
                          message.chat.id, wait_msg.message_id, parse_mode='Markdown')

    # Set bio/description to match our bot branding
    main_description = (
        f"🤖 Powered by {YOUR_USERNAME} Bot Hosting Service\n"
        f"📢 Updates: {UPDATE_CHANNEL}\n"
        f"Host your scripts & bots easily!"
    )
    main_short_desc = f"Powered by {YOUR_USERNAME} | Script & Bot Hosting"
    set_bot_profile_via_token(token, main_description, main_short_desc)

    # Send approval request to owner
    request_data = {
        'user_id': user_id,
        'chat_id': chat_id,
        'token': token,
        'bot_username': bot_username,
    }
    request_key = f"hostbot_{user_id}_{int(time.time())}"

    markup = InlineKeyboardMarkup()
    markup.row(
        InlineKeyboardButton("✅ Approve Hosting", callback_data=f"hostapprove_{request_key}"),
        InlineKeyboardButton("❌ Reject", callback_data=f"hostreject_{request_key}")
    )

    # Store temporarily in pending_files dict (reuse mechanism, different prefix)
    pending_files[request_key] = request_data

    try:
        bot.send_message(
            OWNER_ID,
            f"🤖 **New Bot Hosting Request**\n\n"
            f"👤 User: {message.from_user.first_name}\n"
            f"🆔 User ID: `{user_id}`\n"
            f"🤖 Bot: @{bot_username}\n"
            f"💬 Chat ID: `{chat_id}`",
            reply_markup=markup, parse_mode='Markdown'
        )
    except Exception as e:
        logger.error(f"Failed to notify owner about hosting request: {e}")

    bot.send_message(message.chat.id,
        f"✅ Bot **@{bot_username}** validated!\n\n"
        "⏳ Your hosting request has been sent to the owner for approval.\n"
        "You'll be notified once it's reviewed.",
        parse_mode='Markdown')

def _logic_my_hosted_bots(message):
    """Show user's hosted bots."""
    user_id = message.from_user.id
    user_bots = [(token, info) for token, info in hosted_bots.items()
                 if info['host_user_id'] == user_id]
    if not user_bots:
        bot.reply_to(message, "🤖 You have no hosted bots yet.\nUse '𝐇ᴏsᴛ ᴀ 𝐁ᴏᴛ 🤖' to add one!"); return
    markup = types.InlineKeyboardMarkup(row_width=1)
    lines = []
    for token, info in user_bots:
        lines.append(f"• @{info.get('bot_username','?')} (Chat: `{info['chat_id']}`)")
        markup.add(types.InlineKeyboardButton(
            f"🗑️ Remove @{info.get('bot_username','?')}",
            callback_data=f"remove_hosted_{token[:20]}"
        ))
    markup.add(types.InlineKeyboardButton('🔙 Back', callback_data='back_to_main'))
    text = f"🤖 **Your Hosted Bots ({len(user_bots)}):**\n\n" + "\n".join(lines)
    bot.reply_to(message, text, reply_markup=markup, parse_mode='Markdown')

def _logic_promote_user_cmd(message):
    """Quick promote user from command: /promote <id>"""
    if message.from_user.id != OWNER_ID:
        bot.reply_to(message, "⚠️ Owner only."); return
    parts = message.text.strip().split()
    if len(parts) < 2:
        bot.reply_to(message, "Usage: /promote <user_id>"); return
    try:
        target_id = int(parts[1])
        if target_id in admin_ids:
            bot.reply_to(message, f"⚠️ User `{target_id}` is already admin.", parse_mode='Markdown'); return
        add_admin_db(target_id)
        bot.reply_to(message, f"✅ User `{target_id}` promoted to admin.", parse_mode='Markdown')
        try: bot.send_message(target_id, "🎉 You have been promoted to Admin!")
        except Exception: pass
    except ValueError:
        bot.reply_to(message, "⚠️ Invalid user ID.")

def _logic_demote_user_cmd(message):
    """Quick demote user from command: /demote <id>"""
    if message.from_user.id != OWNER_ID:
        bot.reply_to(message, "⚠️ Owner only."); return
    parts = message.text.strip().split()
    if len(parts) < 2:
        bot.reply_to(message, "Usage: /demote <user_id>"); return
    try:
        target_id = int(parts[1])
        if target_id == OWNER_ID:
            bot.reply_to(message, "⚠️ Cannot demote the owner."); return
        if remove_admin_db(target_id):
            bot.reply_to(message, f"✅ User `{target_id}` demoted from admin.", parse_mode='Markdown')
            try: bot.send_message(target_id, "ℹ️ You have been demoted from Admin.")
            except Exception: pass
        else:
            bot.reply_to(message, f"⚠️ User `{target_id}` is not an admin.", parse_mode='Markdown')
    except ValueError:
        bot.reply_to(message, "⚠️ Invalid user ID.")

def _logic_stop_all_cmd(message):
    """Stop all running scripts via /stopall"""
    _logic_stop_all_scripts(message)

def _logic_ban_cmd(message):
    """Handle /ban <id> [reason]"""
    if message.from_user.id not in admin_ids:
        bot.reply_to(message, "⚠️ Admin permissions required."); return
    parts = message.text.strip().split(None, 2)
    if len(parts) < 2:
        bot.reply_to(message, "Usage: /ban <user_id> [reason]"); return
    try:
        target_id = int(parts[1])
        reason = parts[2] if len(parts) > 2 else "Banned by admin"
        if target_id == OWNER_ID:
            bot.reply_to(message, "⚠️ Cannot ban the owner!"); return
        if ban_user_db(target_id, reason, message.from_user.id):
            bot.reply_to(message, f"🚫 User `{target_id}` banned.\nReason: {reason}", parse_mode='Markdown')
            try: bot.send_message(target_id, f"🚫 You have been banned.\nReason: {reason}")
            except Exception: pass
        else:
            bot.reply_to(message, "❌ Failed to ban user.")
    except ValueError:
        bot.reply_to(message, "⚠️ Invalid user ID.")

def _logic_unban_cmd(message):
    """Handle /unban <id>"""
    if message.from_user.id not in admin_ids:
        bot.reply_to(message, "⚠️ Admin permissions required."); return
    parts = message.text.strip().split()
    if len(parts) < 2:
        bot.reply_to(message, "Usage: /unban <user_id>"); return
    try:
        target_id = int(parts[1])
        if unban_user_db(target_id):
            bot.reply_to(message, f"✅ User `{target_id}` unbanned.", parse_mode='Markdown')
            try: bot.send_message(target_id, "✅ You have been unbanned!")
            except Exception: pass
        else:
            bot.reply_to(message, f"⚠️ User `{target_id}` was not banned.", parse_mode='Markdown')
    except ValueError:
        bot.reply_to(message, "⚠️ Invalid user ID.")

def _logic_restrict_cmd(message):
    """Handle /restrict <id> [reason]"""
    if message.from_user.id not in admin_ids:
        bot.reply_to(message, "⚠️ Admin permissions required."); return
    parts = message.text.strip().split(None, 2)
    if len(parts) < 2:
        bot.reply_to(message, "Usage: /restrict <user_id> [reason]"); return
    try:
        target_id = int(parts[1])
        reason = parts[2] if len(parts) > 2 else "Restricted by admin"
        if target_id == OWNER_ID:
            bot.reply_to(message, "⚠️ Cannot restrict the owner!"); return
        if restrict_user_db(target_id, reason, message.from_user.id):
            bot.reply_to(message, f"🔇 User `{target_id}` restricted.\nReason: {reason}", parse_mode='Markdown')
            try: bot.send_message(target_id, f"🔇 You have been restricted from uploading.\nReason: {reason}")
            except Exception: pass
        else:
            bot.reply_to(message, "❌ Failed to restrict user.")
    except ValueError:
        bot.reply_to(message, "⚠️ Invalid user ID.")

def _logic_unrestrict_cmd(message):
    """Handle /unrestrict <id>"""
    if message.from_user.id not in admin_ids:
        bot.reply_to(message, "⚠️ Admin permissions required."); return
    parts = message.text.strip().split()
    if len(parts) < 2:
        bot.reply_to(message, "Usage: /unrestrict <user_id>"); return
    try:
        target_id = int(parts[1])
        if unrestrict_user_db(target_id):
            bot.reply_to(message, f"🔊 User `{target_id}` unrestricted.", parse_mode='Markdown')
            try: bot.send_message(target_id, "🔊 Your upload restriction has been lifted!")
            except Exception: pass
        else:
            bot.reply_to(message, f"⚠️ User `{target_id}` was not restricted.", parse_mode='Markdown')
    except ValueError:
        bot.reply_to(message, "⚠️ Invalid user ID.")

def _logic_userinfo_cmd(message):
    """Handle /userinfo <id>"""
    if message.from_user.id not in admin_ids:
        bot.reply_to(message, "⚠️ Admin permissions required."); return
    parts = message.text.strip().split()
    if len(parts) < 2:
        bot.reply_to(message, "Usage: /userinfo <user_id>"); return
    # Fake a message.text for the next step handler by calling directly
    class FakeMsg:
        def __init__(self, uid, chat_id, from_user_id, from_user_first_name):
            self.text = str(uid)
            self.chat = type('C', (), {'id': chat_id})()
            self.from_user = type('U', (), {'id': from_user_id, 'first_name': from_user_first_name})()
    fake = FakeMsg(parts[1], message.chat.id, message.from_user.id, message.from_user.first_name)
    _process_user_info(fake)

def _logic_sysinfo_cmd(message):
    """Handle /sysinfo"""
    _logic_system_info(message)

def _logic_allusers_cmd(message):
    """Handle /allusers"""
    _logic_list_all_users(message)

def _logic_maintenance_cmd(message):
    """Handle /maintenance"""
    _logic_toggle_maintenance(message)

def _logic_msg_cmd(message):
    """Handle /msg <id> <text>"""
    if message.from_user.id not in admin_ids:
        bot.reply_to(message, "⚠️ Admin permissions required."); return
    parts = message.text.strip().split(None, 2)
    if len(parts) < 3:
        bot.reply_to(message, "Usage: /msg <user_id> <message>"); return
    try:
        target_id = int(parts[1])
        text = parts[2]
        bot.send_message(target_id, f"📨 **Message from Admin:**\n\n{text}", parse_mode='Markdown')
        bot.reply_to(message, f"✅ Message sent to `{target_id}`.", parse_mode='Markdown')
    except ValueError:
        bot.reply_to(message, "⚠️ Invalid user ID.")
    except Exception as e:
        bot.reply_to(message, f"❌ Failed: {e}")

def _logic_clearfiles_cmd(message):
    """Handle /clearfiles <id>"""
    if message.from_user.id != OWNER_ID:
        bot.reply_to(message, "⚠️ Owner only."); return
    parts = message.text.strip().split()
    if len(parts) < 2:
        bot.reply_to(message, "Usage: /clearfiles <user_id>"); return
    class FakeMsg:
        def __init__(self, uid, chat_id, from_user_id):
            self.text = str(uid)
            self.chat = type('C', (), {'id': chat_id})()
            self.from_user = type('U', (), {'id': from_user_id})()
    fake = FakeMsg(parts[1], message.chat.id, message.from_user.id)
    _process_clear_user_files(fake)

def _logic_setlimit_cmd(message):
    """Handle /setlimit <id> <n>"""
    if message.from_user.id != OWNER_ID:
        bot.reply_to(message, "⚠️ Owner only."); return
    parts = message.text.strip().split()
    if len(parts) < 3:
        bot.reply_to(message, "Usage: /setlimit <user_id> <limit>"); return
    class FakeMsg:
        def __init__(self, text, chat_id, from_user_id):
            self.text = text
            self.chat = type('C', (), {'id': chat_id})()
            self.from_user = type('U', (), {'id': from_user_id})()
    fake = FakeMsg(f"{parts[1]} {parts[2]}", message.chat.id, message.from_user.id)
    _process_set_limit(fake)

# --- Command Handlers & Text Handlers for ReplyKeyboard ---
@bot.message_handler(commands=['start', 'help'])
def command_send_welcome(message): _logic_send_welcome(message)

@bot.message_handler(commands=['status'])
def command_show_status(message): _logic_statistics(message)

BUTTON_TEXT_TO_LOGIC = {
    # User buttons
    "𝐔ᴘᴅᴀᴛᴇs 𝐂ʜᴀɴɴᴇʟ 🫶🏻😮‍💨": _logic_updates_channel,
    "𝐔ᴘʟᴏᴀᴅ 𝐅ɪʟᴇ 🗂": _logic_upload_file,
    "𝐂ʜᴇᴄᴋ 𝐅ɪʟᴇ 📁": _logic_check_files,
    "𝐁ᴏᴛ 𝐒ᴘᴇᴇᴅ ⚡": _logic_bot_speed,
    "𝐒ᴇɴᴅ 𝐂ᴏᴍᴍᴀɴᴅ 📥": _logic_send_command,
    "𝐂ᴏɴᴛᴀᴄᴛ 𝐎ᴡɴᴇʀ 📞": _logic_contact_owner,
    "𝐒ᴛᴀᴛɪsᴛɪᴄs 📊": _logic_statistics,
    "𝐌ʏ 𝐈ɴꜰᴏ 🆔": _logic_my_info,
    "𝐇ᴇʟᴘ 🆘": _logic_help,
    # Admin buttons
    "𝐒ᴜʙsᴄʀɪᴘᴛɪᴏɴs 💳": _logic_subscriptions_panel,
    "𝐁ʀᴏᴀᴅᴄᴀsᴛ 📢": _logic_broadcast_init,
    "𝐋ᴏᴄᴋ 𝐁ᴏᴛ 🔒": _logic_toggle_lock_bot,
    "𝐑ᴜɴɴɪɴɢ 𝐀ʟʟ 𝐂ᴏᴅᴇ 🟢": _logic_run_all_scripts,
    "𝐀ᴅᴍɪɴ 𝐏ᴀɴᴇʟ 👑": _logic_admin_panel,
    "𝐁ᴀɴ 𝐔sᴇʀ 🚫": _logic_ban_user_init,
    "𝐔ɴʙᴀɴ 𝐔sᴇʀ ✅": _logic_unban_user_init,
    "𝐑ᴇsᴛʀɪᴄᴛ 𝐔sᴇʀ 🔇": _logic_restrict_user_init,
    "𝐔ɴʀᴇsᴛʀɪᴄᴛ 𝐔sᴇʀ 🔊": _logic_unrestrict_user_init,
    # Owner buttons
    "𝐔sᴇʀ 𝐈ɴꜰᴏ 👁": _logic_user_info_init,
    "𝐀ʟʟ 𝐔sᴇʀs 📋": _logic_list_all_users,
    "𝐒ᴛᴏᴘ 𝐀ʟʟ 𝐒ᴄʀɪᴘᴛs 🛑": _logic_stop_all_scripts,
    "𝐒ʏsᴛᴇᴍ 𝐈ɴꜰᴏ 💻": _logic_system_info,
    "𝐌ᴀɪɴᴛᴇɴᴀɴᴄᴇ 𝐌ᴏᴅᴇ 🏗": _logic_toggle_maintenance,
    "𝐎ᴡɴᴇʀ 𝐏ᴀɴᴇʟ 🔧": _logic_owner_panel,
    # New buttons — all levels
    "𝐇ᴏsᴛ ᴀ 𝐁ᴏᴛ 🤖": _logic_host_bot_init,
    "𝐌ʏ 𝐇ᴏsᴛᴇᴅ 𝐁ᴏᴛs 🤖": _logic_my_hosted_bots,
    "𝐀ʙᴏᴜᴛ 𝐁ᴏᴛ 🌐": _logic_about_bot,
    "𝐆ᴇᴛ 𝐏ʀᴇᴍɪᴜᴍ ⭐": _logic_get_premium,
    # Admin/Owner new buttons
    "𝐏ᴇɴᴅɪɴɢ 𝐅ɪʟᴇs 📋": _logic_pending_files,
    "𝐒ᴇᴀʀᴄʜ 𝐔sᴇʀ 🔍": _logic_search_user_init,
    "𝐀ʟʟ 𝐇ᴏsᴛᴇᴅ 𝐁ᴏᴛs 🤖": _logic_all_hosted_bots,
    "𝐀𝐈 𝐒ᴇᴛᴛɪɴɢs ⚙️": _logic_ai_settings,
}

@bot.message_handler(func=lambda message: message.text in BUTTON_TEXT_TO_LOGIC)
def handle_button_text(message):
    logic_func = BUTTON_TEXT_TO_LOGIC.get(message.text)
    if logic_func: logic_func(message)
    else: logger.warning(f"Button text '{message.text}' matched but no logic func.")

@bot.message_handler(commands=['updateschannel'])
def command_updates_channel(message): _logic_updates_channel(message)
@bot.message_handler(commands=['uploadfile'])
def command_upload_file(message): _logic_upload_file(message)
@bot.message_handler(commands=['checkfiles'])
def command_check_files(message): _logic_check_files(message)
@bot.message_handler(commands=['botspeed'])
def command_bot_speed(message): _logic_bot_speed(message)
@bot.message_handler(commands=['sendcommand'])  # Added Send Command
def command_send_command(message): _logic_send_command(message)
@bot.message_handler(commands=['contactowner'])
def command_contact_owner(message): _logic_contact_owner(message)
@bot.message_handler(commands=['subscriptions'])
def command_subscriptions(message): _logic_subscriptions_panel(message)
@bot.message_handler(commands=['statistics'])
def command_statistics(message): _logic_statistics(message)
@bot.message_handler(commands=['broadcast'])
def command_broadcast(message): _logic_broadcast_init(message)
@bot.message_handler(commands=['lockbot']) 
def command_lock_bot(message): _logic_toggle_lock_bot(message)
@bot.message_handler(commands=['adminpanel'])
def command_admin_panel(message): _logic_admin_panel(message)
@bot.message_handler(commands=['runningallcode'])
def command_run_all_code(message): _logic_run_all_scripts(message)

@bot.message_handler(commands=['ping'])
def ping(message):
    start_ping_time = time.time()
    msg = bot.reply_to(message, "Pong!")
    latency = round((time.time() - start_ping_time) * 1000, 2)
    bot.edit_message_text(f"Pong! Latency: {latency} ms", message.chat.id, msg.message_id)

# --- New command handlers ---
@bot.message_handler(commands=['myid'])
def command_my_id(message): _logic_my_id(message)

@bot.message_handler(commands=['myinfo'])
def command_my_info(message): _logic_my_info(message)

@bot.message_handler(commands=['online'])
def command_online(message): _logic_online(message)

@bot.message_handler(commands=['ban'])
def command_ban(message): _logic_ban_cmd(message)

@bot.message_handler(commands=['unban'])
def command_unban(message): _logic_unban_cmd(message)

@bot.message_handler(commands=['restrict'])
def command_restrict(message): _logic_restrict_cmd(message)

@bot.message_handler(commands=['unrestrict'])
def command_unrestrict(message): _logic_unrestrict_cmd(message)

@bot.message_handler(commands=['banlist'])
def command_ban_list(message): _logic_ban_list(message)

@bot.message_handler(commands=['restrictlist'])
def command_restrict_list(message): _logic_restrict_list(message)

@bot.message_handler(commands=['panel'])
def command_panel(message): _logic_owner_panel(message)

@bot.message_handler(commands=['userinfo'])
def command_user_info(message): _logic_userinfo_cmd(message)

@bot.message_handler(commands=['allusers'])
def command_all_users(message): _logic_allusers_cmd(message)

@bot.message_handler(commands=['stopall'])
def command_stop_all(message): _logic_stop_all_cmd(message)

@bot.message_handler(commands=['sysinfo'])
def command_sys_info(message): _logic_sysinfo_cmd(message)

@bot.message_handler(commands=['maintenance'])
def command_maintenance(message): _logic_maintenance_cmd(message)

@bot.message_handler(commands=['msg'])
def command_msg_user(message): _logic_msg_cmd(message)

@bot.message_handler(commands=['clearfiles'])
def command_clear_files(message): _logic_clearfiles_cmd(message)

@bot.message_handler(commands=['setlimit'])
def command_set_limit(message): _logic_setlimit_cmd(message)

@bot.message_handler(commands=['promote'])
def command_promote(message): _logic_promote_user_cmd(message)

@bot.message_handler(commands=['demote'])
def command_demote(message): _logic_demote_user_cmd(message)

@bot.message_handler(commands=['setapikey'])
def command_set_api_key(message):
    """Owner-only: Set the OpenRouter API key for AI malware scanning."""
    if message.from_user.id != OWNER_ID:
        bot.reply_to(message, "⚠️ Owner only.")
        return
    parts = message.text.strip().split(None, 1)
    if len(parts) < 2:
        # Interactive mode: ask for key
        msg = bot.reply_to(message, "🔑 Enter your OpenRouter API key:\n(Get one at openrouter.ai/keys)\n/cancel to abort.")
        bot.register_next_step_handler(msg, _process_set_openai_key)
    else:
        # Inline mode: /setapikey sk-or-xxxxx
        class FakeMsg:
            def __init__(self, text, chat_id, uid):
                self.text = text
                self.chat = type('C', (), {'id': chat_id})()
                self.from_user = type('U', (), {'id': uid})()
                self.message_id = message.message_id
        fake = FakeMsg(parts[1], message.chat.id, message.from_user.id)
        # Delete original message to protect key
        try:
            bot.delete_message(message.chat.id, message.message_id)
        except Exception:
            pass
        _process_set_openai_key(fake)

@bot.message_handler(commands=['hostbot'])
def command_host_bot(message): _logic_host_bot_init(message)

@bot.message_handler(commands=['myhostedbots'])
def command_my_hosted_bots(message): _logic_my_hosted_bots(message)

@bot.message_handler(commands=['allhostedbots'])
def command_all_hosted_bots(message): _logic_all_hosted_bots(message)

@bot.message_handler(commands=['aisettings'])
def command_ai_settings(message): _logic_ai_settings(message)

@bot.message_handler(commands=['pendingfiles'])
def command_pending_files(message): _logic_pending_files(message)

@bot.message_handler(commands=['searchuser'])
def command_search_user(message): _logic_search_user_init(message)

# --- Document (File) Handler with Malware Detection ---
@bot.message_handler(content_types=['document'])
def handle_file_upload_doc(message):
    user_id = message.from_user.id
    chat_id = message.chat.id
    doc = message.document

    logger.info(f"Doc from {user_id}: {doc.file_name} ({doc.mime_type}), Size: {doc.file_size}")

    # Ban check
    if user_id in banned_users and user_id != OWNER_ID:
        reason = ban_reasons.get(user_id, "No reason provided")
        bot.reply_to(message, f"🚫 You are banned from using this bot.\nReason: {reason}")
        return

    # Restriction check (restricted users cannot upload)
    if user_id in restricted_users and user_id not in admin_ids:
        reason = restrict_reasons.get(user_id, "No reason provided")
        bot.reply_to(message, f"🔇 You are restricted and cannot upload files.\nReason: {reason}")
        return

    if maintenance_mode and user_id not in admin_ids:
        bot.reply_to(message, "🏗 Bot is under maintenance. Please try again later.")
        return

    if bot_locked and user_id not in admin_ids:
        bot.reply_to(message, "⚠️ Bot locked, cannot accept files.")
        return

    file_limit = get_user_file_limit(user_id)
    current_files = get_user_file_count(user_id)

    if current_files >= file_limit:
        limit_str = str(file_limit) if file_limit != float('inf') else "Unlimited"
        bot.reply_to(
            message,
            f"⚠️ File limit ({current_files}/{limit_str}) reached. Delete files via /checkfiles."
        )
        return

    file_name = doc.file_name

    if not file_name:
        bot.reply_to(message, "⚠️ No file name. Ensure file has a name.")
        return

    file_ext = os.path.splitext(file_name)[1].lower()

    if file_ext not in ['.py', '.js', '.zip']:
        bot.reply_to(
            message,
            "⚠️ Unsupported type! Only `.py`, `.js`, `.zip` allowed."
        )
        return

    max_file_size = 20 * 1024 * 1024

    if doc.file_size > max_file_size:
        bot.reply_to(
            message,
            f"⚠️ File too large (Max: {max_file_size // 1024 // 1024} MB)."
        )
        return

    try:

        download_wait_msg = bot.reply_to(
            message,
            f"⏳ Downloading `{file_name}`..."
        )

        file_info_tg_doc = bot.get_file(doc.file_id)
        downloaded_file_content = bot.download_file(
            file_info_tg_doc.file_path
        )

        # Malware Scan
        if user_id != OWNER_ID:
            is_safe, reason = scan_file_for_malware(
                downloaded_file_content,
                file_name,
                user_id
            )

            if not is_safe:
                bot.edit_message_text(
                    f"🚨 Security Alert: {reason}",
                    chat_id,
                    download_wait_msg.message_id
                )
                return

        # OWNER uploads = direct processing
        if user_id == OWNER_ID:

            bot.edit_message_text(
                f"✅ Downloaded `{file_name}`. Processing...",
                chat_id,
                download_wait_msg.message_id
            )

            user_folder = get_user_folder(user_id)

            if file_ext == '.zip':
                handle_zip_file(
                    downloaded_file_content,
                    file_name,
                    message
                )

            else:
                file_path = os.path.join(
                    user_folder,
                    file_name
                )

                with open(file_path, "wb") as f:
                    f.write(downloaded_file_content)

                if file_ext == ".js":
                    handle_js_file(
                        file_path,
                        user_id,
                        user_folder,
                        file_name,
                        message
                    )

                elif file_ext == ".py":
                    handle_py_file(
                        file_path,
                        user_id,
                        user_folder,
                        file_name,
                        message
                    )

            return

        # ========= APPROVAL SYSTEM =========

        request_id = f"{user_id}_{int(time.time())}"

        pending_files[request_id] = {
            "user_id": user_id,
            "chat_id": chat_id,
            "file_name": file_name,
            "file_ext": file_ext,
            "content": downloaded_file_content
        }

        markup = InlineKeyboardMarkup()

        markup.row(
            InlineKeyboardButton(
                "✅ Approve",
                callback_data=f"approve_{request_id}"
            ),
            InlineKeyboardButton(
                "❌ Reject",
                callback_data=f"reject_{request_id}"
            )
        )

        try:
            bot.forward_message(
                OWNER_ID,
                chat_id,
                message.message_id
            )
        except:
            pass

        bot.send_message(
            OWNER_ID,
            f"📥 New Upload Request\n\n"
            f"👤 User: {message.from_user.first_name}\n"
            f"🆔 User ID: {user_id}\n"
            f"📄 File: {file_name}",
            reply_markup=markup
        )

        bot.edit_message_text(
            "⏳ File sent for admin approval.",
            chat_id,
            download_wait_msg.message_id
        )

    except telebot.apihelper.ApiTelegramException as e:

        logger.error(
            f"Telegram API Error handling file for {user_id}: {e}",
            exc_info=True
        )

        if "file is too big" in str(e).lower():

            bot.reply_to(
                message,
                "❌ Telegram API Error: File too large to download (~20MB limit)."
            )

        else:

            bot.reply_to(
                message,
                f"❌ Telegram API Error: {str(e)}. Try later."
            )

    except Exception as e:

        logger.error(
            f"❌ General error handling file for {user_id}: {e}",
            exc_info=True
        )

        bot.reply_to(
            message,
            f"❌ Unexpected error: {str(e)}"
        )

# --- Callback Query Handlers (for Inline Buttons) ---
@bot.callback_query_handler(func=lambda call: call.data == "force_join_check")
def force_join_recheck(call):
    user_id = call.from_user.id

    if is_user_joined_all(user_id):
        bot.answer_callback_query(call.id, "✅ All channels verified!")
        _logic_send_welcome(call.message)
    else:
        bot.answer_callback_query(
            call.id,
            "❌ Pehle GC join karo",
            show_alert=True
        )


@bot.callback_query_handler(func=lambda call: True)
def handle_callbacks(call):
    user_id = call.from_user.id
    data = call.data

    logger.info(
        f"Callback: User={user_id}, Data='{data}'"
    )

    if (
        bot_locked
        and user_id not in admin_ids
        and data not in ['back_to_main', 'speed', 'stats']
    ):
        bot.answer_callback_query(
            call.id,
            "⚠️ Bot locked by admin.",
            show_alert=True
        )
        return

    try:

        # =========================
        # FILE APPROVAL SYSTEM
        # =========================
        if data.startswith("approve_") or data.startswith("reject_"):
            handle_file_approval(call)

        elif data == 'upload':
            upload_callback(call)

        elif data == 'check_files':
            check_files_callback(call)

        elif data.startswith('file_'):
            file_control_callback(call)

        elif data.startswith('start_'):
            start_bot_callback(call)

        elif data.startswith('stop_'):
            stop_bot_callback(call)

        elif data.startswith('restart_'):
            restart_bot_callback(call)

        elif data.startswith('delete_'):
            delete_bot_callback(call)

        elif data.startswith('logs_'):
            logs_bot_callback(call)

        elif data == 'speed':
            speed_callback(call)

        elif data == 'back_to_main':
            back_to_main_callback(call)

        elif data.startswith('confirm_broadcast_'):
            handle_confirm_broadcast(call)

        elif data == 'cancel_broadcast':
            handle_cancel_broadcast(call)

        # Send Command
        elif data == 'send_command':
            send_command_callback(call)

        elif data == 'send_to_process':
            send_to_process_callback(call)

        elif data.startswith('sendcmd_select_'):
            sendcmd_select_callback(call)

        elif data == 'view_all_logs':
            view_all_logs_callback(call)

        elif data.startswith('viewlog_'):
            viewlog_callback(call)

        # Admin
        elif data == 'subscription':
            admin_required_callback(
                call,
                subscription_management_callback
            )

        elif data == 'stats':
            stats_callback(call)

        elif data == 'lock_bot':
            admin_required_callback(
                call,
                lock_bot_callback
            )

        elif data == 'unlock_bot':
            admin_required_callback(
                call,
                unlock_bot_callback
            )

        elif data == 'run_all_scripts':
            admin_required_callback(
                call,
                run_all_scripts_callback
            )

        elif data == 'broadcast':
            admin_required_callback(
                call,
                broadcast_init_callback
            )

        elif data == 'admin_panel':
            admin_required_callback(
                call,
                admin_panel_callback
            )

        elif data == 'add_admin':
            owner_required_callback(
                call,
                add_admin_init_callback
            )

        elif data == 'remove_admin':
            owner_required_callback(
                call,
                remove_admin_init_callback
            )

        elif data == 'list_admins':
            admin_required_callback(
                call,
                list_admins_callback
            )

        elif data == 'add_subscription':
            admin_required_callback(
                call,
                add_subscription_init_callback
            )

        elif data == 'remove_subscription':
            admin_required_callback(
                call,
                remove_subscription_init_callback
            )

        elif data == 'check_subscription':
            admin_required_callback(
                call,
                check_subscription_init_callback
            )

        # ============================
        # NEW CALLBACKS
        # ============================
        elif data == 'owner_panel':
            owner_required_callback(call, owner_panel_callback)

        elif data == 'ban_user_init':
            admin_required_callback(call, ban_user_init_callback)

        elif data == 'unban_user_init':
            admin_required_callback(call, unban_user_init_callback)

        elif data == 'restrict_user_init':
            admin_required_callback(call, restrict_user_init_callback)

        elif data == 'unrestrict_user_init':
            admin_required_callback(call, unrestrict_user_init_callback)

        elif data == 'ban_list':
            admin_required_callback(call, ban_list_callback)

        elif data == 'restrict_list':
            admin_required_callback(call, restrict_list_callback)

        elif data == 'list_all_users':
            admin_required_callback(call, list_all_users_callback)

        elif data == 'stop_all_scripts':
            admin_required_callback(call, stop_all_scripts_callback)

        elif data == 'system_info':
            owner_required_callback(call, system_info_callback)

        elif data == 'toggle_maintenance':
            owner_required_callback(call, toggle_maintenance_callback)

        elif data == 'userinfo_init':
            admin_required_callback(call, userinfo_init_callback)

        elif data == 'my_info':
            my_info_callback(call)

        elif data == 'help_menu':
            help_menu_callback(call)

        elif data.startswith('help_'):
            help_sub_callback(call)

        elif data.startswith('quick_ban_'):
            owner_required_callback(call, quick_ban_callback)

        elif data.startswith('quick_unban_'):
            owner_required_callback(call, quick_unban_callback)

        elif data.startswith('quick_restrict_'):
            owner_required_callback(call, quick_restrict_callback)

        elif data.startswith('quick_unrestrict_'):
            owner_required_callback(call, quick_unrestrict_callback)

        elif data == 'set_limit_init':
            owner_required_callback(call, set_limit_init_callback)

        elif data == 'clearfiles_init':
            owner_required_callback(call, clearfiles_init_callback)

        elif data == 'msg_user_init':
            admin_required_callback(call, msg_user_init_callback)

        elif data == 'stop_user_scripts_init':
            admin_required_callback(call, stop_user_scripts_init_callback)

        elif data == 'host_bot_init':
            bot.answer_callback_query(call.id)
            _logic_host_bot_init(call.message)

        elif data == 'my_hosted_bots':
            bot.answer_callback_query(call.id)
            _logic_my_hosted_bots(call.message)

        elif data == 'all_hosted_bots':
            owner_required_callback(call, lambda c: (bot.answer_callback_query(c.id), _logic_all_hosted_bots(c.message)))

        elif data == 'about_bot':
            bot.answer_callback_query(call.id)
            _logic_about_bot(call.message)

        elif data == 'get_premium':
            bot.answer_callback_query(call.id)
            _logic_get_premium(call.message)

        elif data == 'ai_settings':
            owner_required_callback(call, lambda c: (bot.answer_callback_query(c.id), _logic_ai_settings(c.message)))

        elif data == 'set_openai_key_init':
            owner_required_callback(call, set_openai_key_init_callback)

        elif data == 'disable_ai_scan':
            owner_required_callback(call, disable_ai_scan_callback)

        elif data == 'pending_files':
            admin_required_callback(call, lambda c: (bot.answer_callback_query(c.id), _logic_pending_files(c.message)))

        elif data == 'search_user_init':
            admin_required_callback(call, lambda c: (bot.answer_callback_query(c.id), _logic_search_user_init(c.message)))

        elif data.startswith('hostapprove_') or data.startswith('hostreject_'):
            handle_host_bot_approval(call)

        elif data.startswith('remove_hosted_'):
            handle_remove_hosted_bot(call)

        else:
            bot.answer_callback_query(
                call.id,
                "Unknown action."
            )

            logger.warning(
                f"Unhandled callback data: {data} "
                f"from user {user_id}"
            )

    except Exception as e:

        logger.error(
            f"Error handling callback '{data}' "
            f"for {user_id}: {e}",
            exc_info=True
        )

        try:
            bot.answer_callback_query(
                call.id,
                "Error processing request.",
                show_alert=True
            )
        except Exception as e_ans:
            logger.error(
                f"Failed to answer callback after error: {e_ans}"
            )


def admin_required_callback(call, func_to_run):
    if call.from_user.id not in admin_ids:
        bot.answer_callback_query(
            call.id,
            "⚠️ Admin permissions required.",
            show_alert=True
        )
        return

    func_to_run(call)


# =========================
# FILE APPROVAL FUNCTION
# =========================
def handle_file_approval(call):

    global pending_files

    if call.from_user.id != OWNER_ID:
        bot.answer_callback_query(call.id, "Not authorized!")
        return

    action, request_id = call.data.split("_", 1)

    if request_id not in pending_files:
        bot.answer_callback_query(call.id, "Request expired!")
        return

    file_data = pending_files[request_id]

    user_id = file_data["user_id"]
    chat_id = file_data["chat_id"]
    file_name = file_data["file_name"]
    file_ext = file_data["file_ext"]
    content = file_data["content"]

    if action == "reject":
        bot.send_message(
            chat_id,
            f"❌ Your file '{file_name}' was rejected by admin."
        )

        bot.edit_message_text(
            f"❌ Rejected: {file_name}",
            call.message.chat.id,
            call.message.message_id
        )

        del pending_files[request_id]
        return

    try:

        user_folder = get_user_folder(user_id)

        if file_ext == ".zip":
            handle_zip_file(content, file_name, call.message)

        else:
            file_path = os.path.join(user_folder, file_name)

            with open(file_path, "wb") as f:
                f.write(content)

            if file_ext == ".js":
                handle_js_file(
                    file_path,
                    user_id,
                    user_folder,
                    file_name,
                    call.message
                )

            elif file_ext == ".py":
                handle_py_file(
                    file_path,
                    user_id,
                    user_folder,
                    file_name,
                    call.message
                )

        bot.send_message(
            chat_id,
            f"✅ Your file '{file_name}' approved successfully."
        )

        bot.edit_message_text(
            f"✅ Approved: {file_name}",
            call.message.chat.id,
            call.message.message_id
        )

    except Exception as e:
        logger.error(
            f"Approval processing error: {e}",
            exc_info=True
        )

        bot.send_message(
            chat_id,
            f"❌ Processing failed: {e}"
        )

    if request_id in pending_files:
        del pending_files[request_id]


def owner_required_callback(call, func_to_run):
    if call.from_user.id != OWNER_ID:
        bot.answer_callback_query(
            call.id,
            "⚠️ Owner permissions required.",
            show_alert=True
        )
        return

    func_to_run(call)

# --- New Send Command Callback Functions ---
def send_command_callback(call):
    bot.answer_callback_query(call.id)
    try:
        bot.edit_message_text("📤 Send Command Options:",
                              call.message.chat.id, call.message.message_id, 
                              reply_markup=create_send_command_menu())
    except Exception as e:
        logger.error(f"Error showing send command menu: {e}")

def send_to_process_callback(call):
    bot.answer_callback_query(call.id)
    msg = bot.send_message(call.message.chat.id, "📝 Send the command you want to execute:")
    bot.register_next_step_handler(msg, lambda m: send_to_process_init(m))

def sendcmd_select_callback(call):
    try:
        script_key = call.data.replace('sendcmd_select_', '')
        bot.answer_callback_query(call.id, f"Selected script: {script_key}")
        msg = bot.send_message(call.message.chat.id, f"📝 Enter command to send to {script_key}:")
        bot.register_next_step_handler(msg, lambda m: process_send_command(m, script_key))
    except Exception as e:
        logger.error(f"Error in sendcmd_select_callback: {e}")
        bot.answer_callback_query(call.id, "Error selecting script.")

def view_all_logs_callback(call):
    bot.answer_callback_query(call.id)
    view_all_logs(call.message)

def viewlog_callback(call):
    try:
        _, user_id_str, log_filename = call.data.split('_', 2)
        user_id = int(user_id_str)
        requesting_user_id = call.from_user.id
        
        if not (requesting_user_id == user_id or requesting_user_id in admin_ids):
            bot.answer_callback_query(call.id, "⚠️ You can only view your own logs.", show_alert=True)
            return
            
        user_folder = get_user_folder(user_id)
        log_path = os.path.join(user_folder, log_filename)
        
        if not os.path.exists(log_path):
            bot.answer_callback_query(call.id, "❌ Log file not found.", show_alert=True)
            return
            
        bot.answer_callback_query(call.id, "📜 Sending log file...")
        send_log_file(call.message, log_path, log_filename)
        
    except Exception as e:
        logger.error(f"Error in viewlog_callback: {e}")
        bot.answer_callback_query(call.id, "Error viewing log.")

# ... (rest of the existing callback functions remain the same)

def upload_callback(call):
    user_id = call.from_user.id
    file_limit = get_user_file_limit(user_id)
    current_files = get_user_file_count(user_id)
    if current_files >= file_limit:
        limit_str = str(file_limit) if file_limit != float('inf') else "Unlimited"
        bot.answer_callback_query(call.id, f"⚠️ File limit ({current_files}/{limit_str}) reached.", show_alert=True)
        return
    bot.answer_callback_query(call.id) 
    bot.send_message(call.message.chat.id, "📤 Send your Python (`.py`), JS (`.js`), or ZIP (`.zip`) file.")

def check_files_callback(call):
    user_id = call.from_user.id
    chat_id = call.message.chat.id 
    user_files_list = user_files.get(user_id, [])
    if not user_files_list:
        bot.answer_callback_query(call.id, "⚠️ No files uploaded.", show_alert=True)
        try:
            markup = types.InlineKeyboardMarkup()
            markup.add(types.InlineKeyboardButton("🔙 Back to Main", callback_data='back_to_main'))
            bot.edit_message_text("📂 Your files:\n\n(No files uploaded)", chat_id, call.message.message_id, reply_markup=markup)
        except Exception as e: logger.error(f"Error editing msg for empty file list: {e}")
        return
    bot.answer_callback_query(call.id) 
    markup = types.InlineKeyboardMarkup(row_width=1) 
    for file_name, file_type in sorted(user_files_list): 
        is_running = is_bot_running(user_id, file_name)
        status_icon = "🟢 Running" if is_running else "🔴 Stopped"
        btn_text = f"{file_name} ({file_type}) - {status_icon}"
        markup.add(types.InlineKeyboardButton(btn_text, callback_data=f'file_{user_id}_{file_name}'))
    markup.add(types.InlineKeyboardButton("🔙 Back to Main", callback_data='back_to_main'))
    try:
        bot.edit_message_text("📂 Your files:\nClick to manage.", chat_id, call.message.message_id, reply_markup=markup, parse_mode='Markdown')
    except telebot.apihelper.ApiTelegramException as e:
         if "message is not modified" in str(e): logger.warning("Msg not modified (files).")
         else: logger.error(f"Error editing msg for file list: {e}")
    except Exception as e: logger.error(f"Unexpected error editing msg for file list: {e}", exc_info=True)

def file_control_callback(call):
    try:
        _, script_owner_id_str, file_name = call.data.split('_', 2)
        script_owner_id = int(script_owner_id_str)
        requesting_user_id = call.from_user.id

        if not (requesting_user_id == script_owner_id or requesting_user_id in admin_ids):
            logger.warning(f"User {requesting_user_id} tried to access file '{file_name}' of user {script_owner_id} without permission.")
            bot.answer_callback_query(call.id, "⚠️ You can only manage your own files.", show_alert=True)
            check_files_callback(call)
            return

        user_files_list = user_files.get(script_owner_id, [])
        if not any(f[0] == file_name for f in user_files_list):
            logger.warning(f"File '{file_name}' not found for user {script_owner_id} during control.")
            bot.answer_callback_query(call.id, "⚠️ File not found.", show_alert=True)
            check_files_callback(call) 
            return

        bot.answer_callback_query(call.id) 
        is_running = is_bot_running(script_owner_id, file_name)
        status_text = '🟢 Running' if is_running else '🔴 Stopped'
        file_type = next((f[1] for f in user_files_list if f[0] == file_name), '?') 
        try:
            bot.edit_message_text(
                f"⚙️ Controls for: `{file_name}` ({file_type}) of User `{script_owner_id}`\nStatus: {status_text}",
                call.message.chat.id, call.message.message_id,
                reply_markup=create_control_buttons(script_owner_id, file_name, is_running),
                parse_mode='Markdown'
            )
        except telebot.apihelper.ApiTelegramException as e:
             if "message is not modified" in str(e): logger.warning(f"Msg not modified (controls for {file_name})")
             else: raise 
    except (ValueError, IndexError) as ve:
        logger.error(f"Error parsing file control callback: {ve}. Data: '{call.data}'")
        bot.answer_callback_query(call.id, "Error: Invalid action data.", show_alert=True)
    except Exception as e:
        logger.error(f"Error in file_control_callback for data '{call.data}': {e}", exc_info=True)
        bot.answer_callback_query(call.id, "An error occurred.", show_alert=True)

def start_bot_callback(call):
    try:
        _, script_owner_id_str, file_name = call.data.split('_', 2)
        script_owner_id = int(script_owner_id_str)
        requesting_user_id = call.from_user.id
        chat_id_for_reply = call.message.chat.id

        logger.info(f"Start request: Requester={requesting_user_id}, Owner={script_owner_id}, File='{file_name}'")

        if not (requesting_user_id == script_owner_id or requesting_user_id in admin_ids):
            bot.answer_callback_query(call.id, "⚠️ Permission denied to start this script.", show_alert=True); return

        user_files_list = user_files.get(script_owner_id, [])
        file_info = next((f for f in user_files_list if f[0] == file_name), None)
        if not file_info:
            bot.answer_callback_query(call.id, "⚠️ File not found.", show_alert=True); check_files_callback(call); return

        file_type = file_info[1]
        user_folder = get_user_folder(script_owner_id)
        file_path = os.path.join(user_folder, file_name)

        if not os.path.exists(file_path):
            bot.answer_callback_query(call.id, f"⚠️ Error: File `{file_name}` missing! Re-upload.", show_alert=True)
            remove_user_file_db(script_owner_id, file_name); check_files_callback(call); return

        if is_bot_running(script_owner_id, file_name):
            bot.answer_callback_query(call.id, f"⚠️ Script '{file_name}' already running.", show_alert=True)
            try: bot.edit_message_reply_markup(chat_id_for_reply, call.message.message_id, reply_markup=create_control_buttons(script_owner_id, file_name, True))
            except Exception as e: logger.error(f"Error updating buttons (already running): {e}")
            return

        bot.answer_callback_query(call.id, f"⏳ Attempting to start {file_name} for user {script_owner_id}...")

        if file_type == 'py':
            threading.Thread(target=run_script, args=(file_path, script_owner_id, user_folder, file_name, call.message)).start()
        elif file_type == 'js':
            threading.Thread(target=run_js_script, args=(file_path, script_owner_id, user_folder, file_name, call.message)).start()
        else:
             bot.send_message(chat_id_for_reply, f"❌ Error: Unknown file type '{file_type}' for '{file_name}'."); return 

        time.sleep(1.5)
        is_now_running = is_bot_running(script_owner_id, file_name) 
        status_text = '🟢 Running' if is_now_running else '🟡 Starting (or failed, check logs/replies)'
        try:
            bot.edit_message_text(
                f"⚙️ Controls for: `{file_name}` ({file_type}) of User `{script_owner_id}`\nStatus: {status_text}",
                chat_id_for_reply, call.message.message_id,
                reply_markup=create_control_buttons(script_owner_id, file_name, is_now_running), parse_mode='Markdown'
            )
        except telebot.apihelper.ApiTelegramException as e:
             if "message is not modified" in str(e): logger.warning(f"Msg not modified after starting {file_name}")
             else: raise
    except (ValueError, IndexError) as e:
        logger.error(f"Error parsing start callback '{call.data}': {e}")
        bot.answer_callback_query(call.id, "Error: Invalid start command.", show_alert=True)
    except Exception as e:
        logger.error(f"Error in start_bot_callback for '{call.data}': {e}", exc_info=True)
        bot.answer_callback_query(call.id, "Error starting script.", show_alert=True)
        try:
            _, script_owner_id_err_str, file_name_err = call.data.split('_', 2)
            script_owner_id_err = int(script_owner_id_err_str)
            bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=create_control_buttons(script_owner_id_err, file_name_err, False))
        except Exception as e_btn: logger.error(f"Failed to update buttons after start error: {e_btn}")

def stop_bot_callback(call):
    try:
        _, script_owner_id_str, file_name = call.data.split('_', 2)
        script_owner_id = int(script_owner_id_str)
        requesting_user_id = call.from_user.id
        chat_id_for_reply = call.message.chat.id

        logger.info(f"Stop request: Requester={requesting_user_id}, Owner={script_owner_id}, File='{file_name}'")
        if not (requesting_user_id == script_owner_id or requesting_user_id in admin_ids):
            bot.answer_callback_query(call.id, "⚠️ Permission denied.", show_alert=True); return

        user_files_list = user_files.get(script_owner_id, [])
        file_info = next((f for f in user_files_list if f[0] == file_name), None)
        if not file_info:
            bot.answer_callback_query(call.id, "⚠️ File not found.", show_alert=True); check_files_callback(call); return

        file_type = file_info[1] 
        script_key = f"{script_owner_id}_{file_name}"

        if not is_bot_running(script_owner_id, file_name): 
            bot.answer_callback_query(call.id, f"⚠️ Script '{file_name}' already stopped.", show_alert=True)
            try:
                 bot.edit_message_text(
                     f"⚙️ Controls for: `{file_name}` ({file_type}) of User `{script_owner_id}`\nStatus: 🔴 Stopped",
                     chat_id_for_reply, call.message.message_id,
                     reply_markup=create_control_buttons(script_owner_id, file_name, False), parse_mode='Markdown')
            except Exception as e: logger.error(f"Error updating buttons (already stopped): {e}")
            return

        bot.answer_callback_query(call.id, f"⏳ Stopping {file_name} for user {script_owner_id}...")
        process_info = bot_scripts.get(script_key)
        if process_info:
            kill_process_tree(process_info)
            if script_key in bot_scripts: del bot_scripts[script_key]; logger.info(f"Removed {script_key} from running after stop.")
        else: logger.warning(f"Script {script_key} running by psutil but not in bot_scripts dict.")

        try:
            bot.edit_message_text(
                f"⚙️ Controls for: `{file_name}` ({file_type}) of User `{script_owner_id}`\nStatus: 🔴 Stopped",
                chat_id_for_reply, call.message.message_id,
                reply_markup=create_control_buttons(script_owner_id, file_name, False), parse_mode='Markdown'
            )
        except telebot.apihelper.ApiTelegramException as e:
             if "message is not modified" in str(e): logger.warning(f"Msg not modified after stopping {file_name}")
             else: raise
    except (ValueError, IndexError) as e:
        logger.error(f"Error parsing stop callback '{call.data}': {e}")
        bot.answer_callback_query(call.id, "Error: Invalid stop command.", show_alert=True)
    except Exception as e:
        logger.error(f"Error in stop_bot_callback for '{call.data}': {e}", exc_info=True)
        bot.answer_callback_query(call.id, "Error stopping script.", show_alert=True)

def restart_bot_callback(call):
    try:
        _, script_owner_id_str, file_name = call.data.split('_', 2)
        script_owner_id = int(script_owner_id_str)
        requesting_user_id = call.from_user.id
        chat_id_for_reply = call.message.chat.id

        logger.info(f"Restart: Requester={requesting_user_id}, Owner={script_owner_id}, File='{file_name}'")
        if not (requesting_user_id == script_owner_id or requesting_user_id in admin_ids):
            bot.answer_callback_query(call.id, "⚠️ Permission denied.", show_alert=True); return

        user_files_list = user_files.get(script_owner_id, [])
        file_info = next((f for f in user_files_list if f[0] == file_name), None)
        if not file_info:
            bot.answer_callback_query(call.id, "⚠️ File not found.", show_alert=True); check_files_callback(call); return

        file_type = file_info[1]; user_folder = get_user_folder(script_owner_id)
        file_path = os.path.join(user_folder, file_name); script_key = f"{script_owner_id}_{file_name}"

        if not os.path.exists(file_path):
            bot.answer_callback_query(call.id, f"⚠️ Error: File `{file_name}` missing! Re-upload.", show_alert=True)
            remove_user_file_db(script_owner_id, file_name)
            if script_key in bot_scripts: del bot_scripts[script_key]
            check_files_callback(call); return

        bot.answer_callback_query(call.id, f"⏳ Restarting {file_name} for user {script_owner_id}...")
        if is_bot_running(script_owner_id, file_name):
            logger.info(f"Restart: Stopping existing {script_key}...")
            process_info = bot_scripts.get(script_key)
            if process_info: kill_process_tree(process_info)
            if script_key in bot_scripts: del bot_scripts[script_key]
            time.sleep(1.5) 

        logger.info(f"Restart: Starting script {script_key}...")
        if file_type == 'py':
            threading.Thread(target=run_script, args=(file_path, script_owner_id, user_folder, file_name, call.message)).start()
        elif file_type == 'js':
            threading.Thread(target=run_js_script, args=(file_path, script_owner_id, user_folder, file_name, call.message)).start()
        else:
             bot.send_message(chat_id_for_reply, f"❌ Unknown type '{file_type}' for '{file_name}'."); return

        time.sleep(1.5) 
        is_now_running = is_bot_running(script_owner_id, file_name) 
        status_text = '🟢 Running' if is_now_running else '🟡 Starting (or failed)'
        try:
            bot.edit_message_text(
                f"⚙️ Controls for: `{file_name}` ({file_type}) of User `{script_owner_id}`\nStatus: {status_text}",
                chat_id_for_reply, call.message.message_id,
                reply_markup=create_control_buttons(script_owner_id, file_name, is_now_running), parse_mode='Markdown'
            )
        except telebot.apihelper.ApiTelegramException as e:
             if "message is not modified" in str(e): logger.warning(f"Msg not modified (restart {file_name})")
             else: raise
    except (ValueError, IndexError) as e:
        logger.error(f"Error parsing restart callback '{call.data}': {e}")
        bot.answer_callback_query(call.id, "Error: Invalid restart command.", show_alert=True)
    except Exception as e:
        logger.error(f"Error in restart_bot_callback for '{call.data}': {e}", exc_info=True)
        bot.answer_callback_query(call.id, "Error restarting.", show_alert=True)
        try:
            _, script_owner_id_err_str, file_name_err = call.data.split('_', 2)
            script_owner_id_err = int(script_owner_id_err_str)
            bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=create_control_buttons(script_owner_id_err, file_name_err, False))
        except Exception as e_btn: logger.error(f"Failed to update buttons after restart error: {e_btn}")

def delete_bot_callback(call):
    try:
        _, script_owner_id_str, file_name = call.data.split('_', 2)
        script_owner_id = int(script_owner_id_str)
        requesting_user_id = call.from_user.id
        chat_id_for_reply = call.message.chat.id

        logger.info(f"Delete: Requester={requesting_user_id}, Owner={script_owner_id}, File='{file_name}'")
        if not (requesting_user_id == script_owner_id or requesting_user_id in admin_ids):
            bot.answer_callback_query(call.id, "⚠️ Permission denied.", show_alert=True); return

        user_files_list = user_files.get(script_owner_id, [])
        if not any(f[0] == file_name for f in user_files_list):
            bot.answer_callback_query(call.id, "⚠️ File not found.", show_alert=True); check_files_callback(call); return

        bot.answer_callback_query(call.id, f"🗑️ Deleting {file_name} for user {script_owner_id}...")
        script_key = f"{script_owner_id}_{file_name}"
        if is_bot_running(script_owner_id, file_name):
            logger.info(f"Delete: Stopping {script_key}...")
            process_info = bot_scripts.get(script_key)
            if process_info: kill_process_tree(process_info)
            if script_key in bot_scripts: del bot_scripts[script_key]
            time.sleep(0.5) 

        user_folder = get_user_folder(script_owner_id)
        file_path = os.path.join(user_folder, file_name)
        log_path = os.path.join(user_folder, f"{os.path.splitext(file_name)[0]}.log")
        deleted_disk = []
        if os.path.exists(file_path):
            try: os.remove(file_path); deleted_disk.append(file_name); logger.info(f"Deleted file: {file_path}")
            except OSError as e: logger.error(f"Error deleting {file_path}: {e}")
        if os.path.exists(log_path):
            try: os.remove(log_path); deleted_disk.append(os.path.basename(log_path)); logger.info(f"Deleted log: {log_path}")
            except OSError as e: logger.error(f"Error deleting log {log_path}: {e}")

        remove_user_file_db(script_owner_id, file_name)
        deleted_str = ", ".join(f"`{f}`" for f in deleted_disk) if deleted_disk else "associated files"
        try:
            bot.edit_message_text(
                f"🗑️ Record `{file_name}` (User `{script_owner_id}`) and {deleted_str} deleted!",
                chat_id_for_reply, call.message.message_id, reply_markup=None, parse_mode='Markdown'
            )
        except Exception as e:
            logger.error(f"Error editing msg after delete: {e}")
            bot.send_message(chat_id_for_reply, f"🗑️ Record `{file_name}` deleted.", parse_mode='Markdown')
    except (ValueError, IndexError) as e:
        logger.error(f"Error parsing delete callback '{call.data}': {e}")
        bot.answer_callback_query(call.id, "Error: Invalid delete command.", show_alert=True)
    except Exception as e:
        logger.error(f"Error in delete_bot_callback for '{call.data}': {e}", exc_info=True)
        bot.answer_callback_query(call.id, "Error deleting.", show_alert=True)

def logs_bot_callback(call):
    try:
        _, script_owner_id_str, file_name = call.data.split('_', 2)
        script_owner_id = int(script_owner_id_str)
        requesting_user_id = call.from_user.id
        chat_id_for_reply = call.message.chat.id

        logger.info(f"Logs: Requester={requesting_user_id}, Owner={script_owner_id}, File='{file_name}'")
        if not (requesting_user_id == script_owner_id or requesting_user_id in admin_ids):
            bot.answer_callback_query(call.id, "⚠️ Permission denied.", show_alert=True); return

        user_files_list = user_files.get(script_owner_id, [])
        if not any(f[0] == file_name for f in user_files_list):
            bot.answer_callback_query(call.id, "⚠️ File not found.", show_alert=True); check_files_callback(call); return

        user_folder = get_user_folder(script_owner_id)
        log_path = os.path.join(user_folder, f"{os.path.splitext(file_name)[0]}.log")
        if not os.path.exists(log_path):
            bot.answer_callback_query(call.id, f"⚠️ No logs for '{file_name}'.", show_alert=True); return

        bot.answer_callback_query(call.id) 
        try:
            log_content = ""; file_size = os.path.getsize(log_path)
            max_log_kb = 100; max_tg_msg = 4096
            if file_size == 0: log_content = "(Log empty)"
            elif file_size > max_log_kb * 1024:
                 with open(log_path, 'rb') as f: f.seek(-max_log_kb * 1024, os.SEEK_END); log_bytes = f.read()
                 log_content = log_bytes.decode('utf-8', errors='ignore')
                 log_content = f"(Last {max_log_kb} KB)\n...\n" + log_content
            else:
                 with open(log_path, 'r', encoding='utf-8', errors='ignore') as f: log_content = f.read()

            if len(log_content) > max_tg_msg:
                log_content = log_content[-max_tg_msg:]
                first_nl = log_content.find('\n')
                if first_nl != -1: log_content = "...\n" + log_content[first_nl+1:]
                else: log_content = "...\n" + log_content 
            if not log_content.strip(): log_content = "(No visible content)"

            bot.send_message(chat_id_for_reply, f"📜 Logs for `{file_name}` (User `{script_owner_id}`):\n```\n{log_content}\n```", parse_mode='Markdown')
        except Exception as e:
            logger.error(f"Error reading/sending log {log_path}: {e}", exc_info=True)
            bot.send_message(chat_id_for_reply, f"❌ Error reading log for `{file_name}`.")
    except (ValueError, IndexError) as e:
        logger.error(f"Error parsing logs callback '{call.data}': {e}")
        bot.answer_callback_query(call.id, "Error: Invalid logs command.", show_alert=True)
    except Exception as e:
        logger.error(f"Error in logs_bot_callback for '{call.data}': {e}", exc_info=True)
        bot.answer_callback_query(call.id, "Error fetching logs.", show_alert=True)

def speed_callback(call):
    user_id = call.from_user.id
    chat_id = call.message.chat.id
    start_cb_ping_time = time.time() 
    try:
        bot.edit_message_text("🏃 Testing speed...", chat_id, call.message.message_id)
        bot.send_chat_action(chat_id, 'typing') 
        response_time = round((time.time() - start_cb_ping_time) * 1000, 2)
        status = "🔓 Unlocked" if not bot_locked else "🔒 Locked"
        if user_id == OWNER_ID: user_level = "🤍 Owner"
        elif user_id in admin_ids: user_level = "🌙 Admin"
        elif user_id in user_subscriptions and user_subscriptions[user_id].get('expiry', datetime.min) > datetime.now(): user_level = "⭐ Premium"
        else: user_level = "🆓 Free User"
        speed_msg = (f"⚡ Bot Speed & Status:\n\n⏱️ API Response Time: {response_time} ms\n"
                     f"🚦 Bot Status: {status}\n"
                     f"👤 Your Level: {user_level}")
        bot.answer_callback_query(call.id) 
        bot.edit_message_text(speed_msg, chat_id, call.message.message_id, reply_markup=create_main_menu_inline(user_id))
    except Exception as e:
         logger.error(f"Error during speed test (cb): {e}", exc_info=True)
         bot.answer_callback_query(call.id, "Error in speed test.", show_alert=True)
         try: bot.edit_message_text("〽️ Main Menu", chat_id, call.message.message_id, reply_markup=create_main_menu_inline(user_id))
         except Exception: pass

def back_to_main_callback(call):
    user_id = call.from_user.id
    chat_id = call.message.chat.id
    file_limit = get_user_file_limit(user_id)
    current_files = get_user_file_count(user_id)
    limit_str = str(file_limit) if file_limit != float('inf') else "Unlimited"
    expiry_info = ""
    if user_id == OWNER_ID: user_status = "🤍 Owner"
    elif user_id in admin_ids: user_status = "🌙 Admin"
    elif user_id in user_subscriptions:
        expiry_date = user_subscriptions[user_id].get('expiry')
        if expiry_date and expiry_date > datetime.now():
            user_status = "⭐ Premium"; days_left = (expiry_date - datetime.now()).days
            expiry_info = f"\n⏳ Subscription expires in: {days_left} days"
        else: user_status = "🆓 Free User (Expired Sub)"
    else: user_status = "🆓 Free User"
    main_menu_text = (f"〽️ Welcome back, {call.from_user.first_name}!\n\n🆔 ID: `{user_id}`\n"
                      f"🔰 Status: {user_status}{expiry_info}\n📁 Files: {current_files} / {limit_str}\n\n"
                      f"👇 Use buttons or type commands.")
    try:
        bot.answer_callback_query(call.id)
        bot.edit_message_text(main_menu_text, chat_id, call.message.message_id,
                              reply_markup=create_main_menu_inline(user_id), parse_mode='Markdown')
    except telebot.apihelper.ApiTelegramException as e:
         if "message is not modified" in str(e): logger.warning("Msg not modified (back_to_main).")
         else: logger.error(f"API error on back_to_main: {e}")
    except Exception as e: logger.error(f"Error handling back_to_main: {e}", exc_info=True)

# --- Admin Callback Implementations ---
def subscription_management_callback(call):
    bot.answer_callback_query(call.id)
    try:
        bot.edit_message_text("💳 Subscription Management\nSelect action:",
                              call.message.chat.id, call.message.message_id, reply_markup=create_subscription_menu())
    except Exception as e: logger.error(f"Error showing sub menu: {e}")

def stats_callback(call):
    bot.answer_callback_query(call.id)
    _logic_statistics(call.message)
    try:
        bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id,
                                      reply_markup=create_main_menu_inline(call.from_user.id))
    except Exception as e:
        logger.error(f"Error updating menu after stats_callback: {e}")

def lock_bot_callback(call):
    global bot_locked; bot_locked = True
    logger.warning(f"Bot locked by Admin {call.from_user.id}")
    bot.answer_callback_query(call.id, "🔒 Bot locked.")
    try: bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=create_main_menu_inline(call.from_user.id))
    except Exception as e: logger.error(f"Error updating menu (lock): {e}")

def unlock_bot_callback(call):
    global bot_locked; bot_locked = False
    logger.warning(f"Bot unlocked by Admin {call.from_user.id}")
    bot.answer_callback_query(call.id, "🔓 Bot unlocked.")
    try: bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=create_main_menu_inline(call.from_user.id))
    except Exception as e: logger.error(f"Error updating menu (unlock): {e}")

def run_all_scripts_callback(call):
    _logic_run_all_scripts(call)

def broadcast_init_callback(call):
    bot.answer_callback_query(call.id)
    msg = bot.send_message(call.message.chat.id, "📢 Send message to broadcast.\n/cancel to abort.")
    bot.register_next_step_handler(msg, process_broadcast_message)

def process_broadcast_message(message):
    user_id = message.from_user.id
    if user_id not in admin_ids: bot.reply_to(message, "⚠️ Not authorized."); return
    if message.text and message.text.lower() == '/cancel': bot.reply_to(message, "Broadcast cancelled."); return

    broadcast_content = message.text
    if not broadcast_content and not (message.photo or message.video or message.document or message.sticker or message.voice or message.audio):
         bot.reply_to(message, "⚠️ Cannot broadcast empty message. Send text or media, or /cancel.")
         msg = bot.send_message(message.chat.id, "📢 Send broadcast message or /cancel.")
         bot.register_next_step_handler(msg, process_broadcast_message)
         return

    target_count = len(active_users)
    markup = types.InlineKeyboardMarkup()
    markup.row(types.InlineKeyboardButton("✅ Confirm & Send", callback_data=f"confirm_broadcast_{message.message_id}"),
               types.InlineKeyboardButton("❌ Cancel", callback_data="cancel_broadcast"))

    preview_text = broadcast_content[:1000].strip() if broadcast_content else "(Media message)"
    bot.reply_to(message, f"⚠️ Confirm Broadcast:\n\n```\n{preview_text}\n```\n" 
                          f"To **{target_count}** users. Sure?", reply_markup=markup, parse_mode='Markdown')

def handle_confirm_broadcast(call):
    user_id = call.from_user.id
    chat_id = call.message.chat.id
    if user_id not in admin_ids: bot.answer_callback_query(call.id, "⚠️ Admin only.", show_alert=True); return
    try:
        original_message = call.message.reply_to_message
        if not original_message: raise ValueError("Could not retrieve original message.")

        broadcast_text = None
        broadcast_photo_id = None
        broadcast_video_id = None

        if original_message.text:
            broadcast_text = original_message.text
        elif original_message.photo:
            broadcast_photo_id = original_message.photo[-1].file_id
        elif original_message.video:
            broadcast_video_id = original_message.video.file_id
        else:
            raise ValueError("Message has no text or supported media for broadcast.")

        bot.answer_callback_query(call.id, "🚀 Starting broadcast...")
        bot.edit_message_text(f"📢 Broadcasting to {len(active_users)} users...",
                              chat_id, call.message.message_id, reply_markup=None)
        thread = threading.Thread(target=execute_broadcast, args=(
            broadcast_text, broadcast_photo_id, broadcast_video_id, 
            original_message.caption if (broadcast_photo_id or broadcast_video_id) else None,
            chat_id))
        thread.start()
    except ValueError as ve: 
        logger.error(f"Error retrieving msg for broadcast confirm: {ve}")
        bot.edit_message_text(f"❌ Error starting broadcast: {ve}", chat_id, call.message.message_id, reply_markup=None)
    except Exception as e:
        logger.error(f"Error in handle_confirm_broadcast: {e}", exc_info=True)
        bot.edit_message_text("❌ Unexpected error during broadcast confirm.", chat_id, call.message.message_id, reply_markup=None)

def handle_cancel_broadcast(call):
    bot.answer_callback_query(call.id, "Broadcast cancelled.")
    bot.delete_message(call.message.chat.id, call.message.message_id)
    if call.message.reply_to_message:
        try: bot.delete_message(call.message.chat.id, call.message.reply_to_message.message_id)
        except: pass

def execute_broadcast(broadcast_text, photo_id, video_id, caption, admin_chat_id):
    sent_count = 0; failed_count = 0; blocked_count = 0
    start_exec_time = time.time() 
    users_to_broadcast = list(active_users); total_users = len(users_to_broadcast)
    logger.info(f"Executing broadcast to {total_users} users.")
    batch_size = 25; delay_batches = 1.5

    for i, user_id_bc in enumerate(users_to_broadcast):
        try:
            if broadcast_text:
                bot.send_message(user_id_bc, broadcast_text, parse_mode='Markdown')
            elif photo_id:
                bot.send_photo(user_id_bc, photo_id, caption=caption, parse_mode='Markdown' if caption else None)
            elif video_id:
                bot.send_video(user_id_bc, video_id, caption=caption, parse_mode='Markdown' if caption else None)
            sent_count += 1
        except telebot.apihelper.ApiTelegramException as e:
            err_desc = str(e).lower()
            if any(s in err_desc for s in ["bot was blocked", "user is deactivated", "chat not found", "kicked from", "restricted"]): 
                logger.warning(f"Broadcast failed to {user_id_bc}: User blocked/inactive.")
                blocked_count += 1
            elif "flood control" in err_desc or "too many requests" in err_desc:
                retry_after = 5; match = re.search(r"retry after (\d+)", err_desc)
                if match: retry_after = int(match.group(1)) + 1 
                logger.warning(f"Flood control. Sleeping {retry_after}s...")
                time.sleep(retry_after)
                try:
                    if broadcast_text: bot.send_message(user_id_bc, broadcast_text, parse_mode='Markdown')
                    elif photo_id: bot.send_photo(user_id_bc, photo_id, caption=caption, parse_mode='Markdown' if caption else None)
                    elif video_id: bot.send_video(user_id_bc, video_id, caption=caption, parse_mode='Markdown' if caption else None)
                    sent_count += 1
                except Exception as e_retry: logger.error(f"Broadcast retry failed to {user_id_bc}: {e_retry}"); failed_count +=1
            else: logger.error(f"Broadcast failed to {user_id_bc}: {e}"); failed_count += 1
        except Exception as e: logger.error(f"Unexpected error broadcasting to {user_id_bc}: {e}"); failed_count += 1

        if (i + 1) % batch_size == 0 and i < total_users - 1:
            logger.info(f"Broadcast batch {i//batch_size + 1} sent. Sleeping {delay_batches}s...")
            time.sleep(delay_batches)
        elif i % 5 == 0: time.sleep(0.2) 

    duration = round(time.time() - start_exec_time, 2)
    result_msg = (f"📢 Broadcast Complete!\n\n✅ Sent: {sent_count}\n❌ Failed: {failed_count}\n"
                  f"🚫 Blocked/Inactive: {blocked_count}\n👥 Targets: {total_users}\n⏱️ Duration: {duration}s")
    logger.info(result_msg)
    try: bot.send_message(admin_chat_id, result_msg)
    except Exception as e: logger.error(f"Failed to send broadcast result to admin {admin_chat_id}: {e}")

def admin_panel_callback(call):
    bot.answer_callback_query(call.id)
    try:
        bot.edit_message_text("👑 Admin Panel\nManage admins (Owner actions may be restricted).",
                              call.message.chat.id, call.message.message_id, reply_markup=create_admin_panel())
    except Exception as e: logger.error(f"Error showing admin panel: {e}")

def add_admin_init_callback(call):
    bot.answer_callback_query(call.id)
    msg = bot.send_message(call.message.chat.id, "👑 Enter User ID to promote to Admin.\n/cancel to abort.")
    bot.register_next_step_handler(msg, process_add_admin_id)

def process_add_admin_id(message):
    owner_id_check = message.from_user.id 
    if owner_id_check != OWNER_ID: bot.reply_to(message, "⚠️ Owner only."); return
    if message.text.lower() == '/cancel': bot.reply_to(message, "Admin promotion cancelled."); return
    try:
        new_admin_id = int(message.text.strip())
        if new_admin_id <= 0: raise ValueError("ID must be positive")
        if new_admin_id == OWNER_ID: bot.reply_to(message, "⚠️ Owner is already Owner."); return
        if new_admin_id in admin_ids: bot.reply_to(message, f"⚠️ User `{new_admin_id}` already Admin."); return
        add_admin_db(new_admin_id) 
        logger.warning(f"Admin {new_admin_id} added by Owner {owner_id_check}.")
        bot.reply_to(message, f"✅ User `{new_admin_id}` promoted to Admin.")
        try: bot.send_message(new_admin_id, "🎉 Congrats! You are now an Admin.")
        except Exception as e: logger.error(f"Failed to notify new admin {new_admin_id}: {e}")
    except ValueError:
        bot.reply_to(message, "⚠️ Invalid ID. Send numerical ID or /cancel.")
        msg = bot.send_message(message.chat.id, "👑 Enter User ID to promote or /cancel.")
        bot.register_next_step_handler(msg, process_add_admin_id)
    except Exception as e: logger.error(f"Error processing add admin: {e}", exc_info=True); bot.reply_to(message, "Error.")

def remove_admin_init_callback(call):
    bot.answer_callback_query(call.id)
    msg = bot.send_message(call.message.chat.id, "👑 Enter User ID of Admin to remove.\n/cancel to abort.")
    bot.register_next_step_handler(msg, process_remove_admin_id)

def process_remove_admin_id(message):
    owner_id_check = message.from_user.id
    if owner_id_check != OWNER_ID: bot.reply_to(message, "⚠️ Owner only."); return
    if message.text.lower() == '/cancel': bot.reply_to(message, "Admin removal cancelled."); return
    try:
        admin_id_remove = int(message.text.strip())
        if admin_id_remove <= 0: raise ValueError("ID must be positive")
        if admin_id_remove == OWNER_ID: bot.reply_to(message, "⚠️ Owner cannot remove self."); return
        if admin_id_remove not in admin_ids: bot.reply_to(message, f"⚠️ User `{admin_id_remove}` not Admin."); return
        if remove_admin_db(admin_id_remove): 
            logger.warning(f"Admin {admin_id_remove} removed by Owner {owner_id_check}.")
            bot.reply_to(message, f"✅ Admin `{admin_id_remove}` removed.")
            try: bot.send_message(admin_id_remove, "ℹ️ You are no longer an Admin.")
            except Exception as e: logger.error(f"Failed to notify removed admin {admin_id_remove}: {e}")
        else: bot.reply_to(message, f"❌ Failed to remove admin `{admin_id_remove}`. Check logs.")
    except ValueError:
        bot.reply_to(message, "⚠️ Invalid ID. Send numerical ID or /cancel.")
        msg = bot.send_message(message.chat.id, "👑 Enter Admin ID to remove or /cancel.")
        bot.register_next_step_handler(msg, process_remove_admin_id)
    except Exception as e: logger.error(f"Error processing remove admin: {e}", exc_info=True); bot.reply_to(message, "Error.")

def list_admins_callback(call):
    bot.answer_callback_query(call.id)
    try:
        admin_list_str = "\n".join(f"- `{aid}` {'(Owner)' if aid == OWNER_ID else ''}" for aid in sorted(list(admin_ids)))
        if not admin_list_str: admin_list_str = "(No Owner/Admins configured!)"
        bot.edit_message_text(f"👑 Current Admins:\n\n{admin_list_str}", call.message.chat.id,
                              call.message.message_id, reply_markup=create_admin_panel(), parse_mode='Markdown')
    except Exception as e: logger.error(f"Error listing admins: {e}")

def add_subscription_init_callback(call):
    bot.answer_callback_query(call.id)
    msg = bot.send_message(call.message.chat.id, "💳 Enter User ID & days (e.g., `12345678 30`).\n/cancel to abort.")
    bot.register_next_step_handler(msg, process_add_subscription_details)

def process_add_subscription_details(message):
    admin_id_check = message.from_user.id 
    if admin_id_check not in admin_ids: bot.reply_to(message, "⚠️ Not authorized."); return
    if message.text.lower() == '/cancel': bot.reply_to(message, "Sub add cancelled."); return
    try:
        parts = message.text.split();
        if len(parts) != 2: raise ValueError("Incorrect format")
        sub_user_id = int(parts[0].strip()); days = int(parts[1].strip())
        if sub_user_id <= 0 or days <= 0: raise ValueError("User ID/days must be positive")

        current_expiry = user_subscriptions.get(sub_user_id, {}).get('expiry')
        start_date_new_sub = datetime.now()
        if current_expiry and current_expiry > start_date_new_sub: start_date_new_sub = current_expiry
        new_expiry = start_date_new_sub + timedelta(days=days)
        save_subscription(sub_user_id, new_expiry)

        logger.info(f"Sub for {sub_user_id} by admin {admin_id_check}. Expiry: {new_expiry:%Y-%m-%d}")
        bot.reply_to(message, f"✅ Sub for `{sub_user_id}` by {days} days.\nNew expiry: {new_expiry:%Y-%m-%d}")
        try: bot.send_message(sub_user_id, f"🎉 Sub activated/extended by {days} days! Expires: {new_expiry:%Y-%m-%d}.")
        except Exception as e: logger.error(f"Failed to notify {sub_user_id} of new sub: {e}")
    except ValueError as e:
        bot.reply_to(message, f"⚠️ Invalid: {e}. Format: `ID days` or /cancel.")
        msg = bot.send_message(message.chat.id, "💳 Enter User ID & days, or /cancel.")
        bot.register_next_step_handler(msg, process_add_subscription_details)
    except Exception as e: logger.error(f"Error processing add sub: {e}", exc_info=True); bot.reply_to(message, "Error.")

def remove_subscription_init_callback(call):
    bot.answer_callback_query(call.id)
    msg = bot.send_message(call.message.chat.id, "💳 Enter User ID to remove sub.\n/cancel to abort.")
    bot.register_next_step_handler(msg, process_remove_subscription_id)

def process_remove_subscription_id(message):
    admin_id_check = message.from_user.id
    if admin_id_check not in admin_ids: bot.reply_to(message, "⚠️ Not authorized."); return
    if message.text.lower() == '/cancel': bot.reply_to(message, "Sub removal cancelled."); return
    try:
        sub_user_id_remove = int(message.text.strip())
        if sub_user_id_remove <= 0: raise ValueError("ID must be positive")
        if sub_user_id_remove not in user_subscriptions:
            bot.reply_to(message, f"⚠️ User `{sub_user_id_remove}` no active sub in memory."); return
        remove_subscription_db(sub_user_id_remove) 
        logger.warning(f"Sub removed for {sub_user_id_remove} by admin {admin_id_check}.")
        bot.reply_to(message, f"✅ Sub for `{sub_user_id_remove}` removed.")
        try: bot.send_message(sub_user_id_remove, "ℹ️ Your subscription removed by admin.")
        except Exception as e: logger.error(f"Failed to notify {sub_user_id_remove} of sub removal: {e}")
    except ValueError:
        bot.reply_to(message, "⚠️ Invalid ID. Send numerical ID or /cancel.")
        msg = bot.send_message(message.chat.id, "💳 Enter User ID to remove sub from, or /cancel.")
        bot.register_next_step_handler(msg, process_remove_subscription_id)
    except Exception as e: logger.error(f"Error processing remove sub: {e}", exc_info=True); bot.reply_to(message, "Error.")

def check_subscription_init_callback(call):
    bot.answer_callback_query(call.id)
    msg = bot.send_message(call.message.chat.id, "💳 Enter User ID to check sub.\n/cancel to abort.")
    bot.register_next_step_handler(msg, process_check_subscription_id)

def process_check_subscription_id(message):
    admin_id_check = message.from_user.id
    if admin_id_check not in admin_ids: bot.reply_to(message, "⚠️ Not authorized."); return
    if message.text.lower() == '/cancel': bot.reply_to(message, "Sub check cancelled."); return
    try:
        sub_user_id_check = int(message.text.strip())
        if sub_user_id_check <= 0: raise ValueError("ID must be positive")
        if sub_user_id_check in user_subscriptions:
            expiry_dt = user_subscriptions[sub_user_id_check].get('expiry')
            if expiry_dt:
                if expiry_dt > datetime.now():
                    days_left = (expiry_dt - datetime.now()).days
                    bot.reply_to(message, f"✅ User `{sub_user_id_check}` active sub.\nExpires: {expiry_dt:%Y-%m-%d %H:%M:%S} ({days_left} days left).")
                else:
                    bot.reply_to(message, f"⚠️ User `{sub_user_id_check}` expired sub (On: {expiry_dt:%Y-%m-%d %H:%M:%S}).")
                    remove_subscription_db(sub_user_id_check)
            else: bot.reply_to(message, f"⚠️ User `{sub_user_id_check}` in sub list, but expiry missing. Re-add if needed.")
        else: bot.reply_to(message, f"ℹ️ User `{sub_user_id_check}` no active sub record.")
    except ValueError:
        bot.reply_to(message, "⚠️ Invalid ID. Send numerical ID or /cancel.")
        msg = bot.send_message(message.chat.id, "💳 Enter User ID to check, or /cancel.")
        bot.register_next_step_handler(msg, process_check_subscription_id)
    except Exception as e: logger.error(f"Error processing check sub: {e}", exc_info=True); bot.reply_to(message, "Error.")

# ============================================================
# NEW CALLBACK IMPLEMENTATIONS
# ============================================================

def owner_panel_callback(call):
    """Show owner panel via inline button"""
    bot.answer_callback_query(call.id)
    running = sum(1 for k, v in bot_scripts.items()
                  if is_bot_running(v.get('script_owner_id', -1), v.get('file_name', '')))
    text = (
        f"🔧 **Owner Panel**\n\n"
        f"👥 Total Users: {len(active_users)}\n"
        f"🚫 Banned: {len(banned_users)}\n"
        f"🔇 Restricted: {len(restricted_users)}\n"
        f"🟢 Running Scripts: {running}\n"
        f"🔒 Bot: {'Locked 🔒' if bot_locked else 'Unlocked 🔓'}\n"
        f"🏗 Maintenance: {'ON 🔴' if maintenance_mode else 'OFF 🟢'}\n"
    )
    try:
        bot.edit_message_text(text, call.message.chat.id, call.message.message_id,
                              reply_markup=create_owner_panel(), parse_mode='Markdown')
    except Exception as e:
        logger.error(f"Error showing owner panel: {e}")
        bot.send_message(call.message.chat.id, text, reply_markup=create_owner_panel(), parse_mode='Markdown')

def ban_user_init_callback(call):
    bot.answer_callback_query(call.id)
    msg = bot.send_message(call.message.chat.id,
                           "🚫 Enter User ID to ban (optionally add reason after space):\nExample: `12345678 Spam`\n/cancel to abort.",
                           parse_mode='Markdown')
    bot.register_next_step_handler(msg, _process_ban_user)

def unban_user_init_callback(call):
    bot.answer_callback_query(call.id)
    msg = bot.send_message(call.message.chat.id,
                           "✅ Enter User ID to unban:\n/cancel to abort.", parse_mode='Markdown')
    bot.register_next_step_handler(msg, _process_unban_user)

def restrict_user_init_callback(call):
    bot.answer_callback_query(call.id)
    msg = bot.send_message(call.message.chat.id,
                           "🔇 Enter User ID to restrict (optionally add reason):\nExample: `12345678 Spam`\n/cancel to abort.",
                           parse_mode='Markdown')
    bot.register_next_step_handler(msg, _process_restrict_user)

def unrestrict_user_init_callback(call):
    bot.answer_callback_query(call.id)
    msg = bot.send_message(call.message.chat.id,
                           "🔊 Enter User ID to unrestrict:\n/cancel to abort.", parse_mode='Markdown')
    bot.register_next_step_handler(msg, _process_unrestrict_user)

def ban_list_callback(call):
    bot.answer_callback_query(call.id)
    if not banned_users:
        try:
            bot.edit_message_text("📋 No banned users.", call.message.chat.id,
                                  call.message.message_id, reply_markup=create_ban_panel())
        except Exception: pass
        return
    lines = [f"• `{uid}` — {ban_reasons.get(uid, '—')}" for uid in sorted(banned_users)]
    text = "🚫 **Banned Users:**\n\n" + "\n".join(lines[:50])
    if len(banned_users) > 50: text += f"\n... and {len(banned_users)-50} more"
    try:
        bot.edit_message_text(text, call.message.chat.id, call.message.message_id,
                              reply_markup=create_ban_panel(), parse_mode='Markdown')
    except Exception as e:
        logger.error(f"Error showing ban list: {e}")

def restrict_list_callback(call):
    bot.answer_callback_query(call.id)
    if not restricted_users:
        try:
            bot.edit_message_text("📋 No restricted users.", call.message.chat.id,
                                  call.message.message_id, reply_markup=create_ban_panel())
        except Exception: pass
        return
    lines = [f"• `{uid}` — {restrict_reasons.get(uid, '—')}" for uid in sorted(restricted_users)]
    text = "🔇 **Restricted Users:**\n\n" + "\n".join(lines[:50])
    if len(restricted_users) > 50: text += f"\n... and {len(restricted_users)-50} more"
    try:
        bot.edit_message_text(text, call.message.chat.id, call.message.message_id,
                              reply_markup=create_ban_panel(), parse_mode='Markdown')
    except Exception as e:
        logger.error(f"Error showing restrict list: {e}")

def list_all_users_callback(call):
    bot.answer_callback_query(call.id)
    if not active_users:
        bot.send_message(call.message.chat.id, "👥 No users yet."); return
    lines = [f"• `{uid}`" + (" 🚫" if uid in banned_users else "") + (" 🔇" if uid in restricted_users else "")
             for uid in sorted(active_users)]
    text = f"👥 **All Users ({len(active_users)}):**\n\n" + "\n".join(lines[:60])
    if len(active_users) > 60: text += f"\n... and {len(active_users)-60} more"
    text += "\n\n🚫=Banned  🔇=Restricted"
    bot.send_message(call.message.chat.id, text, parse_mode='Markdown')

def stop_all_scripts_callback(call):
    bot.answer_callback_query(call.id, "⏳ Stopping all scripts...")
    stopped = 0
    for key in list(bot_scripts.keys()):
        info = bot_scripts.get(key)
        if info:
            kill_process_tree(info)
            del bot_scripts[key]
            stopped += 1
    bot.send_message(call.message.chat.id, f"🛑 Stopped {stopped} running script(s).")

def system_info_callback(call):
    bot.answer_callback_query(call.id)
    try:
        cpu = psutil.cpu_percent(interval=1)
        mem = psutil.virtual_memory()
        disk = psutil.disk_usage('/')
        uptime_sec = time.time() - psutil.boot_time()
        uptime_str = str(timedelta(seconds=int(uptime_sec)))
        running = len([k for k, v in bot_scripts.items()
                       if is_bot_running(v.get('script_owner_id', -1), v.get('file_name', ''))])
        sysinfo = (
            f"💻 **System Info**\n\n"
            f"🖥 CPU: {cpu}%\n"
            f"🧠 RAM: {mem.used/1024/1024:.0f} MB / {mem.total/1024/1024:.0f} MB ({mem.percent}%)\n"
            f"💾 Disk: {disk.used/1024/1024/1024:.1f} GB / {disk.total/1024/1024/1024:.1f} GB ({disk.percent}%)\n"
            f"⏱ Uptime: {uptime_str}\n"
            f"🐍 Python: {sys.version.split()[0]}\n"
            f"🟢 Running Scripts: {running}\n"
            f"👥 Total Users: {len(active_users)}\n"
        )
        markup = types.InlineKeyboardMarkup()
        markup.add(types.InlineKeyboardButton('🔙 Back to Owner Panel', callback_data='owner_panel'))
        bot.send_message(call.message.chat.id, sysinfo, reply_markup=markup, parse_mode='Markdown')
    except Exception as e:
        bot.send_message(call.message.chat.id, f"❌ Error: {e}")

def toggle_maintenance_callback(call):
    bot.answer_callback_query(call.id)
    global maintenance_mode
    maintenance_mode = not maintenance_mode
    status = "ON 🔴" if maintenance_mode else "OFF 🟢"
    bot.send_message(call.message.chat.id, f"🏗 Maintenance mode is now: **{status}**", parse_mode='Markdown')
    # Refresh owner panel
    try:
        running = sum(1 for k, v in bot_scripts.items()
                      if is_bot_running(v.get('script_owner_id', -1), v.get('file_name', '')))
        text = (
            f"🔧 **Owner Panel**\n\n"
            f"👥 Total Users: {len(active_users)}\n"
            f"🚫 Banned: {len(banned_users)}\n"
            f"🔇 Restricted: {len(restricted_users)}\n"
            f"🟢 Running Scripts: {running}\n"
            f"🔒 Bot: {'Locked 🔒' if bot_locked else 'Unlocked 🔓'}\n"
            f"🏗 Maintenance: {status}\n"
        )
        bot.edit_message_text(text, call.message.chat.id, call.message.message_id,
                              reply_markup=create_owner_panel(), parse_mode='Markdown')
    except Exception: pass

def userinfo_init_callback(call):
    bot.answer_callback_query(call.id)
    msg = bot.send_message(call.message.chat.id, "👁 Enter User ID to get info:\n/cancel to abort.")
    bot.register_next_step_handler(msg, _process_user_info)

def my_info_callback(call):
    bot.answer_callback_query(call.id)
    _logic_my_info(call.message)

def help_menu_callback(call):
    bot.answer_callback_query(call.id)
    user_id = call.from_user.id
    help_text = (
        "🆘 **Help Menu**\n\n"
        "**User Commands:**\n"
        "/start — Start the bot\n"
        "/myid — Show your User ID\n"
        "/myinfo — Show your profile info\n"
        "/checkfiles — View your uploaded files\n"
        "/botspeed — Check bot speed\n"
        "/statistics — View bot statistics\n"
        "/ping — Check latency\n"
        "/online — Check running scripts\n"
        "/sendcommand — Send commands to scripts\n"
    )
    if user_id in admin_ids:
        help_text += (
            "\n**Admin Commands:**\n"
            "/ban <id> [reason] — Ban a user\n"
            "/unban <id> — Unban a user\n"
            "/restrict <id> [reason] — Restrict user uploads\n"
            "/unrestrict <id> — Unrestrict user\n"
            "/banlist — List banned users\n"
            "/restrictlist — List restricted users\n"
            "/broadcast — Broadcast to all users\n"
            "/lockbot — Lock/Unlock the bot\n"
            "/adminpanel — Admin panel\n"
            "/subscriptions — Manage subscriptions\n"
            "/msg <id> <text> — Message a user\n"
            "/userinfo <id> — Get user info\n"
            "/allusers — List all users\n"
        )
    if user_id == OWNER_ID:
        help_text += (
            "\n**Owner Commands:**\n"
            "/panel — Owner panel\n"
            "/clearfiles <id> — Clear user's files\n"
            "/setlimit <id> <n> — Set custom file limit\n"
            "/stopall — Stop ALL running scripts\n"
            "/sysinfo — System info\n"
            "/maintenance — Toggle maintenance mode\n"
            "/promote <id> — Promote to admin\n"
            "/demote <id> — Demote from admin\n"
        )
    try:
        bot.edit_message_text(help_text, call.message.chat.id, call.message.message_id,
                              reply_markup=create_help_menu(user_id), parse_mode='Markdown')
    except Exception:
        bot.send_message(call.message.chat.id, help_text, reply_markup=create_help_menu(user_id), parse_mode='Markdown')

def help_sub_callback(call):
    bot.answer_callback_query(call.id)
    sub = call.data.replace('help_', '')
    msgs = {
        'upload': "📤 **Upload Help**\n\nUpload `.py`, `.js`, or `.zip` files.\nZIP files should contain a main.py or index.js.",
        'files': "📂 **Files Help**\n\nClick on any file to start, stop, restart, delete or view logs.\nFiles run as background processes.",
        'admin': "👑 **Admin Help**\n\nUse /adminpanel for admin options.\nBan, restrict, manage subscriptions, broadcast messages.",
        'sub': "💳 **Subscription Help**\n\nUse /subscriptions to add/remove subscriptions.\nFormat: `<user_id> <days>`",
        'owner': "🔧 **Owner Help**\n\nFull control: ban/unban/restrict/unrestrict, manage all users, stop all scripts, system info, maintenance mode.",
    }
    text = msgs.get(sub, "No help for this topic.")
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton('🔙 Back to Help', callback_data='help_menu'))
    try:
        bot.edit_message_text(text, call.message.chat.id, call.message.message_id,
                              reply_markup=markup, parse_mode='Markdown')
    except Exception:
        bot.send_message(call.message.chat.id, text, reply_markup=markup, parse_mode='Markdown')

def quick_ban_callback(call):
    """Quick ban from user info panel"""
    bot.answer_callback_query(call.id)
    target_id = int(call.data.replace('quick_ban_', ''))
    if target_id in banned_users:
        bot.send_message(call.message.chat.id, f"⚠️ User `{target_id}` already banned.", parse_mode='Markdown'); return
    if ban_user_db(target_id, "Banned via quick action", call.from_user.id):
        bot.send_message(call.message.chat.id, f"🚫 User `{target_id}` has been banned.", parse_mode='Markdown')
        try: bot.send_message(target_id, "🚫 You have been banned from this bot.")
        except Exception: pass
    else:
        bot.send_message(call.message.chat.id, "❌ Failed to ban user.")

def quick_unban_callback(call):
    """Quick unban from user info panel"""
    bot.answer_callback_query(call.id)
    target_id = int(call.data.replace('quick_unban_', ''))
    if target_id not in banned_users:
        bot.send_message(call.message.chat.id, f"⚠️ User `{target_id}` is not banned.", parse_mode='Markdown'); return
    if unban_user_db(target_id):
        bot.send_message(call.message.chat.id, f"✅ User `{target_id}` has been unbanned.", parse_mode='Markdown')
        try: bot.send_message(target_id, "✅ You have been unbanned from this bot!")
        except Exception: pass
    else:
        bot.send_message(call.message.chat.id, "❌ Failed to unban user.")

def quick_restrict_callback(call):
    """Quick restrict from user info panel"""
    bot.answer_callback_query(call.id)
    target_id = int(call.data.replace('quick_restrict_', ''))
    if target_id in restricted_users:
        bot.send_message(call.message.chat.id, f"⚠️ User `{target_id}` already restricted.", parse_mode='Markdown'); return
    if restrict_user_db(target_id, "Restricted via quick action", call.from_user.id):
        bot.send_message(call.message.chat.id, f"🔇 User `{target_id}` has been restricted.", parse_mode='Markdown')
        try: bot.send_message(target_id, "🔇 You have been restricted from uploading files.")
        except Exception: pass
    else:
        bot.send_message(call.message.chat.id, "❌ Failed to restrict user.")

def quick_unrestrict_callback(call):
    """Quick unrestrict from user info panel"""
    bot.answer_callback_query(call.id)
    target_id = int(call.data.replace('quick_unrestrict_', ''))
    if target_id not in restricted_users:
        bot.send_message(call.message.chat.id, f"⚠️ User `{target_id}` is not restricted.", parse_mode='Markdown'); return
    if unrestrict_user_db(target_id):
        bot.send_message(call.message.chat.id, f"🔊 User `{target_id}` has been unrestricted.", parse_mode='Markdown')
        try: bot.send_message(target_id, "🔊 Your upload restriction has been lifted!")
        except Exception: pass
    else:
        bot.send_message(call.message.chat.id, "❌ Failed to unrestrict user.")

def set_limit_init_callback(call):
    bot.answer_callback_query(call.id)
    msg = bot.send_message(call.message.chat.id,
                           "🔢 Enter `<user_id> <limit>` (e.g., `12345678 200`):\n/cancel to abort.",
                           parse_mode='Markdown')
    bot.register_next_step_handler(msg, _process_set_limit)

def clearfiles_init_callback(call):
    bot.answer_callback_query(call.id)
    msg = bot.send_message(call.message.chat.id,
                           "🧹 Enter User ID to clear all their files:\n/cancel to abort.")
    bot.register_next_step_handler(msg, _process_clear_user_files)

def msg_user_init_callback(call):
    bot.answer_callback_query(call.id)
    msg = bot.send_message(call.message.chat.id,
                           "📤 Enter `<user_id> <message>`:\nExample: `12345678 Hello!`\n/cancel to abort.",
                           parse_mode='Markdown')
    bot.register_next_step_handler(msg, _process_msg_user)

def stop_user_scripts_init_callback(call):
    bot.answer_callback_query(call.id)
    msg = bot.send_message(call.message.chat.id,
                           "🛑 Enter User ID to stop all their scripts:\n/cancel to abort.")
    bot.register_next_step_handler(msg, _process_stop_user_scripts)

# --- OpenAI / AI Settings Callbacks ---
def set_openai_key_init_callback(call):
    bot.answer_callback_query(call.id)
    msg = bot.send_message(call.message.chat.id,
                           "🔑 Enter your OpenRouter API key:\n(Get one at openrouter.ai/keys)\n/cancel to abort.")
    bot.register_next_step_handler(msg, _process_set_openai_key)

def _process_set_openai_key(message):
    if message.from_user.id != OWNER_ID: return
    if message.text.lower() == '/cancel':
        bot.reply_to(message, "❌ Cancelled."); return
    global OPENROUTER_API_KEY, AI_SCAN_ENABLED
    key = message.text.strip()
    # OpenRouter keys start with sk-or-v1- or sk-or-
    if not (key.startswith('sk-or-') or key.startswith('sk-')) or len(key) < 20:
        bot.reply_to(message, "⚠️ That doesn't look like a valid OpenRouter key (should start with `sk-or-`).", parse_mode='Markdown')
        msg = bot.send_message(message.chat.id, "🔑 Enter your OpenRouter API key or /cancel:")
        bot.register_next_step_handler(msg, _process_set_openai_key)
        return
    OPENROUTER_API_KEY = key
    AI_SCAN_ENABLED = True
    # Also set as env var for this process
    os.environ['OPENROUTER_API_KEY'] = key
    # Delete the message with the key for security
    try:
        bot.delete_message(message.chat.id, message.message_id)
    except Exception:
        pass
    bot.send_message(message.chat.id,
        "✅ OpenRouter API key saved!\n🤖 AI scanning is now **ENABLED**.\n"
        "🧠 Model: `deepseek/deepseek-v4-flash`\n\n"
        "⚠️ Note: Key is stored in memory only. Re-set after restart or set OPENROUTER_API_KEY env var.",
        parse_mode='Markdown')
    logger.info(f"Owner {message.from_user.id} set OpenRouter API key. AI scanning enabled.")

def disable_ai_scan_callback(call):
    global OPENROUTER_API_KEY, AI_SCAN_ENABLED
    bot.answer_callback_query(call.id)
    OPENROUTER_API_KEY = ''
    AI_SCAN_ENABLED = False
    os.environ['OPENROUTER_API_KEY'] = ''
    bot.send_message(call.message.chat.id, "🔴 AI scanning has been **disabled**.", parse_mode='Markdown')

# --- Host Bot Approval Callbacks ---
def handle_host_bot_approval(call):
    if call.from_user.id != OWNER_ID:
        bot.answer_callback_query(call.id, "Not authorized!"); return

    data = call.data
    if data.startswith('hostapprove_'):
        action = 'approve'
        request_key = data.replace('hostapprove_', '')
    else:
        action = 'reject'
        request_key = data.replace('hostreject_', '')

    if request_key not in pending_files:
        bot.answer_callback_query(call.id, "Request expired or not found!")
        return

    req = pending_files[request_key]
    host_user_id = req['user_id']
    chat_id = req['chat_id']
    token = req['token']
    bot_username = req.get('bot_username', 'unknown')

    if action == 'reject':
        bot.send_message(host_user_id,
            f"❌ Your bot hosting request for **@{bot_username}** was rejected by the owner.",
            parse_mode='Markdown')
        bot.edit_message_text(f"❌ Rejected hosting: @{bot_username}",
                              call.message.chat.id, call.message.message_id)
        del pending_files[request_key]
        bot.answer_callback_query(call.id, "Hosting rejected.")
        return

    # Approve: save to DB
    if save_hosted_bot_db(host_user_id, token, chat_id, bot_username):
        bot.send_message(host_user_id,
            f"✅ Your bot **@{bot_username}** has been approved and is now hosted!\n\n"
            f"💬 Active chat ID: `{chat_id}`\n"
            f"🌐 Bio & description set to our branding.\n\n"
            f"To remove your hosted bot, use '𝐌ʏ 𝐇ᴏsᴛᴇᴅ 𝐁ᴏᴛs 🤖'.",
            parse_mode='Markdown')
        bot.edit_message_text(f"✅ Approved hosting: @{bot_username} for user {host_user_id}",
                              call.message.chat.id, call.message.message_id)
        bot.answer_callback_query(call.id, f"Approved @{bot_username}")
    else:
        bot.answer_callback_query(call.id, "Error saving to DB.", show_alert=True)
        bot.send_message(host_user_id, "❌ Hosting approval failed (DB error). Contact owner.")

    if request_key in pending_files:
        del pending_files[request_key]

def handle_remove_hosted_bot(call):
    user_id = call.from_user.id
    # Extract partial token key from callback data
    partial_token = call.data.replace('remove_hosted_', '')

    # Find the full token by partial match
    full_token = None
    for token in list(hosted_bots.keys()):
        if token[:20] == partial_token:
            full_token = token
            break

    if not full_token:
        bot.answer_callback_query(call.id, "Bot not found!", show_alert=True); return

    info = hosted_bots.get(full_token)
    if not info:
        bot.answer_callback_query(call.id, "Bot not found!", show_alert=True); return

    # Only owner or the hosting user can remove
    if user_id != OWNER_ID and user_id != info['host_user_id']:
        bot.answer_callback_query(call.id, "⚠️ Not your bot!", show_alert=True); return

    bot_username = info.get('bot_username', 'unknown')
    remove_hosted_bot_db(full_token)
    bot.answer_callback_query(call.id, f"✅ @{bot_username} removed from hosting.")
    try:
        bot.edit_message_text(f"🗑️ Bot @{bot_username} has been removed from hosting.",
                              call.message.chat.id, call.message.message_id)
    except Exception:
        bot.send_message(call.message.chat.id, f"🗑️ Bot @{bot_username} removed from hosting.")

def _process_stop_user_scripts(message):
    if message.from_user.id not in admin_ids: return
    if message.text.lower() == '/cancel':
        bot.reply_to(message, "❌ Cancelled."); return
    try:
        target_id = int(message.text.strip())
        stopped = 0
        for key in list(bot_scripts.keys()):
            info = bot_scripts.get(key)
            if info and info.get('script_owner_id') == target_id:
                kill_process_tree(info)
                del bot_scripts[key]
                stopped += 1
        bot.reply_to(message, f"🛑 Stopped {stopped} script(s) for user `{target_id}`.", parse_mode='Markdown')
    except ValueError:
        bot.reply_to(message, "⚠️ Invalid user ID.")

# --- Cleanup Function ---
def cleanup():
    logger.warning("Shutdown. Cleaning up processes...")
    script_keys_to_stop = list(bot_scripts.keys()) 
    if not script_keys_to_stop: logger.info("No scripts running. Exiting."); return
    logger.info(f"Stopping {len(script_keys_to_stop)} scripts...")
    for key in script_keys_to_stop:
        if key in bot_scripts: logger.info(f"Stopping: {key}"); kill_process_tree(bot_scripts[key])
        else: logger.info(f"Script {key} already removed.")
    logger.warning("Cleanup finished.")
atexit.register(cleanup)

# --- Main Execution ---
if __name__ == '__main__':
    logger.info("="*40 + "\n🤖 Bot Starting Up...\n" + f"🐍 Python: {sys.version.split()[0]}\n" +
                f"🔧 Base Dir: {BASE_DIR}\n📁 Upload Dir: {UPLOAD_BOTS_DIR}\n" +
                f"📊 Data Dir: {IROTECH_DIR}\n🔑 Owner ID: {OWNER_ID}\n🛡️ Admins: {admin_ids}\n" + "="*40)
    keep_alive()
    logger.info("🚀 Starting polling...")
    while True:
        try:
            bot.infinity_polling(logger_level=logging.INFO, timeout=60, long_polling_timeout=30)
        except requests.exceptions.ReadTimeout: logger.warning("Polling ReadTimeout. Restarting in 5s..."); time.sleep(5)
        except requests.exceptions.ConnectionError as ce: logger.error(f"Polling ConnectionError: {ce}. Retrying in 15s..."); time.sleep(15)
        except Exception as e:
            logger.critical(f"💥 Unrecoverable polling error: {e}", exc_info=True)
            logger.info("Restarting polling in 30s due to critical error..."); time.sleep(30)
        finally: logger.warning("Polling attempt finished. Will restart if in loop."); time.sleep(1)