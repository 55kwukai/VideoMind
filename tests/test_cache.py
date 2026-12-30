import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'media'))
import engine
import task_cache


class Cache(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.data = self.root/'data'
        self.enterContext(patch.object(engine,'DATA',self.data))
        self.enterContext(patch.dict(os.environ,VIDEOMIND_OUTPUT=str(self.root/'out')))
        self.local = self.root/'原片.mov'
        self.local.write_bytes(b'video')
        self.row = next(engine.source.resolve(str(self.local),engine.VIDEO))
        self.work = self.data/'works'/self.row['id']
        self.path = self.data/'batches/20261230-000001-000001.json'
        engine.save(self.path, dict(cache=1,items=[self.row],failures=[]))
        self.args = SimpleNamespace(action='run',batch=self.path.stem,file=None,only=None,model=self.root)
        def transcribe(media,work,model):
            (work/'原稿.txt').write_text('测试')
            (work/'原稿.srt').write_text('字幕')
        self.enterContext(patch.object(engine,'transcribe',side_effect=transcribe))

    def expire(self, hours=25):
        with patch('task_cache.time.time',return_value=time.time()+hours*3600):
            task_cache.expire(self.data)

    def test_local_no_copy_and_explicit_exports(self):
        engine.process(self.args)
        self.assertFalse((self.root/'out').exists())
        self.assertFalse((self.work/'original.mov').exists())
        self.expire()
        self.assertTrue((self.work/'原稿.txt').exists())
        for kind in ['txt','srt','both']:
            self.args.export = kind
            engine.process(self.args)
            paths = engine.read(self.path)['items'][0]['exports']
            self.assertEqual([Path(p).suffix for p in paths],['.txt','.srt'] if kind=='both' else ['.'+kind])
        self.expire(23)
        self.assertTrue(self.work.exists())
        self.expire()
        self.assertFalse(self.work.exists())
        self.assertFalse(self.path.exists())
        self.assertEqual(self.local.read_bytes(),b'video')
        self.assertTrue(all(Path(p).exists() for p in paths))
        with self.assertRaisesRegex(SystemExit,'过期'):
            engine.process(self.args)

    def test_shared_and_manual_data(self):
        self.args.export = 'txt'
        engine.process(self.args)
        other = self.path.with_name('20261230-000002-000001.json')
        engine.save(other,dict(cache=1,items=[dict(self.row,status='已转写')]))
        self.expire()
        self.assertTrue((self.work/'原稿.txt').exists())
        (self.work/'修订.txt').write_text('保留')
        (self.work/'titles.json').symlink_to(self.local)
        (self.work/'misc.md').write_text('自备')
        engine.save(other,dict(cache=1,items=[dict(self.row,completed_at=time.time())]))
        self.expire()
        self.assertFalse((self.work/'原稿.txt').exists())
        for name in ['修订.txt','misc.md','titles.json']:
            self.assertTrue((self.work/name).exists())
        self.assertTrue(self.local.exists())

    def test_failed_and_legacy(self):
        self.args.export = 'txt'
        self.local.write_bytes(b'changed')
        with self.assertRaises(SystemExit):
            engine.process(self.args)
        self.expire()
        self.assertTrue(self.work.exists())
        self.assertTrue(self.path.exists())
        self.local.write_bytes(b'video')
        (self.work/'.videomind-cache').unlink()
        engine.process(self.args)
        self.expire()
        self.assertTrue((self.work/'原稿.txt').exists())

    def test_partial_batch(self):
        self.args.export = 'srt'
        engine.process(self.args)
        record = engine.read(self.path)
        record['items'].append(dict(id='2',status='待处理'))
        engine.save(self.path,record)
        self.expire()
        self.assertFalse(self.work.exists())
        self.assertTrue(self.path.is_file())

    def test_remote_cleanup(self):
        row = dict(id='123',source='https://www.douyin.com/video/123',title='测试')
        engine.save(self.path,dict(cache=1,items=[row],failures=[]))
        self.args.export = 'txt'
        with patch.object(engine.source,'download',side_effect=lambda _,p:p.write_bytes(b'1234ftyp')):
            engine.process(self.args)
        work = self.data/'works/123'
        self.assertTrue((work/'original.mp4').is_file())
        version = work/'versions/0123456789abcdef'
        version.mkdir(parents=True)
        (version/'1.png').write_bytes(b'png')
        batch = engine.read(self.path)
        batch['items'][0]['completed_at'] = time.time()
        engine.save(self.path,batch)
        self.expire()
        self.assertFalse(work.exists())


class Experiment(unittest.TestCase):
    def test_isolated_paths_and_config(self):
        import subprocess
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp)/'prefs.json'
            config.write_text('{}')
            result = subprocess.run([root/'tests/experiment.sh','/bin/bash','-ec',
                '"$C" prefer podcast --style ink; test -f "$VIDEOMIND_CONFIG"; '
                'test "$VIDEOMIND_DATA" = "$VIDEOMIND_TEST_DIR/work"; '
                'test "$VIDEOMIND_OUTPUT" = "$VIDEOMIND_TEST_DIR/outputs"'],env=dict(os.environ,VIDEOMIND_CONFIG=str(config)),
                capture_output=True,text=True,check=True)
            run = Path(result.stdout.splitlines()[0].split(' ',1)[1])
            self.assertEqual(run.parent,root/'.cache/experiments')
            self.assertEqual(config.read_text(),'{}')
            (run/'preferences.json').unlink()
            (run/'.videomind-experiment').unlink()
            run.rmdir()

    def test_expire_only_inactive_marked_runs(self):
        import fcntl
        from experiment import expire_runs, MARKER
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            old, active, fresh, legacy, outside = [root/name for name in
                ('run.11111111','run.22222222','run.33333333','run.44444444','outside')]
            for path in (old, active, fresh, legacy, outside):
                path.mkdir()
                if path != legacy:
                    (path/MARKER).touch()
                    if path != fresh:
                        os.utime(path/MARKER, (1,1))
            (root/'run.55555555').symlink_to(outside)
            (old/'outputs').symlink_to(outside)
            (outside/'source.mp4').touch()
            with (active/MARKER).open('rb') as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                expire_runs(root)
                self.assertTrue(active.exists())
            self.assertFalse(old.exists())
            self.assertTrue(fresh.exists())
            self.assertTrue(legacy.exists())
            self.assertTrue((outside/'source.mp4').exists())
            expire_runs(root)
            self.assertFalse(active.exists())
