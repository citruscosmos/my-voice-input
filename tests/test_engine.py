"""実際のモデルで、本体が「本人は通し、他人は捨てる」ことを確かめる。

モデルと音声データはリポジトリに含めないので、場所を渡したときだけ動く。
  VOICE_INPUT_HOME  「voice-input install」で導入した場所
  VOICE_DATA        JTubeSpeech-ASV の test フォルダ（利用条件は配布元を参照）
"""
import os
import sys
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf
from scipy.signal import resample_poly

from voice_input.app import HOME
from voice_input.engine import RATE, Engine

if not os.environ.get("VOICE_DATA"):
    pytest.skip("VOICE_DATA がない", allow_module_level=True)
T = Path(os.environ["VOICE_DATA"])


def read(p):
    x, sr = sf.read(p, dtype="float32")
    x = x if x.ndim == 1 else x.mean(1)
    return x if sr == RATE else resample_poly(x, RATE, sr).astype("float32")


def clips(who):
    return [read(p) for p in sorted(T.glob(f"*/{who}/*/*.mp3"))]


@pytest.fixture(scope="module")
def engine():
    sys.path.insert(0, str(HOME / "haas-asr"))
    e = Engine(HOME / "models")
    e.enroll(clips("ACI")[:-1])
    return e


def test_same_person_is_written(engine):
    r = engine.transcribe(clips("ACI")[-1])
    assert r.reason == "" and r.text


@pytest.mark.parametrize("who", ["BBF", "CBH", "BYN", "CKU"])
def test_others_are_dropped(engine, who):
    r = engine.transcribe(clips(who)[0])
    assert r.text == "" and r.reason == "登録した声と違う"


def test_silence_and_short_are_dropped(engine):
    assert engine.transcribe(np.zeros(2 * RATE, "float32")).reason == "音が小さすぎる"
    assert engine.transcribe(np.ones(1000, "float32")).reason == "短すぎる"


def test_save_and_load(engine, tmp_path):
    engine.save(tmp_path / "v.npz")
    old = engine.voice
    engine.load(tmp_path / "v.npz")
    assert np.array_equal(old, engine.voice)
