# -*- coding: utf-8 -*-
"""Tiện ích vẽ chữ tiếng Việt, hình học và các nút bấm giao diện."""

import math
import os
import textwrap
import unicodedata

import pygame

from config import ASSETS_DIR, BASE_DIR, COLORS


def lerp(a, b, t):
    return a + (b - a) * t


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


_FONT_PATH = None
_FONT_OK = False
_FONT_READY = False
_VN_TEST = "ăâêôơưđĂÂÊÔƠƯĐạảãấầẩẫậắằẳẵặẹẻẽếềểễệỉịọỏốồổỗộớờởỡợụủứừửữựỳỵỷỹ"


def _supports_vietnamese(path, size=20):
    try:
        f = pygame.font.Font(path, size)
        return all(m is not None for m in f.metrics(_VN_TEST))
    except Exception:
        return False


def _init_fonts():
    """Tìm font có đầy đủ dấu tiếng Việt."""
    global _FONT_PATH, _FONT_OK, _FONT_READY
    _FONT_READY = True
    cands = []
    for d in (BASE_DIR, os.path.join(BASE_DIR, "fonts"), ASSETS_DIR):
        if os.path.isdir(d):
            cands += [
                os.path.join(d, n)
                for n in sorted(os.listdir(d))
                if n.lower().endswith((".ttf", ".otf"))
            ]
    cands += [
        "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/tahoma.ttf",
        "C:/Windows/Fonts/calibri.ttf",
        "C:/Windows/Fonts/times.ttf",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/Library/Fonts/Arial.ttf",
        "/System/Library/Fonts/Supplemental/Tahoma.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        "/usr/share/fonts/TTF/DejaVuSans.ttf",
    ]
    for name in (
        "segoeui", "arial", "tahoma", "dejavusans", "notosans",
        "liberationsans", "freesans", "ubuntu", "roboto", "opensans", "verdana",
    ):
        p = pygame.font.match_font(name)
        if p:
            cands.append(p)
    for p in cands:
        if os.path.isfile(p) and _supports_vietnamese(p):
            _FONT_PATH, _FONT_OK = p, True
            return


def strip_accents(text):
    text = text.replace("đ", "d").replace("Đ", "D")
    return "".join(
        c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn"
    )


def make_font(size, bold=False):
    if not _FONT_READY:
        _init_fonts()
    if _FONT_PATH:
        f = pygame.font.Font(_FONT_PATH, size)
        f.set_bold(bold)
        return f
    return pygame.font.SysFont(None, size, bold=bold)


def draw_text(surf, text, font, color, pos, anchor="topleft", outline=None, ow=2):
    if not _FONT_OK:
        text = strip_accents(text)
    img = font.render(text, True, color)
    rect = img.get_rect(**{anchor: pos})
    if outline:
        o = font.render(text, True, outline)
        for dx, dy in (
            (-ow, 0), (ow, 0), (0, -ow), (0, ow),
            (-ow, -ow), (ow, ow), (-ow, ow), (ow, -ow),
        ):
            surf.blit(o, rect.move(dx, dy))
    surf.blit(img, rect)
    return rect


def draw_wrapped(surf, text, font, color, cx, y, width_chars=40, line_h=20, anchor="midtop"):
    lines = textwrap.wrap(text, width_chars)
    for i, line in enumerate(lines):
        draw_text(surf, line, font, color, (cx, y + i * line_h), anchor)
    return len(lines) * line_h


def star_points(cx, cy, r, n=5, inner=0.45, rot=0.0):
    pts = []
    for i in range(n * 2):
        rad = r if i % 2 == 0 else r * inner
        a = rot + math.pi * i / n - math.pi / 2
        pts.append((cx + math.cos(a) * rad, cy + math.sin(a) * rad))
    return pts


def glow_circle(surf, center, radius, color_rgba):
    layer = pygame.Surface((radius * 2 + 2, radius * 2 + 2), pygame.SRCALPHA)
    pygame.draw.circle(layer, color_rgba, (radius + 1, radius + 1), radius)
    surf.blit(layer, (center[0] - radius - 1, center[1] - radius - 1))


def draw_panel(surf, rect, fill_rgba=(22, 17, 40, 225), border_rgb=(110, 96, 150), bw=2, radius=14):
    r = pygame.Rect(rect)
    layer = pygame.Surface((r.w, r.h), pygame.SRCALPHA)
    pygame.draw.rect(layer, fill_rgba, (0, 0, r.w, r.h), border_radius=radius)
    surf.blit(layer, r.topleft)
    if border_rgb and bw > 0:
        pygame.draw.rect(surf, border_rgb, r, bw, border_radius=radius)
    return r


class Button:
    """Nút bấm chuẩn hỗ trợ hover, click và trạng thái khóa."""

    def __init__(
        self,
        rect,
        label,
        font,
        bg=(48, 38, 82),
        hover_bg=(74, 58, 124),
        border=(140, 124, 190),
        fg=(245, 244, 252),
        radius=12,
        enabled=True,
    ):
        self.rect = pygame.Rect(rect)
        self.label = label
        self.font = font
        self.bg = bg
        self.hover_bg = hover_bg
        self.border = border
        self.fg = fg
        self.radius = radius
        self.enabled = enabled

    def is_hovered(self, mouse_pos):
        return self.enabled and self.rect.collidepoint(mouse_pos)

    def clicked(self, event):
        return (
            self.enabled
            and event.type == pygame.MOUSEBUTTONDOWN
            and event.button == 1
            and self.rect.collidepoint(event.pos)
        )

    def draw(self, surf, mouse_pos):
        hov = self.is_hovered(mouse_pos)
        if not self.enabled:
            bg = COLORS["locked"]
            bd = (95, 90, 115)
            fg = (150, 145, 170)
        else:
            bg = self.hover_bg if hov else self.bg
            bd = COLORS["gold"] if hov else self.border
            fg = self.fg
        pygame.draw.rect(surf, bg, self.rect, border_radius=self.radius)
        pygame.draw.rect(surf, bd, self.rect, 3 if hov else 2, border_radius=self.radius)
        draw_text(surf, self.label, self.font, fg, self.rect.center, "center")
