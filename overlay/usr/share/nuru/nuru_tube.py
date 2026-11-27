#!/usr/bin/env python3
"""Nuru Tube: a light YouTube app for slow hardware.

Search runs through yt-dlp; videos play in mpv at a low, H.264 resolution so the
Tegra 3 can keep up. Much lighter than youtube.com in a browser.
"""
import json
import os
import subprocess
import sys
import threading
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nuru_common as nc  # noqa: E402
from gi.repository import GdkPixbuf, GLib, Gtk  # noqa: E402

YTDLP = "/opt/nuru/venv/bin/yt-dlp" if os.path.exists("/opt/nuru/venv/bin/yt-dlp") else "yt-dlp"
CACHE = os.path.join(os.path.expanduser("~"), ".cache", "nuru-tube")
QUICK = {
    "en": ["Bongo Flava", "Tanzania news", "Football highlights", "Cartoons", "Gospel", "Comedy"],
    "sw": ["Bongo Flava", "Habari Tanzania", "Mpira", "Katuni", "Injili", "Vichekesho"],
}
QUALITIES = [240, 360, 480, 720]


def fmt_duration(sec):
    if not sec:
        return ""
    sec = int(sec)
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    return "%d:%02d:%02d" % (h, m, s) if h else "%d:%02d" % (m, s)


def fmt_views(n):
    if not n:
        return ""
    for div, suf in ((1e9, "B"), (1e6, "M"), (1e3, "K")):
        if n >= div:
            return "%.1f%s" % (n / div, suf)
    return str(int(n))


def ytdl_format(height):
    # Prefer H.264 (avc1): the CPU decodes it far faster than VP9/AV1.
    return ("bv*[vcodec^=avc1][height<=%d]+ba[ext=m4a]/b[vcodec^=avc1][height<=%d]/"
            "b[height<=%d]/b" % (height, height, height))


class TubeWindow(Gtk.Window):
    def __init__(self):
        super().__init__(title="Nuru Tube")
        self.set_default_size(1366, 720)
        self.settings = nc.load_settings()
        self.lang = "sw" if self.settings.get("lang") == "sw" else "en"
        self.search_gen = 0
        os.makedirs(CACHE, exist_ok=True)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        root.set_margin_top(18)
        root.set_margin_start(24)
        root.set_margin_end(24)
        root.set_margin_bottom(12)
        self.add(root)

        top = Gtk.Box(spacing=12)
        logo = nc.icon("play", 40)
        title = Gtk.Label(label="Nuru Tube")
        title.get_style_context().add_class("title")
        top.pack_start(logo, False, False, 0)
        top.pack_start(title, False, False, 0)
        self.entry = Gtk.Entry()
        self.entry.set_placeholder_text(nc.T("search"))
        self.entry.connect("activate", lambda e: self.search(e.get_text()))
        top.pack_start(self.entry, True, True, 8)
        go = Gtk.Button()
        go.add(nc.icon("search", 28))
        go.get_style_context().add_class("big-button")
        go.connect("clicked", lambda b: self.search(self.entry.get_text()))
        top.pack_start(go, False, False, 0)

        qlabel = Gtk.Label(label=nc.T("quality"))
        qlabel.get_style_context().add_class("subtitle")
        top.pack_start(qlabel, False, False, 6)
        self.quality = Gtk.ComboBoxText()
        for q in QUALITIES:
            self.quality.append(str(q), "%dp" % q)
        self.quality.set_active_id(str(self.settings.get("tube_quality", 360)))
        self.quality.connect("changed", self.on_quality)
        top.pack_start(self.quality, False, False, 0)
        root.pack_start(top, False, False, 0)

        chips = Gtk.Box(spacing=10)
        for q in QUICK[self.lang]:
            b = Gtk.Button(label=q)
            b.get_style_context().add_class("chip")
            b.connect("clicked", lambda _b, text=q: (self.entry.set_text(text), self.search(text)))
            chips.pack_start(b, False, False, 0)
        root.pack_start(chips, False, False, 0)

        self.status = Gtk.Label(xalign=0)
        self.status.get_style_context().add_class("status-line")
        root.pack_start(self.status, False, False, 0)

        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroller.set_kinetic_scrolling(True)
        self.grid = Gtk.FlowBox()
        self.grid.set_selection_mode(Gtk.SelectionMode.NONE)
        self.grid.set_max_children_per_line(4)
        self.grid.set_min_children_per_line(3)
        self.grid.set_row_spacing(16)
        self.grid.set_column_spacing(16)
        self.grid.set_homogeneous(True)
        self.grid.set_valign(Gtk.Align.START)
        scroller.add(self.grid)
        root.pack_start(scroller, True, True, 0)

        self.search(QUICK[self.lang][0])

    # ---------------------------------------------------------------- search
    def on_quality(self, combo):
        self.settings = nc.load_settings()
        self.settings["tube_quality"] = int(combo.get_active_id())
        nc.save_settings(self.settings)

    def search(self, text):
        text = (text or "").strip()
        if not text:
            return
        self.search_gen += 1
        gen = self.search_gen
        self.status.set_text(nc.T("searching"))
        for child in self.grid.get_children():
            self.grid.remove(child)
        threading.Thread(target=self._search_worker, args=(text, gen), daemon=True).start()

    def _search_worker(self, text, gen):
        cmd = [YTDLP, "--flat-playlist", "--dump-single-json", "--no-warnings",
               "ytsearch20:" + text]
        results = []
        try:
            out = subprocess.run(cmd, capture_output=True, text=True, timeout=90).stdout
            data = json.loads(out) if out.strip() else {}
            for e in data.get("entries") or []:
                if e.get("id") and e.get("title"):
                    results.append(e)
        except (OSError, ValueError, subprocess.TimeoutExpired):
            results = []
        GLib.idle_add(self._show_results, results, gen)

    def _show_results(self, results, gen):
        if gen != self.search_gen:
            return False
        self.status.set_text("" if results else nc.T("no_results"))
        for e in results:
            self.grid.add(self.make_card(e))
        self.grid.show_all()
        return False

    def make_card(self, e):
        btn = Gtk.Button()
        btn.get_style_context().add_class("video-card")
        btn.set_relief(Gtk.ReliefStyle.NONE)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        box.set_margin_bottom(8)
        thumb = Gtk.Image()
        thumb.set_size_request(304, 171)
        box.pack_start(thumb, False, False, 0)
        title = Gtk.Label(label=e.get("title", ""), xalign=0)
        title.set_line_wrap(True)
        title.set_lines(2)
        title.set_max_width_chars(34)
        title.set_ellipsize(3)  # Pango.EllipsizeMode.END
        title.get_style_context().add_class("video-title")
        title.set_margin_start(8)
        title.set_margin_end(8)
        box.pack_start(title, False, False, 0)
        meta = " · ".join(x for x in (e.get("channel") or e.get("uploader") or "",
                                      fmt_duration(e.get("duration")),
                                      fmt_views(e.get("view_count"))) if x)
        m = Gtk.Label(label=meta, xalign=0)
        m.set_ellipsize(3)
        m.get_style_context().add_class("video-meta")
        m.set_margin_start(8)
        box.pack_start(m, False, False, 0)
        btn.add(box)
        btn.connect("clicked", lambda _b: self.play(e["id"]))
        threading.Thread(target=self._load_thumb, args=(e["id"], thumb), daemon=True).start()
        return btn

    def _load_thumb(self, vid, image):
        path = os.path.join(CACHE, vid + ".jpg")
        if not os.path.exists(path):
            try:
                url = "https://i.ytimg.com/vi/%s/mqdefault.jpg" % vid
                with urllib.request.urlopen(url, timeout=20) as r, open(path, "wb") as f:
                    f.write(r.read())
            except OSError:
                return
        def apply():
            try:
                pix = GdkPixbuf.Pixbuf.new_from_file_at_scale(path, 304, 171, True)
                image.set_from_pixbuf(pix)
            except GLib.Error:
                pass
            return False
        GLib.idle_add(apply)

    # ---------------------------------------------------------------- play
    def play(self, vid):
        height = int(self.quality.get_active_id() or 360)
        self.status.set_text(nc.T("loading_video"))
        cmd = ["mpv", "--fs", "--force-window=immediate", "--keep-open=no",
               "--ytdl-format=" + ytdl_format(height),
               "--script-opts=ytdl_hook-ytdl_path=" + YTDLP,
               "https://www.youtube.com/watch?v=" + vid]
        nc.spawn(cmd)
        GLib.timeout_add_seconds(8, lambda: (self.status.set_text(""), False)[1])


def main():
    GLib.set_prgname("nuru-tube")
    nc.apply_theme()
    win = TubeWindow()
    win.connect("destroy", Gtk.main_quit)
    win.show_all()
    Gtk.main()


if __name__ == "__main__":
    main()
