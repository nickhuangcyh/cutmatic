"""Offscreen 3D: lit, tinted terrain with contour lines, and screen-space route lines.

moderngl renders into a multisampled framebuffer; frames come back as RGB numpy arrays.
Lines are built per frame in screen space (constant pixel width at any distance) and
depth-tested against the terrain, so a route behind a ridge is drawn faint, not on top.
"""

from __future__ import annotations

import math

import moderngl
import numpy as np

VE = 1.4                 # vertical exaggeration: 1 km of relief over 5 km reads better a bit taller
LIFT = 6.0               # m above the ground for route lines (before VE)

# hypsometric tint (metres → colour), sky and fog
TINT = [(150, "#0f2f2a"), (350, "#1b4f3b"), (550, "#2f7045"), (750, "#5c9150"),
        (900, "#93b062"), (1000, "#c3c47c"), (1150, "#e6dcaa")]
SKY_TOP, SKY_HORIZON = "#08121a", "#1a2e36"


def rgb(h: str) -> tuple[float, float, float]:
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


TERRAIN_VS = """
#version 330
uniform mat4 u_mvp;
in vec3 in_pos;      // x, y, z (z already exaggerated)
in vec3 in_nrm;
in float in_h;       // true elevation, m
out vec3 v_pos;
out vec3 v_nrm;
out float v_h;
void main() {
    v_pos = in_pos; v_nrm = in_nrm; v_h = in_h;
    gl_Position = u_mvp * vec4(in_pos, 1.0);
}
"""

TERRAIN_FS = """
#version 330
uniform vec3 u_eye;
uniform vec3 u_sun;
uniform vec3 u_fog;
uniform float u_fog_dist;
uniform vec4 u_extent;     // xmin, xmax, ymin, ymax
uniform float u_edge;      // fade width at the edges, m
uniform float u_stops_h[7];
uniform vec3 u_stops_c[7];
in vec3 v_pos;
in vec3 v_nrm;
in float v_h;
out vec4 f_color;

vec3 tint(float h) {
    vec3 c = u_stops_c[0];
    for (int i = 1; i < 7; i++) {
        float t = clamp((h - u_stops_h[i - 1]) / (u_stops_h[i] - u_stops_h[i - 1]), 0.0, 1.0);
        c = mix(c, u_stops_c[i], smoothstep(0.0, 1.0, t) * step(u_stops_h[i - 1], h));
    }
    return c;
}

float contour(float h, float interval, float px) {
    float v = h / interval;
    float f = abs(fract(v - 0.5) - 0.5) / max(fwidth(v), 1e-4);
    return 1.0 - clamp(f / px, 0.0, 1.0);
}

void main() {
    vec3 n = normalize(v_nrm);
    vec3 base = tint(v_h);
    float slope = 1.0 - n.z;
    base = mix(base, vec3(0.42, 0.40, 0.33), smoothstep(0.35, 0.8, slope) * 0.35);
    float diff = max(dot(n, u_sun), 0.0);
    float sky = 0.5 + 0.5 * n.z;
    vec3 lit = base * (0.42 * sky + 0.85 * diff) + vec3(1.0, 0.92, 0.78) * pow(diff, 8.0) * 0.06;
    lit *= mix(vec3(0.80, 0.88, 1.05), vec3(1.05, 1.0, 0.94), diff);   // cool shade, warm light
    float d = distance(v_pos, u_eye);
    float cfade = 1.0 - smoothstep(u_fog_dist * 0.35, u_fog_dist * 0.9, d);
    lit *= 1.0 - 0.16 * contour(v_h, 20.0, 1.0) * cfade - 0.22 * contour(v_h, 100.0, 1.3) * cfade;
    float fog = 1.0 - exp(-pow(d / u_fog_dist, 2.0));
    float edge = min(min(v_pos.x - u_extent.x, u_extent.y - v_pos.x), min(v_pos.y - u_extent.z, u_extent.w - v_pos.y));
    fog = max(fog, 1.0 - smoothstep(0.0, u_edge, edge));
    f_color = vec4(mix(lit, u_fog, clamp(fog, 0.0, 1.0)), 1.0);
}
"""

SKY_VS = """
#version 330
in vec2 in_xy;
out float v_y;
void main() { v_y = in_xy.y; gl_Position = vec4(in_xy, 0.9999, 1.0); }
"""
SKY_FS = """
#version 330
uniform vec3 u_top;
uniform vec3 u_horizon;
in float v_y;
out vec4 f_color;
void main() { f_color = vec4(mix(u_horizon, u_top, smoothstep(-0.2, 1.0, v_y)), 1.0); }
"""

LINE_VS = """
#version 330
in vec3 in_ndc;
in vec4 in_color;
out vec4 v_color;
void main() { v_color = in_color; gl_Position = vec4(in_ndc, 1.0); }
"""
LINE_FS = """
#version 330
in vec4 v_color;
out vec4 f_color;
void main() { f_color = v_color; }
"""


def perspective(fov_deg: float, aspect: float, near: float, far: float) -> np.ndarray:
    f = 1.0 / math.tan(math.radians(fov_deg) / 2)
    return np.array([[f / aspect, 0, 0, 0], [0, f, 0, 0],
                     [0, 0, (far + near) / (near - far), 2 * far * near / (near - far)], [0, 0, -1, 0]], dtype=np.float64)


def look_at(eye, target, up=(0.0, 0.0, 1.0)) -> np.ndarray:
    eye, target, up = (np.asarray(v, dtype=np.float64) for v in (eye, target, up))
    f = target - eye
    f /= np.linalg.norm(f)
    s = np.cross(f, up)
    s /= np.linalg.norm(s)
    u = np.cross(s, f)
    m = np.identity(4)
    m[0, :3], m[1, :3], m[2, :3] = s, u, -f
    m[:3, 3] = -m[:3, :3] @ eye
    return m


class Camera:
    def __init__(self, eye, target, fov: float, aspect: float, near: float, far: float):
        self.eye = np.asarray(eye, dtype=np.float64)
        self.target = np.asarray(target, dtype=np.float64)
        self.mvp = perspective(fov, aspect, near, far) @ look_at(eye, target)

    def project(self, pts: np.ndarray, w: int, h: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """World points (N,3) → pixel xy (N,2), NDC z (N,), in-front mask (N,)."""
        p = np.c_[pts, np.ones(len(pts))] @ self.mvp.T
        front = p[:, 3] > 1e-6
        wq = np.where(front, p[:, 3], 1e-6)
        ndc = p[:, :3] / wq[:, None]
        px = np.c_[(ndc[:, 0] + 1) * 0.5 * w, (1 - ndc[:, 1]) * 0.5 * h]
        return px, ndc[:, 2], front


class Renderer:
    def __init__(self, terrain, width: int, height: int, samples: int = 8):
        self.w, self.h = width, height
        self.ctx = moderngl.create_standalone_context(require=330)
        ctx = self.ctx
        samples = max(1, min(samples, ctx.max_samples))
        self.msaa = ctx.framebuffer(color_attachments=[ctx.renderbuffer((width, height), samples=samples)],
                                    depth_attachment=ctx.depth_renderbuffer((width, height), samples=samples))
        self.out = ctx.simple_framebuffer((width, height))
        self.terrain = terrain
        self._build_terrain(terrain)
        self.sky = ctx.program(vertex_shader=SKY_VS, fragment_shader=SKY_FS)
        self.sky["u_top"].value, self.sky["u_horizon"].value = rgb(SKY_TOP), rgb(SKY_HORIZON)
        quad = np.array([-1, -1, 1, -1, -1, 1, 1, 1], dtype="f4")
        self.sky_vao = ctx.vertex_array(self.sky, [(ctx.buffer(quad.tobytes()), "2f", "in_xy")])
        self.line = ctx.program(vertex_shader=LINE_VS, fragment_shader=LINE_FS)

    # ------------------------------------------------------------------ terrain
    def _build_terrain(self, t):
        rows, cols = t.h.shape
        xs = t.x0 + np.arange(cols) * t.dx
        ys = t.y0 - np.arange(rows) * t.dy
        X, Y = np.meshgrid(xs, ys)
        Z = t.h * VE
        gy, gx = np.gradient(Z, -t.dy, t.dx)     # rows go south: dy is negative northwards
        n = np.dstack([-gx, -gy, np.ones_like(Z)])
        n /= np.linalg.norm(n, axis=2, keepdims=True)
        verts = np.dstack([X, Y, Z, n, t.h]).reshape(-1, 7).astype("f4")
        r, c = np.meshgrid(np.arange(rows - 1), np.arange(cols - 1), indexing="ij")
        i0 = (r * cols + c).ravel()
        idx = np.stack([i0, i0 + cols, i0 + 1, i0 + 1, i0 + cols, i0 + cols + 1], axis=1).astype("i4").ravel()
        self.prog = self.ctx.program(vertex_shader=TERRAIN_VS, fragment_shader=TERRAIN_FS)
        self.prog["u_stops_h"].value = [float(hh) for hh, _ in TINT]
        self.prog["u_stops_c"].value = [rgb(cc) for _, cc in TINT]
        self.prog["u_fog"].value = rgb(SKY_HORIZON)
        self.prog["u_extent"].value = t.extent()
        self.prog["u_edge"].value = 900.0
        vbo = self.ctx.buffer(verts.tobytes())
        ibo = self.ctx.buffer(idx.tobytes())
        self.vao = self.ctx.vertex_array(self.prog, [(vbo, "3f 3f 1f", "in_pos", "in_nrm", "in_h")], ibo)

    def ground(self, xy: np.ndarray, lift: float = LIFT) -> np.ndarray:
        """Local xy (N,2) → world points on the (exaggerated) terrain, lifted a little."""
        z = (self.terrain.sample(xy[:, 0], xy[:, 1]) + lift) * VE
        return np.c_[xy, z]

    # ------------------------------------------------------------------ lines
    def strip(self, cam: Camera, pts: np.ndarray, width_px: float, colors: np.ndarray, bias: float = 2e-4):
        """Triangles for a screen-space polyline of constant pixel width. colors: (N,4)."""
        px, z, front = cam.project(pts, self.w, self.h)
        keep = front
        if keep.sum() < 2:
            return None
        px, z, colors = px[keep], z[keep], colors[keep]
        d = np.gradient(px, axis=0)
        ln = np.linalg.norm(d, axis=1, keepdims=True)
        d = d / np.maximum(ln, 1e-6)
        nrm = np.c_[-d[:, 1], d[:, 0]] * (width_px / 2)
        a, b = px + nrm, px - nrm
        quad = np.empty((len(px) * 2, 2))
        quad[0::2], quad[1::2] = a, b
        zz = np.repeat(z - bias, 2)
        ndc = np.c_[quad[:, 0] / self.w * 2 - 1, 1 - quad[:, 1] / self.h * 2, zz]
        col = np.repeat(colors, 2, axis=0)
        n = len(px)
        tri = []
        for i in range(n - 1):
            j = 2 * i
            tri += [j, j + 1, j + 2, j + 2, j + 1, j + 3]
        verts = np.c_[ndc, col].astype("f4")[np.array(tri)]
        return verts

    def disc(self, cam: Camera, pt: np.ndarray, radius_px: float, color, segments: int = 40, bias: float = 4e-4):
        px, z, front = cam.project(pt[None, :], self.w, self.h)
        if not front[0]:
            return None
        c = px[0]
        ang = np.linspace(0, 2 * np.pi, segments + 1)
        ring = c + radius_px * np.c_[np.cos(ang), np.sin(ang)]
        verts = []
        for k in range(segments):
            for q in (c, ring[k], ring[k + 1]):
                verts.append([q[0] / self.w * 2 - 1, 1 - q[1] / self.h * 2, z[0] - bias, *color])
        return np.asarray(verts, dtype="f4")

    def _draw(self, verts, additive=False, hidden=False):
        if verts is None or not len(verts):
            return
        ctx = self.ctx
        ctx.enable(moderngl.BLEND | moderngl.DEPTH_TEST)
        ctx.depth_func = ">" if hidden else "<="
        ctx.blend_func = (moderngl.SRC_ALPHA, moderngl.ONE) if additive else (moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA)
        buf = ctx.buffer(verts.tobytes())
        vao = ctx.vertex_array(self.line, [(buf, "3f 4f", "in_ndc", "in_color")])
        vao.render(moderngl.TRIANGLES)
        vao.release()
        buf.release()

    # ------------------------------------------------------------------ frame
    def frame(self, cam: Camera, sun: np.ndarray, fog_dist: float, layers: list[dict]) -> np.ndarray:
        """Render terrain + line layers; return an (h, w, 3) uint8 frame.

        layers: dicts with 'verts' (from strip/disc), and optional 'additive', 'hidden'
        (drawn only where the terrain hides it) and 'both' (draw visible + hidden)."""
        ctx = self.ctx
        self.msaa.use()
        self.msaa.depth_mask = True
        ctx.clear(*rgb(SKY_HORIZON), 1.0)
        ctx.disable(moderngl.BLEND)
        ctx.enable(moderngl.DEPTH_TEST)
        ctx.depth_func = "<="
        self.sky_vao.render(moderngl.TRIANGLE_STRIP)
        self.prog["u_mvp"].write(cam.mvp.T.astype("f4").tobytes())
        self.prog["u_eye"].value = tuple(cam.eye)
        self.prog["u_sun"].value = tuple(sun)
        self.prog["u_fog_dist"].value = fog_dist
        self.vao.render(moderngl.TRIANGLES)
        self.msaa.depth_mask = False
        for layer in layers:
            self._draw(layer.get("verts"), layer.get("additive", False), layer.get("hidden", False))
        self.msaa.depth_mask = True
        ctx.copy_framebuffer(self.out, self.msaa)
        data = self.out.read(components=3, alignment=1)
        return np.frombuffer(data, dtype=np.uint8).reshape(self.h, self.w, 3)[::-1]
