"""Expire only completed VideoMind tasks. Never follow links or remove a whole tree."""
import fcntl
import json
import re
import time
from contextlib import contextmanager

TTL = 24 * 3600
BATCH = re.compile(r'\d{8}-\d{6}-\d{6}')
WORK = re.compile(r'(?:[0-9]+|local-[a-f0-9]{24})')
GENERATED = re.compile(
    r'原稿\.(txt|srt)|original\.mp4|transcription\.json|titles\.json|'
    r'portraits/[0-9a-f]{16}/(frame\.png|cutout\.png|selection\.json)|'
    r'versions/[0-9a-f]{16}/([0-9]+\.png|titles\.json)|summaries/[0-9a-f]{16}\.md'
)


def remove_work(work, finished):
    marker = work/'.videomind-cache'
    if not marker.is_file() or marker.is_symlink() or work.resolve() != work:
        return
    # Leave edited or unrecognized material alone, including all manual revisions.
    for file in sorted(work.rglob('*'), reverse=True):
        if file.is_symlink() or file == marker:
            continue
        if file.is_dir():
            if not any(file.iterdir()) and re.fullmatch(
                    r'(portraits|versions)(/[0-9a-f]{16})?|summaries', str(file.relative_to(work))):
                file.rmdir()
        elif GENERATED.fullmatch(str(file.relative_to(work))) and file.stat().st_mtime <= finished:
            file.unlink()
    if list(work.iterdir()) == [marker]:
        marker.unlink()
        work.rmdir()


def expire(data):
    cutoff = time.time() - TTL
    expired, active, records = {}, set(), []
    batches = data/'batches'
    if batches.is_symlink():
        return
    for path in batches.glob('*.json'):
        if path.is_symlink():
            continue
        batch = json.loads(path.read_text())
        rows = batch['items']
        managed = batch.get('cache') == 1 and BATCH.fullmatch(path.stem)
        done = bool(managed and rows)
        for row in rows:
            key = row['id']
            finished = row.get('completed_at')
            if managed and finished and finished <= cutoff and WORK.fullmatch(key):
                expired[key] = max(expired.get(key,0), finished)
            else:
                done = False
                if row.get('status') != '待处理':
                    active.add(key)
        if done and not batch.get('failures'):
            records.append(path)
    for key in expired.keys() - active:
        remove_work(data/'works'/key, expired[key])
    for path in records:
        preview = data/'previews'/(path.stem+'.html')
        if preview.resolve() == preview:
            preview.unlink(missing_ok=True)
        summaries = data/'summaries'/path.stem
        if summaries.resolve() == summaries and summaries.is_dir():
            for note in summaries.glob('*.md'):
                if re.fullmatch('[0-9a-f]{16}',note.stem) and not note.is_symlink() and note.stat().st_mtime <= cutoff:
                    note.unlink()
            if not any(summaries.iterdir()):
                summaries.rmdir()
        path.unlink()


@contextmanager
def task(data, batch=None):
    data.mkdir(parents=True,exist_ok=True)
    # Serialize both CLIs sharing this cache, including cleanup and publication.
    with (data/'.task.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            expire(data)
        except (ValueError, KeyError, TypeError, OSError, AttributeError) as exc:
            print('跳过未完成的缓存清理：', type(exc).__name__)
        if batch and not (data/'batches'/f'{batch}.json').is_file():
            raise SystemExit('批次已过期或不存在，请重新 scan 和 run')
        yield
