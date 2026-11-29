#!/usr/bin/env python3
"""Nuru Store: install and remove extra apps picked to work on the Surface RT."""
import json
import os
import subprocess
import sys
import threading

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nuru_common as nc  # noqa: E402
from gi.repository import GLib, Gtk, Pango  # noqa: E402

L = nc.L
CATS = [("All", "Zote"), ("Internet", "Intaneti"), ("Media", "Burudani"), ("Office", "Ofisi"),
        ("Creative", "Ubunifu"), ("Games", "Michezo"), ("Tools", "Zana")]


def installed_set(pkgs):
    """One dpkg-query call for all apps (much faster than one per app on this CPU)."""
    code, out = nc.run(["dpkg-query", "-W", "-f=${Package} ${Status}\n"] + list(pkgs), 20)
    return {ln.split()[0] for ln in out.splitlines() if ln.endswith("install ok installed")}


class StoreWindow(Gtk.Window):
    def __init__(self):
        super().__init__(title="Nuru Store")
        self.set_default_size(1366, 720)
        with open(os.path.join(nc.NURU_DIR, "store.json"), encoding="utf-8") as f:
            self.apps = json.load(f)["apps"]
        self.busy = False
        self.cat = "All"

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        for m in ("top", "start", "end", "bottom"):
            getattr(root, "set_margin_" + m)(24)
        self.add(root)
        head = Gtk.Box(spacing=12)
        head.pack_start(nc.icon("bag", 40), False, False, 0)
        t = Gtk.Label(label="Nuru Store")
        t.get_style_context().add_class("title")
        head.pack_start(t, False, False, 0)
        root.pack_start(head, False, False, 0)

        chips = Gtk.Box(spacing=8)
        for en, sw in CATS:
            b = Gtk.Button(label=L(en, sw))
            b.get_style_context().add_class("chip")
            b.connect("clicked", lambda _b, c=en: self.show_cat(c))
            chips.pack_start(b, False, False, 0)
        root.pack_start(chips, False, False, 0)

        self.status = Gtk.Label(xalign=0)
        self.status.get_style_context().add_class("status-line")
        self.status.set_ellipsize(Pango.EllipsizeMode.END)
        root.pack_start(self.status, False, False, 0)

        sc = Gtk.ScrolledWindow()
        sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.grid = Gtk.FlowBox()
        self.grid.set_selection_mode(Gtk.SelectionMode.NONE)
        self.grid.set_max_children_per_line(3)
        self.grid.set_min_children_per_line(3)
        self.grid.set_row_spacing(14)
        self.grid.set_column_spacing(14)
        self.grid.set_homogeneous(True)
        self.grid.set_valign(Gtk.Align.START)
        sc.add(self.grid)
        root.pack_start(sc, True, True, 0)
        self.show_cat("All")

    def show_cat(self, cat):
        self.cat = cat
        self.have = installed_set(a["pkg"] for a in self.apps)
        for c in self.grid.get_children():
            self.grid.remove(c)
        for app in self.apps:
            if cat == "All" or app["cat"] == cat:
                self.grid.add(self.card(app))
        self.grid.show_all()

    def card(self, app):
        box = Gtk.Box(spacing=14)
        box.get_style_context().add_class("card")
        box.pack_start(nc.icon(app.get("icon", "apps"), 48), False, False, 0)
        info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        name = Gtk.Label(label=app["name"], xalign=0)
        name.get_style_context().add_class("video-title")
        desc = Gtk.Label(label=L(*app["desc"]), xalign=0)
        desc.set_line_wrap(True)
        desc.set_max_width_chars(30)
        desc.get_style_context().add_class("video-meta")
        info.pack_start(name, False, False, 0)
        info.pack_start(desc, False, False, 0)
        box.pack_start(info, True, True, 0)
        is_in = app["pkg"] in self.have
        btn = Gtk.Button(label=L("Remove", "Ondoa") if is_in else L("Install", "Sakinisha"))
        btn.get_style_context().add_class("flat-button" if is_in else "big-button")
        btn.set_valign(Gtk.Align.CENTER)
        btn.connect("clicked", lambda b: self.run("remove" if is_in else "install", app))
        box.pack_end(btn, False, False, 0)
        return box

    def run(self, action, app):
        if self.busy:
            return
        self.busy = True
        verb = L("Installing", "Inasakinisha") if action == "install" else L("Removing", "Inaondoa")
        self.status.set_text("%s %s… %s" % (verb, app["name"],
                                            L("Keep the charger in.", "Chomeka chaja.")))

        def work():
            last, code = "", 1
            try:
                p = subprocess.Popen(["sudo", "-n", "/usr/bin/nuru-store-helper", action, app["pkg"]],
                                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
                for line in p.stdout:
                    if line.strip():
                        last = line.strip()
                        GLib.idle_add(self.status.set_text, "%s %s… %s" % (verb, app["name"], last[:90]))
                code = p.wait()
            except OSError as e:
                last = str(e)
            GLib.idle_add(self.done, code, app, last)
        threading.Thread(target=work, daemon=True).start()

    def done(self, code, app, last):
        self.busy = False
        if code == 0:
            self.status.set_text("%s: %s" % (app["name"], L("done. Find it in All apps.",
                                                             "imekamilika. Itafute kwenye Programu zote.")))
        else:
            self.status.set_text("%s: %s %s" % (app["name"], L("failed.", "imeshindwa."), last[:120]))
        self.show_cat(self.cat)
        return False


def main():
    GLib.set_prgname("nuru-store")
    nc.apply_theme()
    win = StoreWindow()
    win.connect("destroy", Gtk.main_quit)
    win.show_all()
    Gtk.main()


if __name__ == "__main__":
    main()
