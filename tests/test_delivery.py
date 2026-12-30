import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'media'))
import delivery
import engine


class Delivery(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name).resolve()
        self.enterContext(patch.dict(os.environ, {'DOUYIN_DATA':tmp.name}, clear=True))
        self.row = dict(id='1', published='2026-12-01T00:00:00', title='标题 #分享')

    def test_roots(self):
        self.assertEqual(delivery.output_root(self.data), self.data/'Exports')
        os.environ['VIDEOMIND_DATA'] = str(self.data/'custom')
        self.assertEqual(delivery.data_root(), self.data/'custom')
        with patch.dict(os.environ, {}, clear=True), patch.object(Path,'home', return_value=self.data):
            self.assertEqual(delivery.data_root(), self.data/'Movies/VideoMind')
            with patch.object(delivery,'preferences',return_value={'output':str(self.data/'vault')}):
                self.assertEqual(delivery.output_root(delivery.data_root()), self.data/'vault')
            legacy = self.data/'Movies/douyin-cover'
            legacy.mkdir(parents=True)
            self.assertEqual(delivery.data_root(), legacy)

    def test_profile_message(self):
        self.enterContext(patch.object(engine,'DATA',self.data))
        args = SimpleNamespace(sources=['https://www.douyin.com/user/example?token=private'],
                               since='', until='', limit=None, exclude=[])
        reason = '主页功能需要 ./setup.sh --all'
        with patch.object(engine.source,'online',side_effect=engine.source.ProfileError(reason)):
            with self.assertRaises(SystemExit):
                engine.scan(args)
        failure = engine.read(next((self.data/'batches').glob('*.json')))['failures'][0]
        self.assertNotIn('private',failure['source'])
        self.assertEqual(failure['error'],reason)

    def test_safe_summary(self):
        os.environ['VIDEOMIND_OUTPUT'] = str(self.data/'notes')
        rows = [self.row, self.row]
        md = '---\n---\n# ../链接: /' + '测试'*200
        path = delivery.export_summary(rows, md)
        self.assertEqual(path.parent, self.data/'notes/Summaries')
        self.assertTrue(path.name.startswith('2026-12-01 链接'))
        self.assertEqual(delivery.export_summary(rows, md), path)
        path.write_text('人工修订')
        self.assertNotEqual(delivery.export_summary(rows, md), path)
        self.assertEqual(path.read_text(), '人工修订')

    def test_process(self):
        self.enterContext(patch.object(engine,'DATA',self.data))
        self.enterContext(patch.object(engine.source,'acquire',return_value=self.data/'test.mp4'))
        work = self.data/'works/1'
        work.mkdir(parents=True)
        (work/'原稿.txt').write_text('原稿')
        (work/'原稿.srt').write_text('字幕')
        batch = self.data/'batches/demo.json'
        engine.save(batch, dict(items=[self.row], failures=[]))
        def render(work,row,args):
            (work/'1.png').write_bytes(b'png')
            row.update(version=str(work), status='已生成')
        args = SimpleNamespace(action='render', batch='demo', file=None, only=None, model=self.data, count=1)
        engine.process(args, render)
        png, = map(Path,engine.read(batch)['items'][0]['exports'])
        self.assertFalse((self.data/'Exports/Transcripts').exists())
        args.action = 'run'
        args.export = 'both'
        engine.process(args)
        txt,srt = map(Path,engine.read(batch)['items'][0]['exports'])
        self.assertEqual(png.name, '2026-12-01 标题.png')
        self.assertEqual(png.read_bytes(), b'png')
        txt.write_text('用户编辑')
        (work/'修订.txt').write_text('修订')
        args.action = 'run'
        engine.process(args)
        row = engine.read(batch)['items'][0]
        self.assertNotIn('version', row)
        newtxt,newsrt = map(Path,row['exports'])
        self.assertEqual(newtxt.stem, newsrt.stem)
        self.assertEqual(newtxt.read_text(),'修订')
        self.assertEqual(txt.read_text(),'用户编辑')
        self.assertEqual(srt.read_text(),'字幕')
