# -*- coding: utf-8 -*-
"""Thông tin người chơi (họ tên + email nhận thưởng) và nhật ký đăng ký cục bộ.

Không phụ thuộc pygame để có thể kiểm thử độc lập.
"""

import json
import os
import re
from dataclasses import dataclass
from datetime import datetime

from config import DATA_DIR, PLAYERS_FILE

NAME_MAX = 30
EMAIL_MAX = 64

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]{2,}$")
_PHONE_RE = re.compile(r"^(\+84|0)[0-9]{8,10}$")


@dataclass(frozen=True)
class PlayerProfile:
    name: str = ""
    email: str = ""


def validate_player(name, email):
    """Trả về (ok, field, message). Hỗ trợ Email hoặc Số điện thoại Việt Nam."""
    name = (name or "").strip()
    contact = (email or "").strip()
    if not name:
        return False, "name", "Vui lòng nhập Tên chiến binh."
    if not contact:
        return False, "email", "Vui lòng nhập Email hoặc Số điện thoại."
    clean_phone = re.sub(r"[\s.\-]", "", contact)
    if not (_EMAIL_RE.match(contact) or _PHONE_RE.match(clean_phone)):
        return False, "email", "Nhập email hợp lệ (ten@gmail.com) hoặc SĐT Việt Nam (09xxxxxxxx)."
    return True, None, ""


class PlayerRegistry:
    """Ghi lại mỗi lượt đăng ký thông tin người chơi vào data/players.json."""

    def __init__(self, path=PLAYERS_FILE):
        self.path = path

    def register(self, profile):
        entries = []
        if os.path.isfile(self.path):
            try:
                with open(self.path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, list):
                    entries = data
            except Exception:
                entries = []
        entries.append(
            {
                "name": profile.name,
                "email": profile.email,
                "registered_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            }
        )
        try:
            os.makedirs(os.path.dirname(self.path) or DATA_DIR, exist_ok=True)
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(entries, f, ensure_ascii=False, indent=2)
            return True
        except Exception:
            return False
