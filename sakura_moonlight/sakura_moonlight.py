#!/usr/bin/env python3
"""
Sakura Moonlight — Interactive 3D Terminal ASCII Animation (Pure Python, zero dependencies)
Works on Linux, macOS, and Windows (PowerShell / CMD / Windows Terminal).

Usage:
    python3 sakura_moonlight.py
    python3 sakura_moonlight.py --theme midnight --lanterns
    python3 sakura_moonlight.py --msg "U N D E R   T H E   M O O N|S A K U R A   B R E E Z E"
    python3 sakura_moonlight.py --no-hud

Interactive Controls:
    Space       Trigger a poetic wind gust & hanafubuki petal storm
    c           Cycle color theme (smooth atmospheric crossfade)
    l           Toggle floating sky lanterns live
    Left / Right (or a / d)  Rotate scene in 3D
    o / 0       Recenter camera / toggle auto-orbit
    h           Toggle HUD (clean gift mode)
    r           Replay tree growth & blossom bloom animation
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
DEFAULT_MESSAGE = "S A K U R A   M O O N"
DEFAULT_FPS = 60
DEFAULT_THEME = "sakura"

# Expressive typographic ASCII ramps
BLOSSOM_RAMP = ".,:;~=+*cvoanruxe#MW@"
BARK_RAMP = ".,:;~=+*#%W@"
MOON_RAMP = ".,:;~=+*oO0#%@"
WATER_RAMP = " .·:-~=+"

TAU = math.tau

RGB = tuple[int, int, int]
PaletteTriplet = tuple[RGB, RGB, RGB]


def clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return lo if v < lo else (hi if v > hi else v)


def smoothstep(t: float) -> float:
    t = clamp(t)
    return t * t * (3.0 - 2.0 * t)


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def lerp_rgb(c1: RGB, c2: RGB, t: float) -> RGB:
    t = clamp(t)
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


def scale_rgb(c: RGB, f: float) -> RGB:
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
# Organic Breeze & Wind Gusts (Periodic + Interactive Spacebar Hanafubuki)
# ---------------------------------------------------------------------------
GUST_START = 5.2
GUST_PERIOD = 9.4
GUST_DURATION = 3.4
MANUAL_GUST_DURATION = 3.2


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
    gust_dir = 1.0 if (cycle_idx % 3 != 2) else -0.78
    if local_t >= GUST_DURATION:
        return (cycle_idx, local_t, 0.0, gust_dir)

    rise = smoothstep(local_t / 0.85)
    decay = 1.0 - smoothstep((local_t - 0.85) / (GUST_DURATION - 0.85))
    flutter = 0.85 + 0.15 * math.sin(local_t * 6.8)
    strength = rise * decay * flutter
    return (cycle_idx, local_t, strength, gust_dir)


def wind_at(
    t: float,
    manual_gusts: list[tuple[float, float]] | None = None,
) -> tuple[float, float, float]:
    """Return (global_sway, gust_strength, gust_dir)."""
    ambient = 0.020 * math.sin(t * 0.92) + 0.008 * math.sin(t * 1.63 + 1.1)
    _, _, g_strength, g_dir = gust_state(t)
    gust_push = g_dir * g_strength * (0.075 + 0.015 * math.sin(t * 5.0))

    if manual_gusts:
        for gs_t, m_dir in manual_gusts:
            lt = t - gs_t
            if 0.0 <= lt < MANUAL_GUST_DURATION:
                rise = smoothstep(lt / 0.38)
                decay = 1.0 - smoothstep((lt - 0.38) / (MANUAL_GUST_DURATION - 0.38))
                flutter = 0.86 + 0.14 * math.sin(lt * 7.6)
                m_strength = rise * decay * flutter * 1.18
                gust_push += m_dir * m_strength * (0.105 + 0.018 * math.sin(t * 6.2))
                if m_strength > g_strength:
                    g_strength = min(1.30, m_strength)
                    g_dir = m_dir

    return (ambient + gust_push, g_strength, g_dir)


# ---------------------------------------------------------------------------
# 5 Atmospheric Color Themes (Full Scene Crossfade)
# ---------------------------------------------------------------------------
THEME_ORDER = ["sakura", "midnight", "autumn", "sunset", "winter"]


class ThemeSpec:
    __slots__ = (
        "blossoms",
        "stamen",
        "bark",
        "moss",
        "moon_crater",
        "moon_mid",
        "moon_hi",
        "moon_halo",
        "water_base",
        "water_tint",
        "firefly",
        "hud_accent",
    )

    def __init__(
        self,
        blossoms: list[PaletteTriplet],
        stamen: RGB,
        bark: PaletteTriplet,
        moss: PaletteTriplet,
        moon_crater: RGB,
        moon_mid: RGB,
        moon_hi: RGB,
        moon_halo: RGB,
        water_base: RGB,
        water_tint: RGB,
        firefly: RGB,
        hud_accent: RGB,
    ) -> None:
        self.blossoms = blossoms
        self.stamen = stamen
        self.bark = bark
        self.moss = moss
        self.moon_crater = moon_crater
        self.moon_mid = moon_mid
        self.moon_hi = moon_hi
        self.moon_halo = moon_halo
        self.water_base = water_base
        self.water_tint = water_tint
        self.firefly = firefly
        self.hud_accent = hud_accent


THEMES: dict[str, ThemeSpec] = {
    "sakura": ThemeSpec(
        blossoms=[
            ((98, 28, 60), (242, 128, 174), (255, 228, 240)),
            ((118, 42, 74), (255, 162, 202), (255, 242, 248)),
            ((84, 22, 56), (222, 92, 148), (255, 206, 228)),
            ((112, 38, 68), (248, 146, 186), (255, 236, 244)),
            ((128, 56, 86), (255, 186, 214), (255, 248, 252)),
        ],
        stamen=(255, 216, 126),
        bark=((44, 28, 36), (92, 62, 70), (168, 134, 152)),
        moss=((22, 40, 38), (48, 86, 72), (104, 142, 128)),
        moon_crater=(176, 188, 214),
        moon_mid=(230, 236, 248),
        moon_hi=(255, 254, 252),
        moon_halo=(158, 174, 214),
        water_base=(30, 42, 72),
        water_tint=(134, 154, 208),
        firefly=(255, 224, 134),
        hud_accent=(246, 162, 198),
    ),
    "midnight": ThemeSpec(
        blossoms=[
            ((54, 34, 102), (156, 128, 238), (228, 220, 255)),
            ((68, 48, 122), (186, 162, 252), (242, 238, 255)),
            ((42, 32, 92), (126, 112, 224), (206, 212, 255)),
            ((62, 42, 114), (172, 144, 246), (236, 228, 255)),
            ((78, 64, 138), (202, 188, 255), (248, 248, 255)),
        ],
        stamen=(188, 238, 255),
        bark=((28, 32, 54), (62, 72, 106), (132, 154, 204)),
        moss=((18, 34, 52), (40, 70, 98), (92, 134, 172)),
        moon_crater=(142, 178, 224),
        moon_mid=(208, 232, 255),
        moon_hi=(246, 252, 255),
        moon_halo=(116, 166, 236),
        water_base=(20, 36, 78),
        water_tint=(112, 162, 236),
        firefly=(166, 234, 255),
        hud_accent=(178, 156, 250),
    ),
    "autumn": ThemeSpec(
        blossoms=[
            ((96, 18, 16), (218, 56, 36), (255, 174, 112)),
            ((114, 38, 14), (244, 112, 38), (255, 214, 128)),
            ((82, 14, 20), (188, 34, 38), (252, 146, 110)),
            ((122, 62, 14), (248, 158, 44), (255, 234, 156)),
            ((108, 26, 18), (236, 82, 42), (255, 196, 126)),
        ],
        stamen=(255, 236, 146),
        bark=((48, 28, 20), (96, 62, 42), (176, 128, 86)),
        moss=((44, 36, 20), (88, 72, 34), (154, 126, 64)),
        moon_crater=(204, 162, 108),
        moon_mid=(248, 214, 156),
        moon_hi=(255, 244, 210),
        moon_halo=(214, 156, 92),
        water_base=(46, 32, 26),
        water_tint=(186, 132, 88),
        firefly=(255, 214, 116),
        hud_accent=(246, 134, 68),
    ),
    "sunset": ThemeSpec(
        blossoms=[
            ((104, 22, 56), (242, 86, 118), (255, 206, 192)),
            ((118, 42, 34), (255, 134, 96), (255, 228, 184)),
            ((88, 18, 66), (216, 62, 128), (255, 186, 204)),
            ((126, 58, 32), (255, 166, 96), (255, 238, 196)),
            ((116, 36, 68), (248, 116, 148), (255, 222, 214)),
        ],
        stamen=(255, 232, 138),
        bark=((48, 24, 42), (96, 52, 74), (186, 118, 128)),
        moss=((38, 26, 46), (76, 52, 74), (144, 104, 112)),
        moon_crater=(218, 142, 118),
        moon_mid=(255, 196, 146),
        moon_hi=(255, 242, 208),
        moon_halo=(234, 136, 118),
        water_base=(48, 28, 56),
        water_tint=(212, 128, 136),
        firefly=(255, 222, 144),
        hud_accent=(252, 146, 122),
    ),
    "winter": ThemeSpec(
        blossoms=[
            ((78, 96, 124), (196, 220, 242), (250, 254, 255)),
            ((94, 112, 138), (220, 236, 250), (255, 255, 255)),
            ((66, 86, 118), (172, 204, 236), (240, 248, 255)),
            ((86, 106, 134), (210, 230, 248), (254, 255, 255)),
            ((102, 120, 144), (232, 244, 254), (255, 255, 255)),
        ],
        stamen=(178, 224, 255),
        bark=((38, 46, 62), (82, 96, 118), (168, 188, 214)),
        moss=((48, 62, 82), (108, 132, 158), (198, 218, 236)),
        moon_crater=(168, 196, 224),
        moon_mid=(224, 240, 254),
        moon_hi=(255, 255, 255),
        moon_halo=(156, 198, 238),
        water_base=(22, 38, 62),
        water_tint=(146, 188, 228),
        firefly=(204, 238, 255),
        hud_accent=(196, 228, 252),
    ),
}


def lerp_theme(a: ThemeSpec, b: ThemeSpec, t: float) -> ThemeSpec:
    if t >= 0.999:
        return b
    if t <= 0.001:
        return a
    blossoms = [
        (lerp_rgb(p0, q0, t), lerp_rgb(p1, q1, t), lerp_rgb(p2, q2, t))
        for (p0, p1, p2), (q0, q1, q2) in zip(a.blossoms, b.blossoms)
    ]
    bark = (
        lerp_rgb(a.bark[0], b.bark[0], t),
        lerp_rgb(a.bark[1], b.bark[1], t),
        lerp_rgb(a.bark[2], b.bark[2], t),
    )
    moss = (
        lerp_rgb(a.moss[0], b.moss[0], t),
        lerp_rgb(a.moss[1], b.moss[1], t),
        lerp_rgb(a.moss[2], b.moss[2], t),
    )
    return ThemeSpec(
        blossoms=blossoms,
        stamen=lerp_rgb(a.stamen, b.stamen, t),
        bark=bark,
        moss=moss,
        moon_crater=lerp_rgb(a.moon_crater, b.moon_crater, t),
        moon_mid=lerp_rgb(a.moon_mid, b.moon_mid, t),
        moon_hi=lerp_rgb(a.moon_hi, b.moon_hi, t),
        moon_halo=lerp_rgb(a.moon_halo, b.moon_halo, t),
        water_base=lerp_rgb(a.water_base, b.water_base, t),
        water_tint=lerp_rgb(a.water_tint, b.water_tint, t),
        firefly=lerp_rgb(a.firefly, b.firefly, t),
        hud_accent=lerp_rgb(a.hud_accent, b.hud_accent, t),
    )


# Moonlight key direction from upper-right-front
_LX, _LY, _LZ = 0.54, 0.62, 0.57
_LLEN = math.sqrt(_LX * _LX + _LY * _LY + _LZ * _LZ)
LIGHT = (_LX / _LLEN, _LY / _LLEN, _LZ / _LLEN)

WATER_Y = -0.46


# ---------------------------------------------------------------------------
# 3D Cubic Bezier Helper
# ---------------------------------------------------------------------------
Vec3 = tuple[float, float, float]


def cubic_bezier(p0: Vec3, p1: Vec3, p2: Vec3, p3: Vec3, s: float) -> Vec3:
    inv = 1.0 - s
    b0 = inv * inv * inv
    b1 = 3.0 * inv * inv * s
    b2 = 3.0 * inv * s * s
    b3 = s * s * s
    return (
        b0 * p0[0] + b1 * p1[0] + b2 * p2[0] + b3 * p3[0],
        b0 * p0[1] + b1 * p1[1] + b2 * p2[1] + b3 * p3[1],
        b0 * p0[2] + b1 * p1[2] + b2 * p2[2] + b3 * p3[2],
    )


def cubic_bezier_tangent(p0: Vec3, p1: Vec3, p2: Vec3, p3: Vec3, s: float) -> Vec3:
    inv = 1.0 - s
    tx = 3.0 * inv * inv * (p1[0] - p0[0]) + 6.0 * inv * s * (p2[0] - p1[0]) + 3.0 * s * s * (p3[0] - p2[0])
    ty = 3.0 * inv * inv * (p1[1] - p0[1]) + 6.0 * inv * s * (p2[1] - p1[1]) + 3.0 * s * s * (p3[1] - p2[1])
    tz = 3.0 * inv * inv * (p1[2] - p0[2]) + 6.0 * inv * s * (p2[2] - p1[2]) + 3.0 * s * s * (p3[2] - p2[2])
    length = math.sqrt(tx * tx + ty * ty + tz * tz) + 1e-6
    return (tx / length, ty / length, tz / length)


# ---------------------------------------------------------------------------
# Sculpted 3D Arching Sakura Tree: Trunk, Roots, Boughs & Twigs
# ---------------------------------------------------------------------------
# Each bark point: (x, y, z, nx, ny, nz, grain, thresh, sway_w, phase)
BarkPt = tuple[float, float, float, float, float, float, float, float, float, float]


def build_tree_bark() -> list[BarkPt]:
    """
    Build a classical Japanese arching sakura tree (gnarled trunk rooted on
    the left mossy bank, curving gracefully rightward over the moonlit pond).
    """
    # (p0, p1, p2, p3, r0, r1, steps, ring_n, grow_start, grow_dur, sway0, sway1, phase)
    branches = [
        # Main gnarled trunk rising & arching gracefully right
        (
            (-0.96, -0.48, 0.02),
            (-1.08, -0.02, 0.08),
            (-0.68, 0.34, -0.04),
            (-0.08, 0.50, 0.02),
            0.105, 0.044, 42, 10, 0.00, 1.15, 0.00, 0.30, 0.0,
        ),
        # Gnarled root flares gripping the mossy left shoreline
        (
            (-0.96, -0.42, 0.02),
            (-1.12, -0.46, 0.06),
            (-1.26, -0.49, 0.09),
            (-1.38, -0.51, 0.08),
            0.052, 0.016, 12, 6, 0.00, 0.50, 0.00, 0.00, 0.0,
        ),
        (
            (-0.92, -0.42, 0.04),
            (-0.80, -0.47, 0.14),
            (-0.68, -0.49, 0.16),
            (-0.56, -0.50, 0.14),
            0.046, 0.014, 11, 6, 0.00, 0.50, 0.00, 0.00, 0.0,
        ),
        (
            (-0.98, -0.42, -0.02),
            (-0.94, -0.47, -0.14),
            (-0.86, -0.49, -0.20),
            (-0.76, -0.50, -0.22),
            0.040, 0.014, 10, 5, 0.00, 0.50, 0.00, 0.00, 0.0,
        ),
        # 1. Grand East Bough sweeping poetically over the pond beneath the full moon
        (
            (-0.10, 0.49, 0.02),
            (0.32, 0.58, 0.08),
            (0.76, 0.44, 0.14),
            (1.18, 0.24, 0.10),
            0.044, 0.014, 34, 7, 0.85, 0.95, 0.28, 0.95, 0.6,
        ),
        # 2. High Crown Bough arching upward toward the upper-left rim of the moon
        (
            (-0.36, 0.41, -0.03),
            (-0.16, 0.74, -0.08),
            (0.18, 0.98, -0.10),
            (0.50, 0.94, -0.06),
            0.038, 0.013, 30, 7, 0.78, 0.95, 0.24, 0.92, 1.4,
        ),
        # 3. Left Balancing Bough arching northwest
        (
            (-0.78, 0.22, 0.04),
            (-1.02, 0.46, 0.08),
            (-1.26, 0.68, 0.06),
            (-1.42, 0.62, 0.02),
            0.036, 0.013, 26, 6, 0.68, 0.88, 0.18, 0.82, 2.3,
        ),
        # 4. Foreground Sweeping Bough (strong 3D parallax toward viewer)
        (
            (-0.50, 0.34, 0.04),
            (-0.16, 0.36, 0.28),
            (0.18, 0.22, 0.44),
            (0.50, 0.06, 0.42),
            0.032, 0.012, 26, 6, 0.82, 0.90, 0.22, 0.90, 3.1,
        ),
        # 5. Deep Rear Bough receding in -Z for airy 3D depth
        (
            (-0.54, 0.36, -0.04),
            (-0.22, 0.64, -0.26),
            (0.12, 0.78, -0.40),
            (0.42, 0.72, -0.38),
            0.030, 0.012, 24, 6, 0.84, 0.90, 0.22, 0.84, 4.0,
        ),
        # 6. Lower Left Drooping Branch framing the bank
        (
            (-0.88, 0.06, 0.05),
            (-1.12, 0.14, 0.14),
            (-1.32, 0.12, 0.18),
            (-1.44, 0.02, 0.16),
            0.025, 0.010, 18, 5, 0.65, 0.80, 0.14, 0.72, 4.8,
        ),
        # Secondary Twigs (delicate tips for blossoms & framing)
        # Twig off Upper Crown going high left-center
        (
            (-0.12, 0.68, -0.06),
            (-0.34, 0.90, -0.02),
            (-0.56, 1.04, 0.04),
            (-0.78, 1.02, 0.06),
            0.022, 0.009, 18, 4, 1.25, 0.75, 0.50, 1.05, 1.9,
        ),
        # Twig off Upper Crown reaching over top center
        (
            (0.14, 0.88, -0.09),
            (0.06, 1.08, 0.02),
            (-0.08, 1.18, 0.08),
            (-0.24, 1.16, 0.10),
            0.019, 0.008, 16, 4, 1.35, 0.75, 0.65, 1.12, 2.7,
        ),
        # Twig off Grand East curving gently toward moon's lower-left edge
        (
            (0.44, 0.50, 0.10),
            (0.56, 0.60, 0.04),
            (0.68, 0.63, -0.02),
            (0.78, 0.58, -0.04),
            0.020, 0.008, 16, 4, 1.38, 0.75, 0.62, 1.10, 0.9,
        ),
        # Twig off Grand East drooping gently toward pond
        (
            (0.78, 0.42, 0.13),
            (0.92, 0.24, 0.18),
            (1.02, 0.08, 0.16),
            (1.08, -0.06, 0.12),
            0.018, 0.008, 15, 4, 1.48, 0.75, 0.78, 1.22, 5.2,
        ),
        # Twig off Left Bough going higher
        (
            (-1.04, 0.48, 0.07),
            (-1.06, 0.72, 0.12),
            (-0.98, 0.90, 0.10),
            (-0.88, 0.96, 0.08),
            0.019, 0.008, 15, 4, 1.20, 0.75, 0.48, 0.98, 3.6,
        ),
        # Twig off Foreground Bough lifting up-center
        (
            (-0.06, 0.34, 0.30),
            (0.12, 0.48, 0.36),
            (0.28, 0.56, 0.34),
            (0.44, 0.54, 0.30),
            0.018, 0.008, 15, 4, 1.35, 0.75, 0.58, 1.05, 4.4,
        ),
    ]

    pts: list[BarkPt] = []
    for p0, p1, p2, p3, r0, r1, steps, ring_n, g_start, g_dur, sw0, sw1, phase in branches:
        for i in range(steps):
            s = i / max(1, steps - 1)
            bx, by, bz = cubic_bezier(p0, p1, p2, p3, s)
            tx, ty, tz = cubic_bezier_tangent(p0, p1, p2, p3, s)

            # Orthonormal cross-section basis (N, B)
            ref_x, ref_y, ref_z = (0.0, 0.0, 1.0) if abs(tz) < 0.85 else (1.0, 0.0, 0.0)
            nx = ty * ref_z - tz * ref_y
            ny = tz * ref_x - tx * ref_z
            nz = tx * ref_y - ty * ref_x
            nlen = math.sqrt(nx * nx + ny * ny + nz * nz) + 1e-6
            nx, ny, nz = nx / nlen, ny / nlen, nz / nlen

            bix = ty * nz - tz * ny
            biy = tz * nx - tx * nz
            biz = tx * ny - ty * nx

            # Subtle organic knotty bark radius modulation
            knot = 1.0 + 0.09 * math.sin(s * 16.0 + phase)
            rad = lerp(r0, r1, s ** 0.82) * knot
            thresh = g_start + s * g_dur
            sway_w = lerp(sw0, sw1, s)

            for k in range(ring_n):
                ang = (k / ring_n) * TAU + s * 1.4
                ca, sa = math.cos(ang), math.sin(ang)
                snx = nx * ca + bix * sa
                sny = ny * ca + biy * sa
                snz = nz * ca + biz * sa
                px = bx + snx * rad
                py = by + sny * rad
                pz = bz + snz * rad
                grain = 0.08 * math.sin(s * 34.0 + ang * 3.0 + phase)
                pts.append((px, py, pz, snx, sny, snz, grain, thresh, sway_w, phase))

    return pts


# ---------------------------------------------------------------------------
# Mossy Left Shoreline Bank under the Sakura Roots
# ---------------------------------------------------------------------------
# (x, y, z, ch, shade, is_grass, thresh)
ShorePt = tuple[float, float, float, str, float, bool, float]


def build_shoreline(rng: random.Random) -> list[ShorePt]:
    """Subtle dark mossy rocky bank & grass blades anchoring the tree on the left."""
    pts: list[ShorePt] = []
    # Gently sloping bank from x=-1.68 to x=-0.30
    cols = 46
    for ic in range(cols):
        u = ic / (cols - 1)
        wx = lerp(-1.68, -0.32, u)
        # Mound peaks under the trunk around x=-0.96, tapers gently into pond at -0.32
        mound = 0.11 * math.exp(-((wx + 0.98) / 0.44) ** 2) * (1.0 - smoothstep((u - 0.72) / 0.28))
        top_y = WATER_Y + mound
        rows = 5
        for ir in range(rows):
            v = ir / (rows - 1)
            wy = lerp(WATER_Y - 0.03, top_y, v)
            wz = 0.16 - 0.22 * abs(v - 0.5) + rng.uniform(-0.04, 0.04)
            # Moonlight highlights top-right edge of the mossy bank
            shade = clamp(0.18 + 0.62 * v + 0.18 * u + rng.uniform(-0.08, 0.08), 0.10, 0.95)
            ch = rng.choice((",", ".", ":", "~", "_", "=")) if v < 0.7 else rng.choice(("~", "-", ".", ","))
            pts.append((wx, wy, wz, ch, shade, False, 0.10 + u * 0.35))

        # Occasional delicate moonlight-tipped grass blades
        if rng.random() < 0.34 and u < 0.88:
            gx = wx + rng.uniform(-0.02, 0.02)
            gy = top_y + 0.03
            gz = rng.uniform(-0.12, 0.18)
            gch = rng.choice(("/", "\\", "'", "|", ","))
            pts.append((gx, gy, gz, gch, clamp(0.55 + 0.35 * u, 0.3, 0.95), True, 0.35 + u * 0.35))

    return pts


# ---------------------------------------------------------------------------
# 3D Lush Sakura Canopy Clusters (Volume Clouds with Directional Moonlight)
# ---------------------------------------------------------------------------
# Each cluster point: (x, y, z, nx, ny, nz, ao, pal_idx, thresh, sway_w, phase)
ClusterPt = tuple[float, float, float, float, float, float, float, int, float, float, float]


def build_blossom_clusters(rng: random.Random) -> tuple[list[ClusterPt], list[tuple[float, float, float, float]]]:
    """
    Create ~22 layered 3D sakura canopy clouds nestled along the upper and outer
    sides of the boughs, leaving graceful airy gaps where dark wood peeks through.
    Also returns emitter anchors for falling petals.
    """
    # (cx, cy, cz, rx, ry, rz, pal_idx, bloom_start, sway_w, phase, density)
    cluster_defs = [
        # High Crown Canopy (top center & toward moon)
        (-0.26, 1.15,  0.08, 0.34, 0.18, 0.20, 1, 1.65, 1.05, 2.7, 92),
        ( 0.16, 1.04, -0.08, 0.36, 0.19, 0.22, 0, 1.75, 0.98, 1.4, 98),
        ( 0.46, 0.95, -0.05, 0.28, 0.16, 0.17, 4, 1.95, 0.95, 1.2, 78),
        (-0.68, 1.02,  0.06, 0.35, 0.18, 0.20, 3, 1.55, 0.98, 1.9, 92),

        # Left Canopy Arc (balancing silhouette)
        (-1.04, 0.88,  0.08, 0.34, 0.19, 0.20, 1, 1.45, 0.90, 3.6, 88),
        (-1.38, 0.66,  0.03, 0.32, 0.18, 0.18, 0, 1.60, 0.84, 2.3, 86),
        (-1.14, 0.52,  0.10, 0.28, 0.15, 0.18, 2, 1.50, 0.72, 2.5, 74),
        (-1.42, 0.06,  0.16, 0.26, 0.14, 0.16, 3, 1.85, 0.74, 4.8, 66),

        # Mid Crown & Bridge (around central trunk arch)
        (-0.56, 0.68,  0.12, 0.32, 0.17, 0.20, 4, 1.38, 0.68, 0.8, 84),
        (-0.12, 0.70,  0.06, 0.34, 0.18, 0.20, 2, 1.48, 0.62, 0.5, 88),
        ( 0.36, 0.60,  0.28, 0.32, 0.17, 0.20, 1, 1.82, 0.96, 4.4, 86),

        # Grand East Overhanging Bough (framing the moon & overhanging pond)
        ( 0.54, 0.62,  0.04, 0.30, 0.16, 0.18, 0, 1.90, 0.88, 0.9, 82),
        ( 0.74, 0.57, -0.04, 0.22, 0.12, 0.14, 4, 2.15, 1.08, 0.9, 58),
        ( 0.86, 0.44,  0.14, 0.32, 0.16, 0.18, 1, 2.05, 0.96, 0.6, 86),
        ( 1.22, 0.26,  0.10, 0.30, 0.16, 0.18, 3, 2.25, 1.12, 0.7, 82),
        ( 1.08, -0.04, 0.12, 0.24, 0.14, 0.15, 4, 2.40, 1.20, 5.2, 62),

        # Foreground Depth Layer (+Z closest to viewer)
        ( 0.12, 0.30,  0.40, 0.30, 0.16, 0.18, 1, 1.88, 0.84, 3.1, 82),
        ( 0.52, 0.10,  0.42, 0.28, 0.15, 0.17, 0, 2.12, 0.94, 3.2, 76),
        (-0.34, 0.42,  0.28, 0.26, 0.15, 0.16, 3, 1.68, 0.64, 3.0, 68),

        # Background Depth Layer (-Z behind trunk for lush volume)
        (-0.18, 0.76, -0.32, 0.34, 0.18, 0.18, 2, 1.70, 0.78, 4.0, 78),
        ( 0.28, 0.78, -0.38, 0.34, 0.18, 0.18, 0, 1.98, 0.86, 4.1, 78),
        (-0.74, 0.64, -0.26, 0.30, 0.16, 0.18, 2, 1.58, 0.70, 3.9, 70),
    ]

    pts: list[ClusterPt] = []
    emitters: list[tuple[float, float, float, float]] = []

    golden_angle = math.pi * (3.0 - math.sqrt(5.0))

    for cx, cy, cz, rx, ry, rz, pal_idx, b_start, sw_w, phase, count in cluster_defs:
        emitters.append((cx, cy - ry * 0.4, cz, b_start + 0.8))

        # 3 sub-lobes per cluster so clouds look organic, pillowy, not oval blobs
        sub_lobes = [
            (0.0, 0.0, 0.0, 1.0, 1.0, 1.0),
            (-rx * 0.42, -ry * 0.12, rz * 0.18, 0.66, 0.72, 0.72),
            ( rx * 0.44,  ry * 0.10, -rz * 0.16, 0.68, 0.74, 0.70),
        ]

        for i in range(count):
            lobe_idx = 0 if i < int(count * 0.54) else (1 if i % 2 == 0 else 2)
            ox, oy, oz, sx, sy, sz_l = sub_lobes[lobe_idx]

            # Fibonacci sphere surface + slight radial jitter for soft airy edges
            u = (i + 0.5) / count
            phi = math.acos(1.0 - 2.0 * u)
            theta = golden_angle * i + phase
            shell = rng.uniform(0.68, 1.04)

            nx = math.sin(phi) * math.cos(theta)
            ny = math.cos(phi)
            nz = math.sin(phi) * math.sin(theta)

            px = cx + ox + nx * rx * sx * shell
            py = cy + oy + ny * ry * sy * shell
            pz = cz + oz + nz * rz * sz_l * shell

            # Underside occlusion + outer moonlight puffiness
            ao = clamp(0.46 + 0.54 * (0.5 + 0.5 * ny) * (0.75 + 0.25 * shell), 0.28, 1.0)
            p_pal = pal_idx if rng.random() < 0.72 else ((pal_idx + rng.choice((1, 4))) % 5)
            thresh = b_start + rng.uniform(0.0, 1.15)
            pts.append((px, py, pz, nx, ny, nz, ao, p_pal, thresh, sw_w, phase))

    return pts, emitters


# ---------------------------------------------------------------------------
# Precomputed 12-Stage Sculpted 3D 5-Petal Hero Sakura Blossoms
# ---------------------------------------------------------------------------
BLOOM_STAGES = 12

# Stage point: (px, py, pz, nx, ny, nz, v, is_stamen)
HeroStagePt = tuple[float, float, float, float, float, float, float, bool]


def build_sakura_stage_cache() -> list[list[HeroStagePt]]:
    """
    Build iconic 5-petal sakura blossoms with the signature outer V-notch
    and warm glowing stamen center across 12 smooth unfurling bloom stages.
    """
    stages: list[list[HeroStagePt]] = []
    v_steps = 6
    u_steps = 5

    for st in range(BLOOM_STAGES):
        open_f = st / (BLOOM_STAGES - 1)
        pts: list[HeroStagePt] = []

        # Tiny glowing stamen cluster at center
        pts.append((0.0, 0.0, 0.14, 0.0, 0.0, 1.0, 0.0, True))
        if open_f > 0.35:
            for k in range(5):
                ang = k * (TAU / 5.0) + 0.31
                sr = 0.18 * (0.4 + 0.6 * open_f)
                pts.append((math.cos(ang) * sr, math.sin(ang) * sr, 0.12, 0.0, 0.0, 1.0, 0.15, True))

        # 5 notched sakura petals arranged around the flower face
        for p in range(5):
            base_ang = p * (TAU / 5.0) + 0.18
            cb, sb = math.cos(base_ang), math.sin(base_ang)
            tx, ty = -sb, cb

            for iv in range(v_steps):
                v = (iv + 0.5) / v_steps  # 0 (center) -> 1 (tip)
                # Broad rounded heart-shaped sakura petal profile
                width = (math.sin(math.pi * (v ** 0.72)) ** 0.72) * (0.34 + 0.14 * open_f)
                cup_tilt = lerp(0.85, 0.18, open_f)  # cupped when bud, opens wide

                for iu in range(u_steps):
                    u = -1.0 + 2.0 * (iu / (u_steps - 1))
                    # Classic sakura V-notch carved into outer tip center
                    if v > 0.78 and abs(u) < 0.22:
                        continue
                    notch_pull = 0.14 * (v ** 3.0) * math.exp(-((u / 0.36) ** 2))
                    rad = (0.16 + 0.84 * v - notch_pull) * (0.42 + 0.58 * open_f)

                    lx = cb * rad + tx * (u * width)
                    ly = sb * rad + ty * (u * width)
                    lz = (v ** 1.35) * cup_tilt * 0.55 - 0.06 * (u * u)

                    # Outward petal normal
                    nx = cb * (0.28 + 0.35 * cup_tilt) + tx * (u * 0.25)
                    ny = sb * (0.28 + 0.35 * cup_tilt) + ty * (u * 0.25)
                    nz = 0.86 - 0.25 * cup_tilt
                    nlen = math.sqrt(nx * nx + ny * ny + nz * nz) + 1e-6
                    pts.append((lx, ly, lz, nx / nlen, ny / nlen, nz / nlen, v, False))

        stages.append(pts)
    return stages


class HeroBlossomSpec:
    __slots__ = ("x", "y", "z", "rx", "ry", "rz", "size", "palette", "open_start", "open_dur", "sway_w", "phase")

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
        sway_w: float,
        phase: float,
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
        self.sway_w = sway_w
        self.phase = phase


def build_hero_blossoms() -> list[HeroBlossomSpec]:
    """
    18 sculpted 5-petal sakura blossoms perched on foreground and moon-framing
    twig tips so the viewer sees unmistakable cherry blossom silhouettes up close.
    """
    raw = [
        # (x, y, z, rx, ry, rz, size, pal, order, sway_w, phase)
        # Framing the moon on upper-right & grand east bough
        ( 0.54,  0.94,  0.04,  0.14, -0.22,  0.12, 0.165, 1,  4, 0.96, 1.2),
        ( 0.80,  0.57,  0.05,  0.10, -0.26, -0.18, 0.155, 4,  8, 1.08, 0.9),
        ( 1.20,  0.24,  0.16,  0.18, -0.18,  0.24, 0.170, 1, 11, 1.12, 0.7),
        ( 1.07, -0.06,  0.16,  0.22, -0.12, -0.20, 0.155, 3, 14, 1.20, 5.2),
        ( 0.84,  0.42,  0.22,  0.12, -0.10,  0.34, 0.165, 0,  7, 0.96, 0.6),

        # Foreground sweeping bough (closest & crispest focal blossoms!)
        ( 0.50,  0.07,  0.48,  0.16, -0.14,  0.15, 0.180, 1,  5, 0.94, 3.2),
        ( 0.16,  0.26,  0.46,  0.12,  0.08, -0.22, 0.185, 4,  2, 0.84, 3.1),
        ( 0.42,  0.54,  0.36,  0.14, -0.08,  0.28, 0.175, 0,  6, 0.98, 4.4),
        (-0.26,  0.38,  0.34,  0.15,  0.18, -0.14, 0.170, 3,  1, 0.66, 3.0),

        # Crown & arch crest
        (-0.22,  1.16,  0.15,  0.10,  0.12,  0.08, 0.170, 1,  3, 1.06, 2.7),
        ( 0.18,  1.02,  0.08,  0.12, -0.14, -0.16, 0.165, 4,  9, 0.98, 1.4),
        (-0.68,  1.01,  0.14,  0.12,  0.22,  0.26, 0.165, 0,  0, 0.98, 1.9),
        (-0.52,  0.66,  0.22,  0.18,  0.16, -0.28, 0.165, 2, 10, 0.68, 0.8),
        (-0.08,  0.68,  0.18,  0.14,  0.04,  0.20, 0.170, 1, 12, 0.64, 0.5),

        # Left balancing bough
        (-1.02,  0.90,  0.16,  0.14,  0.24, -0.12, 0.160, 4, 13, 0.92, 3.6),
        (-1.40,  0.63,  0.10,  0.16,  0.28,  0.18, 0.165, 1, 15, 0.84, 2.3),
        (-1.14,  0.48,  0.18,  0.18,  0.20, -0.24, 0.155, 3, 16, 0.72, 2.5),
        (-1.42,  0.03,  0.22,  0.20,  0.22,  0.14, 0.155, 0, 17, 0.74, 4.8),
    ]

    specs: list[HeroBlossomSpec] = []
    for x, y, z, rx, ry, rz, size, pal, order, sw_w, phase in raw:
        open_start = 1.65 + order * 0.20
        open_dur = 1.35
        specs.append(HeroBlossomSpec(x, y, z, rx, ry, rz, size, pal, open_start, open_dur, sw_w, phase))
    return specs


# ---------------------------------------------------------------------------
# Full Moon with Lunar Maria & Atmospheric Halo
# ---------------------------------------------------------------------------
def draw_full_moon(
    t: float,
    w: int,
    h: int,
    water_row: int,
    cx: float,
    cy: float,
    scale: float,
    scale_y: float,
    cam_yaw: float,
    theme: ThemeSpec,
    chars: list[str],
    colors: list[RGB],
    zbuf: list[float],
) -> None:
    """
    Render a luminous full moon with subtle crater texture (lunar maria) and
    soft atmospheric halo in the upper-right sky behind the sakura boughs.
    """
    fade = smoothstep(t / 1.5)
    if fade <= 0.02:
        return

    # Gentle distant sky parallax when rotating the 3D camera
    mx = cx + (1.10 - cam_yaw * 0.36) * scale
    my = cy - 0.88 * scale_y

    r_y = max(2.8, 0.35 * scale_y)
    aspect = scale / max(1e-4, scale_y)  # ~2.0 in terminal
    r_x = r_y * aspect
    halo_mult = 2.15

    row_min = max(0, int(my - r_y * halo_mult) - 1)
    row_max = min(water_row - 1, int(my + r_y * halo_mult) + 1)
    col_min = max(0, int(mx - r_x * halo_mult) - 1)
    col_max = min(w - 1, int(mx + r_x * halo_mult) + 1)

    ramp_max = len(MOON_RAMP) - 1
    pulse = 0.96 + 0.04 * math.sin(t * 0.95)

    for r in range(row_min, row_max + 1):
        dy = (r - my) / r_y
        dy2 = dy * dy
        row_start = r * w
        for c in range(col_min, col_max + 1):
            dx = (c - mx) / r_x
            d2 = dx * dx + dy2
            if d2 > halo_mult * halo_mult:
                continue

            idx = row_start + c
            if d2 <= 1.0:
                if zbuf[idx] > -5.0:
                    continue
                limb = math.sqrt(max(0.0, 1.0 - d2))
                # Deterministic organic lunar maria (seas & craters)
                m1 = math.sin(dx * 3.8 + dy * 2.2 + 0.6) * math.cos(dx * 2.4 - dy * 3.3)
                m2 = math.sin((dx + 0.35) * 6.2 - (dy - 0.20) * 5.1)
                maria = clamp(0.50 + 0.32 * m1 + 0.18 * m2, 0.0, 1.0)
                # Crater basins slightly darker on upper-left & mid-right
                basin = math.exp(-(((dx + 0.25) / 0.42) ** 2 + ((dy + 0.18) / 0.38) ** 2)) * 0.26
                basin += math.exp(-(((dx - 0.30) / 0.34) ** 2 + ((dy - 0.10) / 0.30) ** 2)) * 0.20

                lum = (0.58 + 0.42 * (limb ** 0.55)) * (0.86 + 0.18 * maria - basin) * pulse
                lum = clamp(lum, 0.18, 0.99)

                if lum < 0.62:
                    col = lerp_rgb(theme.moon_crater, theme.moon_mid, (lum - 0.18) / 0.44)
                else:
                    col = lerp_rgb(theme.moon_mid, theme.moon_hi, (lum - 0.62) / 0.38)

                ch = MOON_RAMP[int(lum * ramp_max)]
                chars[idx] = ch
                colors[idx] = scale_rgb(col, fade)
                zbuf[idx] = -5.0
            else:
                if zbuf[idx] > -7.5:
                    continue
                dist = math.sqrt(d2)
                h_norm = (halo_mult - dist) / (halo_mult - 1.0)
                glow = (h_norm ** 2.35) * fade * pulse
                if glow < 0.09:
                    continue
                # Airy stippled moon glow so it feels ethereal, not noisy
                checker = (c * 3 + r * 5) % 4
                if dist > 1.48 and checker != 0:
                    continue
                if dist > 1.18 and (c + r) % 2 == 1:
                    continue
                ch = ":" if glow > 0.52 else ("·" if glow > 0.26 else ".")
                chars[idx] = ch
                colors[idx] = scale_rgb(theme.moon_halo, glow * 0.78)
                zbuf[idx] = -7.5


# ---------------------------------------------------------------------------
# Twinkling Night Sky, Starburst Sparkles & Occasional Shooting Stars
# ---------------------------------------------------------------------------
class Starfield:
    def __init__(self, rng: random.Random) -> None:
        self.stars = []
        for _ in range(115):
            nx = rng.random()
            ny = rng.uniform(0.0, 0.72)  # Keep stars above the lake surface
            phase = rng.uniform(0.0, TAU)
            speed = rng.uniform(0.65, 2.1)
            ch = rng.choice((".", ".", ".", "·", "'", "+"))
            tint = rng.choice([(215, 218, 240), (248, 212, 232), (195, 212, 240)])
            self.stars.append((nx, ny, phase, speed, ch, tint))

        self.sparkles = [
            (0.08, 0.14, 0.4, 0.92, 3),
            (0.92, 0.12, 1.9, 0.85, 3),
            (0.32, 0.09, 3.2, 1.02, 3),
            (0.58, 0.11, 4.5, 0.90, 3),
            (0.06, 0.44, 1.2, 0.88, 3),
            (0.94, 0.46, 2.8, 0.96, 3),
        ]

        self.shooting_presets = [
            (0.14, 0.07,  0.34, 0.16, (255, 242, 250)),
            (0.64, 0.05, -0.34, 0.17, (224, 240, 255)),
            (0.42, 0.06,  0.32, 0.18, (255, 232, 244)),
            (0.84, 0.08, -0.32, 0.16, (238, 236, 255)),
        ]
        self.shoot_start = 6.8
        self.shoot_period = 11.8
        self.shoot_dur = 1.05

    def _draw_shooting_star(
        self,
        t: float,
        w: int,
        water_row: int,
        chars: list[str],
        colors: list[RGB],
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
        hy = (sy + dy * prog) * water_row

        vx = dx * w
        vy = dy * water_row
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
            if 0 <= cx < w and 0 <= cy < water_row:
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
        water_row: int,
        cam_yaw: float,
        chars: list[str],
        colors: list[RGB],
        zbuf: list[float],
    ) -> None:
        fade_in = smoothstep(t / 1.4)
        sky_shift = -cam_yaw * 0.08

        for nx, ny, phase, speed, ch, tint in self.stars:
            col = int(((nx + sky_shift) % 1.0) * w)
            row = int(ny * water_row)
            if 0 <= col < w and 0 <= row < water_row:
                idx = row * w + col
                if zbuf[idx] > -9.0:
                    continue
                twinkle = (0.20 + 0.80 * (0.5 + 0.5 * math.sin(t * speed + phase))) * fade_in
                if twinkle > 0.24:
                    chars[idx] = ch
                    colors[idx] = scale_rgb(tint, twinkle * 0.76)
                    zbuf[idx] = -9.5

        for nx, ny, phase, speed, max_r in self.sparkles:
            pulse = 0.5 + 0.5 * math.sin(t * speed + phase)
            intensity = (0.16 + 0.84 * (pulse * pulse)) * fade_in
            if intensity < 0.16:
                continue
            cx = int(((nx + sky_shift) % 1.0) * w)
            cy = int(ny * water_row)
            r_now = int(round(1 + (max_r - 1) * intensity))

            if 0 <= cx < w and 0 <= cy < water_row:
                idx = cy * w + cx
                if zbuf[idx] <= -9.0:
                    chars[idx] = "*" if intensity > 0.50 else "+"
                    colors[idx] = scale_rgb((248, 240, 255), min(1.0, intensity * 1.02))
                    zbuf[idx] = -9.2

            for step in range(1, r_now + 1):
                falloff = (1.0 - step / (r_now + 0.9)) * intensity
                if falloff < 0.14:
                    continue
                ray_col = scale_rgb((218, 214, 238), falloff * 0.78)
                for sx in (-step * 2, step * 2):
                    x = cx + sx
                    if 0 <= x < w and 0 <= cy < water_row:
                        idx = cy * w + x
                        if zbuf[idx] <= -9.0:
                            chars[idx] = "-" if step < r_now else "."
                            colors[idx] = ray_col
                            zbuf[idx] = -9.3
                for sy in (-step, step):
                    y = cy + sy
                    if 0 <= cx < w and 0 <= y < water_row:
                        idx = y * w + cx
                        if zbuf[idx] <= -9.0:
                            chars[idx] = "|" if step < r_now else "."
                            colors[idx] = ray_col
                            zbuf[idx] = -9.3

        self._draw_shooting_star(t, w, water_row, chars, colors, zbuf)


# ---------------------------------------------------------------------------
# Golden Fireflies Drifting Over the Pond & Around the Sakura Boughs
# ---------------------------------------------------------------------------
class Fireflies:
    def __init__(self, rng: random.Random) -> None:
        self.motes = []
        for _ in range(16):
            angle0 = rng.uniform(0.0, TAU)
            ang_speed = rng.uniform(0.16, 0.38) * rng.choice((-1.0, 1.0))
            radius = rng.uniform(0.45, 1.50)
            y0 = rng.uniform(WATER_Y + 0.08, 1.15)
            y_speed = rng.uniform(0.04, 0.11)
            pulse_phase = rng.uniform(0.0, TAU)
            pulse_speed = rng.uniform(1.5, 3.2)
            wobble_phase = rng.uniform(0.0, TAU)
            warm_shift = rng.uniform(0.88, 1.08)
            self.motes.append((angle0, ang_speed, radius, y0, y_speed, pulse_phase, pulse_speed, wobble_phase, warm_shift))

    def active_motes(
        self,
        t: float,
        wind_sway: float,
        base_col: RGB,
    ) -> list[tuple[float, float, float, str, RGB]]:
        fade_in = smoothstep((t - 2.2) / 2.2)
        if fade_in <= 0.02:
            return []

        out: list[tuple[float, float, float, str, RGB]] = []
        y_min, y_max = WATER_Y + 0.06, 1.22
        y_span = y_max - y_min

        for angle0, ang_speed, radius, y0, y_speed, p_phase, p_speed, w_phase, w_shift in self.motes:
            y = y_min + ((y0 - y_min + t * y_speed) % y_span)
            y_norm = (y - y_min) / y_span
            edge_fade = smoothstep(y_norm / 0.14) * smoothstep((1.0 - y_norm) / 0.18)

            ang = angle0 + t * ang_speed
            rad = radius + 0.14 * math.sin(t * 0.85 + w_phase)
            wx = math.cos(ang) * rad + wind_sway * (1.1 + 0.5 * y_norm)
            wz = math.sin(ang) * (rad * 0.45) + 0.06
            wy = y + 0.04 * math.sin(t * 1.35 + w_phase)

            glow = (0.16 + 0.84 * ((0.5 + 0.5 * math.sin(t * p_speed + p_phase)) ** 1.8)) * fade_in * edge_fade
            if glow < 0.14:
                continue

            if glow > 0.78:
                ch = "*"
            elif glow > 0.54:
                ch = "+"
            elif glow > 0.34:
                ch = "·"
            else:
                ch = "."
            out.append((wx, wy, wz, ch, scale_rgb(base_col, min(1.0, glow * w_shift))))

        return out


# ---------------------------------------------------------------------------
# Optional Floating Sky Lanterns (--lanterns / toggle with 'l')
# ---------------------------------------------------------------------------
class FloatingLanterns:
    """Warm Japanese paper lanterns drifting upward in 3D & reflecting on the pond."""

    def __init__(self, rng: random.Random) -> None:
        self.t_start = 2.6
        self.period = 11.5
        self.count = 6
        lanes = [-1.42, 0.72, 1.32, -1.16, 0.34, 1.48]
        self.seeds = [
            (
                lanes[i % len(lanes)] + rng.uniform(-0.12, 0.12),
                rng.uniform(WATER_Y + 0.08, -0.02),
                rng.uniform(-0.55, 0.34),
                rng.uniform(0.0, TAU),
                rng.uniform(0.8, 1.35),
                rng.uniform(0.10, 0.15),
            )
            for i in range(self.count)
        ]

    def active_lanterns(
        self,
        t: float,
        wind_sway: float,
    ) -> list[tuple[float, float, float, float, float]]:
        out: list[tuple[float, float, float, float, float]] = []
        for k, (bx, by, bz, ph, freq, rise) in enumerate(self.seeds):
            since = t - self.t_start - k * (self.period / self.count)
            if since < 0.0:
                continue
            age = since % self.period
            fade = smoothstep(age / 0.95) * smoothstep((self.period - age) / 1.45)
            if fade <= 0.05:
                continue
            wx = bx + 0.12 * math.sin(age * freq + ph) + wind_sway * (0.75 + 0.22 * age)
            wy = by + rise * age
            wz = bz + 0.07 * math.cos(age * 0.9 + ph)
            flicker = 0.86 + 0.14 * math.sin(t * 5.2 + ph * 2.0)
            out.append((wx, wy, wz, fade, flicker))
        return out


# ---------------------------------------------------------------------------
# Falling Sakura Petals / Momiji Leaves / Winter Snow + Pond Ripples
# ---------------------------------------------------------------------------
SAKURA_POSES = [("(", ")"), ("/", "'"), ("~", ","), ("\\", "."), (")", "("), (",", "'")]
AUTUMN_POSES = [("*", " "), ("\\", "/"), ("~", ","), ("/", "\\"), ("v", "'"), ("*", ".")]
WINTER_POSES = [("*", " "), ("+", " "), ("·", " "), (".", " "), ("*", " "), ("·", " ")]
FALL_TURN = [0, 1, 2, 3, 4, 3, 2, 1]


class FallingPetals:
    def __init__(self, emitters: list[tuple[float, float, float, float]], rng: random.Random) -> None:
        self.emitters = emitters
        self.t_start = 2.6
        self.period = 6.8
        self.count = 14
        self.seeds = [
            (
                rng.randrange(len(emitters)),
                rng.uniform(0.0, TAU),
                rng.uniform(0.0, 1.0),
                rng.uniform(0.0, TAU),
                rng.uniform(0.65, 1.35),
                rng.uniform(-0.14, 0.24),
                rng.uniform(0.0, TAU),
                rng.randrange(5),
            )
            for _ in range(self.count)
        ]

        # Extra gust-triggered flurry petals (hanafubuki!)
        self.gust_seeds = [
            (
                rng.randrange(len(emitters)),
                rng.uniform(0.0, TAU),
                rng.uniform(0.0, 0.75),
                rng.uniform(0.0, TAU),
                rng.uniform(0.85, 1.55),
                rng.uniform(-0.18, 0.28),
                rng.uniform(0.0, TAU),
                rng.randrange(5),
            )
            for _ in range(18)
        ]

    def active_petals_and_ripples(
        self,
        t: float,
        wind_sway: float,
        blossom_palettes: list[PaletteTriplet],
        theme_name: str,
        manual_gusts: list[tuple[float, float]] | None = None,
    ) -> tuple[
        list[tuple[float, float, float, str, str, RGB]],
        list[tuple[float, float, float, RGB]],
    ]:
        """
        Return:
          - petals: [(wx, wy, wz, c1, c2, rgb), ...]
          - ripples: [(wx, wz, age_since_splash, rgb), ...] on the water surface
        """
        petals: list[tuple[float, float, float, str, str, RGB]] = []
        ripples: list[tuple[float, float, float, RGB]] = []

        if theme_name == "winter":
            poses = WINTER_POSES
        elif theme_name == "autumn":
            poses = AUTUMN_POSES
        else:
            poses = SAKURA_POSES

        def process_particle(
            sx: float,
            sy: float,
            sz: float,
            age: float,
            life: float,
            dx: float,
            dy: float,
            dz: float,
            spin_rate: float,
            e: float,
            pal_idx: int,
            fade_in_dur: float,
        ) -> None:
            wx = sx + dx
            wy = sy + dy
            wz = sz + dz
            base_col = blossom_palettes[pal_idx % len(blossom_palettes)][1]
            hi_col = blossom_palettes[pal_idx % len(blossom_palettes)][2]
            col_pick = lerp_rgb(base_col, hi_col, 0.38 if theme_name == "winter" else 0.25)

            if wy <= WATER_Y:
                # Estimate how long ago the petal touched the pond to animate a ripple
                depth_below = WATER_Y - wy
                splash_age = depth_below / 0.26
                if 0.0 <= splash_age < 1.55 and wx > -0.45:
                    ripples.append((wx, wz, splash_age, col_pick))
                return

            fade = smoothstep(age / fade_in_dur) * smoothstep((life - age) / 0.85)
            if fade <= 0.05:
                return
            pose_idx = FALL_TURN[int(age * spin_rate + e * 6.0) % len(FALL_TURN)]
            c1, c2 = poses[pose_idx]
            petals.append((wx, wy, wz, c1, c2, scale_rgb(col_pick, 0.58 + 0.48 * fade)))

        # 1. Steady ambient falling sakura petals
        for k, (em_idx, ang, c, d, e, f, g, pal_idx) in enumerate(self.seeds):
            since = t - self.t_start - k * (self.period / self.count)
            if since < 0.0:
                continue
            age = since % self.period
            ex, ey, ez, ready_t = self.emitters[em_idx]
            if t < ready_t:
                continue

            sx = ex + math.cos(ang) * 0.22
            sy = ey + 0.08 * math.sin(ang)
            sz = ez + math.sin(ang) * 0.14

            dx = 0.24 * (c - 0.35) * age + 0.12 * math.sin(age * 1.6 + d) + wind_sway * (1.1 + 0.38 * age)
            dy = -0.21 * age - 0.015 * (age * age)
            dz = 0.08 * age * f + 0.04 * math.cos(age * 1.2 + g)
            process_particle(sx, sy, sz, age, self.period, dx, dy, dz, 2.5 + 2.0 * e, e, pal_idx, 0.42)

        # 2. Periodic wind-gust flurry
        cycle_idx, local_t, _, g_dir = gust_state(t)
        if cycle_idx >= 0:
            flurry_life = 4.9
            for k, (em_idx, ang, delay, d, e, f, g, pal_idx) in enumerate(self.gust_seeds[:11]):
                age = local_t - (0.28 + delay)
                if age <= 0.0 or age >= flurry_life:
                    continue
                ex, ey, ez, ready_t = self.emitters[(em_idx + cycle_idx * 3 + k) % len(self.emitters)]
                if t < ready_t:
                    continue

                sx = ex + math.cos(ang) * 0.20
                sy = ey + 0.06
                sz = ez + math.sin(ang) * 0.14

                dx = g_dir * (0.42 * age + 0.065 * age * age) + 0.14 * math.sin(age * 2.4 + d)
                dy = 0.09 * math.sin(min(age, 1.4) * 1.9) - 0.20 * age - 0.016 * (age * age)
                dz = 0.11 * age * f + 0.06 * math.cos(age * 1.7 + g)
                process_particle(sx, sy, sz, age, flurry_life, dx, dy, dz, 3.4 + 2.2 * e, e, pal_idx, 0.28)

        # 3. Interactive Spacebar / click hanafubuki petal storm!
        if manual_gusts:
            flurry_life = 4.8
            for g_idx, (gs_t, m_dir) in enumerate(manual_gusts):
                for k, (em_idx, ang, delay, d, e, f, g, pal_idx) in enumerate(self.gust_seeds):
                    age = (t - gs_t) - (0.05 + delay * 0.65)
                    if age <= 0.0 or age >= flurry_life:
                        continue
                    ex, ey, ez, ready_t = self.emitters[(em_idx + g_idx * 5 + k * 2) % len(self.emitters)]
                    if t < ready_t - 0.4:
                        continue

                    sx = ex + math.cos(ang + g_idx) * 0.24
                    sy = ey + 0.08
                    sz = ez + math.sin(ang + g_idx) * 0.16

                    dx = m_dir * (0.50 * age + 0.075 * age * age) + 0.16 * math.sin(age * 2.7 + d)
                    dy = 0.11 * math.sin(min(age, 1.2) * 2.2) - 0.19 * age - 0.018 * (age * age)
                    dz = 0.12 * age * f + 0.06 * math.cos(age * 1.9 + g)
                    process_particle(sx, sy, sz, age, flurry_life, dx, dy, dz, 3.8 + 2.3 * e, e, pal_idx, 0.20)

        return petals, ripples


# ---------------------------------------------------------------------------
# Shimmering Real-Time Lake Reflection Pass
# ---------------------------------------------------------------------------
def draw_lake_reflection(
    t: float,
    w: int,
    h: int,
    water_row: int,
    bank_end_col: int,
    gust_strength: float,
    theme: ThemeSpec,
    ripples: list[tuple[int, int, float, RGB]],
    chars: list[str],
    colors: list[RGB],
) -> None:
    """
    Mirror the scene above water_row into a rippling nocturnal pond, reflecting
    the full moon, pink sakura canopy, gnarled trunk, and floating lanterns in
    real time, plus expanding concentric ripples where fallen petals touch down.
    """
    if water_row >= h - 1:
        return

    water_h = h - water_row
    # Subtle water horizon shimmer line to the right of the mossy bank
    h_start = max(0, bank_end_col - 2)
    row_base = water_row * w
    for c in range(h_start, w):
        idx = row_base + c
        if chars[idx] == " ":
            wave_v = 0.5 + 0.5 * math.sin(t * 1.9 + c * 0.35)
            if wave_v > 0.38:
                chars[idx] = "~" if wave_v > 0.72 else "-"
                colors[idx] = scale_rgb(theme.water_base, 0.85 + 0.55 * wave_v)

    chop = 1.0 + 0.55 * gust_strength
    fade_in = smoothstep(t / 1.4)

    for r in range(water_row + 1, h):
        dr = r - water_row
        depth = dr / max(1, water_h)
        src_r = water_row - int(dr * 1.18)
        row_start = r * w

        # Horizontal ripple displacement grows gently with depth
        wave_base = (0.9 + 2.8 * depth) * chop * math.sin(t * 2.15 - dr * 0.88)
        wave_fine = (0.45 + 1.15 * depth) * chop * math.sin(t * 3.65 + dr * 1.45)

        for c in range(w):
            # Leftmost edge right under the mossy bank is deep shadow
            if dr <= 2 and c < bank_end_col - 4:
                continue

            idx = row_start + c
            if 0 <= src_r < water_row:
                local_wave = wave_base + wave_fine * math.cos(c * 0.17 + t * 1.4)
                src_c = c + int(round(local_wave))
                if 0 <= src_c < w:
                    src_idx = src_r * w + src_c
                    src_ch = chars[src_idx]
                    if src_ch != " ":
                        src_col = colors[src_idx]
                        bright = (src_col[0] + src_col[1] + src_col[2]) / 765.0
                        shimmer = 0.72 + 0.28 * math.sin(t * 3.1 + dr * 1.7 + c * 0.24)
                        atten = (0.56 - 0.28 * depth) * shimmer
                        tinted = lerp_rgb(src_col, theme.water_tint, 0.26 + 0.20 * depth)
                        final_col = scale_rgb(tinted, atten)

                        # Choose water-shimmer glyph based on reflected luminance
                        if bright > 0.72:
                            rch = "=" if (c + dr) % 3 != 0 else "~"
                        elif bright > 0.44:
                            rch = "~" if (c + dr) % 2 == 0 else "-"
                        elif bright > 0.22:
                            rch = "-" if (c + dr) % 3 != 0 else "·"
                        else:
                            rch = "."
                        chars[idx] = rch
                        colors[idx] = final_col
                        continue

            # Subtle dark nocturnal lake surface glints where nothing reflects
            glint = math.sin(c * 0.27 + t * 1.15 + dr * 1.35) * math.cos(c * 0.13 - t * 0.85 + dr * 0.7)
            if glint > 0.68 and fade_in > 0.1:
                g_str = ((glint - 0.68) / 0.32) * (0.65 - 0.30 * depth) * fade_in
                chars[idx] = "~" if g_str > 0.34 else "-"
                colors[idx] = scale_rgb(theme.water_base, 0.75 + 0.95 * g_str)

    # Expanding concentric ripples where fallen petals kiss the water surface
    for rcol, rrow, age, r_col in ripples:
        if rrow <= water_row or rrow >= h - 1:
            continue
        p = age / 1.55
        fade = smoothstep(p / 0.18) * (1.0 - smoothstep((p - 0.35) / 0.65))
        if fade <= 0.08:
            continue
        rad = int(round(1 + p * 4.5))
        col_draw = scale_rgb(lerp_rgb(r_col, theme.water_tint, 0.40), fade * 0.92)
        for sx, ch in ((-rad, "("), (rad, ")")):
            x = rcol + sx
            if 0 <= x < w:
                idx = rrow * w + x
                chars[idx] = ch
                colors[idx] = col_draw
        if rad >= 2:
            for sx in (-rad + 1, rad - 1):
                x = rcol + sx
                if 0 <= x < w:
                    idx = rrow * w + x
                    chars[idx] = "~" if p < 0.5 else "-"
                    colors[idx] = scale_rgb(col_draw, 0.72)


# ---------------------------------------------------------------------------
# Main Scene Renderer
# ---------------------------------------------------------------------------
class SakuraMoonlightScene:
    def __init__(
        self,
        message: str,
        lanterns: bool = False,
        theme: str = DEFAULT_THEME,
        show_hud: bool = True,
    ) -> None:
        self.lanterns_enabled = lanterns
        self.messages = [part.strip() for part in message.split("|") if part.strip()]
        self.message = self.messages[0] if self.messages else ""

        # Theme & smooth full-scene crossfade state
        self.theme_idx = THEME_ORDER.index(theme) if theme in THEME_ORDER else 0
        self._prev_theme: ThemeSpec = THEMES[THEME_ORDER[self.theme_idx]]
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

        self.rng = random.Random(77)
        self.bark = build_tree_bark()
        self.shore = build_shoreline(self.rng)
        self.clusters, emitters = build_blossom_clusters(self.rng)
        self.hero_stages = build_sakura_stage_cache()
        self.hero_blossoms = build_hero_blossoms()
        self.starfield = Starfield(self.rng)
        self.fireflies = Fireflies(self.rng)
        self.lanterns = FloatingLanterns(self.rng)
        self.falling = FallingPetals(emitters, self.rng)

    @property
    def theme_name(self) -> str:
        return THEME_ORDER[self.theme_idx]

    def _current_theme(self, t: float) -> ThemeSpec:
        target = THEMES[self.theme_name]
        blend = smoothstep((t - self._theme_blend_start) / self._theme_blend_dur)
        return lerp_theme(self._prev_theme, target, blend)

    def _notify(self, text: str, t: float, dur: float = 2.0) -> None:
        self._status_text = text
        self._status_until = t + dur

    def cycle_theme(self, t: float) -> None:
        self._prev_theme = self._current_theme(t)
        self.theme_idx = (self.theme_idx + 1) % len(THEME_ORDER)
        self._theme_blend_start = t
        self._notify(f"theme: {self.theme_name}", t)

    def toggle_lanterns(self, t: float) -> None:
        self.lanterns_enabled = not self.lanterns_enabled
        self._notify("lanterns on" if self.lanterns_enabled else "lanterns off", t, dur=1.5)

    def trigger_gust(self, t: float) -> None:
        self._gust_counter += 1
        m_dir = 1.0 if (self._gust_counter % 3 != 0) else -0.82
        self.manual_gusts.append((t, m_dir))
        self.manual_gusts = [(gs, gd) for gs, gd in self.manual_gusts if (t - gs) < 5.4]
        self._notify("hanafubuki ~", t, dur=1.5)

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
        self._prev_theme = THEMES[self.theme_name]
        self._last_t = None
        self._status_until = -1.0

    def _active_caption(self, t: float) -> tuple[str, float, int]:
        if not self.messages or t < 4.2:
            return ("", 0.0, 0)

        elapsed = t - 4.2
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
        if self._last_t is None or t < self._last_t:
            dt = 1.0 / 30.0
        else:
            dt = clamp(t - self._last_t, 0.001, 0.25)
        self._last_t = t

        yaw_ease = 1.0 - math.exp(-dt * 8.5)
        self.user_yaw = lerp(self.user_yaw, self.user_yaw_target, yaw_ease)

        hud_target = 1.0 if self.show_hud else 0.0
        self._hud_alpha = lerp(self._hud_alpha, hud_target, 1.0 - math.exp(-dt * 10.0))

        if self.manual_gusts:
            self.manual_gusts = [(gs, gd) for gs, gd in self.manual_gusts if (t - gs) < 5.4]

        theme = self._current_theme(t)
        active_blossoms = theme.blossoms

        size = width * height
        chars = [" "] * size
        colors: list[RGB] = [(0, 0, 0)] * size
        zbuf = [-1e9] * size

        scale_h = (height - 4) / 1.56
        scale_w = (width - 4) / 3.45
        scale = max(8.0, min(scale_h, scale_w))
        scale_y = scale * 0.50
        cx = width * 0.50
        cy = height * 0.54

        water_row = max(4, min(height - 4, int(cy - WATER_Y * scale_y + 0.5)))

        # Organic breeze + periodic & interactive wind gusts
        global_sway, gust_strength, gust_dir = wind_at(t, self.manual_gusts)

        # Gentle 3D camera orbit + manual rotation & subtle perspective
        orbit_fade = smoothstep(t / 2.4) if self.auto_orbit else 0.0
        auto_yaw = (0.135 * math.sin(t * 0.30) + 0.028 * math.sin(t * 0.67)) * orbit_fade
        cam_yaw = clamp(auto_yaw + self.user_yaw, -0.58, 0.58)
        cam_pitch = 0.028 * math.sin(t * 0.23 + 0.7) * orbit_fade
        cyaw, syaw = math.cos(cam_yaw), math.sin(cam_yaw)
        cpitch, spitch = math.cos(cam_pitch), math.sin(cam_pitch)

        # Transform view-space key light into world space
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
            rz_c = -1.6 if rz < -1.6 else (1.6 if rz > 1.6 else rz)
            persp = 1.0 / (1.0 - rz_c * 0.082)
            scol = int(cx + rx * persp * scale + 0.5)
            srow = int(cy - ry * persp * scale_y + 0.5)
            return (scol, srow, rz)

        def plot(wx: float, wy: float, wz: float, ch: str, col: RGB, z_bias: float = 0.0) -> None:
            scol, srow, rz = project(wx, wy, wz)
            if 0 <= scol < width and 0 <= srow < height:
                idx = srow * width + scol
                z_val = rz + z_bias
                if z_val > zbuf[idx]:
                    zbuf[idx] = z_val
                    chars[idx] = ch
                    colors[idx] = col

        # 1. Mossy Left Shoreline Bank
        m_dark, m_mid, m_hi = theme.moss
        bank_end_col, _, _ = project(-0.32, WATER_Y, 0.0)
        for sx, sy, sz, sch, shade, is_grass, thresh in self.shore:
            vis = smoothstep((t - thresh) / 0.65)
            if vis <= 0.04:
                continue
            gx = sx + (global_sway * 0.45 if is_grass else 0.0)
            if shade < 0.55:
                col = lerp_rgb(m_dark, m_mid, shade / 0.55)
            else:
                col = lerp_rgb(m_mid, m_hi, (shade - 0.55) / 0.45)
            plot(gx, sy, sz, sch, scale_rgb(col, vis), z_bias=0.05)

        # 2. Sculpted 3D Sakura Trunk, Roots, Boughs & Twigs
        b_dark, b_mid, b_rim = theme.bark
        bark_max = len(BARK_RAMP) - 1
        flutter_amp = 0.008 + 0.014 * gust_strength
        flutter_freq = 1.6 + 2.4 * gust_strength

        for bx, by, bz, nx, ny, nz, grain, thresh, sway_w, phase in self.bark:
            vis = smoothstep((t - thresh) / 0.42)
            if vis <= 0.04:
                continue
            sw_x = (global_sway * 0.95 + flutter_amp * math.sin(t * flutter_freq + phase)) * sway_w
            sw_y = -abs(sw_x) * 0.16
            scol, srow, rz = project(bx + sw_x, by + sw_y, bz)
            if 0 <= scol < width and 0 <= srow < water_row + 1:
                idx = srow * width + scol
                if rz > zbuf[idx]:
                    zbuf[idx] = rz
                    ndotl = nx * lx + ny * ly + nz * lz
                    if ndotl < 0.0:
                        ndotl = 0.0
                    # Moonlit silver rim on right/upper edges of the bark
                    rim = max(0.0, nx * 0.65 + ny * 0.55) ** 2.2 * 0.34
                    lum = clamp(0.16 + 0.64 * ndotl + rim + grain, 0.08, 0.98)
                    if lum < 0.56:
                        col = lerp_rgb(b_dark, b_mid, lum / 0.56)
                    else:
                        col = lerp_rgb(b_mid, b_rim, (lum - 0.56) / 0.44)
                    chars[idx] = BARK_RAMP[int(lum * bark_max)]
                    colors[idx] = scale_rgb(col, vis)

        # 3. 3D Lush Sakura Blossom Clusters
        ramp_max = len(BLOSSOM_RAMP) - 1
        c_flutter_amp = 0.015 + 0.026 * gust_strength
        c_flutter_freq = 1.85 + 2.60 * gust_strength

        for cx0, cy0, cz0, nx, ny, nz, ao, pal_idx, thresh, sway_w, phase in self.clusters:
            bloom = smoothstep((t - thresh) / 0.95)
            if bloom <= 0.05:
                continue
            sw_x = (global_sway * 1.05 + c_flutter_amp * math.sin(t * c_flutter_freq + phase)) * sway_w
            sw_y = -abs(sw_x) * 0.14 + 0.008 * math.cos(t * 1.4 + phase) * sway_w
            scol, srow, rz = project(cx0 + sw_x, cy0 + sw_y, cz0)
            if 0 <= scol < width and 0 <= srow < water_row:
                idx = srow * width + scol
                if rz > zbuf[idx]:
                    zbuf[idx] = rz
                    ndotl = nx * lx + ny * ly + nz * lz
                    if ndotl < 0.0:
                        ndotl = 0.0
                    moon_rim = (max(0.0, nx * 0.60 + ny * 0.65) ** 2.0) * 0.24
                    lum = clamp((0.24 + 0.68 * ndotl) * ao + moon_rim, 0.10, 0.99)
                    # Buds start slightly deeper before brightening at full bloom
                    lum *= (0.72 + 0.28 * bloom)
                    c_deep, c_mid, c_hi = active_blossoms[pal_idx]
                    if lum < 0.52:
                        col = lerp_rgb(c_deep, c_mid, lum / 0.52)
                    else:
                        col = lerp_rgb(c_mid, c_hi, (lum - 0.52) / 0.48)
                    chars[idx] = BLOSSOM_RAMP[int(lum * ramp_max)]
                    colors[idx] = scale_rgb(col, bloom)

        # 4. Sculpted 5-Petal Hero Sakura Blossoms (12-stage bloom cache)
        blossoms_open = 0
        for hspec in self.hero_blossoms:
            bloom = smoothstep((t - hspec.open_start) / hspec.open_dur)
            if bloom >= 0.90:
                blossoms_open += 1
            if bloom <= 0.04:
                continue

            sz = hspec.size * (0.34 + 0.66 * bloom)
            sw_x = (global_sway * 1.05 + c_flutter_amp * math.sin(t * c_flutter_freq + hspec.phase)) * hspec.sway_w
            sw_y = -abs(sw_x) * 0.14

            sw_rz = hspec.rz - gust_dir * gust_strength * 0.12 + 0.05 * math.sin(t * 1.5 + hspec.phase)
            sw_rx = hspec.rx + 0.04 * math.cos(t * 1.2 + hspec.phase)
            crx, srx = math.cos(sw_rx), math.sin(sw_rx)
            cry, sry = math.cos(hspec.ry), math.sin(hspec.ry)
            crz, srz = math.cos(sw_rz), math.sin(sw_rz)

            r00 = cry * crz
            r01 = -cry * srz * crx + sry * srx
            r02 = cry * srz * srx + sry * crx
            r10 = srz
            r11 = crz * crx
            r12 = -crz * srx
            r20 = -sry * crz
            r21 = sry * srz * crx + cry * srx
            r22 = -sry * srz * srx + cry * crx

            base_x = hspec.x + sw_x
            base_y = hspec.y + sw_y
            base_z = hspec.z

            stage_idx = int(bloom * (BLOOM_STAGES - 1) + 0.5)
            stage_pts = self.hero_stages[stage_idx]
            c_deep, c_mid, c_hi = active_blossoms[hspec.palette]

            for px, py, pz, nx, ny, nz, v, is_stamen in stage_pts:
                spx, spy, spz = px * sz, py * sz, pz * sz
                wx = r00 * spx + r01 * spy + r02 * spz + base_x
                wy = r10 * spx + r11 * spy + r12 * spz + base_y
                wz = r20 * spx + r21 * spy + r22 * spz + base_z

                scol, srow, rz_cam = project(wx, wy, wz)
                z_hero = rz_cam + 0.14
                if 0 <= scol < width and 0 <= srow < water_row:
                    idx = srow * width + scol
                    if z_hero > zbuf[idx]:
                        zbuf[idx] = z_hero
                        if is_stamen:
                            chars[idx] = "*" if v < 0.05 else "·"
                            colors[idx] = scale_rgb(theme.stamen, bloom)
                        else:
                            wnx = r00 * nx + r01 * ny + r02 * nz
                            wny = r10 * nx + r11 * ny + r12 * nz
                            wnz = r20 * nx + r21 * ny + r22 * nz
                            ndotl = max(0.0, wnx * lx + wny * ly + wnz * lz)
                            tip_glow = 0.24 * (v ** 1.7)
                            lum = clamp(0.32 + 0.54 * ndotl + tip_glow, 0.18, 0.99)
                            if lum < 0.50:
                                col = lerp_rgb(c_deep, c_mid, lum / 0.50)
                            else:
                                col = lerp_rgb(c_mid, c_hi, (lum - 0.50) / 0.50)
                            chars[idx] = BLOSSOM_RAMP[int(lum * ramp_max)]
                            colors[idx] = col

        # 5. Optional Floating Paper Sky Lanterns (--lanterns / 'l')
        if self.lanterns_enabled:
            for lwx, lwy, lwz, lfade, flick in self.lanterns.active_lanterns(t, global_sway):
                lcol, lrow, lrz = project(lwx, lwy, lwz)
                lz_draw = lrz + 0.18
                c_core = scale_rgb((255, 242, 186), lfade * flick)
                c_body = scale_rgb((255, 168, 72), lfade * flick)
                c_rim = scale_rgb((214, 102, 46), lfade * 0.90)
                c_halo = scale_rgb((255, 178, 86), lfade * flick * 0.42)
                sprite = [
                    (-1, -1, ".", c_rim), (0, -1, "-", c_rim), (1, -1, ".", c_rim),
                    (-1,  0, "(", c_body), (0,  0, "|", c_core), (1,  0, ")", c_body),
                    (-1,  1, "'", c_rim), (0,  1, "-", c_rim), (1,  1, "'", c_rim),
                    (-2,  0, "·", c_halo), (2, 0, "·", c_halo),
                ]
                for dc, dr, lch, lrgb in sprite:
                    ci = lcol + dc
                    ri = lrow + dr
                    if 0 <= ci < width and 0 <= ri < water_row:
                        idx = ri * width + ci
                        if lz_draw > zbuf[idx]:
                            zbuf[idx] = lz_draw
                            chars[idx] = lch
                            colors[idx] = lrgb

        # 6. Full Moon with Crater Texture & Atmospheric Halo (behind tree, in front of stars)
        draw_full_moon(t, width, height, water_row, cx, cy, scale, scale_y, cam_yaw, theme, chars, colors, zbuf)

        # 7. Twinkling Starfield & Shooting Stars (above lake only)
        self.starfield.draw(t, width, water_row, cam_yaw, chars, colors, zbuf)

        # 8. Falling Sakura Petals / Momiji Leaves / Winter Snow + Pond Ripples
        active_falling, raw_ripples = self.falling.active_petals_and_ripples(
            t, global_sway, active_blossoms, self.theme_name, self.manual_gusts
        )
        for px, py, pz, c1, c2, col in active_falling:
            scol, srow, rz = project(px, py, pz)
            z_petal = rz + 0.35
            if 0 <= scol < width and 0 <= srow < water_row:
                idx = srow * width + scol
                if z_petal > zbuf[idx]:
                    zbuf[idx] = z_petal
                    chars[idx] = c1
                    colors[idx] = col
            if 0 <= scol + 1 < width and 0 <= srow < water_row and c2 != " ":
                idx = srow * width + scol + 1
                if z_petal > zbuf[idx]:
                    zbuf[idx] = z_petal
                    chars[idx] = c2
                    colors[idx] = col

        # 9. Golden Fireflies Drifting Over Pond & Around Boughs
        for fx, fy, fz, fch, fcol in self.fireflies.active_motes(t, global_sway, theme.firefly):
            scol, srow, rz = project(fx, fy, fz)
            if 0 <= scol < width and 0 <= srow < water_row:
                idx = srow * width + scol
                if rz + 0.25 > zbuf[idx]:
                    zbuf[idx] = rz + 0.25
                    chars[idx] = fch
                    colors[idx] = fcol

        # Project pond ripple touchdown positions
        proj_ripples: list[tuple[int, int, float, RGB]] = []
        for rwx, rwz, rage, rcol_rgb in raw_ripples:
            r_scol, _, _ = project(rwx, WATER_Y, rwz)
            # Spread ripples gently across depth of water surface based on z
            r_srow = water_row + 1 + int(clamp((rwz + 0.5) / 1.1) * max(1, (height - water_row - 4)))
            proj_ripples.append((r_scol, r_srow, rage, rcol_rgb))

        # 10. Real-Time Rippling Lake Reflection Pass
        draw_lake_reflection(
            t, width, height, water_row, bank_end_col, gust_strength, theme, proj_ripples, chars, colors
        )

        letter_count = sum(1 for c in chars if c != " ")

        # 11. Minimalist Poetic Caption (clear soft dark halo behind text over water)
        msg, msg_vis, reveal = self._active_caption(t)
        if msg_vis > 0.03 and msg:
            msg_row = max(1, height - 3)
            start_col = max(0, (width - len(msg)) // 2)
            caption_col = scale_rgb(lerp_rgb((244, 236, 244), theme.moon_hi, 0.35), msg_vis)
            pad_lo = max(0, start_col - 2)
            pad_hi = min(width, start_col + len(msg) + 2)
            if msg_vis > 0.15:
                for col_i in range(pad_lo, pad_hi):
                    idx = msg_row * width + col_i
                    if msg_vis > 0.45:
                        chars[idx] = " "
                    else:
                        colors[idx] = scale_rgb(colors[idx], 1.0 - msg_vis)
            for i, ch in enumerate(msg[:reveal]):
                col_i = start_col + i
                if 0 <= col_i < width and ch != " ":
                    idx = msg_row * width + col_i
                    chars[idx] = ch
                    colors[idx] = caption_col

        # 12. Subtle Corner HUD (smoothly togglable with 'h' or --no-hud)
        def write_text(row: int, col: int, text: str, col_rgb: RGB) -> None:
            if not (0 <= row < height):
                return
            for pad_x in (col - 1, col + len(text)):
                if 0 <= pad_x < width:
                    chars[row * width + pad_x] = " "
            for i, ch in enumerate(text):
                x = col + i
                if 0 <= x < width:
                    idx = row * width + x
                    chars[idx] = ch
                    colors[idx] = col_rgb

        if self._hud_alpha > 0.04:
            ha = self._hud_alpha
            hud_dim = scale_rgb((138, 134, 152), ha)
            hud_hint = scale_rgb((104, 100, 118), ha)
            hud_accent = scale_rgb(theme.hud_accent, ha)

            timer_str = f"t {t:5.2f}s"
            write_text(0, width - len(timer_str) - 2, timer_str, hud_dim)

            if self._status_text and t < self._status_until:
                st_fade = smoothstep((self._status_until - t) / 0.55)
                write_text(0, 2, self._status_text, scale_rgb(hud_accent, st_fade))

            if height >= 12:
                stat1 = f"blossoms {blossoms_open}/{len(self.hero_blossoms)}"
                p_label = "snowflakes" if self.theme_name == "winter" else ("leaves" if self.theme_name == "autumn" else "petals")
                stat2 = f"{p_label} {len(active_falling)}"
                stat3 = f"letters {letter_count:,}  |  theme {self.theme_name}"
                write_text(height - 2, 2, stat1, hud_accent if blossoms_open == len(self.hero_blossoms) else hud_dim)
                write_text(height - 2, 2 + len(stat1) + 4, stat2, hud_dim)
                write_text(height - 1, 2, stat3, hud_dim)

                hint = "[space] wind  [c] theme  [l] lanterns  [a/d] turn  [h] hud  [r] replay  [q] quit"
                if width - len(hint) - 2 > len(stat3) + 4:
                    write_text(height - 1, width - len(hint) - 2, hint, hud_hint)
                else:
                    short_hint = "[space] [c] [l] [a/d] [h] [r] [q]"
                    if width - len(short_hint) - 2 > len(stat3) + 3:
                        write_text(height - 1, width - len(short_hint) - 2, short_hint, hud_hint)

        # 13. ANSI TrueColor Serialization
        out_lines: list[str] = []
        for r in range(height):
            row_start = r * width
            line_parts: list[str] = []
            prev_col: RGB | None = None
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
    parser = argparse.ArgumentParser(description="Interactive 3D Sakura Moonlight ASCII terminal animation.")
    parser.add_argument(
        "--msg",
        default=DEFAULT_MESSAGE,
        help='Custom message below the pond; separate multiple phrases with "|" (default: "S A K U R A   M O O N")',
    )
    parser.add_argument(
        "--lanterns",
        action="store_true",
        default=False,
        help="Enable floating warm Japanese sky lanterns (toggle live anytime with 'l')",
    )
    parser.add_argument(
        "--theme",
        choices=THEME_ORDER,
        default=DEFAULT_THEME,
        help=f"Initial color theme (default: {DEFAULT_THEME})",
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
        help=f"Target frames per second (default: {DEFAULT_FPS})",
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
    scene = SakuraMoonlightScene(
        message=args.msg,
        lanterns=args.lanterns,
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
                        elif key == "l":
                            scene.toggle_lanterns(t)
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
