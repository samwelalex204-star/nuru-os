#!/usr/bin/env python3
"""Nuru Clock: clock, alarms, timer and stopwatch.

Alarms are saved in ~/.config/nuru/alarms.json and rung by the Nuru shell (which is always
running), so they go off even when this app is closed. `nuru-clock --ring LABEL` shows the
full-screen ringing window.
"""
import os
import sys
import time
import uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nuru_common as nc  # noqa: E402
from gi.repository import GLib, Gtk  # noqa: E402

L = nc.L
DAYS = [("Mon", "Jtt"), ("Tue", "Jnn"), ("Wed", "Jtn"), ("Thu", "Alh"), ("Fri", "Iju"),
        ("Sat", "Jms"), ("Sun", "Jpl")]


def load_alarms():
    data = nc.load_json("alarms.json", {"alarms": [], "snoozes": []})
    data.setdefault("alarms", [])
    data.setdefault("snoozes", [])
    return data


def big_label(text, cls):
    lbl = Gtk.Label(label=text)
    lbl.get_style_context().add_class(cls)
    return lbl


class RingWindow(Gtk.Window):
    """Full-screen alarm/timer ringing, with Stop and Snooze."""

    def __init__(self, label, snooze=True):
        super().__init__(title="Nuru Alarm")
        self.fullscreen()
        self.get_style_context().add_class("ring")
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=24)
        box.set_valign(Gtk.Align.CENTER)
        box.set_halign(Gtk.Align.CENTER)
        box.pack_start(nc.icon("clock", 120), False, False, 0)
        box.pack_start(big_label(time.strftime(nc.time_format()), "lock-clock"), False, False, 0)
        box.pack_start(big_label(label or L("Alarm", "Kengele"), "title"), False, False, 0)
        row = Gtk.Box(spacing=24)
        row.set_halign(Gtk.Align.CENTER)
        if snooze:
            sn = Gtk.Button(label=L("Snooze 5 min", "Ahirisha dk 5"))
            sn.get_style_context().add_class("flat-button")
            sn.set_size_request(240, 72)
            sn.connect("clicked", lambda b: self.snooze(label))
            row.pack_start(sn, False, False, 0)
        stop = Gtk.Button(label=L("Stop", "Zima"))
        stop.get_style_context().add_class("big-button")
        stop.set_size_request(240, 72)
        stop.connect("clicked", lambda b: self.stop())
        row.pack_start(stop, False, False, 0)
        box.pack_start(row, False, False, 0)
        self.add(box)
        self.sound = None
        self.started = time.time()
        self.loop()
        GLib.timeout_add_seconds(3, self.loop)
        nc.spawn(["nuru-screen", "on"])

    def loop(self):
        if time.time() - self.started > 300:      # give up after 5 minutes
            self.stop()
            return False
        if self.sound is None or self.sound.poll() is not None:
            self.sound = nc.play_sound("alarm")
        return True

    def snooze(self, label):
        data = load_alarms()
        data["snoozes"].append({"at": int(time.time()) + 300, "label": label})
        nc.save_json("alarms.json", data)
        self.stop()

    def stop(self):
        if self.sound and self.sound.poll() is None:
            self.sound.terminate()
        Gtk.main_quit()


class ClockWindow(Gtk.Window):
    def __init__(self):
        super().__init__(title="Nuru Clock")
        self.set_default_size(1366, 720)
        nb = Gtk.Notebook()
        nb.get_style_context().add_class("nuru-tabs")
        self.add(nb)
        nb.append_page(self.clock_page(), Gtk.Label(label=L("Clock", "Saa")))
        nb.append_page(self.alarm_page(), Gtk.Label(label=L("Alarms", "Kengele")))
        nb.append_page(self.timer_page(), Gtk.Label(label=L("Timer", "Kipima muda")))
        nb.append_page(self.stopwatch_page(), Gtk.Label(label=L("Stopwatch", "Saa ya kusimamisha")))
        GLib.timeout_add(200, self.tick)

    # ---------------------------------------------------------------- clock
    def clock_page(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.set_valign(Gtk.Align.CENTER)
        self.c_time = big_label("", "clock-huge")
        self.c_date = big_label("", "home-date")
        self.c_zone = big_label("", "subtitle")
        for w in (self.c_time, self.c_date, self.c_zone):
            box.pack_start(w, False, False, 0)
        return box

    # ---------------------------------------------------------------- alarms
    def alarm_page(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        for m in ("top", "start", "end", "bottom"):
            getattr(box, "set_margin_" + m)(28)
        add = Gtk.Button(label="+ " + L("Add alarm", "Ongeza kengele"))
        add.get_style_context().add_class("big-button")
        add.set_halign(Gtk.Align.START)
        add.connect("clicked", lambda b: self.edit_alarm(None))
        box.pack_start(add, False, False, 0)
        self.alarm_list = Gtk.ListBox()
        self.alarm_list.set_selection_mode(Gtk.SelectionMode.NONE)
        self.alarm_list.get_style_context().add_class("card")
        sc = Gtk.ScrolledWindow()
        sc.add(self.alarm_list)
        box.pack_start(sc, True, True, 0)
        self.refresh_alarms()
        return box

    def refresh_alarms(self):
        for c in self.alarm_list.get_children():
            self.alarm_list.remove(c)
        data = load_alarms()
        if not data["alarms"]:
            self.alarm_list.add(big_label(L("No alarms yet.", "Hakuna kengele bado."), "subtitle"))
        for a in sorted(data["alarms"], key=lambda x: (x["hour"], x["minute"])):
            row = Gtk.Box(spacing=16)
            row.set_margin_top(8)
            row.set_margin_bottom(8)
            t = time.strftime(nc.time_format(), (2000, 1, 1, a["hour"], a["minute"], 0, 0, 1, -1))
            row.pack_start(big_label(t, "alarm-time"), False, False, 0)
            days = ", ".join(L(*DAYS[d]) for d in a.get("days", [])) or L("Once", "Mara moja")
            info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            info.pack_start(big_label(a.get("label") or L("Alarm", "Kengele"), "video-title"), False, False, 0)
            info.pack_start(big_label(days, "video-meta"), False, False, 0)
            row.pack_start(info, False, False, 0)
            sw = Gtk.Switch()
            sw.set_active(a.get("enabled", True))
            sw.set_valign(Gtk.Align.CENTER)
            sw.connect("notify::active", lambda s, _p, i=a["id"]: self.set_alarm(i, enabled=s.get_active()))
            row.pack_end(sw, False, False, 0)
            dele = Gtk.Button(label=L("Delete", "Futa"))
            dele.get_style_context().add_class("flat-button")
            dele.connect("clicked", lambda b, i=a["id"]: self.delete_alarm(i))
            row.pack_end(dele, False, False, 0)
            edit = Gtk.Button(label=L("Edit", "Hariri"))
            edit.get_style_context().add_class("flat-button")
            edit.connect("clicked", lambda b, al=a: self.edit_alarm(al))
            row.pack_end(edit, False, False, 0)
            self.alarm_list.add(row)
        self.alarm_list.show_all()

    def set_alarm(self, alarm_id, **changes):
        data = load_alarms()
        for a in data["alarms"]:
            if a["id"] == alarm_id:
                a.update(changes)
        nc.save_json("alarms.json", data)

    def delete_alarm(self, alarm_id):
        data = load_alarms()
        data["alarms"] = [a for a in data["alarms"] if a["id"] != alarm_id]
        nc.save_json("alarms.json", data)
        self.refresh_alarms()

    def edit_alarm(self, alarm):
        alarm = dict(alarm or {"id": uuid.uuid4().hex[:8], "hour": 6, "minute": 30,
                               "label": "", "days": [], "enabled": True})
        dlg = Gtk.Dialog(title=L("Alarm", "Kengele"), transient_for=self, modal=True)
        dlg.add_button(L("Cancel", "Ghairi"), Gtk.ResponseType.CANCEL)
        dlg.add_button(L("Save", "Hifadhi"), Gtk.ResponseType.OK)
        area = dlg.get_content_area()
        area.set_spacing(14)
        for m in ("top", "start", "end"):
            getattr(area, "set_margin_" + m)(18)
        trow = Gtk.Box(spacing=8)
        hour = Gtk.SpinButton.new_with_range(0, 23, 1)
        minute = Gtk.SpinButton.new_with_range(0, 59, 1)
        for sp, v in ((hour, alarm["hour"]), (minute, alarm["minute"])):
            sp.set_value(v)
            sp.get_style_context().add_class("time-spin")
            sp.set_orientation(Gtk.Orientation.VERTICAL)
        trow.pack_start(hour, False, False, 0)
        trow.pack_start(big_label(":", "alarm-time"), False, False, 0)
        trow.pack_start(minute, False, False, 0)
        area.pack_start(trow, False, False, 0)
        name = Gtk.Entry()
        name.set_placeholder_text(L("Label (optional)", "Jina (si lazima)"))
        name.set_text(alarm.get("label", ""))
        area.pack_start(name, False, False, 0)
        drow = Gtk.Box(spacing=6)
        toggles = []
        for i, d in enumerate(DAYS):
            tb = Gtk.ToggleButton(label=L(*d))
            tb.set_active(i in alarm.get("days", []))
            tb.get_style_context().add_class("chip")
            toggles.append(tb)
            drow.pack_start(tb, False, False, 0)
        area.pack_start(big_label(L("Repeat on", "Rudia siku"), "video-meta"), False, False, 0)
        area.pack_start(drow, False, False, 0)
        dlg.show_all()
        if dlg.run() == Gtk.ResponseType.OK:
            alarm.update(hour=int(hour.get_value()), minute=int(minute.get_value()),
                         label=name.get_text().strip(), enabled=True,
                         days=[i for i, t in enumerate(toggles) if t.get_active()])
            data = load_alarms()
            data["alarms"] = [a for a in data["alarms"] if a["id"] != alarm["id"]] + [alarm]
            nc.save_json("alarms.json", data)
            self.refresh_alarms()
        dlg.destroy()

    # ---------------------------------------------------------------- timer
    def timer_page(self):
        self.t_left = 0
        self.t_end = None
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=20)
        box.set_valign(Gtk.Align.CENTER)
        box.set_halign(Gtk.Align.CENTER)
        self.t_label = big_label("00:00", "clock-huge")
        box.pack_start(self.t_label, False, False, 0)
        presets = Gtk.Box(spacing=10)
        presets.set_halign(Gtk.Align.CENTER)
        for mins in (1, 3, 5, 10, 15, 30, 60):
            b = Gtk.Button(label="%d %s" % (mins, L("min", "dk")))
            b.get_style_context().add_class("chip")
            b.connect("clicked", lambda _b, m=mins: self.timer_add(m * 60))
            presets.pack_start(b, False, False, 0)
        box.pack_start(presets, False, False, 0)
        ctl = Gtk.Box(spacing=14)
        ctl.set_halign(Gtk.Align.CENTER)
        self.t_start = Gtk.Button(label=L("Start", "Anza"))
        self.t_start.get_style_context().add_class("big-button")
        self.t_start.connect("clicked", lambda b: self.timer_toggle())
        reset = Gtk.Button(label=L("Reset", "Weka upya"))
        reset.get_style_context().add_class("flat-button")
        reset.connect("clicked", lambda b: self.timer_reset())
        ctl.pack_start(self.t_start, False, False, 0)
        ctl.pack_start(reset, False, False, 0)
        box.pack_start(ctl, False, False, 0)
        return box

    def timer_add(self, secs):
        if self.t_end:
            self.t_end += secs
        else:
            self.t_left += secs

    def timer_toggle(self):
        if self.t_end:                       # pause
            self.t_left = max(0, self.t_end - time.time())
            self.t_end = None
            self.t_start.set_label(L("Start", "Anza"))
        elif self.t_left > 0:
            self.t_end = time.time() + self.t_left
            self.t_start.set_label(L("Pause", "Simamisha"))

    def timer_reset(self):
        self.t_end = None
        self.t_left = 0
        self.t_start.set_label(L("Start", "Anza"))

    # ---------------------------------------------------------------- stopwatch
    def stopwatch_page(self):
        self.s_start = None
        self.s_acc = 0.0
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=20)
        box.set_valign(Gtk.Align.CENTER)
        box.set_halign(Gtk.Align.CENTER)
        self.s_label = big_label("00:00.0", "clock-huge")
        box.pack_start(self.s_label, False, False, 0)
        ctl = Gtk.Box(spacing=14)
        ctl.set_halign(Gtk.Align.CENTER)
        self.s_btn = Gtk.Button(label=L("Start", "Anza"))
        self.s_btn.get_style_context().add_class("big-button")
        self.s_btn.connect("clicked", lambda b: self.sw_toggle())
        lap = Gtk.Button(label=L("Lap", "Mzunguko"))
        lap.get_style_context().add_class("flat-button")
        lap.connect("clicked", lambda b: self.sw_lap())
        reset = Gtk.Button(label=L("Reset", "Weka upya"))
        reset.get_style_context().add_class("flat-button")
        reset.connect("clicked", lambda b: self.sw_reset())
        for w in (self.s_btn, lap, reset):
            ctl.pack_start(w, False, False, 0)
        box.pack_start(ctl, False, False, 0)
        self.laps = Gtk.Label(xalign=0.5)
        self.laps.get_style_context().add_class("subtitle")
        box.pack_start(self.laps, False, False, 0)
        return box

    def sw_elapsed(self):
        return self.s_acc + (time.time() - self.s_start if self.s_start else 0)

    def sw_toggle(self):
        if self.s_start:
            self.s_acc = self.sw_elapsed()
            self.s_start = None
            self.s_btn.set_label(L("Start", "Anza"))
        else:
            self.s_start = time.time()
            self.s_btn.set_label(L("Pause", "Simamisha"))

    def sw_lap(self):
        if self.sw_elapsed() > 0:
            lines = self.laps.get_text().splitlines()[-5:]
            lines.append("%d.  %s" % (len(lines) + 1, self.fmt_sw(self.sw_elapsed())))
            self.laps.set_text("\n".join(lines[-6:]))

    def sw_reset(self):
        self.s_start = None
        self.s_acc = 0.0
        self.laps.set_text("")
        self.s_btn.set_label(L("Start", "Anza"))

    @staticmethod
    def fmt_sw(t):
        m, s = divmod(t, 60)
        return "%02d:%04.1f" % (m, s)

    # ---------------------------------------------------------------- tick
    def tick(self):
        now = time.localtime()
        self.c_time.set_text(time.strftime(nc.time_format().replace("%M", "%M:%S"), now))
        self.c_date.set_text(time.strftime("%A, %d %B %Y", now))
        self.c_zone.set_text(time.strftime("%Z (UTC%z)", now))
        left = max(0, self.t_end - time.time()) if self.t_end else self.t_left
        self.t_label.set_text("%02d:%02d" % divmod(int(round(left)), 60) if left < 3600 else
                              "%d:%02d:%02d" % (left // 3600, (left % 3600) // 60, left % 60))
        if self.t_end and time.time() >= self.t_end:
            self.timer_reset()
            nc.spawn([sys.executable, os.path.abspath(__file__), "--ring",
                      L("Timer finished", "Muda umekwisha"), "--no-snooze"])
        self.s_label.set_text(self.fmt_sw(self.sw_elapsed()))
        return True


def main():
    nc.apply_theme()
    if "--ring" in sys.argv:
        GLib.set_prgname("nuru-alarm")
        i = sys.argv.index("--ring")
        label = sys.argv[i + 1] if len(sys.argv) > i + 1 else ""
        win = RingWindow(label, snooze="--no-snooze" not in sys.argv)
    else:
        GLib.set_prgname("nuru-clock")
        win = ClockWindow()
        win.connect("destroy", Gtk.main_quit)
    win.show_all()
    Gtk.main()


if __name__ == "__main__":
    main()
