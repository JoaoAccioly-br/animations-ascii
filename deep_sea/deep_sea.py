#!/usr/bin/env python3
"""
Deep Sea — Interactive 3D Terminal ASCII Abyssal Ecosystem (Pure Python, zero dependencies)
Works on Linux, macOS, and Windows (PowerShell / CMD / Windows Terminal).

Usage:
    python3 deep_sea.py
    python3 deep_sea.py --theme portfolio
    python3 deep_sea.py --msg "D E E P   S E A|M I D N I G H T   Z O N E"
    python3 deep_sea.py --no-rays --no-hud
    python3 deep_sea.py --snapshot 6.0 --theme portfolio

Interactive Controls:
    Space       Emit a bioluminescent ripple wave from the lanternfish lure
    c           Cycle color theme (smooth crossfade: portfolio, abyss, twilight, emerald, thermal)
    Left / Right (or a / d)  Orbit camera in 3D
    o / 0       Recenter camera / toggle auto-orbit
    h           Toggle HUD (clean mode)
    r           Replay animation from the start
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
# Defaults & Expressive ASCII Ramps
# ---------------------------------------------------------------------------
DEFAULT_MESSAGE = "D E E P   S E A"
DEFAULT_FPS = 60
DEFAULT_THEME = "abyss"

BODY_RAMP = " .·,:;~=+*oO#%@"
FIN_RAMP = " .·:-~=+*"

TAU = math.tau

RGB = tuple[int, int, int]


def clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return lo if v < lo else (hi if v > hi else v)


def smoothstep(t: float) -> float:
    x = clamp(t)
    return x * x * (3.0 - 2.0 * x)


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def pos_mod(x: float, m: float) -> float:
    return ((x % m) + m) % m


def lerp_rgb(c1: RGB, c2: RGB, t: float) -> RGB:
    k = clamp(t)
    return (
        int(c1[0] + (c2[0] - c1[0]) * k),
        int(c1[1] + (c2[1] - c1[1]) * k),
        int(c1[2] + (c2[2] - c1[2]) * k),
    )


def scale_rgb(c: RGB, f: float) -> RGB:
    k = 0.0 if f < 0.0 else f
    r = int(c[0] * k)
    g = int(c[1] * k)
    b = int(c[2] * k)
    return (
        255 if r > 255 else r,
        255 if g > 255 else g,
        255 if b > 255 else b,
    )


def format_caption_phrase(raw: str) -> str:
    normalized = " ".join(raw.replace("-", " ").replace("_", " ").split())
    if not normalized:
        return ""
    words = normalized.split()
    if all(len(w) <= 1 for w in words):
        return normalized
    return "   ".join(" ".join(w) for w in words)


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
                    keys.append(chr(b).lower())
                    i += 1
        except Exception:
            pass
        return keys


# ---------------------------------------------------------------------------
# 5 Deep-Sea Themes (Smooth Full-Scene Crossfade)
#   portfolio: strictly monochromatic deep indigo -> periwinkle -> ice-blue
#              (#1c2463 -> #7381d6 -> #e9eeff, zero yellow)
# ---------------------------------------------------------------------------
THEME_ORDER = ["portfolio", "abyss", "twilight", "emerald", "thermal"]


class DeepSeaTheme:
    __slots__ = (
        "ray_col",
        "seabed_dark",
        "seabed_mid",
        "kelp_base",
        "kelp_mid",
        "kelp_tip",
        "fish_deep",
        "fish_mid",
        "fish_eye",
        "hero_deep",
        "hero_mid",
        "hero_rim",
        "hero_fin",
        "lure_glow",
        "lure_peak",
        "snow_a",
        "snow_b",
        "bubble_col",
        "ripple_col",
        "hud_accent",
    )

    def __init__(
        self,
        ray_col: RGB,
        seabed_dark: RGB,
        seabed_mid: RGB,
        kelp_base: RGB,
        kelp_mid: RGB,
        kelp_tip: RGB,
        fish_deep: RGB,
        fish_mid: RGB,
        fish_eye: RGB,
        hero_deep: RGB,
        hero_mid: RGB,
        hero_rim: RGB,
        hero_fin: RGB,
        lure_glow: RGB,
        lure_peak: RGB,
        snow_a: RGB,
        snow_b: RGB,
        bubble_col: RGB,
        ripple_col: RGB,
        hud_accent: RGB,
    ) -> None:
        self.ray_col = ray_col
        self.seabed_dark = seabed_dark
        self.seabed_mid = seabed_mid
        self.kelp_base = kelp_base
        self.kelp_mid = kelp_mid
        self.kelp_tip = kelp_tip
        self.fish_deep = fish_deep
        self.fish_mid = fish_mid
        self.fish_eye = fish_eye
        self.hero_deep = hero_deep
        self.hero_mid = hero_mid
        self.hero_rim = hero_rim
        self.hero_fin = hero_fin
        self.lure_glow = lure_glow
        self.lure_peak = lure_peak
        self.snow_a = snow_a
        self.snow_b = snow_b
        self.bubble_col = bubble_col
        self.ripple_col = ripple_col
        self.hud_accent = hud_accent


THEMES: dict[str, DeepSeaTheme] = {
    "portfolio": DeepSeaTheme(
        ray_col=(44, 58, 152),
        seabed_dark=(36, 48, 134),
        seabed_mid=(66, 80, 174),
        kelp_base=(44, 56, 148),
        kelp_mid=(82, 96, 192),
        kelp_tip=(142, 158, 236),
        fish_deep=(50, 62, 154),
        fish_mid=(115, 129, 214),
        fish_eye=(204, 216, 255),
        hero_deep=(38, 48, 136),
        hero_mid=(84, 98, 196),
        hero_rim=(148, 164, 238),
        hero_fin=(98, 114, 208),
        lure_glow=(184, 200, 255),
        lure_peak=(233, 238, 255),
        snow_a=(115, 129, 214),
        snow_b=(176, 192, 250),
        bubble_col=(146, 162, 238),
        ripple_col=(176, 194, 255),
        hud_accent=(168, 184, 255),
    ),
    "abyss": DeepSeaTheme(
        ray_col=(24, 78, 138),
        seabed_dark=(16, 46, 98),
        seabed_mid=(34, 96, 158),
        kelp_base=(18, 60, 118),
        kelp_mid=(38, 128, 186),
        kelp_tip=(98, 216, 246),
        fish_deep=(26, 74, 142),
        fish_mid=(58, 162, 224),
        fish_eye=(152, 246, 255),
        hero_deep=(18, 56, 124),
        hero_mid=(42, 148, 218),
        hero_rim=(98, 242, 255),
        hero_fin=(54, 174, 232),
        lure_glow=(98, 242, 255),
        lure_peak=(226, 253, 255),
        snow_a=(72, 192, 238),
        snow_b=(134, 224, 255),
        bubble_col=(142, 220, 248),
        ripple_col=(108, 244, 255),
        hud_accent=(98, 242, 255),
    ),
    "twilight": DeepSeaTheme(
        ray_col=(66, 42, 134),
        seabed_dark=(44, 26, 102),
        seabed_mid=(86, 54, 158),
        kelp_base=(56, 34, 124),
        kelp_mid=(118, 76, 198),
        kelp_tip=(188, 134, 246),
        fish_deep=(64, 42, 138),
        fish_mid=(136, 92, 214),
        fish_eye=(228, 182, 255),
        hero_deep=(48, 28, 114),
        hero_mid=(122, 74, 206),
        hero_rim=(216, 150, 255),
        hero_fin=(148, 98, 224),
        lure_glow=(216, 150, 255),
        lure_peak=(248, 234, 255),
        snow_a=(146, 106, 224),
        snow_b=(204, 164, 250),
        bubble_col=(192, 158, 244),
        ripple_col=(216, 156, 255),
        hud_accent=(216, 150, 255),
    ),
    "emerald": DeepSeaTheme(
        ray_col=(20, 88, 94),
        seabed_dark=(14, 62, 74),
        seabed_mid=(30, 116, 124),
        kelp_base=(16, 78, 86),
        kelp_mid=(36, 156, 148),
        kelp_tip=(98, 234, 198),
        fish_deep=(22, 86, 98),
        fish_mid=(46, 178, 166),
        fish_eye=(148, 255, 224),
        hero_deep=(14, 68, 82),
        hero_mid=(34, 168, 154),
        hero_rim=(98, 255, 206),
        hero_fin=(50, 198, 178),
        lure_glow=(98, 255, 206),
        lure_peak=(228, 255, 246),
        snow_a=(64, 208, 184),
        snow_b=(132, 242, 222),
        bubble_col=(148, 238, 224),
        ripple_col=(104, 255, 212),
        hud_accent=(98, 255, 206),
    ),
    "thermal": DeepSeaTheme(
        ray_col=(44, 54, 102),
        seabed_dark=(34, 38, 80),
        seabed_mid=(66, 76, 124),
        kelp_base=(40, 48, 96),
        kelp_mid=(76, 92, 142),
        kelp_tip=(148, 134, 148),
        fish_deep=(46, 56, 108),
        fish_mid=(88, 104, 156),
        fish_eye=(255, 196, 114),
        hero_deep=(34, 42, 88),
        hero_mid=(76, 94, 146),
        hero_rim=(158, 164, 198),
        hero_fin=(98, 114, 162),
        lure_glow=(255, 174, 66),
        lure_peak=(255, 238, 196),
        snow_a=(112, 128, 176),
        snow_b=(242, 176, 96),
        bubble_col=(152, 168, 208),
        ripple_col=(255, 184, 88),
        hud_accent=(255, 174, 66),
    ),
}


def lerp_theme(a: DeepSeaTheme, b: DeepSeaTheme, t: float) -> DeepSeaTheme:
    if t >= 0.999:
        return b
    if t <= 0.001:
        return a
    return DeepSeaTheme(
        *(lerp_rgb(getattr(a, s), getattr(b, s), t) for s in DeepSeaTheme.__slots__)
    )


_LX, _LY, _LZ = -0.18, 0.88, 0.44
_LLEN = math.hypot(_LX, _LY, _LZ)
LIGHT = (_LX / _LLEN, _LY / _LLEN, _LZ / _LLEN)


# ---------------------------------------------------------------------------
# Ripple Data & Sampling
# ---------------------------------------------------------------------------
class Ripple:
    __slots__ = ("t0", "dur", "max_r", "x", "y", "z", "seed")

    def __init__(self, t0: float, x: float, y: float, z: float, dur: float = 3.1, max_r: float = 1.55) -> None:
        self.t0 = t0
        self.dur = dur
        self.max_r = max_r
        self.x = x
        self.y = y
        self.z = z
        self.seed = (t0 * 7.31) % TAU


def sample_ripple_glow(wx: float, wy: float, wz: float, t: float, ripples: list[Ripple]) -> float:
    if not ripples:
        return 0.0
    best = 0.0
    for rp in ripples:
        age = t - rp.t0
        if age < 0.0 or age >= rp.dur:
            continue
        p = age / rp.dur
        ring_r = rp.max_r * (p ** 0.72)
        dist = math.sqrt((wx - rp.x) ** 2 + (wy - rp.y) ** 2 + ((wz - rp.z) * 0.45) ** 2)
        thickness = 0.16 + 0.12 * p
        band = math.exp(-(((dist - ring_r) / thickness) ** 2))
        env = smoothstep(age / 0.12) * (1.0 - smoothstep((p - 0.25) / 0.75))
        g = band * env
        if g > best:
            best = g
    return best


def render_ripples(t: float, theme: DeepSeaTheme, ripples: list[Ripple], plot) -> None:
    if not ripples:
        return
    for rp in ripples:
        age = t - rp.t0
        if age < 0.0 or age >= rp.dur:
            continue
        p = age / rp.dur
        env = smoothstep(age / 0.10) * (1.0 - smoothstep((p - 0.20) / 0.80))
        if env <= 0.04:
            continue

        rings = (
            (rp.max_r * (p ** 0.72), 1.0),
            (rp.max_r * (max(0.0, p - 0.10) ** 0.74), 0.52),
        )
        for k, (rad, weight) in enumerate(rings):
            if rad < 0.04:
                continue
            samples = max(24, min(88, int(round(rad * 44))))
            for i in range(samples):
                ang = (i / samples) * TAU + rp.seed + k * 0.35
                shimmer = 0.45 + 0.55 * math.sin(ang * 5.0 - t * 4.5 + rp.seed)
                strength = env * weight * shimmer
                if strength < 0.14:
                    continue

                wx = rp.x + math.cos(ang) * rad
                wy = rp.y + math.sin(ang) * rad * 0.78
                wz = rp.z + math.sin(ang * 2.0 + t * 1.4) * 0.08

                if strength > 0.74:
                    ch = "*"
                elif strength > 0.50:
                    ch = "+"
                elif strength > 0.30:
                    ch = "~"
                elif strength > 0.20:
                    ch = "·"
                else:
                    ch = "."
                col = lerp_rgb(theme.ripple_col, theme.lure_peak, clamp(strength * 0.85))
                plot(wx, wy, wz, ch, scale_rgb(col, clamp(strength * 1.05)), 0.14)


# ---------------------------------------------------------------------------
# Layer 0: Subtle Overhead Ocean Light Rays
# ---------------------------------------------------------------------------
def draw_light_rays(
    t: float,
    w: int,
    h: int,
    theme: DeepSeaTheme,
    chars: list[str],
    colors: list[RGB],
    zbuf: list[float],
) -> None:
    fade = smoothstep(t / 2.2) * 0.88
    if fade <= 0.02:
        return
    rays = (
        (0.16, 0.14, 0.068, 0.28, 0.4),
        (0.44, 0.12, 0.082, 0.24, 2.1),
        (0.72, 0.13, 0.072, 0.31, 4.0),
        (0.90, 0.11, 0.056, 0.26, 5.4),
    )
    max_row = int(h * 0.70)
    for r in range(max_row):
        y_norm = r / max(1, h)
        vert_fade = (1.0 - y_norm / 0.70) ** 1.75
        if vert_fade < 0.06:
            continue
        row_start = r * w
        for top_nx, slant, half_w, spd, ph in rays:
            sway = 0.025 * math.sin(t * spd + ph)
            center_x = (top_nx + sway + slant * y_norm) * w
            span = max(2.0, (half_w * (1.0 + 0.75 * y_norm)) * w)
            c0 = max(0, int(math.floor(center_x - span)))
            c1 = min(w - 1, int(math.ceil(center_x + span)))
            pulse = 0.65 + 0.35 * math.sin(t * (spd * 1.45) + ph + y_norm * 2.0)

            for c in range(c0, c1 + 1):
                h_val = ((c * 73856093) ^ (r * 19349663)) & 31
                if h_val > 4:
                    continue
                idx = row_start + c
                if zbuf[idx] > -9.4:
                    continue
                dist_n = abs(c - center_x) / span
                if dist_n >= 1.0:
                    continue
                strength = ((1.0 - dist_n * dist_n) ** 1.5) * vert_fade * pulse * fade
                if strength < 0.12:
                    continue
                chars[idx] = ":" if strength > 0.52 else ("·" if strength > 0.28 else ".")
                colors[idx] = scale_rgb(theme.ray_col, clamp(strength * 0.92))
                zbuf[idx] = -9.6


# ---------------------------------------------------------------------------
# Layer 1: Adaptive Abyssal Seabed & Swaying Kelp Forest
# ---------------------------------------------------------------------------
class AbyssalFloorAndKelp:
    def __init__(self, rng: random.Random) -> None:
        self.fronds: list[tuple[float, float, float, float, float, bool, float]] = []
        frond_count = 12
        for i in range(frond_count):
            u = (i / (frond_count - 1)) * 2.0 - 1.0
            edge_boost = 0.28 + 0.72 * (abs(u) ** 1.45)
            nx = u * 0.96 + rng.uniform(-0.04, 0.04)
            bz = rng.uniform(-0.82, 0.28)
            height_frac = clamp(edge_boost * rng.uniform(0.18, 0.34), 0.09, 0.36)
            phase = rng.uniform(0.0, TAU)
            freq = rng.uniform(0.52, 0.88)
            has_leaves = rng.random() < 0.65
            seed = rng.uniform(0.0, TAU)
            self.fronds.append((nx, bz, height_frac, phase, freq, has_leaves, seed))

        self.ridges = (
            (-0.78, 0.095, 1.55, 0.5, 0.62),
            (-0.24, 0.058, 2.05, 2.3, 0.80),
            (0.20, 0.025, 2.65, 4.1, 0.96),
        )

    def render(
        self,
        t: float,
        vis_half_x: float,
        vis_half_y: float,
        theme: DeepSeaTheme,
        ripples: list[Ripple],
        plot,
    ) -> None:
        fade_in = smoothstep(t / 1.7)
        if fade_in <= 0.03:
            return

        floor_y = -vis_half_y * 0.98
        total_h_view = vis_half_y * 2.0
        x_span = vis_half_x * 1.14

        # 1a. Calm layered seabed contour dunes spanning full visible width
        ridge_samples = max(44, min(132, int(round(vis_half_x * 44))))
        for r_idx, (rz, h_base, freq, ph, depth_shade) in enumerate(self.ridges):
            for i in range(ridge_samples + 1):
                s = i / ridge_samples
                wx = lerp(-x_span, x_span, s)
                h_wave = (
                    0.46 * math.sin(wx * freq + ph)
                    + 0.24 * math.sin(wx * (freq * 1.7) - ph * 0.6)
                    + 0.14 * math.cos(wx * (freq * 0.5) + r_idx * 1.3)
                )
                crest_y = floor_y + (h_base + 0.028 * (0.5 + 0.5 * h_wave)) * total_h_view

                for row in range(3):
                    wy = crest_y - row * (total_h_view * 0.028)
                    if wy < floor_y - 0.08:
                        continue
                    h_val = (((i + 17) * 2654435761) ^ ((row + r_idx * 5) * 19349663)) & 15
                    if row == 0 and h_val > 12:
                        continue
                    if row == 1 and h_val > 5:
                        continue
                    if row == 2 and h_val > 3:
                        continue

                    ripple_boost = sample_ripple_glow(wx, wy, rz, t, ripples)
                    if row == 0:
                        ch = "~" if h_val < 5 else ("_" if h_val < 9 else ("-" if h_val < 11 else "·"))
                    elif row == 1:
                        ch = "·" if h_val < 3 else "."
                    else:
                        ch = "."

                    base_col = lerp_rgb(theme.seabed_dark, theme.seabed_mid, (0.78 if row == 0 else 0.34) * depth_shade)
                    lit_col = (
                        lerp_rgb(base_col, theme.ripple_col, clamp(ripple_boost * 0.65, 0.0, 0.78))
                        if ripple_boost > 0.02
                        else base_col
                    )
                    shade = clamp(
                        (0.88 if row == 0 else (0.60 if row == 1 else 0.44)) * fade_in + ripple_boost * 0.35
                    )
                    plot(wx, wy, rz, ch, scale_rgb(lit_col, shade), -0.25 + r_idx * 0.04)

        # 1b. Swaying kelp fronds rooted along the seabed
        steps = 15
        for f_idx, (nx, bz, height_frac, ph, freq, has_leaves, seed) in enumerate(self.fronds):
            bx = nx * vis_half_x
            total_h = height_frac * total_h_view
            root_y = floor_y + 0.025 * total_h_view + 0.015 * math.sin(bx * 2.0 + seed)
            depth_factor = clamp(0.66 + (bz + 0.85) * 0.30, 0.56, 1.0)

            for i in range(steps):
                s = i / (steps - 1)
                cur_phase = t * freq - s * 2.45 + ph
                sway = (
                    (0.025 + 0.12 * (s ** 1.38)) * math.sin(cur_phase)
                    + 0.024 * math.sin(t * 0.36 - s * 1.3 + seed)
                )
                slope = math.cos(cur_phase)

                wx = bx + sway
                wy = root_y + s * total_h
                wz = bz + 0.030 * math.cos(t * freq * 0.72 + ph + s * 1.8)

                ripple_boost = sample_ripple_glow(wx, wy, wz, t, ripples)
                base_shade = (0.58 + 0.42 * s) * depth_factor * fade_in

                if s < 0.62:
                    col = lerp_rgb(theme.kelp_base, theme.kelp_mid, s / 0.62)
                else:
                    col = lerp_rgb(theme.kelp_mid, theme.kelp_tip, (s - 0.62) / 0.38)
                if ripple_boost > 0.02:
                    col = lerp_rgb(col, theme.lure_peak, clamp(ripple_boost * 0.62, 0.0, 0.82))

                if i == steps - 1:
                    tip_pulse = 0.68 + 0.32 * math.sin(t * 1.8 + ph)
                    tip_ch = "*" if ripple_boost > 0.35 else ("°" if tip_pulse > 0.85 else "·")
                    plot(wx, wy, wz, tip_ch, scale_rgb(col, clamp(base_shade * tip_pulse + ripple_boost * 0.40)), -0.10)
                else:
                    if abs(slope) > 0.58:
                        ch = ")" if slope > 0 else "("
                    elif abs(slope) > 0.32:
                        ch = "/" if slope > 0 else "\\"
                    else:
                        ch = "|" if (i & 1) == 0 else ":"
                    plot(wx, wy, wz, ch, scale_rgb(col, clamp(base_shade + ripple_boost * 0.32)), -0.10)

                    if has_leaves and 3 <= i <= steps - 3 and (i % 3 == 0):
                        side = 1.0 if ((i + f_idx) & 1) == 0 else -1.0
                        leaf_dx = side * (0.042 + 0.012 * math.sin(t * freq * 1.2 + i))
                        leaf_ch = "~" if side > 0 else "-"
                        leaf_col = lerp_rgb(col, theme.kelp_tip, 0.32)
                        plot(
                            wx + leaf_dx,
                            wy + 0.008,
                            wz,
                            leaf_ch,
                            scale_rgb(leaf_col, clamp(base_shade * 0.80 + ripple_boost * 0.35)),
                            -0.11,
                        )


# ---------------------------------------------------------------------------
# Layer 2: Marine Snow & Rising Micro-Bubbles
# ---------------------------------------------------------------------------
class MarineSnowField:
    def __init__(self, rng: random.Random) -> None:
        self.motes: list[tuple[float, float, float, float, float, float, float, float, bool]] = []
        for i in range(48):
            self.motes.append(
                (
                    rng.uniform(-1.08, 1.08),
                    rng.uniform(-1.05, 1.05),
                    rng.uniform(-1.15, 0.88),
                    rng.uniform(0.022, 0.068),
                    rng.uniform(0.0, TAU),
                    rng.uniform(0.32, 0.78),
                    rng.uniform(0.0, TAU),
                    rng.uniform(0.9, 2.2),
                    i % 3 == 0,
                )
            )

    def render(
        self,
        t: float,
        vis_half_x: float,
        vis_half_y: float,
        lure_pos: tuple[float, float, float],
        theme: DeepSeaTheme,
        ripples: list[Ripple],
        plot,
    ) -> None:
        fade_in = smoothstep(t / 1.8)
        if fade_in <= 0.02:
            return
        y_span = vis_half_y * 2.12
        y_min = -vis_half_y * 1.04
        lx, ly, lz = lure_pos

        for i, (nx, ny0, wz, spd, s_ph, s_freq, t_ph, t_spd, alt) in enumerate(self.motes):
            y_off = pos_mod((ny0 * vis_half_y) - y_min - t * spd, y_span)
            wy = y_min + y_off
            yn = y_off / y_span
            edge_fade = smoothstep(yn / 0.12) * smoothstep((1.0 - yn) / 0.12)

            wx = nx * vis_half_x + 0.09 * math.sin(t * s_freq + s_ph) + 0.03 * math.cos(t * 0.22 + i)
            depth_atten = clamp(0.45 + (wz + 1.15) * 0.30, 0.38, 0.98)
            twinkle = 0.34 + 0.66 * ((0.5 + 0.5 * math.sin(t * t_spd + t_ph)) ** 1.8)

            ripple_glow = sample_ripple_glow(wx, wy, wz, t, ripples)
            d_lure = math.sqrt((wx - lx) ** 2 + (wy - ly) ** 2 + ((wz - lz) * 0.8) ** 2)
            lure_glow = math.exp(-(d_lure * d_lure) / 0.28) * 0.68

            energy = clamp((twinkle * depth_atten * 0.72 + ripple_glow * 0.95 + lure_glow) * fade_in * edge_fade, 0.0, 1.15)
            if energy < 0.14:
                continue

            col = theme.snow_b if alt else theme.snow_a
            wake = clamp(ripple_glow + lure_glow)
            if wake > 0.08:
                col = lerp_rgb(col, theme.lure_peak, wake * 0.78)

            ch = "*" if energy > 0.86 else ("+" if energy > 0.62 else ("·" if energy > 0.36 else "."))
            plot(wx, wy, wz, ch, scale_rgb(col, min(1.0, energy)))


class RisingMicroBubbles:
    def __init__(self, rng: random.Random) -> None:
        self.bubbles: list[tuple[float, float, float, float, float, float, str]] = []
        for _ in range(18):
            self.bubbles.append(
                (
                    rng.uniform(-0.98, 0.98),
                    rng.uniform(-1.0, 1.0),
                    rng.uniform(-0.78, 0.55),
                    rng.uniform(0.085, 0.175),
                    rng.uniform(0.0, TAU),
                    rng.uniform(1.1, 2.2),
                    rng.choice(["o", "°", "·", "."]),
                )
            )

    def render(
        self,
        t: float,
        vis_half_x: float,
        vis_half_y: float,
        theme: DeepSeaTheme,
        ripples: list[Ripple],
        plot,
    ) -> None:
        fade_in = smoothstep((t - 0.4) / 1.6)
        if fade_in <= 0.02:
            return
        y_min = -vis_half_y * 0.96
        y_span = vis_half_y * 2.02

        for nx, ny0, bz, spd, ph, freq, ch in self.bubbles:
            y_off = pos_mod((ny0 * vis_half_y) - y_min + t * spd, y_span)
            wy = y_min + y_off
            yn = y_off / y_span
            fade = smoothstep(yn / 0.14) * smoothstep((1.0 - yn) / 0.14) * fade_in
            if fade <= 0.08:
                continue

            wx = nx * vis_half_x + 0.048 * math.sin(t * freq + ph)
            wz = bz + 0.032 * math.cos(t * freq * 0.82 + ph)
            ripple_glow = sample_ripple_glow(wx, wy, wz, t, ripples)
            col = (
                lerp_rgb(theme.bubble_col, theme.lure_peak, clamp(ripple_glow * 0.72, 0.0, 0.85))
                if ripple_glow > 0.05
                else theme.bubble_col
            )
            bright = clamp(fade * 0.72 + ripple_glow * 0.45)
            plot(wx, wy, wz, "°" if ripple_glow > 0.42 else ch, scale_rgb(col, bright))


# ---------------------------------------------------------------------------
# Layer 3: Deep-Sea Fish Schools Orbiting on Calm 3D Ellipses
# ---------------------------------------------------------------------------
class EllipticalFishSchools:
    def __init__(self, rng: random.Random) -> None:
        defs = (
            (0.52, 0.78, 0.09, 0.66, -0.35, 0.21, 0.4, 5, False),
            (-0.36, 0.86, 0.10, 0.74, -0.48, -0.17, 2.7, 5, False),
            (0.24, 0.92, 0.12, 0.88, -0.72, 0.14, 4.9, 4, True),
        )
        self.schools = []
        for ny_c, rx_f, ry_a, rz_a, z_c, spd, ph0, count, sleek in defs:
            members = []
            s_dir = 1.0 if spd >= 0.0 else -1.0
            for i in range(count):
                ang_lag = -s_dir * (i * 0.15 + rng.uniform(-0.025, 0.025))
                r_off = rng.uniform(-0.09, 0.09)
                y_off = (1.0 if (i & 1) == 0 else -1.0) * (0.045 * ((i + 1) // 2)) + rng.uniform(-0.02, 0.02)
                wag_ph = rng.uniform(0.0, TAU)
                members.append((ang_lag, r_off, y_off, wag_ph))
            self.schools.append((ny_c, rx_f, ry_a, rz_a, z_c, spd, ph0, sleek, members))

    def render(
        self,
        t: float,
        vis_half_x: float,
        vis_half_y: float,
        theme: DeepSeaTheme,
        ripples: list[Ripple],
        project,
        width: int,
        height: int,
        chars: list[str],
        colors: list[RGB],
        zbuf: list[float],
    ) -> None:
        fade_in = smoothstep((t - 0.5) / 1.8)
        if fade_in <= 0.03:
            return

        for ny_c, rx_f, ry_a, rz_a, z_c, spd, ph0, sleek, members in self.schools:
            rx_base = clamp(vis_half_x * rx_f, 0.72, 1.82)
            cy_base = ny_c * vis_half_y * 0.82

            for ang_lag, r_off, y_off, wag_ph in members:
                ang = ph0 + t * spd + ang_lag
                rx = rx_base + r_off
                rz = rz_a + r_off * 0.6

                wx = math.cos(ang) * rx
                wy = cy_base + y_off + math.sin(ang) * ry_a + 0.032 * math.sin(t * 1.15 + wag_ph)
                wz = z_c + math.sin(ang) * rz

                ripple_boost = 0.0
                for rp in ripples:
                    age = t - rp.t0
                    if age < 0.0 or age > rp.dur:
                        continue
                    p = age / rp.dur
                    ring_r = rp.max_r * (p ** 0.72)
                    dx = wx - rp.x
                    dy = wy - rp.y
                    d = math.hypot(dx, dy)
                    band = math.exp(-(((d - ring_r) / 0.28) ** 2))
                    env = smoothstep(age / 0.14) * (1.0 - smoothstep((p - 0.35) / 0.65))
                    wake = band * env
                    if wake > 0.02:
                        inv_d = (1.0 / d) if d > 0.001 else 0.0
                        wx += dx * inv_d * wake * 0.18
                        wy += dy * inv_d * wake * 0.14
                        if wake > ripple_boost:
                            ripple_boost = wake

                d_ang = spd * 0.04
                wx_next = math.cos(ang + d_ang) * rx
                wz_next = z_c + math.sin(ang + d_ang) * rz

                fcol, frow, frz = project(wx, wy, wz)
                ncol, _, _ = project(wx_next, wy, wz_next)
                facing_right = ncol >= fcol

                depth_norm = clamp((frz + 1.35) / 2.25)
                vis = fade_in * lerp(0.46, 0.96, depth_norm)
                body_base = lerp_rgb(theme.fish_deep, theme.fish_mid, depth_norm)
                body_col = scale_rgb(
                    lerp_rgb(body_base, theme.ripple_col, clamp(ripple_boost * 0.55, 0.0, 0.70))
                    if ripple_boost > 0.05
                    else body_base,
                    clamp(vis + ripple_boost * 0.25),
                )
                eye_col = scale_rgb(
                    lerp_rgb(theme.fish_eye, theme.lure_peak, clamp(ripple_boost * 0.65, 0.0, 0.85))
                    if ripple_boost > 0.05
                    else theme.fish_eye,
                    clamp(vis * 1.15 + ripple_boost * 0.35),
                )

                wag = math.sin(t * (3.6 + 2.4 * ripple_boost) + wag_ph)
                z_draw = frz - 0.04
                if facing_right:
                    tail_ch = ">" if wag > 0.0 else "}"
                    if sleek:
                        glyphs = ((-2, tail_ch, body_col), (-1, "-", body_col), (0, "=", body_col), (1, "°", eye_col), (2, ">", body_col))
                    else:
                        glyphs = ((-1, tail_ch, body_col), (0, "<", body_col), (1, "°", eye_col), (2, ">", body_col))
                else:
                    tail_ch = "<" if wag > 0.0 else "{"
                    if sleek:
                        glyphs = ((-2, "<", body_col), (-1, "°", eye_col), (0, "=", body_col), (1, "-", body_col), (2, tail_ch, body_col))
                    else:
                        glyphs = ((-2, "<", body_col), (-1, "°", eye_col), (0, ">", body_col), (1, tail_ch, body_col))

                for dc, gch, gcol in glyphs:
                    ci = fcol + dc
                    if 0 <= ci < width and 0 <= frow < height:
                        idx = frow * width + ci
                        if z_draw > zbuf[idx]:
                            zbuf[idx] = z_draw
                            chars[idx] = gch
                            colors[idx] = gcol


# ---------------------------------------------------------------------------
# Layer 4: Bioluminescent Hero Creature — Sleek Abyssal Lanternfish
# ---------------------------------------------------------------------------
def build_lanternfish_geometry() -> tuple[list[tuple[float, float, float, float, float, float, float]], list[tuple[float, float, float, float, float]]]:
    body_pts: list[tuple[float, float, float, float, float, float, float]] = []
    u_steps = 34
    for iu in range(u_steps):
        u = (iu + 0.30) / u_steps
        profile = math.sin(math.pi * (u ** 0.76))
        ry = 0.215 * (profile ** 0.88) * (1.0 - 0.15 * u) + 0.022 * (1.0 - 0.55 * u)
        rz = 0.122 * (profile ** 0.92) * (1.0 - 0.12 * u) + 0.015
        x_local = lerp(0.50, -0.56, u)
        y_center = 0.024 * math.sin(u * math.pi) - 0.012 * u
        ring_n = max(14, int(round(14 + 30 * profile)))
        for it in range(ring_n):
            theta = (it / ring_n) * TAU + (iu & 1) * (TAU / (ring_n * 2.0))
            body_pts.append((u, x_local, y_center, ry, rz, math.cos(theta), math.sin(theta)))

    photophores: list[tuple[float, float, float, float, float]] = []
    photo_count = 7
    for i in range(photo_count):
        u = lerp(0.18, 0.80, i / (photo_count - 1))
        profile = math.sin(math.pi * (u ** 0.76))
        ry = 0.215 * (profile ** 0.88) * (1.0 - 0.15 * u) + 0.022 * (1.0 - 0.55 * u)
        rz = 0.122 * (profile ** 0.92) * (1.0 - 0.12 * u) + 0.015
        x_local = lerp(0.50, -0.56, u)
        y_local = -ry * 0.54 + 0.024 * math.sin(u * math.pi) - 0.012 * u
        z_off = rz * 0.98
        frac = i / photo_count
        photophores.append((u, x_local, y_local, z_off, frac))
        photophores.append((u, x_local, y_local, -z_off, frac))

    return body_pts, photophores


def hero_motion_state(
    t: float,
    vis_half_x: float,
    vis_half_y: float,
    ripples: list[Ripple],
) -> tuple[float, float, float, float, float, float, float, float]:
    fade_in = smoothstep(t / 1.9)
    max_x = min(0.24, vis_half_x * 0.20)
    max_y = min(0.14, vis_half_y * 0.12)

    gx = max_x * math.sin(t * 0.34)
    gy = vis_half_y * 0.08 + max_y * math.sin(t * 0.68 + 0.4) - 0.35 * (1.0 - fade_in)
    gz = 0.16 * math.cos(t * 0.34)

    bank_yaw = 0.18 * math.cos(t * 0.34)
    pitch = 0.085 * math.cos(t * 0.68 + 0.4)
    roll = -0.065 * math.sin(t * 0.34)

    lure_boost = 0.0
    for rp in ripples:
        age = t - rp.t0
        if 0.0 <= age < rp.dur:
            b = smoothstep(age / 0.18) * (1.0 - smoothstep((age - 0.45) / (rp.dur - 0.45)))
            if b > lure_boost:
                lure_boost = b

    return gx, gy, gz, bank_yaw, pitch, roll, fade_in, lure_boost


# ---------------------------------------------------------------------------
# Main 3D ASCII Deep Sea Scene
# ---------------------------------------------------------------------------
class DeepSeaScene:
    def __init__(
        self,
        message: str = DEFAULT_MESSAGE,
        theme: str = DEFAULT_THEME,
        show_hud: bool = True,
        show_rays: bool = True,
    ) -> None:
        self.messages = [format_caption_phrase(s) for s in message.split("|") if s.strip()]
        self.show_rays = show_rays

        self.theme_idx = THEME_ORDER.index(theme) if theme in THEME_ORDER else THEME_ORDER.index(DEFAULT_THEME)
        self._prev_theme = THEMES[self.theme_name]
        self._theme_blend_start = -10.0
        self._theme_blend_dur = 0.65

        self.show_hud = show_hud
        self._hud_alpha = 1.0 if show_hud else 0.0
        self.auto_orbit = True
        self.user_yaw_target = 0.0
        self.user_yaw = 0.0
        self._last_t: float | None = None
        self.ripples: list[Ripple] = []
        self._lure_world: tuple[float, float, float] = (0.65, 0.12, 0.0)
        self._status_text = ""
        self._status_until = -1.0

        self.rng = random.Random(209)
        self.floor_and_kelp = AbyssalFloorAndKelp(self.rng)
        self.snow = MarineSnowField(self.rng)
        self.bubbles = RisingMicroBubbles(self.rng)
        self.schools = EllipticalFishSchools(self.rng)
        self.body_pts, self.photophores = build_lanternfish_geometry()

    @property
    def theme_name(self) -> str:
        return THEME_ORDER[self.theme_idx]

    def _current_theme(self, t: float) -> DeepSeaTheme:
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

    def trigger_ripple(self, t: float) -> None:
        lx, ly, lz = self._lure_world
        self.ripples.append(Ripple(t, lx, ly, lz))
        if len(self.ripples) > 6:
            self.ripples.pop(0)
        self._notify("bioluminescent ripple ~", t, 1.5)

    def nudge_yaw(self, delta: float, t: float) -> None:
        self.user_yaw_target = clamp(self.user_yaw_target + delta, -math.pi, math.pi)
        deg = int(round(math.degrees(self.user_yaw_target)))
        self._notify(f"angle {'+' if deg >= 0 else ''}{deg} deg", t, 1.4)

    def toggle_orbit(self, t: float) -> None:
        if abs(self.user_yaw_target) > 0.05:
            self.user_yaw_target = 0.0
            self.auto_orbit = True
            self._notify("camera recentered", t, 1.5)
        else:
            self.auto_orbit = not self.auto_orbit
            self._notify("orbit on" if self.auto_orbit else "orbit paused", t, 1.5)

    def toggle_hud(self, t: float) -> None:
        self.show_hud = not self.show_hud
        if self.show_hud:
            self._notify("hud on", t, 1.2)

    def reset_state(self) -> None:
        self.ripples.clear()
        self._theme_blend_start = -10.0
        self._prev_theme = THEMES[self.theme_name]
        self._last_t = None
        self._status_until = -1.0

    def _active_caption(self, t: float) -> tuple[str, float, int]:
        if not self.messages or t < 3.2:
            return ("", 0.0, 0)
        elapsed = t - 3.2
        if len(self.messages) == 1:
            msg = self.messages[0]
            return (msg, smoothstep(elapsed / 1.5), int(len(msg) * smoothstep(elapsed / 1.35)) + 1)
        msg_period = 6.4
        idx = int(elapsed / msg_period) % len(self.messages)
        local_t = elapsed - math.floor(elapsed / msg_period) * msg_period
        msg = self.messages[idx]
        vis = smoothstep(local_t / 1.05) * (1.0 - smoothstep((local_t - 5.2) / 0.90))
        return (msg, vis, int(len(msg) * smoothstep(local_t / 1.25)) + 1)

    def render_frame(self, t: float, width: int, height: int) -> str:
        if self._last_t is None or t < self._last_t:
            dt = 1.0 / 60.0
        else:
            dt = clamp(t - self._last_t, 0.001, 0.25)
        self._last_t = t

        self.user_yaw = lerp(self.user_yaw, self.user_yaw_target, 1.0 - math.exp(-dt * 7.5))
        self._hud_alpha = lerp(self._hud_alpha, 1.0 if self.show_hud else 0.0, 1.0 - math.exp(-dt * 10.0))
        if self.ripples:
            self.ripples = [rp for rp in self.ripples if (t - rp.t0) < rp.dur + 0.15]

        theme = self._current_theme(t)
        size = width * height
        chars: list[str] = [" "] * size
        colors: list[RGB] = [(0, 0, 0)] * size
        zbuf: list[float] = [-1e9] * size

        # Standard terminal cell aspect ratio (~0.50 width:height)
        cell_aspect = 0.50
        scale_h = (height - 2) / (2.38 * cell_aspect)
        scale_w = (width - 2) / 2.24
        scale = max(7.5, min(scale_h, scale_w))
        scale_y = scale * cell_aspect
        cx = width * 0.50
        cy = height * 0.48
        vis_half_x = (width * 0.50) / scale
        vis_half_y = (height * 0.50) / scale_y

        orbit_fade = smoothstep(t / 2.2) if self.auto_orbit else 0.0
        auto_yaw = 0.20 * math.sin(t * 0.22) * orbit_fade
        cam_yaw = auto_yaw + self.user_yaw
        cam_pitch = 0.052 * math.sin(t * 0.19 + 0.7) * orbit_fade
        cyaw, syaw = math.cos(cam_yaw), math.sin(cam_yaw)
        cpitch, spitch = math.cos(cam_pitch), math.sin(cam_pitch)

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
            rz_c = -1.8 if rz < -1.8 else (1.8 if rz > 1.8 else rz)
            persp = 1.0 / (1.0 - rz_c * 0.082)
            return (
                int(cx + rx * persp * scale + 0.5),
                int(cy - ry * persp * scale_y + 0.5),
                rz,
            )

        def plot(wx: float, wy: float, wz: float, ch: str, col: RGB, z_bias: float = 0.0) -> None:
            scol, srow, rz = project(wx, wy, wz)
            if 0 <= scol < width and 0 <= srow < height:
                idx = srow * width + scol
                z_val = rz + z_bias
                if z_val > zbuf[idx]:
                    zbuf[idx] = z_val
                    chars[idx] = ch
                    colors[idx] = col

        # -------------------------------------------------------------------
        # Layer 4: Bioluminescent Hero Lanternfish
        # -------------------------------------------------------------------
        gx, gy, gz, bank_yaw, pitch, roll, fade_in, lure_boost = hero_motion_state(
            t, vis_half_x, vis_half_y, self.ripples
        )
        hero_scale = clamp(min(vis_half_x * 0.72, vis_half_y * 0.78), 0.62, 1.04)
        cby, sby = math.cos(bank_yaw), math.sin(bank_yaw)
        cbp, sbp = math.cos(pitch), math.sin(pitch)
        cbr, sbr = math.cos(roll), math.sin(roll)

        def to_hero_world(bx: float, by: float, bz: float) -> tuple[float, float, float]:
            sx = bx * hero_scale
            sy = by * hero_scale
            sz = bz * hero_scale
            y1 = sy * cbr - sz * sbr
            z1 = sy * sbr + sz * cbr
            x2 = sx * cbp - y1 * sbp
            y2 = sx * sbp + y1 * cbp
            x3 = x2 * cby + z1 * sby
            z3 = -x2 * sby + z1 * cby
            return (x3 + gx, y2 + gy, z3 + gz)

        def swim_wave(u: float) -> float:
            amp = (0.02 + 0.11 * (clamp(u, 0.0, 1.35) ** 1.65)) * (1.0 + 0.28 * lure_boost)
            return amp * math.sin(t * 2.55 - u * 4.35)

        lure_bob = 0.025 * math.sin(t * 2.3 + 0.6)
        lure_loc = (0.76, 0.12 + lure_bob, swim_wave(0.0) * 0.35 + 0.02 * math.cos(t * 1.9))
        lure_world = to_hero_world(*lure_loc)
        self._lure_world = lure_world
        lure_pulse = 0.76 + 0.24 * math.sin(t * 2.4) + 0.42 * lure_boost

        if fade_in > 0.03:
            body_ramp_max = len(BODY_RAMP) - 1
            fin_ramp_max = len(FIN_RAMP) - 1

            # 4a. Sculpted 3D Fusiform Body
            for u, x_loc, y_c, ry, rz, ct, st in self.body_pts:
                wz_off = swim_wave(u)
                bx = x_loc
                by = y_c + ry * st
                bz = rz * ct + wz_off
                wx, wy, wz = to_hero_world(bx, by, bz)

                scol, srow, rz_cam = project(wx, wy, wz)
                if not (0 <= scol < width and 0 <= srow < height):
                    continue

                nx_loc = (0.42 - u) * 0.55
                ny_loc = (st / max(0.04, ry)) * 0.18
                nz_loc = (ct / max(0.04, rz)) * 0.14
                n_len = math.sqrt(nx_loc * nx_loc + ny_loc * ny_loc + nz_loc * nz_loc) or 1.0
                nnx, nny, nnz = nx_loc / n_len, ny_loc / n_len, nz_loc / n_len

                nx_w = nnx * cby + nnz * sby
                ny_w = nny
                nz_w = -nnx * sby + nnz * cby

                tz_n = -nx_w * syaw + nz_w * cyaw
                nz_cam = ny_w * spitch + tz_n * cpitch
                if nz_cam < -0.18:
                    continue

                idx = srow * width + scol
                if rz_cam <= zbuf[idx]:
                    continue

                ndotl = max(0.0, nx_w * lx + ny_w * ly + nz_w * lz)
                fresnel = (1.0 - clamp(abs(nz_cam))) ** 1.75

                d_lure = math.sqrt((bx - lure_loc[0]) ** 2 + (by - lure_loc[1]) ** 2 + (bz - lure_loc[2]) ** 2)
                lure_cast = math.exp(-(d_lure * d_lure) / 0.16) * 0.46 * lure_pulse

                lum = clamp(0.18 + 0.34 * ndotl + 0.48 * fresnel + lure_cast, 0.10, 1.0)
                if lum < 0.45:
                    col = lerp_rgb(theme.hero_deep, theme.hero_mid, lum / 0.45)
                elif lum < 0.80:
                    col = lerp_rgb(theme.hero_mid, theme.hero_rim, (lum - 0.45) / 0.35)
                else:
                    col = lerp_rgb(theme.hero_rim, theme.lure_peak, (lum - 0.80) / 0.20)

                zbuf[idx] = rz_cam
                chars[idx] = BODY_RAMP[int(lum * body_ramp_max)]
                colors[idx] = scale_rgb(col, fade_in)

            # 4b. Translucent Flowing Forked Caudal Tail Fin
            for iu in range(10):
                s = iu / 9.0
                bx = lerp(-0.54, -0.94, s)
                lat = swim_wave(1.0 + s * 0.35)
                half_spread = 0.035 + 0.25 * (s ** 0.86)
                fork_notch = (((s - 0.30) / 0.70) * half_spread * 0.56) if s > 0.30 else 0.0
                for iv in range(9):
                    v = (iv / 8.0) * 2.0 - 1.0
                    by = v * half_spread
                    if abs(by) < fork_notch:
                        continue
                    bz = lat + 0.025 * math.sin(s * 6.0 + v * 2.2 - t * 3.0)
                    wx, wy, wz = to_hero_world(bx, by, bz)
                    edge_boost = 0.26 if abs(v) > 0.72 else 0.0
                    lum = clamp((0.30 + edge_boost + 0.22 * (1.0 - s)) * (1.0 - 0.35 * s) + 0.20 * lure_boost, 0.14, 0.96)
                    col = lerp_rgb(theme.hero_deep, theme.hero_fin, lum)
                    if s > 0.82:
                        ch = ("/" if v > 0 else "\\") if abs(v) > 0.65 else "·"
                    elif abs(v) > 0.75:
                        ch = "/" if v > 0 else "\\"
                    else:
                        ch = FIN_RAMP[int(lum * fin_ramp_max)]
                    plot(wx, wy, wz, ch, scale_rgb(col, fade_in * 0.90), -0.01)

            # 4c. Sweeping Dorsal & Ventral Fins
            for i in range(12):
                s = i / 11.0
                u = lerp(0.26, 0.74, s)
                x_base = lerp(0.50, -0.56, u)
                arch = math.sin(s * math.pi)
                profile = math.sin(math.pi * (u ** 0.76))
                ry = 0.215 * (profile ** 0.88) * (1.0 - 0.15 * u) + 0.022 * (1.0 - 0.55 * u)
                lat = swim_wave(u)

                for h_step in range(1, 4):
                    hf = h_step / 3.0
                    bx = x_base - hf * 0.11
                    by = ry + 0.02 + arch * hf * 0.14
                    bz = lat + 0.018 * math.sin(t * 2.8 - s * 3.2) * hf
                    wx, wy, wz = to_hero_world(bx, by, bz)
                    lum = clamp(0.32 + 0.38 * (1.0 - hf * 0.45) + 0.18 * lure_boost, 0.15, 0.95)
                    col = lerp_rgb(theme.hero_mid, theme.hero_rim, lum)
                    ch = ("/" if s < 0.5 else "~") if h_step == 3 else ":"
                    plot(wx, wy, wz, ch, scale_rgb(col, fade_in * 0.84), -0.01)

                if 0.35 < s < 0.88:
                    vs = (s - 0.35) / 0.53
                    v_arch = math.sin(vs * math.pi)
                    for h_step in range(1, 3):
                        hf = h_step / 2.0
                        bx = x_base - hf * 0.09
                        by = -ry - 0.015 - v_arch * hf * 0.095
                        bz = lat + 0.016 * math.cos(t * 2.6 - s * 2.8) * hf
                        wx, wy, wz = to_hero_world(bx, by, bz)
                        col = lerp_rgb(theme.hero_deep, theme.hero_fin, 0.65)
                        plot(wx, wy, wz, "\\" if h_step == 2 else "·", scale_rgb(col, fade_in * 0.78), -0.01)

            # 4d. Feathering Pectoral Side Fins
            for side in (-1.0, 1.0):
                flutter = math.sin(t * 2.2 + (0.0 if side > 0 else 0.8))
                for i in range(6):
                    s = (i + 1) / 6.0
                    bx = 0.16 - s * 0.22
                    by = -0.06 - s * 0.08 + 0.022 * flutter * s
                    bz = side * (0.10 + s * 0.16) + swim_wave(0.32)
                    wx, wy, wz = to_hero_world(bx, by, bz)
                    col = lerp_rgb(theme.hero_mid, theme.hero_rim, 0.45 + 0.35 * (1.0 - s))
                    plot(wx, wy, wz, "·" if s > 0.72 else "~", scale_rgb(col, fade_in * 0.82), 0.02)

            # 4e. Luminous Eye & Signature Lateral Photophores
            photo_wave_pos = pos_mod(t * 0.38, 1.35)
            for u, px, py, pz, frac in self.photophores:
                wx, wy, wz = to_hero_world(px, py, pz + swim_wave(u))
                dw = frac - photo_wave_pos
                shimmer = math.exp(-(dw * dw) / 0.045)
                glow = clamp(0.45 + 0.55 * shimmer + 0.45 * lure_boost, 0.25, 1.0)
                col = lerp_rgb(theme.lure_glow, theme.lure_peak, glow)
                ch = "*" if glow > 0.80 else ("°" if glow > 0.55 else "·")
                plot(wx, wy, wz, ch, scale_rgb(col, fade_in * glow), 0.07)

            for side in (-1.0, 1.0):
                ex, ey, ez = to_hero_world(0.33, 0.045, side * 0.085 + swim_wave(0.14))
                eye_col = lerp_rgb(theme.lure_glow, theme.lure_peak, 0.72)
                plot(ex, ey, ez, "O", scale_rgb(eye_col, fade_in), 0.09)

            # 4f. Graceful Arching Illicium Stalk & Soft Glowing Lure
            stalk_steps = 10
            p0x, p0y = 0.36, 0.11
            p1x, p1y = 0.62, 0.30 + lure_bob * 0.6
            p2x, p2y = lure_loc[0], lure_loc[1]
            for i in range(stalk_steps):
                s = i / (stalk_steps - 1)
                omt = 1.0 - s
                bx = omt * omt * p0x + 2.0 * omt * s * p1x + s * s * p2x
                by = omt * omt * p0y + 2.0 * omt * s * p1y + s * s * p2y
                bz = lerp(swim_wave(0.10), lure_loc[2], s)
                wx, wy, wz = to_hero_world(bx, by, bz)
                ch = "/" if s < 0.35 else ("~" if s < 0.68 else "\\")
                col = lerp_rgb(theme.hero_rim, theme.lure_glow, s)
                plot(wx, wy, wz, ch, scale_rgb(col, fade_in * (0.58 + 0.42 * s)), 0.08)

            core_col = lerp_rgb(theme.lure_glow, theme.lure_peak, clamp(0.65 + 0.35 * lure_pulse))
            plot(lure_world[0], lure_world[1], lure_world[2], "@" if lure_pulse > 1.05 else "*", scale_rgb(core_col, fade_in), 0.16)

            halo_dirs = (
                (0.06, 0.00, 0.00),
                (-0.06, 0.00, 0.00),
                (0.00, 0.06, 0.00),
                (0.00, -0.06, 0.00),
                (0.04, 0.04, 0.03),
                (-0.04, -0.04, -0.03),
                (0.04, -0.04, 0.02),
                (-0.04, 0.04, -0.02),
            )
            for h_idx, (hx, hy, hz) in enumerate(halo_dirs):
                dist_m = (0.72 + 0.38 * lure_pulse) * hero_scale
                tw = 0.55 + 0.45 * math.sin(t * 3.4 + h_idx * 1.1)
                h_glow = clamp(0.45 * lure_pulse * tw, 0.0, 0.95)
                if h_glow < 0.16:
                    continue
                h_ch = "+" if (h_idx < 4 and lure_pulse > 0.95) else "·"
                plot(
                    lure_world[0] + hx * dist_m,
                    lure_world[1] + hy * dist_m,
                    lure_world[2] + hz * dist_m,
                    h_ch,
                    scale_rgb(theme.lure_glow, fade_in * h_glow),
                    0.12,
                )

        # -------------------------------------------------------------------
        # Layers 5, 3, 2, 1, 0
        # -------------------------------------------------------------------
        render_ripples(t, theme, self.ripples, plot)
        self.schools.render(t, vis_half_x, vis_half_y, theme, self.ripples, project, width, height, chars, colors, zbuf)
        self.snow.render(t, vis_half_x, vis_half_y, lure_world, theme, self.ripples, plot)
        self.bubbles.render(t, vis_half_x, vis_half_y, theme, self.ripples, plot)
        self.floor_and_kelp.render(t, vis_half_x, vis_half_y, theme, self.ripples, plot)

        if self.show_rays:
            draw_light_rays(t, width, height, theme, chars, colors, zbuf)

        letter_count = sum(1 for c in chars if c != " ")

        # -------------------------------------------------------------------
        # Minimalist Poetic Caption
        # -------------------------------------------------------------------
        msg, msg_vis, reveal = self._active_caption(t)
        if msg_vis > 0.03 and msg:
            msg_row = max(1, height - 3)
            start_col = max(0, (width - len(msg)) // 2)
            caption_col = scale_rgb(lerp_rgb(theme.lure_peak, theme.lure_glow, 0.35), msg_vis)
            for i, ch in enumerate(msg[:reveal]):
                col_i = start_col + i
                if 0 <= col_i < width and ch != " ":
                    idx = msg_row * width + col_i
                    chars[idx] = ch
                    colors[idx] = caption_col

        # -------------------------------------------------------------------
        # Subtle Corner HUD
        # -------------------------------------------------------------------
        def write_text(row: int, col: int, text: str, col_rgb: RGB) -> None:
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
            hud_dim = scale_rgb((126, 138, 178), ha)
            hud_hint = scale_rgb((92, 104, 142), ha)
            hud_accent = scale_rgb(theme.hud_accent, ha)

            timer_str = f"t {t:5.2f}s"
            write_text(0, width - len(timer_str) - 2, timer_str, hud_dim)

            if self._status_text and t < self._status_until:
                st_fade = smoothstep((self._status_until - t) / 0.55)
                write_text(0, 2, self._status_text, scale_rgb(hud_accent, st_fade))

            if height >= 12:
                depth_m = int(1180 + 24 * math.sin(t * 0.22) - gy * 45)
                lure_pct = int(clamp(56 + 18 * math.sin(t * 2.4) + 34 * lure_boost, 20, 100))
                stat1 = f"depth {depth_m}m"
                stat2 = f"lure {lure_pct}%"
                stat3 = f"letters {letter_count:,}  |  theme {self.theme_name}"
                write_text(height - 2, 2, stat1, hud_dim)
                write_text(height - 2, 2 + len(stat1) + 4, stat2, hud_accent if lure_pct > 82 else hud_dim)
                write_text(height - 1, 2, stat3, hud_dim)

                hint = "[space] ripple  [c] theme  [a/d] turn  [h] hud  [r] replay  [q] quit"
                if width - len(hint) - 2 > len(stat3) + 4:
                    write_text(height - 1, width - len(hint) - 2, hint, hud_hint)
                else:
                    short_hint = "[space] [c] [a/d] [h] [r] [q]"
                    if width - len(short_hint) - 2 > len(stat3) + 3:
                        write_text(height - 1, width - len(short_hint) - 2, short_hint, hud_hint)

        # -------------------------------------------------------------------
        # ANSI TrueColor Serialization
        # -------------------------------------------------------------------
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

        return "\033[H\033[48;2;0;0;3m" + "\n".join(out_lines) + "\033[0m"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Interactive 3D Deep Sea ASCII abyssal ecosystem.")
    parser.add_argument(
        "--msg",
        default=DEFAULT_MESSAGE,
        help='Custom caption; separate multiple phrases with "|" (default: "D E E P   S E A")',
    )
    parser.add_argument(
        "--theme",
        choices=THEME_ORDER,
        default=DEFAULT_THEME,
        help=f"Initial color theme (default: {DEFAULT_THEME})",
    )
    parser.add_argument(
        "--no-rays",
        action="store_true",
        default=False,
        help="Disable subtle overhead ocean light rays",
    )
    parser.add_argument(
        "--no-hud",
        action="store_true",
        default=False,
        help="Start with the corner HUD hidden (clean mode; toggle anytime with 'h')",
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
    if os.name == "nt":
        default_w = max(20, term.columns - 1)
        default_h = max(10, term.lines - 1)
    else:
        default_w = term.columns
        default_h = term.lines
    return (args.width or default_w, args.height or default_h)


def main() -> None:
    args = parse_args()
    scene = DeepSeaScene(
        message=args.msg,
        theme=args.theme,
        show_hud=not args.no_hud,
        show_rays=not args.no_rays,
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
            sys.stdout.write("\033[?1049h\033[?25l\033[48;2;0;0;3m\033[2J")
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
                            scene.trigger_ripple(t)
                        elif key == "c":
                            scene.cycle_theme(t)
                        elif key in ("left", "a"):
                            scene.nudge_yaw(-0.22, t)
                        elif key in ("right", "d"):
                            scene.nudge_yaw(0.22, t)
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
                        sys.stdout.write("\033[48;2;0;0;3m\033[2J")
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
