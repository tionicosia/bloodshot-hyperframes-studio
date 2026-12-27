#!/usr/bin/env python3
"""
Build the complete 30.0s 48 kHz stereo master soundtrack for the Rice Cooker Physics video:
  1. Indonesian Neural Voice Over (edge-tts id-ID-ArdiNeural), timed precisely to the 5 script scenes
  2. Luxury ambient backing track (110 BPM warm Rhodes/pad chord progression) + gentle boil/steam foley
  3. Bloodshot synthesized mechanical SFX track (Cook click, Curie magnet *CETEK!*, warm chimes)
  4. Automatic music ducking under VO + clean loudness mastering
"""

import asyncio
import math
import os
import random
import struct
import subprocess
import sys
import wave
from pathlib import Path

import edge_tts

SR = 48000
DURATION = 30.0
TOTAL_SAMPLES = int(SR * DURATION)

VOICE = os.environ.get("VO_VOICE", "id-ID-ArdiNeural")
RATE = os.environ.get("VO_RATE", "+0%")

SEGMENTS = [
    # (id, start_s, max_slot_s, text)
    (
        "s0",
        0.25,
        4.05,
        "Pernah penasaran, gimana rice cooker tahu persis kapan nasi sudah matang?",
    ),
    (
        "s1",
        4.60,
        6.75,
        "Saat tombol ditekan, pemanas mendidihkan air hingga seratus derajat Celsius. Selama air masih ada, suhu terkunci di seratus derajat sementara beras menyerap air dan mengembang.",
    ),
    (
        "s2",
        11.65,
        6.70,
        "Begitu seluruh air terserap dan menguap, tak ada lagi yang menahan panas. Seketika, suhu dasar panci melonjak melewati seratus derajat.",
    ),
    (
        "s3",
        18.65,
        6.65,
        "Di sinilah rahasianya: magnet khusus di bawah panci kehilangan daya tariknya saat melewati suhu batas. Pegas langsung mendorong sakelar naik ke mode hangat.",
    ),
    (
        "s4",
        25.60,
        4.15,
        "Tanpa timer, tanpa chip rumit, hanya fisika sederhana yang membuat nasimu selalu matang sempurna.",
    ),
]


async def synth_vo(work_dir: Path) -> list[tuple[str, float, float, Path]]:
    out = []
    for seg_id, start_s, max_slot, text in SEGMENTS:
        mp3_path = work_dir / f"{seg_id}.mp3"
        comm = edge_tts.Communicate(text=text, voice=VOICE, rate=RATE)
        await comm.save(str(mp3_path))
        out.append((seg_id, start_s, max_slot, mp3_path))
    return out


def probe_duration(path: Path) -> float:
    raw = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        text=True,
    ).strip()
    return float(raw)


def read_wav_stereo_f32(path: Path) -> tuple[list[float], list[float]]:
    with wave.open(str(path), "rb") as wf:
        assert wf.getnchannels() == 2, f"Expected stereo wav: {path}"
        assert wf.getframerate() == SR, f"Expected {SR}Hz wav: {path}"
        n = wf.getnframes()
        raw = wf.readframes(n)
    samples = struct.unpack(f"<{n * 2}h", raw)
    left = [samples[i] / 32768.0 for i in range(0, len(samples), 2)]
    right = [samples[i] / 32768.0 for i in range(1, len(samples), 2)]
    return left, right


def write_wav_stereo_i16(path: Path, left: list[float], right: list[float]) -> None:
    n = min(len(left), len(right))
    buf = bytearray(n * 4)
    for i in range(n):
        l = max(-0.98, min(0.98, left[i]))
        r = max(-0.98, min(0.98, right[i]))
        struct.pack_into("<hh", buf, i * 4, int(l * 32767.0), int(r * 32767.0))
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(buf)


def build_backing_and_foley() -> tuple[list[float], list[float]]:
    """Synthesize warm minimal ambient Rhodes/pad backing track + gentle simmer & steam foley."""
    left = [0.0] * TOTAL_SAMPLES
    right = [0.0] * TOTAL_SAMPLES

    # Warm editorial chord progression (Dm9 -> Bbmaj7 -> Fmaj7 -> Csus2 -> Dm9 -> Bbmaj7 -> Csus2 -> Dadd9)
    chords = [
        (0.0, 4.35, [146.83, 220.00, 261.63, 329.63, 349.23]),   # Dm9
        (4.35, 8.0, [116.54, 174.61, 220.00, 293.66, 349.23]),   # Bbmaj7
        (8.0, 11.5, [174.61, 220.00, 261.63, 329.63, 392.00]),   # Fmaj9
        (11.5, 15.0, [130.81, 196.00, 261.63, 293.66, 392.00]),  # Csus2
        (15.0, 18.5, [146.83, 220.00, 261.63, 329.63, 349.23]),  # Dm9
        (18.5, 21.2, [116.54, 174.61, 220.00, 293.66, 349.23]),  # Bbmaj7 (tension)
        (21.2, 25.5, [174.61, 220.00, 261.63, 329.63, 392.00]),  # Fmaj9 (warm release)
        (25.5, 30.0, [146.83, 220.00, 293.66, 369.99, 440.00]),  # Dmaj9 (bright warm outro)
    ]

    two_pi = 2.0 * math.pi
    for c_start, c_end, freqs in chords:
        i0 = int(c_start * SR)
        i1 = min(TOTAL_SAMPLES, int(c_end * SR))
        dur = c_end - c_start
        for idx in range(i0, i1):
            lt = (idx - i0) / SR
            # Smooth attack & release envelope
            env_in = min(1.0, lt / 0.45)
            env_out = min(1.0, max(0.0, (dur - lt) / 0.55))
            env = env_in * env_out
            # Subtle warm pulse at 110 BPM (1.833 Hz)
            pulse = 0.88 + 0.12 * math.sin(two_pi * 0.9166 * (idx / SR))
            val_l = 0.0
            val_r = 0.0
            for k, f in enumerate(freqs):
                ph = two_pi * f * (idx / SR)
                # Warm fundamental + gentle 2nd harmonic
                tone = math.sin(ph) * 0.78 + math.sin(2.0 * ph) * 0.14
                # Soft stereo spread
                pan = -0.35 + 0.70 * (k / max(1, len(freqs) - 1))
                gl = math.cos((pan + 1.0) * math.pi * 0.25)
                gr = math.sin((pan + 1.0) * math.pi * 0.25)
                val_l += tone * gl
                val_r += tone * gr
            scale = 0.036 * env * pulse
            left[idx] += val_l * scale
            right[idx] += val_r * scale

    # Soft Rhodes-like arpeggio plucks on quiet beats
    plucks = [
        (0.5, 587.33, -0.2), (1.6, 659.25, 0.2), (2.7, 523.25, -0.1),
        (5.1, 587.33, 0.15), (7.2, 659.25, -0.15), (9.4, 523.25, 0.2),
        (12.8, 587.33, -0.2), (15.6, 659.25, 0.2), (17.4, 783.99, -0.1),
        (22.2, 659.25, -0.15), (23.8, 587.33, 0.15), (26.4, 739.99, 0.0),
    ]
    for p_t, freq, pan in plucks:
        i0 = int(p_t * SR)
        i1 = min(TOTAL_SAMPLES, i0 + int(1.1 * SR))
        gl = math.cos((pan + 1.0) * math.pi * 0.25)
        gr = math.sin((pan + 1.0) * math.pi * 0.25)
        for idx in range(i0, i1):
            lt = (idx - i0) / SR
            env = min(1.0, lt / 0.012) * math.exp(-lt * 4.2)
            s = (math.sin(two_pi * freq * lt) + 0.25 * math.sin(two_pi * freq * 2.0 * lt) * math.exp(-lt * 8.0)) * 0.045 * env
            left[idx] += s * gl
            right[idx] += s * gr

    # Gentle water simmer foley (5.0s - 12.2s) and soft steam release (25.5s - 29.4s)
    rng = random.Random(42)
    lp_l = 0.0
    lp_r = 0.0
    for idx in range(TOTAL_SAMPLES):
        t = idx / SR
        w_l = rng.uniform(-1.0, 1.0)
        w_r = rng.uniform(-1.0, 1.0)
        # 1-pole lowpass (~900 Hz) for soft, non-harsh noise texture
        alpha = 0.11
        lp_l = lp_l + alpha * (w_l - lp_l)
        lp_r = lp_r + alpha * (w_r - lp_r)

        simmer_env = 0.0
        if 4.8 <= t <= 12.6:
            simmer_env = min(1.0, (t - 4.8) / 1.2) * min(1.0, (12.6 - t) / 1.4)
            # Subtle organic bubble modulation
            simmer_env *= 0.72 + 0.28 * math.sin(two_pi * 3.1 * t) * math.sin(two_pi * 7.3 * t)

        steam_env = 0.0
        if 25.5 <= t <= 29.6:
            steam_env = min(1.0, (t - 25.5) / 0.45) * min(1.0, (29.6 - t) / 1.8)

        gain = simmer_env * 0.022 + steam_env * 0.030
        if gain > 0.0:
            left[idx] += lp_l * gain
            right[idx] += lp_r * gain

    return left, right


def build_mechanical_sfx() -> tuple[list[float], list[float]]:
    """Synthesize precision mechanical & thermal SFX (Cook click, risers, Curie magnet CETEK snap, chimes)."""
    left = [0.0] * TOTAL_SAMPLES
    right = [0.0] * TOTAL_SAMPLES
    two_pi = 2.0 * math.pi

    def add_tick(hit_s: float, freq: float, pan: float, db: float, decay: float = 18.0) -> None:
        amp = 10.0 ** (db / 20.0)
        gl = math.cos((pan + 1.0) * math.pi * 0.25)
        gr = math.sin((pan + 1.0) * math.pi * 0.25)
        i0 = int(hit_s * SR)
        i1 = min(TOTAL_SAMPLES, i0 + int(0.45 * SR))
        for idx in range(i0, i1):
            lt = (idx - i0) / SR
            env = min(1.0, lt / 0.002) * math.exp(-lt * decay)
            s = (math.sin(two_pi * freq * lt) + 0.35 * math.sin(two_pi * freq * 2.02 * lt) * math.exp(-lt * 30.0)) * amp * env
            left[idx] += s * gl
            right[idx] += s * gr

    def add_riser(end_s: float, dur_s: float, db: float, f0: float = 180.0, f1: float = 640.0) -> None:
        amp = 10.0 ** (db / 20.0)
        i0 = max(0, int((end_s - dur_s) * SR))
        i1 = min(TOTAL_SAMPLES, int(end_s * SR))
        phase = 0.0
        for idx in range(i0, i1):
            u = (idx - i0) / max(1, (i1 - i0))
            f = f0 + (f1 - f0) * (u * u)
            phase += two_pi * f / SR
            env = (u * u) * min(1.0, (1.0 - u) * 18.0)
            s = math.sin(phase) * amp * env
            left[idx] += s * 0.7
            right[idx] += s * 0.7

    # 0.15s: Subtle studio intro tone
    add_tick(0.15, 293.66, 0.0, -18.0, 8.0)

    # 4.35s: Mechanical COOK switch press (*KLIK!*)
    add_riser(4.35, 0.24, -22.0)
    add_tick(4.35, 260.0, -0.15, -9.0, 28.0)
    add_tick(4.365, 920.0, -0.15, -12.0, 42.0)

    # 6.5s - 10.5s: Subtle thermal lock ticks at 100C
    add_tick(6.50, 440.0, 0.15, -21.0, 14.0)
    add_tick(8.50, 440.0, 0.15, -21.0, 14.0)
    add_tick(10.50, 440.0, 0.15, -21.0, 14.0)

    # 11.5s - 18.5s: Water gone -> rising thermal tension
    add_riser(12.20, 0.45, -20.0, 220.0, 520.0)
    add_tick(12.20, 523.25, 0.20, -15.0, 12.0)
    add_tick(14.50, 587.33, 0.20, -16.0, 12.0)
    add_tick(16.80, 659.25, 0.20, -15.0, 12.0)

    # 18.5s: Curie-point close-up cue
    add_riser(18.60, 0.30, -21.0, 200.0, 500.0)
    add_tick(18.60, 493.88, -0.10, -16.0, 14.0)

    # 21.20s: ICONIC mechanical spring-magnet *CETEK / CLACK!*
    add_riser(21.20, 0.35, -18.0, 240.0, 760.0)
    add_tick(21.20, 190.0, 0.0, -5.5, 34.0)
    add_tick(21.208, 1120.0, 0.0, -6.5, 48.0)
    add_tick(21.23, 1680.0, 0.05, -10.0, 40.0)
    # Warm mode shimmer chime
    add_tick(21.48, 587.33, -0.15, -13.0, 7.0)
    add_tick(21.62, 880.00, 0.15, -13.0, 6.5)

    # 25.5s: Lid opens + warm resolution triad
    add_tick(25.55, 440.00, -0.20, -14.0, 6.0)
    add_tick(25.70, 554.37, 0.0, -14.0, 6.0)
    add_tick(25.85, 659.25, 0.20, -13.0, 5.5)
    add_tick(28.80, 880.00, 0.0, -17.0, 5.0)

    return left, right


def main() -> None:
    if len(sys.argv) not in (2, 3):
        print("usage: build_rice_cooker_audio.py [bloodshot_sfx.wav] <output_master.wav>", file=sys.stderr)
        sys.exit(2)

    if len(sys.argv) == 3:
        sfx_wav = Path(sys.argv[1])
        out_wav = Path(sys.argv[2])
    else:
        sfx_wav = None
        out_wav = Path(sys.argv[1])

    work_dir = out_wav.parent / ".audio_tmp"
    work_dir.mkdir(parents=True, exist_ok=True)

    print("Generating Indonesian studio Voice Over (gTTS id)...")
    vo_files = synth_vo(work_dir)

    # Build stereo VO track + smooth ducking envelope
    vo_l = [0.0] * TOTAL_SAMPLES
    vo_r = [0.0] * TOTAL_SAMPLES
    duck = [1.0] * TOTAL_SAMPLES

    for seg_id, start_s, max_slot, mp3_path in vo_files:
        raw_dur = probe_duration(mp3_path)
        tempo = 1.0
        if raw_dur > max_slot:
            tempo = min(1.30, raw_dur / max_slot)
        seg_wav = work_dir / f"{seg_id}_48k.wav"
        af = (
            f"atempo={tempo:.4f},"
            "highpass=f=85,"
            "equalizer=f=220:t=q:w=1.2:g=2.0,"
            "equalizer=f=3200:t=q:w=1.4:g=2.5,"
            "acompressor=threshold=-18dB:ratio=2.5:attack=10:release=120"
        )
        subprocess.check_call(
            [
                "ffmpeg", "-y", "-v", "error",
                "-i", str(mp3_path),
                "-af", af,
                "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le",
                str(seg_wav),
            ]
        )
        sl, sr = read_wav_stereo_f32(seg_wav)
        actual_dur = len(sl) / SR
        print(f"  {seg_id}: start={start_s:.2f}s dur={actual_dur:.2f}s (raw={raw_dur:.2f}s, tempo={tempo:.2f}x)")

        offset = int(start_s * SR)
        for i in range(len(sl)):
            pos = offset + i
            if pos >= TOTAL_SAMPLES:
                break
            vo_l[pos] += sl[i] * 0.92
            vo_r[pos] += sr[i] * 0.92
            duck[pos] = 0.42

    # Smooth ducking envelope (~120 ms)
    smooth_duck = [1.0] * TOTAL_SAMPLES
    cur = 1.0
    a_down = 1.0 / (0.06 * SR)
    a_up = 1.0 / (0.22 * SR)
    for i in range(TOTAL_SAMPLES):
        target = duck[i]
        cur += (target - cur) * (a_down if target < cur else a_up)
        smooth_duck[i] = cur

    print("Synthesizing ambient backing track + boil/steam foley...")
    bg_l, bg_r = build_backing_and_foley()

    if sfx_wav is not None and sfx_wav.exists():
        print(f"Loading Bloodshot mechanical SFX from {sfx_wav}...")
        sfx_l, sfx_r = read_wav_stereo_f32(sfx_wav)
    else:
        print("Synthesizing precision mechanical SFX...")
        sfx_l, sfx_r = build_mechanical_sfx()

    # Mix all 3 layers cleanly
    mix_l = [0.0] * TOTAL_SAMPLES
    mix_r = [0.0] * TOTAL_SAMPLES
    for i in range(TOTAL_SAMPLES):
        sl = sfx_l[i] if i < len(sfx_l) else 0.0
        sr = sfx_r[i] if i < len(sfx_r) else 0.0
        # Gentle fade out on last 0.6s
        fade_end = 1.0 if i < TOTAL_SAMPLES - int(0.6 * SR) else (TOTAL_SAMPLES - i) / (0.6 * SR)
        mix_l[i] = (vo_l[i] + bg_l[i] * smooth_duck[i] + sl * 0.72) * fade_end
        mix_r[i] = (vo_r[i] + bg_r[i] * smooth_duck[i] + sr * 0.72) * fade_end

    raw_mix = work_dir / "raw_mix.wav"
    write_wav_stereo_i16(raw_mix, mix_l, mix_r)

    # Final studio loudness & true-peak limiter (-16 LUFS, -1.5 dBTP)
    subprocess.check_call(
        [
            "ffmpeg", "-y", "-v", "error",
            "-i", str(raw_mix),
            "-af", "loudnorm=I=-16:TP=-1.5:LRA=9",
            "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le",
            str(out_wav),
        ]
    )
    print(f"Master audio ready: {out_wav} ({probe_duration(out_wav):.2f}s)")


if __name__ == "__main__":
    main()
