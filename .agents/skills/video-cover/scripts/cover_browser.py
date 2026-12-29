"""One project-local browser for cover rendering and interactive login."""
from contextlib import contextmanager
import os
from pathlib import Path
import subprocess
import sys

from source import ROOT

CACHE = ROOT/'.cache/playwright'
CHROME = Path('Google Chrome.app/Contents/MacOS/Google Chrome')

def system_chrome():
    for folder in (Path('/Applications'), Path.home()/'Applications'):
        path = folder/CHROME
        if path.is_file() and os.access(path,os.X_OK):
            return path

def executable(pw):
    chrome = system_chrome()
    if chrome:
        return chrome
    path = Path(pw.chromium.executable_path)
    if not path.is_relative_to(CACHE):
        raise ValueError('Playwright 浏览器目录不在项目缓存内，请通过 cover 启动')
    if not path.is_file():
        print('未找到 Chrome，首次下载 Chromium 到',CACHE,flush=True)
        try:
            subprocess.run([sys.executable,'-m','playwright','install','--no-shell','chromium'],
                           check=True,env={**os.environ,'PLAYWRIGHT_BROWSERS_PATH':str(CACHE)})
        except subprocess.CalledProcessError:
            raise ValueError('Chromium 下载失败，请检查网络及项目缓存权限后重试') from None
    return path

@contextmanager
def cover_browser(headless=True):
    from playwright.sync_api import sync_playwright
    # The driver resolves its browser registry when it starts.
    previous = os.environ.get('PLAYWRIGHT_BROWSERS_PATH')
    os.environ['PLAYWRIGHT_BROWSERS_PATH'] = str(CACHE)
    try:
        with sync_playwright() as pw:
            with pw.chromium.launch(executable_path=str(executable(pw)),headless=headless) as browser:
                yield browser
    finally:
        if previous is None:
            os.environ.pop('PLAYWRIGHT_BROWSERS_PATH',None)
        else:
            os.environ['PLAYWRIGHT_BROWSERS_PATH'] = previous
