# -*- coding: utf-8 -*-
"""Comprehensive unit, regression, OpenCV template, Win32 struct, and headless UI tests for Pirate Token Farm."""

import ctypes
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import time
import types
import unittest
from unittest.mock import patch

import cv2
import mss
import numpy as np

os.environ["PIRATE_HEADLESS"] = "1"
ROOT = Path(__file__).resolve().parent.parent
ART = Path(tempfile.gettempdir()) / "pirate_token_farm_test_art"
ART.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(ROOT))

import tkinter as tk
import fortnite_farm as ff


class TestWin32AndInputSafety(unittest.TestCase):
    def test_input_struct_size_and_ctypes_prototypes(self):
        expected = 40 if ctypes.sizeof(ctypes.c_void_p) == 8 else 28
        self.assertEqual(ctypes.sizeof(ff.INPUT), expected)
        self.assertIsNotNone(ff.user32.GetForegroundWindow.restype)
        self.assertIsNotNone(ff.user32.IsIconic.argtypes)
        self.assertEqual(ff.user32.SendInput.restype, ctypes.wintypes.UINT)

    def test_extended_key_flag_on_arrows_and_scan_code_on_wasd(self):
        sent_inputs = []

        def fake_send(count, p_inputs, cb_size):
            inp = ctypes.cast(p_inputs, ctypes.POINTER(ff.INPUT)).contents
            sent_inputs.append((inp.type, inp.ii.ki.wScan, inp.ii.ki.dwFlags))
            return 1

        with patch.object(ff.user32, "SendInput", side_effect=fake_send):
            ff.send_key_hw("w", True)
            ff.send_key_hw("right", True)
            ff.send_key_hw("right", False)

        self.assertEqual(len(sent_inputs), 3)
        self.assertEqual(sent_inputs[0][1], 0x11)
        self.assertEqual(sent_inputs[0][2] & ff.KEYEVENTF_EXTENDEDKEY, 0)
        self.assertTrue(sent_inputs[1][2] & ff.KEYEVENTF_EXTENDEDKEY)
        self.assertTrue(sent_inputs[2][2] & ff.KEYEVENTF_EXTENDEDKEY)
        self.assertTrue(sent_inputs[2][2] & ff.KEYEVENTF_KEYUP)

    def test_send_mouse_button_left_and_right_flags(self):
        mouse_flags = []

        def fake_send(count, p_inputs, cb_size):
            inp = ctypes.cast(p_inputs, ctypes.POINTER(ff.INPUT)).contents
            mouse_flags.append((inp.type, inp.ii.mi.dwFlags))
            return 1

        with patch.object(ff.user32, "SendInput", side_effect=fake_send):
            ff.send_mouse_button(True)
            ff.send_mouse_button(False, "left")
            ff.send_mouse_button(True, "right")
            ff.send_mouse_button(False, "right")

        self.assertEqual(mouse_flags, [
            (ff.INPUT_MOUSE, ff.MOUSEEVENTF_LEFTDOWN),
            (ff.INPUT_MOUSE, ff.MOUSEEVENTF_LEFTUP),
            (ff.INPUT_MOUSE, ff.MOUSEEVENTF_RIGHTDOWN),
            (ff.INPUT_MOUSE, ff.MOUSEEVENTF_RIGHTUP),
        ])

    def test_active_fortnite_hwnd_excludes_self_and_minimized(self):
        with patch.object(ff.user32, "GetForegroundWindow", return_value=12345), \
             patch.object(ff.user32, "IsIconic", return_value=0), \
             patch.object(ff.user32, "GetWindowTextLengthW", return_value=17), \
             patch.object(ff.user32, "GetWindowTextW", side_effect=lambda h, b, n: setattr(b, "value", "Pirate Token Farm") or 17):
            self.assertIsNone(ff.active_fortnite_hwnd(allow_any_window=False))
            self.assertIsNone(ff.active_fortnite_hwnd(allow_any_window=True))

        with patch.object(ff.user32, "GetForegroundWindow", return_value=12345), \
             patch.object(ff.user32, "IsIconic", return_value=1):
            self.assertIsNone(ff.active_fortnite_hwnd(allow_any_window=False))

        with patch.object(ff.user32, "GetForegroundWindow", return_value=55555), \
             patch.object(ff.user32, "IsIconic", return_value=0), \
             patch.object(ff.user32, "GetWindowTextLengthW", return_value=8), \
             patch.object(ff.user32, "GetWindowTextW", side_effect=lambda h, b, n: setattr(b, "value", "Fortnite") or 8):
            self.assertEqual(ff.active_fortnite_hwnd(allow_any_window=False), 55555)


class TestMatcherTemplates(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.matcher = ff.Matcher()

    def test_all_five_templates_loaded_and_match_exact_crops(self):
        expected = {
            "play_again",
            "play_button",
            "menu_button",
            "return_lobby",
            "connecting",
            "mode_squad_fill",
            "mode_solo",
            "esc_gotovo",
            "play_again_en",
            "play_button_en",
            "return_lobby_en",
            "connecting_en",
            "mode_squad_fill_en",
            "mode_fill_en",
            "mode_solo_en",
            "esc_done_en",
            "continue_btn",
            "continue_btn_en",
            "claim_btn",
            "claim_btn_en",
        }
        self.assertEqual(set(self.matcher.data.keys()), expected)
        for name in expected:
            tpl = cv2.imdecode(np.fromfile(str(ff.TEMPLATES / f"{name}.png"), dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
            canvas = np.full((tpl.shape[0] + 120, tpl.shape[1] + 160), 32, dtype=np.uint8)
            canvas[60:60 + tpl.shape[0], 80:80 + tpl.shape[1]] = tpl
            score, box = self.matcher.find(canvas, name)
            self.assertIsNotNone(box, f"{name} failed to match own template")
            self.assertGreaterEqual(score, 0.88, f"{name} score too low: {score}")

    def test_connecting_halo_rejects_flat_screens_and_accepts_seasonal_backgrounds(self):
        tpl = cv2.imdecode(np.fromfile(str(ff.TEMPLATES / "connecting.png"), dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
        fg = tpl > 195
        h, w = tpl.shape

        for flat_val in (0, 128, 255):
            flat = np.full((h + 120, w + 160), flat_val, dtype=np.uint8)
            score, box = self.matcher.find(flat, "connecting")
            self.assertIsNone(box, f"False positive on flat={flat_val} (score={score})")
            self.assertLess(score, 0.25)

        for bg_mode in ("dark", "blue_tint", "noisy"):
            canvas = np.full((h + 120, w + 160), 18 if bg_mode == "dark" else 95, dtype=np.uint8)
            if bg_mode == "noisy":
                rng = np.random.default_rng(7)
                canvas = rng.integers(35, 110, size=canvas.shape, dtype=np.uint8)
            patch_roi = canvas[60:60 + h, 80:80 + w]
            patch_roi[fg] = tpl[fg]
            score, box = self.matcher.find(canvas, "connecting")
            self.assertIsNotNone(box, f"Missed connecting badge on {bg_mode} (score={score})")
            self.assertGreaterEqual(score, 0.90)


class TestAppAndUI(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.orig_cfg_path = ff.CONFIG
        self.tmp_cfg = Path(self.tmpdir.name) / "settings.json"
        ff.CONFIG = self.tmp_cfg
        self.root = tk.Tk()
        self.app = ff.App(self.root)

    def tearDown(self):
        try:
            self.root.destroy()
        except Exception:
            pass
        ff.CONFIG = self.orig_cfg_path
        self.tmpdir.cleanup()

    def test_legacy_no_method_migration_and_atomic_save(self):
        self.tmp_cfg.write_text(json.dumps({"no_method": True, "method": 2, "min": 5, "max": 9, "turn_px": 3100}), encoding="utf-8")
        self.app._load()
        self.assertEqual(self.app.live("method"), 0)
        self.assertEqual(self.app.live("min"), 5)
        self.assertEqual(self.app.live("max"), 9)
        self.assertEqual(self.app.live("turn_px"), 3100)

        self.app.set_cfg("turn_px", 2600)
        self.app.save()
        self.assertTrue(self.tmp_cfg.exists())
        self.assertFalse(self.tmp_cfg.with_suffix(".tmp").exists())
        loaded = json.loads(self.tmp_cfg.read_text(encoding="utf-8"))
        self.assertEqual(loaded["turn_px"], 2600)

    def test_undo_clear_on_flip_and_bump_turn_and_reset_undo(self):
        self.app.set_cfg("min", 13)
        self.app.set_cfg("max", 14)
        self.app.set_cfg("turn_px", 2400)
        self.app.reset_all()
        self.assertIsNotNone(self.app.undo_snap)
        self.assertEqual(self.app.live("min"), ff.DEFAULTS["min"])
        self.app.undo_reset()
        self.assertIsNone(self.app.undo_snap)
        self.assertEqual(self.app.live("min"), 13)
        self.assertEqual(self.app.live("turn_px"), 2400)

        # Undo cleared on flip("safe") & bump_turn() triggers clean rebuild
        self.app.reset_all()
        self.assertIsNotNone(self.app.undo_snap)
        self.app.flip("safe")
        self.assertIsNone(self.app.undo_snap)
        self.app.reset_all()
        self.app.bump_turn(100)
        self.assertIsNone(self.app.undo_snap)
        self.assertEqual(self.app.live("turn_px"), ff.DEFAULTS["turn_px"] + 100)

    def test_layout_independent_hotkey_capture_cyrillic_and_reserved(self):
        self.app.begin_capture("start")
        # Cyrillic_el ('л') on VK 0x4B ('K') -> must resolve to 'k', NOT 'cyrillic_el'
        ev_ru_k = types.SimpleNamespace(keysym="Cyrillic_el", keycode=0x4B, char="")
        self.app.on_key(ev_ru_k)
        self.assertIsNone(self.app.capturing)
        self.assertEqual(self.app.live("start_key"), "k")

        # Reserved physical key under Cyrillic layout ('Cyrillic_ef' on VK 0x41 = 'A') -> rejected cleanly
        self.app.begin_capture("start")
        ev_ru_a = types.SimpleNamespace(keysym="Cyrillic_ef", keycode=0x41, char="")
        self.app.on_key(ev_ru_a)
        self.assertIsNone(self.app.capturing)
        self.assertEqual(self.app.live("start_key"), "k")

        # Reserved key ('w') -> rejected cleanly
        self.app.begin_capture("start")
        ev_w = types.SimpleNamespace(keysym="w", keycode=0x57, char="w")
        self.app.on_key(ev_w)
        self.assertIsNone(self.app.capturing)
        self.assertEqual(self.app.live("start_key"), "k")

        # Escape cancels without overwriting
        self.app.begin_capture("start")
        ev_esc = types.SimpleNamespace(keysym="Escape", keycode=0x1B, char="")
        self.app.on_key(ev_esc)
        self.assertIsNone(self.app.capturing)
        self.assertEqual(self.app.live("start_key"), "k")

    def test_render_expanded_undo_running_and_en_previews(self):
        # 1. Clean default RU main screen preview
        self.app.set_lang("ru")
        self.app.set_cfg("method", 1)
        self.app.set_cfg("min", 13)
        self.app.set_cfg("max", 14)
        self.app.set_cfg("safe", True)
        self.app.set_cfg("immediate", True)
        self.app.set_cfg("human", True)
        self.app.set_cfg("space", True)
        self.app.params_open = False
        self.app.running = False
        self.app.state = "ready"
        self.app.undo_snap = None
        self.app.detail_ref = {"key": "dt_idle"}
        self.app.page = "main"
        self.app.rebuild_ui(snap=True)
        self.assertEqual([t for t in self.app.cv.find_all() if self.app.cv.type(t) == "text"], [])
        img_main = self.app.render_headless_preview()
        self.assertIsNotNone(img_main)
        out_main = ART / "pirate_app_main.png"
        img_main.save(out_main)
        self.assertTrue(out_main.exists())

        # 2. Settings screen (RU)
        self.app.page = "set"
        self.app.rebuild_ui(snap=True)
        self.assertEqual([t for t in self.app.cv.find_all() if self.app.cv.type(t) == "text"], [])
        img_set = self.app.render_headless_preview()
        self.assertIsNotNone(img_set)
        out_set = ART / "pirate_app_set.png"
        img_set.save(out_set)
        self.assertTrue(out_set.exists())

        # 3. Expanded parameters + Undo + Running preview
        self.app.page = "main"
        self.app.reset_all()  # shows Undo banner
        self.app.set_cfg("method", 2)
        self.app.set_cfg("min", 13)
        self.app.set_cfg("max", 14)
        self.app.params_open = True
        self.app.state = "running"
        self.app.running = True
        self.app.detail_ref = {"key": "dt_waiting", "m": 11}
        self.app.rebuild_ui(snap=True)
        img_exp = self.app.render_headless_preview()
        self.assertIsNotNone(img_exp)
        out_exp = ART / "pirate_app_expanded_running.png"
        img_exp.save(out_exp)
        self.assertTrue(out_exp.exists())

        # 4. English main screen preview
        self.app.running = False
        self.app.state = "ready"
        self.app.undo_snap = None
        self.app.params_open = False
        self.app.set_cfg("method", 1)
        self.app.detail_ref = {"key": "dt_idle"}
        self.app.set_lang("en")
        self.app.log.clear()
        self.app.add_log(self.app.tr("log_ready") + " · " + (self.app.tr("admin_ok") if ff.is_admin() else self.app.tr("admin_no")))
        self.app._stop_all_anims(snap=True)
        self.app.refresh_dynamic_items()
        img_en = self.app.render_headless_preview()
        self.assertIsNotNone(img_en)
        out_en = ART / "pirate_app_en.png"
        img_en.save(out_en)
        self.assertTrue(out_en.exists())

    def test_localization_parity_and_placeholders(self):
        ru_keys = set(ff.TEXT["ru"].keys())
        en_keys = set(ff.TEXT["en"].keys())
        self.assertEqual(ru_keys, en_keys)
        for k in ru_keys:
            ru_val = ff.TEXT["ru"][k]
            en_val = ff.TEXT["en"][k]
            self.assertTrue(ru_val and en_val, f"Empty string for key {k}")
            self.assertNotIn("слаб", ru_val.lower(), f"Unexpected legacy phrase in ru[{k}]")
            self.assertNotIn("casual", en_val.lower(), f"Unexpected legacy phrase in en[{k}]")
            if "{m}" in ru_val or "{m}" in en_val:
                self.assertEqual(ru_val.format(m=5)[:0], "")
                self.assertEqual(en_val.format(m=5)[:0], "")
            if "{keys}" in ru_val or "{keys}" in en_val:
                self.assertEqual(ru_val.format(keys="W+A")[:0], "")
                self.assertEqual(en_val.format(keys="W+A")[:0], "")
        self.assertEqual(ff.TEXT["ru"]["human_title"], "Анти-АФК")
        self.assertEqual(ff.TEXT["en"]["human_title"], "Anti-AFK")

    def test_saved_anim_setting_preserved_when_system_reduced_motion_enabled(self):
        self.tmp_cfg.write_text(json.dumps({"anim": True}), encoding="utf-8")
        r1 = tk.Toplevel(self.root)
        r1.withdraw()
        try:
            with patch.object(ff, "HEADLESS", False), \
                 patch.object(ff, "system_reduced_motion", return_value=True), \
                 patch.object(ff.App, "place_window"), \
                 patch.object(ff.App, "dark_titlebar"), \
                 patch.object(ff.App, "bind_hotkeys"):
                a1 = ff.App(r1)
                self.assertTrue(a1.live("anim"))
                a1.close()
        finally:
            try:
                r1.destroy()
            except Exception:
                pass

        self.tmp_cfg.unlink()
        r2 = tk.Toplevel(self.root)
        r2.withdraw()
        try:
            with patch.object(ff, "HEADLESS", False), \
                 patch.object(ff, "system_reduced_motion", return_value=True), \
                 patch.object(ff.App, "place_window"), \
                 patch.object(ff.App, "dark_titlebar"), \
                 patch.object(ff.App, "bind_hotkeys"):
                a2 = ff.App(r2)
                self.assertFalse(a2.live("anim"))
                a2.close()
        finally:
            try:
                r2.destroy()
            except Exception:
                pass

    def _drive_anims(self, fake_clock: list[float], t_start: float) -> tuple[bool, bool]:
        saw_mid = False
        fake_clock[0] = t_start + 0.08
        self.app._step_anims()
        if self.app.anim_jobs:
            saw_mid = True
        fake_clock[0] = t_start + 0.30
        self.app._step_anims()
        return saw_mid, (not self.app.anim_running and len(self.app.anim_jobs) == 0)

    def test_all_switches_including_swing_walk_safe_animate_and_idle_cleanly(self):
        self.app.params_open = True
        self.app.rebuild_ui(snap=True)
        clock = [500.0]
        with patch.object(ff.time, "monotonic", side_effect=lambda: clock[0]):
            for skey in ("immediate", "human", "swing", "space", "walk", "safe"):
                clock[0] += 1.0
                before_on = bool(self.app.live(skey))
                sw_tuple_id = id(self.app._switch_items[skey])
                self.app.flip(skey)
                self.assertIn(f"sw:{skey}", self.app.anim_jobs, f"Missing switch anim for {skey}")
                self.assertEqual(id(self.app._switch_items[skey]), sw_tuple_id, f"Unexpected rebuild on flip({skey})")
                if skey in ("swing", "walk"):
                    sub_k = "pickaxe" if skey == "swing" else "pace"
                    self.assertIn(f"sub:{sub_k}", self.app.anim_jobs, f"Missing inline scrim fade for {skey}")
                saw_mid, settled = self._drive_anims(clock, clock[0])
                self.assertTrue(saw_mid, f"Midpoint never observed for {skey}")
                self.assertTrue(settled, f"Anim did not return to idle for {skey}")
                self.assertFalse(self.app._timer_1ms)
                _, thm_id_after, tx_off, tx_on = self.app._switch_items[skey]
                expected_x = tx_on if (not before_on) else tx_off
                actual_x_dp = self.app.cv.coords(thm_id_after)[0] / self.app.S
                self.assertAlmostEqual(actual_x_dp, expected_x, delta=1.5)
                if skey in ("swing", "walk"):
                    sub_k = "pickaxe" if skey == "swing" else "pace"
                    sid, _ = self.app._sub_scrims[sub_k]
                    self.assertEqual(self.app.cv.itemcget(sid, "state"), "hidden" if self.app.live(skey) else "normal")
                    clock[0] += 1.0
                    self.app.flip(skey)
                    self.assertIn(f"sw:{skey}", self.app.anim_jobs)
                    self.assertIn(f"sub:{sub_k}", self.app.anim_jobs)
                    saw_mid2, settled2 = self._drive_anims(clock, clock[0])
                    self.assertTrue(saw_mid2 and settled2)
                    sid2, _ = self.app._sub_scrims[sub_k]
                    self.assertEqual(self.app.cv.itemcget(sid2, "state"), "hidden" if self.app.live(skey) else "normal")

    def test_page_method_lang_chip_params_and_hover_animations_land_cleanly(self):
        clock = [800.0]
        with patch.object(ff.time, "monotonic", side_effect=lambda: clock[0]):
            # Params accordion open & close
            self.app.toggle_params()
            self.assertIn("grp:ui_bot", self.app.anim_jobs)
            self.assertIn("grp:ui_mid", self.app.anim_jobs)
            mid1, done1 = self._drive_anims(clock, clock[0])
            self.assertTrue(mid1 and done1)

            clock[0] += 1.0
            self.app.toggle_params()
            self.assertIn("grp:ui_bot", self.app.anim_jobs)
            mid2, done2 = self._drive_anims(clock, clock[0])
            self.assertTrue(mid2 and done2)
            self.assertEqual(len(self.app.cv.find_withtag("ui_mid")), 0)

            # Method switch without full rebuild
            clock[0] += 1.0
            sw_dict_id = id(self.app._switch_items["human"])
            self.app.select_method(2)
            self.assertEqual(id(self.app._switch_items["human"]), sw_dict_id)
            self.assertIn("rad:1", self.app.anim_jobs)
            self.assertIn("rad:2", self.app.anim_jobs)
            self.assertIn("item_y:method_act", self.app.anim_jobs)
            self.assertTrue(all(self._drive_anims(clock, clock[0])))

            # Language switch (RU -> EN) crossfades body smoothly without vertical jump
            clock[0] += 1.0
            self.app.set_lang("en")
            self.assertIn("item_x:seg_thumb", self.app.anim_jobs)
            self.assertIn("fade:lang", self.app.anim_jobs)
            self.assertNotIn("grp:ui_body", self.app.anim_jobs)
            self.assertTrue(all(self._drive_anims(clock, clock[0])))
            self.assertEqual(len(self.app.cv.find_withtag("ui_trans")), 0)

            # Page switch (Main -> Settings -> Main)
            clock[0] += 1.0
            self.app.toggle_page()
            self.assertEqual(self.app.page, "set")
            self.assertIn("grp:ui_body", self.app.anim_jobs)
            self.assertIn("fade:page", self.app.anim_jobs)
            self.assertTrue(all(self._drive_anims(clock, clock[0])))
            self.assertEqual(len(self.app.cv.find_withtag("ui_trans")), 0)

            # Toggle any_win on Settings
            clock[0] += 1.0
            self.app.flip("any_win")
            self.assertIn("sw:any_win", self.app.anim_jobs)
            self.assertTrue(all(self._drive_anims(clock, clock[0])))

            clock[0] += 1.0
            self.app.toggle_page()
            self.assertEqual(self.app.page, "main")
            self.assertIn("grp:ui_body", self.app.anim_jobs)
            self.assertIn("fade:page", self.app.anim_jobs)
            self.assertTrue(all(self._drive_anims(clock, clock[0])))
            self.assertEqual(len(self.app.cv.find_withtag("ui_trans")), 0)

            # Chip pair without rebuild
            clock[0] += 1.0
            self.app.set_bool("mouse", True)
            self.assertIn("chip:lmb_swing", self.app.anim_jobs)
            self.assertIn("chip:lmb_hold", self.app.anim_jobs)
            self.assertTrue(all(self._drive_anims(clock, clock[0])))

            # Hover glow fade-in and fade-out
            r_nav = next(r for r in self.app.regions if r[0] == "nav_set")
            cx = int(round((r_nav[1] + r_nav[3]) * 0.5 * self.app.S))
            cy = int(round((r_nav[2] + r_nav[4]) * 0.5 * self.app.S))
            clock[0] += 1.0
            self.app.on_move(types.SimpleNamespace(x=cx, y=cy))
            self.assertIn("hov:nav_set", self.app.anim_jobs)
            self.assertTrue(all(self._drive_anims(clock, clock[0])))
            self.assertIn("nav_set", self.app._hover_items)

            clock[0] += 1.0
            self.app.on_leave()
            self.assertIn("hov:nav_set", self.app.anim_jobs)
            self.assertTrue(all(self._drive_anims(clock, clock[0])))
            self.assertNotIn("nav_set", self.app._hover_items)

    def test_running_pulse_and_instant_cancel_when_anim_disabled(self):
        clock = [1200.0]
        with patch.object(ff.time, "monotonic", side_effect=lambda: clock[0]):
            self.app.running = True
            self.app.state = "running"
            self.app.refresh_dynamic_items()
            self.assertIn("pulse", self.app.anim_jobs)
            self.assertEqual(self.app.cv.itemcget(self.app._canvas_items["st_pulse"], "state"), "normal")

            clock[0] += 0.25
            self.app._step_anims()
            self.assertIn("pulse", self.app.anim_jobs)

            # Turn off animations mid-pulse -> stops immediately with 0% CPU
            self.app.set_bool("anim", False)
            self.assertEqual(len(self.app.anim_jobs), 0)
            self.assertFalse(self.app.anim_running)
            self.assertEqual(self.app.cv.itemcget(self.app._canvas_items["st_pulse"], "state"), "hidden")

            # Re-enable animations while running -> resumes pulse cleanly, then stops on ready
            clock[0] += 1.0
            self.app.set_bool("anim", True)
            self._drive_anims(clock, clock[0])
            self.app.refresh_dynamic_items()
            self.assertIn("pulse", self.app.anim_jobs)
            self.app.running = False
            self.app.state = "ready"
            self.app.refresh_dynamic_items()
            self.assertNotIn("pulse", self.app.anim_jobs)
            self.assertFalse(self.app.anim_running)
            self.assertEqual(self.app.cv.itemcget(self.app._canvas_items["st_pulse"], "state"), "hidden")


class TestEngineConcurrencyAndMechanics(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.orig_cfg = ff.CONFIG
        ff.CONFIG = Path(self.tmpdir.name) / "settings.json"
        self.root = tk.Tk()
        self.app = ff.App(self.root)
        self.cap = types.SimpleNamespace(
            monitors=[
                {"left": 0, "top": 0, "width": 1920, "height": 1080},
                {"left": 0, "top": 0, "width": 1920, "height": 1080},
            ],
            grab=lambda r: (_ for _ in ()).throw(mss.ScreenShotError("boom")),
        )
        self.engine = ff.Engine(self.app, self.cap)

    def tearDown(self):
        self.engine.stop.set()
        self.engine.release_all()
        try:
            self.root.destroy()
        except Exception:
            pass
        ff.CONFIG = self.orig_cfg
        self.tmpdir.cleanup()

    def test_frame_handles_mss_screenshot_error_gracefully(self):
        with patch.object(ff, "active_fortnite_hwnd", return_value=None):
            self.assertIsNone(self.engine.frame())

    def test_click_refuses_background_window_and_uses_monitor_coords(self):
        tpl = cv2.imdecode(np.fromfile(str(ff.TEMPLATES / "play_button.png"), dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
        gray = np.full((600, 800), 25, dtype=np.uint8)
        gray[100:100 + tpl.shape[0], 200:200 + tpl.shape[1]] = tpl

        with patch.object(self.engine, "is_target_focused", return_value=False), \
             patch.object(ff, "click_screen_pos") as m_click:
            ok = self.engine.click("play_button", "Play", timeout=0.25)
            self.assertFalse(ok)
            m_click.assert_not_called()

        self.engine.monitor = {"left": -1920, "top": 0, "width": 1920, "height": 1080}
        with patch.object(self.engine, "is_target_focused", return_value=True), \
             patch.object(self.engine, "frame", return_value=gray), \
             patch.object(ff, "click_screen_pos") as m_click, \
             patch.object(time, "sleep"):
            ok = self.engine.click("play_button", "Play", timeout=1.0)
            self.assertTrue(ok)
            m_click.assert_called_once()
            cx, cy = m_click.call_args[0]
            self.assertEqual(cx, -1920 + 200 + tpl.shape[1] // 2)
            self.assertEqual(cy, 0 + 100 + tpl.shape[0] // 2)

    def test_release_all_releases_all_movement_and_mouse_keys(self):
        released = []
        with patch.object(self.engine, "is_target_focused", return_value=True), \
             patch.object(ff, "send_key_hw", side_effect=lambda k, d: released.append((k, d))), \
             patch.object(ff, "send_mouse_button", side_effect=lambda d, b="left": released.append((f"mb_{b}", d))):
            self.engine.key_down("w")
            self.engine.key_down("shift")
            self.engine.key_down("space")
            self.engine.key_down("ctrl")
            self.engine.mouse_hold_set(True)
            self.engine.rmb_hold_set(True)
            released.clear()
            self.engine.release_all()

        released_keys = {k for k, d in released if d is False}
        self.assertTrue({"w", "shift", "space", "ctrl", "mb_left", "mb_right"}.issubset(released_keys))
        self.assertEqual(len(self.engine.held_keys), 0)
        self.assertFalse(self.engine.mouse_down)
        self.assertFalse(self.engine.rmb_down)
        self.assertFalse(self.engine.w_down)

    def test_pickaxe_swing_restores_shift_sprint(self):
        events = []
        with patch.object(ff, "send_key_hw", side_effect=lambda k, d: events.append((k, d))), \
             patch.object(ff, "send_mouse_button", side_effect=lambda d, b="left": events.append((f"mb_{b}", d))), \
             patch.object(ff, "send_mouse_rel"), \
             patch.object(self.engine, "is_target_focused", return_value=True), \
             patch.object(self.engine, "anti_sleep", return_value=True):
            self.app.set_cfg("mouse", False)
            self.engine.w_down = True
            self.engine.key_down("shift")
            events.clear()
            self.engine.do_pickaxe_swing()

        self.assertIn(("shift", False), events)
        self.assertIn(("shift", True), events)
        self.assertEqual(events[-1], ("shift", True))
        self.assertIn("shift", self.engine.held_keys)

    def test_slide_burst_and_slide_hop_cleanup(self):
        events = []
        with patch.object(ff, "send_key_hw", side_effect=lambda k, d: events.append((k, d))), \
             patch.object(ff, "send_mouse_rel"), \
             patch.object(self.engine, "is_target_focused", return_value=True), \
             patch.object(self.engine, "anti_sleep", return_value=True), \
             patch.object(time, "sleep"):
            events.clear()
            # Force allow_jump=False -> never sends space, balances ctrl toggle
            self.engine.do_slide_burst(allow_jump=False)
            ctrl_downs = [e for e in events if e == ("ctrl", True)]
            space_downs = [e for e in events if e == ("space", True)]
            self.assertEqual(len(ctrl_downs) % 2, 0, f"Expected even ctrl toggles when no jump: {events}")
            self.assertEqual(len(space_downs), 0)
            self.assertEqual(len(self.engine.held_keys), 0)

            events.clear()
            # Force slide-hop path via low random draw
            with patch.object(ff.random, "random", return_value=0.10):
                self.engine.do_slide_burst(allow_jump=True)
            self.assertIn(("w", True), events)
            self.assertIn(("shift", True), events)
            self.assertIn(("ctrl", True), events)
            self.assertIn(("space", True), events)
            self.assertEqual(len(self.engine.held_keys), 0)
            self.assertFalse(self.engine.w_down)

    def test_combat_wiggle_alternates_sides_and_releases_keys(self):
        events = []
        mouse_moves = []
        with patch.object(ff, "send_key_hw", side_effect=lambda k, d: events.append((k, d))), \
             patch.object(ff, "send_mouse_rel", side_effect=lambda dx, dy: mouse_moves.append((dx, dy))), \
             patch.object(self.engine, "is_target_focused", return_value=True), \
             patch.object(self.engine, "anti_sleep", return_value=True):
            ok = self.engine.do_combat_wiggle()

        self.assertTrue(ok)
        pressed = {k for k, d in events if d is True}
        self.assertTrue("a" in pressed and "d" in pressed, f"Expected both A and D in wiggle: {events}")
        self.assertEqual(len(self.engine.held_keys), 0)

    def test_crouch_peek_balances_ctrl_toggle_in_both_modes(self):
        for strafe_flag in (True, False):
            events = []
            with patch.object(ff, "send_key_hw", side_effect=lambda k, d: events.append((k, d))), \
                 patch.object(ff, "send_mouse_rel"), \
                 patch.object(ff.random, "random", return_value=0.10), \
                 patch.object(self.engine, "is_target_focused", return_value=True), \
                 patch.object(self.engine, "anti_sleep", return_value=True), \
                 patch.object(time, "sleep"):
                self.engine.do_crouch_peek(allow_strafe=strafe_flag)
            ctrl_presses = [e for e in events if e == ("ctrl", True)]
            self.assertGreaterEqual(len(ctrl_presses), 2)
            self.assertEqual(len(ctrl_presses) % 2, 0, f"Unbalanced crouch toggle ({strafe_flag}): {events}")
            self.assertEqual(len(self.engine.held_keys), 0)

    def test_rmb_peek_and_jump_swing_safety_and_locks(self):
        mb_events = []
        key_events = []
        with patch.object(ff, "send_mouse_button", side_effect=lambda d, b="left": mb_events.append((b, d))), \
             patch.object(ff, "send_key_hw", side_effect=lambda k, d: key_events.append((k, d))), \
             patch.object(ff, "send_mouse_rel"), \
             patch.object(self.engine, "is_target_focused", return_value=True), \
             patch.object(self.engine, "anti_sleep", return_value=True), \
             patch.object(time, "sleep"):
            self.app.set_cfg("mouse", False)
            self.engine.do_rmb_peek()
            self.assertEqual(mb_events[0], ("right", True))
            self.assertEqual(mb_events[-1], ("right", False))
            self.assertFalse(self.engine.rmb_down)

            # Must skip RMB peek when holding LMB for farming
            mb_events.clear()
            self.engine.mouse_down = True
            self.engine.do_rmb_peek()
            self.assertEqual(mb_events, [])
            self.engine.mouse_down = False

            # Jump-swing presses Space + LMB and releases cleanly
            mb_events.clear()
            key_events.clear()
            self.engine.do_jump_swing()
            self.assertIn(("space", True), key_events)
            self.assertIn(("space", False), key_events)
            self.assertIn(("left", True), mb_events)
            self.assertIn(("left", False), mb_events)
            self.assertFalse(self.engine.mouse_down)
            self.assertEqual(len(self.engine.held_keys), 0)

    def test_anti_loop_aborts_maneuvers_cleanly_on_stop(self):
        self.app.set_cfg("method", 0)
        self.app.set_cfg("immediate", True)
        self.app.set_cfg("human", True)
        self.app.set_cfg("walk", False)
        self.app.set_cfg("space", True)
        self.app.set_cfg("swing", True)
        self.app.set_cfg("mouse", False)

        now = time.monotonic()
        self.engine.next_slide = now - 0.1  # force slide right on start

        with patch.object(self.engine, "is_target_focused", return_value=True), \
             patch.object(ff, "send_key_hw"), \
             patch.object(ff, "send_mouse_button"), \
             patch.object(ff, "send_mouse_rel"):
            t = threading.Thread(target=self.engine.anti_loop)
            t.start()
            time.sleep(0.18)
            self.engine.stop.set()
            t.join(timeout=1.5)
            self.assertFalse(t.is_alive())

        self.assertEqual(len(self.engine.held_keys), 0)
        self.assertFalse(self.engine.mouse_down)
        self.assertFalse(self.engine.rmb_down)
        self.assertFalse(self.engine.w_down)

    def test_human_look_clamps_pitch_accumulation(self):
        with patch.object(self.engine, "is_target_focused", return_value=True), \
             patch.object(ff, "send_mouse_rel"), \
             patch.object(self.engine, "anti_sleep", return_value=True), \
             patch.object(time, "sleep"):
            for _ in range(120):
                self.engine.human_look()
        self.assertLessEqual(abs(self.engine.pitch_acc), 350)

    def test_engine_run_cleans_up_anti_thread_without_zombies(self):
        with patch.object(self.engine, "anti_loop", side_effect=lambda: self.engine.stop.wait(1.0)):
            t = threading.Thread(target=self.engine.run, args=(0,))
            t.start()
            time.sleep(0.15)
            self.engine.stop.set()
            t.join(timeout=3.0)
            self.assertFalse(t.is_alive())
            if self.engine.anti_thread is not None:
                self.assertFalse(self.engine.anti_thread.is_alive())

    def test_anti_afk_strafes_with_walk_disabled(self):
        # User's saved config has human=True and walk=False: Anti-AFK must still strafe WASD
        self.app.set_cfg("method", 0)
        self.app.set_cfg("immediate", True)
        self.app.set_cfg("human", True)
        self.app.set_cfg("walk", False)
        self.app.set_cfg("space", False)
        self.app.set_cfg("swing", False)
        self.app.set_cfg("mouse", False)

        key_events = []

        class FakeMSS:
            monitors = [{"left": 0, "top": 0, "width": 1920, "height": 1080}, {"left": 0, "top": 0, "width": 1920, "height": 1080}]
            def __enter__(self): return self
            def __exit__(self, *a): pass
            def grab(self, r): return np.zeros((1080, 1920, 4), dtype=np.uint8)

        with patch.object(ff.mss, "MSS", return_value=FakeMSS()), \
             patch.object(self.engine, "is_target_focused", return_value=True), \
             patch.object(self.engine, "_pick_human_move", return_value=("w+d", {"w", "d"}, 0.25)), \
             patch.object(ff, "send_key_hw", side_effect=lambda k, d: key_events.append((k, d))), \
             patch.object(ff, "send_mouse_rel"):
            t = threading.Thread(target=self.engine.anti_loop)
            t.start()
            time.sleep(0.25)
            self.engine.stop.set()
            t.join(timeout=2.0)
            self.assertFalse(t.is_alive())

        pressed = {k for k, d in key_events if d is True}
        self.assertTrue({"w", "d"}.issubset(pressed), f"Expected W+D strafe, got {key_events}")
        released = {k for k, d in key_events if d is False}
        self.assertTrue({"w", "d"}.issubset(released))

    def test_start_clears_undo_and_worker_releases_engine(self):
        self.app.set_cfg("method", 0)
        self.app.set_cfg("human", True)
        self.app.reset_all()
        self.assertIsNotNone(self.app.undo_snap)
        self.app.emit("detail", "stale_detail")

        with patch.object(ff.Engine, "run", side_effect=lambda m: time.sleep(0.05)):
            self.app.start()
            self.assertIsNone(self.app.undo_snap)
            self.app.worker.join(timeout=3.0)
            self.assertFalse(self.app.worker.is_alive())
            self.assertIsNone(self.app.engine)
            self.app.poll()
            self.assertFalse(self.app.running)
            self.assertEqual(self.app.state, "ready")

    def test_set_move_keys_releases_unwanted_keys_even_when_busy_or_unfocused(self):
        events = []
        with patch.object(ff, "send_key_hw", side_effect=lambda k, d: events.append((k, d))):
            self.engine.key_down("w")
            self.engine.key_down("shift")
            events.clear()
            self.engine.busy.set()
            with patch.object(self.engine, "is_target_focused", return_value=False):
                self.engine.set_move_keys({"a"})
            self.engine.busy.clear()

        self.assertIn(("w", False), events)
        self.assertIn(("shift", False), events)
        self.assertNotIn(("a", True), events)
        self.assertEqual(len(self.engine.held_keys), 0)

    def test_idle_micro_fidget_emits_detail_without_log_spam(self):
        emitted = []
        with patch.object(self.app, "emit", side_effect=lambda kind, payload: emitted.append((kind, payload))), \
             patch.object(self.engine, "is_target_focused", return_value=True), \
             patch.object(self.engine, "smooth_mouse_move", return_value=True) as m_move:
            self.engine.idle_micro_fidget()

        m_move.assert_called_once()
        self.assertIn(("detail", {"key": "dt_idle_look"}), emitted)
        self.assertFalse(any(kind == "log" for kind, _ in emitted))

    def test_method0_bypasses_opencv_and_frame_capture(self):
        self.app.set_cfg("method", 0)
        self.app.set_cfg("immediate", True)
        self.app.set_cfg("human", True)
        with patch.object(self.engine, "is_target_focused", return_value=True), \
             patch.object(self.engine, "frame") as m_frame, \
             patch.object(self.engine.matcher, "find") as m_find, \
             patch.object(ff, "send_key_hw"), \
             patch.object(ff, "send_mouse_button"), \
             patch.object(ff, "send_mouse_rel"):
            t = threading.Thread(target=self.engine.anti_loop)
            t.start()
            time.sleep(0.22)
            self.engine.stop.set()
            t.join(timeout=2.0)
            self.assertFalse(t.is_alive())

        m_frame.assert_not_called()
        m_find.assert_not_called()

    def test_stand_pause_suppresses_slide_and_wiggle_and_keeps_crouch_stationary(self):
        self.app.set_cfg("method", 0)
        self.app.set_cfg("immediate", True)
        self.app.set_cfg("human", True)
        self.app.set_cfg("walk", True)
        self.app.set_cfg("stand", True)
        self.app.set_cfg("space", False)
        self.app.set_cfg("swing", False)
        self.app.set_cfg("mouse", False)

        # Force immediate transition into stand after 1 walk step, and trigger slide/wiggle/crouch checks
        crouch_calls = []

        def fake_crouch(allow_strafe=True):
            crouch_calls.append(allow_strafe)
            self.engine.stop.set()
            return False

        now = time.monotonic()
        self.engine.next_slide = now + 0.05
        self.engine.next_wiggle = now + 0.05
        self.engine.next_crouch = now + 0.20

        with patch.object(self.engine, "is_target_focused", return_value=True), \
             patch.object(self.engine, "do_slide_burst") as m_slide, \
             patch.object(self.engine, "do_combat_wiggle") as m_wiggle, \
             patch.object(self.engine, "do_crouch_peek", side_effect=fake_crouch), \
             patch.object(self.engine, "_pick_human_move", return_value=("w", {"w"}, 0.02)), \
             patch.object(ff.random, "randint", return_value=1), \
             patch.object(ff, "send_key_hw"), \
             patch.object(ff, "send_mouse_rel"):
            # Pre-seed stand entry cleanly by letting slide/wiggle become due only after stand enters
            self.engine.next_slide = now + 0.18
            self.engine.next_wiggle = now + 0.18
            t = threading.Thread(target=self.engine.anti_loop)
            t.start()
            t.join(timeout=2.5)
            self.assertFalse(t.is_alive())

        m_slide.assert_not_called()
        m_wiggle.assert_not_called()
        self.assertEqual(crouch_calls, [False])

    def test_assets_fonts_and_templates_dirs_exist_and_icon_valid(self):
        self.assertTrue(ff.TEMPLATES.is_dir())
        self.assertTrue(ff.ASSETS.is_dir())
        self.assertTrue(ff.FONTS_DIR.is_dir())
        self.assertTrue((ff.ASSETS / "icon.ico").is_file())
        self.assertTrue((ff.ASSETS / "icon.png").is_file())
        self.assertGreater((ff.ASSETS / "icon.ico").stat().st_size, 10000)

    def test_rhythm_delay_bands_and_human_move_non_repetition(self):
        with patch.object(ff.random, "random", return_value=0.05):
            d_burst = self.engine._next_rhythm_delay(10.0, 20.0)
            self.assertTrue(3.5 <= d_burst <= 7.0)
        with patch.object(ff.random, "random", return_value=0.50):
            d_norm = self.engine._next_rhythm_delay(10.0, 20.0)
            self.assertTrue(10.0 <= d_norm <= 20.0)
        with patch.object(ff.random, "random", return_value=0.95):
            d_relax = self.engine._next_rhythm_delay(10.0, 20.0)
            self.assertTrue(22.0 <= d_relax <= 29.6)

        valid_keys = {"w", "a", "s", "d", "shift"}
        seen_tags = set()
        prev = ""
        for _ in range(180):
            tag, keys, dur = self.engine._pick_human_move(prev)
            self.assertNotEqual(tag, prev)
            self.assertTrue(keys.issubset(valid_keys))
            self.assertGreater(dur, 0.2)
            seen_tags.add(tag)
            prev = tag
        self.assertIn("w+a+shift", seen_tags)
        self.assertIn("w+d+shift", seen_tags)

    def test_matcher_4k_scale_and_1080p_connecting_speed(self):
        matcher = ff.Matcher()
        tpl = cv2.imdecode(np.fromfile(str(ff.TEMPLATES / "connecting.png"), dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
        # 1. Verify 1080p non-match speed (< 600ms instead of 8000ms)
        flat_1080 = np.full((1080, 1920), 64, dtype=np.uint8)
        t0 = time.perf_counter()
        score0, box0 = matcher.find(flat_1080, "connecting")
        dt_ms = (time.perf_counter() - t0) * 1000.0
        self.assertIsNone(box0)
        self.assertLess(dt_ms, 650.0, f"1080p connecting scan too slow: {dt_ms:.1f} ms")

        # 2. Verify 4K (3840x2160) 2.0x scale match on seasonal gradient background
        h4, w4 = 2160, 3840
        y_grad = np.linspace(30, 175, h4, dtype=np.float32)[:, None]
        x_grad = np.linspace(25, 160, w4, dtype=np.float32)[None, :]
        canvas_4k = np.clip(0.55 * y_grad + 0.45 * x_grad, 0, 210).astype(np.uint8)
        tw, th = tpl.shape[1] * 2, tpl.shape[0] * 2
        tpl_2x = cv2.resize(tpl, (tw, th), interpolation=cv2.INTER_CUBIC)
        fg_2x = tpl_2x > 180
        ox, oy = 420, 980
        roi = canvas_4k[oy:oy + th, ox:ox + tw]
        roi[fg_2x] = tpl_2x[fg_2x]
        score4, box4 = matcher.find(canvas_4k, "connecting", 0.72)
        self.assertIsNotNone(box4, f"Failed to detect 2.0x connecting on 4K frame (score={score4})")
        self.assertGreaterEqual(score4, 0.90)

    def test_all_vk_by_name_hotkeys_bind_cleanly_including_numpad_and_symbols(self):
        if ff.keyboard is not None:
            for kname in ff.VK_BY_NAME:
                spec = ff.kb_hotkey_spec(kname)
                h = ff.keyboard.add_hotkey(spec, lambda: None)
                ff.keyboard.remove_hotkey(h)
        # Also verify per-hotkey try/except isolation if start_key fails
        calls = []
        def fake_add(spec, cb):
            if spec == "bad_key":
                raise ValueError("bad key")
            calls.append(spec)
            return spec
        with patch.object(ff, "keyboard") as m_kb:
            m_kb.add_hotkey.side_effect = fake_add
            self.app.set_cfg("start_key", "bad_key")
            self.app.set_cfg("stop_key", "kp_5")
            self.app.bind_hotkeys()
        self.assertEqual(calls, [ff.kb_hotkey_spec("kp_5")])

    def test_poll_ignores_stale_start_cmd_queued_before_stop_or_finish(self):
        with patch.object(self.app, "start") as m_start:
            self.app.running = True
            self.app.state = "running"
            # Queue stale start command BEFORE finished event arrives
            self.app.emit("cmd", "start")
            time.sleep(0.01)
            self.app.emit("finished", time.monotonic())
            with patch.object(self.app.root, "after"):
                self.app.poll()
            self.assertFalse(self.app.running)
            m_start.assert_not_called()

            # Fresh start command AFTER finished must succeed
            time.sleep(0.01)
            self.app.emit("cmd", "start")
            with patch.object(self.app.root, "after"):
                self.app.poll()
            m_start.assert_called_once()

    def test_method2_exit_holds_busy_continuously_across_esc_menu_and_lobby(self):
        self.app.set_cfg("min", 1)
        self.app.set_cfg("max", 1)
        busy_samples = []

        def fake_click(name, label, timeout=None):
            busy_samples.append((name, self.engine.busy.is_set()))
            if name == "play_button":
                return True
            if name == "return_lobby":
                return True
            return True

        def fake_wait(sec):
            busy_samples.append((f"wait:{sec}", self.engine.busy.is_set()))
            if sec == 3.0:
                self.engine.stop.set()

        with patch.object(self.engine, "is_target_focused", return_value=True), \
             patch.object(self.engine, "click", side_effect=fake_click), \
             patch.object(self.engine, "wait", side_effect=fake_wait), \
             patch.object(ff.random, "uniform", return_value=0.0), \
             patch.object(ff, "send_key_hw"):
            self.engine.method2()

        # After Esc is sent, wait(0.8), click(menu_button), click(return_lobby), and wait(3.0) must all see busy=True
        post_esc = [b for tag, b in busy_samples if tag != "play_button"]
        self.assertEqual(len(post_esc), 4)
        self.assertTrue(all(post_esc), f"busy dropped during method2 exit sequence: {busy_samples}")
        self.assertFalse(self.engine.busy.is_set(), "busy must clear in finally after exit sequence")

    def test_hover_z_order_below_text_and_scrimmed_sub_bars_ineligible(self):
        self.app.page = "main"
        self.app.running = False
        self.app.set_cfg("swing", False)
        self.app.set_cfg("walk", False)
        self.app.rebuild_ui(snap=True)

        self.assertFalse(self.app._is_hover_eligible("lmb_swing"))
        self.assertFalse(self.app._is_hover_eligible("lmb_hold"))
        self.assertFalse(self.app._is_hover_eligible("pace_norm"))
        self.assertFalse(self.app._is_hover_eligible("pace_stand"))

        self.app._set_hover_visual("cta_start", 1.0)
        hid = self.app._hover_items.get("cta_start")
        tx_id = self.app._canvas_items.get("cta_start_tx")
        bg_id = self.app._canvas_items.get("cta_start_bg")
        all_items = list(self.app.cv.find_all())
        self.assertLess(all_items.index(bg_id), all_items.index(hid))
        self.assertLess(all_items.index(hid), all_items.index(tx_id))

        # Starting must clear ineligible cta_start hover
        with patch.object(ff.threading, "Thread") as m_th:
            self.app.start()
            m_th.return_value.start.assert_called_once()
        self.assertNotIn("cta_start", self.app._hover_items)

    def test_rebuild_ui_stamps_animation_t0_after_prep_and_truncates_long_logs(self):
        self.app.set_cfg("anim", True)
        self.app.page = "main"
        self.app.params_open = False
        self.app.rebuild_ui(snap=True)
        self.app.toggle_params()
        after_toggle = time.monotonic()
        grp_jobs = [j for k, j in self.app.anim_jobs.items() if k.startswith("grp:")]
        self.assertTrue(grp_jobs)
        for job in grp_jobs:
            self.assertLess(after_toggle - job["t0"], 0.05, "Animation t0 was stamped before heavy prep!")

        long_txt = "Очень длинное сообщение диагностического лога " * 5
        fitted = self.app._fit_text(long_txt, 11.5, "rg", 500.0)
        self.assertTrue(fitted.endswith("…"))
        self.assertLess(len(fitted), len(long_txt))

        # Check localized pause and Method 0 summary in Russian
        self.app.set_cfg("lang", "ru")
        self.assertEqual(self.app.ref({"key": "dt_strafe", "keys": None}), "Анти-АФК: пауза")
        self.assertEqual(
            self.app.ref({"key": "dt_m0_summary", "parts": ["m0_part_human", "m0_part_swing"]}),
            "Анти-АФК + Кирка",
        )

    def test_play_button_no_accidental_double_click_and_cursor_recentered(self):
        tpl = cv2.imdecode(np.fromfile(str(ff.TEMPLATES / "play_button.png"), dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
        gray_with_play = np.full((600, 800), 25, dtype=np.uint8)
        gray_with_play[100:100 + tpl.shape[0], 200:200 + tpl.shape[1]] = tpl
        gray_cancel = np.full((600, 800), 25, dtype=np.uint8)

        self.engine.monitor = {"left": 0, "top": 0, "width": 1920, "height": 1080}

        # 1. If user just clicked Play manually and button turns into Cancel during 0.30s check, do NOT click a second time
        frames = [gray_with_play, gray_cancel]
        with patch.object(self.engine, "is_target_focused", return_value=True), \
             patch.object(self.engine, "frame", side_effect=lambda *a: frames.pop(0) if frames else gray_cancel), \
             patch.object(ff, "click_screen_pos") as m_click, \
             patch.object(ff, "set_cursor_pos") as m_center, \
             patch.object(time, "sleep"):
            ok = self.engine.click("play_button", "Play", timeout=0.01)
            self.assertFalse(ok)
            m_click.assert_not_called()
            m_center.assert_called_with(960, 540)

        # 2. When Play stays visible, click once, recenter cursor to (960, 540), and block rapid second click
        center_calls = []
        with patch.object(self.engine, "is_target_focused", return_value=True), \
             patch.object(self.engine, "frame", return_value=gray_with_play), \
             patch.object(ff, "click_screen_pos") as m_click, \
             patch.object(ff, "set_cursor_pos", side_effect=lambda x, y: center_calls.append((x, y))), \
             patch.object(time, "sleep"):
            ok1 = self.engine.click("play_button", "Play", timeout=0.5)
            self.assertTrue(ok1)
            m_click.assert_called_once()
            self.assertEqual(center_calls[-1], (960, 540))
            self.assertGreater(self.engine.lmb_safe_after, time.monotonic() + 5.0)

            # Immediate second click AND a retry at +8.0s (past Method 1 wait(7.5)) must BOTH be refused within 10s cooldown
            ok2 = self.engine.click("play_button", "Play", timeout=0.01)
            self.assertFalse(ok2)
            self.engine._last_button_click_ts["play_button"] = time.monotonic() - 8.0
            ok3 = self.engine.click("play_button", "Play", timeout=0.01)
            self.assertFalse(ok3)
            self.assertEqual(m_click.call_count, 1)

        # 3. Real color Cancel/Matchmaking purple box must be rejected even if grayscale structure looks similar
        pb_en_bgr = cv2.imdecode(np.fromfile(str(ff.TEMPLATES / "play_button_en.png"), dtype=np.uint8), cv2.IMREAD_COLOR)
        purple_cancel_bgr = pb_en_bgr.copy()
        purple_cancel_bgr[:, :] = (210, 75, 110)
        self.assertTrue(self.engine._is_yellow_play_box(pb_en_bgr, (0, 0, pb_en_bgr.shape[1], pb_en_bgr.shape[0])))
        self.assertFalse(self.engine._is_yellow_play_box(purple_cancel_bgr, (0, 0, pb_en_bgr.shape[1], pb_en_bgr.shape[0])))

    def test_all_mouse_movements_strictly_horizontal_and_centered(self):
        rel_moves = []
        center_positions = []
        self.engine.monitor = {"left": 0, "top": 0, "width": 1920, "height": 1080}
        with patch.object(self.engine, "is_target_focused", return_value=True), \
             patch.object(self.engine, "current_monitor", return_value=self.engine.monitor), \
             patch.object(ff, "send_mouse_rel", side_effect=lambda dx, dy: rel_moves.append((dx, dy))), \
             patch.object(ff, "set_cursor_pos", side_effect=lambda x, y: center_positions.append((x, y))), \
             patch.object(ff, "send_key_hw"), \
             patch.object(ff, "send_mouse_button"), \
             patch.object(self.engine, "anti_sleep", return_value=True), \
             patch.object(time, "sleep"):
            self.engine.smooth_mouse_move(120, 85, duration=0.12)
            self.engine.turn_around()
            self.engine.human_look()
            self.engine.idle_micro_fidget()
            self.engine.do_jump_swing()
            self.engine.do_pickaxe_swing(allow_jump=False)
            self.engine.do_slide_burst(allow_jump=True)
            self.engine.do_combat_wiggle()
            self.engine.do_crouch_peek(allow_strafe=True)
            self.engine.do_rmb_peek()

        self.assertTrue(rel_moves, "Expected horizontal mouse movements")
        self.assertTrue(all(dy == 0 for _, dy in rel_moves), f"Found non-zero vertical mouse move: {rel_moves}")
        self.assertTrue(center_positions, "Expected cursor centering calls")
        self.assertTrue(all(pos == (960, 540) for pos in center_positions), f"Unexpected center coords: {center_positions}")

    def test_autofarm_stops_automatically_when_fortnite_minimized_or_unfocused(self):
        emitted = []
        focus_states = [True, True, True, False]

        def fake_focus():
            return focus_states.pop(0) if focus_states else False

        with patch.object(self.app, "emit", side_effect=lambda k, p: emitted.append((k, p))), \
             patch.object(self.engine, "is_target_focused", side_effect=fake_focus), \
             patch.object(ff, "send_key_hw"), \
             patch.object(ff, "send_mouse_button"):
            self.engine.key_down("w")
            self.engine.mouse_hold_set(True)
            self.assertTrue(self.engine.check_target_window_active())
            self.assertTrue(self.engine._ever_focused)
            self.assertTrue(self.engine.check_target_window_active())
            # Now window is minimized / loses focus -> must auto-stop and release all inputs
            self.assertFalse(self.engine.check_target_window_active())

        self.assertTrue(self.engine.stop.is_set(), "Autofarm must stop when Fortnite is minimized/unfocused")
        self.assertEqual(len(self.engine.held_keys), 0)
        self.assertFalse(self.engine.mouse_down)
        self.assertIn(("log", {"key": "log_fn_minimized"}), emitted)
        self.assertIn(("detail", {"key": "dt_fn_minimized"}), emitted)

    def test_play_again_across_all_monitor_resolutions_backgrounds_and_polarities(self):
        im = cv2.imdecode(np.fromfile(str(ff.TEMPLATES / "play_again.png"), dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
        th, tw = im.shape[:2]
        pill_mask = (im > 130) | (
            (np.arange(th)[:, None] >= 25)
            & (np.arange(th)[:, None] <= 70)
            & (np.arange(tw)[None, :] >= 100)
            & (np.arange(tw)[None, :] <= 388)
        )
        unselected_im = np.where(im < 90, 200, 49).astype(np.uint8)

        resolutions = [
            (1280, 720),
            (1366, 768),
            (1600, 900),
            (1440, 1080),
            (1280, 1024),
            (1680, 1050),
            (1920, 1080),
            (1920, 1200),
            (2560, 1080),
            (2560, 1440),
            (2560, 1600),
            (3440, 1440),
            (3840, 2160),
        ]
        bx0, by0 = 1350, 880
        true_cx_1080 = bx0 + tw / 2.0
        true_cy_1080 = by0 + th / 2.0

        for state_name, btn_img in (("selected", im), ("unselected", unselected_im)):
            for bg_val in (30, 210):
                base = np.full((1080, 1920), bg_val, dtype=np.uint8)
                base[60:110, 200:750] = 200
                base[68:102, 220:730] = 35
                roi = base[by0:by0 + th, bx0:bx0 + tw]
                roi[pill_mask] = btn_img[pill_mask]
                for res_w, res_h in resolutions:
                    interp = cv2.INTER_AREA if res_h < 1080 else cv2.INTER_CUBIC
                    scaled = cv2.resize(base, (res_w, res_h), interpolation=interp)
                    score, box = self.engine.matcher.find(scaled, "play_again")
                    self.assertIsNotNone(
                        box,
                        f"Failed to detect play_again ({state_name}, bg={bg_val}) at {res_w}x{res_h} (score={score:.3f})",
                    )
                    x, y, w, h = box
                    cx = x + w / 2.0
                    cy = y + h / 2.0
                    exp_cx = true_cx_1080 * (res_w / 1920.0)
                    exp_cy = true_cy_1080 * (res_h / 1080.0)
                    self.assertLess(abs(cx - exp_cx), max(28.0, res_w * 0.02))
                    self.assertLess(abs(cy - exp_cy), max(20.0, res_h * 0.02))

    def test_method1_reclicks_play_again_if_first_click_only_focuses_button(self):
        im = cv2.imdecode(np.fromfile(str(ff.TEMPLATES / "play_again.png"), dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
        unselected_im = np.where(im < 90, 200, 49).astype(np.uint8)
        frame_unselected = np.full((1080, 1920), 40, dtype=np.uint8)
        frame_unselected[880:880 + im.shape[0], 1350:1350 + im.shape[1]] = unselected_im
        frame_selected = np.full((1080, 1920), 40, dtype=np.uint8)
        frame_selected[880:880 + im.shape[0], 1350:1350 + im.shape[1]] = im

        clicks = []

        def fake_click(name, label, timeout=None):
            clicks.append(name)
            return True

        def fake_wait(sec):
            if sec == 4.5:
                self.engine.stop.set()

        frames = [frame_unselected, frame_selected]
        with patch.object(self.engine, "is_target_focused", return_value=True), \
             patch.object(self.engine, "frame", side_effect=lambda *a: frames.pop(0) if frames else frame_selected), \
             patch.object(self.engine, "click", side_effect=fake_click), \
             patch.object(self.engine, "wait", side_effect=fake_wait):
            self.engine.method1()

        self.assertEqual(clicks, ["play_again", "play_again"])

    def test_lobby_mode_squad_vs_solo_and_modal_switching(self):
        pb = cv2.imdecode(np.fromfile(str(ff.TEMPLATES / "play_button.png"), dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
        sq = cv2.imdecode(np.fromfile(str(ff.TEMPLATES / "mode_squad_fill.png"), dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
        so = cv2.imdecode(np.fromfile(str(ff.TEMPLATES / "mode_solo.png"), dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
        eg = cv2.imdecode(np.fromfile(str(ff.TEMPLATES / "esc_gotovo.png"), dtype=np.uint8), cv2.IMREAD_GRAYSCALE)

        self.engine.monitor = {"left": 0, "top": 0, "width": 1920, "height": 1080}

        # 1. Lobby with Squads + Fill ('Отряд, Заполнить') must NOT open modal (tested at both 1080p and 4K!)
        lobby_squad = np.full((1080, 1920), 40, dtype=np.uint8)
        bx, by = 1480, 920
        lobby_squad[by:by + pb.shape[0], bx:bx + pb.shape[1]] = pb
        lobby_squad[by - 150:by - 150 + sq.shape[0], bx + 35:bx + 35 + sq.shape[1]] = sq
        lobby_squad_4k = cv2.resize(lobby_squad, (3840, 2160), interpolation=cv2.INTER_CUBIC)
        with patch.object(self.engine, "is_target_focused", return_value=True), \
             patch.object(ff, "click_screen_pos") as m_click:
            changed = self.engine.ensure_squad_fill_in_lobby(lobby_squad)
            self.assertFalse(changed)
            changed_4k = self.engine.ensure_squad_fill_in_lobby(lobby_squad_4k)
            self.assertFalse(changed_4k)
            m_click.assert_not_called()

        # 2. Realistic async modal simulation:
        #    When Solo opens, Fill is LOCKED/DIM (odin_tail >= 0.11, lbl_white == 0.000).
        #    Right after Squads icon is clicked, Fortnite takes 1 frame still locked, then unlocks as ОТРЯД + ЗАПОЛНИТЬ (ON)!
        #    We MUST wait for unlock and NOT toggle ЗАПОЛНИТЬ off, then close cleanly via Esc.
        lobby_solo = np.full((1080, 1920), 40, dtype=np.uint8)
        lobby_solo[by:by + pb.shape[0], bx:bx + pb.shape[1]] = pb
        lobby_solo[by - 150:by - 150 + so.shape[0], bx + 35:bx + 35 + so.shape[1]] = so

        gx, gy = 1556, 912
        gw_b, gh_b = eg.shape[1], eg.shape[0]
        hx0, hx1 = int(round(gx - 1.120 * gw_b)), int(round(gx - 0.770 * gw_b))
        hy0, hy1 = int(round(gy - 5.920 * gh_b)), int(round(gy - 5.680 * gh_b))
        tx0, tx1 = int(round(gx - 1.600 * gw_b)), int(round(gx - 0.370 * gw_b))
        ty0, ty1 = int(round(gy - 4.460 * gh_b)), int(round(gy - 4.240 * gh_b))
        ntx0, ntx1 = int(round(gx - 0.835 * gw_b)), int(round(gx - 0.415 * gw_b))
        fx_rel = int(round(gx + 0.585 * gw_b))
        fy_rel = int(round(gy - 4.560 * gh_b))

        # Construct realistic BGR modal frames for Solo-Locked, Squad-ON (ЗАПОЛНИТЬ), and Squad-OFF (НЕ ЗАПОЛНЯТЬ)
        modal_base_bgr = np.full((1080, 1920, 3), (95, 18, 45), dtype=np.uint8)  # dark Fortnite modal purple
        modal_base_bgr[gy:gy + gh_b, gx:gx + gw_b] = cv2.cvtColor(eg, cv2.COLOR_GRAY2BGR)

        modal_solo_locked = modal_base_bgr.copy()
        modal_solo_locked[hy0:hy1, hx0:hx1] = (230, 230, 230)  # ОДИНОЧКИ tail bright, Fill locked dim (lbl=0)

        modal_squad_on = modal_base_bgr.copy()
        modal_squad_on[ty0:ty1, tx0:ntx0 - 2] = (235, 235, 235)  # 'ЗАПОЛНИТЬ' text (ne_tail stays dim)
        modal_squad_on[fy_rel - 16:fy_rel + 16, fx_rel - 26:fx_rel + 12] = (0, 235, 245)  # Yellow HSV Fill ON track

        modal_squad_off = modal_base_bgr.copy()
        modal_squad_off[ty0:ty1, tx0:ntx1] = (235, 235, 235)  # 'НЕ ЗАПОЛНЯТЬ' extends into ne_tail!

        lobby_squad_bgr = cv2.cvtColor(lobby_squad, cv2.COLOR_GRAY2BGR)

        # Case A: Solo-locked stays locked 1 check after Squads click, then auto-unlocks with Fill ALREADY ON -> must NOT click Fill toggle!
        state_a = {"phase": "opening", "squad_checks": 0, "clicks": [], "keys": []}

        def fake_frame_a():
            ph = state_a["phase"]
            if ph == "opening":
                return cv2.cvtColor(modal_solo_locked, cv2.COLOR_BGR2GRAY), modal_solo_locked
            if ph == "wait_squad":
                state_a["squad_checks"] += 1
                if state_a["squad_checks"] < 2:
                    return cv2.cvtColor(modal_solo_locked, cv2.COLOR_BGR2GRAY), modal_solo_locked
                return cv2.cvtColor(modal_squad_on, cv2.COLOR_BGR2GRAY), modal_squad_on
            return lobby_squad, lobby_squad_bgr

        def fake_click_a(x, y):
            state_a["clicks"].append((x, y))
            if len(state_a["clicks"]) == 2:
                state_a["phase"] = "wait_squad"

        def fake_tap_a(key, hold_s=0.06, allow_when_busy=False):
            state_a["keys"].append(key)
            if key == "esc":
                state_a["phase"] = "closed"

        with patch.object(self.engine, "is_target_focused", return_value=True), \
             patch.object(self.engine, "frame_color", side_effect=fake_frame_a), \
             patch.object(ff, "click_screen_pos", side_effect=fake_click_a), \
             patch.object(self.engine, "tap_key", side_effect=fake_tap_a), \
             patch.object(ff, "set_cursor_pos"), \
             patch.object(time, "sleep"):
            changed2 = self.engine.ensure_squad_fill_in_lobby(lobby_solo)
            self.assertTrue(changed2)
            # Only 2 clicks: (1) mode pill, (2) Squads icon! Never toggled ЗАПОЛНИТЬ off, closed cleanly via Esc!
            self.assertEqual(len(state_a["clicks"]), 2, f"Should not touch Fill when auto-unlocked ON: {state_a['clicks']}")
            self.assertEqual(state_a["keys"], ["esc"])

        # Case B: Squads unlocks as 'НЕ ЗАПОЛНЯТЬ' (OFF) -> must click Fill ONCE, wait for ON, Esc ignored once -> click ESC ГОТОВО fallback!
        state_b = {"phase": "wait_squad", "fill_checks": 0, "clicks": [], "keys": []}

        def fake_frame_b():
            ph = state_b["phase"]
            if ph == "wait_squad":
                return cv2.cvtColor(modal_squad_off, cv2.COLOR_BGR2GRAY), modal_squad_off
            if ph == "wait_fill":
                state_b["fill_checks"] += 1
                if state_b["fill_checks"] < 2:
                    return cv2.cvtColor(modal_squad_off, cv2.COLOR_BGR2GRAY), modal_squad_off
                return cv2.cvtColor(modal_squad_on, cv2.COLOR_BGR2GRAY), modal_squad_on
            if ph == "esc_missed":
                return cv2.cvtColor(modal_squad_on, cv2.COLOR_BGR2GRAY), modal_squad_on
            return lobby_squad, lobby_squad_bgr

        def fake_click_b(x, y):
            state_b["clicks"].append((x, y))
            if len(state_b["clicks"]) == 3:
                state_b["phase"] = "wait_fill"
            elif len(state_b["clicks"]) >= 4:
                state_b["phase"] = "closed"

        def fake_tap_b(key, hold_s=0.06, allow_when_busy=False):
            state_b["keys"].append(key)
            # Simulate Esc failing once so ESC ГОТОВО fallback click runs
            if state_b["phase"] == "wait_fill":
                state_b["phase"] = "esc_missed"

        clock_b = [1000.0]
        def fake_sleep_b(sec):
            clock_b[0] += sec

        with patch.object(self.engine, "is_target_focused", return_value=True), \
             patch.object(self.engine, "frame_color", side_effect=fake_frame_b), \
             patch.object(ff, "click_screen_pos", side_effect=fake_click_b), \
             patch.object(self.engine, "tap_key", side_effect=fake_tap_b), \
             patch.object(ff, "set_cursor_pos"), \
             patch.object(ff.time, "sleep", side_effect=fake_sleep_b), \
             patch.object(ff.time, "monotonic", side_effect=lambda: clock_b[0]):
            changed3 = self.engine.ensure_squad_fill_in_lobby(lobby_solo)
            self.assertTrue(changed3)
            # 4 clicks: mode pill, Squads icon, Fill toggle (was OFF), ESC ГОТОВО fallback after Esc miss
            self.assertEqual(len(state_b["clicks"]), 4, f"Expected 4 clicks with fallback close, got {state_b['clicks']}")

    def test_method1_periodic_10_to_15_min_lobby_return_and_squad_check(self):
        pa = cv2.imdecode(np.fromfile(str(ff.TEMPLATES / "play_again.png"), dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
        frame_post = np.full((1080, 1920), 40, dtype=np.uint8)
        frame_post[880:880 + pa.shape[0], 1350:1350 + pa.shape[1]] = pa

        events = []

        def fake_return_lobby(g=None):
            events.append("return_to_lobby")
            return True

        def fake_click(name, label, timeout=None):
            events.append(f"click:{name}")
            self.engine.stop.set()
            return True

        with patch.object(self.engine, "is_target_focused", return_value=True), \
             patch.object(self.engine, "frame", return_value=frame_post), \
             patch.object(self.engine, "return_to_lobby_from_match", side_effect=fake_return_lobby), \
             patch.object(self.engine, "click", side_effect=fake_click), \
             patch.object(self.engine, "wait"):
            # Force periodic check due right on start by returning 0.0 for initial random.uniform
            with patch.object(ff.random, "uniform", side_effect=[-1.0, 720.0]):
                self.engine.method1()

        self.assertEqual(events, ["return_to_lobby", "click:play_button"])
        self.assertGreater(self.engine.next_lobby_mode_check, time.monotonic() + 600.0)

    def test_english_ui_aliases_no_fill_rejection_and_013921_modal_trace(self):
        # 1. Logical aliases resolve English Fortnite screens automatically
        for logical, en_name in (
            ("play_button", "play_button_en"),
            ("play_again", "play_again_en"),
            ("return_lobby", "return_lobby_en"),
            ("connecting", "connecting_en"),
            ("mode_solo", "mode_solo_en"),
            ("esc_gotovo", "esc_done_en"),
            ("continue_btn", "continue_btn_en"),
            ("claim_btn", "claim_btn_en"),
        ):
            tpl = cv2.imdecode(np.fromfile(str(ff.TEMPLATES / f"{en_name}.png"), dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
            canvas = np.full((1080, 1920), 40, dtype=np.uint8)
            canvas[500:500 + tpl.shape[0], 800:800 + tpl.shape[1]] = tpl
            score, box = self.engine.matcher.find(canvas, logical)
            self.assertIsNotNone(box, f"Logical '{logical}' failed to resolve EN '{en_name}' (score={score:.3f})")

        # 2. English Lobby: 'Squad + Fill' passes; 'Squad + No Fill' and 'Solo' must NOT pass as Squads+Fill
        pb_en = cv2.imdecode(np.fromfile(str(ff.TEMPLATES / "play_button_en.png"), dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
        sq_en = cv2.imdecode(np.fromfile(str(ff.TEMPLATES / "mode_squad_fill_en.png"), dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
        fl_en = cv2.imdecode(np.fromfile(str(ff.TEMPLATES / "mode_fill_en.png"), dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
        so_en = cv2.imdecode(np.fromfile(str(ff.TEMPLATES / "mode_solo_en.png"), dtype=np.uint8), cv2.IMREAD_GRAYSCALE)

        self.engine.monitor = {"left": 0, "top": 0, "width": 1920, "height": 1080}
        bx, by = 1480, 920
        lobby_en_sq_fill = np.full((1080, 1920), 40, dtype=np.uint8)
        lobby_en_sq_fill[by:by + pb_en.shape[0], bx:bx + pb_en.shape[1]] = pb_en
        # Synthetic tan pill matching Zero Build, Squad, Fill layout
        lobby_en_sq_fill[by - 190:by - 95, bx:bx + pb_en.shape[1]] = 184
        lobby_en_sq_fill[by - 178:by - 178 + sq_en.shape[0], bx + 200:bx + 200 + sq_en.shape[1]] = sq_en
        lobby_en_sq_fill[by - 140:by - 140 + fl_en.shape[0], bx + 60:bx + 60 + fl_en.shape[1]] = fl_en

        ok_sq, _, _, _, _, _ = self.engine._lobby_mode_state(lobby_en_sq_fill)
        self.assertTrue(ok_sq, "English Squad + Fill lobby must be accepted")

        # Insert dark 'No ' strokes inside the leading blank gap before 'Fill'
        lobby_en_no_fill = lobby_en_sq_fill.copy()
        fy0 = by - 140
        fx0 = bx + 60
        lobby_en_no_fill[fy0 + fl_en.shape[0] // 4:fy0 + (2 * fl_en.shape[0]) // 3, fx0:fx0 + int(0.11 * fl_en.shape[1])] = 20
        ok_nf, has_pill_nf, _, _, _, _ = self.engine._lobby_mode_state(lobby_en_no_fill)
        self.assertFalse(ok_nf, "English Squad + No Fill must NOT be accepted as Fill ON")
        self.assertTrue(has_pill_nf)

        lobby_en_solo = np.full((1080, 1920), 40, dtype=np.uint8)
        lobby_en_solo[by:by + pb_en.shape[0], bx:bx + pb_en.shape[1]] = pb_en
        lobby_en_solo[by - 160:by - 160 + so_en.shape[0], bx + 80:bx + 80 + so_en.shape[1]] = so_en
        ok_so, _, _, so_box_en, _, _ = self.engine._lobby_mode_state(lobby_en_solo)
        self.assertFalse(ok_so)
        self.assertIsNotNone(so_box_en)

        # 3. Real 01.39.21 bug trace: even if esc_gotovo matches 0.96x (1560, 912, 220, 87) while Squads settles
        #    with icon-1 -> icon-4 yellow bars and Fill auto-unlocks ON, Fill toggle must NEVER be clicked off,
        #    and if Fill flickers OFF during 2-frame check it is caught before closing.
        eg = cv2.imdecode(np.fromfile(str(ff.TEMPLATES / "esc_gotovo.png"), dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
        eg96 = cv2.resize(eg, (220, 87), interpolation=cv2.INTER_AREA)
        base_modal = np.full((1080, 1920, 3), (95, 18, 45), dtype=np.uint8)
        base_modal[910:910 + eg.shape[0], 1555:1555 + eg.shape[1]] = cv2.cvtColor(eg, cv2.COLOR_GRAY2BGR)
        # Icon 1 yellow underline (Solo selected + Fill locked)
        locked_f = base_modal.copy()
        locked_f[402:414, 1478:1538] = (0, 235, 245)

        # Icon 4 yellow underline + white card + yellow Fill ON track (with 0.96x matched box (1560,912,220,87))
        sq_on_096 = np.full((1080, 1920, 3), (95, 18, 45), dtype=np.uint8)
        sq_on_096[912:912 + 87, 1560:1560 + 220] = cv2.cvtColor(eg96, cv2.COLOR_GRAY2BGR)
        sq_on_096[352:404, 1723:1785] = (240, 240, 240)
        sq_on_096[402:414, 1723:1785] = (0, 235, 245)
        sq_on_096[475:517, 1648:1730] = (0, 235, 245)
        sq_on_096[506:524, 1200:1360] = (235, 235, 235)

        sl, sq, fu, fo = self.engine._modal_team_and_fill_state(
            cv2.cvtColor(locked_f, cv2.COLOR_BGR2GRAY), locked_f, 1555, 910, 229, 91
        )
        self.assertEqual((sl, sq, fu, fo), (True, False, False, False))

        sl2, sq2, fu2, fo2 = self.engine._modal_team_and_fill_state(
            cv2.cvtColor(sq_on_096, cv2.COLOR_BGR2GRAY), sq_on_096, 1560, 912, 220, 87
        )
        self.assertEqual((sl2, sq2, fu2, fo2), (False, True, True, True))

    def test_error_popup_continue_detection_and_method1_method2_recovery(self):
        ru_tpl = cv2.imdecode(np.fromfile(str(ff.TEMPLATES / "continue_btn.png"), dtype=np.uint8), cv2.IMREAD_COLOR)
        en_tpl = cv2.imdecode(np.fromfile(str(ff.TEMPLATES / "continue_btn_en.png"), dtype=np.uint8), cv2.IMREAD_COLOR)
        pb_ru = cv2.imdecode(np.fromfile(str(ff.TEMPLATES / "play_button.png"), dtype=np.uint8), cv2.IMREAD_GRAYSCALE)

        def build_error_modal_bgr(btn_patch: np.ndarray, width: int = 1920, height: int = 1080, shimmer: bool = False, include_red: bool = True, bars: int = 2) -> np.ndarray:
            sc = height / 1080.0
            canvas = np.full((height, width, 3), (65, 38, 30), dtype=np.uint8)
            cx = width // 2
            top_y = int(round(height * 0.44))
            gap = int(round(height * 0.085))
            bar_half = int(round(width * 0.19))
            bh = max(4, int(round(7 * sc)))
            if bars >= 1:
                canvas[top_y:top_y + bh, cx - bar_half:cx + bar_half] = (235, 115, 15)
            if bars >= 2:
                bot_y = top_y + gap
                canvas[bot_y:bot_y + bh, cx - bar_half:cx + bar_half] = (235, 115, 15)
            else:
                bot_y = top_y + gap
            if include_red:
                cv2.circle(canvas, (cx, max(20, top_y - int(round(65 * sc)))), max(10, int(round(20 * sc))), (40, 60, 235), -1)
            bw = int(round(btn_patch.shape[1] * sc))
            bh_btn = int(round(btn_patch.shape[0] * sc))
            rs_btn = cv2.resize(btn_patch, (bw, bh_btn), interpolation=cv2.INTER_AREA if sc < 1 else cv2.INTER_CUBIC)
            # Tint bright background to Fortnite yellow with optional left white shimmer
            is_bg = rs_btn[:, :, 0] > 160
            yellow_btn = rs_btn.copy()
            yellow_btn[is_bg] = (0, 235, 245)
            if shimmer:
                half = bw // 2
                shimmer_mask = is_bg[:, :half]
                yellow_btn[:, :half][shimmer_mask] = (245, 245, 245)
            by0 = bot_y + bh + max(8, int(round(16 * sc)))
            bx0 = cx - bw // 2
            canvas[by0:by0 + bh_btn, bx0:bx0 + bw] = yellow_btn
            return canvas

        # 1. Layer 1 & Layer 2 detect RU/EN error modals across 720p, 1080p, 4K (including white shimmer & inverted)
        for btn_p, shim in ((ru_tpl, True), (en_tpl, False)):
            for fw, fh in ((1280, 720), (1920, 1080), (3840, 2160)):
                modal_bgr = build_error_modal_bgr(btn_p, width=fw, height=fh, shimmer=shim)
                modal_gray = cv2.cvtColor(modal_bgr, cv2.COLOR_BGR2GRAY)
                b1 = self.engine.find_error_continue(modal_gray, modal_bgr)
                self.assertIsNotNone(b1, f"Template+HSV failed at {fw}x{fh} (shimmer={shim})")
                b2 = self.engine._detect_error_modal_button(modal_gray, modal_bgr)
                self.assertIsNotNone(b2, f"Structural HSV fallback failed at {fw}x{fh} (shimmer={shim})")

        # Inverted dark unselected continue button still matches via DUAL_POLARITY_CORE
        inv_ru = (255 - ru_tpl).astype(np.uint8)
        canv_inv = np.full((1080, 1920), 40, dtype=np.uint8)
        canv_inv[500:500 + inv_ru.shape[0], 800:800 + inv_ru.shape[1]] = cv2.cvtColor(inv_ru, cv2.COLOR_BGR2GRAY)
        s_inv, b_inv = self.engine.matcher.find(canv_inv, "continue_btn")
        self.assertIsNotNone(b_inv, f"Inverted continue_btn failed (score={s_inv:.3f})")

        # 2. Layer 2 negative guards: missing red badge, single bar, monochrome/grayscale, or lobby pill must return None
        no_red = build_error_modal_bgr(ru_tpl, include_red=False)
        self.assertIsNone(self.engine._detect_error_modal_button(cv2.cvtColor(no_red, cv2.COLOR_BGR2GRAY), no_red))
        one_bar = build_error_modal_bgr(ru_tpl, bars=1)
        self.assertIsNone(self.engine._detect_error_modal_button(cv2.cvtColor(one_bar, cv2.COLOR_BGR2GRAY), one_bar))
        modal_1080_bgr = build_error_modal_bgr(ru_tpl, width=1920, height=1080, shimmer=True)
        modal_1080_gray = cv2.cvtColor(modal_1080_bgr, cv2.COLOR_BGR2GRAY)
        mono_bgr = cv2.cvtColor(modal_1080_gray, cv2.COLOR_GRAY2BGR)
        self.assertIsNone(self.engine._detect_error_modal_button(modal_1080_gray, mono_bgr))
        lobby_bgr = np.full((1080, 1920, 3), (45, 25, 30), dtype=np.uint8)
        lobby_bgr[900:900 + pb_ru.shape[0], 1450:1450 + pb_ru.shape[1]] = cv2.cvtColor(pb_ru, cv2.COLOR_GRAY2BGR)
        lobby_gray = cv2.cvtColor(lobby_bgr, cv2.COLOR_BGR2GRAY)
        self.assertIsNone(self.engine.find_error_continue(lobby_gray, lobby_bgr))

        # 3. dismiss_error_dialog: no extra frame() on clean frames, focus-loss abort, retry at 1.1s, cooldown, and anti_loop check
        self.engine.monitor = {"left": 0, "top": 0, "width": 1920, "height": 1080}
        clean_calls = []
        with patch.object(self.engine, "is_target_focused", return_value=True), \
             patch.object(self.engine, "frame", side_effect=lambda *a: clean_calls.append(1) or lobby_gray):
            self.assertFalse(self.engine.dismiss_error_dialog(lobby_gray, lobby_bgr))
        self.assertEqual(len(clean_calls), 0, "Clean caller frame must never trigger extra self.frame() calls")

        # Focus-loss abort mid-poll returns False cleanly
        focus_seq = [True, True, False]
        with patch.object(self.engine, "check_target_window_active", side_effect=lambda: focus_seq.pop(0) if focus_seq else False), \
             patch.object(ff, "click_screen_pos"), \
             patch.object(ff, "set_cursor_pos"), \
             patch.object(time, "sleep"):
            self.engine._last_button_click_ts.clear()
            self.assertFalse(self.engine.dismiss_error_dialog(modal_1080_gray, modal_1080_bgr))

        # anti_loop (method=2) halts inputs on error popup; method=0 stays OpenCV-free
        self.app.set_cfg("method", 2)
        self.app.set_cfg("immediate", True)
        self.app.set_cfg("human", True)
        rel_calls = []
        with patch.object(self.engine, "is_target_focused", return_value=True), \
             patch.object(self.engine, "frame", return_value=modal_1080_gray), \
             patch.object(self.engine, "release_all", side_effect=lambda: rel_calls.append(1)), \
             patch.object(self.engine, "set_move_keys"):
            self.engine.stop.clear()
            t_anti = threading.Thread(target=self.engine.anti_loop)
            t_anti.start()
            time.sleep(0.25)
            self.engine.stop.set()
            t_anti.join(timeout=2.0)
        self.assertGreaterEqual(len(rel_calls), 1, "anti_loop(method=2) must halt inputs when error dialog is visible")

        self.engine.stop.clear()
        self.app.set_cfg("method", 0)
        with patch.object(self.engine, "is_target_focused", return_value=True), \
             patch.object(self.engine, "find_error_continue", side_effect=AssertionError("Method 0 must not scan error popups")), \
             patch.object(ff, "send_key_hw"), \
             patch.object(ff, "send_mouse_rel"):
            t_m0 = threading.Thread(target=self.engine.anti_loop)
            t_m0.start()
            time.sleep(0.18)
            self.engine.stop.set()
            t_m0.join(timeout=2.0)
        self.engine.stop.clear()
        self.app.set_cfg("method", 1)

        # Retry at 1.1s if first click didn't close popup yet
        clk_r = [100.0]
        def fake_sleep_r(sec):
            clk_r[0] += sec
        r_clicks = []
        r_frames = [modal_1080_gray, modal_1080_gray, modal_1080_gray, modal_1080_gray, modal_1080_gray, lobby_gray]
        with patch.object(self.engine, "is_target_focused", return_value=True), \
             patch.object(self.engine, "frame", side_effect=lambda *a: r_frames.pop(0) if r_frames else lobby_gray), \
             patch.object(ff, "click_screen_pos", side_effect=lambda x, y: r_clicks.append((x, y))), \
             patch.object(ff, "set_cursor_pos"), \
             patch.object(ff.time, "sleep", side_effect=fake_sleep_r), \
             patch.object(ff.time, "monotonic", side_effect=lambda: clk_r[0]):
            self.engine._last_button_click_ts.clear()
            self.assertTrue(self.engine.dismiss_error_dialog(modal_1080_gray, modal_1080_bgr))
            self.assertEqual(len(r_clicks), 2, f"Expected initial + 1.1s retry click, got {r_clicks}")
            # Cooldown within 1.5s refuses immediate re-click
            self.assertFalse(self.engine.dismiss_error_dialog(modal_1080_gray, modal_1080_bgr))

        # 4. Method 1 with safe=False: error popup -> dismisses Continue -> recovers and clicks Play in lobby -> clears _recover_lobby_until
        self.app.set_cfg("safe", False)
        self.engine._last_button_click_ts.clear()
        self.engine._recover_lobby_until = 0.0
        m1_clicks = []
        m1_seq = [modal_1080_gray, lobby_gray]

        def m1_frame(*a):
            if m1_seq:
                return m1_seq[0]
            return lobby_gray

        def m1_click_pos(x, y):
            m1_clicks.append((x, y))
            if len(m1_clicks) == 1:
                if m1_seq:
                    m1_seq.pop(0)
            else:
                self.engine.stop.set()

        with patch.object(self.engine, "is_target_focused", return_value=True), \
             patch.object(self.engine, "frame", side_effect=m1_frame), \
             patch.object(ff, "click_screen_pos", side_effect=m1_click_pos), \
             patch.object(ff, "set_cursor_pos"), \
             patch.object(time, "sleep"):
            self.engine.method1()
        self.assertGreaterEqual(len(m1_clicks), 2, f"Method 1 (safe=False) did not click Continue then Play: {m1_clicks}")
        self.assertEqual(self.engine._recover_lobby_until, 0.0)

        # 5. Method 2 mid-timer error popup -> clicks Continue -> aborts wait timer cleanly -> skips Esc/Menu -> clicks Play again
        self.engine.stop.clear()
        self.engine._last_button_click_ts.clear()
        self.engine._recover_lobby_until = 0.0
        self.app.set_cfg("min", 15)
        self.app.set_cfg("max", 15)
        clk_m2 = [5000.0]
        m2_events = []
        m2_state = {"in_timer": False, "err_dismissed": False}

        def fake_sleep_m2(sec):
            clk_m2[0] += sec

        def fake_m2_frame(*a):
            if m2_state["in_timer"] and not m2_state["err_dismissed"]:
                return modal_1080_gray
            return lobby_gray

        def fake_m2_click_pos(x, y):
            m2_events.append(("click_pos", x, y))
            if not m2_state["in_timer"]:
                m2_state["in_timer"] = True
            elif not m2_state["err_dismissed"]:
                m2_state["err_dismissed"] = True
                clk_m2[0] += 11.0  # advance past 10s play_button cooldown after returning to lobby
            else:
                self.engine.stop.set()

        with patch.object(self.engine, "is_target_focused", return_value=True), \
             patch.object(self.engine, "frame", side_effect=fake_m2_frame), \
             patch.object(ff, "click_screen_pos", side_effect=fake_m2_click_pos), \
             patch.object(ff, "send_key_hw", side_effect=lambda k, d: m2_events.append(("key", k, d))), \
             patch.object(ff, "set_cursor_pos"), \
             patch.object(ff.time, "sleep", side_effect=fake_sleep_m2), \
             patch.object(ff.time, "monotonic", side_effect=lambda: clk_m2[0]):
            self.engine.method2()

        esc_presses = [e for e in m2_events if e == ("key", "esc", True)]
        pos_clicks = [e for e in m2_events if e[0] == "click_pos"]
        self.assertEqual(len(esc_presses), 0, f"Method 2 should skip Esc after dismissing mid-timer popup: {m2_events}")
        self.assertGreaterEqual(len(pos_clicks), 3, f"Expected Play -> Continue -> Play clicks, got {pos_clicks}")

    def _build_reward_frame(
        self,
        tpl_name: str,
        width: int = 1920,
        height: int = 1080,
        gamepad_a: bool = False,
        letterbox_4_3: bool = False,
        inverted: bool = False,
        showcase_seed: int = 1,
    ) -> np.ndarray:
        tpl = cv2.imdecode(np.fromfile(str(ff.TEMPLATES / f"{tpl_name}.png"), dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
        act_h = int(round(width * 9.0 / 16.0)) if letterbox_4_3 else height
        canvas = np.full((act_h, width), 178 if not inverted else 42, dtype=np.uint8)
        # Distinct reward showcase silhouette so page-to-page changes are clear
        cy_s, cx_s = int(act_h * 0.42), width // 2
        if showcase_seed % 2 == 1:
            cv2.circle(canvas, (cx_s, cy_s), max(24, act_h // 8), 235 if not inverted else 210, -1)
        else:
            cv2.rectangle(
                canvas,
                (cx_s - act_h // 7, cy_s - act_h // 9),
                (cx_s + act_h // 7, cy_s + act_h // 9),
                75 if not inverted else 190,
                -1,
            )

        scale = act_h / 1080.0
        tw = max(20, int(round(tpl.shape[1] * scale)))
        th = max(12, int(round(tpl.shape[0] * scale)))
        rtpl = cv2.resize(tpl, (tw, th), interpolation=cv2.INTER_AREA if scale < 1.0 else cv2.INTER_CUBIC)
        if inverted:
            rtpl = 255 - rtpl

        pill_bg = 232 if not inverted else 42
        pad_left = int(round(62 * scale)) if gamepad_a else int(round(14 * scale))
        pad_right = int(round(14 * scale))
        pill_w = pad_left + tw + pad_right
        pill_h = max(th + int(round(10 * scale)), th + 4)
        px0 = (width - pill_w) // 2
        py0 = min(act_h - pill_h - 4, int(round(act_h * 0.885)))

        cv2.rectangle(canvas, (px0, py0), (px0 + pill_w, py0 + pill_h), pill_bg, -1)
        tx0 = px0 + pad_left
        ty0 = py0 + (pill_h - th) // 2
        canvas[ty0:ty0 + th, tx0:tx0 + tw] = rtpl
        if gamepad_a:
            g_cx = px0 + int(round(30 * scale))
            g_cy = py0 + pill_h // 2
            cv2.circle(canvas, (g_cx, g_cy), max(4, int(round(12 * scale))), 35 if not inverted else 235, -1)

        if letterbox_4_3 and act_h < height:
            full = np.zeros((height, width), dtype=np.uint8)
            bar = (height - act_h) // 2
            full[bar:bar + act_h, :] = canvas
            return full
        return canvas

    def test_reward_claim_ru_en_gamepad_multipage_and_token_screenshot_first(self):
        # 1. Detect RU & EN across 640x480 letterbox+(A), 1024x576, 1080p, 4K, and dark polarity
        ru_lb = self._build_reward_frame("claim_btn", 640, 480, gamepad_a=True, letterbox_4_3=True, showcase_seed=1)
        box_ru_lb = self.engine.find_reward_claim(ru_lb)
        self.assertIsNotNone(box_ru_lb, "Failed to match RU letterboxed 640x480 (A) ПОЛУЧИТЬ")
        rx, ry, rw, rh = box_ru_lb
        self.assertLess(abs((rx + rw / 2.0) - 320.0), 18.0, f"Gamepad (A) pill click misaligned: {box_ru_lb}")

        for tname, w, h, inv in (
            ("claim_btn_en", 1024, 576, False),
            ("claim_btn", 1920, 1080, False),
            ("claim_btn_en", 1920, 1080, True),
            ("claim_btn_en", 3840, 2160, False),
        ):
            fr = self._build_reward_frame(tname, w, h, gamepad_a=(tname == "claim_btn"), inverted=inv)
            box = self.engine.find_reward_claim(fr)
            self.assertIsNotNone(box, f"Failed find_reward_claim for {tname} {w}x{h} inv={inv}")

        # 2. Reject blank, lobby, and bright HUD screens
        self.assertIsNone(self.engine.find_reward_claim(np.zeros((1080, 1920), dtype=np.uint8)))
        pb = cv2.imdecode(np.fromfile(str(ff.TEMPLATES / "play_button.png"), dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
        lobby = np.full((1080, 1920), 40, dtype=np.uint8)
        lobby[880:880 + pb.shape[0], 1480:1480 + pb.shape[1]] = pb
        self.assertIsNone(self.engine.find_reward_claim(lobby))

        # 3. Pirate Token screenshot-first order + 2-page consecutive reward claim
        page1 = self._build_reward_frame("claim_btn", 1920, 1080, gamepad_a=True, showcase_seed=1)
        page2 = self._build_reward_frame("claim_btn_en", 1920, 1080, gamepad_a=False, showcase_seed=2)
        seq = [page1, page2, lobby]
        events = []

        class _DummyNotifier:
            enabled = True

            def check_and_notify(self, gray, app=None, cap=None, monitor=None, force=False, bgr=None):
                events.append(("notify", force, int(gray[int(gray.shape[0] * 0.42), gray.shape[1] // 2])))
                return True

        def fake_click_pos(x, y):
            events.append(("click", x, y))
            if seq and len([e for e in events if e[0] == "click"]) >= 1:
                seq.pop(0)

        self.engine.monitor = {"left": 0, "top": 0, "width": 1920, "height": 1080}
        self.engine._last_button_click_ts.clear()
        with patch.object(ff, "_LOCAL_TOKEN_NOTIFIER", _DummyNotifier()), \
             patch.object(self.engine, "is_target_focused", return_value=True), \
             patch.object(self.engine, "frame", side_effect=lambda *a: seq[0] if seq else lobby), \
             patch.object(ff, "click_screen_pos", side_effect=fake_click_pos), \
             patch.object(ff, "set_cursor_pos"), \
             patch.object(time, "sleep"):
            ok = self.engine.dismiss_reward_claim(page1)

        self.assertTrue(ok)
        self.assertTrue(events[0][1], "dismiss_reward_claim must pass force=True to notifier")
        clicks = [e for e in events if e[0] == "click"]
        notifies = [e for e in events if e[0] == "notify"]
        self.assertEqual(len(clicks), 2, f"Expected 2 reward clicks across 2 pages, got {events}")
        self.assertEqual(len(notifies), 2, f"Expected per-page notifier calls, got {events}")
        self.assertEqual([e[0] for e in events], ["notify", "click", "notify", "click"], f"Unexpected order: {events}")

        # 4. Method 1 resumes Play (even safe=False) after reward screen, and anti_loop releases keys on reward
        self.engine.stop.clear()
        self.engine._last_button_click_ts.clear()
        self.engine._recover_lobby_until = 0.0
        self.app.set_cfg("safe", False)
        m1_frames = [page1, lobby, lobby]
        m1_clicks = []

        def fake_m1_click(x, y):
            m1_clicks.append((x, y))
            if len(m1_clicks) == 1:
                m1_frames.pop(0)
            else:
                self.engine.stop.set()

        with patch.object(self.engine, "is_target_focused", return_value=True), \
             patch.object(self.engine, "frame", side_effect=lambda *a: m1_frames[0] if m1_frames else lobby), \
             patch.object(ff, "click_screen_pos", side_effect=fake_m1_click), \
             patch.object(ff, "set_cursor_pos"), \
             patch.object(time, "sleep"):
            self.engine.method1()
        self.assertGreaterEqual(len(m1_clicks), 2)

        # anti_loop must call release_all when reward screen is visible
        self.engine.stop.clear()
        self.app.set_cfg("method", 1)
        rel_calls = []

        def fake_rel():
            rel_calls.append(True)
            if len(rel_calls) >= 2:
                self.engine.stop.set()

        with patch.object(self.engine, "is_target_focused", return_value=True), \
             patch.object(self.engine, "frame", return_value=page1), \
             patch.object(self.engine, "release_all", side_effect=fake_rel), \
             patch.object(ff, "set_cursor_pos"), \
             patch.object(time, "sleep"):
            self.engine.anti_loop()
        self.assertTrue(rel_calls)

    def test_bug1_en_no_fill_gray_switch_and_desaturated_play_rejected(self):
        eg_en = cv2.imdecode(np.fromfile(str(ff.TEMPLATES / "esc_done_en.png"), dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
        gx, gy = 1556, 912
        gw_b, gh_b = eg_en.shape[1], eg_en.shape[0]
        gcx, gcy, sc = gx + gw_b / 2.0, gy + gh_b / 2.0, 1.0

        # Real color modal (purple backdrop) + desaturated gray NO FILL switch
        modal_bgr = np.full((1080, 1920, 3), (95, 18, 45), dtype=np.uint8)
        modal_bgr[gy:gy + gh_b, gx:gx + gw_b] = cv2.cvtColor(eg_en, cv2.COLOR_GRAY2BGR)
        tx0, tx1 = int(round(gcx - 481.0 * sc)), int(round(gcx - 350.0 * sc))
        ty0, ty1 = int(round(gcy - 451.0 * sc)), int(round(gcy - 431.0 * sc))
        modal_bgr[ty0:ty1, tx0:tx1] = (235, 235, 235)  # "NO FILL" text inside lbl region, leaving ne_tail empty
        fx_rel, fy_rel = int(round(gcx + 19.0 * sc)), int(round(gcy - 461.0 * sc))
        modal_bgr[fy_rel - 14:fy_rel + 14, fx_rel - 28:fx_rel + 28] = (92, 92, 92)  # Gray OFF track!
        modal_gray = cv2.cvtColor(modal_bgr, cv2.COLOR_BGR2GRAY)

        _, _, fill_unlocked, fill_is_on = self.engine._modal_team_and_fill_state(modal_gray, modal_bgr, gx, gy, gw_b, gh_b)
        self.assertTrue(fill_unlocked)
        self.assertFalse(fill_is_on, "Gray desaturated EN NO FILL switch on color frame must return fill_is_on=False")

        # Real color frame with desaturated gray Loading/Play button must be rejected; synthetic grayscale BGR keeps True
        pb_en = cv2.imdecode(np.fromfile(str(ff.TEMPLATES / "play_button_en.png"), dtype=np.uint8), cv2.IMREAD_COLOR)
        gray_play_color = np.full((300, 500, 3), (45, 25, 95), dtype=np.uint8)
        gray_play_color[40:120, 60:320] = (128, 128, 128)
        self.assertFalse(self.engine._is_yellow_play_box(gray_play_color, (60, 40, 260, 80)))
        synth_gray_bgr = cv2.cvtColor(cv2.cvtColor(pb_en, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR)
        self.assertTrue(self.engine._is_yellow_play_box(synth_gray_bgr, (0, 0, pb_en.shape[1], pb_en.shape[0])))

    def test_bug2_swing_off_blocks_lmb_hold_and_scrimmed_chip_clicks(self):
        # 1. swing=False, mouse=True must never press LMB in anti_loop
        self.app.set_cfg("method", 0)
        self.app.set_cfg("swing", False)
        self.app.set_cfg("mouse", True)
        self.app.set_cfg("human", True)
        self.app.set_cfg("walk", False)
        self.app.set_cfg("space", False)
        self.engine.stop.clear()
        self.engine.lmb_safe_after = 0.0
        lmb_calls = []

        class _FakeEv:
            def __init__(self, x, y, w):
                self.x, self.y, self.widget = x, y, w

        with patch.object(self.engine, "is_target_focused", return_value=True), \
             patch.object(ff, "send_mouse_button", side_effect=lambda d, b="left": lmb_calls.append((b, d))), \
             patch.object(ff, "send_mouse_rel"), \
             patch.object(ff, "set_cursor_pos"), \
             patch.object(ff, "send_key_hw"), \
             patch.object(time, "sleep", side_effect=lambda _s: self.engine.stop.set()):
            self.engine.anti_loop()
        self.assertFalse(any(b == "left" and d for b, d in lmb_calls), f"LMB held when swing=False: {lmb_calls}")

        # 2. Scrimmed chip clicks, inactive cta_stop, and active cta_start/reset/method clicks are ignored
        self.app.page = "main"
        self.app.running = False
        self.app.set_cfg("swing", False)
        self.app.set_cfg("walk", False)
        self.app.set_cfg("mouse", False)
        self.app.rebuild_ui(snap=True)
        for cid in ("lmb_hold", "pace_stand", "cta_stop"):
            reg = next(r for r in self.app.regions if r[0] == cid)
            self.app.on_click(_FakeEv((reg[1] + reg[3]) * 0.5 * self.app.S, (reg[2] + reg[4]) * 0.5 * self.app.S, self.app.cv))
        self.assertFalse(self.app.live("mouse"), "Scrimmed lmb_hold chip must ignore clicks")
        self.assertFalse(self.app.live("stand"), "Scrimmed pace_stand chip must ignore clicks")
        self.assertFalse(self.app._is_region_interactive("cta_stop"))

    def test_bug4_and_bug6_hwnd_unrealwindow_class_guard_and_windowed_client_rect(self):
        # Reject browser window titled Fortnite (Chrome_WidgetWin_1) & Crash Reporter (UnrealWindow)
        with patch.object(ff.user32, "GetForegroundWindow", return_value=70001), \
             patch.object(ff.user32, "IsIconic", return_value=0), \
             patch.object(ff.user32, "GetWindowTextLengthW", return_value=24), \
             patch.object(ff.user32, "GetWindowTextW", side_effect=lambda h, b, n: setattr(b, "value", "Fortnite - Google Chrome") or 24), \
             patch.object(ff.user32, "GetClassNameW", side_effect=lambda h, b, n: setattr(b, "value", "Chrome_WidgetWin_1") or 18):
            self.assertIsNone(ff.active_fortnite_hwnd())

        with patch.object(ff.user32, "GetForegroundWindow", return_value=70002), \
             patch.object(ff.user32, "IsIconic", return_value=0), \
             patch.object(ff.user32, "GetWindowTextLengthW", return_value=23), \
             patch.object(ff.user32, "GetWindowTextW", side_effect=lambda h, b, n: setattr(b, "value", "Fortnite Crash Reporter") or 23), \
             patch.object(ff.user32, "GetClassNameW", side_effect=lambda h, b, n: setattr(b, "value", "UnrealWindow") or 12):
            self.assertIsNone(ff.active_fortnite_hwnd())

        with patch.object(ff.user32, "GetForegroundWindow", return_value=70003), \
             patch.object(ff.user32, "IsIconic", return_value=0), \
             patch.object(ff.user32, "GetWindowTextLengthW", return_value=10), \
             patch.object(ff.user32, "GetWindowTextW", side_effect=lambda h, b, n: setattr(b, "value", "Fortnite  ") or 10), \
             patch.object(ff.user32, "GetClassNameW", side_effect=lambda h, b, n: setattr(b, "value", "UnrealWindow") or 12):
            self.assertEqual(ff.active_fortnite_hwnd(), 70003)

        # Transient NULL GetForegroundWindow retried when HEADLESS=False
        fg_seq = [0, 0, 70004]
        with patch.object(ff, "HEADLESS", False), \
             patch.object(ff.user32, "GetForegroundWindow", side_effect=lambda: fg_seq.pop(0) if fg_seq else 0), \
             patch.object(ff.user32, "IsIconic", return_value=0), \
             patch.object(ff.user32, "GetWindowTextLengthW", return_value=8), \
             patch.object(ff.user32, "GetWindowTextW", side_effect=lambda h, b, n: setattr(b, "value", "Fortnite") or 8), \
             patch.object(ff.user32, "GetClassNameW", side_effect=lambda h, b, n: setattr(b, "value", "UnrealWindow") or 12), \
             patch.object(ff.time, "sleep"):
            self.assertEqual(ff.active_fortnite_hwnd(), 70004)

        # Windowed client-rect coordinates (1280x720 at offset 120, 80)
        def fake_crect(_h, p_rect):
            r = ctypes.cast(p_rect, ctypes.POINTER(ctypes.wintypes.RECT)).contents
            r.left, r.top, r.right, r.bottom = 0, 0, 1280, 720
            return 1

        def fake_c2s(_h, p_pt):
            pt = ctypes.cast(p_pt, ctypes.POINTER(ctypes.wintypes.POINT)).contents
            pt.x, pt.y = 120, 80
            return 1

        with patch.object(ff.user32, "GetClientRect", side_effect=fake_crect), \
             patch.object(ff.user32, "ClientToScreen", side_effect=fake_c2s):
            rect = ff.monitor_rect_for_hwnd(70003, {"left": 0, "top": 0, "width": 1920, "height": 1080})
        self.assertEqual(rect, {"left": 120, "top": 80, "width": 1280, "height": 720})

    def test_bug5_and_bug9_method1_safe_false_recovery_and_method2_postmatch_exit(self):
        # 1. Method 1 safe=False: Esc must NOT be skipped during return_to_lobby, and _recover_lobby_until stays active after return
        rl = cv2.imdecode(np.fromfile(str(ff.TEMPLATES / "return_lobby.png"), dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
        pb = cv2.imdecode(np.fromfile(str(ff.TEMPLATES / "play_button.png"), dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
        match_post = np.full((1080, 1920), 40, dtype=np.uint8)
        match_post[880:880 + rl.shape[0], 700:700 + rl.shape[1]] = rl
        lobby = np.full((1080, 1920), 40, dtype=np.uint8)
        lobby[880:880 + pb.shape[0], 1480:1480 + pb.shape[1]] = pb

        self.app.set_cfg("safe", False)
        self.engine.stop.clear()
        self.engine._recover_lobby_until = 0.0
        clicks_seq = []

        def fake_click_fn(name, label, timeout=None):
            clicks_seq.append((name, len(clicks_seq)))
            if name == "play_button" and timeout == 12.0:
                return False  # simulate slow lobby Play load > 12s
            if name == "play_button":
                self.engine.stop.set()
                return True
            return True

        m1_frames = [match_post, lobby]
        with patch.object(self.engine, "is_target_focused", return_value=True), \
             patch.object(self.engine, "frame", side_effect=lambda *a: m1_frames.pop(0) if m1_frames else lobby), \
             patch.object(self.engine, "click", side_effect=fake_click_fn), \
             patch.object(self.engine, "wait"), \
             patch.object(time, "sleep"):
            self.engine.method1()
        self.assertGreaterEqual(sum(1 for n, _ in clicks_seq if n == "play_button"), 2)

        # 2. Method 2 post-timer clicks return_lobby directly without sending Esc
        self.engine.stop.clear()
        self.app.set_cfg("min", 1)
        self.app.set_cfg("max", 1)
        keys_sent = []
        clicked = []
        m2_frames = [match_post]

        def fake_m2_click(name, label, timeout=None):
            clicked.append(name)
            if name == "return_lobby":
                self.engine.stop.set()
            return True

        with patch.object(self.engine, "is_target_focused", return_value=True), \
             patch.object(self.engine, "frame", side_effect=lambda *a: m2_frames.pop(0) if m2_frames else lobby), \
             patch.object(self.engine, "click", side_effect=fake_m2_click), \
             patch.object(ff, "send_key_hw", side_effect=lambda k, d: keys_sent.append((k, d))), \
             patch.object(ff.random, "uniform", return_value=0.0), \
             patch.object(time, "sleep"):
            self.engine.method2()
        self.assertEqual(clicked, ["play_button", "return_lobby"])
        self.assertFalse(any(k == "esc" for k, _ in keys_sent))

        # 3. Corner HUD continue_btn match outside central modal bounds is rejected
        cb = cv2.imdecode(np.fromfile(str(ff.TEMPLATES / "continue_btn.png"), dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
        corner = np.full((1080, 1920), 40, dtype=np.uint8)
        corner[20:20 + cb.shape[0], 20:20 + cb.shape[1]] = cb
        self.assertIsNone(self.engine.find_error_continue(corner))

    def test_bug11_and_bug12_method0_lazy_matcher_hotkeys_and_compact_labels(self):
        # 1. Lazy Matcher not created during Engine.__init__ or Method 0 run, and Method 0 waits >5s for first focus
        with mss.MSS() as cap:
            eng0 = ff.Engine(self.app, cap)
            self.assertIsNone(eng0._matcher)
            clk0 = [100.0]

            def adv_sleep(s):
                clk0[0] += s
                if clk0[0] >= 110.0:
                    eng0.stop.set()

            with patch.object(eng0, "is_target_focused", return_value=False), \
                 patch.object(ff.time, "monotonic", side_effect=lambda: clk0[0]), \
                 patch.object(ff.time, "sleep", side_effect=adv_sleep), \
                 patch.object(eng0, "anti_loop"):
                eng0.run(0)
            self.assertIsNone(eng0._matcher)
            self.assertFalse(eng0._focus_loss_logged, "Method 0 must wait for first focus instead of aborting before Alt+Tab")

        # 2. Scan code hotkeys, modifier suppression, rebind debounce, and compact labels
        self.assertEqual(ff.kb_hotkey_spec("kp_divide"), 0x35)
        self.assertEqual(ff.kb_hotkey_spec("kp_subtract"), 0x4A)
        self.assertEqual(ff.kb_hotkey_spec("k"), 0x25)
        self.assertEqual(ff.format_hotkey_label("page_down"), "PGDN")
        self.assertEqual(ff.format_hotkey_label("kp_multiply"), "NUM*")
        self.assertEqual(ff.format_hotkey_label("kp_divide"), "NUM/")

        with patch.object(ff.user32, "GetAsyncKeyState", side_effect=lambda vk: -32768 if vk == 0x11 else 0):
            self.assertTrue(ff._hotkey_modifiers_or_conflict_active("f6"))
        with patch.object(ff.user32, "GetAsyncKeyState", side_effect=lambda vk: -32768 if vk == 0xBF else 0):
            self.assertTrue(ff._hotkey_modifiers_or_conflict_active("kp_divide"))

        # Rebind primes _vk_prev so holding the new key does not trigger immediately
        self.app.capturing = "start"
        with patch.object(ff.user32, "GetAsyncKeyState", side_effect=lambda vk: -32768 if vk == ff.VK_BY_NAME["f6"] else 0):
            self.app.end_capture()
        self.assertTrue(self.app._vk_prev["start"])

    def test_bug13_and_bug14_scroll_sync_workarea_dpi_and_config_validation(self):
        # 1. 1D _grad_cache keys by height h
        im_a = self.app._gradient_bg(640, 200)
        im_b = self.app._gradient_bg(1280, 200)
        self.assertEqual(im_a.size, (640, 200))
        self.assertEqual(im_b.size, (1280, 200))
        self.assertIn(200, self.app._grad_cache)

        # 2. set_lang clears undo_snap BEFORE composite snapshot
        self.app.set_cfg("lang", "ru")
        self.app.reset_all()
        self.assertIsNotNone(self.app.undo_snap)
        self.app.set_lang("en")
        self.assertIsNone(self.app.undo_snap)
        sr = str(self.app.cv.cget("scrollregion")).split()
        self.assertEqual(int(float(sr[3])), int(round(self.app.total_h * self.app.S)))

        # 3. _load() validates start_key / stop_key against VK_BY_NAME, reserved keys, and equality
        ff.CONFIG.write_text(json.dumps({"start_key": "w", "stop_key": "not_a_key"}), encoding="utf-8")
        self.app._load()
        self.assertEqual(self.app.live("start_key"), ff.DEFAULTS["start_key"])
        self.assertEqual(self.app.live("stop_key"), ff.DEFAULTS["stop_key"])

        ff.CONFIG.write_text(json.dumps({"start_key": "f8", "stop_key": "f8"}), encoding="utf-8")
        self.app._load()
        self.assertEqual(self.app.live("start_key"), ff.DEFAULTS["start_key"])
        self.assertEqual(self.app.live("stop_key"), ff.DEFAULTS["stop_key"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
