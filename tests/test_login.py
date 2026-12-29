import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class Login(unittest.TestCase):
    @unittest.skipUnless((ROOT/'tools/dl-env/bin/python').exists(),'需要 --all')
    def test_project_session(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/'media').mkdir()
            script = root/'media/douyin_profile.py'
            shutil.copy(ROOT/'media/douyin_profile.py',script)
            path = root/'.cache/douyin-auth/cookies.json'
            python = ROOT/'tools/dl-env/bin/python'
            def invoke(action, cookies=None):
                result = subprocess.run([python,'-B',script,action],capture_output=True,
                                        input=json.dumps(cookies).encode())
                self.assertNotIn(b'test-secret',result.stdout+result.stderr)
                return result.returncode
            self.assertEqual(invoke('login',[
                dict(domain='.douyin.com',name='sessionid',value='test-secret'),
                dict(domain='other.example',name='sessionid',value='other')]),0)
            self.assertEqual(path.stat().st_mode & 0o777,0o600)
            self.assertEqual(invoke('login',[]),1)
            self.assertEqual(json.loads(path.read_text()),{'sessionid':'test-secret'})
            # Exercise the real profile entry point without contacting Douyin.
            probe = """
import sys
from unittest.mock import MagicMock, patch
import douyin_profile as profile
api = MagicMock()
api.__aenter__.return_value.get_user_post.return_value = dict(
    status_code=0,pagination_missing=False,items_missing=False,items=[],has_more=False)
with patch.object(profile,'DouyinAPIClient',return_value=api) as client:
    for mode in ('profile','public'):
        sys.argv = ['profile.py',mode,'example']
        profile.main()
        assert bool(client.call_args.args[0].get('sessionid')) == (mode=='profile' and profile.state.cookies_path().exists())
"""
            subprocess.run([python,'-B','-c',probe],cwd=script.parent,check=True)
            self.assertEqual(invoke('logout'),0)
            self.assertFalse(path.exists())
            subprocess.run([python,'-B','-c',probe],cwd=script.parent,check=True)
