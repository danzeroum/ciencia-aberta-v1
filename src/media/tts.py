"""Narração sintética local (Piper, vozes pt-BR CC0) com tempo estimado por palavra.

A síntese é feita frase a frase. Dentro de cada frase, o instante de cada palavra é
estimado pelo tamanho da sua pronúncia (após o léxico) e pelas pausas de pontuação.
Esses tempos sincronizam legendas karaokê e figuras ancoradas em palavras ("@lupa").
"""
from __future__ import annotations

import io
import json
import re
import unicodedata
import wave
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import numpy as np

LEXICON_PATH = Path(__file__).with_name("lexicon.json")
SR = 22050
LEAD, GAP, TAIL = 0.25, 0.38, 0.50      # silêncio no início da cena, entre frases e no fim
WORDS_PER_SEC = 2.5                      # ritmo usado no modo sem voz (--no-tts)
SENTENCE_SPLIT = re.compile(r"(?<=[.!?:;])\s+")


def norm(word: str) -> str:
    """minúsculas, sem acento e sem pontuação: chave para casar âncoras."""
    w = unicodedata.normalize("NFKD", word.lower())
    return re.sub(r"[^a-z0-9]", "", "".join(c for c in w if not unicodedata.combining(c)))


@lru_cache(maxsize=1)
def lexicon() -> dict[str, str]:
    data = json.loads(LEXICON_PATH.read_text(encoding="utf-8"))
    return {k: v for k, v in data.items() if not k.startswith("_")}


def speakable(word: str) -> str:
    core = re.sub(r"^[^\wÀ-ÿ]+|[^\wÀ-ÿ]+$", "", word)
    return word.replace(core, lexicon().get(core, core)) if core else word


def to_tts_text(sentence: str) -> str:
    return " ".join(speakable(w) for w in sentence.split())


@dataclass
class Word:
    text: str           # como aparece na legenda
    start: float        # segundos desde o início da cena
    end: float


@dataclass
class SceneAudio:
    samples: np.ndarray                  # float32 mono, SR Hz
    duration: float
    words: list[Word] = field(default_factory=list)
    sentences: list[tuple[float, float, str]] = field(default_factory=list)


def _weights(words: list[str]) -> list[float]:
    out = []
    for w in words:
        wt = len(norm(speakable(w))) + 1.5
        if w[-1:] in ",;:":
            wt += 3
        elif w[-1:] in ".!?":
            wt += 2
        out.append(wt)
    return out


def _place_words(sentence: str, t0: float, dur: float) -> list[Word]:
    words = sentence.split()
    ws = _weights(words)
    total = sum(ws)
    out, t = [], t0
    for w, wt in zip(words, ws):
        d = dur * wt / total
        out.append(Word(w, t, t + d))
        t += d
    return out


class Narrator:
    def __init__(self, voice: str | None = "faber", length_scale: float = 1.0):
        self.voice_name = voice
        self.length_scale = length_scale
        self._voice = None
        if voice:
            from piper import PiperVoice  # import tardio: só quem gera voz precisa do Piper
            from assets import voice_path
            self._voice = PiperVoice.load(str(voice_path(voice)))

    def _synth(self, text: str) -> np.ndarray:
        if self._voice is None:
            n = len(text.split())
            return np.zeros(int(SR * n / WORDS_PER_SEC * self.length_scale), np.float32)
        from piper import SynthesisConfig
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            self._voice.synthesize_wav(text, w, syn_config=SynthesisConfig(length_scale=self.length_scale))
        buf.seek(0)
        with wave.open(buf) as w:
            raw = w.readframes(w.getnframes())
        audio = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
        return _trim(audio)

    def scene(self, narration: str) -> SceneAudio:
        parts = [np.zeros(int(SR * LEAD), np.float32)]
        t = LEAD
        words, sentences = [], []
        for i, sent in enumerate(s for s in SENTENCE_SPLIT.split(narration.strip()) if s):
            if i:
                parts.append(np.zeros(int(SR * GAP), np.float32))
                t += GAP
            a = self._synth(to_tts_text(sent))
            d = len(a) / SR
            words += _place_words(sent, t, d)
            sentences.append((t, t + d, sent))
            parts.append(a)
            t += d
        parts.append(np.zeros(int(SR * TAIL), np.float32))
        samples = np.concatenate(parts)
        return SceneAudio(samples, len(samples) / SR, words, sentences)


def _trim(a: np.ndarray, thr: float = 0.01) -> np.ndarray:
    idx = np.flatnonzero(np.abs(a) > thr)
    if not len(idx):
        return a
    return a[max(0, idx[0] - int(SR * .03)): idx[-1] + int(SR * .08)]
