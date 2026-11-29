#!/usr/bin/env python3
"""Nuru Tube: a light YouTube app for slow hardware.

- yt-dlp is loaded once inside this app (no 5-10 s Python start-up per search/video).
- The video address is found first, with a visible progress line, so mpv never sits on
  a black screen while YouTube is being asked.
- Plays one 360p H.264 file by default (format 18): one connection, cheap to decode.
- "Audio only" plays songs without video in a now-playing bar, which is much lighter.
"""
import glob
import json
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nuru_common as nc  # noqa: E402
from gi.repository import GdkPixbuf, GLib, Gtk, Pango  # noqa: E402

VENV_BIN = "/opt/nuru/venv/bin/yt-dlp"
YTDLP_CLI = VENV_BIN if os.path.exists(VENV_BIN) else "yt-dlp"
CACHE = os.path.join(os.path.expanduser("~"), ".cache", "nuru-tube")
IPC = os.path.join(CACHE, "mpv.sock")
QUICK = {
    "en": ["Bongo Flava", "Tanzania news", "Football highlights", "Cartoons", "Gospel", "Comedy"],
    "sw": ["Bongo Flava", "Habari Tanzania", "Mpira", "Katuni", "Injili", "Vichekesho"],
}
QUALITIES = [240, 360, 480, 720]
TEXT = {
    "audio_only": ("Audio only (songs)", "Sauti tu (nyimbo)"),
    "preparing": ("Getting video from YouTube… %ds", "Inaleta video kutoka YouTube… %ds"),
    "starting": ("Starting player…", "Inawasha kicheza video…"),
    "play_failed": ("Could not play this video. %s", "Imeshindwa kucheza video hii. %s"),
    "fix_hint": ("If this keeps happening: Settings → Updates → Update YouTube engine.",
                 "Ikiendelea: Mipangilio → Masasisho → Sasisha injini ya YouTube."),
    "loading_engine": ("Starting YouTube engine…", "Inawasha injini ya YouTube…"),
    "now_playing": ("Now playing", "Inacheza sasa"),
}


def tr(key):
    en, sw = TEXT[key]
    return sw if nc.load_settings().get("lang") == "sw" else en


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


def format_for(height, audio_only):
    if audio_only:
        return "140/bestaudio[ext=m4a]/bestaudio"
    if height <= 360:
        # 18 = 360p H.264 + AAC in ONE file: one download, cheapest decode.
        return ("18/b[vcodec^=avc1][height<=%d][acodec!=none]/"
                "bv*[vcodec^=avc1][height<=%d]+ba[ext=m4a]/b[height<=%d]/b" % (height, height, height))
    return ("bv*[vcodec^=avc1][height<=%d]+ba[ext=m4a]/18/b[height<=%d]/b" % (height, height))


class Engine:
    """yt-dlp loaded once, in-process; falls back to the command line if that fails."""

    def __init__(self):
        self.mod = None
        self.ready = threading.Event()
        self.cache = {}
        threading.Thread(target=self._load, daemon=True).start()

    def _load(self):
        for sp in glob.glob("/opt/nuru/venv/lib/python3*/site-packages"):
            if sp not in sys.path:
                sys.path.append(sp)
        try:
            import yt_dlp  # noqa: F401
            self.mod = yt_dlp
        except Exception:
            self.mod = None
        self.ready.set()

    def _opts(self, extra):
        base = ["--ignore-config", "--no-warnings", "--quiet", "--no-playlist",
                "--socket-timeout", "20", "--extractor-retries", "2"]
        if os.path.exists("/usr/bin/qjs"):
            base += ["--js-runtimes", "quickjs"]
        return self.mod.parse_options(base + extra).ydl_opts

    def search(self, text, count=20):
        self.ready.wait()
        query = "ytsearch%d:%s" % (count, text)
        if self.mod:
            opts = self._opts(["--flat-playlist"])
            with self.mod.YoutubeDL(opts) as ydl:
                data = ydl.extract_info(query, download=False) or {}
        else:
            out = subprocess.run([YTDLP_CLI, "--flat-playlist", "--dump-single-json",
                                  "--no-warnings", query],
                                 capture_output=True, text=True, timeout=120).stdout
            data = json.loads(out) if out.strip() else {}
        return [e for e in data.get("entries") or [] if e.get("id") and e.get("title")]

    def resolve(self, vid, height, audio_only):
        key = (vid, height, audio_only)
        hit = self.cache.get(key)
        if hit and time.time() - hit[0] < 2 * 3600:
            return hit[1]
        self.ready.wait()
        url = "https://www.youtube.com/watch?v=" + vid
        fmt = format_for(height, audio_only)
        if self.mod:
            with self.mod.YoutubeDL(self._opts(["-f", fmt])) as ydl:
                info = ydl.extract_info(url, download=False)
            parts = info.get("requested_formats") or [info]
            urls = [p["url"] for p in parts if p.get("url")]
            ua = (info.get("http_headers") or {}).get("User-Agent", "")
            title = info.get("title", "")
        else:
            p = subprocess.run([YTDLP_CLI, "-f", fmt, "-g", "--get-title", "--no-warnings", url],
                               capture_output=True, text=True, timeout=180)
            lines = [x for x in p.stdout.splitlines() if x.strip()]
            if p.returncode != 0 or len(lines) < 2:
                raise RuntimeError((p.stderr.strip().splitlines() or ["unknown error"])[-1])
            title, urls, ua = lines[0], lines[1:], ""
        if not urls:
            raise RuntimeError("no playable stream")
        result = {"title": title, "urls": urls, "ua": ua}
        self.cache[key] = (time.time(), result)
        return result


class TubeWindow(Gtk.Window):
    def __init__(self):
        super().__init__(title="Nuru Tube")
        self.set_default_size(1366, 720)
        self.settings = nc.load_settings()
        self.lang = "sw" if self.settings.get("lang") == "sw" else "en"
        self.engine = Engine()
        self.search_gen = 0
        self.play_gen = 0
        self.player = None
        self.timer = None
        os.makedirs(CACHE, exist_ok=True)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        root.set_margin_top(16)
        root.set_margin_start(24)
        root.set_margin_end(24)
        root.set_margin_bottom(10)
        self.add(root)

        top = Gtk.Box(spacing=12)
        top.pack_start(nc.icon("play", 40), False, False, 0)
        title = Gtk.Label(label="Nuru Tube")
        title.get_style_context().add_class("title")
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
        root.pack_start(top, False, False, 0)

        row2 = Gtk.Box(spacing=10)
        for q in QUICK[self.lang]:
            b = Gtk.Button(label=q)
            b.get_style_context().add_class("chip")
            b.connect("clicked", lambda _b, text=q: (self.entry.set_text(text), self.search(text)))
            row2.pack_start(b, False, False, 0)
        self.quality = Gtk.ComboBoxText()
        for q in QUALITIES:
            self.quality.append(str(q), "%dp" % q)
        self.quality.set_active_id(str(self.settings.get("tube_quality", 360)))
        self.quality.connect("changed", self.on_quality)
        row2.pack_end(self.quality, False, False, 0)
        self.audio_only = Gtk.CheckButton(label=tr("audio_only"))
        self.audio_only.set_active(bool(self.settings.get("tube_audio_only", False)))
        self.audio_only.connect("toggled", self.on_audio_only)
        row2.pack_end(self.audio_only, False, False, 10)
        root.pack_start(row2, False, False, 0)

        self.status = Gtk.Label(xalign=0)
        self.status.set_line_wrap(True)
        self.status.get_style_context().add_class("status-line")
        root.pack_start(self.status, False, False, 0)

        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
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

        # Now-playing bar for audio-only playback
        self.np_bar = Gtk.Box(spacing=12)
        self.np_bar.get_style_context().add_class("card")
        self.np_title = Gtk.Label(xalign=0)
        self.np_title.set_ellipsize(Pango.EllipsizeMode.END)
        self.np_title.get_style_context().add_class("video-title")
        self.np_bar.pack_start(nc.icon("music", 28), False, False, 0)
        self.np_bar.pack_start(self.np_title, True, True, 0)
        self.pause_btn = Gtk.Button(label="⏯")
        self.pause_btn.get_style_context().add_class("flat-button")
        self.pause_btn.connect("clicked", lambda b: self.mpv_cmd(["cycle", "pause"]))
        stop = Gtk.Button(label="⏹")
        stop.get_style_context().add_class("flat-button")
        stop.connect("clicked", lambda b: self.stop_player())
        self.np_bar.pack_end(stop, False, False, 0)
        self.np_bar.pack_end(self.pause_btn, False, False, 0)
        self.np_bar.set_no_show_all(True)
        root.pack_end(self.np_bar, False, False, 0)

        self.connect("destroy", lambda w: self.stop_player())
        self.status.set_text(tr("loading_engine"))
        self.search(QUICK[self.lang][0])

    # ---------------------------------------------------------------- settings
    def on_quality(self, combo):
        s = nc.load_settings()
        s["tube_quality"] = int(combo.get_active_id())
        nc.save_settings(s)

    def on_audio_only(self, check):
        s = nc.load_settings()
        s["tube_audio_only"] = check.get_active()
        nc.save_settings(s)

    # ---------------------------------------------------------------- search
    def search(self, text):
        text = (text or "").strip()
        if not text:
            return
        self.search_gen += 1
        gen = self.search_gen
        self.status.set_text(nc.T("searching"))
        for child in self.grid.get_children():
            self.grid.remove(child)

        def work():
            try:
                results = self.engine.search(text)
                err = None
            except Exception as e:  # network or YouTube change
                results, err = [], str(e)
            GLib.idle_add(self._show_results, results, gen, err)
        threading.Thread(target=work, daemon=True).start()

    def _show_results(self, results, gen, err):
        if gen != self.search_gen:
            return False
        if results:
            self.status.set_text("")
        else:
            self.status.set_text(nc.T("no_results") + ("\n" + tr("fix_hint") if err else ""))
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
        title.set_ellipsize(Pango.EllipsizeMode.END)
        title.get_style_context().add_class("video-title")
        title.set_margin_start(8)
        title.set_margin_end(8)
        box.pack_start(title, False, False, 0)
        meta = " · ".join(x for x in (e.get("channel") or e.get("uploader") or "",
                                      fmt_duration(e.get("duration")),
                                      fmt_views(e.get("view_count"))) if x)
        m = Gtk.Label(label=meta, xalign=0)
        m.set_ellipsize(Pango.EllipsizeMode.END)
        m.get_style_context().add_class("video-meta")
        m.set_margin_start(8)
        box.pack_start(m, False, False, 0)
        btn.add(box)
        btn.connect("clicked", lambda _b: self.play(e["id"], e.get("title", "")))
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
                image.set_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale(path, 304, 171, True))
            except GLib.Error:
                pass
            return False
        GLib.idle_add(apply)

    # ---------------------------------------------------------------- play
    def play(self, vid, title):
        self.stop_player()
        self.play_gen += 1
        gen = self.play_gen
        height = int(self.quality.get_active_id() or 360)
        audio_only = self.audio_only.get_active()
        started = time.time()

        def tick():
            if gen != self.play_gen:
                return False
            self.status.set_text(tr("preparing") % int(time.time() - started))
            return True
        tick()
        self.timer = GLib.timeout_add_seconds(1, tick)

        def work():
            try:
                res = self.engine.resolve(vid, height, audio_only)
                err = None
            except Exception as e:
                res, err = None, str(e).splitlines()[-1][:160] if str(e) else "error"
            GLib.idle_add(self._start_player, gen, res, err, title, audio_only)
        threading.Thread(target=work, daemon=True).start()

    def _start_player(self, gen, res, err, title, audio_only):
        if gen != self.play_gen:
            return False
        if err or not res:
            self.status.set_text(tr("play_failed") % (err or "") + "\n" + tr("fix_hint"))
            return False
        self.status.set_text(tr("starting"))
        cmd = ["mpv", "--input-ipc-server=" + IPC, "--title=" + (res["title"] or title),
               "--force-media-title=" + (res["title"] or title)]
        if res.get("ua"):
            cmd.append("--user-agent=" + res["ua"])
        if audio_only:
            cmd += ["--no-video", "--force-window=no"]
        else:
            cmd += ["--fs", "--force-window=yes"]
        cmd.append(res["urls"][0])
        if len(res["urls"]) > 1:
            cmd.append("--audio-file=" + res["urls"][1])
        try:
            self.player = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError as e:
            self.status.set_text(tr("play_failed") % e)
            return False
        if audio_only:
            self.np_title.set_text("%s: %s" % (tr("now_playing"), res["title"] or title))
            self.np_bar.set_no_show_all(False)
            self.np_bar.show_all()
        GLib.timeout_add_seconds(1, self._watch_player, self.player)
        GLib.timeout_add_seconds(6, lambda: (self.status.set_text("")
                                             if self.status.get_text() == tr("starting") else None,
                                             False)[1])
        return False

    def _watch_player(self, proc):
        if proc is not self.player:
            return False
        if proc.poll() is None:
            return True
        self.np_bar.hide()
        self.player = None
        return False

    def mpv_cmd(self, command):
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
                s.settimeout(2)
                s.connect(IPC)
                s.sendall((json.dumps({"command": command}) + "\n").encode())
        except OSError:
            pass

    def stop_player(self):
        if self.player and self.player.poll() is None:
            self.player.terminate()
        self.player = None
        self.np_bar.hide()


def main():
    GLib.set_prgname("nuru-tube")
    nc.apply_theme()
    win = TubeWindow()
    win.connect("destroy", Gtk.main_quit)
    win.show_all()
    Gtk.main()


if __name__ == "__main__":
    main()
