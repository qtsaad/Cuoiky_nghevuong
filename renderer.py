# -*- coding: utf-8 -*-
"""Vẽ nền sân đấu, Boss Nghê Vương, nhân vật người chơi và vòng lửa."""

import math
import os
import random

import pygame

from config import ASSETS_DIR, BASE_DIR, FIRE_ZONE_R, H, MAX_HEAL_PHASE_2, PLAYER_X, PLAYER_Y, STUN_DURATION, W
from ui_components import clamp, draw_panel, draw_text, glow_circle, lerp, star_points


_ART_CACHE = {}
_SCALED_ART_CACHE = {}


def _load_game_art(name):
    if name not in _ART_CACHE:
        candidates = (
            os.path.join(ASSETS_DIR, "game_art", name),
            os.path.join(BASE_DIR, name),
        )
        loaded = None
        for path in candidates:
            if os.path.isfile(path):
                try:
                    loaded = pygame.image.load(path)
                    break
                except (pygame.error, OSError):
                    continue
        _ART_CACHE[name] = loaded
    return _ART_CACHE[name]


def _fit_game_art(name, bounds):
    key = (name, tuple(bounds))
    if key not in _SCALED_ART_CACHE:
        image = _load_game_art(name)
        if image is None:
            return None
        iw, ih = image.get_size()
        scale = min(bounds[0] / max(1, iw), bounds[1] / max(1, ih))
        size = (max(1, int(iw * scale)), max(1, int(ih * scale)))
        _SCALED_ART_CACHE[key] = pygame.transform.smoothscale(image, size)
    return _SCALED_ART_CACHE[key]


def draw_phase_portal(surface, t=0.0, alpha=100, center=(640, 370)):
    art = _fit_game_art("phase_portal.png", (620, 360))
    if art is None:
        return
    art.set_alpha(int(clamp(alpha + 12 * math.sin(t * 5), 0, 180)))
    surface.blit(art, art.get_rect(center=center))


def build_background():
    art = _load_game_art("arena_back.png")
    if art is not None:
        return pygame.transform.smoothscale(art, (W, H))
    bg = pygame.Surface((W, H))
    for y in range(H):
        k = y / H
        pygame.draw.line(
            bg,
            (int(22 + 30 * k), int(18 + 22 * k), int(46 + 40 * k)),
            (0, y),
            (W, y),
        )
    rnd = random.Random(7)
    for x in range(-40, W + 60, 90):
        for _ in range(4):
            pygame.draw.circle(
                bg,
                (20, 26, 44),
                (x + rnd.randint(-30, 30), rnd.randint(110, 240)),
                rnd.randint(45, 80),
            )
    # Tường & cổng đình
    pygame.draw.rect(bg, (98, 52, 72), (150, 250, 980, 200))
    pygame.draw.rect(bg, (70, 36, 56), (150, 250, 980, 14))
    pygame.draw.polygon(bg, (120, 50, 60), [(400, 215), (880, 215), (840, 150), (440, 150)])
    pygame.draw.polygon(bg, (90, 36, 48), [(400, 215), (880, 215), (880, 228), (400, 228)])
    pygame.draw.rect(bg, (38, 28, 52), (550, 260, 180, 190))
    pygame.draw.rect(bg, (150, 150, 172), (500, 228, 50, 222))
    pygame.draw.rect(bg, (150, 150, 172), (730, 228, 50, 222))
    # Hai mái đình hai bên
    pygame.draw.rect(bg, (84, 42, 60), (0, 300, 150, 150))
    pygame.draw.polygon(bg, (130, 50, 60), [(0, 235), (225, 305), (0, 312)])
    pygame.draw.rect(bg, (84, 42, 60), (W - 150, 300, 150, 150))
    pygame.draw.polygon(bg, (130, 50, 60), [(W, 235), (W - 225, 305), (W, 312)])
    # Sân gạch
    pygame.draw.rect(bg, (62, 54, 96), (0, 450, W, H - 450))
    for y in (450, 470, 497, 533, 582, 646, 720):
        pygame.draw.line(bg, (44, 38, 72), (0, y), (W, y), 2)
    for i in range(-14, 15):
        pygame.draw.line(bg, (44, 38, 72), (640 + i * 34, 450), (640 + i * 150, H), 2)
    # Tối dần ở mép dưới để nổi HUD
    shade = pygame.Surface((W, 120), pygame.SRCALPHA)
    for i in range(120):
        pygame.draw.line(shade, (0, 0, 0, int(110 * i / 120)), (0, i), (W, i))
    bg.blit(shade, (0, H - 120))
    return bg


def _draw_limb_block(surf, p1, p2, w1, w2, color, border_color=None, joint_color=None):
    """Vẽ đoạn chi hình khối khớp nối (articulated geometric block) giữa hai điểm khớp p1, p2."""
    x1, y1 = float(p1[0]), float(p1[1])
    x2, y2 = float(p2[0]), float(p2[1])
    dx, dy = x2 - x1, y2 - y1
    dist = math.hypot(dx, dy)
    if dist < 1e-3:
        pygame.draw.circle(surf, color, (int(x1), int(y1)), max(2, int(w1 * 0.5)))
        return
    nx, ny = -dy / dist, dx / dist
    r1, r2 = w1 * 0.5, w2 * 0.5
    pts = [
        (x1 + nx * r1, y1 + ny * r1),
        (x2 + nx * r2, y2 + ny * r2),
        (x2 - nx * r2, y2 - ny * r2),
        (x1 - nx * r1, y1 - ny * r1),
    ]
    pygame.draw.polygon(surf, color, pts)
    if border_color is not None:
        pygame.draw.polygon(surf, border_color, pts, 2)
    pygame.draw.circle(surf, joint_color or color, (int(x1), int(y1)), max(2, int(r1)))
    pygame.draw.circle(surf, joint_color or color, (int(x2), int(y2)), max(2, int(r2)))
    if border_color is not None:
        pygame.draw.circle(surf, border_color, (int(x1), int(y1)), max(2, int(r1)), 2)
        pygame.draw.circle(surf, border_color, (int(x2), int(y2)), max(2, int(r2)), 2)


def render_boss(
    t,
    boss_state,
    boss_attack,
    boss_timer,
    tele_total,
    boss_stun,
    boss_flash,
    phase=1,
    phase_stun=False,
    strike_total=0.7,
):
    """Vẽ Boss Nghê Vương dạng khối hình học có khớp nối (Rigged Stickman / Geometric Rig)."""
    S = pygame.Surface((760, 620), pygame.SRCALPHA)
    stunned = boss_stun > 0 or phase_stun
    if stunned:
        art_key = "boss_stunned.png"
    elif boss_state == "strike" and boss_attack == "fire":
        art_key = "boss_fire.png"
    elif boss_state == "strike" and boss_attack == "sweep":
        art_key = "boss_sweep.png"
    elif phase >= 2:
        art_key = "boss_phase2.png"
    else:
        art_key = "boss_idle.png"
    art = _fit_game_art(art_key, (720, 620))
    if art is not None:
        if phase >= 2 and not stunned:
            glow_circle(S, (380, 318), 290, (144, 54, 210, 28))
        S.blit(art, art.get_rect(center=(380, 320)))
        if boss_state == "telegraph" and boss_attack == "fire":
            charge = clamp(1.0 - boss_timer / max(tele_total, 1e-3), 0.0, 1.0)
            glow_circle(S, (380, 165), int(24 + 38 * charge), (255, 96, 24, int(45 + 100 * charge)))
        if boss_flash > 0:
            flash = pygame.Surface(S.get_size(), pygame.SRCALPHA)
            flash.fill((255, 230, 190, int(100 * clamp(boss_flash / 0.25, 0.0, 1.0))))
            S.blit(flash, (0, 0), special_flags=pygame.BLEND_RGBA_ADD)
        return S
    cx = 380
    bob = math.sin(t * 2.0) * 6
    stun = boss_stun > 0 or phase_stun
    prog = clamp(1.0 - boss_timer / max(tele_total, 1e-3), 0.0, 1.0) if boss_state == "telegraph" else 0.0

    # Các khớp cơ bản của Boss
    hips_y = 445 + bob
    torso_top_y = 248 + bob
    head_dx = 0.0
    head_dy = 0.0
    mouth_open = 0.0
    red_arms_glow = False
    sweep_trail = False

    l_sh = [cx - 165, 272 + bob]
    r_sh = [cx + 165, 272 + bob]
    l_el = [cx - 245, 355 + bob]
    r_el = [cx + 245, 355 + bob]
    l_hand = [cx - 285, 430 + bob]
    r_hand = [cx + 285, 430 + bob]

    l_hip = [cx - 95, hips_y + 10]
    r_hip = [cx + 95, hips_y + 10]
    l_knee = [cx - 125, 515 + bob * 0.5]
    r_knee = [cx + 125, 515 + bob * 0.5]
    l_foot = [cx - 142, 582]
    r_foot = [cx + 142, 582]

    if stun:
        # Choáng chuyển pha / choáng Ulti: gục đầu xuống, vai rũ, sao xoay quanh đầu
        sway = math.sin(t * 4.5) * 8
        head_dx = sway
        head_dy = 64
        torso_top_y += 28
        l_sh[1] += 26
        r_sh[1] += 26
        l_el = [cx - 205 + sway * 0.4, 410 + bob]
        r_el = [cx + 205 + sway * 0.4, 410 + bob]
        l_hand = [cx - 185 + sway * 0.6, 515 + bob]
        r_hand = [cx + 185 + sway * 0.6, 515 + bob]
    elif boss_state == "telegraph":
        if boss_attack in ("punch", "normal"):
            # Giơ 1 tay lên chuẩn bị đấm thường
            k = 1.0 - (1.0 - prog) ** 2
            r_el = [lerp(cx + 245, cx + 230, k), lerp(355 + bob, 185, k)]
            r_hand = [lerp(cx + 285, cx + 195, k), lerp(430 + bob, 82, k)]
        elif boss_attack in ("slam", "special_slam"):
            # Giơ CẢ HAI TAY phát sáng đỏ (Special Slam)
            red_arms_glow = True
            k = 1.0 - (1.0 - prog) ** 3
            l_el = [lerp(cx - 245, cx - 200, k), lerp(355 + bob, 165, k)]
            r_el = [lerp(cx + 245, cx + 200, k), lerp(355 + bob, 165, k)]
            l_hand = [lerp(cx - 285, cx - 155, k), lerp(430 + bob, 62, k)]
            r_hand = [lerp(cx + 285, cx + 155, k), lerp(430 + bob, 62, k)]
        elif boss_attack in ("sweep", "wide_swing"):
            # Vung ngang 1 tay rộng ra bên phải chuẩn bị quét ngang
            k = 1.0 - (1.0 - prog) ** 2
            r_el = [lerp(cx + 245, cx + 265, k), lerp(355 + bob, 272 + bob, k)]
            r_hand = [lerp(cx + 285, cx + 345, k), lerp(430 + bob, 268 + bob, k)]
        elif boss_attack == "fire":
            mouth_open = prog
            head_dy = -18 * prog
    elif boss_state == "strike":
        sp = clamp(1.0 - boss_timer / max(strike_total, 0.1), 0.0, 1.0)
        if boss_attack in ("punch", "normal"):
            if sp < 0.25:
                k = sp / 0.25
                r_el = [lerp(cx + 230, cx + 155, k), lerp(185, 295, k)]
                r_hand = [lerp(cx + 195, cx + 95, k), lerp(82, 465, k)]
            elif sp < 0.65:
                r_el = [cx + 155, 295]
                r_hand = [cx + 95, 465]
            else:
                k = (sp - 0.65) / 0.35
                r_el = [lerp(cx + 155, cx + 245, k), lerp(295, 355 + bob, k)]
                r_hand = [lerp(cx + 95, cx + 285, k), lerp(465, 430 + bob, k)]
        elif boss_attack in ("slam", "special_slam"):
            red_arms_glow = True
            if sp < 0.22:
                k = sp / 0.22
                l_el = [lerp(cx - 200, cx - 150, k), lerp(165, 345, k)]
                r_el = [lerp(cx + 200, cx + 150, k), lerp(165, 345, k)]
                l_hand = [lerp(cx - 155, cx - 125, k), lerp(62, 528, k)]
                r_hand = [lerp(cx + 155, cx + 125, k), lerp(62, 528, k)]
            elif sp < 0.65:
                l_el, r_el = [cx - 150, 345], [cx + 150, 345]
                l_hand, r_hand = [cx - 125, 528], [cx + 125, 528]
            else:
                k = (sp - 0.65) / 0.35
                l_el = [lerp(cx - 150, cx - 245, k), lerp(345, 355 + bob, k)]
                r_el = [lerp(cx + 150, cx + 245, k), lerp(345, 355 + bob, k)]
                l_hand = [lerp(cx - 125, cx - 285, k), lerp(528, 430 + bob, k)]
                r_hand = [lerp(cx + 125, cx + 285, k), lerp(528, 430 + bob, k)]
        elif boss_attack in ("sweep", "wide_swing"):
            sweep_trail = True
            if sp < 0.35:
                k = sp / 0.35
                hx_ = lerp(cx + 345, cx - 325, k)
                hy_ = 285 + math.sin(k * math.pi) * 45
                r_el = [(r_sh[0] + hx_) * 0.5, (r_sh[1] + hy_) * 0.5 + 15]
                r_hand = [hx_, hy_]
            elif sp < 0.7:
                r_el = [cx - 110, 305]
                r_hand = [cx - 325, 285]
            else:
                k = (sp - 0.7) / 0.3
                r_el = [lerp(cx - 110, cx + 245, k), lerp(305, 355 + bob, k)]
                r_hand = [lerp(cx - 325, cx + 285, k), lerp(285, 430 + bob, k)]
        elif boss_attack == "fire":
            mouth_open = 1.0
            head_dy = -18

    body = (42, 26, 44) if phase >= 2 else (30, 30, 42)
    edge = (170, 56, 76) if phase >= 2 else (78, 70, 108)
    joint_col = (95, 86, 130)

    # Vệt quét ngang khi ra đòn sweep
    if sweep_trail:
        pygame.draw.arc(S, (255, 160, 70, 190), (cx - 340, 220, 680, 150), math.pi * 0.05, math.pi * 0.95, 14)

    # Chân (Hips -> Knees -> Feet)
    _draw_limb_block(S, l_hip, l_knee, 52, 42, body, edge, joint_col)
    _draw_limb_block(S, l_knee, l_foot, 42, 36, body, edge, joint_col)
    _draw_limb_block(S, r_hip, r_knee, 52, 42, body, edge, joint_col)
    _draw_limb_block(S, r_knee, r_foot, 42, 36, body, edge, joint_col)

    # Thân hình khối (Torso + Hips)
    torso_pts = [
        (cx - 165, torso_top_y),
        (cx + 165, torso_top_y),
        (cx + 120, hips_y + 14),
        (cx - 120, hips_y + 14),
    ]
    pygame.draw.polygon(S, body, torso_pts)
    pygame.draw.polygon(S, edge, torso_pts, 4)
    # Đai giáp ngực
    pygame.draw.line(S, (160, 128, 56), (cx - 125, torso_top_y + 65), (cx + 125, torso_top_y + 65), 6)

    # Tay (Shoulders -> Elbows -> Hands)
    arm_col = (145, 32, 36) if red_arms_glow else body
    arm_edge = (255, 76, 62) if red_arms_glow else edge
    arm_joint = (255, 110, 80) if red_arms_glow else joint_col
    for side, sh, el, hand in ((-1, l_sh, l_el, l_hand), (1, r_sh, r_el, r_hand)):
        if red_arms_glow:
            pulse_r = int(76 + 10 * math.sin(t * 16))
            glow_circle(S, (int(hand[0]), int(hand[1])), pulse_r, (255, 50, 40, 110))
        _draw_limb_block(S, sh, el, 64, 52, arm_col, arm_edge, arm_joint)
        _draw_limb_block(S, el, hand, 52, 44, arm_col, arm_edge, arm_joint)
        fc = (int(hand[0]), int(hand[1]))
        pygame.draw.circle(S, arm_col, fc, 48)
        pygame.draw.circle(S, arm_edge, fc, 48, 4)
        for k in (-1, 0, 1):
            pygame.draw.circle(S, (255, 160, 120) if red_arms_glow else (52, 52, 70), (fc[0] + k * 18, fc[1] + 24), 10)

    # Vòng cổ vàng
    for i in range(11):
        a = math.pi * (0.1 + 0.8 * i / 10)
        pygame.draw.circle(
            S,
            (180, 142, 62),
            (int(cx + math.cos(a) * 118), int(torso_top_y + 8 + math.sin(a) * 32)),
            12,
        )

    # Đầu & Bờm
    hcx = cx + head_dx
    hy = 68 + bob + head_dy
    hc = (hcx, hy + 96)
    for i in range(15):
        a = math.pi * (1.0 + i / 14)
        tip = (hc[0] + math.cos(a) * 168, hc[1] + math.sin(a) * 142)
        b1 = (hc[0] + math.cos(a - 0.14) * 100, hc[1] + math.sin(a - 0.14) * 90)
        b2 = (hc[0] + math.cos(a + 0.14) * 100, hc[1] + math.sin(a + 0.14) * 90)
        pygame.draw.polygon(S, (24, 24, 36), [b1, tip, b2])
    pygame.draw.ellipse(S, (38, 38, 52), (hcx - 112, hy, 224, 198))
    pygame.draw.ellipse(S, edge, (hcx - 112, hy, 224, 198), 3)
    pygame.draw.circle(S, (38, 38, 52), (int(hcx - 95), int(hy + 18)), 26)
    pygame.draw.circle(S, (38, 38, 52), (int(hcx + 95), int(hy + 18)), 26)

    # Mắt
    for sgn in (-1, 1):
        ex, ey = int(hcx + sgn * 46), int(hy + 80)
        if stun:
            pygame.draw.circle(S, (240, 240, 240), (ex, ey), 21)
            for r in (17, 11, 5):
                pygame.draw.circle(S, (30, 30, 40), (ex, ey), r, 3)
        else:
            pygame.draw.circle(S, (255, 244, 200), (ex, ey), 18)
            pygame.draw.circle(S, (220, 50, 30), (ex, ey), 9)
            pygame.draw.line(S, (14, 14, 22), (ex - sgn * 25, ey - 12), (ex + sgn * 19, ey - 21), 7)

    # Mõm
    pygame.draw.ellipse(S, (50, 50, 66), (hcx - 56, hy + 106, 112, 70))
    pygame.draw.circle(S, (20, 20, 28), (int(hcx - 17), int(hy + 122)), 6)
    pygame.draw.circle(S, (20, 20, 28), (int(hcx + 17), int(hy + 122)), 6)
    if mouth_open > 0:
        mh = 14 + 54 * mouth_open
        pygame.draw.ellipse(S, (120, 22, 18), (hcx - 44, hy + 146, 88, mh))
        glow = int(10 + 32 * mouth_open)
        pygame.draw.circle(S, (255, 150, 40), (int(hcx), int(hy + 146 + mh * 0.55)), glow)
        pygame.draw.circle(S, (255, 230, 120), (int(hcx), int(hy + 146 + mh * 0.55)), glow // 2)
        for k in range(-2, 3):
            pygame.draw.polygon(
                S,
                (240, 240, 240),
                [(hcx + k * 16 - 5, hy + 148), (hcx + k * 16 + 5, hy + 148), (hcx + k * 16, hy + 164)],
            )
    else:
        pygame.draw.line(S, (16, 16, 24), (hcx - 34, hy + 156), (hcx + 34, hy + 156), 5)

    # Sao quay quanh đầu khi choáng
    if stun:
        for i in range(5):
            a = t * 3.4 + i * math.tau / 5
            pygame.draw.polygon(
                S,
                (255, 216, 70),
                star_points(hcx + math.cos(a) * 124, hy - 12 + math.sin(a) * 26, 14, rot=a),
            )
    if boss_flash > 0:
        S.fill((150, 150, 150, 0), special_flags=pygame.BLEND_RGB_ADD)
    return S


def render_player(
    character,
    t=0.0,
    block=False,
    ulti_anim=0.0,
    punch_anim=0.0,
    punch_hand=0,
    hurt=0.0,
    is_moving=False,
    facing_front=False,
    duck=False,
    guard=False,
    heavy_anim=0.0,
):
    """Vẽ nhân vật dạng Rigged Stickman / khối hình học có khớp nối (Head, Torso, Shoulders, Elbows, Hands, Hips, Legs)."""
    S = pygame.Surface((260, 300), pygame.SRCALPHA)
    sprite_key = getattr(character, "sprite_key", "")
    attack_key = getattr(character, "attack_sprite_key", "")
    if sprite_key:
        art_key = attack_key if attack_key and (punch_anim > 0 or heavy_anim > 0 or ulti_anim > 0) else sprite_key
        art = _fit_game_art(art_key, (230 if duck else 250, 245 if duck else 286))
        if art is not None:
            torso_center = (130, 154 if duck else 151)
            if guard or block:
                glow_circle(S, torso_center, 84, (90, 220, 255, 65))
                pygame.draw.circle(S, (150, 240, 255, 190), torso_center, 84, 4)
            if ulti_anim > 0:
                glow_circle(S, torso_center, 104, (255, 210, 80, 78))
            S.blit(art, art.get_rect(center=torso_center))
            if heavy_anim > 0:
                pygame.draw.arc(S, getattr(character, "accent_color", (255, 210, 90)) + (210,), (28, 64, 204, 162), 0.15, math.pi - 0.15, 6)
            if hurt > 0 and int(t * 30) % 2 == 0:
                tint = pygame.Surface(S.get_size(), pygame.SRCALPHA)
                tint.fill((170, 20, 20, 60))
                S.blit(tint, (0, 0))
            return S
    cx, feet = 130, 285
    is_guard = bool(block or guard)

    jacket = character.jacket_color
    jacket_d = character.jacket_dark
    accent = character.accent_color
    skin = (236, 190, 150)

    # Tính vị trí các khớp theo trạng thái (DUCK, GUARD, HEAVY, ULTI, PUNCH, MOVE)
    if duck:
        hip_y = feet - 34
        sh_y = hip_y - 52
        torso_lean = 10
        l_hip = (cx - 18, hip_y)
        r_hip = (cx + 18, hip_y)
        l_knee = (cx - 34, feet - 22)
        r_knee = (cx + 34, feet - 22)
        l_foot = (cx - 24, feet - 4)
        r_foot = (cx + 24, feet - 4)
    else:
        hip_y = feet - 66
        sh_y = hip_y - 74
        torso_lean = 0
        stride = math.sin(t * 14.0) * 14 if is_moving else 0.0
        l_hip = (cx - 16, hip_y)
        r_hip = (cx + 16, hip_y)
        l_knee = (cx - 18, hip_y + 32 - max(0.0, stride * 0.45))
        r_knee = (cx + 18, hip_y + 32 - max(0.0, -stride * 0.45))
        l_foot = (cx - 18, feet - 4 - max(0.0, stride * 0.7))
        r_foot = (cx + 18, feet - 4 - max(0.0, -stride * 0.7))

    head_c = (cx, int(sh_y - 26 + torso_lean * 0.4))
    l_sh = (cx - 34, int(sh_y + 10))
    r_sh = (cx + 34, int(sh_y + 10))

    # Vòng hào quang khi GUARD hoặc ULTI
    if is_guard:
        glow_circle(S, (cx, int(sh_y + 24)), 84, (90, 220, 255, 72))
        pygame.draw.circle(S, (150, 240, 255, 210), (cx, int(sh_y + 24)), 84, 4)
        pygame.draw.line(S, (190, 250, 255, 190), (cx - 32, int(sh_y - 6)), (cx + 32, int(sh_y + 54)), 5)
        pygame.draw.line(S, (190, 250, 255, 190), (cx + 32, int(sh_y - 6)), (cx - 32, int(sh_y + 54)), 5)

    if ulti_anim > 0:
        glow_circle(S, (cx, int(sh_y)), 108, (255, 210, 80, 75))

    # Vẽ chân có khớp (Hips -> Knees -> Feet)
    leg_col = (36, 36, 54)
    leg_edge = (70, 70, 96)
    _draw_limb_block(S, l_hip, l_knee, 20, 16, leg_col, leg_edge)
    _draw_limb_block(S, l_knee, l_foot, 16, 13, leg_col, leg_edge)
    _draw_limb_block(S, r_hip, r_knee, 20, 16, leg_col, leg_edge)
    _draw_limb_block(S, r_knee, r_foot, 16, 13, leg_col, leg_edge)
    pygame.draw.ellipse(S, (235, 235, 240), (l_foot[0] - 14, l_foot[1] - 6, 28, 14))
    pygame.draw.ellipse(S, (235, 235, 240), (r_foot[0] - 14, r_foot[1] - 6, 28, 14))

    # Thân (Torso block)
    torso_pts = [
        (cx - 32, sh_y),
        (cx + 32, sh_y),
        (cx + 26, hip_y + 4),
        (cx - 26, hip_y + 4),
    ]
    pygame.draw.polygon(S, jacket, torso_pts)
    pygame.draw.polygon(S, jacket_d, torso_pts, 3)
    pygame.draw.rect(S, jacket_d, (cx - 28, hip_y - 8, 56, 12), border_radius=6)

    if not facing_front:
        # Balo / Ống bản vẽ sau lưng
        pack_h = max(34, int(hip_y - sh_y - 16))
        pygame.draw.rect(S, character.pack_color, (cx - 21, sh_y + 8, 42, pack_h), border_radius=8)
        pygame.draw.rect(S, character.pack_border, (cx - 21, sh_y + 8, 42, pack_h), 3, border_radius=8)
        if getattr(character, "normal_skill_type", "ink") == "ruler":
            # Ống đựng bản vẽ chéo sau lưng Sinh Viên Kiến Trúc
            pygame.draw.line(S, accent, (cx - 24, sh_y + pack_h + 2), (cx + 22, sh_y - 4), 8)
            pygame.draw.circle(S, (255, 245, 210), (cx + 22, sh_y - 4), 5)
    else:
        pygame.draw.line(S, accent, (cx, sh_y + 8), (cx, hip_y - 6), 4)

    # Đầu
    if facing_front:
        pygame.draw.circle(S, skin, head_c, 24)
        pygame.draw.arc(S, (26, 26, 38), (head_c[0] - 25, head_c[1] - 26, 50, 32), 0, math.pi, 10)
        pygame.draw.circle(S, (24, 24, 34), (head_c[0] - 8, head_c[1] - 2), 3)
        pygame.draw.circle(S, (24, 24, 34), (head_c[0] + 8, head_c[1] - 2), 3)
    else:
        pygame.draw.circle(S, jacket, head_c, 25)
        pygame.draw.circle(S, (26, 26, 38), (head_c[0], head_c[1] - 4), 20)

    # Tính khớp khuỷu tay & bàn tay theo trạng thái
    if ulti_anim > 0:
        l_el = (cx - 42, sh_y - 42)
        r_el = (cx + 42, sh_y - 42)
        l_hand = (cx - 26, sh_y - 98)
        r_hand = (cx + 26, sh_y - 98)
    elif is_guard:
        # Chéo cả hai tay trước ngực (GUARD)
        l_el = (cx - 44, sh_y + 30)
        r_el = (cx + 44, sh_y + 30)
        l_hand = (cx + 22, sh_y + 20)
        r_hand = (cx - 22, sh_y + 20)
    elif heavy_anim > 0:
        # Vung CẢ HAI TAY (HEAVY)
        k = clamp(1.0 - heavy_anim / 0.45, 0.0, 1.0)
        if k < 0.35:
            p = k / 0.35
            hy_ = lerp(sh_y + 10, sh_y - 84, p)
            hx_off = lerp(42, 24, p)
        else:
            p = (k - 0.35) / 0.65
            hy_ = lerp(sh_y - 84, hip_y + 18, p)
            hx_off = lerp(24, 52, p)
        l_el = (cx - hx_off - 12, (sh_y + hy_) * 0.5)
        r_el = (cx + hx_off + 12, (sh_y + hy_) * 0.5)
        l_hand = (cx - hx_off, hy_)
        r_hand = (cx + hx_off, hy_)
        # Vệt vung đòn nặng
        pygame.draw.arc(S, accent + (180,), (cx - 68, int(sh_y - 86), 136, 150), 0.15, math.pi - 0.15, 5)
    elif punch_anim > 0:
        k = clamp(1.0 - punch_anim / 0.25, 0.0, 1.0)
        if punch_hand:
            l_el = (cx - 44, sh_y + 26)
            l_hand = (cx - 32, sh_y + 38)
            r_hand = (r_sh[0] - 8 * (1 - k), lerp(sh_y - 88, sh_y + 36, k))
            r_el = ((r_sh[0] + r_hand[0]) * 0.5 + 14, (r_sh[1] + r_hand[1]) * 0.5)
        else:
            r_el = (cx + 44, sh_y + 26)
            r_hand = (cx + 32, sh_y + 38)
            l_hand = (l_sh[0] + 8 * (1 - k), lerp(sh_y - 88, sh_y + 36, k))
            l_el = ((l_sh[0] + l_hand[0]) * 0.5 - 14, (l_sh[1] + l_hand[1]) * 0.5)
    elif duck:
        l_el = (cx - 42, sh_y + 26)
        r_el = (cx + 42, sh_y + 26)
        l_hand = (cx - 28, hip_y - 4)
        r_hand = (cx + 28, hip_y - 4)
    else:
        sway = math.sin(t * 14.0) * 14 if is_moving else 0.0
        l_el = (cx - 44, sh_y + 34 + sway * 0.4)
        r_el = (cx + 44, sh_y + 34 - sway * 0.4)
        l_hand = (cx - 46, hip_y + 6 + sway)
        r_hand = (cx + 46, hip_y + 6 - sway)

    # Vẽ tay có khớp (Shoulders -> Elbows -> Hands)
    for sh, el, hand in ((l_sh, l_el, l_hand), (r_sh, r_el, r_hand)):
        _draw_limb_block(S, sh, el, 16, 13, jacket, jacket_d, accent)
        _draw_limb_block(S, el, hand, 13, 11, jacket, jacket_d)
        pygame.draw.circle(S, skin, (int(hand[0]), int(hand[1])), 9)
        pygame.draw.circle(S, jacket_d, (int(hand[0]), int(hand[1])), 9, 2)

    if hurt > 0 and int(t * 30) % 2 == 0:
        S.fill((140, 0, 0, 0), special_flags=pygame.BLEND_RGB_ADD)
    return S


# ======================================================================
# HIỆU ỨNG HÌNH HỌC (ĐẶC BIỆT CHO SINH VIÊN KIẾN TRÚC)
# ======================================================================
def draw_ruler_projectile(surface, x, y, angle=0.0, scale=1.0, col=(255, 204, 70)):
    """Đòn thường Sinh Viên Kiến Trúc: phóng thước kẻ hình chữ nhật dài có vạch chia."""
    w, h = max(12, int(68 * scale)), max(6, int(16 * scale))
    surf = pygame.Surface((w + 8, h + 8), pygame.SRCALPHA)
    rect = pygame.Rect(4, 4, w, h)
    pygame.draw.rect(surf, col, rect, border_radius=3)
    pygame.draw.rect(surf, (60, 42, 16), rect, 2, border_radius=3)
    for tx in range(8, w - 4, 8):
        tick_h = 7 if (tx // 8) % 2 == 0 else 4
        pygame.draw.line(surf, (50, 36, 14), (4 + tx, 4), (4 + tx, 4 + tick_h), 2)
    rot = pygame.transform.rotate(surf, angle)
    r = rot.get_rect(center=(int(x), int(y)))
    surface.blit(rot, r.topleft)


def draw_compass_heavy(surface, x, y, angle=0.0, scale=1.0, col=(110, 236, 255)):
    """Đòn Heavy Sinh Viên Kiến Trúc: phóng tam giác / compa cỡ lớn."""
    sz = max(24, int(76 * scale))
    surf = pygame.Surface((sz * 2 + 12, sz * 2 + 12), pygame.SRCALPHA)
    cx, cy = sz + 6, sz + 6
    top = (cx, cy - sz)
    left = (cx - int(sz * 0.68), cy + int(sz * 0.72))
    right = (cx + int(sz * 0.68), cy + int(sz * 0.72))
    # Tam giác ê-ke / hai chân compa
    pygame.draw.polygon(surf, col + (95,), [top, left, right])
    pygame.draw.line(surf, col, top, left, 7)
    pygame.draw.line(surf, col, top, right, 7)
    pygame.draw.line(surf, (255, 240, 140), left, right, 4)
    pygame.draw.circle(surf, (255, 220, 90), top, 10)
    pygame.draw.circle(surf, (40, 50, 80), top, 10, 2)
    rot = pygame.transform.rotate(surf, angle)
    r = rot.get_rect(center=(int(x), int(y)))
    surface.blit(rot, r.topleft)


def draw_building_ulti(surface, target_x, target_y, progress, t=0.0):
    """Ulti Sinh Viên Kiến Trúc: thả khối tòa nhà chữ nhật lớn có lưới cửa sổ từ đỉnh màn hình xuống đầu Boss."""
    p = clamp(progress, 0.0, 1.0)
    fall_p = clamp(p / 0.65, 0.0, 1.0)
    ease = fall_p * fall_p
    bw, bh = 188, 270
    cur_y = lerp(-bh, target_y - bh * 0.45, ease)
    bx = int(target_x - bw * 0.5)
    by = int(cur_y)

    # Bóng & vệt rơi thẳng đứng
    pygame.draw.rect(surface, (110, 236, 255, 40) if surface.get_flags() & pygame.SRCALPHA else (60, 100, 130), (bx + 14, 0, bw - 28, max(1, by)))

    # Thân khối tòa nhà
    pygame.draw.rect(surface, (46, 68, 96), (bx, by, bw, bh), border_radius=6)
    pygame.draw.rect(surface, (110, 236, 255), (bx, by, bw, bh), 4, border_radius=6)
    # Mái tòa nhà
    pygame.draw.rect(surface, (70, 104, 142), (bx + 18, by - 18, bw - 36, 18), border_radius=4)
    pygame.draw.line(surface, (255, 212, 86), (target_x, by - 44), (target_x, by - 18), 4)

    # Lưới cửa sổ (window grid pattern)
    cols, rows = 4, 6
    pad_x, pad_y = 18, 20
    cell_w = (bw - pad_x * 2 - (cols - 1) * 10) // cols
    cell_h = (bh - pad_y * 2 - (rows - 1) * 10) // rows
    for r_i in range(rows):
        for c_i in range(cols):
            wx = bx + pad_x + c_i * (cell_w + 10)
            wy = by + pad_y + r_i * (cell_h + 10)
            lit = (r_i + c_i + int(t * 4)) % 3 != 0
            wcol = (255, 224, 110) if lit else (28, 42, 66)
            pygame.draw.rect(surface, wcol, (wx, wy, cell_w, cell_h), border_radius=2)

    # Sóng chấn động khi tòa nhà chạm đầu Boss
    if p >= 0.65:
        imp = clamp((p - 0.65) / 0.35, 0.0, 1.0)
        rw = int(130 + 180 * imp)
        rh = int(34 + 30 * imp)
        pygame.draw.ellipse(surface, (255, 220, 100), (int(target_x - rw), int(target_y + 40 - rh * 0.5), rw * 2, rh), 5)


def draw_skill_effect(surface, character, skill_kind, start_pos, target_pos, progress, t=0.0):
    """Vẽ hiệu ứng đòn đánh hình học theo nhân vật và loại chiêu (normal / heavy / ulti)."""
    p = clamp(progress, 0.0, 1.0)
    x = lerp(start_pos[0], target_pos[0], p)
    y = lerp(start_pos[1], target_pos[1], p)
    stype = getattr(character, "normal_skill_type", "ink")

    if skill_kind == "ulti":
        if getattr(character, "ulti_skill_type", "ink_storm") == "building":
            draw_building_ulti(surface, target_pos[0], target_pos[1], p, t=t)
        else:
            glow_circle(surface, (int(target_pos[0]), int(target_pos[1])), int(60 + 90 * p), (255, 214, 90, 120))
    elif skill_kind == "heavy":
        if getattr(character, "heavy_skill_type", "ink_slash") == "compass":
            draw_compass_heavy(surface, x, y, angle=p * 540.0, scale=1.05)
        else:
            pygame.draw.circle(surface, character.accent_color, (int(x), int(y)), 26)
    else:
        if stype == "ruler":
            ang = math.degrees(math.atan2(-(target_pos[1] - start_pos[1]), target_pos[0] - start_pos[0]))
            draw_ruler_projectile(surface, x, y, angle=ang, scale=1.0, col=character.accent_color)
        else:
            pygame.draw.circle(surface, character.accent_color, (int(x), int(y)), 14)


# ======================================================================
# HUD HỖ TRỢ CHIẾN ĐẤU (COMBO ULTI & CHOÁNG CHUYỂN PHA)
# ======================================================================
def draw_ulti_combo_hud(surface, fonts, ulti_step=0, rage_full=True, t=0.0, pos=(640, 592)):
    """Hiển thị thanh chuỗi combo Ulti khi đầy Nộ: [1. Clap] -> [2. Raise High] -> [3. Slam Down]."""
    if not rage_full:
        return
    cx, cy = pos
    pw, ph = 560, 54
    rect = pygame.Rect(cx - pw // 2, cy - ph // 2, pw, ph)
    pulse = 0.5 + 0.5 * math.sin(t * 8.0)
    border_col = (255, int(205 + 45 * pulse), 90)
    draw_panel(surface, rect, (24, 18, 44, 225), border_col, bw=2, radius=12)

    steps = ["[1. Clap]", "[2. Raise High]", "[3. Slam Down]"]
    step_clamped = max(0, min(3, int(ulti_step)))
    xs = [rect.left + 96, rect.centerx, rect.right - 102]
    for i, label in enumerate(steps):
        done = i < step_clamped
        active = i == step_clamped
        col = (90, 240, 150) if done else ((255, 224, 90) if active else (155, 148, 180))
        draw_text(surface, label, fonts["xs"], col, (xs[i], rect.top + 18), "center")
        if i < 2:
            draw_text(surface, "->", fonts["xs"], (190, 184, 210), ((xs[i] + xs[i + 1]) // 2, rect.top + 18), "center")

    bar_r = pygame.Rect(rect.left + 22, rect.bottom - 16, rect.w - 44, 8)
    pygame.draw.rect(surface, (42, 34, 68), bar_r, border_radius=4)
    fill_w = int(bar_r.w * (step_clamped / 3.0))
    if fill_w > 0:
        pygame.draw.rect(surface, (255, 212, 86), (bar_r.left, bar_r.top, fill_w, bar_r.h), border_radius=4)


def draw_phase_stun_hud(
    surface,
    fonts,
    stun_remaining,
    stun_total=STUN_DURATION,
    hit_count=0,
    heal_reduced=0,
    max_heal=MAX_HEAL_PHASE_2,
    t=0.0,
    pos=(640, 146),
):
    """Hiển thị thanh đếm ngược 4.0s và combo giảm hồi máu khi Boss bị choáng chuyển pha."""
    if stun_remaining <= 0:
        return
    cx, cy = pos
    pw, ph = 460, 66
    rect = pygame.Rect(cx - pw // 2, cy - ph // 2, pw, ph)
    draw_panel(surface, rect, (32, 16, 42, 230), (255, 200, 70), bw=2, radius=12)

    rem = max(0.0, float(stun_remaining))
    tot = max(0.1, float(stun_total))
    draw_text(
        surface,
        "CHOÁNG CHUYỂN PHA: %.1fs / %.1fs" % (rem, tot),
        fonts["sm"],
        (255, 224, 90),
        (rect.centerx, rect.top + 16),
        "center",
    )

    bar_r = pygame.Rect(rect.left + 20, rect.top + 31, rect.w - 40, 10)
    pygame.draw.rect(surface, (48, 28, 56), bar_r, border_radius=5)
    pr = clamp(rem / tot, 0.0, 1.0)
    pygame.draw.rect(surface, (255, 160, 50), (bar_r.left, bar_r.top, int(bar_r.w * pr), bar_r.h), border_radius=5)

    draw_text(
        surface,
        "PHÁ HỒI MÁU: x%d HITS  (-%d / %d HP)" % (int(hit_count), int(heal_reduced), int(max_heal)),
        fonts["xs"],
        (110, 240, 175),
        (rect.centerx, rect.bottom - 12),
        "center",
    )


def draw_fire_zone(w, t, boss_attack, boss_state, boss_timer, tele_total, boss_stun, fire_zone_x, p_off):
    if boss_attack != "fire" or boss_state not in ("telegraph", "strike") or boss_stun > 0:
        return
    r = FIRE_ZONE_R
    cx, cy = int(fire_zone_x), PLAYER_Y - 30
    prog = (1 - boss_timer / tele_total) if boss_state == "telegraph" else 1.0
    px = PLAYER_X + p_off
    inside = abs(px - cx) < r - 8
    col = (255, 70, 40) if inside else (90, 255, 140)
    if boss_state == "strike":
        col = (255, 150, 40)
    pulse = 0.5 + 0.5 * math.sin(t * 14)
    eh = int(2 * r * 0.34)
    layer = pygame.Surface((2 * r + 40, eh + 40), pygame.SRCALPHA)
    c = (layer.get_width() // 2, layer.get_height() // 2)
    full = pygame.Rect(0, 0, 2 * r, eh)
    full.center = c
    pygame.draw.ellipse(layer, col + (60,), full)
    inner = pygame.Rect(0, 0, int(2 * r * prog) + 2, int(eh * prog) + 2)
    inner.center = c
    pygame.draw.ellipse(layer, col + (int(90 + 70 * pulse),), inner)
    pygame.draw.ellipse(layer, col + (235,), full, 5)
    w.blit(layer, (cx - layer.get_width() // 2, cy - layer.get_height() // 2))
    if boss_state == "strike":
        for _ in range(16):
            fx_ = cx + random.randint(-r, r)
            fy_ = cy - random.randint(0, 70)
            pygame.draw.circle(
                w,
                random.choice([(255, 120, 30), (255, 200, 70), (255, 70, 20)]),
                (fx_, fy_),
                random.randint(8, 22),
            )
