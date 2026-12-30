# 🎙️ my-voice-input — 自分の声だけに反応する音声入力

日本語 | [English](README.en.md)

[![tests](https://github.com/citruscosmos/my-voice-input/actions/workflows/tests.yml/badge.svg)](https://github.com/citruscosmos/my-voice-input/actions/workflows/tests.yml) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

キーを押して話すと、**登録した自分の声だけ** が文字になり、入力中のアプリに入ります。動画を流していても、近くで人が話していても使えるように作っています。Windows と Linux（Ubuntu）で動きます。macOS にも対応しましたが、実機ではまだ確かめていません。

> 🗣️📺👥 → 🎙️ → 🗣️　まわりの音は通さず、自分の声だけを文字にする。

## 💡 作ったきっかけ

作者は、AI エージェントへの入力に [Ulanzi Vibe Key AU05](https://www.ulanzi.com/en-jp/products/au05-vibe-key-ai-voice-input-keypad-i018) を使っています。マイクと音声キーが 1 つになった、小さな入力デバイスです。

手元のキーを押してすぐ話せるのは便利です。ただ、全方向の音を拾うマイクなので、流している動画の音や、近くの人の声まで文字に混じってしまいます。「**このデバイスのまま、自分の声だけを入れたい**」と思って作ったのが、このアプリです（個人の開発で、Ulanzi とは関係ありません）。

使ってみると、日本語の変換そのものも良くなりました。以前は、AU05 では Windows 11 標準の音声入力を、その前は Claude Code の音声入力を主に使っていました。**作者の使い方では、どちらよりも変換ミスが少なく、直す手間が減りました**（使った感想で、件数を数えた比較ではありません）。

そのため、[**AU05 がとても使いやすくなる**](#️-ulanzi-vibe-key-au05-で使う)ように作り込んでいます。もちろん、PC につないだ普通のマイクとキーボードでも使えます。

**すぐに始める:** [Windows で使う](#-windows-で使う) ／ [Linux（Ubuntu）で使う](#-linuxubuntuで使う) ／ [macOS で使う](#-macos-で使う) ／ [Ulanzi AU05 で使う](#️-ulanzi-vibe-key-au05-で使う)

## ✨ できること

| | |
|---|---|
| 🙋 **自分の声だけ** | 登録した声と違えば、文字にしない（[限界](docs/accuracy.md#声の判定)） |
| 🎯 **日本語に強い** | 日本語用の認識モデル [Haas-ja v1.5](https://huggingface.co/third-intelligence/Haas-ja-v1.5) を使う。文字の誤りは 5.13%（開発元の公表値。[比較](#変換の正確さ)） |
| 🔒 **外に送らない** | 声も文字も PC の中だけで処理する。インターネットを使うのは、インストールと更新のときだけ。使っている onnxruntime の利用情報の送信も止めてある |
| 💻 **GPU は不要** | CPU だけで動く。ノート PC（Core i7-8565U）で 16 秒ほど話しても、待ちは 1 秒ほど（[測定](docs/accuracy.md)） |
| 📚 **専門用語に強くできる** | `GitHub=ギットハブ` のように登録すると、その表記で入る。[会話履歴からエージェントに集めてもらう](#会話履歴からエージェントに用語を集めてもらう)こともできる |
| 🎛️ **Ulanzi AU05 と好相性** | 音声キーを押して話すだけ。Windows でも Linux でも使え、Linux 用の「Ulanzi デバイスモード」もある（[設定](#️-ulanzi-vibe-key-au05-で使う)） |
| ⌨️ **どのアプリでも** | AI エージェント、エディター、ブラウザーなど、貼り付けができる場所に入る |

> 🚧 **試作版です。** 1 人の声で使いながら直しています。実機で確かめたのは、Windows 11 の PC 1 台と、Ubuntu 22.04（X11）の PC 1 台です。Ubuntu 22.04・24.04・26.04 の標準の画面（Wayland）は、仮想の画面とマイクで通しの動作を確かめました。macOS は、GitHub の macOS の環境で通しの動作を確かめましたが、**実機では未確認** です。

## 🧰 必要なもの

| | Windows | Linux | macOS（実機では未確認） |
|---|---|---|---|
| OS | Windows 10 / 11（64 ビット） | Ubuntu 22.04 / 24.04 / 26.04（64 ビット） | macOS 14 以降。Apple シリコン（M1 以降）だけで、Intel の Mac では使えない |
| 画面 | — | Ubuntu の標準の画面（GNOME）。Wayland と X11 のどちらでも動く | — |
| マイク | 普通のマイク、または Ulanzi Vibe Key AU05 | 同じ | 同じ |
| 空き容量 | 約 2GB（うちモデルが約 0.8GB） | 同じ | 同じ |

GPU は要りません。

## 🪟 Windows で使う

### インストール（Windows）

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

**3.** もう一度 PowerShell を開き直し、モデルの取得と声の登録をします。読み方は[声の登録](#声の登録)を見てください。

```powershell
voice-input install
voice-input enroll
```

**4.** 常駐させます。1 行目は、Windows にログインしたとき自動で起動する設定です（要らなければ飛ばせます）。

```powershell
voice-input autostart on
voice-input-tray
```

タスクバーの右側（隠れているときは「∧」の中）にマイクのアイコンが出て、灰色になれば準備完了です。PowerShell は閉じて構いません。次は[使い方](#-使い方)へ。

### 更新（Windows）

何が変わったか、更新したほうがよいかは、[更新の内容](CHANGELOG.md)に版ごとに書いています。

アイコンの右クリックで「終了」してから、次を実行します。声の登録・設定・用語はそのまま残ります。

```powershell
Get-Process voice-input* -ErrorAction SilentlyContinue | Stop-Process -Force   # 動いたままだと、更新が途中で止まるため
uv tool upgrade my-voice-input
voice-input install   # 変わったものだけを取得する
voice-input-tray
```

更新が「アクセスが拒否されました」「別のプロセスが使用中です」で止まったときは、次を実行すると直ります（声の登録などは消えません）。

```powershell
Get-Process voice-input* -ErrorAction SilentlyContinue | Stop-Process -Force
Remove-Item -Recurse -Force "$env:APPDATA\uv\tools\my-voice-input"
uv tool install --force git+https://github.com/citruscosmos/my-voice-input
voice-input install
voice-input-tray
```

### アンインストール（Windows）

アイコンの右クリックで「終了」してから、次を実行します。

```powershell
voice-input autostart off
uv tool uninstall my-voice-input
Remove-Item HKCU:\Software\Classes\AppUserModelId\citruscosmos.my-voice-input   # 通知に出す名前の登録
```

設定・声の特徴・モデルも消すなら、`C:\Users\<ユーザー名>\.voice-input` フォルダを削除します。

### 困ったとき（Windows）

| 症状 | すること |
|---|---|
| 特定のアプリにだけ入らない | 管理者として動いているアプリには入れられない |
| アイコンが出ない | `notepad $HOME\.voice-input\log.txt` で記録を見る。画面で動きを見るなら `voice-input` を実行する |

マイクや声の判定のことは、[共通の「うまくいかないとき」](#-うまくいかないとき)にあります。

## 🐧 Linux（Ubuntu）で使う

### インストール（Linux）

**1.** 端末を開き、必要な道具を入れます。

```bash
sudo apt install git curl build-essential python3-dev xclip wl-clipboard libportaudio2
curl -LsSf https://astral.sh/uv/install.sh | sh   # uv。すでにあれば飛ばす
```

**2.** 端末を開き直し、アプリを入れます。

```bash
uv tool install git+https://github.com/citruscosmos/my-voice-input
```

**3.** モデルの取得と声の登録をします。読み方は[声の登録](#声の登録)を見てください。

```bash
voice-input install
voice-input enroll
```

**4.** 常駐させます。1 行目は、ログインしたとき自動で起動する設定です（要らなければ飛ばせます）。

```bash
voice-input autostart on
voice-input-tray
```

画面の右上にマイクのアイコンが出て、灰色になれば準備完了です。端末は閉じて構いません。Wayland か X11 かは、起動のたびに自動で見分けます。次は[使い方](#-使い方)へ。

### 貼り付けのキー（Linux）

Linux では、最初から `Ctrl+Shift+V` で貼り付けます。端末にも、ブラウザーなどにも入るキーです。文字が入らないアプリがあるときは、設定（`~/.voice-input/config.toml`）の `paste` を変え、起動し直します。

```toml
paste = "ctrl+v"   # 端末には入らなくなる
```

0.8.0 までに入れた人は、設定が `"ctrl+v"` のままです。端末で使うときは `"ctrl+shift+v"` に変えてください。

bash などの端末では、入れた文字が、次にキーを押すまで反転して見えます。いま貼り付けた範囲を示す端末の表示で、選択されているわけではありません。

### 更新（Linux）

何が変わったか、更新したほうがよいかは、[更新の内容](CHANGELOG.md)に版ごとに書いています。

アイコンのメニューで「終了」を選んでから、次を実行します。声の登録・設定・用語はそのまま残ります。

```bash
uv tool upgrade my-voice-input
voice-input install   # 変わったものだけを取得する
voice-input-tray
```

### アンインストール（Linux）

アイコンのメニューで「終了」を選んでから、次を実行します。

```bash
voice-input autostart off
uv tool uninstall my-voice-input
```

設定・声の特徴・モデルも消すなら、`~/.voice-input` フォルダを削除します。

### 困ったとき（Linux）

| 症状 | すること |
|---|---|
| AU05 の音声キーを押すと、ウィンドウが隠れる | [Ulanzi デバイスモード](#linux-での設定ulanzi-デバイスモード)をオンにする |
| 使っていなかった AU05 を復帰させた直後に、「h」が入る | AU05 からキーの一部が届いていない。「h」を消して、音声キーをもう一度押す |
| 端末や、特定のアプリにだけ入らない | [`paste` を変える](#貼り付けのキーlinux) |
| アイコンが出ない | 「拡張機能」のアプリで、Ubuntu AppIndicators がオンになっているかを見る。アイコンが出なくても、録音のキーは使える |
| 動いているか分からない | `~/.voice-input/log.txt` の記録を見る。画面で動きを見るなら、アイコンを終了して `voice-input` を実行する（終わるときは Ctrl+C） |

マイクや声の判定のことは、[共通の「うまくいかないとき」](#-うまくいかないとき)にあります。

<details>
<summary>Wayland と X11 の違い</summary>

| | Wayland（Ubuntu の標準） | X11 |
|---|---|---|
| 録音のキー（`key`） | `f1`〜`f24`、`pause`、`scroll_lock`、`insert`、`menu`、`print_screen` | `voice-input keys` で調べた名前 |
| F9 を使うとき | 使っているアプリには届かない | 端末に余計な文字が入ることがある。気になるときは `key = "pause"` か `"ctrl_r"`（右 Ctrl）にする |

- Wayland では、動いている間だけ、GNOME のカスタムショートカットに `my-voice-input` を登録します。強制終了で残ったときは、もう一度起動して終わらせるか、「設定」→「キーボード」で消してください。
- Wayland の貼り付けのキーは、GNOME の遠隔操作の仕組みで送ります。GNOME の新しい版で変わる可能性があります（42・46・50 で確認）。

</details>

## 🍎 macOS で使う

> ⚠️ **実機では、まだ確かめていません。** 作者が Mac を持っていないため、GitHub の macOS 15 と 26 の環境で、合成音声と仮想のマイクを使って通しの動作を確かめました。使ってみた結果を [Issue](https://github.com/citruscosmos/my-voice-input/issues) で教えてもらえると助かります。

### インストール（macOS）

**1.** ターミナルを開き、必要な道具を入れます。1 行目は画面の案内に従ってください（「すでにインストールされています」と出たら、そのまま次へ）。

```bash
xcode-select --install                            # Git
curl -LsSf https://astral.sh/uv/install.sh | sh   # uv。すでにあれば飛ばす
```

**2.** ターミナルを開き直し、アプリを入れます。

```bash
uv tool install git+https://github.com/citruscosmos/my-voice-input
```

**3.** モデルの取得と声の登録をします。ターミナルがマイクの許可を求めたら「許可」を押します。読み方は[声の登録](#声の登録)を見てください。

```bash
voice-input install
voice-input enroll
```

**4.** 常駐させます。1 行目は、ログインしたとき自動で起動する設定です（要らなければ飛ばせます）。

```bash
voice-input autostart on
voice-input-tray
```

**5.** macOS が 2 つの許可を求めるので、`my-voice-input` に許可を出します。

| 許可 | 使いみち | すること |
|---|---|---|
| アクセシビリティ | 録音のキーを受け取り、文字を貼り付ける | 「システム設定」→「プライバシーとセキュリティ」→「アクセシビリティ」で、`my-voice-input` をオンにする |
| マイク | 声を録音する | 「許可」を押す |

画面の右上にマイクのアイコンが出て、灰色になれば準備完了です。ターミナルは閉じて構いません。次は[使い方](#-使い方)へ。

### 録音のキー（macOS）

最初は F9 です。Mac のキーボードでは **fn を押しながら F9** を押します（「システム設定」→「キーボード」で、F1、F2 などを標準のファンクションキーとして使う設定にすると、F9 だけで使えます）。

キー 1 つで使いたいときは、設定（`~/.voice-input/config.toml`）の `key` を変え、起動し直します。

```toml
key = "alt_r"   # 右の Option キー。cmd_r（右の Command）、ctrl_r も使える
```

### 更新（macOS）

何が変わったか、更新したほうがよいかは、[更新の内容](CHANGELOG.md)に版ごとに書いています。

アイコンのメニューで「終了」を選んでから、次を実行します。声の登録・設定・用語はそのまま残ります。

```bash
uv tool upgrade my-voice-input
voice-input install   # 変わったものだけを取得する
voice-input-tray
```

### アンインストール（macOS）

アイコンのメニューで「終了」を選んでから、次を実行します。

```bash
voice-input autostart off
uv tool uninstall my-voice-input
rm -r ~/Applications/my-voice-input.app
```

設定・声の特徴・モデルも消すなら、`~/.voice-input` フォルダを削除します。

### 困ったとき（macOS）

| 症状 | すること |
|---|---|
| 録音のキーを押しても反応しない | Mac のキーボードでは fn を押しながら F9 を押す。「アクセシビリティ」で `my-voice-input` がオンかを見て、オンにした直後なら、アイコンを終了して `voice-input-tray` で起動し直す |
| オンなのに反応しない | 「アクセシビリティ」の一覧から `my-voice-input` を「−」で消し、アイコンを終了して `voice-input-tray` で起動し直し、もう一度オンにする |
| 「マイクの音が無音です」と出る | 「プライバシーとセキュリティ」→「マイク」で `my-voice-input` をオンにし、アイコンを終了して `voice-input-tray` で起動し直す |
| 動いているか分からない | `~/.voice-input/log.txt` の記録を見る |

マイクや声の判定のことは、[共通の「うまくいかないとき」](#-うまくいかないとき)にあります。

## 🎤 使い方

ここからは、どの OS でも共通です。

### 声の登録

`voice-input enroll` で、自分の声を登録します。最初に 1 回だけで構いません。

1. 静かな場所で始めます。マイクが 2 つ以上あるときは、先に `voice-input mics` で、使うマイクに声が届いているかを確かめます。
2. 文が 1 つずつ、全部で 6 つ出ます。出たらすぐ読み、読み終わったら Enter を押します。
3. 声の解析が始まり、残り時間が出ます（Core i5-11400F の PC で約 25 秒）。

### 録音する

文字を入れたい場所をクリックしてから、**F9** を使います。

| 操作 | 動き |
|---|---|
| 短く押す | 録音を始める。もう一度押すと終わり、文字が入る |
| 長く押す | 押している間だけ録音する。離すと文字が入る |

アイコンが赤くなったら話してください（Windows では「ピッ」とも鳴ります）。

| 色 | 状態 |
|---|---|
| 🔵 青 | 準備中 |
| ⚪ 灰 | 待機中 |
| 🔴 赤 | 録音中 |
| 🟡 黄 | 文字にしている |

文字を入れなかったとき（登録した声と違う、音が小さいなど）は、理由が通知に出ます。用語や設定の編集と終了は、アイコンのメニュー（Windows では右クリック）から行います。

## 📚 専門用語を足す

アイコンのメニューの「用語を編集」で、1 行に 1 語を「表記=読み」の形で書きます。保存すると次の録音から反映されます。

```text
Kubernetes=クバネティス
議事録くん=ぎじろくくん
systemd=システムディー,システムd
```

- 直らない語は、**実際に出た間違った文字** も読みに足します（3 行目の「システムd」）。
- よくある開発の用語は最初から入っています（[一覧](src/voice_input/words-default.txt)）。
- 似た言葉まで置き換わることがあるので、よく使う語だけにしてください。「敷地」のような普通の言葉は読みに足さないでください。

### 会話履歴から、エージェントに用語を集めてもらう

音声入力で Claude Code などの AI エージェントを使っていると、変換ミスが会話の履歴にたまっていきます。その履歴をエージェントに読ませると、自分がよく使う言葉に合った用語の一覧を作れます。次の文を、そのまま貼り付けて頼んでください。

```text
私の会話履歴から、音声入力の変換ミスを探して、音声入力アプリの用語の一覧を作ってください。

■ 読むもの
- Claude Code の履歴: ~/.claude/projects/ の下の .jsonl（Windows では C:\Users\<ユーザー名>\.claude\projects）
- あなたが別のエージェントなら、自分の会話履歴の保存場所を調べて、そこを読んでください。
- 今の用語: ~/.voice-input/words.txt
- 最初から入っている用語: https://github.com/citruscosmos/my-voice-input/blob/main/src/voice_input/words-default.txt （開けなければ飛ばす）

■ 探し方
- 見るのは、私が入力した発言だけです。あなたの返答、ツールの結果、自動で入った文、貼り付けた資料は除いてください。ただし、音声入力アプリの認識結果を貼り付けた部分は、私の声なので含めます。
- Claude Code の履歴では、type が user の行にツールの結果や自動の文も混ざっています。origin.kind があれば human のものだけを使ってください。作業中に送った発言は、type が attachment で、その中の type が queued_command の行にあります（ここも origin.kind が human のものだけ）。同じ発言を二重に数えないでください。
- 前後の文脈から、別の言葉を言おうとしたと分かる箇所を探してください。私があとで言い直した言葉や、返答の中の正しい表記、ファイル名も手がかりになります。
- 大きなファイルは、スクリプトで私の発言だけを取り出してから読んでください。

■ 一覧の書き方
- 1 行に 1 語、「表記=読み,読み」。読みには、カタカナの読みと、実際に出た間違った文字を書きます。
  例: systemd=システムディー,システムd
- 製品名、技術用語、人や仕事の固有名詞だけにしてください。普通の言葉どうしの間違い（「作業」が「詐欺」になったなど）は入れません。
- 間違った文字が普通に使う言葉（「敷地」「空気」など）のときは、読みに入れないでください。正しく話したときまで置き換わります。
- 間違った文字が別の用語の正しい表記のとき（「マイクロフォン」が「マイクロファラド」になったなど）も、読みに入れず、表とは別に知らせてください。
- 「リードミー」のように、カタカナで出ただけの語は、英字の表記にしたいかを私に聞いてください。
- 今の用語と最初から入っている用語にあるものは、新しい読みがあるときだけ、その読みを書いてください。
- パスワードやキーなどの秘密の値は、書き出さないでください。

■ 進め方
1. 候補を「表記／足す読み／実際に出た文／回数／確からしさ」の表で見せてください。推測のものは、そう書いてください。正しい表記が分からない語は、決めつけずに私に聞いてください。
2. 私が選んだものだけを、words.txt の末尾に UTF-8 で足してください。今ある行は消さないでください。words.txt が見つからなければ、足す行だけを、そのまま貼り付けられる形で出してください。
```

- エージェントを使う PC と音声入力の PC が別のときは、出てきた行を、アイコンのメニューの「用語を編集」で貼り付けてください。
- 保存されると、次の録音から反映されます。似た言葉まで置き換わるようになったら、その行を消してください。
- このアプリは声も文字も外に送りませんが、**エージェントが読んだ履歴は、そのエージェントのサービスに送られます**。仕事の会話など、送りたくない履歴があるときは、読むフォルダを絞って頼んでください。
- Claude Code の古い履歴は、自動で消えることがあります。ときどき頼むと、取りこぼしが減ります。

## ⚙️ 設定を変える

アイコンのメニューの「設定を編集」で変え、アイコンを終了して `voice-input-tray` で起動し直します。

| 項目 | 内容 |
|---|---|
| `key` | 録音のキー。最初は `"f9"`。名前は `voice-input keys` を実行してキーを押すと分かる（Linux の Wayland では[一覧](#困ったときlinux)から選ぶ） |
| `ulanzi` | Ulanzi デバイスモード（Linux だけ）。`true` にすると、`key` に加えて AU05 の音声キーでも録音する（[説明](#linux-での設定ulanzi-デバイスモード)） |
| `microphone` | 使うマイクの名前の一部。空なら OS の既定のマイク 1 つだけを使う |
| `threshold` | 声の近さのしきい値。他人の声が入るなら上げ、自分の声が捨てられるなら下げる（0.05 ずつ） |
| `sound` | 録音の始めと終わりの音（Windows だけ）。止めるなら `false` |
| `paste` | 貼り付けのキー。最初は、Windows では `"ctrl+v"`、Linux では `"ctrl+shift+v"`、macOS では `"cmd+v"` |
| `threads` | 使う CPU のスレッド数 |

設定・用語・声の特徴・モデルは、Windows では `C:\Users\<ユーザー名>\.voice-input`、Linux では `~/.voice-input` にあります。

## 🎛️ Ulanzi Vibe Key AU05 で使う

このアプリは、作者が AU05 を毎日使う中で作りました。AU05 の「手元のキーを押してすぐ話せる」よさはそのままに、使いにくかった点を減らしています。

| AU05 で困っていたこと | このアプリでは |
|---|---|
| 動画の音や、近くの人の声まで文字に混じる | **自分の声だけ** が文字になる |
| 音声キーを、短い入力にも長い入力にも使いたい | 短く押すと開始と終了、長く押すと押している間だけ録音。**キー 1 つで両方** できる |
| Linux で音声キーを押すと、ウィンドウが隠れる | **Ulanzi デバイスモード** で、音声キーがそのまま録音のキーになる |
| 音が届いていないのに気づかず、話し続けてしまう | 5 秒間まったく音が届かなければ、録音をやめて通知する |

### マイクの設定（共通）

受信機を PC につなぎ、`voice-input mics` で AU05 のマイクの名前を調べて、その一部を設定の `microphone` に書きます。OS の既定のマイクが AU05 なら、空のままで構いません。

### Windows での設定

Ulanzi Studio（AU05 の設定ソフト）で、音声キーに **F9** を割り当てます。このアプリの録音キーは最初から F9 なので、これだけで使えます。

F9 をほかのことに使っているときは、別のキーにそろえます。

1. このアプリの設定の `key` を、使っていないキー（例: `key = "f8"`）に変え、アイコンを終了して `voice-input-tray` で起動し直します。
2. Ulanzi Studio で、音声キーの割り当ても同じキーに変えます。

### Linux での設定（Ulanzi デバイスモード）

作者の AU05 では、Windows で F9 にした音声キーが、Linux では `Super+H`（Windows の Win+H）になりました。Ubuntu では「ウィンドウを最小化」のキーなので、押すとウィンドウが隠れます。このモードをオンにすると、キーの割り当てを変えなくても、AU05 の音声キーで録音できます。

1. アイコンのメニューの「設定を編集」で `~/.voice-input/config.toml` を開き、`ulanzi` を `true` にします。前の版から使っていて `ulanzi` の行がないときは、この行を足します。

   ```toml
   ulanzi = true
   ```

2. アイコンを終了して、`voice-input-tray` で起動し直します。

- `key`（最初は F9）も、そのまま使えます。キーボードと AU05 のどちらからでも録音できます。
- このモードの間は、`Super+H` でウィンドウを最小化できません。アプリを終了すると、元に戻ります。

### macOS での設定

Mac 用の Ulanzi Studio で、Windows と同じように音声キーに **F9** を割り当てます。Mac と AU05 の組み合わせは、まだ試していません。

## 🆕 新しい版が出たことを知る

- **更新の内容**は、[版ごとの一覧](CHANGELOG.md)と、GitHub の [Releases](https://github.com/citruscosmos/my-voice-input/releases) にあります。版ごとに「更新したほうがよい人」を書いています。
- **今の版**は、アイコンのメニューの「更新の内容を見る（今の版は …）」か、`voice-input version` で分かります。
- **お知らせを受け取る**には、GitHub にログインして、このページの上の「Watch」→「Custom」→「Releases」を選びます。

このアプリは、使っている間は外と通信しないので、新しい版を自動で確かめることはしません。

## 🩹 うまくいかないとき

どの OS でも共通のものです。OS ごとのものは、[Windows](#困ったときwindows)、[Linux](#困ったときlinux)、[macOS](#困ったときmacos) を見てください。

| 症状 | すること |
|---|---|
| 「マイクから音が届いていません」 | マイクや受信機を挿し直す。それまで使えていたのに急に出たときは、AU05 では受信機の抜き差しで直った |
| 挿し直しても直らない、「音が小さすぎる」 | `voice-input mics` を実行し、声が届いているマイクの名前の一部を `microphone` に書く |
| 自分なのに「登録した声と違う」 | `threshold` を 0.05 下げる。直らなければ静かな場所で `voice-input enroll` をやり直す |
| 他人の声で文字が入る | `threshold` を 0.05 上げる |

## 🔐 声の扱いについて

- 録音はメモリの上だけで扱い、ファイルに残しません。話した内容も記録しません。
- 登録で保存するのは、声の特徴を表す数値（`voice.npz`）です。声から作った個人の情報なので、人に渡さないでください。
- ほかの人の声を登録するときは、本人の同意を得てください。
- 声の判定は、**本人確認やロックの解除には使えません**。似た声や録音を通すことがあります。
- 録音キーを見つけるため、キーの入力をすべて受け取りますが（Linux の Wayland では録音キーだけ）、録音キーかどうかを比べるだけで、保存も送信もしません。
- `log.txt` には、時刻、声の長さと大きさ、声の近さ、マイクの名前だけが残ります。
- 貼り付けのあと、コピーしてあった文字は元に戻します。**画像やファイルなど、文字以外のコピーは消えます**。
- 録音のキー（`key`）は、使っているアプリにもそのまま届きます（Linux の Wayland と、macOS の Option などを除くキーでは届きません）。F9 に別の働きがあるアプリでは、`key` を変えてください。
- 入力した文字は、一時的にクリップボードを通ります。Windows のクリップボードの履歴や同期をオンにしていると、そこに残ることがあります。

## 🔬 仕組みと正確さ

1. 声の近さを調べ、登録した声と違えば捨てる（ERes2NetV2）。話の間ごとに調べるので、自分が話したあとに入った、ほかの人の声も除く。
2. 日本語の音声認識で文字にする（Haas-ja v1.5）。話している間に、息継ぎまでの部分を先に処理して待ちを短くする。
3. 登録した用語の表記に直し、貼り付ける。

### 変換の正確さ

認識モデルの開発元が、日本語の公開データ 25.58 時間で測って公表している値です（[asr-ja-bench v2.0](https://huggingface.co/third-intelligence/Haas-ja-v1.5)、2026-12-30 に確認）。

| モデル | 動く場所 | 文字の誤り（低いほど良い） |
|---|---|---|
| MAI-Transcribe 2.5（Microsoft） | クラウド | 4.59% |
| **Haas-ja v1.5** | 手元の PC | **5.11%**（36 モデル中 4 位） |
| **Haas-ja v1.5 の軽量版（このアプリで使用）** | 手元の PC の CPU | **5.13%** |
| Chirp 3（Google） | クラウド | 5.88% |
| GPT-4o Transcribe（OpenAI） | クラウド | 6.99% |
| Whisper large-v3（OpenAI） | 手元の PC | 7.12% |

- 声の判定、用語の登録、言いよどみを整える設定を含めた、このアプリ全体の値ではありません。
- Windows 11 標準の音声入力と Claude Code の音声入力は、使っているモデルが分からず、同じ条件で比べた値は見つかりませんでした。

作者が測った数値と条件は [docs/accuracy.md](docs/accuracy.md) にあります。

## 🛠️ 開発

```bash
git clone https://github.com/citruscosmos/my-voice-input && cd my-voice-input
uv sync
uv run pytest          # モデルを使わない試験
uv run voice-input     # 手元のコードで動かす
```

## 🤝 不具合・提案

[Issue](https://github.com/citruscosmos/my-voice-input/issues) で知らせてください。声の録音や `voice.npz` は付けないでください。セキュリティの問題は、公開の Issue ではなく [SECURITY.md](SECURITY.md) の方法でお願いします。

1 人で保守しているため、Pull Request は共同作業者だけが出せる設定にしています。直したい点は Issue に書いてください。フォークして変えるのは自由です。

## 📄 ライセンス

[MIT](LICENSE)。モデルとライブラリはそれぞれのライセンスに従います（[THIRD_PARTY.md](THIRD_PARTY.md)）。
