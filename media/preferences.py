"""Creator settings live outside both installable skills."""
import json
import os
from pathlib import Path

def config_path():
    default = Path(__file__).resolve().parents[1] / 'videomind.local.json'
    return Path(os.getenv('VIDEOMIND_CONFIG', default)).expanduser()

def preferences():
    path = config_path()
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
        if isinstance(data, dict) and all(isinstance(v, str) for v in data.values()):
            return data
    except json.JSONDecodeError:
        pass
    raise SystemExit(f'请检查 {path}，配置应为 JSON 对象，字段值使用字符串')
