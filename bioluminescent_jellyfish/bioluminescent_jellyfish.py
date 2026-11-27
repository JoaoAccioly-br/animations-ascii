#!/usr/bin/env python3
"""
Bioluminescent Jellyfish — Interactive 3D Terminal ASCII Animation (Pure Python, zero dependencies)
Works on Linux, macOS, and Windows (PowerShell / CMD / Windows Terminal).

Usage:
    python3 bioluminescent_jellyfish.py
    python3 bioluminescent_jellyfish.py --theme violet
    python3 bioluminescent_jellyfish.py --msg "D E E P   A B Y S S|L I V I N G   L I G H T"
    python3 bioluminescent_jellyfish.py --no-hud

Interactive Controls:
    Space       Trigger a strong bioluminescence pulse, swim surge & spark cloud
    c           Cycle color theme (smooth atmospheric crossfade)
    Left / Right (or a / d)  Rotate jellyfish in 3D
    o / 0       Recenter camera / toggle auto-orbit
    h           Toggle HUD (clean mode)
    r           Replay ascent & bioluminescent awakening animation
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
DEFAULT_MESSAGE = "D E E P   A B Y S S"
DEFAULT_FPS = 60
DEFAULT_THEME = "abyss"

# Expressive translucent ASCII ramps
BELL_RAMP = " .·,:;~=+*oO0#%@"
RIB_RAMP = ".:;=+*x#MW@"
ARM_RAMP = ".,:;~=+*cvo#M@"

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
# 5 Bioluminescent Ocean Color Themes (Smooth Full-Scene Crossfade)
# ---------------------------------------------------------------------------
THEME_ORDER = ["abyss", "violet", "emerald", "coral", "ghost"]


class JellyTheme:
    __slots__ = (
        "bell_deep",
        "bell_mid",
        "bell_rim",
        "pulse_peak",
        "core_glow",
        "arm_deep",
        "arm_mid",
        "arm_hi",
        "tent_base",
        "tent_glow",
        "ray_col",
        "plankton_a",
        "plankton_b",
        "bubble_col",
        "hud_accent",
    )

    def __init__(
        self,
        bell_deep: RGB,
        bell_mid: RGB,
        bell_rim: RGB,
        pulse_peak: RGB,
        core_glow: RGB,
        arm_deep: RGB,
        arm_mid: RGB,
        arm_hi: RGB,
        tent_base: RGB,
        tent_glow: RGB,
        ray_col: RGB,
        plankton_a: RGB,
        plankton_b: RGB,
        bubble_col: RGB,
        hud_accent: RGB,
    ) -> None:
        self.bell_deep = bell_deep
        self.bell_mid = bell_mid
        self.bell_rim = bell_rim
        self.pulse_peak = pulse_peak
        self.core_glow = core_glow
        self.arm_deep = arm_deep
        self.arm_mid = arm_mid
        self.arm_hi = arm_hi
        self.tent_base = tent_base
        self.tent_glow = tent_glow
        self.ray_col = ray_col
        self.plankton_a = plankton_a
        self.plankton_b = plankton_b
        self.bubble_col = bubble_col
        self.hud_accent = hud_accent


THEMES: dict[str, JellyTheme] = {
    "abyss": JellyTheme(
        bell_deep=(12, 46, 118),
        bell_mid=(28, 152, 236),
        bell_rim=(98, 242, 255),
        pulse_peak=(224, 254, 255),
        core_glow=(122, 212, 255),
        arm_deep=(22, 76, 168),
        arm_mid=(64, 196, 252),
        arm_hi=(196, 250, 255),
        tent_base=(24, 96, 186),
        tent_glow=(106, 246, 255),
        ray_col=(24, 72, 128),
        plankton_a=(66, 224, 255),
        plankton_b=(132, 178, 255),
        bubble_col=(156, 224, 250),
        hud_accent=(84, 234, 255),
    ),
    "violet": JellyTheme(
        bell_deep=(56, 16, 114),
        bell_mid=(166, 56, 238),
        bell_rim=(248, 126, 255),
        pulse_peak=(255, 226, 255),
        core_glow=(255, 134, 222),
        arm_deep=(84, 22, 146),
        arm_mid=(218, 84, 246),
        arm_hi=(255, 206, 255),
        tent_base=(102, 34, 174),
        tent_glow=(255, 124, 240),
        ray_col=(62, 28, 110),
        plankton_a=(236, 118, 255),
        plankton_b=(154, 138, 255),
        bubble_col=(224, 182, 255),
        hud_accent=(234, 118, 255),
    ),
    "emerald": JellyTheme(
        bell_deep=(8, 66, 78),
        bell_mid=(22, 186, 162),
        bell_rim=(98, 255, 206),
        pulse_peak=(226, 255, 244),
        core_glow=(126, 255, 214),
        arm_deep=(16, 98, 108),
        arm_mid=(48, 222, 182),
        arm_hi=(196, 255, 232),
        tent_base=(18, 122, 128),
        tent_glow=(96, 255, 198),
        ray_col=(18, 84, 88),
        plankton_a=(74, 255, 198),
        plankton_b=(116, 234, 255),
        bubble_col=(168, 248, 230),
        hud_accent=(76, 248, 194),
    ),
    "coral": JellyTheme(
        bell_deep=(98, 22, 52),
        bell_mid=(238, 86, 72),
        bell_rim=(255, 178, 102),
        pulse_peak=(255, 244, 208),
        core_glow=(255, 146, 168),
        arm_deep=(128, 28, 68),
        arm_mid=(252, 114, 126),
        arm_hi=(255, 222, 192),
        tent_base=(158, 42, 74),
        tent_glow=(255, 166, 114),
        ray_col=(92, 34, 58),
        plankton_a=(255, 154, 96),
        plankton_b=(255, 114, 168),
        bubble_col=(255, 206, 188),
        hud_accent=(255, 142, 102),
    ),
    "ghost": JellyTheme(
        bell_deep=(48, 68, 96),
        bell_mid=(146, 188, 224),
        bell_rim=(234, 246, 255),
        pulse_peak=(255, 255, 255),
        core_glow=(198, 232, 255),
        arm_deep=(68, 92, 124),
        arm_mid=(176, 212, 240),
        arm_hi=(246, 252, 255),
        tent_base=(84, 116, 150),
        tent_glow=(216, 240, 255),
        ray_col=(44, 68, 96),
        plankton_a=(218, 242, 255),
        plankton_b=(164, 206, 244),
        bubble_col=(224, 242, 255),
        hud_accent=(210, 234, 252),
    ),
}


def lerp_theme(a: JellyTheme, b: JellyTheme, t: float) -> JellyTheme:
    if t >= 0.999:
        return b
    if t <= 0.001:
        return a
    return JellyTheme(
        bell_deep=lerp_rgb(a.bell_deep, b.bell_deep, t),
        bell_mid=lerp_rgb(a.bell_mid, b.bell_mid, t),
        bell_rim=lerp_rgb(a.bell_rim, b.bell_rim, t),
        pulse_peak=lerp_rgb(a.pulse_peak, b.pulse_peak, t),
        core_glow=lerp_rgb(a.core_glow, b.core_glow, t),
        arm_deep=lerp_rgb(a.arm_deep, b.arm_deep, t),
        arm_mid=lerp_rgb(a.arm_mid, b.arm_mid, t),
        arm_hi=lerp_rgb(a.arm_hi, b.arm_hi, t),
        tent_base=lerp_rgb(a.tent_base, b.tent_base, t),
        tent_glow=lerp_rgb(a.tent_glow, b.tent_glow, t),
        ray_col=lerp_rgb(a.ray_col, b.ray_col, t),
        plankton_a=lerp_rgb(a.plankton_a, b.plankton_a, t),
        plankton_b=lerp_rgb(a.plankton_b, b.plankton_b, t),
        bubble_col=lerp_rgb(a.bubble_col, b.bubble_col, t),
        hud_accent=lerp_rgb(a.hud_accent, b.hud_accent, t),
    )


# Soft overhead oceanic key light
_LX, _LY, _LZ = -0.22, 0.86, 0.46
_LLEN = math.sqrt(_LX * _LX + _LY * _LY + _LZ * _LZ)
LIGHT = (_LX / _LLEN, _LY / _LLEN, _LZ / _LLEN)


# ---------------------------------------------------------------------------
# Organic Swimming Kinematics & Bioluminescent Pulse Engine
# ---------------------------------------------------------------------------
SWIM_PERIOD = 3.25
MANUAL_PULSE_DUR = 2.80


def swim_state(
    t: float,
    manual_pulses: list[float] | None = None,
) -> tuple[float, float, float, float, float, float, float, float]:
    """
    Compute organic jellyfish propulsion and bioluminescence waves:
      - contract [0..1.3]: bell radial contraction strength
      - surge_y: vertical propulsion & buoyant float offset
      - drift_x, drift_z: gentle oceanic meandering
      - tilt_z, tilt_x: subtle organic swimming tilt
      - wave_pos: position of travelling light wave along [0=apex .. 1=bell rim .. 2.6=tentacle tips]
      - pulse_boost: extra bioluminescent flare from manual Spacebar pulses
    """
    u = (t % SWIM_PERIOD) / SWIM_PERIOD

    # Asymmetric jellyfish stroke: crisp contraction (0..0.34), silky glide/expand (0.34..1.0)
    if u < 0.34:
        p = u / 0.34
        contract = math.sin(math.pi * (p ** 0.78))
    else:
        p = (u - 0.34) / 0.66
        # Gentle elastic rebound expansion below resting state
        contract = -0.18 * math.sin(math.pi * p)

    # Vertical surge peaks just after contraction, then glides gracefully downward
    surge_phase = (u - 0.14) % 1.0
    if surge_phase < 0.42:
        surge_y = 0.11 * math.sin((surge_phase / 0.42) * math.pi * 0.5)
    else:
        surge_y = 0.11 * math.cos(((surge_phase - 0.42) / 0.58) * math.pi * 0.5) - 0.04 * ((surge_phase - 0.42) / 0.58)

    # Smooth ascent entrance from the dark ocean depths on start
    entrance = -0.58 * (1.0 - smoothstep(t / 2.2))

    # Travelling bioluminescence wave synced to each stroke (0 -> 2.75)
    wave_pos = u * 2.75

    pulse_boost = 0.0
    manual_wave = -5.0
    if manual_pulses:
        for pt in manual_pulses:
            lt = t - pt
            if 0.0 <= lt < MANUAL_PULSE_DUR:
                mp = lt / MANUAL_PULSE_DUR
                if lt < 0.48:
                    contract = max(contract, 1.22 * math.sin(math.pi * (lt / 0.48)))
                surge_y += 0.16 * smoothstep(lt / 0.28) * (1.0 - smoothstep((lt - 0.55) / (MANUAL_PULSE_DUR - 0.55)))
                boost = smoothstep(lt / 0.14) * (1.0 - smoothstep((lt - 0.35) / (MANUAL_PULSE_DUR - 0.35)))
                if boost > pulse_boost:
                    pulse_boost = boost
                    manual_wave = mp * 2.85

    if pulse_boost > 0.25:
        wave_pos = manual_wave

    drift_x = 0.14 * math.sin(t * 0.44) + 0.05 * math.sin(t * 0.91 + 1.2)
    drift_z = 0.09 * math.cos(t * 0.38 + 0.5)
    tilt_z = -0.12 * math.cos(t * 0.44) - 0.04 * math.cos(t * 0.91 + 1.2)
    tilt_x = 0.06 * math.sin(t * 0.38 + 0.5) + 0.05 * max(0.0, contract)

    return (contract, 0.34 + surge_y + entrance, drift_x, drift_z, tilt_z, tilt_x, wave_pos, pulse_boost)


def bio_wave_intensity(coord: float, wave_pos: float, pulse_boost: float) -> float:
    """Gaussian glowing light band travelling from apex (0) -> rim (1) -> tentacle tips (2.5)."""
    d = coord - wave_pos
    main_band = math.exp(-(d * d) / 0.075)
    # Periodic wrap-around tail so wave seamlessly begins at apex
    d_wrap = coord - (wave_pos - 2.75)
    wrap_band = math.exp(-(d_wrap * d_wrap) / 0.075)
    base_wave = max(main_band, wrap_band)
    return base_wave * (0.68 + 0.72 * pulse_boost)


# ---------------------------------------------------------------------------
# Precomputed Parametric Sampling Grids for Bell, Gonads, Oral Arms & Tentacles
# ---------------------------------------------------------------------------
def build_bell_grid() -> list[tuple[float, float, float, float, float]]:
    """
    Precompute (v, theta, cos_t, sin_t, rib_strength) on the translucent umbrella.
    Uses adaptive azimuthal spacing so points cover the dome evenly without bunching at apex.
    """
    pts: list[tuple[float, float, float, float, float]] = []
    v_steps = 28
    for iv in range(v_steps):
        v = (iv + 0.25) / v_steps  # 0=apex, 1=ruffled margin
        # Fewer azimuthal points near apex, fuller around the wide rim
        ring_n = max(12, int(round(12 + 52 * (math.sin(v * math.pi * 0.58) ** 0.8))))
        for it in range(ring_n):
            theta = (it / ring_n) * TAU + (iv % 2) * (TAU / (ring_n * 2.0))
            ct, st = math.cos(theta), math.sin(theta)
            # 8 luminous radial canals running from apex to scalloped margin
            rib = max(0.0, math.cos(8.0 * theta)) ** 5.0
            pts.append((v, theta, ct, st, rib))
    return pts


def build_inner_core() -> list[tuple[float, float, float, float]]:
    """
    4-leaf clover glowing inner gonads & central manubrium visible through
    the translucent center of the jellyfish bell.
    Returns (lx, ly, lz, glow_w).
    """
    pts: list[tuple[float, float, float, float]] = []
    # 4 clover lobes nestled inside the dome
    for lobe in range(4):
        base_ang = lobe * (TAU / 4.0) + math.pi * 0.25
        for i in range(28):
            u = (i / 28.0) * TAU
            r = 0.14 + 0.09 * math.cos(u)
            ang = base_ang + 0.42 * math.sin(u)
            lx = math.cos(ang) * r
            lz = math.sin(ang) * r
            ly = 0.22 + 0.10 * math.cos(u * 2.0) + 0.04 * math.sin(u)
            pts.append((lx, ly, lz, 0.72 + 0.28 * (0.5 + 0.5 * math.cos(u))))

    # Subtle glowing central core column (manubrium)
    for iy in range(10):
        s = iy / 9.0
        for k in range(6):
            ang = k * (TAU / 6.0) + s * 1.2
            rad = lerp(0.08, 0.04, s)
            pts.append((math.cos(ang) * rad, lerp(0.26, -0.06, s), math.sin(ang) * rad, 0.65 + 0.30 * (1.0 - s)))

    return pts


def build_oral_arm_specs() -> list[tuple[float, float, float, float]]:
    """4 silky ruffled oral arms descending from the center beneath the bell."""
    return [
        # (base_angle, length, phase, width_scale)
        (0.25, 1.08, 0.0, 1.00),
        (1.82, 1.18, 1.6, 0.96),
        (3.39, 1.04, 3.1, 1.02),
        (4.96, 1.14, 4.7, 0.94),
    ]


def build_tentacle_specs(rng: random.Random) -> list[tuple[float, float, float, float, float]]:
    """16 delicate trailing tentacles evenly spaced around the scalloped bell rim."""
    specs = []
    count = 16
    for i in range(count):
        ang = (i / count) * TAU + rng.uniform(-0.08, 0.08)
        length = rng.uniform(1.12, 1.66)
        phase = rng.uniform(0.0, TAU)
        freq = rng.uniform(1.65, 2.25)
        amp = rng.uniform(0.16, 0.28)
        specs.append((ang, length, phase, freq, amp))
    return specs


# ---------------------------------------------------------------------------
# Deep-Ocean Environment: God Rays, Spiraling 3D Plankton, Bubbles & Sparks
# ---------------------------------------------------------------------------
def draw_god_rays(
    t: float,
    w: int,
    h: int,
    theme: JellyTheme,
    chars: list[str],
    colors: list[RGB],
    zbuf: list[float],
) -> None:
    """Subtle volumetric light shafts descending diagonally from the ocean surface."""
    fade = smoothstep(t / 1.8)
    if fade <= 0.02:
        return

    # (top_nx, slant, width_norm, speed, phase)
    rays = [
        (0.18, 0.16, 0.065, 0.42, 0.3),
        (0.42, 0.14, 0.080, 0.35, 1.8),
        (0.68, 0.15, 0.070, 0.48, 3.5),
        (0.86, 0.13, 0.055, 0.38, 5.1),
    ]
    max_row = int(h * 0.78)
    for r in range(max_row):
        y_norm = r / max(1, h)
        vert_fade = (1.0 - y_norm / 0.78) ** 1.65
        if vert_fade < 0.06:
            continue
        row_start = r * w
        for top_nx, slant, half_w, spd, ph in rays:
            sway = 0.03 * math.sin(t * spd + ph)
            center_x = (top_nx + sway + slant * y_norm) * w
            span = max(2.0, (half_w * (1.0 + 0.85 * y_norm)) * w)
            c0 = max(0, int(center_x - span))
            c1 = min(w - 1, int(center_x + span))
            pulse = 0.62 + 0.38 * math.sin(t * (spd * 1.6) + ph + y_norm * 2.2)

            for c in range(c0, c1 + 1):
                # Smooth hash stippling keeps underwater light shafts silky & unbanded
                h_val = ((c * 73856093) ^ (r * 19349663)) & 31
                if h_val > 5:
                    continue
                idx = row_start + c
                if zbuf[idx] > -9.4:
                    continue
                dist_n = abs(c - center_x) / span
                if dist_n >= 1.0:
                    continue
                strength = ((1.0 - dist_n * dist_n) ** 1.4) * vert_fade * pulse * fade
                if strength < 0.12:
                    continue
                chars[idx] = ":" if strength > 0.56 else ("·" if strength > 0.30 else ".")
                colors[idx] = scale_rgb(theme.ray_col, strength * 0.95)
                zbuf[idx] = -9.6


class PlanktonField:
    """Bioluminescent deep-sea plankton spiraling around the jellyfish in 3D."""

    def __init__(self, rng: random.Random) -> None:
        self.motes = []
        for i in range(36):
            angle0 = rng.uniform(0.0, TAU)
            ang_speed = rng.uniform(0.12, 0.34) * rng.choice((-1.0, 1.0))
            radius = rng.uniform(0.52, 1.68)
            y0 = rng.uniform(-1.15, 1.25)
            y_speed = rng.uniform(0.04, 0.12)
            p_phase = rng.uniform(0.0, TAU)
            p_speed = rng.uniform(1.4, 3.2)
            w_phase = rng.uniform(0.0, TAU)
            alt_tint = (i % 3 == 0)
            self.motes.append((angle0, ang_speed, radius, y0, y_speed, p_phase, p_speed, w_phase, alt_tint))

    def active_motes(
        self,
        t: float,
        pulse_boost: float,
        theme: JellyTheme,
    ) -> list[tuple[float, float, float, str, RGB]]:
        fade_in = smoothstep(t / 1.6)
        out: list[tuple[float, float, float, str, RGB]] = []
        y_min, y_max = -1.20, 1.28
        y_span = y_max - y_min

        for angle0, ang_speed, radius, y0, y_speed, p_phase, p_speed, w_phase, alt in self.motes:
            y = y_min + ((y0 - y_min + t * y_speed) % y_span)
            y_norm = (y - y_min) / y_span
            edge_fade = smoothstep(y_norm / 0.12) * smoothstep((1.0 - y_norm) / 0.14)

            ang = angle0 + t * ang_speed
            rad = radius + 0.12 * math.sin(t * 0.75 + w_phase)
            wx = math.cos(ang) * rad
            wz = math.sin(ang) * (rad * 0.62)
            wy = y + 0.04 * math.sin(t * 1.2 + w_phase)

            twinkle = 0.20 + 0.80 * ((0.5 + 0.5 * math.sin(t * p_speed + p_phase)) ** 1.8)
            glow = clamp(twinkle * (1.0 + 0.45 * pulse_boost) * fade_in * edge_fade, 0.0, 1.15)
            if glow < 0.14:
                continue

            if glow > 0.82:
                ch = "*"
            elif glow > 0.56:
                ch = "+"
            elif glow > 0.34:
                ch = "·"
            else:
                ch = "."
            base = theme.plankton_b if alt else theme.plankton_a
            out.append((wx, wy, wz, ch, scale_rgb(base, min(1.0, glow))))
        return out


class RisingBubbles:
    """Delicate translucent ocean bubbles rising lazily with sinusoidal wobble."""

    def __init__(self, rng: random.Random) -> None:
        self.bubbles = []
        for _ in range(14):
            self.bubbles.append((
                rng.uniform(-1.55, 1.55),
                rng.uniform(-1.25, 1.20),
                rng.uniform(-0.75, 0.65),
                rng.uniform(0.14, 0.26),
                rng.uniform(0.0, TAU),
                rng.uniform(1.4, 2.6),
                rng.choice(("o", "°", "·", ".")),
            ))

    def active_bubbles(self, t: float, theme: JellyTheme) -> list[tuple[float, float, float, str, RGB]]:
        fade_in = smoothstep((t - 0.6) / 1.5)
        if fade_in <= 0.02:
            return []
        y_min, y_max = -1.25, 1.28
        y_span = y_max - y_min
        out: list[tuple[float, float, float, str, RGB]] = []
        for bx, y0, bz, spd, ph, freq, ch in self.bubbles:
            y = y_min + ((y0 - y_min + t * spd) % y_span)
            yn = (y - y_min) / y_span
            fade = smoothstep(yn / 0.12) * smoothstep((1.0 - yn) / 0.14) * fade_in
            if fade <= 0.08:
                continue
            wx = bx + 0.06 * math.sin(t * freq + ph)
            wz = bz + 0.04 * math.cos(t * freq * 0.8 + ph)
            out.append((wx, y, wz, ch, scale_rgb(theme.bubble_col, fade * 0.68)))
        return out


class PulseSparkCloud:
    """Expanding 3D cloud of bioluminescent sparks launched on Spacebar / click."""

    def __init__(self, rng: random.Random) -> None:
        self.seeds = []
        for _ in range(28):
            theta = rng.uniform(0.0, TAU)
            phi = rng.uniform(-0.7, 1.1)
            speed = rng.uniform(0.32, 0.88)
            swirl = rng.uniform(0.8, 2.2) * rng.choice((-1.0, 1.0))
            phase = rng.uniform(0.0, TAU)
            self.seeds.append((theta, phi, speed, swirl, phase))

    def active_sparks(
        self,
        t: float,
        origin: tuple[float, float, float],
        manual_pulses: list[float],
        theme: JellyTheme,
    ) -> list[tuple[float, float, float, str, RGB]]:
        if not manual_pulses:
            return []
        ox, oy, oz = origin
        out: list[tuple[float, float, float, str, RGB]] = []
        life = 2.65
        for p_idx, pt in enumerate(manual_pulses):
            age = t - pt
            if age < 0.0 or age >= life:
                continue
            p = age / life
            fade = smoothstep(age / 0.15) * (1.0 - smoothstep((p - 0.35) / 0.65))
            if fade <= 0.05:
                continue
            for k, (theta, phi, spd, swirl, ph) in enumerate(self.seeds):
                ang = theta + p_idx * 1.1 + swirl * age * 0.55
                dist = 0.28 + spd * (age ** 0.72)
                wx = ox + math.cos(ang) * math.cos(phi) * dist
                wy = oy + math.sin(phi) * dist * 0.65 + 0.10 * age - 0.06 * (age * age)
                wz = oz + math.sin(ang) * math.cos(phi) * dist * 0.72
                twinkle = 0.55 + 0.45 * math.sin(t * 9.0 + ph + k)
                bright = fade * twinkle
                if bright < 0.12:
                    continue
                ch = "*" if bright > 0.72 else ("+" if bright > 0.44 else ("·" if bright > 0.24 else "."))
                col = lerp_rgb(theme.plankton_a, theme.pulse_peak, 0.55 * (1.0 - p))
                out.append((wx, wy, wz, ch, scale_rgb(col, min(1.0, bright * 1.15))))
        return out



# ---------------------------------------------------------------------------
# Background Marine Life: Bioluminescent Fish Schools, Distant Manta & Kelp
# ---------------------------------------------------------------------------
class DeepSeaFish:
    """Graceful schools of small deep-sea fish gliding in 3D behind the jellyfish."""

    def __init__(self, rng: random.Random) -> None:
        # (y_center, z_depth, direction, speed, period_x, count, is_lantern, start_x)
        school_defs = [
            ( 0.56, -0.96,  1.0, 0.28, 4.6, 5, False, -1.2),
            (-0.28, -1.22, -1.0, 0.22, 5.0, 6, False,  1.4),
            (-0.72, -0.84,  1.0, 0.32, 4.8, 4, True,  -0.2),
        ]
        self.schools = []
        for sy, sz, sdir, spd, span_x, count, is_lantern, x0 in school_defs:
            members = []
            for i in range(count):
                # Natural diamond / staggered school formation
                dx = -sdir * (i * 0.22 + rng.uniform(-0.04, 0.04))
                dy = (0.09 if (i % 2 == 0) else -0.09) * ((i + 1) // 2) + rng.uniform(-0.03, 0.03)
                dz = rng.uniform(-0.10, 0.10)
                ph = rng.uniform(0.0, TAU)
                members.append((dx, dy, dz, ph))
            self.schools.append((sy, sz, sdir, spd, span_x, is_lantern, x0, members))

    def active_fish(
        self,
        t: float,
        pulse_boost: float,
        theme: JellyTheme,
    ) -> list[tuple[float, float, float, float, bool, float, RGB, RGB]]:
        """Return [(wx, wy, wz, direction, is_lantern, tail_phase, body_col, eye_col), ...]."""
        fade_in = smoothstep((t - 0.8) / 1.8)
        if fade_in <= 0.03:
            return []

        out = []
        for sy, sz, sdir, spd, span_x, is_lantern, x0, members in self.schools:
            half_span = span_x * 0.5
            # Depth atmospheric dimming so fish stay gently in the background
            depth_dim = clamp(0.44 + (sz + 1.35) * 0.52, 0.32, 0.72)
            base_body = lerp_rgb(theme.ray_col, theme.plankton_b, 0.48)
            base_eye = lerp_rgb(theme.plankton_a, theme.pulse_peak, 0.35 * pulse_boost)

            for dx, dy, dz, ph in members:
                travel = (x0 + dx + sdir * t * spd + half_span) % span_x - half_span
                edge = smoothstep((half_span - abs(travel)) / 0.55)
                vis = fade_in * edge * depth_dim * (1.0 + 0.25 * pulse_boost)
                if vis <= 0.06:
                    continue
                wy = sy + dy + 0.045 * math.sin(t * 1.45 + ph) + 0.03 * math.sin(t * 0.55 + sy)
                wz = sz + dz + 0.04 * math.cos(t * 1.1 + ph)
                tail_ph = t * (5.2 + 2.8 * pulse_boost) + ph
                out.append((
                    travel,
                    wy,
                    wz,
                    sdir,
                    is_lantern,
                    tail_ph,
                    scale_rgb(base_body, min(1.0, vis)),
                    scale_rgb(base_eye, min(1.0, vis * (1.35 if is_lantern else 1.10))),
                ))
        return out


class DistantManta:
    """A serene deep-sea manta ray silhouette gliding periodically far in the background."""

    def __init__(self) -> None:
        self.t_start = 4.2
        self.period = 15.5
        self.dur = 7.6

    def state(
        self,
        t: float,
        theme: JellyTheme,
    ) -> tuple[float, float, float, float, float, RGB, RGB] | None:
        if t < self.t_start:
            return None
        elapsed = t - self.t_start
        cycle = int(elapsed // self.period)
        local_t = elapsed - cycle * self.period
        if local_t >= self.dur:
            return None

        p = local_t / self.dur
        env = smoothstep(p / 0.14) * (1.0 - smoothstep((p - 0.84) / 0.16))
        if env <= 0.04:
            return None

        direction = 1.0 if (cycle % 2 == 0) else -1.0
        wx = lerp(-1.85, 1.85, p) * direction
        wy = (0.48 if cycle % 2 == 0 else -0.18) + 0.16 * math.sin(p * math.pi) + 0.04 * math.sin(t * 1.8)
        wz = -1.42
        flap = math.sin(t * 2.15 + cycle * 1.3)

        body_col = scale_rgb(lerp_rgb(theme.ray_col, theme.bell_mid, 0.34), env * 0.68)
        edge_col = scale_rgb(lerp_rgb(theme.bell_mid, theme.plankton_a, 0.42), env * 0.78)
        return (wx, wy, wz, direction, flap, body_col, edge_col)

    @staticmethod
    def sprite_cells(
        direction: float,
        flap: float,
        body_col: RGB,
        edge_col: RGB,
    ) -> list[tuple[int, int, str, RGB]]:
        # Sleek gliding manta ray silhouette with slow graceful wingbeats
        if direction > 0:
            if flap > 0.30:
                return [
                    (-3, -1, ".", edge_col), (-2, -1, "/", edge_col), (-1, -1, "_", body_col),
                    (-6,  0, "~", body_col), (-5,  0, "-", body_col), (-4,  0, "-", body_col),
                    (-3,  0, "<", body_col), (-2,  0, "=", body_col), (-1,  0, "=", body_col),
                    ( 0,  0, "=", body_col), ( 1,  0, ">", edge_col),
                    (-2,  1, "\\", edge_col), (-1,  1, "`", body_col),
                ]
            elif flap < -0.30:
                return [
                    (-2, -1, "/", edge_col), (-1, -1, ".", body_col),
                    (-6,  0, "-", body_col), (-5,  0, "~", body_col), (-4,  0, "-", body_col),
                    (-3,  0, "<", body_col), (-2,  0, "=", body_col), (-1,  0, "=", body_col),
                    ( 0,  0, "=", body_col), ( 1,  0, ">", edge_col),
                    (-3,  1, "`", edge_col), (-2,  1, "\\", edge_col), (-1,  1, "-", body_col),
                ]
            else:
                return [
                    (-2, -1, ".", edge_col), (-1, -1, "-", body_col),
                    (-6,  0, "~", body_col), (-5,  0, "-", body_col), (-4,  0, "-", body_col),
                    (-3,  0, "<", body_col), (-2,  0, "=", body_col), (-1,  0, "=", body_col),
                    ( 0,  0, "=", body_col), ( 1,  0, ">", edge_col),
                    (-2,  1, "`", edge_col), (-1,  1, "-", body_col),
                ]
        else:
            if flap > 0.30:
                return [
                    ( 1, -1, "_", body_col), ( 2, -1, "\\", edge_col), ( 3, -1, ".", edge_col),
                    (-1,  0, "<", edge_col), ( 0,  0, "=", body_col), ( 1,  0, "=", body_col),
                    ( 2,  0, "=", body_col), ( 3,  0, ">", body_col),
                    ( 4,  0, "-", body_col), ( 5,  0, "-", body_col), ( 6,  0, "~", body_col),
                    ( 1,  1, "`", body_col), ( 2,  1, "/", edge_col),
                ]
            elif flap < -0.30:
                return [
                    ( 1, -1, ".", body_col), ( 2, -1, "\\", edge_col),
                    (-1,  0, "<", edge_col), ( 0,  0, "=", body_col), ( 1,  0, "=", body_col),
                    ( 2,  0, "=", body_col), ( 3,  0, ">", body_col),
                    ( 4,  0, "-", body_col), ( 5,  0, "~", body_col), ( 6,  0, "-", body_col),
                    ( 1,  1, "-", body_col), ( 2,  1, "/", edge_col), ( 3,  1, "`", edge_col),
                ]
            else:
                return [
                    ( 1, -1, "-", body_col), ( 2, -1, ".", edge_col),
                    (-1,  0, "<", edge_col), ( 0,  0, "=", body_col), ( 1,  0, "=", body_col),
                    ( 2,  0, "=", body_col), ( 3,  0, ">", body_col),
                    ( 4,  0, "-", body_col), ( 5,  0, "-", body_col), ( 6,  0, "~", body_col),
                    ( 1,  1, "-", body_col), ( 2,  1, "`", edge_col),
                ]


class AbyssalKelp:
    """Subtle deep-sea kelp silhouettes swaying gently at the lower left & right edges."""

    def __init__(self) -> None:
        # (base_x, base_z, height, phase, freq)
        self.fronds = [
            (-1.46, -0.78, 0.72, 0.4, 0.85),
            (-1.30, -0.92, 0.56, 1.9, 0.95),
            (-1.14, -0.68, 0.44, 3.2, 1.05),
            ( 1.16, -0.72, 0.48, 2.5, 0.92),
            ( 1.32, -0.88, 0.64, 0.9, 0.82),
            ( 1.48, -0.64, 0.76, 4.1, 0.88),
        ]

    def active_points(self, t: float, theme: JellyTheme) -> list[tuple[float, float, float, str, RGB]]:
        fade_in = smoothstep(t / 1.8)
        if fade_in <= 0.04:
            return []

        out: list[tuple[float, float, float, str, RGB]] = []
        base_col = lerp_rgb(theme.ray_col, theme.bell_deep, 0.52)
        tip_col = lerp_rgb(theme.bell_mid, theme.plankton_a, 0.45)
        steps = 14
        for bx, bz, height, ph, freq in self.fronds:
            for i in range(steps):
                s = i / (steps - 1)
                sway = (0.04 + 0.14 * (s ** 1.35)) * math.sin(t * freq - s * 2.4 + ph)
                slope = math.cos(t * freq - s * 2.4 + ph)
                wx = bx + sway
                wy = -1.22 + s * height
                wz = bz + 0.03 * math.cos(t * freq * 0.7 + ph + s)

                shade = (0.34 + 0.42 * s) * fade_in
                if i == steps - 1:
                    pulse = 0.55 + 0.45 * math.sin(t * 2.2 + ph)
                    out.append((wx, wy, wz, "·", scale_rgb(tip_col, shade * pulse)))
                else:
                    if abs(slope) > 0.55:
                        ch = ")" if slope > 0 else "("
                    else:
                        ch = "|" if (i % 2 == 0) else ":"
                    col = lerp_rgb(base_col, tip_col, 0.28 * s)
                    out.append((wx, wy, wz, ch, scale_rgb(col, shade * 0.78)))
        return out

# ---------------------------------------------------------------------------
# Main Scene Renderer
# ---------------------------------------------------------------------------
class BioluminescentJellyfishScene:
    def __init__(
        self,
        message: str,
        theme: str = DEFAULT_THEME,
        show_hud: bool = True,
        show_rays: bool = True,
    ) -> None:
        self.messages = [part.strip() for part in message.split("|") if part.strip()]
        self.message = self.messages[0] if self.messages else ""
        self.show_rays = show_rays

        self.theme_idx = THEME_ORDER.index(theme) if theme in THEME_ORDER else 0
        self._prev_theme: JellyTheme = THEMES[THEME_ORDER[self.theme_idx]]
        self._theme_blend_start: float = -10.0
        self._theme_blend_dur: float = 0.65

        self.show_hud = show_hud
        self._hud_alpha = 1.0 if show_hud else 0.0
        self.auto_orbit = True
        self.user_yaw_target = 0.0
        self.user_yaw = 0.0
        self._last_t: float | None = None
        self.manual_pulses: list[float] = []
        self._pulse_count = 0
        self._status_text = ""
        self._status_until = -1.0

        self.rng = random.Random(108)
        self.bell_grid = build_bell_grid()
        self.inner_core = build_inner_core()
        self.oral_arms = build_oral_arm_specs()
        self.tentacles = build_tentacle_specs(self.rng)
        self.plankton = PlanktonField(self.rng)
        self.bubbles = RisingBubbles(self.rng)
        self.sparks = PulseSparkCloud(self.rng)
        self.fish = DeepSeaFish(self.rng)
        self.manta = DistantManta()
        self.kelp = AbyssalKelp()

    @property
    def theme_name(self) -> str:
        return THEME_ORDER[self.theme_idx]

    def _current_theme(self, t: float) -> JellyTheme:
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

    def trigger_pulse(self, t: float) -> None:
        self._pulse_count += 1
        self.manual_pulses.append(t)
        self.manual_pulses = [pt for pt in self.manual_pulses if (t - pt) < 3.2]
        self._notify("bioluminescent pulse ~", t, dur=1.5)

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
        self.manual_pulses.clear()
        self._theme_blend_start = -10.0
        self._prev_theme = THEMES[self.theme_name]
        self._last_t = None
        self._status_until = -1.0

    def _active_caption(self, t: float) -> tuple[str, float, int]:
        if not self.messages or t < 3.6:
            return ("", 0.0, 0)

        elapsed = t - 3.6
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

        if self.manual_pulses:
            self.manual_pulses = [pt for pt in self.manual_pulses if (t - pt) < 3.2]

        theme = self._current_theme(t)

        size = width * height
        chars = [" "] * size
        colors: list[RGB] = [(0, 0, 0)] * size
        zbuf = [-1e9] * size

        scale_h = (height - 4) / 1.50
        scale_w = (width - 4) / 2.85
        scale = max(8.0, min(scale_h, scale_w))
        scale_y = scale * 0.50
        cx = width * 0.50
        cy = height * 0.48

        # Swim physics & bioluminescence wave
        contract, swim_y, drift_x, drift_z, tilt_z, tilt_x, wave_pos, pulse_boost = swim_state(t, self.manual_pulses)

        # Gentle 3D camera orbit + manual rotation
        orbit_fade = smoothstep(t / 2.2) if self.auto_orbit else 0.0
        auto_yaw = (0.22 * math.sin(t * 0.28) + 0.06 * math.sin(t * 0.61)) * orbit_fade
        cam_yaw = auto_yaw + self.user_yaw
        cam_pitch = 0.065 * math.sin(t * 0.24 + 0.8) * orbit_fade
        cyaw, syaw = math.cos(cam_yaw), math.sin(cam_yaw)
        cpitch, spitch = math.cos(cam_pitch), math.sin(cam_pitch)

        # Jellyfish local body tilt rotation matrix (Rx * Rz)
        ctz, stz = math.cos(tilt_z), math.sin(tilt_z)
        ctx, stx = math.cos(tilt_x), math.sin(tilt_x)

        # Transform view-space key light into world space
        _ltx = LIGHT[0]
        _lty = LIGHT[1] * cpitch + LIGHT[2] * spitch
        _ltz = -LIGHT[1] * spitch + LIGHT[2] * cpitch
        lx = _ltx * cyaw - _ltz * syaw
        ly = _lty
        lz = _ltx * syaw + _ltz * cyaw

        def to_world_body(bx: float, by: float, bz: float) -> tuple[float, float, float]:
            # Tilt around Z then X, then translate to jellyfish swim position
            x1 = bx * ctz - by * stz
            y1 = bx * stz + by * ctz
            y2 = y1 * ctx - bz * stx
            z2 = y1 * stx + bz * ctx
            return (x1 + drift_x, y2 + swim_y, z2 + drift_z)

        def project(wx: float, wy: float, wz: float) -> tuple[int, int, float]:
            rx = wx * cyaw + wz * syaw
            tz = -wx * syaw + wz * cyaw
            ry = wy * cpitch - tz * spitch
            rz = wy * spitch + tz * cpitch
            rz_c = -1.6 if rz < -1.6 else (1.6 if rz > 1.6 else rz)
            persp = 1.0 / (1.0 - rz_c * 0.088)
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

        # Awakening fade-in
        bell_vis = smoothstep(t / 1.35)
        arm_vis = smoothstep((t - 0.55) / 1.55)
        tent_vis = smoothstep((t - 0.85) / 1.75)

        # 1. Translucent Inner Glowing Core / 4-Leaf Clover Gonads
        if bell_vis > 0.04:
            core_pulse = 0.65 + 0.35 * bio_wave_intensity(0.28, wave_pos, pulse_boost)
            core_scale_r = 1.0 - 0.14 * max(0.0, contract)
            core_scale_y = 1.0 + 0.10 * max(0.0, contract)
            for ix, iy, iz, gw in self.inner_core:
                wx, wy, wz = to_world_body(ix * core_scale_r, iy * core_scale_y, iz * core_scale_r)
                glow = clamp(gw * core_pulse * bell_vis, 0.15, 1.0)
                col = lerp_rgb(theme.bell_mid, theme.core_glow, glow)
                if pulse_boost > 0.15:
                    col = lerp_rgb(col, theme.pulse_peak, pulse_boost * 0.45)
                ch = "*" if glow > 0.84 else ("o" if glow > 0.62 else ("+" if glow > 0.42 else "·"))
                plot(wx, wy, wz, ch, scale_rgb(col, glow), z_bias=0.04)

        # 2. Translucent 3D Sculpted Bell / Umbrella (Fresnel Rim + 8 Bioluminescent Ribs)
        if bell_vis > 0.03:
            bell_ramp_max = len(BELL_RAMP) - 1
            rib_ramp_max = len(RIB_RAMP) - 1
            c_pos = max(-0.22, contract)
            dome_stretch = 1.0 + 0.17 * max(0.0, contract)

            for v, theta, ct, st, rib in self.bell_grid:
                # Smooth dome profile with rhythmic muscular squeeze at the margin
                base_r = (math.sin(v * math.pi * 0.63) ** 0.78) * 0.72
                squeeze = 1.0 - 0.27 * c_pos * (v ** 1.55)
                scallop = 1.0 + 0.048 * math.cos(8.0 * theta) * (v ** 2.2)
                margin_flutter = 0.022 * math.sin(8.0 * theta + t * 2.8) * (v ** 3.0)
                rad = base_r * squeeze * scallop + margin_flutter

                # Dome height profile: rounded top at y=+0.56 down to ruffled rim at y=-0.04
                bell_y = (0.56 * math.cos(v * math.pi * 0.54) - 0.04 * (v ** 2.0)) * dome_stretch
                bell_y += 0.025 * math.sin(8.0 * theta) * (v ** 2.6)

                bx = rad * ct
                bz = rad * st
                wx, wy, wz = to_world_body(bx, bell_y, bz)

                scol, srow, rz_cam = project(wx, wy, wz)
                if not (0 <= scol < width and 0 <= srow < height):
                    continue

                # Approximate outward dome normal in local body space -> camera space for Fresnel
                ny_loc = math.cos(v * math.pi * 0.52)
                nr_loc = math.sin(v * math.pi * 0.52)
                nx_loc = nr_loc * ct
                nz_loc = nr_loc * st

                # Rotate normal by body tilt
                nx1 = nx_loc * ctz - ny_loc * stz
                ny1 = nx_loc * stz + ny_loc * ctz
                ny2 = ny1 * ctx - nz_loc * stx
                nz2 = ny1 * stx + nz_loc * ctx

                # Camera-space Z component of normal gives true Fresnel translucency!
                tz_n = -nx1 * syaw + nz2 * cyaw
                nz_cam = ny2 * spitch + tz_n * cpitch
                view_facing = abs(nz_cam)
                fresnel = (1.0 - clamp(view_facing, 0.0, 1.0)) ** 1.65

                # Translucent glassiness: center facing viewer lets inner gonads shine through!
                # Back-hemisphere points stay softer and deeper to preserve 3D depth separation.
                is_front = nz_cam >= -0.08
                if is_front and fresnel < 0.22 and rib < 0.28 and v < 0.84:
                    # Leave delicate semi-transparent openings in the glassy center
                    if (int(v * 28) + int(theta * 12)) % 3 != 0:
                        continue

                idx = srow * width + scol
                # Front Fresnel rim & glowing ribs take priority; glassy interior sits softly
                z_draw = rz_cam + (0.08 if (rib > 0.35 or v > 0.88 or fresnel > 0.42) else -0.02)
                if z_draw <= zbuf[idx]:
                    continue

                ndotl = max(0.0, nx1 * lx + ny2 * ly + nz2 * lz)
                wave_glow = bio_wave_intensity(v, wave_pos, pulse_boost)
                rim_band = smoothstep((v - 0.80) / 0.20) * 0.52

                lum = (
                    0.16
                    + 0.34 * ndotl
                    + 0.52 * fresnel
                    + 0.42 * rib * (0.45 + 0.55 * wave_glow)
                    + rim_band * (0.55 + 0.45 * wave_glow)
                    + 0.38 * wave_glow
                )
                if not is_front:
                    lum *= 0.52  # Back inner wall of the translucent bell glows softly deeper

                lum = clamp(lum, 0.08, 1.0)
                if lum < 0.42:
                    col = lerp_rgb(theme.bell_deep, theme.bell_mid, lum / 0.42)
                elif lum < 0.78:
                    col = lerp_rgb(theme.bell_mid, theme.bell_rim, (lum - 0.42) / 0.36)
                else:
                    col = lerp_rgb(theme.bell_rim, theme.pulse_peak, (lum - 0.78) / 0.22)

                if rib > 0.45 or v > 0.90:
                    ch = RIB_RAMP[int(lum * rib_ramp_max)]
                else:
                    ch = BELL_RAMP[int(lum * bell_ramp_max)]

                zbuf[idx] = z_draw
                chars[idx] = ch
                colors[idx] = scale_rgb(col, bell_vis)

        # 3. 4 Frilly Silk Oral Arms Descending in Chained 3D Sinusoidal Waves
        if arm_vis > 0.03:
            arm_ramp_max = len(ARM_RAMP) - 1
            arm_steps = 36
            for base_ang, length, phase, w_scale in self.oral_arms:
                ca0, sa0 = math.cos(base_ang), math.sin(base_ang)
                for i in range(arm_steps):
                    s = i / (arm_steps - 1)
                    if s > arm_vis * 1.08:
                        break
                    # Progressive phase-delayed 3D wave traveling down the ribbon
                    wave_ph = t * 2.15 - s * 4.4 + phase
                    sway_amp = (0.04 + 0.22 * (s ** 1.35)) * (1.0 + 0.35 * pulse_boost)
                    helix_ang = base_ang + s * 2.6 + 0.5 * math.sin(wave_ph)

                    r_off = 0.11 * (1.0 - 0.35 * s) + 0.05 * math.sin(wave_ph * 1.2)
                    bx = ca0 * r_off + math.sin(wave_ph) * sway_amp * math.cos(base_ang + 0.6)
                    bz = sa0 * r_off + math.cos(wave_ph * 0.88) * sway_amp * math.sin(base_ang + 0.6)
                    by = 0.04 - s * length

                    # Ribbon cross-section (3 lacy strands creating frilly curtain width)
                    ribbon_w = (0.095 * math.sin(math.pi * (s ** 0.65)) * (1.0 - 0.35 * s) + 0.018) * w_scale
                    tw_x, tw_z = -math.sin(helix_ang), math.cos(helix_ang)
                    bio = bio_wave_intensity(0.92 + s * 1.35, wave_pos, pulse_boost)

                    for u in (-1.0, 0.0, 1.0):
                        if s > 0.85 and u != 0.0:
                            continue
                        frill = 0.022 * math.sin(s * 24.0 + u * 2.0 + t * 3.5)
                        px = bx + tw_x * (u * ribbon_w + frill)
                        pz = bz + tw_z * (u * ribbon_w + frill)
                        wx, wy, wz = to_world_body(px, by, pz)

                        # Glowing ruffled edges + bright travelling bioluminescence
                        edge_glow = 0.34 if u != 0.0 else 0.12
                        taper_fade = 1.0 - 0.45 * (s ** 1.6)
                        lum = clamp((0.28 + edge_glow + 0.56 * bio) * taper_fade, 0.10, 0.99)
                        if lum < 0.48:
                            col = lerp_rgb(theme.arm_deep, theme.arm_mid, lum / 0.48)
                        elif lum < 0.80:
                            col = lerp_rgb(theme.arm_mid, theme.arm_hi, (lum - 0.48) / 0.32)
                        else:
                            col = lerp_rgb(theme.arm_hi, theme.pulse_peak, (lum - 0.80) / 0.20)

                        if u != 0.0 and lum > 0.52:
                            ch = "~" if (i % 2 == 0) else ("(" if u < 0 else ")")
                        else:
                            ch = ARM_RAMP[int(lum * arm_ramp_max)]
                        plot(wx, wy, wz, ch, scale_rgb(col, arm_vis), z_bias=0.02)

        # 4. 16 Long Trailing Bioluminescent Tentacles in 3D
        if tent_vis > 0.03:
            rim_r = 0.64 * (1.0 - 0.26 * max(-0.20, contract))
            dome_stretch = 1.0 + 0.17 * max(0.0, contract)
            rim_y = -0.04 * dome_stretch
            tent_steps = 48

            for ang, length, phase, freq, amp in self.tentacles:
                ca, sa = math.cos(ang), math.sin(ang)
                tx_perp, tz_perp = -sa, ca
                for i in range(tent_steps):
                    s = i / (tent_steps - 1)
                    if s > tent_vis * 1.06:
                        break

                    # Chained phase-delayed sinusoidal wave + gentle oceanic current billow
                    w_ph = t * freq - s * 4.6 + phase
                    flare = (1.0 - 0.16 * max(0.0, contract)) * (1.0 + 0.24 * math.sin(s * math.pi * 0.72))
                    r_cur = rim_r * flare * (1.0 - 0.16 * s)
                    lat = math.sin(w_ph) * amp * (s ** 1.18)
                    rad_wave = math.cos(w_ph * 0.80) * (amp * 0.70) * (s ** 1.22)
                    current_x = 0.14 * math.sin(t * 0.65 - s * 2.2) * (s ** 1.35)

                    bx = ca * (r_cur + rad_wave) + tx_perp * lat + current_x
                    bz = sa * (r_cur + rad_wave) + tz_perp * lat
                    by = rim_y - s * length

                    wx, wy, wz = to_world_body(bx, by, bz)
                    bio = bio_wave_intensity(1.0 + s * 1.55, wave_pos, pulse_boost)
                    taper = 1.0 - 0.54 * (s ** 1.45)
                    lum = clamp((0.36 + 0.64 * bio) * taper, 0.12, 1.0)

                    if lum < 0.66:
                        col = lerp_rgb(theme.tent_base, theme.tent_glow, lum / 0.66)
                    else:
                        col = lerp_rgb(theme.tent_glow, theme.pulse_peak, (lum - 0.66) / 0.34)

                    # Expressive silky filament glyph + glowing beads along bioluminescent wave
                    if bio > 0.58 and (i % 3 == 0):
                        ch = "*" if lum > 0.74 else "+"
                    elif s > 0.88:
                        ch = "." if lum < 0.30 else "·"
                    else:
                        slope = math.cos(w_ph) * amp * 2.6 + 0.18 * math.cos(t * 0.65 - s * 2.2)
                        if abs(slope) > 0.34:
                            ch = "/" if (slope < 0) else "\\"
                        elif lum > 0.50:
                            ch = "|" if (i % 2 == 0) else "(" if slope < 0 else ")"
                        elif lum > 0.28:
                            ch = ":" if (i % 2 == 0) else "|"
                        else:
                            ch = "·"
                    plot(wx, wy, wz, ch, scale_rgb(col, tent_vis))

        # 5. Expanding Bioluminescent Spark Cloud (Spacebar / click burst)
        for sx, sy, sz, sch, scol in self.sparks.active_sparks(t, (drift_x, swim_y + 0.10, drift_z), self.manual_pulses, theme):
            plot(sx, sy, sz, sch, scol, z_bias=0.18)

        # 6. Spiraling 3D Bioluminescent Plankton (occluded properly in front & behind tentacles!)
        for px, py, pz, pch, pcol in self.plankton.active_motes(t, pulse_boost, theme):
            plot(px, py, pz, pch, pcol)

        # 7. Rising Translucent Ocean Bubbles
        for bx, by, bz, bch, bcol in self.bubbles.active_bubbles(t, theme):
            plot(bx, by, bz, bch, bcol)

        # 7b. Background Deep-Sea Fish Schools (swimming in 3D behind the jellyfish)
        for fwx, fwy, fwz, fdir, is_lantern, tail_ph, fbody, feye in self.fish.active_fish(t, pulse_boost, theme):
            fcol, frow, frz = project(fwx, fwy, fwz)
            fz_draw = frz - 0.05
            wag = math.sin(tail_ph)
            if fdir > 0:
                tail_ch = ">" if wag > 0.0 else "}"
                eye_ch = "°" if is_lantern else ">"
                glyphs = [(-1, tail_ch, fbody), (0, "<", fbody), (1, eye_ch, feye)]
                if is_lantern:
                    glyphs.append((2, ">", fbody))
            else:
                tail_ch = "<" if wag > 0.0 else "{"
                eye_ch = "°" if is_lantern else "<"
                glyphs = [(-1, eye_ch, feye), (0, ">", fbody), (1, tail_ch, fbody)]
                if is_lantern:
                    glyphs.insert(0, (-2, "<", fbody))
            for dc, gch, gcol in glyphs:
                ci = fcol + dc
                if 0 <= ci < width and 0 <= frow < height:
                    idx = frow * width + ci
                    if fz_draw > zbuf[idx]:
                        zbuf[idx] = fz_draw
                        chars[idx] = gch
                        colors[idx] = gcol

        # 7c. Serene Distant Manta Ray Gliding Periodically Across the Abyss
        manta_st = self.manta.state(t, theme)
        if manta_st is not None:
            mwx, mwy, mwz, mdir, mflap, mbody, medge = manta_st
            mcol, mrow, mrz = project(mwx, mwy, mwz)
            mz_draw = mrz - 0.15
            for dc, dr, mch, mrgb in self.manta.sprite_cells(mdir, mflap, mbody, medge):
                ci = mcol + dc
                ri = mrow + dr
                if 0 <= ci < width and 0 <= ri < height:
                    idx = ri * width + ci
                    if mz_draw > zbuf[idx]:
                        zbuf[idx] = mz_draw
                        chars[idx] = mch
                        colors[idx] = mrgb

        # 7d. Subtle Abyssal Kelp Fronds Framing Lower Edges
        for kx, ky, kz, kch, kcol in self.kelp.active_points(t, theme):
            plot(kx, ky, kz, kch, kcol, z_bias=-0.10)

        # 8. Subtle Overhead Oceanic God Rays (behind everything)
        if self.show_rays:
            draw_god_rays(t, width, height, theme, chars, colors, zbuf)

        letter_count = sum(1 for c in chars if c != " ")

        # 9. Minimalist Poetic Caption
        msg, msg_vis, reveal = self._active_caption(t)
        if msg_vis > 0.03 and msg:
            msg_row = max(1, height - 3)
            start_col = max(0, (width - len(msg)) // 2)
            caption_col = scale_rgb(lerp_rgb((228, 240, 250), theme.bell_rim, 0.35), msg_vis)
            for i, ch in enumerate(msg[:reveal]):
                col_i = start_col + i
                if 0 <= col_i < width and ch != " ":
                    idx = msg_row * width + col_i
                    chars[idx] = ch
                    colors[idx] = caption_col

        # 10. Subtle Corner HUD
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
            hud_dim = scale_rgb((128, 144, 162), ha)
            hud_hint = scale_rgb((94, 108, 126), ha)
            hud_accent = scale_rgb(theme.hud_accent, ha)

            timer_str = f"t {t:5.2f}s"
            write_text(0, width - len(timer_str) - 2, timer_str, hud_dim)

            if self._status_text and t < self._status_until:
                st_fade = smoothstep((self._status_until - t) / 0.55)
                write_text(0, 2, self._status_text, scale_rgb(hud_accent, st_fade))

            if height >= 12:
                depth_m = int(420 + 18 * math.sin(t * 0.25) - (swim_y - 0.34) * 35)
                bio_pct = int(clamp(42 + 48 * max(0.0, contract) + 32 * pulse_boost, 10, 100))
                stat1 = f"depth {depth_m}m"
                stat2 = f"biolum {bio_pct}%"
                stat3 = f"letters {letter_count:,}  |  theme {self.theme_name}"
                write_text(height - 2, 2, stat1, hud_dim)
                write_text(height - 2, 2 + len(stat1) + 4, stat2, hud_accent if bio_pct > 75 else hud_dim)
                write_text(height - 1, 2, stat3, hud_dim)

                hint = "[space] pulse  [c] theme  [a/d] turn  [h] hud  [r] replay  [q] quit"
                if width - len(hint) - 2 > len(stat3) + 4:
                    write_text(height - 1, width - len(hint) - 2, hint, hud_hint)
                else:
                    short_hint = "[space] [c] [a/d] [h] [r] [q]"
                    if width - len(short_hint) - 2 > len(stat3) + 3:
                        write_text(height - 1, width - len(short_hint) - 2, short_hint, hud_hint)

        # 11. ANSI TrueColor Serialization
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
    parser = argparse.ArgumentParser(description="Interactive 3D Bioluminescent Jellyfish ASCII terminal animation.")
    parser.add_argument(
        "--msg",
        default=DEFAULT_MESSAGE,
        help='Custom message below the jellyfish; separate multiple phrases with "|" (default: "D E E P   A B Y S S")',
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
    scene = BioluminescentJellyfishScene(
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
                            scene.trigger_pulse(t)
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
