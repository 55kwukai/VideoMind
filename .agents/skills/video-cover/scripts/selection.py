"""Local, bounded frame search. Never uses transcripts or user preferences."""
import hashlib
import json
import tempfile
import math
import subprocess
from pathlib import Path
from statistics import median
from source import ROOT
from runtime_trace import emit, enabled


def sample_times(duration):
    anchors = [(0,30),(30,30),(60,60),(180,90),(300,100),(600,120)]
    count = 120
    for (a,n),(b,m) in zip(anchors,anchors[1:]):
        if duration <= b:
            count = round(n+(duration-a)*(m-n)/(b-a))
            break
    return [(i+.5)*duration/count for i in range(count)]


def clamp(x):
    return max(0.,min(1.,x))


def detail(area):
    # Log scale limits the advantage of noisy, high-contrast edges.
    return .45*math.log1p(area['lap']) + .55*math.log1p(area['gradient']/4)


def exposure(area):
    return min(clamp((area['mean']-10)/50),clamp((246-area['mean'])/45),
               clamp(1.15-1.5*area['clip']))


def evaluate(area, reference, face):
    delta = detail(area)-reference
    sharp = clamp(.6+.75*delta)
    light = exposure(area)
    bad = light < .08 or delta < -.85 or area['gradient'] < 3
    if not face:
        return bad, .55*sharp+.25*light+.20*clamp(area['contrast']/48)
    eyes = [area.get(k) for k in ('left','right')]
    if None in eyes:
        natural = .25
    else:
        opening = min(eyes)
        bad |= opening < .105
        natural = clamp((opening-.10)/.12)
    natural *= 1-clamp((area.get('mouth',.10)-.12)/.17)
    yaw,roll,pitch = (abs(area.get(k,0)) for k in ('yaw','roll','pitch'))
    turn = .45 if face==2 else .18
    pose = clamp(1-max(0,yaw-turn)-1.3*max(0,roll-.12)-max(0,pitch-.18))
    bad |= area['edge'] < .006 or yaw > (1.1 if face==2 else .85) or roll > .55 or pitch > .65
    framing = clamp(area['edge']/.04)*clamp(area['height']/.24)
    if 'quality' in area:
        sharp = .8*sharp+.2*area['quality']
    return bad, .35*sharp+.2*natural+.15*pose+.15*framing+.10*light


def rank(rows, count):
    valid = [r for r in rows if len(r['faces']) == count]
    if not valid:
        return []
    def areas(r):
        return r['faces'] or [r['center'], r['scene']]
    refs = [median(detail(a) for a in group) for group in zip(*map(areas,valid))]
    for r in valid:
        flags, scores = zip(*(evaluate(a,ref,count) for a,ref in zip(areas(r),refs)))
        r['bad'] = any(flags) if count else flags[1]
        r['score'] = (.6*sum(scores)/count+.4*min(scores) if count
                      else .6*scores[0]+.4*scores[1])
    # Only adjacent samples in dense windows are comparable.
    ordered = sorted(valid,key=lambda r:r['pts'])
    for i,r in enumerate(ordered):
        neighbors = [v for v in ordered[max(i-1,0):i+2]
                     if 0 < abs(v['pts']-r['pts']) <= .17]
        stability = min((v['score'] if not v['bad'] else 0 for v in neighbors),default=.5)
        r['total'] = r['score']+.05*stability
    return sorted(valid,key=lambda r:(r['bad'],-r['total']))


def search(duration, read, count=None, baseline=None):
    times = sample_times(duration)
    if baseline is not None:
        times.append(baseline)
    rows = sorted(read(sorted(set(times)), 'preview'),key=lambda r:r['pts'])
    if not rows:
        return []
    if count is None:
        counts = [len(r['faces']) for r in rows]
        count = max(range(3),key=counts.count)
    coarse = rank(rows,count)
    seeds = []
    for row in coarse:
        if all(abs(row['pts']-t) >= min(1.,duration/6) for t in seeds):
            seeds.append(row['pts'])
            if len(seeds)==5:
                break
    if not seeds:
        return []
    extra = {t+i/8 for t in seeds for i in range(-4,5) if i and 0<=t+i/8<duration}
    pool = {r['pts']:r for r in rows}
    extra.difference_update(times)
    if extra:
        pool.update((r['pts'],r) for r in read(sorted(extra),'preview'))
    ranked = rank(list(pool.values()),count)
    if enabled():
        emit('frame.rank', faces=count, candidates=[
            dict(seconds=r['pts'], score=r['total'], flagged=r['bad'], shortlisted=i<5)
            for i,r in enumerate(ranked)], face_mismatch=[
            r['pts'] for r in pool.values() if len(r['faces'])!=count])
    # Compare full-resolution results against the same source's coarse distribution.
    final = read([r['seconds'] for r in ranked[:5]],'full')
    by_pts = {r['pts']:r for r in ranked}
    verified = [r for r in final if r['pts'] in by_pts and len(r['faces'])==count]
    if enabled():
        emit('frame.verify', unmatched=[r['pts'] for r in final
             if r['pts'] not in by_pts or len(r['faces'])!=count])
    if not verified:
        return []
    ids = {r['pts'] for r in verified}
    combined = [r for r in ranked if r['pts'] not in ids]+verified
    finalists = [r for r in rank(combined,count) if r['pts'] in ids]
    if enabled():
        emit('frame.finalists', candidates=[
            dict(seconds=r['pts'], score=r['total'], rejected='quality' if r['bad'] else None)
            for r in finalists])
    return [r['pts'] for r in finalists if not r['bad']]


def candidates(video, kind, mode, original):
    import imageio_ffmpeg
    def read(times, scale):
        cmd = ['swift','-suppress-warnings','-module-cache-path',ROOT/'.cache/swift',
               Path(__file__).with_name('quality.swift'),video,scale,*map(str,times)]
        return [json.loads(line) for line in subprocess.check_output(cmd,text=True,timeout=90).splitlines()]
    try:
        stream = imageio_ffmpeg.read_frames(str(video))
        try:
            duration = next(stream)['duration']
        finally:
            stream.close()
        if not math.isfinite(duration) or duration <= 0:
            return []
        count = 1 if mode=='portrait' else {'interview':2,'talking-head':1}.get(kind)
        if count is None and original:
            count = 2 if original['tag']=='multi' else int(original['face']>=.105)
        baseline = original and original['seconds']
        source = Path(video).resolve()
        info = source.stat()
        key = (source,info.st_size,info.st_mtime_ns,count,baseline)
        code = Path(__file__).read_bytes()+Path(__file__).with_name('quality.swift').read_bytes()
        digest = hashlib.sha256(code+str(key).encode()).hexdigest()
        cache = ROOT/'.cache'/'cover-frames'/(digest+'.json')
        try:
            cached = json.loads(cache.read_text())
            if isinstance(cached,list) and 0<len(cached)<=5 and all(
                    isinstance(t,(float,int)) and 0<=t<duration for t in cached):
                emit('frame.cache', hit=True, seconds=cached)
                return cached
        except (OSError,ValueError):
            pass
        emit('frame.cache', hit=False)
        result = search(duration,read,count,baseline)
        if result:
            try:
                cache.parent.mkdir(parents=True,exist_ok=True)
                with tempfile.TemporaryDirectory(dir=cache.parent) as folder:
                    tmp = Path(folder)/'selection.json'
                    tmp.write_text(json.dumps(result))
                    tmp.replace(cache)
            except OSError:
                pass
        return result
    except (OSError,RuntimeError,subprocess.SubprocessError,ValueError,StopIteration) as exc:
        emit('frame.search_error', error=type(exc).__name__)
        return []
