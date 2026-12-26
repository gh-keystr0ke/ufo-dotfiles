#!/usr/bin/env python3
"""Animate the wallpaper with a shader: N.frag next to N.jpg in ~/Pictures/backgrounds.

Draws on the background layer, above hyprpaper. A picture without a shader is left to
hyprpaper. The animation runs only while the active workspace is empty; otherwise the
last frame stays on screen and nothing is drawn.

A shader defines `vec3 effect(vec2 uv)`, where uv is the place in the picture, (0, 0) is
its top left corner. It can use `img` (the picture) and `t` (seconds). Any N.NAME.png or
N.NAME.jpg is there too, as `uniform sampler2D NAME`.
"""
import ctypes as C
import fcntl
import glob
import json
import os
import socket
import sys
import time

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
gi.require_version("GdkPixbuf", "2.0")
import cairo
from gi.repository import GdkPixbuf, GLib, Gtk, GtkLayerShell

RUN = os.environ["XDG_RUNTIME_DIR"]
SIG = os.environ["HYPRLAND_INSTANCE_SIGNATURE"]
BASE = f"{RUN}/hypr/{SIG}/"
WALLPAPERS = os.path.expanduser("~/Pictures/backgrounds")
DEFAULT = "2"  # the picture hyprpaper starts with
FPS = 30
EVENTS = (b"workspace", b"openwindow", b"closewindow", b"movewindow", b"focusedmon",
          b"activespecial", b"monitor", b"configreloaded", b"openlayer")

VERT = """#version 330 core
void main() {
    vec2 p = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2);
    gl_Position = vec4(p * 2.0 - 1.0, 0.0, 1.0);
}"""
HEAD = """#version 330 core
uniform sampler2D img;
uniform float t;
uniform vec2 view, size;
out vec4 color;
#line 1
"""
# the same "cover" fit as in hyprpaper
MAIN = """
void main() {
    vec2 p = vec2(gl_FragCoord.x, view.y - gl_FragCoord.y) - 0.5 * view;
    color = vec4(effect(0.5 + p / (size * max(view.x / size.x, view.y / size.y))), 1.0);
}"""

GL = C.CDLL("libGL.so.1")
GL.glUniform1f.argtypes = [C.c_int, C.c_float]
GL.glUniform2f.argtypes = [C.c_int, C.c_float, C.c_float]
GL.glTexImage2D.argtypes = [C.c_uint, C.c_int, C.c_int, C.c_int, C.c_int, C.c_int, C.c_uint, C.c_uint, C.c_char_p]
VERTEX, FRAGMENT, COMPILED, LINKED = 0x8B31, 0x8B30, 0x8B81, 0x8B82
TEX2D, RGB, RGBA, UBYTE, TRIANGLES, COLOR_BIT = 0x0DE1, 0x1907, 0x1908, 0x1401, 4, 0x4000


def ask(cmd):
    with socket.socket(socket.AF_UNIX) as s:
        s.settimeout(2)
        s.connect(BASE + ".socket.sock")
        s.sendall(cmd.encode())
        buf = b""
        while chunk := s.recv(65536):
            buf += chunk
    return json.loads(buf)


def picture(name):
    for ext in ("jpg", "jpeg", "png", "webp"):
        path = f"{WALLPAPERS}/{name}.{ext}"
        if os.path.exists(path):
            return path


def check(obj, what, status, log):
    ok = C.c_int()
    status(obj, what, C.byref(ok))
    if not ok.value:
        buf = C.create_string_buffer(4096)
        log(obj, 4096, None, buf)
        raise RuntimeError(buf.value.decode(errors="replace"))


def build(frag):
    prog = GL.glCreateProgram()
    for kind, src in ((VERTEX, VERT), (FRAGMENT, HEAD + frag + MAIN)):
        sh = GL.glCreateShader(kind)
        GL.glShaderSource(sh, 1, C.byref(C.c_char_p(src.encode())), None)
        GL.glCompileShader(sh)
        check(sh, COMPILED, GL.glGetShaderiv, GL.glGetShaderInfoLog)
        GL.glAttachShader(prog, sh)
        GL.glDeleteShader(sh)
    GL.glLinkProgram(prog)
    check(prog, LINKED, GL.glGetProgramiv, GL.glGetProgramInfoLog)
    return prog


def upload(path):
    pix = GdkPixbuf.Pixbuf.new_from_file(path)
    w, h = pix.get_width(), pix.get_height()
    tex = C.c_uint()
    GL.glGenTextures(1, C.byref(tex))
    GL.glBindTexture(TEX2D, tex)
    fmt = RGBA if pix.get_has_alpha() else RGB
    GL.glTexImage2D(TEX2D, 0, 0x8058, w, h, 0, fmt, UBYTE, pix.read_pixel_bytes().get_data())
    GL.glGenerateMipmap(TEX2D)
    GL.glTexParameteri(TEX2D, 0x2801, 0x2703)  # trilinear
    for wrap in (0x2802, 0x2803):
        GL.glTexParameteri(TEX2D, wrap, 0x812F)  # clamp to edge
    return tex, w, h


class Wallpaper:
    def __init__(self):
        self.name = None      # picture on screen
        self.loaded = None    # picture in the GPU
        self.tick = 0
        self.clock = 0.0      # animation time, stands still while paused
        self.last = 0.0

        self.win = Gtk.Window()
        GtkLayerShell.init_for_window(self.win)
        GtkLayerShell.set_namespace(self.win, "live-wallpaper")
        GtkLayerShell.set_layer(self.win, GtkLayerShell.Layer.BACKGROUND)
        GtkLayerShell.set_exclusive_zone(self.win, -1)
        for edge in ("LEFT", "RIGHT", "TOP", "BOTTOM"):
            GtkLayerShell.set_anchor(self.win, getattr(GtkLayerShell.Edge, edge), True)
        self.area = Gtk.GLArea()
        self.area.set_required_version(3, 3)
        self.area.set_auto_render(False)
        self.area.connect("realize", self.on_realize)
        self.area.connect("unrealize", self.on_unrealize)
        self.area.connect("render", self.on_render)
        self.win.add(self.area)
        self.area.show()
        self.win.connect("realize", lambda w: w.input_shape_combine_region(cairo.Region()))

    # ---------------------------------------------------------------- GL
    def on_realize(self, area):
        area.make_current()
        if area.get_error():
            sys.exit(f"no OpenGL: {area.get_error().message}")
        vao = C.c_uint()
        GL.glGenVertexArrays(1, C.byref(vao))
        self.vao = vao

    def on_unrealize(self, area):
        self.loaded = None  # everything goes away with the context

    def load(self):
        if self.loaded:
            for tex in self.tex.values():
                GL.glDeleteTextures(1, C.byref(tex))
            GL.glDeleteProgram(self.prog)
        with open(f"{WALLPAPERS}/{self.name}.frag") as f:
            self.prog = build(f.read())
        tex, self.w, self.h = upload(picture(self.name))
        self.tex = {"img": tex}
        for path in glob.glob(f"{WALLPAPERS}/{self.name}.*.png") + glob.glob(f"{WALLPAPERS}/{self.name}.*.jpg"):
            self.tex[path.rsplit(".", 2)[1]] = upload(path)[0]
        self.loc = {n: GL.glGetUniformLocation(self.prog, n.encode()) for n in ("t", "view", "size", *self.tex)}
        self.loaded = self.name

    def on_render(self, area, ctx):
        if self.loaded != self.name:
            try:
                self.load()
            except (RuntimeError, OSError, GLib.Error) as e:
                print(f"{self.name}.frag: {e}", file=sys.stderr, flush=True)
                os._exit(1)  # hyprpaper still shows the picture
        k = area.get_scale_factor()
        GL.glClear(COLOR_BIT)
        GL.glUseProgram(self.prog)
        for i, (name, tex) in enumerate(self.tex.items()):
            GL.glActiveTexture(0x84C0 + i)
            GL.glBindTexture(TEX2D, tex)
            GL.glUniform1i(self.loc[name], i)
        GL.glUniform1f(self.loc["t"], self.clock)
        GL.glUniform2f(self.loc["view"], area.get_allocated_width() * k, area.get_allocated_height() * k)
        GL.glUniform2f(self.loc["size"], self.w, self.h)
        GL.glBindVertexArray(self.vao)
        GL.glDrawArrays(TRIANGLES, 0, 3)
        return True

    def on_tick(self, area, frame_clock):
        now = time.monotonic()
        if now - self.last >= 1 / FPS - 0.004:  # the margin keeps an even step on a 60 Hz screen
            self.clock += min(now - self.last, 0.1)
            self.last = now
            area.queue_render()
        return True

    # ---------------------------------------------------------------- state
    def update(self):
        mon = min(ask("j/monitors"), key=lambda m: m["id"])
        ws = mon["activeWorkspace"]["id"]
        # like workspace-wallpaper.sh: a workspace without its own picture keeps the last one
        name = str(ws) if picture(ws) else self.name or DEFAULT
        animated = os.path.exists(f"{WALLPAPERS}/{name}.frag")
        if name != self.name:
            self.name = name
            self.area.queue_render()
        if animated and self.covered(mon["name"]):
            self.win.hide()  # showing it again puts it on top
        self.win.set_visible(animated)
        empty = not (mon.get("specialWorkspace") or {}).get("id") and not any(
            c["workspace"]["id"] == ws and c.get("mapped", True) for c in ask("j/clients"))
        self.run(animated and empty)

    def covered(self, monitor):
        """hyprpaper makes a new layer for every picture, and the newest layer is on top."""
        names = [l["namespace"] for l in ask("j/layers")[monitor]["levels"]["0"]]
        return "live-wallpaper" in names and names[-1] != "live-wallpaper"

    def run(self, on):
        if on and not self.tick:
            self.last = time.monotonic()
            self.tick = self.area.add_tick_callback(self.on_tick)
        elif not on and self.tick:
            self.area.remove_tick_callback(self.tick)
            self.tick = 0


def main():
    lock = open(f"{RUN}/live-wallpaper-{SIG[-12:]}.lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        sys.exit("already running")
    wall = Wallpaper()
    ev = socket.socket(socket.AF_UNIX)
    ev.connect(BASE + ".socket2.sock")
    pending = []

    def settle():
        pending.clear()
        try:
            wall.update()
        except (OSError, ValueError) as e:
            print(e, file=sys.stderr, flush=True)
        return False

    def on_event(fd, cond):
        data = ev.recv(65536)
        if not data:
            Gtk.main_quit()  # Hyprland is gone
            return False
        if not pending and any(l.startswith(EVENTS) for l in data.split(b"\n")):
            pending.append(GLib.timeout_add(30, settle))  # a burst of events is one change
        return True

    GLib.io_add_watch(ev.fileno(), GLib.IO_IN | GLib.IO_HUP, on_event)
    settle()
    Gtk.main()


if __name__ == "__main__":
    main()
