# NotebookLM × YouTube 自動ソース追加スキル

## 概要
PlaywrightでNotebookLMにYouTubeチャンネルの動画を自動でソース追加し、古い順に連番タイトルを付けるスクリプト群。

---

## ファイル構成

チャンネルごとに `step1` と `step3` のスクリプトを用意する。`step2_login.py` と `session.json` は共通で使い回す。

| ファイル | 役割 |
|----------|------|
| `step1_get_videos.py` | yt-dlpでチャンネル動画一覧を取得し`videos.json`に保存 |
| `step1_get_videos_vibe.py` | 2チャンネル目用（同上、`videos_vibe.json`に保存） |
| `step2_login.py` | ChromeをCDPデバッグモードで起動してセッション保存（全チャンネル共通） |
| `step3_add_sources.py` | NotebookLMへのソース追加・リネームを自動実行 |
| `step3_add_sources_vibe.py` | 2チャンネル目用（同上） |
| `videos.json` / `videos_vibe.json` | 動画リスト（index, title, numbered_title, url, upload_date） |
| `session.json` | Playwrightセッション（Googleログイン状態）※共通 |
| `progress.json` / `progress_vibe.json` | 途中再開用の進捗ファイル |

---

## 実行手順

```cmd
pip install -r requirements.txt
playwright install chromium

python step1_get_videos.py    # videos.json を生成
python step2_login.py         # session.json を生成（手動ログイン）※初回のみ or セッション切れ時
python step3_add_sources.py   # 自動追加開始
```

途中で止まった場合は `step3_add_sources.py` を再実行するだけで続きから再開。

### 複数チャンネルを扱う場合

チャンネルごとに `step1_get_videos_xxx.py` / `step3_add_sources_xxx.py` を用意する。
`session.json` は共通で使い回せる（ログインし直し不要）。

```cmd
python step1_get_videos_vibe.py   # videos_vibe.json を生成
python step3_add_sources_vibe.py  # 自動追加開始（progress_vibe.json で進捗管理）
```

---

## 学んだこと・ハマりポイント

### Googleログイン問題
- PlaywrightのChromiumは「安全でないブラウザ」としてGoogleにブロックされる
- **解決策**: `subprocess.Popen` でシステムのChromeを `--remote-debugging-port=9222` で起動し、`p.chromium.connect_over_cdp('http://127.0.0.1:9222')` で接続してセッションを保存
- Chromeの既存プロセスを `taskkill /F /IM chrome.exe` で先に終了しておくこと
- 接続URLは `localhost` ではなく `127.0.0.1` を使う（IPv6問題回避）
- 専用の一時プロファイルディレクトリ（`C:\Temp\chrome_notebooklm_profile`）を使うとロック問題が起きない

### NotebookLM UIフロー（2025年時点）
**新規ノートブック作成:**
```
「+ 新規作成」ボタン（黒いボタン、右上）
```

**ソース追加フロー:**
```
「+ ソースを追加」→「ウェブサイト」→ テキストエリア（placeholder="リンクを貼り付ける"）にURL入力 →「挿入」
```
- YouTube専用のオプションはない。「ウェブサイト」からYouTube URLを貼り付ければYouTube動画として認識される
- URLの入力欄は `input` ではなく `textarea`
- 確定ボタンのテキストは「挿入」

**ソースのリネームフロー:**
```
ソース行のYouTubeアイコン（左端の赤いボタン）をクリック
→「ソース名を変更」をクリック
→ ダイアログが開く
→ input を編集 →「保存」をクリック
```
- 「...」ホバーメニューではなく、**YouTubeアイコン自体をクリック**するとメニューが出る
- ダイアログのHTML構造（DevToolsで確認済み）:
  ```html
  <edit-source-dialog>
    <form class="edit-source-dialog">
      <mat-form-field class="input-form-field">
        <input>  ← ここ
      </mat-form-field>
    </form>
  </edit-source-dialog>
  ```
- Playwrightのセレクター: `page.locator('edit-source-dialog input').first`
- `get_by_label('ソース名')` は**効かない**（`<mat-label>`はAngular独自タグでPlaywrightが認識しない）
- `fill()` は**効かない**。`inp.click()` → `page.keyboard.press('Control+a')` → `page.keyboard.type(new_name)` の順で入力する
- 確定は `page.get_by_role('button', name='保存').click()`

### yt-dlpのタイトルとNotebookLMのタイトルのズレ
- yt-dlpが返すタイトルとNotebookLMが表示するタイトルが**異なる場合がある**（言語の違いなど）
- **解決策**: リネーム時にyt-dlpのタイトルで上書きせず、ダイアログの `input.input_value()` で現在値を読み取り、頭に連番を付けるだけにする
  ```python
  current_title = inp.input_value()
  new_name = f"{index:02d} {current_title}"
  ```

### wait_for_load_state の注意
- NotebookLMは `networkidle` が**永遠にタイムアウトする**（常にネットワーク通信が続く）
- `domcontentloaded` を使うこと

### ソースリストのDOM検索
- `mat-list-item`, `[data-source-id]` などは効かない
- YouTubeアイコンボタンの座標フィルタで探す:
  ```javascript
  buttons.filter(b => b.left < 60 && b.top > 150 && b.querySelector('svg'))
  ```
- 一番下（最新追加）のボタンをクリックするため `sort((a,b) => rb.top - ra.top)[0]`

### その他
- 1ノートブックのソース上限は50件 → 90本なら2ノートブックに分割
- ソース追加後の処理待ちは15秒（短すぎると次の操作がブロックされる）
- Python 3.14 + Windows環境でも動作確認済み
- `pip` コマンドが使えない場合は `python -m pip` を使う

---

## GitHubへの公開手順

### GitHub CLIのインストール
```cmd
winget install --id GitHub.cli
```
インストール後、ターミナルを再起動して認証：
```cmd
gh auth login
```
- `GitHub.com` → `HTTPS` → ブラウザ認証を選択
- 認証画面で「Authorize github」ボタンが押せない場合は**ページを下にスクロール**するとパスワード入力欄が現れる

### 公開前の注意点
- コード内にYouTubeチャンネルURL・ノートブック名などの個人特定情報が含まれていないか確認・除去する
  - `CHANNEL_URL` → `'https://www.youtube.com/@ここは対象のyoutubeチャンネルを指定する/videos'` のようにマスキング
  - `NOTEBOOK_BASE_NAME` → `'ここはノートブック名を指定する'` のようにマスキング
- `session.json`（ログインセッション）、`progress*.json`、`videos*.json`、`screenshots/` は `.gitignore` に追加して除外する

### .gitignore のテンプレート
```
session.json
progress.json
progress_vibe.json
videos.json
videos_vibe.json
screenshots/
*.pyc
__pycache__/
zenn記事/
```

### リポジトリ作成とプッシュ（1行ずつ実行）
```cmd
cd "プロジェクトのパス"
git init
git add ファイル名1 ファイル名2 ...
git commit -m "コミットメッセージ"
gh repo create リポジトリ名 --public --source=. --remote=origin --push
```
- PowerShellではコマンドを1行ずつ実行する（まとめてコピペすると `cd` と次のコマンドが混ざってエラーになる）
- `gh repo create` でリポジトリ作成・リモート設定・プッシュを一括で行える

---

## Zenn記事の作成

### ファイル形式
Zennの記事はMarkdownで、先頭にフロントマターを付ける：
```markdown
---
title: "記事タイトル"
emoji: "🤖"
type: "tech"
topics: ["playwright", "python"]
published: false
---
```
`published: true` にすると公開される。

### GitHubリポジトリのリンク埋め込み
ZennではURLを単独の行に書くだけでリポジトリカードが表示される：
```
https://github.com/username/repo-name
```
