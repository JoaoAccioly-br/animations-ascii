#!/usr/bin/env python3
"""
Dozen Tulips — Interactive 3D Terminal ASCII Animation (Pure Python, zero dependencies)
Works on Linux, macOS, and Windows (PowerShell / CMD / Windows Terminal).

Usage:
    python3 tulip_bouquet.py
    python3 tulip_bouquet.py --theme lavender --hearts
    python3 tulip_bouquet.py --msg "P A R A   V O C E|C O M   C A R I N H O" --hearts
    python3 tulip_bouquet.py --no-hud

Interactive Controls:
    Space       Trigger a wind gust & petal shower
    c           Cycle tulip color theme (smooth crossfade)
    Left / Right (or a / d)  Rotate bouquet in 3D
    o           Recenter camera / toggle auto-orbit
    h           Toggle HUD (clean gift mode)
    r           Replay bloom & ribbon-tying animation
    q / Esc     Quit
"""

from __future__ import annotations

import argparse
import math
import os
import random
import shutil
import sys
import time

# ---------------------------------------------------------------------------
# Easy customization
# ---------------------------------------------------------------------------
DEFAULT_MESSAGE = "F O R   Y O U"
DEFAULT_FPS = 60
DEFAULT_THEME = "pink"

# Fuller typographic ASCII ramps so petals look lush, velvety, and luminous
PETAL_RAMP = ".,:;~=+*cvoanruxe#MW@"
LEAF_RAMP = ".,:;~=+*lvtnw#M@"
RIBBON_RAMP = ".,:;~=+*ox#W@"

TAU = math.tau


def clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return lo if v < lo else (hi if v > hi else v)


def smoothstep(t: float) -> float:
    t = clamp(t)
    return t * t * (3.0 - 2.0 * t)


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def lerp_rgb(c1: tuple[int, int, int], c2: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    t = clamp(t)
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


def scale_rgb(c: tuple[int, int, int], f: float) -> tuple[int, int, int]:
    f = max(0.0, f)
    return (
        min(255, int(c[0] * f)),
        min(255, int(c[1] * f)),
        min(255, int(c[2] * f)),
    )


# ---------------------------------------------------------------------------
# Cross-platform Console Setup (Windows PowerShell / CMD VT100 + UTF-8)
# ---------------------------------------------------------------------------
class ConsoleEnvironment:
    """
    Enables ANSI TrueColor (Virtual Terminal Processing) and UTF-8 output
    on Windows PowerShell / CMD without external dependencies, and restores
    the previous console state cleanly on exit.
    """

    def __init__(self) -> None:
        self._win_handle = None
        self._orig_mode: int | None = None
        self._orig_cp: int | None = None

    def __enter__(self) -> ConsoleEnvironment:
        if hasattr(sys.stdout, "reconfigure"):
            try:
                sys.stdout.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass

        if os.name == "nt":
            try:
                import ctypes

                kernel32 = ctypes.windll.kernel32
                STD_OUTPUT_HANDLE = -11
                ENABLE_VIRTUAL_TERMINAL_PROCESSING = 0x0004

                handle = kernel32.GetStdHandle(STD_OUTPUT_HANDLE)
                mode = ctypes.c_uint32()
                if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
                    self._win_handle = handle
                    self._orig_mode = mode.value
                    kernel32.SetConsoleMode(handle, mode.value | ENABLE_VIRTUAL_TERMINAL_PROCESSING)

                self._orig_cp = kernel32.GetConsoleOutputCP()
                if self._orig_cp != 65001:
                    kernel32.SetConsoleOutputCP(65001)
            except Exception:
                pass
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        if os.name == "nt":
            try:
                import ctypes

                kernel32 = ctypes.windll.kernel32
                if self._win_handle is not None and self._orig_mode is not None:
                    kernel32.SetConsoleMode(self._win_handle, self._orig_mode)
                if self._orig_cp is not None and self._orig_cp != 65001:
                    kernel32.SetConsoleOutputCP(self._orig_cp)
            except Exception:
                pass


# ---------------------------------------------------------------------------
# Cross-platform Non-Blocking Keyboard Input (Unix termios + Windows msvcrt)
# ---------------------------------------------------------------------------
class KeyReader:
    """
    Zero-dependency non-blocking keyboard reader for interactive controls.
    Automatically disables itself if stdin is not a TTY (e.g. pipes/tests).
    """

    def __init__(self) -> None:
        self.enabled = False
        self._fd: int | None = None
        self._orig_termios = None

    def __enter__(self) -> KeyReader:
        try:
            if not sys.stdin or not sys.stdin.isatty():
                return self
        except Exception:
            return self

        if os.name == "nt":
            self.enabled = True
            return self

        try:
            import termios
            import tty

            fd = sys.stdin.fileno()
            self._orig_termios = termios.tcgetattr(fd)
            tty.setcbreak(fd)
            self._fd = fd
            self.enabled = True
        except Exception:
            self.enabled = False
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        if os.name != "nt" and self._fd is not None and self._orig_termios is not None:
            try:
                import termios

                termios.tcsetattr(self._fd, termios.TCSADRAIN, self._orig_termios)
            except Exception:
                pass

    def poll_keys(self) -> list[str]:
        """Return a list of normalized key events waiting in stdin."""
        if not self.enabled:
            return []

        keys: list[str] = []
        if os.name == "nt":
            try:
                import msvcrt

                while msvcrt.kbhit():
                    ch = msvcrt.getwch()
                    if ch in ("\x00", "\xe0"):
                        code = msvcrt.getwch() if msvcrt.kbhit() else ""
                        if code == "K":
                            keys.append("left")
                        elif code == "M":
                            keys.append("right")
                        elif code == "H":
                            keys.append("up")
                        elif code == "P":
                            keys.append("down")
                    elif ch == "\x1b":
                        keys.append("esc")
                    elif ch == " ":
                        keys.append("space")
                    elif ch == "\x03":
                        raise KeyboardInterrupt
                    else:
                        keys.append(ch.lower())
            except KeyboardInterrupt:
                raise
            except Exception:
                pass
            return keys

        # Unix (Linux / macOS)
        try:
            import select

            assert self._fd is not None
            raw = bytearray()
            while True:
                ready, _, _ = select.select([self._fd], [], [], 0.0)
                if not ready:
                    break
                chunk = os.read(self._fd, 32)
                if not chunk:
                    break
                raw.extend(chunk)
                if len(chunk) < 32:
                    break

            i = 0
            n = len(raw)
            while i < n:
                b = raw[i]
                if b == 0x1B:
                    if i + 2 < n and raw[i + 1] in (ord("["), ord("O")):
                        code = raw[i + 2]
                        if code == ord("D"):
                            keys.append("left")
                        elif code == ord("C"):
                            keys.append("right")
                        elif code == ord("A"):
                            keys.append("up")
                        elif code == ord("B"):
                            keys.append("down")
                        i += 3
                        continue
                    keys.append("esc")
                    i += 1
                elif b == 0x20:
                    keys.append("space")
                    i += 1
                else:
                    ch = chr(b).lower()
                    keys.append(ch)
                    i += 1
        except Exception:
            pass
        return keys


# ---------------------------------------------------------------------------
# Organic Breeze & Wind Gusts (Periodic + Interactive Spacebar Gusts)
# ---------------------------------------------------------------------------
GUST_START = 4.6
GUST_PERIOD = 8.8
GUST_DURATION = 3.2
MANUAL_GUST_DURATION = 2.9


def gust_state(t: float) -> tuple[int, float, float, float]:
    """
    Return (cycle_idx, local_t, gust_strength [0..1], gust_dir [-1..1]).
    Deterministic so --snapshot reproduces gusts identically.
    """
    if t < GUST_START:
        return (-1, 0.0, 0.0, 1.0)
    elapsed = t - GUST_START
    cycle_idx = int(elapsed // GUST_PERIOD)
    local_t = elapsed - cycle_idx * GUST_PERIOD
    gust_dir = 1.0 if (cycle_idx % 3 != 1) else -0.82
    if local_t >= GUST_DURATION:
        return (cycle_idx, local_t, 0.0, gust_dir)

    rise = smoothstep(local_t / 0.95)
    decay = 1.0 - smoothstep((local_t - 0.95) / (GUST_DURATION - 0.95))
    flutter = 0.86 + 0.14 * math.sin(local_t * 6.5)
    strength = rise * decay * flutter
    return (cycle_idx, local_t, strength, gust_dir)


def wind_at(
    t: float,
    manual_gusts: list[tuple[float, float]] | None = None,
) -> tuple[float, float, float]:
    """Return (global_sway, gust_strength, gust_dir)."""
    ambient = 0.022 * math.sin(t * 1.02) + 0.008 * math.sin(t * 1.71 + 0.9)
    _, _, g_strength, g_dir = gust_state(t)
    gust_push = g_dir * g_strength * (0.072 + 0.014 * math.sin(t * 5.2))

    # Merge any user-triggered gusts (Spacebar)
    if manual_gusts:
        for gs_t, m_dir in manual_gusts:
            lt = t - gs_t
            if 0.0 <= lt < MANUAL_GUST_DURATION:
                rise = smoothstep(lt / 0.42)
                decay = 1.0 - smoothstep((lt - 0.42) / (MANUAL_GUST_DURATION - 0.42))
                flutter = 0.88 + 0.12 * math.sin(lt * 7.4)
                m_strength = rise * decay * flutter * 1.12
                gust_push += m_dir * m_strength * (0.095 + 0.016 * math.sin(t * 6.0))
                if m_strength > g_strength:
                    g_strength = min(1.25, m_strength)
                    g_dir = m_dir

    return (ambient + gust_push, g_strength, g_dir)


# ---------------------------------------------------------------------------
# Color Themes: 5 Tulip Sub-Palettes per Theme (deep_seam, lush_mid, highlight)
# ---------------------------------------------------------------------------
PaletteTriplet = tuple[tuple[int, int, int], tuple[int, int, int], tuple[int, int, int]]

THEME_ORDER = ["pink", "red", "lavender", "yellow", "sunset", "ivory"]

TULIP_THEMES: dict[str, list[PaletteTriplet]] = {
    "pink": [
        ((102, 14, 52), (244, 80, 142), (255, 214, 232)),
        ((132, 34, 74), (255, 148, 196), (255, 238, 248)),
        ((86, 10, 48), (218, 46, 120), (255, 178, 214)),
        ((118, 22, 54), (250, 100, 146), (255, 212, 226)),
        ((142, 48, 88), (255, 170, 208), (255, 244, 250)),
    ],
    "red": [
        ((88, 8, 20), (218, 28, 52), (255, 158, 172)),
        ((108, 16, 28), (242, 56, 74), (255, 196, 204)),
        ((72, 6, 22), (186, 18, 46), (252, 134, 158)),
        ((116, 18, 20), (236, 62, 54), (255, 190, 182)),
        ((126, 24, 42), (248, 86, 106), (255, 218, 224)),
    ],
    "lavender": [
        ((62, 24, 96), (176, 108, 236), (238, 216, 255)),
        ((84, 44, 118), (206, 154, 250), (248, 236, 255)),
        ((48, 18, 84), (144, 76, 212), (222, 190, 252)),
        ((86, 30, 104), (198, 116, 228), (246, 214, 252)),
        ((96, 56, 128), (216, 172, 252), (252, 244, 255)),
    ],
    "yellow": [
        ((118, 74, 10), (246, 196, 46), (255, 246, 184)),
        ((134, 92, 20), (255, 220, 88), (255, 252, 216)),
        ((110, 56, 8), (236, 164, 30), (255, 232, 156)),
        ((126, 84, 16), (252, 206, 64), (255, 248, 198)),
        ((140, 106, 36), (255, 232, 126), (255, 254, 234)),
    ],
    "sunset": [
        ((114, 22, 46), (246, 94, 96), (255, 214, 186)),
        ((128, 44, 24), (255, 144, 78), (255, 232, 184)),
        ((98, 16, 54), (226, 64, 108), (255, 192, 196)),
        ((136, 66, 18), (255, 178, 72), (255, 242, 198)),
        ((132, 48, 56), (255, 134, 124), (255, 230, 216)),
    ],
    "ivory": [
        ((106, 94, 88), (228, 218, 206), (255, 252, 246)),
        ((118, 102, 98), (242, 232, 224), (255, 254, 252)),
        ((96, 86, 82), (212, 198, 186), (250, 244, 236)),
        ((116, 96, 96), (238, 222, 218), (255, 250, 248)),
        ((122, 110, 102), (248, 242, 234), (255, 255, 254)),
    ],
}

TULIP_PALETTES = TULIP_THEMES[DEFAULT_THEME]

# Key light from top-left-front
_LX, _LY, _LZ = -0.32, 0.64, 0.70
_LLEN = math.sqrt(_LX * _LX + _LY * _LY + _LZ * _LZ)
LIGHT = (_LX / _LLEN, _LY / _LLEN, _LZ / _LLEN)


# ---------------------------------------------------------------------------
# Bouquet Layout: A Dozen (12) Sculpted Tulips
# ---------------------------------------------------------------------------
class TulipSpec:
    __slots__ = (
        "x", "y", "z",
        "rx", "ry", "rz",
        "size", "palette", "open_start", "open_dur", "sway_phase",
        "stem_ctrl_x", "stem_ctrl_z", "stem_bot_x", "stem_bot_z",
    )

    def __init__(
        self,
        x: float,
        y: float,
        z: float,
        rx: float,
        ry: float,
        rz: float,
        size: float,
        palette: int,
        open_start: float,
        open_dur: float,
        sway_phase: float,
    ) -> None:
        self.x = x
        self.y = y
        self.z = z
        self.rx = rx
        self.ry = ry
        self.rz = rz
        self.size = size
        self.palette = palette
        self.open_start = open_start
        self.open_dur = open_dur
        self.sway_phase = sway_phase
        self.stem_ctrl_x = x * 0.44
        self.stem_ctrl_z = z * 0.34
        self.stem_bot_x = -x * 0.13
        self.stem_bot_z = -z * 0.08


def build_tulip_specs() -> list[TulipSpec]:
    """
    A dozen (12) iconic tulips arranged in 3 airy depth tiers so every
    tulip goblet silhouette and 3-peak crown reads cleanly.
    """
    raw = [
        # Top silhouette arc (4 tall tulips)
        (-0.24, 0.76, -0.14,  0.08,  0.10,  0.12, 0.36, 1, 0),
        ( 0.25, 0.75, -0.14,  0.08, -0.10, -0.13, 0.36, 0, 1),
        (-0.76, 0.54, -0.18,  0.10,  0.22,  0.34, 0.34, 3, 5),
        ( 0.77, 0.53, -0.18,  0.10, -0.22, -0.35, 0.34, 4, 6),

        # Middle lush tier (5 tulips staggered with alternating tones)
        ( 0.00, 0.42,  0.12,  0.14,  0.04,  0.00, 0.37, 2, 2),
        (-0.52, 0.32,  0.06,  0.14,  0.18,  0.25, 0.35, 4, 3),
        ( 0.53, 0.31,  0.06,  0.14, -0.18, -0.26, 0.35, 1, 4),
        (-0.96, 0.16, -0.06,  0.14,  0.28,  0.48, 0.32, 0, 9),
        ( 0.97, 0.15, -0.06,  0.14, -0.28, -0.49, 0.32, 2, 10),

        # Front foreground tier (3 focal tulips nestled cleanly above the leaves)
        ( 0.00, 0.01,  0.38,  0.20, -0.04,  0.00, 0.38, 1, 7),
        (-0.46, -0.03, 0.30,  0.18,  0.16,  0.24, 0.35, 0, 8),
        ( 0.47, -0.03, 0.30,  0.18, -0.16, -0.24, 0.35, 3, 11),
    ]

    specs: list[TulipSpec] = []
    for idx, (x, y, z, rx, ry, rz, size, pal, order) in enumerate(raw):
        open_start = 1.00 + order * 0.35
        open_dur = 1.45
        sway_phase = idx * 0.81
        specs.append(TulipSpec(x, y, z, rx, ry, rz, size, pal, open_start, open_dur, sway_phase))
    return specs


# ---------------------------------------------------------------------------
# Precomputed 16-Stage Sculpted 3D Tulip Goblet Cache
# ---------------------------------------------------------------------------
BLOOM_STAGES = 16


def build_tulip_stage_cache() -> list[list[tuple[float, float, float, float, float, float, float, float, int]]]:
    """
    Build a crisp, unmistakable 3D tulip goblet for 16 bloom stages.
    """
    stages = []
    petal_defs = [
        # 3 back/inner petals peeking gently above in the V-notches
        (math.radians(-38.0), 0, 1.05, 0.86),
        (math.radians( 38.0), 0, 1.05, 0.86),
        (math.radians(  0.0), 0, 1.07, 0.82),
        # 2 flanking outer petals (left & right cheeks of the tulip cup)
        (math.radians(-68.0), 1, 0.98, 1.00),
        (math.radians( 68.0), 1, 0.98, 1.00),
        # 1 lush foreground center petal cradling the front of the tulip
        (math.radians(  0.0), 2, 0.94, 1.07),
    ]

    v_steps = 20
    u_steps = 13

    for st in range(BLOOM_STAGES):
        cup_open = st / (BLOOM_STAGES - 1)
        pts = []

        for base_ang, layer, h_mult, r_mult in petal_defs:
            for iv in range(v_steps):
                v = (iv + 0.35) / v_steps

                width_env = (math.sin(math.pi * (v ** 0.72)) ** 0.75) * (1.0 - 0.28 * (v ** 2.4))
                if layer == 2:
                    half_ang = 0.68 * width_env * (0.86 + 0.14 * cup_open)
                elif layer == 1:
                    half_ang = 0.64 * width_env * (0.86 + 0.14 * cup_open)
                else:
                    half_ang = 0.56 * width_env * (0.88 + 0.12 * cup_open)

                belly = math.sin(math.pi * (v ** 0.65))
                rim_flare = (v ** 2.6) * (0.04 + 0.24 * cup_open)
                base_rad = (0.11 + 0.45 * belly * (0.64 + 0.36 * cup_open) + 0.27 * rim_flare) * r_mult

                for iu in range(u_steps):
                    u = -1.0 + 2.0 * (iu / (u_steps - 1))
                    if v > 0.62:
                        max_u = max(0.28, 1.0 - ((v - 0.62) / 0.38) * 0.72)
                        if abs(u) > max_u:
                            continue

                    ang = base_ang + u * half_ang
                    rad = base_rad + 0.072 * (1.0 - u * u) * math.sin(math.pi * v)

                    sa, ca = math.sin(ang), math.cos(ang)
                    px = rad * sa
                    pz = rad * ca

                    if layer == 0:
                        pz -= 0.10 * (1.0 - 0.4 * v)
                        if v < 0.36:
                            continue

                    py = (1.34 * v + 0.07 * (v ** 1.6) * (1.0 - u * u)) * h_mult

                    nx = sa * 0.82 + ca * u * 0.42
                    nz = ca * 0.82 - sa * u * 0.42
                    ny = 0.30 * (v - 0.34)
                    nlen = math.sqrt(nx * nx + ny * ny + nz * nz) + 1e-6

                    pts.append((px, py, pz, nx / nlen, ny / nlen, nz / nlen, v, u, layer))

        stages.append(pts)
    return stages


# ---------------------------------------------------------------------------
# Graceful Curving Tulip Leaves
# ---------------------------------------------------------------------------
def build_leaves() -> list[tuple[float, float, float, str, tuple[int, int, int], float, float]]:
    """Sleek sword-like tulip leaves curving upward around the flowers."""
    leaf_defs = [
        (-0.14, -0.44, -0.02, -1.26,  0.42,  0.04, 0.38, 0.115, 0.78),
        ( 0.14, -0.44, -0.02,  1.28,  0.40,  0.04, 0.38, 0.115, 0.82),
        (-0.12, -0.38, -0.10, -1.08,  0.86, -0.14, 0.28, 0.105, 0.90),
        ( 0.12, -0.38, -0.10,  1.10,  0.84, -0.14, 0.28, 0.105, 0.94),
        (-0.10, -0.46,  0.12, -0.98, -0.06,  0.22, 0.24, 0.105, 1.00),
        ( 0.10, -0.46,  0.12,  1.00, -0.08,  0.22, 0.24, 0.105, 1.04),
        (-0.08, -0.38,  0.20, -0.66,  0.16,  0.34, 0.20, 0.095, 1.08),
        ( 0.08, -0.38,  0.20,  0.68,  0.14,  0.34, 0.20, 0.095, 1.12),
        (-0.05, -0.36,  0.26, -0.28,  0.02,  0.40, 0.14, 0.085, 1.16),
        ( 0.05, -0.36,  0.26,  0.30,  0.01,  0.40, 0.14, 0.085, 1.20),
        (-0.16, -0.22, -0.26, -0.60,  1.08, -0.26, 0.16, 0.090, 0.88),
        ( 0.16, -0.22, -0.26,  0.62,  1.06, -0.26, 0.16, 0.090, 0.92),
    ]

    pts: list[tuple[float, float, float, str, tuple[int, int, int], float, float]] = []
    c_dark = (18, 72, 36)
    c_mid = (50, 154, 76)
    c_hi = (128, 224, 136)

    for idx, (ax, ay, az, tx, ty, tz, arch, width, gstart) in enumerate(leaf_defs):
        cx = (ax + tx) * 0.50
        cy = (ay + ty) * 0.50 + arch
        cz = (az + tz) * 0.50 + 0.05

        dx = tx - ax
        dy = ty - ay
        dlen = math.hypot(dx, dy) + 1e-6
        px = -dy / dlen
        py = dx / dlen

        steps_s = 30
        steps_w = 5
        for is_ in range(steps_s):
            s = is_ / (steps_s - 1)
            inv = 1.0 - s
            bx = inv * inv * ax + 2 * inv * s * cx + s * s * tx
            by = inv * inv * ay + 2 * inv * s * cy + s * s * ty
            bz = inv * inv * az + 2 * inv * s * cz + s * s * tz

            w_profile = math.sin(math.pi * (s ** 0.68)) * width * (1.0 - 0.24 * s)
            for iw in range(steps_w):
                u = -1.0 + 2.0 * (iw / (steps_w - 1))
                if s > 0.86 and abs(u) > 0.4:
                    continue
                x = bx + px * u * w_profile
                y = by + py * u * w_profile
                z = bz - abs(u) * 0.03 + 0.015 * math.sin(s * math.pi)

                shade = 0.24 + 0.58 * (1.0 - abs(u) * 0.78) * (0.42 + 0.58 * s)
                shade += 0.10 * (1.0 if tx < 0 else -0.22)
                shade = clamp(shade, 0.14, 0.98)

                if shade < 0.55:
                    col = lerp_rgb(c_dark, c_mid, shade / 0.55)
                else:
                    col = lerp_rgb(c_mid, c_hi, (shade - 0.55) / 0.45)

                if s > 0.88:
                    ch = "/" if tx > 0 else "\\"
                else:
                    ch = LEAF_RAMP[int(shade * (len(LEAF_RAMP) - 1))]
                pts.append((x, y, z, ch, col, gstart + s * 0.85, idx * 0.55))

    return pts


# ---------------------------------------------------------------------------
# Stems
# ---------------------------------------------------------------------------
def build_stems(tulips: list[TulipSpec]) -> list[tuple[float, float, float, str, tuple[int, int, int], float]]:
    """Curved green tulip stems gathered at the ribbon waist and extending neatly below."""
    waist_y = -0.58
    pts: list[tuple[float, float, float, str, tuple[int, int, int], float]] = []
    c_dark = (22, 78, 40)
    c_light = (86, 178, 96)

    for idx, t in enumerate(tulips):
        steps = 22
        for i in range(steps):
            s = i / (steps - 1)
            inv = 1.0 - s
            x = inv * inv * (t.x * 0.05) + 2 * inv * s * t.stem_ctrl_x + s * s * t.x
            y = inv * inv * waist_y + 2 * inv * s * ((waist_y + t.y) * 0.5) + s * s * t.y
            z = inv * inv * (t.z * 0.05) + 2 * inv * s * t.stem_ctrl_z + s * s * t.z
            for dx in (-0.015, 0.015):
                shade = 0.42 + 0.36 * (0.5 - dx * 20.0) + 0.14 * s
                col = lerp_rgb(c_dark, c_light, clamp(shade))
                ch = "|" if abs(t.x) < 0.25 else ("/" if t.x > 0 else "\\")
                pts.append((x + dx, y, z - 0.04, ch, col, 0.20 + s * 0.80))

        bot_steps = 12
        for i in range(bot_steps):
            s = i / (bot_steps - 1)
            x = lerp(t.x * 0.06, t.stem_bot_x, s)
            y = lerp(waist_y - 0.05, -1.06 - (idx % 3) * 0.028, s)
            z = lerp(t.z * 0.05, t.stem_bot_z, s) - 0.02
            shade = 0.36 + 0.42 * (1.0 - s * 0.36) + (0.14 if x < 0 else 0.0)
            col = lerp_rgb(c_dark, c_light, clamp(shade))
            pts.append((x, y, z, "|", col, 0.15 + (1.0 - s) * 0.35))

    return pts


# ---------------------------------------------------------------------------
# Delicate Korean-Florist Style Translucent Wrapping Paper Cone
# ---------------------------------------------------------------------------
def build_wrapping_paper(rng: random.Random) -> list[tuple[float, float, float, str, tuple[int, int, int], float]]:
    """
    Soft blush-ivory translucent tissue paper cone arching high behind all 12 tulips
    and tapering cleanly down to the ribbon waist.
    """
    pts: list[tuple[float, float, float, str, tuple[int, int, int], float]] = []
    c_rim = (118, 96, 110)
    c_fold = (78, 62, 74)
    c_body = (48, 38, 46)

    for side in (-1.0, 1.0):
        for i in range(28):
            s = i / 27.0
            px = side * lerp(0.18, 1.38, s ** 0.78)
            py = lerp(-0.58, 0.68, s) + 0.05 * math.sin(s * math.pi)
            pz = -0.44 + 0.05 * s
            ch = "\\" if side < 0 else "/"
            if s > 0.78:
                ch = "(" if side < 0 else ")"
            pts.append((px, py, pz, ch, c_rim, 0.30 + s * 0.55))

    top_n = 60
    for i in range(top_n):
        u = -1.0 + 2.0 * (i / (top_n - 1))
        pleat = 0.06 * math.cos(u * 3.0 * math.pi) * (1.0 - 0.35 * u * u)
        px = u * 1.38
        py = 0.68 + 0.68 * math.sqrt(max(0.0, 1.0 - u * u)) + pleat
        pz = -0.49 + 0.10 * (u * u)
        if abs(u) > 0.84:
            ch = "/" if u < 0 else "\\"
        else:
            ch = "~" if (i % 4 == 0) else "-"
        pts.append((px, py, pz, ch, c_rim, 0.45 + 0.45 * (1.0 - abs(u))))

    for ir in range(26):
        v = ir / 25.0
        y = lerp(-0.54, 1.30, v)
        if y < 0.68:
            s = (y + 0.58) / (0.68 + 0.58)
            half_w = lerp(0.17, 1.34, clamp(s) ** 0.78)
        else:
            t_top = clamp((y - 0.68) / 0.68)
            half_w = 1.34 * math.sqrt(max(0.0, 1.0 - t_top * t_top))
        cols = max(4, int(half_w * 20))
        for ic in range(cols):
            u = -1.0 + 2.0 * (ic / max(1, cols - 1))
            if abs(u) > 0.94:
                continue
            px = u * half_w
            pz = -0.52 + 0.08 * (u * u)
            is_crease = abs(abs(u) - 0.48) < 0.04 or abs(abs(u) - 0.78) < 0.03
            if is_crease and rng.random() < 0.48:
                pts.append((px, y, pz, "/" if u < 0 else "\\", c_fold, 0.45 + v * 0.55))
            elif rng.random() < 0.18:
                pts.append((px, y, pz, rng.choice((".", ".", ":", "'")), scale_rgb(c_body, 0.85 + 0.3 * v), 0.50 + v * 0.50))

    for side in (-1.0, 1.0):
        for i in range(12):
            s = i / 11.0
            px = side * lerp(0.17, 0.30, s)
            py = lerp(-0.60, -1.04, s)
            pts.append((px, py, -0.18, "/" if side < 0 else "\\", c_fold, 0.35 + s * 0.35))

    return pts


# ---------------------------------------------------------------------------
# Champagne-Gold Satin Ribbon & Bow (with staggered tying animation & tail sway)
# ---------------------------------------------------------------------------
def build_ribbon() -> list[tuple[float, float, float, str, tuple[int, int, int], float, float, float]]:
    """
    Sculpted champagne-gold satin ribbon cleanly covering the gathered stems.
    Positioned in true 3D around the waist (z ~ 0.12..0.22) so 3D camera orbit
    keeps the bow snugly attached to the gathered stems.
    """
    pts: list[tuple[float, float, float, str, tuple[int, int, int], float, float, float]] = []
    waist_y = -0.58
    c_dark = (152, 108, 48)
    c_mid = (232, 188, 102)
    c_hi = (255, 240, 186)

    def add_pt(
        x: float,
        y: float,
        z: float,
        shade: float,
        thresh: float,
        sway_w: float = 0.0,
        phase: float = 0.0,
    ) -> None:
        shade = clamp(shade, 0.18, 0.99)
        if shade < 0.55:
            col = lerp_rgb(c_dark, c_mid, shade / 0.55)
        else:
            col = lerp_rgb(c_mid, c_hi, (shade - 0.55) / 0.45)
        ch = RIBBON_RAMP[int(shade * (len(RIBBON_RAMP) - 1))]
        pts.append((x, y, z, ch, col, thresh, sway_w, phase))

    # 1. Waist wrap band pulling in from sides toward the center
    for iy in range(6):
        wy = waist_y - 0.062 + iy * 0.028
        for ix in range(21):
            u = -1.0 + 2.0 * (ix / 20.0)
            x = u * 0.21
            z = 0.12 + 0.06 * math.cos(u * math.pi * 0.5)
            shade = 0.44 + 0.52 * math.cos(u * math.pi * 0.5) * (0.94 if iy in (2, 3) else 0.70)
            thresh = 0.56 + (1.0 - abs(u)) * 0.32
            add_pt(x, wy, z, shade, thresh, sway_w=0.0)

    # 2. Central silk knot cinching tight
    for iy in range(-2, 4):
        for ix in range(-2, 3):
            r2 = (ix / 2.2) ** 2 + ((iy - 0.3) / 2.5) ** 2
            if r2 <= 1.0:
                thresh = 0.90 + r2 * 0.18
                add_pt(ix * 0.026, waist_y + iy * 0.025, 0.22, 0.96 - 0.38 * r2, thresh, sway_w=0.0)

    # 3. Left & right satin bow loops unfurling outward
    for side in (-1.0, 1.0):
        for it in range(34):
            ang = it / 34.0 * TAU
            for rad_scale in (0.42, 0.65, 0.85, 1.0):
                lx = side * (0.05 + 0.28 * (0.5 + 0.5 * math.cos(ang)) * rad_scale)
                ly = waist_y + 0.115 * math.sin(ang) * (0.45 + 0.55 * (0.5 + 0.5 * math.cos(ang))) * rad_scale
                lz = 0.17 + 0.04 * math.sin(ang)
                shade = 0.38 + 0.58 * (0.5 + 0.5 * math.sin(ang + 0.65)) * (0.72 + 0.28 * rad_scale)
                radial_prog = (0.5 + 0.5 * math.cos(ang)) * rad_scale
                thresh = 1.06 + radial_prog * 0.44
                add_pt(lx, ly, lz, shade, thresh, sway_w=0.18 * radial_prog, phase=0.8 if side > 0 else 0.0)

    # 4. Two draped ribbon tails unrolling downward and billowing in the breeze
    for side in (-1.0, 1.0):
        for i in range(20):
            s = i / 19.0
            tx = side * (0.045 + 0.165 * s + 0.035 * math.sin(s * math.pi * 1.4))
            ty = waist_y - 0.04 - 0.42 * s
            tz = 0.14 + 0.03 * math.sin(s * math.pi)
            thresh = 1.38 + s * 0.56
            sway_w = (s ** 1.35) * 1.65
            phase = 1.2 if side > 0 else 0.0
            for w in (-0.018, 0.0, 0.018):
                shade = 0.44 + 0.48 * (1.0 - abs(w) * 28.0) * (1.0 - 0.22 * s)
                add_pt(tx + w, ty, tz, shade, thresh, sway_w=sway_w, phase=phase)

    return pts


# ---------------------------------------------------------------------------
# Crisp Twinkling Starfield, Starburst Sparkles & Occasional Shooting Stars
# ---------------------------------------------------------------------------
class Starfield:
    def __init__(self, rng: random.Random) -> None:
        self.stars = []
        for _ in range(110):
            nx = rng.random()
            ny = rng.random()
            phase = rng.uniform(0, TAU)
            speed = rng.uniform(0.7, 2.2)
            ch = rng.choice((".", ".", ".", "·", "'", "+"))
            tint = rng.choice([(215, 210, 232), (248, 206, 226), (195, 205, 232)])
            self.stars.append((nx, ny, phase, speed, ch, tint))

        self.sparkles = [
            (0.09, 0.15, 0.2, 0.95, 4),
            (0.89, 0.18, 1.8, 0.85, 4),
            (0.12, 0.62, 3.1, 1.05, 4),
            (0.87, 0.65, 4.4, 0.90, 4),
            (0.20, 0.83, 0.9, 1.15, 3),
            (0.79, 0.83, 2.5, 1.00, 4),
            (0.06, 0.39, 5.1, 0.80, 3),
            (0.93, 0.42, 3.8, 1.10, 3),
        ]

        self.shooting_presets = [
            (0.12, 0.08,  0.34, 0.18, (255, 240, 250)),
            (0.86, 0.10, -0.36, 0.19, (226, 238, 255)),
            (0.62, 0.06,  0.30, 0.22, (255, 228, 240)),
            (0.36, 0.07, -0.28, 0.17, (242, 232, 255)),
            (0.08, 0.24,  0.26, 0.16, (255, 244, 228)),
        ]
        self.shoot_start = 6.2
        self.shoot_period = 11.2
        self.shoot_dur = 1.05

    def _draw_shooting_star(
        self,
        t: float,
        w: int,
        h: int,
        chars: list[str],
        colors: list[tuple[int, int, int]],
        zbuf: list[float],
    ) -> None:
        if t < self.shoot_start:
            return
        elapsed = t - self.shoot_start
        idx = int(elapsed // self.shoot_period)
        local_t = elapsed - idx * self.shoot_period
        if local_t >= self.shoot_dur:
            return

        p = local_t / self.shoot_dur
        env = smoothstep(p / 0.16) * (1.0 - smoothstep((p - 0.68) / 0.32))
        if env <= 0.03:
            return

        sx, sy, dx, dy, tint = self.shooting_presets[idx % len(self.shooting_presets)]
        prog = 1.0 - (1.0 - p) * (1.0 - p) * 0.35 - (1.0 - p) * 0.65
        hx = (sx + dx * prog) * w
        hy = (sy + dy * prog) * h

        vx = dx * w
        vy = dy * h
        vlen = math.hypot(vx, vy) + 1e-6
        ux, uy = vx / vlen, vy / vlen

        tail_len = 13
        diag_ch = "\\" if dx > 0 else "/"
        for step in range(tail_len):
            frac = 1.0 - step / tail_len
            brightness = (frac ** 1.55) * env
            if brightness < 0.08:
                continue
            cx = int(round(hx - ux * step * 1.15))
            cy = int(round(hy - uy * step * 0.60))
            if 0 <= cx < w and 0 <= cy < h:
                cell = cy * w + cx
                if zbuf[cell] > -9.0:
                    continue
                if step == 0:
                    ch = "*"
                    col = scale_rgb((255, 252, 255), min(1.0, brightness * 1.15))
                elif step <= 2:
                    ch = "+" if step == 1 else diag_ch
                    col = scale_rgb(tint, brightness * 0.95)
                elif step <= 6:
                    ch = diag_ch if abs(uy) > 0.25 else "-"
                    col = scale_rgb(tint, brightness * 0.78)
                else:
                    ch = ":" if step <= 9 else "."
                    col = scale_rgb(tint, brightness * 0.58)
                chars[cell] = ch
                colors[cell] = col
                zbuf[cell] = -9.1

    def draw(
        self,
        t: float,
        w: int,
        h: int,
        chars: list[str],
        colors: list[tuple[int, int, int]],
        zbuf: list[float],
    ) -> None:
        fade_in = smoothstep(t / 1.4)

        for nx, ny, phase, speed, ch, tint in self.stars:
            col = int(nx * w)
            row = int(ny * h)
            if 0 <= col < w and 0 <= row < h:
                idx = row * w + col
                if zbuf[idx] > -9.0:
                    continue
                twinkle = (0.22 + 0.78 * (0.5 + 0.5 * math.sin(t * speed + phase))) * fade_in
                if twinkle > 0.24:
                    chars[idx] = ch
                    colors[idx] = scale_rgb(tint, twinkle * 0.78)
                    zbuf[idx] = -9.5

        for nx, ny, phase, speed, max_r in self.sparkles:
            pulse = 0.5 + 0.5 * math.sin(t * speed + phase)
            intensity = (0.18 + 0.82 * (pulse ** 2.0)) * fade_in
            if intensity < 0.15:
                continue
            cx = int(nx * w)
            cy = int(ny * h)
            r_now = int(round(1 + (max_r - 1) * intensity))

            if 0 <= cx < w and 0 <= cy < h:
                idx = cy * w + cx
                if zbuf[idx] <= -9.0:
                    chars[idx] = "*" if intensity > 0.50 else "+"
                    colors[idx] = scale_rgb((255, 236, 246), min(1.0, intensity * 1.05))
                    zbuf[idx] = -9.2

            for step in range(1, r_now + 1):
                falloff = (1.0 - step / (r_now + 0.9)) * intensity
                if falloff < 0.12:
                    continue
                ray_col = scale_rgb((232, 214, 228), falloff * 0.85)
                for sx in (-step * 2, step * 2):
                    x = cx + sx
                    if 0 <= x < w and 0 <= cy < h:
                        idx = cy * w + x
                        if zbuf[idx] <= -9.0:
                            chars[idx] = "-" if step < r_now else "."
                            colors[idx] = ray_col
                            zbuf[idx] = -9.3
                for sy in (-step, step):
                    y = cy + sy
                    if 0 <= cx < w and 0 <= y < h:
                        idx = y * w + cx
                        if zbuf[idx] <= -9.0:
                            chars[idx] = "|" if step < r_now else "."
                            colors[idx] = ray_col
                            zbuf[idx] = -9.3
                if step <= max(1, r_now - 1):
                    d_col = scale_rgb((196, 178, 198), falloff * 0.58)
                    for sx, sy, dch in ((-step, -step, "\\"), (step, step, "\\"), (step, -step, "/"), (-step, step, "/")):
                        x, y = cx + sx, cy + sy
                        if 0 <= x < w and 0 <= y < h:
                            idx = y * w + x
                            if zbuf[idx] <= -9.0:
                                chars[idx] = dch
                                colors[idx] = d_col
                                zbuf[idx] = -9.4

        self._draw_shooting_star(t, w, h, chars, colors, zbuf)


# ---------------------------------------------------------------------------
# Floating Fireflies / Golden Pollen Spiraling Around the Bouquet in 3D
# ---------------------------------------------------------------------------
class Fireflies:
    def __init__(self, rng: random.Random) -> None:
        self.motes = []
        palette = [
            (255, 226, 146),
            (255, 204, 128),
            (255, 218, 196),
            (242, 236, 172),
        ]
        for _ in range(18):
            angle0 = rng.uniform(0.0, TAU)
            ang_speed = rng.uniform(0.18, 0.42) * rng.choice((-1.0, 1.0))
            radius = rng.uniform(0.58, 1.48)
            y0 = rng.uniform(-0.85, 1.30)
            y_speed = rng.uniform(0.06, 0.14)
            pulse_phase = rng.uniform(0.0, TAU)
            pulse_speed = rng.uniform(1.6, 3.4)
            wobble_phase = rng.uniform(0.0, TAU)
            tint = rng.choice(palette)
            self.motes.append((angle0, ang_speed, radius, y0, y_speed, pulse_phase, pulse_speed, wobble_phase, tint))

    def active_motes(self, t: float, wind_sway: float) -> list[tuple[float, float, float, str, tuple[int, int, int]]]:
        fade_in = smoothstep((t - 2.0) / 2.2)
        if fade_in <= 0.02:
            return []

        out: list[tuple[float, float, float, str, tuple[int, int, int]]] = []
        y_min, y_max = -0.92, 1.38
        y_span = y_max - y_min

        for angle0, ang_speed, radius, y0, y_speed, p_phase, p_speed, w_phase, tint in self.motes:
            y = y_min + ((y0 - y_min + t * y_speed) % y_span)
            y_norm = (y - y_min) / y_span
            edge_fade = smoothstep(y_norm / 0.14) * smoothstep((1.0 - y_norm) / 0.18)

            ang = angle0 + t * ang_speed
            rad = radius + 0.12 * math.sin(t * 0.9 + w_phase)
            wx = math.cos(ang) * rad + wind_sway * (1.2 + 0.6 * y_norm)
            wz = math.sin(ang) * (rad * 0.52) + 0.08
            wy = y + 0.04 * math.sin(t * 1.4 + w_phase)

            glow = (0.18 + 0.82 * ((0.5 + 0.5 * math.sin(t * p_speed + p_phase)) ** 1.7)) * fade_in * edge_fade
            if glow < 0.14:
                continue

            if glow > 0.78:
                ch = "*"
            elif glow > 0.55:
                ch = "+"
            elif glow > 0.34:
                ch = "·"
            else:
                ch = "."
            out.append((wx, wy, wz, ch, scale_rgb(tint, min(1.0, glow * 1.08))))

        return out


# ---------------------------------------------------------------------------
# Optional Floating Pink ASCII Hearts (enabled via --hearts)
# ---------------------------------------------------------------------------
class FloatingHearts:
    """Delicate pink '<3' hearts drifting gently upward around the bouquet in 3D."""

    def __init__(self, rng: random.Random) -> None:
        self.t_start = 4.2
        self.period = 7.6
        self.count = 7
        palette = [
            (255, 114, 172),
            (255, 152, 198),
            (242, 82, 146),
        ]
        self.seeds = [
            (
                rng.uniform(-1.18, 1.18),
                rng.uniform(-0.32, 0.42),
                rng.uniform(-0.22, 0.52),
                rng.uniform(0.0, TAU),
                rng.uniform(1.1, 1.9),
                rng.uniform(0.18, 0.28),
                rng.choice(palette),
            )
            for _ in range(self.count)
        ]

    def active_hearts(
        self,
        t: float,
        wind_sway: float,
    ) -> list[tuple[float, float, float, tuple[int, int, int]]]:
        out: list[tuple[float, float, float, tuple[int, int, int]]] = []
        for k, (bx, by, bz, ph, freq, rise, base_col) in enumerate(self.seeds):
            since = t - self.t_start - k * (self.period / self.count)
            if since < 0.0:
                continue
            age = since % self.period
            fade = smoothstep(age / 0.70) * smoothstep((self.period - age) / 1.10)
            if fade <= 0.06:
                continue
            wx = bx + 0.14 * math.sin(age * freq + ph) + wind_sway * (0.9 + 0.25 * age)
            wy = by + rise * age
            wz = bz + 0.08 * math.cos(age * 1.1 + ph)
            pulse = 0.84 + 0.16 * math.sin(t * 4.0 + ph)
            out.append((wx, wy, wz, scale_rgb(base_col, fade * pulse)))
        return out


# ---------------------------------------------------------------------------
# Delicate 3D Butterfly Orbiting & Perching on Open Tulips
# ---------------------------------------------------------------------------
class Butterfly:
    """
    A small luminous champagne-gold butterfly that flies in graceful 3D curves
    around the bouquet, perches gently on an open tulip crown (tracking its
    live sway in the breeze), rests with slow wing-beats, then lifts off again.
    """

    def __init__(self) -> None:
        self.t_start = 5.4
        self.cycle = 14.5
        self.perch_order = [0, 4, 1, 9, 5, 6]

    def _flight_pos(self, u: float, cycle_idx: int) -> tuple[float, float, float]:
        dir_sign = 1.0 if (cycle_idx % 2 == 0) else -1.0
        ang = u * TAU * dir_sign + cycle_idx * 1.15
        wx = 1.18 * math.sin(ang) + 0.24 * math.sin(ang * 2.0)
        wy = 0.72 + 0.44 * math.sin(ang * 2.0 + 0.4) + 0.16 * math.cos(ang)
        wz = 0.52 * math.cos(ang) + 0.12
        return (wx, wy, wz)

    def state(
        self,
        t: float,
        tulip_crowns: list[tuple[float, float, float, float]],
    ) -> tuple[float, float, float, float, float, list[tuple[float, float, float, float]]] | None:
        if t < self.t_start or not tulip_crowns:
            return None

        elapsed = t - self.t_start
        cycle_idx = int(elapsed // self.cycle)
        local_t = elapsed - cycle_idx * self.cycle
        u = local_t / self.cycle

        target_idx = self.perch_order[cycle_idx % len(self.perch_order)]
        cx, cy, cz, bloom = tulip_crowns[target_idx]
        perch_x = cx
        perch_y = cy + 0.05
        perch_z = cz + 0.14

        fx, fy, fz = self._flight_pos(u, cycle_idx)

        if bloom > 0.85:
            land_in = smoothstep((u - 0.34) / 0.12)
            lift_out = 1.0 - smoothstep((u - 0.64) / 0.12)
            perch_blend = land_in * lift_out
        else:
            perch_blend = 0.0

        wx = lerp(fx, perch_x, perch_blend)
        wy = lerp(fy, perch_y, perch_blend)
        wz = lerp(fz, perch_z, perch_blend)

        if perch_blend < 0.99:
            flight_w = 1.0 - perch_blend
            wy += 0.032 * math.sin(t * 11.0) * flight_w

        fast_flap = 0.5 + 0.5 * math.sin(t * 22.0)
        rest_flap = 0.35 + 0.45 * (0.5 + 0.5 * math.sin(t * 3.4))
        flap = lerp(fast_flap, rest_flap, perch_blend)

        alpha = smoothstep(elapsed / 1.2)

        trail: list[tuple[float, float, float, float]] = []
        if perch_blend < 0.75:
            for k in (1, 2, 3):
                dt = k * 0.11
                if elapsed - dt < 0.0:
                    continue
                pu = ((elapsed - dt) % self.cycle) / self.cycle
                tx, ty, tz = self._flight_pos(pu, cycle_idx)
                t_land = smoothstep((pu - 0.34) / 0.12) * (1.0 - smoothstep((pu - 0.64) / 0.12))
                tx = lerp(tx, perch_x, t_land)
                ty = lerp(ty, perch_y, t_land)
                tz = lerp(tz, perch_z, t_land)
                trail.append((tx, ty, tz, (1.0 - k * 0.26) * (1.0 - perch_blend) * alpha))

        return (wx, wy, wz, flap, alpha, trail)

    @staticmethod
    def sprite_cells(
        flap: float,
        alpha: float,
    ) -> list[tuple[int, int, str, tuple[int, int, int]]]:
        c_tip = scale_rgb((255, 244, 212), alpha)
        c_wing = scale_rgb((255, 198, 118), alpha)
        c_body = scale_rgb((206, 134, 88), alpha)

        if flap > 0.66:
            return [
                (-2, 0, "(", c_tip),
                (-1, 0, "~", c_wing),
                ( 0, 0, "|", c_body),
                ( 1, 0, "~", c_wing),
                ( 2, 0, ")", c_tip),
                (-1, 1, "\\", c_wing),
                ( 0, 1, ":", c_body),
                ( 1, 1, "/", c_wing),
            ]
        elif flap > 0.32:
            return [
                (-1, 0, "\\", c_tip),
                ( 0, 0, "|", c_body),
                ( 1, 0, "/", c_tip),
                (-1, 1, "'", c_wing),
                ( 0, 1, ":", c_body),
                ( 1, 1, "'", c_wing),
            ]
        else:
            return [
                ( 0, 0, "V", c_tip),
                ( 0, 1, ":", c_body),
            ]


FALL_POSES = [("(", ")"), ("/", "'"), ("-", "~"), ("\\", ","), (")", "("), ("<", ">")]
FALL_TURN = [0, 1, 2, 3, 4, 3, 2, 1]


class FallingPetals:
    def __init__(self, tulips: list[TulipSpec], rng: random.Random) -> None:
        self.tulips = tulips
        self.t_start = 4.0
        self.period = 6.4
        self.count = 8
        # Store palette index instead of fixed RGB so petals follow live theme crossfades
        self.seeds = [
            (
                rng.random(),
                rng.random(),
                rng.uniform(0.0, 1.0),
                rng.uniform(0.0, TAU),
                rng.uniform(0.6, 1.3),
                rng.uniform(-0.1, 0.25),
                rng.uniform(0.0, TAU),
                rng.randrange(5),
            )
            for _ in range(self.count)
        ]

        # Extra gust-triggered flurry petals (for periodic & Spacebar gusts)
        self.gust_seeds = [
            (
                rng.random(),
                rng.random(),
                rng.uniform(0.0, 0.7),
                rng.uniform(0.0, TAU),
                rng.uniform(0.8, 1.5),
                rng.uniform(-0.15, 0.30),
                rng.uniform(0.0, TAU),
                rng.randrange(5),
            )
            for _ in range(6)
        ]

    def active_petals(
        self,
        t: float,
        wind_sway: float,
        palettes: list[PaletteTriplet],
        manual_gusts: list[tuple[float, float]] | None = None,
    ) -> list[tuple[float, float, float, str, str, tuple[int, int, int]]]:
        out: list[tuple[float, float, float, str, str, tuple[int, int, int]]] = []

        # 1. Steady ambient falling petals
        for k, (a, b, c, d, e, f, g, pal_idx) in enumerate(self.seeds):
            since = t - self.t_start - k * (self.period / self.count)
            if since < 0.0:
                continue
            age = since % self.period
            tulip = self.tulips[int(a * len(self.tulips))]
            if t < tulip.open_start + 0.8:
                continue

            sx = tulip.x + math.cos(b * TAU) * 0.14
            sy = tulip.y + 0.10
            sz = tulip.z + 0.30

            dx = 0.22 * (c - 0.5) * age + 0.11 * math.sin(age * 1.7 + d) + wind_sway * (0.9 + 0.35 * age)
            dy = -0.22 * age - 0.016 * (age * age)
            dz = 0.08 * age * f + 0.04 * math.cos(age * 1.3 + g)

            pose_idx = FALL_TURN[int(age * (2.6 + 2.2 * e) + e * 6.0) % len(FALL_TURN)]
            c1, c2 = FALL_POSES[pose_idx]
            fade = smoothstep(age / 0.45) * smoothstep((self.period - age) / 0.90)
            if fade <= 0.05:
                continue
            base_col = palettes[pal_idx % len(palettes)][1]
            col = scale_rgb(base_col, 0.55 + 0.55 * fade)
            out.append((sx + dx, sy + dy, sz + dz, c1, c2, col))

        # 2. Periodic wind-gust flurry petals
        cycle_idx, local_t, _, g_dir = gust_state(t)
        if cycle_idx >= 0:
            flurry_life = 4.6
            for k, (a, b, delay, d, e, f, g, pal_idx) in enumerate(self.gust_seeds[:5]):
                age = local_t - (0.35 + delay)
                if age <= 0.0 or age >= flurry_life:
                    continue
                tulip_idx = (int(a * len(self.tulips)) + cycle_idx * 3 + k) % len(self.tulips)
                tulip = self.tulips[tulip_idx]
                if t < tulip.open_start + 0.9:
                    continue

                sx = tulip.x + math.cos(b * TAU) * 0.15
                sy = tulip.y + 0.14
                sz = tulip.z + 0.28

                dx = g_dir * (0.36 * age + 0.06 * age * age) + 0.13 * math.sin(age * 2.3 + d)
                dy = 0.08 * math.sin(min(age, 1.4) * 1.8) - 0.20 * age - 0.018 * (age * age)
                dz = 0.10 * age * f + 0.06 * math.cos(age * 1.8 + g)

                pose_idx = FALL_TURN[int(age * (3.4 + 2.4 * e) + e * 5.0) % len(FALL_TURN)]
                c1, c2 = FALL_POSES[pose_idx]
                fade = smoothstep(age / 0.30) * smoothstep((flurry_life - age) / 0.95)
                if fade <= 0.05:
                    continue
                base_col = palettes[pal_idx % len(palettes)][1]
                col = scale_rgb(base_col, 0.60 + 0.50 * fade)
                out.append((sx + dx, sy + dy, sz + dz, c1, c2, col))

        # 3. User-triggered Spacebar gust petal showers
        if manual_gusts:
            flurry_life = 4.4
            for g_idx, (gs_t, m_dir) in enumerate(manual_gusts):
                for k, (a, b, delay, d, e, f, g, pal_idx) in enumerate(self.gust_seeds):
                    age = (t - gs_t) - (0.08 + delay * 0.65)
                    if age <= 0.0 or age >= flurry_life:
                        continue
                    tulip_idx = (int(a * len(self.tulips)) + g_idx * 5 + k * 2) % len(self.tulips)
                    tulip = self.tulips[tulip_idx]
                    if t < tulip.open_start + 0.4:
                        continue

                    sx = tulip.x + math.cos(b * TAU + g_idx) * 0.16
                    sy = tulip.y + 0.16
                    sz = tulip.z + 0.28

                    dx = m_dir * (0.44 * age + 0.07 * age * age) + 0.15 * math.sin(age * 2.6 + d)
                    dy = 0.10 * math.sin(min(age, 1.2) * 2.1) - 0.19 * age - 0.020 * (age * age)
                    dz = 0.12 * age * f + 0.06 * math.cos(age * 1.9 + g)

                    pose_idx = FALL_TURN[int(age * (3.8 + 2.2 * e) + e * 5.0) % len(FALL_TURN)]
                    c1, c2 = FALL_POSES[pose_idx]
                    fade = smoothstep(age / 0.22) * smoothstep((flurry_life - age) / 0.90)
                    if fade <= 0.05:
                        continue
                    base_col = palettes[pal_idx % len(palettes)][1]
                    col = scale_rgb(base_col, 0.62 + 0.48 * fade)
                    out.append((sx + dx, sy + dy, sz + dz, c1, c2, col))

        return out


# ---------------------------------------------------------------------------
# Main Scene Renderer
# ---------------------------------------------------------------------------
class TulipBouquetScene:
    def __init__(
        self,
        message: str,
        hearts: bool = True,
        theme: str = DEFAULT_THEME,
        show_hud: bool = True,
    ) -> None:
        self.base_messages = [part.strip() for part in message.split("|") if part.strip()]
        self.hearts_enabled = hearts
        self.messages: list[str] = []
        self.message = ""
        self._sync_messages()

        # Theme & smooth crossfade state
        self.theme_idx = THEME_ORDER.index(theme) if theme in THEME_ORDER else 0
        self._prev_palettes: list[PaletteTriplet] = list(TULIP_THEMES[THEME_ORDER[self.theme_idx]])
        self._theme_blend_start: float = -10.0
        self._theme_blend_dur: float = 0.65

        # Interactive camera, wind & HUD state
        self.show_hud = show_hud
        self._hud_alpha = 1.0 if show_hud else 0.0
        self.auto_orbit = True
        self.user_yaw_target = 0.0
        self.user_yaw = 0.0
        self._last_t: float | None = None
        self.manual_gusts: list[tuple[float, float]] = []
        self._gust_counter = 0
        self._status_text = ""
        self._status_until = -1.0

        self.rng = random.Random(42)
        self.tulips = build_tulip_specs()
        self.tulip_stages = build_tulip_stage_cache()
        self.leaves = build_leaves()
        self.stems = build_stems(self.tulips)
        self.wrap = build_wrapping_paper(self.rng)
        self.ribbon = build_ribbon()
        self.starfield = Starfield(self.rng)
        self.fireflies = Fireflies(self.rng)
        self.floating_hearts = FloatingHearts(self.rng)
        self.butterfly = Butterfly()
        self.falling = FallingPetals(self.tulips, self.rng)

    @property
    def theme_name(self) -> str:
        return THEME_ORDER[self.theme_idx]

    def _current_palettes(self, t: float) -> list[PaletteTriplet]:
        target = TULIP_THEMES[self.theme_name]
        blend = smoothstep((t - self._theme_blend_start) / self._theme_blend_dur)
        if blend >= 0.999:
            return target
        out: list[PaletteTriplet] = []
        for (p0, p1, p2), (q0, q1, q2) in zip(self._prev_palettes, target):
            out.append((lerp_rgb(p0, q0, blend), lerp_rgb(p1, q1, blend), lerp_rgb(p2, q2, blend)))
        return out

    def _notify(self, text: str, t: float, dur: float = 2.0) -> None:
        self._status_text = text
        self._status_until = t + dur

    def _sync_messages(self) -> None:
        parts = list(self.base_messages)
        if self.hearts_enabled and parts and not any(tok in p for p in parts for tok in ("<3", "♥", "❤")):
            parts[-1] = f"{parts[-1]}  <3"
        self.messages = parts
        self.message = parts[0] if parts else ""

    def cycle_theme(self, t: float) -> None:
        self._prev_palettes = self._current_palettes(t)
        self.theme_idx = (self.theme_idx + 1) % len(THEME_ORDER)
        self._theme_blend_start = t
        self._notify(f"theme: {self.theme_name}", t)

    def toggle_hearts(self, t: float) -> None:
        self.hearts_enabled = not self.hearts_enabled
        self._sync_messages()
        self._notify("hearts on <3" if self.hearts_enabled else "hearts off", t, dur=1.5)

    def trigger_gust(self, t: float) -> None:
        self._gust_counter += 1
        m_dir = 1.0 if (self._gust_counter % 2 == 1) else -0.88
        self.manual_gusts.append((t, m_dir))
        self.manual_gusts = [(gs, gd) for gs, gd in self.manual_gusts if (t - gs) < 5.0]
        self._notify("wind gust ~", t, dur=1.4)

    def nudge_yaw(self, delta: float, t: float) -> None:
        self.user_yaw_target = clamp(self.user_yaw_target + delta, -0.56, 0.56)
        deg = int(round(math.degrees(self.user_yaw_target)))
        self._notify(f"angle {deg:+d} deg", t, dur=1.4)

    def toggle_orbit(self, t: float) -> None:
        if abs(self.user_yaw_target) > 0.05:
            self.user_yaw_target = 0.0
            self.auto_orbit = True
            self._notify("camera recentered", t, dur=1.5)
        else:
            self.auto_orbit = not self.auto_orbit
            self._notify("orbit on" if self.auto_orbit else "orbit paused", t, dur=1.5)

    def toggle_hud(self, t: float) -> None:
        self.show_hud = not self.show_hud
        if self.show_hud:
            self._notify("hud on", t, dur=1.2)

    def reset_state(self) -> None:
        self.manual_gusts.clear()
        self._theme_blend_start = -10.0
        self._prev_palettes = list(TULIP_THEMES[self.theme_name])
        self._last_t = None
        self._status_until = -1.0

    def _active_caption(self, t: float) -> tuple[str, float, int]:
        """
        Return (text, alpha [0..1], reveal_char_count).
        Supports both a single caption and multi-phrase cycling via '|'.
        """
        if not self.messages or t < 4.4:
            return ("", 0.0, 0)

        elapsed = t - 4.4
        if len(self.messages) == 1:
            msg = self.messages[0]
            vis = smoothstep(elapsed / 1.6)
            reveal = int(len(msg) * smoothstep(elapsed / 1.4)) + 1
            return (msg, vis, reveal)

        msg_period = 6.2
        idx = int(elapsed // msg_period) % len(self.messages)
        local_t = elapsed - int(elapsed // msg_period) * msg_period
        msg = self.messages[idx]

        fade_in = smoothstep(local_t / 1.05)
        fade_out = 1.0 - smoothstep((local_t - 5.05) / 0.90)
        vis = fade_in * fade_out
        reveal = int(len(msg) * smoothstep(local_t / 1.25)) + 1
        return (msg, vis, reveal)

    def render_frame(self, t: float, width: int, height: int) -> str:
        # Smooth frame-rate-independent easing for interactive state
        if self._last_t is None or t < self._last_t:
            dt = 1.0 / 30.0
        else:
            dt = clamp(t - self._last_t, 0.001, 0.25)
        self._last_t = t

        yaw_ease = 1.0 - math.exp(-dt * 8.5)
        self.user_yaw = lerp(self.user_yaw, self.user_yaw_target, yaw_ease)

        hud_target = 1.0 if self.show_hud else 0.0
        self._hud_alpha = lerp(self._hud_alpha, hud_target, 1.0 - math.exp(-dt * 10.0))

        # Prune expired manual gusts
        if self.manual_gusts:
            self.manual_gusts = [(gs, gd) for gs, gd in self.manual_gusts if (t - gs) < 5.0]

        active_palettes = self._current_palettes(t)

        size = width * height
        chars = [" "] * size
        colors: list[tuple[int, int, int]] = [(0, 0, 0)] * size
        zbuf = [-1e9] * size

        scale_h = (height - 5) / 1.52
        scale_w = (width - 4) / 3.25
        scale = max(8.0, min(scale_h, scale_w))
        scale_y = scale * 0.50
        cx = width * 0.5
        cy = height * 0.51

        # Organic breeze + periodic & interactive wind gusts
        global_sway, gust_strength, gust_dir = wind_at(t, self.manual_gusts)

        # Gentle 3D camera orbit + manual user rotation & subtle perspective parallax
        orbit_fade = smoothstep(t / 2.4) if self.auto_orbit else 0.0
        auto_yaw = (0.145 * math.sin(t * 0.34) + 0.032 * math.sin(t * 0.71)) * orbit_fade
        cam_yaw = clamp(auto_yaw + self.user_yaw, -0.60, 0.60)
        cam_pitch = 0.032 * math.sin(t * 0.25 + 0.9) * orbit_fade
        cyaw, syaw = math.cos(cam_yaw), math.sin(cam_yaw)
        cpitch, spitch = math.cos(cam_pitch), math.sin(cam_pitch)

        # Transform view-space key light into world space once per frame
        _ltx = LIGHT[0]
        _lty = LIGHT[1] * cpitch + LIGHT[2] * spitch
        _ltz = -LIGHT[1] * spitch + LIGHT[2] * cpitch
        lx = _ltx * cyaw - _ltz * syaw
        ly = _lty
        lz = _ltx * syaw + _ltz * cyaw

        def project(wx: float, wy: float, wz: float) -> tuple[int, int, float]:
            rx = wx * cyaw + wz * syaw
            tz = -wx * syaw + wz * cyaw
            ry = wy * cpitch - tz * spitch
            rz = wy * spitch + tz * cpitch
            rz_clamped = -1.5 if rz < -1.5 else (1.5 if rz > 1.5 else rz)
            persp = 1.0 / (1.0 - rz_clamped * 0.085)
            scol = int(cx + rx * persp * scale + 0.5)
            srow = int(cy - ry * persp * scale_y + 0.5)
            return (scol, srow, rz)

        def plot(
            wx: float,
            wy: float,
            wz: float,
            ch: str,
            col: tuple[int, int, int],
            z_bias: float = 0.0,
        ) -> None:
            scol, srow, rz = project(wx, wy, wz)
            if 0 <= scol < width and 0 <= srow < height:
                idx = srow * width + scol
                z_val = rz + z_bias
                if z_val > zbuf[idx]:
                    zbuf[idx] = z_val
                    chars[idx] = ch
                    colors[idx] = col

        # 1. Translucent Wrapping Paper
        for x, y, z, ch, col, thresh in self.wrap:
            vis = smoothstep((t - thresh) / 0.75)
            if vis <= 0.04:
                continue
            sway = global_sway * max(0.0, y + 0.58) * 0.35
            plot(x + sway, y, z, ch, scale_rgb(col, vis))

        # 2. Stems
        for x, y, z, ch, col, thresh in self.stems:
            vis = smoothstep((t - thresh) / 0.65)
            if vis <= 0.04:
                continue
            sway = global_sway * max(0.0, y + 0.58) * 0.58
            plot(x + sway, y, z, ch, scale_rgb(col, vis))

        # 3. Tulip Leaves (extra flutter during wind gusts)
        leaf_flutter_amp = 0.015 + 0.022 * gust_strength
        leaf_flutter_freq = 1.55 + 2.10 * gust_strength
        for x, y, z, ch, col, thresh, phase in self.leaves:
            vis = smoothstep((t - thresh) / 0.70)
            if vis <= 0.04:
                continue
            leaf_sway = (global_sway + leaf_flutter_amp * math.sin(t * leaf_flutter_freq + phase)) * max(0.0, y + 0.45)
            plot(x + leaf_sway, y, z, ch, scale_rgb(col, vis))

        # 4. Ribbon & Bow (sequential tying animation + billowing satin tails)
        for x, y, z, ch, col, thresh, sway_w, phase in self.ribbon:
            vis = smoothstep((t - thresh) / 0.32)
            if vis <= 0.04:
                continue
            rx = x
            ry = y
            rz = z
            if sway_w > 0.0:
                tail_flutter = 0.018 * math.sin(t * 2.25 + phase) + 0.024 * gust_strength * math.sin(t * 5.8 + phase)
                rx += (global_sway * 1.15 + tail_flutter) * sway_w
                rz += 0.03 * abs(global_sway) * sway_w
                ry += (1.0 - vis) * 0.06 * min(1.0, sway_w)
            plot(rx, ry, rz, ch, scale_rgb(col, vis), z_bias=0.35)

        # 5. Dozen Sculpted Tulips
        tulips_open = 0
        ramp_max = len(PETAL_RAMP) - 1
        tulip_crowns: list[tuple[float, float, float, float]] = []

        for tulip in self.tulips:
            bloom = smoothstep((t - tulip.open_start) / tulip.open_dur)
            if bloom >= 0.92:
                tulips_open += 1

            sz = tulip.size * (0.28 + 0.72 * bloom)
            height_above_waist = max(0.0, tulip.y + 0.58)
            sway_x = (
                global_sway * height_above_waist * 0.96
                + (0.014 + 0.012 * gust_strength) * math.sin(t * 1.55 + tulip.sway_phase)
            )
            gust_lean = -gust_dir * gust_strength * (0.095 + 0.055 * height_above_waist)
            sway_rz = tulip.rz + gust_lean + 0.044 * math.sin(t * 1.32 + tulip.sway_phase)
            sway_rx = tulip.rx + 0.028 * math.cos(t * 1.08 + tulip.sway_phase) + 0.03 * gust_strength

            crx, srx = math.cos(sway_rx), math.sin(sway_rx)
            cry, sry = math.cos(tulip.ry), math.sin(tulip.ry)
            crz, srz = math.cos(sway_rz), math.sin(sway_rz)

            r00 = cry * crz
            r01 = -cry * srz * crx + sry * srx
            r02 = cry * srz * srx + sry * crx

            r10 = srz
            r11 = crz * crx
            r12 = -crz * srx

            r20 = -sry * crz
            r21 = sry * srz * crx + cry * srx
            r22 = -sry * srz * srx + cry * crx

            base_x = tulip.x + sway_x
            base_y = tulip.y
            base_z = tulip.z

            crown_py = 1.38 * sz
            crown_pz = 0.06 * sz
            tulip_crowns.append((
                r01 * crown_py + r02 * crown_pz + base_x,
                r11 * crown_py + r12 * crown_pz + base_y,
                r21 * crown_py + r22 * crown_pz + base_z,
                bloom,
            ))

            if bloom <= 0.02:
                continue

            stage_idx = int(bloom * (BLOOM_STAGES - 1) + 0.5)
            stage_pts = self.tulip_stages[stage_idx]
            c_deep, c_mid, c_hi = active_palettes[tulip.palette]

            for px, py, pz, nx, ny, nz, v, u, layer in stage_pts:
                spx, spy, spz = px * sz, py * sz, pz * sz
                wx = r00 * spx + r01 * spy + r02 * spz + base_x
                wy = r10 * spx + r11 * spy + r12 * spz + base_y
                wz = r20 * spx + r21 * spy + r22 * spz + base_z

                rx_cam = wx * cyaw + wz * syaw
                tz_cam = -wx * syaw + wz * cyaw
                ry_cam = wy * cpitch - tz_cam * spitch
                rz_cam = wy * spitch + tz_cam * cpitch
                rz_clamped = -1.5 if rz_cam < -1.5 else (1.5 if rz_cam > 1.5 else rz_cam)
                persp = 1.0 / (1.0 - rz_clamped * 0.085)

                scol = int(cx + rx_cam * persp * scale + 0.5)
                srow = int(cy - ry_cam * persp * scale_y + 0.5)
                if 0 <= scol < width and 0 <= srow < height:
                    idx = srow * width + scol
                    if rz_cam > zbuf[idx]:
                        zbuf[idx] = rz_cam
                        wnx = r00 * nx + r01 * ny + r02 * nz
                        wny = r10 * nx + r11 * ny + r12 * nz
                        wnz = r20 * nx + r21 * ny + r22 * nz

                        ndotl = wnx * lx + wny * ly + wnz * lz
                        if ndotl < 0.0:
                            ndotl = 0.0

                        seam_shadow = 1.0 - 0.44 * (u * u * u * u)
                        cup_base_ao = 0.42 + 0.58 * (v ** 0.55)
                        if layer == 0:
                            layer_mult = 0.54 + 0.46 * (v ** 1.3)
                        elif layer == 1:
                            layer_mult = 0.78 + 0.22 * v
                        else:
                            layer_mult = 0.92 + 0.14 * (1.0 - u * u)

                        rim_glow = 0.24 * (v ** 2.1) if (v > 0.72) else 0.0
                        lum = (0.22 + 0.70 * ndotl) * seam_shadow * cup_base_ao * layer_mult + rim_glow
                        if lum < 0.08:
                            lum = 0.08
                        elif lum > 0.99:
                            lum = 0.99

                        if lum < 0.52:
                            col = lerp_rgb(c_deep, c_mid, lum / 0.52)
                        else:
                            col = lerp_rgb(c_mid, c_hi, (lum - 0.52) / 0.48)

                        chars[idx] = PETAL_RAMP[int(lum * ramp_max)]
                        colors[idx] = col

        # 6. Falling Petals (ambient + periodic gusts + interactive Spacebar showers)
        active_falling = self.falling.active_petals(t, global_sway, active_palettes, self.manual_gusts)
        for px, py, pz, c1, c2, col in active_falling:
            scol, srow, rz = project(px, py, pz)
            z_petal = rz + 0.48
            if 0 <= scol < width and 0 <= srow < height:
                idx = srow * width + scol
                if z_petal > zbuf[idx]:
                    zbuf[idx] = z_petal
                    chars[idx] = c1
                    colors[idx] = col
            if 0 <= scol + 1 < width and 0 <= srow < height and c2 != " ":
                idx = srow * width + scol + 1
                if z_petal > zbuf[idx]:
                    zbuf[idx] = z_petal
                    chars[idx] = c2
                    colors[idx] = col

        # 7. Floating Golden Fireflies / Pollen in 3D
        for fx, fy, fz, fch, fcol in self.fireflies.active_motes(t, global_sway):
            plot(fx, fy, fz, fch, fcol)

        # 7b. Optional Floating Pink Hearts (--hearts)
        if self.hearts_enabled:
            for hx, hy, hz, hcol in self.floating_hearts.active_hearts(t, global_sway):
                scol, srow, rz = project(hx, hy, hz)
                z_heart = rz + 0.32
                if 0 <= scol < width and 0 <= srow < height:
                    idx = srow * width + scol
                    if z_heart > zbuf[idx]:
                        zbuf[idx] = z_heart
                        chars[idx] = "<"
                        colors[idx] = hcol
                if 0 <= scol + 1 < width and 0 <= srow < height:
                    idx = srow * width + scol + 1
                    if z_heart > zbuf[idx]:
                        zbuf[idx] = z_heart
                        chars[idx] = "3"
                        colors[idx] = hcol

        # 8. Delicate 3D Butterfly Orbiting & Perching on Tulips
        bfly = self.butterfly.state(t, tulip_crowns)
        if bfly is not None:
            bx, by, bz, flap, alpha, trail = bfly
            for tx, ty, tz, tr_a in trail:
                if tr_a > 0.12:
                    plot(tx, ty, tz, "·" if tr_a > 0.45 else ".", scale_rgb((255, 224, 156), tr_a * 0.72))

            bcol, brow, brz = project(bx, by, bz)
            bz_draw = brz + 0.22
            for dc, dr, bch, bcol_rgb in self.butterfly.sprite_cells(flap, alpha):
                c_i = bcol + dc
                r_i = brow + dr
                if 0 <= c_i < width and 0 <= r_i < height:
                    idx = r_i * width + c_i
                    if bz_draw > zbuf[idx]:
                        zbuf[idx] = bz_draw
                        chars[idx] = bch
                        colors[idx] = bcol_rgb

        # 9. Twinkling Starry Sky, Starburst Sparkles & Occasional Shooting Stars
        self.starfield.draw(t, width, height, chars, colors, zbuf)

        letter_count = sum(1 for c in chars if c != " ")

        # 10. Minimalist Romantic Caption (supports multi-phrase '|' & lub-dub heart pulse)
        msg, msg_vis, reveal = self._active_caption(t)
        if msg_vis > 0.03 and msg:
            msg_row = min(height - 3, int(cy + 1.24 * scale_y + 0.5) + 1)
            msg_row = max(1, min(height - 3, msg_row))
            start_col = max(0, (width - len(msg)) // 2)

            beat_phase = (t * 1.15) % 1.0
            lub = math.exp(-((beat_phase - 0.14) / 0.055) ** 2)
            dub = 0.65 * math.exp(-((beat_phase - 0.30) / 0.065) ** 2)
            heart_pulse = 0.80 + 0.34 * (lub + dub)

            for i, ch in enumerate(msg[:reveal]):
                col_i = start_col + i
                if 0 <= col_i < width and ch != " ":
                    idx = msg_row * width + col_i
                    chars[idx] = ch
                    if ch in ("<", "3", "♥", "❤"):
                        colors[idx] = scale_rgb((255, 112, 168), msg_vis * heart_pulse)
                    else:
                        colors[idx] = scale_rgb((242, 232, 238), msg_vis)

        # 11. Subtle Corner HUD (smoothly togglable with 'h' or --no-hud)
        def write_text(row: int, col: int, text: str, col_rgb: tuple[int, int, int]) -> None:
            if not (0 <= row < height):
                return
            for i, ch in enumerate(text):
                x = col + i
                if 0 <= x < width:
                    idx = row * width + x
                    chars[idx] = ch
                    colors[idx] = col_rgb

        if self._hud_alpha > 0.04:
            ha = self._hud_alpha
            hud_dim = scale_rgb((140, 132, 144), ha)
            hud_hint = scale_rgb((106, 98, 112), ha)
            hud_accent = scale_rgb(lerp_rgb((224, 156, 188), active_palettes[1][1], 0.55), ha)

            timer_str = f"t {t:5.2f}s"
            write_text(0, width - len(timer_str) - 2, timer_str, hud_dim)

            # Transient action badge (e.g. theme switch, angle, wind gust)
            if self._status_text and t < self._status_until:
                st_fade = smoothstep((self._status_until - t) / 0.55)
                write_text(0, 2, self._status_text, scale_rgb(hud_accent, st_fade))

            if height >= 12:
                stat1 = f"tulips open {tulips_open}/{len(self.tulips)}"
                stat2 = f"petals falling {len(active_falling)}"
                stat3 = f"letters {letter_count:,}  |  theme {self.theme_name}"
                write_text(height - 2, 2, stat1, hud_accent if tulips_open == len(self.tulips) else hud_dim)
                write_text(height - 2, 2 + len(stat1) + 4, stat2, hud_dim)
                write_text(height - 1, 2, stat3, hud_dim)

                hint = "[space] wind  [c] theme  [a/d] turn  [h] hud  [r] replay  [q] quit"
                if width - len(hint) - 2 > len(stat3) + 4:
                    write_text(height - 1, width - len(hint) - 2, hint, hud_hint)
                else:
                    short_hint = "[space] [c] [a/d] [h] [r] [q]"
                    if width - len(short_hint) - 2 > len(stat3) + 3:
                        write_text(height - 1, width - len(short_hint) - 2, short_hint, hud_hint)

        # 12. ANSI TrueColor Serialization
        out_lines: list[str] = []
        for r in range(height):
            row_start = r * width
            line_parts: list[str] = []
            prev_col: tuple[int, int, int] | None = None
            for c in range(width):
                idx = row_start + c
                ch = chars[idx]
                if ch == " ":
                    line_parts.append(" ")
                else:
                    col_rgb = colors[idx]
                    if col_rgb != prev_col:
                        line_parts.append(f"\033[38;2;{col_rgb[0]};{col_rgb[1]};{col_rgb[2]}m")
                        prev_col = col_rgb
                    line_parts.append(ch)
            out_lines.append("".join(line_parts))

        return "\033[H\033[48;2;0;0;0m" + "\n".join(out_lines) + "\033[0m"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Interactive 3D Tulip Bouquet ASCII terminal animation.")
    parser.add_argument(
        "--msg",
        default=DEFAULT_MESSAGE,
        help='Custom message below the bouquet; separate multiple phrases with "|" (default: "F O R   Y O U")',
    )
    parser.add_argument(
        "--hearts",
        dest="hearts",
        action="store_true",
        default=True,
        help="Enable floating '<3' hearts around the bouquet and '<3' in the caption (enabled by default)",
    )
    parser.add_argument(
        "--no-hearts",
        dest="hearts",
        action="store_false",
        help="Disable floating '<3' hearts and caption heart",
    )
    parser.add_argument(
        "--theme",
        choices=THEME_ORDER,
        default=DEFAULT_THEME,
        help=f"Initial tulip color theme (default: {DEFAULT_THEME})",
    )
    parser.add_argument(
        "--no-hud",
        action="store_true",
        default=False,
        help="Start with the corner HUD hidden (clean gift mode; toggle anytime with 'h')",
    )
    parser.add_argument(
        "--fps",
        type=int,
        default=DEFAULT_FPS,
        help="Target frames per second (default: 30)",
    )
    parser.add_argument(
        "--snapshot",
        type=float,
        default=None,
        help="Render a single frame at timestamp T seconds and exit",
    )
    parser.add_argument("--width", type=int, default=None, help="Override canvas width")
    parser.add_argument("--height", type=int, default=None, help="Override canvas height")
    return parser.parse_args()


def _canvas_size(args: argparse.Namespace) -> tuple[int, int]:
    term = shutil.get_terminal_size((100, 44))
    # Leave 1 col/row margin on Windows CMD/PowerShell to prevent bottom-right auto-scroll flicker
    if os.name == "nt":
        default_w = max(20, term.columns - 1)
        default_h = max(10, term.lines - 1)
    else:
        default_w = term.columns
        default_h = term.lines
    return (args.width or default_w, args.height or default_h)


def main() -> None:
    args = parse_args()
    scene = TulipBouquetScene(
        message=args.msg,
        hearts=args.hearts,
        theme=args.theme,
        show_hud=not args.no_hud,
    )

    with ConsoleEnvironment():
        w, h = _canvas_size(args)

        if args.snapshot is not None:
            frame = scene.render_frame(args.snapshot, w, h)
            sys.stdout.write(frame + "\n")
            sys.stdout.flush()
            return

        frame_dt = 1.0 / max(1, args.fps)

        with KeyReader() as keys:
            sys.stdout.write("\033[?1049h\033[?25l\033[48;2;0;0;0m\033[2J")
            sys.stdout.flush()

            t0 = time.perf_counter()
            prev_size = (w, h)
            try:
                while True:
                    loop_start = time.perf_counter()
                    t = loop_start - t0

                    should_quit = False
                    for key in keys.poll_keys():
                        if key in ("q", "esc"):
                            should_quit = True
                            break
                        elif key == "space":
                            scene.trigger_gust(t)
                        elif key == "c":
                            scene.cycle_theme(t)
                        elif key == "v":
                            scene.toggle_hearts(t)
                        elif key in ("left", "a"):
                            scene.nudge_yaw(-0.18, t)
                        elif key in ("right", "d"):
                            scene.nudge_yaw(0.18, t)
                        elif key in ("o", "0"):
                            scene.toggle_orbit(t)
                        elif key == "h":
                            scene.toggle_hud(t)
                        elif key == "r":
                            t0 = time.perf_counter()
                            t = 0.0
                            scene.reset_state()

                    if should_quit:
                        break

                    cur_w, cur_h = _canvas_size(args)
                    if (cur_w, cur_h) != prev_size:
                        sys.stdout.write("\033[48;2;0;0;0m\033[2J")
                        prev_size = (cur_w, cur_h)

                    frame = scene.render_frame(t, cur_w, cur_h)
                    sys.stdout.write(frame)
                    sys.stdout.flush()

                    elapsed = time.perf_counter() - loop_start
                    sleep_for = frame_dt - elapsed
                    if sleep_for > 0:
                        time.sleep(sleep_for)
            except KeyboardInterrupt:
                pass
            finally:
                sys.stdout.write("\033[0m\033[?25h\033[?1049l")
                sys.stdout.flush()


if __name__ == "__main__":
    main()
