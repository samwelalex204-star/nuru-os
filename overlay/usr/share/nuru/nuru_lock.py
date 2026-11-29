#!/usr/bin/env python3
"""Nuru lock screen: wallpaper, clock and a touch PIN pad.

Covers the whole screen (above apps and the bar) until the right PIN is entered.
Only one copy runs at a time. Does nothing if no PIN is set.
"""
import fcntl
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nuru_common as nc  # noqa: E402
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

try:
    import gi
    gi.require_version("GtkLayerShell", "0.1")
    from gi.repository import GtkLayerShell  # type: ignore
    HAVE_LAYER = GtkLayerShell.is_supported() if hasattr(GtkLayerShell, "is_supported") else True
except (ImportError, ValueError):
    GtkLayerShell = None
    HAVE_LAYER = False

MAX_LEN = 8


class LockWindow(Gtk.Window):
    def __init__(self):
        super().__init__(title="Nuru Lock")
        self.pin = ""
        self.fails = 0
        self.blocked_until = 0
        self.get_style_context().add_class("home")
        css = Gtk.CssProvider()
        css.load_from_data(('.home { background-image: linear-gradient(rgba(0,0,0,0.55), '
                            'rgba(0,0,0,0.55)), url("file://%s"); background-size: cover; '
                            'background-position: center; }' % nc.wallpaper_path()).encode())
        self.get_style_context().add_provider(css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 2)
        if HAVE_LAYER:
            GtkLayerShell.init_for_window(self)
            GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
            for edge in (GtkLayerShell.Edge.TOP, GtkLayerShell.Edge.BOTTOM,
                         GtkLayerShell.Edge.LEFT, GtkLayerShell.Edge.RIGHT):
                GtkLayerShell.set_anchor(self, edge, True)
            GtkLayerShell.set_exclusive_zone(self, -1)
            if hasattr(GtkLayerShell, "set_keyboard_mode"):
                GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.EXCLUSIVE)
            GtkLayerShell.set_namespace(self, "nuru-lock")
        else:
            self.set_default_size(1366, 768)

        root = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=80)
        root.set_halign(Gtk.Align.CENTER)
        root.set_valign(Gtk.Align.CENTER)
        self.add(root)

        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        left.set_valign(Gtk.Align.CENTER)
        logo = nc.icon("logo", 96)
        logo.set_halign(Gtk.Align.START)
        left.pack_start(logo, False, False, 0)
        self.clock = Gtk.Label(xalign=0)
        self.clock.get_style_context().add_class("lock-clock")
        self.date = Gtk.Label(xalign=0)
        self.date.get_style_context().add_class("home-date")
        left.pack_start(self.clock, False, False, 0)
        left.pack_start(self.date, False, False, 0)
        root.pack_start(left, False, False, 0)

        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        self.prompt = Gtk.Label(label=nc.T("enter_pin"))
        self.prompt.get_style_context().add_class("video-title")
        self.dots = Gtk.Label(label=" ")
        self.dots.get_style_context().add_class("pin-dots")
        right.pack_start(self.prompt, False, False, 0)
        right.pack_start(self.dots, False, False, 0)
        pad = Gtk.Grid(row_spacing=12, column_spacing=12)
        keys = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "⌫", "0", "OK"]
        for i, k in enumerate(keys):
            b = Gtk.Button(label=k)
            b.get_style_context().add_class("pin-key")
            if k == "OK":
                b.get_style_context().add_class("pin-ok")
            b.set_size_request(96, 72)
            b.connect("clicked", lambda _b, key=k: self.press(key))
            pad.attach(b, i % 3, i // 3, 1, 1)
        right.pack_start(pad, False, False, 0)
        root.pack_start(right, False, False, 0)

        self.connect("key-press-event", self.on_key)
        self.connect("delete-event", lambda *a: True)   # cannot be closed
        self.tick()
        GLib.timeout_add_seconds(5, self.tick)

    def tick(self):
        self.clock.set_text(time.strftime("%H:%M"))
        self.date.set_text(time.strftime("%A, %d %B"))
        return True

    def on_key(self, _w, ev):
        name = Gdk.keyval_name(ev.keyval) or ""
        if name.isdigit() or name.startswith("KP_") and name[3:].isdigit():
            self.press(name[-1])
        elif name == "BackSpace":
            self.press("⌫")
        elif name in ("Return", "KP_Enter"):
            self.press("OK")
        return True

    def press(self, key):
        now = time.time()
        if now < self.blocked_until:
            self.prompt.set_text(nc.T("wait_s") % int(self.blocked_until - now + 1))
            return
        if key == "⌫":
            self.pin = self.pin[:-1]
        elif key == "OK":
            self.try_unlock()
            return
        elif len(self.pin) < MAX_LEN:
            self.pin += key
        self.dots.set_text("● " * len(self.pin) or " ")
        # Unlock as soon as a correct PIN of 4+ digits is typed (no need to press OK)
        if len(self.pin) >= 4 and nc.check_pin(self.pin):
            Gtk.main_quit()

    def try_unlock(self):
        if nc.check_pin(self.pin):
            Gtk.main_quit()
            return
        self.fails += 1
        self.pin = ""
        self.dots.set_text(" ")
        if self.fails >= 5:
            self.blocked_until = time.time() + 30
            self.fails = 0
            self.prompt.set_text(nc.T("wait_s") % 30)
        else:
            self.prompt.set_text(nc.T("wrong_pin"))


def main():
    if not nc.pin_is_set() and "--force" not in sys.argv:
        return
    os.makedirs(nc.CONFIG_DIR, exist_ok=True)
    lock_file = open(os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "nuru-lock.pid"), "w")
    try:
        fcntl.flock(lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)   # already locked: nothing to do
    except OSError:
        return
    GLib.set_prgname("nuru-lock")
    nc.apply_theme()
    win = LockWindow()
    win.show_all()
    Gtk.main()


if __name__ == "__main__":
    main()
