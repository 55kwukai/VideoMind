import base64
import hashlib
import json
import subprocess
import tempfile
from html import escape as esc
from pathlib import Path
from string import Template

from cover_browser import cover_browser
from source import ROOT
from runtime_trace import emit, enabled, span
from selection import candidates
from formats import DEFAULTS, detect, composition
from copy import copy

HERE = Path(__file__).resolve().parent

ASSETS = HERE.parent/'assets'


PORTRAITS = {'purple-orbit':'D','orange-cut':'B','neon':'A'}
POSTERS = ('paper','ink','editorial','linen','midnight','signal')

def layout(args, audio):
    mode, style = args.mode, args.style
    if not args.explicit_mode:
        if args.explicit_style and style in PORTRAITS.values():
            mode = 'portrait'
        elif audio and mode not in ('text','asset') and not args.photo:
            mode = 'text'
        elif style in POSTERS and (not mode or mode == 'portrait'):
            mode = 'text'
    mode = mode or 'portrait'
    if mode == 'asset' and not args.photo:
        raise ValueError('指定素材模式需要 --photo 图片路径')
    if mode == 'text' and (args.photo or args.frame is not None):
        raise ValueError('文字模式不接收图片或时间点')
    if mode == 'scene' and (args.photo or audio):
        raise ValueError('原景模式需要视频，指定图片请使用 --mode asset')
    if mode == 'portrait' and audio and not args.photo:
        raise ValueError('音频做人像封面需要 --photo 人像照片')
    if (mode == 'portrait') != (style in PORTRAITS.values()):
        if args.explicit_style:
            raise ValueError('模板与画面模式不匹配，请查看模板说明')
        style = 'D' if mode == 'portrait' else ('paper' if mode == 'text' else 'midnight')
    return mode,style

def choose(args,video):
    # Do not mutate shared batch arguments.
    local = copy(args)
    kind = args.format
    manual = args.explicit_mode or args.explicit_style or args.photo
    samples = []
    if not kind and not manual:
        kind = detect(video,samples,args.frame)
    if kind:
        pref = args.prefs
        locked = any(kind+'.'+k in pref or (kind=='talking-head' and k in pref)
                     for k in ('mode','style'))
        if video and not manual and (args.adaptive or not locked):
            emit('layout.policy', policy='adaptive', override=bool(locked))
            if not samples:
                detect(video,samples,args.frame)
            selected,mode,style = composition(samples,kind)
            args.frame = selected['seconds']
            args.observation = selected
            # A turn or an occlusion can hide the only face in the layout sample.
            if not selected['face']:
                singles = sum(s['face'] > 0 and s['tag'] != 'multi' for s in samples)
                args.missed_face = singles*3 >= len(samples)*2
            return kind,mode,style
        emit('layout.policy', policy='manual' if manual else 'preference' if locked else 'default')
        mode,style = DEFAULTS[kind]
        if kind=='talking-head' and kind+'.style' not in pref:
            mode = pref.get('mode',mode)
            style = pref.get('style',style)
            if 'mode' not in pref and style in POSTERS:
                mode = 'text'
        mode = pref.get(kind+'.mode',mode)
        style = pref.get(kind+'.style',style).lower()
        if mode not in ('portrait','scene','text','asset') or style not in (*POSTERS,*PORTRAITS,'d','b','a'):
            raise ValueError('请检查表现形式配置 '+kind)
        if not args.explicit_mode:
            local.mode = mode
        if not args.explicit_style:
            local.style = PORTRAITS.get(style,style if style in POSTERS else style.upper())
            local.explicit_mode = True
    else:
        emit('layout.policy', policy='manual')
    return kind or 'manual', *layout(local,not video)

def artwork(v):
    if v == 0:
        return ''.join(f'<path d="M450 {y}l360 -160 360 160 -360 160Z" opacity="{.14+i*.07}"/>'
                       for i,y in enumerate(range(80,-241,-40))) + '<circle cx="810" cy="240" r="10" fill="currentColor"/>'
    if v == 1:
        return ''.join(f'<circle cx="500" cy="500" r="{r}" opacity=".24"/>' for r in range(460,740,18))
    return ''.join(f'<path d="M-50 {860+i*14}Q400 {1100+i*10} 780 {850+i*15}T1200 760" opacity=".45"/>'
                   for i in range(20))

def picture(args,video,scene=False):
    if not scene and args.photo is None and args.frame is None:
        return ''
    import imageio_ffmpeg
    seconds = args.frame
    if scene and seconds is None:
        frames = imageio_ffmpeg.read_frames(str(video))
        try:
            seconds = round(next(frames)['duration'] * .3, 3)
        finally:
            frames.close()
    source = ['-i',args.photo] if args.photo else ['-ss',str(seconds),'-i',video]
    data = subprocess.check_output([imageio_ffmpeg.get_ffmpeg_exe(),'-nostdin','-v','error',*source,
                                   '-frames:v','1','-f','image2pipe','-vcodec','mjpeg','-'],stderr=subprocess.DEVNULL)
    if not data:
        raise ValueError('指定画面不可用')
    emit('frame.selected', source='photo' if args.photo else 'video',
         seconds=None if args.photo else seconds)
    position = ''
    if scene and hasattr(args,'observation') and args.observation['tag']=='solo':
        x = args.observation.get('focus',.5)
        # Leave more breathing room for extreme close-ups. Hide the subtitle
        # band only when the detected face stays above the crop.
        panel = 30 if args.observation['face'] >= .55 else 25
        height = 100-panel
        if args.observation.get('chin',0) > .13:
            height /= .87
        position = f' style="--focus:{x*100:.2f}%;--height:{height:.2f}%;--end:{100-panel}%"'
    return '<img class="photo"'+position+' src="data:image/jpeg;base64,'+base64.b64encode(data).decode()+'">'

def portrait(work,video,args):
    script = HERE/'portrait.swift'
    source = Path(args.photo or video).resolve()
    mode = 'photo' if args.photo else ('auto' if args.frame is None else str(args.frame))
    info = source.stat()
    key = hashlib.sha256(script.read_bytes()+str((source,info.st_size,info.st_mtime_ns,mode)).encode()).hexdigest()[:16]
    folder = work/'portraits'/key
    cached = all((folder/name).exists() for name in ('selection.json','frame.png','cutout.png'))
    emit('portrait.cache', hit=cached)
    if not cached:
        folder.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            result = subprocess.run(['swift','-suppress-warnings','-module-cache-path',ROOT/'.cache/swift',
                                     script,source,tmp,mode],stdout=subprocess.PIPE,text=True)
            if result.returncode == 2:
                raise ValueError('未找到合适的单人正脸，请指定其他时间点或单人照片')
            if result.returncode:
                raise ValueError('本地人像处理失败，请检查 Swift 和 Vision 权限')
            for name in ('frame.png','cutout.png'):
                (Path(tmp)/name).replace(folder/name)
            meta = dict(mode=mode,source=str(source),seconds=float(result.stdout.strip()))
            (Path(tmp)/'selection.json').write_text(json.dumps(meta,ensure_ascii=False))
            (Path(tmp)/'selection.json').replace(folder/'selection.json')
    if enabled():
        try:
            seconds = float(json.loads((folder/'selection.json').read_text())['seconds'])
        except (OSError,ValueError,KeyError,TypeError,OverflowError):
            seconds = None
        emit('frame.selected', source='photo' if args.photo else 'video',
             seconds=None if args.photo else seconds)
    return folder

# Correct the aligned cutout before CSS scaling, shadows and text.
FACE_LIGHT = """async () => {
    const img = document.querySelector('img')
    await img.decode()
    const canvas = document.createElement('canvas')
    const w = canvas.width = img.naturalWidth, h = canvas.height = img.naturalHeight
    const ctx = canvas.getContext('2d')
    ctx.drawImage(img, 0, 0)
    const pixels = ctx.getImageData(0, 0, w, h), p = pixels.data
    const luma = k => .2126*p[k] + .7152*p[k+1] + .0722*p[k+2]
    const smooth = v => {
        const t = Math.max(0, Math.min(1, v))
        return t*t*(3-2*t)
    }
    // Sample forehead and cheeks, excluding glasses and transparent edges.
    const samples = []
    for(let y=Math.floor(.42*w); y<Math.min(.93*w,h); y+=4){
        if(Math.abs(y-.57*w)<.06*w) continue
        for(let x=Math.floor(.31*w); x<.69*w; x+=4){
            const k = 4*(y*w+x)
            if(p[k+3]>245 && p[k]>p[k+2]) samples.push(luma(k))
        }
    }
    if(samples.length<100) return 0
    samples.sort((a,b)=>a-b)
    const boost = 31*smooth((145-samples[Math.floor(samples.length/2)])/45)
    if(boost<1) return 0
    for(let y=0; y<h; y++){
        for(let x=0; x<w; x++){
            const k = 4*(y*w+x)
            if(!p[k+3]) continue
            const dx=(x/w-.5)/.37, dy=(y/w-.645)/.48
            const mask = smooth(2*(1-dx*dx-dy*dy))
            if(!mask) continue
            const l=luma(k)
            const gain=boost*mask*smooth((l-12)/77)*smooth((232-l)/88)*smooth((p[k]-p[k+2]+45)/48)
            for(let j=k; j<k+3; j++) p[j]+=gain*(.78+.22*p[j]/Math.max(1,l))
        }
    }
    ctx.putImageData(pixels,0,0)
    img.src=canvas.toDataURL()
    await img.decode()
    return boost
}"""

def cover_page(page,template,card,photo,label,style,creator):
    lines = card['title'].strip().splitlines()
    if len(lines) != 2 or not all(line.strip() for line in lines):
        raise ValueError('标题请分两行，第二行强调核心问题')
    page.set_content(Template(template).substitute(style=style,creator=esc(creator),photo=photo,series=esc(label.split('/')[-1].strip()),
                     top=esc(lines[0]),bottom=esc(lines[1]),subtitle=esc(card['subtitle'])))
    if style in PORTRAITS.values():
        page.evaluate(FACE_LIGHT)
    ok = page.evaluate("""async () => {
        await document.fonts.ready
        await Promise.all([...document.images].map(img=>img.decode()))
        const main=document.querySelector('main'), section=document.querySelector('section')
        const scale=Math.min(innerWidth/main.offsetWidth,innerHeight/main.offsetHeight)
        if(section.querySelector('strong').textContent.trim().endsWith('？'))
            section.querySelector('strong').classList.add('question')
        main.style.transform='translate(-50%,-50%) scale('+scale+')'
        for(const el of document.querySelectorAll('h1,strong,footer span,header span,header b,section small')){
            const size=parseFloat(getComputedStyle(el).fontSize)
            const limit=el.matches('header b')?390:el.closest('header')?(document.querySelector('header b').textContent?500:870):el.closest('footer')?780:870
            for(let ratio=1;el.offsetWidth>limit && ratio>=0.55;ratio-=0.025)
                el.style.fontSize=size*ratio+'px'
            if(el.offsetWidth>limit) return false
        }
        return section.querySelector("h1").offsetHeight + section.querySelector("strong").offsetHeight < 435
    }""")
    if not ok:
        raise ValueError('文字溢出，请缩短标题或副标题')

def refine(args,video,kind,mode,style):
    """Keep layout fixed. If screening fails, leave the previous choice intact."""
    original = getattr(args,'observation',None)
    missed = getattr(args,'missed_face',False)
    times = candidates(video,'talking-head' if missed else kind,mode,original)
    if not times and original is not None:
        emit('frame.fallback', reason='no_candidates')
        return
    checked = []
    try:
        detect(video,checked,times or None)
    except ValueError:
        emit('frame.fallback', reason='probe_failed')
        if original is not None:
            return
        if not times:
            raise
        detect(video,checked)
    if original is None:
        args.frame = checked[0]['seconds']
        return
    for sample in checked:
        if sample['tag'] != original['tag'] and not (missed and sample['tag']=='solo'):
            emit('frame.reject', seconds=sample['seconds'], reason='subject')
            continue
        # The portrait template only sees the cutout, never its background.
        if mode == 'scene' and composition([sample],kind)[1:] != (mode,style):
            emit('frame.reject', seconds=sample['seconds'], reason='layout')
            continue
        if sample['clipped'] and not original['clipped']:
            emit('frame.reject', seconds=sample['seconds'], reason='clipped')
            continue
        if sample['lines'] > original['lines']+2:
            emit('frame.reject', seconds=sample['seconds'], reason='text_density')
            continue
        args.frame = sample['seconds']
        args.observation = sample
        return
    emit('frame.fallback', reason='layout_guard')


def render(work,row,args):
    raw = (work/'titles.json').read_bytes()
    data = json.loads(raw)
    if data['id'] != row['id'] or data['sha256'] != row['sha256']:
        raise ValueError('文稿或作品已变更，请重新拟标题')
    text = ''.join(Path(row['text']).read_text().split())
    cards = data['cards'][:args.count]
    if len(cards) != args.count or args.count < 1:
        raise ValueError('候选数量不足')
    for card in cards:
        quote = ''.join(card['quote'].split())
        if not quote or quote not in text or not card['accent'] or card['accent'] not in card['title']:
            raise ValueError('依据原句或强调词不匹配')
    w,h = map(int,args.size.split('x'))
    emit('title.validated', count=len(cards), width=w, height=h)
    if args.classic:
        emit('layout.final', mode='classic', style='classic')
        photo = picture(args,row.get('video'))
        template = (ASSETS/'cover.html').read_text()
    else:
        args = copy(args)
        automatic = args.frame is None and not args.photo
        kind,mode,style = choose(args,row.get('video'))
        emit('layout.initial', format=kind, mode=mode, style=style, seconds=args.frame,
             automatic=automatic)
        previous = copy(args)
        if automatic and mode in ('scene','portrait') and row.get('video'):
            with span('frame.refine'):
                refine(args,row['video'],kind,mode,style)
        if mode == 'portrait':
            attempts = [args,previous] if args.frame != previous.frame else [args]
            for attempt in attempts:
                try:
                    with span('portrait'):
                        selected = portrait(work,row.get('video'),attempt)
                except ValueError:
                    if attempt is not attempts[-1]:
                        emit('frame.fallback', reason='portrait_retry')
                        continue
                    if not hasattr(attempt,'observation'):
                        raise
                    mode,style = 'scene','paper'
                    emit('frame.fallback', reason='portrait_to_scene')
                args = attempt
                break
        if hasattr(args,'observation'):
            data['observation'] = args.observation
            if style=='original' and len(cards)>1:
                style = 'paper'
        data['format'] = kind
        emit('layout.final', format=kind, mode=mode, style=style)
        print(row['id'],kind,mode,style,flush=True)
        data.update(mode=mode,style=style,creator=args.creator)
        if mode == 'portrait':
            photo = 'data:image/png;base64,'+base64.b64encode((selected/'cutout.png').read_bytes()).decode()
            template = (ASSETS/('neon.html' if style == 'A' else 'portrait.html')).read_text()
            data['portrait'] = str(selected)
        else:
            photo = '' if mode == 'text' else picture(args,row.get('video'),mode=='scene')
            if style in POSTERS:
                template = (ASSETS/'poster.html').read_text()
                style = mode+' '+style
            else:
                template = (ASSETS/'adaptive.html').read_text()
    data['cards'] = cards
    raw = json.dumps(data,ensure_ascii=False,indent=2).encode()
    key = hashlib.sha256(raw+(template+photo+args.size+str(args.count)).encode()+Path(__file__).read_bytes()).hexdigest()[:16]
    folder = work/'versions'/key
    folder.mkdir(parents=True,exist_ok=True)
    if all((folder/f'{i}.png').exists() for i in range(1,len(cards)+1)) and (folder/'titles.json').exists():
        emit('render.cache', hit=True)
        return folder
    emit('render.cache', hit=False)
    with cover_browser() as browser:
        page = browser.new_page(viewport=dict(width=w,height=h))
        page.route('**/*',lambda route:route.abort())
        for i,c in enumerate(cards,1):
            if not args.classic:
                cover_page(page,template,c,photo,data['label'],style,args.creator)
                page.screenshot(path=folder/f'{i}.png')
                continue
            left,word,right = c['title'].partition(c['accent'])
            title = esc(left)+'<em>'+esc(word)+'</em>'+esc(right)
            theme = 'tech'
            v = (i-1)%3
            page.set_content(Template(template).substitute(theme=theme,variant=v,series=esc(data['label']),
                label=esc(data['label']),number=f'{i:02}',photo=photo,art=artwork(v),
                category=esc(c['category']),headline=title,subtitle=esc(c['subtitle'])))
            ok = page.evaluate("""async () => {
              await document.fonts.ready
        await Promise.all([...document.images].map(img=>img.decode()))
              const s=document.querySelector('section'), t=document.querySelector('h1')
              const unit=Math.min(innerWidth,innerHeight)
              for(let n=13;n>=6;n-=.25){
                t.style.fontSize=n+'vmin'
                if(s.scrollWidth<=s.clientWidth+1 && s.offsetHeight<=unit*.72) return true
              }
              return false
            }""")
            if not ok:
                raise ValueError('标题溢出，请缩短')
            page.screenshot(path=folder/f'{i}.png')
    (folder/'titles.json').write_bytes(raw)
    return folder

def preview(data,key,batch):
    parts = []
    for n,r in enumerate(batch['items'],1):
        src = r['source'] if r['source'].startswith('https://') else Path(r['source']).as_uri()
        parts.append(f'<section><small>{n:02} · {esc(r["status"])}</small><h2><a href="{esc(src)}">{esc(r["title"])}</a></h2>')
        if 'text' in r and Path(r['text']).is_file():
            text = Path(r['text'])
            parts.append(f'<p><a href="{text.as_uri()}">语音转写稿 · {text.name}</a>　<a href="{(text.parent/"原稿.srt").as_uri()}">原稿 SRT</a></p>')
            revised = text.parent/'校订.srt'
            if revised.exists():
                parts.append(f'<p><a href="{revised.as_uri()}">校订 SRT</a></p>')
        if 'version' in r and (Path(r['version'])/'titles.json').is_file():
            folder = Path(r['version'])
            version = json.loads((folder/'titles.json').read_text())
            if version.get('portrait'):
                selected = Path(version['portrait'])
                meta = json.loads((selected/'selection.json').read_text())
                stamp = '指定照片' if meta['mode']=='photo' else f"{meta['seconds']:.2f} 秒"
                parts.append(f'<p><a href="{(selected/"frame.png").as_uri()}">选帧 · {stamp}</a>　<a href="{(selected/"cutout.png").as_uri()}">透明人像</a></p>')
            parts.append('<div>')
            for i,c in enumerate(version['cards'],1):
                image = folder/f'{i}.png'
                if image.exists():
                    parts.append(f'<figure><a href="{image.as_uri()}"><img src="{image.as_uri()}"></a>{i:02}　{esc(c["title"])}</figure>')
            parts.append('</div>')
        parts.append('</section>')
    for f in batch['failures']:
        parts.append('<p>'+esc(f['source']+' · '+f['error'])+'</p>')
    dest = data/'previews'/f'{key}.html'
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_text(Template((ASSETS/'preview.html').read_text()).substitute(batch=esc(key),body=''.join(parts)))
    return dest
