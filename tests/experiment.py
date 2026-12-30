"""Keep disposable developer runs separate from ordinary Skill deliveries."""
import fcntl
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

MARKER = '.videomind-experiment'


def expire_runs(root):
    cutoff = time.time() - 24 * 3600
    for run in root.glob('run.????????'):
        marker = run/MARKER
        if run.is_symlink() or marker.is_symlink() or not marker.is_file():
            continue
        try:
            with marker.open('rb') as lock:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                if marker.stat().st_mtime <= cutoff:
                    shutil.rmtree(run)
        except (BlockingIOError, FileNotFoundError):
            continue
        except OSError as error:
            print(f'未能清理测试目录 {run}：{error}', file=sys.stderr)


def main():
    root = Path.cwd()/'.cache/experiments'
    if root.resolve() != root:
        sys.exit('测试目录不能指向其他位置')
    root.mkdir(parents=True, exist_ok=True)
    expire_runs(root)
    run = Path(tempfile.mkdtemp(prefix='run.', dir=root))
    os.environ.update(VIDEOMIND_DATA=str(run/'work'), VIDEOMIND_OUTPUT=str(run/'outputs'),
                      VIDEOMIND_CONFIG=str(run/'preferences.json'), VIDEOMIND_TEST_DIR=str(run))
    with (run/MARKER).open('xb') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        print(f'本次测试目录 {run}', flush=True)
        print('测试结束 24 小时后，下次启动测试会清理整个目录。需要保留的成品请另存。', file=sys.stderr)
        try:
            return subprocess.call(sys.argv[1:] or ['/bin/bash', '--norc'], pass_fds=(lock.fileno(),))
        finally:
            os.utime(lock.fileno())


if __name__ == '__main__':
    sys.exit(main())
