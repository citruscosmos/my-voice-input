"""登録した人の声だけを文字にする音声入力。"""
import os

# onnxruntime の公式ビルドは、既定で利用情報を Microsoft に送る。読み込む前に止める
os.environ["ORT_DISABLE_TELEMETRY"] = "1"
