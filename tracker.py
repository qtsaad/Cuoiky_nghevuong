# -*- coding: utf-8 -*-
"""
Nhận diện toàn thân bằng MediaPipe Pose (bao gồm cả PHẦN CHÂN):
- Theo dõi chân (đầu gối, cổ chân, bàn chân) để xác định vị trí né và trạng thái đang di chuyển.
- Đánh thường chỉ dựa vào chuyển động một tay: giơ tay lên rồi hạ tay xuống.
- Có thể đánh thường đồng thời với di chuyển; tracking chân chỉ phục vụ di chuyển và né.
- Đặt chéo 2 tay trước ngực (hình chữ X trước ngực): kích hoạt phòng thủ.
- Giơ 2 tay cao qua đầu: kích hoạt Ulti.
"""

from collections import deque
from types import SimpleNamespace
import math
import os
import sys
import threading
import time
import traceback
import urllib.request

import cv2
import numpy as np

from config import (
    BLOCK_CHEST_Y_MAX,
    BLOCK_CHEST_Y_MIN,
    BLOCK_HOLD,
    BLOCK_RELEASE,
    BODY_SPEED_THR,
    DUCK_HEAD_DROP,
    DUCK_HOLD,
    FOOT_STEP_SPEED_THR,
    HAND_DOWN_PUNCH_Y,
    HAND_UP_PUNCH_Y,
    HEAVY_HAND_DOWN_Y,
    HEAVY_HAND_UP_Y,
    HEAVY_TRACKER_CD,
    LEG_SPEED_THR,
    MODEL_FILE,
    MODEL_URL,
    MOVE_HISTORY_SEC,
    MOVE_STOP_HOLD,
    MOVE_INPUT_DEADZONE,
    MOVE_INPUT_SMOOTH_TAU,
    PREVIEW_H,
    PREVIEW_W,
    PUNCH_DOWN_VEL_THR,
    PUNCH_MAX_DUR,
    PUNCH_MIN_DUR,
    PUNCH_TRACKER_CD,
    SKELETON_LEGS,
    SKELETON_UPPER,
    STEP_LIFT_DELTA_THR,
    ULTI_ABOVE_NOSE,
    ULTI_CLAP_DISTANCE,
    ULTI_STEP_WINDOW,
)

# Hỗ trợ cả hai phiên bản MediaPipe (solutions cũ và tasks mới)
MP_BACKEND = None
MP_NOTE = ""
mp = mp_python = mp_vision = None
try:
    import mediapipe as mp

    try:
        _ = mp.solutions.pose
        MP_BACKEND = "solutions"
    except Exception:
        from mediapipe.tasks import python as mp_python
        from mediapipe.tasks.python import vision as mp_vision

        MP_BACKEND = "tasks"
except Exception as _ex:
    MP_NOTE = "%s: %s" % (type(_ex).__name__, _ex)
HAS_MEDIAPIPE = MP_BACKEND is not None


class OneEuroFilter:
    """Bộ lọc thích ứng: giảm rung khi đứng yên nhưng vẫn bám chuyển động nhanh."""

    def __init__(self, min_cutoff=1.5, beta=0.055, derivative_cutoff=1.0):
        self.min_cutoff = float(min_cutoff)
        self.beta = float(beta)
        self.derivative_cutoff = float(derivative_cutoff)
        self.value = None
        self.derivative = 0.0
        self.timestamp = None

    @staticmethod
    def _alpha(cutoff, dt):
        cutoff = max(float(cutoff), 1e-4)
        tau = 1.0 / (2.0 * math.pi * cutoff)
        return 1.0 / (1.0 + tau / max(dt, 1e-4))

    def reset(self):
        self.value = None
        self.derivative = 0.0
        self.timestamp = None

    def filter(self, value, timestamp):
        try:
            value = float(value)
        except (TypeError, ValueError):
            return self.value if self.value is not None else 0.0
        if not math.isfinite(value) or not math.isfinite(timestamp):
            return self.value if self.value is not None else 0.0
        if self.value is None or self.timestamp is None:
            self.value = value
            self.timestamp = timestamp
            self.derivative = 0.0
            return value

        dt = float(timestamp - self.timestamp)
        if dt <= 0.0 or dt > 0.5:
            self.value = value
            self.timestamp = timestamp
            self.derivative = 0.0
            return value

        raw_derivative = (value - self.value) / dt
        d_alpha = self._alpha(self.derivative_cutoff, dt)
        self.derivative += d_alpha * (raw_derivative - self.derivative)
        cutoff = self.min_cutoff + self.beta * abs(self.derivative)
        alpha = self._alpha(cutoff, dt)
        self.value += alpha * (value - self.value)
        self.timestamp = timestamp
        return self.value


class LandmarkSmoother:
    """Lọc thích ứng từng tọa độ của 33 landmark; giữ nguyên confidence gốc."""

    def __init__(self):
        self.filters = {}
        self.last_timestamp = None

    def reset(self):
        self.filters.clear()
        self.last_timestamp = None

    def process(self, landmarks, timestamp):
        if landmarks is None:
            self.reset()
            return None
        if self.last_timestamp is not None and (
            timestamp <= self.last_timestamp or timestamp - self.last_timestamp > 0.5
        ):
            self.reset()
        self.last_timestamp = timestamp

        result = []
        for index, landmark in enumerate(landmarks):
            confidence = float(
                getattr(landmark, "visibility", getattr(landmark, "presence", 1.0)) or 0.0
            )
            filters = self.filters.get(index)
            if filters is None:
                filters = (
                    OneEuroFilter(min_cutoff=1.5, beta=0.055),
                    OneEuroFilter(min_cutoff=1.5, beta=0.055),
                    OneEuroFilter(min_cutoff=1.5, beta=0.055),
                )
                self.filters[index] = filters

            raw = (landmark.x, landmark.y, getattr(landmark, "z", 0.0))
            if confidence >= 0.10:
                x, y, z = (
                    filters[0].filter(raw[0], timestamp),
                    filters[1].filter(raw[1], timestamp),
                    filters[2].filter(raw[2], timestamp),
                )
            elif filters[0].value is not None:
                # Điểm khuất tạm thời: không để tọa độ nhiễu kéo lệch bộ lọc.
                x, y, z = (f.value for f in filters)
            else:
                x, y, z = raw

            result.append(SimpleNamespace(
                x=x, y=y, z=z,
                visibility=confidence,
                presence=float(getattr(landmark, "presence", confidence) or confidence),
            ))
        return result


def _visibility(landmark):
    """Đọc confidence an toàn giữa MediaPipe Solutions và Tasks."""
    value = getattr(landmark, "visibility", None)
    if value is None:
        value = getattr(landmark, "presence", 1.0)
    return float(value or 0.0)


def _ccw(ax, ay, bx, by, cx, cy):
    return (cy - ay) * (bx - ax) > (by - ay) * (cx - ax)


def segments_intersect(p1, p2, p3, p4):
    """Kiểm tra 2 đoạn thẳng (cẳng tay trái và cẳng tay phải) có cắt chéo nhau không."""
    x1, y1 = p1
    x2, y2 = p2
    x3, y3 = p3
    x4, y4 = p4
    return (
        _ccw(x1, y1, x3, y3, x4, y4) != _ccw(x2, y2, x3, y3, x4, y4)
        and _ccw(x1, y1, x2, y2, x3, y3) != _ccw(x1, y1, x2, y2, x4, y4)
    )


class GestureTracker:
    """Phân tích khung xương toàn thân (đầu, tay, thân, chân) ra lệnh điều khiển game."""

    def __init__(self):
        self.lock = threading.Lock()
        self.smoother = LandmarkSmoother()
        self.base = None  # [anchor_x, shoulder_y, hip_y]
        self.calib_until = 0.0
        self._move_filtered = None
        self._last_update_t = None

        # Trạng thái phòng thủ (chéo tay trước ngực)
        self.block_on = False
        self._block_t0 = None
        self._block_off_t0 = None

        # Trạng thái di chuyển (tracking phần chân)
        self.is_moving = False
        self._moving_until = 0.0
        self._hist = deque()  # timestamp, leg/body positions, confidence and landmark source per leg

        # Chuỗi Ulti: vỗ tay -> giơ cao -> hạ xuống trong cửa sổ thời gian.
        self.ulti_step = 0
        self.ulti_step_t0 = 0.0
        self.ulti_step_events = 0
        self._ulti_raised = False
        self._ulti_lowered = False
        self._ulti_clap_armed = True
        self._ulti_last_t = -1.0
        self._duck_t0 = None
        self.duck_on = False
        self._heavy_raised = False
        self._heavy_last_t = -1.0
        self.heavies = 0

        # Trạng thái đánh thường (độc lập với trạng thái di chuyển của chân)
        self.hand_up = {"L": False, "R": False}
        self.up_t0 = {"L": 0.0, "R": 0.0}
        self.up_valid = {"L": False, "R": False}
        self._prev_ry = {"L": None, "R": None}
        self._prev_t = None
        self.last_punch = 0.0

        self.punches = 0
        self.present = False
        self.hips_ok = False
        self.legs_ok = False
        self.move = 0.0
        self.debug = {}

    def smooth_landmarks(self, landmarks, timestamp):
        """Làm mượt 33 điểm Pose trước khi phân tích cử chỉ và vẽ preview."""
        return self.smoother.process(landmarks, timestamp)

    def recalibrate(self):
        with self.lock:
            self.base = None
            self._hist.clear()
            self.is_moving = False
            self._moving_until = 0.0
            self._move_filtered = None
            self._last_update_t = None

    def reset_ulti_sequence(self):
        """Reset chuỗi cử chỉ Ulti an toàn sau khi kích hoạt, không ảnh hưởng luồng camera."""
        with self.lock:
            self.ulti_step = 0
            self.ulti_step_t0 = 0.0
            self.ulti_step_events = 0
        self._ulti_raised = False
        self._ulti_lowered = False
        self._ulti_clap_armed = False

    def _reset_punch_state(self):
        for k in ("L", "R"):
            self.hand_up[k] = False
            self.up_valid[k] = False

    def _lost(self):
        with self.lock:
            self.present = False
            self.hips_ok = False
            self.legs_ok = False
            self.move = 0.0
            self.block_on = False
            self.is_moving = False
        self._block_t0 = None
        self._block_off_t0 = None
        self.ulti_step = 0
        self._ulti_raised = self._ulti_lowered = False
        self._duck_t0 = None
        self.duck_on = False
        self._heavy_raised = False
        self._moving_until = 0.0
        self._hist.clear()
        self._prev_ry = {"L": None, "R": None}
        self._prev_t = None
        self._move_filtered = 0.0
        self._last_update_t = None
        self.smoother.reset()
        self._reset_punch_state()

    def update(self, lm, t):
        if lm is None:
            self._lost()
            return

        nose = lm[0]
        ls, rs = lm[11], lm[12]
        le, re = lm[13], lm[14]
        lw, rw = lm[15], lm[16]
        lh, rh = lm[23], lm[24]
        lk, rk = lm[25], lm[26]
        la, ra = lm[27], lm[28]

        sw = math.hypot(ls.x - rs.x, ls.y - rs.y)
        if not math.isfinite(sw) or min(_visibility(ls), _visibility(rs)) < 0.30 or sw < 0.04:
            self._lost()
            return

        sx, sy = (ls.x + rs.x) / 2.0, (ls.y + rs.y) / 2.0
        hips_ok = min(_visibility(lh), _visibility(rh)) > 0.30
        if hips_ok:
            hx, hy = (lh.x + rh.x) / 2.0, (lh.y + rh.y) / 2.0
            torso = max(math.hypot(sx - hx, sy - hy), 0.8 * sw)
        else:
            hx, hy = sx, None
            torso = 1.6 * sw

        # --- TRACKING PHẦN CHÂN: ưu tiên từng cổ chân, từng bên dự phòng đầu gối ---
        ankle_l_ok, ankle_r_ok = _visibility(la) > 0.35, _visibility(ra) > 0.35
        knee_l_ok, knee_r_ok = _visibility(lk) > 0.35, _visibility(rk) > 0.35
        ankles_ok = ankle_l_ok and ankle_r_ok
        knees_ok = knee_l_ok and knee_r_ok
        left_leg_ok = ankle_l_ok or knee_l_ok
        right_leg_ok = ankle_r_ok or knee_r_ok
        legs_ok = left_leg_ok and right_leg_ok
        left_source = 2 if ankle_l_ok else (1 if knee_l_ok else 0)
        right_source = 2 if ankle_r_ok else (1 if knee_r_ok else 0)

        fallback_x = hx
        fallback_y = hy if hy is not None else sy + torso
        left_point = la if ankle_l_ok else (lk if knee_l_ok else None)
        right_point = ra if ankle_r_ok else (rk if knee_r_ok else None)
        fl_x, fl_y = (left_point.x, left_point.y) if left_point is not None else (fallback_x, fallback_y)
        fr_x, fr_y = (right_point.x, right_point.y) if right_point is not None else (fallback_x, fallback_y)
        leg_cx = (fl_x + fr_x) / 2.0 if legs_ok else fallback_x

        # Trục vị trí nhân vật: khi thấy chân, ưu tiên chân + hông để bước né cực chuẩn
        if legs_ok:
            anchor_x = 0.55 * leg_cx + 0.25 * hx + 0.20 * sx
        elif hips_ok:
            anchor_x = 0.60 * hx + 0.40 * sx
        else:
            anchor_x = sx

        # --- HIỆU CHỈNH TƯ THẾ ĐỨNG GIỮA (1 giây đầu) ---
        if self.base is None:
            self.base = [anchor_x, sy, hy]
            self.calib_until = t + 1.0
        elif t < self.calib_until:
            self.base[0] += (anchor_x - self.base[0]) * 0.3
            self.base[1] += (sy - self.base[1]) * 0.3
            if hy is not None:
                self.base[2] = hy if self.base[2] is None else self.base[2] + (hy - self.base[2]) * 0.3
        elif self.base[2] is None and hy is not None:
            self.base[2] = hy

        move_raw = (anchor_x - self.base[0]) / sw

        # --- PHÁT HIỆN NGƯỜI CHƠI CÓ ĐANG DI CHUYỂN CHÂN HAY KHÔNG ---
        self._hist.append((
            t, leg_cx, sx, fl_x, fl_y, fr_x, fr_y,
            legs_ok, left_source, right_source,
        ))
        while len(self._hist) > 2 and (t - self._hist[0][0]) > MOVE_HISTORY_SEC:
            self._hist.popleft()

        leg_speed = 0.0
        foot_step_speed = 0.0
        body_speed = 0.0
        step_lift_delta = 0.0
        if len(self._hist) >= 2:
            (
                t0, lcx0, sx0, flx0, fly0, frx0, fry0,
                lok0, left_source0, right_source0,
            ) = self._hist[0]
            dt_win = max(t - t0, 1e-3)
            body_speed = abs(sx - sx0) / (sw * dt_win)
            if legs_ok and lok0:
                leg_speed = abs(leg_cx - lcx0) / (sw * dt_win)
                # Chỉ so tốc độ từng bàn chân khi nguồn landmark không đổi (tránh nhảy khi đổi cổ chân/đầu gối).
                if left_source == left_source0 and right_source == right_source0:
                    sp_l = math.hypot(fl_x - flx0, fl_y - fly0) / (sw * dt_win)
                    sp_r = math.hypot(fr_x - frx0, fr_y - fry0) / (sw * dt_win)
                    foot_step_speed = max(sp_l, sp_r)
                    lift_now = abs(fl_y - fr_y) / sw
                    lift_old = abs(fly0 - fry0) / sw
                    step_lift_delta = abs(lift_now - lift_old)

        moving_now = (
            (legs_ok and (
                leg_speed > LEG_SPEED_THR
                or foot_step_speed > FOOT_STEP_SPEED_THR
                or step_lift_delta > STEP_LIFT_DELTA_THR
            ))
            or (not legs_ok and body_speed > BODY_SPEED_THR)
        )

        if moving_now:
            self._moving_until = t + MOVE_STOP_HOLD
        is_moving = moving_now or (t < self._moving_until)

        # Deadzone nhỏ + lọc thời gian ngắn để vị trí nhân vật bớt rung nhưng không trễ bước né.
        if abs(move_raw) < MOVE_INPUT_DEADZONE:
            move_raw = 0.0
        dt_input = (t - self._last_update_t) if self._last_update_t is not None else 1.0 / 30.0
        dt_input = min(max(dt_input, 1.0 / 120.0), 0.15)
        move_alpha = 1.0 - math.exp(-dt_input / max(MOVE_INPUT_SMOOTH_TAU, 1e-3))
        if self._move_filtered is None:
            self._move_filtered = move_raw
        else:
            self._move_filtered += move_alpha * (move_raw - self._move_filtered)
        self._last_update_t = t
        move = self._move_filtered

        # Chỉ tự hiệu chỉnh nhẹ khi đang đứng yên gần giữa sân.
        if t >= self.calib_until and not is_moving and abs(move_raw) < 0.25:
            self.base[0] += (anchor_x - self.base[0]) * 0.008
            self.base[1] += (sy - self.base[1]) * 0.008

        # --- PHÂN TÍCH TƯ THẾ HAI TAY ---
        wl_ok, wr_ok = _visibility(lw) > 0.38, _visibility(rw) > 0.38
        el_ok, er_ok = _visibility(le) > 0.32, _visibility(re) > 0.32
        nose_ok = _visibility(nose) > 0.25

        nose_ry = (nose.y - sy) / sw
        ryl = (lw.y - sy) / sw
        ryr = (rw.y - sy) / sw
        rtl = (lw.y - sy) / torso
        rtr = (rw.y - sy) / torso

        # Vận tốc dọc cổ tay (dương = vung đi xuống nhanh)
        dt_frame = (t - self._prev_t) if self._prev_t is not None else 0.0
        vy_l = vy_r = 0.0
        if dt_frame > 1e-3:
            if wl_ok and self._prev_ry["L"] is not None:
                vy_l = (ryl - self._prev_ry["L"]) / dt_frame
            if wr_ok and self._prev_ry["R"] is not None:
                vy_r = (ryr - self._prev_ry["R"]) / dt_frame
        self._prev_ry["L"] = ryl if wl_ok else None
        self._prev_ry["R"] = ryr if wr_ok else None
        self._prev_t = t

        # --- ĐÒN THỦ: ĐẶT CHÉO TAY TRƯỚC NGỰC (HÌNH CHỮ X) ---
        in_chest_band = (
            BLOCK_CHEST_Y_MIN <= rtl <= BLOCK_CHEST_Y_MAX
            and BLOCK_CHEST_Y_MIN <= rtr <= BLOCK_CHEST_Y_MAX
            and lw.y > nose.y + 0.08 * sw
            and rw.y > nose.y + 0.08 * sw
        )
        inside_chest_x = (
            abs(lw.x - sx) < 0.88 * sw and abs(rw.x - sx) < 0.88 * sw
        )
        wrists_crossed = (lw.x - rw.x) * (ls.x - rs.x) < 0
        forearms_crossed = (
            el_ok
            and er_ok
            and segments_intersect((le.x, le.y), (lw.x, lw.y), (re.x, re.y), (rw.x, rw.y))
        )
        # Trường hợp hai cổ tay chồng sát ngay giữa ức khi bắt chéo, khuỷu tay mở rộng hơn cổ tay
        tight_x_overlap = (
            el_ok
            and er_ok
            and abs(lw.x - rw.x) < 0.24 * sw
            and abs(le.x - re.x) > abs(lw.x - rw.x) + 0.22 * sw
        )
        crossed_arms = forearms_crossed or wrists_crossed or tight_x_overlap
        block_pose = wl_ok and wr_ok and in_chest_band and inside_chest_x and crossed_arms

        if block_pose:
            self._block_off_t0 = None
            if self._block_t0 is None:
                self._block_t0 = t
            if not self.block_on and (t - self._block_t0) >= BLOCK_HOLD:
                self.block_on = True
        else:
            self._block_t0 = None
            if self.block_on:
                if self._block_off_t0 is None:
                    self._block_off_t0 = t
                elif (t - self._block_off_t0) >= BLOCK_RELEASE:
                    self.block_on = False
                    self._block_off_t0 = None

        # --- CÚI: hạ đầu/thân trên xuống so với đường vai ---
        duck_pose = nose_ok and (
            (nose.y - sy) / sw > DUCK_HEAD_DROP
            or sy - self.base[1] > DUCK_HEAD_DROP * sw
        )
        if duck_pose:
            if self._duck_t0 is None:
                self._duck_t0 = t
            self.duck_on = (t - self._duck_t0) >= DUCK_HOLD
        else:
            self._duck_t0 = None
            self.duck_on = False

        # --- ULTI 3 bước: vỗ tay ở ngực, giơ hai tay, hạ cả hai tay ---
        ulti_pose = (
            nose_ok
            and wl_ok
            and wr_ok
            and ryl < nose_ry - ULTI_ABOVE_NOSE
            and ryr < nose_ry - ULTI_ABOVE_NOSE
        )
        clap_pose = (wl_ok and wr_ok and abs(lw.x - rw.x) < ULTI_CLAP_DISTANCE * sw
                     and BLOCK_CHEST_Y_MIN <= rtl <= BLOCK_CHEST_Y_MAX
                     and BLOCK_CHEST_Y_MIN <= rtr <= BLOCK_CHEST_Y_MAX)
        if self.ulti_step and t - self.ulti_step_t0 > ULTI_STEP_WINDOW:
            self.ulti_step = 0
            self._ulti_raised = self._ulti_lowered = False
        if clap_pose and self._ulti_clap_armed and t - self._ulti_last_t > 0.25:
            self.ulti_step = 1
            self.ulti_step_t0 = self._ulti_last_t = t
            self._ulti_raised = self._ulti_lowered = False
            self._ulti_clap_armed = False
            self.ulti_step_events += 1
        if not clap_pose:
            self._ulti_clap_armed = True
        if self.ulti_step == 1 and ulti_pose and t - self.ulti_step_t0 <= ULTI_STEP_WINDOW:
            self.ulti_step = 2
            self._ulti_raised = True
            self.ulti_step_events += 1
        lowered_pose = wl_ok and wr_ok and ryl > 0.12 and ryr > 0.12
        if self.ulti_step == 2 and self._ulti_raised and lowered_pose and t - self.ulti_step_t0 <= ULTI_STEP_WINDOW:
            self.ulti_step = 3
            self._ulti_lowered = True
            self.ulti_step_events += 1
            # Sau khi hoàn tất 3 bước, chuẩn bị sẵn để reset an toàn tránh kẹt trạng thái
            self.ulti_step_t0 = t - max(0.0, ULTI_STEP_WINDOW - 0.5)

        # Heavy: giơ hai tay rồi vung/hạ đồng thời.
        heavy_up = wl_ok and wr_ok and ryl < HEAVY_HAND_UP_Y and ryr < HEAVY_HAND_UP_Y
        heavy_down = wl_ok and wr_ok and ryl > HEAVY_HAND_DOWN_Y and ryr > HEAVY_HAND_DOWN_Y
        if heavy_up:
            self._heavy_raised = True
        heavy_fired = 0
        if self._heavy_raised and heavy_down and t - self._heavy_last_t >= HEAVY_TRACKER_CD:
            heavy_fired = 1
            self._heavy_last_t = t
            self._heavy_raised = False

        # --- ĐÁNH THƯỜNG: CHỈ CẦN GIƠ MỘT TAY LÊN RỒI HẠ XUỐNG ---
        punched = 0
        if self.block_on or block_pose or ulti_pose or self.ulti_step > 0 or heavy_up or self.duck_on:
            # Chỉ tạm ngắt đánh thường khi đang thủ hoặc thực hiện tư thế Ulti.
            # Chuyển động của chân không ảnh hưởng đến thao tác đánh bằng tay.
            self._reset_punch_state()
        else:
            if self.hand_up["L"] and self.hand_up["R"]:
                # Cả 2 tay cùng giơ lên -> tránh nhầm với Ulti
                self.up_valid["L"] = False
                self.up_valid["R"] = False

            # Ngưỡng giơ tay tự nhiên (ngang vai/ngực trên), nhận cả động tác hạ tay nhanh.
            for key, ok, ry, vy in (("L", wl_ok, ryl, vy_l), ("R", wr_ok, ryr, vy_r)):
                if not ok:
                    self.hand_up[key] = False
                    self.up_valid[key] = False
                    continue

                if not self.hand_up[key]:
                    if ry < HAND_UP_PUNCH_Y:
                        self.hand_up[key] = True
                        self.up_t0[key] = t
                        self.up_valid[key] = True
                else:
                    dropped = (ry > HAND_DOWN_PUNCH_Y) or (
                        vy > PUNCH_DOWN_VEL_THR and ry > HAND_UP_PUNCH_Y + 0.06
                    )
                    if dropped:
                        self.hand_up[key] = False
                        dur = t - self.up_t0[key]
                        if (
                            self.up_valid[key]
                            and PUNCH_MIN_DUR <= dur <= PUNCH_MAX_DUR
                            and (t - self.last_punch) >= PUNCH_TRACKER_CD
                            and not punched
                        ):
                            punched = 1
                            self.last_punch = t
                        self.up_valid[key] = False

        with self.lock:
            self.present = True
            self.hips_ok = hips_ok
            self.legs_ok = legs_ok
            self.is_moving = is_moving
            self.move = move
            self.punches += punched
            self.heavies += heavy_fired
            self.debug = {
                "hips_ok": hips_ok,
                "legs_ok": legs_ok,
                "ankles_ok": ankles_ok,
                "is_moving": is_moving,
                "leg_speed": leg_speed,
                "foot_step_speed": foot_step_speed,
                "body_speed": body_speed,
                "move": move,
                "block_pose": block_pose,
                "crossed_arms": crossed_arms,
                "forearms_crossed": forearms_crossed,
                "ulti_pose": ulti_pose,
                "ulti_step": self.ulti_step,
                "clap_pose": clap_pose,
                "duck_pose": duck_pose,
                "heavy_pose": heavy_up,
                "rtl": rtl,
                "rtr": rtr,
                "up_L": self.hand_up["L"],
                "up_R": self.hand_up["R"],
                "ryl": ryl,
                "ryr": ryr,
            }

    def snapshot(self):
        with self.lock:
            punches, heavies, ulti_step = self.punches, self.heavies, self.ulti_step_events
            self.punches = 0
            self.heavies = 0
            self.ulti_step_events = 0
            return {
                "present": self.present,
                "hips_ok": self.hips_ok,
                "legs_ok": self.legs_ok,
                "is_moving": self.is_moving,
                "move": self.move,
                "block": self.block_on,
                "guard": self.block_on,
                "duck": self.duck_on,
                "punches": punches,
                "heavy": heavies > 0,
                "heavies": heavies,
                "ulti": False,
                "ulti_step": ulti_step,
            }


class CameraThread(threading.Thread):
    """Camera + MediaPipe CPU inference với bộ đệm 1 frame để tránh webcam bị trễ."""

    def __init__(self, index=0):
        super().__init__(daemon=True)
        self.index = index
        self.tracker = GestureTracker()
        self.running = True
        self.error = None
        self.status = "Đang khởi động camera..."
        self.frames = 0                 # số frame đã chạy AI
        self.capture_frames = 0
        self.capture_fps = 0.0
        self.inference_fps = 0.0
        self.latency_ms = 0.0
        self._lock = threading.Lock()
        self._frame_lock = threading.Lock()
        self._preview = None
        self._latest_frame = None
        self._latest_frame_time = 0.0
        self._latest_frame_seq = 0
        self._pose = None
        self._last_ts = 0
        self._t0 = time.perf_counter()
        self._capture_thread = None
        self._capture_running = False

        # OpenCV không chiếm nhiều worker CPU song song với MediaPipe.
        try:
            cv2.setUseOptimized(True)
            cv2.setNumThreads(1)
        except Exception:
            pass

    def get_preview(self):
        with self._lock:
            return self._preview

    def _open_camera(self):
        if sys.platform.startswith("win"):
            backends = [cv2.CAP_DSHOW, cv2.CAP_MSMF, cv2.CAP_ANY]
        elif sys.platform == "darwin":
            backends = [cv2.CAP_AVFOUNDATION, cv2.CAP_ANY]
        else:
            backends = [cv2.CAP_ANY]

        for backend in backends:
            cap = cv2.VideoCapture(self.index, backend)
            if not cap.isOpened():
                cap.release()
                continue

            # Độ phân giải vừa đủ cho full-body Pose, FPS mục tiêu 30 và buffer tối thiểu.
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            cap.set(cv2.CAP_PROP_FPS, 30)
            try:
                cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            except Exception:
                pass

            for _ in range(20):
                ok, _frame = cap.read()
                if ok:
                    return cap
                time.sleep(0.05)
            cap.release()
        return None

    def _make_detector(self):
        if MP_BACKEND == "solutions":
            # Model 0 nhẹ hơn, phù hợp CPU; smoothing thích ứng được thực hiện phía tracker.
            self._pose = mp.solutions.pose.Pose(
                static_image_mode=False,
                model_complexity=0,
                smooth_landmarks=False,
                enable_segmentation=False,
                min_detection_confidence=0.50,
                min_tracking_confidence=0.55,
            )
            return

        if not os.path.exists(MODEL_FILE):
            self.status = "Đang tải mô hình nhận diện (khoảng 6 MB)..."
            model_part = MODEL_FILE + ".part"
            try:
                urllib.request.urlretrieve(MODEL_URL, model_part)
                os.replace(model_part, MODEL_FILE)
            except Exception as ex:
                try:
                    if os.path.exists(model_part):
                        os.remove(model_part)
                except OSError:
                    pass
                raise RuntimeError(
                    "Không tải được mô hình (%s). Tải tại %s và đặt vào thư mục game."
                    % (ex, MODEL_URL)
                )

        # Tasks mặc định dùng CPU; chỉ định tường minh để không phụ thuộc GPU/NVIDIA.
        base_kwargs = {"model_asset_path": MODEL_FILE}
        cpu_delegate = getattr(getattr(mp_python.BaseOptions, "Delegate", object), "CPU", None)
        if cpu_delegate is not None:
            base_kwargs["delegate"] = cpu_delegate
        options = mp_vision.PoseLandmarkerOptions(
            base_options=mp_python.BaseOptions(**base_kwargs),
            running_mode=mp_vision.RunningMode.VIDEO,
            num_poses=1,
            min_pose_detection_confidence=0.50,
            min_pose_presence_confidence=0.50,
            min_tracking_confidence=0.55,
            output_segmentation_masks=False,
        )
        self._pose = mp_vision.PoseLandmarker.create_from_options(options)

    def _detect(self, rgb, frame_timestamp=None):
        if MP_BACKEND == "solutions":
            result = self._pose.process(rgb)
            return result.pose_landmarks.landmark if result.pose_landmarks else None

        image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        now = frame_timestamp if frame_timestamp is not None else time.perf_counter()
        timestamp_ms = int((now - self._t0) * 1000)
        if timestamp_ms <= self._last_ts:
            timestamp_ms = self._last_ts + 1
        self._last_ts = timestamp_ms
        result = self._pose.detect_for_video(image, timestamp_ms)
        return result.pose_landmarks[0] if result.pose_landmarks else None

    def _capture_loop(self, cap):
        self._capture_running = True
        last_fps_t = time.perf_counter()
        frames_in_window = 0
        failed_reads = 0
        try:
            while self.running:
                ok, frame = cap.read()
                if not ok:
                    failed_reads += 1
                    if failed_reads >= 10:
                        self.status = "Camera mất tín hiệu, đang thử đọc lại..."
                    if failed_reads >= 200:
                        self.error = "Camera không gửi được hình sau nhiều lần đọc thử."
                        self.running = False
                        break
                    time.sleep(0.005)
                    continue

                failed_reads = 0
                captured_at = time.perf_counter()
                with self._frame_lock:
                    self._latest_frame = frame
                    self._latest_frame_time = captured_at
                    self._latest_frame_seq += 1
                self.capture_frames += 1
                frames_in_window += 1

                elapsed = captured_at - last_fps_t
                if elapsed >= 1.0:
                    self.capture_fps = frames_in_window / elapsed
                    frames_in_window = 0
                    last_fps_t = captured_at
        except Exception as ex:
            self.error = "Lỗi đọc webcam: %s: %s" % (type(ex).__name__, ex)
            self.status = "Camera mất tín hiệu"
            self.running = False
        finally:
            self._capture_running = False

    def _get_newest_frame(self, previous_seq):
        with self._frame_lock:
            if self._latest_frame is None or self._latest_frame_seq == previous_seq:
                return None
            # Chỉ giữ frame mới nhất, không xếp hàng các frame cũ gây tăng độ trễ.
            return (
                self._latest_frame.copy(),
                self._latest_frame_time,
                self._latest_frame_seq,
            )

    @staticmethod
    def _safe_pt(landmark, w, h):
        x = getattr(landmark, "x", None)
        y = getattr(landmark, "y", None)
        if x is None or y is None or not (math.isfinite(x) and math.isfinite(y)):
            return None
        px = max(-w, min(w * 2, int(x * w)))
        py = max(-h, min(h * 2, int(y * h)))
        return (px, py)

    @staticmethod
    def _draw_skeleton(frame, landmarks, is_moving, block_on):
        h, w = frame.shape[:2]
        wrist_edges = ((13, 15), (14, 16))
        for a, b in SKELETON_UPPER:
            if _visibility(landmarks[a]) > 0.3 and _visibility(landmarks[b]) > 0.3:
                pa = CameraThread._safe_pt(landmarks[a], w, h)
                pb = CameraThread._safe_pt(landmarks[b], w, h)
                if pa is None or pb is None:
                    continue
                highlighted = block_on and (a, b) in wrist_edges
                color = (255, 225, 40) if highlighted else (0, 255, 120)
                cv2.line(frame, pa, pb, color, 4 if highlighted else 3)

        leg_color = (0, 165, 255) if is_moving else (230, 255, 90)
        for a, b in SKELETON_LEGS:
            if _visibility(landmarks[a]) > 0.3 and _visibility(landmarks[b]) > 0.3:
                pa = CameraThread._safe_pt(landmarks[a], w, h)
                pb = CameraThread._safe_pt(landmarks[b], w, h)
                if pa is None or pb is None:
                    continue
                cv2.line(frame, pa, pb, leg_color, 4)

        for index in (0, 11, 12, 13, 14, 15, 16, 23, 24):
            if _visibility(landmarks[index]) > 0.3:
                pt = CameraThread._safe_pt(landmarks[index], w, h)
                if pt is not None:
                    cv2.circle(frame, pt, 5, (0, 160, 255), -1)
        for index in (25, 26, 27, 28, 29, 30, 31, 32):
            if _visibility(landmarks[index]) > 0.3:
                pt = CameraThread._safe_pt(landmarks[index], w, h)
                if pt is not None:
                    cv2.circle(frame, pt, 6, leg_color, -1)

    def run(self):
        cap = None
        try:
            self.status = "Đang mở camera..."
            cap = self._open_camera()
            if cap is None:
                self.error = (
                    "Không mở được camera %d. Thử --camera 1 hoặc chạy --keyboard."
                    % self.index
                )
                return

            # Capture chạy trước lúc nạp model để webcam luôn bỏ frame cũ trong thời gian khởi động.
            self._t0 = time.perf_counter()
            self._last_ts = 0
            self._capture_thread = threading.Thread(
                target=self._capture_loop,
                args=(cap,),
                name="CameraCapture",
                daemon=True,
            )
            self._capture_thread.start()

            self.status = "Đang nạp mô hình nhận diện CPU..."
            self._make_detector()
            self.status = "Camera OK - MediaPipe CPU"

            previous_seq = 0
            fps_window_t = time.perf_counter()
            processed_in_window = 0
            while self.running:
                newest = self._get_newest_frame(previous_seq)
                if newest is None:
                    time.sleep(0.002)
                    continue

                frame, frame_timestamp, previous_seq = newest
                self.frames += 1
                frame = cv2.flip(frame, 1)
                landmarks = None
                try:
                    rgb = np.ascontiguousarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
                    landmarks = self._detect(rgb, frame_timestamp)
                    landmarks = self.tracker.smooth_landmarks(landmarks, frame_timestamp)
                    self.tracker.update(landmarks, frame_timestamp)
                except Exception as track_ex:
                    # Bắt lỗi nhận diện từng frame (ví dụ khi vung tay nhanh lúc tung Ulti)
                    # để GIỮ luồng video camera luôn sống và không bị treo/ngắt kết nối.
                    self.status = "Đang khôi phục nhận diện (%s)" % type(track_ex).__name__
                    landmarks = None

                if landmarks is not None:
                    try:
                        self._draw_skeleton(
                            frame,
                            landmarks,
                            self.tracker.is_moving,
                            self.tracker.block_on,
                        )
                    except Exception:
                        pass

                try:
                    preview = cv2.resize(frame, (PREVIEW_W, PREVIEW_H), interpolation=cv2.INTER_AREA)
                    preview = np.ascontiguousarray(cv2.cvtColor(preview, cv2.COLOR_BGR2RGB))
                    with self._lock:
                        self._preview = preview
                except Exception:
                    pass

                self.latency_ms = max(0.0, (time.perf_counter() - frame_timestamp) * 1000.0)
                processed_in_window += 1
                elapsed = time.perf_counter() - fps_window_t
                if elapsed >= 1.0:
                    self.inference_fps = processed_in_window / elapsed
                    processed_in_window = 0
                    fps_window_t = time.perf_counter()

        except Exception as ex:
            traceback.print_exc()
            self.error = "%s: %s" % (type(ex).__name__, ex)
            self.status = "Lỗi camera / MediaPipe"
        finally:
            self.running = False
            if cap is not None:
                cap.release()
            if self._capture_thread is not None and self._capture_thread.is_alive():
                self._capture_thread.join(timeout=0.75)
            if self._pose is not None:
                try:
                    self._pose.close()
                except Exception:
                    pass
                self._pose = None

    def stop(self):
        self.running = False
        if self.is_alive() and threading.current_thread() is not self:
            self.join(timeout=2.0)

