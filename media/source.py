import hashlib
import shutil
import json
import os
import re
import subprocess
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p/'pyproject.toml').exists())
UA = 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148 Safari/604.1'

def fetch(url, *args):
    return subprocess.check_output(['curl','-q','-fsSL','--proto','=https','--max-time','180',
                                    '-A',UA,*args,url],stderr=subprocess.DEVNULL).decode()

def detail(key):
    html = fetch(f'https://www.iesdouyin.com/share/video/{key}/')
    pages = json.JSONDecoder().raw_decode(html.split('_ROUTER_DATA = ',1)[1])[0]['loaderData']
    item = next(v['videoInfoRes']['item_list'][0] for v in pages.values() if v and 'videoInfoRes' in v)
    if item['aweme_id'] != key or item.get('images'):
        raise ValueError
    return item

def download(key, target):
    url = detail(key)['video']['play_addr']['url_list'][0]
    if not (urlsplit(url).hostname or '').endswith(('.snssdk.com','.douyin.com','.douyinvod.com','.amemv.com')):
        raise ValueError
    fetch(url,'-o',str(target))

def record(key,title,ts):
    if not re.fullmatch('[0-9]+',key):
        raise ValueError
    return dict(id=key,title=title,source='https://www.douyin.com/video/'+key,
                published=datetime.fromtimestamp(ts).astimezone().isoformat())

def profile_command(*args, payload=None):
    return subprocess.check_output([ROOT/'tools/dl-env/bin/python','-B',HERE/'douyin_profile.py',*args],
                                   input=payload,stderr=subprocess.DEVNULL,timeout=180,cwd=ROOT/'tools')

class ProfileError(Exception):
    pass

def online(url):
    if urlsplit(url).hostname == 'v.douyin.com':
        url = fetch(url,'-o','/dev/null','-w','%{url_effective}')
    parts = urlsplit(url)
    if parts.hostname not in ('www.douyin.com','douyin.com','www.iesdouyin.com'):
        raise ValueError
    match = re.fullmatch(r'/(?:share/)?video/([0-9]+)/?',parts.path)
    if match:
        key = match[1]
        item = detail(key)
        return [record(key,item['desc'],item['create_time'])]
    uid = re.fullmatch(r'/user/([a-zA-Z0-9_-]+)/?',parts.path)[1]
    if not (ROOT/'tools/dl-env/bin/python').exists():
        raise ProfileError('主页功能需要 ./setup.sh --all')
    use_login = os.getenv('DOUYIN_COVER_SESSION') == '1'
    try:
        rows = json.loads(profile_command('profile' if use_login else 'public',uid))
    except (subprocess.SubprocessError, ValueError):
        rows = []
    if not rows:
        if use_login:
            raise ProfileError
        raise ValueError
    return [record(*r) for r in rows]

def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def resolve(src, extensions):
    if src.startswith('https://'):
        yield from online(src)
        return
    p = Path(src).expanduser().resolve()
    files = sorted(x for x in p.iterdir() if x.is_file() and x.suffix.lower() in extensions) if p.is_dir() else [p]
    if not files:
        raise ValueError('目录中没有支持的媒体文件')
    for f in files:
        if f.suffix.lower() not in extensions:
            raise ValueError('不支持的文件格式')
        key = 'local-'+digest(f)[:24]
        yield dict(id=key,source=str(f),title=f.name,published=None,
                         modified=datetime.fromtimestamp(f.stat().st_mtime).astimezone().isoformat())

def acquire(r, work, replacement=None):
    remote = r['source'].startswith('https://')
    video = work/('original.mp4' if remote else 'original'+Path(r['source']).suffix.lower())
    if not video.exists():
        tmp = video.with_suffix('.partial')
        if replacement or not remote:
            shutil.copyfile(replacement or r['source'],tmp)
            if not remote and not r['id'].endswith(digest(tmp)[:24]):
                raise ValueError('文件已改变，请重新扫描')
        else:
            download(r['id'],tmp)
        if remote and not replacement:
            with tmp.open('rb') as stream:
                if b'ftyp' not in stream.read(64):
                    raise ValueError('无效视频，请本地导入')
        tmp.replace(video)
    return video
