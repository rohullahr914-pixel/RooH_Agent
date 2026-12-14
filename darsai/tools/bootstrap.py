"""Download build dependencies from their publishers into ignored local SDK folder."""
import io
import json
import subprocess
import sys
import zipfile
from pathlib import Path
import httpx

ROOT = Path(__file__).resolve().parent / 'sdk'
ROOT.mkdir(exist_ok=True)


def download(url, path):
    with httpx.Client(timeout=120, follow_redirects=True) as c:
        with c.stream('GET', url) as r:
            r.raise_for_status()
            with path.open('wb') as f:
                for block in r.iter_bytes(1024 * 1024):
                    f.write(block)
    print(path.name, path.stat().st_size, flush=True)


def flutter():
    archive = ROOT / 'flutter.zip'
    download('https://codeload.github.com/flutter/flutter/zip/refs/heads/stable', archive)
    with zipfile.ZipFile(archive) as z:
        z.extractall(ROOT)
    (ROOT / 'flutter-stable').rename(ROOT / 'flutter')
    subprocess.run(['git', 'init'], cwd=ROOT / 'flutter', check=True)
    subprocess.run(['git', 'add', '.'], cwd=ROOT / 'flutter', check=True, stdout=subprocess.DEVNULL)
    subprocess.run(['git', '-c', 'user.name=DarsAI Build', '-c', 'user.email=build@example.invalid', 'commit', '-qm', 'Local stable SDK bootstrap'], cwd=ROOT / 'flutter', check=True)


def wheels():
    # pip network may be unavailable even when the HTTP client can reach PyPI.
    for name, version in [('beautifulsoup4', '4.14.2'), ('soupsieve', '2.8'), ('PyMuPDF', '1.26.6')]:
        with httpx.Client(timeout=30) as c:
            data = c.get(f'https://pypi.org/pypi/{name}/{version}/json').json()
        wheel = next(x for x in data['urls'] if x['filename'].endswith('py3-none-any.whl') or ('win_amd64' in x['filename'] and ('cp310-abi3' in x['filename'] or 'cp313' in x['filename'])))
        target = ROOT / wheel['filename']
        download(wheel['url'], target)
        subprocess.run([sys.executable, '-m', 'pip', 'install', '--no-deps', str(target)], check=True)


if __name__ == '__main__':
    {'flutter': flutter, 'wheels': wheels}[sys.argv[1]]()
