import io
import zipfile

import pytest

from voice_input import install


def served(monkeypatch, files):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for k, v in files.items():
            z.writestr("Haas-ASR-x/" + k, v)
    monkeypatch.setattr(install.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(b.getvalue()))


def test_code_is_placed_only_when_it_matches(tmp_path, monkeypatch):
    good = {"LICENSE": b"x", "ondevice/onnx/run.py": b"a = 1"}
    monkeypatch.setattr(install, "CODE_SHA", install.code_digest(good))
    target = tmp_path / "haas-asr"
    served(monkeypatch, good | {"ondevice/onnx/run.py": b"evil"})
    with pytest.raises(SystemExit):
        install.install_code(target)
    assert not target.exists()

    (target / "ondevice/onnx").mkdir(parents=True)  # 前回の導入が途中で止まった
    served(monkeypatch, good | {"README.md": b"skip"})
    install.install_code(target)
    assert (target / "ondevice/onnx/run.py").read_bytes() == b"a = 1"
    assert not (target / "README.md").exists()
