"""Tk visual controls and orthographic viewports."""

from __future__ import annotations

from math import cos, radians, sin
import tkinter as tk

from PIL import Image, ImageDraw, ImageTk

from .geometry import Campus, Projection, SCENE_BG, aircraft_polygons, map_latlon

BG = "#080e17"
PANEL = "#101a28"
RAISED = "#172436"
LINE = "#243549"
TEXT = "#e5edf6"
MUTED = "#93a8bc"
LOW = "#6e879e"
CYAN = "#63decf"
ORANGE = "#ffb56b"
RED = "#ff8587"
FONT = "Malgun Gothic"
MONO = "Consolas"


def label(parent, text="", *, size=10, fg=TEXT, bg=PANEL, bold=False, mono=False, anchor="w", **kw):
    return tk.Label(parent, text=text, bg=bg, fg=fg, anchor=anchor,
                    font=(MONO if mono else FONT, size, "bold" if bold else "normal"), **kw)


def button(parent, text, command, *, fg=TEXT, bg=RAISED, xpad=13, ypad=5):
    return tk.Button(parent, text=text, command=command, bg=bg, fg=fg,
                     activebackground="#32465b", activeforeground="#ffffff",
                     disabledforeground=LOW, borderwidth=0, relief="flat", cursor="hand2",
                     highlightthickness=1, highlightbackground=LINE, highlightcolor=CYAN,
                     font=(FONT, 10, "bold"), padx=xpad, pady=ypad, takefocus=True)


def panel(parent, **kw):
    return tk.Frame(parent, bg=PANEL, highlightbackground=LINE, highlightthickness=1, **kw)


def xy(position):
    return position["x_cm"]/100, position["y_cm"]/100


class MapView(tk.Canvas):
    def __init__(self, parent, campus: Campus, on_select):
        super().__init__(parent, bg=SCENE_BG, highlightthickness=0, cursor="crosshair")
        self.campus = campus
        self.on_select = on_select
        self.plan = False
        self.projection = None
        self.state = {}
        self.map_config = {}
        self.selection = None
        self.trail = []
        self._resize_job = None
        self.bind("<Configure>", self._resize)
        self.bind("<Button-1>", self._pick)

    def set_plan(self, plan: bool):
        if plan != self.plan:
            self.plan = plan
            self._render_background()

    def _resize(self, _event):
        if self._resize_job is not None:
            self.after_cancel(self._resize_job)
        self._resize_job = self.after(90, self._render_background)

    def _render_background(self):
        if self._resize_job is not None:
            self.after_cancel(self._resize_job)
        self._resize_job = None
        size = self.winfo_width(), self.winfo_height()
        if min(size) < 32:
            return
        base, self.projection = self.campus.background(size, self.plan)
        self._image = ImageTk.PhotoImage(base)
        self.delete("base")
        self.create_image(0, 0, image=self._image, anchor="nw", tags="base")
        self.tag_lower("base")
        self.redraw()

    def _pick(self, event):
        if self.projection is None:
            return
        for _, center in self._slots():
            sx, sy = self.projection.screen((*xy(center), 0))
            if abs(event.x-sx-13) <= 26 and abs(event.y-sy) <= 11:
                self.on_select(center["x_cm"], center["y_cm"])
                return
        x, y = self.projection.ground(event.x, event.y)
        width, height = self.campus.dimensions
        if 0 <= x <= width and 0 <= y <= height:
            self.on_select(round(x*100, 1), round(y*100, 1))

    def _bubble(self, x, y, text, color, *, anchor="w"):
        item = self.create_text(x, y, text=text, fill=color, anchor=anchor,
                                font=(MONO, 10, "bold"), tags="overlay")
        x0, y0, x1, y1 = self.bbox(item)
        box = self.create_rectangle(x0-6, y0-2, x1+6, y1+2,
                                    fill=SCENE_BG, outline=LINE, tags="overlay")
        self.tag_lower(box, item)

    def _tag(self, position, color, title):
        x, y = self.projection.screen((*xy(position), 0))
        self.create_polygon(x, y-6, x+6, y, x, y+6, x-6, y,
                            fill=SCENE_BG, outline=color, width=2, tags="overlay")
        self._bubble(x+11, y-1, title, color)
        return x, y

    def _scale(self):
        width, height = self.winfo_width(), self.winfo_height()
        x, y = 22, height-33
        distance = self.projection.scale * 0.50
        self.create_line(x, y, x+distance, y, fill=TEXT, width=2, tags="overlay")
        for end in (x, x+distance):
            self.create_line(end, y-4, end, y+4, fill=TEXT, tags="overlay")
        self.create_text(x, y+13, text="0.50 m", fill=MUTED, anchor="w",
                         font=(MONO, 10), tags="overlay")
        ax, ay = width-46, 42
        angle = self.projection.azimuth
        nx, ny = -20*sin(angle), -20*cos(angle)*sin(self.projection.elevation)
        self.create_oval(ax-15, ay-15, ax+15, ay+15, outline=LINE, tags="overlay")
        self.create_line(ax, ay, ax+nx, ay+ny, arrow="last", fill=CYAN, width=2, tags="overlay")
        self.create_text(ax-7, ay+24, text="+Y", fill=MUTED, font=(MONO, 10), tags="overlay")

    def _slots(self):
        for slot in self.map_config.get("photo_slots", self.campus.slots):
            center = slot["center_cm"]
            if isinstance(center, list):
                center = dict(zip(("x_cm", "y_cm"), center))
            yield slot["slot"], center

    def redraw(self):
        if self.projection is None:
            return
        self.delete("overlay")
        self._scale()
        proj = self.projection
        for zone in self.map_config.get("no_fly_zones", []):
            points = [n for x, y in zone["polygon_cm"] for n in proj.screen((x/100, y/100, 0))]
            self.create_polygon(*points, fill="#ac585c", stipple="gray50", outline=RED, tags="overlay")
        for number, center in self._slots():
            self._tag(center, "#c5a5ef", f"S{number}")
        self._tag(self.map_config.get("home", self.campus.home), ORANGE, "HOME")
        for first, second in zip(self.trail, self.trail[1:]):
            self.create_line(*proj.screen(first), *proj.screen(second), fill="#5daeb4", width=2, tags="overlay")
        target = self.state.get("target")
        pos = self.state.get("pos") if self.state.get("connected") else None
        if target:
            tx, ty = self._tag(target, CYAN, "ACTIVE")
            if pos:
                self.create_line(*proj.screen((*xy(pos), 0)), tx, ty,
                                 fill=CYAN, dash=(5, 4), tags="overlay")
        if self.selection:
            self._tag(self.selection, ORANGE, "TARGET")
        if not pos:
            return
        x, y = xy(pos)
        z = max(0, pos["z_cm"]/100)
        marker = CYAN if self.state.get("pos_source") in ("vision", "sim_truth") else ORANGE
        px, py = proj.screen((x, y, z))
        gx, gy = proj.screen((x, y, 0))
        if not self.plan:
            self.create_line(gx, gy, px, py, fill=marker, dash=(2, 4), tags="overlay")
            self.create_oval(gx-5, gy-3, gx+5, gy+3, outline=marker, tags="overlay")
        self.create_oval(px-12, py-12, px+12, py+12, outline=marker, tags="overlay")
        sensors = self.state.get("sensors", {})
        for _, points, color in aircraft_polygons(proj, (x, y, z), pos.get("yaw_deg", 0),
                                                 sensors.get("pitch_deg", 0), sensors.get("roll_deg", 0)):
            self.create_polygon(*points, fill=color, tags="overlay")
        self._bubble(px+18, py-13, "TT  " + (f"{z:.2f}m" if not self.plan else ""), marker)

    def map_coordinate(self):
        return map_latlon(self.campus.geo, self.selection["x_cm"], self.selection["y_cm"],
                          self.campus.dimensions[0]*100, self.campus.dimensions[1]*100)


class AircraftPreview(tk.Canvas):
    def __init__(self, parent):
        super().__init__(parent, bg=PANEL, width=1, height=87, highlightthickness=0)
        self.attitude = (0, 0, 0)
        self.bind("<Configure>", lambda _: self.draw())

    def update_attitude(self, state: dict):
        pose = (state.get("pos") or {})
        sensor = state.get("sensors", {})
        attitude = (pose.get("yaw_deg", 0), sensor.get("pitch_deg", 0), sensor.get("roll_deg", 0))
        if attitude != self.attitude:
            self.attitude = attitude
            self.draw()

    def draw(self):
        width, height = self.winfo_width(), self.winfo_height()
        if width < 10:
            return
        image = Image.new("RGB", (width*2, height*2), PANEL)
        draw = ImageDraw.Draw(image)
        proj = Projection(2350, width, height*0.94, radians(34), radians(35), (0, 0, 0.017))
        draw.ellipse((width-118, height-41, width+118, height+68), outline=LINE, width=2)
        draw.line((width-135, height+13, width+135, height+13), fill=LINE)
        for _, points, color in aircraft_polygons(proj, (0, 0, 0), *self.attitude):
            draw.polygon(points, fill=color)
        self._image = ImageTk.PhotoImage(image.resize((width, height), Image.Resampling.LANCZOS))
        self.delete("all")
        self.create_image(0, 0, anchor="nw", image=self._image)
