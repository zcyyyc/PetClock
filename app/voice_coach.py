"""Offline-first Chinese voice coaching player for seated exercises.

Plays pre-generated neural Chinese MP3 clips from ``assets/voice/<key>.mp3``
using a singleton PyQt6 ``QMediaPlayer`` + ``QAudioOutput`` (keeping both
referenced at module scope so neither is garbage-collected). Falls back to
Qt ``QTextToSpeech('sapi')`` ONLY when a Chinese (zh) SAPI voice is installed;
otherwise silently no-ops so the app never speaks Chinese through an English
TTS voice.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any

from app.models import get_app_root

if TYPE_CHECKING:
    from app.exercises import SeatedExercise


VOICE_ASSETS_DIR: Path = get_app_root() / "assets" / "voice"
_MIN_VALID_BYTES = 1000

_PREP_MAP: dict[int, tuple[str, str]] = {
    3: ("prep_3", "三"),
    2: ("prep_2", "二"),
    1: ("prep_1", "一"),
}

# Module-level singletons (never GC'd during playback)
_QT_APP_ID: int = 0
_MEDIA_PLAYER: Any = None
_AUDIO_OUTPUT: Any = None
_CURRENT_SOURCE_PATH: str = ""
_LAST_ERROR: str = ""

_TTS_CHECKED: bool = False
_TTS_ENGINE: Any = None


def _clamp_vol(volume: float) -> float:
    return max(0.0, min(1.0, float(volume)))


def _resolve_clip_path(voice_key: str) -> Path | None:
    if not voice_key:
        return None
    candidate = get_app_root() / "assets" / "voice" / f"{voice_key}.mp3"
    try:
        if candidate.is_file() and candidate.stat().st_size > _MIN_VALID_BYTES:
            return candidate
    except OSError:
        return None
    return None


def _get_qt_app() -> Any:
    try:
        from PyQt6.QtCore import QCoreApplication, QThread
    except Exception:  # noqa: BLE001
        return None
    app = QCoreApplication.instance()
    if app is None:
        return None
    if QThread.currentThread() is not app.thread():
        return None
    return app


def _reset_if_app_changed(app: Any) -> None:
    global _QT_APP_ID, _MEDIA_PLAYER, _AUDIO_OUTPUT, _CURRENT_SOURCE_PATH
    global _TTS_CHECKED, _TTS_ENGINE
    app_id = id(app)
    if _QT_APP_ID != app_id:
        _MEDIA_PLAYER = None
        _AUDIO_OUTPUT = None
        _CURRENT_SOURCE_PATH = ""
        _TTS_CHECKED = False
        _TTS_ENGINE = None
        _QT_APP_ID = app_id


def _ensure_player(app: Any) -> tuple[Any, Any] | tuple[None, None]:
    global _MEDIA_PLAYER, _AUDIO_OUTPUT, _LAST_ERROR
    _reset_if_app_changed(app)

    if _MEDIA_PLAYER is not None and _AUDIO_OUTPUT is not None:
        return _MEDIA_PLAYER, _AUDIO_OUTPUT

    try:
        from PyQt6.QtMultimedia import QAudioOutput, QMediaDevices, QMediaPlayer

        if not QMediaDevices.audioOutputs():
            return None, None

        audio_out = QAudioOutput()
        player = QMediaPlayer()
        player.setAudioOutput(audio_out)

        def _on_error(err: Any, err_str: str = "") -> None:
            global _LAST_ERROR
            _LAST_ERROR = f"{err}: {err_str}" if err_str else str(err)

        try:
            player.errorOccurred.connect(_on_error)
        except Exception:  # noqa: BLE001
            pass

        _AUDIO_OUTPUT = audio_out
        _MEDIA_PLAYER = player
        return _MEDIA_PLAYER, _AUDIO_OUTPUT
    except Exception as exc:  # noqa: BLE001
        _LAST_ERROR = str(exc)
        return None, None


def _ensure_zh_sapi_tts(app: Any) -> Any:
    """Lazily initialize QTextToSpeech('sapi') ONLY if a zh locale voice exists."""
    global _TTS_CHECKED, _TTS_ENGINE
    _reset_if_app_changed(app)
    if _TTS_CHECKED:
        return _TTS_ENGINE
    _TTS_CHECKED = True
    try:
        from PyQt6.QtCore import QLocale
        from PyQt6.QtTextToSpeech import QTextToSpeech

        tts = QTextToSpeech("sapi")
        zh_voice = None
        for voice in tts.availableVoices():
            loc = voice.locale()
            if (
                loc.language() == QLocale.Language.Chinese
                or loc.name().lower().startswith("zh")
            ):
                zh_voice = voice
                break
        if zh_voice is None:
            _TTS_ENGINE = None
            return None
        tts.setVoice(zh_voice)
        tts.setRate(0.10)
        _TTS_ENGINE = tts
        return _TTS_ENGINE
    except Exception:  # noqa: BLE001
        _TTS_ENGINE = None
        return None


def _stop_tts_if_active() -> None:
    if _TTS_ENGINE is not None:
        try:
            _TTS_ENGINE.stop()
        except Exception:  # noqa: BLE001
            pass


def list_missing_voice_keys(keys: list[str] | tuple[str, ...]) -> list[str]:
    """Return any voice keys whose offline MP3 asset is missing or invalid."""
    missing: list[str] = []
    seen: set[str] = set()
    for key in keys:
        if not key or key in seen:
            continue
        seen.add(key)
        if _resolve_clip_path(key) is None:
            missing.append(key)
    return missing


def stop_voice() -> None:
    """Immediately interrupt any currently playing voice cue."""
    app = _get_qt_app()
    if app is None:
        return
    _reset_if_app_changed(app)
    if _MEDIA_PLAYER is not None:
        try:
            _MEDIA_PLAYER.stop()
        except Exception:  # noqa: BLE001
            pass
    _stop_tts_if_active()


def speak_cue(voice_key: str, fallback_text: str = "", volume: float = 0.75) -> None:
    """Play an offline Chinese voice clip by key, interrupting any active speech."""
    global _CURRENT_SOURCE_PATH

    vol = _clamp_vol(volume)
    if vol <= 0.001:
        return

    app = _get_qt_app()
    if app is None:
        return

    clip_path = _resolve_clip_path(voice_key)
    if clip_path is not None:
        player, audio_out = _ensure_player(app)
        if player is None or audio_out is None:
            return
        try:
            from PyQt6.QtCore import QUrl
            from PyQt6.QtMultimedia import QMediaPlayer

            _stop_tts_if_active()
            audio_out.setVolume(vol)
            norm_path = str(clip_path.resolve())
            same_source = (
                _CURRENT_SOURCE_PATH == norm_path
                and player.mediaStatus()
                not in (
                    QMediaPlayer.MediaStatus.NoMedia,
                    QMediaPlayer.MediaStatus.InvalidMedia,
                )
            )
            player.stop()
            if same_source:
                player.setPosition(0)
            else:
                player.setSource(QUrl.fromLocalFile(norm_path))
                _CURRENT_SOURCE_PATH = norm_path
            player.play()
            return
        except Exception:  # noqa: BLE001
            pass

    # Fallback ONLY if local clip is missing AND a Chinese SAPI voice exists
    if fallback_text:
        tts = _ensure_zh_sapi_tts(app)
        if tts is not None:
            try:
                if _MEDIA_PLAYER is not None:
                    _MEDIA_PLAYER.stop()
                tts.stop()
                tts.setVolume(vol)
                tts.say(fallback_text)
            except Exception:  # noqa: BLE001
                pass


def speak_step(
    exercise: SeatedExercise,
    step_index: int,
    is_new_rep: bool = False,
    rep_number: int = 1,
    volume: float = 0.75,
) -> None:
    """Announce an exercise step transition with smart cadence throttling."""
    steps = getattr(exercise, "cycle_steps", ())
    if not steps or step_index < 0 or step_index >= len(steps):
        return

    # Ultra-fast cycles (<= 3.0s, e.g. knee_march) teach the rhythm for reps 1-2 only
    if getattr(exercise, "cycle_duration", 99.0) <= 3.0 and rep_number > 2:
        return

    step = steps[step_index]
    voice_key = getattr(step, "voice_key", "") or ""
    fallback_text = getattr(step, "voice_text", "") or getattr(step, "label", "")
    if not voice_key and not fallback_text:
        return
    speak_cue(voice_key, fallback_text=fallback_text, volume=volume)


def speak_prep(sec: int, volume: float = 0.75) -> None:
    """Speak the 3-2-1 preparation countdown."""
    entry = _PREP_MAP.get(int(sec))
    if entry is None:
        return
    key, text = entry
    speak_cue(key, fallback_text=text, volume=volume)


def speak_exercise_complete(exercise: SeatedExercise, volume: float = 0.75) -> None:
    """Announce exercise completion (with explicit eyes-open cue for eye exercises)."""
    steps = getattr(exercise, "cycle_steps", ())
    ends_closed = bool(steps and getattr(steps[-1], "anim_phase", "") == "close")
    if getattr(exercise, "id", "") == "eye_track" or ends_closed:
        speak_cue("eye_done", fallback_text="睁开眼睛，护眼完成", volume=volume)
    else:
        speak_cue("ex_done", fallback_text="完成啦", volume=volume)


def speak_sample(volume: float = 0.75) -> None:
    """Play the voice preview clip for Settings."""
    speak_cue(
        "sample_voice",
        fallback_text="语音播报已开启，跟着节拍放松吧",
        volume=volume,
    )
