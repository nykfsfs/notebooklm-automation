"""
Step 1: YouTubeチャンネルの動画一覧を古い順に取得してvideos_vibe.jsonに保存する
対象チャンネル: ここは対象のyoutubeチャンネルを指定する
"""
import json
import sys

CHANNEL_URL = 'https://www.youtube.com/@ここは対象のyoutubeチャンネルを指定する/videos'
OUTPUT_FILE = 'videos_vibe.json'


def get_videos():
    try:
        import yt_dlp
    except ImportError:
        print("yt-dlpが見つかりません。pip install yt-dlp を実行してください。")
        sys.exit(1)

    print(f"チャンネルから動画一覧を取得中: {CHANNEL_URL}")
    print("（動画数によって1〜2分かかることがあります）\n")

    ydl_opts = {
        'extract_flat': 'in_playlist',
        'quiet': False,
        'no_warnings': False,
        'ignoreerrors': True,
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(CHANNEL_URL, download=False)

    if not info or 'entries' not in info:
        print("動画情報の取得に失敗しました。チャンネルURLを確認してください。")
        sys.exit(1)

    entries = [e for e in info['entries'] if e is not None]
    print(f"\n{len(entries)} 本の動画を取得しました")

    videos = []
    for entry in entries:
        video_id = entry.get('id', '')
        title = entry.get('title', f'動画_{video_id}')
        upload_date = entry.get('upload_date', '00000000')  # YYYYMMDD形式
        url = entry.get('url') or entry.get('webpage_url') or f'https://www.youtube.com/watch?v={video_id}'

        videos.append({
            'id': video_id,
            'title': title,
            'upload_date': upload_date,
            'url': url,
        })

    # 古い順（昇順）にソート
    videos.sort(key=lambda x: x['upload_date'])

    # 2桁連番を付与
    for i, v in enumerate(videos, start=1):
        v['index'] = i
        v['numbered_title'] = f"{i:02d} {v['title']}"

    # 保存
    with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
        json.dump(videos, f, ensure_ascii=False, indent=2)

    print(f"\n古い順に並び替えました。先頭5本:")
    for v in videos[:5]:
        print(f"  [{v['upload_date']}] {v['numbered_title']}")
    print(f"\n末尾5本:")
    for v in videos[-5:]:
        print(f"  [{v['upload_date']}] {v['numbered_title']}")

    print(f"\n{OUTPUT_FILE} に保存しました。")
    return videos


if __name__ == '__main__':
    get_videos()
