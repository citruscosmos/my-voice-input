# 自分の声だけの音声入力

日本語 | [English](README.en.md)

キーを押して話すと、**登録した自分の声だけ** が文字になり、入力中のアプリに入ります。動画を流しながらでも、近くで人が話していても使えるように作っています。

- **外に送らない**: 声も文字も、PC の中だけで処理します。インターネットを使うのは、インストールと更新のときだけです。
- **GPU は不要**: CPU だけで動きます。
- **専門用語を登録できる**: `GitHub=ギットハブ` のように書くと、その表記で入ります。
- **どのアプリでも使える**: AI エージェント、エディター、ブラウザーなど、貼り付けができる場所に入ります。

> 試作版です。Windows 11 の PC 1 台と 1 人の声で使いながら直しています。Linux（X11）は部品ごとの試験まで、macOS は未対応です。

## 必要なもの

- Windows 10 / 11（64 ビット）
- マイク
- 空き容量 約 2GB（うちモデルが約 0.8GB）

## インストール（Windows）

**1.** PowerShell を開き、道具（uv と Git）を入れます。すでにあれば飛ばしてください。

```powershell
winget install --id=astral-sh.uv -e
winget install --id=Git.Git -e
```

**2.** PowerShell を開き直し、アプリを入れます。

```powershell
uv tool install git+https://github.com/citruscosmos/my-voice-input
uv tool update-shell
```

**3.** もう一度 PowerShell を開き直し、モデルの取得と声の登録をします。登録は静かな場所で、画面に出る 6 つの文を読むだけです。

```powershell
voice-input install
voice-input enroll
```

**4.** 常駐させます。1 行目は、Windows にログインしたとき自動で起動する設定です（要らなければ飛ばせます）。

```powershell
voice-input autostart on
voice-input-tray
```

タスクバーの右側（隠れているときは「∧」の中）にマイクのアイコンが出て、灰色になれば準備完了です。PowerShell は閉じて構いません。

## 使い方

文字を入れたい場所をクリックしてから、**F9** を使います。

| 操作 | 動き |
|---|---|
| 短く押す | 録音を始める。もう一度押すと終わり、文字が入る |
| 長く押す | 押している間だけ録音する。離すと文字が入る |

「ピッ」と鳴ったら話してください。アイコンの色で状態が分かります。

| 色 | 状態 |
|---|---|
| 青 | 準備中 |
| 灰 | 待機中 |
| 赤 | 録音中 |
| 黄 | 文字にしている |

文字を入れなかったとき（登録した声と違う、音が小さいなど）は、理由が通知に出ます。アイコンを右クリックすると、用語や設定の編集と、終了ができます。

## 専門用語を足す

アイコンの右クリック →「用語を編集」で、1 行に 1 語を「表記=読み」の形で書きます。保存すると次の録音から反映されます。

```text
Kubernetes=クバネティス
議事録くん=ぎじろくくん
systemd=システムディー,システムd
```

- 直らない語は、**実際に出た間違った文字** も読みに足します（3 行目の「システムd」）。
- よくある開発の用語は最初から入っています（[一覧](src/voice_input/words-default.txt)）。
- 似た言葉まで置き換わることがあるので、よく使う語だけにしてください。「敷地」のような普通の言葉は読みに足さないでください。

## 設定を変える

右クリック →「設定を編集」で変え、アイコンを終了して `voice-input-tray` で起動し直します。

| 項目 | 内容 |
|---|---|
| `key` | 録音のキー。名前は `voice-input keys` を実行してキーを押すと分かる |
| `microphone` | 使うマイクの名前の一部。空なら Windows の既定のマイク 1 つだけを使う |
| `threshold` | 声の近さのしきい値。他人の声が入るなら上げ、自分の声が捨てられるなら下げる（0.05 ずつ） |
| `sound` | 録音の始めと終わりの音。止めるなら `false` |
| `paste` | 貼り付けのキー |
| `threads` | 使う CPU のスレッド数 |

設定・用語・声の特徴・モデルは `C:\Users\<ユーザー名>\.voice-input` にあります。

## うまくいかないとき

| 症状 | すること |
|---|---|
| 「マイクから音が届いていません」「音が小さすぎる」 | `voice-input mics` を実行し、声が届いているマイクの名前の一部を `microphone` に書く |
| 自分なのに「登録した声と違う」 | `threshold` を 0.05 下げる。直らなければ静かな場所で `voice-input enroll` をやり直す |
| 他人の声で文字が入る | `threshold` を 0.05 上げる |
| 特定のアプリにだけ入らない | 管理者として動いているアプリには入れられない |
| アイコンが出ない | 右クリックが使えないので `notepad $HOME\.voice-input\log.txt` で記録を見る。画面で動きを見るなら `voice-input` を実行する |

## 更新とアンインストール

どちらも、先にアイコンの右クリックで「終了」してください。

```powershell
# 更新（声の登録・設定・用語はそのまま）
uv tool upgrade voice-input

# アンインストール
voice-input autostart off
uv tool uninstall voice-input
```

設定・声の特徴・モデルも消すなら、`C:\Users\<ユーザー名>\.voice-input` フォルダを削除します。

更新が「アクセスが拒否されました」で止まったときは、次を実行すると直ります（声の登録などは消えません）。

```powershell
Get-Process voice-input* -ErrorAction SilentlyContinue | Stop-Process -Force
Remove-Item -Recurse -Force "$env:APPDATA\uv\tools\voice-input"
uv tool install --force git+https://github.com/citruscosmos/my-voice-input
```

## Linux（X11）

```bash
sudo apt install xclip libportaudio2
uv tool install git+https://github.com/citruscosmos/my-voice-input
voice-input install
voice-input enroll
voice-input
```

端末に入れるときは、設定の `paste` を `"shift+insert"` にします。自動の起動は未対応で、Wayland では動きません。

## 声の扱いについて

- 録音はメモリの上だけで扱い、ファイルに残しません。話した内容も記録しません。
- 登録で保存するのは、声の特徴を表す数値（`voice.npz`）です。声から作った個人の情報なので、人に渡さないでください。
- ほかの人の声を登録するときは、本人の同意を得てください。
- 声の判定は、**本人確認やロックの解除には使えません**。似た声や録音を通すことがあります。
- 入力した文字は、一時的にクリップボードを通ります。Windows のクリップボードの履歴や同期をオンにしていると、そこに残ることがあります。

## 仕組みと正確さ

1. 声の近さを調べ、登録した声と違えば捨てる（ERes2NetV2）。
2. 日本語の音声認識で文字にする（Haas-ja v1.5）。話している間に、息継ぎまでの部分を先に処理して待ちを短くする。
3. 登録した用語の表記に直し、貼り付ける。

測った数値と条件は [docs/accuracy.md](docs/accuracy.md) にあります。

## 開発

```bash
git clone https://github.com/citruscosmos/my-voice-input && cd my-voice-input
uv sync
uv run pytest          # モデルを使わない試験
uv run voice-input     # 手元のコードで動かす
```

## ライセンス

[MIT](LICENSE)。モデルとライブラリはそれぞれのライセンスに従います（[THIRD_PARTY.md](THIRD_PARTY.md)）。
