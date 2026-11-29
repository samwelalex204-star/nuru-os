#!/usr/bin/env python3
"""Nuru Settings: Wi-Fi, display, sound, language, updates, storage, about, install."""
import glob
import os
import platform
import shutil
import subprocess
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nuru_common as nc  # noqa: E402
from gi.repository import GLib, Gtk  # noqa: E402


def page_box(title_key):
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
    box.set_margin_top(28)
    box.set_margin_start(36)
    box.set_margin_end(36)
    box.set_margin_bottom(28)
    title = Gtk.Label(label=nc.T(title_key), xalign=0)
    title.get_style_context().add_class("title")
    box.pack_start(title, False, False, 0)
    return box


def label(text, cls="subtitle", wrap=True):
    lbl = Gtk.Label(label=text, xalign=0)
    lbl.set_line_wrap(wrap)
    lbl.get_style_context().add_class(cls)
    return lbl


def button(text, cls="flat-button"):
    b = Gtk.Button(label=text)
    b.get_style_context().add_class(cls)
    b.set_halign(Gtk.Align.START)
    return b


def in_thread(work, done):
    """Run work() off the UI thread, then done(result) on it."""
    def runner():
        result = work()
        GLib.idle_add(lambda: (done(result), False)[1])
    threading.Thread(target=runner, daemon=True).start()


# ---------------------------------------------------------------- pages
def wifi_page(win):
    box = page_box("wifi")
    status = label("")
    box.pack_start(status, False, False, 0)
    listbox = Gtk.ListBox()
    listbox.get_style_context().add_class("card")
    scan = button(nc.T("scan"), "big-button")
    reset = button(nc.L("Restart Wi-Fi", "Washa upya Wi-Fi"), "flat-button")
    btns = Gtk.Box(spacing=12)
    btns.pack_start(scan, False, False, 0)
    btns.pack_start(reset, False, False, 0)
    box.pack_start(btns, False, False, 0)
    box.pack_start(label(nc.L("No networks showing? Tap Restart Wi-Fi. Nuru also does this by itself "
                              "when the Wi-Fi chip stops responding.",
                              "Mitandao haionekani? Bonyeza Washa upya Wi-Fi. Nuru pia hufanya hivi "
                              "yenyewe chipu ya Wi-Fi ikiacha kufanya kazi."), "video-meta"), False, False, 0)
    sc = Gtk.ScrolledWindow()
    sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    sc.add(listbox)
    box.pack_start(sc, True, True, 0)

    def connect(ssid, secured):
        password = None
        if secured:
            dialog = Gtk.Dialog(title=ssid, transient_for=win, modal=True)
            dialog.add_button(nc.T("connect"), Gtk.ResponseType.OK)
            entry = Gtk.Entry()
            entry.set_visibility(False)
            entry.set_placeholder_text(nc.T("password"))
            entry.connect("activate", lambda e: dialog.response(Gtk.ResponseType.OK))
            area = dialog.get_content_area()
            area.set_spacing(12)
            area.set_margin_top(16)
            area.set_margin_start(16)
            area.set_margin_end(16)
            area.pack_start(entry, False, False, 0)
            dialog.show_all()
            ok = dialog.run() == Gtk.ResponseType.OK
            password = entry.get_text()
            dialog.destroy()
            if not ok:
                return
        status.set_text(nc.T("working"))
        cmd = ["nmcli", "dev", "wifi", "connect", ssid]
        if password:
            cmd += ["password", password]
        in_thread(lambda: nc.run(cmd, 60),
                  lambda r: (status.set_text(nc.T("connected") + ": " + ssid if r[0] == 0
                                             else nc.T("failed")), refresh()))

    def show(result):
        code, out = result
        for child in listbox.get_children():
            listbox.remove(child)
        seen = set()
        for line in out.splitlines():
            parts = line.split(":")
            if len(parts) < 4 or not parts[1] or parts[1] in seen:
                continue
            active, ssid, signal, security = parts[0], parts[1], parts[2], parts[3]
            seen.add(ssid)
            row = Gtk.Box(spacing=12)
            row.set_margin_top(6)
            row.set_margin_bottom(6)
            name = ssid + ("  ✓" if active == "yes" else "")
            row.pack_start(label(name, "video-title", False), True, True, 0)
            row.pack_start(label(signal + "%" + ("  · " + security if security else ""), "video-meta", False),
                           False, False, 0)
            b = button(nc.T("connect"))
            b.connect("clicked", lambda _b, s=ssid, sec=bool(security): connect(s, sec))
            row.pack_end(b, False, False, 0)
            listbox.add(row)
        listbox.show_all()
        status.set_text("" if code == 0 else nc.T("failed"))

    def refresh(*_a):
        status.set_text(nc.T("working"))
        in_thread(lambda: nc.run(["nmcli", "-t", "-f", "ACTIVE,SSID,SIGNAL,SECURITY",
                                  "dev", "wifi", "list", "--rescan", "yes"], 40), show)

    scan.connect("clicked", refresh)

    def do_reset(_b):
        reset.set_sensitive(False)
        status.set_text(nc.T("working"))
        in_thread(lambda: nc.run(["sudo", "-n", "/usr/bin/nuru-wifi-reset"], 60),
                  lambda r: (reset.set_sensitive(True), refresh()))
    reset.connect("clicked", do_reset)
    GLib.idle_add(lambda: (refresh(), False)[1])
    return box


def display_page(win):
    box = page_box("display")
    box.pack_start(label(nc.T("brightness")), False, False, 0)
    scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 5, 100, 5)
    code, out = nc.run(["brightnessctl", "-m"], 5)
    try:
        scale.set_value(float(out.split(",")[3].rstrip("%")))
    except (IndexError, ValueError):
        scale.set_value(70)
    scale.connect("value-changed",
                  lambda s: nc.run(["brightnessctl", "set", "%d%%" % s.get_value()], 5))
    box.pack_start(scale, False, False, 0)
    return box


def sound_page(win):
    box = page_box("sound")
    box.pack_start(label(nc.T("volume")), False, False, 0)
    scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 5)
    code, out = nc.run(["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"], 5)
    try:
        scale.set_value(float(out.split()[1]) * 100)
    except (IndexError, ValueError):
        scale.set_value(60)
    scale.connect("value-changed",
                  lambda s: nc.run(["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@",
                                    "%.2f" % (s.get_value() / 100)], 5))
    box.pack_start(scale, False, False, 0)
    return box


def language_page(win):
    box = page_box("language")
    settings = nc.load_settings()
    en = Gtk.RadioButton.new_with_label(None, "English")
    sw = Gtk.RadioButton.new_with_label_from_widget(en, "Kiswahili")
    (sw if settings.get("lang") == "sw" else en).set_active(True)

    def changed(_w):
        s = nc.load_settings()
        s["lang"] = "sw" if sw.get_active() else "en"
        nc.save_settings(s)
        nc.spawn(["nuru-shell-restart"])
    en.connect("toggled", changed)
    for w in (en, sw):
        w.get_style_context().add_class("title")
        box.pack_start(w, False, False, 0)
    box.pack_start(label(nc.T("lang_help")), False, False, 0)
    return box


def updates_page(win):
    box = page_box("updates")

    nuru_info = {}

    # --- Nuru OS updates (new Nuru builds, downloaded online)
    L = nc.L
    box.pack_start(label(L("Nuru OS", "Nuru OS"), "video-title"), False, False, 0)
    release = {}
    try:
        with open("/etc/nuru-release") as f:
            for ln in f:
                if "=" in ln:
                    k, v = ln.strip().split("=", 1)
                    release[k] = v.strip('"')
    except OSError:
        pass
    nuru_status = label(L("You have build ", "Una toleo ") + release.get("BUILD", "?"))
    nrow = Gtk.Box(spacing=12)
    ncheck = button(L("Check for Nuru updates", "Angalia masasisho ya Nuru"), "big-button")
    ninstall = button("", "big-button")
    nrestart = button(nc.T("restart"), "flat-button")
    for w in (ninstall, nrestart):
        w.set_no_show_all(True)
    for w in (ncheck, ninstall, nrestart):
        nrow.pack_start(w, False, False, 0)
    box.pack_start(nrow, False, False, 0)
    box.pack_start(nuru_status, False, False, 0)

    def show(w):
        w.set_no_show_all(False)
        w.show_all()

    def nuru_checked(code, _c):
        ncheck.set_sensitive(True)
        cur, new = nuru_info.get("CURRENT", "0"), nuru_info.get("LATEST", "")
        if code != 0 or not new:
            nuru_status.set_text(L("Could not reach the update server. Check Wi-Fi.",
                                   "Imeshindwa kufikia seva ya masasisho. Angalia Wi-Fi."))
        elif int(new) > int(cur or 0):
            nuru_status.set_text(L("Build %s is available (you have build %s).",
                                   "Toleo %s lipo (una toleo %s).") % (new, cur))
            ninstall.set_label(L("Install build ", "Sakinisha toleo ") + new)
            show(ninstall)
        else:
            nuru_status.set_text(nc.T("up_to_date"))
        return False

    def nuru_installed(code, _c):
        ncheck.set_sensitive(True)
        ninstall.hide()
        if code == 0 and nuru_info.get("RESTART") == "1":
            nuru_status.set_text(L("Update installed. Restart to finish.", "Sasisho limesakinishwa. Washa upya kumaliza."))
            show(nrestart)
        else:
            nuru_status.set_text(nc.T("failed") if code != 0 else nc.T("up_to_date"))
        return False

    def nuru_check(_b):
        ncheck.set_sensitive(False)
        nuru_status.set_text(nc.T("working"))
        run_streaming(["check"], nuru_checked, "/usr/bin/nuru-os-update")

    def nuru_install(_b):
        ncheck.set_sensitive(False)
        ninstall.set_sensitive(False)
        nuru_status.set_text(L("Downloading and installing… keep the charger in.",
                               "Inapakua na kusakinisha… chomeka chaja."))
        run_streaming(["install"], nuru_installed, "/usr/bin/nuru-os-update")
    ncheck.connect("clicked", nuru_check)
    ninstall.connect("clicked", nuru_install)
    nrestart.connect("clicked", lambda b: subprocess.Popen(["systemctl", "reboot"]))
    sep0 = Gtk.Separator()
    sep0.set_margin_top(10)
    box.pack_start(sep0, False, False, 0)

    # --- System updates (Debian security fixes and app updates)
    box.pack_start(label(L("Debian system updates", "Masasisho ya mfumo wa Debian"), "video-title"), False, False, 0)
    box.pack_start(label(nc.T("updates_help")), False, False, 0)
    sys_status = label("")
    row = Gtk.Box(spacing=12)
    check_btn = button(nc.T("check_updates"), "big-button")
    install_btn = button(nc.T("install_updates") % 0, "big-button")
    install_btn.set_no_show_all(True)
    row.pack_start(check_btn, False, False, 0)
    row.pack_start(install_btn, False, False, 0)
    box.pack_start(row, False, False, 0)
    box.pack_start(sys_status, False, False, 0)
    log_view = Gtk.TextView(editable=False, monospace=True, cursor_visible=False)
    log_view.get_style_context().add_class("card")
    log_scroll = Gtk.ScrolledWindow()
    log_scroll.set_size_request(-1, 200)
    log_scroll.add(log_view)
    log_scroll.set_no_show_all(True)
    box.pack_start(log_scroll, True, True, 0)

    def append(text):
        buf = log_view.get_buffer()
        buf.insert(buf.get_end_iter(), text)
        log_view.scroll_to_iter(buf.get_end_iter(), 0, False, 0, 0)
        return False

    def run_streaming(args, on_done, helper="/usr/bin/nuru-system-update"):
        log_scroll.set_no_show_all(False)
        log_scroll.show_all()
        log_view.get_buffer().set_text("")

        def worker():
            count, code = None, 1
            try:
                p = subprocess.Popen(["sudo", "-n", helper] + args,
                                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
                for line in p.stdout:
                    if line.startswith("COUNT="):
                        count = int(line.split("=", 1)[1])
                    elif "=" in line and line.split("=", 1)[0] in ("CURRENT", "LATEST", "RESTART"):
                        k, v = line.strip().split("=", 1)
                        nuru_info[k] = v
                    GLib.idle_add(append, line)
                code = p.wait()
            except (OSError, ValueError) as e:
                GLib.idle_add(append, str(e) + "\n")
            GLib.idle_add(on_done, code, count)
        threading.Thread(target=worker, daemon=True).start()

    def checked(code, count):
        check_btn.set_sensitive(True)
        if code != 0 or count is None:
            sys_status.set_text(nc.T("failed"))
        elif count == 0:
            sys_status.set_text(nc.T("up_to_date"))
            install_btn.hide()
        else:
            sys_status.set_text("")
            install_btn.set_label(nc.T("install_updates") % count)
            install_btn.set_no_show_all(False)
            install_btn.show_all()
        return False

    def installed(code, _count):
        check_btn.set_sensitive(True)
        install_btn.set_sensitive(True)
        install_btn.hide()
        sys_status.set_text(nc.T("done") if code == 0 else nc.T("failed"))
        return False

    def do_check(_b):
        check_btn.set_sensitive(False)
        sys_status.set_text(nc.T("working"))
        run_streaming(["check"], checked)

    def do_install(_b):
        check_btn.set_sensitive(False)
        install_btn.set_sensitive(False)
        sys_status.set_text(nc.T("working"))
        run_streaming(["install"], installed)
    check_btn.connect("clicked", do_check)
    install_btn.connect("clicked", do_install)

    # --- YouTube engine
    sep = Gtk.Separator()
    sep.set_margin_top(10)
    box.pack_start(sep, False, False, 0)
    box.pack_start(label(nc.T("update_tube_help")), False, False, 0)
    status = label("")
    b = button(nc.T("update_tube"), "flat-button")

    def done(r):
        status.set_text(nc.T("done") if r[0] == 0 else nc.T("failed"))
        b.set_sensitive(True)

    def go(_b):
        b.set_sensitive(False)
        status.set_text(nc.T("working"))
        in_thread(lambda: nc.run(["nuru-update-tube"], 600), done)
    b.connect("clicked", go)
    box.pack_start(b, False, False, 0)
    box.pack_start(status, False, False, 0)
    return box


def ask_pin(win, title):
    """Ask for a PIN twice. Returns the PIN, or None if cancelled / invalid."""
    def one(prompt):
        dialog = Gtk.Dialog(title=title, transient_for=win, modal=True)
        dialog.add_button("OK", Gtk.ResponseType.OK)
        entry = Gtk.Entry()
        entry.set_visibility(False)
        entry.set_max_length(8)
        entry.set_input_purpose(Gtk.InputPurpose.PIN)
        entry.set_placeholder_text(prompt)
        entry.connect("activate", lambda e: dialog.response(Gtk.ResponseType.OK))
        area = dialog.get_content_area()
        area.set_spacing(12)
        area.set_margin_top(16)
        area.set_margin_start(16)
        area.set_margin_end(16)
        area.pack_start(label(prompt, "video-title"), False, False, 0)
        area.pack_start(entry, False, False, 0)
        dialog.show_all()
        ok = dialog.run() == Gtk.ResponseType.OK
        text = entry.get_text()
        dialog.destroy()
        return text if ok else None

    first = one(nc.T("new_pin"))
    if first is None:
        return None, ""
    if not (first.isdigit() and 4 <= len(first) <= 8):
        return None, nc.T("pin_short")
    second = one(nc.T("confirm_pin"))
    if second is None:
        return None, ""
    if second != first:
        return None, nc.T("pin_mismatch")
    return first, ""


def security_page(win):
    box = page_box("security")
    box.pack_start(label(nc.T("pin_help")), False, False, 0)
    status = label("")
    row = Gtk.Box(spacing=12)
    set_btn = button("", "big-button")
    remove_btn = button(nc.T("remove_pin"), "flat-button")
    lock_btn = button(nc.T("lock"), "flat-button")
    row.pack_start(set_btn, False, False, 0)
    row.pack_start(remove_btn, False, False, 0)
    row.pack_start(lock_btn, False, False, 0)
    box.pack_start(row, False, False, 0)
    box.pack_start(status, False, False, 0)

    def refresh():
        on = nc.pin_is_set()
        set_btn.set_label(nc.T("change_pin") if on else nc.T("set_pin"))
        remove_btn.set_sensitive(on)
        lock_btn.set_sensitive(on)
        status.set_text(nc.T("pin_on") if on else nc.T("pin_off"))

    def do_set(_b):
        pin, err = ask_pin(win, nc.T("set_pin"))
        if pin:
            nc.set_pin(pin)
            refresh()
        elif err:
            status.set_text(err)

    def do_remove(_b):
        nc.set_pin("")
        refresh()
    set_btn.connect("clicked", do_set)
    remove_btn.connect("clicked", do_remove)
    lock_btn.connect("clicked", lambda b: nc.spawn(["nuru-lock"]))
    refresh()

    sep = Gtk.Separator()
    sep.set_margin_top(10)
    box.pack_start(sep, False, False, 0)
    box.pack_start(label(nc.T("password_help")), False, False, 0)
    pw = button(nc.T("change_password"), "flat-button")
    pw.connect("clicked", lambda b: nc.spawn(["foot", "-e", "passwd"]))
    box.pack_start(pw, False, False, 0)
    return box


def storage_page(win):
    box = page_box("storage")
    for path, name in (("/", "Nuru OS"), (os.path.expanduser("~"), "Home")):
        try:
            u = shutil.disk_usage(path)
        except OSError:
            continue
        gb = 1024 ** 3
        box.pack_start(label("%s: %.1f GB / %.1f GB" % (name, u.used / gb, u.total / gb),
                             "video-title"), False, False, 0)
        bar = Gtk.LevelBar.new_for_interval(0, 1)
        bar.set_value(u.used / u.total if u.total else 0)
        bar.set_size_request(-1, 18)
        box.pack_start(bar, False, False, 0)
    return box


def about_page(win):
    box = page_box("about")
    logo = nc.icon("logo", 128)
    logo.set_halign(Gtk.Align.START)
    box.pack_start(logo, False, False, 0)
    box.pack_start(label("Nuru OS " + nc.VERSION, "title"), False, False, 0)
    box.pack_start(label(nc.T("tagline")), False, False, 0)
    mem = ""
    try:
        with open("/proc/meminfo") as f:
            kb = int(f.readline().split()[1])
        mem = "%.1f GB RAM" % (kb / 1024 / 1024)
    except (OSError, ValueError, IndexError):
        pass
    model = ""
    try:
        with open("/proc/device-tree/model") as f:
            model = f.read().strip("\x00\n")
    except OSError:
        model = platform.machine()
    cores = os.cpu_count() or 1
    mhz = ""
    try:
        with open("/sys/devices/system/cpu/cpu0/cpufreq/cpuinfo_max_freq") as f:
            mhz = " · %d MHz" % (int(f.read()) // 1000)
    except (OSError, ValueError):
        pass
    cpu = "%s: %d %s%s" % (nc.T("cpu"), cores, nc.T("cores"), mhz)
    for line in (model, cpu, "Linux " + platform.release(), mem):
        if line:
            box.pack_start(label(line, "video-title"), False, False, 0)
    return box


def wallpaper_page(win):
    box = page_box("wallpaper")
    flow = Gtk.FlowBox()
    flow.set_selection_mode(Gtk.SelectionMode.NONE)
    flow.set_max_children_per_line(4)
    flow.set_row_spacing(12)
    flow.set_column_spacing(12)
    current = nc.wallpaper_path()
    buttons = []

    def choose(path, btn):
        s = nc.load_settings()
        s["wallpaper"] = path
        nc.save_settings(s)
        for b in buttons:
            b.get_style_context().remove_class("selected")
        if btn is not None:
            btn.get_style_context().add_class("selected")

    for thumb in sorted(glob.glob(os.path.join(nc.WALLPAPER_DIR, "*.thumb.jpg"))):
        full = thumb.replace(".thumb.jpg", ".jpg")
        b = Gtk.Button()
        b.get_style_context().add_class("wall-choice")
        if full == current:
            b.get_style_context().add_class("selected")
        b.add(Gtk.Image.new_from_file(thumb))
        b.connect("clicked", lambda btn, f=full: choose(f, btn))
        buttons.append(b)
        flow.add(b)
    box.pack_start(flow, False, False, 0)

    own = button(nc.T("own_photo"), "big-button")

    def pick(_b):
        dlg = Gtk.FileChooserDialog(title=nc.T("own_photo"), transient_for=win,
                                    action=Gtk.FileChooserAction.OPEN)
        dlg.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "OK", Gtk.ResponseType.OK)
        flt = Gtk.FileFilter()
        flt.add_mime_type("image/jpeg")
        flt.add_mime_type("image/png")
        flt.add_mime_type("image/webp")
        dlg.add_filter(flt)
        dlg.set_current_folder(os.path.join(os.path.expanduser("~"), "Pictures"))
        if dlg.run() == Gtk.ResponseType.OK:
            src = dlg.get_filename()
            # Resize once to the screen size so the home screen never scales a big photo.
            dest = os.path.join(nc.CONFIG_DIR, "my-wallpaper.jpg")
            try:
                from gi.repository import GdkPixbuf
                pix = GdkPixbuf.Pixbuf.new_from_file(src)
                w, h = pix.get_width(), pix.get_height()
                scale = max(1366 / w, 768 / h)
                pix = pix.scale_simple(int(w * scale), int(h * scale), GdkPixbuf.InterpType.BILINEAR)
                os.makedirs(nc.CONFIG_DIR, exist_ok=True)
                pix.savev(dest, "jpeg", ["quality"], ["90"])
                choose(dest, None)
            except Exception:
                choose(src, None)
        dlg.destroy()
    own.connect("clicked", pick)
    box.pack_start(own, False, False, 0)
    return box


def datetime_page(win):
    L = nc.L
    box = page_box("datetime")
    status = label("")

    def timedatectl(*args):
        return nc.run(["timedatectl"] + list(args), 20)

    # Automatic time
    auto_row = Gtk.Box(spacing=14)
    auto_row.pack_start(label(L("Set time automatically (internet)", "Weka saa kiotomatiki (intaneti)"),
                              "video-title", False), False, False, 0)
    auto = Gtk.Switch()
    code, out = timedatectl("show", "-p", "NTP", "--value")
    auto.set_active(out.strip() == "yes")
    auto_row.pack_end(auto, False, False, 0)
    box.pack_start(auto_row, False, False, 0)

    # 24-hour clock
    fmt_row = Gtk.Box(spacing=14)
    fmt_row.pack_start(label(L("24-hour clock", "Saa 24"), "video-title", False), False, False, 0)
    h24 = Gtk.Switch()
    h24.set_active(nc.load_settings().get("clock_24h", True))

    def set_24(sw, _p):
        s = nc.load_settings()
        s["clock_24h"] = sw.get_active()
        nc.save_settings(s)
    h24.connect("notify::active", set_24)
    fmt_row.pack_end(h24, False, False, 0)
    box.pack_start(fmt_row, False, False, 0)

    # Time zone
    box.pack_start(label(L("Time zone", "Saa za eneo"), "video-title"), False, False, 0)
    zrow = Gtk.Box(spacing=10)
    zone = Gtk.Entry()
    code, cur = timedatectl("show", "-p", "Timezone", "--value")
    zone.set_text(cur.strip() or "Africa/Dar_es_Salaam")
    _c, zones_out = timedatectl("list-timezones")
    store = Gtk.ListStore(str)
    for z in zones_out.split():
        store.append([z])
    comp = Gtk.EntryCompletion(model=store, text_column=0, minimum_key_length=2)
    comp.set_match_func(lambda c, key, it, _d: key.lower() in store[it][0].lower(), None)
    zone.set_completion(comp)
    zrow.pack_start(zone, True, True, 0)
    zbtn = button(L("Apply", "Tumia"), "big-button")

    def set_zone(_b):
        z = zone.get_text().strip()
        if z not in zones_out.split():
            status.set_text(L("Unknown time zone. Start typing a city, e.g. Dar_es_Salaam.",
                              "Saa za eneo hazijulikani. Andika jina la jiji, mf. Dar_es_Salaam."))
            return
        code, _o = timedatectl("set-timezone", z)
        status.set_text(L("Time zone set to ", "Saa za eneo zimewekwa: ") + z if code == 0 else nc.T("failed"))
    zbtn.connect("clicked", set_zone)
    zrow.pack_start(zbtn, False, False, 0)
    box.pack_start(zrow, False, False, 0)

    # Manual date and time
    manual = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    manual.pack_start(label(L("Set date and time by hand", "Weka tarehe na saa mwenyewe"), "video-title"),
                      False, False, 0)
    mrow = Gtk.Box(spacing=16)
    cal = Gtk.Calendar()
    mrow.pack_start(cal, False, False, 0)
    now = time.localtime()
    hour = Gtk.SpinButton.new_with_range(0, 23, 1)
    minute = Gtk.SpinButton.new_with_range(0, 59, 1)
    hour.set_value(now.tm_hour)
    minute.set_value(now.tm_min)
    trow = Gtk.Box(spacing=6)
    trow.set_valign(Gtk.Align.START)
    trow.pack_start(hour, False, False, 0)
    trow.pack_start(Gtk.Label(label=":"), False, False, 0)
    trow.pack_start(minute, False, False, 0)
    mrow.pack_start(trow, False, False, 0)
    mbtn = button(L("Set", "Weka"), "big-button")
    mbtn.set_valign(Gtk.Align.START)

    def set_manual(_b):
        y, m, d = cal.get_date()
        stamp = "%04d-%02d-%02d %02d:%02d:00" % (y, m + 1, d, hour.get_value(), minute.get_value())
        code, _o = timedatectl("set-time", stamp)
        status.set_text(L("Date and time set.", "Tarehe na saa zimewekwa.") if code == 0 else nc.T("failed"))
    mbtn.connect("clicked", set_manual)
    mrow.pack_start(mbtn, False, False, 0)
    manual.pack_start(mrow, False, False, 0)
    box.pack_start(manual, False, False, 0)
    box.pack_start(status, False, False, 0)

    def set_auto(sw, _p):
        code, _o = timedatectl("set-ntp", "true" if sw.get_active() else "false")
        manual.set_sensitive(not sw.get_active())
        if code != 0:
            status.set_text(nc.T("failed"))
    auto.connect("notify::active", set_auto)
    manual.set_sensitive(not auto.get_active())
    return box


def install_page(win):
    box = page_box("install")
    box.pack_start(label(nc.T("install_help")), False, False, 0)
    b = button(nc.T("install_btn"), "big-button")
    b.get_style_context().add_class("danger")
    b.connect("clicked", lambda _b: nc.spawn(["foot", "-e", "sudo", "nuru-install"]))
    box.pack_start(b, False, False, 0)
    return box


PAGES = [("wifi", "wifi", wifi_page), ("wallpaper", "image", wallpaper_page),
         ("security", "lock", security_page),
         ("datetime", "clock", datetime_page),
         ("display", "display", display_page),
         ("sound", "sound", sound_page), ("language", "language", language_page),
         ("updates", "update", updates_page), ("storage", "storage", storage_page),
         ("about", "info", about_page), ("install", "install", install_page)]


class SettingsWindow(Gtk.Window):
    def __init__(self):
        super().__init__(title="Nuru Settings")
        self.set_default_size(1366, 720)
        paned = Gtk.Box()
        self.add(paned)
        side = Gtk.ListBox()
        side.get_style_context().add_class("sidebar")
        side.set_size_request(300, -1)
        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.built = {}
        for key, icon_name, _fn in PAGES:
            row = Gtk.Box(spacing=14)
            row.pack_start(nc.icon(icon_name, 28), False, False, 0)
            row.pack_start(Gtk.Label(label=nc.T(key), xalign=0), True, True, 0)
            side.add(row)
        side.connect("row-selected", self.on_row)
        paned.pack_start(side, False, False, 0)
        paned.pack_start(self.stack, True, True, 0)
        start = 0
        wanted = sys.argv[1] if len(sys.argv) > 1 else ""
        for i, (key, _icon, _fn) in enumerate(PAGES):
            if key == wanted:
                start = i
        side.select_row(side.get_row_at_index(start))

    def on_row(self, _lb, row):
        if row is None:
            return
        key, _icon, fn = PAGES[row.get_index()]
        if key not in self.built:
            page = fn(self)
            self.built[key] = page
            self.stack.add_named(page, key)
            page.show_all()
        self.stack.set_visible_child_name(key)


def main():
    GLib.set_prgname("nuru-settings")
    nc.apply_theme()
    win = SettingsWindow()
    win.connect("destroy", Gtk.main_quit)
    win.show_all()
    Gtk.main()


if __name__ == "__main__":
    main()
