"""Trilha e efeitos sonoros gerados por código (sem música de terceiros, sem direitos autorais).

- music(): base calma em Dó maior (C–Am–F–G) com pad e arpejo suave, ~96 bpm.
- sfx(): pop, whoosh, click (flash), ding (check).
- mix(): voz + música com 'ducking' (a música baixa enquanto a voz fala) + efeitos.
"""
from __future__ import annotations

import wave

import numpy as np

SR = 44100
NOTE = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
PROGRESSION = [("C", 0), ("A", 1), ("F", 0), ("G", 0)]   # (raiz, menor?)


def _freq(semitones_from_a4: float) -> float:
    return 440.0 * 2 ** (semitones_from_a4 / 12)


def _chord(root: str, minor: int, octave: int) -> list[float]:
    base = NOTE[root] - 9 + (octave - 4) * 12
    return [_freq(base), _freq(base + (3 if minor else 4)), _freq(base + 7)]


def music(duration: float, bpm: float = 96, seed: int = 1) -> np.ndarray:
    n = int(duration * SR)
    t = np.arange(n) / SR
    beat = 60 / bpm
    bar = beat * 4
    out = np.zeros(n, np.float32)
    rng = np.random.default_rng(seed)
    nbars = int(np.ceil(duration / bar)) + 1
    for b in range(nbars):
        root, minor = PROGRESSION[b % 4]
        t0 = b * bar
        i0, i1 = int(t0 * SR), min(n, int((t0 + bar + 0.6) * SR))
        if i0 >= n:
            break
        tt = t[i0:i1] - t0
        env = np.minimum(1, tt / 0.6) * np.minimum(1, np.maximum(0, (bar + 0.6 - tt)) / 0.6)
        pad = np.zeros_like(tt)
        for f in _chord(root, minor, 3) + [_chord(root, minor, 4)[0]]:
            for det in (-0.0025, 0.0025):
                pad += np.sin(2 * np.pi * f * (1 + det) * tt) + 0.25 * np.sin(4 * np.pi * f * (1 + det) * tt)
        out[i0:i1] += (pad * env * 0.035).astype(np.float32)
        # arpejo em colcheias
        notes = _chord(root, minor, 5)
        seq = [0, 1, 2, 1, 0, 2, 1, 2]
        for k in range(8):
            st = t0 + k * beat / 2
            j0 = int(st * SR)
            if j0 >= n:
                break
            j1 = min(n, j0 + int(0.5 * SR))
            tn = t[j0:j1] - st
            f = notes[seq[k]]
            tone = (np.sin(2 * np.pi * f * tn) + 0.3 * np.sin(4 * np.pi * f * tn)) * np.exp(-tn * 7)
            out[j0:j1] += (tone * 0.05 * (0.85 + 0.3 * rng.random())).astype(np.float32)
        # marcação leve: chimbal nos contratempos
        for k in range(4):
            st = t0 + k * beat + beat / 2
            j0 = int(st * SR)
            if j0 >= n:
                break
            j1 = min(n, j0 + int(0.05 * SR))
            noise = rng.standard_normal(j1 - j0) * np.exp(-np.arange(j1 - j0) / SR * 90)
            out[j0:j1] += (np.diff(noise, prepend=0) * 0.012).astype(np.float32)
    fade = np.minimum(1, np.minimum(t / 1.5, np.maximum(0, duration - t) / 2.5))
    return out * fade.astype(np.float32)


def sfx(kind: str) -> np.ndarray:
    if kind == "pop":
        tt = np.arange(int(0.12 * SR)) / SR
        f = 900 * np.exp(-tt * 18) + 300
        return (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 30) * 0.35).astype(np.float32)
    if kind == "whoosh":
        n = int(0.45 * SR)
        tt = np.arange(n) / SR
        noise = np.random.default_rng(3).standard_normal(n)
        env = np.sin(np.pi * tt / tt[-1]) ** 2
        lp = np.convolve(noise, np.ones(30) / 30, mode="same")
        return (lp * env * 0.5).astype(np.float32)
    if kind == "click":
        n = int(0.25 * SR)
        tt = np.arange(n) / SR
        noise = np.random.default_rng(5).standard_normal(n)
        return (noise * np.exp(-tt * 40) * 0.25 + np.sin(2 * np.pi * 2400 * tt) * np.exp(-tt * 60) * 0.2).astype(np.float32)
    if kind == "ding":
        tt = np.arange(int(0.8 * SR)) / SR
        tone = sum(a * np.sin(2 * np.pi * f * tt) for f, a in ((1318.5, .5), (2637, .2), (1975.5, .15)))
        return (tone * np.exp(-tt * 5) * 0.3).astype(np.float32)
    raise ValueError(f"sfx desconhecido: {kind}")


SFX_KINDS = ("pop", "whoosh", "click", "ding")


def resample(x: np.ndarray, sr_in: int) -> np.ndarray:
    n = int(len(x) * SR / sr_in)
    return np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)


def mix(voice: np.ndarray, voice_sr: int, duration: float, events: list[tuple[float, str]],
        with_music: bool = True) -> np.ndarray:
    n = int(duration * SR)
    v = resample(voice, voice_sr)[:n]
    v = np.pad(v, (0, n - len(v)))
    out = v * 1.0
    if with_music:
        m = music(duration)[:n]
        m = np.pad(m, (0, n - len(m)))
        # ducking: envelope de presença da voz
        env = np.convolve(np.abs(v), np.ones(int(SR * .25)) / (SR * .25), mode="same")
        active = np.clip(env / (env.max() + 1e-9) * 8, 0, 1)
        out += m * (1.0 - 0.55 * active)
    for t, kind in events:
        s = sfx(kind)
        i = int(t * SR)
        if 0 <= i < n:
            j = min(n, i + len(s))
            out[i:j] += s[: j - i] * 0.6
    peak = np.abs(out).max() + 1e-9
    return (out / peak * 0.89).astype(np.float32)


def write_wav(path, samples: np.ndarray) -> None:
    pcm = (np.clip(samples, -1, 1) * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
