import subprocess
import sys
from pathlib import Path
import httpx

root = Path(__file__).resolve().parent / 'sdk'
root.mkdir(exist_ok=True)
with httpx.Client(timeout=25, follow_redirects=True) as client:
    for name in ['tree-sitter', 'tree-sitter-dart']:
        j = client.get(f'https://pypi.org/pypi/{name}/json').json()
        wheel = next(x for x in j['urls'] if 'win_amd64' in x['filename'] and any(v in x['filename'] for v in ['cp310-abi3', 'cp313-cp313', 'cp39-abi3', 'cp38-abi3', 'cp311-abi3']))
        target = root / wheel['filename']
        r = client.get(wheel['url'])
        r.raise_for_status()
        target.write_bytes(r.content)
        print(target.name, len(r.content), flush=True)
        subprocess.run([sys.executable, '-m', 'pip', 'install', '--no-deps', str(target)], check=True)
