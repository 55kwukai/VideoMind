import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path[:0] = [str(Path(__file__).resolve().parents[1]/p) for p in ('.agents/skills/video-cover/scripts','media')]
from selection import rank, sample_times, search
from formats import detect as detect_frames
from render import refine


def sample(t, faces=1, **changes):
    base = dict(gradient=50,lap=18,mean=120,contrast=50,clip=.01)
    face = dict(base,height=.3,edge=.2,left=.25,right=.25)
    return dict(seconds=t,pts=t,scene=base,center=base,
                faces=[face]*(faces-1)+[dict(face,**changes)] if faces else [])


class Selection(unittest.TestCase):
    def test_douyin_card_cannot_set_layout_or_win_refinement(self):
        card = dict(seconds=9,tag='other',endCard=True)
        scene = dict(seconds=3,tag='solo')
        output = '\n'.join(map(json.dumps,[card,scene]))
        for times in (None,[9,3]):
            rows = []
            with patch('formats.subprocess.check_output',return_value=output):
                self.assertEqual(detect_frames('video',rows,times),'talking-head')
            self.assertEqual(rows,[scene])
        rows = []
        with patch('formats.subprocess.check_output',return_value=json.dumps(card)):
            detect_frames('video',rows,9)
        self.assertEqual(rows,[card])

    def test_card_only_shortlist_falls_back_to_content(self):
        card = json.dumps(dict(seconds=9,tag='other',endCard=True))
        scene = dict(seconds=3,tag='other')
        for original in (None,scene):
            args = SimpleNamespace(frame=3 if original else None,observation=original)
            with patch('render.candidates',return_value=[9]), \
                 patch('formats.subprocess.check_output',side_effect=[card,json.dumps(scene)]):
                refine(args,'video','visual','scene','paper')
            self.assertEqual(args.frame,3)

    def test_budget(self):
        for duration,n in [(10,30),(60,60),(180,90),(600,120),(3600,120)]:
            times = sample_times(duration)
            self.assertEqual(len(times),n)
            self.assertTrue(0 < times[0] < times[-1] < duration)

    def test_bad_face(self):
        for changes in [dict(left=.05),dict(right=.05),dict(roll=.65),dict(edge=.002),
                        dict(mean=249),dict(mouth=.35),dict(pitch=.7),dict(yaw=1.2)]:
            for count in [1,2]:
                self.assertEqual(rank([sample(0,count,**changes),sample(1,count)],count)[0]['pts'],1)

    def test_missing_eye_and_busy_background(self):
        missing = sample(1)
        del missing['faces'][0]['left']
        blur = sample(2,gradient=5,lap=2)
        blur['scene'].update(gradient=200,lap=90)
        self.assertEqual(rank([blur,missing,sample(3)],1)[0]['pts'],3)

    def test_scene(self):
        dark = sample(0,0)
        dark['scene']['mean'] = 5
        self.assertEqual(rank([dark,sample(1,0)],0)[0]['pts'],1)

    def test_local_refinement(self):
        calls = []
        def read(times,scale):
            calls.append((times,scale))
            return [sample(t,gradient=95 if t==.625 else 50) for t in times]
        self.assertEqual(search(30,read,1)[0],.625)
        self.assertLessEqual(len(calls[1][0]),40)
        self.assertLessEqual(len(calls[2][0]),5)
        self.assertEqual(calls[2][1],'full')

    def test_fallback(self):
        self.assertEqual(search(5,lambda times,s:[],1),[])
        self.assertEqual(search(5,lambda times,s:[sample(t,left=.01) for t in times],1),[])

    def test_layout_guard(self):
        original = dict(seconds=1,lines=1,clipped=False,tag='solo')
        args = SimpleNamespace(frame=1,observation=original)
        def detect(video,rows,times):
            rows.extend(dict(original,seconds=t) for t in times)
        with patch('render.candidates',return_value=[2,3]),patch('render.detect',side_effect=detect), \
             patch('render.composition',side_effect=[(None,'scene','original'),(None,'scene','paper')]):
            refine(args,'video','visual','scene','paper')
        self.assertEqual(args.frame,3)

    def test_actual_presentation_time(self):
        def read(times,scale):
            return [dict(sample(t),pts=round(t*25)/25) for t in times]
        for t in search(10,read,1):
            self.assertAlmostEqual(t*25,round(t*25))

    def test_interview_allows_turning_to_partner(self):
        self.assertFalse(rank([sample(0,2,yaw=.9)],2)[0]['bad'])
        self.assertTrue(rank([sample(0,yaw=.9)],1)[0]['bad'])

    def test_manual_frame_bypasses_search(self):
        import json
        import tempfile
        from render import render
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            text = work/'transcript'
            text.write_text('测试')
            row = dict(id='test',sha256='sha',text=str(text),video='clip.mp4')
            data = dict(id='test',sha256='sha',cards=[dict(title='测试',accent='测',quote='测试')])
            (work/'titles.json').write_text(json.dumps(data))
            args = SimpleNamespace(frame=0.,photo=None,count=1,size='540x960',classic=False,
                                   creator='',explicit_mode=True,explicit_style=True,format=None,
                                   mode='scene',style='paper')
            with patch('render.candidates') as search_frames, \
                 patch('render.picture',side_effect=ValueError('stop before browser')) as picture:
                with self.assertRaisesRegex(ValueError,'stop before browser'):
                    render(work,row,args)
                search_frames.assert_not_called()
                self.assertEqual(picture.call_args.args[0].frame,0.)

    def test_same_template_different_framing(self):
        original = dict(seconds=1,lines=1,clipped=False,tag='other')
        args = SimpleNamespace(frame=1,observation=original)
        def detect(video,rows,times):
            rows.append(dict(original,seconds=2,tag='solo'))
        with patch('render.candidates',return_value=[2]),patch('render.detect',side_effect=detect), \
             patch('render.composition',return_value=(None,'scene','original')):
            refine(args,'video','visual','scene','original')
        self.assertEqual(args.frame,1)

    def test_occluded_layout_sample(self):
        from render import choose
        args = SimpleNamespace(frame=None,photo=None,format=None,explicit_mode=False,
                               explicit_style=False,prefs={},adaptive=True)
        missed = dict(face=0,tag='other',seconds=2,clipped=False,lines=0)
        face = dict(missed,face=.19,seconds=1)
        def detect(video,rows,times):
            rows.extend([face,missed,face] if times is None else [face])
            return 'visual'
        with patch('render.detect',side_effect=detect), \
             patch('render.composition',return_value=(missed,'scene','upper-dark')), \
             patch('render.candidates',return_value=[1]) as candidates:
            layout = choose(args,'video')
            refine(args,'video',*layout)
            self.assertEqual(layout,('visual','scene','upper-dark'))
            self.assertEqual(args.frame,1)
            self.assertEqual(candidates.call_args.args[1],'talking-head')
