"""Elevation grid for the route's area, from open "terrarium" elevation tiles.

Default source: the public AWS Terrain Tiles (no account; ~30 m data in Taiwan). Set
ROUTE_DEM_URL to another `{z}/{x}/{y}` terrarium template to use a different server.
Tiles are cached in `.edit/cache/terrain/` and reused offline.
"""

from __future__ import annotations

import io
import math
import os
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image

DEFAULT_URL = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png"
TILE = 256


def tile_xy(lat: float, lon: float, z: int) -> tuple[float, float]:
    """Fractional tile coordinates (Web Mercator)."""
    n = 2 ** z
    x = (lon + 180.0) / 360.0 * n
    lr = math.radians(lat)
    y = (1.0 - math.asinh(math.tan(lr)) / math.pi) / 2.0 * n
    return x, y


def tile_latlon(x: float, y: float, z: int) -> tuple[float, float]:
    n = 2 ** z
    lon = x / n * 360.0 - 180.0
    lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / n))))
    return lat, lon


def decode(img: Image.Image) -> np.ndarray:
    a = np.asarray(img.convert("RGB"), dtype=np.float32)
    return a[..., 0] * 256.0 + a[..., 1] + a[..., 2] / 256.0 - 32768.0


def fetch(z: int, x: int, y: int, cache: Path, url: str | None = None) -> np.ndarray:
    p = cache / str(z) / str(x) / f"{y}.png"
    if not p.exists():
        src = (url or os.environ.get("ROUTE_DEM_URL") or DEFAULT_URL).format(z=z, x=x, y=y)
        req = urllib.request.Request(src, headers={"User-Agent": "vlog-skills-route-map/1"})
        with urllib.request.urlopen(req, timeout=30) as r:
            data = r.read()
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
    return decode(Image.open(io.BytesIO(p.read_bytes())))


class Terrain:
    """Heights on a regular grid in local metres (x east, y north)."""

    def __init__(self, heights: np.ndarray, x0: float, y0: float, dx: float, dy: float):
        self.h = heights          # [row (north→south), col (west→east)]
        self.x0, self.y0 = x0, y0  # local metres of the top-left sample (west, north)
        self.dx, self.dy = dx, dy  # metres per sample

    @property
    def shape(self):
        return self.h.shape

    def extent(self) -> tuple[float, float, float, float]:
        rows, cols = self.h.shape
        return self.x0, self.x0 + (cols - 1) * self.dx, self.y0 - (rows - 1) * self.dy, self.y0

    def sample(self, x, y):
        """Bilinear height at local metres (scalars or arrays)."""
        x, y = np.asarray(x, dtype=np.float64), np.asarray(y, dtype=np.float64)
        rows, cols = self.h.shape
        c = np.clip((x - self.x0) / self.dx, 0, cols - 1.001)
        r = np.clip((self.y0 - y) / self.dy, 0, rows - 1.001)
        c0, r0 = np.floor(c).astype(int), np.floor(r).astype(int)
        fc, fr = c - c0, r - r0
        h = self.h
        top = h[r0, c0] * (1 - fc) + h[r0, c0 + 1] * fc
        bot = h[r0 + 1, c0] * (1 - fc) + h[r0 + 1, c0 + 1] * fc
        return top * (1 - fr) + bot * fr


def load(frame, bbox_m: tuple[float, float, float, float], cache: Path, z: int = 14,
         spacing: float = 10.0, url: str | None = None) -> Terrain:
    """Terrain covering bbox (xmin, xmax, ymin, ymax in local metres), resampled to a
    regular `spacing`-metre grid."""
    xmin, xmax, ymin, ymax = bbox_m
    lat_n, lon_w = frame.latlon(xmin, ymax)
    lat_s, lon_e = frame.latlon(xmax, ymin)
    tx0, ty0 = tile_xy(lat_n, lon_w, z)
    tx1, ty1 = tile_xy(lat_s, lon_e, z)
    xs, ys = range(int(tx0), int(tx1) + 1), range(int(ty0), int(ty1) + 1)
    mosaic = np.zeros((len(ys) * TILE, len(xs) * TILE), dtype=np.float32)
    for j, ty in enumerate(ys):
        for i, tx in enumerate(xs):
            mosaic[j * TILE:(j + 1) * TILE, i * TILE:(i + 1) * TILE] = fetch(z, tx, ty, cache, url)
    # regular metre grid -> lat/lon -> mosaic pixel, bilinear
    cols = int((xmax - xmin) / spacing) + 1
    rows = int((ymax - ymin) / spacing) + 1
    gx = xmin + np.arange(cols) * spacing
    gy = ymax - np.arange(rows) * spacing
    lat = frame.lat0 + gy / frame.ky
    lon = frame.lon0 + gx / frame.kx
    n = 2 ** z
    px = ((lon + 180.0) / 360.0 * n - xs[0]) * TILE - 0.5
    lr = np.radians(lat)
    py = ((1.0 - np.arcsinh(np.tan(lr)) / math.pi) / 2.0 * n - ys[0]) * TILE - 0.5
    PX, PY = np.meshgrid(px, py)
    PX = np.clip(PX, 0, mosaic.shape[1] - 1.001)
    PY = np.clip(PY, 0, mosaic.shape[0] - 1.001)
    c0, r0 = np.floor(PX).astype(int), np.floor(PY).astype(int)
    fc, fr = PX - c0, PY - r0
    m = mosaic
    h = (m[r0, c0] * (1 - fc) + m[r0, c0 + 1] * fc) * (1 - fr) + (m[r0 + 1, c0] * (1 - fc) + m[r0 + 1, c0 + 1] * fc) * fr
    return Terrain(h.astype(np.float32), xmin, ymax, spacing, spacing)
