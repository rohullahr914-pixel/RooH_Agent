import base64
import re
import httpx

with httpx.Client(timeout=20, follow_redirects=True) as c:
    t = c.get('https://docs.flutter.dev/install/archive').text
    print([x for x in re.findall(r'(?:src|href)="([^"]+)"', t) if 'release' in x or x.endswith('.js')][-30:], flush=True)
    for u in ['https://storage.googleapis.com/flutter_infra_release/flutter/releases/releases_linux.json',
              'https://storage.googleapis.com/flutter_infra_release/flutter/releases/stable/windows/flutter_windows_3.50.1-stable.zip',
              'https://storage.googleapis.com/dart-archive/channels/stable/release/latest/VERSION']:
        try:
            r = c.get(u) if not u.endswith('.zip') else c.head(u)
            print(u, r.status_code, r.text[:300], flush=True)
        except Exception as e:
            print(type(e).__name__, flush=True)
    j = c.get('https://api.github.com/repos/flutter/flutter/contents/bin/internal/engine.version?ref=stable').json()
    print('engine', base64.b64decode(j.get('content', '')).decode(), flush=True)
