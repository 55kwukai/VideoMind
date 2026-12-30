"""Readable, non-destructive exports separate from the internal media archive."""
import os
import re
from datetime import date
from itertools import count
from pathlib import Path
from preferences import preferences


def data_root():
    custom = os.getenv('VIDEOMIND_DATA') or os.getenv('DOUYIN_DATA')
    if custom:
        return Path(custom).expanduser().resolve()
    legacy = Path.home()/'Movies/douyin-cover'
    return legacy if legacy.is_dir() else Path.home()/'Movies/VideoMind'


def output_root(data):
    override = os.getenv('VIDEOMIND_OUTPUT')
    if override:
        return Path(override).expanduser().resolve()
    if os.getenv('VIDEOMIND_DATA') or os.getenv('DOUYIN_DATA') or data != data_root():
        return data/'Exports'
    return Path(preferences().get('output') or '~/Documents/VideoMind').expanduser().resolve()


def stem(row, title=None):
    stamp = row.get('published') or row.get('modified') or date.today().isoformat()
    day = date.fromisoformat(stamp[:10])
    if not title:
        title = row.get('title', '')
        if row.get('published'):
            title = re.split(r'(?:^|\s)#', title, 1)[0]
        else:
            title = Path(title).stem
    safe = re.sub(r'[<>:"/\\|?*\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]+', ' ', title)
    short = ' '.join(safe.split()).encode()[:180].decode(errors='ignore').strip(' .')
    return f'{day} {short or "未命名"}'


def deliver(folder, name, files):
    """Reuse identical exports. Keep paired TXT/SRT names in sync on edits."""
    folder.mkdir(parents=True, exist_ok=True)
    for i in count(1):
        base = name if i == 1 else f'{name} ({i})'
        paths = [folder/(base+suffix) for suffix in files]
        if any(p.is_symlink() or (p.exists() and (not p.is_file() or p.read_bytes() != body))
               for p, body in zip(paths, files.values())):
            continue
        for p, body in zip(paths, files.values()):
            if not p.exists():
                with p.open('xb') as f:
                    f.write(body)
                if p.read_bytes() != body:
                    raise OSError("导出文件校验失败")
        return paths


def export_summary(rows, markdown):
    title = None
    if len(rows) > 1:
        heading = re.search(r'^# +(.+)$', markdown, re.MULTILINE)
        title = heading[1] if heading else '多文件汇总 ' + (rows[0].get('title') or '')
    return deliver(output_root(data_root())/'Summaries', stem(rows[0], title),
                   {'.md': markdown.encode()})[0]


def export_transcripts(data, row, kind):
    text = Path(row['text'])
    files = {}
    if kind in ('txt','both'):
        files['.txt'] = text.read_bytes()
    if kind in ('srt','both'):
        files['.srt'] = (text.parent/'原稿.srt').read_bytes()
    return deliver(output_root(data)/'Transcripts', stem(row), files)


def export_covers(data, row, amount):
    version = Path(row['version'])
    return [deliver(output_root(data)/'Covers', stem(row) + (f' - {i}' if amount > 1 else ''),
                    {'.png': (version/f'{i}.png').read_bytes()})[0]
            for i in range(1, amount+1)]
