"""Fetch an OFL font and its license from the publisher's Google Fonts repo."""
import base64
from pathlib import Path
import httpx

root = Path(__file__).resolve().parents[1] / 'mobile/assets/fonts'
root.mkdir(exist_ok=True)
with httpx.Client(timeout=25, follow_redirects=True) as client:
    for name, output in [('Vazirmatn[wght].ttf', 'Vazirmatn.ttf'), ('OFL.txt', 'OFL.txt')]:
        r = client.get('https://api.github.com/repos/google/fonts/contents/ofl/vazirmatn/' + name)
        r.raise_for_status()
        j = r.json()
        if j.get('encoding') != 'base64':
            raise RuntimeError('Expected base64 content')
        content = base64.b64decode(j['content'])
        (root / output).write_bytes(content)
        print(output, len(content), flush=True)
