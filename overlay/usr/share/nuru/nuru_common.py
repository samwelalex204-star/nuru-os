"""Shared helpers for Nuru OS apps: settings, translations, theme, icons, app list."""
import json
import os
import shutil
import signal
import subprocess

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GdkPixbuf, Gtk  # noqa: E402

NURU_DIR = os.environ.get("NURU_DIR", "/usr/share/nuru")
CONFIG_DIR = os.path.join(os.path.expanduser("~"), ".config", "nuru")
SETTINGS_FILE = os.path.join(CONFIG_DIR, "settings.json")
VERSION = "1.0"

DEFAULTS = {"lang": "en", "tube_quality": 360}

# ---------------------------------------------------------------- settings
def load_settings():
    data = dict(DEFAULTS)
    try:
        with open(SETTINGS_FILE, encoding="utf-8") as f:
            data.update(json.load(f))
    except (OSError, ValueError):
        pass
    return data


def save_settings(data):
    os.makedirs(CONFIG_DIR, exist_ok=True)
    tmp = SETTINGS_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp, SETTINGS_FILE)


# ---------------------------------------------------------------- language
STRINGS = {
    "greeting": ("Welcome", "Karibu"),
    "youtube": ("YouTube", "YouTube"),
    "browser": ("Browser", "Kivinjari"),
    "music": ("Music", "Muziki"),
    "videos": ("Videos", "Video"),
    "photos": ("Photos", "Picha"),
    "files": ("Files", "Faili"),
    "settings": ("Settings", "Mipangilio"),
    "documents": ("Documents", "Nyaraka"),
    "sheets": ("Spreadsheets", "Majedwali"),
    "slides": ("Slides", "Mawasilisho"),
    "notes": ("Notes", "Maandishi"),
    "calculator": ("Calculator", "Kikokotoo"),
    "datetime": ("Date & time", "Tarehe na saa"),
    "email": ("Email", "Barua pepe"),
    "calendar": ("Calendar", "Kalenda"),
    "clock": ("Clock", "Saa"),
    "weather": ("Weather", "Hali ya hewa"),
    "store": ("Store", "Duka"),
    "all_apps": ("All apps", "Programu zote"),
    "wallpaper": ("Wallpaper", "Picha ya skrini"),
    "own_photo": ("Use my own photo…", "Tumia picha yangu…"),
    "quick": ("Quick settings", "Mipangilio ya haraka"),
    "rotate": ("Rotate", "Zungusha"),
    "screenshot": ("Screenshot", "Piga picha skrini"),
    "screen_off": ("Screen off", "Zima skrini"),
    "battery_low": ("Battery low", "Betri iko chini"),
    "battery_low_body": ("%s%% left. Plug in the charger.", "Imebaki %s%%. Chomeka chaja."),
    "cpu": ("Processor", "Prosesa"),
    "lock": ("Lock", "Funga"),
    "enter_pin": ("Enter PIN", "Weka PIN"),
    "wrong_pin": ("Wrong PIN", "PIN si sahihi"),
    "wait_s": ("Too many tries. Wait %d s", "Majaribio mengi. Subiri sekunde %d"),
    "security": ("Security", "Usalama"),
    "pin_help": ("A 4–8 digit PIN locks the tablet when it starts and when the screen turns on.",
                 "PIN ya tarakimu 4–8 inafunga tablet inapowashwa na skrini inapowaka."),
    "set_pin": ("Set PIN", "Weka PIN"),
    "change_pin": ("Change PIN", "Badilisha PIN"),
    "remove_pin": ("Remove PIN", "Ondoa PIN"),
    "new_pin": ("New PIN", "PIN mpya"),
    "confirm_pin": ("Enter it again", "Iweke tena"),
    "pin_mismatch": ("The two PINs are different. Try again.", "PIN mbili hazifanani. Jaribu tena."),
    "pin_short": ("Use 4 to 8 digits.", "Tumia tarakimu 4 hadi 8."),
    "pin_on": ("PIN lock is on.", "Kufuli ya PIN imewashwa."),
    "pin_off": ("PIN lock is off.", "Kufuli ya PIN imezimwa."),
    "change_password": ("Change account password", "Badilisha nenosiri la akaunti"),
    "password_help": ("Used for Install to tablet and the Terminal. Default is nuru.",
                      "Inatumika kwa Sakinisha kwenye tablet na Terminal. Ya kawaida ni nuru."),
    "check_updates": ("Check for updates", "Angalia masasisho"),
    "install_updates": ("Install %d updates", "Sakinisha masasisho %d"),
    "up_to_date": ("Nuru OS is up to date.", "Nuru OS iko kwenye toleo jipya."),
    "updates_help": ("Security fixes and app updates from Debian. Keep the charger in; "
                     "this can take 10–30 minutes.",
                     "Marekebisho ya usalama na masasisho ya programu kutoka Debian. "
                     "Chomeka chaja; inaweza kuchukua dakika 10–30."),
    "cores": ("cores", "kori"),
    "terminal": ("Terminal", "Terminal"),
    "home": ("Home", "Nyumbani"),
    "apps_open": ("Open apps", "Programu zilizo wazi"),
    "no_apps": ("No apps open", "Hakuna programu iliyo wazi"),
    "close_app": ("Close app", "Funga programu"),
    "keyboard": ("Keyboard", "Kibodi"),
    "power": ("Power", "Nguvu"),
    "restart": ("Restart", "Washa upya"),
    "shutdown": ("Shut down", "Zima"),
    "search": ("Search YouTube", "Tafuta YouTube"),
    "searching": ("Searching…", "Inatafuta…"),
    "loading_video": ("Opening video…", "Inafungua video…"),
    "no_results": ("No results. Check Wi-Fi and try again.",
                   "Hakuna matokeo. Angalia Wi-Fi ujaribu tena."),
    "quality": ("Quality", "Ubora"),
    "wifi": ("Wi-Fi", "Wi-Fi"),
    "display": ("Display", "Skrini"),
    "sound": ("Sound", "Sauti"),
    "language": ("Language", "Lugha"),
    "updates": ("Updates", "Masasisho"),
    "storage": ("Storage", "Hifadhi"),
    "about": ("About", "Kuhusu"),
    "install": ("Install to tablet", "Sakinisha kwenye tablet"),
    "scan": ("Scan", "Tafuta mitandao"),
    "connect": ("Connect", "Unganisha"),
    "password": ("Password", "Nenosiri"),
    "connected": ("Connected", "Imeunganishwa"),
    "brightness": ("Brightness", "Mwangaza"),
    "volume": ("Volume", "Sauti"),
    "update_tube": ("Update YouTube engine", "Sasisha injini ya YouTube"),
    "update_tube_help": ("Run this if videos stop playing. YouTube changes often.",
                         "Bonyeza hapa video zikiacha kucheza. YouTube hubadilika mara kwa mara."),
    "working": ("Working…", "Inafanya kazi…"),
    "done": ("Done", "Imekamilika"),
    "failed": ("Failed", "Imeshindwa"),
    "lang_help": ("Restart apps to see the new language.",
                  "Fungua upya programu ili kuona lugha mpya."),
    "install_help": (
        "Copies Nuru OS from this USB drive onto the tablet's internal storage. "
        "This ERASES Windows RT and everything on the tablet. Make your recovery USB first.",
        "Inanakili Nuru OS kutoka kwenye flash hii kwenda kwenye hifadhi ya ndani ya tablet. "
        "Hii INAFUTA Windows RT na kila kitu kwenye tablet. Tengeneza recovery USB kwanza."),
    "install_btn": ("Start installer", "Anza usakinishaji"),
    "tagline": ("Your tablet, reborn.", "Tablet yako, upya."),
}


def L(en, sw):
    """Inline translation for app-specific text."""
    return sw if load_settings().get("lang") == "sw" else en


def load_json(name, default):
    try:
        with open(os.path.join(CONFIG_DIR, name), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def save_json(name, data):
    os.makedirs(CONFIG_DIR, exist_ok=True)
    path = os.path.join(CONFIG_DIR, name)
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    os.replace(path + ".tmp", path)


def play_sound(name):
    """Play one of Nuru's sounds (alarm, chime). Returns the Popen so it can be stopped."""
    path = os.path.join(NURU_DIR, "sounds", name + ".wav")
    for cmd in (["pw-play", path], ["aplay", "-q", path], ["paplay", path]):
        if have(cmd[0]):
            return spawn(cmd)
    return None


def time_format():
    return "%H:%M" if load_settings().get("clock_24h", True) else "%I:%M %p"


def T(key):
    lang = load_settings().get("lang", "en")
    pair = STRINGS.get(key, (key, key))
    return pair[1] if lang == "sw" else pair[0]


# ---------------------------------------------------------------- theme
def apply_theme():
    settings = Gtk.Settings.get_default()
    if settings is not None:
        settings.set_property("gtk-application-prefer-dark-theme", True)
    provider = Gtk.CssProvider()
    provider.load_from_path(os.path.join(NURU_DIR, "theme.css"))
    screen = Gdk.Screen.get_default()
    if screen is not None:
        Gtk.StyleContext.add_provider_for_screen(
            screen, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)


def icon(name, size=48):
    """Load one of our SVG icons as a Gtk.Image."""
    path = os.path.join(NURU_DIR, "icons", name + ".svg")
    try:
        pix = GdkPixbuf.Pixbuf.new_from_file_at_size(path, size, size)
        return Gtk.Image.new_from_pixbuf(pix)
    except Exception:  # missing icon or no SVG loader
        return Gtk.Image.new_from_icon_name("image-missing", Gtk.IconSize.DIALOG)


# ---------------------------------------------------------------- system helpers
def have(cmd):
    return shutil.which(cmd) is not None


def spawn(cmd):
    """Start a program detached from us. Returns Popen or None."""
    try:
        return subprocess.Popen(cmd, start_new_session=True,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        return None


def run(cmd, timeout=30):
    """Run a command and return (exit_code, stdout)."""
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return p.returncode, p.stdout
    except (OSError, subprocess.TimeoutExpired):
        return 1, ""


def browser_command():
    for cmd in (["chromium", "--ozone-platform=wayland", "--disable-gpu",
                 "--enable-low-end-device-mode", "--disable-smooth-scrolling",
                 "--process-per-site", "--renderer-process-limit=2",
                 "--disk-cache-size=52428800",
                 "--enable-wayland-ime", "--wayland-text-input-version=3"],
                ["firefox-esr"], ["firefox"]):
        if have(cmd[0]):
            return cmd
    return None


def browser_app_id():
    cmd = browser_command()
    return cmd[0] if cmd else "browser"


# Tiles on the home screen: (id, label key, icon, colour, command, wayland app_id)
def app_list():
    """Home screen tiles. Everything else is in All apps."""
    home = os.path.expanduser("~")
    apps = [
        ("tube", "youtube", "play", "#E53935", ["nuru-tube"], "nuru-tube"),
        ("browser", "browser", "globe", "#1E88E5", browser_command(), browser_app_id()),
        ("music", "music", "music", "#8E24AA", ["audacious"], "audacious"),
        ("videos", "videos", "film", "#00897B",
         ["thunar", os.path.join(home, "Videos")], "thunar"),
        ("photos", "photos", "image", "#F4511E",
         ["ristretto", os.path.join(home, "Pictures")], "ristretto"),
        ("files", "files", "folder", "#6D4C41", ["thunar", home], "thunar"),
        ("documents", "documents", "doc", "#1565C0", ["libreoffice", "--writer"],
         "libreoffice-writer"),
        ("email", "email", "mail", "#0277BD", ["claws-mail"], "claws-mail"),
        ("calendar", "calendar", "calendar", "#C62828", ["nuru-calendar"], "nuru-calendar"),
        ("clock", "clock", "clock", "#283593", ["nuru-clock"], "nuru-clock"),
        ("weather", "weather", "weather", "#0097A7", ["nuru-weather"], "nuru-weather"),
        ("store", "store", "bag", "#2E7D32", ["nuru-store"], "nuru-store"),
        ("settings", "settings", "gear", "#546E7A", ["nuru-settings"], "nuru-settings"),
        ("apps", "all_apps", "apps", "#37474F", ["nuru-apps"], "nuru-apps"),
    ]
    # Skip apps whose program is not installed (keeps the home screen honest)
    return [a for a in apps if a[4] is not None and (os.environ.get("NURU_DIR") or have(a[4][0]))]


WALLPAPER_DIR = os.path.join(NURU_DIR, "wallpapers")


def wallpaper_path():
    path = load_settings().get("wallpaper") or os.path.join(WALLPAPER_DIR, "nuru-glow.jpg")
    if not os.path.exists(path):
        path = os.path.join(NURU_DIR, "wallpaper.png")
    return path


def notify(title, body=""):
    spawn(["notify-send", "-a", "Nuru OS", title, body])


# Window control through the wlr foreign-toplevel protocol (labwc supports it).
def wm_focus(app_id):
    return run(["wlrctl", "toplevel", "focus", "app_id:" + app_id], 5)[0] == 0


def wm_minimize_all():
    run(["wlrctl", "toplevel", "minimize"], 5)


def wm_close_focused():
    run(["wlrctl", "toplevel", "close", "state:focused"], 5)


# ---------------------------------------------------------------- PIN lock
def _pin_hash(pin, salt):
    import hashlib
    return hashlib.pbkdf2_hmac("sha256", pin.encode(), bytes.fromhex(salt), 20000).hex()


def pin_is_set():
    return bool(load_settings().get("pin_hash"))


def set_pin(pin):
    s = load_settings()
    if pin:
        salt = os.urandom(16).hex()
        s["pin_salt"], s["pin_hash"] = salt, _pin_hash(pin, salt)
    else:
        s.pop("pin_salt", None)
        s.pop("pin_hash", None)
    save_settings(s)


def check_pin(pin):
    s = load_settings()
    if not s.get("pin_hash"):
        return True
    return _pin_hash(pin, s.get("pin_salt", "")) == s["pin_hash"]


def toggle_keyboard():
    # Squeekboard (pops up by itself in text boxes) is controlled over D-Bus
    code, out = run(["busctl", "--user", "get-property", "sm.puri.OSK0", "/sm/puri/OSK0",
                     "sm.puri.OSK0", "Visible"], 5)
    if code == 0:
        visible = out.strip().endswith("true")
        run(["busctl", "--user", "call", "sm.puri.OSK0", "/sm/puri/OSK0", "sm.puri.OSK0",
             "SetVisible", "b", "false" if visible else "true"], 5)
        return
    code, out = run(["pgrep", "-f", "wvkbd"], 5)
    for pid in out.split():
        try:
            os.kill(int(pid), signal.SIGRTMIN)
        except (OSError, ValueError):
            pass
