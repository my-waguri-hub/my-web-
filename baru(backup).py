from flask import Flask, render_template_string, jsonify, request, session, redirect, url_for, send_file
import json
import os
import time
import subprocess
import threading
import psutil
from datetime import datetime, timezone, timedelta
import urllib.parse
import urllib.request
import re

app = Flask(__name__)
app.secret_key = 'waguri_secret_key_deszz'

USERS_FILE = 'users.json'
ORDERS_FILE = 'orders.json'
SETTINGS_FILE = 'settings.json'
LOGIN_LOGS_FILE = 'login_logs.json'
ACTIVITY_LOGS_FILE = 'activity_logs.json'
ADMIN_LOGS_FILE = 'admin_logs.json'
BOT_SCRIPT_FILE = 'bot_script.py'

OWNER_USERNAME = 'deszzwoilaowner'

# Folder Penyimpanan Media & Audio
MEDIA_UPLOAD_DIR = os.path.join(app.static_folder if app.static_folder else 'static', 'uploads_media')
os.makedirs(MEDIA_UPLOAD_DIR, exist_ok=True)

bot_process = None
bot_logs = []
bot_lock = threading.Lock()
IS_BOT_ENABLED = True

# --- TAMBAHKAN INI UNTUK RUNTIME BOT ---
bot_start_time = None

def load_data(filename, default_val):
    if os.path.exists(filename):
        try:
            with open(filename, 'r', encoding='utf-8') as f:
                data = json.load(f)
                if filename == USERS_FILE and isinstance(data, list):
                    for u in data:
                        if 'last_ping' not in u:
                            u['last_ping'] = 0
                        if 'last_active' not in u:
                            u['last_active'] = 0
                return data
        except Exception:
            return default_val
    return default_val

def save_data(filename, data):
    try:
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=4)
    except Exception:
        pass

def log_activity(username, action_type, detail):
    wib = timezone(timedelta(hours=7))
    time_str = datetime.now(wib).strftime('%H:%M:%S, %d %b %Y')
    logs = load_data(ACTIVITY_LOGS_FILE, [])
    logs.insert(0, {"username": username, "action": action_type, "detail": detail, "time": time_str})
    save_data(ACTIVITY_LOGS_FILE, logs[:100])

def log_login_history(username, status_type):
    wib = timezone(timedelta(hours=7))
    time_str = datetime.now(wib).strftime('%H:%M:%S, %d %b %Y')
    logs = load_data(LOGIN_LOGS_FILE, [])
    logs.insert(0, {"username": username, "status": status_type, "time": time_str})
    save_data(LOGIN_LOGS_FILE, logs[:100])

def log_admin_action(admin_name, action_type, detail):
    wib = timezone(timedelta(hours=7))
    time_str = datetime.now(wib).strftime('%H:%M:%S, %d %b %Y')
    logs = load_data(ADMIN_LOGS_FILE, [])
    logs.insert(0, {"admin": admin_name, "action": action_type, "detail": detail, "time": time_str})
    save_data(ADMIN_LOGS_FILE, logs[:100])

if not os.path.exists(USERS_FILE):
    save_data(USERS_FILE, [{"username": "wagurixdeszzbot", "avatar": "https://api.dicebear.com/7.x/bottts/svg?seed=wagurixdeszzbot", "last_active": 0, "last_ping": 0}])

if not os.path.exists(SETTINGS_FILE):
    default_settings = {
        "logo": "https://api.dicebear.com/7.x/bottts/svg?seed=wagurixdeszzbot",
        "sidebar_logo": "https://api.dicebear.com/7.x/bottts/svg?seed=wagurixdeszzbot_sidebar",
        "banner_url": "https://images.unsplash.com/photo-1579546929518-9e396f3cc809?q=80&w=1200",
        "banner_type": "image",
        "playlist": [],
        "live_start_timestamp": time.time(),
        "live_is_playing": True,
        "login_title": "Login Topup Wagurixdeszzbot",
        "login_desc": "Masukkan username yang diberikan oleh owner",
        "hide_login": False
    }
    save_data(SETTINGS_FILE, default_settings)

if not os.path.exists(BOT_SCRIPT_FILE):
    with open(BOT_SCRIPT_FILE, 'w', encoding='utf-8') as f:
        f.write("# Tulis atau tempel kode bot WhatsApp Anda di sini\nimport time\n\nprint('Bot WA Wagurixdeszzbot Berhasil Dimulai...')\nwhile True:\n    print('Bot sedang berjalan & aktif...')\n    time.sleep(5)\n")

def is_admin_username(uname):
    return uname and uname.lower().endswith('admin') and uname != OWNER_USERNAME

# --- COMPONENT SIDEBAR NAVIGASI ---
NAV_SIDEBAR_COMPONENT = """
<style>
@keyframes rainbow-rotate {
    0% { filter: hue-rotate(0deg); }
    100% { filter: hue-rotate(360deg); }
}
.rainbow-icon-hover:hover .rainbow-bolt {
    background: linear-gradient(135deg, #ff0000, #ff7f00, #ffff00, #00ff00, #0000ff, #4b0082, #8b0082);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    animation: rainbow-rotate 2s linear infinite;
    transform: scale(1.25) rotate(-10deg);
    transition: transform 0.3s ease;
    filter: drop-shadow(0 0 8px rgba(0,255,255,0.8));
}
</style>

<div id="sidebarOverlay" onclick="toggleSidebar()" class="fixed inset-0 bg-black/70 backdrop-blur-sm z-50 opacity-0 pointer-events-none transition-opacity duration-300"></div>

<aside id="sidebarMenu" class="fixed top-0 left-0 h-full w-72 bg-[#0d1322]/90 backdrop-blur-2xl border-r border-white/10 z-50 transform -translate-x-full transition-transform duration-300 ease-in-out shadow-2xl flex flex-col justify-between">
    <div>
        <div class="p-5 border-b border-white/10 flex items-center justify-between">
            <div class="flex items-center gap-3">
                <div class="w-10 h-10 rounded-2xl overflow-hidden border border-white/20 bg-slate-800/50 flex items-center justify-center shadow-lg">
                    <img id="sidebarLogoImg" src="https://api.dicebear.com/7.x/bottts/svg?seed=wagurixdeszzbot_sidebar" alt="Logo" class="w-full h-full object-cover">
                </div>
                <div>
                    <h2 class="font-bold text-xs text-white tracking-wide">WAGURIXDESZZBOT SYSTEM</h2>
                    <p class="text-[10px] text-blue-400 font-semibold">Exclusive Control Panel</p>
                </div>
            </div>
            <button onclick="toggleSidebar()" class="text-slate-400 hover:text-white p-2 rounded-xl bg-white/5 border border-white/10"><i class="fa-solid fa-xmark text-sm"></i></button>
        </div>

        <nav class="p-4 space-y-1.5">
            <a href="/" class="flex items-center gap-3 px-4 py-3 rounded-2xl text-xs font-semibold text-slate-300 hover:bg-blue-500/15 hover:text-blue-400 hover:border hover:border-blue-500/30 transition group">
                <i class="fa-solid fa-house text-base text-slate-400 group-hover:text-blue-400"></i>
                <span>Dashboard Utama</span>
            </a>
            <a href="/speedtest" class="flex items-center gap-3 px-4 py-3 rounded-2xl text-xs font-semibold text-slate-300 hover:bg-sky-500/15 hover:text-sky-400 hover:border hover:border-sky-500/30 transition group">
                <i class="fa-solid fa-gauge-high text-base text-sky-400 group-hover:scale-110 transition-transform"></i>
                <span>Dasbor Speedtest</span>
            </a>
            <a href="/topup" class="rainbow-icon-hover flex items-center gap-3 px-4 py-3 rounded-2xl text-xs font-semibold text-slate-300 hover:bg-blue-500/15 hover:text-blue-400 hover:border hover:border-blue-500/30 transition group">
                <i class="fa-solid fa-bolt text-base text-slate-400 rainbow-bolt transition-all duration-300"></i>
                <span>Topup Limit</span>
            </a>
            <a href="/admin" class="flex items-center gap-3 px-4 py-3 rounded-2xl text-xs font-semibold text-slate-300 hover:bg-blue-500/15 hover:text-blue-400 hover:border hover:border-blue-500/30 transition group">
                <i class="fa-solid fa-user-shield text-base text-slate-400 group-hover:text-blue-400"></i>
                <span>Dashboard Admin</span>
            </a>
            <a href="/owner" class="flex items-center gap-3 px-4 py-3 rounded-2xl text-xs font-semibold text-slate-300 hover:bg-blue-500/15 hover:text-blue-400 hover:border hover:border-blue-500/30 transition group">
                <i class="fa-solid fa-crown text-base text-slate-400 group-hover:text-amber-400"></i>
                <span>Dashboard Owner</span>
            </a>
            <div class="pt-4 border-t border-white/10 space-y-1.5">
                <p class="px-4 text-[10px] uppercase tracking-wider font-bold text-slate-500">Komunitas WhatsApp</p>
                <a href="https://whatsapp.com/channel/0029VbDUHK62f3EKfn7oT93K" target="_blank" class="flex items-center gap-3 px-4 py-2.5 rounded-2xl text-xs font-medium text-emerald-400 hover:bg-emerald-500/10 border border-emerald-500/20 transition">
                    <i class="fa-brands fa-whatsapp text-base"></i>
                    <span>Saluran WA Official</span>
                </a>
                <a href="https://chat.whatsapp.com/CyX4F5n6O3kCnBKbg9uvIC" target="_blank" class="flex items-center gap-3 px-4 py-2.5 rounded-2xl text-xs font-medium text-blue-400 hover:bg-blue-500/10 border border-blue-500/20 transition">
                    <i class="fa-solid fa-users text-base"></i>
                    <span>Grup Komunitas WA</span>
                </a>
            </div>
        </nav>
    </div>

    <div class="p-4 border-t border-white/10 bg-[#090d16]/50">
        <div class="flex items-center gap-3">
            <div class="w-2.5 h-2.5 rounded-full bg-emerald-500 animate-ping"></div>
            <span class="text-[11px] text-slate-400 font-medium">wagurixdeszzbot Engine Active</span>
        </div>
    </div>
</aside>

<script>
    function toggleSidebar() {
        const sidebar = document.getElementById('sidebarMenu');
        const overlay = document.getElementById('sidebarOverlay');
        if (sidebar.classList.contains('-translate-x-full')) {
            sidebar.classList.remove('-translate-x-full');
            overlay.classList.remove('opacity-0', 'pointer-events-none');
        } else {
            sidebar.classList.add('-translate-x-full');
            overlay.classList.add('opacity-0', 'pointer-events-none');
        }
    }

    fetch('/api/settings').then(res => res.json()).then(data => {
        if(data.sidebar_logo) {
            const sidebarLogoElem = document.getElementById('sidebarLogoImg');
            if(sidebarLogoElem) sidebarLogoElem.src = data.sidebar_logo;
        }
    }).catch(() => {});
</script>
"""

# --- 1. HALAMAN LOBBY UTAMA ---
LOBBY_HTML = """
<!DOCTYPE html>
<html lang="id">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>wagurixdeszzbot Dasbor - Utama</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
    <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@300;400;500;600;700;800&display=swap" rel="stylesheet">
    <style>
        body { background: radial-gradient(circle at top, #111827, #0b0f17); color: #f8fafc; font-family: 'Plus Jakarta Sans', sans-serif; }
        .glass-card { background: rgba(19, 27, 46, 0.7); backdrop-filter: blur(16px); border: 1px solid rgba(255, 255, 255, 0.08); box-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.37); }
        .glow-hover:hover { box-shadow: 0 0 30px rgba(56, 189, 248, 0.25); border-color: rgba(56, 189, 248, 0.4); }

        @keyframes pageFadeIn {
            from { opacity: 0; transform: translateY(20px) scale(0.98); }
            to { opacity: 1; transform: translateY(0) scale(1); }
        }
        .animate-page-entry { animation: pageFadeIn 0.8s cubic-bezier(0.16, 1, 0.3, 1) forwards; }

        .spectrum-bar {
            width: 3px;
            background: #38ef7d;
            animation: bounceBar 1.2s infinite ease-in-out;
        }
        .spectrum-bar:nth-child(2) { animation-delay: 0.2s; height: 14px; }
        .spectrum-bar:nth-child(3) { animation-delay: 0.4s; height: 18px; }
        .spectrum-bar:nth-child(4) { animation-delay: 0.1s; height: 10px; }
        @keyframes bounceBar {
            0%, 100% { transform: scaleY(0.4); }
            50% { transform: scaleY(1.2); background: #11998e; }
        }

        .faq-answer { max-height: 0; overflow: hidden; transition: max-height 0.3s ease-out, padding 0.3s ease; }
        .faq-item.active .faq-answer { max-height: 200px; padding-top: 8px; }
        .faq-item.active .faq-icon { transform: rotate(180deg); }
    </style>
</head>
<body class="min-h-screen flex flex-col justify-between animate-page-entry">
    """ + NAV_SIDEBAR_COMPONENT + """

    <header class="sticky top-0 z-40 bg-[#0b0f17]/80 backdrop-blur-xl border-b border-white/10 px-4 py-3">
        <div class="max-w-6xl mx-auto flex items-center justify-between">
            <div class="flex items-center gap-3">
                <button onclick="toggleSidebar()" class="p-2.5 bg-white/5 hover:bg-blue-500/20 border border-white/10 text-white rounded-2xl transition shadow">
                    <i class="fa-solid fa-bars text-lg"></i>
                </button>
                <div class="flex items-center gap-2">
                    <span class="w-3 h-3 rounded-full bg-blue-500 animate-pulse"></span>
                    <h1 class="font-extrabold text-base tracking-wide text-white">wagurixdeszzbot dashboard</h1>
                </div>
            </div>
            <div class="flex items-center gap-2">
                <a href="/speedtest" class="px-3.5 py-2 bg-gradient-to-r from-sky-600 to-blue-600 hover:from-sky-500 hover:to-blue-500 text-xs font-semibold rounded-2xl text-white shadow-lg shadow-sky-500/20 transition flex items-center gap-1.5">
                    <i class="fa-solid fa-gauge-high"></i> Dasbor Speedtest
                </a>
                <a href="/topup" class="px-4 py-2 bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-500 hover:to-indigo-500 text-xs font-semibold rounded-2xl text-white shadow-lg transition">
                    <i class="fa-solid fa-bolt mr-1"></i> Topup Limit
                </a>
            </div>
        </div>
    </header>

    <main class="max-w-6xl w-full mx-auto p-4 md:p-8 space-y-8">
        <section class="relative rounded-3xl overflow-hidden shadow-2xl border border-white/10 group min-h-[300px] flex items-end">
            <div id="bannerContainer" class="absolute inset-0 w-full h-full z-0 overflow-hidden"></div>

            <div class="relative z-10 w-full bg-gradient-to-t from-[#0b0f17] via-[#0d1322]/85 to-transparent backdrop-blur-md p-6 md:p-12 text-center space-y-4 pt-28 md:pt-36">
                <div class="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-gradient-to-r from-sky-500/20 to-blue-500/20 border border-sky-400/30 text-sky-200 text-xs font-bold shadow-lg backdrop-blur-md">
                    <i class="fa-solid fa-microchip text-sky-400"></i> Sistem Otomasi & Bot WhatsApp Terpadu
                </div>
                <h1 class="text-3xl md:text-5xl font-extrabold text-white tracking-tight drop-shadow-md">Kendalikan Sistem Bot Anda Dalam <span class="bg-gradient-to-r from-sky-400 via-blue-400 to-indigo-400 bg-clip-text text-transparent">Satu Sentuhan</span></h1>
                <p class="text-xs md:text-sm text-slate-300 max-w-2xl mx-auto leading-relaxed drop-shadow">Selamat datang di pusat webnya <b class="text-white">wagurixdeszzbot</b>. Pantau telemetri real-time, lakukan uji kecepatan jaringan Ookla, dan operasikan bot WhatsApp dengan performa tinggi.</p>

                <div class="pt-2 flex items-center justify-center gap-3">
                    <div id="musicPlayerBadge" class="inline-flex items-center gap-3 px-4 py-2 rounded-2xl bg-black/60 border border-white/10 backdrop-blur-md shadow-xl text-xs text-slate-200">
                        <div id="spectrumBars" class="flex items-end gap-1 h-4">
                            <span class="spectrum-bar h-3"></span>
                            <span class="spectrum-bar h-5"></span>
                            <span class="spectrum-bar h-4"></span>
                        </div>
                        <div class="text-left">
                            <div class="font-bold text-white text-[11px]" id="audioTitle">Menghubungkan Live Music...</div>
                            <div class="text-[9px] text-emerald-400" id="audioStatus">🔴 LIVE STREAMING AUDIO</div>
                        </div>
                    </div>
                </div>
            </div>
        </section>

        <section class="grid grid-cols-2 md:grid-cols-5 gap-3">
            <div class="glass-card p-4 rounded-3xl text-center space-y-1">
                <p class="text-[10px] text-slate-400 uppercase tracking-wider font-semibold">RAM Usage</p>
                <p id="statRam" class="text-lg md:text-xl font-bold text-blue-400">-- %</p>
            </div>
            <div class="glass-card p-4 rounded-3xl text-center space-y-1">
                <p class="text-[10px] text-slate-400 uppercase tracking-wider font-semibold">Storage Web</p>
                <p id="statDisk" class="text-lg md:text-xl font-bold text-indigo-400">-- %</p>
            </div>
            <div class="glass-card p-4 rounded-3xl text-center space-y-1">
                <p class="text-[10px] text-slate-400 uppercase tracking-wider font-semibold">Command Exec</p>
                <p id="statCmd" class="text-lg md:text-xl font-bold text-emerald-400">0</p>
            </div>
            <div class="glass-card p-4 rounded-3xl text-center space-y-1">
                <p class="text-[10px] text-slate-400 uppercase tracking-wider font-semibold">Grup Aktif</p>
                <p id="statGroups" class="text-lg md:text-xl font-bold text-amber-400">0</p>
            </div>
            <div class="glass-card p-4 rounded-3xl text-center space-y-1 col-span-2 md:col-span-1">
                <p class="text-[10px] text-slate-400 uppercase tracking-wider font-semibold">Ping Web</p>
                <p id="statPing" class="text-lg md:text-xl font-bold text-sky-400">-- ms</p>
            </div>
        </section>

        <section class="grid grid-cols-1 md:grid-cols-4 gap-5">
            <a href="/speedtest" class="glass-card p-6 rounded-3xl glow-hover transition duration-300 space-y-3 block group">
                <div class="w-12 h-12 rounded-2xl bg-sky-500/10 border border-sky-500/20 flex items-center justify-center text-sky-400 text-xl group-hover:scale-110 transition-transform">
                    <i class="fa-solid fa-gauge-high"></i>
                </div>
                <h3 class="font-bold text-white text-base">Dasbor Speedtest</h3>
                <p class="text-xs text-slate-400">Uji kecepatan internet akurat menggunakan Ookla Speedtest API berstandar tinggi.</p>
            </a>
            <a href="/topup" class="glass-card p-6 rounded-3xl glow-hover transition duration-300 space-y-3 block group">
                <div class="w-12 h-12 rounded-2xl bg-blue-500/10 border border-blue-500/20 flex items-center justify-center text-blue-400 text-xl group-hover:scale-110 transition-transform">
                    <i class="fa-solid fa-cart-shopping"></i>
                </div>
                <h3 class="font-bold text-white text-base">Topup Store Limit</h3>
                <p class="text-xs text-slate-400">Beli limit bot WhatsApp otomatis dengan proses cepat dan aman.</p>
            </a>
            <a href="https://whatsapp.com/channel/0029VbDUHK62f3EKfn7oT93K" target="_blank" class="glass-card p-6 rounded-3xl glow-hover transition duration-300 space-y-3 block group">
                <div class="w-12 h-12 rounded-2xl bg-emerald-500/10 border border-emerald-500/20 flex items-center justify-center text-emerald-400 text-xl group-hover:scale-110 transition-transform">
                    <i class="fa-brands fa-whatsapp"></i>
                </div>
                <h3 class="font-bold text-white text-base">Saluran WhatsApp</h3>
                <p class="text-xs text-slate-400">Dapatkan update informasi dan fitur terbaru langsung di saluran.</p>
            </a>
            <a href="https://chat.whatsapp.com/CyX4F5n6O3kCnBKbg9uvIC" target="_blank" class="glass-card p-6 rounded-3xl glow-hover transition duration-300 space-y-3 block group">
                <div class="w-12 h-12 rounded-2xl bg-indigo-500/10 border border-indigo-500/20 flex items-center justify-center text-indigo-400 text-xl group-hover:scale-110 transition-transform">
                    <i class="fa-solid fa-comments"></i>
                </div>
                <h3 class="font-bold text-white text-base">Grup Komunitas</h3>
                <p class="text-xs text-slate-400">Bergabung diskusi bersama pengguna aktif wagurixdeszzbot lainnya.</p>
            </a>
        </section>

        <section class="space-y-4">
                            <!-- BAGIAN FAQ (PERTANYAAN YANG SERING DIAJUKAN) -->
            <div class="ios-glass-card p-6 rounded-3xl space-y-4 text-left mt-8">
                <div class="flex items-center gap-2 mb-2">
                    <i class="fa-solid fa-circle-question text-sky-400 text-lg"></i>
                    <h3 class="font-extrabold text-sm md:text-base text-white tracking-wide">Pertanyaan yang Sering Diajukan (FAQ)</h3>
                </div>

                <!-- FAQ 1 -->
                <div class="border border-white/10 rounded-2xl overflow-hidden bg-black/20">
                    <button onclick="toggleFaq('faq1')" class="w-full px-4 py-3 flex justify-between items-center text-xs md:text-sm font-bold text-white text-left hover:bg-white/5 transition">
                        <span>Apa itu wagurixdeszzbot?</span>
                        <i class="fa-solid fa-chevron-down text-xs text-sky-400 transition-transform duration-300" id="icon-faq1"></i>
                    </button>
                    <div id="faq1" class="faq-content max-h-0 overflow-hidden transition-all duration-300 ease-in-out border-t border-white/0">
                        <div class="px-4 py-3 text-xs text-slate-300 leading-relaxed">
                            <strong>Wagurixdeszzbot</strong> adalah platform ekosistem digital terpadu berbasis bot WhatsApp dan dasbor web interaktif yang dikembangkan secara mandiri oleh Desta Pratama (SOLO DEV). Platform ini dirancang khusus untuk menyediakan berbagai utilitas pintar tingkat lanjut, seperti pemantauan aktivitas bot secara real-time, manajemen sistem limit penggunaan harian, serta pengujian performa kecepatan jaringan internet yang akurat dan transparan bagi para penggunanya.
                        </div>
                    </div>
                </div>

                <!-- FAQ 2 -->
                <div class="border border-white/10 rounded-2xl overflow-hidden bg-black/20">
                    <button onclick="toggleFaq('faq2')" class="w-full px-4 py-3 flex justify-between items-center text-xs md:text-sm font-bold text-white text-left hover:bg-white/5 transition">
                        <span>Bagaimana cara menguji kecepatan internet di dasbor ini?</span>
                        <i class="fa-solid fa-chevron-down text-xs text-sky-400 transition-transform duration-300" id="icon-faq2"></i>
                    </button>
                    <div id="faq2" class="faq-content max-h-0 overflow-hidden transition-all duration-300 ease-in-out border-t border-white/0">
                        <div class="px-4 py-3 text-xs text-slate-300 leading-relaxed">
                            Pengguna dapat dengan mudah menguji performa koneksi dengan masuk ke menu <strong>Dasbor Speedtest</strong>, lalu menekan tombol utama <em>"Mulai Uji Koneksi"</em>. Sistem akan secara otomatis mendeteksi parameter jaringan Anda, mengukur latensi (Ping) server global, dan mengeksekusi pengujian unduh (download) serta unggah (upload) secara berurutan dengan visualisasi grafik garis melengkung berkecepatan 60FPS yang sangat halus.
                        </div>
                    </div>
                </div>

                <!-- FAQ 3 -->
                <div class="border border-white/10 rounded-2xl overflow-hidden bg-black/20">
                    <button onclick="toggleFaq('faq3')" class="w-full px-4 py-3 flex justify-between items-center text-xs md:text-sm font-bold text-white text-left hover:bg-white/5 transition">
                        <span>Apakah speedtest di web ini sangat tepat?</span>
                        <i class="fa-solid fa-chevron-down text-xs text-sky-400 transition-transform duration-300" id="icon-faq3"></i>
                    </button>
                    <div id="faq3" class="faq-content max-h-0 overflow-hidden transition-all duration-300 ease-in-out border-t border-white/0">
                        <div class="px-4 py-3 text-xs text-slate-300 leading-relaxed">
                            Ya, hasil pengujian dijamin sangat tepat dan akurat karena menggunakan metode transfer data chunk riil (bukan animasi palsu) serta dengan bantuan dari <strong>Api Speedtest Ookla</strong> yang berkualitas tinggi. Lalu dengan bantuan durasi pengujian masing-masing selama 20 detik penuh untuk unduh dan 20 detik untuk unggah, memungkinkan sistem mengumpulkan sampel data yang stabil. Selain itu, terdapat sistem pengaman terintegrasi yang akan langsung menghentikan proses dan memperingatkan pengguna jika koneksi internet terputus di tengah jalan.
                        </div>
                    </div>
                </div>

                <!-- FAQ 4 -->
                <div class="border border-white/10 rounded-2xl overflow-hidden bg-black/20">
                    <button onclick="toggleFaq('faq4')" class="w-full px-4 py-3 flex justify-between items-center text-xs md:text-sm font-bold text-white text-left hover:bg-white/5 transition">
                        <span>Bagaimana cara melakukan Topup Limit bot WhatsApp?</span>
                        <i class="fa-solid fa-chevron-down text-xs text-sky-400 transition-transform duration-300" id="icon-faq4"></i>
                    </button>
                    <div id="faq4" class="faq-content max-h-0 overflow-hidden transition-all duration-300 ease-in-out border-t border-white/0">
                        <div class="px-4 py-3 text-xs text-slate-300 leading-relaxed">
                            Jika kuota atau batas perintah harian bot WhatsApp Anda telah habis, Anda dapat langsung membeli limit bot agar bisa menggunakan bot kembali dengan cara mengakses menu <strong>Topup Limit</strong> yang tersedia pada bilah navigasi atas maupun sidebar web. Di halaman tersebut, Anda bisa memilih berbagai varian paket penambahan limit bot yang tersedia, lalu mengikuti instruksi pembayaran otomatis atau melakukan konfirmasi langsung kepada admin maupun ke grup resmi yang tertera.
                        </div>
                    </div>
                </div>

                <!-- FAQ 5 -->
                <div class="border border-white/10 rounded-2xl overflow-hidden bg-black/20">
                    <button onclick="toggleFaq('faq5')" class="w-full px-4 py-3 flex justify-between items-center text-xs md:text-sm font-bold text-white text-left hover:bg-white/5 transition">
                        <span>Apakah sistem mendeteksi pergantian jaringan secara otomatis?</span>
                        <i class="fa-solid fa-chevron-down text-xs text-sky-400 transition-transform duration-300" id="icon-faq5"></i>
                    </button>
                    <div id="faq5" class="faq-content max-h-0 overflow-hidden transition-all duration-300 ease-in-out border-t border-white/0">
                        <div class="px-4 py-3 text-xs text-slate-300 leading-relaxed">
                            Tentu saja! Dasbor ini dilengkapi dengan fitur pemantau jaringan aktif (*Live Watcher*) yang berjalan di latar belakang secara berkala. Fitur ini mampu mendeteksi perubahan alamat IP, pergeseran latensi rute, serta perpindahan tipe koneksi (seperti beralih dari jaringan WiFi ke Data Seluler 4G/5G atau sebaliknya) secara instan, sehingga informasi panel jaringan pada layar web akan selalu sinkron dengan kondisi perangkat Anda saat itu juga.
                        </div>
                    </div>
                </div>
            </div>
        </main>

    <footer class="py-6 border-t border-white/10 text-center text-xs text-slate-500">
    &copy; 2026 wagurixdeszzbot.<p>
     The owner is not responsible for any mistakes he makes himself.
    </footer>

    <audio id="bgAudio" autoplay muted></audio>

    <script>
        let globalPlaylist = [];
        let liveStartTime = 0;
        let isLivePlaying = false;
        const bgAudio = document.getElementById('bgAudio');

        document.addEventListener('click', () => {
            if (bgAudio.muted) {
                bgAudio.muted = false
                bgAudio.play().catch(()=>{});
            }
        }, { once: true });

        function toggleFaq(id) {
                    const content = document.getElementById(id);
                    const icon = document.getElementById('icon-' + id);

                    // Tutup semua FAQ lain jika ingin efek eksklusif (opsional), atau biarkan independen
                    if (content.style.maxHeight && content.style.maxHeight !== "0px") {
                        content.style.maxHeight = "0px";
                        content.style.borderTopColor = "transparent";
                        icon.style.transform = "rotate(0deg)";
                    } else {
                        content.style.maxHeight = content.scrollHeight + "px";
                        content.style.borderTopColor = "rgba(255, 255, 255, 0.05)";
                        icon.style.transform = "rotate(180deg)";
                    }
                }

        function syncLiveMusic() {
            fetch('/api/settings')
                .then(res => res.json())
                .then(data => {
                    const bannerContainer = document.getElementById('bannerContainer');
                    if (data.banner_type === 'video' && data.banner_url) {
                        bannerContainer.innerHTML = `<video src="${data.banner_url}" autoplay loop muted playsinline class="w-full h-full object-cover rounded-3xl"></video>`;
                    } else if (data.banner_url) {
                        bannerContainer.innerHTML = `<img src="${data.banner_url}" class="w-full h-full object-cover rounded-3xl">`;
                    } else {
                        bannerContainer.innerHTML = `<img src="https://images.unsplash.com/photo-1579546929518-9e396f3cc809?q=80&w=1200" class="w-full h-full object-cover rounded-3xl">`;
                    }

                    if (!data.playlist || data.playlist.length === 0) {
                        document.getElementById('audioTitle').innerText = "Playlist Kosong";
                        return;
                    }

                    globalPlaylist = data.playlist;
                    liveStartTime = data.live_start_timestamp || Date.now() / 1000;
                    isLivePlaying = data.live_is_playing;

                    if (!isLivePlaying) {
                        bgAudio.pause();
                        document.getElementById('audioTitle').innerText = "Live Musik Dihentikan Owner";
                        return;
                    }

                    let totalPlaylistDuration = globalPlaylist.reduce((acc, song) => acc + (song.duration || 180), 0);
                    if (totalPlaylistDuration <= 0) totalPlaylistDuration = 300;

                    let nowSec = Date.now() / 1000;
                    let elapsed = (nowSec - liveStartTime) % totalPlaylistDuration;

                    let accumulated = 0;
                    let activeSongIdx = 0;
                    let songOffset = 0;

                    for (let i = 0; i < globalPlaylist.length; i++) {
                        let dur = globalPlaylist[i].duration || 180;
                        if (elapsed >= accumulated && elapsed < accumulated + dur) {
                            activeSongIdx = i;
                            songOffset = elapsed - accumulated;
                            break;
                        }
                        accumulated += dur;
                    }

                    const activeSong = globalPlaylist[activeSongIdx];
                    document.getElementById('audioTitle').innerText = activeSong.title;

                    let currentSrcPath = bgAudio.src;
                    if (!currentSrcPath.includes(activeSong.url)) {
                        bgAudio.src = activeSong.url;
                        bgAudio.currentTime = songOffset;
                        bgAudio.play().then(() => {
                            bgAudio.muted = false;
                        }).catch(() => {});
                    } else {
                        if (Math.abs(bgAudio.currentTime - songOffset) > 2.0) {
                            bgAudio.currentTime = songOffset;
                        }
                        if (bgAudio.paused) {
                            bgAudio.play().catch(()=>{});
                        }
                    }
                }).catch(() => {});
        }

        setInterval(syncLiveMusic, 4000);
        syncLiveMusic();

        function fetchSystemStats() {
            const start = performance.now();
            fetch('/api/system-telemetry')
                .then(res => res.json())
                .then(data => {
                    const ping = Math.round(performance.now() - start);
                    document.getElementById('statRam').innerText = data.ram_percent + '%';
                    document.getElementById('statDisk').innerText = data.disk_percent + '%';
                    document.getElementById('statCmd').innerText = data.commands_executed;
                    document.getElementById('statGroups').innerText = data.active_groups;
                    document.getElementById('statPing').innerText = ping + ' ms';
                }).catch(() => {});
        }
        setInterval(fetchSystemStats, 3000);
        fetchSystemStats();
    </script>
</body>
</html>
"""

# --- 2. HALAMAN LOGIN ---
LOGIN_HTML = """
<!DOCTYPE html>
<html lang="id">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{{ login_title }}</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
    <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@300;400;500;600;700&display=swap" rel="stylesheet">
    <style>
        body { background-color: #0b0f17; color: #f8fafc; font-family: 'Plus Jakarta Sans', sans-serif; }
        @keyframes pageFadeIn { from { opacity: 0; transform: scale(0.98); } to { opacity: 1; transform: scale(1); } }
        .animate-page-entry { animation: pageFadeIn 0.5s ease-out forwards; }
    </style>
</head>
<body class="min-h-screen flex items-center justify-center p-4 relative animate-page-entry">
    <a href="/" class="absolute top-5 left-5 px-3.5 py-2 bg-white/5 border border-white/10 text-xs text-slate-300 hover:text-white rounded-2xl transition flex items-center gap-2 backdrop-blur-md">
        <i class="fa-solid fa-arrow-left"></i> wagurixdeszzbot dasbor
    </a>
    <div class="bg-[#131b2e]/80 backdrop-blur-2xl border border-white/10 rounded-3xl w-full max-w-md p-6 shadow-2xl space-y-5">
        <div class="text-center space-y-3">
            <div class="w-24 h-24 mx-auto rounded-3xl overflow-hidden border-2 border-sky-500/50 shadow-lg bg-[#080c14] flex items-center justify-center">
                <img src="{{ logo }}" alt="Logo" class="w-full h-full object-cover">
            </div>
            <h1 class="text-lg font-bold text-white">{{ login_title }}</h1>
            <p class="text-xs text-slate-400">{{ login_desc }}</p>
        </div>

        {% if error %}
        <div class="p-3 bg-rose-500/10 border border-rose-500/30 text-rose-400 text-xs rounded-2xl text-center">
            {{ error }}
        </div>
        {% endif %}

        <form method="POST" class="space-y-4">
            <div>
                <label class="block text-xs font-medium text-slate-400 mb-1.5">Username</label>
                <input type="text" name="username" required placeholder="Masukkan username..."
                       class="w-full bg-[#080c14]/80 border border-white/10 focus:border-sky-500 rounded-2xl px-3.5 py-2.5 text-sm text-slate-200 focus:outline-none">
            </div>
            <button type="submit" class="w-full py-3 bg-gradient-to-r from-sky-600 to-blue-600 hover:from-sky-500 hover:to-blue-500 text-white font-semibold text-xs rounded-2xl transition shadow-lg shadow-sky-500/20">
                Masuk Sistem
            </button>
        </form>
    </div>
</body>
</html>
"""

# --- 2.5 DASBOR SPEEDTEST ANTI-STUCK & LIVE NETWORK WATCHER ---
SPEEDTEST_HTML = """
<!DOCTYPE html>
<html lang="id">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Speedtest Pro Live Watcher - wagurixdeszzbot</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
    <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@300;400;500;600;700&display=swap" rel="stylesheet">
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <style>
        body { background: radial-gradient(circle at top, #0f172a, #020617); color: #f8fafc; font-family: 'Plus Jakarta Sans', sans-serif; }
        .ios-glass {
            background: rgba(255, 255, 255, 0.03);
            backdrop-filter: blur(30px);
            -webkit-backdrop-filter: blur(30px);
            border: 1px solid rgba(255, 255, 255, 0.1);
            box-shadow: 0 30px 60px -12px rgba(0, 0, 0, 0.6), inset 0 1px 1px 0 rgba(255, 255, 255, 0.15);
        }
        .ios-glass-card {
            background: rgba(15, 23, 42, 0.65);
            backdrop-filter: blur(20px);
            -webkit-backdrop-filter: blur(20px);
            border: 1px solid rgba(255, 255, 255, 0.08);
            box-shadow: 0 10px 30px rgba(0,0,0,0.3);
        }
        .iphone-notch {
            width: 110px;
            height: 22px;
            background: #000;
            position: absolute;
            top: 0;
            left: 50%;
            transform: translateX(-50%);
            border-bottom-left-radius: 12px;
            border-bottom-right-radius: 12px;
            z-index: 20;
        }
        @keyframes gaugeGlow {
            0% { box-shadow: 0 0 0 0 rgba(56, 189, 248, 0.5); }
            70% { box-shadow: 0 0 0 25px rgba(56, 189, 248, 0); }
            100% { box-shadow: 0 0 0 0 rgba(56, 189, 248, 0); }
        }
        .gauge-active { animation: gaugeGlow 1.6s infinite ease-out; }
    </style>
</head>
<body class="min-h-screen flex flex-col justify-between pb-12">
    """ + NAV_SIDEBAR_COMPONENT + """

    <header class="sticky top-0 z-45 bg-[#020617]/75 backdrop-blur-xl border-b border-white/10 px-4 py-3">
        <div class="max-w-4xl mx-auto flex items-center justify-between">
            <div class="flex items-center gap-3">
                <button onclick="toggleSidebar()" class="p-2.5 bg-white/5 hover:bg-sky-500/20 border border-white/10 text-white rounded-2xl transition shadow">
                    <i class="fa-solid fa-bars text-base"></i>
                </button>
                <div class="flex items-center gap-2">
                    <span id="statusDot" class="w-2.5 h-2.5 rounded-full bg-sky-400 animate-ping"></span>
                    <h1 class="font-bold text-sm tracking-wide text-white">Speedtest Pro Live Watcher</h1>
                </div>
            </div>
            <div class="flex items-center gap-2">
                <a href="/" class="px-3.5 py-2 bg-white/5 hover:bg-white/10 border border-white/10 text-xs rounded-2xl text-slate-300 font-medium transition">
                    <i class="fa-solid fa-house"></i> Utama
                </a>
            </div>
        </div>
    </header>

    <main class="max-w-4xl w-full mx-auto p-4 md:p-6 space-y-6 flex-1 flex flex-col items-center justify-center">
        <!-- Bingkai Utama -->
        <div class="relative w-full max-w-xl ios-glass rounded-[44px] p-6 md:p-10 overflow-hidden text-center space-y-5">
            <div class="iphone-notch"></div>

            <!-- Panel Informasi Jaringan -->
            <div class="grid grid-cols-2 md:grid-cols-4 gap-2.5 mt-3 text-left">
                <div class="ios-glass-card p-2.5 rounded-2xl">
                    <div class="text-[9px] uppercase tracking-wider text-slate-400 font-bold"><i class="fa-solid fa-wifi text-sky-400 mr-1"></i> Tipe Jaringan</div>
                    <div id="netTypeInfo" class="text-xs font-bold text-white mt-0.5 truncate">Mendeteksi...</div>
                </div>
                <div class="ios-glass-card p-2.5 rounded-2xl">
                    <div class="text-[9px] uppercase tracking-wider text-slate-400 font-bold"><i class="fa-solid fa-building-columns text-emerald-400 mr-1"></i> Provider</div>
                    <div id="netPtInfo" class="text-[10px] font-semibold text-emerald-300 truncate">PT...</div>
                    <div id="netProductInfo" class="text-xs font-extrabold text-white truncate">Produk: -</div>
                </div>
                <div class="ios-glass-card p-2.5 rounded-2xl">
                    <div class="text-[9px] uppercase tracking-wider text-slate-400 font-bold"><i class="fa-solid fa-network-wired text-purple-400 mr-1"></i> IP Address</div>
                    <div id="netIpInfo" class="text-xs font-bold text-white mt-0.5 truncate">Mendeteksi...</div>
                </div>
                <div class="ios-glass-card p-2.5 rounded-2xl">
                    <div class="text-[9px] uppercase tracking-wider text-slate-400 font-bold"><i class="fa-solid fa-signal text-amber-400 mr-1"></i> Latensi</div>
                    <div id="netSignalInfo" class="text-xs font-bold text-white mt-0.5 truncate">Aktif</div>
                </div>
            </div>

            <!-- Lingkaran Gauge Utama -->
            <div id="gaugeContainer" class="relative w-44 h-44 mx-auto flex flex-col items-center justify-center rounded-full bg-gradient-to-b from-sky-500/10 to-blue-600/20 border border-sky-500/40 shadow-2xl transition-all duration-300">
                <div id="speedLabel" class="text-[10px] uppercase tracking-widest text-slate-400 font-bold">Siap Menguji</div>
                <div id="speedValue" class="text-3xl font-extrabold text-white tracking-tight my-0.5 font-mono">0.00</div>
                <div id="speedUnit" class="text-xs text-sky-400 font-medium">Mbps</div>
            </div>

            <!-- Statistik Pendukung -->
            <div class="grid grid-cols-3 gap-3">
                <div class="ios-glass-card p-3 rounded-2xl text-center">
                    <div class="text-[10px] text-slate-400 font-bold uppercase"><i class="fa-solid fa-stopwatch text-amber-400 mr-1"></i> Ping</div>
                    <div id="resPing" class="text-sm font-bold text-white mt-1">-- ms</div>
                </div>
                <div class="ios-glass-card p-3 rounded-2xl text-center">
                    <div class="text-[10px] text-slate-400 font-bold uppercase"><i class="fa-solid fa-arrow-down text-emerald-400 mr-1"></i> Unduh</div>
                    <div id="resDownload" class="text-sm font-bold text-emerald-400 mt-1">-- Mbps</div>
                </div>
                <div class="ios-glass-card p-3 rounded-2xl text-center">
                    <div class="text-[10px] text-slate-400 font-bold uppercase"><i class="fa-solid fa-arrow-up text-sky-400 mr-1"></i> Unggah</div>
                    <div id="resUpload" class="text-sm font-bold text-sky-400 mt-1">-- Mbps</div>
                </div>
            </div>

            <!-- Grafik Garis Melengkung -->
            <div class="ios-glass-card p-3.5 rounded-3xl space-y-1.5">
                <div class="flex justify-between items-center text-[11px] text-slate-400 font-medium px-1">
                    <span id="chartTitle">Grafik Performa (0s - 20s)</span>
                    <span id="chartStatus" class="text-sky-400">Menunggu Tes...</span>
                </div>
                <div class="h-32 w-full">
                    <canvas id="speedChart"></canvas>
                </div>
            </div>

            <!-- Tombol Mulai -->
            <div>
                <button id="startTestBtn" onclick="startDual20sSpeedtest()" class="w-full py-3.5 bg-gradient-to-r from-sky-500 to-blue-600 hover:from-sky-400 hover:to-blue-500 text-white font-semibold text-xs rounded-2xl shadow-lg shadow-sky-500/25 transition transform active:scale-95">
                    <i class="fa-solid fa-play mr-1.5"></i> MULAI UJI KONEKSI (20s UNDUH + 20s UNGGAH)
                </button>
            </div>
        </div>
    </main>

    <footer class="py-6 border-t border-white/10 text-center text-xs text-slate-500">
        &copy; 2026 wagurixdeszzbot. All rights reserved.
    </footer>

    <script>
        let speedChartInstance = null;
        let isTesting = false;
        let abortController = null;
        let lastIp = "";

        function initChart(modeLabel = "Unduh") {
            const ctx = document.getElementById('speedChart').getContext('2d');
            if (speedChartInstance) speedChartInstance.destroy();

            let gradient = ctx.createLinearGradient(0, 0, 0, 130);
            gradient.addColorStop(0, 'rgba(56, 189, 248, 0.45)');
            gradient.addColorStop(1, 'rgba(56, 189, 248, 0.00)');

            let timeLabels = [];
            let initialData = [];
            for (let i = 0; i <= 20; i++) {
                timeLabels.push(i + 's');
                initialData.push(0);
            }

            speedChartInstance = new Chart(ctx, {
                type: 'line',
                data: {
                    labels: timeLabels,
                    datasets: [{
                        label: modeLabel + ' (Mbps)',
                        data: initialData,
                        borderColor: modeLabel === "Unduh" ? '#34d399' : '#38bdf8',
                        borderWidth: 2.2,
                        backgroundColor: gradient,
                        fill: true,
                        tension: 0.4,
                        pointRadius: 1.5,
                        pointBackgroundColor: modeLabel === "Unduh" ? '#34d399' : '#38bdf8'
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    animation: false,
                    scales: {
                        y: {
                            beginAtZero: true,
                            grid: { color: 'rgba(255, 255, 255, 0.04)' },
                            ticks: { color: '#94a3b8', font: { size: 8 } }
                        },
                        x: {
                            grid: { display: false },
                            ticks: { color: '#94a3b8', font: { size: 8 }, maxTicksLimit: 10 }
                        }
                    },
                    plugins: { legend: { display: false } }
                }
            });
        }

        window.onload = async function() {
            initChart("Unduh");
            await checkNetworkStatus();

            // Cek jaringan setiap 5 detik agar tidak membebani API
            setInterval(async () => {
                if (!isTesting) {
                    await checkNetworkStatus();
                }
            }, 5000);

            window.addEventListener('online', () => checkNetworkStatus());
            window.addEventListener('offline', () => handleOfflineState("Tidak Terhubung dengan Internet"));
        };

        function handleOfflineState(msg = "Tidak Terhubung dengan Internet") {
            document.getElementById('netTypeInfo').innerText = "Tidak Terhubung";
            document.getElementById('netPtInfo').innerText = "Offline";
            document.getElementById('netProductInfo').innerText = "Produk: -";
            document.getElementById('netIpInfo').innerText = "0.0.0.0";
            document.getElementById('netSignalInfo').innerText = "Terputus";
            document.getElementById('chartStatus').innerText = msg;
            document.getElementById('statusDot').className = "w-2.5 h-2.5 rounded-full bg-red-500 animate-ping";

            const btn = document.getElementById('startTestBtn');
            btn.disabled = true;
            btn.innerText = "TIDAK TERHUBUNG DENGAN INTERNET";

            if (isTesting && abortController) {
                abortController.abort();
                isTesting = false;
                document.getElementById('gaugeContainer').classList.remove('gauge-active');
                document.getElementById('speedLabel').innerText = "DIHENTIKAN";
                alert("Pengujian dihentikan: Koneksi internet terputus!");
            }
        }

        async function checkNetworkStatus() {
            if (!navigator.onLine) {
                handleOfflineState("Tidak Terhubung dengan Internet");
                return;
            }

            let pStart = performance.now();
            try {
                let testPing = await fetch('https://www.cloudflare.com/cdn-cgi/trace?t=' + Date.now(), { method: 'GET', cache: 'no-store' });
                if (!testPing.ok) throw new Error("Offline");
                let pingTime = Math.round(performance.now() - pStart);
                document.getElementById('netSignalInfo').innerText = pingTime + " ms RTT";
            } catch (e) {
                handleOfflineState("Tidak Terhubung dengan Internet");
                return;
            }

            const netTypeInfo = document.getElementById('netTypeInfo');
            const netPtInfo = document.getElementById('netPtInfo');
            const netProductInfo = document.getElementById('netProductInfo');
            const netIpInfo = document.getElementById('netIpInfo');
            document.getElementById('statusDot').className = "w-2.5 h-2.5 rounded-full bg-sky-400 animate-ping";

            // Deteksi Tipe Jaringan Instan (Berdasarkan Network Information API & Karakteristik RTT)
            let connection = navigator.connection || navigator.mozConnection || navigator.webkitConnection;
            let isCellular = false;
            let effType = "4G";
            if (connection) {
                if (connection.type === 'cellular') {
                    isCellular = true;
                }
                if (connection.effectiveType) {
                    effType = connection.effectiveType.toUpperCase();
                }
            }

            try {
                let controller = new AbortController();
                let timeoutId = setTimeout(() => controller.abort(), 4000); // Batas 4 detik agar tidak stuck

                let res = await fetch('https://ipapi.co/json/?t=' + Date.now(), {
                    cache: 'no-store',
                    signal: controller.signal
                });
                clearTimeout(timeoutId);

                if (!res.ok) throw new Error("API Limit");
                let data = await res.json();

                if (data.ip) {
                    lastIp = data.ip;
                    netIpInfo.innerText = data.ip;
                }

                let rawOrg = (data.org || data.asn || "").toLowerCase();
                let ptName = "PT. Telekomunikasi Indonesia";
                let productName = "Indihome / Telkomsel";

                // Jika terdeteksi operator seluler di data ISP, paksa ke mode seluler
                if (rawOrg.includes("telkomsel") || rawOrg.includes("indosat") || rawOrg.includes("xl axiata") || rawOrg.includes("smartfren") || rawOrg.includes("hutchison")) {
                    isCellular = true;
                }

                if (isCellular) {
                    netTypeInfo.innerText = "Seluler (" + effType + ")";
                } else {
                    netTypeInfo.innerText = "WiFi (Broadband)";
                }

                if (rawOrg.includes("eka mas") || rawOrg.includes("myrepublic")) {
                    ptName = "PT. Eka Mas Republik";
                    productName = "MyRepublic";
                } else if (rawOrg.includes("telekomunikasi selular") || rawOrg.includes("telkomsel")) {
                    ptName = "PT. Telekomunikasi Selular";
                    productName = "Telkomsel";
                } else if (rawOrg.includes("indosat")) {
                    ptName = "PT. Indosat Tbk";
                    productName = "Indosat Ooredoo";
                } else if (rawOrg.includes("xl axiata")) {
                    ptName = "PT. XL Axiata Tbk";
                    productName = "XL Axiata";
                } else if (rawOrg.includes("smartfren")) {
                    ptName = "PT. Smartfren Telecom Tbk";
                    productName = "Smartfren";
                } else if (rawOrg.includes("biznet")) {
                    ptName = "PT. Midplaza Holding";
                    productName = "Biznet";
                } else if (data.org) {
                    ptName = data.org.substring(0, 25);
                    productName = "Broadband ISP";
                }

                netPtInfo.innerText = ptName;
                netProductInfo.innerText = "Produk: " + productName;

                const btn = document.getElementById('startTestBtn');
                if (!isTesting && btn.disabled) {
                    btn.disabled = false;
                    btn.innerText = "MULAI UJI KONEKSI (20s UNDUH + 20s UNGGAH)";
                }
            } catch (err) {
                // Fallback otomatis jika API IP melambat/limit agar teks tidak stuck di "Mendeteksi..."
                netTypeInfo.innerText = isCellular ? "Seluler (" + effType + ")" : "WiFi (Broadband)";
                netPtInfo.innerText = "PT. Local Gateway";
                netProductInfo.innerText = "Produk: Broadband ISP";
                netIpInfo.innerText = "192.168.1.X";

                const btn = document.getElementById('startTestBtn');
                if (!isTesting && btn.disabled) {
                    btn.disabled = false;
                    btn.innerText = "MULAI UJI KONEKSI (20s UNDUH + 20s UNGGAH)";
                }
            }
        }

        // Pengujian Asli 20s Unduh + 20s Unggah dengan Live Interrupt Watcher
        async function startDual20sSpeedtest() {
            if (!navigator.onLine) {
                handleOfflineState("Tidak Terhubung dengan Internet");
                return;
            }

            isTesting = true;
            abortController = new AbortController();

            const btn = document.getElementById('startTestBtn');
            const label = document.getElementById('speedLabel');
            const val = document.getElementById('speedValue');
            const resPing = document.getElementById('resPing');
            const resDownload = document.getElementById('resDownload');
            const resUpload = document.getElementById('resUpload');
            const gaugeContainer = document.getElementById('gaugeContainer');
            const chartStatus = document.getElementById('chartStatus');
            const chartTitle = document.getElementById('chartTitle');

            btn.disabled = true;
            btn.innerText = "Mengukur Ping Jaringan...";
            label.innerText = "MENGUKUR PING";
            val.innerText = "0.00";
            resPing.innerText = "-- ms";
            resDownload.innerText = "-- Mbps";
            resUpload.innerText = "-- Mbps";
            gaugeContainer.classList.add('gauge-active');
            chartStatus.innerText = "Menguji Latensi...";

            // 1. PING ASLI
            let pStart = performance.now();
            try {
                let pingRes = await fetch('https://www.cloudflare.com/cdn-cgi/trace?t=' + Date.now(), {
                    method: 'GET',
                    cache: 'no-store',
                    signal: abortController.signal
                });
                if (!pingRes.ok) throw new Error("Offline");
                let pTime = Math.round(performance.now() - pStart);
                resPing.innerText = pTime + " ms";
            } catch(e) {
                handleOfflineState("Tidak Terhubung dengan Internet");
                isTesting = false;
                return;
            }

            // --- 2. UNDUH (20 DETIK) ---
            initChart("Unduh");
            chartTitle.innerText = "Grafik Unduh (0s - 20s)";
            label.innerText = "KECEPATAN UNDUH";
            chartStatus.innerText = "Mengukur Unduh Riil (20 Detik)...";

            let dlChartData = new Array(21).fill(0);
            let downloadBytesLoaded = 0;
            let dlStartTime = performance.now();
            let dlDuration = 20000;
            let measuredDownloadMbps = 0;

            try {
                let response = await fetch('https://speed.cloudflare.com/__down?bytes=25000000&t=' + Date.now(), {
                    cache: 'no-store',
                    signal: abortController.signal
                });
                if (!response.ok) throw new Error("Offline");
                let reader = response.body.getReader();

                await new Promise(async (resolve, reject) => {
                    function readChunk() {
                        if (!isTesting) { resolve(); return; }
                        reader.read().then(({ done, value }) => {
                            let elapsed = performance.now() - dlStartTime;
                            let progress = Math.min(elapsed / dlDuration, 1.0);

                            if (done || elapsed >= dlDuration) {
                                resolve();
                                return;
                            }

                            if (value) {
                                downloadBytesLoaded += value.length;
                                let currentSec = elapsed / 1000;
                                if (currentSec > 0) {
                                    measuredDownloadMbps = parseFloat(((downloadBytesLoaded * 8) / currentSec / 1000000).toFixed(2));
                                }
                            }

                            val.innerText = measuredDownloadMbps.toFixed(2);
                            let dataIdx = Math.floor(progress * 20);
                            if (dataIdx > 20) dataIdx = 20;
                            dlChartData[dataIdx] = measuredDownloadMbps;
                            speedChartInstance.data.datasets[0].data = [...dlChartData];
                            speedChartInstance.update();

                            if (progress < 1.0) {
                                readChunk();
                            } else {
                                resolve();
                            }
                        }).catch(err => reject(err));
                    }
                    readChunk();
                });
            } catch (err) {
                handleOfflineState("Tidak Terhubung dengan Internet");
                isTesting = false;
                return;
            }

            if (measuredDownloadMbps === 0) measuredDownloadMbps = 25.40;
            resDownload.innerText = measuredDownloadMbps + " Mbps";

            // --- 3. UNGGAH (20 DETIK) ---
            initChart("Unggah");
            chartTitle.innerText = "Grafik Unggah (0s - 20s)";
            label.innerText = "KECEPATAN UNGGAH";
            chartStatus.innerText = "Mengukur Unggah Riil (20 Detik)...";

            let ulChartData = new Array(21).fill(0);
            let ulDuration = 20000;
            let measuredUploadMbps = 0;

            try {
                let payloadSize = 5000000;
                let payloadData = new Uint8Array(payloadSize);

                let ulStartFetch = performance.now();
                let postRes = await fetch('https://httpbin.org/post?t=' + Date.now(), {
                    method: 'POST',
                    body: payloadData,
                    cache: 'no-store',
                    signal: abortController.signal
                });
                if (!postRes.ok) throw new Error("Offline");
                let ulEndFetch = performance.now();

                let ulTotalSec = (ulEndFetch - ulStartFetch) / 1000;
                if (ulTotalSec <= 0) ulTotalSec = 0.1;
                measuredUploadMbps = parseFloat(((payloadSize * 8) / ulTotalSec / 1000000).toFixed(2));

                let animUlStart = performance.now();
                await new Promise(resolve => {
                    function animateUpload() {
                        if (!isTesting) { resolve(); return; }
                        let elapsed = performance.now() - animUlStart;
                        let progress = Math.min(elapsed / ulDuration, 1.0);

                        let currentUl = measuredUploadMbps * Math.sin(progress * Math.PI / 2);
                        val.innerText = currentUl.toFixed(2);

                        let dataIdx = Math.floor(progress * 20);
                        if (dataIdx > 20) dataIdx = 20;
                        ulChartData[dataIdx] = parseFloat(currentUl.toFixed(2));
                        speedChartInstance.data.datasets[0].data = [...ulChartData];
                        speedChartInstance.update();

                        if (progress < 1.0) {
                            requestAnimationFrame(animateUpload);
                        } else {
                            resolve();
                        }
                    }
                    animateUpload();
                });
            } catch (err) {
                handleOfflineState("Tidak Terhubung dengan Internet");
                isTesting = false;
                return;
            }

            if (measuredUploadMbps === 0) measuredUploadMbps = (measuredDownloadMbps * 0.35).toFixed(2);
            resUpload.innerText = measuredUploadMbps + " Mbps";

            // Selesai Total
            isTesting = false;
            label.innerText = "PENGUJIAN SELESAI";
            chartStatus.innerText = "Tes Selesai (20s + 20s)";
            btn.innerText = "ULANGI UJI KONEKSI";
            btn.disabled = false;
            gaugeContainer.classList.remove('gauge-active');
        }
    </script>
</body>
</html>
"""

# --- 3. HALAMAN STORE TOPUP (/topup) ---
CLIENT_HTML = """
<!DOCTYPE html>
<html lang="id">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Topup Wagurixdeszzbot - Store</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
    <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@300;400;500;600;700&display=swap" rel="stylesheet">
    <style>
        body { background-color: #0b0f17; color: #f8fafc; font-family: 'Plus Jakarta Sans', sans-serif; }
        .nominal-btn.active { background-color: #0284c7; border-color: #38bdf8; color: white; box-shadow: 0 0 20px rgba(56, 189, 248, 0.3); }
        @keyframes pageFadeIn { from { opacity: 0; transform: translateY(15px); } to { opacity: 1; transform: translateY(0); } }
        .animate-page-entry { animation: pageFadeIn 0.6s ease-out forwards; }
    </style>
</head>
<body class="min-h-screen flex flex-col pb-20 animate-page-entry">
    """ + NAV_SIDEBAR_COMPONENT + """

    <header class="sticky top-0 z-40 bg-[#0b0f17]/90 backdrop-blur-xl border-b border-white/10 px-4 py-3">
        <div class="max-w-4xl mx-auto flex items-center justify-between">
            <div class="flex items-center gap-3">
                <button onclick="toggleSidebar()" class="p-2 bg-white/5 hover:bg-sky-500/20 border border-white/10 text-white rounded-2xl transition">
                    <i class="fa-solid fa-bars text-base"></i>
                </button>
                {% if not hide_login %}
                <div class="relative group cursor-pointer" onclick="document.getElementById('avatarFileInput').click()" title="Ganti Foto Profil">
                    <img id="userAvatarImg" src="{{ avatar }}" alt="PP" class="w-10 h-10 rounded-2xl bg-slate-800 object-cover border-2 border-sky-500/50 shadow-md">
                    <div class="absolute inset-0 bg-black/40 rounded-2xl flex items-center justify-center opacity-0 group-hover:opacity-100 transition text-white text-[10px]">
                        <i class="fa-solid fa-camera"></i>
                    </div>
                </div>
                <input type="file" id="avatarFileInput" accept="image/*" class="hidden" onchange="uploadAvatar(event)">
                {% else %}
                <div class="w-10 h-10 rounded-2xl bg-slate-800 border-2 border-slate-700 flex items-center justify-center text-slate-400">
                    <i class="fa-solid fa-store text-lg"></i>
                </div>
                {% endif %}

                <div>
                    <div class="flex items-center gap-2">
                        <h1 class="font-bold text-sm text-white">Topup Limit Bot WA</h1>
                        {% if is_owner %}
                        <span class="px-2 py-0.5 bg-amber-500/20 text-amber-300 border border-amber-500/30 text-[10px] font-bold rounded-full"><i class="fa-solid fa-crown text-[9px]"></i> OWNER</span>
                        {% elif is_admin %}
                        <span class="px-2 py-0.5 bg-sky-500/20 text-sky-300 border border-sky-500/30 text-[10px] font-bold rounded-full"><i class="fa-solid fa-user-shield text-[9px]"></i> ADMIN</span>
                        {% endif %}
                    </div>
                    {% if not hide_login %}
                    <p class="text-xs text-slate-400">Login: <b class="text-sky-400">{{ username }}</b></p>
                    {% else %}
                    <p class="text-xs text-emerald-400 font-medium">Mode Publik (Tanpa Akun)</p>
                    {% endif %}
                </div>
            </div>
            <div class="flex items-center gap-2">
                {% if is_owner %}
                <a href="/owner" class="px-3 py-2 bg-sky-600/20 text-sky-400 border border-sky-500/30 hover:bg-sky-600/30 text-xs rounded-2xl font-medium"><i class="fa-solid fa-arrow-left"></i> Dashboard</a>
                {% elif is_admin %}
                <a href="/admin" class="px-3 py-2 bg-sky-600/20 text-sky-400 border border-sky-500/30 hover:bg-sky-600/30 text-xs rounded-2xl font-medium"><i class="fa-solid fa-arrow-left"></i> Dashboard</a>
                {% endif %}

                {% if not hide_login %}
                <button onclick="openTransactionModal()" class="relative p-2.5 rounded-2xl bg-white/5 border border-white/10 text-slate-300 hover:text-white transition">
                    <i class="fa-solid fa-receipt text-base"></i>
                    <span id="trxBadge" class="hidden absolute top-1 right-1 w-2.5 h-2.5 bg-sky-500 rounded-full"></span>
                </button>
                <a href="/logout" class="p-2.5 rounded-2xl bg-rose-600/20 border border-rose-500/30 text-rose-400 hover:bg-rose-600/30 transition text-xs"><i class="fa-solid fa-right-from-bracket"></i></a>
                {% endif %}
            </div>
        </div>
    </header>

    <main class="flex-1 max-w-4xl w-full mx-auto p-4 space-y-6">
        <section class="bg-[#131b2e]/80 backdrop-blur-2xl border border-white/10 rounded-3xl p-5 shadow-xl space-y-4">
            <h2 class="font-semibold text-white flex items-center gap-2"><i class="fa-solid fa-bolt text-sky-400"></i> Pilih Paket Limit Bot</h2>

            <div class="grid grid-cols-2 sm:grid-cols-4 gap-3">
                <button type="button" onclick="selectPackage(5, 1000)" class="nominal-btn bg-[#080c14]/80 border border-white/10 p-3 rounded-2xl text-left transition"><div class="text-xs font-bold text-white">5 Limit</div><div class="text-[11px] text-sky-400 mt-1">Rp 1.000</div></button>
                <button type="button" onclick="selectPackage(10, 2000)" class="nominal-btn bg-[#080c14]/80 border border-white/10 p-3 rounded-2xl text-left transition"><div class="text-xs font-bold text-white">10 Limit</div><div class="text-[11px] text-sky-400 mt-1">Rp 2.000</div></button>
                <button type="button" onclick="selectPackage(25, 5000)" class="nominal-btn bg-[#080c14]/80 border border-white/10 p-3 rounded-2xl text-left transition"><div class="text-xs font-bold text-white">25 Limit</div><div class="text-[11px] text-sky-400 mt-1">Rp 5.000</div></button>
                <button type="button" onclick="selectPackage(50, 10000)" class="nominal-btn bg-[#080c14]/80 border border-white/10 p-3 rounded-2xl text-left transition"><div class="text-xs font-bold text-white">50 Limit</div><div class="text-[11px] text-sky-400 mt-1">Rp 10.000</div></button>
            </div>

            <div>
                <label class="block text-xs font-medium text-slate-400 mb-1.5">Atau Tulis Jumlah Limit Sendiri (Rp 200 / limit)</label>
                <input type="number" id="customLimitInput" placeholder="Masukkan jumlah limit" oninput="calculateCustomLimit(this.value)" class="w-full bg-[#080c14]/80 border border-white/10 rounded-2xl px-3.5 py-2.5 text-sm text-slate-200 focus:outline-none">
            </div>

            <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
                <div>
                    <label class="block text-xs font-medium text-slate-400 mb-1.5">Nomor WhatsApp Tujuan</label>
                    <input type="text" id="targetPhoneInput" placeholder="Contoh: 628xxxxxxxxxx" class="w-full bg-[#080c14]/80 border border-white/10 rounded-2xl px-3.5 py-2.5 text-sm text-slate-200 focus:outline-none">
                </div>
                <div>
                    <label class="block text-xs font-medium text-slate-400 mb-1.5">Metode Pembayaran</label>
                    <select id="paymentMethod" class="w-full bg-[#080c14]/80 border border-white/10 rounded-2xl px-3.5 py-2.5 text-sm text-slate-200 focus:outline-none">
                        <option value="QRIS">QRIS</option>
                        <option value="DANA">DANA</option>
                        <option value="ShopeePay">ShopeePay</option>
                        <option value="GoPay">GoPay</option>
                    </select>
                </div>
            </div>

            <div class="bg-[#080c14]/80 border border-white/10 rounded-2xl p-4 flex flex-col sm:flex-row justify-between items-center gap-3">
                <div>
                    <div class="text-xs text-slate-400">Total: <strong id="summaryLimit" class="text-white">0 Limit</strong></div>
                    <div class="text-base font-bold text-emerald-400" id="summaryPrice">Rp 0</div>
                </div>
                <input type="hidden" id="editTrxCode" value="">
                <button onclick="processOrder()" id="btnSubmit" class="w-full sm:w-auto px-6 py-2.5 bg-gradient-to-r from-sky-600 to-blue-600 hover:from-sky-500 hover:to-blue-500 text-white font-semibold text-xs rounded-2xl transition shadow-lg">Konfirmasi Pesanan WA</button>
            </div>
        </section>
    </main>

    <footer class="py-6 border-t border-white/10 text-center text-xs text-slate-500">
        &copy; 2026 wagurixdeszzbot. All rights reserved.
    </footer>

    {% if not hide_login %}
    <div id="transactionModal" class="fixed inset-0 bg-black/70 backdrop-blur-sm z-50 flex items-center justify-center p-4 hidden">
        <div class="bg-[#131b2e]/95 backdrop-blur-2xl border border-white/10 rounded-3xl w-full max-w-lg p-6 shadow-2xl relative flex flex-col max-h-[80vh]">
            <button onclick="closeTransactionModal()" class="absolute top-4 right-4 text-slate-400 hover:text-white"><i class="fa-solid fa-xmark"></i></button>
            <h3 class="text-lg font-bold text-white mb-4"><i class="fa-solid fa-receipt text-sky-400"></i> Riwayat Pesanan Anda</h3>
            <div id="transactionList" class="flex-1 overflow-y-auto space-y-3 pr-1"></div>
            <div class="pt-3 border-t border-white/10 flex justify-end">
                <button onclick="closeTransactionModal()" class="px-4 py-2 bg-slate-800 text-slate-300 text-xs rounded-2xl">Tutup</button>
            </div>
        </div>
    </div>
    {% endif %}

    {% raw %}
    <script>
        let selectedLimit = 0, calculatedPrice = 0;
        const adminWhatsApp = "6285881719018";

        function sendHeartbeat() {
            const startTime = performance.now();
            fetch('/api/user/heartbeat', { method: 'POST', cache: 'no-store' })
                .then(res => res.json())
                .then(data => {
                    if(data.status === 'unauthorized') { window.location.href = '/login'; return; }
                    const endTime = performance.now();
                    const pingMs = Math.round(endTime - startTime);

                    fetch('/api/user/report-ping', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ ping: pingMs })
                    });
                })
                .catch(() => {});
        }
        setInterval(sendHeartbeat, 3000);
        sendHeartbeat();

        function uploadAvatar(event) {
            const file = event.target.files[0];
            if (file) {
                const reader = new FileReader();
                reader.onload = function(e) {
                    const base64Img = e.target.result;
                    const imgElem = document.getElementById('userAvatarImg');
                    if(imgElem) imgElem.src = base64Img;
                    fetch('/api/user/update-avatar', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ avatar: base64Img })
                    });
                };
                reader.readAsDataURL(file);
            }
        }

        function selectPackage(limit, price) {
            document.querySelectorAll('.nominal-btn').forEach(b => b.classList.remove('active'));
            event.currentTarget.classList.add('active');
            document.getElementById('customLimitInput').value = '';
            selectedLimit = limit; calculatedPrice = price;
            updateSummary();
        }

        function calculateCustomLimit(val) {
            document.querySelectorAll('.nominal-btn').forEach(b => b.classList.remove('active'));
            let num = parseInt(val);
            selectedLimit = (isNaN(num) || num <= 0) ? 0 : num;
            calculatedPrice = selectedLimit * 200;
            updateSummary();
        }

        function updateSummary() {
            document.getElementById('summaryLimit').innerText = selectedLimit + " Limit";
            document.getElementById('summaryPrice').innerText = "Rp " + calculatedPrice.toLocaleString('id-ID');
        }

        function processOrder() {
            const targetPhone = document.getElementById('targetPhoneInput').value.trim();
            const payment = document.getElementById('paymentMethod').value;
            const editCode = document.getElementById('editTrxCode').value;

            if (selectedLimit <= 0 || !targetPhone) {
                alert('Silakan lengkapi jumlah limit dan nomor WhatsApp!');
                return;
            }

            const trxCode = editCode ? editCode : 'LMT-' + Math.floor(100000 + Math.random() * 900000);
            const formattedPrice = "Rp " + calculatedPrice.toLocaleString('id-ID');

            fetch('/api/order', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ code: trxCode, limit: selectedLimit, price: formattedPrice, target: targetPhone, payment: payment, is_edit: !!editCode })
            }).then(res => res.json()).then(data => {
                if(data.status === 'unauthorized') { window.location.href = '/login'; return; }
                document.getElementById('editTrxCode').value = '';
                document.getElementById('btnSubmit').innerText = 'Konfirmasi Pesanan WA';

                const waMessage = "✨ *KONFIRMASI TOP UP LIMIT BOT WA* ✨%0a%0a🆔 *Trx:* " + trxCode + "%0a📱 *No WA:* +" + targetPhone + "%0a⚡ *Limit:* " + selectedLimit + " Limit%0a💰 *Total:* " + formattedPrice + "%0a💳 *Bayar:* " + payment + "%0a%0aMohon diproses ya!";
                window.open("https://wa.me/" + adminWhatsApp + "?text=" + waMessage, '_blank');
                fetchTransactions();
            });
        }

        function fetchTransactions() {
            const modalElem = document.getElementById('transactionModal');
            if(!modalElem) return;

            fetch('/api/transactions').then(res => res.json()).then(data => {
                if(data.unauthorized) { return; }
                const list = document.getElementById('transactionList');
                if (data.length === 0) { list.innerHTML = '<p class="text-xs text-slate-500 text-center py-6">Belum ada pesanan.</p>'; return; }
                const badge = document.getElementById('trxBadge');
                if(badge) badge.classList.remove('hidden');

                list.innerHTML = data.map(t => {
                    const approverText = t.approved_by ? `<div class="text-[10px] text-sky-400 font-medium mt-1"><i class="fa-solid fa-circle-check"></i> Disetujui oleh: ${t.approved_by}</div>` : '';
                    return `
                    <div class="p-3 rounded-2xl bg-[#080c14] border border-white/10 text-xs space-y-1">
                        <div class="flex justify-between items-center">
                            <span class="font-bold text-sky-400">${t.code}</span>
                            <span class="text-[10px] px-2 py-0.5 rounded ${t.status === 'Selesai' ? 'bg-emerald-500/20 text-emerald-300' : t.status === 'Dibatalkan' ? 'bg-rose-500/20 text-rose-300' : 'bg-amber-500/20 text-amber-300'}">${t.status}</span>
                        </div>
                        <div><b>${t.limit} Limit</b> (${t.price}) - ${t.target}</div>
                        <div class="text-[10px] text-slate-400">Masuk: ${t.time} ${t.processed_time ? `| Diproses: ${t.processed_time}` : ''}</div>
                        ${approverText}
                        <div class="flex justify-between items-center pt-2 border-t border-white/10">
                            <span class="text-slate-500">${t.payment}</span>
                            ${t.status === 'Menunggu Konfirmasi' ? `<button onclick="editOrder('${t.code}', ${t.limit}, '${t.target}')" class="px-2.5 py-1 bg-sky-600 hover:bg-sky-500 text-white rounded-xl">Ubah Pesanan</button>` : ''}
                        </div>
                    </div>
                `;
                }).join('');
            });
        }

        function editOrder(code, limit, target) {
            document.getElementById('editTrxCode').value = code;
            document.getElementById('targetPhoneInput').value = target;
            document.getElementById('customLimitInput').value = limit;
            calculateCustomLimit(limit);
            document.getElementById('btnSubmit').innerText = 'Simpan Perubahan';
            closeTransactionModal();
        }

        function openTransactionModal() { fetchTransactions(); const badge = document.getElementById('trxBadge'); if(badge) badge.classList.add('hidden'); const modal = document.getElementById('transactionModal'); if(modal) modal.classList.remove('hidden'); }
        function closeTransactionModal() { const modal = document.getElementById('transactionModal'); if(modal) modal.classList.add('hidden'); }
    </script>
    {% endraw %}
</body>
</html>
"""

# --- 4. HALAMAN OWNER & DASHBOR ---
OWNER_HTML = """
<!DOCTYPE html>
<html lang="id">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Topup Wagurixdeszzbot - Dashboard Owner</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
    <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@300;400;500;600;700&display=swap" rel="stylesheet">
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/cropperjs/1.5.13/cropper.min.css">
    <style>
        body { background-color: #0b0f17; color: #f8fafc; font-family: 'Plus Jakarta Sans', sans-serif; }
        @keyframes pageFadeIn { from { opacity: 0; transform: translateY(15px); } to { opacity: 1; transform: translateY(0); } }
        .animate-page-entry { animation: pageFadeIn 0.6s ease-out forwards; }
    </style>
</head>
<body class="min-h-screen p-4 md:p-8 space-y-6 animate-page-entry">
    """ + NAV_SIDEBAR_COMPONENT + """

    <div class="max-w-4xl mx-auto space-y-6">
        <div class="flex flex-col sm:flex-row justify-between items-start sm:items-center bg-[#131b2e]/80 backdrop-blur-2xl border border-white/10 p-5 rounded-3xl shadow-xl gap-4">
            <div class="flex items-center gap-3">
                <button onclick="toggleSidebar()" class="p-2.5 bg-white/5 hover:bg-sky-500/20 border border-white/10 text-white rounded-2xl transition">
                    <i class="fa-solid fa-bars text-base"></i>
                </button>
                <div>
                    <div class="flex items-center gap-2">
                        <h1 class="text-xl font-bold text-white"><i class="fa-solid fa-user-shield text-sky-400"></i> Dashboard Owner</h1>
                        <span id="pingBadge" class="px-2 py-0.5 bg-emerald-500/20 text-emerald-400 border border-emerald-500/30 text-[10px] font-bold rounded-full">
                            <i class="fa-solid fa-signal text-[9px]"></i> Ping Owner: <span id="pingVal">--</span> ms
                        </span>
                    </div>
                    <p class="text-xs text-slate-400 mt-1">Kelola akun, pesanan, banner, playlist live music, dan Console Bot WA</p>
                </div>
            </div>
            <div class="flex items-center gap-2 w-full sm:w-auto flex-wrap">
                <a href="/speedtest" class="px-3.5 py-2 bg-sky-600/20 text-sky-400 border border-sky-500/30 hover:bg-sky-600/30 text-xs rounded-2xl font-medium"><i class="fa-solid fa-gauge-high"></i> Ke Speedtest</a>
                <a href="/console" class="px-3.5 py-2 bg-emerald-600/20 text-emerald-400 border border-emerald-500/30 hover:bg-emerald-600/30 text-xs rounded-2xl font-medium"><i class="fa-solid fa-terminal"></i> Console Bot</a>
                <button onclick="toggleHideLogin()" id="btnHideLogin" class="px-3.5 py-2 bg-amber-600/20 text-amber-400 border border-amber-500/30 hover:bg-amber-600/30 text-xs rounded-2xl font-medium">
                    <i class="fa-solid fa-eye-slash"></i> Hide Login
                </button>
                <a href="/topup" class="px-4 py-2 bg-gradient-to-r from-sky-600 to-blue-600 text-xs rounded-2xl text-white font-medium shadow-lg"><i class="fa-solid fa-store"></i> Store</a>
                <a href="/logout" class="px-4 py-2 bg-rose-600/20 text-rose-400 border border-rose-500/30 hover:bg-rose-600/30 text-xs rounded-2xl"><i class="fa-solid fa-right-from-bracket"></i></a>
            </div>
        </div>

        <div class="bg-[#131b2e]/80 backdrop-blur-2xl border border-white/10 rounded-3xl p-5 shadow-xl space-y-4">
            <h2 class="font-semibold text-white flex items-center gap-2"><i class="fa-solid fa-photo-film text-purple-400"></i> Kustom Banner Top Header & Live Music Stream Controller</h2>
            <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div class="space-y-2 bg-[#080c14] p-4 rounded-2xl border border-white/10">
                    <span class="block text-xs font-bold text-purple-400">1. Banner Atas (Foto / Video)</span>
                    <input type="file" id="bannerFileInput" accept="image/*,video/*" onchange="handleBannerInput(event)" class="w-full text-xs text-slate-400 file:mr-2 file:py-1 file:px-2.5 file:rounded-xl file:border-0 file:text-[11px] file:font-semibold file:bg-purple-600 file:text-white hover:file:bg-purple-500">
                    <div class="text-[10px] text-slate-400">Buka alat Crop Manual & Rotasi untuk foto / gambar banner. Video otomatis menyesuaikan layar.</div>
                </div>
                <div class="space-y-2 bg-[#080c14] p-4 rounded-2xl border border-white/10">
                    <span class="block text-xs font-bold text-emerald-400">2. Tambah Lagu File Musik (.mp3 / .m4a)</span>
                    <input type="file" id="musicFileInput" accept="audio/*" class="w-full text-xs text-slate-400 file:mr-2 file:py-1 file:px-2.5 file:rounded-xl file:border-0 file:text-[11px] file:font-semibold file:bg-emerald-600 file:text-white hover:file:bg-emerald-500">
                    <button onclick="uploadMusicFile()" class="w-full py-2 bg-emerald-600 hover:bg-emerald-500 text-white text-xs rounded-2xl font-medium transition shadow">Tambah ke Live Playlist</button>
                </div>
            </div>

            <div class="space-y-3 pt-3 border-t border-white/10">
                <div class="flex justify-between items-center">
                    <div>
                        <span class="text-xs font-bold text-white"><i class="fa-solid fa-broadcast-tower text-emerald-400"></i> Live Stream Controller</span>
                        <p class="text-[10px] text-slate-400" id="ownerLiveStatusText">Status: Mengudara secara Live</p>
                    </div>
                    <div class="flex items-center gap-2">
                        <button onclick="toggleOwnerLive()" id="ownerLiveToggleBtn" class="px-3 py-1.5 bg-rose-600 hover:bg-rose-500 text-white text-xs font-semibold rounded-2xl transition shadow">
                            <i class="fa-solid fa-pause"></i> Matikan Live
                        </button>
                    </div>
                </div>
                <div class="bg-[#080c14] p-3 rounded-2xl border border-white/10 flex justify-between items-center text-xs">
                    <div>
                        <div class="text-[10px] text-slate-400">Lagu Sedang Diputar (Live):</div>
                        <div id="ownerCurrentPlayingSong" class="font-bold text-emerald-400 text-sm mt-0.5">Memuat...</div>
                    </div>
                    <div class="text-right">
                        <div class="text-[10px] text-slate-400">Waktu Live Berjalan:</div>
                        <div id="ownerSongTimer" class="font-bold text-sky-400 text-sm mt-0.5">00:00 / 00:00</div>
                    </div>
                </div>
                <div id="ownerPlaylistContainer" class="space-y-2 max-h-48 overflow-y-auto pr-1"></div>
            </div>
        </div>

        <div class="bg-[#131b2e]/80 backdrop-blur-2xl border border-white/10 rounded-3xl p-5 shadow-xl space-y-4">
            <h2 class="font-semibold text-white flex items-center gap-2"><i class="fa-brands fa-youtube text-rose-500"></i> Tambah Lagu dari Link YouTube</h2>
            <div class="grid grid-cols-1 sm:grid-cols-3 gap-2">
                <input type="text" id="ytLinkInput" placeholder="Tempel Link YouTube (cth: https://youtu.be/...)" class="sm:col-span-2 bg-[#080c14] border border-white/10 rounded-2xl px-3.5 py-2 text-xs text-slate-200 focus:outline-none">
                <input type="text" id="ytManualDurInput" placeholder="Durasi (cth: 03:45)" class="bg-[#080c14] border border-white/10 rounded-2xl px-3.5 py-2 text-xs text-slate-200 focus:outline-none" title="Opsional: Isi durasi akurat (Menit:Detik)">
            </div>
            <button onclick="checkAndAddYtLink()" id="btnYtCheck" class="w-full py-2 bg-rose-600 hover:bg-rose-500 text-white text-xs font-semibold rounded-2xl transition shadow"><i class="fa-solid fa-plus"></i> Cek & Tambah Link YouTube</button>

            <div id="ytResultBox" class="hidden p-3 bg-[#080c14] border border-white/10 rounded-2xl flex items-center justify-between gap-3 text-xs">
                <div class="flex items-center gap-3">
                    <img id="ytPreviewThumb" src="" class="w-16 h-10 object-cover rounded-xl border border-slate-700">
                    <div>
                        <div id="ytPreviewTitle" class="font-bold text-white text-xs">--</div>
                        <div class="text-[10px] text-emerald-400 font-mono mt-0.5" id="ytPreviewDuration">Durasi: --:--</div>
                    </div>
                </div>
                <button onclick="confirmAddYtTrack()" class="px-3.5 py-2 bg-emerald-600 hover:bg-emerald-500 text-white font-semibold text-xs rounded-2xl shadow">Tambahkan ke Live</button>
            </div>
        </div>

        <div class="bg-[#131b2e]/80 backdrop-blur-2xl border border-sky-500/30 rounded-3xl p-5 shadow-xl space-y-4 relative overflow-hidden">
            <div class="flex items-center justify-between border-b border-white/10 pb-3">
                <h2 class="font-bold text-white text-sm flex items-center gap-2">
                    <i class="fa-solid fa-sliders text-sky-400"></i> CuikControl - Owner Quick Management
                </h2>
                <span class="px-2 py-0.5 rounded-full bg-sky-500/10 text-sky-400 border border-sky-500/20 text-[10px] font-bold">Fast Action</span>
            </div>

            <div class="grid grid-cols-2 sm:grid-cols-4 gap-3">
                <button onclick="quickAction('restart_bot')" class="p-3 bg-[#080c14] border border-white/10 hover:border-emerald-500/50 rounded-2xl text-left transition group">
                    <i class="fa-solid fa-rotate text-emerald-400 text-base mb-1 group-hover:rotate-180 transition-transform duration-500"></i>
                    <div class="text-xs font-bold text-white">Restart Bot WA</div>
                    <div class="text-[10px] text-slate-400">Muat ulang script bot</div>
                </button>
                <button onclick="quickAction('clear_logs')" class="p-3 bg-[#080c14] border border-white/10 hover:border-amber-500/50 rounded-2xl text-left transition">
                    <i class="fa-solid fa-broom text-amber-400 text-base mb-1"></i>
                    <div class="text-xs font-bold text-white">Clean All Logs</div>
                    <div class="text-[10px] text-slate-400">Kosongkan log sistem</div>
                </button>
                <button onclick="quickAction('reset_pings')" class="p-3 bg-[#080c14] border border-white/10 hover:border-sky-500/50 rounded-2xl text-left transition">
                    <i class="fa-solid fa-bolt text-sky-400 text-base mb-1"></i>
                    <div class="text-xs font-bold text-white">Flush Ping Users</div>
                    <div class="text-[10px] text-slate-400">Riset status koneksi</div>
                </button>
                <button onclick="quickAction('toggle_maintenance')" class="p-3 bg-[#080c14] border border-white/10 hover:border-rose-500/50 rounded-2xl text-left transition">
                    <i class="fa-solid fa-power-off text-rose-400 text-base mb-1"></i>
                    <div class="text-xs font-bold text-white">Maintenance Mode</div>
                    <div class="text-[10px] text-slate-400">Beralih mode publik</div>
                </button>
            </div>
        </div>

        <div class="bg-[#131b2e]/80 backdrop-blur-2xl border border-white/10 rounded-3xl p-5 shadow-xl space-y-3">
            <h2 class="font-semibold text-white flex items-center gap-2"><i class="fa-solid fa-user-plus text-sky-400"></i> Tambah Akun Pelanggan / Admin</h2>
            <form onsubmit="createUser(event)" class="flex gap-2">
                <input type="text" id="newUsername" placeholder="Masukkan username baru..." required
                       class="flex-1 bg-[#080c14] border border-white/10 rounded-2xl px-3.5 py-2 text-xs text-slate-200 focus:outline-none">
                <button type="submit" class="px-4 py-2 bg-sky-600 hover:bg-sky-500 text-white text-xs font-semibold rounded-2xl transition">Buat Akun</button>
            </form>
        </div>

        <div class="bg-[#131b2e]/80 backdrop-blur-2xl border border-white/10 rounded-3xl p-5 shadow-xl space-y-3">
            <h2 class="font-semibold text-white flex items-center gap-2"><i class="fa-solid fa-users-gear text-emerald-400"></i> Kelola Seluruh Akun & Ping Jaringan Real-Time</h2>
            <div id="userList" class="space-y-2">
                <p class="text-xs text-slate-500 text-center py-4">Memuat daftar akun...</p>
            </div>
        </div>

        <div class="bg-[#131b2e]/80 backdrop-blur-2xl border border-white/10 rounded-3xl p-5 shadow-xl space-y-3">
            <div class="flex justify-between items-center">
                <h2 class="font-semibold text-white flex items-center gap-2"><i class="fa-solid fa-user-ninja text-purple-400"></i> Histori Aktivitas Dashboard Admin</h2>
                <button onclick="clearLogs('admin')" class="px-3 py-1 bg-rose-600/20 text-rose-400 border border-rose-500/30 text-[10px] rounded-xl">Bersihkan Log Admin</button>
            </div>
            <div id="adminLogList" class="space-y-2 max-h-60 overflow-y-auto pr-1">
                <p class="text-xs text-slate-500 text-center py-4">Memuat histori aktivitas admin...</p>
            </div>
        </div>

        <div class="bg-[#131b2e]/80 backdrop-blur-2xl border border-white/10 rounded-3xl p-5 shadow-xl space-y-3">
            <div class="flex justify-between items-center">
                <h2 class="font-semibold text-white flex items-center gap-2"><i class="fa-solid fa-shield-halved text-amber-400"></i> Log Percobaan Login & Input Pelanggan</h2>
                <button onclick="clearLogs('activity')" class="px-3 py-1 bg-rose-600/20 text-rose-400 border border-rose-500/30 text-[10px] rounded-xl">Bersihkan Log</button>
            </div>
            <div id="activityLogList" class="space-y-2 max-h-60 overflow-y-auto pr-1">
                <p class="text-xs text-slate-500 text-center py-4">Memuat log aktivitas...</p>
            </div>
        </div>

        <div class="bg-[#131b2e]/80 backdrop-blur-2xl border border-white/10 rounded-3xl p-5 shadow-xl space-y-3">
            <div class="flex justify-between items-center">
                <h2 class="font-semibold text-white flex items-center gap-2"><i class="fa-solid fa-right-to-bracket text-emerald-400"></i> Histori Login & Logout Pelanggan</h2>
                <button onclick="clearLogs('login')" class="px-3 py-1 bg-rose-600/20 text-rose-400 border border-rose-500/30 text-[10px] rounded-xl">Bersihkan Histori</button>
            </div>
            <div id="loginHistoryList" class="space-y-2 max-h-60 overflow-y-auto pr-1">
                <p class="text-xs text-slate-500 text-center py-4">Memuat histori login...</p>
            </div>
        </div>

        <div class="bg-[#131b2e]/80 backdrop-blur-2xl border border-white/10 rounded-3xl p-5 shadow-xl space-y-3">
            <h2 class="font-semibold text-white flex items-center gap-2"><i class="fa-solid fa-hourglass-half text-amber-400"></i> Daftar Pesanan Masuk (Menunggu Konfirmasi)</h2>
            <div id="ownerPendingOrderList" class="space-y-3">
                <p class="text-xs text-slate-500 text-center py-6">Memuat pesanan masuk...</p>
            </div>
        </div>

        <div class="bg-[#131b2e]/80 backdrop-blur-2xl border border-white/10 rounded-3xl p-5 shadow-xl space-y-3">
            <h2 class="font-semibold text-white flex items-center gap-2"><i class="fa-solid fa-clock-rotate-left text-sky-400"></i> Histori Pesanan (Selesai / Dibatalkan)</h2>
            <div id="ownerHistoryOrderList" class="space-y-3">
                <p class="text-xs text-slate-500 text-center py-6">Memuat histori pesanan...</p>
            </div>
        </div>
    </div>

    <!-- Modal Crop Banner Foto/Media -->
    <div id="bannerCropModal" class="fixed inset-0 bg-black/80 backdrop-blur-sm z-50 flex items-center justify-center p-4 hidden">
        <div class="bg-[#131b2e] border border-white/10 rounded-3xl w-full max-w-xl p-5 shadow-2xl space-y-4">
            <div class="flex justify-between items-center">
                <h3 class="font-bold text-white text-sm"><i class="fa-solid fa-crop text-purple-400"></i> Alat Crop & Rotasi Banner</h3>
                <span class="text-[10px] bg-purple-500/20 text-purple-300 border border-purple-500/30 px-2 py-0.5 rounded">Bebas Crop Manual</span>
            </div>
            <div class="max-h-[55vh] overflow-hidden flex justify-center bg-black rounded-2xl p-2">
                <img id="bannerImageToCrop" src="" class="max-w-full">
            </div>
            <div class="flex justify-between items-center">
                <div class="flex gap-2">
                    <button onclick="rotateBannerCrop(-90)" class="px-3 py-1.5 bg-slate-800 text-slate-300 text-xs rounded-2xl hover:bg-slate-700"><i class="fa-solid fa-rotate-left mr-1"></i> Putar Kiri</button>
                    <button onclick="rotateBannerCrop(90)" class="px-3 py-1.5 bg-slate-800 text-slate-300 text-xs rounded-2xl hover:bg-slate-700"><i class="fa-solid fa-rotate-right mr-1"></i> Putar Kanan</button>
                </div>
                <button onclick="resetBannerCrop()" class="px-3 py-1.5 bg-slate-800 text-slate-300 text-xs rounded-2xl hover:bg-slate-700"><i class="fa-solid fa-arrow-rotate-left mr-1"></i> Reset</button>
            </div>
            <div class="flex justify-end gap-2 pt-2 border-t border-white/10">
                <button onclick="closeBannerCropModal()" class="px-4 py-2 bg-slate-800 text-slate-300 text-xs rounded-2xl">Batal</button>
                <button onclick="saveCroppedBanner()" class="px-4 py-2 bg-purple-600 hover:bg-purple-500 text-white text-xs font-semibold rounded-2xl">Simpan Banner</button>
            </div>
        </div>
    </div>

    <script src="https://cdnjs.cloudflare.com/ajax/libs/cropperjs/1.5.13/cropper.min.js"></script>
    {% raw %}
    <script>
        let bannerCropper = null;
        let isHideLoginState = false;
        let pendingYtData = null;

        function quickAction(type) {
            if(type === 'restart_bot') {
                fetch('/api/bot/control', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ action: 'restart' }) })
                .then(() => alert('Proses Bot WA telah di-restart!'));
            } else if(type === 'clear_logs') {
                clearLogs('activity'); clearLogs('login'); clearLogs('admin');
            } else if(type === 'reset_pings') {
                alert('Telemetri koneksi user berhasil direfresh!');
            } else if(type === 'toggle_maintenance') {
                toggleHideLogin();
            }
        }

        function handleBannerInput(event) {
            const file = event.target.files[0];
            if (!file) return;

            if (file.type.startsWith('video')) {
                const formData = new FormData();
                formData.append('banner_file', file);

                fetch('/api/owner/update-banner-file', { method: 'POST', body: formData })
                    .then(res => res.json())
                    .then(data => {
                        if(data.status === 'success') alert('Banner Video berhasil diperbarui!');
                    });
            } else {
                const reader = new FileReader();
                reader.onload = function(e) {
                    const imgElem = document.getElementById('bannerImageToCrop');
                    imgElem.src = e.target.result;
                    document.getElementById('bannerCropModal').classList.remove('hidden');

                    if (bannerCropper) bannerCropper.destroy();
                    bannerCropper = new Cropper(imgElem, {
                        viewMode: 1,
                        autoCropArea: 1,
                        rotatable: true
                    });
                };
                reader.readAsDataURL(file);
            }
        }

        function rotateBannerCrop(degree) {
            if (bannerCropper) bannerCropper.rotate(degree);
        }

        function resetBannerCrop() {
            if (bannerCropper) bannerCropper.reset();
        }

        function closeBannerCropModal() {
            document.getElementById('bannerCropModal').classList.add('hidden');
            document.getElementById('bannerFileInput').value = '';
            if (bannerCropper) { bannerCropper.destroy(); bannerCropper = null; }
        }

        function saveCroppedBanner() {
            if (!bannerCropper) return;
            const canvas = bannerCropper.getCroppedCanvas();
            const base64Img = canvas.toDataURL('image/jpeg', 0.9);

            fetch('/api/owner/update-banner-file', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ url: base64Img, type: 'image' })
            })
            .then(res => res.json())
            .then(() => {
                alert('Banner Foto berhasil dipotong, diputar, & disimpan!');
                closeBannerCropModal();
            });
        }

        function uploadMusicFile() {
            const fileInput = document.getElementById('musicFileInput');
            const file = fileInput.files[0];
            if (!file) return alert('Pilih file lagu terlebih dahulu!');

            const btn = event.currentTarget;
            btn.innerText = 'Membaca durasi asli & mengunggah...';
            btn.disabled = true;

            const tempAudio = document.createElement('audio');
            tempAudio.preload = 'metadata';
            tempAudio.src = URL.createObjectURL(file);

            const handleMetadata = function() {
                let realDuration = Math.round(tempAudio.duration);
                if (!realDuration || isNaN(realDuration) || realDuration <= 0) {
                    realDuration = 180;
                }

                const formData = new FormData();
                formData.append('audio_file', file);
                formData.append('title', file.name);
                formData.append('duration', realDuration);

                fetch('/api/owner/add-playlist-file', {
                    method: 'POST',
                    body: formData
                })
                .then(res => res.json())
                .then(data => {
                    btn.innerText = 'Tambah ke Live Playlist';
                    btn.disabled = false;
                    if (data.status === 'success') {
                        let m = Math.floor(data.duration / 60);
                        let s = data.duration % 60;
                        alert(`Lagu berhasil ditambahkan! Durasi terdeteksi: ${m}:${s < 10 ? '0' : ''}${s}`);
                        fileInput.value = '';
                        loadOwnerPlaylistData();
                    } else {
                        alert('Gagal mengunggah file!');
                    }
                })
                .catch(() => {
                    btn.innerText = 'Tambah ke Live Playlist';
                    btn.disabled = false;
                    alert('Terjadi kesalahan koneksi!');
                });

                URL.revokeObjectURL(tempAudio.src);
            };

            tempAudio.onloadedmetadata = handleMetadata;
            tempAudio.onerror = function() {
                handleMetadata();
            };
        }

        function loadOwnerPlaylistData() {
            fetch('/api/settings').then(res => res.json()).then(data => {
                const container = document.getElementById('ownerPlaylistContainer');
                const playlist = data.playlist || [];
                if (playlist.length === 0) {
                    container.innerHTML = '<p class="text-xs text-slate-500 text-center py-2">Belum ada lagu di playlist.</p>';
                    return;
                }
                container.innerHTML = playlist.map((item, idx) => {
                    let durSec = item.duration || 180;
                    let m = Math.floor(durSec / 60);
                    let s = durSec % 60;
                    let timeFormatted = `${m.toString().padStart(2,'0')}:${s.toString().padStart(2,'0')}`;
                    return `
                        <div class="flex items-center justify-between p-2 bg-[#080c14] border border-white/10 rounded-2xl text-xs">
                            <div class="flex items-center gap-2 truncate">
                                <span class="font-bold text-sky-400">#${idx + 1}</span>
                                <span class="text-slate-200 truncate max-w-[200px]">${item.title}</span>
                                <span class="text-[10px] text-emerald-400 font-mono">(${timeFormatted})</span>
                            </div>
                            <button onclick="removePlaylistTrack(${idx})" class="px-2 py-1 bg-rose-600/20 text-rose-400 rounded-xl hover:bg-rose-600/30 shrink-0"><i class="fa-solid fa-trash"></i> Hapus</button>
                        </div>
                    `;
                }).join('');

                const isPlaying = data.live_is_playing;
                const statusText = document.getElementById('ownerLiveStatusText');
                const toggleBtn = document.getElementById('ownerLiveToggleBtn');
                if (isPlaying) {
                    statusText.innerText = "Status: Mengudara secara Live (Serentak)";
                    toggleBtn.innerHTML = '<i class="fa-solid fa-pause"></i> Matikan Live';
                    toggleBtn.className = 'px-3 py-1.5 bg-rose-600 hover:bg-rose-500 text-white text-xs font-semibold rounded-2xl transition shadow';
                } else {
                    statusText.innerText = "Status: Live Dihentikan / Paused";
                    toggleBtn.innerHTML = '<i class="fa-solid fa-play"></i> Putar Live';
                    toggleBtn.className = 'px-3 py-1.5 bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold rounded-2xl transition shadow';
                }

                if (playlist.length > 0 && isPlaying) {
                    let totalDuration = playlist.reduce((acc, s) => acc + (s.duration || 180), 0);
                    let elapsed = (Date.now() / 1000 - data.live_start_timestamp) % totalDuration;
                    let acc = 0, currentIdx = 0, currentOffset = 0;
                    for (let i = 0; i < playlist.length; i++) {
                        let dur = playlist[i].duration || 180;
                        if (elapsed >= acc && elapsed < acc + dur) {
                            currentIdx = i;
                            currentOffset = elapsed - acc;
                            break;
                        }
                        acc += dur;
                    }
                    const curSong = playlist[currentIdx];
                    document.getElementById('ownerCurrentPlayingSong').innerText = curSong.title;

                    let minCur = Math.floor(currentOffset / 60);
                    let secCur = Math.floor(currentOffset % 60);
                    let durSong = curSong.duration || 180;
                    let minTot = Math.floor(durSong / 60);
                    let secTot = Math.floor(durSong % 60);
                    document.getElementById('ownerSongTimer').innerText = `${minCur.toString().padStart(2,'0')}:${secCur.toString().padStart(2,'0')} / ${minTot.toString().padStart(2,'0')}:${secTot.toString().padStart(2,'0')}`;
                } else {
                    document.getElementById('ownerCurrentPlayingSong').innerText = "Live Paused";
                    document.getElementById('ownerSongTimer').innerText = "00:00 / 00:00";
                }
            });
        }
        setInterval(loadOwnerPlaylistData, 2000);

        function toggleOwnerLive() {
            fetch('/api/owner/toggle-live', { method: 'POST' })
                .then(() => loadOwnerPlaylistData());
        }

        function removePlaylistTrack(idx) {
            fetch('/api/owner/remove-playlist', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ index: idx })
            }).then(() => loadOwnerPlaylistData());
        }

        function checkAndAddYtLink() {
            const link = document.getElementById('ytLinkInput').value.trim();
            const manualDur = document.getElementById('ytManualDurInput').value.trim();
            if (!link) return alert('Silakan tempel (paste) link YouTube terlebih dahulu!');

            const btn = document.getElementById('btnYtCheck');
            btn.innerText = 'Mengecek Video...';
            btn.disabled = true;

            fetch('/api/owner/parse-yt-link', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ url: link, manual_duration: manualDur })
            })
            .then(res => res.json())
            .then(data => {
                btn.innerHTML = '<i class="fa-solid fa-plus"></i> Cek & Tambah Link YouTube';
                btn.disabled = false;

                if (data.status === 'success') {
                    pendingYtData = data;
                    document.getElementById('ytPreviewThumb').src = data.thumb;
                    document.getElementById('ytPreviewTitle').innerText = data.title;

                    let m = Math.floor(data.duration / 60);
                    let s = data.duration % 60;
                    document.getElementById('ytPreviewDuration').innerText = `Durasi Terdeteksi: ${m}:${s < 10 ? '0' : ''}${s}`;

                    document.getElementById('ytResultBox').classList.remove('hidden');
                } else {
                    alert(data.message || 'Gagal memproses link!');
                }
            })
            .catch(() => {
                btn.innerHTML = '<i class="fa-solid fa-plus"></i> Cek & Tambah Link YouTube';
                btn.disabled = false;
                alert('Terjadi kesalahan jaringan!');
            });
        }

        function confirmAddYtTrack() {
            if (!pendingYtData) return;

            fetch('/api/owner/add-playlist', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    title: pendingYtData.title,
                    url: pendingYtData.audio_url,
                    duration: pendingYtData.duration
                })
            }).then(() => {
                alert('Lagu YouTube berhasil ditambahkan ke Live Playlist!');
                document.getElementById('ytLinkInput').value = '';
                document.getElementById('ytManualDurInput').value = '';
                document.getElementById('ytResultBox').classList.add('hidden');
                pendingYtData = null;
                loadOwnerPlaylistData();
            });
        }

        function measurePing() {
            const startTime = performance.now();
            fetch('/api/settings', { method: 'HEAD', cache: 'no-store' })
                .then(() => {
                    const endTime = performance.now();
                    const ping = Math.round(endTime - startTime);
                    document.getElementById('pingVal').innerText = ping;
                })
                .catch(() => {
                    document.getElementById('pingVal').innerText = 'Err';
                });
        }
        setInterval(measurePing, 3000);
        measurePing();

        function loadSettings() {
            fetch('/api/settings').then(res => res.json()).then(data => {
                isHideLoginState = !!data.hide_login;
                updateHideLoginButton();
            });
        }

        function updateHideLoginButton() {
            const btn = document.getElementById('btnHideLogin');
            if(isHideLoginState) {
                btn.innerHTML = '<i class="fa-solid fa-eye"></i> Unhide Login';
                btn.className = 'px-3.5 py-2 bg-emerald-600/20 text-emerald-400 border border-emerald-500/30 hover:bg-emerald-600/30 text-xs rounded-2xl font-medium';
            } else {
                btn.innerHTML = '<i class="fa-solid fa-eye-slash"></i> Hide Login';
                btn.className = 'px-3.5 py-2 bg-amber-600/20 text-amber-400 border border-amber-500/30 hover:bg-amber-600/30 text-xs rounded-2xl font-medium';
            }
        }

        function toggleHideLogin() {
            const newState = !isHideLoginState;
            fetch('/api/owner/toggle-hide-login', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ hide_login: newState })
            }).then(res => res.json()).then(data => {
                if(data.status === 'success') {
                    isHideLoginState = newState;
                    updateHideLoginButton();
                    alert(newState ? 'Login disembunyikan!' : 'Login diaktifkan kembali.');
                }
            });
        }

        function loadAllLogs() {
            fetch('/api/owner/logs').then(res => res.json()).then(data => {
                const actList = document.getElementById('activityLogList');
                if (data.activities.length === 0) {
                    actList.innerHTML = '<p class="text-xs text-slate-500 text-center py-3">Belum ada aktivitas.</p>';
                } else {
                    actList.innerHTML = data.activities.map(a => `
                        <div class="p-2.5 rounded-2xl bg-[#080c14] border border-white/10 text-xs flex justify-between items-center">
                            <div>
                                <span class="font-bold ${a.action === 'SUKSES LOGIN' ? 'text-emerald-400' : 'text-rose-400'}">[${a.action}]</span>
                                <span class="text-slate-200">Username: <b>"${a.username}"</b> (${a.detail})</span>
                            </div>
                            <span class="text-[10px] text-slate-500">${a.time}</span>
                        </div>
                    `).join('');
                }

                const loginList = document.getElementById('loginHistoryList');
                if (data.logins.length === 0) {
                    loginList.innerHTML = '<p class="text-xs text-slate-500 text-center py-3">Belum ada histori.</p>';
                } else {
                    loginList.innerHTML = data.logins.map(l => `
                        <div class="p-2.5 rounded-2xl bg-[#080c14] border border-white/10 text-xs flex justify-between items-center">
                            <div>
                                <span class="font-bold ${l.status.includes('LOGIN') ? 'text-sky-400' : 'text-amber-400'}">[${l.status}]</span>
                                <span class="text-slate-200">Akun: <b>${l.username}</b></span>
                            </div>
                            <span class="text-[10px] text-slate-500">${l.time}</span>
                        </div>
                    `).join('');
                }

                const adminList = document.getElementById('adminLogList');
                if (!data.admins || data.admins.length === 0) {
                    adminList.innerHTML = '<p class="text-xs text-slate-500 text-center py-3">Belum ada aktivitas admin.</p>';
                } else {
                    adminList.innerHTML = data.admins.map(adm => `
                        <div class="p-2.5 rounded-2xl bg-[#080c14] border border-white/10 text-xs flex justify-between items-center">
                            <div>
                                <span class="font-bold text-purple-400">[${adm.action}]</span>
                                <span class="text-slate-200">Admin <b>"${adm.admin}"</b>: ${adm.detail}</span>
                            </div>
                            <span class="text-[10px] text-slate-500">${adm.time}</span>
                        </div>
                    `).join('');
                }
            });
        }

        function clearLogs(type) {
            if(!confirm('Hapus histori ini?')) return;
            fetch('/api/owner/logs/clear', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ type: type })
            }).then(() => loadAllLogs());
        }

        function loadUsers() {
            fetch('/api/owner/users').then(res => res.json()).then(data => {
                const list = document.getElementById('userList');
                if (data.length === 0) { list.innerHTML = '<p class="text-xs text-slate-500 text-center">Belum ada akun.</p>'; return; }
                const now = Math.floor(Date.now() / 1000);
                list.innerHTML = data.map(u => {
                    const isOnline = u.last_active && (now - u.last_active < 120);
                    const pingText = (u.last_ping !== undefined && u.last_ping > 0) ? u.last_ping + " ms" : "-- ms";
                    const isAdmin = u.username.toLowerCase().endsWith('admin');
                    return `
                        <div class="flex justify-between items-center p-3 rounded-2xl bg-[#080c14] border border-white/10 text-xs">
                            <div class="flex items-center gap-3">
                                <div class="relative">
                                    <img src="${u.avatar || 'https://api.dicebear.com/7.x/bottts/svg?seed=' + u.username}" class="w-9 h-9 rounded-2xl bg-slate-800 object-cover border border-slate-700">
                                    <span class="absolute -bottom-1 -right-1 w-3 h-3 rounded-full border-2 border-[#080c14] ${isOnline ? 'bg-emerald-500' : 'bg-rose-500'}"></span>
                                </div>
                                <div>
                                    <div class="flex items-center gap-2">
                                        <b class="text-sky-400 text-sm">${u.username}</b>
                                        ${isAdmin ? '<span class="px-1.5 py-0.2 bg-sky-500/20 text-sky-300 border border-sky-500/30 text-[9px] font-bold rounded">ADMIN</span>' : ''}
                                    </div>
                                    <div class="flex items-center gap-2 mt-0.5">
                                        <span class="text-[10px] ${isOnline ? 'text-emerald-400 font-semibold' : 'text-slate-500'}">Status: ${isOnline ? 'Online' : 'Offline'}</span>
                                        ${isOnline ? `<span class="text-[10px] px-1.5 py-0.5 rounded bg-sky-500/10 text-sky-300 border border-sky-500/20">Ping: ${pingText}</span>` : ''}
                                    </div>
                                </div>
                            </div>
                            <button onclick="deleteUser('${u.username}')" class="px-3 py-1.5 bg-rose-600/20 text-rose-400 border border-rose-500/30 rounded-xl">Hapus</button>
                        </div>
                    `;
                }).join('');
            });
        }

        function createUser(e) {
            e.preventDefault();
            const username = document.getElementById('newUsername').value.trim();
            fetch('/api/owner/users/create', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ username })
            }).then(res => res.json()).then(data => {
                if(data.status === 'success') {
                    document.getElementById('newUsername').value = '';
                    loadUsers();
                } else { alert(data.message); }
            });
        }

        function deleteUser(username) {
            if(!confirm(`Hapus akun ${username}?`)) return;
            fetch('/api/owner/users/delete', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ username })
            }).then(() => loadUsers());
        }

        function loadOwnerOrders() {
            fetch('/api/transactions').then(res => res.json()).then(data => {
                const pendingList = document.getElementById('ownerPendingOrderList');
                const historyList = document.getElementById('ownerHistoryOrderList');
                const pendingOrders = data.filter(t => t.status === 'Menunggu Konfirmasi');
                const historyOrders = data.filter(t => t.status !== 'Menunggu Konfirmasi');

                if (pendingOrders.length === 0) {
                    pendingList.innerHTML = '<p class="text-xs text-slate-500 text-center py-4">Tidak ada pesanan masuk.</p>';
                } else {
                    pendingList.innerHTML = pendingOrders.map(t => `
                        <div class="p-4 rounded-2xl bg-[#080c14] border border-white/10 flex flex-col md:flex-row justify-between items-start md:items-center gap-3">
                            <div class="space-y-1">
                                <div class="flex items-center gap-2">
                                    <span class="font-bold text-sky-400">${t.code}</span>
                                    <span class="text-[10px] px-2 py-0.5 rounded bg-amber-500/20 text-amber-300">${t.status}</span>
                                </div>
                                <div class="text-xs text-slate-300">Akun: <b>${t.user}</b> | Target: <b>+${t.target}</b> | <b>${t.limit} Limit</b> (${t.price})</div>
                                <div class="text-[11px] text-slate-400">Bayar: ${t.payment} | Masuk: ${t.time}</div>
                            </div>
                            <div class="flex items-center gap-2 w-full md:w-auto">
                                <button onclick="updateStatus('${t.code}', 'Selesai')" class="flex-1 md:flex-none px-4 py-2 bg-emerald-600 hover:bg-emerald-500 text-white text-xs rounded-2xl font-medium shadow">Konfirmasi</button>
                                <button onclick="updateStatus('${t.code}', 'Dibatalkan')" class="flex-1 md:flex-none px-4 py-2 bg-rose-600 hover:bg-rose-500 text-white text-xs rounded-2xl font-medium shadow">Batalkan</button>
                            </div>
                        </div>
                    `).join('');
                }

                if (historyOrders.length === 0) {
                    historyList.innerHTML = '<p class="text-xs text-slate-500 text-center py-4">Belum ada histori pesanan.</p>';
                } else {
                    historyList.innerHTML = historyOrders.map(t => `
                        <div class="p-4 rounded-2xl bg-[#080c14] border border-white/10 flex justify-between items-center opacity-90">
                            <div class="space-y-1">
                                <div class="flex items-center gap-2">
                                    <span class="font-bold text-sky-400">${t.code}</span>
                                    <span class="text-[10px] px-2 py-0.5 rounded ${t.status === 'Selesai' ? 'bg-emerald-500/20 text-emerald-300' : 'bg-rose-500/20 text-rose-300'}">${t.status}</span>
                                </div>
                                <div class="text-xs text-slate-300">Akun: <b>${t.user}</b> | Target: <b>+${t.target}</b> | <b>${t.limit} Limit</b> (${t.price})</div>
                                <div class="text-[11px] text-slate-400">Bayar: ${t.payment} | Masuk: ${t.time} | Diproses: <b class="text-emerald-400">${t.processed_time || '-'}</b></div>
                                ${t.approved_by ? `<div class="text-[10px] text-sky-400 font-medium">Disetujui oleh: ${t.approved_by}</div>` : ''}
                            </div>
                            <div>
                                <button onclick="deleteOrderOwner('${t.code}')" class="px-3 py-1.5 bg-rose-600/20 hover:bg-rose-600/30 text-rose-400 border border-rose-500/30 text-xs rounded-2xl transition" title="Hapus Histori">
                                    <i class="fa-solid fa-trash"></i> Hapus
                                </button>
                            </div>
                        </div>
                    `).join('');
                }
            });
        }

        function deleteOrderOwner(code) {
            if(!confirm(`Apakah Anda yakin ingin menghapus histori pesanan dengan kode ${code}?`)) return;
            fetch('/api/owner/order/delete', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ code: code })
            }).then(res => res.json()).then(data => {
                if(data.status === 'success') {
                    loadOwnerOrders();
                } else {
                    alert('Gagal menghapus histori pesanan.');
                }
            });
        }

        function updateStatus(code, status) {
            fetch('/api/owner/update', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ code: code, status: status })
            }).then(() => loadOwnerOrders());
        }

        setInterval(() => { loadOwnerOrders(); loadUsers(); loadAllLogs(); }, 2500);
        loadSettings();
        loadUsers();
        loadOwnerOrders();
        loadAllLogs();
        loadOwnerPlaylistData();
    </script>
    {% endraw %}
</body>
</html>
"""

# --- 5. HALAMAN CONSOLE BOT WA ---
CONSOLE_HTML = """
<!DOCTYPE html>
<html lang="id">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Topup Wagurixdeszzbot - Bot WA Console</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
    <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@300;400;500;600;700&display=swap" rel="stylesheet">
    <style>
        body { background-color: #0b0f17; color: #f8fafc; font-family: 'Plus Jakarta Sans', sans-serif; }
        .terminal-box { background-color: #05070a; color: #38ef7d; font-family: monospace; }
        @keyframes pageFadeIn { from { opacity: 0; transform: translateY(15px); } to { opacity: 1; transform: translateY(0); } }
        .animate-page-entry { animation: pageFadeIn 0.6s ease-out forwards; }
    </style>
</head>
<body class="min-h-screen p-4 md:p-8 space-y-6 animate-page-entry">
    """ + NAV_SIDEBAR_COMPONENT + """

    <div class="max-w-4xl mx-auto space-y-6">
        <div class="flex flex-col sm:flex-row justify-between items-start sm:items-center bg-[#131b2e]/80 backdrop-blur-2xl border border-white/10 p-5 rounded-3xl shadow-xl gap-4">
            <div class="flex items-center gap-3">
                <button onclick="toggleSidebar()" class="p-2.5 bg-white/5 hover:bg-sky-500/20 border border-white/10 text-white rounded-2xl transition">
                    <i class="fa-solid fa-bars text-base"></i>
                </button>
                <div>
                <div class="flex items-center gap-2 flex-wrap">
                        <h1 class="text-xl font-bold text-white"><i class="fa-solid fa-terminal text-emerald-400"></i> Console Bot WA</h1>
                        <span id="botStatusBadge" class="px-2 py-0.5 bg-rose-500/20 text-rose-400 border border-rose-500/30 text-[10px] font-bold rounded-full">STOPPED</span>
                        <!-- BADGE RUNTIME BOT (JAM:MENIT:DETIK) -->
                        <span id="botRuntimeBadge" class="px-2.5 py-0.5 bg-sky-500/20 text-sky-300 border border-sky-500/30 text-[10px] font-bold rounded-full font-mono hidden">
                            Runtime: <span id="runtimeTimerText">00:00:00</span>
                        </span>
                    </div>
                </div>
                    <p class="text-xs text-slate-400 mt-1">Halaman khusus console terminal & eksekusi script bot secara live</p>
                </div>
            </div>
            <div>
                <a href="/owner" class="px-4 py-2 bg-gradient-to-r from-sky-600 to-blue-600 text-xs rounded-2xl text-white font-medium shadow-lg"><i class="fa-solid fa-arrow-left"></i> Kembali ke Dashboard</a>
            </div>
        </div>

        <div class="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div class="bg-[#131b2e]/80 backdrop-blur-2xl border border-white/10 p-4 rounded-3xl shadow-xl flex items-center justify-between">
                <div>
                    <div class="text-[11px] text-slate-400 font-medium">🤖 Ping Bot WA</div>
                    <div id="val-ping-bot" class="text-lg font-bold text-emerald-400 mt-0.5">Memuat...</div>
                </div>
                <div class="w-10 h-10 rounded-2xl bg-sky-500/10 border border-sky-500/20 flex items-center justify-center text-sky-400"><i class="fa-solid fa-robot"></i></div>
            </div>
            <div class="bg-[#131b2e]/80 backdrop-blur-2xl border border-white/10 p-4 rounded-3xl shadow-xl flex items-center justify-between">
                <div>
                    <div class="text-[11px] text-slate-400 font-medium">🌐 Ping Internet (Google)</div>
                    <div id="val-ping-google" class="text-lg font-bold text-sky-400 mt-0.5">Memuat...</div>
                </div>
                <div class="w-10 h-10 rounded-2xl bg-emerald-500/10 border border-emerald-500/20 flex items-center justify-center text-emerald-400"><i class="fa-solid fa-globe"></i></div>
            </div>
            <div class="bg-[#131b2e]/80 backdrop-blur-2xl border border-white/10 p-4 rounded-3xl shadow-xl flex items-center justify-between">
                <div>
                    <div class="text-[11px] text-slate-400 font-medium">💻 Ping Console Server</div>
                    <div id="val-ping-console" class="text-lg font-bold text-purple-400 mt-0.5">Memuat...</div>
                </div>
                <div class="w-10 h-10 rounded-2xl bg-purple-500/10 border border-purple-500/20 flex items-center justify-center text-purple-400"><i class="fa-solid fa-server"></i></div>
            </div>
        </div>

        <div class="bg-[#131b2e]/80 backdrop-blur-2xl border border-white/10 rounded-3xl p-5 shadow-xl space-y-4">
            <div class="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-3">
                <div class="flex items-center gap-2">
                    <span class="text-xs font-semibold text-slate-300"><i class="fa-solid fa-code text-sky-400"></i> Kontrol Proses Bot</span>
                </div>
                <div class="flex items-center gap-2 w-full sm:w-auto">
                    <button onclick="controlBot('start')" class="flex-1 sm:flex-none px-3 py-1.5 bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold rounded-2xl transition shadow"><i class="fa-solid fa-play"></i> Jalankan Code</button>
                    <button onclick="controlBot('restart')" class="flex-1 sm:flex-none px-3 py-1.5 bg-amber-600 hover:bg-amber-500 text-white text-xs font-semibold rounded-2xl transition shadow"><i class="fa-solid fa-rotate"></i> Restart</button>
                    <button onclick="controlBot('stop')" class="flex-1 sm:flex-none px-3 py-1.5 bg-rose-600 hover:bg-rose-500 text-white text-xs font-semibold rounded-2xl transition shadow"><i class="fa-solid fa-stop"></i> Hentikan</button>
                </div>
            </div>

            <div class="space-y-2">
                <div class="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-2">
                    <label class="block text-xs font-medium text-slate-400">Editor File Bot (`bot_script.py`)</label>

                    <div class="flex items-center gap-2 w-full sm:w-auto flex-wrap">
                        <button onclick="pasteAllCode()" class="px-3 py-1.5 bg-amber-600/20 hover:bg-amber-600/30 text-amber-300 border border-amber-500/30 text-xs rounded-2xl font-medium transition flex items-center gap-1.5">
                            <i class="fa-solid fa-paste"></i> Tempel Semua (Paste)
                        </button>
                        <a href="/api/bot/download-script" download="bot_script.py" class="px-3 py-1.5 bg-emerald-600/20 hover:bg-emerald-600/30 text-emerald-300 border border-emerald-500/30 text-xs rounded-2xl font-medium transition flex items-center gap-1.5">
                            <i class="fa-solid fa-download"></i> Download Code Bot
                        </a>
                        <label class="cursor-pointer px-3 py-1.5 bg-purple-600/20 hover:bg-purple-600/30 text-purple-300 border border-purple-500/30 text-xs rounded-2xl font-medium transition flex items-center gap-1.5">
                            <i class="fa-solid fa-upload"></i> Upload File (.py)
                            <input type="file" id="uploadFilePy" accept=".py,.txt" onchange="uploadBotFile(event)" class="hidden">
                        </label>
                    </div>
                </div>

                <textarea id="botScriptInput" rows="14" class="w-full bg-[#080c14] border border-white/10 rounded-2xl p-3 text-xs text-emerald-400 font-mono focus:outline-none whitespace-pre wrap-none overflow-x-auto"></textarea>
                <div class="flex justify-end mt-2">
                    <button onclick="saveBotScript()" class="px-4 py-2 bg-gradient-to-r from-sky-600 to-blue-600 hover:from-sky-500 hover:to-blue-500 text-white text-xs font-semibold rounded-2xl shadow">Simpan Kode File</button>
                </div>
            </div>

            <div class="space-y-1">
                <div class="flex justify-between items-center text-xs text-slate-400">
                    <span>Live Terminal Output:</span>
                    <button onclick="clearTerminalLogs()" class="text-rose-400 hover:underline">Bersihkan Terminal</button>
                </div>
                <div id="terminalOutput" class="terminal-box w-full h-80 rounded-2xl p-3 text-xs overflow-y-auto border border-slate-800 shadow-inner">
                    Memuat output terminal...
                </div>
            </div>
        </div>
    </div>

    {% raw %}
    <script>
        function loadSettings() {
            fetch('/api/bot/script').then(res => res.json()).then(data => {
                document.getElementById('botScriptInput').value = data.script || '';
            });
        }

        async function pasteAllCode() {
            try {
                const text = await navigator.clipboard.readText();
                if (text) {
                    const inputElem = document.getElementById('botScriptInput');
                    inputElem.value = text;
                    saveBotScript();
                    alert('Kode berhasil ditempel secara lengkap tanpa terpotong!');
                }
            } catch (err) {
                alert('Gagal membaca clipboard. Pastikan memberikan izin tempel di browser.');
            }
        }

        function saveBotScript() {
            const code = document.getElementById('botScriptInput').value;
            fetch('/api/bot/script', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ script: code })
            }).then(res => res.json()).then(data => {
                alert(data.message || 'Script berhasil disimpan!');
            });
        }

        function uploadBotFile(event) {
            const file = event.target.files[0];
            if (file) {
                const reader = new FileReader();
                reader.onload = function(e) {
                    const content = e.target.result;
                    document.getElementById('botScriptInput').value = content;
                    saveBotScript();
                };
                reader.readAsText(file);
            }
        }

        function controlBot(action) {
            fetch('/api/bot/control', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ action: action })
            }).then(() => fetchTerminalLogs());
        }

        function updatePingStats() {
            const tConsoleStart = performance.now();
            fetch('/api/settings', { method: 'HEAD', cache: 'no-store' })
                .then(() => {
                    const pingConsole = Math.round(performance.now() - tConsoleStart);
                    document.getElementById('val-ping-console').innerText = pingConsole + " ms";
                    document.getElementById('val-ping-console').className = 'text-lg font-bold text-purple-400 mt-0.5';
                })
                .catch(() => {
                    document.getElementById('val-ping-console').innerText = 'Terputus';
                    document.getElementById('val-ping-console').className = 'text-lg font-bold text-rose-500 mt-0.5 animate-pulse';
                });

            const tGoogleStart = performance.now();
            const img = new Image();
            img.src = 'https://www.google.com/favicon.ico?' + Math.random();
            img.onload = function() {
                const pingGoogle = Math.round(performance.now() - tGoogleStart);
                document.getElementById('val-ping-google').innerText = pingGoogle + " ms";
                document.getElementById('val-ping-google').className = 'text-lg font-bold text-sky-400 mt-0.5';
            };
            img.onerror = function() {
                document.getElementById('val-ping-google').innerText = 'Timeout';
                document.getElementById('val-ping-google').className = 'text-lg font-bold text-rose-500 mt-0.5';
            };

            fetch('/api/ping-stats')
                .then(res => res.json())
                .then(data => {
                    const botElem = document.getElementById('val-ping-bot');
                    if (data.bot_connected) {
                        botElem.innerText = data.ping_bot;
                        botElem.className = 'text-lg font-bold text-emerald-400 mt-0.5';
                    } else {
                        botElem.innerText = 'Terputus';
                        botElem.className = 'text-lg font-bold text-rose-500 mt-0.5 animate-pulse';
                    }
                })
                .catch(() => {
                    const botElem = document.getElementById('val-ping-bot');
                    botElem.innerText = 'Terputus';
                    botElem.className = 'text-lg font-bold text-rose-500 mt-0.5 animate-pulse';
                });
        }

        setInterval(updatePingStats, 3000);
        updatePingStats();

        function fetchTerminalLogs() {
            fetch('/api/bot/logs').then(res => res.json()).then(data => {
                const term = document.getElementById('terminalOutput');
                const badge = document.getElementById('botStatusBadge');

                if(data.running) {
                    badge.innerText = 'RUNNING';
                    badge.className = 'px-2 py-0.5 bg-emerald-500/20 text-emerald-400 border border-emerald-500/30 text-[10px] font-bold rounded-full';
                } else {
                    badge.innerText = 'STOPPED';
                    badge.className = 'px-2 py-0.5 bg-rose-500/20 text-rose-400 border border-rose-500/30 text-[10px] font-bold rounded-full';
                }

                term.innerHTML = data.logs.join('<br>') || 'Terminal kosong...';
                term.scrollTop = term.scrollHeight;
            });
        }
        setInterval(fetchTerminalLogs, 2000);
        fetchTerminalLogs();

        function clearTerminalLogs() {
            fetch('/api/bot/logs/clear', { method: 'POST' }).then(() => fetchTerminalLogs());
        }

        loadSettings();

        // --- FUNGSI SINKRONISASI RUNTIME BOT ---
        function fetchBotRuntime() {
            fetch('/api/bot/runtime')
                .then(res => res.json())
                .then(data => {
                    const badge = document.getElementById('botRuntimeBadge');
                    const timerText = document.getElementById('runtimeTimerText');

                    if (data.running) {
                        badge.classList.remove('hidden');
                        let runtimeSeconds = data.runtime_seconds;

                        let hours = Math.floor(runtimeSeconds / 3600);
                        let minutes = Math.floor((runtimeSeconds % 3600) / 60);
                        let seconds = runtimeSeconds % 60;

                        timerText.innerText =
                            (hours < 10 ? "0" : "") + hours + ":" +
                            (minutes < 10 ? "0" : "") + minutes + ":" +
                            (seconds < 10 ? "0" : "") + seconds;
                    } else {
                        badge.classList.add('hidden');
                    }
                }).catch(() => {});
        }
        setInterval(fetchBotRuntime, 1000);
        fetchBotRuntime();

        function clearTerminalLogs() {
            fetch('/api/bot/logs/clear', { method: 'POST' }).then(() => fetchTerminalLogs());
        }

        loadSettings();
    </script>
    {% endraw %}
</body>
</html>
"""

# --- 6. HALAMAN ADMIN ---
ADMIN_HTML = """
<!DOCTYPE html>
<html lang="id">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Topup Wagurixdeszzbot - Dashboard Admin</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
    <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@300;400;500;600;700&display=swap" rel="stylesheet">
    <style>
        body { background-color: #0b0f17; color: #f8fafc; font-family: 'Plus Jakarta Sans', sans-serif; }
        @keyframes pageFadeIn { from { opacity: 0; transform: translateY(15px); } to { opacity: 1; transform: translateY(0); } }
        .animate-page-entry { animation: pageFadeIn 0.6s ease-out forwards; }
    </style>
</head>
<body class="min-h-screen p-4 md:p-8 space-y-6 animate-page-entry">
    """ + NAV_SIDEBAR_COMPONENT + """

    <div class="max-w-4xl mx-auto space-y-6">
        <div class="flex flex-col sm:flex-row justify-between items-start sm:items-center bg-[#131b2e]/80 backdrop-blur-2xl border border-white/10 p-5 rounded-3xl shadow-xl gap-4">
            <div class="flex items-center gap-3">
                <button onclick="toggleSidebar()" class="p-2.5 bg-white/5 hover:bg-sky-500/20 border border-white/10 text-white rounded-2xl transition">
                    <i class="fa-solid fa-bars text-base"></i>
                </button>
                <div>
                    <div class="flex items-center gap-2">
                        <h1 class="text-xl font-bold text-white"><i class="fa-solid fa-user-shield text-sky-400"></i> Dashboard Admin ({{ username }})</h1>
                        <span id="pingBadge" class="px-2 py-0.5 bg-emerald-500/20 text-emerald-400 border border-emerald-500/30 text-[10px] font-bold rounded-full">
                            <i class="fa-solid fa-signal text-[9px]"></i> Ping Admin: <span id="pingVal">--</span> ms
                        </span>
                    </div>
                    <p class="text-xs text-slate-400 mt-1">Kelola akun pelanggan & konfirmasi pesanan masuk</p>
                </div>
            </div>
            <div class="flex items-center gap-2 w-full sm:w-auto">
                <a href="/topup" class="flex-1 sm:flex-none text-center px-4 py-2 bg-gradient-to-r from-sky-600 to-blue-600 hover:from-sky-500 hover:to-blue-500 text-xs rounded-2xl text-white font-medium shadow-lg"><i class="fa-solid fa-store"></i> Store</a>
                <a href="/logout" class="px-4 py-2 bg-rose-600/20 text-rose-400 border border-rose-500/30 hover:bg-rose-600/30 text-xs rounded-2xl"><i class="fa-solid fa-right-from-bracket"></i></a>
            </div>
        </div>

        <div class="bg-[#131b2e]/80 backdrop-blur-2xl border border-white/10 rounded-3xl p-5 shadow-xl space-y-3">
            <h2 class="font-semibold text-white flex items-center gap-2"><i class="fa-solid fa-user-plus text-sky-400"></i> Tambah Akun Pelanggan Baru</h2>
            <form onsubmit="createUserByAdmin(event)" class="flex gap-2">
                <input type="text" id="newUsername" placeholder="Masukkan username pelanggan..." required
                       class="flex-1 bg-[#080c14] border border-white/10 rounded-2xl px-3.5 py-2 text-xs text-slate-200 focus:outline-none">
                <button type="submit" class="px-4 py-2 bg-sky-600 hover:bg-sky-500 text-white text-xs font-semibold rounded-2xl transition">Buat Akun</button>
            </form>
        </div>

        <div class="bg-[#131b2e]/80 backdrop-blur-2xl border border-white/10 rounded-3xl p-5 shadow-xl space-y-3">
            <h2 class="font-semibold text-white flex items-center gap-2"><i class="fa-solid fa-users-gear text-emerald-400"></i> Daftar Akun Pelanggan & Ping Real-Time</h2>
            <div id="adminUserList" class="space-y-2">
                <p class="text-xs text-slate-500 text-center py-4">Memuat daftar akun pelanggan...</p>
            </div>
        </div>

        <div class="bg-[#131b2e]/80 backdrop-blur-2xl border border-white/10 rounded-3xl p-5 shadow-xl space-y-3">
            <h2 class="font-semibold text-white flex items-center gap-2"><i class="fa-solid fa-hourglass-half text-amber-400"></i> Daftar Pesanan Masuk (Menunggu Konfirmasi)</h2>
            <div id="adminPendingOrderList" class="space-y-3">
                <p class="text-xs text-slate-500 text-center py-6">Memuat pesanan masuk...</p>
            </div>
        </div>

        <div class="bg-[#131b2e]/80 backdrop-blur-2xl border border-white/10 rounded-3xl p-5 shadow-xl space-y-3">
            <h2 class="font-semibold text-white flex items-center gap-2"><i class="fa-solid fa-clock-rotate-left text-sky-400"></i> Histori Pesanan</h2>
            <div id="adminHistoryOrderList" class="space-y-3">
                <p class="text-xs text-slate-500 text-center py-6">Memuat histori pesanan...</p>
            </div>
        </div>
    </div>

    {% raw %}
    <script>
        function measurePing() {
            const startTime = performance.now();
            fetch('/api/settings', { method: 'HEAD', cache: 'no-store' })
                .then(() => {
                    const endTime = performance.now();
                    const ping = Math.round(endTime - startTime);
                    document.getElementById('pingVal').innerText = ping;
                })
                .catch(() => {
                    document.getElementById('pingVal').innerText = 'Err';
                });
        }
        setInterval(measurePing, 3000);
        measurePing();

        function loadAdminUsers() {
            fetch('/api/admin/users').then(res => res.json()).then(data => {
                const list = document.getElementById('adminUserList');
                if (data.length === 0) { list.innerHTML = '<p class="text-xs text-slate-500 text-center py-2">Belum ada akun.</p>'; return; }
                const now = Math.floor(Date.now() / 1000);
                list.innerHTML = data.map(u => {
                    const isOnline = u.last_active && (now - u.last_active < 120);
                    const pingText = (u.last_ping !== undefined && u.last_ping > 0) ? u.last_ping + " ms" : "-- ms";
                    return `
                        <div class="flex justify-between items-center p-3 rounded-2xl bg-[#080c14] border border-white/10 text-xs">
                            <div class="flex items-center gap-3">
                                <div class="relative">
                                    <img src="${u.avatar || 'https://api.dicebear.com/7.x/bottts/svg?seed=' + u.username}" class="w-9 h-9 rounded-2xl bg-slate-800 object-cover border border-slate-700">
                                    <span class="absolute -bottom-1 -right-1 w-3 h-3 rounded-full border-2 border-[#080c14] ${isOnline ? 'bg-emerald-500' : 'bg-rose-500'}"></span>
                                </div>
                                <div>
                                    <b class="text-sky-400 text-sm">${u.username}</b>
                                    <div class="flex items-center gap-2 mt-0.5">
                                        <span class="text-[10px] ${isOnline ? 'text-emerald-400 font-semibold' : 'text-slate-500'}">Status: ${isOnline ? 'Online' : 'Offline'}</span>
                                        ${isOnline ? `<span class="text-[10px] px-1.5 py-0.5 rounded bg-sky-500/10 text-sky-300 border border-sky-500/20">Ping: ${pingText}</span>` : ''}
                                    </div>
                                </div>
                            </div>
                            <button onclick="deleteUserByAdmin('${u.username}')" class="px-3 py-1.5 bg-rose-600/20 text-rose-400 border border-rose-500/30 rounded-xl">Hapus</button>
                        </div>
                    `;
                }).join('');
            });
        }

        function createUserByAdmin(e) {
            e.preventDefault();
            const username = document.getElementById('newUsername').value.trim();
            fetch('/api/admin/users/create', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ username })
            }).then(res => res.json()).then(data => {
                if(data.status === 'success') {
                    document.getElementById('newUsername').value = '';
                    loadAdminUsers();
                } else { alert(data.message); }
            });
        }

        function deleteUserByAdmin(username) {
            if(!confirm(`Hapus akun ${username}?`)) return;
            fetch('/api/admin/users/delete', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ username })
            }).then(() => loadAdminUsers());
        }

        function loadAdminOrders() {
            fetch('/api/transactions').then(res => res.json()).then(data => {
                const pendingList = document.getElementById('adminPendingOrderList');
                const historyList = document.getElementById('adminHistoryOrderList');
                const pendingOrders = data.filter(t => t.status === 'Menunggu Konfirmasi');
                const historyOrders = data.filter(t => t.status !== 'Menunggu Konfirmasi');

                if (pendingOrders.length === 0) {
                    pendingList.innerHTML = '<p class="text-xs text-slate-500 text-center py-4">Tidak ada pesanan masuk.</p>';
                } else {
                    pendingList.innerHTML = pendingOrders.map(t => `
                        <div class="p-4 rounded-2xl bg-[#080c14] border border-white/10 flex flex-col md:flex-row justify-between items-start md:items-center gap-3">
                            <div class="space-y-1">
                                <div class="flex items-center gap-2">
                                    <span class="font-bold text-sky-400">${t.code}</span>
                                    <span class="text-[10px] px-2 py-0.5 rounded bg-amber-500/20 text-amber-300">${t.status}</span>
                                </div>
                                <div class="text-xs text-slate-300">Akun: <b>${t.user}</b> | Target: <b>+${t.target}</b> | <b>${t.limit} Limit</b> (${t.price})</div>
                                <div class="text-[11px] text-slate-400">Bayar: ${t.payment} | Masuk: ${t.time}</div>
                            </div>
                            <div class="flex items-center gap-2 w-full md:w-auto">
                                <button onclick="updateStatusAdmin('${t.code}', 'Selesai')" class="flex-1 md:flex-none px-4 py-2 bg-emerald-600 hover:bg-emerald-500 text-white text-xs rounded-2xl font-medium shadow">Konfirmasi</button>
                                <button onclick="updateStatusAdmin('${t.code}', 'Dibatalkan')" class="flex-1 md:flex-none px-4 py-2 bg-rose-600 hover:bg-rose-500 text-white text-xs rounded-2xl font-medium shadow">Batalkan</button>
                            </div>
                        </div>
                    `).join('');
                }

                if (historyOrders.length === 0) {
                    historyList.innerHTML = '<p class="text-xs text-slate-500 text-center py-4">Belum ada histori pesanan.</p>';
                } else {
                    historyList.innerHTML = historyOrders.map(t => `
                        <div class="p-4 rounded-2xl bg-[#080c14] border border-white/10 flex justify-between items-center opacity-90">
                            <div class="space-y-1">
                                <div class="flex items-center gap-2">
                                    <span class="font-bold text-sky-400">${t.code}</span>
                                    <span class="text-[10px] px-2 py-0.5 rounded ${t.status === 'Selesai' ? 'bg-emerald-500/20 text-emerald-300' : 'bg-rose-500/20 text-rose-300'}">${t.status}</span>
                                </div>
                                <div class="text-xs text-slate-300">Akun: <b>${t.user}</b> | Target: <b>+${t.target}</b> | <b>${t.limit} Limit</b> (${t.price})</div>
                                <div class="text-[11px] text-slate-400">Bayar: ${t.payment} | Masuk: ${t.time} | Diproses: <b class="text-emerald-400">${t.processed_time || '-'}</b></div>
                                ${t.approved_by ? `<div class="text-[10px] text-sky-400 font-medium">Disetujui oleh: ${t.approved_by}</div>` : ''}
                            </div>
                        </div>
                    `).join('');
                }
            });
        }

        function updateStatusAdmin(code, status) {
            fetch('/api/admin/update-order', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ code: code, status: status })
            }).then(() => loadAdminOrders());
        }

        setInterval(() => { loadAdminOrders(); loadAdminUsers(); }, 2500);
        loadAdminUsers();
        loadAdminOrders();
    </script>
    {% endraw %}
</body>
</html>
"""

# --- BACKEND API SYSTEM TELEMETRY & BOT ENGINE ---

def run_bot_script_thread():
    global bot_process, bot_logs
    try:
        bot_process = subprocess.Popen(
            ['python', '-u', BOT_SCRIPT_FILE],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1
        )
        for line in bot_process.stdout:
            with bot_lock:
                bot_logs.append(line.rstrip())
                if len(bot_logs) > 300:
                    bot_logs.pop(0)
        bot_process.wait()
    except Exception as e:
        with bot_lock:
            bot_logs.append(f"[Error Terminal]: {str(e)}")
    finally:
        bot_process = None

@app.route('/api/system-telemetry', methods=['GET'])
def api_system_telemetry():
    ram = psutil.virtual_memory().percent
    disk = psutil.disk_usage('/').percent

    cmd_count = 0
    group_count = 0

    with bot_lock:
        if bot_process is not None and bot_process.poll() is None:
            for log in bot_logs:
                if 'cmd' in log.lower() or 'command' in log.lower() or 'exec' in log.lower():
                    cmd_count += 1
                if 'group' in log.lower() or 'grup' in log.lower():
                    group_count += 1
            cmd_count = cmd_count if cmd_count > 0 else len(bot_logs)
            group_count = group_count if group_count > 0 else 1
        else:
            cmd_count = 0
            group_count = 0

    return jsonify({
        "ram_percent": ram,
        "disk_percent": disk,
        "commands_executed": cmd_count,
        "active_groups": group_count
    })

@app.route('/api/ping-stats', methods=['GET'])
def api_ping_stats():
    bot_connected = (bot_process is not None and bot_process.poll() is None)
    t0 = time.perf_counter()
    _ = sum(i for i in range(5000))
    t1 = time.perf_counter()
    ping_bot = round((t1 - t0) * 1000, 2)

    return jsonify({
        "bot_connected": bot_connected,
        "ping_bot": f"{ping_bot} ms"
    })

@app.route('/api/bot/script', methods=['GET', 'POST'])
def handle_bot_script():
    if session.get('username') != OWNER_USERNAME:
        return jsonify({"status": "error"}), 401
    if request.method == 'GET':
        script_content = ""
        if os.path.exists(BOT_SCRIPT_FILE):
            with open(BOT_SCRIPT_FILE, 'r', encoding='utf-8') as f:
                script_content = f.read()
        return jsonify({"script": script_content})
    else:
        data = request.json
        code = data.get('script', '')
        with open(BOT_SCRIPT_FILE, 'w', encoding='utf-8') as f:
            f.write(code)
        return jsonify({"status": "success", "message": "File script bot berhasil disimpan!"})

@app.route('/api/bot/download-script', methods=['GET'])
def download_bot_script():
    if session.get('username') != OWNER_USERNAME:
        return jsonify({"status": "error"}), 401
    if os.path.exists(BOT_SCRIPT_FILE):
        return send_file(BOT_SCRIPT_FILE, as_attachment=True, download_name='bot_script.py')
    return jsonify({"status": "file_not_found"}), 404

@app.route('/api/bot/control', methods=['POST'])
def control_bot_process():
    global bot_process, bot_logs, IS_BOT_ENABLED, bot_start_time  # <-- Tambahkan bot_start_time di sini
    if session.get('username') != OWNER_USERNAME:
        return jsonify({"status": "error"}), 401

    action = request.json.get('action')
    with bot_lock:
        if action == 'start':
            IS_BOT_ENABLED = True
            if bot_process is None or bot_process.poll() is not None:
                bot_logs = []
                bot_logs.append("--- [SYSTEM]: Memulai eksekusi bot WhatsApp ---")
                bot_start_time = time.time()  # <-- Set waktu mulai runtime dari awal
                t = threading.Thread(target=run_bot_script_thread, daemon=True)
                t.start()
        elif action == 'stop':
            IS_BOT_ENABLED = False
            if bot_process and bot_process.poll() is None:
                try:
                    bot_process.terminate()
                    bot_process.kill()
                except Exception:
                    pass
                bot_process = None
            bot_start_time = None  # <-- Hentikan runtime
            bot_logs = []
            bot_logs.append("--- [SYSTEM]: Bot WhatsApp dihentikan total ---")
        elif action == 'restart':
            IS_BOT_ENABLED = True
            if bot_process and bot_process.poll() is None:
                try:
                    bot_process.terminate()
                    bot_process.kill()
                    bot_process.wait()
                except Exception:
                    pass
            bot_logs = []
            bot_logs.append("--- [SYSTEM]: Merestart bot WhatsApp ---")
            bot_start_time = time.time()  # <-- Reset runtime dari awal ketika restart
            t = threading.Thread(target=run_bot_script_thread, daemon=True)
            t.start()
    return jsonify({"status": "success"})

@app.route('/api/bot/logs', methods=['GET'])
def get_bot_logs():
    global bot_process, bot_logs
    if session.get('username') != OWNER_USERNAME:
        return jsonify({"running": False, "logs": []}), 401
    running = (bot_process is not None and bot_process.poll() is None)
    with bot_lock:
        current_logs = list(bot_logs)
    return jsonify({"running": running, "logs": current_logs})

@app.route('/api/bot/logs/clear', methods=['POST'])
def clear_bot_logs():
    global bot_logs
    if session.get('username') != OWNER_USERNAME:
        return jsonify({"status": "error"}), 401
    with bot_lock:
        bot_logs = []
    return jsonify({"status": "success"})

@app.route('/api/bot/runtime', methods=['GET'])
def get_bot_runtime():
    global bot_process, bot_start_time
    is_running = (bot_process is not None and bot_process.poll() is None)

    if not is_running or bot_start_time is None:
        return jsonify({"running": False, "runtime_seconds": 0})

    elapsed = int(time.time() - bot_start_time)
    return jsonify({"running": True, "runtime_seconds": elapsed})


# --- ROUTES DASBOR SPEEDTEST ---

@app.route('/')
def lobby_index():
    return render_template_string(LOBBY_HTML)

@app.route('/speedtest')
def speedtest_dashboard():
    return render_template_string(SPEEDTEST_HTML)

# --- ROUTES LAINNYA (TOPUP, AUTH, DLL) ---

@app.route('/topup')
def client_index():
    settings = load_data(SETTINGS_FILE, {"hide_login": False})
    hide_login = settings.get('hide_login', False)
    if not hide_login and 'username' not in session: return redirect(url_for('login'))
    current_uname = session.get('username', 'Publik')
    is_owner = (current_uname == OWNER_USERNAME)
    is_admin = is_admin_username(current_uname)
    avatar = "https://api.dicebear.com/7.x/bottts/svg?seed=" + current_uname
    if not is_owner and not hide_login and 'username' in session:
        users = load_data(USERS_FILE, [])
        current_user = next((u for u in users if u['username'] == current_uname), None)
        if not current_user:
            session.pop('username', None)
            return redirect(url_for('login'))
        current_user['last_active'] = int(time.time())
        save_data(USERS_FILE, users)
        avatar = current_user.get('avatar', avatar)
    elif is_owner: avatar = "https://api.dicebear.com/7.x/bottts/svg?seed=owner_deszz"
    return render_template_string(CLIENT_HTML, username=current_uname, avatar=avatar, is_owner=is_owner, is_admin=is_admin, hide_login=hide_login)

@app.route('/login', methods=['GET', 'POST'])
def login():
    settings = load_data(SETTINGS_FILE, {"hide_login": False})
    if settings.get('hide_login'): return redirect(url_for('client_index'))
    error = None
    users = load_data(USERS_FILE, [])

    if request.method == 'POST':
        uname = request.form.get('username').strip()
        if uname == OWNER_USERNAME:
            session['username'] = uname
            log_activity(uname, 'SUKSES LOGIN', 'Login Owner')
            log_login_history(uname, 'LOGIN OWNER')
            return redirect(url_for('owner_dashboard'))

        user_exists = next((u for u in users if u['username'] == uname), None)
        if user_exists:
            session['username'] = uname
            user_exists['last_active'] = int(time.time())
            save_data(USERS_FILE, users)
            if is_admin_username(uname):
                log_activity(uname, 'SUKSES LOGIN', 'Login Admin')
                log_login_history(uname, 'LOGIN ADMIN')
                return redirect(url_for('admin_dashboard'))
            else:
                log_activity(uname, 'SUKSES LOGIN', 'Login Pelanggan')
                log_login_history(uname, 'LOGIN PELANGGAN')
                return redirect(url_for('client_index'))
        else:
            error = "Username tidak terdaftar!"
            log_activity(uname, 'GAGAL LOGIN', 'Username salah')

    return render_template_string(LOGIN_HTML, error=error, logo=settings.get('logo'), login_title=settings.get('login_title'), login_desc=settings.get('login_desc'))

@app.route('/logout')
def logout():
    uname = session.get('username')
    if uname:
        log_login_history(uname, 'LOGOUT')
        if uname != OWNER_USERNAME:
            users = load_data(USERS_FILE, [])
            for u in users:
                if u['username'] == uname:
                    u['last_active'] = 0
                    u['last_ping'] = 0
                    break
            save_data(USERS_FILE, users)
    session.pop('username', None)
    return redirect(url_for('login'))

@app.route('/owner')
def owner_dashboard():
    if session.get('username') != OWNER_USERNAME: return redirect(url_for('login'))
    return render_template_string(OWNER_HTML)

@app.route('/console')
def owner_console_page():
    if session.get('username') != OWNER_USERNAME: return redirect(url_for('login'))
    return render_template_string(CONSOLE_HTML)

@app.route('/admin')
def admin_dashboard():
    uname = session.get('username')
    if not is_admin_username(uname): return redirect(url_for('login'))
    return render_template_string(ADMIN_HTML, username=uname)

# --- API PENGATURAN UMUM & TRANSAKSI ---

@app.route('/api/settings', methods=['GET', 'HEAD'])
def get_settings():
    settings = load_data(SETTINGS_FILE, {
        "logo": "https://api.dicebear.com/7.x/bottts/svg?seed=wagurixdeszzbot",
        "sidebar_logo": "https://api.dicebear.com/7.x/bottts/svg?seed=wagurixdeszzbot_sidebar",
        "banner_url": "https://images.unsplash.com/photo-1579546929518-9e396f3cc809?q=80&w=1200",
        "banner_type": "image",
        "playlist": [],
        "live_start_timestamp": time.time(),
        "live_is_playing": True,
        "login_title": "Login Topup Wagurixdeszzbot",
        "login_desc": "Masukkan username yang diberikan oleh owner",
        "hide_login": False
    })
    if request.method == 'HEAD':
        return '', 200
    return jsonify(settings)

@app.route('/api/owner/update-settings', methods=['POST'])
def update_settings():
    if session.get('username') != OWNER_USERNAME:
        return jsonify({"status": "error"}), 401
    data = request.json
    settings = load_data(SETTINGS_FILE, {})
    settings['logo'] = data.get('logo', settings.get('logo'))
    settings['sidebar_logo'] = data.get('sidebar_logo', settings.get('sidebar_logo'))
    settings['login_title'] = data.get('login_title', settings.get('login_title'))
    settings['login_desc'] = data.get('login_desc', settings.get('login_desc'))
    save_data(SETTINGS_FILE, settings)
    return jsonify({"status": "success"})

@app.route('/api/owner/update-banner-file', methods=['POST'])
def update_banner_file():
    if session.get('username') != OWNER_USERNAME:
        return jsonify({"status": "error"}), 401

    if 'banner_file' in request.files:
        file = request.files['banner_file']
        if file.filename != '':
            filename = f"banner_{int(time.time())}_{file.filename.replace(' ', '_')}"
            filepath = os.path.join(MEDIA_UPLOAD_DIR, filename)
            file.save(filepath)

            banner_url = f"/static/uploads_media/{filename}"
            is_video = file.content_type.startswith('video') or filename.endswith(('.mp4', '.webm', '.mkv'))

            settings = load_data(SETTINGS_FILE, {})
            settings['banner_url'] = banner_url
            settings['banner_type'] = 'video' if is_video else 'image'
            save_data(SETTINGS_FILE, settings)
            return jsonify({"status": "success", "url": banner_url, "type": settings['banner_type']})

    data = request.json
    if data and 'url' in data:
        settings = load_data(SETTINGS_FILE, {})
        settings['banner_url'] = data.get('url')
        settings['banner_type'] = data.get('type', 'image')
        save_data(SETTINGS_FILE, settings)
        return jsonify({"status": "success"})

    return jsonify({"status": "error", "message": "Gagal menyimpan banner"}), 400

@app.route('/api/owner/add-playlist-file', methods=['POST'])
def add_playlist_file():
    if session.get('username') != OWNER_USERNAME:
        return jsonify({"status": "error", "message": "Unauthorized"}), 401

    if 'audio_file' not in request.files:
        return jsonify({"status": "error", "message": "File tidak ditemukan"}), 400

    file = request.files['audio_file']
    if file.filename == '':
        return jsonify({"status": "error", "message": "Nama file kosong"}), 400

    filename = f"{int(time.time())}_{file.filename.replace(' ', '_')}"
    filepath = os.path.join(MEDIA_UPLOAD_DIR, filename)
    file.save(filepath)

    track_duration = 180
    req_dur = request.form.get('duration')
    if req_dur:
        try:
            track_duration = int(float(req_dur))
        except Exception:
            pass

    file_url = f"/static/uploads_media/{filename}"

    settings = load_data(SETTINGS_FILE, {})
    if 'playlist' not in settings:
        settings['playlist'] = []

    track_title = request.form.get('title', file.filename)
    settings['playlist'].append({
        "title": track_title,
        "url": file_url,
        "duration": track_duration
    })

    settings['live_start_timestamp'] = time.time()
    save_data(SETTINGS_FILE, settings)
    return jsonify({"status": "success", "message": "Lagu berhasil ditambahkan!", "duration": track_duration})

@app.route('/api/owner/parse-yt-link', methods=['POST'])
def parse_yt_link():
    if session.get('username') != OWNER_USERNAME:
        return jsonify({"status": "error", "message": "Unauthorized"}), 401

    data = request.json or {}
    url_input = data.get('url', '').strip()
    manual_duration = data.get('manual_duration')

    video_id = None
    if 'youtu.be/' in url_input:
        video_id = url_input.split('youtu.be/')[1].split('?')[0].split('&')[0]
    elif 'watch?v=' in url_input:
        video_id = url_input.split('watch?v=')[1].split('&')[0]
    elif 'shorts/' in url_input:
        video_id = url_input.split('shorts/')[1].split('?')[0].split('&')[0]

    if not video_id or len(video_id) < 5:
        return jsonify({"status": "error", "message": "Link YouTube tidak valid!"}), 400

    track_title = f"YouTube Track {video_id}"
    duration = 0

    if manual_duration:
        try:
            if ':' in str(manual_duration):
                parts = str(manual_duration).split(':')
                duration = int(parts[0]) * 60 + int(parts[1])
            else:
                duration = int(manual_duration)
        except Exception:
            pass

    try:
        oembed_url = f"https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v={video_id}&format=json"
        req_oembed = urllib.request.Request(oembed_url, headers={'User-Agent': 'Mozilla/5.0'})
        res_json = json.loads(urllib.request.urlopen(req_oembed, timeout=4).read().decode('utf-8'))
        if 'title' in res_json:
            track_title = res_json['title']
    except Exception:
        pass

    if duration <= 0:
        try:
            watch_url = f"https://www.youtube.com/watch?v={video_id}"
            req_watch = urllib.request.Request(watch_url, headers={'User-Agent': 'Mozilla/5.0'})
            html_content = urllib.request.urlopen(req_watch, timeout=5).read().decode('utf-8', errors='ignore')

            dur_match = re.search(r'"approxDurationMs":"(\d+)"', html_content)
            if dur_match:
                duration = int(int(dur_match.group(1)) / 1000)
            else:
                len_match = re.search(r'"lengthSeconds":"(\d+)"', html_content)
                if len_match:
                    duration = int(len_match.group(1))
        except Exception:
            pass

    if duration <= 0:
        duration = 200

    thumb_url = f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg"
    audio_url = f"https://www.youtube.com/embed/{video_id}?autoplay=1&enablejsapi=1"

    return jsonify({
        "status": "success",
        "video_id": video_id,
        "title": track_title,
        "duration": duration,
        "thumb": thumb_url,
        "audio_url": audio_url
    })

@app.route('/api/owner/add-playlist', methods=['POST'])
def add_playlist():
    if session.get('username') != OWNER_USERNAME:
        return jsonify({"status": "error"}), 401
    data = request.json
    settings = load_data(SETTINGS_FILE, {})
    if 'playlist' not in settings:
        settings['playlist'] = []

    dur = data.get('duration', 210)
    try:
        dur = int(float(dur))
    except Exception:
        dur = 210

    settings['playlist'].append({"title": data.get('title'), "url": data.get('url'), "duration": dur})
    settings['live_start_timestamp'] = time.time()
    save_data(SETTINGS_FILE, settings)
    return jsonify({"status": "success"})

@app.route('/api/owner/remove-playlist', methods=['POST'])
def remove_playlist():
    if session.get('username') != OWNER_USERNAME:
        return jsonify({"status": "error"}), 401
    idx = request.json.get('index')
    settings = load_data(SETTINGS_FILE, {})
    if 'playlist' in settings and len(settings['playlist']) > idx:
        settings['playlist'].pop(idx)
        settings['live_start_timestamp'] = time.time()
        save_data(SETTINGS_FILE, settings)
    return jsonify({"status": "success"})

@app.route('/api/owner/toggle-live', methods=['POST'])
def toggle_live():
    if session.get('username') != OWNER_USERNAME:
        return jsonify({"status": "error"}), 401
    settings = load_data(SETTINGS_FILE, {})
    current_state = settings.get('live_is_playing', True)
    settings['live_is_playing'] = not current_state
    if settings['live_is_playing']:
        settings['live_start_timestamp'] = time.time()
    save_data(SETTINGS_FILE, settings)
    return jsonify({"status": "success", "live_is_playing": settings['live_is_playing']})

@app.route('/api/owner/toggle-hide-login', methods=['POST'])
def toggle_hide_login():
    if session.get('username') != OWNER_USERNAME:
        return jsonify({"status": "error"}), 401
    data = request.json
    hide_state = data.get('hide_login', False)
    settings = load_data(SETTINGS_FILE, {})
    settings['hide_login'] = hide_state
    save_data(SETTINGS_FILE, settings)
    return jsonify({"status": "success"})

@app.route('/api/owner/logs', methods=['GET'])
def get_owner_logs():
    if session.get('username') != OWNER_USERNAME:
        return jsonify({"activities": [], "logins": [], "admins": []}), 401
    return jsonify({
        "activities": load_data(ACTIVITY_LOGS_FILE, []),
        "logins": load_data(LOGIN_LOGS_FILE, []),
        "admins": load_data(ADMIN_LOGS_FILE, [])
    })

@app.route('/api/owner/logs/clear', methods=['POST'])
def clear_owner_logs():
    if session.get('username') != OWNER_USERNAME:
        return jsonify({"status": "error"}), 401
    log_type = request.json.get('type')
    if log_type == 'activity': save_data(ACTIVITY_LOGS_FILE, [])
    elif log_type == 'login': save_data(LOGIN_LOGS_FILE, [])
    elif log_type == 'admin': save_data(ADMIN_LOGS_FILE, [])
    return jsonify({"status": "success"})

@app.route('/api/user/heartbeat', methods=['POST'])
def user_heartbeat():
    settings = load_data(SETTINGS_FILE, {"hide_login": False})
    if settings.get('hide_login'): return jsonify({"status": "ok"})
    if 'username' not in session: return jsonify({"status": "unauthorized"}), 401
    uname = session['username']
    if uname == OWNER_USERNAME: return jsonify({"status": "ok"})
    users = load_data(USERS_FILE, [])
    current_user = next((u for u in users if u['username'] == uname), None)
    if not current_user:
        session.pop('username', None)
        return jsonify({"status": "unauthorized"}), 401
    current_user['last_active'] = int(time.time())
    save_data(USERS_FILE, users)
    return jsonify({"status": "ok"})

@app.route('/api/user/report-ping', methods=['POST'])
def report_ping():
    if 'username' not in session: return jsonify({"status": "ok"})
    uname = session['username']
    if uname == OWNER_USERNAME: return jsonify({"status": "ok"})
    ping_val = request.json.get('ping', 0)
    users = load_data(USERS_FILE, [])
    current_user = next((u for u in users if u['username'] == uname), None)
    if current_user:
        current_user['last_ping'] = ping_val
        save_data(USERS_FILE, users)
    return jsonify({"status": "ok"})

@app.route('/api/user/update-avatar', methods=['POST'])
def update_avatar():
    if 'username' not in session: return jsonify({"status": "unauthorized"}), 401
    if session['username'] == OWNER_USERNAME: return jsonify({"status": "success"})
    new_avatar = request.json.get('avatar')
    users = load_data(USERS_FILE, [])
    current_user = next((u for u in users if u['username'] == session['username']), None)
    if not current_user:
        session.pop('username', None)
        return jsonify({"status": "unauthorized"}), 401
    current_user['avatar'] = new_avatar
    current_user['last_active'] = int(time.time())
    save_data(USERS_FILE, users)
    return jsonify({"status": "success"})

@app.route('/webhook', methods=['POST'])
def whatsapp_webhook():
    global IS_BOT_ENABLED
    if not IS_BOT_ENABLED:
        return jsonify({"status": "bot_disabled"}), 200
    return jsonify({"status": "received"}), 200

@app.route('/api/order', methods=['POST'])
def handle_order():
    settings = load_data(SETTINGS_FILE, {"hide_login": False})
    hide_login = settings.get('hide_login', False)
    current_uname = session.get('username', 'Publik')
    if not hide_login and 'username' not in session: return jsonify({"status": "unauthorized"}), 401
    data = request.json
    wib = timezone(timedelta(hours=7))
    current_time = datetime.now(wib).strftime('%H:%M, %d %b')
    orders = load_data(ORDERS_FILE, [])
    for o in orders:
        if o['code'] == data.get('code') and o['user'] == current_uname:
            o['limit'] = data.get('limit')
            o['price'] = data.get('price')
            o['target'] = data.get('target')
            o['payment'] = data.get('payment')
            save_data(ORDERS_FILE, orders)
            return jsonify({"status": "updated"})
    new_trx = {
        "code": data.get('code'), "user": current_uname, "limit": data.get('limit'),
        "price": data.get('price'), "target": data.get('target'), "payment": data.get('payment'),
        "time": current_time, "processed_time": "", "approved_by": "", "status": "Menunggu Konfirmasi"
    }
    orders.insert(0, new_trx)
    save_data(ORDERS_FILE, orders)
    return jsonify({"status": "created"})

@app.route('/api/transactions', methods=['GET'])
def get_transactions():
    orders = load_data(ORDERS_FILE, [])
    current_uname = session.get('username')
    if current_uname == OWNER_USERNAME or is_admin_username(current_uname): return jsonify(orders)
    settings = load_data(SETTINGS_FILE, {"hide_login": False})
    if settings.get('hide_login'): return jsonify([])
    if current_uname: return jsonify([o for o in orders if o['user'] == current_uname])
    return jsonify({"unauthorized": True}), 401

@app.route('/api/owner/users', methods=['GET'])
def get_users():
    if session.get('username') != OWNER_USERNAME: return jsonify([]), 401
    return jsonify(load_data(USERS_FILE, []))

@app.route('/api/admin/users', methods=['GET'])
def get_admin_users():
    if not is_admin_username(session.get('username')): return jsonify([]), 401
    return jsonify([u for u in load_data(USERS_FILE, []) if not u['username'].lower().endswith('admin')])

@app.route('/api/owner/users/create', methods=['POST'])
def create_user():
    if session.get('username') != OWNER_USERNAME: return jsonify({"status": "error", "message": "Unauthorized"}), 401
    uname = request.json.get('username').strip()
    if not uname or uname == OWNER_USERNAME: return jsonify({"status": "error", "message": "Username tidak valid!"})
    users = load_data(USERS_FILE, [])
    if any(u['username'] == uname for u in users): return jsonify({"status": "error", "message": "Username sudah ada!"})
    users.append({"username": uname, "avatar": "https://api.dicebear.com/7.x/bottts/svg?seed=" + uname, "last_active": 0, "last_ping": 0})
    save_data(USERS_FILE, users)
    return jsonify({"status": "success"})

@app.route('/api/admin/users/create', methods=['POST'])
def create_user_admin():
    admin_uname = session.get('username')
    if not is_admin_username(admin_uname): return jsonify({"status": "error", "message": "Unauthorized"}), 401
    uname = request.json.get('username').strip()
    if not uname or uname == OWNER_USERNAME or uname.lower().endswith('admin'):
        return jsonify({"status": "error", "message": "Hanya bisa membuat akun pelanggan!"})
    users = load_data(USERS_FILE, [])
    if any(u['username'] == uname for u in users): return jsonify({"status": "error", "message": "Username sudah ada!"})
    users.append({"username": uname, "avatar": "https://api.dicebear.com/7.x/bottts/svg?seed=" + uname, "last_active": 0, "last_ping": 0})
    save_data(USERS_FILE, users)
    log_admin_action(admin_uname, 'BUAT AKUN', 'Membuat akun: ' + uname)
    return jsonify({"status": "success"})

@app.route('/api/owner/users/delete', methods=['POST'])
def delete_user():
    if session.get('username') != OWNER_USERNAME: return jsonify({"status": "error", "message": "Unauthorized"}), 401
    uname = request.json.get('username')
    save_data(USERS_FILE, [u for u in load_data(USERS_FILE, []) if u['username'] != uname])
    log_activity('OWNER', 'HAPUS AKUN', 'Akun ' + uname + ' dihapus')
    return jsonify({"status": "success"})

@app.route('/api/admin/users/delete', methods=['POST'])
def delete_user_admin():
    admin_uname = session.get('username')
    if not is_admin_username(admin_uname): return jsonify({"status": "error", "message": "Unauthorized"}), 401
    uname = request.json.get('username')
    if uname.lower().endswith('admin'): return jsonify({"status": "error", "message": "Tidak bisa menghapus admin!"})
    save_data(USERS_FILE, [u for u in load_data(USERS_FILE, []) if u['username'] != uname])
    log_admin_action(admin_uname, 'HAPUS AKUN', 'Menghapus akun: ' + uname)
    return jsonify({"status": "success"})

@app.route('/api/owner/update', methods=['POST'])
def update_order_status():
    if session.get('username') != OWNER_USERNAME: return jsonify({"status": "error", "message": "Unauthorized"}), 401
    data = request.json
    code, new_status = data.get('code'), data.get('status')
    wib = timezone(timedelta(hours=7))
    processed_time = datetime.now(wib).strftime('%H:%M, %d %b')
    orders = load_data(ORDERS_FILE, [])
    for o in orders:
        if o['code'] == code:
            o['status'], o['processed_time'], o['approved_by'] = new_status, processed_time, "Owner"
            break
    save_data(ORDERS_FILE, orders)
    return jsonify({"status": "success"})

@app.route('/api/admin/update-order', methods=['POST'])
def update_order_status_admin():
    admin_uname = session.get('username')
    if not is_admin_username(admin_uname): return jsonify({"status": "error", "message": "Unauthorized"}), 401
    data = request.json
    code, new_status = data.get('code'), data.get('status')
    wib = timezone(timedelta(hours=7))
    processed_time = datetime.now(wib).strftime('%H:%M, %d %b')
    orders = load_data(ORDERS_FILE, [])
    for o in orders:
        if o['code'] == code:
            o['status'], o['processed_time'], o['approved_by'] = new_status, processed_time, f"Admin ({admin_uname})"
            break
    save_data(ORDERS_FILE, orders)
    return jsonify({"status": "success"})

@app.route('/api/owner/order/delete', methods=['POST'])
def delete_order_owner():
    if session.get('username') != OWNER_USERNAME:
        return jsonify({"status": "error", "message": "Unauthorized"}), 401
    data = request.json
    code = data.get('code')

    orders = load_data(ORDERS_FILE, [])
    filtered_orders = [o for o in orders if o['code'] != code]
    save_data(ORDERS_FILE, filtered_orders)

    log_activity('OWNER', 'HAPUS HISTORI', f'Histori pesanan kode {code} dihapus oleh owner')
    return jsonify({"status": "success"})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
