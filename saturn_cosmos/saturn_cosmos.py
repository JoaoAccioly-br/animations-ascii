#!/usr/bin/env python3
"""
Saturn Cosmos — Interactive 3D Terminal ASCII Animation (Pure Python, zero dependencies)
Works on Linux, macOS, and Windows (PowerShell / CMD / Windows Terminal).

Usage:
    python3 saturn_cosmos.py
    python3 saturn_cosmos.py --theme eclipse
    python3 saturn_cosmos.py --msg "S A T U R N   C O S M O S|A D R I F T   I N   S T A R S"
    python3 saturn_cosmos.py --no-hud

Interactive Controls:
    Space       Trigger a meteor shower & shimmering light wave across the rings
    c           Cycle color theme (smooth cosmic crossfade)
    Left / Right (or a / d)  Orbit camera around Saturn in 3D
    o / 0       Recenter camera / toggle auto-orbit
    h           Toggle HUD (clean mode)
    r           Replay cosmic emergence & ring unfurl animation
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
DEFAULT_MESSAGE = "S A T U R N   C O S M O S"
DEFAULT_FPS = 60
DEFAULT_THEME = "gold"

PLANET_RAMP = " .·,:;~=+*oO0#%@"
RING_RAMP = " .·:-~=+*x#@"

TAU = math.tau

RGB = tuple[int, int, int]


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
# 5 Cosmic Color Themes (Full Atmospheric & Lighting Crossfade)
# ---------------------------------------------------------------------------
THEME_ORDER = ["gold", "ice", "nebula", "crimson", "eclipse"]


class CosmosTheme:
    __slots__ = (
        "planet_dark",
        "planet_band_a",
        "planet_band_b",
        "planet_hi",
        "rim_col",
        "rim_strength",
        "eclipse_darken",
        "ring_dark",
        "ring_mid",
        "ring_hi",
        "ring_spark",
        "moon_titan",
        "moon_enceladus",
        "moon_rhea",
        "nebula_col",
        "meteor_col",
        "hud_accent",
    )

    def __init__(
        self,
        planet_dark: RGB,
        planet_band_a: RGB,
        planet_band_b: RGB,
        planet_hi: RGB,
        rim_col: RGB,
        rim_strength: float,
        eclipse_darken: float,
        ring_dark: RGB,
        ring_mid: RGB,
        ring_hi: RGB,
        ring_spark: RGB,
        moon_titan: RGB,
        moon_enceladus: RGB,
        moon_rhea: RGB,
        nebula_col: RGB,
        meteor_col: RGB,
        hud_accent: RGB,
    ) -> None:
        self.planet_dark = planet_dark
        self.planet_band_a = planet_band_a
        self.planet_band_b = planet_band_b
        self.planet_hi = planet_hi
        self.rim_col = rim_col
        self.rim_strength = rim_strength
        self.eclipse_darken = eclipse_darken
        self.ring_dark = ring_dark
        self.ring_mid = ring_mid
        self.ring_hi = ring_hi
        self.ring_spark = ring_spark
        self.moon_titan = moon_titan
        self.moon_enceladus = moon_enceladus
        self.moon_rhea = moon_rhea
        self.nebula_col = nebula_col
        self.meteor_col = meteor_col
        self.hud_accent = hud_accent


THEMES: dict[str, CosmosTheme] = {
    "gold": CosmosTheme(
        planet_dark=(56, 38, 22),
        planet_band_a=(196, 154, 96),
        planet_band_b=(236, 206, 146),
        planet_hi=(255, 246, 214),
        rim_col=(255, 232, 176),
        rim_strength=0.22,
        eclipse_darken=0.0,
        ring_dark=(78, 62, 46),
        ring_mid=(198, 174, 134),
        ring_hi=(252, 238, 204),
        ring_spark=(255, 252, 236),
        moon_titan=(244, 186, 102),
        moon_enceladus=(226, 242, 255),
        moon_rhea=(204, 198, 188),
        nebula_col=(54, 46, 74),
        meteor_col=(255, 238, 196),
        hud_accent=(246, 204, 132),
    ),
    "ice": CosmosTheme(
        planet_dark=(18, 42, 86),
        planet_band_a=(68, 152, 224),
        planet_band_b=(132, 212, 252),
        planet_hi=(232, 250, 255),
        rim_col=(172, 238, 255),
        rim_strength=0.30,
        eclipse_darken=0.0,
        ring_dark=(38, 72, 114),
        ring_mid=(128, 204, 244),
        ring_hi=(226, 248, 255),
        ring_spark=(255, 255, 255),
        moon_titan=(164, 216, 255),
        moon_enceladus=(240, 252, 255),
        moon_rhea=(186, 212, 238),
        nebula_col=(26, 56, 98),
        meteor_col=(188, 242, 255),
        hud_accent=(126, 216, 255),
    ),
    "nebula": CosmosTheme(
        planet_dark=(52, 18, 78),
        planet_band_a=(162, 74, 214),
        planet_band_b=(232, 124, 226),
        planet_hi=(255, 216, 252),
        rim_col=(246, 162, 255),
        rim_strength=0.32,
        eclipse_darken=0.0,
        ring_dark=(76, 36, 106),
        ring_mid=(194, 118, 234),
        ring_hi=(252, 208, 255),
        ring_spark=(255, 242, 255),
        moon_titan=(244, 154, 216),
        moon_enceladus=(214, 216, 255),
        moon_rhea=(204, 178, 234),
        nebula_col=(72, 32, 96),
        meteor_col=(248, 184, 255),
        hud_accent=(226, 134, 248),
    ),
    "crimson": CosmosTheme(
        planet_dark=(64, 14, 18),
        planet_band_a=(198, 56, 48),
        planet_band_b=(246, 126, 74),
        planet_hi=(255, 224, 172),
        rim_col=(255, 174, 112),
        rim_strength=0.28,
        eclipse_darken=0.0,
        ring_dark=(86, 34, 28),
        ring_mid=(218, 112, 72),
        ring_hi=(255, 212, 154),
        ring_spark=(255, 244, 216),
        moon_titan=(255, 168, 96),
        moon_enceladus=(255, 226, 206),
        moon_rhea=(218, 162, 148),
        nebula_col=(74, 26, 34),
        meteor_col=(255, 204, 152),
        hud_accent=(252, 126, 86),
    ),
    "eclipse": CosmosTheme(
        planet_dark=(8, 16, 18),
        planet_band_a=(18, 38, 40),
        planet_band_b=(28, 62, 62),
        planet_hi=(152, 255, 224),
        rim_col=(118, 255, 208),
        rim_strength=1.18,
        eclipse_darken=0.72,
        ring_dark=(22, 56, 54),
        ring_mid=(118, 212, 192),
        ring_hi=(228, 255, 246),
        ring_spark=(246, 255, 252),
        moon_titan=(148, 244, 212),
        moon_enceladus=(234, 252, 248),
        moon_rhea=(166, 208, 202),
        nebula_col=(20, 56, 54),
        meteor_col=(176, 255, 228),
        hud_accent=(116, 248, 204),
    ),
}


def lerp_theme(a: CosmosTheme, b: CosmosTheme, t: float) -> CosmosTheme:
    if t >= 0.999:
        return b
    if t <= 0.001:
        return a
    return CosmosTheme(
        planet_dark=lerp_rgb(a.planet_dark, b.planet_dark, t),
        planet_band_a=lerp_rgb(a.planet_band_a, b.planet_band_a, t),
        planet_band_b=lerp_rgb(a.planet_band_b, b.planet_band_b, t),
        planet_hi=lerp_rgb(a.planet_hi, b.planet_hi, t),
        rim_col=lerp_rgb(a.rim_col, b.rim_col, t),
        rim_strength=lerp(a.rim_strength, b.rim_strength, t),
        eclipse_darken=lerp(a.eclipse_darken, b.eclipse_darken, t),
        ring_dark=lerp_rgb(a.ring_dark, b.ring_dark, t),
        ring_mid=lerp_rgb(a.ring_mid, b.ring_mid, t),
        ring_hi=lerp_rgb(a.ring_hi, b.ring_hi, t),
        ring_spark=lerp_rgb(a.ring_spark, b.ring_spark, t),
        moon_titan=lerp_rgb(a.moon_titan, b.moon_titan, t),
        moon_enceladus=lerp_rgb(a.moon_enceladus, b.moon_enceladus, t),
        moon_rhea=lerp_rgb(a.moon_rhea, b.moon_rhea, t),
        nebula_col=lerp_rgb(a.nebula_col, b.nebula_col, t),
        meteor_col=lerp_rgb(a.meteor_col, b.meteor_col, t),
        hud_accent=lerp_rgb(a.hud_accent, b.hud_accent, t),
    )


# Perspective constant matching exact analytical ray-cast & point projection
PERSP_K = 0.082
CAM_DIST = 1.0 / PERSP_K

# Saturn geometry constants (oblate gas giant + realistic C/B/Cassini/A rings)
SATURN_R = 0.54
SATURN_OBLATE = 0.90  # Real Saturn polar flattening (~10%)
RING_C_IN = 0.69
RING_B_IN = 0.84
CASSINI_IN = 1.15
CASSINI_OUT = 1.24
RING_A_OUT = 1.54

# Solar key light from upper-left-front (casts iconic Saturn shadow onto back-right rings!)
_LX, _LY, _LZ = -0.58, 0.42, 0.70
_LLEN = math.sqrt(_LX * _LX + _LY * _LY + _LZ * _LZ)
SUN_WORLD = (_LX / _LLEN, _LY / _LLEN, _LZ / _LLEN)


# ---------------------------------------------------------------------------
# 3D Rotation Helpers (Saturn Axial Tilt + Camera Orientation)
# ---------------------------------------------------------------------------
def build_saturn_basis() -> tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]:
    """
    Build orthonormal basis for Saturn tilted dramatically in 3D:
    roll ~23 deg around Z + pitch ~22 deg around X so the rings sweep
    diagonally and reveal the crisp Cassini Division and front/back occlusion.
    """
    roll = math.radians(-22.0)
    tilt = math.radians(24.0)
    cr, sr = math.cos(roll), math.sin(roll)
    ct, st = math.cos(tilt), math.sin(tilt)
    # R = Rz(roll) * Rx(tilt)
    r0 = (cr, -sr * ct, sr * st)
    r1 = (sr, cr * ct, -cr * st)
    r2 = (0.0, st, ct)
    return (r0, r1, r2)


SATURN_MAT = build_saturn_basis()


def saturn_to_world(lx: float, ly: float, lz: float) -> tuple[float, float, float]:
    r0, r1, r2 = SATURN_MAT
    return (
        r0[0] * lx + r0[1] * ly + r0[2] * lz,
        r1[0] * lx + r1[1] * ly + r1[2] * lz,
        r2[0] * lx + r2[1] * ly + r2[2] * lz,
    )


def world_to_saturn(wx: float, wy: float, wz: float) -> tuple[float, float, float]:
    r0, r1, r2 = SATURN_MAT
    return (
        r0[0] * wx + r1[0] * wy + r2[0] * wz,
        r0[1] * wx + r1[1] * wy + r2[1] * wz,
        r0[2] * wx + r1[2] * wy + r2[2] * wz,
    )


SUN_LOCAL = world_to_saturn(SUN_WORLD[0], SUN_WORLD[1], SUN_WORLD[2])


def point_in_saturn_shadow(px: float, py: float, pz: float) -> float:
    """
    Test if a Saturn-local point (px, py, pz) lies inside Saturn's shadow
    away from SUN_LOCAL. Returns [0.0=fully lit .. 1.0=deep umbra] with soft penumbra.
    """
    sx, sy, sz = SUN_LOCAL
    # Scale Y by 1/SATURN_OBLATE to turn oblate spheroid into unit-aspect sphere of radius SATURN_R
    inv_ob = 1.0 / SATURN_OBLATE
    ox, oy, oz = px, py * inv_ob, pz
    dx, dy, dz = sx, sy * inv_ob, sz
    a = dx * dx + dy * dy + dz * dz
    b = 2.0 * (ox * dx + oy * dy + oz * dz)
    # Only shadow if the planet lies in the +SUN direction (t > 0 => b < 0)
    if b >= 0.0:
        return 0.0
    t_closest = -b / (2.0 * a)
    cx = ox + dx * t_closest
    cy = oy + dy * t_closest
    cz = oz + dz * t_closest
    dist = math.sqrt(cx * cx + cy * cy + cz * cz)
    # Soft penumbra between 0.96*R and 1.05*R
    return 1.0 - smoothstep((dist - SATURN_R * 0.94) / (SATURN_R * 0.12))


def ring_density_at(r: float) -> float:
    """Return Saturn ring optical density [0..1] with C ring, B ring, Cassini Division & A ring."""
    if r < RING_C_IN or r > RING_A_OUT:
        return 0.0
    if CASSINI_IN <= r <= CASSINI_OUT:
        return 0.0  # Crisp Cassini Division gap!

    # Fine concentric ringlets
    ringlets = 0.86 + 0.14 * math.sin(r * 74.0) * math.cos(r * 29.0)
    if r < RING_B_IN:
        # C Ring (delicate translucent inner crepe ring)
        u = (r - RING_C_IN) / (RING_B_IN - RING_C_IN)
        return clamp((0.24 + 0.28 * u) * ringlets, 0.0, 0.56)
    elif r < CASSINI_IN:
        # B Ring (densest, brightest main band)
        u = (r - RING_B_IN) / (CASSINI_IN - RING_B_IN)
        profile = 0.72 + 0.28 * math.sin(u * math.pi)
        return clamp(profile * ringlets, 0.45, 1.0)
    else:
        # A Ring (silky outer ring with subtle Encke gap around r=1.44)
        u = (r - CASSINI_OUT) / (RING_A_OUT - CASSINI_OUT)
        encke = 1.0 - 0.68 * math.exp(-((r - 1.445) / 0.015) ** 2)
        edge = smoothstep(u / 0.08) * smoothstep((1.0 - u) / 0.10)
        return clamp((0.62 + 0.22 * (1.0 - u)) * encke * edge * ringlets, 0.0, 0.92)


# ---------------------------------------------------------------------------
# Orbiting Moons (Titan, Enceladus, Rhea) with True Planetary Eclipses
# ---------------------------------------------------------------------------
class Moons:
    def __init__(self) -> None:
        # (name, orbit_r, incl_rad, ang_speed, phase0, size_type)
        self.specs = [
            ("titan", 1.76, 0.14, 0.42, 0.6, 2),
            ("enceladus", 1.38, -0.10, 0.74, 2.7, 1),
            ("rhea", 1.98, 0.24, -0.32, 4.5, 0),
        ]

    def active_moons(
        self,
        t: float,
        theme: CosmosTheme,
    ) -> list[tuple[float, float, float, int, float, RGB, list[tuple[float, float, float, float]]]]:
        """
        Return [(wx, wy, wz, size_type, lit_factor, rgb, trail_pts), ...].
        Moons orbit in inclined planes around Saturn and dim into eclipse behind it!
        """
        fade = smoothstep((t - 1.6) / 1.4)
        if fade <= 0.03:
            return []

        out = []
        for name, rad, incl, spd, ph0, size_type in self.specs:
            ang = ph0 + t * spd
            ci, si = math.cos(incl), math.sin(incl)

            def pos_at(a: float) -> tuple[float, float, float]:
                lx = math.cos(a) * rad
                lz_flat = math.sin(a) * rad
                ly = lz_flat * si
                lz = lz_flat * ci
                return (lx, ly, lz)

            lx, ly, lz = pos_at(ang)
            sh = point_in_saturn_shadow(lx, ly, lz)
            lit = lerp(1.0, 0.18, sh) * fade

            base_col = (
                theme.moon_titan if name == "titan"
                else (theme.moon_enceladus if name == "enceladus" else theme.moon_rhea)
            )
            wx, wy, wz = saturn_to_world(lx, ly, lz)

            # Subtle icy plume / orbital shimmer trail behind Enceladus
            trail: list[tuple[float, float, float, float]] = []
            if name == "enceladus":
                for k in (1, 2, 3):
                    tlx, tly, tlz = pos_at(ang - k * 0.11 * (1.0 if spd > 0 else -1.0))
                    twx, twy, twz = saturn_to_world(tlx, tly, tlz)
                    trail.append((twx, twy, twz, (1.0 - k * 0.28) * lit))

            out.append((wx, wy, wz, size_type, lit, scale_rgb(base_col, lit), trail))
        return out


# ---------------------------------------------------------------------------
# Sparkling Ice-Crystal Ring Dust (Keplerian Rotation)
# ---------------------------------------------------------------------------
class RingSparkles:
    def __init__(self, rng: random.Random) -> None:
        self.motes = []
        for _ in range(34):
            # Place sparkles in B Ring or A Ring (skipping Cassini Division)
            if rng.random() < 0.62:
                r = rng.uniform(RING_B_IN + 0.02, CASSINI_IN - 0.02)
            else:
                r = rng.uniform(CASSINI_OUT + 0.02, RING_A_OUT - 0.03)
            ang0 = rng.uniform(0.0, TAU)
            spd = 0.72 / (r ** 1.5)  # Keplerian differential rotation
            tw_ph = rng.uniform(0.0, TAU)
            tw_spd = rng.uniform(2.8, 5.8)
            self.motes.append((r, ang0, spd, tw_ph, tw_spd))

    def active_sparkles(
        self,
        t: float,
        ring_reveal_r: float,
        ring_wave_r: float,
        theme: CosmosTheme,
    ) -> list[tuple[float, float, float, str, RGB]]:
        out = []
        for r, ang0, spd, tw_ph, tw_spd in self.motes:
            if r > ring_reveal_r:
                continue
            ang = ang0 + t * spd
            lx = math.cos(ang) * r
            lz = math.sin(ang) * r
            sh = point_in_saturn_shadow(lx, 0.0, lz)
            if sh > 0.65:
                continue

            wave_boost = math.exp(-((r - ring_wave_r) / 0.10) ** 2) if ring_wave_r > 0.0 else 0.0
            tw = ((0.5 + 0.5 * math.sin(t * tw_spd + tw_ph)) ** 3.2) + 0.95 * wave_boost
            if tw < 0.52:
                continue
            wx, wy, wz = saturn_to_world(lx, 0.0, lz)
            ch = "*" if tw > 0.92 else ("+" if tw > 0.72 else "·")
            col = scale_rgb(theme.ring_spark, clamp(tw * (1.0 - 0.75 * sh), 0.0, 1.0))
            out.append((wx, wy, wz, ch, col))
        return out


# ---------------------------------------------------------------------------
# Deep-Space Multi-Layer Parallax Starfield, Cosmic Dust & Meteor Showers
# ---------------------------------------------------------------------------
class CosmosBackground:
    def __init__(self, rng: random.Random) -> None:
        # 3 depth layers for gentle 3D camera parallax
        self.stars = []
        for i in range(150):
            layer = 0 if i < 70 else (1 if i < 120 else 2)
            nx = rng.random()
            ny = rng.random()
            ph = rng.uniform(0.0, TAU)
            spd = rng.uniform(0.6, 2.3)
            ch = rng.choice((".", ".", ".", "·", "'", "+")) if layer < 2 else rng.choice(("·", "+", "*"))
            tint = rng.choice([
                (215, 224, 248),
                (252, 236, 214),
                (204, 218, 255),
                (244, 214, 246),
            ])
            parallax = 0.04 if layer == 0 else (0.09 if layer == 1 else 0.16)
            self.stars.append((nx, ny, ph, spd, ch, tint, parallax))

        self.beacons = [
            (0.09, 0.15, 0.3, 0.88, 3),
            (0.89, 0.18, 1.9, 0.94, 3),
            (0.14, 0.78, 3.1, 0.85, 3),
            (0.86, 0.76, 4.4, 0.92, 3),
            (0.24, 0.24, 2.2, 1.04, 2),
            (0.76, 0.28, 5.0, 0.96, 2),
        ]

        # Periodic lone comets crossing the cosmos
        self.comet_presets = [
            (0.08, 0.14,  0.42, 0.18),
            (0.90, 0.12, -0.44, 0.20),
            (0.18, 0.08,  0.38, 0.24),
            (0.82, 0.22, -0.40, 0.16),
        ]
        self.comet_start = 5.4
        self.comet_period = 10.6
        self.comet_dur = 1.25

        # Pre-seeded interactive meteor shower tracks (launched on Spacebar / click!)
        self.shower_seeds = [
            (
                rng.uniform(0.05, 0.95),
                rng.uniform(0.03, 0.42),
                rng.uniform(0.26, 0.46),
                rng.uniform(0.14, 0.28),
                rng.uniform(0.0, 0.85),
                rng.uniform(0.72, 1.15),
            )
            for _ in range(11)
        ]

    def _draw_streak(
        self,
        sx: float,
        sy: float,
        dx: float,
        dy: float,
        p: float,
        tint: RGB,
        w: int,
        h: int,
        chars: list[str],
        colors: list[RGB],
        zbuf: list[float],
        tail_len: int = 14,
    ) -> None:
        env = smoothstep(p / 0.15) * (1.0 - smoothstep((p - 0.65) / 0.35))
        if env <= 0.04:
            return
        prog = 1.0 - (1.0 - p) * (1.0 - p) * 0.30 - (1.0 - p) * 0.70
        hx = (sx + dx * prog) * w
        hy = (sy + dy * prog) * h
        vx, vy = dx * w, dy * h
        vlen = math.hypot(vx, vy) + 1e-6
        ux, uy = vx / vlen, vy / vlen
        diag_ch = "\\" if dx > 0 else "/"

        for step in range(tail_len):
            frac = 1.0 - step / tail_len
            bright = (frac ** 1.45) * env
            if bright < 0.08:
                continue
            cx = int(round(hx - ux * step * 0.92))
            cy = int(round(hy - uy * step * 0.48))
            if 0 <= cx < w and 0 <= cy < h:
                cell = cy * w + cx
                if zbuf[cell] > -8.6:
                    continue
                if step == 0:
                    ch = "*"
                    col = scale_rgb((255, 254, 255), min(1.0, bright * 1.2))
                elif step <= 2:
                    ch = "+" if step == 1 else diag_ch
                    col = scale_rgb(tint, min(1.0, bright * 1.0))
                elif step <= 7:
                    ch = diag_ch if abs(uy) > 0.24 else "-"
                    col = scale_rgb(tint, bright * 0.80)
                else:
                    ch = ":" if step <= 10 else "."
                    col = scale_rgb(tint, bright * 0.56)
                chars[cell] = ch
                colors[cell] = col
                zbuf[cell] = -8.9

    def draw(
        self,
        t: float,
        w: int,
        h: int,
        cam_yaw: float,
        theme: CosmosTheme,
        manual_showers: list[tuple[float, float]],
        chars: list[str],
        colors: list[RGB],
        zbuf: list[float],
    ) -> int:
        """Draw subtle Milky Way dust, parallax stars, beacons, comets & meteor showers. Returns active meteor count."""
        fade_in = smoothstep(t / 1.4)
        active_meteors = 0

        # 1. Subtle diagonal Milky Way cosmic dust band
        if fade_in > 0.05:
            dust_shift = -cam_yaw * 0.05
            for r in range(h):
                yn = r / max(1, h)
                row_start = r * w
                # Diagonal galactic plane running from lower-left toward upper-right
                band_center = (0.18 + (1.0 - yn) * 0.68 + dust_shift) % 1.0
                for c in range(w):
                    hv = (c * 374761393 + r * 668265263) & 0xFFFFFFFF
                    hv = ((hv ^ (hv >> 13)) * 1274126177) & 0xFFFFFFFF
                    if (hv >> 27) > 3:
                        continue
                    idx = row_start + c
                    if zbuf[idx] > -9.6:
                        continue
                    xn = c / max(1, w)
                    dist = abs(xn - band_center)
                    if dist > 0.20:
                        continue
                    wisp = 0.5 + 0.5 * math.sin(xn * 18.0 + yn * 11.0)
                    strength = ((1.0 - dist / 0.20) ** 1.8) * wisp * fade_in
                    if strength < 0.14:
                        continue
                    chars[idx] = ":" if strength > 0.62 else ("·" if strength > 0.36 else ".")
                    colors[idx] = scale_rgb(theme.nebula_col, strength * 0.92)
                    zbuf[idx] = -9.8

        # 2. Multi-layer parallax starfield
        for nx, ny, ph, spd, ch, tint, par in self.stars:
            col = int(((nx - cam_yaw * par) % 1.0) * w)
            row = int(ny * h)
            if 0 <= col < w and 0 <= row < h:
                idx = row * w + col
                if zbuf[idx] > -9.2:
                    continue
                tw = (0.20 + 0.80 * (0.5 + 0.5 * math.sin(t * spd + ph))) * fade_in
                if tw > 0.22:
                    chars[idx] = ch
                    colors[idx] = scale_rgb(tint, tw * 0.82)
                    zbuf[idx] = -9.5

        # 3. 4-point starburst beacons
        for nx, ny, ph, spd, max_r in self.beacons:
            pulse = 0.5 + 0.5 * math.sin(t * spd + ph)
            intensity = (0.16 + 0.84 * (pulse * pulse)) * fade_in
            if intensity < 0.16:
                continue
            cx = int(((nx - cam_yaw * 0.08) % 1.0) * w)
            cy = int(ny * h)
            r_now = int(round(1 + (max_r - 1) * intensity))
            if 0 <= cx < w and 0 <= cy < h:
                idx = cy * w + cx
                if zbuf[idx] <= -9.1:
                    chars[idx] = "*" if intensity > 0.48 else "+"
                    colors[idx] = scale_rgb((248, 246, 255), min(1.0, intensity * 1.05))
                    zbuf[idx] = -9.2
            for step in range(1, r_now + 1):
                fall = (1.0 - step / (r_now + 0.9)) * intensity
                if fall < 0.14:
                    continue
                rc = scale_rgb((212, 218, 238), fall * 0.78)
                for sx in (-step * 2, step * 2):
                    x = cx + sx
                    if 0 <= x < w and 0 <= cy < h:
                        idx = cy * w + x
                        if zbuf[idx] <= -9.1:
                            chars[idx] = "-" if step < r_now else "."
                            colors[idx] = rc
                            zbuf[idx] = -9.3
                for sy in (-step, step):
                    y = cy + sy
                    if 0 <= cx < w and 0 <= y < h:
                        idx = y * w + cx
                        if zbuf[idx] <= -9.1:
                            chars[idx] = "|" if step < r_now else "."
                            colors[idx] = rc
                            zbuf[idx] = -9.3

        # 4. Periodic lone comet
        if t >= self.comet_start:
            elapsed = t - self.comet_start
            c_idx = int(elapsed // self.comet_period)
            local_t = elapsed - c_idx * self.comet_period
            if local_t < self.comet_dur:
                sx, sy, dx, dy = self.comet_presets[c_idx % len(self.comet_presets)]
                self._draw_streak(sx, sy, dx, dy, local_t / self.comet_dur, theme.meteor_col, w, h, chars, colors, zbuf, 16)
                active_meteors += 1

        # 5. Interactive Spacebar / click Meteor Shower!
        for sh_idx, (st_t, s_dir) in enumerate(manual_showers):
            for k, (sx0, sy0, dx_mag, dy_mag, delay, dur) in enumerate(self.shower_seeds):
                age = (t - st_t) - delay
                if 0.0 <= age < dur:
                    sx = (sx0 + sh_idx * 0.17) % 0.92 + 0.04
                    dx = dx_mag * s_dir
                    self._draw_streak(sx, sy0, dx, dy_mag, age / dur, theme.meteor_col, w, h, chars, colors, zbuf, 13)
                    active_meteors += 1

        return active_meteors


# ---------------------------------------------------------------------------
# Main Scene Renderer
# ---------------------------------------------------------------------------
class SaturnCosmosScene:
    def __init__(
        self,
        message: str,
        theme: str = DEFAULT_THEME,
        show_hud: bool = True,
    ) -> None:
        self.messages = [part.strip() for part in message.split("|") if part.strip()]
        self.message = self.messages[0] if self.messages else ""

        self.theme_idx = THEME_ORDER.index(theme) if theme in THEME_ORDER else 0
        self._prev_theme: CosmosTheme = THEMES[THEME_ORDER[self.theme_idx]]
        self._theme_blend_start: float = -10.0
        self._theme_blend_dur: float = 0.65

        self.show_hud = show_hud
        self._hud_alpha = 1.0 if show_hud else 0.0
        self.auto_orbit = True
        self.user_yaw_target = 0.0
        self.user_yaw = 0.0
        self._last_t: float | None = None
        self.manual_showers: list[tuple[float, float]] = []
        self._shower_counter = 0
        self._status_text = ""
        self._status_until = -1.0

        self.rng = random.Random(2026)
        self.moons = Moons()
        self.ring_sparkles = RingSparkles(self.rng)
        self.cosmos = CosmosBackground(self.rng)

    @property
    def theme_name(self) -> str:
        return THEME_ORDER[self.theme_idx]

    def _current_theme(self, t: float) -> CosmosTheme:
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

    def trigger_meteor_shower(self, t: float) -> None:
        self._shower_counter += 1
        s_dir = 1.0 if (self._shower_counter % 2 == 1) else -1.0
        self.manual_showers.append((t, s_dir))
        self.manual_showers = [(st, sd) for st, sd in self.manual_showers if (t - st) < 3.0]
        self._notify("meteor shower *", t, dur=1.6)

    def nudge_yaw(self, delta: float, t: float) -> None:
        self.user_yaw_target = clamp(self.user_yaw_target + delta, -math.pi, math.pi)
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
        self.manual_showers.clear()
        self._theme_blend_start = -10.0
        self._prev_theme = THEMES[self.theme_name]
        self._last_t = None
        self._status_until = -1.0

    def _active_caption(self, t: float) -> tuple[str, float, int]:
        if not self.messages or t < 3.4:
            return ("", 0.0, 0)
        elapsed = t - 3.4
        if len(self.messages) == 1:
            msg = self.messages[0]
            vis = smoothstep(elapsed / 1.5)
            reveal = int(len(msg) * smoothstep(elapsed / 1.35)) + 1
            return (msg, vis, reveal)

        msg_period = 6.2
        idx = int(elapsed // msg_period) % len(self.messages)
        local_t = elapsed - int(elapsed // msg_period) * msg_period
        msg = self.messages[idx]
        vis = smoothstep(local_t / 1.05) * (1.0 - smoothstep((local_t - 5.05) / 0.90))
        reveal = int(len(msg) * smoothstep(local_t / 1.25)) + 1
        return (msg, vis, reveal)

    def render_frame(self, t: float, width: int, height: int) -> str:
        if self._last_t is None or t < self._last_t:
            dt = 1.0 / 30.0
        else:
            dt = clamp(t - self._last_t, 0.001, 0.25)
        self._last_t = t

        self.user_yaw = lerp(self.user_yaw, self.user_yaw_target, 1.0 - math.exp(-dt * 8.5))
        self._hud_alpha = lerp(self._hud_alpha, 1.0 if self.show_hud else 0.0, 1.0 - math.exp(-dt * 10.0))

        if self.manual_showers:
            self.manual_showers = [(st, sd) for st, sd in self.manual_showers if (t - st) < 3.0]

        theme = self._current_theme(t)

        size = width * height
        chars = [" "] * size
        colors: list[RGB] = [(0, 0, 0)] * size
        zbuf = [-1e9] * size

        scale_h = (height - 4) / 1.38
        scale_w = (width - 4) / 3.45
        scale = max(8.0, min(scale_h, scale_w))
        scale_y = scale * 0.50
        cx = width * 0.50
        cy = height * 0.49

        # Smooth 3D camera orbit + gentle pitch sway
        orbit_fade = smoothstep(t / 2.2) if self.auto_orbit else 0.0
        auto_yaw = (0.26 * math.sin(t * 0.22) + 0.06 * math.sin(t * 0.51)) * orbit_fade
        cam_yaw = auto_yaw + self.user_yaw
        cam_pitch = (0.08 * math.sin(t * 0.19 + 0.6)) * orbit_fade
        cyaw, syaw = math.cos(cam_yaw), math.sin(cam_yaw)
        cpitch, spitch = math.cos(cam_pitch), math.sin(cam_pitch)

        def project(wx: float, wy: float, wz: float) -> tuple[int, int, float]:
            rx = wx * cyaw + wz * syaw
            tz = -wx * syaw + wz * cyaw
            ry = wy * cpitch - tz * spitch
            rz = wy * spitch + tz * cpitch
            rz_c = -2.2 if rz < -2.2 else (2.2 if rz > 2.2 else rz)
            persp = 1.0 / (1.0 - rz_c * PERSP_K)
            scol = int(cx + rx * persp * scale + 0.5)
            srow = int(cy - ry * persp * scale_y + 0.5)
            return (scol, srow, rz)

        def cam_to_world_vec(vx: float, vy: float, vz: float) -> tuple[float, float, float]:
            # Inverse of camera pitch (Rx) then camera yaw (Ry)
            y1 = vy * cpitch + vz * spitch
            z1 = -vy * spitch + vz * cpitch
            wx = vx * cyaw - z1 * syaw
            wz = vx * syaw + z1 * cyaw
            return (wx, y1, wz)

        # Camera origin in Saturn local space (exact inverse of project())
        owx, owy, owz = cam_to_world_vec(0.0, 0.0, CAM_DIST)
        osx, osy, osz = world_to_saturn(owx, owy, owz)

        # Emergence choreography & interactive ring shimmer wave
        planet_vis = smoothstep(t / 1.45)
        ring_prog = smoothstep((t - 0.55) / 1.85)
        ring_reveal_r = lerp(RING_C_IN, RING_A_OUT + 0.02, ring_prog)

        ring_wave_r = -1.0
        ring_wave_amp = 0.0
        if self.manual_showers:
            lt_latest = t - self.manual_showers[-1][0]
            if 0.0 <= lt_latest < 1.9:
                wp = lt_latest / 1.9
                ring_wave_r = lerp(RING_C_IN - 0.05, RING_A_OUT + 0.12, wp)
                ring_wave_amp = smoothstep(wp / 0.12) * (1.0 - smoothstep((wp - 0.70) / 0.30))

        # 1. Exact Analytical 3D Saturn Oblate Spheroid + Concentric Rings (C / B / Cassini / A)
        # Compute conservative screen-space bounding box of outer ring (radius RING_A_OUT)
        bound_r = RING_A_OUT * 1.18
        col_min = max(0, int(cx - bound_r * scale) - 2)
        col_max = min(width - 1, int(cx + bound_r * scale) + 2)
        row_min = max(0, int(cy - bound_r * scale_y) - 2)
        row_max = min(height - 1, int(cy + bound_r * scale_y) + 2)

        inv_ob = 1.0 / SATURN_OBLATE
        inv_ob2 = inv_ob * inv_ob
        r2_sat = SATURN_R * SATURN_R
        c_quad = osx * osx + osy * osy * inv_ob2 + osz * osz - r2_sat
        sx_sun, sy_sun, sz_sun = SUN_LOCAL
        p_ramp_max = len(PLANET_RAMP) - 1
        r_ramp_max = len(RING_RAMP) - 1
        spin_phase = t * 0.34

        # Precompute camera-space -> Saturn-local basis vectors for blazing-fast inner loop!
        ex_w = cam_to_world_vec(1.0, 0.0, 0.0)
        ey_w = cam_to_world_vec(0.0, 1.0, 0.0)
        ez_w = cam_to_world_vec(0.0, 0.0, -CAM_DIST)
        ex_s = world_to_saturn(*ex_w)
        ey_s = world_to_saturn(*ey_w)
        ez_s = world_to_saturn(*ez_w)

        inv_scale = 1.0 / scale
        inv_scale_y = 1.0 / scale_y

        for row in range(row_min, row_max + 1):
            sy = (cy - row) * inv_scale_y
            base_dx = ey_s[0] * sy + ez_s[0]
            base_dy = ey_s[1] * sy + ez_s[1]
            base_dz = ey_s[2] * sy + ez_s[2]
            row_start = row * width

            for col in range(col_min, col_max + 1):
                sx = (col - cx) * inv_scale
                dx = ex_s[0] * sx + base_dx
                dy = ex_s[1] * sx + base_dy
                dz = ex_s[2] * sx + base_dz

                best_z = -1e9
                best_ch = " "
                best_col: RGB = (0, 0, 0)

                # (A) Ray-Oblate Spheroid intersection for Saturn
                if planet_vis > 0.02:
                    a_q = dx * dx + dy * dy * inv_ob2 + dz * dz
                    b_q = 2.0 * (osx * dx + osy * dy * inv_ob2 + osz * dz)
                    disc = b_q * b_q - 4.0 * a_q * c_quad
                    if disc >= 0.0:
                        t_hit = (-b_q - math.sqrt(disc)) / (2.0 * a_q)
                        if t_hit > 0.0:
                            rz_p = CAM_DIST * (1.0 - t_hit)
                            best_z = rz_p
                            px = osx + dx * t_hit
                            py = osy + dy * t_hit
                            pz = osz + dz * t_hit

                            # Exact oblate spheroid outward normal
                            nx = px
                            ny = py * inv_ob2
                            nz = pz
                            nlen = math.sqrt(nx * nx + ny * ny + nz * nz) + 1e-6
                            nx /= nlen
                            ny /= nlen
                            nz /= nlen

                            # View-facing dot product for limb darkening & eclipse corona rim
                            vlen = math.sqrt(dx * dx + dy * dy + dz * dz) + 1e-6
                            ndotv = clamp(-(nx * dx + ny * dy + nz * dz) / vlen, 0.0, 1.0)
                            rim = (1.0 - ndotv) ** 2.35

                            # Solar diffuse + subtle terminator wrap
                            ndotl = nx * sx_sun + ny * sy_sun + nz * sz_sun
                            diff = clamp((ndotl + 0.14) / 1.14, 0.0, 1.0)

                            # Zonal atmospheric bands + faint swirling storm eddies
                            lat = clamp(py / (SATURN_R * SATURN_OBLATE), -1.0, 1.0)
                            lon = math.atan2(pz, px) - spin_phase
                            swirl = 0.035 * math.sin(lon * 2.0 + lat * 11.0) + 0.020 * math.cos(lon * 3.0 - lat * 17.0)
                            band_v = (
                                0.50
                                + 0.24 * math.sin((lat + swirl) * 19.0)
                                + 0.16 * math.cos((lat - swirl * 0.6) * 33.0)
                                + 0.10 * math.sin(lat * 7.0)
                            )
                            band_v = clamp(band_v, 0.0, 1.0)

                            # Ring shadow cast onto Saturn's clouds!
                            ring_sh = 1.0
                            if abs(sy_sun) > 1e-4:
                                t_rs = -py / sy_sun
                                if t_rs > 0.0:
                                    rsx = px + sx_sun * t_rs
                                    rsz = pz + sz_sun * t_rs
                                    r_hit = math.hypot(rsx, rsz)
                                    if r_hit <= ring_reveal_r:
                                        r_dens = ring_density_at(r_hit)
                                        if r_dens > 0.05:
                                            ring_sh = 1.0 - 0.52 * r_dens

                            base_lum = (0.09 + 0.82 * (diff ** 0.88) * ring_sh) * (0.78 + 0.28 * band_v)
                            base_lum *= (1.0 - theme.eclipse_darken * (1.0 - rim * 0.9))
                            rim_add = rim * theme.rim_strength * (0.45 + 0.55 * diff + theme.eclipse_darken * 0.8)
                            lum = clamp(base_lum + rim_add, 0.05, 0.99)

                            band_col = lerp_rgb(theme.planet_band_a, theme.planet_band_b, band_v)
                            if base_lum < 0.48:
                                col_p = lerp_rgb(theme.planet_dark, band_col, base_lum / 0.48)
                            else:
                                col_p = lerp_rgb(band_col, theme.planet_hi, clamp((base_lum - 0.48) / 0.52))
                            if rim_add > 0.04:
                                col_p = lerp_rgb(col_p, theme.rim_col, clamp(rim_add * 1.15, 0.0, 0.95))

                            best_ch = PLANET_RAMP[int(lum * p_ramp_max)]
                            best_col = scale_rgb(col_p, planet_vis)

                # (B) Ray-Plane intersection for Saturn's Concentric Rings (y_local = 0)
                if ring_prog > 0.02 and abs(dy) > 1e-5:
                    t_ring = -osy / dy
                    if t_ring > 0.0:
                        rz_r = CAM_DIST * (1.0 - t_ring)
                        if rz_r > best_z:
                            rx = osx + dx * t_ring
                            rz_l = osz + dz * t_ring
                            rad = math.hypot(rx, rz_l)
                            if RING_C_IN <= rad <= ring_reveal_r:
                                dens = ring_density_at(rad)
                                if dens > 0.04:
                                    # Check if Saturn casts its dramatic shadow onto this ring point!
                                    sh = point_in_saturn_shadow(rx, 0.0, rz_l)
                                    # Translucent C-ring lets stars peek through on alternate cells
                                    if rad < RING_B_IN and ((col + row) & 1) == 1 and sh < 0.5:
                                        dens *= 0.45

                                    ang = math.atan2(rz_l, rx)
                                    # Keplerian rotating ice-crystal shimmer
                                    ice = 0.88 + 0.12 * math.sin(ang * 9.0 - t * (1.8 / (rad ** 1.4)) + rad * 22.0)
                                    wave = 0.0
                                    if ring_wave_amp > 0.01:
                                        wave = ring_wave_amp * math.exp(-((rad - ring_wave_r) / 0.11) ** 2)

                                    sun_lit = lerp(1.0, 0.14, sh)
                                    lum_r = clamp(dens * ice * sun_lit + 0.55 * wave * sun_lit, 0.06, 0.99)

                                    if lum_r < 0.46:
                                        col_r = lerp_rgb(theme.ring_dark, theme.ring_mid, lum_r / 0.46)
                                    else:
                                        col_r = lerp_rgb(theme.ring_mid, theme.ring_hi, (lum_r - 0.46) / 0.54)
                                    if wave > 0.15:
                                        col_r = lerp_rgb(col_r, theme.ring_spark, clamp(wave * 0.85, 0.0, 0.95))

                                    best_z = rz_r
                                    best_ch = RING_RAMP[int(lum_r * r_ramp_max)]
                                    best_col = col_r

                if best_ch != " ":
                    idx = row_start + col
                    zbuf[idx] = best_z
                    chars[idx] = best_ch
                    colors[idx] = best_col

        # 2. Sparkling Ice-Crystal Dust Rotating Along Saturn's Rings
        for spx, spy, spz, spch, spcol in self.ring_sparkles.active_sparkles(t, ring_reveal_r, ring_wave_r, theme):
            scol, srow, rz = project(spx, spy, spz)
            if 0 <= scol < width and 0 <= srow < height:
                idx = srow * width + scol
                if rz + 0.04 > zbuf[idx]:
                    zbuf[idx] = rz + 0.04
                    chars[idx] = spch
                    colors[idx] = spcol

        # 3. Orbiting Moons (Titan, Enceladus, Rhea) with True Depth & Planetary Eclipses
        for mwx, mwy, mwz, size_type, lit, mcol, trail in self.moons.active_moons(t, theme):
            for twx, twy, twz, tr_a in trail:
                if tr_a > 0.12:
                    tc, tr, trz = project(twx, twy, twz)
                    if 0 <= tc < width and 0 <= tr < height:
                        idx = tr * width + tc
                        if trz > zbuf[idx]:
                            zbuf[idx] = trz
                            chars[idx] = "·" if tr_a > 0.42 else "."
                            colors[idx] = scale_rgb(theme.moon_enceladus, tr_a * 0.55)

            mc, mr, mrz = project(mwx, mwy, mwz)
            if size_type == 2:
                # Titan: soft golden 3-char orb
                rim_c = scale_rgb(mcol, 0.65)
                cells = [(-1, "(", rim_c), (0, "O" if lit > 0.5 else "o", mcol), (1, ")", rim_c)]
            elif size_type == 1:
                # Enceladus: crisp bright icy moon
                cells = [(0, "*" if lit > 0.65 else "o", mcol)]
            else:
                # Rhea: tiny distant silver moon
                cells = [(0, "o" if lit > 0.45 else "·", mcol)]

            for dc, mch, mrgb in cells:
                ci = mc + dc
                if 0 <= ci < width and 0 <= mr < height:
                    idx = mr * width + ci
                    if mrz + 0.02 > zbuf[idx]:
                        zbuf[idx] = mrz + 0.02
                        chars[idx] = mch
                        colors[idx] = mrgb

        # 4. Deep-Space Parallax Starfield, Galactic Dust, Comets & Meteor Showers
        active_meteors = self.cosmos.draw(t, width, height, cam_yaw, theme, self.manual_showers, chars, colors, zbuf)

        letter_count = sum(1 for c in chars if c != " ")

        # 5. Minimalist Poetic Caption
        msg, msg_vis, reveal = self._active_caption(t)
        if msg_vis > 0.03 and msg:
            msg_row = max(1, height - 3)
            start_col = max(0, (width - len(msg)) // 2)
            caption_col = scale_rgb(lerp_rgb((236, 234, 244), theme.ring_hi, 0.35), msg_vis)
            pad_l = max(0, start_col - 2)
            pad_r = min(width, start_col + len(msg) + 2)
            for col_i in range(pad_l, pad_r):
                idx = msg_row * width + col_i
                chars[idx] = " "
            for i, ch in enumerate(msg[:reveal]):
                col_i = start_col + i
                if 0 <= col_i < width and ch != " ":
                    idx = msg_row * width + col_i
                    chars[idx] = ch
                    colors[idx] = caption_col

        # 6. Subtle Corner HUD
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
            hud_dim = scale_rgb((138, 136, 154), ha)
            hud_hint = scale_rgb((102, 100, 118), ha)
            hud_accent = scale_rgb(theme.hud_accent, ha)

            timer_str = f"t {t:5.2f}s"
            write_text(0, width - len(timer_str) - 3, " " + timer_str + " ", hud_dim)

            if self._status_text and t < self._status_until:
                st_fade = smoothstep((self._status_until - t) / 0.55)
                write_text(0, 2, self._status_text, scale_rgb(hud_accent, st_fade))

            if height >= 12:
                stat1 = f"moons 3  |  meteors {active_meteors}"
                stat2 = f"letters {letter_count:,}  |  theme {self.theme_name}"
                write_text(height - 2, 2, stat1, hud_accent if active_meteors > 1 else hud_dim)
                write_text(height - 1, 2, stat2, hud_dim)

                hint = "[space] meteors  [c] theme  [a/d] orbit  [h] hud  [r] replay  [q] quit"
                if width - len(hint) - 2 > len(stat2) + 4:
                    write_text(height - 1, width - len(hint) - 2, hint, hud_hint)
                else:
                    short_hint = "[space] [c] [a/d] [h] [r] [q]"
                    if width - len(short_hint) - 2 > len(stat2) + 3:
                        write_text(height - 1, width - len(short_hint) - 2, short_hint, hud_hint)

        # 7. ANSI TrueColor Serialization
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
    parser = argparse.ArgumentParser(description="Interactive 3D Saturn & Cosmos ASCII terminal animation.")
    parser.add_argument(
        "--msg",
        default=DEFAULT_MESSAGE,
        help='Custom message below Saturn; separate multiple phrases with "|" (default: "S A T U R N   C O S M O S")',
    )
    parser.add_argument(
        "--theme",
        choices=THEME_ORDER,
        default=DEFAULT_THEME,
        help=f"Initial cosmic color theme (default: {DEFAULT_THEME})",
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
    scene = SaturnCosmosScene(
        message=args.msg,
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
                            scene.trigger_meteor_shower(t)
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
