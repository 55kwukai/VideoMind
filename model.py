"""Download pinned MLX weights, resuming verified-size ranges."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import file_digest
from pathlib import Path
import subprocess

base = 'https://huggingface.co/mlx-community/whisper-large-v3-turbo/resolve/a4aaeec0636e6fef84abdcbe3544cb2bf7e9f6fb/'
root = Path(__file__).resolve().parent / '.cache/models/turbo'
root.mkdir(parents=True, exist_ok=True)
size = 1613977612
step = 16 * 1024**2

def fetch(start):
    end = min(start + step, size)
    part = root / f'{start}.part'
    for attempt in range(5):
        offset = part.stat().st_size if part.exists() else 0
        if offset == end-start:
            return part
        with part.open('ab') as dest:
            subprocess.run(['curl','-fsSL','--max-time','300','--range',f'{start+offset}-{end-1}',
                            '--max-filesize',str(end-start-offset),base+name+'?download=true'],stdout=dest)
    if part.stat().st_size != end-start:
        raise ValueError('incomplete range')
    return part

def valid(path):
    if not path.exists():
        return False
    with path.open('rb') as f:
        return file_digest(f,'sha256').hexdigest() == digest

for name,digest in [('config.json','b34fc29e4e11e0a25e812775dd67f4dd16fc2c8eb43d28ae25ff7d660ecb6379'),
                    ('weights.safetensors','951ed3fc1203e6a62467abb2144a96ce7eafca8fa77e3704fdb8635ff3e7f8a6')]:
    path = root/name
    if valid(path):
        continue
    temp = path.with_suffix('.tmp')
    if name == 'config.json':
        subprocess.run(['curl','-fsSL',base+name,'-o',temp],check=True)
    else:
        with ThreadPoolExecutor(12) as pool, temp.open('wb') as out:
            for part in pool.map(fetch,range(0,size,step)):
                out.write(part.read_bytes())
    if not valid(temp):
        raise ValueError('model checksum mismatch')
    temp.replace(path)
    if name.endswith('safetensors'):
        for part in root.glob('[0-9]*.part'):
            part.unlink()
    print(name,'verified')
