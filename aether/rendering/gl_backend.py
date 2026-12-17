"""OpenGL renderer backend (moderngl).

Batches every sprite and polyline into two dynamic vertex buffers
(additive / normal blend) and draws them in a single call per blend
mode.  Sprites are sampled from one atlas texture.  Only used when
moderngl is installed and a GL context can be created; otherwise the
raster backend takes over automatically.
"""

from __future__ import annotations

import math

import numpy as np

from .renderer import (
    ATLAS_COLS,
    ATLAS_ROWS,
    SLOT,
    SID_SOLID,
    build_atlas,
)


def gl_available() -> bool:
    try:
        import moderngl  # noqa: F401
    except Exception:
        return False
    try:
        with moderngl.create_standalone_context(require=330):
            return True
    except Exception:
        return False


_VERT = """
#version 330
in vec2 a_pos;
in vec2 a_uv;
in vec4 a_col;
uniform vec2 u_scale;
uniform vec2 u_off;
out vec2 v_uv;
out vec4 v_col;
void main() {
    gl_Position = vec4(a_pos * u_scale + u_off, 0.0, 1.0);
    v_uv = a_uv;
    v_col = a_col;
}
"""

_FRAG = """
#version 330
uniform sampler2D u_tex;
in vec2 v_uv;
in vec4 v_col;
out vec4 frag;
void main() {
    vec4 t = texture(u_tex, v_uv);
    frag = vec4(t.rgb * v_col.rgb, t.a * v_col.a);
}
"""


class GLBackend:
    def __init__(self, width: int, height: int, ctx, fbo=None):
        self.w = width
        self.h = height
        self.ctx = ctx
        self.fbo = ctx.screen if ctx.screen is not None else fbo
        self.cam_scale = 1.0
        self.cam_cx = width / 2
        self.cam_cy = height / 2

        self.prog = ctx.program(vertex_shader=_VERT, fragment_shader=_FRAG)
        atlas = build_atlas()
        self.texture = ctx.texture(
            (ATLAS_COLS * SLOT, ATLAS_ROWS * SLOT), 4, atlas.tobytes(), dtype="f1"
        )
        self.texture.filter = (ctx.LINEAR, ctx.LINEAR)
        self.texture.use(0)
        self.prog["u_tex"] = 0

        self.uv_cache = {}
        for sid in range(5):
            col = sid % ATLAS_COLS
            row = sid // ATLAS_COLS
            self.uv_cache[sid] = (
                col / ATLAS_COLS,
                row / ATLAS_ROWS,
                (col + 1) / ATLAS_COLS,
                (row + 1) / ATLAS_ROWS,
            )

        self.vbo_add = ctx.buffer(reserve=2_000_000)
        self.vbo_norm = ctx.buffer(reserve=2_000_000)
        self.vao_add = ctx.vertex_array(
            self.prog,
            [(self.vbo_add, "2f 2f 4f", "a_pos", "a_uv", "a_col")],
        )
        self.vao_norm = ctx.vertex_array(
            self.prog,
            [(self.vbo_norm, "2f 2f 4f", "a_pos", "a_uv", "a_col")],
        )
        self._verts_add = []
        self._verts_norm = []
        self._img_tex = None
        self._u_scale = (0.0, 0.0)
        self._u_off = (0.0, 0.0)

    # ------------------------------------------------------------------ API
    def set_camera(self, scale: float = 1.0, cx: float | None = None, cy: float | None = None) -> None:
        self.cam_scale = scale
        self.cam_cx = self.w / 2 if cx is None else cx
        self.cam_cy = self.h / 2 if cy is None else cy

    def begin_frame(self) -> None:
        if self.fbo is not None:
            self.fbo.use()
            self.ctx.clear(0.008, 0.01, 0.03, 1.0)
        s = self.cam_scale
        u_scale = (2.0 * s / self.w, 2.0 * s / self.h)
        u_off = (2.0 * self.cam_cx / self.w * (1.0 - s) - 1.0,
                 2.0 * self.cam_cy / self.h * (1.0 - s) - 1.0)
        self._u_scale = u_scale
        self._u_off = u_off
        self._verts_add = []
        self._verts_norm = []

    def end_frame(self):
        if self.fbo is not None:
            self.fbo.use()
        if self._verts_add:
            self._draw(self.vao_add, self.vbo_add, self._verts_add, additive=True)
        if self._verts_norm:
            self._draw(self.vao_norm, self.vbo_norm, self._verts_norm, additive=False)
        self._verts_add = []
        self._verts_norm = []
        return None

    def _draw(self, vao, vbo, verts, additive: bool):
        data = np.asarray(verts, dtype=np.float32)
        vbo.write(data.tobytes())
        self.prog["u_scale"].value = self._u_scale
        self.prog["u_off"].value = self._u_off
        ctx = self.ctx
        if additive:
            ctx.blend_func = (ctx.SRC_ALPHA, ctx.ONE)
        else:
            ctx.blend_func = (ctx.SRC_ALPHA, ctx.ONE_MINUS_SRC_ALPHA)
        ctx.enable(ctx.BLEND)
        vao.render(ctx.TRIANGLES, vertices=len(verts))

    def _emit(self, uv, x, y, size, color, alpha, rotation, additive, size_y=None):
        if alpha <= 0.0 or size <= 0.0:
            return
        r, g, b = color
        u0, v0, u1, v1 = uv
        a = max(0.0, min(1.0, alpha))
        hx = size * 0.5
        hy = (size_y if size_y is not None else size) * 0.5
        if rotation:
            c = math.cos(rotation) * hx
            s = math.sin(rotation) * hy
            corners = [(c - s, s + c), (c + s, s - c), (-c - s, -s + c), (-c + s, -s - c)]
        else:
            corners = [(-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)]
        out = self._verts_add if additive else self._verts_norm
        out.extend(
            [
                x + corners[0][0], y + corners[0][1], u0, v0, r, g, b, a,
                x + corners[1][0], y + corners[1][1], u1, v0, r, g, b, a,
                x + corners[2][0], y + corners[2][1], u1, v1, r, g, b, a,
                x + corners[0][0], y + corners[0][1], u0, v0, r, g, b, a,
                x + corners[2][0], y + corners[2][1], u1, v1, r, g, b, a,
                x + corners[3][0], y + corners[3][1], u0, v1, r, g, b, a,
            ]
        )

    def draw_sprite(self, sid, x, y, size, color=(1.0, 1.0, 1.0), alpha=1.0, rotation=0.0, additive=True):
        self._emit(self.uv_cache[sid], x, y, size, color, alpha, rotation, additive)

    def polyline(self, pts, width, color=(1.0, 1.0, 1.0), alpha=1.0, additive=True, glow=1.0):
        if len(pts) < 2:
            return
        if glow > 1.0:
            self._polyline_raw(pts, width * glow, color, alpha * 0.30, additive)
        self._polyline_raw(pts, max(width, 1.0), color, alpha, additive)

    def polylines(self, segments, width, color=(1.0, 1.0, 1.0), alpha=1.0, additive=True, glow=1.0):
        if not segments:
            return
        if glow > 1.0:
            for pts in segments:
                self._polyline_raw(pts, width * glow, color, alpha * 0.30, additive)
        for pts in segments:
            self._polyline_raw(pts, max(width, 1.0), color, alpha, additive)

    def _polyline_raw(self, pts, width, color, alpha, additive):
        half = width * 0.5
        uv = self.uv_cache[SID_SOLID]
        out = self._verts_add if additive else self._verts_norm
        r, g, b = color
        a = max(0.0, min(1.0, alpha))
        for i in range(len(pts) - 1):
            x0, y0 = pts[i]
            x1, y1 = pts[i + 1]
            dx, dy = x1 - x0, y1 - y0
            d = math.hypot(dx, dy)
            if d < 1e-6:
                continue
            nx, ny = -dy / d * half, dx / d * half
            out.extend(
                [
                    x0 + nx, y0 + ny, uv[0], uv[1], r, g, b, a,
                    x1 + nx, y1 + ny, uv[2], uv[1], r, g, b, a,
                    x1 - nx, y1 - ny, uv[2], uv[3], r, g, b, a,
                    x0 + nx, y0 + ny, uv[0], uv[1], r, g, b, a,
                    x1 - nx, y1 - ny, uv[2], uv[3], r, g, b, a,
                    x0 - nx, y0 - ny, uv[0], uv[3], r, g, b, a,
                ]
            )
        if width > 0:
            self._emit(uv, pts[0][0], pts[0][1], width, color, alpha, 0.0, additive)
            self._emit(uv, pts[-1][0], pts[-1][1], width, color, alpha, 0.0, additive)

    def rect(self, x, y, w, h, color=(1.0, 1.0, 1.0), alpha=1.0, additive=True, radius=0.0):
        uv = self.uv_cache[SID_SOLID]
        out = self._verts_add if additive else self._verts_norm
        r, g, b = color
        a = max(0.0, min(1.0, alpha))
        out.extend(
            [
                x, y, uv[0], uv[1], r, g, b, a,
                x + w, y, uv[2], uv[1], r, g, b, a,
                x + w, y + h, uv[2], uv[3], r, g, b, a,
                x, y, uv[0], uv[1], r, g, b, a,
                x + w, y + h, uv[2], uv[3], r, g, b, a,
                x, y + h, uv[0], uv[3], r, g, b, a,
            ]
        )

    def circle(self, x, y, radius, color=(1.0, 1.0, 1.0), alpha=1.0, additive=True):
        self.draw_sprite(1, x, y, radius * 2.2, color, alpha, additive=additive)

    def ring(self, x, y, radius, color=(1.0, 1.0, 1.0), alpha=1.0, additive=True, width=None):
        self.draw_sprite(4, x, y, radius * 2.3, color, alpha, additive=additive)

    def image(self, arr, x, y, w, h):
        if arr is None:
            return
        if self._img_tex is None:
            self._img_tex = self.ctx.texture((arr.shape[1], arr.shape[0]), 3, None, dtype="f1")
            self._img_tex.filter = (self.ctx.LINEAR, self.ctx.LINEAR)
        self._img_tex.write(arr.tobytes())
        self._img_tex.use(1)
        self.prog["u_tex"] = 1
        self._emit((0.0, 0.0, 1.0, 1.0), x + w / 2, y + h / 2, w,
                   (1.0, 1.0, 1.0), 1.0, 0.0, additive=False, size_y=h)
        self.prog["u_tex"] = 0
        self.texture.use(0)

    def shutdown(self) -> None:
        try:
            self.vao_add.release()
            self.vao_norm.release()
            self.vbo_add.release()
            self.vbo_norm.release()
            self.texture.release()
            self.prog.release()
        except Exception:
            pass
