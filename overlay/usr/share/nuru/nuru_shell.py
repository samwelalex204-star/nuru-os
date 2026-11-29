#!/usr/bin/env python3
"""Nuru Shell: the home screen (tiles + wallpaper) and the top status bar.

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
        self.procs = {k: p for k, p in self.procs.items() if p.poll() is None}
        return list(self.procs.keys())

    def open(self, app):
        _id, _label, _icon, _color, cmd, app_id = app
        if app_id in self.running() and nc.wm_focus(app_id):
            return
        p = nc.spawn(cmd)
        if p is not None:
            self.procs[app_id] = p


class Reminders:
    """Rings alarms (alarms.json) and calendar reminders (events.json) every 15 s."""

    def __init__(self):
        self.fired = {}
        GLib.timeout_add_seconds(15, self.check)

    def ring(self, label, snooze=True):
        cmd = ["nuru-clock", "--ring", label]
        if not snooze:
            cmd.append("--no-snooze")
        nc.spawn(cmd)

    def check(self):
        now = time.localtime()
        minute_key = (now.tm_year, now.tm_yday, now.tm_hour, now.tm_min)
        data = nc.load_json("alarms.json", {"alarms": [], "snoozes": []})
        changed = False
        for a in data.get("alarms", []):
            if not a.get("enabled", True) or a.get("hour") != now.tm_hour or a.get("minute") != now.tm_min:
                continue
            days = a.get("days", [])
            if days and now.tm_wday not in days:
                continue
            if self.fired.get(a["id"]) == minute_key:
                continue
            self.fired[a["id"]] = minute_key
            self.ring(a.get("label") or nc.L("Alarm", "Kengele"))
            if not days:            # one-time alarm switches itself off
                a["enabled"] = False
                changed = True
        due = [x for x in data.get("snoozes", []) if x.get("at", 0) <= time.time()]
        if due:
            data["snoozes"] = [x for x in data["snoozes"] if x not in due]
            changed = True
            for x in due:
                self.ring(x.get("label", ""))
        if changed:
            nc.save_json("alarms.json", data)

        events = nc.load_json("events.json", [])
        ev_changed = False
        for ev in events:
            if ev.get("notified") or ev.get("remind") is None:
                continue
            try:
                start = time.mktime(time.strptime(ev["date"] + " " + ev.get("time", "09:00"),
                                                  "%Y-%m-%d %H:%M"))
            except (KeyError, ValueError):
                continue
            if start - ev["remind"] * 60 <= time.time() <= start + 3600:
                ev["notified"] = True
                ev_changed = True
                nc.notify(ev.get("title", ""), "%s %s" % (nc.L("Starts at", "Inaanza saa"), ev.get("time", "")))
                nc.play_sound("chime")
        if ev_changed:
            nc.save_json("events.json", events)
        return True


class HomeWindow(Gtk.Window):
    def __init__(self, launcher):
        super().__init__(title="Nuru Home")
        self.launcher = launcher
        self.lang = nc.load_settings().get("lang", "en")
        self.get_style_context().add_class("home")
        self.wall_css = Gtk.CssProvider()
        self.get_style_context().add_provider(self.wall_css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 2)
        self.wall_current = None
        self.apply_wallpaper()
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
        outer.set_margin_top(BAR_HEIGHT + 24 if HAVE_LAYER else 24)
        outer.set_margin_start(64)
        outer.set_margin_end(64)
        outer.set_margin_bottom(28)
        self.add(outer)

        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=24)
        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.greet = Gtk.Label(xalign=0)
        self.greet.get_style_context().add_class("home-greeting")
        self.clock = Gtk.Label(xalign=0)
        self.clock.get_style_context().add_class("home-clock")
        self.date = Gtk.Label(xalign=0)
        self.date.get_style_context().add_class("home-date")
        for w in (self.greet, self.clock, self.date):
            left.pack_start(w, False, False, 0)
        header.pack_start(left, True, True, 0)
        logo = nc.icon("logo", 96)
        logo.set_valign(Gtk.Align.START)
        header.pack_end(logo, False, False, 0)
        outer.pack_start(header, False, False, 0)

        grid = Gtk.FlowBox()
        grid.set_selection_mode(Gtk.SelectionMode.NONE)
        grid.set_max_children_per_line(5)
        grid.set_min_children_per_line(5)
        grid.set_row_spacing(18)
        grid.set_column_spacing(18)
        grid.set_homogeneous(True)
        grid.set_valign(Gtk.Align.END)
        for app in nc.app_list():
            grid.add(self.make_tile(app))
        outer.pack_end(grid, True, True, 0)

        self.tick()
        GLib.timeout_add_seconds(5, self.tick)
        GLib.timeout_add_seconds(2, self.watch_settings)

    def apply_wallpaper(self):
        path = nc.wallpaper_path()
        if path == self.wall_current:
            return
        self.wall_current = path
        css = '.home { background-image: url("file://%s"); background-size: cover; ' \
              'background-position: center; }' % path.replace('"', '\\"')
        self.wall_css.load_from_data(css.encode())

    def watch_settings(self):
        self.apply_wallpaper()
        return True

    def make_tile(self, app):
        _id, label_key, icon_name, color, _cmd, _app_id = app
        btn = Gtk.Button()
        btn.get_style_context().add_class("tile")
        btn.set_size_request(210, 118)
        css = Gtk.CssProvider()
        css.load_from_data(("button { background-color: %s; }" % color).encode())
        btn.get_style_context().add_provider(css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.set_valign(Gtk.Align.CENTER)
        box.pack_start(nc.icon(icon_name, 46), False, False, 0)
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
        self.clock.set_text(time.strftime(nc.time_format(), now).lstrip("0") if not
                            nc.load_settings().get("clock_24h", True) else time.strftime("%H:%M", now))
        self.date.set_text("%s, %d %s" % (WEEKDAYS[lang][now.tm_wday], now.tm_mday,
                                          MONTHS[lang][now.tm_mon - 1]))
        return True


class StatusBar(Gtk.Window):
    def __init__(self, launcher):
        super().__init__(title="Nuru Bar")
        self.launcher = launcher
        self.warned = set()
        self.panel = None
        self.panel_owner = None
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

        row.pack_start(self.bar_button("home", nc.wm_minimize_all, text="NURU"), False, False, 0)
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

        # Status area: tap it for quick settings
        self.status_btn = Gtk.Button()
        self.status_btn.get_style_context().add_class("bar-button")
        sbox = Gtk.Box(spacing=6)
        sbox.pack_start(nc.icon("wifi", 20), False, False, 0)
        self.wifi = Gtk.Label()
        self.wifi.get_style_context().add_class("bar-status")
        sbox.pack_start(self.wifi, False, False, 0)
        self.battery = Gtk.Label()
        self.battery.get_style_context().add_class("bar-status")
        sbox.pack_start(self.battery, False, False, 8)
        self.status_btn.add(sbox)
        self.status_btn.connect("clicked", self.show_quick)
        row.pack_end(self.status_btn, False, False, 0)
        row.pack_end(self.bar_button("keyboard", nc.toggle_keyboard), False, False, 0)

        self.update_clock()
        GLib.timeout_add_seconds(5, self.update_clock)
        self.update_status()
        GLib.timeout_add_seconds(20, self.update_status)

        # Edge-swipe gestures (lisgd) talk to the shell with signals
        import signal
        self.next_index = 0
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGUSR1,
                             lambda *a: (self.show_quick(self.status_btn), True)[1])
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGUSR2,
                             lambda *a: (self.show_switcher(self.apps_btn), True)[1])
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGHUP,
                             lambda *a: (self.next_app(), True)[1])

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
        self.clock.set_text(time.strftime(nc.time_format()))
        return True

    def update_status(self):
        threading.Thread(target=self._read_status, daemon=True).start()
        return True

    def _read_status(self):
        level, charging = None, False
        for path in glob.glob("/sys/class/power_supply/*/capacity"):
            try:
                with open(path) as f:
                    level = int(f.read().strip())
                with open(os.path.join(os.path.dirname(path), "status")) as f:
                    charging = f.read().strip() in ("Charging", "Full")
                break
            except (OSError, ValueError):
                pass
        wifi = ""
        code, out = nc.run(["nmcli", "-t", "-f", "ACTIVE,SSID", "dev", "wifi"], 10)
        if code == 0:
            wifi = next((ln.split(":", 1)[1] for ln in out.splitlines() if ln.startswith("yes:")), "—")
        GLib.idle_add(self._show_status, level, charging, wifi)

    def _show_status(self, level, charging, wifi):
        self.wifi.set_text(wifi[:18])
        ctx = self.battery.get_style_context()
        if level is None:
            self.battery.set_text("")
            return False
        self.battery.set_text(("⚡ " if charging else "") + "%d%%" % level)
        if level <= 15 and not charging:
            ctx.add_class("battery-low")
            for limit in (15, 5):
                if level <= limit and limit not in self.warned:
                    self.warned.add(limit)
                    nc.notify(nc.T("battery_low"), nc.T("battery_low_body") % level)
        else:
            ctx.remove_class("battery-low")
            if charging:
                self.warned.clear()
        return False

    def popover(self, relative_to, child):
        """Drop-down panel under the bar (a separate surface, so it is never clipped)."""
        if getattr(self, "panel", None) is not None:
            owner = self.panel_owner
            self.panel.popdown()
            if owner is relative_to:      # tapping the same button again just closes it
                return _Closed()
        alloc = relative_to.get_allocation()
        right = alloc.x + alloc.width > 683
        panel = Panel(child, right, (self.get_allocated_width() - alloc.x - alloc.width)
                      if right else alloc.x, self)
        self.panel, self.panel_owner = panel, relative_to
        return panel

    def popover_list(self, relative_to, items):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        holder = {}
        for label, action, style in items:
            b = Gtk.Button(label=label)
            b.get_style_context().add_class(style)
            if action is not None:
                b.connect("clicked", lambda _b, a=action: (holder["pop"].popdown(), a()))
            else:
                b.set_sensitive(False)
            box.pack_start(b, False, False, 0)
        holder["pop"] = self.popover(relative_to, box)

    def show_switcher(self, btn):
        apps = {a[5]: a for a in nc.app_list()}
        items = []
        for app_id in self.launcher.running():
            app = apps.get(app_id)
            name = nc.T(app[1]) if app else app_id
            items.append((name, lambda i=app_id: nc.wm_focus(i), "flat-button"))
        self.popover_list(btn, items or [(nc.T("no_apps"), None, "flat-button")])

    def next_app(self):
        running = self.launcher.running()
        if running:
            self.next_index = (self.next_index + 1) % len(running)
            nc.wm_focus(running[self.next_index])

    def show_power(self, btn):
        lock = [(nc.T("lock"), lambda: nc.spawn(["nuru-lock"]), "flat-button")] if nc.pin_is_set() else []
        self.popover_list(btn, lock + [
            (nc.T("screen_off"), lambda: nc.spawn(["nuru-screen", "off"]), "flat-button"),
            (nc.T("restart"), lambda: subprocess.Popen(["systemctl", "reboot"]), "flat-button"),
            (nc.T("shutdown"), lambda: subprocess.Popen(["systemctl", "poweroff"]), "big-button"),
        ])

    def show_quick(self, btn):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        box.set_size_request(380, -1)
        title = Gtk.Label(label=nc.T("quick"), xalign=0)
        title.get_style_context().add_class("video-title")
        box.pack_start(title, False, False, 0)

        def slider(icon_name, value, on_change):
            row = Gtk.Box(spacing=10)
            row.pack_start(nc.icon(icon_name, 26), False, False, 0)
            sc = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 5)
            sc.set_draw_value(False)
            sc.set_value(value)
            sc.connect("value-changed", lambda s: on_change(int(s.get_value())))
            row.pack_start(sc, True, True, 0)
            box.pack_start(row, False, False, 0)

        _c, out = nc.run(["brightnessctl", "-m"], 5)
        try:
            bright = float(out.split(",")[3].rstrip("%"))
        except (IndexError, ValueError):
            bright = 70
        slider("brightness", bright,
               lambda v: nc.run(["brightnessctl", "set", "%d%%" % max(v, 5)], 5))
        _c, out = nc.run(["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"], 5)
        try:
            vol = float(out.split()[1]) * 100
        except (IndexError, ValueError):
            vol = 60
        slider("sound", vol,
               lambda v: nc.run(["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", "%.2f" % (v / 100)], 5))

        grid = Gtk.Grid(column_spacing=8, row_spacing=8, column_homogeneous=True)
        holder = {}
        actions = [
            ("wifi", nc.T("wifi"), lambda: nc.spawn(["nuru-settings", "wifi"])),
            ("rotate", nc.T("rotate"), lambda: nc.spawn(["nuru-rotate"])),
            ("camera", nc.T("screenshot"), lambda: nc.spawn(["nuru-screenshot"])),
            ("keyboard", nc.T("keyboard"), nc.toggle_keyboard),
            ("image", nc.T("wallpaper"), lambda: nc.spawn(["nuru-settings", "wallpaper"])),
            ("moon", nc.T("screen_off"), lambda: nc.spawn(["nuru-screen", "off"])),
        ]
        for i, (icon_name, label, fn) in enumerate(actions):
            b = Gtk.Button()
            b.get_style_context().add_class("quick-tile")
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            v.pack_start(nc.icon(icon_name, 28), False, False, 0)
            lbl = Gtk.Label(label=label)
            lbl.get_style_context().add_class("video-meta")
            v.pack_start(lbl, False, False, 0)
            b.add(v)
            b.connect("clicked", lambda _b, f=fn: (holder["pop"].popdown(), f()))
            grid.attach(b, i % 3, i // 3, 1, 1)
        box.pack_start(grid, False, False, 0)
        holder["pop"] = self.popover(btn, box)


class _Closed:
    def popdown(self):
        pass


class Panel(Gtk.Window):
    """A card that drops down from the status bar."""

    def __init__(self, child, right, offset, bar):
        super().__init__(type=Gtk.WindowType.TOPLEVEL if HAVE_LAYER else Gtk.WindowType.POPUP)
        self.bar = bar
        self.timer = None
        visual = self.get_screen().get_rgba_visual()
        if visual is not None:
            self.set_visual(visual)
        self.get_style_context().add_class("panel")
        frame = Gtk.Box()
        frame.get_style_context().add_class("panel-card")
        child.set_margin_top(14)
        child.set_margin_bottom(14)
        child.set_margin_start(14)
        child.set_margin_end(14)
        frame.add(child)
        self.add(frame)
        if HAVE_LAYER:
            GtkLayerShell.init_for_window(self)
            GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
            GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.TOP, True)
            GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.RIGHT if right else GtkLayerShell.Edge.LEFT, True)
            GtkLayerShell.set_margin(self, GtkLayerShell.Edge.TOP, BAR_HEIGHT + 4)
            GtkLayerShell.set_margin(self, GtkLayerShell.Edge.RIGHT if right else GtkLayerShell.Edge.LEFT,
                                     max(offset, 6))
            GtkLayerShell.set_namespace(self, "nuru-panel")
        self.show_all()
        if not HAVE_LAYER:
            w = self.get_allocated_width()
            self.move(1366 - offset - w if right else offset, BAR_HEIGHT + 4)
        # Close by itself after 15 s so it never gets stuck on screen
        self.timer = GLib.timeout_add_seconds(15, lambda: (self.popdown(), False)[1])

    def popdown(self):
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = None
        if self.bar.panel is self:
            self.bar.panel = None
        self.destroy()


def main():
    GLib.set_prgname("nuru-shell")
    nc.apply_theme()
    launcher = Launcher()
    reminders = Reminders()  # noqa: F841  (keeps the alarm checker alive)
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
