from importlib.util import find_spec
import json
import sys
import os
import struct
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'.agents/skills/video-cover/scripts'))
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'media'))
import cover_browser
import main as cover_cli
import engine as main
from formats import composition, detect, DEFAULTS
from render import choose, FACE_LIGHT, portrait, render, layout, POSTERS

class Flow(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name)
        self.config = self.data/'prefs.json'
        self.enterContext(patch.dict(os.environ,VIDEOMIND_CONFIG=str(self.config),VIDEOMIND_OUTPUT=str(self.data/'exports')))
        self.enterContext(patch.object(main,'DATA',self.data))
        self.batch = self.data/'batches/test.json'
        self.args = SimpleNamespace(batch='test',only=None,file=None,action='run',model=self.data)
        (self.data/'config.json').write_text('{}')

    def test_profile_order(self):
        items = [dict(id=str(i),published=f'2026-01-0{i}',title='测试') for i in (1,3,2)]
        with patch.object(main.source,'online',return_value=items):
            main.scan(SimpleNamespace(sources=['https://www.douyin.com/user/example'],
                      since='2026-01-02',until='2026-01-03',limit=1,exclude=[]))
        self.assertEqual(main.read(next(self.batch.parent.glob('*.json')))['items'][0]['id'],'3')

    def test_resume_and_retry(self):
        rows = [dict(id=str(i),source=f'https://www.douyin.com/video/{i}',title='<script>') for i in (1,2)]
        main.save(self.batch,dict(items=rows,failures=[]))
        def fetch(key,p):
            if key=='1':
                raise OSError
            p.write_bytes(b'1234ftyp')
        def speech(*a,**kw):
            return dict(segments=[dict(start=0,end=1.23,text='中文测试'),dict(start=3,end=4,text='越界')])
        with patch.object(main.source,'download',side_effect=fetch) as dl, patch.object(main,'pcm',return_value=b'00'*32000), \
             patch.dict(sys.modules,mlx_whisper=SimpleNamespace(transcribe=speech)):
            with self.assertRaises(SystemExit):
                main.process(self.args,preview=cover_cli.preview)
            work = self.data/'works/2'
            self.assertIn('00:00:01,230',(work/'原稿.srt').read_text())
            self.assertNotIn('越界',(work/'原稿.srt').read_text())
            before = (work/'原稿.txt').stat().st_mtime_ns
            (work/'修订.txt').write_text('修订')
            dl.side_effect = lambda k,p:p.write_bytes(b'1234ftyp')
            main.process(self.args,preview=cover_cli.preview)
            with patch.object(main,'pcm',side_effect=AssertionError):
                main.process(self.args,preview=cover_cli.preview)
            self.assertEqual(dl.call_count,3)
            self.assertEqual(before,(work/'原稿.txt').stat().st_mtime_ns)
            self.assertEqual((work/'修订.txt').read_text(),'修订')
            self.assertIn('&lt;script&gt;', (self.data/'previews/test.html').read_text())

    def test_browser_priority_and_cache(self):
        local = self.data/'Chrome'
        cached = self.data/'chromium'
        pw = SimpleNamespace(chromium=SimpleNamespace(executable_path=str(cached)))
        with patch.object(cover_browser,'CACHE',self.data), patch.object(
                cover_browser,'system_chrome',return_value=local) as chrome, patch(
                'cover_browser.subprocess.run') as install:
            self.assertEqual(cover_browser.executable(pw),local)
            install.assert_not_called()
            chrome.return_value = None
            install.side_effect = lambda *a,**kw: cached.touch()
            self.assertEqual(cover_browser.executable(pw),cached)
            self.assertEqual(cover_browser.executable(pw),cached)
            install.assert_called_once()
            self.assertEqual(install.call_args.kwargs['env']['PLAYWRIGHT_BROWSERS_PATH'],str(self.data))

    def test_portrait_cache_and_manual_selection(self):
        video = self.data/'source.mp4'
        video.touch()
        args = SimpleNamespace(photo=None,frame=None)
        def extract(cmd,**kwargs):
            for name in ('cutout.png','frame.png'):
                (Path(cmd[-2])/name).touch()
            return SimpleNamespace(returncode=0,stdout='1.25')
        with patch('render.subprocess.run',side_effect=extract) as invoke:
            first = portrait(self.data,video,args)
            self.assertEqual(invoke.call_args.args[0][-1],'auto')
            self.assertEqual(first,portrait(self.data,video,args))
            self.assertEqual(invoke.call_count,1)
            args.frame = 0
            self.assertNotEqual(first,portrait(self.data,video,args))
            self.assertEqual(invoke.call_args.args[0][-1],'0')
            args.frame,args.photo = None,video
            portrait(self.data,video,args)
            self.assertEqual(invoke.call_args.args[0][-1],'photo')

    def test_no_face(self):
        video = self.data/'source.mp4'
        video.touch()
        with patch('render.subprocess.run',return_value=SimpleNamespace(returncode=2)):
            with self.assertRaisesRegex(ValueError,'单人正脸'):
                portrait(self.data,video,SimpleNamespace(photo=None,frame=None))
        self.assertFalse(list(self.data.rglob('selection.json')))

    def test_experiment_disables_session_changes(self):
        with patch.dict(os.environ,VIDEOMIND_TEST_DIR=str(self.data)), patch.object(cover_cli,'login') as login, \
             patch.object(cover_cli,'ROOT',self.data):
            cookie = self.data/'.cache/douyin-auth/cookies.json'
            cookie.parent.mkdir(parents=True)
            cookie.write_text('{}')
            for action in ['login','logout']:
                with patch.object(sys,'argv',['cover',action]), self.assertRaises(SystemExit):
                    cover_cli.main()
            login.assert_not_called()
            self.assertTrue(cookie.exists())

    def test_cover_defaults(self):
        for options,style,count in [([], 'D', 1), (['--style','b'], 'B', 1),
                                    (['--style','A','--count','2'], 'A', 2)]:
            with patch.object(sys,'argv',['cover','render','test',*options]), patch.object(cover_cli,'process') as run:
                cover_cli.main()
                args = run.call_args.args[0]
                self.assertEqual((args.style,args.count,args.classic),(style,count,False))
                self.assertEqual(args.size,'1080x1440')

    def options(self,*options):
        with patch.object(sys,'argv',['cover','render','test',*options]), patch.object(cover_cli,'process') as run:
            cover_cli.main()
            return run.call_args.args[0]

    def test_visual_format(self):
        for sample,kind in [('solo','talking-head'),('multi','interview'),('screen','screencast')]:
            with patch('formats.subprocess.check_output',return_value=(json.dumps({'tag':sample})+'\n')*9):
                self.assertEqual(detect('clip.mp4'),kind)
        with patch('formats.subprocess.check_output',return_value=(json.dumps({'tag':'other'})+'\n')*9):
            self.assertEqual(detect('clip.mp4'),'visual')

    def test_adaptive_layout(self):
        frame = dict(seconds=3,face=.38,ratio=1.33,tag='solo',lines=0,headline=False,
                     upper=True,lower=False,light=60,busy=7,top=[40,10],bottom=[80,15])
        def select(video, samples, seconds):
            samples.append(frame.copy())
            return 'talking-head'
        with patch('render.detect',side_effect=select):
            def style(*opts):
                return choose(self.options(*opts),'clip.mp4')[2]
            self.assertEqual(style(),'lecture')
            frame.update(face=.65,light=150)
            self.assertEqual(style(),'paper')
            frame.update(headline=True,lines=3)
            self.assertEqual(style(),'original')
            frame.update(headline=False,lines=0,face=.3,busy=40)
            self.assertEqual(style(),'B')
            frame.update(upper=False,busy=7,top=[210,3],ratio=.75)
            self.assertEqual(style(),'upper-dark')
            main.save(self.config,{'talking-head.style':'purple-orbit'})
            before = self.config.read_bytes()
            self.assertEqual(style(),'D')
            self.assertEqual(style('--adaptive'),'upper-dark')
            self.assertEqual(self.config.read_bytes(),before)

    def test_frame_priorities(self):
        clean = dict(tag='other',face=0,ratio=.56,person=.6,sharp=25,large=0,
                     upper=False,lower=True,headline=False,lines=2,light=120,
                     top=[100,10],bottom=[80,30],busy=10)
        for change in [dict(large=1),dict(person=0),dict(clipped=True),dict(sharp=5)]:
            other = dict(clean,**change)
            self.assertIs(composition([other,clean],'visual')[0],clean)
        self.assertEqual(composition([dict(clean,large=1)],'visual')[2],'original')
        wide = dict(clean,tag='solo',face=.65,ratio=1.78)
        self.assertEqual(composition([wide],'talking-head')[2],'focus-light')
        blink = dict(wide,eyes=.12)
        self.assertIs(composition([blink,wide],'talking-head')[0],wide)
        wide.update(light=65,face=.24)
        self.assertEqual(composition([wide],'talking-head')[2],'focus-dark')

    def test_format_profiles(self):
        main.save(self.config,dict(creator='署名',ratio='3:4'))
        saved = ['orange-cut','linen','ink','signal','midnight','paper']
        for kind,style in zip(DEFAULTS,saved):
            with patch.object(sys,'argv',['cover','prefer',kind,'--style',style]):
                cover_cli.main()
        args = self.options()
        self.assertEqual(args.creator,'署名')
        for kind,style in zip(DEFAULTS,saved):
            with patch('render.detect',return_value=kind):
                self.assertEqual(choose(args,None if kind=='podcast' else 'clip.mp4'),
                                 (kind,DEFAULTS[kind][0],'B' if style=='orange-cut' else style))
        self.assertEqual(choose(self.options('--format','vlog','--style','paper'),'clip.mp4'),('vlog','scene','paper'))
        self.assertEqual(choose(self.options('--format','vlog'),'clip.mp4'),('vlog','scene','signal'))
        self.assertEqual(choose(self.options(),None),('podcast','text','ink'))

    def test_layout_preference(self):
        self.assertEqual(self.options().creator,'')
        self.assertEqual(layout(self.options(),True),('text','paper'))
        main.save(self.config,dict(style='orange-cut',creator='署名',ratio='9:16'))
        args = self.options()
        self.assertEqual((args.creator,args.size,layout(args,False)),('署名','1080x1920',('portrait','B')))
        self.assertEqual(layout(self.options('--mode','scene'),False),('scene','midnight'))
        for name in POSTERS:
            self.assertEqual(layout(self.options('--style',name),False),('text',name))
        for mode in ('asset','portrait','scene'):
            with self.assertRaises(ValueError):
                layout(self.options('--mode',mode),True)

    @unittest.skipUnless(find_spec('playwright'),'需要 --cover')
    def test_audio_export(self):
        audio = self.data/'示例.mp3'
        audio.write_bytes(b'audio')
        row = next(main.source.resolve(str(audio),main.AUDIO))
        main.save(self.batch,dict(items=[row],failures=[]))
        work = self.data/'works'/row['id']
        work.mkdir(parents=True)
        text = work/'原稿.txt'
        text.write_text('先定目标')
        (work/'原稿.srt').write_text('字幕')
        card = dict(title='先定\n目标',accent='目标',quote='先定目标',subtitle='从今天开始')
        main.save(work/'titles.json',dict(id=row['id'],sha256=main.digest(text),cards=[card],label='PLAN'))
        main.process(self.options(),cover_cli.cover_step,cover_cli.preview)
        result = main.read(self.batch)['items'][0]
        self.assertEqual(main.read(Path(result['version'])/'titles.json')['mode'],'text')
        png = Path(result['exports'][-1])
        self.assertEqual(png.parent.name,'Covers')
        self.assertEqual(struct.unpack('>II',png.read_bytes()[16:24]),(1080,1440))

    @unittest.skipUnless(find_spec('playwright'),'需要 --cover')
    def test_face_light(self):
        with cover_browser.cover_browser() as browser:
            page = browser.new_page()
            page.set_content('<img>')
            for level,expected in [(95,31),(120,18),(155,0)]:
                page.evaluate("""v => {
                    const c=document.createElement('canvas')
                    c.width=400; c.height=500
                    const ctx=c.getContext('2d')
                    ctx.fillStyle='rgb('+(v+10)+','+v+','+(v-10)+')'
                    ctx.fillRect(50,50,300,400)
                    ctx.fillStyle='white'
                    ctx.fillRect(180,250,5,5)
                    document.querySelector('img').src=c.toDataURL()
                }""",level)
                self.assertAlmostEqual(page.evaluate(FACE_LIGHT),expected,delta=2)
                center,highlight,edge = page.evaluate("""() => {
                    const c=document.createElement('canvas')
                    c.width=400; c.height=500
                    const ctx=c.getContext('2d')
                    ctx.drawImage(document.querySelector('img'),0,0)
                    return [200,180,0].map(x=>Array.from(ctx.getImageData(x,250,1,1).data))
                }""")
                self.assertAlmostEqual(center[1],level+expected,delta=2)
                self.assertEqual(highlight,[255]*4)
                self.assertEqual(edge,[0]*4)

    @unittest.skipUnless(find_spec('playwright'),'需要 --cover')
    def test_real_render(self):
        text = self.data/'原稿.txt'
        text.write_text('中文测试')
        row = dict(id='1',sha256=main.digest(text),text=str(text),video='')
        args = SimpleNamespace(photo=None,frame=None,size='540x960',count=3,classic=True)
        cards = [dict(template=t,title='中文\n测试',accent='测试',category='观察',subtitle='示例',quote='中文')
                 for t in ('tech','business','life')]
        def write():
            main.save(self.data/'titles.json',dict(**row,core='测试',label='TEST',cards=cards))
        write()
        first = render(self.data,row,args)
        before = [(p.name,p.stat().st_mtime_ns) for p in first.iterdir()]
        self.assertEqual(first,render(self.data,row,args))
        cards[0]['title']='测试改版'
        write()
        second = render(self.data,row,args)
        self.assertNotEqual(first,second)
        self.assertEqual(before,[(p.name,p.stat().st_mtime_ns) for p in first.iterdir()])
        self.assertEqual(len(list(second.glob('*.png'))),3)
        cards[0]['quote']='伪造原句'
        write()
        with self.assertRaises(ValueError):
            render(self.data,row,args)

if __name__=='__main__':
    unittest.main()
