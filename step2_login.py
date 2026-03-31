"""
Step 2: Chromeをデバッグモードで起動してセッションをsession.jsonに保存する
"""
import os
import subprocess
import sys
import time
from playwright.sync_api import sync_playwright

SESSION_FILE = 'session.json'
TARGET_URL = 'https://notebooklm.google.com/'
DEBUG_PORT = 9222
CHROME_PATH = r'C:\Program Files\Google\Chrome\Application\chrome.exe'
TEMP_PROFILE = r'C:\Temp\chrome_notebooklm_profile'


def wait_for_chrome(port, retries=20, interval=2):
    """Chromeのデバッグポートが開くまで待機"""
    import urllib.request
    for i in range(retries):
        for host in ['127.0.0.1', 'localhost']:
            try:
                urllib.request.urlopen(f'http://{host}:{port}/json/version', timeout=2)
                print(f"  Chrome接続成功 ({host}:{port})")
                return host
            except Exception:
                pass
        print(f"  Chrome起動待機中... ({i+1}/{retries})")
        time.sleep(interval)
    return None


def main():
    print("=" * 60)
    print("Step 2: セッション保存")
    print("=" * 60)
    print()

    # 専用プロファイルディレクトリを作成
    os.makedirs(TEMP_PROFILE, exist_ok=True)

    # 既存のChromeプロセスを強制終了
    print("既存のChromeプロセスを終了中...")
    subprocess.run(['taskkill', '/F', '/IM', 'chrome.exe'], capture_output=True)
    time.sleep(3)

    # Chromeを専用プロファイル＋デバッグポートで起動
    print("Chromeをデバッグモードで起動中...")
    proc = subprocess.Popen([
        CHROME_PATH,
        f'--remote-debugging-port={DEBUG_PORT}',
        f'--user-data-dir={TEMP_PROFILE}',
        '--no-first-run',
        '--no-default-browser-check',
        '--start-maximized',
        TARGET_URL,
    ])

    # 起動を待機
    host = wait_for_chrome(DEBUG_PORT)
    if not host:
        print("エラー: Chromeの起動がタイムアウトしました。")
        proc.terminate()
        sys.exit(1)

    print()
    print("Chromeが起動しました。")
    print("Googleアカウントでログインし、NotebookLMのホーム画面まで進んでください。")
    print("（2段階認証も完了させてください）")
    print()

    input("NotebookLMのホーム画面が表示されたら Enter を押してください... ")

    print("セッションを保存中...")
    time.sleep(1)

    with sync_playwright() as p:
        browser = p.chromium.connect_over_cdp(f'http://{host}:{DEBUG_PORT}')
        contexts = browser.contexts
        if not contexts:
            print("エラー: コンテキストが取得できません。")
            proc.terminate()
            sys.exit(1)

        context = contexts[0]
        context.storage_state(path=SESSION_FILE)
        print(f"\nセッションを {SESSION_FILE} に保存しました。")
        print("次は step3_add_sources.py を実行してください。")

    proc.terminate()


if __name__ == '__main__':
    main()
