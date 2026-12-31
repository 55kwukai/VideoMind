import hashlib
import json
import re
import sys
import time
from task_cache import task
from datetime import datetime

from delivery import export_summary
from runtime_trace import emit, span

from engine import DATA, digest, common_parser, process, read, scan, save as save_json

def store_summary(batch, only, markdown, author=None, tags=None):
    record = DATA/'batches'/f'{batch}.json'
    state = read(record)
    items = state['items']
    indexes = only or list(range(1,len(items)+1))
    if not markdown.strip() or not indexes:
        raise SystemExit('缺少摘要或素材')
    if len(set(indexes)) != len(indexes):
        raise SystemExit('来源序号重复')
    if re.search(r'file:/|/(?:Users|Volumes|private|tmp|home)/|~/', '\n'.join([markdown,author or '',*(tags or [])]), re.I):
        raise SystemExit('请先移除本机路径再导出摘要')
    selected, sources, links = [], [], []
    for i in indexes:
        if not 1 <= i <= len(items):
            raise SystemExit('序号超出批次范围')
        row = items[i-1]
        work = DATA/'works'/row['id']
        text = work/'修订.txt' if (work/'修订.txt').exists() else work/'原稿.txt'
        if not row.get('text') or not text.exists() or digest(text) != row['sha256'] or '失败' in row['status']:
            raise SystemExit(f'第 {i} 条未完成或文稿已变更，请重新 run 并核对摘要')
        selected.append(row)
        source = f'https://www.douyin.com/video/{row["id"]}' if row['id'].isdigit() else '本地素材'
        edition = '修订稿' if text.name == '修订.txt' else '原稿'
        sources.append(f'- 来源 {i} · {source} · {edition}')
        links.append(f'- [{i} · {row["id"]}]({text.as_uri()}) · [字幕]({(work/"原稿.srt").as_uri()})')
    heading = re.search(r'^# ([^\n]+)', markdown, re.MULTILINE)
    meta = dict(title=heading[1].strip() if heading else ('多文件汇总' if len(selected)>1 else '单篇总结'),
                date=datetime.strptime(batch[:8],'%Y%m%d').date().isoformat(),
                sources=indexes)
    if author:
        meta['author'] = author
    if tags:
        meta['tags'] = tags
    header = '\n'.join(f'{k}: {json.dumps(v,ensure_ascii=False)}' for k,v in meta.items())
    document = f'---\n{header}\n---\n\n{markdown.strip()}'
    public = document+'\n\n## 来源\n\n'+'\n'.join(sources)+'\n'
    body = document+'\n\n## 来源\n\n'+'\n'.join(links)+'\n'
    key = hashlib.sha256(body.encode()).hexdigest()[:16]
    directory = work/'summaries' if len(indexes)==1 else DATA/'summaries'/batch
    directory.mkdir(parents=True,exist_ok=True)
    path = directory/f'{key}.md'
    if not path.exists():
        with path.open('x',encoding='utf-8') as out:
            out.write(body)
    output = export_summary(selected,public)
    for row in selected:
        row['completed_at'] = time.time()
    save_json(record,state)
    emit('summary.export', items=indexes, heading=bool(heading))
    print('export:',output)
    print(path)

def main():
    parser, sub = common_parser()
    sub.add_parser('check')
    save = sub.add_parser('save',help='从标准输入保存本次会话撰写的 Markdown 摘要')
    save.add_argument('batch')
    save.add_argument('--only',nargs='+',type=int)
    save.add_argument('--author')
    save.add_argument('--tag',action='append')
    args = parser.parse_args()
    if args.action == 'check':
        from doctor import check
        check('summary')
    elif args.action == 'scan':
        scan(args,audio=True)
    elif args.action == 'run':
        process(args)
    else:
        markdown = sys.stdin.read()
        with span('summary.save', batch=args.batch), task(DATA,args.batch):
            store_summary(args.batch,args.only,markdown,args.author,args.tag)

if __name__ == '__main__':
    main()
