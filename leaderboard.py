# -*- coding: utf-8 -*-
"""Quản lý bảng xếp hạng cục bộ (lưu tại data/leaderboard.json)."""

import json
import os
from datetime import datetime

from config import DATA_DIR, LEADERBOARD_FILE

DEFAULT_ENTRIES = [
    {"name": "Minh Khôi", "character": "HỌA SĨ MỰC", "score": 1850, "time_sec": 42.5, "max_combo": 24, "date": "2026-01-10"},
    {"name": "An Nhiên", "character": "HỌA SĨ MỰC", "score": 1620, "time_sec": 51.2, "max_combo": 19, "date": "2026-01-12"},
    {"name": "Quốc Bảo", "character": "HỌA SĨ MỰC", "score": 1410, "time_sec": 63.8, "max_combo": 15, "date": "2026-01-14"},
    {"name": "Lan Anh", "character": "HỌA SĨ MỰC", "score": 1240, "time_sec": 74.0, "max_combo": 12, "date": "2026-01-15"},
]


def compute_score(hp_left: int, max_hp: int, clear_time: float, max_combo: int, dodges: int) -> int:
    hp_bonus = int((hp_left / max(1, max_hp)) * 600)
    speed_bonus = max(0, int(900 - clear_time * 7.5))
    combo_bonus = max_combo * 18
    dodge_bonus = dodges * 45
    return 500 + hp_bonus + speed_bonus + combo_bonus + dodge_bonus


class Leaderboard:
    def __init__(self, path=LEADERBOARD_FILE):
        self.path = path
        self.entries = []
        self.load()

    def load(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        if os.path.isfile(self.path):
            try:
                with open(self.path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, list):
                    self.entries = data
                    self._sort()
                    return
            except Exception:
                pass
        self.entries = [dict(e) for e in DEFAULT_ENTRIES]
        self._sort()
        self.save()

    def _sort(self):
        self.entries.sort(key=lambda e: (-int(e.get("score", 0)), float(e.get("time_sec", 999.0))))

    def save(self):
        os.makedirs(DATA_DIR, exist_ok=True)
        try:
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(self.entries[:50], f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def add(self, name: str, character: str, score: int, time_sec: float, max_combo: int, email: str = ""):
        clean = (name or "").strip()[:16] or "Chiến Binh"
        entry = {
            "name": clean,
            "character": character,
            "score": int(score),
            "time_sec": round(float(time_sec), 1),
            "max_combo": int(max_combo),
            "date": datetime.now().strftime("%Y-%m-%d"),
        }
        if email:
            entry["email"] = email.strip()
        self.entries.append(entry)
        self._sort()
        self.save()
        return entry, self.entries.index(entry) + 1

    def top(self, limit=8):
        return self.entries[:limit]
