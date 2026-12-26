#!/usr/bin/env python3
"""Measure within-note F0 stability for the five sustained Kuroki vowels.

This is a diagnostic, not a perceptual quality metric. It uses windowed
autocorrelation and reports cents relative to the MIDI target.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import wave
from pathlib import Path

import numpy as np

NOTES = [
    ("a", 60, 2.4, 1.2),
    ("e", 62, 3.6, 1.2),
    ("i", 64, 4.8, 1.2),
    ("o", 65, 6.0, 1.2),
    ("u", 67, 7.2, 1.2),
]


def read_wav(path: Path):
    with wave.open(str(path), "rb") as w:
        if w.getsampwidth() != 2:
            raise ValueError(f"{path}: expected 16-bit PCM")
        channels, rate = w.getnchannels(), w.getframerate()
        raw = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2")
    if channels > 1:
        raw = raw.reshape(-1, channels).astype(np.float64).mean(axis=1)
    else:
        raw = raw.astype(np.float64)
    return raw / 32768.0, rate


def frame_f0(frame: np.ndarray, rate: int) -> float | None:
    frame = frame * np.hanning(len(frame))
    rms = math.sqrt(float(np.mean(frame * frame)))
    if rms < 0.003:
        return None
    nfft = 1 << (2 * len(frame) - 1).bit_length()
    spectrum = np.fft.rfft(frame, n=nfft)
    ac = np.fft.irfft(spectrum * np.conj(spectrum), n=nfft)[:len(frame)]
    min_lag = max(1, int(rate / 650))
    max_lag = min(len(ac) - 2, int(rate / 170))
    region = ac[min_lag:max_lag + 1]
    if len(region) == 0:
        return None
    lag = min_lag + int(np.argmax(region))
    # Parabolic interpolation around the autocorrelation peak.
    if 1 <= lag < len(ac) - 1:
        a, b, c = ac[lag - 1], ac[lag], ac[lag + 1]
        denom = a - 2 * b + c
        if abs(denom) > 1e-12:
            lag += 0.5 * (a - c) / denom
    return rate / lag if lag > 0 else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("wav", type=Path)
    ap.add_argument("--steps-pitch", type=int, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    samples, rate = read_wav(args.wav)
    frame_len, hop = int(rate * 0.04), int(rate * 0.01)
    rows = []
    for lyric, midi, start, duration in NOTES:
        # Ignore note attacks/releases; assess the central half of the vowel.
        left = int((start + duration * 0.25) * rate)
        right = int((start + duration * 0.75) * rate)
        f0s, times = [], []
        for pos in range(left, max(left, right - frame_len), hop):
            f0 = frame_f0(samples[pos:pos + frame_len], rate)
            if f0 is not None:
                f0s.append(f0)
                times.append((pos + frame_len / 2) / rate)
        target = 440.0 * (2 ** ((midi - 69) / 12))
        if not f0s:
            rows.append(dict(steps_pitch=args.steps_pitch, vowel=lyric, midi=midi,
                             target_hz=target, voiced_fraction=0.0, median_hz=None,
                             median_error_cents=None, p10_cents=None, p90_cents=None,
                             spread_p90_p10_cents=None, std_cents=None, drift_cents_per_s=None))
            continue
        cents = 1200 * np.log2(np.asarray(f0s) / target)
        slope = float(np.polyfit(times, cents, 1)[0]) if len(cents) > 1 else 0.0
        total_frames = max(1, math.ceil((right - left - frame_len) / hop))
        rows.append(dict(
            steps_pitch=args.steps_pitch, vowel=lyric, midi=midi, target_hz=round(target, 3),
            voiced_fraction=round(len(f0s) / total_frames, 3),
            median_hz=round(float(np.median(f0s)), 3),
            median_error_cents=round(float(np.median(cents)), 2),
            p10_cents=round(float(np.percentile(cents, 10)), 2),
            p90_cents=round(float(np.percentile(cents, 90)), 2),
            spread_p90_p10_cents=round(float(np.percentile(cents, 90) - np.percentile(cents, 10)), 2),
            std_cents=round(float(np.std(cents)), 2),
            drift_cents_per_s=round(slope, 2),
        ))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    payload = {"wav": str(args.wav), "steps_pitch": args.steps_pitch,
               "method": "40ms Hann-window autocorrelation, 10ms hop; central 50% of each vowel",
               "notes": rows}
    args.out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(json.dumps(payload, indent=2))
    if any(r["voiced_fraction"] < 0.7 for r in rows):
        raise SystemExit("Pitch diagnostic incomplete: insufficient voiced frames")


if __name__ == "__main__":
    main()
