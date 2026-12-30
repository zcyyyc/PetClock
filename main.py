"""Entry point for PetClock - Cute Desktop Pet Sedentary Alarm & Memo App."""

from __future__ import annotations

import json
import sys
import traceback
from pathlib import Path

from PyQt6.QtCore import QTimer
from PyQt6.QtNetwork import QLocalServer, QLocalSocket
from PyQt6.QtWidgets import QApplication

from app.control_panel import ControlPanelWindow, make_chibi_icon
from app.exercise_coach_window import ExerciseCoachWindow
from app.models import AppState, custom_config_from_settings, get_app_root, get_data_path
from app.pet_widget import PetDesktopWidget
from app.scheduler import SeatScheduler
from app.sound import set_reminder_sound_style
from app.tray_manager import TrayManager

SINGLE_INSTANCE_KEY = "PetClock_Instance_v1"


def _set_windows_app_id() -> None:
    if sys.platform == "win32":
        try:
            import ctypes

            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("PetClock.DesktopApp")
        except Exception:
            pass


def _run_self_test(report_path: str | None) -> int:
    """Headless startup check verifying assets, rigs, 3D GLB, voice, ONNX, WAV, and state I/O."""
    app = QApplication([sys.argv[0]])
    app.setApplicationName("PetClock")
    app.setApplicationDisplayName("PetClock")
    app.setOrganizationName("PetClock")

    result: dict[str, object] = {"ok": False, "checks": {}}
    checks: dict[str, object] = {}
    result["checks"] = checks

    try:
        import numpy as np

        from app.avatar_matting import MattingModelManager, predict_neural_alpha
        from app.chibi_renderer import ChibiRenderer
        from app.exercises import EXERCISES
        from app.pets import get_animal_rig
        from app.sound import synthesize_reminder_wav
        from app.studio3d.choreography import evaluate_exercise_pose
        from app.studio3d.glb_loader import SpringPoseState
        from app.studio3d.renderer_gl import Studio3DRenderer
        from app.voice_coach import list_missing_voice_keys

        # 1. Required assets under app root
        app_root = get_app_root()
        req_assets = [
            "assets/arrow_up.png",
            "assets/arrow_down.png",
            "assets/pet_icon.ico",
            "assets/models/athlete.glb",
        ]
        missing_assets = [a for a in req_assets if not (app_root / a).is_file()]
        if missing_assets:
            raise RuntimeError(f"Missing assets: {missing_assets}")
        checks["assets"] = {"ok": True, "app_root": str(app_root), "checked": req_assets}

        # 2. All 5 sprite pet rigs + both juhuali rigs
        sprite_keys = ("shiba", "capybara", "mink", "red_panda", "lop_bunny")
        loaded_sprites: list[str] = []
        for key in sprite_keys:
            rig = get_animal_rig(key)
            if rig is None:
                raise RuntimeError(f"Sprite rig failed to load: {key}")
            loaded_sprites.append(key)

        chibi = ChibiRenderer()
        loaded_juhuali: list[str] = []
        for jkey in ("juhuali_yise", "juhuali_normal"):
            bundle = chibi._load_rig(jkey)
            if bundle is None or bundle.body.isNull():
                raise RuntimeError(f"Juhuali rig failed to load: {jkey}")
            loaded_juhuali.append(jkey)
        checks["rigs"] = {"ok": True, "sprites": loaded_sprites, "juhuali": loaded_juhuali}

        # 3. 3D GLB load & render test frame
        renderer3d = Studio3DRenderer.instance()
        ex0 = EXERCISES[0]
        raw_pose = evaluate_exercise_pose(ex0, 0.0, False, True, "card")
        spring_state = SpringPoseState()
        pose_frame = spring_state.update(
            ex0.id, raw_pose, 0.0, is_live=False, frozen=True, detail_level="full"
        )
        img3d = renderer3d.render_frame(
            pose=pose_frame,
            width=128,
            height=128,
            theme="light",
            accent_hex="#10B981",
            detail_level="full",
        )
        if img3d is None or img3d.isNull():
            raise RuntimeError("Studio3DRenderer returned null QImage")
        checks["studio3d"] = {"ok": True, "size": [img3d.width(), img3d.height()]}

        # 4. Offline voice clips
        voice_keys: list[str] = [
            "prep_3",
            "prep_2",
            "prep_1",
            "prep_go",
            "ex_done",
            "eye_done",
            "sample_voice",
        ]
        for ex in EXERCISES:
            for st in ex.cycle_steps:
                if getattr(st, "voice_key", ""):
                    voice_keys.append(st.voice_key)
        missing_voices = list_missing_voice_keys(voice_keys)
        if missing_voices:
            raise RuntimeError(f"Missing voice clips: {missing_voices}")
        checks["voice_clips"] = {"ok": True, "count": len(set(voice_keys))}

        # 5. Offline silueta.onnx inference
        mgr = MattingModelManager.instance()
        if not mgr.is_model_ready("silueta"):
            raise RuntimeError(f"silueta.onnx not ready at {mgr.model_path('silueta')}")
        alpha = predict_neural_alpha(np.zeros((64, 64, 3), dtype=np.uint8), "silueta")
        if alpha.shape != (64, 64):
            raise RuntimeError(f"Unexpected silueta alpha shape: {alpha.shape}")
        checks["onnx_silueta"] = {
            "ok": True,
            "model_path": str(mgr.model_path("silueta")),
            "alpha_shape": list(alpha.shape),
            "alpha_dtype": str(alpha.dtype),
        }

        # 6. WAV synthesis
        wav = synthesize_reminder_wav("stand_alert")
        if not wav or not wav.startswith(b"RIFF"):
            raise RuntimeError("synthesize_reminder_wav returned invalid WAV data")
        checks["wav_synth"] = {"ok": True, "bytes": len(wav)}

        # 7. State load & save
        data_path = get_data_path()
        state = AppState.load()
        state.save()
        if not data_path.is_file():
            raise RuntimeError(f"State file was not created at {data_path}")
        reloaded = AppState.load()
        checks["state_io"] = {
            "ok": True,
            "data_path": str(data_path),
            "pet_style": reloaded.settings.pet_style,
        }

        result["ok"] = True
    except Exception as exc:
        result["ok"] = False
        result["error"] = f"{type(exc).__name__}: {exc}"
        result["traceback"] = traceback.format_exc()

    if report_path:
        rp = Path(report_path)
        rp.parent.mkdir(parents=True, exist_ok=True)
        rp.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    return 0 if result["ok"] else 1


def _notify_existing_instance() -> bool:
    """If another instance is already running, ask it to surface and return True."""
    socket = QLocalSocket()
    socket.connectToServer(SINGLE_INSTANCE_KEY)
    if socket.waitForConnected(250):
        socket.write(b"SHOW")
        socket.flush()
        socket.waitForBytesWritten(250)
        socket.disconnectFromServer()
        return True
    return False


def main() -> int:
    if "--self-test" in sys.argv[1:]:
        idx = sys.argv.index("--self-test")
        report_path = sys.argv[idx + 1] if idx + 1 < len(sys.argv) else None
        return _run_self_test(report_path)

    _set_windows_app_id()
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName("PetClock")
    app.setApplicationDisplayName("PetClock")
    app.setOrganizationName("PetClock")
    app.setWindowIcon(make_chibi_icon(64))

    if _notify_existing_instance():
        return 0

    # Set up single-instance local server
    QLocalServer.removeServer(SINGLE_INSTANCE_KEY)
    ipc_server = QLocalServer()
    ipc_server.listen(SINGLE_INSTANCE_KEY)

    # Load persisted state & initialize core services
    state = AppState.load()
    set_reminder_sound_style(state.settings.reminder_sound_style)
    app.setWindowIcon(
        make_chibi_icon(
            64,
            state.settings.pet_style,
            state.settings.custom_skin_path,
            custom_config_from_settings(state.settings),
        )
    )
    scheduler = SeatScheduler(state)
    pet = PetDesktopWidget(state, scheduler)
    coach = ExerciseCoachWindow(state, scheduler, pet_rect_provider=pet.geometry)
    panel = ControlPanelWindow(state, scheduler)
    tray = TrayManager(state, scheduler)

    def toggle_pet_visibility() -> None:
        if pet.isVisible():
            pet.hide_pet()
        else:
            pet.show_pet()

    def quit_app() -> None:
        state.save()
        tray.cleanup()
        coach.close()
        pet.dock.close()
        pet.bubble.close()
        pet.close()
        panel.hide()
        ipc_server.close()
        app.quit()

    def handle_ipc_connection() -> None:
        conn = ipc_server.nextPendingConnection()
        if conn is not None:
            conn.readAll()
            conn.disconnectFromServer()
        pet.show_pet()
        if scheduler.phase == "exercising":
            coach.summon_or_expand()
        panel.open_tab(0)

    ipc_server.newConnection.connect(handle_ipc_connection)

    # Wire signals
    def sync_app_icons() -> None:
        s = state.settings
        app.setWindowIcon(
            make_chibi_icon(
                64,
                s.pet_style,
                s.custom_skin_path,
                custom_config_from_settings(s),
            )
        )
        tray.refresh_icon()

    pet.open_panel_requested.connect(panel.open_tab)
    pet.open_custom_studio_requested.connect(panel.open_custom_avatar_studio)
    pet.open_coach_requested.connect(coach.summon_or_expand)
    pet.exercise_cheer_requested.connect(coach.show_cheer)
    pet.pet_settings_changed.connect(coach.apply_settings)
    pet.pet_settings_changed.connect(sync_app_icons)
    pet.quit_requested.connect(quit_app)
    coach.open_panel_requested.connect(panel.open_tab)
    panel.pet_settings_changed.connect(pet.apply_settings)
    panel.pet_settings_changed.connect(coach.apply_settings)
    panel.pet_settings_changed.connect(sync_app_icons)
    panel.open_coach_requested.connect(coach.summon_or_expand)
    panel.reset_pet_pos_requested.connect(pet.reset_position_bottom_right)
    panel.theme_changed.connect(pet.apply_theme)
    panel.theme_changed.connect(coach.apply_theme)
    panel.theme_changed.connect(tray.apply_theme)
    tray.show_pet_requested.connect(pet.show_pet)
    tray.toggle_pet_requested.connect(toggle_pet_visibility)
    tray.open_panel_requested.connect(panel.open_tab)
    tray.open_coach_requested.connect(coach.summon_or_expand)
    tray.quit_requested.connect(quit_app)

    # Show desktop pet immediately & greet user softly
    pet.show_pet()
    QTimer.singleShot(
        450,
        lambda: pet.say_casual(
            f"每 {state.settings.sit_interval_minutes} 分钟提醒起身 · 双击打开面板",
            duration_ms=4200,
        ),
    )

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
