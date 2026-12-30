"""Polyphonic synthesized cute reminder chimes and semantic exercise cues.

Uses numpy-accelerated (with pure-Python fallback) synthesis into cached
unity-gain WAV files played through a pool of PyQt6 QSoundEffect instances when
a Qt event loop and audio output are available (true polyphony, never colliding
with QMediaPlayer voice coaching), with graceful fallback to Windows winsound.
"""

from __future__ import annotations

import io
import math
import struct
import tempfile
import threading
import time
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

try:
    import numpy as np
except ImportError:  # pragma: no cover
    np = None  # type: ignore[assignment]

try:
    import winsound
except ImportError:  # pragma: no cover
    winsound = None  # type: ignore[assignment]


# Musical note frequencies (Hz)
_A4, _B4 = 440.00, 493.88
_C5, _D5, _E5, _F5, _G5, _A5, _B5, _C6, _D6, _E6, _F6, _G6, _A6, _B6, _C7, _D7, _E7 = (
    523.25,
    587.33,
    659.25,
    698.46,
    783.99,
    880.00,
    987.77,
    1046.50,
    1174.66,
    1318.51,
    1396.91,
    1567.98,
    1760.00,
    1975.53,
    2093.00,
    2349.32,
    2637.02,
)

# Legacy static-pitch note tuple: (start_sec, duration_sec, freq_hz)
NoteEvent = tuple[float, float, float]

# Selectable cute reminder sound styles
SoundStyle = Literal["kawaii_bubble", "music_box", "marimba_pop"]

SOUND_STYLE_OPTIONS: tuple[tuple[SoundStyle, str, str], ...] = (
    ("kawaii_bubble", "软萌泡泡", "水滴啵啵 + 卡林巴风铃"),
    ("music_box", "八音盒", "梦幻轻柔八音盒星光音"),
    ("marimba_pop", "糖果木琴", "元气木琴 + 轻快叮咚"),
)
DEFAULT_SOUND_STYLE: SoundStyle = "kawaii_bubble"
_VALID_SOUND_STYLES: frozenset[str] = frozenset(opt[0] for opt in SOUND_STYLE_OPTIONS)

_ACTIVE_SOUND_STYLE: SoundStyle = DEFAULT_SOUND_STYLE
_LAST_POPUP_PLAY_MONO: float = 0.0
_POPUP_DEBOUNCE_SEC: float = 0.25

# Per-species petting & reaction sound packs
PetSoundStyle = Literal[
    "shiba",
    "capybara",
    "mink",
    "red_panda",
    "lop_bunny",
    "juhuali_yise",
    "juhuali_normal",
    "custom",
]
PET_SOUND_STYLES: tuple[PetSoundStyle, ...] = (
    "shiba",
    "capybara",
    "mink",
    "red_panda",
    "lop_bunny",
    "juhuali_yise",
    "juhuali_normal",
    "custom",
)
PET_PAT_VARIANTS: int = 3
_VALID_PET_SOUND_STYLES: frozenset[str] = frozenset(PET_SOUND_STYLES)
_VALID_PET_MOODS: frozenset[str] = frozenset(("pat", "bliss", "dizzy"))
_PET_PAT_VARIANT_CURSOR: dict[str, int] = {}


def normalize_sound_style(style: str | None) -> SoundStyle:
    if style in _VALID_SOUND_STYLES:
        return style  # type: ignore[return-value]
    return DEFAULT_SOUND_STYLE


def set_reminder_sound_style(style: str | None) -> SoundStyle:
    global _ACTIVE_SOUND_STYLE
    _ACTIVE_SOUND_STYLE = normalize_sound_style(style)
    return _ACTIVE_SOUND_STYLE


def get_reminder_sound_style() -> SoundStyle:
    return _ACTIVE_SOUND_STYLE


@dataclass(frozen=True)
class CuteTone:
    """Expressive tone event supporting pitch glides, vibrato, and rich cute timbres."""

    start: float
    duration: float
    freq_start: float
    freq_end: float = 0.0
    timbre: str = "kalimba"
    gain: float = 1.0
    glide_curve: float = 1.0
    vibrato_hz: float = 0.0
    vibrato_cents: float = 0.0


def _synthesize_music_box(
    notes: list[NoteEvent],
    volume: float = 0.7,
    sample_rate: int = 22050,
    timbre: str = "celesta",
) -> bytes:
    """Synthesize a musical cue sequence into in-memory 16-bit mono WAV bytes.

    Supported timbres:
    - "celesta": classic warm music-box / celesta chime
    - "lullaby": ultra-soft warm low-overtone sine pad (ideal for eyes_close)
    - "crystal": bright sparkling bell with shimmering octave/3rd harmonics (ideal for eyes_open)
    - "swell": soft rounded slow-attack breath tone (ideal for inhale/exhale)
    - "marimba": crisp woody percussive chime (ideal for left/right steps)
    - "bell": resonant harmonic bell (ideal for hold/center)
    """
    tail_pad = 0.16 if timbre in ("crystal", "lullaby", "bell") else 0.12
    total_sec = max((s + d for s, d, _ in notes), default=0.5) + tail_pad
    n_samples = int(total_sec * sample_rate)
    buf = [0.0] * n_samples

    vol = max(0.05, min(1.0, float(volume)))

    for start_s, dur_s, freq in notes:
        i0 = int(start_s * sample_rate)
        n_note = int(dur_s * sample_rate)
        dur_safe = max(dur_s, 0.05)

        if timbre == "swell":
            attack = max(1, int(min(0.065, dur_safe * 0.32) * sample_rate))
            decay_k = 2.6
            gain = 0.44
        elif timbre == "lullaby":
            attack = max(1, int(0.028 * sample_rate))
            decay_k = 3.0
            gain = 0.42
        elif timbre == "crystal":
            attack = max(1, int(0.005 * sample_rate))
            decay_k = 3.6
            gain = 0.46
        elif timbre == "marimba":
            attack = max(1, int(0.004 * sample_rate))
            decay_k = 7.2
            gain = 0.48
        elif timbre == "bell":
            attack = max(1, int(0.008 * sample_rate))
            decay_k = 3.4
            gain = 0.40
        else:  # celesta
            attack = max(1, int(0.012 * sample_rate))
            decay_k = 4.2
            gain = 0.42

        two_pi = 2.0 * math.pi
        for k in range(n_note):
            idx = i0 + k
            if idx >= n_samples:
                break
            t = k / sample_rate
            if k < attack:
                # Smooth raised-cosine ramp for click-free onset
                env = 0.5 - 0.5 * math.cos(math.pi * (k / attack))
            else:
                t_rel = (k - attack) / sample_rate
                env = math.exp(-decay_k * (t_rel / dur_safe))

            if timbre == "lullaby":
                sample = (
                    0.82 * math.sin(two_pi * freq * t)
                    + 0.14 * math.sin(two_pi * (freq * 2.0) * t) * math.exp(-8.0 * t)
                    + 0.04 * math.sin(two_pi * (freq * 0.5) * t)
                )
            elif timbre == "crystal":
                sample = (
                    0.56 * math.sin(two_pi * freq * t)
                    + 0.26 * math.sin(two_pi * (freq * 2.0) * t) * math.exp(-3.2 * t)
                    + 0.12 * math.sin(two_pi * (freq * 3.0) * t) * math.exp(-5.0 * t)
                    + 0.06 * math.sin(two_pi * (freq * 4.0) * t) * math.exp(-7.5 * t)
                )
            elif timbre == "swell":
                sample = (
                    0.80 * math.sin(two_pi * freq * t)
                    + 0.16 * math.sin(two_pi * (freq * 2.0) * t) * math.exp(-4.0 * t)
                    + 0.04 * math.sin(two_pi * (freq * 3.0) * t) * math.exp(-9.0 * t)
                )
            elif timbre == "marimba":
                sample = (
                    0.78 * math.sin(two_pi * freq * t)
                    + 0.16 * math.sin(two_pi * (freq * 4.0) * t) * math.exp(-26.0 * t)
                    + 0.06 * math.sin(two_pi * (freq * 2.0) * t) * math.exp(-14.0 * t)
                )
            elif timbre == "bell":
                sample = (
                    0.66 * math.sin(two_pi * freq * t)
                    + 0.22 * math.sin(two_pi * (freq * 2.0) * t) * math.exp(-4.5 * t)
                    + 0.12 * math.sin(two_pi * (freq * 2.756) * t) * math.exp(-8.5 * t)
                )
            else:
                sample = (
                    0.70 * math.sin(two_pi * freq * t)
                    + 0.22 * math.sin(two_pi * (freq * 2.0) * t) * math.exp(-6.0 * t)
                    + 0.08 * math.sin(two_pi * (freq * 3.0) * t) * math.exp(-10.0 * t)
                )

            buf[idx] += sample * env * gain * vol

    pcm = bytearray()
    for val in buf:
        clamped = max(-0.95, min(0.95, val))
        pcm.extend(struct.pack("<h", int(clamped * 32767)))

    out = io.BytesIO()
    with wave.open(out, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(bytes(pcm))
    return out.getvalue()


def _synthesize_cute_tones(
    tones: list[CuteTone],
    volume: float = 1.0,
    sample_rate: int = 44100,
) -> bytes:
    """Synthesize expressive cute multi-timbre tones at 44.1 kHz into 16-bit mono WAV bytes.

    Uses exact phase integration (cumsum of instantaneous angular frequency) so
    bubble pops and vocal chirps glide smoothly with zero aliasing or clicks.
    """
    vol = max(0.05, min(1.0, float(volume)))
    total_sec = max((t.start + t.duration for t in tones), default=0.35) + 0.08
    n_samples = max(64, int(round(total_sec * sample_rate)))

    if np is not None:
        buf = np.zeros(n_samples, dtype=np.float64)
        two_pi = 2.0 * math.pi

        for tone in tones:
            i0 = max(0, int(round(tone.start * sample_rate)))
            n_note = max(16, int(round(tone.duration * sample_rate)))
            if i0 >= n_samples:
                continue
            n_eff = min(n_note, n_samples - i0)
            dur_safe = max(tone.duration, 0.03)

            k = np.arange(n_eff, dtype=np.float64)
            t = k / float(sample_rate)
            u = k / float(max(1, n_note - 1))

            f0 = max(40.0, float(tone.freq_start))
            f1 = float(tone.freq_end) if tone.freq_end > 0.0 else f0
            if abs(f1 - f0) > 1e-3:
                curve = max(0.15, float(tone.glide_curve))
                f_inst = f0 * np.power(f1 / f0, np.power(u, curve))
            else:
                f_inst = np.full(n_eff, f0, dtype=np.float64)

            if tone.vibrato_hz > 0.0 and tone.vibrato_cents != 0.0:
                vib_oct = (tone.vibrato_cents / 1200.0) * np.sin(
                    two_pi * tone.vibrato_hz * t
                )
                f_inst = f_inst * np.power(2.0, vib_oct)

            # Exact phase integration for distortion-free pitch sweeps
            phase = np.cumsum(two_pi * f_inst / float(sample_rate))

            tb = tone.timbre
            if tb == "bubble":
                attack = max(1, int(round(0.004 * sample_rate)))
                decay_k = 5.4
                base_gain = 0.50
                sig = (
                    0.88 * np.sin(phase)
                    + 0.10 * np.sin(2.0 * phase) * np.exp(-14.0 * t)
                    + 0.02 * np.sin(3.0 * phase) * np.exp(-22.0 * t)
                )
            elif tb == "kalimba":
                attack = max(1, int(round(0.0035 * sample_rate)))
                decay_k = 4.2
                base_gain = 0.45
                sig = (
                    0.72 * np.sin(phase)
                    + 0.18 * np.sin(2.0 * phase) * np.exp(-5.5 * t)
                    + 0.07 * np.sin(3.0 * phase) * np.exp(-16.0 * t)
                    + 0.03 * np.sin(5.4 * phase) * np.exp(-48.0 * t)
                )
            elif tb == "sparkle":
                attack = max(1, int(round(0.0045 * sample_rate)))
                decay_k = 3.3
                base_gain = 0.43
                sig = (
                    0.56 * np.sin(phase)
                    + 0.24 * np.sin(2.0 * phase) * np.exp(-3.5 * t)
                    + 0.13 * np.sin(3.0 * phase) * np.exp(-5.5 * t)
                    + 0.07 * np.sin(4.0 * phase) * np.exp(-8.5 * t)
                )
            elif tb == "marimba_cute":
                attack = max(1, int(round(0.003 * sample_rate)))
                decay_k = 6.0
                base_gain = 0.49
                sig = (
                    0.80 * np.sin(phase)
                    + 0.14 * np.sin(3.98 * phase) * np.exp(-24.0 * t)
                    + 0.06 * np.sin(2.0 * phase) * np.exp(-12.0 * t)
                )
            elif tb == "chirp":
                attack = max(1, int(round(min(0.012, dur_safe * 0.25) * sample_rate)))
                decay_k = 0.0  # Bell-shaped smooth envelope computed below
                base_gain = 0.46
                sig = (
                    0.84 * np.sin(phase)
                    + 0.13 * np.sin(2.0 * phase)
                    + 0.03 * np.sin(3.0 * phase)
                )
            elif tb == "musicbox":
                attack = max(1, int(round(0.004 * sample_rate)))
                decay_k = 3.6
                base_gain = 0.43
                sig = (
                    0.64 * np.sin(phase)
                    + 0.24 * np.sin(2.0 * phase) * np.exp(-4.5 * t)
                    + 0.09 * np.sin(3.0 * phase) * np.exp(-8.0 * t)
                    + 0.03 * np.sin(5.0 * phase) * np.exp(-20.0 * t)
                )
            else:  # lullaby
                attack = max(1, int(round(0.024 * sample_rate)))
                decay_k = 3.0
                base_gain = 0.42
                sig = (
                    0.82 * np.sin(phase)
                    + 0.14 * np.sin(2.0 * phase) * np.exp(-8.0 * t)
                    + 0.04 * np.sin(0.5 * phase)
                )

            env = np.ones(n_eff, dtype=np.float64)
            att_eff = min(attack, n_eff)
            if att_eff > 0:
                env[:att_eff] = 0.5 - 0.5 * np.cos(
                    math.pi * (np.arange(att_eff, dtype=np.float64) / float(attack))
                )

            if tb == "chirp":
                rel_len = max(1, int(round(n_eff * 0.35)))
                rel_start = max(att_eff, n_eff - rel_len)
                if rel_start < n_eff:
                    n_rel = n_eff - rel_start
                    env[rel_start:] *= 0.5 + 0.5 * np.cos(
                        math.pi * (np.arange(n_rel, dtype=np.float64) / float(max(1, n_rel - 1)))
                    )
                if att_eff < n_eff:
                    t_rel = (k[att_eff:] - float(attack)) / float(sample_rate)
                    env[att_eff:] *= np.exp(-1.2 * (t_rel / dur_safe))
            else:
                if att_eff < n_eff:
                    t_rel = (k[att_eff:] - float(attack)) / float(sample_rate)
                    env[att_eff:] = np.exp(-decay_k * (t_rel / dur_safe))
                # Micro cosine tail on each note to prevent note-end step
                micro = min(int(round(0.008 * sample_rate)), max(1, n_eff - att_eff))
                if micro > 1:
                    env[-micro:] *= 0.5 + 0.5 * np.cos(
                        math.pi * (np.arange(micro, dtype=np.float64) / float(micro - 1))
                    )

            buf[i0 : i0 + n_eff] += sig * env * (base_gain * float(tone.gain) * vol)

        # Smooth 10 ms master fade-out at buffer end
        tail_n = min(n_samples, max(2, int(round(0.010 * sample_rate))))
        buf[-tail_n:] *= 0.5 + 0.5 * np.cos(
            math.pi * (np.arange(tail_n, dtype=np.float64) / float(tail_n - 1))
        )
        # Warm soft limiting (linear for quiet tones, zero hard digital clipping)
        buf = 0.90 * np.tanh(buf / 0.90)
        pcm_bytes = np.clip(np.round(buf * 32767.0), -32767, 32767).astype("<i2").tobytes()
    else:  # pragma: no cover - pure-Python fallback if numpy unavailable
        buf_py = [0.0] * n_samples
        two_pi = 2.0 * math.pi
        for tone in tones:
            i0 = max(0, int(round(tone.start * sample_rate)))
            n_note = max(16, int(round(tone.duration * sample_rate)))
            dur_safe = max(tone.duration, 0.03)
            f0 = max(40.0, float(tone.freq_start))
            f1 = float(tone.freq_end) if tone.freq_end > 0.0 else f0
            curve = max(0.15, float(tone.glide_curve))
            phase = 0.0
            attack = max(1, int(round(0.004 * sample_rate)))
            for k in range(n_note):
                idx = i0 + k
                if idx >= n_samples:
                    break
                t = k / float(sample_rate)
                u = k / float(max(1, n_note - 1))
                f_inst = f0 * ((f1 / f0) ** (u**curve)) if abs(f1 - f0) > 1e-3 else f0
                phase += two_pi * f_inst / float(sample_rate)
                env = (
                    0.5 - 0.5 * math.cos(math.pi * (k / attack))
                    if k < attack
                    else math.exp(-4.2 * ((k - attack) / float(sample_rate) / dur_safe))
                )
                sig = 0.78 * math.sin(phase) + 0.16 * math.sin(2.0 * phase) * math.exp(-6.0 * t)
                buf_py[idx] += sig * env * 0.45 * tone.gain * vol

        tail_n = min(n_samples, max(2, int(round(0.010 * sample_rate))))
        for j in range(tail_n):
            buf_py[n_samples - tail_n + j] *= 0.5 + 0.5 * math.cos(math.pi * j / (tail_n - 1))
        pcm = bytearray()
        for val in buf_py:
            limited = 0.90 * math.tanh(val / 0.90)
            pcm.extend(struct.pack("<h", int(round(limited * 32767.0))))
        pcm_bytes = bytes(pcm)

    out = io.BytesIO()
    with wave.open(out, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm_bytes)
    return out.getvalue()


# ---------------------------------------------------------------------------
# Rich Per-Species Pet Voice & Foley Synthesis (44.1 kHz, click-free)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class PetTone:
    """Expressive voice/foley event for species-specific pet petting sounds.

    Supports multi-point pitch contours, formant-shaped animal vocalizations,
    metallic brass/crystal overtones, woody marimba/kalimba plucks, water
    droplet bubbles, filtered breath/fluff noise puffs, vibrato, and tremolo.
    """

    start: float
    duration: float
    freq_start: float
    freq_end: float = 0.0
    timbre: str = "puppy_yip"
    gain: float = 1.0
    glide_curve: float = 1.0
    pitch_points: tuple[tuple[float, float], ...] = ()
    vibrato_hz: float = 0.0
    vibrato_cents: float = 0.0
    tremolo_hz: float = 0.0
    tremolo_depth: float = 0.0
    formant_hz: float = 0.0
    formant_bw: float = 0.0
    formant2_hz: float = 0.0
    formant2_bw: float = 0.0
    breath_mix: float = 0.0
    noise_low_hz: float = 600.0
    noise_high_hz: float = 2400.0
    attack_sec: float = 0.0
    release_frac: float = 0.0
    decay_k: float = 0.0
    seed_offset: int = 0


def _bandpass_noise_np(
    n_samples: int,
    sample_rate: int,
    low_hz: float,
    high_hz: float,
    seed: int,
) -> Any:
    """Generate smooth zero-phase FFT-bandpass filtered noise normalized to unit peak."""
    rng = np.random.default_rng(seed)
    white = rng.standard_normal(n_samples)
    spec = np.fft.rfft(white)
    freqs = np.fft.rfftfreq(n_samples, d=1.0 / float(sample_rate))

    lo = max(30.0, min(float(low_hz), sample_rate * 0.44))
    hi = max(lo + 40.0, min(float(high_hz), sample_rate * 0.46))

    # Smooth cosine-skirt bandpass mask (no ringing, no DC rumble, no harsh fizz)
    mask = np.zeros_like(freqs)
    lo_edge = max(15.0, lo * 0.65)
    hi_edge = min(sample_rate * 0.49, hi * 1.35)
    in_band = (freqs >= lo) & (freqs <= hi)
    mask[in_band] = 1.0
    lo_ramp = (freqs >= lo_edge) & (freqs < lo)
    if np.any(lo_ramp):
        mask[lo_ramp] = 0.5 - 0.5 * np.cos(math.pi * (freqs[lo_ramp] - lo_edge) / max(1.0, lo - lo_edge))
    hi_ramp = (freqs > hi) & (freqs <= hi_edge)
    if np.any(hi_ramp):
        mask[hi_ramp] = 0.5 + 0.5 * np.cos(math.pi * (freqs[hi_ramp] - hi) / max(1.0, hi_edge - hi))

    filtered = np.fft.irfft(spec * mask, n=n_samples)
    rms = float(np.sqrt(np.mean(filtered * filtered))) if n_samples > 0 else 0.0
    if rms > 1e-8:
        # Target pleasant RMS (~0.32) with soft cap
        filtered = filtered * (0.32 / rms)
        filtered = np.tanh(filtered)
    return filtered


def _formant_harmonic_sig_np(
    phase: Any,
    f_inst: Any,
    max_harm: int,
    f1_hz: float,
    f1_bw: float,
    f2_hz: float,
    f2_bw: float,
    tilt: float = 0.75,
    base_floor: float = 0.14,
) -> Any:
    """Synthesize a warm harmonic vocal source shaped by resonant formant peaks."""
    sig = np.zeros_like(phase)
    norm_acc = np.full_like(phase, 1e-6)
    f1_s = max(80.0, f1_hz)
    bw1 = max(60.0, f1_bw)
    use_f2 = f2_hz > 80.0 and f2_bw > 40.0
    for h in range(1, max_harm + 1):
        hf = f_inst * float(h)
        # Keep strictly below Nyquist
        nyq_mask = (hf < 19500.0).astype(np.float64)
        w = 0.55 * np.exp(-0.5 * np.square((hf - f1_s) / bw1))
        if use_f2:
            w = w + 0.35 * np.exp(-0.5 * np.square((hf - f2_hz) / f2_bw))
        # Natural warm fundamental support so cute small voices never sound thin
        if h == 1:
            w = w + 0.62
        elif h == 2:
            w = w + 0.18
        amp = (base_floor + w) / (float(h) ** tilt) * nyq_mask
        sig += amp * np.sin(float(h) * phase)
        norm_acc += amp
    return sig / np.maximum(0.85, norm_acc * 0.62)


def _synthesize_pet_tones(
    tones: list[PetTone],
    volume: float = 1.0,
    sample_rate: int = 44100,
    base_seed: int = 1337,
) -> bytes:
    """Synthesize expressive species-specific pet petting WAV bytes (44.1 kHz, 16-bit mono)."""
    vol = max(0.05, min(1.0, float(volume)))
    total_sec = max((t.start + t.duration for t in tones), default=0.35) + 0.06
    n_samples = max(128, int(round(total_sec * sample_rate)))

    if np is not None:
        buf = np.zeros(n_samples, dtype=np.float64)
        two_pi = 2.0 * math.pi

        for idx_tone, tone in enumerate(tones):
            i0 = max(0, int(round(tone.start * sample_rate)))
            n_note = max(32, int(round(tone.duration * sample_rate)))
            if i0 >= n_samples:
                continue
            n_eff = min(n_note, n_samples - i0)
            dur_safe = max(tone.duration, 0.025)

            k = np.arange(n_eff, dtype=np.float64)
            t = k / float(sample_rate)
            u = k / float(max(1, n_note - 1))

            # Instantaneous pitch trajectory
            if tone.pitch_points and len(tone.pitch_points) >= 2:
                pts_u = np.array([float(p[0]) for p in tone.pitch_points], dtype=np.float64)
                pts_logf = np.log(np.maximum(35.0, np.array([float(p[1]) for p in tone.pitch_points], dtype=np.float64)))
                f_inst = np.exp(np.interp(u, pts_u, pts_logf))
            else:
                f0 = max(35.0, float(tone.freq_start))
                f1 = float(tone.freq_end) if tone.freq_end > 0.0 else f0
                if abs(f1 - f0) > 1e-3:
                    curve = max(0.15, float(tone.glide_curve))
                    f_inst = f0 * np.power(f1 / f0, np.power(u, curve))
                else:
                    f_inst = np.full(n_eff, f0, dtype=np.float64)

            if tone.vibrato_hz > 0.0 and tone.vibrato_cents != 0.0:
                vib_env = np.sin(math.pi * np.clip(u, 0.0, 1.0)) ** 0.45
                vib_oct = (tone.vibrato_cents / 1200.0) * vib_env * np.sin(
                    two_pi * tone.vibrato_hz * t
                )
                f_inst = f_inst * np.power(2.0, vib_oct)

            phase = np.cumsum(two_pi * f_inst / float(sample_rate))
            seed = base_seed + idx_tone * 97 + int(tone.seed_offset) * 17
            tb = tone.timbre

            # Defaults (overridden per timbre)
            att_sec = tone.attack_sec if tone.attack_sec > 0.0 else 0.008
            rel_frac = tone.release_frac
            decay_k = tone.decay_k
            base_gain = 0.46
            bell_env = False

            if tb == "puppy_yip":
                # Warm formant-shaped baby puppy vocal chirp + soft breathy attack
                f1 = tone.formant_hz if tone.formant_hz > 0.0 else 1280.0
                bw1 = tone.formant_bw if tone.formant_bw > 0.0 else 360.0
                f2 = tone.formant2_hz if tone.formant2_hz > 0.0 else 2450.0
                bw2 = tone.formant2_bw if tone.formant2_bw > 0.0 else 540.0
                vocal = _formant_harmonic_sig_np(
                    phase, f_inst, max_harm=8, f1_hz=f1, f1_bw=bw1, f2_hz=f2, f2_bw=bw2, tilt=0.82
                )
                bmix = tone.breath_mix if tone.breath_mix > 0.0 else 0.22
                puff = _bandpass_noise_np(n_eff, sample_rate, 1100.0, 3200.0, seed)
                breath_env = np.exp(-t / max(0.018, dur_safe * 0.30))
                sig = (1.0 - bmix * 0.35) * vocal + bmix * puff * breath_env
                if tone.attack_sec <= 0.0:
                    att_sec = min(0.016, dur_safe * 0.18)
                bell_env = True
                if rel_frac <= 0.0:
                    rel_frac = 0.42
                if decay_k <= 0.0:
                    decay_k = 1.6
                base_gain = 0.56

            elif tb == "brass_bell":
                # Delicate shimmering golden puppy collar bell jingle
                sig = (
                    0.46 * np.sin(phase)
                    + 0.24 * np.sin(2.01 * phase) * np.exp(-3.8 * t)
                    + 0.16 * np.sin(2.756 * phase) * np.exp(-6.2 * t)
                    + 0.10 * np.sin(3.92 * phase) * np.exp(-10.5 * t)
                    + 0.05 * np.sin(5.404 * phase) * np.exp(-16.0 * t)
                )
                if tone.attack_sec <= 0.0:
                    att_sec = 0.0025
                if decay_k <= 0.0:
                    decay_k = 4.6
                base_gain = 0.30

            elif tb == "wooden_fish":
                # Ultra-chill warm zen wooden-fish / resonant low marimba boop
                knock = _bandpass_noise_np(n_eff, sample_rate, 550.0, 1450.0, seed)
                knock_env = np.exp(-t / 0.010)
                sig = (
                    0.78 * np.sin(phase)
                    + 0.18 * np.sin(2.58 * phase) * np.exp(-26.0 * t)
                    + 0.07 * np.sin(3.95 * phase) * np.exp(-42.0 * t)
                    + 0.09 * np.sin(2.0 * phase) * np.exp(-15.0 * t)
                    + 0.22 * knock * knock_env
                )
                if tone.attack_sec <= 0.0:
                    att_sec = 0.003
                if decay_k <= 0.0:
                    decay_k = 5.4
                base_gain = 0.62

            elif tb == "water_drop":
                # Glossy cozy onsen water-droplet / soak bubble pop
                sig = (
                    0.86 * np.sin(phase)
                    + 0.12 * np.sin(2.0 * phase) * np.exp(-16.0 * t)
                    + 0.03 * np.sin(3.0 * phase) * np.exp(-26.0 * t)
                )
                if tone.attack_sec <= 0.0:
                    att_sec = 0.004
                if decay_k <= 0.0:
                    decay_k = 4.8
                base_gain = 0.48

            elif tb == "singing_bowl":
                # Serene Tibetan singing bowl with gentle detuned beating shimmer
                beat = 1.85
                p2 = phase + two_pi * beat * t
                p_sub = 2.71 * phase + two_pi * 2.6 * t
                sig = (
                    0.50 * np.sin(phase)
                    + 0.28 * np.sin(p2)
                    + 0.14 * np.sin(p_sub) * np.exp(-2.8 * t)
                    + 0.07 * np.sin(4.92 * phase) * np.exp(-5.0 * t)
                )
                if tone.attack_sec <= 0.0:
                    att_sec = min(0.055, dur_safe * 0.18)
                bell_env = True
                if rel_frac <= 0.0:
                    rel_frac = 0.52
                if decay_k <= 0.0:
                    decay_k = 2.2
                base_gain = 0.52

            elif tb == "ferret_dook":
                # Playful nasal bubbly ferret "dook-dook" giggling chirp
                f1 = tone.formant_hz if tone.formant_hz > 0.0 else 860.0
                bw1 = tone.formant_bw if tone.formant_bw > 0.0 else 280.0
                f2 = tone.formant2_hz if tone.formant2_hz > 0.0 else 1680.0
                bw2 = tone.formant2_bw if tone.formant2_bw > 0.0 else 420.0
                vocal = _formant_harmonic_sig_np(
                    phase, f_inst, max_harm=7, f1_hz=f1, f1_bw=bw1, f2_hz=f2, f2_bw=bw2, tilt=0.70
                )
                puff = _bandpass_noise_np(n_eff, sample_rate, 750.0, 2100.0, seed)
                bmix = tone.breath_mix if tone.breath_mix > 0.0 else 0.14
                sig = vocal + bmix * puff * np.exp(-t / 0.016)
                if tone.attack_sec <= 0.0:
                    att_sec = min(0.008, dur_safe * 0.18)
                bell_env = True
                if rel_frac <= 0.0:
                    rel_frac = 0.48
                if decay_k <= 0.0:
                    decay_k = 1.4
                base_gain = 0.58

            elif tb == "tiny_squeak":
                # Cute dainty whistling squeak with soft airy cushion
                sig = (
                    0.82 * np.sin(phase)
                    + 0.14 * np.sin(2.0 * phase)
                    + 0.04 * np.sin(3.0 * phase)
                )
                puff = _bandpass_noise_np(n_eff, sample_rate, 1600.0, 3800.0, seed)
                bmix = tone.breath_mix if tone.breath_mix > 0.0 else 0.10
                sig = sig + bmix * puff * np.exp(-t / 0.025)
                if tone.attack_sec <= 0.0:
                    att_sec = min(0.012, dur_safe * 0.22)
                bell_env = True
                if rel_frac <= 0.0:
                    rel_frac = 0.45
                if decay_k <= 0.0:
                    decay_k = 1.3
                base_gain = 0.42

            elif tb == "noise_puff":
                # Filtered warm breath puff / autumn-leaf fluff rustle / soft pat
                sig = _bandpass_noise_np(
                    n_eff, sample_rate, tone.noise_low_hz, tone.noise_high_hz, seed
                )
                if tone.attack_sec <= 0.0:
                    att_sec = min(0.020, dur_safe * 0.26)
                bell_env = True
                if rel_frac <= 0.0:
                    rel_frac = 0.58
                if decay_k <= 0.0:
                    decay_k = 1.4
                base_gain = 0.48

            elif tb == "panda_huff":
                # Adorable fluffy red-panda breathy "huff-squeak"
                f1 = tone.formant_hz if tone.formant_hz > 0.0 else 1500.0
                bw1 = tone.formant_bw if tone.formant_bw > 0.0 else 430.0
                vocal = _formant_harmonic_sig_np(
                    phase, f_inst, max_harm=6, f1_hz=f1, f1_bw=bw1, f2_hz=0.0, f2_bw=0.0, tilt=0.92
                )
                puff = _bandpass_noise_np(
                    n_eff, sample_rate, tone.noise_low_hz, tone.noise_high_hz, seed
                )
                bmix = tone.breath_mix if tone.breath_mix > 0.0 else 0.40
                sig = (1.0 - bmix * 0.35) * vocal + bmix * puff
                if tone.attack_sec <= 0.0:
                    att_sec = min(0.024, dur_safe * 0.25)
                bell_env = True
                if rel_frac <= 0.0:
                    rel_frac = 0.46
                if decay_k <= 0.0:
                    decay_k = 1.5
                base_gain = 0.54

            elif tb == "bunny_peep":
                # Ultra-soft dainty velvet nose-boop / gentle muted "peep-honk"
                f1 = tone.formant_hz if tone.formant_hz > 0.0 else 720.0
                bw1 = tone.formant_bw if tone.formant_bw > 0.0 else 260.0
                vocal = _formant_harmonic_sig_np(
                    phase, f_inst, max_harm=5, f1_hz=f1, f1_bw=bw1, f2_hz=0.0, f2_bw=0.0, tilt=1.35, base_floor=0.10
                )
                puff = _bandpass_noise_np(n_eff, sample_rate, 480.0, 1450.0, seed)
                bmix = tone.breath_mix if tone.breath_mix > 0.0 else 0.18
                sig = vocal + bmix * puff * np.exp(-t / 0.032)
                if tone.attack_sec <= 0.0:
                    att_sec = min(0.022, dur_safe * 0.28)
                bell_env = True
                if rel_frac <= 0.0:
                    rel_frac = 0.52
                if decay_k <= 0.0:
                    decay_k = 1.2
                base_gain = 0.56

            elif tb == "bunny_thump":
                # Soft padded comical bunny thump
                thud_noise = _bandpass_noise_np(n_eff, sample_rate, 110.0, 420.0, seed)
                sig = 0.85 * np.sin(phase) + 0.30 * thud_noise * np.exp(-t / 0.022)
                if tone.attack_sec <= 0.0:
                    att_sec = 0.004
                if decay_k <= 0.0:
                    decay_k = 6.2
                base_gain = 0.62

            elif tb == "crystal_dew":
                # Crisp icy pear-dew sparkle chime (high luminous glassy partials)
                sig = (
                    0.50 * np.sin(phase)
                    + 0.24 * np.sin(2.0 * phase) * np.exp(-3.2 * t)
                    + 0.15 * np.sin(3.01 * phase) * np.exp(-5.4 * t)
                    + 0.08 * np.sin(4.18 * phase) * np.exp(-8.8 * t)
                    + 0.05 * np.sin(5.43 * phase) * np.exp(-13.5 * t)
                )
                if tone.attack_sec <= 0.0:
                    att_sec = 0.003
                if decay_k <= 0.0:
                    decay_k = 3.5
                base_gain = 0.38

            elif tb == "celesta_shimmer":
                # Airy ice-crystal celesta with gentle detuned twinkle beat
                p_det = phase + two_pi * 2.8 * t
                sig = (
                    0.46 * np.sin(phase)
                    + 0.24 * np.sin(p_det)
                    + 0.17 * np.sin(2.0 * phase) * np.exp(-3.6 * t)
                    + 0.09 * np.sin(3.0 * phase) * np.exp(-6.2 * t)
                    + 0.04 * np.sin(4.24 * phase) * np.exp(-11.0 * t)
                )
                if tone.attack_sec <= 0.0:
                    att_sec = 0.005
                if decay_k <= 0.0:
                    decay_k = 3.1
                base_gain = 0.36

            elif tb == "petal_flutter":
                # Silky airy high petal flutter sparkle noise
                n_sig = _bandpass_noise_np(
                    n_eff, sample_rate, tone.noise_low_hz, tone.noise_high_hz, seed
                )
                flutter = 0.65 + 0.35 * np.sin(two_pi * 16.0 * t)
                sig = n_sig * flutter
                if tone.attack_sec <= 0.0:
                    att_sec = min(0.032, dur_safe * 0.28)
                bell_env = True
                if rel_frac <= 0.0:
                    rel_frac = 0.62
                if decay_k <= 0.0:
                    decay_k = 1.1
                base_gain = 0.16

            elif tb == "kalimba_warm":
                # Warm sunny golden kalimba thumb-piano pluck
                sig = (
                    0.70 * np.sin(phase)
                    + 0.20 * np.sin(2.0 * phase) * np.exp(-5.0 * t)
                    + 0.07 * np.sin(3.0 * phase) * np.exp(-13.5 * t)
                    + 0.05 * np.sin(5.2 * phase) * np.exp(-46.0 * t)
                )
                if tone.attack_sec <= 0.0:
                    att_sec = 0.003
                if decay_k <= 0.0:
                    decay_k = 3.9
                base_gain = 0.50

            elif tb == "blossom_bell":
                # Sweet honeyed blossom-bell chirp
                sig = (
                    0.62 * np.sin(phase)
                    + 0.24 * np.sin(2.0 * phase) * np.exp(-4.0 * t)
                    + 0.11 * np.sin(3.0 * phase) * np.exp(-7.5 * t)
                    + 0.04 * np.sin(4.02 * phase) * np.exp(-14.0 * t)
                )
                if tone.attack_sec <= 0.0:
                    att_sec = 0.005
                if decay_k <= 0.0:
                    decay_k = 3.6
                base_gain = 0.42

            else:  # "purr_hum"
                # Warm cozy low purr / calm contented hum
                sig = (
                    0.72 * np.sin(phase)
                    + 0.20 * np.sin(2.0 * phase)
                    + 0.08 * np.sin(3.0 * phase) * np.exp(-4.0 * t)
                )
                if tone.attack_sec <= 0.0:
                    att_sec = min(0.055, dur_safe * 0.24)
                bell_env = True
                if rel_frac <= 0.0:
                    rel_frac = 0.48
                if decay_k <= 0.0:
                    decay_k = 1.0
                base_gain = 0.46

            # Envelope shaping (smooth raised-cosine onset & release -> zero clicks)
            attack = max(1, int(round(att_sec * sample_rate)))
            att_eff = min(attack, n_eff)
            env = np.ones(n_eff, dtype=np.float64)
            if att_eff > 0:
                env[:att_eff] = 0.5 - 0.5 * np.cos(
                    math.pi * (np.arange(att_eff, dtype=np.float64) / float(max(1, att_eff)))
                )

            if bell_env:
                rf = max(0.18, min(0.75, rel_frac if rel_frac > 0.0 else 0.45))
                rel_len = max(2, int(round(n_eff * rf)))
                rel_start = max(att_eff, n_eff - rel_len)
                if rel_start < n_eff:
                    n_rel = n_eff - rel_start
                    env[rel_start:] *= 0.5 + 0.5 * np.cos(
                        math.pi * (np.arange(n_rel, dtype=np.float64) / float(max(1, n_rel - 1)))
                    )
                if att_eff < n_eff and decay_k > 0.0:
                    t_rel = (k[att_eff:] - float(att_eff)) / float(sample_rate)
                    env[att_eff:] *= np.exp(-decay_k * (t_rel / dur_safe))
            else:
                if att_eff < n_eff:
                    t_rel = (k[att_eff:] - float(att_eff)) / float(sample_rate)
                    env[att_eff:] = np.exp(-max(0.5, decay_k) * (t_rel / dur_safe))
                micro = min(int(round(0.010 * sample_rate)), max(2, n_eff - att_eff))
                if micro > 1:
                    env[-micro:] *= 0.5 + 0.5 * np.cos(
                        math.pi * (np.arange(micro, dtype=np.float64) / float(micro - 1))
                    )

            if tone.tremolo_hz > 0.0 and tone.tremolo_depth > 0.0:
                td = max(0.0, min(0.85, float(tone.tremolo_depth)))
                trem = (1.0 - td * 0.5) + (td * 0.5) * np.sin(two_pi * tone.tremolo_hz * t)
                env = env * trem

            buf[i0 : i0 + n_eff] += sig * env * (base_gain * float(tone.gain))

        # Remove tiny DC offset (guarantees clean symmetric headroom & click-free end)
        buf -= float(np.mean(buf))
        # Smooth 8 ms master fade-in and 12 ms master fade-out
        fade_in_n = min(n_samples // 4, max(2, int(round(0.004 * sample_rate))))
        buf[:fade_in_n] *= 0.5 - 0.5 * np.cos(
            math.pi * (np.arange(fade_in_n, dtype=np.float64) / float(max(1, fade_in_n - 1)))
        )
        fade_out_n = min(n_samples // 2, max(2, int(round(0.012 * sample_rate))))
        buf[-fade_out_n:] *= 0.5 + 0.5 * np.cos(
            math.pi * (np.arange(fade_out_n, dtype=np.float64) / float(max(1, fade_out_n - 1)))
        )

        # Gentle RMS-aware loudness balancing so every pet feels cozy and never harsh or jarring
        peak = float(np.max(np.abs(buf)))
        rms = float(np.sqrt(np.mean(buf * buf))) if n_samples > 0 else 0.0
        if peak > 1e-6 and rms > 1e-6:
            target_rms = 0.135
            scale = target_rms / rms
            # Cap peak strictly below soft-limit knee so transients never crush
            if peak * scale > 0.78:
                scale = 0.78 / peak
            buf = buf * scale

        buf = buf * vol
        # Warm soft limiting (zero hard digital clipping)
        buf = 0.90 * np.tanh(buf / 0.90)
        # Ensure exact zero at very first/last sample
        buf[0] = 0.0
        buf[-1] = 0.0
        pcm_bytes = np.clip(np.round(buf * 32767.0), -32767, 32767).astype("<i2").tobytes()
    else:  # pragma: no cover - pure-Python fallback if numpy unavailable
        buf_py = [0.0] * n_samples
        two_pi = 2.0 * math.pi
        for tone in tones:
            i0 = max(0, int(round(tone.start * sample_rate)))
            n_note = max(32, int(round(tone.duration * sample_rate)))
            dur_safe = max(tone.duration, 0.025)
            f0 = max(35.0, float(tone.freq_start))
            f1 = float(tone.freq_end) if tone.freq_end > 0.0 else f0
            phase = 0.0
            attack = max(1, int(round(0.008 * sample_rate)))
            for k in range(n_note):
                idx = i0 + k
                if idx >= n_samples:
                    break
                u = k / float(max(1, n_note - 1))
                f_inst = f0 * ((f1 / f0) ** (u ** max(0.15, tone.glide_curve))) if abs(f1 - f0) > 1e-3 else f0
                phase += two_pi * f_inst / float(sample_rate)
                env = (
                    0.5 - 0.5 * math.cos(math.pi * (k / max(1, attack)))
                    if k < attack
                    else math.exp(-3.8 * ((k - attack) / float(sample_rate) / dur_safe))
                )
                buf_py[idx] += (0.80 * math.sin(phase) + 0.16 * math.sin(2.0 * phase)) * env * 0.45 * tone.gain
        fade_out_n = min(n_samples // 2, max(2, int(round(0.012 * sample_rate))))
        for j in range(fade_out_n):
            buf_py[n_samples - fade_out_n + j] *= 0.5 + 0.5 * math.cos(math.pi * j / max(1, fade_out_n - 1))
        peak = max((abs(v) for v in buf_py), default=0.0)
        scale = (0.80 / peak) if peak > 1e-6 else 1.0
        pcm = bytearray()
        for idx_s, val in enumerate(buf_py):
            if idx_s == 0 or idx_s == n_samples - 1:
                v_out = 0.0
            else:
                v_out = 0.90 * math.tanh((val * scale * vol) / 0.90)
            pcm.extend(struct.pack("<h", int(round(v_out * 32767.0))))
        pcm_bytes = bytes(pcm)

    out = io.BytesIO()
    with wave.open(out, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm_bytes)
    return out.getvalue()


# ---------------------------------------------------------------------------
# Species-Specific Petting Sound Packs
# 7 built-in species x (3 pat variations + bliss + dizzy); "custom" delegates
# to active reminder_sound_style chime.
# ---------------------------------------------------------------------------
PET_SOUND_SPECS: dict[str, dict[str, list[PetTone]]] = {
    # 1. 奶黄柴犬 (shiba): happy rising puppy "yip / arf" + delicate brass collar bell!
    "shiba": {
        "pat_0": [
            PetTone(
                0.00, 0.150, 560.0, timbre="puppy_yip", gain=1.18,
                pitch_points=((0.0, 520.0), (0.35, 920.0), (0.72, 1140.0), (1.0, 860.0)),
                formant_hz=1280.0, formant_bw=350.0, formant2_hz=2450.0, formant2_bw=520.0,
                breath_mix=0.22, seed_offset=1,
            ),
            PetTone(0.095, 0.24, 2480.0, timbre="brass_bell", gain=0.40, decay_k=5.0),
            PetTone(0.115, 0.21, 3310.0, timbre="brass_bell", gain=0.24, decay_k=6.0),
        ],
        "pat_1": [
            PetTone(
                0.00, 0.110, 620.0, timbre="puppy_yip", gain=1.08,
                pitch_points=((0.0, 580.0), (0.45, 1020.0), (1.0, 780.0)),
                formant_hz=1380.0, formant_bw=370.0, breath_mix=0.24, seed_offset=2,
            ),
            PetTone(
                0.115, 0.135, 680.0, timbre="puppy_yip", gain=1.12,
                pitch_points=((0.0, 650.0), (0.40, 1180.0), (0.78, 1260.0), (1.0, 940.0)),
                formant_hz=1420.0, formant_bw=360.0, breath_mix=0.20, seed_offset=3,
            ),
            PetTone(0.185, 0.23, 2637.0, timbre="brass_bell", gain=0.38, decay_k=5.2),
        ],
        "pat_2": [
            PetTone(
                0.00, 0.180, 490.0, timbre="puppy_yip", gain=1.16,
                pitch_points=((0.0, 470.0), (0.30, 820.0), (0.62, 1060.0), (1.0, 680.0)),
                formant_hz=1180.0, formant_bw=340.0, formant2_hz=2320.0, formant2_bw=500.0,
                breath_mix=0.26, seed_offset=4,
            ),
            PetTone(0.055, 0.22, 2240.0, timbre="brass_bell", gain=0.34, decay_k=5.0),
            PetTone(0.135, 0.26, 2960.0, timbre="brass_bell", gain=0.38, decay_k=4.8),
        ],
        "bliss": [
            # Contented soft puppy purr-pant + joyful double yip + sparkling double collar bell
            PetTone(0.00, 0.11, 520.0, timbre="noise_puff", gain=0.44, noise_low_hz=900.0, noise_high_hz=2500.0, seed_offset=5),
            PetTone(0.10, 0.11, 520.0, timbre="noise_puff", gain=0.38, noise_low_hz=1000.0, noise_high_hz=2650.0, seed_offset=6),
            PetTone(
                0.06, 0.34, 240.0, 265.0, timbre="purr_hum", gain=0.42,
                tremolo_hz=19.0, tremolo_depth=0.55,
            ),
            PetTone(
                0.20, 0.135, 620.0, timbre="puppy_yip", gain=0.92,
                pitch_points=((0.0, 600.0), (0.45, 1080.0), (1.0, 880.0)),
                formant_hz=1380.0, formant_bw=360.0, breath_mix=0.20, seed_offset=7,
            ),
            PetTone(
                0.33, 0.165, 700.0, timbre="puppy_yip", gain=0.98,
                pitch_points=((0.0, 680.0), (0.38, 1240.0), (0.76, 1340.0), (1.0, 1020.0)),
                formant_hz=1480.0, formant_bw=380.0, breath_mix=0.18, seed_offset=8,
            ),
            PetTone(0.30, 0.28, 2480.0, timbre="brass_bell", gain=0.55, decay_k=4.4),
            PetTone(0.41, 0.30, 3136.0, timbre="brass_bell", gain=0.62, decay_k=4.0),
            PetTone(0.44, 0.28, 3951.0, timbre="brass_bell", gain=0.36, decay_k=4.8),
        ],
        "dizzy": [
            # Comical wobbly puppy "awooo-yip!" swirl + rattling collar bell
            PetTone(
                0.00, 0.28, 640.0, timbre="puppy_yip", gain=0.96,
                pitch_points=((0.0, 560.0), (0.28, 980.0), (0.62, 620.0), (1.0, 480.0)),
                vibrato_hz=16.0, vibrato_cents=85.0,
                formant_hz=1180.0, formant_bw=340.0, breath_mix=0.18, seed_offset=9,
            ),
            PetTone(
                0.24, 0.18, 760.0, timbre="puppy_yip", gain=0.90,
                pitch_points=((0.0, 680.0), (0.40, 1260.0), (0.75, 920.0), (1.0, 620.0)),
                vibrato_hz=20.0, vibrato_cents=75.0,
                formant_hz=1420.0, formant_bw=360.0, breath_mix=0.22, seed_offset=10,
            ),
            PetTone(0.06, 0.18, 2560.0, timbre="brass_bell", gain=0.42, decay_k=6.0),
            PetTone(0.16, 0.18, 2860.0, timbre="brass_bell", gain=0.46, decay_k=6.0),
            PetTone(0.28, 0.20, 2380.0, timbre="brass_bell", gain=0.48, decay_k=5.8),
        ],
    },
    # 2. 佛系卡皮巴拉 (capybara): ultra-chill low wooden-fish boop + cozy water droplet + calm hum
    "capybara": {
        "pat_0": [
            PetTone(0.00, 0.24, 246.9, timbre="wooden_fish", gain=1.10, decay_k=4.8, seed_offset=11),
            PetTone(0.03, 0.34, 146.8, 138.6, timbre="purr_hum", gain=0.34),
            PetTone(0.11, 0.19, 310.0, 690.0, timbre="water_drop", gain=0.80, glide_curve=0.52, decay_k=5.0),
        ],
        "pat_1": [
            PetTone(0.00, 0.22, 220.0, timbre="wooden_fish", gain=1.06, decay_k=5.0, seed_offset=12),
            PetTone(0.10, 0.16, 280.0, 610.0, timbre="water_drop", gain=0.72, glide_curve=0.54, decay_k=5.4),
            PetTone(0.18, 0.20, 355.0, 740.0, timbre="water_drop", gain=0.68, glide_curve=0.50, decay_k=4.8),
            PetTone(0.02, 0.38, 130.8, 123.5, timbre="purr_hum", gain=0.32),
        ],
        "pat_2": [
            PetTone(0.00, 0.23, 261.6, timbre="wooden_fish", gain=1.05, decay_k=5.0, seed_offset=13),
            PetTone(0.15, 0.24, 196.0, timbre="wooden_fish", gain=0.98, decay_k=4.5, seed_offset=14),
            PetTone(0.20, 0.20, 295.0, 645.0, timbre="water_drop", gain=0.76, glide_curve=0.50, decay_k=4.8),
            PetTone(0.00, 0.42, 138.6, 130.8, timbre="purr_hum", gain=0.30),
        ],
        "bliss": [
            # Serene zen Tibetan singing bowl + gentle onsen soak bubbles + deep calm hum
            PetTone(0.00, 0.22, 220.0, timbre="wooden_fish", gain=0.58, decay_k=4.8, seed_offset=15),
            PetTone(0.04, 0.68, 220.0, 219.0, timbre="singing_bowl", gain=0.96, decay_k=1.8),
            PetTone(0.16, 0.56, 329.6, 329.0, timbre="singing_bowl", gain=0.46, decay_k=2.2),
            PetTone(0.22, 0.18, 290.0, 620.0, timbre="water_drop", gain=0.46, glide_curve=0.52, decay_k=5.2),
            PetTone(0.36, 0.20, 340.0, 710.0, timbre="water_drop", gain=0.42, glide_curve=0.52, decay_k=5.2),
        ],
        "dizzy": [
            # Soft wobbling "bloop-bloop" low marimba
            PetTone(0.00, 0.16, 261.6, 196.0, timbre="wooden_fish", gain=0.92, vibrato_hz=11.0, vibrato_cents=65.0, seed_offset=16),
            PetTone(0.14, 0.16, 220.0, 293.7, timbre="wooden_fish", gain=0.88, vibrato_hz=12.0, vibrato_cents=60.0, seed_offset=17),
            PetTone(0.27, 0.20, 246.9, 174.6, timbre="wooden_fish", gain=0.86, vibrato_hz=10.0, vibrato_cents=70.0, seed_offset=18),
            PetTone(0.10, 0.15, 290.0, 560.0, timbre="water_drop", gain=0.52, glide_curve=0.60),
            PetTone(0.24, 0.16, 340.0, 520.0, timbre="water_drop", gain=0.48, glide_curve=0.65),
        ],
    },
    # 3. 奶油小水貂 (mink): rapid bubbly ferret "dook-dook" giggling chirp + tiny squeak
    "mink": {
        "pat_0": [
            PetTone(0.00, 0.075, 430.0, timbre="ferret_dook", gain=0.95, pitch_points=((0.0, 390.0), (0.5, 560.0), (1.0, 420.0)), formant_hz=880.0, seed_offset=21),
            PetTone(0.085, 0.072, 470.0, timbre="ferret_dook", gain=0.98, pitch_points=((0.0, 420.0), (0.5, 620.0), (1.0, 450.0)), formant_hz=940.0, seed_offset=22),
            PetTone(0.17, 0.075, 510.0, timbre="ferret_dook", gain=0.92, pitch_points=((0.0, 460.0), (0.5, 660.0), (1.0, 490.0)), formant_hz=980.0, seed_offset=23),
            PetTone(0.23, 0.115, 1380.0, 1880.0, timbre="tiny_squeak", gain=0.66, pitch_points=((0.0, 1320.0), (0.55, 1920.0), (1.0, 1620.0)), seed_offset=24),
        ],
        "pat_1": [
            PetTone(0.00, 0.070, 460.0, timbre="ferret_dook", gain=0.92, pitch_points=((0.0, 420.0), (0.5, 610.0), (1.0, 450.0)), formant_hz=920.0, seed_offset=25),
            PetTone(0.075, 0.070, 520.0, timbre="ferret_dook", gain=0.96, pitch_points=((0.0, 470.0), (0.5, 670.0), (1.0, 500.0)), formant_hz=980.0, seed_offset=26),
            PetTone(0.155, 0.100, 1460.0, 1980.0, timbre="tiny_squeak", gain=0.70, pitch_points=((0.0, 1440.0), (0.5, 2020.0), (1.0, 1740.0)), seed_offset=27),
            PetTone(0.25, 0.078, 490.0, timbre="ferret_dook", gain=0.90, pitch_points=((0.0, 450.0), (0.5, 640.0), (1.0, 460.0)), formant_hz=930.0, seed_offset=28),
        ],
        "pat_2": [
            PetTone(0.00, 0.068, 410.0, timbre="ferret_dook", gain=0.90, pitch_points=((0.0, 380.0), (0.5, 530.0), (1.0, 400.0)), formant_hz=850.0, seed_offset=29),
            PetTone(0.072, 0.068, 450.0, timbre="ferret_dook", gain=0.94, pitch_points=((0.0, 410.0), (0.5, 590.0), (1.0, 430.0)), formant_hz=900.0, seed_offset=30),
            PetTone(0.145, 0.068, 495.0, timbre="ferret_dook", gain=0.96, pitch_points=((0.0, 450.0), (0.5, 650.0), (1.0, 480.0)), formant_hz=960.0, seed_offset=31),
            PetTone(0.220, 0.072, 540.0, timbre="ferret_dook", gain=0.94, pitch_points=((0.0, 490.0), (0.5, 700.0), (1.0, 520.0)), formant_hz=1020.0, seed_offset=32),
            PetTone(0.285, 0.120, 1520.0, 2060.0, timbre="tiny_squeak", gain=0.62, pitch_points=((0.0, 1480.0), (0.5, 2090.0), (1.0, 1780.0)), seed_offset=33),
        ],
        "bliss": [
            # Bubbly joyful purring dook cascade!
            PetTone(0.00, 0.068, 420.0, timbre="ferret_dook", gain=0.84, pitch_points=((0.0, 380.0), (0.5, 550.0), (1.0, 410.0)), formant_hz=860.0, seed_offset=34),
            PetTone(0.068, 0.068, 460.0, timbre="ferret_dook", gain=0.90, pitch_points=((0.0, 410.0), (0.5, 600.0), (1.0, 440.0)), formant_hz=910.0, seed_offset=35),
            PetTone(0.136, 0.068, 505.0, timbre="ferret_dook", gain=0.94, pitch_points=((0.0, 455.0), (0.5, 660.0), (1.0, 485.0)), formant_hz=970.0, seed_offset=36),
            PetTone(0.204, 0.068, 545.0, timbre="ferret_dook", gain=0.96, pitch_points=((0.0, 495.0), (0.5, 710.0), (1.0, 525.0)), formant_hz=1020.0, seed_offset=37),
            PetTone(0.272, 0.068, 515.0, timbre="ferret_dook", gain=0.90, pitch_points=((0.0, 465.0), (0.5, 675.0), (1.0, 495.0)), formant_hz=980.0, seed_offset=38),
            PetTone(0.340, 0.072, 570.0, timbre="ferret_dook", gain=0.92, pitch_points=((0.0, 520.0), (0.5, 740.0), (1.0, 550.0)), formant_hz=1060.0, seed_offset=39),
            PetTone(0.380, 0.160, 1480.0, 2120.0, timbre="tiny_squeak", gain=0.68, vibrato_hz=16.0, vibrato_cents=35.0, seed_offset=40),
            PetTone(0.02, 0.42, 220.0, 250.0, timbre="purr_hum", gain=0.34, tremolo_hz=24.0, tremolo_depth=0.65),
        ],
        "dizzy": [
            # Frantic giggling squeak-swirl!
            PetTone(0.00, 0.065, 580.0, timbre="ferret_dook", gain=0.88, pitch_points=((0.0, 500.0), (0.5, 760.0), (1.0, 540.0)), formant_hz=1040.0, seed_offset=41),
            PetTone(0.062, 0.125, 1650.0, 1280.0, timbre="tiny_squeak", gain=0.82, vibrato_hz=22.0, vibrato_cents=95.0, seed_offset=42),
            PetTone(0.165, 0.065, 520.0, timbre="ferret_dook", gain=0.86, pitch_points=((0.0, 460.0), (0.5, 700.0), (1.0, 490.0)), formant_hz=960.0, seed_offset=43),
            PetTone(0.225, 0.145, 1320.0, 1980.0, timbre="tiny_squeak", gain=0.86, vibrato_hz=24.0, vibrato_cents=105.0, seed_offset=44),
            PetTone(0.34, 0.11, 1820.0, 1180.0, timbre="tiny_squeak", gain=0.70, vibrato_hz=18.0, vibrato_cents=85.0, seed_offset=45),
        ],
    },
    # 4. 软萌小熊猫 (red_panda): fluffy soft breathy "huff-squeak" + gentle autumn-leaf fluff rustle
    "red_panda": {
        "pat_0": [
            PetTone(0.00, 0.115, 600.0, timbre="noise_puff", gain=0.66, noise_low_hz=850.0, noise_high_hz=2300.0, seed_offset=51),
            PetTone(
                0.065, 0.215, 1220.0, timbre="panda_huff", gain=0.98,
                pitch_points=((0.0, 1120.0), (0.38, 1660.0), (0.78, 1280.0), (1.0, 920.0)),
                formant_hz=1520.0, formant_bw=420.0, breath_mix=0.40,
                noise_low_hz=1050.0, noise_high_hz=2600.0, seed_offset=52,
            ),
            PetTone(0.18, 0.22, 1200.0, timbre="noise_puff", gain=0.28, noise_low_hz=1800.0, noise_high_hz=4200.0, seed_offset=53),
        ],
        "pat_1": [
            PetTone(0.00, 0.100, 620.0, timbre="noise_puff", gain=0.62, noise_low_hz=900.0, noise_high_hz=2400.0, seed_offset=54),
            PetTone(
                0.055, 0.125, 1340.0, timbre="panda_huff", gain=0.90,
                pitch_points=((0.0, 1260.0), (0.48, 1740.0), (1.0, 1380.0)),
                formant_hz=1600.0, formant_bw=430.0, breath_mix=0.38,
                noise_low_hz=1100.0, noise_high_hz=2800.0, seed_offset=55,
            ),
            PetTone(
                0.175, 0.165, 1180.0, timbre="panda_huff", gain=0.86,
                pitch_points=((0.0, 1360.0), (0.50, 1080.0), (1.0, 880.0)),
                formant_hz=1380.0, formant_bw=400.0, breath_mix=0.44,
                noise_low_hz=900.0, noise_high_hz=2300.0, seed_offset=56,
            ),
            PetTone(0.15, 0.24, 1500.0, timbre="noise_puff", gain=0.26, noise_low_hz=2000.0, noise_high_hz=4500.0, seed_offset=57),
        ],
        "pat_2": [
            PetTone(0.00, 0.125, 580.0, timbre="noise_puff", gain=0.68, noise_low_hz=820.0, noise_high_hz=2200.0, seed_offset=58),
            PetTone(
                0.085, 0.240, 1080.0, timbre="panda_huff", gain=0.98,
                pitch_points=((0.0, 1020.0), (0.32, 1580.0), (0.65, 1460.0), (1.0, 880.0)),
                formant_hz=1450.0, formant_bw=420.0, breath_mix=0.42,
                noise_low_hz=980.0, noise_high_hz=2550.0, seed_offset=59,
            ),
            PetTone(0.04, 0.28, 1300.0, timbre="noise_puff", gain=0.24, noise_low_hz=1900.0, noise_high_hz=4400.0, seed_offset=60),
        ],
        "bliss": [
            # Warm squeaky chirp duet + soft breathy purr-huff + cozy autumn-leaf rustle
            PetTone(0.00, 0.14, 620.0, timbre="noise_puff", gain=0.58, noise_low_hz=880.0, noise_high_hz=2350.0, seed_offset=61),
            PetTone(
                0.06, 0.19, 1180.0, timbre="panda_huff", gain=0.90,
                pitch_points=((0.0, 1120.0), (0.45, 1620.0), (1.0, 1300.0)),
                formant_hz=1500.0, formant_bw=420.0, breath_mix=0.34,
                noise_low_hz=1050.0, noise_high_hz=2650.0, seed_offset=62,
            ),
            PetTone(
                0.22, 0.25, 1420.0, timbre="panda_huff", gain=0.96,
                pitch_points=((0.0, 1340.0), (0.38, 1860.0), (0.72, 1580.0), (1.0, 1120.0)),
                formant_hz=1680.0, formant_bw=440.0, breath_mix=0.32,
                noise_low_hz=1200.0, noise_high_hz=2900.0, seed_offset=63,
            ),
            PetTone(0.16, 0.36, 1500.0, timbre="noise_puff", gain=0.32, noise_low_hz=1850.0, noise_high_hz=4300.0, seed_offset=64),
            PetTone(0.05, 0.42, 260.0, 290.0, timbre="purr_hum", gain=0.28, tremolo_hz=18.0, tremolo_depth=0.45),
        ],
        "dizzy": [
            # Comical surprised "eep-huff!" wobble
            PetTone(
                0.00, 0.135, 1520.0, timbre="panda_huff", gain=0.94,
                pitch_points=((0.0, 1280.0), (0.38, 2040.0), (1.0, 1620.0)),
                vibrato_hz=21.0, vibrato_cents=80.0,
                formant_hz=1760.0, formant_bw=450.0, breath_mix=0.30,
                noise_low_hz=1250.0, noise_high_hz=3100.0, seed_offset=65,
            ),
            PetTone(0.115, 0.140, 620.0, timbre="noise_puff", gain=0.72, noise_low_hz=780.0, noise_high_hz=2250.0, seed_offset=66),
            PetTone(
                0.185, 0.220, 1340.0, timbre="panda_huff", gain=0.90,
                pitch_points=((0.0, 1480.0), (0.45, 980.0), (0.75, 1260.0), (1.0, 820.0)),
                vibrato_hz=16.0, vibrato_cents=90.0,
                formant_hz=1360.0, formant_bw=410.0, breath_mix=0.42,
                noise_low_hz=900.0, noise_high_hz=2350.0, seed_offset=67,
            ),
        ],
    },
    # 5. 糯米垂耳兔 (lop_bunny): ultra-soft dainty velvet nose-boop / gentle "peep-honk" + cozy fluff pat
    "lop_bunny": {
        "pat_0": [
            PetTone(0.00, 0.085, 500.0, timbre="noise_puff", gain=0.52, noise_low_hz=320.0, noise_high_hz=1180.0, seed_offset=71),
            PetTone(
                0.025, 0.195, 480.0, timbre="bunny_peep", gain=1.00,
                pitch_points=((0.0, 440.0), (0.42, 620.0), (1.0, 465.0)),
                formant_hz=740.0, formant_bw=240.0, breath_mix=0.20, seed_offset=72,
            ),
        ],
        "pat_1": [
            PetTone(0.00, 0.075, 480.0, timbre="noise_puff", gain=0.48, noise_low_hz=300.0, noise_high_hz=1100.0, seed_offset=73),
            PetTone(
                0.020, 0.115, 450.0, timbre="bunny_peep", gain=0.92,
                pitch_points=((0.0, 410.0), (0.50, 560.0), (1.0, 440.0)),
                formant_hz=680.0, formant_bw=230.0, breath_mix=0.22, seed_offset=74,
            ),
            PetTone(
                0.125, 0.130, 510.0, timbre="bunny_peep", gain=0.96,
                pitch_points=((0.0, 480.0), (0.45, 650.0), (1.0, 505.0)),
                formant_hz=760.0, formant_bw=250.0, breath_mix=0.18, seed_offset=75,
            ),
        ],
        "pat_2": [
            PetTone(0.00, 0.095, 460.0, timbre="noise_puff", gain=0.50, noise_low_hz=310.0, noise_high_hz=1150.0, seed_offset=76),
            PetTone(
                0.030, 0.215, 415.0, timbre="bunny_peep", gain=1.00,
                pitch_points=((0.0, 392.0), (0.38, 548.0), (0.76, 485.0), (1.0, 405.0)),
                formant_hz=660.0, formant_bw=220.0, breath_mix=0.24, seed_offset=77,
            ),
        ],
        "bliss": [
            # Tender tiny happy "mhm-peep" purr!
            PetTone(0.00, 0.42, 165.0, 178.0, timbre="purr_hum", gain=0.58, tremolo_hz=21.0, tremolo_depth=0.55),
            PetTone(0.02, 0.10, 480.0, timbre="noise_puff", gain=0.38, noise_low_hz=300.0, noise_high_hz=1080.0, seed_offset=78),
            PetTone(
                0.08, 0.145, 440.0, timbre="bunny_peep", gain=0.88,
                pitch_points=((0.0, 415.0), (0.48, 585.0), (1.0, 470.0)),
                formant_hz=700.0, formant_bw=235.0, breath_mix=0.18, seed_offset=79,
            ),
            PetTone(
                0.23, 0.185, 500.0, timbre="bunny_peep", gain=0.96,
                pitch_points=((0.0, 470.0), (0.42, 680.0), (0.78, 610.0), (1.0, 495.0)),
                formant_hz=780.0, formant_bw=255.0, breath_mix=0.16, seed_offset=80,
            ),
        ],
        "dizzy": [
            # Surprised rapid bunny thump-peep!
            PetTone(0.00, 0.125, 165.0, 62.0, timbre="bunny_thump", gain=0.95, glide_curve=0.55, seed_offset=81),
            PetTone(
                0.055, 0.115, 620.0, timbre="bunny_peep", gain=0.88,
                pitch_points=((0.0, 560.0), (0.45, 860.0), (1.0, 610.0)),
                vibrato_hz=18.0, vibrato_cents=65.0, formant_hz=920.0, formant_bw=280.0, seed_offset=82,
            ),
            PetTone(0.165, 0.125, 152.0, 58.0, timbre="bunny_thump", gain=0.88, glide_curve=0.55, seed_offset=83),
            PetTone(
                0.220, 0.145, 580.0, timbre="bunny_peep", gain=0.84,
                pitch_points=((0.0, 540.0), (0.45, 790.0), (1.0, 495.0)),
                vibrato_hz=17.0, vibrato_cents=75.0, formant_hz=860.0, formant_bw=260.0, seed_offset=84,
            ),
        ],
    },
    # 6. 异色菊花梨 (juhuali_yise): crisp crystal pear-dew sparkle chime + airy petal-flutter twinkle
    "juhuali_yise": {
        "pat_0": [
            PetTone(0.00, 0.28, _E6, timbre="crystal_dew", gain=0.88, decay_k=3.6),
            PetTone(0.07, 0.30, _B6, timbre="crystal_dew", gain=0.92, decay_k=3.4),
            PetTone(0.14, 0.34, _E7, timbre="celesta_shimmer", gain=0.82, decay_k=3.2),
            PetTone(0.02, 0.28, 3200.0, timbre="petal_flutter", gain=0.52, noise_low_hz=2800.0, noise_high_hz=6200.0, seed_offset=91),
        ],
        "pat_1": [
            PetTone(0.00, 0.26, _G6, timbre="crystal_dew", gain=0.86, decay_k=3.8),
            PetTone(0.065, 0.28, _C7, timbre="crystal_dew", gain=0.92, decay_k=3.4),
            PetTone(0.135, 0.34, _D7, timbre="celesta_shimmer", gain=0.84, decay_k=3.1),
            PetTone(0.03, 0.26, 3600.0, timbre="petal_flutter", gain=0.50, noise_low_hz=3000.0, noise_high_hz=6600.0, seed_offset=92),
        ],
        "pat_2": [
            PetTone(0.00, 0.24, _A6, timbre="crystal_dew", gain=0.86, decay_k=3.8),
            PetTone(0.06, 0.26, _E7, timbre="crystal_dew", gain=0.84, decay_k=3.6),
            PetTone(0.125, 0.34, _C7, timbre="celesta_shimmer", gain=0.90, decay_k=3.0),
            PetTone(0.01, 0.30, 3000.0, timbre="petal_flutter", gain=0.48, noise_low_hz=2600.0, noise_high_hz=5900.0, seed_offset=93),
        ],
        "bliss": [
            # Cascading ice-crystal celesta shimmer!
            PetTone(0.00, 0.34, _C6, timbre="crystal_dew", gain=0.72, decay_k=3.0),
            PetTone(0.065, 0.34, _E6, timbre="crystal_dew", gain=0.78, decay_k=3.0),
            PetTone(0.130, 0.36, _G6, timbre="celesta_shimmer", gain=0.84, decay_k=2.8),
            PetTone(0.195, 0.38, _B6, timbre="celesta_shimmer", gain=0.88, decay_k=2.7),
            PetTone(0.260, 0.42, _E7, timbre="celesta_shimmer", gain=0.86, decay_k=2.5),
            PetTone(0.04, 0.48, 3400.0, timbre="petal_flutter", gain=0.58, noise_low_hz=2800.0, noise_high_hz=6800.0, seed_offset=94),
        ],
        "dizzy": [
            # Twirling crystal chime wobble!
            PetTone(0.00, 0.16, _E7, _B6, timbre="crystal_dew", gain=0.82, vibrato_hz=19.0, vibrato_cents=62.0),
            PetTone(0.09, 0.16, _C7, _E7, timbre="crystal_dew", gain=0.86, vibrato_hz=21.0, vibrato_cents=68.0),
            PetTone(0.18, 0.18, _D7, _G6, timbre="celesta_shimmer", gain=0.84, vibrato_hz=18.0, vibrato_cents=72.0),
            PetTone(0.27, 0.22, _A6, _C7, timbre="celesta_shimmer", gain=0.76, vibrato_hz=16.0, vibrato_cents=58.0),
            PetTone(0.05, 0.32, 3200.0, timbre="petal_flutter", gain=0.45, noise_low_hz=2600.0, noise_high_hz=6000.0, seed_offset=95),
        ],
    },
    # 7. 原色菊花梨 (juhuali_normal): warm sunny golden kalimba pluck + sweet blossom-bell chirp
    "juhuali_normal": {
        "pat_0": [
            PetTone(0.00, 0.26, _G5, timbre="kalimba_warm", gain=0.96, decay_k=3.8),
            PetTone(0.075, 0.28, _B5, timbre="kalimba_warm", gain=0.92, decay_k=3.8),
            PetTone(0.155, 0.32, _D6, timbre="blossom_bell", gain=0.88, decay_k=3.4),
        ],
        "pat_1": [
            PetTone(0.00, 0.24, _A5, timbre="kalimba_warm", gain=0.94, decay_k=3.9),
            PetTone(0.070, 0.26, _D6, timbre="kalimba_warm", gain=0.94, decay_k=3.6),
            PetTone(0.145, 0.30, _E6, timbre="blossom_bell", gain=0.86, decay_k=3.5),
        ],
        "pat_2": [
            PetTone(0.00, 0.25, _E5, timbre="kalimba_warm", gain=0.94, decay_k=3.8),
            PetTone(0.075, 0.25, _G5, timbre="kalimba_warm", gain=0.92, decay_k=3.8),
            PetTone(0.150, 0.32, _C6, timbre="blossom_bell", gain=0.90, decay_k=3.4),
        ],
        "bliss": [
            # Warm honeyed music-box flourish!
            PetTone(0.00, 0.28, _G5, timbre="kalimba_warm", gain=0.84, decay_k=3.2),
            PetTone(0.075, 0.28, _A5, timbre="kalimba_warm", gain=0.86, decay_k=3.2),
            PetTone(0.150, 0.30, _B5, timbre="kalimba_warm", gain=0.90, decay_k=3.1),
            PetTone(0.225, 0.34, _D6, timbre="blossom_bell", gain=0.94, decay_k=2.9),
            PetTone(0.305, 0.42, _G6, timbre="blossom_bell", gain=0.88, decay_k=2.6),
            PetTone(0.305, 0.42, _B5, timbre="kalimba_warm", gain=0.58, decay_k=2.8),
        ],
        "dizzy": [
            # Playful tumbling kalimba swirl!
            PetTone(0.00, 0.14, _E6, _B5, timbre="kalimba_warm", gain=0.92, vibrato_hz=15.0, vibrato_cents=55.0),
            PetTone(0.095, 0.14, _C6, _G5, timbre="kalimba_warm", gain=0.90, vibrato_hz=16.0, vibrato_cents=60.0),
            PetTone(0.190, 0.15, _D6, _A5, timbre="blossom_bell", gain=0.88, vibrato_hz=17.0, vibrato_cents=65.0),
            PetTone(0.285, 0.20, _A5, _E5, timbre="kalimba_warm", gain=0.82, vibrato_hz=14.0, vibrato_cents=55.0),
        ],
    },
}


# ---------------------------------------------------------------------------
# Existing alert / UI melodies (preserved backwards-compatible for legacy API)
# ---------------------------------------------------------------------------
_STAND_MELODY: list[NoteEvent] = [
    (0.00, 0.35, _E5),
    (0.14, 0.35, _G5),
    (0.28, 0.45, _C6),
    (0.44, 0.65, _E6),
    (0.44, 0.65, _G5),
]

_MEMO_MELODY: list[NoteEvent] = [
    (0.00, 0.28, _G5),
    (0.13, 0.32, _B5),
    (0.27, 0.55, _D6),
]

_BREAK_DONE_MELODY: list[NoteEvent] = [
    (0.00, 0.28, _C5),
    (0.12, 0.28, _E5),
    (0.24, 0.32, _G5),
    (0.36, 0.58, _C6),
]

_PAT_MELODY: list[NoteEvent] = [
    (0.00, 0.16, _A5),
    (0.08, 0.22, _C6),
]

_STEP_TICK_MELODY: list[NoteEvent] = [
    (0.00, 0.14, _G5),
    (0.07, 0.22, _C6),
]

_PHASE_BEAT_PRIMARY: list[NoteEvent] = [
    (0.00, 0.12, _E5),
    (0.04, 0.16, _A5),
]

_PHASE_BEAT_SECONDARY: list[NoteEvent] = [
    (0.00, 0.14, _G5),
]

_PREP_TICK_SOFT: list[NoteEvent] = [
    (0.00, 0.11, _E5),
]

_PREP_TICK_GO: list[NoteEvent] = [
    (0.00, 0.13, _G5),
    (0.06, 0.22, _C6),
]

_EXERCISE_DONE_MELODY: list[NoteEvent] = [
    (0.00, 0.22, _C5),
    (0.10, 0.22, _E5),
    (0.20, 0.24, _G5),
    (0.30, 0.30, _C6),
    (0.42, 0.56, _E6),
    (0.42, 0.56, _G5),
]


# ---------------------------------------------------------------------------
# Cute Reminder Sound Packs (3 Styles x 11 Reminder/Popup Cue Keys)
# ---------------------------------------------------------------------------
CUTE_STYLE_SPECS: dict[SoundStyle, dict[str, list[CuteTone]]] = {
    # Style 1 (Default): 软萌泡泡 — glossy water-bubble pops + cozy kalimba + starlight sparkles
    "kawaii_bubble": {
        "stand_alert": [
            CuteTone(0.00, 0.085, 460.0, 960.0, timbre="bubble", gain=0.95, glide_curve=0.58),
            CuteTone(0.06, 0.22, _C6, timbre="kalimba", gain=0.88),
            CuteTone(0.16, 0.22, _E6, timbre="kalimba", gain=0.92),
            CuteTone(0.26, 0.26, _G6, timbre="kalimba", gain=0.96),
            CuteTone(0.38, 0.44, _A6, timbre="kalimba", gain=0.88),
            CuteTone(0.38, 0.46, _C6, timbre="kalimba", gain=0.62),
            CuteTone(0.42, 0.38, _C7, timbre="sparkle", gain=0.52),
        ],
        "memo_alert": [
            CuteTone(0.00, 0.075, 520.0, 1060.0, timbre="bubble", gain=0.92, glide_curve=0.55),
            CuteTone(0.07, 0.080, 680.0, 1320.0, timbre="bubble", gain=0.88, glide_curve=0.55),
            CuteTone(0.13, 0.20, _G5, timbre="kalimba", gain=0.85),
            CuteTone(0.22, 0.24, _C6, timbre="kalimba", gain=0.94),
            CuteTone(0.30, 0.34, _E6, timbre="kalimba", gain=0.92),
            CuteTone(0.33, 0.28, _G6, timbre="sparkle", gain=0.45),
        ],
        "memo_health": [
            CuteTone(0.00, 0.070, 440.0, 920.0, timbre="bubble", gain=0.92, glide_curve=0.52),
            CuteTone(0.065, 0.075, 580.0, 1180.0, timbre="bubble", gain=0.94, glide_curve=0.52),
            CuteTone(0.135, 0.080, 740.0, 1480.0, timbre="bubble", gain=0.90, glide_curve=0.55),
            CuteTone(0.21, 0.22, _E6, timbre="sparkle", gain=0.72),
            CuteTone(0.30, 0.26, _G6, timbre="sparkle", gain=0.76),
            CuteTone(0.38, 0.30, _C7, timbre="sparkle", gain=0.56),
        ],
        "memo_meeting": [
            CuteTone(0.00, 0.070, 560.0, 1080.0, timbre="bubble", gain=0.82, glide_curve=0.58),
            CuteTone(0.06, 0.18, _E6, timbre="kalimba", gain=0.92),
            CuteTone(0.16, 0.20, _B5, timbre="kalimba", gain=0.80),
            CuteTone(0.28, 0.20, _E6, timbre="kalimba", gain=0.92),
            CuteTone(0.38, 0.32, _G6, timbre="sparkle", gain=0.82),
        ],
        "popup_chime": [
            CuteTone(0.00, 0.075, 480.0, 940.0, timbre="bubble", gain=0.92, glide_curve=0.55),
            CuteTone(0.045, 0.15, _E6, timbre="kalimba", gain=0.62),
        ],
        "break_done": [
            CuteTone(0.00, 0.095, 580.0, 980.0, timbre="chirp", gain=0.85, glide_curve=0.72),
            CuteTone(0.09, 0.18, _C5, timbre="kalimba", gain=0.82),
            CuteTone(0.18, 0.18, _E5, timbre="kalimba", gain=0.86),
            CuteTone(0.27, 0.20, _G5, timbre="kalimba", gain=0.90),
            CuteTone(0.36, 0.24, _B5, timbre="kalimba", gain=0.88),
            CuteTone(0.45, 0.36, _C6, timbre="kalimba", gain=0.96),
            CuteTone(0.47, 0.36, _E6, timbre="sparkle", gain=0.64),
        ],
        "stand_done": [
            CuteTone(0.00, 0.065, 520.0, 1020.0, timbre="bubble", gain=0.88, glide_curve=0.55),
            CuteTone(0.055, 0.16, _G5, timbre="kalimba", gain=0.86),
            CuteTone(0.135, 0.18, _B5, timbre="kalimba", gain=0.90),
            CuteTone(0.215, 0.24, _D6, timbre="kalimba", gain=0.94),
            CuteTone(0.24, 0.24, _G6, timbre="sparkle", gain=0.56),
        ],
        "rest_start": [
            CuteTone(0.00, 0.075, 760.0, 520.0, timbre="bubble", gain=0.75, glide_curve=0.75),
            CuteTone(0.06, 0.22, _G5, timbre="lullaby", gain=0.86),
            CuteTone(0.18, 0.24, _E5, timbre="lullaby", gain=0.84),
            CuteTone(0.30, 0.28, _C5, timbre="lullaby", gain=0.88),
        ],
        "snooze_pout": [
            CuteTone(0.00, 0.15, 740.0, 540.0, timbre="chirp", gain=0.92, glide_curve=0.85),
            CuteTone(0.15, 0.20, 600.0, 440.0, timbre="chirp", gain=0.88, glide_curve=0.90),
        ],
        "pat_chime": [
            CuteTone(0.00, 0.075, 620.0, 1080.0, timbre="bubble", gain=0.88, glide_curve=0.56),
            CuteTone(0.055, 0.16, _E6, timbre="kalimba", gain=0.78),
            CuteTone(0.095, 0.15, _G6, timbre="sparkle", gain=0.45),
        ],
        "dizzy_chime": [
            CuteTone(0.00, 0.12, 880.0, 660.0, timbre="chirp", gain=0.88, vibrato_hz=18.0, vibrato_cents=45.0),
            CuteTone(0.12, 0.13, 720.0, 980.0, timbre="chirp", gain=0.90, vibrato_hz=20.0, vibrato_cents=50.0),
            CuteTone(0.25, 0.16, 840.0, 600.0, timbre="chirp", gain=0.84, vibrato_hz=16.0, vibrato_cents=45.0),
        ],
    },
    # Style 2: 八音盒 — dreamy fairy-tale music box with grace-note twinkles
    "music_box": {
        "stand_alert": [
            CuteTone(0.00, 0.14, _G5, timbre="musicbox", gain=0.68),
            CuteTone(0.05, 0.26, _C6, timbre="musicbox", gain=0.92),
            CuteTone(0.18, 0.26, _E6, timbre="musicbox", gain=0.94),
            CuteTone(0.31, 0.30, _G6, timbre="musicbox", gain=0.96),
            CuteTone(0.45, 0.42, _E6, timbre="musicbox", gain=0.86),
            CuteTone(0.45, 0.44, _C6, timbre="musicbox", gain=0.68),
            CuteTone(0.50, 0.36, _C7, timbre="sparkle", gain=0.48),
        ],
        "memo_alert": [
            CuteTone(0.00, 0.20, _G5, timbre="musicbox", gain=0.86),
            CuteTone(0.11, 0.24, _B5, timbre="musicbox", gain=0.92),
            CuteTone(0.22, 0.34, _D6, timbre="musicbox", gain=0.96),
            CuteTone(0.26, 0.30, _G6, timbre="sparkle", gain=0.50),
        ],
        "memo_health": [
            CuteTone(0.00, 0.18, _E6, timbre="musicbox", gain=0.84),
            CuteTone(0.09, 0.22, _G6, timbre="musicbox", gain=0.90),
            CuteTone(0.19, 0.30, _B6, timbre="sparkle", gain=0.76),
            CuteTone(0.28, 0.32, _E6, timbre="musicbox", gain=0.78),
            CuteTone(0.31, 0.30, _C7, timbre="sparkle", gain=0.46),
        ],
        "memo_meeting": [
            CuteTone(0.00, 0.18, _E6, timbre="musicbox", gain=0.92),
            CuteTone(0.12, 0.20, _B5, timbre="musicbox", gain=0.80),
            CuteTone(0.26, 0.20, _E6, timbre="musicbox", gain=0.92),
            CuteTone(0.38, 0.34, _G6, timbre="sparkle", gain=0.80),
        ],
        "popup_chime": [
            CuteTone(0.00, 0.13, _C6, timbre="musicbox", gain=0.76),
            CuteTone(0.055, 0.16, _G6, timbre="sparkle", gain=0.64),
        ],
        "break_done": [
            CuteTone(0.00, 0.20, _C5, timbre="musicbox", gain=0.82),
            CuteTone(0.11, 0.22, _G5, timbre="musicbox", gain=0.88),
            CuteTone(0.22, 0.24, _B5, timbre="musicbox", gain=0.90),
            CuteTone(0.34, 0.30, _C6, timbre="musicbox", gain=0.96),
            CuteTone(0.44, 0.40, _E6, timbre="musicbox", gain=0.92),
            CuteTone(0.47, 0.36, _G6, timbre="sparkle", gain=0.52),
        ],
        "stand_done": [
            CuteTone(0.00, 0.16, _G5, timbre="musicbox", gain=0.84),
            CuteTone(0.08, 0.18, _B5, timbre="musicbox", gain=0.90),
            CuteTone(0.16, 0.26, _D6, timbre="musicbox", gain=0.94),
            CuteTone(0.21, 0.26, _G6, timbre="sparkle", gain=0.56),
        ],
        "rest_start": [
            CuteTone(0.00, 0.22, _G5, timbre="lullaby", gain=0.84),
            CuteTone(0.14, 0.24, _E5, timbre="musicbox", gain=0.76),
            CuteTone(0.27, 0.30, _C5, timbre="lullaby", gain=0.88),
        ],
        "snooze_pout": [
            CuteTone(0.00, 0.15, 720.0, 560.0, timbre="chirp", gain=0.84, glide_curve=0.85),
            CuteTone(0.14, 0.20, _E5, timbre="musicbox", gain=0.74),
            CuteTone(0.24, 0.22, _C5, timbre="lullaby", gain=0.78),
        ],
        "pat_chime": [
            CuteTone(0.00, 0.12, _A5, timbre="musicbox", gain=0.76),
            CuteTone(0.055, 0.16, _C6, timbre="musicbox", gain=0.88),
            CuteTone(0.11, 0.18, _E6, timbre="sparkle", gain=0.62),
        ],
        "dizzy_chime": [
            CuteTone(0.00, 0.12, 860.0, 640.0, timbre="chirp", gain=0.82, vibrato_hz=17.0, vibrato_cents=42.0),
            CuteTone(0.12, 0.13, 700.0, 960.0, timbre="chirp", gain=0.86, vibrato_hz=19.0, vibrato_cents=46.0),
            CuteTone(0.25, 0.16, _D6, timbre="musicbox", gain=0.78),
        ],
    },
    # Style 3: 糖果木琴 — playful bouncy wooden marimba + bright candy pops
    "marimba_pop": {
        "stand_alert": [
            CuteTone(0.00, 0.16, _C5, timbre="marimba_cute", gain=0.92),
            CuteTone(0.09, 0.16, _E5, timbre="marimba_cute", gain=0.94),
            CuteTone(0.18, 0.18, _G5, timbre="marimba_cute", gain=0.96),
            CuteTone(0.28, 0.18, _A5, timbre="marimba_cute", gain=0.94),
            CuteTone(0.38, 0.30, _C6, timbre="marimba_cute", gain=1.00),
            CuteTone(0.41, 0.30, _G6, timbre="sparkle", gain=0.56),
        ],
        "memo_alert": [
            CuteTone(0.00, 0.16, _G5, timbre="marimba_cute", gain=0.94),
            CuteTone(0.10, 0.18, _C6, timbre="marimba_cute", gain=0.98),
            CuteTone(0.21, 0.28, _E6, timbre="marimba_cute", gain=0.96),
            CuteTone(0.24, 0.24, _G6, timbre="sparkle", gain=0.44),
        ],
        "memo_health": [
            CuteTone(0.00, 0.070, 500.0, 1040.0, timbre="bubble", gain=0.90, glide_curve=0.55),
            CuteTone(0.07, 0.16, _E5, timbre="marimba_cute", gain=0.92),
            CuteTone(0.16, 0.18, _A5, timbre="marimba_cute", gain=0.96),
            CuteTone(0.26, 0.28, _E6, timbre="marimba_cute", gain=0.96),
            CuteTone(0.29, 0.24, _A6, timbre="sparkle", gain=0.48),
        ],
        "memo_meeting": [
            CuteTone(0.00, 0.15, _E6, timbre="marimba_cute", gain=0.94),
            CuteTone(0.11, 0.16, _B5, timbre="marimba_cute", gain=0.86),
            CuteTone(0.24, 0.16, _E6, timbre="marimba_cute", gain=0.94),
            CuteTone(0.35, 0.28, _G6, timbre="sparkle", gain=0.82),
        ],
        "popup_chime": [
            CuteTone(0.00, 0.11, _G5, timbre="marimba_cute", gain=0.86),
            CuteTone(0.06, 0.14, _C6, timbre="marimba_cute", gain=0.92),
        ],
        "break_done": [
            CuteTone(0.00, 0.15, _C5, timbre="marimba_cute", gain=0.90),
            CuteTone(0.085, 0.15, _D5, timbre="marimba_cute", gain=0.90),
            CuteTone(0.17, 0.16, _E5, timbre="marimba_cute", gain=0.94),
            CuteTone(0.26, 0.18, _G5, timbre="marimba_cute", gain=0.96),
            CuteTone(0.36, 0.30, _C6, timbre="marimba_cute", gain=1.00),
            CuteTone(0.39, 0.30, _E6, timbre="sparkle", gain=0.58),
        ],
        "stand_done": [
            CuteTone(0.00, 0.14, _G5, timbre="marimba_cute", gain=0.92),
            CuteTone(0.085, 0.16, _B5, timbre="marimba_cute", gain=0.94),
            CuteTone(0.175, 0.24, _D6, timbre="marimba_cute", gain=0.98),
            CuteTone(0.20, 0.24, _G6, timbre="sparkle", gain=0.52),
        ],
        "rest_start": [
            CuteTone(0.00, 0.18, _G5, timbre="marimba_cute", gain=0.80),
            CuteTone(0.12, 0.20, _E5, timbre="marimba_cute", gain=0.78),
            CuteTone(0.24, 0.28, _C5, timbre="lullaby", gain=0.86),
        ],
        "snooze_pout": [
            CuteTone(0.00, 0.14, 740.0, 540.0, timbre="chirp", gain=0.90, glide_curve=0.85),
            CuteTone(0.14, 0.18, 590.0, 440.0, timbre="chirp", gain=0.86, glide_curve=0.90),
        ],
        "pat_chime": [
            CuteTone(0.00, 0.12, _A5, timbre="marimba_cute", gain=0.90),
            CuteTone(0.065, 0.16, _D6, timbre="marimba_cute", gain=0.94),
        ],
        "dizzy_chime": [
            CuteTone(0.00, 0.11, 880.0, 650.0, timbre="chirp", gain=0.88, vibrato_hz=18.0, vibrato_cents=48.0),
            CuteTone(0.11, 0.12, 710.0, 990.0, timbre="chirp", gain=0.90, vibrato_hz=20.0, vibrato_cents=50.0),
            CuteTone(0.23, 0.15, 830.0, 590.0, timbre="chirp", gain=0.84, vibrato_hz=16.0, vibrato_cents=45.0),
        ],
    },
}


# ---------------------------------------------------------------------------
# Semantic Exercise Cue Definitions (15 distinct CueSound keys)
# Each entry maps cue_sound -> (timbre, notes)
# ---------------------------------------------------------------------------
EXERCISE_CUE_SPECS: dict[str, tuple[str, list[NoteEvent]]] = {
    # Soft warm descending lullaby two-tone (E5 -> C5, warm gentle decay)
    "eyes_close": (
        "lullaby",
        [
            (0.00, 0.26, _E5),
            (0.16, 0.38, _C5),
        ],
    ),
    # Bright unmistakable crystal ascending 3-note chime (C5 -> G5 -> E6 + octave sparkle!)
    "eyes_open": (
        "crystal",
        [
            (0.00, 0.20, _C5),
            (0.09, 0.24, _G5),
            (0.18, 0.44, _E6),
            (0.18, 0.38, _C6),
            (0.22, 0.36, _G6),
        ],
    ),
    # Smooth gentle rising 2-note swell (C5 -> G5)
    "inhale": (
        "swell",
        [
            (0.00, 0.24, _C5),
            (0.13, 0.32, _G5),
        ],
    ),
    # Smooth gentle falling 2-note release (G5 -> C5)
    "exhale": (
        "swell",
        [
            (0.00, 0.24, _G5),
            (0.13, 0.34, _C5),
        ],
    ),
    # Bright ascending interval (D5 -> A5)
    "up": (
        "celesta",
        [
            (0.00, 0.14, _D5),
            (0.07, 0.22, _A5),
        ],
    ),
    # Grounded descending interval (A5 -> D5)
    "down": (
        "lullaby",
        [
            (0.00, 0.14, _A5),
            (0.08, 0.24, _D5),
        ],
    ),
    # Blooming major triad arpeggio (C5 -> E5 -> G5)
    "open": (
        "celesta",
        [
            (0.00, 0.16, _C5),
            (0.06, 0.18, _E5),
            (0.12, 0.28, _G5),
        ],
    ),
    # Compact inward interval (G5 -> E5)
    "close": (
        "celesta",
        [
            (0.00, 0.12, _G5),
            (0.06, 0.18, _E5),
        ],
    ),
    # Steady warm resonant bell (E5 + A5)
    "hold": (
        "bell",
        [
            (0.00, 0.30, _E5),
            (0.00, 0.30, _A5),
        ],
    ),
    # Airy resolving chime (G5 -> E5 soft)
    "release": (
        "lullaby",
        [
            (0.00, 0.16, _G5),
            (0.09, 0.26, _E5),
        ],
    ),
    # Crisp mid-low marimba/woodblock chime (D5)
    "left": (
        "marimba",
        [
            (0.00, 0.15, _D5),
        ],
    ),
    # Crisp mid-high marimba/woodblock chime (A5)
    "right": (
        "marimba",
        [
            (0.00, 0.15, _A5),
        ],
    ),
    # Calm neutral soft bell (G5)
    "center": (
        "bell",
        [
            (0.00, 0.20, _G5),
        ],
    ),
    # Flowing 3-note shimmer (E5 -> G5 -> B5)
    "circle": (
        "celesta",
        [
            (0.00, 0.14, _E5),
            (0.06, 0.16, _G5),
            (0.12, 0.24, _B5),
        ],
    ),
    # Light playful double sparkle (A5 -> D6)
    "shake": (
        "crystal",
        [
            (0.00, 0.11, _A5),
            (0.06, 0.18, _D6),
        ],
    ),
}

# Built-in named SFX specs for unified cached playback
_BUILTIN_SPECS: dict[str, tuple[str, list[NoteEvent]]] = {
    "stand_alert": ("celesta", _STAND_MELODY),
    "memo_alert": ("celesta", _MEMO_MELODY),
    "break_done": ("celesta", _BREAK_DONE_MELODY),
    "pat_chime": ("celesta", _PAT_MELODY),
    "step_tick": ("celesta", _STEP_TICK_MELODY),
    "phase_primary": ("celesta", _PHASE_BEAT_PRIMARY),
    "phase_secondary": ("celesta", _PHASE_BEAT_SECONDARY),
    "prep_soft": ("celesta", _PREP_TICK_SOFT),
    "prep_go": ("celesta", _PREP_TICK_GO),
    "exercise_complete": ("crystal", _EXERCISE_DONE_MELODY),
}

# ---------------------------------------------------------------------------
# Polyphonic Qt QSoundEffect cache + winsound fallback
# ---------------------------------------------------------------------------
_SFX_CACHE_DIR = Path(tempfile.gettempdir()) / "petclock_sfx_v3"
_SFX_CACHE_LOCK = threading.Lock()
_WAV_PATH_CACHE: dict[str, Path] = {}

# Module-level QSoundEffect ring buffers (3 slots per cue key -> true polyphony, never GC'd)
_QT_APP_ID: int = 0
_QT_EFFECT_POOLS: dict[str, list[Any]] = {}
_QT_EFFECT_CURSOR: dict[str, int] = {}
_POOL_SLOTS_PER_KEY = 3


def _clamp_vol(volume: float) -> float:
    return max(0.0, min(1.0, float(volume)))


def synthesize_cue_wav(cue_sound: str, is_new_rep: bool = False, volume: float = 1.0) -> bytes:
    """Synthesize WAV bytes for a semantic exercise cue (also useful for inspection/tests)."""
    spec = EXERCISE_CUE_SPECS.get(cue_sound)
    if spec is not None:
        timbre, notes = spec
        return _synthesize_music_box(notes, volume=volume, timbre=timbre)
    melody = _PHASE_BEAT_PRIMARY if is_new_rep else _PHASE_BEAT_SECONDARY
    return _synthesize_music_box(melody, volume=volume, timbre="celesta")


def synthesize_reminder_wav(
    cue_key: str,
    style: str | None = None,
    volume: float = 1.0,
) -> bytes:
    """Synthesize WAV bytes for a cute reminder/popup cue in the given style."""
    st = normalize_sound_style(style or _ACTIVE_SOUND_STYLE)
    pack = CUTE_STYLE_SPECS.get(st) or CUTE_STYLE_SPECS[DEFAULT_SOUND_STYLE]
    tones = pack.get(cue_key) or CUTE_STYLE_SPECS[DEFAULT_SOUND_STYLE].get(cue_key)
    if not tones:
        tones = CUTE_STYLE_SPECS[DEFAULT_SOUND_STYLE]["popup_chime"]
    return _synthesize_cute_tones(tones, volume=volume)


def _normalize_pet_mood(mood: str | None) -> str:
    m = (mood or "pat").strip().lower()
    if m in _VALID_PET_MOODS:
        return m
    return "pat"


def _resolve_pet_spec_key(mood: str, variant: int) -> str:
    m = _normalize_pet_mood(mood)
    if m == "bliss":
        return "bliss"
    if m == "dizzy":
        return "dizzy"
    idx = int(variant) % PET_PAT_VARIANTS
    return f"pat_{idx}"


def synthesize_pet_pat_wav(
    pet_style: str,
    mood: str = "pat",
    variant: int = 0,
    style: str | None = None,
    volume: float = 1.0,
) -> bytes:
    """Synthesize WAV bytes for a species-specific pet pat/bliss/dizzy reaction.

    For ``pet_style == "custom"`` (or unknown style), cleanly delegates to the
    active ``reminder_sound_style`` cute chime (``pat_chime`` or ``dizzy_chime``).
    """
    m = _normalize_pet_mood(mood)
    ps = (pet_style or "").strip().lower()
    pack = PET_SOUND_SPECS.get(ps)
    if pack is None:
        cue_key = "dizzy_chime" if m == "dizzy" else "pat_chime"
        return synthesize_reminder_wav(cue_key, style=style, volume=volume)

    spec_key = _resolve_pet_spec_key(m, variant)
    tones = pack.get(spec_key) or pack["pat_0"]
    return _synthesize_pet_tones(tones, volume=volume)


def _ensure_cached_pet_wav(cache_key: str, tones: list[PetTone]) -> Path | None:
    """Ensure a unity-gain species petting 44.1 kHz WAV exists in cache and return its Path."""
    existing = _WAV_PATH_CACHE.get(cache_key)
    if existing is not None and existing.exists():
        return existing

    with _SFX_CACHE_LOCK:
        existing = _WAV_PATH_CACHE.get(cache_key)
        if existing is not None and existing.exists():
            return existing
        wav_bytes = _synthesize_pet_tones(tones, volume=1.0)
        return _write_cached_wav_bytes(cache_key, wav_bytes)


def _play_pet_spec(
    pet_style: str,
    mood: str,
    volume: float,
    variant: int | None = None,
    style: str | None = None,
) -> None:
    vol = _clamp_vol(volume)
    if vol <= 0.001:
        return

    m = _normalize_pet_mood(mood)
    ps = (pet_style or "").strip().lower()
    pack = PET_SOUND_SPECS.get(ps)
    if pack is None:
        cue_key = "dizzy_chime" if m == "dizzy" else "pat_chime"
        _play_cute_spec(cue_key, vol, style=style)
        return

    if m == "pat":
        if variant is None:
            with _SFX_CACHE_LOCK:
                idx = _PET_PAT_VARIANT_CURSOR.get(ps, 0) % PET_PAT_VARIANTS
                _PET_PAT_VARIANT_CURSOR[ps] = (idx + 1) % PET_PAT_VARIANTS
        else:
            idx = int(variant) % PET_PAT_VARIANTS
        spec_key = f"pat_{idx}"
    elif m == "bliss":
        spec_key = "bliss"
    else:
        spec_key = "dizzy"

    tones = pack.get(spec_key) or pack["pat_0"]
    cache_key = f"pet_{ps}_{spec_key}"
    wav_path = _ensure_cached_pet_wav(cache_key, tones)
    if wav_path is not None and _try_play_qt_sound_effect(cache_key, wav_path, vol):
        return

    _play_wav_async(_synthesize_pet_tones(tones, volume=vol))


def _write_cached_wav_bytes(cache_key: str, wav_bytes: bytes) -> Path | None:
    try:
        _SFX_CACHE_DIR.mkdir(parents=True, exist_ok=True)
        wav_path = _SFX_CACHE_DIR / f"{cache_key}.wav"
        tmp_path = _SFX_CACHE_DIR / f".{cache_key}.{threading.get_ident()}.tmp"
        tmp_path.write_bytes(wav_bytes)
        tmp_path.replace(wav_path)
        _WAV_PATH_CACHE[cache_key] = wav_path
        return wav_path
    except OSError:
        return None


def _ensure_cached_wav(cache_key: str, timbre: str, notes: list[NoteEvent]) -> Path | None:
    """Ensure a unity-gain WAV exists in the temp cache directory and return its Path."""
    existing = _WAV_PATH_CACHE.get(cache_key)
    if existing is not None and existing.exists():
        return existing

    with _SFX_CACHE_LOCK:
        existing = _WAV_PATH_CACHE.get(cache_key)
        if existing is not None and existing.exists():
            return existing
        wav_bytes = _synthesize_music_box(notes, volume=1.0, timbre=timbre)
        return _write_cached_wav_bytes(cache_key, wav_bytes)


def _ensure_cached_cute_wav(cache_key: str, tones: list[CuteTone]) -> Path | None:
    """Ensure a unity-gain cute 44.1 kHz WAV exists in the temp cache and return its Path."""
    existing = _WAV_PATH_CACHE.get(cache_key)
    if existing is not None and existing.exists():
        return existing

    with _SFX_CACHE_LOCK:
        existing = _WAV_PATH_CACHE.get(cache_key)
        if existing is not None and existing.exists():
            return existing
        wav_bytes = _synthesize_cute_tones(tones, volume=1.0)
        return _write_cached_wav_bytes(cache_key, wav_bytes)


def _try_play_qt_sound_effect(cache_key: str, wav_path: Path, volume: float) -> bool:
    """Attempt polyphonic playback via PyQt6 QSoundEffect on the Qt main thread."""
    global _QT_APP_ID

    try:
        from PyQt6.QtCore import QCoreApplication, QThread, QUrl
        from PyQt6.QtMultimedia import QMediaDevices, QSoundEffect
    except Exception:  # noqa: BLE001
        return False

    app = QCoreApplication.instance()
    if app is None:
        return False

    # Only touch QSoundEffect from the Qt main thread
    if QThread.currentThread() is not app.thread():
        return False

    try:
        if not QMediaDevices.audioOutputs():
            return False
    except Exception:  # noqa: BLE001
        return False

    app_id = id(app)
    if _QT_APP_ID != app_id:
        _QT_EFFECT_POOLS.clear()
        _QT_EFFECT_CURSOR.clear()
        _QT_APP_ID = app_id

    try:
        pool = _QT_EFFECT_POOLS.get(cache_key)
        if not pool:
            url = QUrl.fromLocalFile(str(wav_path))
            pool = []
            for _ in range(_POOL_SLOTS_PER_KEY):
                eff = QSoundEffect()
                eff.setLoopCount(1)
                eff.setSource(url)
                pool.append(eff)
            _QT_EFFECT_POOLS[cache_key] = pool
            _QT_EFFECT_CURSOR[cache_key] = 0

        cursor = _QT_EFFECT_CURSOR.get(cache_key, 0) % len(pool)
        _QT_EFFECT_CURSOR[cache_key] = (cursor + 1) % len(pool)
        eff = pool[cursor]
        if eff.status() == QSoundEffect.Status.Error:
            return False
        eff.setVolume(_clamp_vol(volume))
        eff.play()
        return True
    except Exception:  # noqa: BLE001
        return False


def _play_wav_async(wav_bytes: bytes) -> None:
    if winsound is None:
        return

    def _worker() -> None:
        try:
            winsound.PlaySound(
                wav_bytes,
                winsound.SND_MEMORY | winsound.SND_NODEFAULT,
            )
        except RuntimeError:
            pass

    threading.Thread(target=_worker, daemon=True).start()


def _play_named_spec(cache_key: str, timbre: str, notes: list[NoteEvent], volume: float) -> None:
    vol = _clamp_vol(volume)
    if vol <= 0.001:
        return

    wav_path = _ensure_cached_wav(cache_key, timbre, notes)
    if wav_path is not None and _try_play_qt_sound_effect(cache_key, wav_path, vol):
        return

    # Graceful fallback when running outside Qt event loop or without Qt audio
    _play_wav_async(_synthesize_music_box(notes, volume=vol, timbre=timbre))


def _play_cute_spec(cue_key: str, volume: float, style: str | None = None) -> None:
    vol = _clamp_vol(volume)
    if vol <= 0.001:
        return

    st = normalize_sound_style(style or _ACTIVE_SOUND_STYLE)
    pack = CUTE_STYLE_SPECS.get(st) or CUTE_STYLE_SPECS[DEFAULT_SOUND_STYLE]
    tones = pack.get(cue_key) or CUTE_STYLE_SPECS[DEFAULT_SOUND_STYLE].get(cue_key)
    if not tones:
        tones = CUTE_STYLE_SPECS[DEFAULT_SOUND_STYLE]["popup_chime"]

    cache_key = f"cute_{st}_{cue_key}"
    wav_path = _ensure_cached_cute_wav(cache_key, tones)
    if wav_path is not None and _try_play_qt_sound_effect(cache_key, wav_path, vol):
        return

    _play_wav_async(_synthesize_cute_tones(tones, volume=vol))


# ---------------------------------------------------------------------------
# Public API (100% backwards-compatible + cute reminder sound packs)
# ---------------------------------------------------------------------------
def play_stand_alert(volume: float = 0.75, style: str | None = None) -> None:
    _play_cute_spec("stand_alert", volume, style=style)


def play_memo_alert(
    volume: float = 0.75,
    style: str | None = None,
    category: str = "",
) -> None:
    if category == "健康":
        cue_key = "memo_health"
    elif category == "会议":
        cue_key = "memo_meeting"
    else:
        cue_key = "memo_alert"
    _play_cute_spec(cue_key, volume, style=style)


def play_break_done(volume: float = 0.70, style: str | None = None) -> None:
    _play_cute_spec("break_done", volume, style=style)


def play_pet_pat_sound(
    pet_style: str | None = None,
    volume: float = 0.68,
    mood: str = "pat",
    variant: int | None = None,
    style: str | None = None,
) -> None:
    """Play an adorable species-specific petting, bliss rub, or dizzy reaction sound.

    Auto-cycles through 3 playful variations per species for ``mood="pat"`` when
    ``variant`` is ``None``. Passing ``pet_style=None`` or ``"custom"`` delegates
    cleanly to the active ``reminder_sound_style`` chime.
    """
    _play_pet_spec(pet_style or "custom", mood, volume, variant=variant, style=style)


def play_pat_chime(
    volume: float = 0.48,
    style: str | None = None,
    pet_style: str | None = None,
    mood: str = "pat",
    variant: int | None = None,
) -> None:
    if pet_style:
        _play_pet_spec(pet_style, mood, volume, variant=variant, style=style)
        return
    _play_cute_spec("pat_chime", volume, style=style)


def play_popup_chime(
    volume: float = 0.45,
    style: str | None = None,
    force: bool = False,
) -> None:
    """Soft cute bubble/chime pop when casual reminder or status bubbles appear."""
    global _LAST_POPUP_PLAY_MONO
    now = time.monotonic()
    if not force and (now - _LAST_POPUP_PLAY_MONO) < _POPUP_DEBOUNCE_SEC:
        return
    _LAST_POPUP_PLAY_MONO = now
    _play_cute_spec("popup_chime", volume, style=style)


def play_stand_done(volume: float = 0.68, style: str | None = None) -> None:
    """Cheerful cute reward chime when checking off a stand-up reminder."""
    _play_cute_spec("stand_done", volume, style=style)


def play_rest_start(volume: float = 0.58, style: str | None = None) -> None:
    """Cozy gentle nap chime when entering break or auto away-rest."""
    _play_cute_spec("rest_start", volume, style=style)


def play_snooze_pout(volume: float = 0.58, style: str | None = None) -> None:
    """Adorable soft pout chirp when snoozing a reminder."""
    _play_cute_spec("snooze_pout", volume, style=style)


def play_dizzy_chime(
    volume: float = 0.62,
    style: str | None = None,
    pet_style: str | None = None,
) -> None:
    """Playful wobbly swirl chirp for rapid-poke dizzy reaction."""
    if pet_style:
        _play_pet_spec(pet_style, "dizzy", volume, style=style)
        return
    _play_cute_spec("dizzy_chime", volume, style=style)


def play_exercise_step_tick(volume: float = 0.38) -> None:
    timbre, notes = _BUILTIN_SPECS["step_tick"]
    _play_named_spec("step_tick", timbre, notes, volume)


def play_exercise_phase_beat(is_new_rep: bool = False, volume: float = 0.28) -> None:
    """Subtle dual-tone beat chime marking a rhythm phase transition."""
    key = "phase_primary" if is_new_rep else "phase_secondary"
    timbre, notes = _BUILTIN_SPECS[key]
    _play_named_spec(key, timbre, notes, volume)


def play_prep_tick(final_go: bool = False, volume: float = 0.30) -> None:
    """Soft countdown tick during the 3-2-1 prep posture buffer."""
    key = "prep_go" if final_go else "prep_soft"
    timbre, notes = _BUILTIN_SPECS[key]
    _play_named_spec(key, timbre, notes, volume)


def play_exercise_complete(volume: float = 0.72) -> None:
    timbre, notes = _BUILTIN_SPECS["exercise_complete"]
    _play_named_spec("exercise_complete", timbre, notes, volume)


def play_exercise_cue(
    cue_sound: str,
    is_new_rep: bool = False,
    volume: float = 0.75,
) -> None:
    """Play a distinct semantic audio cue for an exercise phase transition."""
    spec = EXERCISE_CUE_SPECS.get(cue_sound)
    if spec is None:
        play_exercise_phase_beat(is_new_rep=is_new_rep, volume=min(1.0, volume * 0.45))
        return

    timbre, notes = spec
    vol = _clamp_vol(volume)
    # Give eyes_open crisp clarity and gently accentuate new reps on non-lullaby cues
    if cue_sound == "eyes_open":
        vol = min(1.0, vol * 1.05)
    elif cue_sound == "eyes_close":
        vol = vol * 0.82
    elif is_new_rep and cue_sound not in ("release", "exhale"):
        vol = min(1.0, vol * 1.06)

    _play_named_spec(f"cue_{cue_sound}", timbre, notes, vol)
