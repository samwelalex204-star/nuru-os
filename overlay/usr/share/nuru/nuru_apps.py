#!/usr/bin/env python3
"""Nuru All apps: every installed app (including ones added from the Nuru Store), with search."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nuru_common as nc  # noqa: E402
from gi.repository import Gdk, Gio, GLib, Gtk, Pango  # noqa: E402

HIDDEN = {"nuru-apps.desktop", "mpv.desktop", "foot-server.desktop", "footclient.desktop",
          "libreoffice-startcenter.desktop", "libreoffice-xsltfilter.desktop",
          "org.gnome.Evince-previewer.desktop", "squeekboard.desktop", "xarchiver.desktop",
          "thunar-bulk-rename.desktop", "thunar-settings.desktop", "nm-connection-editor.desktop"}


class AppsWindow(Gtk.Window):
    def __init__(self):
        super().__init__(title="Nuru Apps")
        self.set_default_size(1366, 720)
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        for m in ("top", "start", "end", "bottom"):
            getattr(root, "set_margin_" + m)(24)
        self.add(root)
        top = Gtk.Box(spacing=12)
        t = Gtk.Label(label=nc.L("All apps", "Programu zote"))
        t.get_style_context().add_class("title")
        top.pack_start(t, False, False, 0)
        self.search = Gtk.SearchEntry()
        self.search.set_placeholder_text(nc.L("Search apps", "Tafuta programu"))
        self.search.connect("search-changed", lambda e: self.fill())
        top.pack_start(self.search, True, True, 12)
        store = Gtk.Button(label=nc.L("Get more apps", "Pata programu zaidi"))
        store.get_style_context().add_class("big-button")
        store.connect("clicked", lambda b: self.launch_cmd(["nuru-store"]))
        top.pack_end(store, False, False, 0)
        root.pack_start(top, False, False, 0)

        sc = Gtk.ScrolledWindow()
        sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.grid = Gtk.FlowBox()
        self.grid.set_selection_mode(Gtk.SelectionMode.NONE)
        self.grid.set_max_children_per_line(7)
        self.grid.set_min_children_per_line(5)
        self.grid.set_row_spacing(14)
        self.grid.set_column_spacing(14)
        self.grid.set_homogeneous(True)
        self.grid.set_valign(Gtk.Align.START)
        sc.add(self.grid)
        root.pack_start(sc, True, True, 0)
        self.apps = sorted((a for a in Gio.AppInfo.get_all()
                            if a.should_show() and (a.get_id() or "") not in HIDDEN),
                           key=lambda a: a.get_display_name().lower())
        self.fill()

    def fill(self):
        q = self.search.get_text().strip().lower()
        for c in self.grid.get_children():
            self.grid.remove(c)
        for app in self.apps:
            name = app.get_display_name()
            if q and q not in name.lower() and q not in (app.get_description() or "").lower():
                continue
            b = Gtk.Button()
            b.get_style_context().add_class("app-item")
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            gicon = app.get_icon()
            img = Gtk.Image.new_from_gicon(gicon, Gtk.IconSize.DIALOG) if gicon else nc.icon("apps", 48)
            img.set_pixel_size(56)
            v.pack_start(img, False, False, 0)
            lbl = Gtk.Label(label=name)
            lbl.set_ellipsize(Pango.EllipsizeMode.END)
            lbl.set_max_width_chars(14)
            v.pack_start(lbl, False, False, 0)
            b.add(v)
            b.connect("clicked", lambda _b, a=app: self.launch(a))
            self.grid.add(b)
        self.grid.show_all()

    def launch(self, app):
        ctx = Gdk.Display.get_default().get_app_launch_context()
        try:
            app.launch([], ctx)
        except GLib.Error:
            return
        GLib.timeout_add(600, lambda: (self.destroy(), False)[1])

    def launch_cmd(self, cmd):
        nc.spawn(cmd)
        GLib.timeout_add(600, lambda: (self.destroy(), False)[1])


def main():
    GLib.set_prgname("nuru-apps")
    nc.apply_theme()
    win = AppsWindow()
    win.connect("destroy", Gtk.main_quit)
    win.show_all()
    Gtk.main()


if __name__ == "__main__":
    main()
