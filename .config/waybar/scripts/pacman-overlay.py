#!/usr/bin/env python3
"""
THE LAST STAND — Real-time interactive Pac-Man Waybar Easter egg.
Uses a live GTK3 Waybar module (libwaybar_pacman.so) over a UNIX socket
to control actual running Waybar widgets (no screenshots, no mock bar, no restarts).
"""

import math
import os
import random
import signal
import socket
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

import cairo
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, GLib, Gtk, GtkLayerShell  # noqa: E402

CONF_PATH = Path.home() / ".config/waybar/pacman-last-stand.conf"
OVERLAY_PAD_TOP = 6
OVERLAY_PAD_BOTTOM = 44  # Headroom for jumping, orbiting & 1.8x Final Boss shield
PAC_RADIUS = 13.0
MAX_ORB_DIM = 86.0  # Clamp oversized modules (e.g. long media titles) during orbit
MAX_PARTICLES = 120


def load_config() -> dict:
    cfg = {
        "enabled": True,
        "duration": 9.0,
        "fps": 60,
        "animation_speed": 1.0,
        "panic_enabled": True,
        "runaway_enabled": True,
        "orbital_capture": True,
        "orbit_rotations": 1.23,
        "orbit_radius": 25.0,
        "capture_duration": 0.62,
        "final_boss_enabled": True,
        "boss_scale": 1.8,
        "knockback_distance": 80.0,
        "charge_duration": 0.75,
        "particles_enabled": True,
        "motion_trails": True,
        "sound_enabled": False,
        "screen_wrap": True,
        "restore_duration": 0.4,
    }
    if CONF_PATH.exists():
        for raw in CONF_PATH.read_text().splitlines():
            line = raw.split("#", 1)[0].strip()
            if not line or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k, v = k.strip(), v.strip()
            if k not in cfg:
                continue
            if isinstance(cfg[k], bool):
                cfg[k] = v.lower() in ("true", "1", "yes", "on")
            elif isinstance(cfg[k], int):
                try:
                    cfg[k] = int(v)
                except ValueError:
                    pass
            else:
                try:
                    cfg[k] = float(v)
                except ValueError:
                    pass
    return cfg


def clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else (hi if v > hi else v)


def ease_out_cubic(t: float) -> float:
    t = clamp(t, 0.0, 1.0)
    return 1.0 - (1.0 - t) ** 3


def ease_in_cubic(t: float) -> float:
    t = clamp(t, 0.0, 1.0)
    return t * t * t


def ease_in_out(t: float) -> float:
    t = clamp(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


@dataclass
class Particle:
    x: float
    y: float
    vx: float
    vy: float
    life: float
    max_life: float
    size: float
    color: tuple  # (r, g, b)
    converge: bool = False
    target_x: float = 0.0
    target_y: float = 0.0


@dataclass
class LiveModule:
    idx: int
    x: float
    y: float
    w: float
    h: float
    is_pacman: bool = False
    is_boss: bool = False
    # Per-module personality randomization
    panic_dist: float = 115.0
    escape_speed: float = 220.0
    jump_amp: float = 12.0
    orbit_dir: int = 1
    # Runtime state: idle | panic | orbit | eaten | boss
    state: str = "idle"
    hidden_in_waybar: bool = False
    surface: cairo.ImageSurface | None = None
    # Dynamic draw position (center coordinates in overlay space)
    cx: float = 0.0
    cy: float = 0.0
    scale: float = 1.0
    rot: float = 0.0
    state_time: float = 0.0
    orbit_start_angle: float = 0.0
    suction_start_x: float = 0.0
    suction_start_y: float = 0.0
    suction_delay: float = 0.0
    trail: list = field(default_factory=list)


class LiveWaybarClient:
    def __init__(self) -> None:
        self.runtime = f"/run/user/{os.getuid()}"
        sock_path = f"{self.runtime}/waybar-pacman.sock"
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(1.2)
        self.sock.connect(sock_path)

    def query(self) -> tuple[int, int, list[LiveModule]]:
        self.sock.sendall(b"QUERY\n")
        data = b""
        while b"END\n" not in data:
            chunk = self.sock.recv(4096)
            if not chunk:
                break
            data += chunk
        win_w, win_h = 1600, 36
        mods: list[LiveModule] = []
        for line in data.decode().splitlines():
            parts = line.split()
            if parts[:1] == ["WIN"] and len(parts) >= 3:
                win_w, win_h = int(parts[1]), int(parts[2])
            elif parts[:1] == ["MOD"] and len(parts) >= 6:
                idx = int(parts[1])
                mx, my, mw, mh = float(parts[2]), float(parts[3]), float(parts[4]), float(parts[5])
                if mw <= 0 or mh <= 0:
                    continue
                m = LiveModule(idx=idx, x=mx, y=my, w=mw, h=mh)
                m.cx = mx + mw * 0.5
                m.cy = OVERLAY_PAD_TOP + my + mh * 0.5
                m.panic_dist = random.uniform(95.0, 145.0)
                m.escape_speed = random.uniform(165.0, 260.0)
                m.jump_amp = random.uniform(9.0, 15.0)
                m.orbit_dir = 1 if (len(mods) % 2 == 0) else -1
                mods.append(m)
        if mods:
            mods[0].is_pacman = True
            if len(mods) >= 2:
                mods[-1].is_boss = True
        return win_w, win_h, mods

    def capture(self, idx: int) -> cairo.ImageSurface | None:
        try:
            self.sock.sendall(f"CAPTURE {idx}\n".encode())
            reply = self.sock.recv(64)
            if b"OK" not in reply:
                return None
            p = f"{self.runtime}/waybar-mod-{idx}.png"
            if os.path.exists(p):
                return cairo.ImageSurface.create_from_png(p)
        except OSError:
            pass
        return None

    def send(self, msg: str) -> None:
        try:
            self.sock.sendall((msg + "\n").encode())
        except OSError:
            pass

    def cleanup_pngs(self) -> None:
        for fn in os.listdir(self.runtime):
            if fn.startswith("waybar-mod-") and fn.endswith(".png"):
                try:
                    os.unlink(os.path.join(self.runtime, fn))
                except OSError:
                    pass

    def close(self) -> None:
        try:
            self.sock.close()
        except OSError:
            pass


class LastStandOverlay(Gtk.Window):
    def __init__(self, client: LiveWaybarClient, cfg: dict) -> None:
        super().__init__()
        self.client = client
        self.cfg = cfg
        self.screen_w, self.bar_h, self.mods = self.client.query()
        self.overlay_h = self.bar_h + OVERLAY_PAD_TOP + OVERLAY_PAD_BOTTOM

        self.start_x = self.mods[0].cx if self.mods else 23.0
        self.base_y = self.mods[0].cy if self.mods else (OVERLAY_PAD_TOP + self.bar_h * 0.5)
        self.boss = next((m for m in self.mods if m.is_boss), None)
        if not self.cfg["final_boss_enabled"]:
            self.boss = None
        self.boss_x = self.boss.cx if self.boss else (self.screen_w - 30.0)

        # Pac-Man runtime state
        self.pac_x = self.start_x
        self.pac_y = self.base_y
        self.pac_scale = 1.0
        self.pac_rot = 0.0
        self.pac_mouth = 0.35
        self.pac_stunned = False
        self.pac_glow = 0.0
        self.afterimages: list[tuple[float, float, float, float, float]] = []

        # Effects
        self.particles: list[Particle] = []
        self.shockwave_r = 0.0
        self.shockwave_a = 0.0
        self.boss_aura_r = 0.0
        self.boss_aura_a = 0.0
        self.boss_red = 0.0
        self.boss_scale_cur = 1.0
        self.boss_consumed = False
        self.suction_active = False
        self.impact_done = False
        self.knockback_triggered = False
        self.knockback_t = 0.0
        self.counter_hit_done = False
        self.popin_started = False
        self.max_clip_x = 0.0

        # Timing (scaled by animation_speed)
        self.speed = max(0.25, float(cfg["animation_speed"]))
        self.elapsed = 0.0
        self.last_ts = time.monotonic()
        self.restored = False

        # Phase boundaries
        self.t_awake_end = 0.65
        self.t_sweep_end = 4.95
        self.t_boss_end = 5.62
        self.t_counter_end = 6.87
        self.t_wrap_end = 8.15
        self.t_total = self.t_wrap_end + min(0.35, float(cfg["restore_duration"]))

        # Window setup
        self.set_app_paintable(True)
        visual = self.get_screen().get_rgba_visual()
        if visual:
            self.set_visual(visual)

        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
        GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.TOP, True)
        GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.LEFT, True)
        GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.RIGHT, True)
        GtkLayerShell.set_exclusive_zone(self, -1)
        GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.ON_DEMAND)
        GtkLayerShell.set_namespace(self, "pacman-overlay")

        self.set_default_size(self.screen_w, self.overlay_h)
        self.set_size_request(self.screen_w, self.overlay_h)

        self.drawing_area = Gtk.DrawingArea()
        self.drawing_area.set_size_request(self.screen_w, self.overlay_h)
        self.drawing_area.connect("draw", self.on_draw)
        self.add(self.drawing_area)

        self.connect("key-press-event", self.on_key_press)
        self.connect("realize", self.on_realize)

        # Completely remove Waybar pill containers/borders the instant animation starts
        self.client.send("NOBG_ALL")

        # Hide the original static Pac-Man module immediately so overlay takes over seamlessly
        if self.mods:
            self.client.send(f"HIDE {self.mods[0].idx}")
            self.mods[0].hidden_in_waybar = True
            self.mods[0].state = "eaten"

        # Use frame clock when fps >= 50, else fixed timer fallback (e.g. 30 FPS)
        if int(cfg["fps"]) >= 50:
            self.add_tick_callback(self.on_frame_tick)
        else:
            interval = max(16, int(1000 / max(15, int(cfg["fps"]))))
            GLib.timeout_add(interval, self.on_timer_tick)

    def on_realize(self, _widget: Gtk.Widget) -> None:
        # Block accidental clicks ONLY on the Waybar strip; below it stays click-through
        win = self.get_window()
        if win:
            bar_rect = cairo.RectangleInt(0, 0, self.screen_w, self.bar_h + OVERLAY_PAD_TOP)
            win.input_shape_combine_region(cairo.Region(bar_rect), 0, 0)

    def on_key_press(self, _widget: Gtk.Widget, event: Gdk.EventKey) -> bool:
        if event.keyval == Gdk.KEY_Escape:
            self.finish()
            return True
        return False

    def ensure_captured(self, m: LiveModule) -> None:
        if not m.hidden_in_waybar:
            m.surface = self.client.capture(m.idx)
            self.client.send(f"HIDE {m.idx}")
            m.hidden_in_waybar = True

    def play_chomp(self) -> None:
        if not self.cfg.get("sound_enabled"):
            return
        snd = Path.home() / ".config/waybar/icons/pacman-chomp.wav"
        if snd.exists():
            import subprocess
            subprocess.Popen(
                ["paplay", "--volume=13107", str(snd)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )

    def spawn_burst(self, x: float, y: float, count: int, color: tuple, speed: float = 110.0) -> None:
        if not self.cfg["particles_enabled"]:
            return
        for _ in range(count):
            if len(self.particles) >= MAX_PARTICLES:
                break
            ang = random.uniform(0.0, 2.0 * math.pi)
            spd = random.uniform(speed * 0.35, speed)
            life = random.uniform(0.28, 0.55)
            self.particles.append(
                Particle(
                    x=x, y=y,
                    vx=math.cos(ang) * spd,
                    vy=math.sin(ang) * spd - 15.0,
                    life=life, max_life=life,
                    size=random.uniform(1.8, 3.8),
                    color=color,
                )
            )

    def spawn_converge(self, tx: float, ty: float, count: int) -> None:
        if not self.cfg["particles_enabled"]:
            return
        for _ in range(count):
            if len(self.particles) >= MAX_PARTICLES:
                break
            ang = random.uniform(0.0, 2.0 * math.pi)
            dist = random.uniform(35.0, 65.0)
            life = random.uniform(0.28, 0.42)
            self.particles.append(
                Particle(
                    x=tx + math.cos(ang) * dist,
                    y=ty + math.sin(ang) * dist,
                    vx=0.0, vy=0.0,
                    life=life, max_life=life,
                    size=random.uniform(1.6, 3.2),
                    color=(1.0, 0.85, 0.2),
                    converge=True, target_x=tx, target_y=ty,
                )
            )

    def update_particles(self, dt: float) -> None:
        alive = []
        for p in self.particles:
            p.life -= dt
            if p.life <= 0:
                continue
            if p.converge:
                dx = p.target_x - p.x
                dy = p.target_y - p.y
                p.x += dx * min(1.0, dt * 8.5)
                p.y += dy * min(1.0, dt * 8.5)
            else:
                p.x += p.vx * dt
                p.y += p.vy * dt
                p.vy += 180.0 * dt
            alive.append(p)
        self.particles = alive

    def step(self, dt: float) -> bool:
        self.elapsed += dt * self.speed
        t = self.elapsed

        # Decay shockwave and afterimages (rapid dissipation)
        if self.shockwave_a > 0:
            self.shockwave_r += dt * 240.0
            self.shockwave_a = max(0.0, self.shockwave_a - dt * 2.8)
        self.afterimages = [(x, y, sc, mo, a - dt * 6.5) for (x, y, sc, mo, a) in self.afterimages if a - dt * 6.5 > 0.008]
        self.update_particles(dt)

        # PHASE 1: AWAKENING (0 - 0.65s)
        if t < self.t_awake_end:
            p = t / self.t_awake_end
            self.pac_x = self.start_x - 4.0 * math.sin(p * math.pi)
            self.pac_y = self.base_y - 5.0 * abs(math.sin(p * math.pi * 2.0)) * (1.0 - p * 0.5)
            self.pac_scale = 1.0 + 0.10 * math.sin(p * math.pi * 2.0)
            self.pac_rot = 0.0
            self.pac_mouth = 0.12 + 0.50 * (0.5 + 0.5 * math.sin(p * 4.0 * math.pi))
            self.client.send(f"CLIP {max(0.0, self.pac_x - 4.0):.1f}")

        # PHASE 2 & 3: PANIC, ESCAPE, ORBITAL CAPTURE & GRAVITATIONAL SUCTION (0.65 - 4.95s)
        elif t < self.t_sweep_end:
            p = (t - self.t_awake_end) / (self.t_sweep_end - self.t_awake_end)
            target_end = (self.boss_x - 52.0) if self.boss else self.screen_w
            self.pac_x = self.start_x + p * (target_end - self.start_x)
            self.pac_y = self.base_y
            self.pac_scale = 1.0
            self.pac_rot = 0.0
            self.pac_mouth = 0.06 + 0.52 * (0.5 + 0.5 * math.sin(t * 7.0 * 2.0 * math.pi))

            # Progressive real Waybar background removal behind Pac-Man
            if self.pac_x > self.max_clip_x:
                self.max_clip_x = self.pac_x
                self.client.send(f"CLIP {min(self.max_clip_x, self.boss_x - 28.0 if self.boss else self.screen_w):.1f}")

            # Trigger controlled gravitational suction at ~70% of screen width
            if not self.suction_active and self.pac_x >= self.screen_w * 0.70:
                self.suction_active = True
                remaining = [
                    m for m in self.mods
                    if not m.is_pacman and not m.is_boss and m.state != "eaten"
                ]
                remaining.sort(key=lambda m: abs(m.cx - self.pac_x))
                for rank, m in enumerate(remaining):
                    self.ensure_captured(m)
                    m.state = "suction"
                    m.state_time = 0.0
                    m.suction_start_x = m.cx
                    m.suction_start_y = m.cy
                    m.suction_delay = rank * 0.048
                    m.trail.clear()

            # Update non-boss modules
            for m in self.mods:
                if m.is_pacman or m.is_boss or m.state == "eaten":
                    continue
                if m.state == "idle":
                    dist = m.cx - self.pac_x
                    if dist <= m.panic_dist:
                        self.ensure_captured(m)
                        m.state = "panic" if self.cfg["panic_enabled"] else "orbit"
                        m.state_time = 0.0
                elif m.state == "panic":
                    m.state_time += dt * self.speed
                    if self.cfg["runaway_enabled"]:
                        m.cx += m.escape_speed * dt * self.speed * min(1.0, m.state_time / 0.18)
                        max_x = self.screen_w * 0.78
                        if self.boss:
                            max_x = min(max_x, self.boss_x - 65.0)
                        if m.cx > max_x:
                            m.cx = max_x
                    m.cy = self.base_y - abs(math.sin(m.state_time * 13.0)) * m.jump_amp
                    m.rot = math.sin(m.state_time * 24.0) * 0.10
                    if self.cfg["motion_trails"]:
                        m.trail.append((m.cx, m.cy))
                        if len(m.trail) > 4:
                            m.trail.pop(0)
                    if (m.cx - self.pac_x) <= 28.0:
                        if self.cfg["orbital_capture"]:
                            m.state = "orbit"
                            m.state_time = 0.0
                            m.orbit_start_angle = math.atan2(m.cy - self.pac_y, m.cx - self.pac_x)
                            m.trail.clear()
                        else:
                            m.state = "eaten"
                            self.spawn_burst(self.pac_x + 8, self.pac_y, 5, (1.0, 0.84, 0.0), 85.0)
                elif m.state == "orbit":
                    m.state_time += dt * self.speed
                    cap_dur = max(0.25, float(self.cfg["capture_duration"]))
                    q = clamp(m.state_time / cap_dur, 0.0, 1.0)
                    rx = float(self.cfg["orbit_radius"]) * (1.0 - q * q)
                    ry = (float(self.cfg["orbit_radius"]) * 0.6) * (1.0 - q * q)
                    ang = m.orbit_start_angle + m.orbit_dir * q * float(self.cfg["orbit_rotations"]) * 2.0 * math.pi
                    m.cx = self.pac_x + math.cos(ang) * rx
                    m.cy = self.pac_y + math.sin(ang) * ry
                    m.scale = max(0.05, 1.0 - ease_in_cubic(q))
                    m.rot = m.orbit_dir * q * 3.6
                    if self.cfg["motion_trails"]:
                        m.trail.append((m.cx, m.cy))
                        if len(m.trail) > 7:
                            m.trail.pop(0)
                    if q >= 1.0:
                        m.state = "eaten"
                        m.trail.clear()
                        self.pac_mouth = 0.05
                        self.play_chomp()
                        self.spawn_burst(self.pac_x + 10, self.pac_y, 6, (1.0, 0.84, 0.0), 90.0)
                elif m.state == "suction":
                    m.state_time += dt * self.speed
                    local = m.state_time - m.suction_delay
                    if local <= 0.0:
                        m.cy = self.base_y + math.sin(m.state_time * 30.0) * 1.5
                    else:
                        q = clamp(local / 0.28, 0.0, 1.0)
                        eq = ease_in_cubic(q)
                        m.cx = m.suction_start_x + (self.pac_x + 6.0 - m.suction_start_x) * eq
                        m.cy = m.suction_start_y + (self.pac_y - m.suction_start_y) * eq
                        m.scale = max(0.04, 1.0 - ease_in_cubic(q))
                        m.rot = q * 1.6
                        if q >= 1.0:
                            m.state = "eaten"
                            m.trail.clear()
                            self.pac_mouth = 0.06
                            self.play_chomp()
                            self.spawn_burst(self.pac_x + 8, self.pac_y, 4, (1.0, 0.84, 0.0), 75.0)

            # Boss stays stationary & transitions smoothly to red near end of Phase 2
            if self.boss and p > 0.78:
                bp = (p - 0.78) / 0.22
                self.ensure_captured(self.boss)
                self.boss.state = "boss"
                self.boss_red = bp
                self.boss_scale_cur = 1.0 + (float(self.cfg["boss_scale"]) - 1.0) * ease_out_cubic(bp)
                self.boss_aura_r = 12.0 + 10.0 * bp
                self.boss_aura_a = 0.45 * bp

        # PHASE 4: FINAL BOSS EXPANDING AURA COUNTERATTACK (4.95 - 5.62s)
        elif t < self.t_boss_end and self.boss:
            p = (t - self.t_sweep_end) / (self.t_boss_end - self.t_sweep_end)
            base_pac_x = self.boss_x - 52.0
            self.boss_red = 1.0
            self.boss_scale_cur = float(self.cfg["boss_scale"])

            # Aura expands smoothly outward toward Pac-Man
            self.boss_aura_r = 18.0 + p * 95.0
            if not self.knockback_triggered:
                self.boss_aura_a = 0.72
                self.pac_x = base_pac_x
                self.pac_y = self.base_y
                if self.boss_aura_r >= (self.boss_x - base_pac_x):
                    self.knockback_triggered = True
                    self.knockback_t = 0.0
                    self.spawn_burst(base_pac_x + 12.0, self.base_y, 8, (1.0, 0.24, 0.22), 120.0)
            else:
                self.knockback_t += dt * self.speed
                kp = clamp(self.knockback_t / 0.42, 0.0, 1.0)
                kb = float(self.cfg["knockback_distance"])
                self.pac_x = base_pac_x - kb * ease_out_cubic(kp)
                self.pac_y = self.base_y - 18.0 * math.sin(kp * math.pi)
                self.pac_rot = -0.55 * math.sin(kp * math.pi)
                self.pac_mouth = 0.50
                self.pac_stunned = kp > 0.35
                self.boss_aura_a = max(0.0, 0.72 * (1.0 - kp))

        # PHASE 5: COUNTERATTACK (5.62 - 6.87s)
        elif t < self.t_counter_end and self.boss:
            local_t = t - self.t_boss_end
            charge_dur = min(float(self.cfg["charge_duration"]), 0.9)
            kb_x = (self.boss_x - 52.0) - float(self.cfg["knockback_distance"])
            self.pac_stunned = False
            self.pac_rot = 0.0
            self.boss_aura_a = max(0.0, self.boss_aura_a - dt * 2.5)
            if local_t < charge_dur:
                cp = local_t / charge_dur
                self.pac_x = kb_x + math.sin(local_t * 55.0) * 2.2 * cp
                self.pac_y = self.base_y
                self.pac_scale = 1.0 + 0.36 * ease_out_cubic(cp)
                self.pac_glow = cp
                self.pac_mouth = 0.18 + 0.25 * math.sin(cp * math.pi)
                if random.random() < 0.38:
                    self.spawn_converge(self.pac_x, self.pac_y, 2)
            else:
                dash_dur = max(0.22, (self.t_counter_end - self.t_boss_end) - charge_dur)
                dp = clamp((local_t - charge_dur) / dash_dur, 0.0, 1.0)
                # Snappy high-speed dash: fast acceleration straight through the power button
                ep = 1.0 - (1.0 - dp) ** 4 if dp < 0.75 else 1.0
                self.pac_x = kb_x + (self.boss_x - kb_x) * (ep if dp < 0.75 else 1.0)
                self.pac_y = self.base_y
                if dp < 0.68:
                    self.pac_mouth = 0.64  # Wide-open chomping lunge
                else:
                    snap_p = clamp((dp - 0.68) / 0.16, 0.0, 1.0)
                    self.pac_mouth = 0.64 * (1.0 - snap_p) + 0.04 * snap_p
                self.pac_glow = 1.0 - dp * 0.55
                # Exactly 2 subtle trailing afterimages during the high-speed dash (max 12% opacity)
                if self.cfg["motion_trails"] and dp < 0.78:
                    self.afterimages = [
                        (self.pac_x - 20.0, self.pac_y, self.pac_scale, self.pac_mouth, 0.12),
                        (self.pac_x - 40.0, self.pac_y, self.pac_scale * 0.94, self.pac_mouth, 0.07),
                    ]
                if dp >= 0.70 and not self.counter_hit_done:
                    self.counter_hit_done = True
                    self.boss_consumed = True
                    self.boss.state = "eaten"
                    self.boss_aura_a = 0.0
                    self.play_chomp()
                    self.client.send(f"CLIP {self.screen_w:.1f}")
                    self.shockwave_r = 16.0
                    self.shockwave_a = 0.65
                    self.spawn_burst(self.boss_x, self.base_y, 12, (1.0, 0.25, 0.20), 160.0)
                    self.spawn_burst(self.boss_x, self.base_y, 12, (1.0, 0.85, 0.10), 155.0)
                self.pac_scale = 1.36 - 0.36 * ease_out_cubic(dp)

        # PHASE 6: SEAMLESS SCREEN WRAP (6.87 - 8.15s) — entire Waybar background transparent
        elif t < self.t_wrap_end:
            p = (t - self.t_counter_end) / (self.t_wrap_end - self.t_counter_end)
            start_wrap_x = self.boss_x if self.boss else self.screen_w
            dist = (self.start_x + self.screen_w) - start_wrap_x
            self.pac_x = start_wrap_x + dist * p
            self.pac_y = self.base_y
            self.pac_scale = 1.0
            self.pac_rot = 0.0
            self.pac_glow = 0.0
            self.pac_mouth = 0.08 + 0.48 * (0.5 + 0.5 * math.sin(t * 6.5 * 2.0 * math.pi))
            self.client.send(f"CLIP {self.screen_w:.1f}")

        # PHASE 7: RESTORATION — instant background restore + crisp spring pop-in
        elif t < self.t_total:
            self.pac_x = self.start_x + self.screen_w
            self.pac_y = self.base_y
            self.pac_mouth = 0.28
            self.pac_scale = 1.0
            self.pac_glow = 0.0
            pop_elapsed = t - self.t_wrap_end
            if not self.popin_started:
                self.client.send("SHOW_BG")
                self.popin_started = True
            self.client.send(f"POPIN {pop_elapsed:.3f}")

        else:
            self.finish()
            return False

        self.drawing_area.queue_draw()
        return True

    def on_frame_tick(self, _widget: Gtk.Widget, _frame_clock: Gdk.FrameClock) -> bool:
        now = time.monotonic()
        dt = min(0.05, max(0.001, now - self.last_ts))
        self.last_ts = now
        return self.step(dt)

    def on_timer_tick(self) -> bool:
        now = time.monotonic()
        dt = min(0.05, max(0.001, now - self.last_ts))
        self.last_ts = now
        return self.step(dt)

    def draw_pacman(self, ctx: cairo.Context, cx: float, cy: float, scale: float, mouth: float, rot: float, alpha: float = 1.0) -> None:
        ctx.save()
        ctx.set_antialias(cairo.ANTIALIAS_BEST)
        ctx.translate(cx, cy)
        ctx.rotate(rot)
        ctx.scale(scale, scale)
        if self.pac_glow > 0.05 and alpha == 1.0:
            ctx.set_source_rgba(1.0, 0.85, 0.15, 0.26 * self.pac_glow)
            ctx.arc(0, 0, PAC_RADIUS + 6.5 * self.pac_glow, 0, 2.0 * math.pi)
            ctx.fill()
        ctx.set_source_rgba(1.0, 0.843, 0.0, alpha)  # #FFD700 Pac-Man yellow
        ctx.move_to(0, 0)
        ctx.arc(0, 0, PAC_RADIUS, mouth, 2.0 * math.pi - mouth)
        ctx.close_path()
        ctx.fill_preserve()
        ctx.set_source_rgba(0.788, 0.604, 0.0, alpha * 0.85)  # Subtle crisp rim
        ctx.set_line_width(1.0)
        ctx.stroke()
        ctx.restore()

    def draw_module_surface(self, ctx: cairo.Context, m: LiveModule, scale_mul: float = 1.0, tint_red: float = 0.0) -> None:
        if not m.surface:
            return
        sw = m.surface.get_width() / 2.0  # Captured at 2x scale
        sh = m.surface.get_height() / 2.0
        # Clamp oversized modules (e.g. long media title) during orbit
        fit = 1.0
        if m.state == "orbit" and sw > MAX_ORB_DIM:
            fit = MAX_ORB_DIM / sw
        draw_scale = m.scale * scale_mul * fit
        ctx.save()
        ctx.translate(m.cx, m.cy)
        ctx.rotate(m.rot)
        ctx.scale(draw_scale * 0.5, draw_scale * 0.5)
        if tint_red > 0.05:
            # Isolate tint inside a Cairo group so red ONLY applies to the power icon's own pixels
            ctx.push_group()
            ctx.set_source_surface(m.surface, -sw, -sh)
            ctx.paint()
            ctx.set_operator(cairo.OPERATOR_ATOP)
            ctx.set_source_rgba(1.0, 0.14, 0.14, 0.90 * tint_red)
            ctx.paint()
            ctx.pop_group_to_source()
            ctx.paint()
        else:
            ctx.set_source_surface(m.surface, -sw, -sh)
            ctx.paint()
        ctx.restore()

    def on_draw(self, _widget: Gtk.Widget, ctx: cairo.Context) -> bool:
        # Clear transparent overlay
        ctx.set_operator(cairo.OPERATOR_SOURCE)
        ctx.set_source_rgba(0, 0, 0, 0)
        ctx.paint()
        ctx.set_operator(cairo.OPERATOR_OVER)

        # Draw motion trails for escaping & orbiting modules
        if self.cfg["motion_trails"]:
            for m in self.mods:
                if len(m.trail) < 2:
                    continue
                is_orbit = m.state == "orbit"
                ctx.save()
                ctx.set_line_cap(cairo.LINE_CAP_ROUND)
                for i in range(1, len(m.trail)):
                    a = (i / len(m.trail)) * (0.48 if is_orbit else 0.25)
                    if is_orbit:
                        ctx.set_source_rgba(0.2, 0.9, 1.0, a)  # Cyan orbital trail
                    else:
                        ctx.set_source_rgba(1.0, 1.0, 1.0, a)
                    ctx.set_line_width(1.5 + (i / len(m.trail)) * 2.0)
                    ctx.move_to(m.trail[i - 1][0], m.trail[i - 1][1])
                    ctx.line_to(m.trail[i][0], m.trail[i][1])
                    ctx.stroke()
                ctx.restore()

        # Draw active escaping / orbiting / suction modules + panic lines & tiny legs
        for m in self.mods:
            if m.is_pacman or m.is_boss or m.state not in ("panic", "orbit", "suction"):
                continue
            self.draw_module_surface(ctx, m)
            if m.state == "panic":
                # Panic lines above
                ctx.save()
                ctx.set_source_rgba(1.0, 0.92, 0.35, 0.9)
                ctx.set_line_width(1.6)
                for dx in (-5, 0, 5):
                    ctx.move_to(m.cx + dx, m.cy - m.h * 0.5 - 2)
                    ctx.line_to(m.cx + dx * 1.4, m.cy - m.h * 0.5 - 8)
                ctx.stroke()
                # Tiny animated running legs beneath
                leg = math.sin(m.state_time * 32.0) * 5.0
                ctx.set_source_rgba(1.0, 1.0, 1.0, 0.9)
                ctx.move_to(m.cx - 4, m.cy + m.h * 0.42)
                ctx.line_to(m.cx - 4 + leg, m.cy + m.h * 0.42 + 7)
                ctx.move_to(m.cx + 4, m.cy + m.h * 0.42)
                ctx.line_to(m.cx + 4 - leg, m.cy + m.h * 0.42 + 7)
                ctx.stroke()
                ctx.restore()

        # Draw Final Boss (Power Button) + soft expanding radial energy aura
        if self.boss and self.boss.state == "boss" and not self.boss_consumed:
            if self.boss_aura_a > 0.01 and self.boss_aura_r > 2.0:
                ctx.save()
                grad = cairo.RadialGradient(
                    self.boss.cx, self.boss.cy, max(1.0, self.boss_aura_r * 0.25),
                    self.boss.cx, self.boss.cy, self.boss_aura_r,
                )
                grad.add_color_stop_rgba(0.0, 1.0, 0.16, 0.16, 0.02 * self.boss_aura_a)
                grad.add_color_stop_rgba(0.75, 1.0, 0.18, 0.18, 0.14 * self.boss_aura_a)
                grad.add_color_stop_rgba(1.0, 1.0, 0.28, 0.25, 0.0)
                ctx.set_source(grad)
                ctx.arc(self.boss.cx, self.boss.cy, self.boss_aura_r, 0, 2.0 * math.pi)
                ctx.fill()
                # Thin luminous outer edge
                ctx.set_source_rgba(1.0, 0.32, 0.28, 0.55 * self.boss_aura_a)
                ctx.set_line_width(1.3)
                ctx.arc(self.boss.cx, self.boss.cy, self.boss_aura_r, 0, 2.0 * math.pi)
                ctx.stroke()
                ctx.restore()
            self.draw_module_surface(ctx, self.boss, scale_mul=self.boss_scale_cur, tint_red=self.boss_red)

        # Golden afterimages during Counterattack dash
        for ax, ay, asc, amo, aa in self.afterimages:
            self.draw_pacman(ctx, ax, ay, asc, amo, 0.0, alpha=aa)

        # Red shockwave ring
        if self.shockwave_a > 0.01:
            ctx.save()
            ctx.set_source_rgba(1.0, 0.25, 0.20, self.shockwave_a)
            ctx.set_line_width(2.5)
            ctx.arc(self.boss_x - 10, self.base_y, self.shockwave_r, 0, 2.0 * math.pi)
            ctx.stroke()
            ctx.restore()

        # Draw Pac-Man (hide during Phase 7 pop-in once live custom/arch returns)
        if not self.popin_started:
            self.draw_pacman(ctx, self.pac_x, self.pac_y, self.pac_scale, self.pac_mouth, self.pac_rot)
            if self.cfg["screen_wrap"]:
                self.draw_pacman(ctx, self.pac_x - self.screen_w, self.pac_y, self.pac_scale, self.pac_mouth, self.pac_rot)
            if self.pac_stunned:
                ctx.save()
                ctx.set_source_rgba(1.0, 0.95, 0.4, 0.95)
                for i in range(3):
                    a = self.elapsed * 8.0 + i * (2.0 * math.pi / 3.0)
                    ctx.arc(self.pac_x + math.cos(a) * 14, self.pac_y - 17 + math.sin(a) * 4, 2.2, 0, 2.0 * math.pi)
                    ctx.fill()
                ctx.restore()

        # Draw particles
        for p in self.particles:
            a = clamp(p.life / p.max_life, 0.0, 1.0)
            ctx.set_source_rgba(p.color[0], p.color[1], p.color[2], a)
            ctx.arc(p.x, p.y, p.size * a, 0, 2.0 * math.pi)
            ctx.fill()

        return True

    def finish(self) -> None:
        if not self.restored:
            self.client.send("RESTORE")
            self.client.cleanup_pngs()
            self.restored = True
        Gtk.main_quit()


def main() -> None:
    cfg = load_config()
    if not cfg["enabled"]:
        return

    try:
        client = LiveWaybarClient()
    except OSError:
        sys.exit(1)

    win = LastStandOverlay(client, cfg)
    signal.signal(signal.SIGTERM, lambda *_: win.finish())
    signal.signal(signal.SIGINT, lambda *_: win.finish())
    win.show_all()
    try:
        Gtk.main()
    finally:
        if not win.restored:
            client.send("RESTORE")
        client.cleanup_pngs()
        client.close()


if __name__ == "__main__":
    main()
