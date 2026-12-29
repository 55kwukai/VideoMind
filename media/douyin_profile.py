"""Run only in downloader's isolated interpreter. Never echo raw upstream data."""
import asyncio
import json
import logging
import os
from pathlib import Path
import sys

logging.disable(logging.CRITICAL)
sys.path.insert(0, str(Path(sys.executable).parents[2] / 'downloader'))
from core.api_client import DouyinAPIClient
from agent_mode import state
from agent_mode.login_cmd import cookies_to_dict
from agent_mode.login_import import has_session

async def posts(uid, cookies):
    cursor = 0
    rows = {}
    async with DouyinAPIClient(cookies) as api:
        while True:
            page = await api.get_user_post(uid, cursor)
            if page['status_code'] or page['pagination_missing'] or page['items_missing']:
                raise ValueError
            for item in page['items']:
                if not item.get('images') and item.get('video'):
                    key = str(item['aweme_id'])
                    rows[key] = [key,item.get('desc',''),int(item['create_time'])]
            if not page['has_more']:
                break
            if not page['items'] or page['max_cursor'] == cursor:
                raise ValueError
            cursor = page['max_cursor']
            await asyncio.sleep(1)
    return list(rows.values())

def main():
    os.environ['DOUYIN_DL_HOME'] = str(Path(__file__).resolve().parents[1]/'.cache/douyin-auth')
    action = sys.argv[1]
    if action == 'login':
        cookies = cookies_to_dict(json.load(sys.stdin))
        if not has_session(cookies):
            raise SystemExit(1)
        state.write_cookies(cookies)
    elif action == 'logout':
        state.cookies_path().unlink(missing_ok=True)
    elif action in ('profile','public'):
        cookies = state.read_cookies() if action == 'profile' else {}
        if action == 'profile' and state.cookies_path().exists() and not has_session(cookies):
            raise SystemExit(1)
        print(json.dumps(asyncio.run(posts(sys.argv[2], cookies))))

if __name__ == '__main__':
    main()
