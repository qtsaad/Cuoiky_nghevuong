# -*- coding: utf-8 -*-
"""
Danh sách chiến binh.
Hiện tại chỉ mở khóa nhân vật mặc định; các nhân vật khác để sẵn khung cấu trúc
để dễ dàng chỉnh sửa và mở khóa sau này.
"""

from dataclasses import dataclass
from typing import Tuple


@dataclass(frozen=True)
class CharacterDef:
    id: str
    name: str
    title: str
    description: str
    weapon_desc: str
    ulti_desc: str
    unlocked: bool
    # Bảng màu hiển thị nhân vật (dễ thay bằng sprite PNG sau này)
    jacket_color: Tuple[int, int, int]
    jacket_dark: Tuple[int, int, int]
    pack_color: Tuple[int, int, int]
    pack_border: Tuple[int, int, int]
    accent_color: Tuple[int, int, int]
    # Chỉ số cơ bản
    max_hp: int = 450
    punch_damage: int = 45
    heavy_damage: int = 110
    ulti_damage: int = 450
    move_speed_mul: float = 1.0
    heavy_desc: str = "Đòn Trọng Kích"
    normal_skill_type: str = "ink"
    heavy_skill_type: str = "ink_slash"
    ulti_skill_type: str = "ink_storm"
    # Tệp minh họa nền trong suốt cho chiến binh và tư thế ra đòn.
    sprite_key: str = ""
    attack_sprite_key: str = ""
    # Chỉ số trực quan trên thang 0-100 hiển thị ở bảng thông tin bên cạnh thẻ nhân vật
    stat_strength: int = 75
    stat_speed: int = 75
    stat_defense: int = 75
    stat_energy: int = 75
    ref_todo: str = "// TODO: Replace with character ref asset"


CHARACTERS = [
    CharacterDef(
        id="default_ink",
        name="HỌA SĨ MỰC",
        title="Cân Bằng · Nghệ Nhân",
        description="Sử dụng bút mực ma thuật để phóng vệt mực ngũ sắc. Dễ làm quen, linh hoạt giữa tấn công và phòng thủ.",
        weapon_desc="Vệt mực ngũ sắc (45 ST)",
        heavy_desc="Sóng Mực Xoáy (110 ST)",
        ulti_desc="Bão Mực Ánh Sáng (450 ST + Choáng 3s)",
        unlocked=True,
        jacket_color=(28, 48, 92),
        jacket_dark=(20, 34, 68),
        pack_color=(205, 188, 150),
        pack_border=(150, 135, 105),
        accent_color=(110, 236, 255),
        max_hp=450,
        punch_damage=45,
        heavy_damage=110,
        ulti_damage=450,
        move_speed_mul=1.0,
        normal_skill_type="ink",
        heavy_skill_type="ink_slash",
        ulti_skill_type="ink_storm",
        sprite_key="fighter_ink.png",
        attack_sprite_key="fighter_ink_attack.png",
        stat_strength=78,
        stat_speed=82,
        stat_defense=68,
        stat_energy=86,
        ref_todo="// TODO: Replace with hoa_si_muc_ref.png",
    ),
    CharacterDef(
        id="arch_student",
        name="SINH VIÊN KIẾN TRÚC",
        title="Chống Chịu · Hình Học",
        description="Chiến binh kỹ thuật sở hữu lượng máu cao nhất cùng vũ khí hình học: thước kẻ, compa và thả tòa nhà.",
        weapon_desc="Phi Thước Kẻ (30 ST)",
        heavy_desc="Compa / Ê-ke Lớn (75 ST)",
        ulti_desc="Thả Tòa Nhà (320 ST + Choáng 3s)",
        unlocked=True,
        jacket_color=(42, 82, 114),
        jacket_dark=(26, 52, 74),
        pack_color=(232, 224, 200),
        pack_border=(168, 152, 118),
        accent_color=(255, 196, 64),
        max_hp=700,
        punch_damage=30,
        heavy_damage=75,
        ulti_damage=320,
        move_speed_mul=1.0,
        normal_skill_type="ruler",
        heavy_skill_type="compass",
        ulti_skill_type="building",
        sprite_key="fighter_arch.png",
        stat_strength=66,
        stat_speed=72,
        stat_defense=94,
        stat_energy=74,
        ref_todo="// TODO: Replace with sv_kien_truc_ref.png",
    ),
    CharacterDef(
        id="thunder_blade",
        name="LÔI KIẾM KHÁCH",
        title="Tốc Độ · Sát Thương Cao",
        description="Kiếm khách tốc độ cao với khả năng phản đòn chớp nhoáng và lượng sát thương dồn combo bùng nổ.",
        weapon_desc="Trảm Lôi Tốc Độ (54 ST)",
        heavy_desc="Lôi Ảnh Liên Hoàn (128 ST)",
        ulti_desc="Cửu Thiên Lôi Kiếm (520 ST + Choáng 3s)",
        unlocked=True,
        jacket_color=(62, 36, 118),
        jacket_dark=(42, 22, 82),
        pack_color=(165, 190, 240),
        pack_border=(95, 120, 175),
        accent_color=(195, 140, 255),
        max_hp=420,
        punch_damage=54,
        heavy_damage=128,
        ulti_damage=520,
        move_speed_mul=1.18,
        normal_skill_type="ink",
        heavy_skill_type="ink_slash",
        ulti_skill_type="ink_storm",
        stat_strength=95,
        stat_speed=96,
        stat_defense=58,
        stat_energy=80,
        ref_todo="// TODO: Replace with loi_kiem_khach_ref.png",
    ),
    CharacterDef(
        id="jade_guardian",
        name="NGỌC BÍCH HỘ VỆ",
        title="Phòng Thủ · Năng Lượng",
        description="Hộ vệ phòng thủ vững chắc với lá chắn linh thạch, hồi Nộ nhanh và chịu đòn bền bỉ.",
        weapon_desc="Linh Thạch Chấn (38 ST)",
        heavy_desc="Bích Ngọc Phá Sơn (92 ST)",
        ulti_desc="Bất Hoại Kim Cương (410 ST + Choáng 3s)",
        unlocked=True,
        jacket_color=(24, 96, 78),
        jacket_dark=(16, 66, 54),
        pack_color=(175, 230, 195),
        pack_border=(85, 150, 115),
        accent_color=(100, 245, 175),
        max_hp=620,
        punch_damage=38,
        heavy_damage=92,
        ulti_damage=410,
        move_speed_mul=0.95,
        normal_skill_type="ruler",
        heavy_skill_type="compass",
        ulti_skill_type="building",
        stat_strength=70,
        stat_speed=75,
        stat_defense=96,
        stat_energy=92,
        ref_todo="// TODO: Replace with ngoc_bich_ho_ve_ref.png",
    ),
]


def get_default_character() -> CharacterDef:
    return CHARACTERS[0]
