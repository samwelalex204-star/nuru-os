#!/usr/bin/env python3
"""Nuru Shell: the home screen (tiles) and the top status bar.

On the tablet it runs inside the labwc Wayland compositor and uses gtk-layer-shell,
so the home screen sits behind apps and the bar stays on top. Without layer-shell
(e.g. testing on a PC) both open as ordinary windows.
"""
import glob
import os
import subprocess
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nuru_common as nc  # noqa: E402
from gi.repository import GLib, Gtk  # noqa: E402

try:
    import gi
    gi.require_version("GtkLayerShell", "0.1")
    from gi.repository import GtkLayerShell  # type: ignore
    HAVE_LAYER = GtkLayerShell.is_supported() if hasattr(GtkLayerShell, "is_supported") else True
except (ImportError, ValueError):
    GtkLayerShell = None
    HAVE_LAYER = False

BAR_HEIGHT = 48
WEEKDAYS = {"en": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
            "sw": ["Jumatatu", "Jumanne", "Jumatano", "Alhamisi", "Ijumaa", "Jumamosi", "Jumapili"]}
MONTHS = {"en": ["January", "February", "March", "April", "May", "June", "July", "August",
                 "September", "October", "November", "December"],
          "sw": ["Januari", "Februari", "Machi", "Aprili", "Mei", "Juni", "Julai", "Agosti",
                 "Septemba", "Oktoba", "Novemba", "Desemba"]}


class Launcher:
    """Starts apps, or brings them forward if they are already running."""

    def __init__(self):
        self.procs = {}  # app_id -> Popen

    def running(self):
        alive = {}
        for app_id, p in list(self.procs.items()):
            if p.poll() is None:
                alive[app_id] = p
        self.procs = alive
        return list(alive.keys())

    def open(self, app):
        _id, _label, _icon, _color, cmd, app_id = app
        if app_id in self.running() and nc.wm_focus(app_id):
            return
        p = nc.spawn(cmd)
        if p is not None:
            self.procs[app_id] = p


class HomeWindow(Gtk.Window):
    def __init__(self, launcher):
        super().__init__(title="Nuru Home")
        self.launcher = launcher
        self.lang = nc.load_settings().get("lang", "en")
        self.get_style_context().add_class("home")
        if HAVE_LAYER:
            GtkLayerShell.init_for_window(self)
            GtkLayerShell.set_layer(self, GtkLayerShell.Layer.BOTTOM)
            for edge in (GtkLayerShell.Edge.TOP, GtkLayerShell.Edge.BOTTOM,
                         GtkLayerShell.Edge.LEFT, GtkLayerShell.Edge.RIGHT):
                GtkLayerShell.set_anchor(self, edge, True)
            GtkLayerShell.set_namespace(self, "nuru-home")
        else:
            self.set_default_size(1366, 768 - BAR_HEIGHT)

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        outer.set_margin_top(BAR_HEIGHT + 36 if HAVE_LAYER else 36)
        outer.set_margin_start(64)
        outer.set_margin_end(64)
        outer.set_margin_bottom(40)
        self.add(outer)

        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=24)
        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.greet = Gtk.Label(xalign=0)
        self.greet.get_style_context().add_class("home-greeting")
        self.clock = Gtk.Label(xalign=0)
        self.clock.get_style_context().add_class("home-clock")
        self.date = Gtk.Label(xalign=0)
        self.date.get_style_context().add_class("home-date")
        for w in (self.greet, self.clock, self.date):
            left.pack_start(w, False, False, 0)
        header.pack_start(left, True, True, 0)
        logo = nc.icon("logo", 112)
        logo.set_valign(Gtk.Align.START)
        header.pack_end(logo, False, False, 0)
        outer.pack_start(header, False, False, 0)

        grid = Gtk.FlowBox()
        grid.set_selection_mode(Gtk.SelectionMode.NONE)
        grid.set_max_children_per_line(5)
        grid.set_min_children_per_line(5)
        grid.set_row_spacing(22)
        grid.set_column_spacing(22)
        grid.set_homogeneous(True)
        grid.set_valign(Gtk.Align.END)
        for app in nc.app_list():
            grid.add(self.make_tile(app))
        outer.pack_end(grid, True, True, 0)

        self.tick()
        GLib.timeout_add_seconds(5, self.tick)

    def make_tile(self, app):
        _id, label_key, icon_name, color, _cmd, _app_id = app
        btn = Gtk.Button()
        btn.get_style_context().add_class("tile")
        btn.set_size_request(216, 140)
        css = Gtk.CssProvider()
        css.load_from_data(("button { background-color: %s; }" % color).encode())
        btn.get_style_context().add_provider(css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        box.set_valign(Gtk.Align.CENTER)
        box.pack_start(nc.icon(icon_name, 56), False, False, 0)
        lbl = Gtk.Label(label=nc.T(label_key))
        lbl.get_style_context().add_class("tile-label")
        box.pack_start(lbl, False, False, 0)
        btn.add(box)
        btn.connect("clicked", lambda _b: self.launcher.open(app))
        return btn

    def tick(self):
        now = time.localtime()
        lang = "sw" if self.lang == "sw" else "en"
        self.greet.set_text(nc.T("greeting"))
        self.clock.set_text(time.strftime("%H:%M", now))
        self.date.set_text("%s, %d %s" % (WEEKDAYS[lang][now.tm_wday], now.tm_mday,
                                          MONTHS[lang][now.tm_mon - 1]))
        return True


class StatusBar(Gtk.Window):
    def __init__(self, launcher):
        super().__init__(title="Nuru Bar")
        self.launcher = launcher
        self.get_style_context().add_class("bar")
        self.set_size_request(-1, BAR_HEIGHT)
        if HAVE_LAYER:
            GtkLayerShell.init_for_window(self)
            GtkLayerShell.set_layer(self, GtkLayerShell.Layer.TOP)
            for edge in (GtkLayerShell.Edge.TOP, GtkLayerShell.Edge.LEFT, GtkLayerShell.Edge.RIGHT):
                GtkLayerShell.set_anchor(self, edge, True)
            GtkLayerShell.set_exclusive_zone(self, BAR_HEIGHT)
            GtkLayerShell.set_namespace(self, "nuru-bar")
        else:
            self.set_default_size(1366, BAR_HEIGHT)

        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        row.set_margin_start(8)
        row.set_margin_end(8)
        self.add(row)

        home = self.bar_button("home", nc.wm_minimize_all, text="NURU")
        row.pack_start(home, False, False, 0)
        self.apps_btn = self.bar_button("apps", None)
        self.apps_btn.connect("clicked", self.show_switcher)
        row.pack_start(self.apps_btn, False, False, 0)
        row.pack_start(self.bar_button("close", nc.wm_close_focused), False, False, 0)

        self.clock = Gtk.Label()
        self.clock.get_style_context().add_class("bar-clock")
        row.set_center_widget(self.clock)

        power = self.bar_button("power", None)
        power.connect("clicked", self.show_power)
        row.pack_end(power, False, False, 0)
        self.battery = Gtk.Label()
        self.battery.get_style_context().add_class("bar-status")
        row.pack_end(self.battery, False, False, 6)
        self.wifi = Gtk.Label()
        self.wifi.get_style_context().add_class("bar-status")
        row.pack_end(self.wifi, False, False, 2)
        row.pack_end(nc.icon("wifi", 20), False, False, 2)
        row.pack_end(self.bar_button("keyboard", nc.toggle_keyboard), False, False, 0)

        self.update_clock()
        GLib.timeout_add_seconds(5, self.update_clock)
        self.update_status()
        GLib.timeout_add_seconds(15, self.update_status)

    def bar_button(self, icon_name, action, text=None):
        btn = Gtk.Button()
        btn.get_style_context().add_class("bar-button")
        box = Gtk.Box(spacing=6)
        box.pack_start(nc.icon(icon_name, 24), False, False, 0)
        if text:
            lbl = Gtk.Label(label=text)
            lbl.get_style_context().add_class("logo-text")
            box.pack_start(lbl, False, False, 0)
        btn.add(box)
        if action is not None:
            btn.connect("clicked", lambda _b: action())
        return btn

    def update_clock(self):
        self.clock.set_text(time.strftime("%H:%M"))
        return True

    def update_status(self):
        threading.Thread(target=self._read_status, daemon=True).start()
        return True

    def _read_status(self):
        bat = ""
        for path in glob.glob("/sys/class/power_supply/*/capacity"):
            try:
                with open(path) as f:
                    level = f.read().strip()
                status_path = os.path.join(os.path.dirname(path), "status")
                charging = open(status_path).read().strip() == "Charging"
                bat = ("⚡ " if charging else "") + level + "%"
                break
            except OSError:
                pass
        wifi = ""
        code, out = nc.run(["nmcli", "-t", "-f", "ACTIVE,SSID,SIGNAL", "dev", "wifi"], 10)
        if code == 0:
            for line in out.splitlines():
                parts = line.split(":")
                if len(parts) >= 3 and parts[0] == "yes":
                    wifi = parts[1]
                    break
            else:
                wifi = "—"
        GLib.idle_add(self.battery.set_text, bat)
        GLib.idle_add(self.wifi.set_text, wifi)

    def popover_list(self, relative_to, items):
        pop = Gtk.Popover()
        pop.set_relative_to(relative_to)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        box.set_margin_top(10)
        box.set_margin_bottom(10)
        box.set_margin_start(10)
        box.set_margin_end(10)
        for label, action, style in items:
            b = Gtk.Button(label=label)
            b.get_style_context().add_class(style)
            if action is not None:
                b.connect("clicked", lambda _b, a=action, p=pop: (p.popdown(), a()))
            else:
                b.set_sensitive(False)
            box.pack_start(b, False, False, 0)
        pop.add(box)
        box.show_all()
        pop.popup()

    def show_switcher(self, btn):
        apps = {a[5]: a for a in nc.app_list()}
        items = []
        for app_id in self.launcher.running():
            app = apps.get(app_id)
            name = nc.T(app[1]) if app else app_id
            items.append((name, lambda i=app_id: nc.wm_focus(i), "flat-button"))
        if not items:
            items = [(nc.T("no_apps"), None, "flat-button")]
        self.popover_list(btn, items)

    def show_power(self, btn):
        self.popover_list(btn, [
            (nc.T("restart"), lambda: subprocess.Popen(["systemctl", "reboot"]), "flat-button"),
            (nc.T("shutdown"), lambda: subprocess.Popen(["systemctl", "poweroff"]), "big-button"),
        ])


def main():
    GLib.set_prgname("nuru-shell")
    nc.apply_theme()
    launcher = Launcher()
    home = HomeWindow(launcher)
    bar = StatusBar(launcher)
    for w in (home, bar):
        w.connect("destroy", Gtk.main_quit)
        w.show_all()
    if not HAVE_LAYER:
        bar.move(0, 0)
        home.move(0, BAR_HEIGHT)
    Gtk.main()


if __name__ == "__main__":
    main()
