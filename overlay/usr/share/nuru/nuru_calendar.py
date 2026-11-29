#!/usr/bin/env python3
"""Nuru Calendar: month view with events and reminders (stored in ~/.config/nuru/events.json).

Reminders are shown by the Nuru shell as a notification with a chime.
"""
import calendar
import datetime
import os
import sys
import uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nuru_common as nc  # noqa: E402
from gi.repository import Gtk  # noqa: E402

L = nc.L
WEEK = [("Mon", "Jtt"), ("Tue", "Jnn"), ("Wed", "Jtn"), ("Thu", "Alh"), ("Fri", "Iju"),
        ("Sat", "Jms"), ("Sun", "Jpl")]
MONTHS = [("January", "Januari"), ("February", "Februari"), ("March", "Machi"), ("April", "Aprili"),
          ("May", "Mei"), ("June", "Juni"), ("July", "Julai"), ("August", "Agosti"),
          ("September", "Septemba"), ("October", "Oktoba"), ("November", "Novemba"),
          ("December", "Desemba")]
REMIND = [(None, ("No reminder", "Bila ukumbusho")), (0, ("At start time", "Wakati wa kuanza")),
          (10, ("10 minutes before", "Dakika 10 kabla")), (30, ("30 minutes before", "Dakika 30 kabla")),
          (60, ("1 hour before", "Saa 1 kabla")), (1440, ("1 day before", "Siku 1 kabla"))]


def load_events():
    return nc.load_json("events.json", [])


class CalendarWindow(Gtk.Window):
    def __init__(self):
        super().__init__(title="Nuru Calendar")
        self.set_default_size(1366, 720)
        today = datetime.date.today()
        self.year, self.month, self.selected = today.year, today.month, today

        root = Gtk.Box(spacing=24)
        for m in ("top", "start", "end", "bottom"):
            getattr(root, "set_margin_" + m)(22)
        self.add(root)

        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        head = Gtk.Box(spacing=10)
        prev = Gtk.Button(label="◀")
        nxt = Gtk.Button(label="▶")
        today_btn = Gtk.Button(label=L("Today", "Leo"))
        for b in (prev, nxt, today_btn):
            b.get_style_context().add_class("flat-button")
        prev.connect("clicked", lambda b: self.shift(-1))
        nxt.connect("clicked", lambda b: self.shift(1))
        today_btn.connect("clicked", lambda b: self.go_today())
        self.title = Gtk.Label(xalign=0)
        self.title.get_style_context().add_class("title")
        head.pack_start(prev, False, False, 0)
        head.pack_start(nxt, False, False, 0)
        head.pack_start(self.title, True, True, 8)
        head.pack_end(today_btn, False, False, 0)
        left.pack_start(head, False, False, 0)
        self.grid = Gtk.Grid(row_spacing=6, column_spacing=6, row_homogeneous=True, column_homogeneous=True)
        left.pack_start(self.grid, True, True, 0)
        root.pack_start(left, True, True, 0)

        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        right.set_size_request(420, -1)
        self.day_title = Gtk.Label(xalign=0)
        self.day_title.get_style_context().add_class("video-title")
        right.pack_start(self.day_title, False, False, 0)
        add = Gtk.Button(label="+ " + L("Add event", "Ongeza tukio"))
        add.get_style_context().add_class("big-button")
        add.set_halign(Gtk.Align.START)
        add.connect("clicked", lambda b: self.edit_event(None))
        right.pack_start(add, False, False, 0)
        self.day_list = Gtk.ListBox()
        self.day_list.set_selection_mode(Gtk.SelectionMode.NONE)
        self.day_list.get_style_context().add_class("card")
        sc = Gtk.ScrolledWindow()
        sc.add(self.day_list)
        right.pack_start(sc, True, True, 0)
        root.pack_start(right, False, False, 0)
        self.draw()

    def shift(self, d):
        m = self.month + d
        self.year += (m - 1) // 12
        self.month = (m - 1) % 12 + 1
        self.draw()

    def go_today(self):
        t = datetime.date.today()
        self.year, self.month, self.selected = t.year, t.month, t
        self.draw()

    def draw(self):
        for c in self.grid.get_children():
            self.grid.remove(c)
        self.title.set_text("%s %d" % (L(*MONTHS[self.month - 1]), self.year))
        for i, d in enumerate(WEEK):
            lbl = Gtk.Label(label=L(*d))
            lbl.get_style_context().add_class("video-meta")
            self.grid.attach(lbl, i, 0, 1, 1)
        busy = {e["date"] for e in load_events()}
        today = datetime.date.today()
        for r, week in enumerate(calendar.Calendar(0).monthdatescalendar(self.year, self.month)):
            for c, day in enumerate(week):
                b = Gtk.Button(label=str(day.day) + ("  •" if day.isoformat() in busy else ""))
                ctx = b.get_style_context()
                ctx.add_class("cal-day")
                if day.month != self.month:
                    ctx.add_class("cal-other")
                if day == today:
                    ctx.add_class("cal-today")
                if day == self.selected:
                    ctx.add_class("cal-selected")
                b.connect("clicked", lambda _b, d=day: self.select(d))
                self.grid.attach(b, c, r + 1, 1, 1)
        self.grid.show_all()
        self.draw_day()

    def select(self, day):
        self.selected = day
        if day.month != self.month:
            self.year, self.month = day.year, day.month
        self.draw()

    def draw_day(self):
        d = self.selected
        self.day_title.set_text("%s %d %s %d" % (L(*WEEK[d.weekday()]), d.day, L(*MONTHS[d.month - 1]), d.year))
        for c in self.day_list.get_children():
            self.day_list.remove(c)
        events = sorted((e for e in load_events() if e["date"] == d.isoformat()),
                        key=lambda e: e.get("time", ""))
        if not events:
            lbl = Gtk.Label(label=L("No events.", "Hakuna matukio."), xalign=0)
            lbl.get_style_context().add_class("subtitle")
            self.day_list.add(lbl)
        for e in events:
            row = Gtk.Box(spacing=10)
            row.set_margin_top(6)
            row.set_margin_bottom(6)
            t = Gtk.Label(label=e.get("time", ""))
            t.get_style_context().add_class("video-title")
            row.pack_start(t, False, False, 0)
            title = Gtk.Label(label=e.get("title", ""), xalign=0)
            title.set_line_wrap(True)
            row.pack_start(title, True, True, 0)
            edit = Gtk.Button(label=L("Edit", "Hariri"))
            edit.get_style_context().add_class("flat-button")
            edit.connect("clicked", lambda b, ev=e: self.edit_event(ev))
            dele = Gtk.Button(label="✕")
            dele.get_style_context().add_class("flat-button")
            dele.connect("clicked", lambda b, i=e["id"]: self.delete_event(i))
            row.pack_end(dele, False, False, 0)
            row.pack_end(edit, False, False, 0)
            self.day_list.add(row)
        self.day_list.show_all()

    def delete_event(self, ev_id):
        nc.save_json("events.json", [e for e in load_events() if e["id"] != ev_id])
        self.draw()

    def edit_event(self, ev):
        ev = dict(ev or {"id": uuid.uuid4().hex[:8], "date": self.selected.isoformat(),
                         "time": "09:00", "title": "", "remind": 10})
        dlg = Gtk.Dialog(title=L("Event", "Tukio"), transient_for=self, modal=True)
        dlg.add_button(L("Cancel", "Ghairi"), Gtk.ResponseType.CANCEL)
        dlg.add_button(L("Save", "Hifadhi"), Gtk.ResponseType.OK)
        area = dlg.get_content_area()
        area.set_spacing(12)
        for m in ("top", "start", "end"):
            getattr(area, "set_margin_" + m)(18)
        title = Gtk.Entry()
        title.set_placeholder_text(L("What is happening?", "Nini kinatokea?"))
        title.set_text(ev.get("title", ""))
        area.pack_start(title, False, False, 0)
        trow = Gtk.Box(spacing=8)
        hh, mm = (int(x) for x in ev.get("time", "09:00").split(":"))
        hour = Gtk.SpinButton.new_with_range(0, 23, 1)
        minute = Gtk.SpinButton.new_with_range(0, 59, 5)
        hour.set_value(hh)
        minute.set_value(mm)
        trow.pack_start(Gtk.Label(label=L("Time", "Saa")), False, False, 0)
        trow.pack_start(hour, False, False, 0)
        trow.pack_start(Gtk.Label(label=":"), False, False, 0)
        trow.pack_start(minute, False, False, 0)
        area.pack_start(trow, False, False, 0)
        remind = Gtk.ComboBoxText()
        for i, (mins, text) in enumerate(REMIND):
            remind.append(str(i), L(*text))
            if mins == ev.get("remind"):
                remind.set_active(i)
        if remind.get_active() < 0:
            remind.set_active(2)
        area.pack_start(remind, False, False, 0)
        dlg.show_all()
        if dlg.run() == Gtk.ResponseType.OK and title.get_text().strip():
            ev.update(title=title.get_text().strip(),
                      time="%02d:%02d" % (hour.get_value(), minute.get_value()),
                      remind=REMIND[remind.get_active()][0], notified=False)
            events = [e for e in load_events() if e["id"] != ev["id"]] + [ev]
            nc.save_json("events.json", events)
            self.draw()
        dlg.destroy()


def main():
    from gi.repository import GLib
    GLib.set_prgname("nuru-calendar")
    nc.apply_theme()
    win = CalendarWindow()
    win.connect("destroy", Gtk.main_quit)
    win.show_all()
    Gtk.main()


if __name__ == "__main__":
    main()
