#!/usr/bin/env python3
"""Workspace overview: zoom out to live thumbnails of every workspace, click one to go there.

Stays resident so it opens instantly. SIGUSR1 toggles it (see overview-toggle.sh).
Screenshots only ever live in memory; small thumbnails are kept between openings,
so the next one has something to show while fresh captures arrive.
"""
import ctypes
import fcntl
import gc
import json
import math
import os
import signal
import socket
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
gi.require_version("PangoCairo", "1.0")
import cairo
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, GLibUnix, Gtk, GtkLayerShell, Pango, PangoCairo

RUN = os.environ["XDG_RUNTIME_DIR"]
SIG = os.environ["HYPRLAND_INSTANCE_SIGNATURE"]
SOCK = f"{RUN}/hypr/{SIG}/.socket.sock"
PIDFILE = f"{RUN}/hypr-overview-{SIG[-12:]}.pid"
WALLPAPERS = os.path.expanduser("~/Pictures/backgrounds")
DEBUG = bool(os.environ.get("OVERVIEW_DEBUG"))

FONT = "Inter, Noto Sans, Sans"
ACCENT = (0.537, 0.706, 0.980)   # catppuccin blue
TEXT = (0.804, 0.839, 0.957)
MUTED = (0.651, 0.678, 0.784)
SURFACE = (0.118, 0.118, 0.180)

ZOOM = 0.34       # seconds
HOVER = 0.14
FADE_OUT = 0.10
GAP = 44
LABEL = 64
ICON = 36
RADIUS = 16


def ask(cmd, parse=True):
    with socket.socket(socket.AF_UNIX) as s:
        s.settimeout(2)
        s.connect(SOCK)
        s.sendall(cmd.encode())
        buf = b""
        while chunk := s.recv(65536):
            buf += chunk
    return json.loads(buf) if parse else buf.decode(errors="replace")


def ease(t):
    return 1 - (1 - t) ** 4


def grim(*args):
    """Capture to a pixbuf through a pipe, or None."""
    try:
        out = subprocess.run(["grim", "-s", "1", "-t", "ppm", *args, "-"],
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=3).stdout
        # P6 header by hand: GdkPixbuf's own loader is ten times slower
        start = out.index(b"255\n") + 4
        w, h = map(int, out[:start].split()[1:3])
        return GdkPixbuf.Pixbuf.new_from_bytes(
            GLib.Bytes.new(out[start:]), GdkPixbuf.Colorspace.RGB, False, 8, w, h, w * 3)
    except (OSError, subprocess.SubprocessError, ValueError):
        return None


def to_surface(pixbuf):
    return Gdk.cairo_surface_create_from_pixbuf(pixbuf, 1, None)


def cover(pixbuf, w, h):
    """Scale and crop like the `cover` wallpaper mode."""
    pw, ph = pixbuf.get_width(), pixbuf.get_height()
    s = max(w / pw, h / ph)
    out = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, w, h)
    pixbuf.scale(out, 0, 0, w, h, (w - pw * s) / 2, (h - ph * s) / 2, s, s,
                 GdkPixbuf.InterpType.BILINEAR)
    return out


def rounded(cr, x, y, w, h, r):
    r = max(0.0, min(r, w / 2, h / 2))
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    cr.close_path()


class Icons:
    def __init__(self):
        self.theme = Gtk.IconTheme.get_default()
        self.cache = {}

    def get(self, cls):
        if cls not in self.cache:
            self.cache[cls] = self._load(cls)
        return self.cache[cls]

    def _load(self, cls):
        info = self._app(cls)
        names = [cls, cls.lower(), cls.split(".")[-1].lower(), "application-x-executable"]
        found = None
        if info and info.get_icon():
            found = self.theme.lookup_by_gicon(info.get_icon(), ICON * 2, Gtk.IconLookupFlags.FORCE_SIZE)
        for n in names:
            found = found or self.theme.lookup_icon(n, ICON * 2, Gtk.IconLookupFlags.FORCE_SIZE)
        name = info.get_display_name() if info else cls.split(".")[-1]
        try:
            return to_surface(found.load_icon()), name
        except (AttributeError, GLib.Error):
            return None, name

    @staticmethod
    def _app(cls):
        # Telegram appends "._<hash>" to its class
        base = cls.split("._")[0].lower()
        apps = Gio.AppInfo.get_all()
        for a in apps:
            if (a.get_id() or "").lower() == base + ".desktop":
                return a
        for a in apps:
            if (a.get_startup_wm_class() or "").lower() in (base, cls.lower()):
                return a
        return next((a for a in apps if base and base in (a.get_id() or "").lower()), None)


class Card:
    def __init__(self, wid, windows, new=False):
        self.id = wid
        self.windows = windows
        self.new = new
        self.rect = (0, 0, 0, 0)
        self.hover = 0.0
        self.small = None    # surface at card size
        self.full = None     # surface at monitor size
        self.apps = []
        for c in sorted(windows, key=lambda c: c["focusHistoryID"]):
            if c["class"] not in self.apps:
                self.apps.append(c["class"])


class Overview:
    def __init__(self):
        self.pool = ThreadPoolExecutor(8)
        self.icons = Icons()
        self.state = "hidden"      # hidden | loading | open | leaving | fading
        self.gen = 0
        self.wall_cache = {}
        self.thumbs = {}
        self.frames = []
        self.cards = []
        self._window()

    def _window(self):
        w = self.win = Gtk.Window()
        w.set_app_paintable(True)
        w.set_visual(w.get_screen().get_rgba_visual())
        GtkLayerShell.init_for_window(w)
        GtkLayerShell.set_namespace(w, "overview")
        GtkLayerShell.set_layer(w, GtkLayerShell.Layer.OVERLAY)
        for e in (GtkLayerShell.Edge.LEFT, GtkLayerShell.Edge.RIGHT,
                  GtkLayerShell.Edge.TOP, GtkLayerShell.Edge.BOTTOM):
            GtkLayerShell.set_anchor(w, e, True)
        GtkLayerShell.set_exclusive_zone(w, -1)
        GtkLayerShell.set_keyboard_mode(w, GtkLayerShell.KeyboardMode.EXCLUSIVE)
        self.area = Gtk.DrawingArea()
        w.add(self.area)
        w.add_events(Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.BUTTON_PRESS_MASK
                     | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        self.area.connect("draw", self.on_draw)
        w.connect("motion-notify-event", self.on_motion)
        w.connect("button-press-event", self.on_click)
        w.connect("key-press-event", self.on_key)
        w.connect("delete-event", lambda *_: True)

    # ---- opening -------------------------------------------------------

    def toggle(self):
        if self.state == "hidden":
            try:
                self.open()
            except (OSError, ValueError) as e:
                print("overview:", e, file=sys.stderr)
                self.finish()
        elif self.state == "open":
            self.leave(self.origin)
        return True

    def warm(self):
        """Decode wallpapers and icons ahead of the first press."""
        if self.state == "hidden":
            self.prepare()
            self.finish()
        return False

    def open(self):
        self.t_press = time.monotonic()
        self.state = "loading"
        self.gen += 1
        self.prepare()
        self.capture()

    def prepare(self):
        mons = ask("j/monitors")
        mon = self.mon = next((m for m in mons if m["focused"]), mons[0])
        self.W = round(mon["width"] / mon["scale"])
        self.H = round(mon["height"] / mon["scale"])
        active = mon["activeWorkspace"]["id"]
        monpos = {m["id"]: (m["x"], m["y"]) for m in mons}
        by_ws = {w["id"]: [] for w in ask("j/workspaces") if w["id"] > 0}
        by_ws.setdefault(active, [])
        for c in ask("j/clients"):
            if c["mapped"] and c["workspace"]["id"] in by_ws:
                c["rel"] = (c["at"][0] - monpos.get(c["monitor"], (0, 0))[0],
                            c["at"][1] - monpos.get(c["monitor"], (0, 0))[1])
                c["shot"], c["thumb"] = None, self.thumbs.get(c["stableId"])
                by_ws[c["workspace"]["id"]].append(c)
        alive = {c["stableId"] for ws in by_ws.values() for c in ws}
        self.thumbs = {k: v for k, v in self.thumbs.items() if k in alive}
        self.cards = [Card(i, by_ws[i]) for i in sorted(by_ws)]
        free = next((i for i in range(1, 11) if i not in by_ws), None)
        if free:
            self.cards.append(Card(free, [], new=True))
        self.origin = next(c for c in self.cards if c.id == active)
        self.selected = self.origin
        self.current_wall = self.find_wallpaper()
        self.layout()
        self.backdrop = self.make_backdrop()
        for card in self.cards:
            if card is not self.origin:
                self.compose(card)

    def capture(self):
        mon, gen = self.mon, self.gen
        for m in range(Gdk.Display.get_default().get_n_monitors()):
            gm = Gdk.Display.get_default().get_monitor(m)
            g = gm.get_geometry()
            if (g.x, g.y) == (mon["x"], mon["y"]):
                GtkLayerShell.set_monitor(self.win, gm)

        # The screen goes first, alone: captures compete inside the compositor.
        # Capture and scale in worker threads so the animation never waits for them.
        def job(args, w, h, done):
            pb = grim(*args)
            small = pb and pb.scale_simple(max(1, w), max(1, h), GdkPixbuf.InterpType.BILINEAR)
            GLib.idle_add(lambda: done(pb, small) if gen == self.gen else None)

        cw, ch = self.origin.rect[2:]
        k = cw / self.W

        def start(screen, small):
            self.show(screen, small)
            # Captures cost frames: with old thumbnails at hand, refresh after the zoom.
            missing = any(c["thumb"] is None and not c["hidden"]
                          for card in self.cards if card is not self.origin for c in card.windows)
            if missing:
                windows()
            else:
                GLib.timeout_add(int(ZOOM * 1000) + 30, windows)

        self.pool.submit(job, ("-o", mon["name"]), cw, ch, start)

        def windows():
            if gen != self.gen or self.state != "open":
                return False
            for card in self.cards:
                for c in card.windows:
                    if card is not self.origin and not c["hidden"]:
                        self.pool.submit(job, ("-T", c["stableId"]),
                                         round(c["size"][0] * k), round(c["size"][1] * k),
                                         lambda pb, small, card=card, c=c: self.got_window(card, c, pb, small))
            return False

    def show(self, screen, small):
        if screen is None:
            screen = self.wall(self.origin.id, self.W, self.H)
            small = self.wall(self.origin.id, *self.origin.rect[2:])
        self.origin.full = to_surface(screen)
        self.origin.small = to_surface(small)
        self.state = "open"
        self.focus = self.origin
        self.zoom_from, self.zoom_to, self.p = 0.0, 1.0, 0.0
        self.t0 = None
        self.alpha = 1.0
        self.frames = []
        self.win.show_all()
        self.tick_id = self.area.add_tick_callback(self.tick)

    def got_window(self, card, client, pb, small):
        if pb is None:
            return
        client["shot"], client["thumb"] = pb, small
        self.thumbs[client["stableId"]] = small
        self.compose(card)
        if self.state == "open":
            self.area.queue_draw()

    def layout(self):
        n = len(self.cards)
        W, H = self.W, self.H
        margin_x, margin_y = W * 0.04, H * 0.05
        best = None
        for cols in range(1, n + 1):
            rows = math.ceil(n / cols)
            cw = (W - 2 * margin_x - (cols - 1) * GAP) / cols
            ch = (H - 2 * margin_y - (rows - 1) * GAP) / rows - LABEL
            cw = min(cw, ch * W / H, W * 0.42)
            if cw > 0 and (best is None or cw > best[0] + 1):
                best = (cw, cols, rows)
        cw, cols, rows = best
        cw = int(cw)
        ch = round(cw * H / W)
        self.cols = cols
        top = (H - rows * (ch + LABEL) - (rows - 1) * GAP) / 2
        for i, card in enumerate(self.cards):
            r, k = divmod(i, cols)
            in_row = min(cols, n - r * cols)
            left = (W - in_row * cw - (in_row - 1) * GAP) / 2
            card.rect = (round(left + k * (cw + GAP)), round(top + r * (ch + LABEL + GAP)), cw, ch)

    # ---- pictures ------------------------------------------------------

    def wall_path(self, wid):
        """Same rule as workspace-wallpaper.sh: without its own a workspace keeps the current one."""
        if wid != self.origin.id:
            for ext in ("jpg", "jpeg", "png", "webp"):
                f = f"{WALLPAPERS}/{wid}.{ext}"
                if os.path.isfile(f):
                    return f
        return self.current_wall

    @staticmethod
    def find_wallpaper():
        try:
            out = subprocess.run(["hyprctl", "hyprpaper", "listactive"], stdout=subprocess.PIPE,
                                 stderr=subprocess.DEVNULL, text=True, timeout=1).stdout
            for line in out.splitlines():
                path = line.partition(": ")[2].strip()
                if os.path.isfile(path):
                    return path
        except (OSError, subprocess.SubprocessError):
            pass
        return f"{WALLPAPERS}/2.jpg"

    def wall(self, wid, w, h):
        path = self.wall_path(wid)
        key = (path, w, h)
        if key not in self.wall_cache:
            if len(self.wall_cache) > 12:
                self.wall_cache.clear()
            try:
                if (w, h) == (self.W, self.H):
                    pb = cover(GdkPixbuf.Pixbuf.new_from_file(path), w, h)
                else:
                    pb = self.wall(wid, self.W, self.H).scale_simple(w, h, GdkPixbuf.InterpType.BILINEAR)
            except GLib.Error:
                pb = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, w, h)
                pb.fill(0x1E1E2EFF)
            self.wall_cache[key] = pb
        return self.wall_cache[key]

    def make_backdrop(self):
        key = ("backdrop", self.wall_path(self.origin.id), self.W, self.H)
        if key not in self.wall_cache:
            pb = self.wall(self.origin.id, 344, 144)
            for size in ((43, 18), (172, 72), (self.W, self.H)):   # cheap blur
                pb = pb.scale_simple(*size, GdkPixbuf.InterpType.BILINEAR)
            s = cairo.ImageSurface(cairo.FORMAT_RGB24, self.W, self.H)
            cr = cairo.Context(s)
            Gdk.cairo_set_source_pixbuf(cr, pb, 0, 0)
            cr.paint()
            cr.set_source_rgba(0.067, 0.067, 0.106, 0.72)
            cr.paint()
            self.wall_cache[key] = s
        return self.wall_cache[key]

    def render(self, card, w, h):
        s = cairo.ImageSurface(cairo.FORMAT_RGB24, w, h)
        cr = cairo.Context(s)
        Gdk.cairo_set_source_pixbuf(cr, self.wall(card.id, w, h), 0, 0)
        cr.paint()
        k = w / self.W
        order = sorted(card.windows, key=lambda c: (c["fullscreen"] > 0, c["floating"], -c["focusHistoryID"]))
        for c in order:
            if c["hidden"]:
                continue
            x, y = c["rel"][0] * k, c["rel"][1] * k
            ww, wh = max(1, round(c["size"][0] * k)), max(1, round(c["size"][1] * k))
            cr.save()
            rounded(cr, x, y, ww, wh, 8 * k)
            pb = c["thumb"] if w == card.rect[2] else c["shot"] or c["thumb"]
            if pb:
                if (pb.get_width(), pb.get_height()) != (ww, wh):
                    pb = pb.scale_simple(ww, wh, GdkPixbuf.InterpType.BILINEAR)
                Gdk.cairo_set_source_pixbuf(cr, pb, x, y)
                cr.fill()
            else:
                cr.set_source_rgba(*SURFACE, 0.92)
                cr.fill()
                icon, _ = self.icons.get(c["class"])
                if icon:
                    z = 1.4 * w / card.rect[2]
                    cr.translate(x + ww / 2 - ICON * z, y + wh / 2 - ICON * z)
                    cr.scale(z, z)
                    cr.set_source_surface(icon, 0, 0)
                    cr.paint()
            cr.restore()
        return s

    def compose(self, card):
        card.small = self.render(card, card.rect[2], card.rect[3])

    # ---- animation -----------------------------------------------------

    def tick(self, _area, clock):
        now = clock.get_frame_time() / 1e6
        if self.t0 is None:
            self.t0 = self.t_last = now
            if DEBUG:
                print(f"first frame {1000 * (time.monotonic() - self.t_press):.0f} ms", flush=True)
        dt, self.t_last = now - self.t_last, now
        if DEBUG and dt:
            self.frames.append(dt)

        if self.state == "fading":
            self.alpha = max(0.0, 1 - (now - self.t0) / FADE_OUT)
            self.area.queue_draw()
            if self.alpha <= 0:
                self.finish()
                return False
            return True

        t = min(1.0, (now - self.t0) / ZOOM)
        p = self.zoom_from + (self.zoom_to - self.zoom_from) * ease(t)
        if p != self.p or t == 0:
            self.p = p
            self.area.queue_draw()
        if self.state == "leaving" and t >= 1:
            self.state, self.t0 = "fading", now
            return True

        for card in self.cards:
            goal = 1.0 if card is self.selected and self.state == "open" else 0.0
            if card.hover != goal:
                step = dt / HOVER
                card.hover = min(goal, card.hover + step) if goal > card.hover else max(goal, card.hover - step)
                x, y, w, h = card.rect
                self.area.queue_draw_area(x - 40, y - 30, w + 80, h + LABEL + 50)
        return True

    def leave(self, card):
        self.state = "leaving"
        self.focus = card
        if card is not self.origin:
            card.full = self.render(card, self.W, self.H)
            ask(f"eval hl.dispatch(hl.dsp.focus({{ workspace = {card.id} }}))", parse=False)
        self.zoom_from, self.zoom_to = self.p, 0.0
        self.t0 = self.area.get_frame_clock().get_frame_time() / 1e6

    def finish(self):
        if DEBUG and self.frames:
            f = sorted(self.frames)
            print(f"frames {len(f)} median {1000 * f[len(f) // 2]:.1f} ms p95 {1000 * f[int(len(f) * .95)]:.1f} ms", flush=True)
        self.state = "hidden"
        self.gen += 1
        self.win.hide()
        self.cards = []
        self.origin = self.selected = self.focus = None
        GLib.timeout_add(300, self.trim)

    def trim(self):
        """Hand the full-size screenshots back to the system."""
        if self.state == "hidden":
            gc.collect()
            ctypes.CDLL(None).malloc_trim(0)
        return False

    # ---- drawing -------------------------------------------------------

    def on_draw(self, _w, cr):
        if not self.cards:
            return False
        cr.set_operator(cairo.OPERATOR_SOURCE)
        if self.state == "fading":
            cr.set_source_rgba(0, 0, 0, 0)
            cr.paint()
            cr.set_operator(cairo.OPERATOR_OVER)
            cr.set_source_surface(self.focus.full, 0, 0)
            cr.paint_with_alpha(self.alpha)
            return False
        cr.set_source_surface(self.backdrop, 0, 0)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)

        # The camera: at p=0 the focused card fills the screen, at p=1 it is in the grid.
        p = self.p
        fx, fy, fw, _ = self.focus.rect
        s = (self.W + (fw - self.W) * p) / fw
        ox, oy = fx * p - fx * s, fy * p - fy * s
        clip = cr.clip_extents()
        for card in [c for c in self.cards if c is not self.focus] + [self.focus]:
            x, y, w, h = card.rect
            z = 1 + 0.035 * card.hover
            x, y, w, h = x - w * (z - 1) / 2, y - h * (z - 1) / 2, w * z, h * z
            X, Y, w2, h2 = x * s + ox, y * s + oy, w * s, h * s
            if X > clip[2] or Y > clip[3] or X + w2 < clip[0] or Y + h2 + LABEL * s < clip[1]:
                continue
            self.draw_card(cr, card, X, Y, w2, h2, p)
            if p > 0.35:
                self.draw_label(cr, card, X + w2 / 2, Y + h2 + 12, w2, (p - 0.35) / 0.65)
        return False

    def draw_card(self, cr, card, x, y, w, h, p):
        r = RADIUS * p
        shade = max(0.0, (p - 0.9) / 0.1)
        if shade:   # soft shadow
            for i in range(1, 5):
                rounded(cr, x - i * 3, y - i * 3 + 6, w + i * 6, h + i * 6, r + i * 3)
                cr.set_source_rgba(0, 0, 0, 0.09 * shade)
                cr.fill()
        src = card.full if card.full and w > card.rect[2] * 1.15 else card.small
        if src is None:
            return
        moving = p < 1
        if moving:   # whole pixels, so the clip below stays a plain rectangle
            x2, y2 = round(x + w), round(y + h)
            x, y = round(x), round(y)
            w, h = x2 - x, y2 - y
        cr.save()
        if moving:
            cr.rectangle(x, y, w, h)
            cr.clip()
        else:
            rounded(cr, x, y, w, h, r)
        k = w / src.get_width()
        cr.translate(x, y)
        cr.scale(k, h / src.get_height())
        cr.set_source_surface(src, 0, 0)
        cr.get_source().set_filter(cairo.FILTER_BILINEAR)
        if moving:
            # A rectangular blit is much cheaper than filling a rounded path;
            # round the corners by putting the backdrop back over them.
            cr.get_source().set_extend(cairo.EXTEND_PAD)
            cr.paint()
            cr.restore()
            cr.set_source_surface(self.backdrop, 0, 0)
            for cx, cy, ax, ay in ((x, y, 1, 1), (x + w, y, -1, 1),
                                   (x, y + h, 1, -1), (x + w, y + h, -1, -1)):
                cr.move_to(cx, cy)
                cr.line_to(cx + ax * r, cy)
                q = 0.4477 * r
                cr.curve_to(cx + ax * q, cy, cx, cy + ay * q, cx, cy + ay * r)
                cr.close_path()
            cr.fill()
        else:
            cr.fill()
            cr.restore()
        if card.new:
            rounded(cr, x, y, w, h, r)
            cr.set_source_rgba(*SURFACE, 0.62 * p)
            cr.fill()
            a = 22 * p
            cr.set_source_rgba(*TEXT, 0.85 * p)
            cr.set_line_width(4)
            cr.set_line_cap(cairo.LINE_CAP_ROUND)
            cr.move_to(x + w / 2 - a, y + h / 2)
            cr.line_to(x + w / 2 + a, y + h / 2)
            cr.move_to(x + w / 2, y + h / 2 - a)
            cr.line_to(x + w / 2, y + h / 2 + a)
            cr.stroke()
        rounded(cr, x, y, w, h, r)
        cr.set_source_rgba(1, 1, 1, 0.10 * p)
        cr.set_line_width(1.5)
        cr.stroke()
        if card.hover > 0:
            rounded(cr, x - 1, y - 1, w + 2, h + 2, r + 1)
            cr.set_source_rgba(*ACCENT, card.hover * p)
            cr.set_line_width(4)
            cr.stroke()

    def text(self, cr, s, size, bold=False, width=None):
        lay = PangoCairo.create_layout(cr)
        d = Pango.FontDescription(FONT)
        d.set_absolute_size(size * Pango.SCALE)
        if bold:
            d.set_weight(Pango.Weight.BOLD)
        lay.set_font_description(d)
        lay.set_text(s, -1)
        if width:
            lay.set_width(int(width * Pango.SCALE))
            lay.set_ellipsize(Pango.EllipsizeMode.END)
        return lay, *lay.get_pixel_size()

    def draw_label(self, cr, card, cx, y, w, a):
        """[ 3 ] icons  title — centred under the card"""
        here = card is self.origin
        num, nw, nh = self.text(cr, str(card.id), 19, True)
        chip = max(34, nw + 18)
        apps = card.apps[:6]
        if card.new:
            title = "Новый стол"
        elif not card.windows:
            title = "Пусто"
        elif len(card.apps) == 1 and len(card.windows) == 1:
            title = card.windows[0]["title"] or self.icons.get(card.apps[0])[1]
        else:
            title = ", ".join(self.icons.get(c)[1] for c in card.apps)
        icons_w = len(apps) * (ICON + 8)
        lay, tw, th = self.text(cr, title, 17, width=max(60, w * 0.8 - chip - icons_w))
        tw = min(tw, lay.get_pixel_extents()[1].width)
        x = cx - (chip + 12 + icons_w + tw) / 2
        mid = y + 22
        rounded(cr, x, mid - 16, chip, 32, 10)
        cr.set_source_rgba(*(ACCENT if here else SURFACE), a if here else 0.9 * a)
        cr.fill()
        cr.set_source_rgba(*(SURFACE if here else TEXT), a)
        cr.move_to(x + (chip - nw) / 2, mid - nh / 2)
        PangoCairo.show_layout(cr, num)
        x += chip + 12
        for cls in apps:
            icon, _ = self.icons.get(cls)
            if icon:
                cr.save()
                cr.translate(x, mid - ICON / 2)
                k = ICON / icon.get_width()
                cr.scale(k, k)
                cr.set_source_surface(icon, 0, 0)
                cr.paint_with_alpha(a)
                cr.restore()
            x += ICON + 8
        cr.set_source_rgba(*(TEXT if card.hover > 0.5 else MUTED), a)
        cr.move_to(x, mid - th / 2)
        PangoCairo.show_layout(cr, lay)

    # ---- input ---------------------------------------------------------

    def card_at(self, x, y):
        for c in self.cards:
            cx, cy, w, h = c.rect
            if cx <= x <= cx + w and cy <= y <= cy + h + LABEL - 6:
                return c
        return None

    def on_motion(self, _w, ev):
        if self.state == "open":
            c = self.card_at(ev.x, ev.y)
            self.selected = c or self.selected
            self.win.get_window().set_cursor(
                Gdk.Cursor.new_from_name(self.win.get_display(), "pointer" if c else "default"))

    def on_click(self, _w, ev):
        if self.state == "open" and ev.type == Gdk.EventType.BUTTON_PRESS:
            card = self.card_at(ev.x, ev.y) if ev.button == 1 else None
            self.leave(card or self.origin)
        return True

    def on_key(self, _w, ev):
        if self.state != "open":
            return True
        key = Gdk.keyval_name(ev.keyval) or ""
        if key == "Escape":
            self.leave(self.origin)
        elif key in ("Return", "KP_Enter", "space"):
            self.leave(self.selected)
        elif key.isdigit():
            card = next((c for c in self.cards if c.id == (int(key) or 10)), None)
            if card:
                self.leave(card)
        else:
            step = {"Left": -1, "Right": 1, "Up": -self.cols, "Down": self.cols}.get(key)
            if step:
                i = self.cards.index(self.selected) + step
                if 0 <= i < len(self.cards):
                    self.selected = self.cards[i]
        return True


def warm(ov):
    try:
        ov.warm()
    except (OSError, ValueError):   # only a head start; the first press retries
        pass
    return False


def main():
    lock = open(PIDFILE, "a+")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        sys.exit("already running")
    ov = Overview()
    GLibUnix.signal_add(GLib.PRIORITY_HIGH, signal.SIGUSR1, ov.toggle)
    lock.truncate(0)
    lock.write(str(os.getpid()))
    lock.flush()
    GLib.timeout_add(1500, lambda: warm(ov))
    if "--show" in sys.argv:
        GLib.idle_add(lambda: ov.toggle() and False)
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    Gtk.main()


if __name__ == "__main__":
    main()
