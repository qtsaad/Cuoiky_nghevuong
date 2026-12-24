# -*- coding: utf-8 -*-
"""
NGHÊ VƯƠNG - HẮC ÁM
File khởi chạy chính (main.py).

Cài đặt:
    pip install -r requirements.txt

Chạy:
    python main.py                  # dùng camera mặc định
    python main.py --camera 1       # chọn camera khác
    python main.py --keyboard       # chơi bằng bàn phím (không cần camera)
    python main.py --skip-intro     # bỏ qua video, vào thẳng form nhập thông tin người chơi
"""

import argparse
import sys

import pygame

from battle import BattleScene
from config import FPS, H, INTRO_VIDEO_FILE, W
from leaderboard import Leaderboard
from player import PlayerRegistry
from renderer import build_background
from screens import (
    HomeScreen,
    InfoScreen,
    LoseScreen,
    MenuScreen,
    ReadyScreen,
    TutorialPopup,
    VersusScreen,
    VideoIntroScreen,
    WinScreen,
)
from tracker import CameraThread, HAS_MEDIAPIPE, MP_NOTE
from ui_components import make_font


def poll_input(cam, keyboard_events):
    inp = {
        "present": False,
        "hips_ok": True,
        "legs_ok": True,
        "is_moving": False,
        "move": 0.0,
        "block": False,
        "guard": False,
        "duck": False,
        "punches": 0,
        "heavy": False,
        "heavies": 0,
        "ulti": False,
        "ulti_step": 0,
    }
    if cam is not None:
        snap = cam.tracker.snapshot()
        inp.update(snap)
        # Đồng bộ cờ phòng thủ giữa guard và block
        if inp.get("guard") or inp.get("block"):
            inp["block"] = True
            inp["guard"] = True
        # Đồng bộ cờ đòn đánh mạnh (heavy / heavies)
        if inp.get("heavy") and not inp.get("heavies"):
            inp["heavies"] = 1
        elif inp.get("heavies", 0) > 0:
            inp["heavy"] = True

    keys = pygame.key.get_pressed()
    if keys[pygame.K_k]:
        inp["block"] = True
        inp["guard"] = True
    if keys[pygame.K_s] or keys[pygame.K_DOWN]:
        inp["duck"] = True
    if keys[pygame.K_a] or keys[pygame.K_LEFT]:
        inp["move"] = -1.6
        inp["is_moving"] = True
    elif keys[pygame.K_d] or keys[pygame.K_RIGHT]:
        inp["move"] = 1.6
        inp["is_moving"] = True

    inp["punches"] += keyboard_events.count("punch")
    heavy_kb = keyboard_events.count("heavy")
    if heavy_kb > 0:
        inp["heavies"] += heavy_kb
        inp["heavy"] = True
    if "ulti" in keyboard_events:
        inp["ulti"] = True
    return inp


def main():
    parser = argparse.ArgumentParser(description="Nghê Vương - Hắc Ám (Motion Boss Fight)")
    parser.add_argument("--camera", type=int, default=0, help="Chỉ số camera (mặc định 0)")
    parser.add_argument("--keyboard", action="store_true", help="Chơi bằng bàn phím, không dùng camera")
    parser.add_argument("--video", type=str, default=INTRO_VIDEO_FILE, help="Đường dẫn file video intro .mp4")
    parser.add_argument("--skip-intro", action="store_true", help="Bỏ qua màn hình Video intro")
    args = parser.parse_args()

    keyboard_only = args.keyboard
    notice = ""
    if not keyboard_only and not HAS_MEDIAPIPE:
        notice = (
            "Không nạp được mediapipe (%s). Cài bằng: pip install mediapipe -> tạm dùng chế độ bàn phím."
            % (MP_NOTE or "chưa cài")
        )
        print(notice)
        keyboard_only = True

    pygame.init()
    pygame.display.set_caption("Nghê Vương - Hắc Ám | Đánh Boss Bằng Chuyển Động")
    screen = pygame.display.set_mode((W, H))
    clock = pygame.time.Clock()

    fonts = {
        "xs": make_font(14),
        "sm": make_font(17),
        "md": make_font(22, True),
        "lg": make_font(36, True),
        "big": make_font(56, True),
        "huge": make_font(86, True),
    }

    cam = None
    if not keyboard_only:
        cam = CameraThread(args.camera)
        cam.start()

    bg = build_background()
    leaderboard = Leaderboard()

    # Khởi tạo toàn bộ các màn hình tách biệt theo đúng luồng:
    # HOME -> INTRO_VIDEO -> TUTORIAL_POPUP -> CHARACTER_SELECT -> READY -> VERSUS -> BATTLE
    registry = PlayerRegistry()
    profile = None

    home_screen = HomeScreen(bg, fonts, camera_index=args.camera, master_volume=1.0)
    video_screen = None
    info_screen = InfoScreen(bg, fonts)
    menu_screen = MenuScreen(bg, fonts)
    tutorial_popup = TutorialPopup(fonts)
    ready_screen = ReadyScreen(bg, fonts, cam, keyboard_only)
    versus_screen = VersusScreen(fonts)
    battle_scene = BattleScene(bg, fonts, menu_screen.selected_character, cam, keyboard_only)
    lose_screen = LoseScreen(fonts)
    win_screen = WinScreen(fonts, leaderboard)

    def start_intro_video():
        nonlocal video_screen
        if video_screen is not None:
            video_screen.close()
        video_screen = VideoIntroScreen(fonts, args.video, master_volume=home_screen.master_volume)
        return "intro_video"

    def open_tutorial_step():
        if video_screen is not None:
            video_screen.close()
        tutorial_popup.open(button_label="CHỌN NHÂN VẬT")
        return "tutorial_popup"

    def go_info(clear):
        info_screen.open(clear=clear)
        return "info"

    def switch_camera(new_idx):
        nonlocal cam
        if keyboard_only:
            return
        try:
            if cam is not None:
                cam.stop()
            cam = CameraThread(int(new_idx))
            cam.start()
            ready_screen.cam = cam
            battle_scene.cam = cam
            home_screen.camera_index = int(new_idx)
        except Exception:
            pass

    # LUÔN khởi động tại Màn hình chính (Home Menu) — không tự chạy video hay vào thẳng chọn nhân vật
    state = "home"
    running = True

    while running:
        dt = min(clock.tick(FPS) / 1000.0, 0.05)
        mouse_pos = pygame.mouse.get_pos()
        kb_events = []

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
                break

            # Popup Hướng dẫn khi mở đè từ màn khác (không phải step tutorial_popup riêng biệt)
            if state != "tutorial_popup" and tutorial_popup.visible:
                tutorial_popup.handle_event(event)
                continue

            # Phím tắt chung
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_F1:
                    battle_scene.show_debug = not battle_scene.show_debug
                elif event.key == pygame.K_h and state in ("character_select", "ready", "battle"):
                    tutorial_popup.open(button_label="ĐÃ HIỂU!")
                    continue

            if state == "home":
                nxt = home_screen.handle_event(event)
                if nxt == "intro_video":
                    state = start_intro_video()
                elif nxt == "quit":
                    running = False
                elif isinstance(nxt, tuple) and nxt[0] == "switch_camera":
                    switch_camera(nxt[1])

            elif state == "intro_video":
                if video_screen is not None:
                    nxt = video_screen.handle_event(event)
                    if nxt == "tutorial_popup":
                        state = open_tutorial_step()

            elif state == "tutorial_popup":
                if tutorial_popup.handle_event(event):
                    tutorial_popup.close()
                    state = "character_select"

            elif state == "info":
                if info_screen.handle_event(event) == "submit":
                    profile = info_screen.profile
                    registry.register(profile)
                    menu_screen.player_name = profile.name
                    info_screen.close()
                    ready_screen.reset()
                    state = "ready"

            elif state == "character_select":
                nxt = menu_screen.handle_event(event)
                if nxt == "open_tutorial":
                    tutorial_popup.open(button_label="ĐÃ HIỂU!")
                elif nxt == "info":
                    state = go_info(clear=True)
                elif nxt == "video":
                    state = start_intro_video()
                elif nxt == "proceed_to_battle":
                    if profile is None:
                        state = go_info(clear=False)
                    else:
                        ready_screen.reset()
                        state = "ready"
                elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    state = "home"

            elif state == "ready":
                nxt = ready_screen.handle_event(event)
                if nxt == "menu":
                    state = "character_select"
                elif isinstance(nxt, tuple) and nxt[0] == "switch_camera":
                    switch_camera(nxt[1])
                elif nxt in ("battle", "versus"):
                    battle_scene.reset(menu_screen.selected_character)
                    state = "battle"

            elif state == "versus":
                nxt = versus_screen.handle_event(event)
                if nxt == "menu":
                    state = "character_select"
                elif nxt == "battle":
                    battle_scene.reset(menu_screen.selected_character)
                    state = "battle"

            elif state == "battle":
                if battle_scene.btn_help.clicked(event):
                    tutorial_popup.open(button_label="ĐÃ HIỂU!")
                elif battle_scene.btn_menu.clicked(event):
                    state = "character_select"
                elif battle_scene.btn_sim_win.clicked(event):
                    win_screen.open(battle_scene.get_stats(), profile)
                    state = "win"
                elif battle_scene.btn_sim_lose.clicked(event):
                    state = "lose"
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        state = "character_select"
                    elif event.key == pygame.K_j:
                        kb_events.append("punch")
                    elif event.key == pygame.K_l:
                        kb_events.append("heavy")
                    elif event.key == pygame.K_u:
                        kb_events.append("ulti")
                    elif event.key == pygame.K_c and cam:
                        cam.tracker.recalibrate()
                    elif event.key == pygame.K_r:
                        battle_scene.reset(menu_screen.selected_character)

            elif state == "lose":
                nxt = lose_screen.handle_event(event)
                if nxt == "retry":
                    battle_scene.reset(menu_screen.selected_character)
                    state = "battle"
                elif nxt == "menu":
                    state = "home"

            elif state == "win":
                nxt = win_screen.handle_event(event)
                if nxt == "retry":
                    # Chơi lại (Đổi nhân vật) -> về màn chọn nhân vật
                    state = "character_select"
                elif nxt == "menu":
                    # Đổi người chơi -> reset & về màn nhập thông tin
                    profile = None
                    menu_screen.player_name = ""
                    state = go_info(clear=True)

        if not running:
            break

        inp = poll_input(cam, kb_events)

        # Cập nhật logic theo màn hình hiện tại (tạm dừng nếu popup hướng dẫn đang mở)
        if state == "home":
            home_screen.update(dt)
        elif state == "intro_video":
            if video_screen is not None and video_screen.update(dt) == "tutorial_popup":
                state = open_tutorial_step()
        elif state == "tutorial_popup":
            home_screen.update(dt)
        elif not tutorial_popup.visible:
            if state == "info":
                info_screen.update(dt)
            elif state == "character_select":
                menu_screen.update(dt)
            elif state == "ready":
                if ready_screen.update(dt, inp) == "versus":
                    versus_screen.reset()
                    state = "versus"
            elif state == "versus":
                if versus_screen.update(dt) == "battle":
                    battle_scene.reset(menu_screen.selected_character)
                    state = "battle"
            elif state == "battle":
                res = battle_scene.update(dt, inp)
                if res == "lose":
                    state = "lose"
                elif res == "win":
                    win_screen.open(battle_scene.get_stats(), profile)
                    state = "win"

        # Vẽ màn hình
        if state == "home":
            home_screen.draw(screen, mouse_pos)
        elif state == "intro_video":
            if video_screen is not None:
                video_screen.draw(screen, mouse_pos)
        elif state == "tutorial_popup":
            home_screen.draw(screen, (-1, -1))
            tutorial_popup.draw(screen, mouse_pos)
        elif state == "info":
            info_screen.draw(screen, mouse_pos)
        elif state == "character_select":
            menu_screen.draw(screen, mouse_pos)
        elif state == "ready":
            ready_screen.draw(screen, mouse_pos, menu_screen.selected_character, notice)
        elif state == "versus":
            versus_screen.draw(screen, mouse_pos, menu_screen.selected_character)
        elif state == "battle":
            battle_scene.draw(screen, mouse_pos)
        elif state == "lose":
            battle_scene.draw(screen, (-1, -1))
            lose_screen.draw(screen, mouse_pos, battle_scene.get_stats())
        elif state == "win":
            battle_scene.draw(screen, (-1, -1))
            win_screen.draw(screen, mouse_pos)

        if state != "tutorial_popup":
            tutorial_popup.draw(screen, mouse_pos)
        pygame.display.flip()

    if video_screen is not None:
        video_screen.close()
    if cam:
        cam.stop()
    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()
