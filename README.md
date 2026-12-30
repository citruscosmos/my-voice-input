# 🎙️ my-voice-input — 自分の声だけに反応する音声入力

日本語 | [English](README.en.md)

[![tests](https://github.com/citruscosmos/my-voice-input/actions/workflows/tests.yml/badge.svg)](https://github.com/citruscosmos/my-voice-input/actions/workflows/tests.yml) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

キーを押して話すと、**登録した自分の声だけ** が文字になり、入力中のアプリに入ります。動画を流していても、近くで人が話していても使えるように作っています。

> 🗣️📺👥 → 🎙️ → 🗣️　まわりの音は通さず、自分の声だけを文字にする。

## 💡 作ったきっかけ

作者は、AI エージェントへの入力に [Ulanzi Vibe Key AU05](https://www.ulanzi.com/en-jp/products/au05-vibe-key-ai-voice-input-keypad-i018) を使っています。マイクと音声キーが 1 つになった、小さな入力デバイスです。

手元のキーを押してすぐ話せるのは便利です。ただ、全方向の音を拾うマイクなので、流している動画の音や、近くの人の声まで文字に混じってしまいます。「**このデバイスのまま、自分の声だけを入れたい**」と思って作ったのが、このアプリです（個人の開発で、Ulanzi とは関係ありません）。

使ってみると、日本語の変換そのものも良くなりました。以前は、AU05 では Windows 11 標準の音声入力を、その前は Claude Code の音声入力を主に使っていました。**作者の使い方では、どちらよりも変換ミスが少なく、直す手間が減りました**（使った感想で、件数を数えた比較ではありません）。

AU05 がなくても、PC につないだ普通のマイクとキーボードで使えます。AU05 での設定は[こちら](#ulanzi-vibe-key-au05-で使う)。

## ✨ できること

| | |
|---|---|
| 🙋 **自分の声だけ** | 登録した声と違えば、文字にしない（[限界](docs/accuracy.md#声の判定)） |
| 🎯 **日本語に強い** | 日本語用の認識モデル [Haas-ja v1.5](https://huggingface.co/third-intelligence/Haas-ja-v1.5) を使う。文字の誤りは 5.13%（開発元の公表値。[比較](#変換の正確さ)） |
| 🔒 **外に送らない** | 声も文字も PC の中だけで処理する。インターネットを使うのは、インストールと更新のときだけ。使っている onnxruntime の利用情報の送信も止めてある |
| 💻 **GPU は不要** | CPU だけで動く。ノート PC（Core i7-8565U）で 16 秒ほど話しても、待ちは 1 秒ほど（[測定](docs/accuracy.md)） |
| 📚 **専門用語に強くできる** | `GitHub=ギットハブ` のように登録すると、その表記で入る。[会話履歴からエージェントに集めてもらう](#会話履歴からエージェントに用語を集めてもらう)こともできる |
| ⌨️ **どのアプリでも** | AI エージェント、エディター、ブラウザーなど、貼り付けができる場所に入る |

> 🚧 **試作版です。** Windows 11 の PC 1 台と 1 人の声で使いながら直しています。Linux は Ubuntu の実機 1 台で録音と入力を、22.04・24.04・26.04 の仮想の画面とマイクで常駐までの通しの動作を確かめました。macOS は未対応です。

## 🧰 必要なもの

- Windows 10 / 11（64 ビット）
- マイク
- 空き容量 約 2GB（うちモデルが約 0.8GB）

## 🚀 インストール（Windows）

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

**3.** もう一度 PowerShell を開き直し、モデルの取得と声の登録をします。登録は静かな場所で行います。文が 1 つずつ出るので、出たらすぐ読み、読み終わったら Enter を押します。6 つ読むと声の解析が始まり、残り時間が出ます（Core i5-11400F の PC で約 25 秒）。マイクが 2 つ以上あるときは、先に `voice-input mics` で、使うマイクに声が届いているかを確かめてください。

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

## 🎤 使い方

文字を入れたい場所をクリックしてから、**F9** を使います。

| 操作 | 動き |
|---|---|
| 短く押す | 録音を始める。もう一度押すと終わり、文字が入る |
| 長く押す | 押している間だけ録音する。離すと文字が入る |

「ピッ」と鳴ったら話してください。アイコンの色で状態が分かります。

| 色 | 状態 |
|---|---|
| 🔵 青 | 準備中 |
| ⚪ 灰 | 待機中 |
| 🔴 赤 | 録音中 |
| 🟡 黄 | 文字にしている |

文字を入れなかったとき（登録した声と違う、音が小さいなど）は、理由が通知に出ます。アイコンを右クリックすると、用語や設定の編集と、終了ができます。

## 📚 専門用語を足す

アイコンの右クリック →「用語を編集」で、1 行に 1 語を「表記=読み」の形で書きます。保存すると次の録音から反映されます。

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

- エージェントを使う PC と音声入力の PC が別のときは、出てきた行を、アイコンの右クリック →「用語を編集」で貼り付けてください。
- 保存されると、次の録音から反映されます。似た言葉まで置き換わるようになったら、その行を消してください。
- このアプリは声も文字も外に送りませんが、**エージェントが読んだ履歴は、そのエージェントのサービスに送られます**。仕事の会話など、送りたくない履歴があるときは、読むフォルダを絞って頼んでください。
- Claude Code の古い履歴は、自動で消えることがあります。ときどき頼むと、取りこぼしが減ります。

## ⚙️ 設定を変える

右クリック →「設定を編集」で変え、アイコンを終了して `voice-input-tray` で起動し直します。

| 項目 | 内容 |
|---|---|
| `key` | 録音のキー。名前は `voice-input keys` を実行してキーを押すと分かる |
| `ulanzi` | Ulanzi デバイスモード（Linux だけ）。`true` にすると、`key` に加えて `Super+H` でも録音する |
| `microphone` | 使うマイクの名前の一部。空なら Windows の既定のマイク 1 つだけを使う |
| `threshold` | 声の近さのしきい値。他人の声が入るなら上げ、自分の声が捨てられるなら下げる（0.05 ずつ） |
| `sound` | 録音の始めと終わりの音。止めるなら `false` |
| `paste` | 貼り付けのキー |
| `threads` | 使う CPU のスレッド数 |

設定・用語・声の特徴・モデルは `C:\Users\<ユーザー名>\.voice-input` にあります。

### Ulanzi Vibe Key AU05 で使う

AU05 の音声キーに F9 を割り当てると、手元のキーだけで録音できます。

1. **マイク**: 受信機を PC につなぎ、`voice-input mics` で AU05 のマイクの名前を調べて、その一部を設定の `microphone` に書きます。Windows の既定のマイクが AU05 なら、空のままで構いません。
2. **音声キー**: Ulanzi Studio（AU05 の設定ソフト）で、音声キーに **F9** を割り当てます。このアプリの録音キーは、最初から F9 です。

F9 をほかのことに使っているときは、別のキーにそろえます。

1. このアプリの設定の `key` を、使っていないキー（例: `key = "f8"`）に変え、アイコンを終了して `voice-input-tray` で起動し直します。
2. Ulanzi Studio で、音声キーの割り当ても同じキーに変えます。

#### Linux での Ulanzi デバイスモード

作者の AU05 では、Windows で F9 にした音声キーが、Linux では `Super+H`（Windows の Win+H）になりました。Ubuntu では「ウィンドウを最小化」のキーなので、押すとウィンドウが隠れます。このモードをオンにすると、AU05 の音声キーで録音できます。

1. アイコンのメニューの「設定を編集」で `~/.voice-input/config.toml` を開き、`ulanzi` を `true` にします。前の版から使っていて `ulanzi` の行がないときは、この行を足します。

   ```toml
   ulanzi = true
   ```

2. アイコンを終了して、`voice-input-tray` で起動し直します。

- `key`（最初は F9）も、そのまま使えます。短く押す・長く押すの使い分けも同じです。
- このモードの間は、`Super+H` でウィンドウを最小化できません。アプリを終了すると、元に戻ります。
- 使えるのは、Ubuntu の標準の画面（GNOME）だけです。Windows では何も変わりません。

## 🩹 うまくいかないとき

| 症状 | すること |
|---|---|
| 「マイクから音が届いていません」 | マイクや受信機を挿し直す。それまで使えていたのに急に出たときは、AU05 では受信機の抜き差しで直った |
| 挿し直しても直らない、「音が小さすぎる」 | `voice-input mics` を実行し、声が届いているマイクの名前の一部を `microphone` に書く |
| Linux で AU05 の音声キーを押すと、ウィンドウが隠れる | [Ulanzi デバイスモード](#linux-での-ulanzi-デバイスモード)をオンにする |
| 自分なのに「登録した声と違う」 | `threshold` を 0.05 下げる。直らなければ静かな場所で `voice-input enroll` をやり直す |
| 他人の声で文字が入る | `threshold` を 0.05 上げる |
| 特定のアプリにだけ入らない | 管理者として動いているアプリには入れられない |
| アイコンが出ない | 右クリックが使えないので `notepad $HOME\.voice-input\log.txt` で記録を見る。画面で動きを見るなら `voice-input` を実行する |

## 🔄 更新とアンインストール

どちらも、先にアイコンの右クリックで「終了」してください。

```powershell
# 更新（声の登録・設定・用語はそのまま）。1 行目は、動いたままだと更新が途中で止まるため
Get-Process voice-input* -ErrorAction SilentlyContinue | Stop-Process -Force
uv tool upgrade my-voice-input
voice-input install   # 変わったものだけを取得する
voice-input-tray

# アンインストール
voice-input autostart off
uv tool uninstall my-voice-input
Remove-Item HKCU:\Software\Classes\AppUserModelId\citruscosmos.my-voice-input   # 通知に出す名前の登録
```

設定・声の特徴・モデルも消すなら、`C:\Users\<ユーザー名>\.voice-input` フォルダを削除します。

更新が「アクセスが拒否されました」「別のプロセスが使用中です」で止まったときは、次を実行すると直ります（声の登録などは消えません）。

```powershell
Get-Process voice-input* -ErrorAction SilentlyContinue | Stop-Process -Force
Remove-Item -Recurse -Force "$env:APPDATA\uv\tools\my-voice-input"
uv tool install --force git+https://github.com/citruscosmos/my-voice-input
voice-input install
voice-input-tray
```

## 🐧 Linux（Ubuntu）

```bash
sudo apt install build-essential python3-dev xclip wl-clipboard libportaudio2
uv tool install git+https://github.com/citruscosmos/my-voice-input
voice-input install
voice-input enroll
voice-input autostart on   # ログイン時に自動で起動する（要らなければ飛ばせます）
voice-input-tray           # 今すぐ常駐を始める
```

Ubuntu の標準の画面（GNOME）で使えます。Wayland と X11 のどちらでも動きます。Wayland では GNOME だけに対応しています。

`voice-input-tray` は端末から切り離して動くので、始めたら端末を閉じて構いません。画面の右上にマイクのアイコンが出て、灰色になれば使えます。用語や設定の編集と終了は、アイコンのメニューから行います。

更新するときは、アイコンを終了してから `uv tool upgrade my-voice-input`、`voice-input install`、`voice-input-tray` の順に実行します。

端末で様子を見ながら使うときは、アイコンを終了して `voice-input` を実行します（終わるときは Ctrl+C）。録音の始めと終わりの音は未対応です。

**Ulanzi Vibe Key AU05 を使うとき** は、[Ulanzi デバイスモード](#linux-での-ulanzi-デバイスモード)をオンにします。

**端末に文字を入れるとき** は、設定（`~/.voice-input/config.toml`）の `paste` を変えます。

```toml
paste = "ctrl+shift+v"   # 端末の貼り付け。ふつうのアプリでは "ctrl+v"
```

<details>
<summary>Wayland と X11 の違い</summary>

| | Wayland（Ubuntu の標準） | X11 |
|---|---|---|
| 録音のキー | `f1`〜`f24`、`pause`、`scroll_lock`、`insert`、`menu`、`print_screen` | `voice-input keys` で調べた名前 |
| F9 | 使っているアプリには届かない | 端末に余計な文字が入るので、`key = "pause"` か `"ctrl_r"`（右 Ctrl）にする |

- Wayland では、動いている間だけ、GNOME のカスタムショートカットに `my-voice-input` を登録します。強制終了で残ったときは、もう一度起動して終わらせるか、「設定」→「キーボード」で消してください。
- アイコンは、Ubuntu に最初から入っている拡張機能（Ubuntu AppIndicators）が表示します。出ないときは、「拡張機能」のアプリでオンになっているかを見てください。アイコンが出なくても、録音のキーは使えます。
- 貼り付けのキーは、GNOME の遠隔操作の仕組みで送ります。GNOME の新しい版で変わる可能性があります（42・46・50 で確認）。

</details>

## 🔐 声の扱いについて

- 録音はメモリの上だけで扱い、ファイルに残しません。話した内容も記録しません。
- 登録で保存するのは、声の特徴を表す数値（`voice.npz`）です。声から作った個人の情報なので、人に渡さないでください。
- ほかの人の声を登録するときは、本人の同意を得てください。
- 声の判定は、**本人確認やロックの解除には使えません**。似た声や録音を通すことがあります。
- 録音キーを見つけるため、キーの入力をすべて受け取りますが、録音キーかどうかを比べるだけで、保存も送信もしません。
- `log.txt` には、時刻、声の長さと大きさ、声の近さ、マイクの名前だけが残ります。
- 貼り付けのあと、コピーしてあった文字は元に戻します。**画像やファイルなど、文字以外のコピーは消えます**。
- 録音のキーは、使っているアプリにもそのまま届きます。F9 に別の働きがあるアプリでは、`key` を変えてください。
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
