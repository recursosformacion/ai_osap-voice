"""Experimental WORLD resynthesis of the Kuroki sustained-vowel diagnostic.
Only for this fixed diagnostic score; not a general singing pitch corrector.
"""
import argparse
import numpy as np
import soundfile as sf
import pyworld as pw

def main():
    p = argparse.ArgumentParser()
    p.add_argument("input")
    p.add_argument("output")
    p.add_argument("--strength", type=float, default=0.75)
    a = p.parse_args()
    if not 0 <= a.strength <= 1:
        p.error("strength must be between 0 and 1")
    x, sr = sf.read(a.input, dtype="float64")
    if x.ndim != 1 or sr < 16000:
        raise ValueError("Expected mono audio at >=16 kHz")
    f0, t = pw.harvest(x, sr, f0_floor=150, f0_ceil=650, frame_period=5.0)
    sp = pw.cheaptrick(x, f0, t, sr)
    ap = pw.d4c(x, f0, t, sr)
    corrected = f0.copy()
    # Restrict correction to central sustained vowels, with soft edges.
    for start, midi in zip((2.4, 3.6, 4.8, 6.0, 7.2), (60, 62, 64, 65, 67)):
        end = start + 1.2
        mask = (t >= start) & (t < end) & (f0 > 0)
        target = 440 * 2 ** ((midi - 69) / 12)
        weight = np.clip(np.minimum((t[mask]-start)/0.12, (end-t[mask])/0.12), 0, 1) * a.strength
        # Reject octave errors and large deviations rather than forcing them.
        delta = 1200 * np.log2(target / f0[mask])
        weight *= np.abs(delta) < 100
        corrected[mask] = f0[mask] * 2 ** (weight * delta / 1200)
    y = pw.synthesize(corrected, sp, ap, sr, frame_period=5.0)
    sf.write(a.output, y, sr, subtype="PCM_16")
if __name__ == "__main__":
    main()
