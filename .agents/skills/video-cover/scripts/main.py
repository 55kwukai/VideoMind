import json
import os
import subprocess
import time
from pathlib import Path

from cover_browser import cover_browser
from engine import batch_options, common_parser, process, read, scan
from render import preview, render, PORTRAITS, POSTERS
from preferences import preferences, config_path
from formats import DEFAULTS
from source import ROOT, profile_command

def login():
    from playwright.sync_api import Error
    url = 'https://www.douyin.com/'
    try:
        with cover_browser(headless=False) as browser:
            context = browser.new_context()
            page = context.new_page()
            print('请在临时浏览器窗口中点击登录，用抖音 App 扫码。请勿关闭窗口。',flush=True)
            page.goto(url,wait_until='commit')
            deadline = time.monotonic()+300
            while time.monotonic() < deadline and not page.is_closed():
                if any(c['name'] in ('sessionid','sessionid_ss') and c['value']
                       for c in context.cookies(url)):
                    page.wait_for_timeout(3000)
                    profile_command('login',payload=json.dumps(context.cookies(url)).encode())
                    print('项目登录凭证已保存，请用 cover scan 验证主页访问。')
                    return
                page.wait_for_timeout(1500)
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
    except (Error,subprocess.SubprocessError):
        raise SystemExit('登录未完成，请检查浏览器、网络和项目目录权限后重试。') from None
    raise SystemExit('未检测到登录，请重新运行 cover login。')

def cover_step(work,row,args):
    if args.action == 'render':
        row['version'] = str(render(work,row,args))
        row['status'] = '已生成'
    elif row.get('version') and read(Path(row['version'])/'titles.json')['sha256'] != row['sha256']:
        row.pop('version')
        row['status'] = '文稿有更新，待拟标题'

def main():
    parser, sub = common_parser()
    sub.choices['scan'].add_argument('--audio',action='store_true',help='扫描时也纳入音频')
    sub.add_parser('check')
    sub.add_parser('login',help='本人扫码登录，保存本项目的抖音主页凭证')
    sub.add_parser('logout',help='删除本项目保存的抖音凭证')
    save = sub.add_parser('prefer',help='为一种表现形式保存画面模式和模板')
    save.add_argument('format',choices=DEFAULTS)
    save.add_argument('--mode',choices=('portrait','scene','text','asset'))
    save.add_argument('--style',required=True,choices=(*PORTRAITS,*POSTERS))
    p = sub.add_parser('render')
    p.add_argument('--adaptive',action='store_true',help='本次动态排版，忽略已存模板，不写配置')
    p.add_argument('--format',choices=DEFAULTS,help='指定表现形式，省略时逐条按画面识别')
    batch_options(p)
    p.add_argument('--size',help='默认 1080x1440（3:4），也支持 1080x1920')
    p.add_argument('--mode',choices=('portrait','scene','text','asset'))
    p.add_argument('--creator',help='署名，传空字符串可隐藏')
    style = p.add_mutually_exclusive_group()
    style.add_argument('--style',type=str.lower,choices=(*PORTRAITS,'d','b','a',*POSTERS))
    style.add_argument('--classic',action='store_true',help='使用原有非抠图模板')
    source = p.add_mutually_exclusive_group()
    source.add_argument('--photo',type=Path)
    source.add_argument('--frame',type=float)
    p.add_argument('--count',type=int,default=1,help='每条视频的封面数，默认 1')
    args = parser.parse_args()
    testing = bool(os.getenv('VIDEOMIND_TEST_DIR'))
    if testing and args.action in ('login','logout'):
        parser.error('隔离测试不允许更改项目登录状态')
    if args.action == 'login' and not (ROOT/'tools/dl-env/bin/python').is_file():
        parser.error('抖音主页登录需要运行 ./setup.sh --all')
    if args.action == 'check':
        from doctor import check
        check('cover')
    elif args.action == 'prefer':
        from engine import save as write_config
        mode = args.mode or DEFAULTS[args.format][0]
        if (mode=='portrait') != (args.style in PORTRAITS) or (args.format=='podcast' and mode=='scene'):
            parser.error('模板与画面模式不兼容，请同时指定合适的 --mode')
        pref = preferences()
        pref[args.format+'.mode'] = mode
        pref[args.format+'.style'] = args.style
        path = config_path()
        path.parent.mkdir(parents=True,exist_ok=True)
        write_config(path,pref)
        print(args.format,mode,args.style,path)
    elif args.action == 'render':
        pref = preferences()
        args.prefs = pref
        if args.adaptive and (args.style or args.mode or args.classic or args.photo):
            parser.error('--adaptive 请勿与指定样式、模式或照片一起使用')
        if args.classic and args.mode:
            parser.error('--classic 和 --mode 不能同时使用')
        if args.creator is None:
            args.creator = pref.get('creator','')
        if pref.get('ratio','3:4') not in ('3:4','9:16'):
            parser.error('ratio 支持 3:4 或 9:16')
        if not args.size:
            args.size = {'3:4':'1080x1440','9:16':'1080x1920'}[pref.get('ratio','3:4')]
        args.explicit_mode = bool(args.mode)
        args.explicit_style = bool(args.style)
        args.mode = args.mode or pref.get('mode')
        style_name = (args.style or pref.get('style','')).lower()
        if args.mode not in (None,'portrait','scene','text','asset'):
            parser.error('请检查个人配置中的 mode')
        if style_name not in (*PORTRAITS,*POSTERS,'a','b','d',''):
            parser.error('请检查个人配置中的 style')
        args.style = PORTRAITS.get(style_name,style_name if style_name in POSTERS else style_name.upper() or 'D')
        process(args,cover_step,preview)
    elif args.action == 'login':
        login()
    elif args.action == 'logout':
        (ROOT/'.cache/douyin-auth/cookies.json').unlink(missing_ok=True)
        print('已清除本项目保存的抖音凭证。')
    elif args.action == 'scan':
        os.environ['DOUYIN_COVER_SESSION'] = '0' if testing else '1'
        scan(args,audio=args.audio)
    else:
        process(args,cover_step,preview)

if __name__ == '__main__':
    main()
