# 使っているもの / Third-party components

このリポジトリには、次のもののコードやモデルは含まれていません。インストール時に、それぞれの配布元から利用者の PC に直接取得します。
None of the following is included in this repository. Each is downloaded from its own distributor at install time.

## モデルと認識コード / Models and recognition code

| 名前 | 用途 | ライセンス |
|---|---|---|
| [Haas-ja-v1.5-ONNX](https://huggingface.co/third-intelligence/Haas-ja-v1.5-ONNX)（Third Intelligence） | 書き起こし / speech recognition | Apache-2.0 |
| [Haas-ASR](https://github.com/third-intelligence/Haas-ASR) の `ondevice/`（Third Intelligence） | 上のモデルを動かすコード / runtime code | Apache-2.0 |
| [ERes2NetV2](https://modelscope.cn/models/iic/speech_eres2netv2_sv_zh-cn_16k-common)（3D-Speaker）の [ONNX 版](https://huggingface.co/csukuangfj/speaker-embedding-models) | 声の判定 / speaker verification | Apache-2.0（元のモデルの表記。ONNX 版の配布ページにはライセンスの記載がない） |

Haas-ja-v1.5 が内蔵する話者モデル [ReDimNet2](https://github.com/PalabraAI/redimnet2) は MIT です（Haas-ASR の表記）。

## Python のライブラリ / Python packages

| 名前 | ライセンス |
|---|---|
| onnxruntime | MIT |
| sherpa-onnx, sherpa-onnx-core, flatbuffers | Apache-2.0 |
| numpy | BSD-3-Clause ほか |
| sounddevice, six, jeepney（Linux のみ） | MIT |
| PortAudio（sounddevice に同梱） | MIT 系 |
| pyperclip, protobuf, pycparser | BSD |
| pillow | MIT-CMU |
| cffi | MIT-0 |
| packaging | Apache-2.0 または BSD-2-Clause |
| pynput（macOS 以外）、pystray（Linux 以外） | LGPL-3.0 |
| pyobjc（macOS のみ） | MIT |
| python-xlib（Linux のみ） | LGPL-2.1 以降 |
| evdev（Linux のみ） | BSD-3-Clause |

pynput と pystray（LGPL-3.0）は、変更せず、別のライブラリとして読み込んで使っています。1 つの実行ファイルにまとめて配布する場合は、LGPL の条件（ライセンス文の添付、ライブラリを差し替えられることなど）を満たす必要があります。
pynput and pystray are used unmodified as separate libraries. If you bundle everything into a single executable, you must meet the LGPL terms (license text, replaceable library, etc.).

2026-12-30 に各配布元とパッケージの表記で確認。
