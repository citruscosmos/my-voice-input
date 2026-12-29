# Security / セキュリティ

## Reporting a problem

Please do not open a public issue. Use **Report a vulnerability** on the [Security tab](https://github.com/citruscosmos/my-voice-input/security) (a private report). Say what can happen, how to reproduce it, and your OS and version. Leave out voice recordings, `voice.npz` and real secrets.

This project is maintained by one person, without a promised response time. Only the newest `main` is supported.

Worth reporting: audio or spoken text being sent out or written to a file, code or models being replaced during installation, another program or user being able to run code through this app.

Known limits: the voice check is not authentication, and similar voices or recordings can pass. Text goes through the clipboard, which other programs can read. Settings, vocabulary and voice features are stored unencrypted in `.voice-input`. The telemetry of onnxruntime is turned off with `ORT_DISABLE_TELEMETRY`; report it if you see this app connect anywhere while running.

## 問題を知らせる

公開の Issue には書かず、[Security タブ](https://github.com/citruscosmos/my-voice-input/security)の **Report a vulnerability**（非公開の報告）を使ってください。何が起きうるか、再現の方法、OS と版を書いてください。声の録音、`voice.npz`、本物の秘密情報は書かないでください。

1 人で保守していて、返答の時期は約束できません。対象は最新の `main` だけです。

知らせてほしいもの: 声や話した内容が外に送られる・ファイルに残る、インストールのときにコードやモデルがすり替えられる、ほかのプログラムや利用者がこのアプリを通してコードを動かせる。

分かっている限界: 声の判定は本人確認ではなく、似た声や録音を通すことがある。文字はクリップボードを通り、ほかのプログラムも読める。設定・用語・声の特徴は `.voice-input` に暗号化せずに置く。onnxruntime の利用情報の送信は `ORT_DISABLE_TELEMETRY` で止めている（使用中にどこかへ接続していたら知らせてください）。
