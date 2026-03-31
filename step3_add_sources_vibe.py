"""
Step 3: NotebookLMに動画をソースとして追加し、連番付きタイトルにリネームする
対象チャンネル: ここは対象のyoutubeチャンネルを指定する

- videos_vibe.json と session.json が必要
- 途中で失敗した場合は progress_vibe.json に進捗を保存
- 再実行すると続きから再開できる
- NotebookLMは1ノートブック最大50ソースのため、超える場合は自動で新規作成
"""
import json
import os
import sys
import time
from datetime import datetime
from playwright.sync_api import sync_playwright

# ========== 設定 ==========
NOTEBOOK_BASE_NAME = 'ここはノートブック名を指定する'
MAX_SOURCES_PER_NOTEBOOK = 50  # NotebookLMの上限
DELAY_AFTER_ADD = 15           # ソース追加後の待機秒数（処理待ち）
SESSION_FILE = 'session.json'
VIDEOS_FILE = 'videos_vibe.json'
PROGRESS_FILE = 'progress_vibe.json'
SCREENSHOT_DIR = 'screenshots'
RENAME_SOURCES = True          # Falseにするとリネームをスキップ
# ==========================


def log(msg):
    ts = datetime.now().strftime('%H:%M:%S')
    print(f"[{ts}] {msg}")


def take_screenshot(page, label):
    os.makedirs(SCREENSHOT_DIR, exist_ok=True)
    ts = datetime.now().strftime('%H%M%S')
    path = os.path.join(SCREENSHOT_DIR, f"{label}_{ts}.png")
    try:
        page.screenshot(path=path)
        log(f"  スクリーンショット: {path}")
    except Exception:
        pass
    return path


def load_progress():
    if os.path.exists(PROGRESS_FILE):
        with open(PROGRESS_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {'added_indices': [], 'notebook_urls': []}


def save_progress(progress):
    with open(PROGRESS_FILE, 'w', encoding='utf-8') as f:
        json.dump(progress, f, ensure_ascii=False, indent=2)


def close_dialog_if_open(page):
    """開いているダイアログをEscで閉じる"""
    try:
        if page.locator('[role="dialog"]').is_visible(timeout=2000):
            page.keyboard.press('Escape')
            time.sleep(1)
    except Exception:
        pass


def create_notebook(page, name):
    """NotebookLMで新しいノートブックを作成し、URLを返す"""
    log(f"新しいノートブックを作成: {name}")
    page.goto('https://notebooklm.google.com/')
    page.wait_for_load_state('domcontentloaded', timeout=30000)
    time.sleep(4)
    page.evaluate("window.scrollTo(0, 0)")
    time.sleep(1)
    take_screenshot(page, 'homepage')

    # 「+ 新規作成」ボタンをクリック（実UIから確認済み）
    clicked = False
    for sel in [
        'button:has-text("新規作成")',
        'a:has-text("新規作成")',
        'button:has-text("New notebook")',
        'a:has-text("New notebook")',
    ]:
        try:
            btn = page.locator(sel).first
            if btn.is_visible(timeout=3000):
                btn.click()
                clicked = True
                log(f"  「新規作成」クリック成功 ({sel})")
                break
        except Exception:
            continue

    if not clicked:
        take_screenshot(page, 'error_new_notebook')
        raise RuntimeError("「新規作成」ボタンが見つかりません。スクリーンショットを確認してください。")

    # ノートブックページに遷移するまで待機
    try:
        page.wait_for_url('**/notebook/**', timeout=20000)
    except Exception:
        pass
    page.wait_for_load_state('domcontentloaded', timeout=30000)
    time.sleep(5)

    # 自動で開くダイアログを閉じる
    close_dialog_if_open(page)

    notebook_url = page.url
    log(f"  ノートブックURL: {notebook_url}")
    take_screenshot(page, 'notebook_created')
    return notebook_url


def add_youtube_source(page, video_url):
    """
    YouTubeソースを追加する。
    確認済みUIフロー:
      1. 左パネル「+ ソースを追加」クリック
      2. ダイアログ内「ウェブサイト」ボタンクリック
      3. テキストエリア「リンクを貼り付ける」にURLを入力
      4. 「挿入」ボタンクリック
    """
    log(f"  URL追加: {video_url}")

    # ── Step 1: 「+ ソースを追加」をクリック ──
    clicked = False
    for sel in [
        'button:has-text("ソースを追加")',
        '[aria-label*="ソースを追加"]',
        'button:has-text("Add source")',
    ]:
        try:
            btn = page.locator(sel).first
            if btn.is_visible(timeout=5000):
                btn.click()
                clicked = True
                log(f"  「ソースを追加」クリック ({sel})")
                break
        except Exception:
            continue

    if not clicked:
        take_screenshot(page, 'error_add_source_btn')
        raise RuntimeError("「ソースを追加」ボタンが見つかりません")

    time.sleep(2)
    take_screenshot(page, 'dialog_opened')

    # ── Step 2: 「ウェブサイト」ボタンをクリック ──
    clicked = False
    for sel in [
        'button:has-text("ウェブサイト")',
        'a:has-text("ウェブサイト")',
        'button:has-text("Website")',
    ]:
        try:
            btn = page.locator(sel).first
            if btn.is_visible(timeout=5000):
                btn.click()
                clicked = True
                log(f"  「ウェブサイト」クリック ({sel})")
                break
        except Exception:
            continue

    if not clicked:
        take_screenshot(page, 'error_website_btn')
        raise RuntimeError("「ウェブサイト」ボタンが見つかりません")

    time.sleep(1.5)
    take_screenshot(page, 'url_input_dialog')

    # ── Step 3: テキストエリアにURLを入力 ──
    filled = False
    for sel in [
        'textarea[placeholder*="リンクを貼り付ける"]',
        'textarea[placeholder*="貼り付け"]',
        'textarea[placeholder*="Paste"]',
        'textarea[placeholder*="link"]',
        'textarea[placeholder*="URL"]',
        'textarea',
    ]:
        try:
            inp = page.locator(sel).first
            if inp.is_visible(timeout=5000):
                inp.click()
                inp.fill(video_url)
                filled = True
                log(f"  URL入力完了 ({sel})")
                break
        except Exception:
            continue

    if not filled:
        take_screenshot(page, 'error_url_input')
        raise RuntimeError("URLテキストエリアが見つかりません")

    time.sleep(1)

    # ── Step 4: 「挿入」ボタンをクリック ──
    clicked = False
    for sel in [
        'button:has-text("挿入")',
        'button:has-text("Insert")',
        'button:has-text("追加")',
        'button:has-text("Add")',
        'button[type="submit"]',
    ]:
        try:
            btn = page.locator(sel).last
            if btn.is_visible(timeout=3000):
                btn.click()
                clicked = True
                log(f"  「挿入」クリック ({sel})")
                break
        except Exception:
            continue

    if not clicked:
        # Enterキーで代用
        page.keyboard.press('Enter')
        log("  Enterキーで送信")

    # ソースの処理完了を待機
    log(f"  処理待ち ({DELAY_AFTER_ADD}秒)...")
    time.sleep(DELAY_AFTER_ADD)
    take_screenshot(page, 'after_add')


def rename_latest_source(page, index, original_title):
    """
    追加したソースをリネームする。
    確認済みUIフロー:
      1. ソース行のYouTubeアイコン（左端ボタン）をクリック
      2. メニューから「ソース名を変更」をクリック
      3. 入力フィールドに新しい名前を入力してEnter
    """
    if not RENAME_SOURCES:
        return

    log(f"  リネーム開始 (index={index})")

    try:
        # ── Step 1: ソースパネルを一番下にスクロール ──
        page.evaluate("""
            () => {
                document.querySelectorAll('*').forEach(el => {
                    const r = el.getBoundingClientRect();
                    if (r.left < 100 && r.width > 100 && r.height > 100 &&
                        el.scrollHeight > el.clientHeight + 5) {
                        el.scrollTop = el.scrollHeight;
                    }
                });
            }
        """)
        time.sleep(0.8)

        # ── Step 2: 左パネルのボタン情報をデバッグ出力 ──
        btn_info = page.evaluate("""
            () => {
                return Array.from(document.querySelectorAll('button'))
                    .map(b => {
                        const r = b.getBoundingClientRect();
                        return {
                            x: Math.round(r.left), y: Math.round(r.top),
                            w: Math.round(r.width), h: Math.round(r.height),
                            icon: !!b.querySelector('img,svg,mat-icon'),
                            text: b.innerText.trim().substring(0, 10)
                        };
                    })
                    .filter(b => b.x < 200 && b.y > 100 && b.w > 5 && b.h > 5);
            }
        """)
        log(f"  左パネルボタン一覧: {btn_info}")

        # ── Step 3: 最後のYouTubeアイコンボタン（x<60, svgあり）をクリック ──
        clicked = page.evaluate("""
            () => {
                const btns = Array.from(document.querySelectorAll('button'))
                    .filter(b => {
                        const r = b.getBoundingClientRect();
                        return r.left >= 0 && r.left < 60 &&
                               r.top > 150 && r.width > 5 && r.height > 5 &&
                               b.querySelector('img, svg, mat-icon');
                    })
                    .sort((a, b) => {
                        const ra = a.getBoundingClientRect();
                        const rb = b.getBoundingClientRect();
                        return rb.top - ra.top;  // 下から上の順
                    });

                if (btns.length === 0) return {ok: false, reason: 'no icon button found'};

                btns[0].click();  // 一番下のボタン（最新ソース）
                const r = btns[0].getBoundingClientRect();
                return {ok: true, x: Math.round(r.left), y: Math.round(r.top),
                        total: btns.length};
            }
        """)
        log(f"  アイコンクリック: {clicked}")

        if not clicked.get('ok'):
            log(f"  警告: リネームをスキップします ({clicked.get('reason', '')})")
            return

        time.sleep(1.5)
        take_screenshot(page, 'rename_menu')

        # ── Step 4: 「ソース名を変更」をクリック ──
        page.get_by_text("ソース名を変更", exact=True).click(timeout=5000)

        # ── Step 5: ダイアログが開くまで待機 ──
        try:
            page.wait_for_selector('mat-dialog-container, [role="dialog"]',
                                   timeout=5000)
        except Exception:
            pass
        time.sleep(1.5)
        take_screenshot(page, 'rename_dialog')

        # ── Step 6: edit-source-dialog内のinputを直接操作 ──
        # DevToolsで確認済み構造:
        #   <edit-source-dialog> > form.edit-source-dialog >
        #   mat-form-field.input-form-field > input
        inp = page.locator('edit-source-dialog input').first
        inp.wait_for(state='visible', timeout=5000)
        inp.click()

        # ダイアログに表示されている現在のタイトルを読み取る
        current_title = inp.input_value()
        log(f"  現在のタイトル: {current_title}")

        # 頭に連番を付けるだけ（タイトルはNotebookLMの表示を保持）
        new_name = f"{index:02d} {current_title}"
        log(f"  新しい名前: {new_name}")

        page.keyboard.press('Control+a')
        page.keyboard.type(new_name)
        time.sleep(0.5)
        take_screenshot(page, 'rename_typed')

        # 「保存」ボタンをクリック
        page.get_by_role('button', name='保存').click(timeout=5000)
        log(f"  リネーム完了: {new_name}")
        time.sleep(0.5)

    except Exception as e:
        log(f"  リネームエラー (スキップ): {e}")
        take_screenshot(page, 'rename_error')
        try:
            page.keyboard.press('Escape')
        except Exception:
            pass


def main():
    print("=" * 60)
    print("Step 3: NotebookLMにYouTubeソースを追加")
    print("対象: @vibe-coding-studio")
    print("=" * 60)

    if not os.path.exists(VIDEOS_FILE):
        print(f"エラー: {VIDEOS_FILE} が見つかりません。step1_get_videos_vibe.py を先に実行してください。")
        sys.exit(1)
    if not os.path.exists(SESSION_FILE):
        print(f"エラー: {SESSION_FILE} が見つかりません。step2_login.py を先に実行してください。")
        sys.exit(1)

    with open(VIDEOS_FILE, 'r', encoding='utf-8') as f:
        videos = json.load(f)

    log(f"動画総数: {len(videos)} 本")

    progress = load_progress()
    added_indices = set(progress.get('added_indices', []))
    notebook_urls = progress.get('notebook_urls', [])

    remaining = [v for v in videos if v['index'] not in added_indices]
    log(f"追加済み: {len(added_indices)} 本 / 残り: {len(remaining)} 本")

    if not remaining:
        log("すべての動画がすでに追加済みです。")
        return

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=False,
            slow_mo=200,
        )
        context = browser.new_context(storage_state=SESSION_FILE)
        page = context.new_page()
        page.set_default_timeout(30000)

        current_notebook_url = notebook_urls[-1] if notebook_urls else None
        sources_in_current = len(added_indices) % MAX_SOURCES_PER_NOTEBOOK if current_notebook_url else 0

        try:
            for video in remaining:
                idx = video['index']

                # ノートブックの容量確認・作成
                if current_notebook_url is None or (sources_in_current >= MAX_SOURCES_PER_NOTEBOOK):
                    nb_num = len(notebook_urls) + 1
                    nb_name = NOTEBOOK_BASE_NAME if nb_num == 1 else f"{NOTEBOOK_BASE_NAME} {nb_num}"
                    log(f"\n--- ノートブック {nb_num} を作成 ---")
                    try:
                        current_notebook_url = create_notebook(page, nb_name)
                    except Exception as e:
                        log(f"ノートブック作成エラー: {e}")
                        take_screenshot(page, 'error_create_notebook')
                        raise
                    notebook_urls.append(current_notebook_url)
                    sources_in_current = 0
                    progress['notebook_urls'] = notebook_urls
                    save_progress(progress)
                else:
                    if page.url != current_notebook_url:
                        log(f"ノートブックに移動: {current_notebook_url}")
                        page.goto(current_notebook_url)
                        page.wait_for_load_state('domcontentloaded', timeout=30000)
                        time.sleep(3)
                        close_dialog_if_open(page)

                log(f"\n[{idx}/{len(videos)}] {video['numbered_title']}")

                try:
                    add_youtube_source(page, video['url'])
                    rename_latest_source(page, video['index'], video['title'])

                    sources_in_current += 1
                    added_indices.add(idx)
                    progress['added_indices'] = list(added_indices)
                    save_progress(progress)
                    log(f"  完了 ({sources_in_current}/{MAX_SOURCES_PER_NOTEBOOK})")

                except Exception as e:
                    log(f"  エラー (スキップ): {e}")
                    take_screenshot(page, f'error_video_{idx}')
                    try:
                        page.keyboard.press('Escape')
                        time.sleep(1)
                        close_dialog_if_open(page)
                    except Exception:
                        pass
                    continue

        except KeyboardInterrupt:
            log("\n中断されました。進捗は保存されています。")
        except Exception as e:
            log(f"\n予期しないエラー: {e}")
            take_screenshot(page, 'fatal_error')
            raise
        finally:
            browser.close()

    log(f"\n完了！ {len(added_indices)} 本の動画を追加しました。")
    for i, url in enumerate(notebook_urls, 1):
        log(f"  ノートブック {i}: {url}")


if __name__ == '__main__':
    main()
