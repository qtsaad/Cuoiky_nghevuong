# -*- coding: utf-8 -*-
"""Màn hình 05: Chiến đấu với Boss Nghê Vương - Hắc Ám."""

import colorsys
import math
import random

import pygame

from config import (
    BLOCK_REDUCE,
    BOSS_BLIT,
    BOSS_INTRO_BUFFER,
    BOSS_MAX_HP,
    BOSS_PUNCH_DAMAGE,
    BOSS_PUNCH_STRIKE_DUR,
    BOSS_STRIKE_DUR,
    COLORS,
    DODGE_RAGE,
    DODGE_ENERGY,
    DAMAGE_RAGE_RATE,
    DEFEND_RAGE,
    HEAVY_COOLDOWN,
    HEAVY_DAMAGE,
    HEAVY_RAGE,
    NORMAL_RAGE,
    PHASE_2_THRESHOLD,
    STUN_DURATION,
    MAX_HEAL_PHASE_2,
    HEAL_REDUCE_PER_HIT,
    SWEEP_DAMAGE,
    SWEEP_STRIKE_DUR,
    SWEEP_TELEGRAPH,
    BOSS_PUNCH_TELEGRAPH,
    ULTI_CANCEL_RAGE_MULT,
    ENERGY_MAX,
    FIRE_DAMAGE,
    FIRE_TELEGRAPH,
    FIRE_ZONE_R,
    GRACE,
    H,
    MAX_MOVE,
    MOVE_PIXELS_PER_SW,
    PLAYER_X,
    PLAYER_Y,
    PREVIEW_H,
    PREVIEW_W,
    PUNCH_COOLDOWN,
    PUNCH_ENERGY,
    SLAM_DAMAGE,
    SLAM_TELEGRAPH,
    STUN_BONUS,
    ULTI_STUN,
    W,
)
from renderer import (draw_fire_zone, draw_phase_portal, draw_ulti_combo_hud, draw_phase_stun_hud,
                      render_boss, render_player, draw_skill_effect)
from ui_components import Button, clamp, draw_panel, draw_text, draw_wrapped, glow_circle, lerp, star_points


class BattleScene:
    def __init__(self, bg, fonts, character, cam, keyboard_only):
        self.bg = bg
        self.fonts = fonts
        self.character = character
        self.cam = cam
        self.keyboard_only = keyboard_only
        self.world = pygame.Surface((W, H))
        self.fx = pygame.Surface((W, H), pygame.SRCALPHA)
        self._flash_surf = pygame.Surface((W, H))
        self._flash_surf.fill((255, 255, 255))
        self._block_flash_surf = pygame.Surface((W, H))
        self._block_flash_surf.fill((120, 235, 255))
        self._last_cam_surf = None
        self.show_debug = False

        self.btn_help = Button((W - 210, 14, 96, 36), "? HƯỚNG DẪN", fonts["xs"])
        self.btn_menu = Button((W - 106, 14, 92, 36), "MENU", fonts["xs"])
        self.btn_sim_win = Button((W - 256, 58, 128, 30), "GIẢ LẬP THẮNG", fonts["xs"], bg=(26, 78, 52), hover_bg=(38, 112, 74), border=COLORS["green"])
        self.btn_sim_lose = Button((W - 120, 58, 108, 30), "GIẢ LẬP THUA", fonts["xs"], bg=(92, 30, 38), hover_bg=(130, 42, 52), border=COLORS["red"])
        self.reset(character)

    def reset(self, character=None):
        if character is not None:
            self.character = character
        self.t = 0.0
        self.elapsed = 0.0
        self.intro_buffer = BOSS_INTRO_BUFFER  # Đệm 3.5s khi Boss xuất hiện để người chơi chuẩn bị tư thế
        self.p_max_hp = self.character.max_hp
        self.p_hp = self.p_max_hp
        self.p_en = 0.0
        self.boss_hp = BOSS_MAX_HP
        self.boss_hp_disp = float(BOSS_MAX_HP)
        self.damage_dealt = 0
        self.combo = 0
        self.max_combo = 0
        self.combo_timer = 0.0
        self.dodges = 0

        self.punch_cd = 0.0
        self.heavy_cd = 0.0
        self.heavy_anim = 0.0
        self.punch_anim = 0.0
        self.punch_hand = 0
        self.ulti_anim = 0.0
        self.ulti_done = True
        self.ulti_rage_spent = 0.0
        self.hurt = 0.0
        self.block_flash = 0.0
        self.block = False
        self.block_until = 0.0
        self.duck = False
        self.guard = False
        self.phase = 1
        self.phase_stun = 0.0
        self.phase_stun_started = False
        self.phase_hits = 0
        self.phase_heal_reduced = 0
        self.ulti_step = 0
        self.ulti_step_deadline = 0.0
        self.is_moving = False
        self.legs_ok = False
        self.p_off = 0.0

        self.boss_state = "idle"
        self.boss_timer = 2.4
        self.boss_attack = None
        self.tele_total = 1.0
        self.strike_total = BOSS_STRIKE_DUR
        self.boss_stun = 0.0
        self.boss_flash = 0.0
        self.shake = 0.0
        self.screen_flash = 0.0

        self.particles = []
        self.floaters = []
        self.impact = None
        self.inks = []
        self.splats = []
        self.fire_zone_x = float(PLAYER_X)
        self.no_energy_cd = 0.0
        self.result = None  # "win" | "lose" | None

    def get_stats(self):
        return {
            "character": self.character.name,
            "hp_left": self.p_hp,
            "max_hp": self.p_max_hp,
            "boss_hp_left": self.boss_hp,
            "boss_max_hp": BOSS_MAX_HP,
            "damage_dealt": self.damage_dealt,
            "max_combo": self.max_combo,
            "dodges": self.dodges,
            "time_sec": self.elapsed,
        }

    # ------------------------------------------------------------------
    # Hiệu ứng
    # ------------------------------------------------------------------
    def burst(self, x, y, n, colors, speed=320, life=0.55, size=(3, 8), gravity=300):
        for _ in range(n):
            a = random.uniform(0, math.tau)
            s = random.uniform(0.3, 1.0) * speed
            self.particles.append(
                [
                    x, y, math.cos(a) * s, math.sin(a) * s,
                    life * random.uniform(0.6, 1.0), life,
                    random.choice(colors), random.uniform(*size), gravity,
                ]
            )

    def floater(self, text, x, y, color, size="md", life=0.9):
        self.floaters.append([text, x, y, life, life, color, size])

    def tick_effects(self, dt):
        for p in self.particles:
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            p[3] += p[8] * dt
            p[4] -= dt
        self.particles = [p for p in self.particles if p[4] > 0]
        for f in self.floaters:
            f[2] -= 45 * dt
            f[3] -= dt
        self.floaters = [f for f in self.floaters if f[3] > 0]
        self.shake = max(0.0, self.shake - 60 * dt)
        self.screen_flash = max(0.0, self.screen_flash - 2.5 * dt)
        self.boss_flash = max(0.0, self.boss_flash - dt)
        self.hurt = max(0.0, self.hurt - dt)
        self.block_flash = max(0.0, self.block_flash - 2.2 * dt)
        self.update_inks(dt)
        if self.impact:
            self.impact[2] -= dt
            if self.impact[2] <= 0:
                self.impact = None

    def boss_center(self):
        return BOSS_BLIT[0] + 380, BOSS_BLIT[1] + 330

    # ------------------------------------------------------------------
    # Hành động người chơi
    # ------------------------------------------------------------------
    def try_punch(self):
        """Đánh thường bằng động tác giơ một tay lên rồi hạ xuống."""
        if self.punch_cd > 0 or self.block:
            return
        self.punch_cd = PUNCH_COOLDOWN
        self.p_en = min(ENERGY_MAX, self.p_en + NORMAL_RAGE)
        self.punch_anim = 0.25
        self.punch_hand ^= 1
        if self.character.normal_skill_type == "ink":
            r, g, b = colorsys.hsv_to_rgb(random.random(), random.uniform(0.75, 1.0), 1.0)
            col = (int(r * 255), int(g * 255), int(b * 255))
        else:
            col = self.character.accent_color
        px = PLAYER_X + self.p_off
        start = (px + (30 if self.punch_hand else -30), PLAYER_Y - 215)
        bx, by = self.boss_center()
        end = (bx + random.randint(-100, 100), by + random.randint(-30, 80))
        ctrl = (
            (start[0] + end[0]) / 2 + random.randint(-140, 140),
            min(start[1], end[1]) - random.randint(60, 170),
        )
        self.inks.append(
            {
                "s": start, "c": ctrl, "e": end, "t": 0.0, "dur": 0.30,
                "col": col, "r": random.randint(12, 18), "trail": [], "kind": "normal",
            }
        )

    def try_heavy(self):
        if self.heavy_cd > 0 or self.block_active() or self.ulti_anim > 0:
            return
        self.heavy_cd = HEAVY_COOLDOWN
        self.heavy_anim = 0.45
        self.p_en = min(ENERGY_MAX, self.p_en + HEAVY_RAGE)
        bx, by = self.boss_center()
        px = PLAYER_X + self.p_off
        self.inks.append({"s": (px, PLAYER_Y - 220), "c": ((px + bx) / 2, by - 110),
                          "e": (bx, by), "t": 0.0, "dur": 0.42,
                          "col": self.character.accent_color, "r": 26, "trail": [], "kind": "heavy"})

    def damage_boss(self, dmg):
        old_hp = self.boss_hp
        dmg = max(0, int(round(dmg)))
        self.boss_hp = max(0, self.boss_hp - dmg)
        dealt = old_hp - self.boss_hp
        self.damage_dealt += dealt
        self.p_en = min(ENERGY_MAX, self.p_en + dealt * DAMAGE_RAGE_RATE)
        if self.phase == 1 and old_hp > PHASE_2_THRESHOLD >= self.boss_hp:
            self.phase = 2
            self.phase_stun = STUN_DURATION
            self.phase_stun_started = True
            self.phase_hits = 0
            self.phase_heal_reduced = 0
            self.boss_state = "idle"
            self.boss_attack = None

    def cancel_ulti(self):
        if self.ulti_anim <= 0:
            return
        self.ulti_anim = 0.0
        self.ulti_done = True
        self.p_en = min(ENERGY_MAX, max(self.p_en, self.ulti_rage_spent * ULTI_CANCEL_RAGE_MULT))
        self.floater("ULTI BỊ NGẮT — GIỮ 80% NỘ", PLAYER_X + self.p_off, PLAYER_Y - 240, COLORS["gold"], "md")

    def update_inks(self, dt):
        alive = []
        for ink in self.inks:
            ink["t"] += dt
            u = min(1.0, ink["t"] / ink["dur"])
            x = (1 - u) ** 2 * ink["s"][0] + 2 * (1 - u) * u * ink["c"][0] + u * u * ink["e"][0]
            y = (1 - u) ** 2 * ink["s"][1] + 2 * (1 - u) * u * ink["c"][1] + u * u * ink["e"][1]
            ink["pos"] = (x, y)
            ink["trail"].append((x, y))
            ink["trail"] = ink["trail"][-16:]
            if u >= 1.0:
                if self.result is None:
                    self.ink_hit(ink)
            else:
                alive.append(ink)
        self.inks = alive
        for sp in self.splats:
            sp["age"] += dt
        self.splats = [sp for sp in self.splats if sp["age"] < sp["life"]]

    def ink_hit(self, ink):
        x, y = ink["e"]
        col = ink["col"]
        base = self.character.heavy_damage if ink.get("kind") == "heavy" else self.character.punch_damage
        dmg = base * (STUN_BONUS if self.boss_stun > 0 or self.phase_stun > 0 else 1.0)
        dmg = int(round(dmg))
        self.damage_boss(dmg)
        if self.phase_stun > 0:
            self.phase_hits += 1
            self.phase_heal_reduced = min(MAX_HEAL_PHASE_2, self.phase_hits * HEAL_REDUCE_PER_HIT)
        self.boss_flash = 0.08
        self.combo += 1
        self.max_combo = max(self.max_combo, self.combo)
        self.combo_timer = 2.5
        self.impact = [x, y, 0.1]
        self.shake = max(self.shake, 4)
        light = tuple(min(255, c + 90) for c in col)
        self.burst(x, y, 22, [col, light, col], speed=360, life=0.6, size=(3, 9), gravity=500)
        self.floater("-%d" % dmg, x + random.randint(-20, 20), y - 50, (255, 236, 120), "md", 0.7)
        blobs = [(0, 0, random.randint(26, 36))]
        for _ in range(random.randint(10, 15)):
            a = random.uniform(0, math.tau)
            d = random.uniform(30, 95)
            blobs.append((math.cos(a) * d, math.sin(a) * d, random.randint(4, 14)))
        drips = [
            (random.randint(-40, 40), random.randint(15, 70), random.randint(35, 90))
            for _ in range(random.randint(2, 4))
        ]
        if self.character.normal_skill_type == "ink":
            self.splats.append(
                {"x": x, "y": y, "col": col, "blobs": blobs, "drips": drips, "age": 0.0, "life": 1.6}
            )

    def start_ulti(self):
        self.ulti_rage_spent = self.p_en
        self.p_en = 0.0
        self.ulti_anim = 1.3
        self.ulti_done = False
        self.ulti_step = 0
        self.screen_flash = 0.35
        # Chỉ reset chuỗi cử chỉ Ulti, KHÔNG bao giờ dừng/khởi động lại luồng camera
        if self.cam is not None:
            try:
                self.cam.tracker.reset_ulti_sequence()
            except Exception:
                pass
        self.floater("ULTI!", PLAYER_X + self.p_off, PLAYER_Y - 220, COLORS["gold"], "lg", 1.0)

    def do_ulti_hit(self):
        self.ulti_done = True
        dmg = self.character.ulti_damage
        self.damage_boss(dmg)
        self.boss_stun = 0.0 if self.phase_stun > 0 else ULTI_STUN
        self.boss_state = "idle"
        self.boss_timer = 1.6
        self.boss_attack = None
        self.boss_flash = 0.25
        self.screen_flash = 0.85
        self.shake = 26
        self.combo += 5
        self.max_combo = max(self.max_combo, self.combo)
        self.combo_timer = 3.0
        bx, by = self.boss_center()
        self.burst(
            bx, by, 60,
            [(255, 230, 120), (120, 230, 255), (190, 120, 255), (255, 255, 255)],
            speed=600, life=0.85, size=(4, 11), gravity=120,
        )
        self.floater("-%d" % dmg, bx, by - 90, (255, 214, 80), "lg", 1.2)

    # ------------------------------------------------------------------
    # Boss
    # ------------------------------------------------------------------
    def block_active(self):
        return bool(self.block or self.guard or self.t < self.block_until)

    def hurt_player(self, dmg, label_shake):
        if dmg <= 0:
            return
        self.p_hp = max(0, self.p_hp - dmg)
        self.hurt = 0.35
        self.combo = 0
        self.shake = max(self.shake, label_shake)
        self.floater("-%d" % dmg, PLAYER_X + self.p_off, PLAYER_Y - 200, (255, 90, 90), "lg", 0.9)

    def resolve_attack(self, kind):
        base = {"fire": FIRE_DAMAGE, "slam": SLAM_DAMAGE,
                "sweep": SWEEP_DAMAGE, "punch": BOSS_PUNCH_DAMAGE}.get(kind, SLAM_DAMAGE)
        px = PLAYER_X + self.p_off
        if self.ulti_anim > 0:
            self.cancel_ulti()
        if kind == "sweep" and self.duck:
            self.p_en = min(ENERGY_MAX, self.p_en + DODGE_RAGE)
            self.dodges += 1
            self.floater("CÚI NÉ!", px, PLAYER_Y - 220, COLORS["green"], "lg")
            return
        if kind == "fire" and abs(px - self.fire_zone_x) >= FIRE_ZONE_R - 8:
            self.p_en = min(ENERGY_MAX, self.p_en + DODGE_ENERGY)
            self.dodges += 1
            self.floater("NÉ ĐƯỢC!", px, PLAYER_Y - 220, COLORS["cyan"], "lg")
            self.shake = max(self.shake, 4)
            return
        if self.block_active():
            self.p_en = min(ENERGY_MAX, self.p_en + DEFEND_RAGE)
            self.block_flash = 0.30
            if kind == "punch":
                # Đỡ đòn đấm ngang của Boss nhận CHÍNH XÁC 0 sát thương
                self.floater("ĐỠ HOÀN HẢO! (0 ST)", px, PLAYER_Y - 250, COLORS["cyan"], "md")
                self.burst(
                    px, PLAYER_Y - 125, 28,
                    [(120, 240, 255), (255, 255, 255), (255, 224, 110)],
                    speed=340, life=0.45, size=(3, 8), gravity=140,
                )
                self.shake = max(self.shake, 5)
                return
            dmg = int(round(base * (1 - BLOCK_REDUCE)))
            self.floater("CHÉO TAY ĐỠ -70%", px, PLAYER_Y - 250, COLORS["cyan"], "md")
            self.burst(px, PLAYER_Y - 120, 22, [(120, 230, 255), (255, 255, 255)], speed=300, life=0.4)
        else:
            dmg = base
        self.hurt_player(dmg, 28 if kind == "slam" else 12)

    def update_boss(self, dt):
        if self.boss_stun > 0:
            self.boss_stun -= dt
            return
        if self.phase_stun > 0:
            self.phase_stun = max(0.0, self.phase_stun - dt)
            if self.phase_stun <= 0 and self.phase_stun_started:
                heal = max(0, MAX_HEAL_PHASE_2 - self.phase_hits * HEAL_REDUCE_PER_HIT)
                self.boss_hp = min(BOSS_MAX_HP, self.boss_hp + heal)
                self.floater("BOSS HỒI +%d HP" % heal, *self.boss_center(), COLORS["green"], "lg")
                self.phase_stun_started = False
            return
        if self.boss_state == "idle":
            self.boss_timer -= dt
            if self.boss_timer <= 0:
                attacks = ["fire", "slam", "sweep", "punch"]
                self.boss_attack = random.choice(attacks)
                telegraphs = {"fire": FIRE_TELEGRAPH, "slam": SLAM_TELEGRAPH,
                              "sweep": SWEEP_TELEGRAPH, "punch": BOSS_PUNCH_TELEGRAPH}
                self.tele_total = telegraphs[self.boss_attack]
                self.boss_timer = self.tele_total
                self.boss_state = "telegraph"
                if self.boss_attack == "fire":
                    self.fire_zone_x = clamp(PLAYER_X + self.p_off + random.randint(-70, 70), 300, 980)
        elif self.boss_state == "telegraph":
            self.boss_timer -= dt
            if self.boss_timer <= 0:
                self.boss_state = "strike"
                strike_durs = {
                    "punch": BOSS_PUNCH_STRIKE_DUR,
                    "sweep": SWEEP_STRIKE_DUR,
                }
                self.strike_total = strike_durs.get(self.boss_attack, BOSS_STRIKE_DUR)
                self.boss_timer = self.strike_total
                self.resolve_attack(self.boss_attack)
                if self.boss_attack == "fire":
                    self.burst(
                        self.fire_zone_x, PLAYER_Y - 40, 45,
                        [(255, 120, 30), (255, 200, 70), (255, 70, 20)],
                        speed=380, life=0.7, size=(4, 11), gravity=-180,
                    )
                if self.boss_attack == "slam":
                    bx, _by = self.boss_center()
                    self.burst(
                        bx + 110, 600, 40,
                        [(150, 130, 190), (210, 200, 230)],
                        speed=420, life=0.7, gravity=500,
                    )
                    self.shake = max(self.shake, 30)
        elif self.boss_state == "strike":
            self.boss_timer -= dt
            if self.boss_timer <= 0:
                self.boss_state = "idle"
                self.boss_timer = random.uniform(1.8, 3.0) * (0.65 if self.phase >= 2 else 1.0)

    # ------------------------------------------------------------------
    # Update
    # ------------------------------------------------------------------
    def update(self, dt, inp):
        self.t += dt
        self.tick_effects(dt)
        if self.result is not None:
            return self.result

        # Pha đệm 3.5 giây khi Boss xuất hiện để người chơi vào đúng vị trí trước camera
        if self.intro_buffer > 0.0:
            self.intro_buffer = max(0.0, self.intro_buffer - dt)
            self.block = inp["block"]
            self.guard = inp.get("guard", self.block)
            self.duck = bool(inp.get("duck", False))
            return None

        self.elapsed += dt
        self.block = inp["block"]
        self.guard = inp.get("guard", self.block)
        self.duck = bool(inp.get("duck", False))
        self.is_moving = inp["is_moving"]
        self.legs_ok = inp["legs_ok"]
        if self.block:
            self.block_until = self.t + GRACE

        self.punch_cd = max(0.0, self.punch_cd - dt)
        self.heavy_cd = max(0.0, self.heavy_cd - dt)
        self.heavy_anim = max(0.0, self.heavy_anim - dt)
        self.punch_anim = max(0.0, self.punch_anim - dt)
        self.no_energy_cd = max(0.0, self.no_energy_cd - dt)
        if self.combo > 0:
            self.combo_timer -= dt
            if self.combo_timer <= 0:
                self.combo = 0

        if inp.get("ulti_step", 0):
            if self.ulti_step == 0:
                self.ulti_step_deadline = self.t + 3.0
            self.ulti_step = min(3, self.ulti_step + int(inp["ulti_step"]))
            if self.t > self.ulti_step_deadline:
                self.ulti_step = 0
            elif self.ulti_step >= 3 and self.p_en >= ENERGY_MAX:
                self.start_ulti()
                self.ulti_step = 0
        if self.ulti_step and self.t > self.ulti_step_deadline:
            self.ulti_step = 0

        if self.ulti_anim > 0:
            self.ulti_anim -= dt
            if not self.ulti_done and self.ulti_anim <= 0.65:
                self.do_ulti_hit()
        else:
            if inp["ulti"]:
                if self.p_en >= ENERGY_MAX:
                    self.start_ulti()
                elif self.no_energy_cd <= 0:
                    self.floater("CHƯA ĐỦ NĂNG LƯỢNG", PLAYER_X + self.p_off, PLAYER_Y - 230, (255, 200, 120), "md")
                    self.no_energy_cd = 1.5
            for _ in range(inp["punches"]):
                self.try_punch()
            for _ in range(inp.get("heavies", int(bool(inp.get("heavy"))))):
                self.try_heavy()

        target = clamp(
            inp.get("move", 0.0) * MOVE_PIXELS_PER_SW * self.character.move_speed_mul,
            -MAX_MOVE,
            MAX_MOVE,
        )
        self.p_off = lerp(self.p_off, target, min(1.0, dt * 13))

        self.update_boss(dt)
        self.boss_hp_disp = max(self.boss_hp, self.boss_hp_disp - BOSS_MAX_HP * 0.25 * dt)

        if self.boss_hp <= 0:
            self.result = "win"
            self.burst(
                *self.boss_center(), 120,
                [(255, 220, 90), (255, 255, 255), (255, 120, 80)],
                speed=700, life=1.2, size=(4, 12),
            )
        elif self.p_hp <= 0:
            self.result = "lose"
        return self.result

    def safe_now(self):
        return (
            self.boss_attack == "fire"
            and self.boss_state == "telegraph"
            and abs(PLAYER_X + self.p_off - self.fire_zone_x) >= FIRE_ZONE_R - 8
        )

    # ------------------------------------------------------------------
    # Vẽ
    # ------------------------------------------------------------------
    def draw_world(self):
        w = self.world
        w.blit(self.bg, (0, 0))
        if self.phase_stun > 0:
            draw_phase_portal(w, self.t, alpha=105, center=(640, 380))
        bx, by = BOSS_BLIT
        boss = render_boss(
            self.t, self.boss_state, self.boss_attack, self.boss_timer,
            self.tele_total, self.boss_stun, self.boss_flash,
            phase=self.phase, phase_stun=self.phase_stun > 0,
            strike_total=self.strike_total,
        )
        jx = random.randint(-4, 4) if self.boss_flash > 0 else 0
        w.blit(boss, (bx + jx, by))

        fx = self.fx
        fx.fill((0, 0, 0, 0))

        # Vết mực trên Boss
        for sp in self.splats:
            fade = min(1.0, (sp["life"] - sp["age"]) / 0.6)
            alpha = int(235 * clamp(fade, 0, 1))
            c4 = sp["col"] + (alpha,)
            for dx, dy, r in sp["blobs"]:
                pygame.draw.circle(fx, c4, (int(sp["x"] + dx), int(sp["y"] + dy)), r)
            grow = min(1.0, sp["age"] / 0.5)
            for dx, y0, ln in sp["drips"]:
                x0 = int(sp["x"] + dx)
                pygame.draw.line(fx, c4, (x0, int(sp["y"] + y0 * 0.4)), (x0, int(sp["y"] + y0 * 0.4 + ln * grow)), 6)
                pygame.draw.circle(fx, c4, (x0, int(sp["y"] + y0 * 0.4 + ln * grow)), 5)

        px = PLAYER_X + self.p_off
        mouth = (bx + 380, by + 70 + 165)

        # Khè lửa
        if self.boss_state == "strike" and self.boss_attack == "fire":
            sp = 1 - self.boss_timer / max(self.strike_total, 0.1)
            inten = 1.0 if sp < 0.6 else max(0.0, 1 - (sp - 0.6) / 0.4)
            target = (self.fire_zone_x, PLAYER_Y - 70)
            for i in range(70):
                u = i / 69
                x = lerp(mouth[0], target[0], u) + random.uniform(-14, 14) * (0.4 + u)
                y = lerp(mouth[1], target[1], u) + random.uniform(-14, 14) * (0.4 + u)
                r = int((9 + 42 * u) * inten)
                if r > 2:
                    col = random.choice([(255, 120, 30, 120), (255, 190, 60, 130), (255, 70, 20, 110)])
                    pygame.draw.circle(fx, col, (int(x), int(y)), r)
            for _ in range(25):
                u = random.random()
                x = lerp(mouth[0], target[0], u)
                y = lerp(mouth[1], target[1], u)
                pygame.draw.circle(fx, (255, 245, 170, 160), (int(x), int(y)), max(2, int((6 + 16 * u) * inten)))

        # Đấm đất / Quét / Đấm ngang
        if self.boss_state == "strike" and self.boss_attack in ("slam", "sweep", "punch"):
            sp = 1 - self.boss_timer / max(self.strike_total, 0.1)
            cxs, cys = bx + 380 + 110, 598
            for k in range(3):
                r = sp * 1000 - k * 130
                if r > 10:
                    a = int(clamp(220 * (1 - sp), 0, 220))
                    pygame.draw.ellipse(fx, (210, 190, 255, a), (cxs - r, cys - r * 0.2, 2 * r, 0.4 * r), 8)
            pts = [(cxs, cys)]
            rnd = random.Random(3)
            for _ in range(7):
                pts.append((pts[-1][0] + rnd.randint(-70, 40) * 1.5, pts[-1][1] + rnd.randint(15, 30)))
            pygame.draw.lines(fx, (20, 14, 30, 220), False, pts, 5)

        # Ulti
        if self.ulti_anim > 0:
            bxc, byc = self.boss_center()
            ulti_progress = clamp((1.3 - self.ulti_anim) / 1.3, 0.0, 1.0)
            draw_skill_effect(fx, self.character, "ulti",
                              (px, PLAYER_Y - 150), (bxc, byc - 70), ulti_progress, self.t)
            a = int(clamp(self.ulti_anim / 1.3 * 255 * 1.4, 0, 255))
            rr = random.Random(int(self.t * 20))
            for _ in range(22):
                col = rr.choice([(120, 230, 255), (255, 214, 90), (190, 120, 255), (255, 255, 255)])
                p0 = (px + rr.randint(-60, 60), PLAYER_Y - 120 + rr.randint(-40, 40))
                p1 = (bxc + rr.randint(-110, 110), byc + rr.randint(-90, 90))
                pygame.draw.line(fx, col + (a,), p0, p1, rr.randint(3, 9))
            if self.ulti_anim > 0.65:
                glow_circle(fx, (int(px), PLAYER_Y - 130), int(60 + 90 * (1.3 - self.ulti_anim)), (255, 220, 120, 90))

        draw_fire_zone(
            w, self.t, self.boss_attack, self.boss_state, self.boss_timer,
            self.tele_total, self.boss_stun, self.fire_zone_x, self.p_off,
        )

        # Nhân vật
        sprite = render_player(
            self.character,
            t=self.t,
            block=self.block,
            ulti_anim=self.ulti_anim,
            punch_anim=self.punch_anim,
            punch_hand=self.punch_hand,
            hurt=self.hurt,
            is_moving=self.is_moving,
            facing_front=False,
            duck=self.duck,
            guard=self.guard,
            heavy_anim=self.heavy_anim,
        )
        shadow = pygame.Surface((120, 30), pygame.SRCALPHA)
        pygame.draw.ellipse(shadow, (0, 0, 0, 110), (0, 0, 120, 30))
        w.blit(shadow, (px - 60, PLAYER_Y - 16))
        w.blit(sprite, (px - 130, PLAYER_Y - 285))

        w.blit(fx, (0, 0))

        # Vệt mực đang bay
        for ink in self.inks:
            tr = ink["trail"]
            n = len(tr)
            light = tuple(min(255, c + 80) for c in ink["col"])
            u = min(1.0, ink["t"] / ink["dur"])
            if ink.get("kind") in ("normal", "heavy"):
                draw_skill_effect(w, self.character, ink["kind"], ink["s"], ink["e"], u, self.t)
                continue
            for i, (x, y) in enumerate(tr):
                r = max(2, int(ink["r"] * (i + 1) / n))
                pygame.draw.circle(
                    w, ink["col"] if i % 2 == 0 else light,
                    (int(x + random.uniform(-2, 2)), int(y + random.uniform(-2, 2))), r,
                )
            if "pos" in ink:
                hx, hy = ink["pos"]
                pygame.draw.circle(w, ink["col"], (int(hx), int(hy)), ink["r"] + 3)
                pygame.draw.circle(w, (255, 255, 255), (int(hx) - 4, int(hy) - 4), 4)

        if self.impact:
            x, y, tm = self.impact
            r = 34 + (0.12 - tm) * 300
            pygame.draw.polygon(w, (255, 240, 120), star_points(x, y, r, n=8, inner=0.4, rot=self.t * 6))
            pygame.draw.polygon(w, (255, 255, 255), star_points(x, y, r * 0.55, n=8, inner=0.4, rot=-self.t * 6))

        for p in self.particles:
            k = p[4] / p[5]
            pygame.draw.circle(w, p[6], (int(p[0]), int(p[1])), max(1, int(p[7] * k)))

        for f in self.floaters:
            font = self.fonts.get(f[6], self.fonts["md"])
            draw_text(w, f[0], font, f[5], (f[1], f[2]), "center", outline=(20, 14, 30), ow=3)

    def draw_bars(self, s):
        # Thanh máu Boss
        bx, by, bw, bh = 320, 24, 640, 26
        r = clamp(self.boss_hp / BOSS_MAX_HP, 0, 1)
        rd = clamp(self.boss_hp_disp / BOSS_MAX_HP, 0, 1)
        pygame.draw.rect(s, (40, 8, 12), (bx, by, bw, bh), border_radius=6)
        pygame.draw.rect(s, (238, 202, 70), (bx, by, int(bw * rd), bh), border_radius=6)
        pygame.draw.rect(s, (214, 52, 40), (bx, by, int(bw * r), bh), border_radius=6)
        pygame.draw.rect(s, (96, 84, 108), (bx - 4, by - 4, bw + 8, bh + 8), 3, border_radius=8)
        draw_text(s, "%d / %d" % (self.boss_hp, BOSS_MAX_HP), self.fonts["xs"], (255, 245, 240), (640, by + 13), "center")

        draw_panel(s, (460, 60, 360, 38), (26, 20, 36, 220), (96, 84, 108), bw=2, radius=10)
        draw_text(s, "NGHÊ VƯƠNG - HẮC ÁM", self.fonts["md"], (235, 235, 245), (640, 79), "center")

        # Thanh máu + năng lượng người chơi
        hx, hy = 500, 658
        pygame.draw.rect(s, (10, 24, 14), (hx, hy, 280, 16), border_radius=8)
        pygame.draw.rect(s, (58, 210, 90), (hx, hy, int(280 * clamp(self.p_hp / self.p_max_hp, 0, 1)), 16), border_radius=8)
        pygame.draw.rect(s, (200, 220, 200), (hx, hy, 280, 16), 2, border_radius=8)
        ex, ey = 500, 680
        pygame.draw.rect(s, (34, 26, 6), (ex, ey, 280, 12), border_radius=6)
        full = self.p_en >= ENERGY_MAX
        ecol = (255, 238, 90) if (full and int(self.t * 4) % 2 == 0) else (240, 196, 40)
        pygame.draw.rect(s, ecol, (ex, ey, int(280 * clamp(self.p_en / ENERGY_MAX, 0, 1)), 12), border_radius=6)
        pygame.draw.rect(s, (230, 215, 160), (ex, ey, 280, 12), 2, border_radius=6)
        draw_text(s, "MÁU %d/%d" % (self.p_hp, self.p_max_hp), self.fonts["xs"], (210, 255, 220), (hx - 10, hy + 8), "midright")
        draw_text(s, "ULTI SẴN SÀNG!" if full else "NĂNG LƯỢNG", self.fonts["xs"], (255, 240, 150), (ex - 10, ey + 6), "midright")
        draw_text(s, "Thời gian: %.1fs" % self.elapsed, self.fonts["xs"], (210, 205, 230), (hx + 292, hy + 14), "midleft")

    def draw_hud(self, s, mouse_pos):
        self.draw_bars(s)
        self.btn_help.draw(s, mouse_pos)
        self.btn_menu.draw(s, mouse_pos)
        self.btn_sim_win.draw(s, mouse_pos)
        self.btn_sim_lose.draw(s, mouse_pos)
        draw_ulti_combo_hud(s, self.fonts, self.ulti_step,
                            rage_full=self.p_en >= ENERGY_MAX, t=self.t, pos=(640, 614))
        draw_phase_stun_hud(s, self.fonts, self.phase_stun, STUN_DURATION,
                            self.phase_hits, self.phase_heal_reduced, MAX_HEAL_PHASE_2,
                            self.t, pos=(640, 150))

        # Cảnh báo đòn Boss
        if self.boss_state == "telegraph" and self.boss_stun <= 0:
            if self.boss_attack == "fire":
                msg, sub, col = "BOSS KHÈ LỬA!", "BƯỚC CHÂN RA KHỎI VÒNG LỬA (hoặc CHÉO TAY THỦ)", (255, 150, 60)
            elif self.boss_attack == "sweep":
                msg, sub, col = "BOSS QUÉT NGANG!", "CÚI NGƯỜI ĐỂ NÉ HOẶC CHÉO TAY THỦ", (110, 210, 255)
            elif self.boss_attack == "punch":
                msg, sub, col = "BOSS ĐẤM NGANG!", "CHÉO TAY TRƯỚC NGỰC ĐỂ ĐỠ (0 ST)", (255, 110, 110)
            else:
                msg, sub, col = "BOSS ĐẤM ĐẤT!", "KHÔNG THỂ NÉ — ĐẶT CHÉO TAY TRƯỚC NGỰC ĐỂ THỦ (-70%)", (190, 140, 255)
            c_txt = col if int(self.t * 8) % 2 == 0 else (255, 255, 255)
            draw_text(s, msg, self.fonts["lg"], c_txt, (640, 140), "center", outline=(20, 10, 30), ow=3)
            draw_text(s, sub, self.fonts["sm"], (255, 240, 220), (640, 176), "center", outline=(20, 10, 30))
            pr = 1 - self.boss_timer / self.tele_total
            pygame.draw.rect(s, (30, 20, 40), (540, 194, 200, 8), border_radius=4)
            pygame.draw.rect(s, col, (540, 194, int(200 * pr), 8), border_radius=4)

        # Combo & Stun
        if self.combo >= 2:
            draw_text(s, "COMBO", self.fonts["md"], (255, 200, 70), (1080, 290), "center", outline=(30, 14, 4), ow=3)
            draw_text(s, "x%d" % self.combo, self.fonts["big"], (255, 140, 30), (1080, 340), "center", outline=(30, 14, 4), ow=4)
        if self.boss_stun > 0:
            draw_text(s, "CHOÁNG!", self.fonts["big"], (255, 220, 60), (1080, 235), "center", outline=(30, 14, 4), ow=4)

        # Preview camera (trên-trái) — tách biệt hoàn toàn khỏi hiệu ứng Ulti để không bị treo/mất hình
        pygame.draw.rect(s, (10, 10, 18), (6, 6, PREVIEW_W + 8, PREVIEW_H + 8), border_radius=8)
        arr = None
        if self.cam:
            try:
                arr = self.cam.get_preview()
            except Exception:
                arr = None
        if arr is not None:
            try:
                surf = pygame.image.frombuffer(arr.tobytes(), (PREVIEW_W, PREVIEW_H), "RGB")
                self._last_cam_surf = surf
            except Exception:
                surf = self._last_cam_surf
        else:
            surf = self._last_cam_surf
        if surf is not None:
            s.blit(surf, (10, 10))
        else:
            if self.keyboard_only:
                msg = "Chế độ bàn phím (không dùng camera)"
            elif self.cam and self.cam.error:
                msg = "LỖI: " + self.cam.error
            else:
                msg = self.cam.status if self.cam else ""
            draw_wrapped(
                s, msg, self.fonts["xs"],
                (255, 200, 150) if (self.cam and self.cam.error) else (200, 200, 210),
                10 + PREVIEW_W // 2, 28, 34, 18,
            )
        border_cam = COLORS["orange"] if self.is_moving else (110, 100, 140)
        pygame.draw.rect(s, border_cam, (6, 6, PREVIEW_W + 8, PREVIEW_H + 8), 2, border_radius=8)

        # Thanh trạng thái Tracking Chân (phục vụ di chuyển / né)
        pill_rect = pygame.Rect(8, 222, PREVIEW_W + 4, 28)
        if self.is_moving:
            pygame.draw.rect(s, (78, 42, 16), pill_rect, border_radius=7)
            pygame.draw.rect(s, COLORS["orange"], pill_rect, 2, border_radius=7)
            draw_text(s, "DI CHUYỂN — VẪN ĐÁNH ĐƯỢC", self.fonts["xs"], COLORS["orange"], pill_rect.center, "center")
        else:
            pygame.draw.rect(s, (16, 56, 36), pill_rect, border_radius=7)
            pygame.draw.rect(s, COLORS["green"], pill_rect, 2, border_radius=7)
            lbl = "ĐÃ NHẬN CHÂN — SẴN SÀNG NÉ" if (self.legs_ok or self.keyboard_only) else "CẦN THẤY CHÂN ĐỂ NÉ"
            draw_text(s, lbl, self.fonts["xs"], COLORS["green"], pill_rect.center, "center")

        # 4 chip động tác
        chips = [
            ("ĐÁNH", self.punch_anim > 0, COLORS["gold"], False),
            ("THỦ (X)", self.block, COLORS["cyan"], False),
            ("NÉ AN TOÀN", self.safe_now(), COLORS["green"], False),
            ("ULTI", self.ulti_anim > 0 or self.p_en >= ENERGY_MAX, (255, 150, 230), False),
        ]
        for i, (name, on, col, locked) in enumerate(chips):
            x = 10 + (i % 2) * 142
            y = 258 + (i // 2) * 38
            bg = col if on else ((48, 28, 32) if locked else (34, 30, 48))
            fg = (20, 16, 28) if on else ((220, 130, 110) if locked else (160, 155, 180))
            pygame.draw.rect(s, bg, (x, y, 134, 32), border_radius=8)
            pygame.draw.rect(s, (110, 100, 140), (x, y, 134, 32), 2, border_radius=8)
            draw_text(s, name, self.fonts["xs"], fg, (x + 67, y + 16), "center")

        if not self.keyboard_only and self.cam and not self.cam.tracker.present:
            draw_text(s, "Không thấy người chơi!", self.fonts["sm"], (255, 120, 120), (10, 338), outline=(20, 10, 20))
        if self.show_debug:
            self.draw_debug(s)

        # Lớp đếm ngược 3.5s khi Boss xuất hiện kèm vòng tròn tiến trình & gợi ý tư thế
        if self.intro_buffer > 0.0:
            ov = pygame.Surface((W, H), pygame.SRCALPHA)
            ov.fill((8, 6, 18, 172))
            s.blit(ov, (0, 0))
            cx, cy, rad = W // 2, H // 2 - 20, 74
            draw_text(s, "NGHÊ VƯƠNG XUẤT HIỆN!", self.fonts["big"], COLORS["orange"], (cx, cy - 122), "center", outline=(30, 8, 8), ow=4)
            pygame.draw.circle(s, (30, 24, 48), (cx, cy), rad)
            pygame.draw.circle(s, (75, 68, 106), (cx, cy), rad, 10)
            prog = clamp(self.intro_buffer / max(0.1, BOSS_INTRO_BUFFER), 0.0, 1.0)
            arc_rect = pygame.Rect(cx - rad, cy - rad, rad * 2, rad * 2)
            pygame.draw.arc(s, COLORS["gold"], arc_rect, math.pi / 2, math.pi / 2 + math.tau * prog, 10)
            draw_text(s, "%.1f" % self.intro_buffer, self.fonts["huge"], COLORS["gold"], (cx, cy), "center", outline=(30, 16, 4), ow=3)
            draw_text(
                s,
                "Hãy đứng vào giữa khung hình camera và chuẩn bị tư thế!",
                self.fonts["md"],
                (255, 244, 208),
                (cx, cy + 114),
                "center",
                outline=(12, 8, 22),
                ow=2,
            )
            draw_text(
                s,
                "Mẹo: Chéo tay trước ngực [K] để đỡ hoàn hảo (0 ST) đòn Boss đấm ngang!",
                self.fonts["sm"],
                COLORS["cyan"],
                (cx, cy + 150),
                "center",
            )
        elif self.elapsed < 6.0 and self.boss_state == "idle":
            hint_r = pygame.Rect(W // 2 - 275, H - 150, 550, 32)
            draw_panel(s, hint_r, (14, 12, 28, 210), COLORS["gold_dark"], bw=1, radius=16)
            draw_text(s, "Hãy đứng vào giữa khung hình camera — Giơ 1 tay đánh, chéo tay đỡ 0 ST!", self.fonts["xs"], COLORS["gold"], hint_r.center, "center")

        # Bảng hướng dẫn thu gọn góc phải dưới
        draw_panel(s, (W - 392, H - 138, 382, 128), (12, 10, 24, 175), (85, 76, 120), bw=1, radius=10)
        lines = [
            ("Giơ 1 tay lên rồi hạ xuống", "ĐÁNH THƯỜNG (+4 Nộ)"),
            ("Giơ 2 tay rồi vung/hạ cùng lúc", "HEAVY (+10 Nộ, hồi chiêu 2,5s)"),
            ("Bắt chéo tay / cúi người", "THỦ / NÉ ĐÒN QUÉT"),
            ("Vỗ tay → giơ cao → hạ xuống", "ULTI khi đầy Nộ (chuỗi trong 3s)"),
        ]
        for i, (a, b) in enumerate(lines):
            draw_text(s, a, self.fonts["xs"], (235, 235, 245), (W - 382, H - 130 + i * 30))
            draw_text(s, b, self.fonts["xs"], COLORS["gold"], (W - 382, H - 130 + i * 30 + 14))
        draw_text(
            s,
            "Phím: J đánh | K thủ | A/D di chuyển | U ulti | H hướng dẫn | C hiệu chỉnh | F1 debug | R chơi lại",
            self.fonts["xs"],
            (190, 190, 205),
            (10, H - 22),
        )

    def draw_debug(self, s):
        lines = []
        if self.cam:
            lines.append("FPS cam frames: %d | %s" % (self.cam.frames, self.cam.status))
            d = self.cam.tracker.debug
            lines.append("thấy người: %s | thấy hông: %s | thấy chân: %s" % (
                self.cam.tracker.present, self.cam.tracker.hips_ok, self.cam.tracker.legs_ok
            ))
            if d:
                lines.append("di chuyển: %s (leg=%.2f step=%.2f body=%.2f)" % (
                    d["is_moving"], d["leg_speed"], d["foot_step_speed"], d["body_speed"]
                ))
                lines.append("dịch ngang: %.2f sw -> %+d px" % (
                    d["move"], int(clamp(d["move"] * MOVE_PIXELS_PER_SW, -MAX_MOVE, MAX_MOVE))
                ))
                lines.append("chéo tay ngực: %s (forearm_X=%s) | rtl=%.2f rtr=%.2f" % (
                    d["block_pose"], d["forearms_crossed"], d["rtl"], d["rtr"]
                ))
                lines.append("tay giơ: L=%s R=%s | ulti=%s" % (d["up_L"], d["up_R"], d["ulti_pose"]))
        for i, t in enumerate(lines):
            draw_text(s, t, self.fonts["xs"], (255, 255, 120), (10, 360 + i * 18), outline=(0, 0, 0), ow=1)

    def draw(self, screen, mouse_pos):
        self.draw_world()
        screen.fill((0, 0, 0))
        ox = oy = 0
        if self.shake > 0:
            ox = random.randint(-int(self.shake), int(self.shake))
            oy = random.randint(-int(self.shake), int(self.shake))
        screen.blit(self.world, (ox, oy))
        if self.block_flash > 0:
            self._block_flash_surf.set_alpha(int(95 * clamp(self.block_flash / 0.30, 0, 1)))
            screen.blit(self._block_flash_surf, (0, 0))
        if self.screen_flash > 0:
            self._flash_surf.set_alpha(int(210 * clamp(self.screen_flash, 0, 1)))
            screen.blit(self._flash_surf, (0, 0))
        self.draw_hud(screen, mouse_pos)
