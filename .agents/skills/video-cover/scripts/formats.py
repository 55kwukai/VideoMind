"""Choose layout using visual observations, never transcript or title fields."""
from pathlib import Path
import subprocess
import json
from source import ROOT
from runtime_trace import emit, enabled

DEFAULTS = {
    'talking-head': ('portrait','purple-orbit'),
    'interview': ('scene','editorial'),
    'podcast': ('text','midnight'),
    'vlog': ('scene','linen'),
    'screencast': ('scene','paper'),
    'product': ('scene','ink'),
}

def detect(video, observations=None, frame=None):
    if not video:
        return 'podcast'
    cmd = ['swift','-suppress-warnings','-module-cache-path',ROOT/'.cache/swift',
           Path(__file__).with_name('probe.swift'),video]
    if frame is not None:
        cmd.extend(map(str,frame if isinstance(frame,list) else [frame]))
    try:
        samples = [json.loads(line) for line in subprocess.check_output(cmd,text=True,timeout=90).splitlines()]
    except (OSError,subprocess.SubprocessError,json.JSONDecodeError):
        samples = []
    # Scalar timestamps are explicit --frame requests. Lists are automatic finalists.
    if enabled():
        phase = 'initial' if frame is None else 'finalists' if isinstance(frame,list) else 'manual'
        emit('frame.probe', phase=phase, samples=[
            dict(seconds=s.get('seconds'), tag=s.get('tag'),
                 rejected='end_card' if phase!='manual' and s.get('endCard') else None)
            for s in samples])
    if frame is None or isinstance(frame,list):
        samples = [s for s in samples if not s.get('endCard')]
    if not samples:
        raise ValueError('画面检测失败，请检查 Swift、时间点或指定 --mode 和 --style')
    if observations is not None:
        observations.extend(samples)
    for observation,kind in [('solo','talking-head'),('multi','interview'),('screen','screencast')]:
        if sum(s['tag']==observation for s in samples)*3 >= len(samples)*2:
            return kind
    return 'visual'

def composition(samples,kind):
    def score(s):
        match = {'interview':'multi','talking-head':'solo','screencast':'screen'}.get(kind)
        exposed = 15 < s['light'] < 240
        subject = s['face'] >= .16 or s.get('person',0) >= .32
        clear = not (s.get('large') or s['headline'])
        detail = min(35,s.get('sharp',0)) - 3*min(6,s['lines'])
        if s['tag']=='solo' and s.get('eyes',1)<.2:
            detail -= 12
        if s['ratio']>1.5 and s['tag']=='solo':
            detail -= s['bottom'][1]
        elif not s['face']:
            detail += 60*min(.8,s.get('person',0))
        return (exposed, s['tag']==match, not s.get('clipped'), subject, clear,
                not (s['upper'] and s['lower']), detail, min(.8,s.get('person',0)))
    s = max(samples,key=score)
    if s.get('large') or (s['headline'] and s['lines']>=2) or kind=='screencast' or s['tag']=='screen':
        return s,'scene','original'
    if s['tag']=='solo' and s['ratio']>1.5:
        return s,'scene','focus-light' if s['light']>105 else 'focus-dark'
    if s['face']>=.55 or (s['ratio']>1.55 and s['face']>.35):
        return s,'scene','paper' if s['light']>105 else 'midnight'
    if kind=='talking-head' and s['tag']=='solo' and s['busy']>30 and not s['lines']:
        return s,'portrait','B' if s['light']>110 else 'A'
    if s['ratio']>1.5 or s['tag']=='multi' and s['ratio']>1:
        return s,'scene','editorial' if s['light']>100 else 'midnight'
    if s['tag']=='solo' and s['ratio']>1:
        return s,'scene','lecture'
    if s['upper'] and s['lower']:
        return s,'scene','original'
    top = not s['upper'] and (s['lower'] or s['top'][1]<s['bottom'][1])
    band = s['top' if top else 'bottom']
    return s,'scene',('upper' if top else 'lower')+('-dark' if band[0]>178 else '-light')
