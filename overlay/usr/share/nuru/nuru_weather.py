#!/usr/bin/env python3
"""Nuru Weather: current weather and 7-day forecast from Open-Meteo (free, no account)."""
import json
import os
import sys
import threading
import time
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nuru_common as nc  # noqa: E402
from gi.repository import GLib, Gtk  # noqa: E402

L = nc.L
DEFAULT_PLACE = {"name": "Dar es Salaam", "country": "Tanzania", "lat": -6.8235, "lon": 39.2695}
WEEK = [("Mon", "Jtt"), ("Tue", "Jnn"), ("Wed", "Jtn"), ("Thu", "Alh"), ("Fri", "Iju"),
        ("Sat", "Jms"), ("Sun", "Jpl")]
# WMO weather codes -> (icon, English, Swahili)
CODES = {0: ("w-sun", "Clear sky", "Anga safi"), 1: ("w-sun", "Mostly clear", "Anga safi kiasi"),
         2: ("w-cloud-sun", "Partly cloudy", "Mawingu kiasi"), 3: ("w-cloud", "Cloudy", "Mawingu"),
         45: ("w-fog", "Fog", "Ukungu"), 48: ("w-fog", "Fog", "Ukungu"),
         51: ("w-rain", "Light drizzle", "Manyunyu"), 53: ("w-rain", "Drizzle", "Manyunyu"),
         55: ("w-rain", "Heavy drizzle", "Manyunyu mengi"), 61: ("w-rain", "Light rain", "Mvua kidogo"),
         63: ("w-rain", "Rain", "Mvua"), 65: ("w-rain", "Heavy rain", "Mvua kubwa"),
         80: ("w-rain", "Showers", "Mvua za rasharasha"), 81: ("w-rain", "Showers", "Mvua za rasharasha"),
         82: ("w-rain", "Heavy showers", "Mvua kubwa za rasharasha"),
         95: ("w-storm", "Thunderstorm", "Radi na mvua"), 96: ("w-storm", "Thunderstorm", "Radi na mvua"),
         99: ("w-storm", "Thunderstorm", "Radi na mvua")}


def describe(code):
    icon, en, sw = CODES.get(code, ("w-cloud", "Cloudy", "Mawingu"))
    return icon, L(en, sw)


def fetch_json(url):
    with urllib.request.urlopen(url, timeout=20) as r:
        return json.load(r)


class WeatherWindow(Gtk.Window):
    def __init__(self):
        super().__init__(title="Nuru Weather")
        self.set_default_size(1366, 720)
        self.place = nc.load_settings().get("weather_place") or DEFAULT_PLACE
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
        for m in ("top", "start", "end", "bottom"):
            getattr(root, "set_margin_" + m)(28)
        self.add(root)

        top = Gtk.Box(spacing=10)
        self.search = Gtk.Entry()
        self.search.set_placeholder_text(L("Search a city or town…", "Tafuta jiji au mji…"))
        self.search.connect("activate", lambda e: self.find_place(e.get_text()))
        top.pack_start(self.search, True, True, 0)
        go = Gtk.Button()
        go.add(nc.icon("search", 26))
        go.get_style_context().add_class("big-button")
        go.connect("clicked", lambda b: self.find_place(self.search.get_text()))
        top.pack_start(go, False, False, 0)
        root.pack_start(top, False, False, 0)
        self.results = Gtk.Box(spacing=8)
        root.pack_start(self.results, False, False, 0)

        now = Gtk.Box(spacing=28)
        self.icon_box = Gtk.Box()
        now.pack_start(self.icon_box, False, False, 0)
        info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.place_lbl = Gtk.Label(xalign=0)
        self.place_lbl.get_style_context().add_class("title")
        self.temp_lbl = Gtk.Label(xalign=0)
        self.temp_lbl.get_style_context().add_class("clock-huge")
        self.desc_lbl = Gtk.Label(xalign=0)
        self.desc_lbl.get_style_context().add_class("subtitle")
        for w in (self.place_lbl, self.temp_lbl, self.desc_lbl):
            info.pack_start(w, False, False, 0)
        now.pack_start(info, False, False, 0)
        root.pack_start(now, False, False, 0)

        self.days = Gtk.Box(spacing=12, homogeneous=True)
        root.pack_start(self.days, False, False, 0)
        self.status = Gtk.Label(xalign=0)
        self.status.get_style_context().add_class("status-line")
        root.pack_end(self.status, False, False, 0)
        self.load()
        GLib.timeout_add_seconds(1800, lambda: (self.load(), True)[1])

    def find_place(self, text):
        text = text.strip()
        if not text:
            return
        self.status.set_text(L("Searching…", "Inatafuta…"))

        def work():
            try:
                q = urllib.parse.urlencode({"name": text, "count": 6, "language": "en"})
                data = fetch_json("https://geocoding-api.open-meteo.com/v1/search?" + q)
                found = data.get("results") or []
            except Exception:
                found = None
            GLib.idle_add(self.show_places, found)
        threading.Thread(target=work, daemon=True).start()

    def show_places(self, found):
        for c in self.results.get_children():
            self.results.remove(c)
        if found is None:
            self.status.set_text(L("No internet. Check Wi-Fi.", "Hakuna intaneti. Angalia Wi-Fi."))
            return False
        self.status.set_text("" if found else L("Place not found.", "Mahali hapajapatikana."))
        for p in found:
            name = "%s, %s" % (p.get("name"), p.get("admin1") or p.get("country", ""))
            b = Gtk.Button(label=name)
            b.get_style_context().add_class("chip")
            b.connect("clicked", lambda _b, pl=p: self.set_place(pl))
            self.results.pack_start(b, False, False, 0)
        self.results.show_all()
        return False

    def set_place(self, p):
        self.place = {"name": p.get("name"), "country": p.get("country", ""),
                      "lat": p.get("latitude"), "lon": p.get("longitude")}
        s = nc.load_settings()
        s["weather_place"] = self.place
        nc.save_settings(s)
        for c in self.results.get_children():
            self.results.remove(c)
        self.search.set_text("")
        self.load()

    def load(self):
        self.status.set_text(L("Updating…", "Inasasisha…"))
        p = self.place

        def work():
            q = urllib.parse.urlencode({
                "latitude": p["lat"], "longitude": p["lon"], "timezone": "auto",
                "current": "temperature_2m,weather_code,relative_humidity_2m,wind_speed_10m",
                "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max"})
            try:
                data = fetch_json("https://api.open-meteo.com/v1/forecast?" + q)
                nc.save_json("weather-cache.json", data)
                stale = False
            except Exception:
                data, stale = nc.load_json("weather-cache.json", None), True
            GLib.idle_add(self.show, data, stale)
        threading.Thread(target=work, daemon=True).start()

    def show(self, data, stale):
        if not data:
            self.status.set_text(L("No internet. Check Wi-Fi.", "Hakuna intaneti. Angalia Wi-Fi."))
            return False
        cur = data.get("current", {})
        icon, text = describe(cur.get("weather_code"))
        for c in self.icon_box.get_children():
            self.icon_box.remove(c)
        self.icon_box.pack_start(nc.icon(icon, 150), False, False, 0)
        self.place_lbl.set_text("%s, %s" % (self.place["name"], self.place.get("country", "")))
        self.temp_lbl.set_text("%d°C" % round(cur.get("temperature_2m", 0)))
        self.desc_lbl.set_text("%s · %s %d%% · %s %d km/h" % (
            text, L("Humidity", "Unyevu"), cur.get("relative_humidity_2m", 0),
            L("Wind", "Upepo"), round(cur.get("wind_speed_10m", 0))))
        for c in self.days.get_children():
            self.days.remove(c)
        daily = data.get("daily", {})
        for i, day in enumerate(daily.get("time", [])[:7]):
            t = time.strptime(day, "%Y-%m-%d")
            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            card.get_style_context().add_class("card")
            name = L("Today", "Leo") if i == 0 else L(*WEEK[t.tm_wday])
            card.pack_start(Gtk.Label(label=name), False, False, 0)
            card.pack_start(nc.icon(describe(daily["weather_code"][i])[0], 56), False, False, 0)
            temps = Gtk.Label(label="%d° / %d°" % (round(daily["temperature_2m_max"][i]),
                                                   round(daily["temperature_2m_min"][i])))
            temps.get_style_context().add_class("video-title")
            card.pack_start(temps, False, False, 0)
            rain = (daily.get("precipitation_probability_max") or [None] * 7)[i]
            if rain is not None:
                r = Gtk.Label(label="%s %d%%" % (L("Rain", "Mvua"), rain))
                r.get_style_context().add_class("video-meta")
                card.pack_start(r, False, False, 0)
            self.days.pack_start(card, True, True, 0)
        self.icon_box.show_all()
        self.days.show_all()
        self.status.set_text(L("Offline: showing last saved weather.", "Nje ya mtandao: hali ya hewa iliyohifadhiwa.")
                             if stale else "")
        return False


def main():
    GLib.set_prgname("nuru-weather")
    nc.apply_theme()
    win = WeatherWindow()
    win.connect("destroy", Gtk.main_quit)
    win.show_all()
    Gtk.main()


if __name__ == "__main__":
    main()
