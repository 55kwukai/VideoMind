import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SKILLS = Path(__file__).resolve().parents[1]/'.agents/skills'
SUMMARY = SKILLS/'media-summary/scripts/summary'
COVER = SKILLS/'video-cover/scripts/cover'

class Summary(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.data = self.root/'out'
        (self.root/'录音.M4A').write_bytes(b'audio')
        (self.root/'视频.mp4').write_bytes(b'video')

    def call(self, *args, body='', ok=True):
        result = subprocess.run(args,cwd=self.root,input=body,text=True,capture_output=True,
                                env=dict(os.environ,VIDEOMIND_DATA=str(self.data),
                                         VIDEOMIND_OUTPUT=str(self.root/'成品')))
        self.assertEqual(result.returncode==0,ok,result.stderr+result.stdout)
        return result.stdout

    def scan(self, tool):
        batch = self.call(tool,'scan','.','视频.mp4').splitlines()[-1].split()[1]
        rows = json.loads((self.data/'batches'/f'{batch}.json').read_text())['items']
        return batch, rows

    def test_trace_across_commands(self):
        trace = self.root/'events.jsonl'
        with patch.dict(os.environ, VIDEOMIND_TRACE=str(trace), VIDEOMIND_RUN_ID='trial-1'):
            batch, rows = self.scan(SUMMARY)
            for row in rows:
                work = self.data/'works'/row['id']
                work.mkdir(parents=True)
                (work/'原稿.txt').write_text('private-transcript')
                (work/'原稿.srt').touch()
            self.call(SUMMARY,'run',batch)
            self.call(SUMMARY,'save',batch,body='',ok=False)
            self.call(SUMMARY,'save',batch,body='# private-note')
        raw = trace.read_text()
        events = [json.loads(line) for line in raw.splitlines()]
        self.assertTrue(all(e['v']==1 and e['run_id']=='trial-1' and e['batch']==batch for e in events))
        self.assertEqual([e['item'] for e in events if e['event']=='transcript.cache' and e['hit']],[1,2])
        self.assertIn('summary.save.error',[e['event'] for e in events])
        self.assertEqual(events[-2]['items'],[1,2])
        self.assertEqual(events[-1]['event'],'summary.save.ok')
        self.assertNotIn('private-',raw)
        self.assertNotIn(str(self.root),raw)

    def test_shared_cache(self):
        batch, rows = self.scan(SUMMARY)
        cover = self.call(COVER,'scan','视频.mp4').splitlines()[-1].split()[1]
        videos = json.loads((self.data/'batches'/f'{cover}.json').read_text())['items']
        self.assertEqual(len(rows),2)
        self.assertEqual(videos,[r for r in rows if r['title']=='视频.mp4'])
        for row in rows:
            work = self.data/'works'/row['id']
            work.mkdir(parents=True)
            (work/'原稿.txt').write_text('保密正文')
            (work/'原稿.srt').write_text('字幕')
        self.assertNotIn('保密正文',self.call(SUMMARY,'run',batch))
        self.assertFalse((self.data/'previews').exists())
        self.call(COVER,'run',cover)
        path = Path(self.call(SUMMARY,'save',batch,body='汇总').splitlines()[-1])
        self.assertEqual(path.read_text().count('[字幕]'),2)
        self.assertEqual(str(path),self.call(SUMMARY,'save',batch,body='汇总').splitlines()[-1])
        args = (SUMMARY,'save',batch,'--only','1')
        old = Path(self.call(*args,body='旧摘要').splitlines()[-1])
        original = old.read_text()
        (old.parent.parent/'修订.txt').write_text('修订内容')
        self.call(*args,body='过期摘要',ok=False)
        self.call(SUMMARY,'run',batch,'--only','1')
        new = Path(self.call(*args,body='新摘要').splitlines()[-1])
        self.assertIn((old.parent.parent/'修订.txt').as_uri(),new.read_text())
        self.assertEqual(old.read_text(),original)

    def test_summary_export(self):
        batch, rows = self.scan(SUMMARY)
        for row in rows:
            work = self.data/'works'/row['id']
            work.mkdir(parents=True)
            (work/'原稿.txt').write_text('保密正文')
            (work/'原稿.srt').write_text('字幕')
        self.call(SUMMARY,'run',batch)
        args = (SUMMARY,'save',batch,'--only','2','1','--author','作者','--tag','学习')
        self.call(*args,body='[本机](file:///Users/private)',ok=False)
        result = self.call(*args,body='# 比较记录\n来源 2 · 00:10').splitlines()
        self.assertFalse((self.root/'成品/Transcripts').exists())
        saved = json.loads((self.data/'batches'/f'{batch}.json').read_text())
        self.assertTrue(all(row.get('completed_at') for row in saved['items']))
        public = Path(result[0].removeprefix('export: '))
        self.assertEqual(public.parent,self.root/'成品/Summaries')
        body = public.read_text()
        for value in ['title: "比较记录"','tags: ["学习"]','author: "作者"','sources: [2, 1]','来源 2 · 本地素材']:
            self.assertIn(value,body)
        for value in ['保密正文','file:',str(self.root),rows[0]['id']]:
            self.assertNotIn(value,body)
        self.assertIn('file:',Path(result[-1]).read_text())

    def test_prompt_routes(self):
        skill = SKILLS/'media-summary'
        for name in ['general','deep-reading','meeting','interview','synthesis']:
            prompt = f'prompts/{name}.md'
            self.assertIn(f'({prompt})',(skill/'SKILL.md').read_text())
            self.assertTrue((skill/prompt).read_text().startswith('# '))

    def test_unsupported_link(self):
        out = self.call(SUMMARY,'scan','https://example.org/item?token=secret',ok=False)
        self.assertIn('本地文件',out)
        self.assertNotIn('secret',out)

    def test_unprocessed(self):
        batch,_ = self.scan(SUMMARY)
        self.call(SUMMARY,'save',batch,body='未完成',ok=False)
        self.assertFalse((self.data/'summaries').exists())
