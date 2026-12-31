import argparse
import json
import os
import subprocess
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

import source
from runtime_trace import emit, span
from task_cache import task
from delivery import data_root, export_transcripts, export_covers
from source import ROOT, digest

DATA = data_root()
MODEL = ROOT/'.cache/models/turbo'
AUDIO = {'.mp3','.m4a','.aac','.flac','.wav','.ogg','.opus','.aiff','.wma'}
VIDEO = {'.mp4','.mov','.m4v','.mkv','.webm','.avi'}

def save(path, data):
    path.parent.mkdir(exist_ok=True,parents=True)
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    tmp.replace(path)

def read(path):
    return json.loads(path.read_text(encoding='utf-8'))

def scan(args, audio=False):
    extensions = VIDEO | AUDIO if audio else VIDEO
    rows, failures = {}, []
    for src in args.sources:
        try:
            for row in source.resolve(src,extensions):
                rows[row['id']] = row
        except Exception as exc:
            if src.startswith('https://'):
                reason = '链接不支持或读取失败，请导入本地文件'
                if isinstance(exc,source.ProfileError):
                    reason = str(exc) or '未取得主页视频，请检查网络和作品权限，或运行 cover login 后重试'
                src = urlsplit(src)._replace(query='',fragment='').geturl()
            else:
                reason = '请检查路径、权限和媒体格式'
            failures.append(dict(source=src,error=reason))
            print(reason,src)
    def date(r):
        return r['published'] or r['modified']
    items = sorted((r for r in rows.values() if args.since <= date(r)[:10] <= args.until
                    and r['id'] not in args.exclude),key=date,reverse=True)[:args.limit]
    key = datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    for i,row in enumerate(items,1):
        row['status'] = '待处理'
        print(i,row['id'],date(row)[:10],row['title'])
    with task(DATA):
        save(DATA/'batches'/f'{key}.json',dict(items=items,failures=failures,cache=1))
    print('batch',key,'failures',len(failures))
    emit('scan', batch=key, count=len(items), failures=len(failures))
    if not items:
        raise SystemExit(1)

def stamp(seconds):
    minutes,ms = divmod(round(seconds*1000),60000)
    h,m = divmod(minutes,60)
    return f'{h:02}:{m:02}:{ms//1000:02},{ms%1000:03}'

def pcm(video):
    import imageio_ffmpeg
    return subprocess.check_output([imageio_ffmpeg.get_ffmpeg_exe(),'-nostdin','-v','error','-i',video,
                                    '-vn','-ar','16000','-ac','1','-f','s16le','-'],stderr=subprocess.DEVNULL)

def transcribe(video, work, model):
    txt,srt = work/'原稿.txt',work/'原稿.srt'
    if txt.exists() and srt.exists():
        emit('transcript.cache', hit=True)
        return
    emit('transcript.cache', hit=False)
    import numpy as np
    audio = np.frombuffer(pcm(video),dtype='<i2').astype('float32')/32768
    if not len(audio) or np.max(np.abs(audio)) < .001:
        raise ValueError('无有效语音，待检查')
    if model == MODEL and (model/'weights.safetensors').stat().st_size != 1613977612:
        raise ValueError('模型不完整，请运行 setup.sh')
    if not (model/'config.json').exists():
        raise ValueError('模型未安装')
    import mlx_whisper
    result = mlx_whisper.transcribe(audio,path_or_hf_repo=str(model),language='zh',
                                   initial_prompt='以下是普通话口播，使用简体中文和标点。',verbose=None)
    duration = len(audio)/16000
    parts = [dict(s,end=min(duration,s['end'])) for s in result['segments']
             if s['text'].strip() and 0 <= s['start'] < min(duration,s['end'])]
    if not parts:
        raise ValueError('无有效语音，待检查')
    lines = [s['text'].strip() for s in parts]
    subtitles = [f"{i}\n{stamp(s['start'])} --> {stamp(s['end'])}\n{s['text'].strip()}\n"
                 for i,s in enumerate(parts,1)]
    for path,text in [(srt,'\n'.join(subtitles)),(txt,'\n'.join(lines)+'\n')]:
        if not path.exists():
            tmp = path.with_suffix(path.suffix+'.partial')
            tmp.write_text(text,encoding='utf-8')
            tmp.replace(path)
    save(work/'transcription.json',dict(kind='语音转写稿',model=model.name))

def process(args, after_transcription=None, preview=None):
    with span('process', batch=args.batch, action=args.action,
              skill='video-cover' if after_transcription else 'media-summary'), task(DATA,args.batch):
        _process(args, after_transcription, preview)

def _process(args, after_transcription, preview):
    if args.file and len(args.only or []) != 1:
        raise SystemExit('--file requires --only N')
    path = DATA/'batches'/f'{args.batch}.json'
    batch = read(path)
    for n,r in enumerate(batch['items'],1):
        if args.only and n not in args.only:
            continue
        work = DATA/'works'/r['id']
        r.pop('completed_at',None)
        r['exports'] = []
        stage = '归档'
        try:
            if not work.exists():
                work.mkdir(parents=True)
                if batch.get('cache') == 1:
                    (work/'.videomind-cache').touch()
            stage = '下载或导入'
            with span('acquire', item=n):
                media = source.acquire(r,work,args.file)
            is_audio = media.suffix.lower() in AUDIO
            r['audio' if is_audio else 'video'] = str(media)
            stage = '转写'
            with span('transcribe', item=n, audio_only=is_audio):
                transcribe(media,work,args.model.resolve())
            text = work/'修订.txt'
            if not text.exists():
                text = work/'原稿.txt'
            current = digest(text)
            emit('transcript.ready', item=n, revised=text.name=='修订.txt')
            stale = r.get('version') and (current != r.get('sha256') or
                                          not (Path(r['version'])/'titles.json').is_file())
            if stale or args.action == 'render':
                r.pop('version',None)
            r.update(text=str(text),sha256=current,status='已转写')
            if stale and after_transcription:
                r['status'] = '文稿有更新，待拟标题'
            if getattr(args,'export',None):
                stage = '导出文稿'
                r['exports'] = [str(p) for p in export_transcripts(DATA,r,args.export)]
                emit('transcript.export', item=n, count=len(r['exports']))
            if after_transcription:
                stage = '封面处理'
                with span('cover.'+args.action, item=n):
                    after_transcription(work,r,args)
                if args.action == 'render':
                    stage = '导出封面'
                    r['exports'].extend(str(p) for p in export_covers(DATA,r,args.count))
                    emit('cover.export', item=n, count=args.count)
            if r['exports']:
                r['completed_at'] = time.time()
        except Exception as exc:
            emit('item.error', item=n, stage=stage, error=type(exc).__name__)
            reason = str(exc) if type(exc) is ValueError else type(exc).__name__
            r['status'] = f'{stage}失败 · {reason[:100]}'
        save(path,batch)
        for output in r.get('exports',[]):
            print('export:',output)
        print(n,r['id'],r['status'],r.get('sha256',''),flush=True)
    print(preview(DATA,args.batch,batch) if preview else path)
    if any('失败' in r['status'] for r in batch['items']) or batch['failures']:
        raise SystemExit(1)

def common_parser():
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest='action',required=True)
    s = sub.add_parser('scan')
    s.add_argument('sources',nargs='+')
    s.add_argument('--since',default='')
    s.add_argument('--until',default='9999-12-31')
    s.add_argument('--limit',type=int)
    s.add_argument('--exclude',nargs='+',default=[])
    run = sub.add_parser('run')
    batch_options(run)
    run.add_argument('--export',choices=('txt','srt','both'),help='按需导出转写稿、字幕或两者')
    return parser, sub

def batch_options(p):
    p.add_argument('batch')
    p.add_argument('--only',nargs='+',type=int)
    p.add_argument('--file',type=Path)
    p.add_argument('--model',default=MODEL,type=Path)
