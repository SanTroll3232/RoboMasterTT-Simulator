"""Metric orthographic rendering for the printed campus and the aircraft."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from math import atan2, cos, radians, sin, tau
from pathlib import Path
import tomllib

from PIL import Image, ImageDraw, ImageOps

from .relay import REFERENCE, ROOT, SETTINGS

Point = tuple[float, float, float]  # x right, y up the map, z above the floor, in metres
Polygon = tuple[Point, ...]
AIRCRAFT_MM = (92.5, 98.0, 41.0)  # width, length, height, excluding expansion kit
MAP_IMAGE = REFERENCE / "app" / "assets" / "map.png"
MAP_MESH = ROOT / "UnityProject" / "Assets" / "KAIST_Map" / "KAIST_map.obj"
SCENE_BG = "#0b121c"


@dataclass(frozen=True)
class Projection:
    scale: float
    cx: float
    cy: float
    azimuth: float
    elevation: float
    focus: Point

    def coordinates(self, point: Point) -> Point:
        x, y, z = (a - b for a, b in zip(point, self.focus))
        c, s = cos(self.azimuth), sin(self.azimuth)
        tilt = sin(self.elevation)
        rise = cos(self.elevation)
        u, v = c*x - s*y, s*x + c*y
        return self.cx + self.scale*u, self.cy - self.scale*(tilt*v + rise*z), rise*v - tilt*z

    def screen(self, point: Point) -> tuple[float, float]:
        x, y, _ = self.coordinates(point)
        return x, y

    def ground(self, sx: float, sy: float) -> tuple[float, float]:
        u = (sx - self.cx) / self.scale
        v = ((self.cy - sy) / self.scale + cos(self.elevation)*self.focus[2]) / sin(self.elevation)
        c, s = cos(self.azimuth), sin(self.azimuth)
        return self.focus[0] + c*u + s*v, self.focus[1] - s*u + c*v


def map_projection(size: tuple[int, int], dimensions: tuple[float, float], plan: bool) -> Projection:
    width, height = size
    map_width, map_height = dimensions
    azimuth = 0 if plan else radians(33)
    elevation = radians(90 if plan else 41)
    span_x = map_width*cos(azimuth) + map_height*sin(azimuth)
    span_y = (map_width*sin(azimuth) + map_height*cos(azimuth))*sin(elevation)
    if not plan:
        span_y += 0.52
    scale = max(1.0, min((width - 76) / span_x, (height - 88) / span_y))
    return Projection(scale, width/2, height/2, azimuth, elevation,
                      (map_width/2, map_height/2, 0 if plan else 0.31))


def map_latlon(geo: dict, x: float, y: float, width: float, height: float) -> tuple[float, float]:
    u, v = x / width, y / height
    weights = ((1-u)*(1-v), u*(1-v), (1-u)*v, u*v)
    return tuple(sum(weight * geo[f"{point}_{key}"]
                     for weight, point in zip(weights, ("sw", "se", "nw", "ne")))
                 for key in ("lat", "lon"))


def limit_polygon(points: Polygon, width: float, height: float) -> Polygon:
    """Clip legacy campus geometry to the physical print."""
    for axis, bound, sign in ((0, 0, 1), (0, width, -1), (1, 0, 1), (1, height, -1)):
        if not points:
            break
        result = []
        previous = points[-1]
        for current in points:
            inside = (current[axis] - bound) * sign >= 0
            was_inside = (previous[axis] - bound) * sign >= 0
            if inside != was_inside:
                ratio = (bound - previous[axis]) / (current[axis] - previous[axis])
                result.append(tuple(a + (b-a)*ratio for a, b in zip(previous, current)))
            if inside:
                result.append(current)
            previous = current
        points = tuple(result)
    return points


class Campus:
    def __init__(self):
        with SETTINGS.open("rb") as source:
            config = tomllib.load(source)
        self.dimensions = config["map"]["width_cm"]/100, config["map"]["height_cm"]/100
        self.home = config["home"]
        self.geo = config["geo"]
        self.slots = config.get("photo_slots", [])
        self.original = Image.open(MAP_IMAGE).convert("RGB")
        self.night = ImageOps.colorize(ImageOps.grayscale(self.original),
                                       "#44667e", "#142337", "#2b455b")
        self.faces, self.edges = self._mesh(config["sim_calibration"])

    def _mesh(self, calibration: dict):
        # Unity imports the OBJ with a mirrored x axis and its scene applies a 0.1 scale.
        k = calibration["scale_cm_per_m"] / 100
        a = radians(calibration["rotation_deg"])
        c, s = cos(a), sin(a)
        vertices = []
        seen = set()
        faces = []
        roof_edges = Counter()
        kind = ""
        with MAP_MESH.open(encoding="utf-8") as model:
            for line in model:
                prefix, _, data = line.strip().partition(" ")
                if prefix == "usemtl":
                    kind = data
                elif prefix == "v":
                    x, y, z = map(float, data.split()[:3])
                    mx = x/10 + calibration["origin_x_m"]
                    my = z/10 - calibration["origin_z_m"]
                    vertices.append((k*(c*mx+s*my), k*(c*my-s*mx), k*y/10))
                elif prefix == "f" and kind in ("Roofs", "Buildings"):
                    face = tuple(vertices[int(index.split("/")[0])-1] for index in data.split())
                    key = tuple(sorted(face))
                    if key in seen:
                        continue
                    seen.add(key)
                    clipped = limit_polygon(face, *self.dimensions)
                    if len(clipped) < 3:
                        continue
                    faces.append((kind, clipped))
                    if kind == "Roofs":
                        for first, second in zip(clipped, clipped[1:] + clipped[:1]):
                            edge = tuple(sorted(tuple(round(v, 6) for v in pt) for pt in (first, second)))
                            roof_edges[edge] += 1
        return faces, [edge for edge, count in roof_edges.items() if count == 1]

    def background(self, size: tuple[int, int], plan: bool):
        projection = map_projection(size, self.dimensions, plan)
        image = Image.new("RGB", size, SCENE_BG)
        draw = ImageDraw.Draw(image)
        width, height = size
        for x in range(12, width, 21):
            for y in range(12, height, 21):
                draw.point((x, y), fill="#253446")

        map_width, map_height = self.dimensions
        texture = self.original if plan else self.night
        # Pillow needs the inverse of the floor-to-screen transform for texture sampling.
        x0, y0 = projection.ground(0, 0)
        x1, y1 = projection.ground(1, 0)
        x2, y2 = projection.ground(0, 1)
        tw, th = texture.width / map_width, texture.height / map_height
        affine = ((x1-x0)*tw, (x2-x0)*tw, x0*tw, (y0-y1)*th, (y0-y2)*th, (map_height-y0)*th)
        plate = [projection.screen((x, y, 0))
                 for x, y in ((0, 0), (map_width, 0), (map_width, map_height), (0, map_height))]
        if not plan:
            bottom = [(x, y+12) for x, y in plate]
            draw.polygon(bottom, fill="#101f2e")
            for i in range(4):
                j = (i+1) % 4
                draw.polygon((plate[i], plate[j], bottom[j], bottom[i]), fill="#142739")
                draw.line((bottom[i], bottom[j]), fill="#28495d")
        mask = Image.new("L", size)
        ImageDraw.Draw(mask).polygon(plate, fill=255)
        image.paste(texture.transform(size, Image.Transform.AFFINE, affine, Image.Resampling.BICUBIC), mask=mask)
        if not plan:
            for i in range(1, 10):
                x, y = map_width*i/10, map_height*i/10
                draw.line((projection.screen((x, 0, 0)), projection.screen((x, map_height, 0))), fill="#263c50")
                draw.line((projection.screen((0, y, 0)), projection.screen((map_width, y, 0))), fill="#263c50")
            self._draw_mesh(draw, projection)
        draw.line(plate + plate[:1], fill="#63849b", width=1)
        return image, projection

    def _draw_mesh(self, draw, projection):
        surfaces = []
        for kind, polygon in self.faces:
            points = [projection.coordinates(point) for point in polygon]
            depth = sum(point[2] for point in points)/len(points)
            fill = "#426788"
            if kind == "Buildings":
                a, b, *_ = sorted(polygon, key=lambda p: p[2], reverse=True)
                heading = atan2(b[1]-a[1], b[0]-a[0])
                fill = "#23405a" if abs(cos(heading+0.65)) > 0.6 else "#315570"
            surfaces.append((depth, [(x, y) for x, y, _ in points], fill))
        for _, points, fill in sorted(surfaces, reverse=True):
            draw.polygon(points, fill=fill)
        for first, second in self.edges:
            draw.line((projection.screen(first), projection.screen(second)), fill="#638ca8")


def prism(out, outline, low, high, top, side):
    floor = tuple((x, y, low) for x, y in outline)
    roof = tuple((x, y, high) for x, y in outline)
    out.extend((side, (floor[i-1], floor[i], roof[i], roof[i-1])) for i in range(len(roof)))
    out.append((top, roof))


def ring(out, x, y, outer, inner, low, high):
    for i in range(20):
        a, b = tau*i/20, tau*(i+1)/20

        def point(radius, angle, z):
            return x+radius*cos(angle), y+radius*sin(angle), z

        oa, ob = point(outer, a, high), point(outer, b, high)
        ia, ib = point(inner, a, high), point(inner, b, high)
        out.extend((
            ("#596a79", (oa, ob, ib, ia)),
            ("#263645", (point(outer, a, low), point(outer, b, low), ob, oa)),
            ("#1e2a35", (ia, ib, point(inner, b, low), point(inner, a, low))),
        ))


def aircraft_mesh():
    faces = []
    # Geometry in mm. The guard envelope and top surface match the DJI body dimensions.
    width, length, height = AIRCRAFT_MM
    outline = ((-12, -30), (12, -30), (16, -25), (16, 26), (11, 33),
               (-11, 33), (-16, 26), (-16, -25))
    prism(faces, outline, 0, 30, "#263847", "#17242f")
    prism(faces, tuple((x*0.93, y*0.95) for x, y in outline), 30, height, "#d65042", "#842f2f")
    prism(faces, ((-6, 30), (6, 30), (6, 34), (-6, 34)), 12, 23, "#67829a", "#202e3c")
    for x in (-(width/2-20), width/2-20):
        for y in (-(length/2-20), length/2-20):
            arm = ((-5, y-4), (5, y-4), (x+3, y-7), (x-3, y+6))
            prism(faces, arm, 10, 19, "#384b5c", "#23323e")
            ring(faces, x, y, 20, 17.1, 16, 26)
            blade = ((x-14, y-3), (x-1, y-2), (x+13, y+1), (x+14, y+4),
                     (x+1, y+2), (x-13, y+1))
            prism(faces, blade, 20, 23, "#8798a5", "#353f4b")
            prism(faces, ((x-3, y-3), (x+3, y-3), (x+3, y+3), (x-3, y+3)),
                  10, 25, "#3f5669", "#233442")
    return [(color, tuple((x/1000, y/1000, z/1000) for x, y, z in face)) for color, face in faces]


AIRCRAFT = aircraft_mesh()


def aircraft_polygons(projection, center, yaw=0.0, pitch=0.0, roll=0.0):
    heading, tilt, bank = map(radians, (yaw, pitch, roll))
    ch, sh = cos(heading), sin(heading)
    cp, sp = cos(tilt), sin(tilt)
    cr, sr = cos(bank), sin(bank)
    px, py, pz = center
    result = []
    for color, face in AIRCRAFT:
        points = []
        depth = 0
        for x, y, z in face:
            # Body pitch raises the nose (+y), and positive roll lowers the right wing.
            x, z = cr*x + sr*z, cr*z - sr*x
            y, z = cp*y - sp*z, sp*y + cp*z
            u, v, d = projection.coordinates((px+ch*x+sh*y, py-sh*x+ch*y, pz+z))
            points.extend((u, v))
            depth += d
        result.append((depth/len(face), points, color))
    return sorted(result, reverse=True)
