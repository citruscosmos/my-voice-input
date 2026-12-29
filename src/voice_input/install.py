"""モデルと認識コードを取得する。途中で切れたら、もう一度実行すれば続きから取得する。

  voice-input install
"""
import hashlib
import io
import shutil
import socket
import sys
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

from .app import HOME, load_config

COMMIT = "e8764a8b01a3db66b1260eb43b424c3a3536828a"  # third-intelligence/Haas-ASR（Apache 2.0）
CODE_SHA = "89bdc1429b6ef0d0ff3aade5000e5b8e5dfd3bad2091a4df3d59412a1e589893"  # 使うファイルの名前と中身をまとめた SHA-256
FILES = [  # 置き場所、huggingface.co での場所、SHA-256
    ("haas-ja-v1.5-onnx/config.json", "third-intelligence/Haas-ja-v1.5-ONNX/resolve/c456bae7792f550169e40c6141ce311f112795c7/Haas-ja-v1.5-int8/config.json",
     "e3ccbbed7eb0e69088bfe80bf33a5daa1784875af8fda99095614c22bcd5c7b9"),
    ("haas-ja-v1.5-onnx/decoder.bin", "third-intelligence/Haas-ja-v1.5-ONNX/resolve/c456bae7792f550169e40c6141ce311f112795c7/Haas-ja-v1.5-int8/decoder.bin",
     "204b6001f3b2e7b7bd0e1092f74b2ce65eac72ba6fb7016ea93a9c59aa74a02a"),
    ("haas-ja-v1.5-onnx/encoder.onnx", "third-intelligence/Haas-ja-v1.5-ONNX/resolve/c456bae7792f550169e40c6141ce311f112795c7/Haas-ja-v1.5-int8/encoder.onnx",
     "b273cdd8d185dfcac1814fde5bf7065af3f0f98fd699ddc6eb796c31fbbd80a1"),
    ("haas-ja-v1.5-onnx/encoder_weights.bin", "third-intelligence/Haas-ja-v1.5-ONNX/resolve/c456bae7792f550169e40c6141ce311f112795c7/Haas-ja-v1.5-int8/encoder_weights.bin",
     "5bdc29727071800d5164282b04024703d8bda5e4eeae5b8d5db9a57f3fc9072d"),
    ("haas-ja-v1.5-onnx/mel_filterbank.f32", "third-intelligence/Haas-ja-v1.5-ONNX/resolve/c456bae7792f550169e40c6141ce311f112795c7/Haas-ja-v1.5-int8/mel_filterbank.f32",
     "eb5cf9eb93b8038062ebc849b14ec85098abe1c915bc22262be8ad336bcf563a"),
    ("haas-ja-v1.5-onnx/mel_window.f32", "third-intelligence/Haas-ja-v1.5-ONNX/resolve/c456bae7792f550169e40c6141ce311f112795c7/Haas-ja-v1.5-int8/mel_window.f32",
     "6a66c2c694505b41b8987c4885a618e1a32612b43a4935a208a3c9c956b22d02"),
    ("haas-ja-v1.5-onnx/speaker.onnx", "third-intelligence/Haas-ja-v1.5-ONNX/resolve/c456bae7792f550169e40c6141ce311f112795c7/Haas-ja-v1.5-int8/speaker.onnx",
     "f7d34d354a5e6d00b55be8d5eba4fc1cc923a518ab068669d45264cdec10e74a"),
    ("haas-ja-v1.5-onnx/tokenizer.json", "third-intelligence/Haas-ja-v1.5-ONNX/resolve/c456bae7792f550169e40c6141ce311f112795c7/Haas-ja-v1.5-int8/tokenizer.json",
     "84b89b105a1fad5df41331da14326f3edb80ecb9970a9bda5f1892b5c278a832"),
    ("haas-ja-v1.5-onnx/vocab.json", "third-intelligence/Haas-ja-v1.5-ONNX/resolve/c456bae7792f550169e40c6141ce311f112795c7/Haas-ja-v1.5-int8/vocab.json",
     "156c91933e9297a962ace483cf6a82af744e973c68ed6087b9b283ea0ed5c0d0"),
    ("speaker-onnx/3dspeaker_speech_eres2netv2_sv_zh-cn_16k-common.onnx", "csukuangfj/speaker-embedding-models/resolve/7829dca2f727a909e19d85983779c16db91a8f98/3dspeaker_speech_eres2netv2_sv_zh-cn_16k-common.onnx",
     "eda0bf86422a9725a3523d5a1d3d75dedf340664e0ba65cfc1c7b2a78b6cf0b5"),
]


def prefer_ipv4() -> None:
    """IPv6 がつながらない回線で、宛先ごとに時間切れを待たないよう、IPv4 を先に試す。"""
    original = socket.getaddrinfo

    def ordered(*args, **kwargs):
        return sorted(original(*args, **kwargs), key=lambda a: a[0] != socket.AF_INET)

    socket.getaddrinfo = ordered


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while block := f.read(1 << 22):
            h.update(block)
    return h.hexdigest()


def code_digest(files: dict[str, bytes]) -> str:
    h = hashlib.sha256()
    for name in sorted(files):
        h.update(f"{name}\0{hashlib.sha256(files[name]).hexdigest()}\n".encode())
    return h.hexdigest()


def wanted(name: str) -> bool:
    return name == "LICENSE" or (name.startswith(("ondevice/common/", "ondevice/onnx/")) and name.endswith(".py"))


def install_code(target: Path) -> None:
    """認識コードを取得する。中身を確かめてから置く。正しいものがすでにあれば何もしない。"""
    have = {p.relative_to(target).as_posix(): p.read_bytes() for p in target.rglob("*") if p.is_file()}
    if code_digest({k: v for k, v in have.items() if wanted(k)}) == CODE_SHA:
        return
    with urllib.request.urlopen(f"https://codeload.github.com/third-intelligence/Haas-ASR/zip/{COMMIT}", timeout=60) as r:
        z = zipfile.ZipFile(io.BytesIO(r.read()))
    files = {i.filename.split("/", 1)[1]: z.read(i) for i in z.infolist() if not i.is_dir()}
    files = {k: v for k, v in files.items() if wanted(k)}
    if code_digest(files) != CODE_SHA:
        sys.exit("認識コードの中身が想定と違うため、置きませんでした。")
    new = target.with_name(target.name + ".new")  # 途中で止まっても、半端なものを使わない
    shutil.rmtree(new, ignore_errors=True)
    for name, data in files.items():
        (new / name).parent.mkdir(parents=True, exist_ok=True)
        (new / name).write_bytes(data)
    shutil.rmtree(target, ignore_errors=True)
    new.replace(target)


def fetch(url: str, path: Path) -> None:
    part = path.with_name(path.name + ".part")
    for _ in range(20):
        have = part.stat().st_size if part.exists() else 0
        req = urllib.request.Request(url, headers={"Range": f"bytes={have}-"} if have else {})
        try:
            with urllib.request.urlopen(req, timeout=30) as r, open(part, "ab" if r.status == 206 else "wb") as f:
                size = int(r.headers["Content-Length"]) + (have if r.status == 206 else 0)
                done, shown = have if r.status == 206 else 0, -1
                while block := r.read(1 << 20):
                    f.write(block)
                    done += len(block)
                    if done * 10 // size != shown:
                        shown = done * 10 // size
                        print(f"  {path.name}: {done / 1e6:.0f} / {size / 1e6:.0f} MB", flush=True)
            if done == size:
                part.replace(path)
                return
        except urllib.error.HTTPError as e:
            if e.code == 416:  # 前回、最後まで取得したところで止まっていた。中身は呼び出し側が確かめる
                part.replace(path)
                return
            if e.code < 500 and e.code != 429:
                sys.exit(f"取得できませんでした（{e}）: {url}")
            time.sleep(3)
        except OSError as e:
            time.sleep(1)
            print(f"  接続が切れました。続きから取得します（{e}）", flush=True)
    sys.exit(f"取得できませんでした: {url}")


def main() -> None:
    prefer_ipv4()
    load_config()  # 設定と用語のひな形を作る
    for name, src, sha in FILES:
        path = HOME / "models" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            fetch(f"https://huggingface.co/{src}", path)
        if digest(path) != sha:
            path.unlink()
            sys.exit(f"{name} の中身が想定と違うため消しました。もう一度実行してください。")
    install_code(HOME / "haas-asr")
    print(f"導入が終わりました: {HOME}\n次に「voice-input enroll」で声を登録してください。")

