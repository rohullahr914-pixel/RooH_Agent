"""Create a reviewable source archive without secrets, SDKs or student state."""
import hashlib
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

root = Path(__file__).resolve().parents[1]
destination = root / 'deliverables'
destination.mkdir(exist_ok=True)
archive = destination / 'DarsAI-source.zip'
excluded = {'deliverables', 'sdk', '__pycache__', '.pytest_cache', '.dart_tool', '.venv', 'build', '.git', 'books', 'extracted'}
with ZipFile(archive, 'w', ZIP_DEFLATED) as output:
    for path in sorted(root.rglob('*')):
        relative = path.relative_to(root)
        if not path.is_file() or any(part in excluded for part in relative.parts):
            continue
        if path.name in {'.env', 'key.properties', 'local.properties'} or path.suffix in {'.jks', '.keystore', '.pyc', '.log'} or '.sqlite3' in path.name:
            continue
        output.write(path, 'DarsAI/' + relative.as_posix())
digest = hashlib.sha256(archive.read_bytes()).hexdigest()
(destination / 'SHA256SUMS.txt').write_text(f'{digest}  {archive.name}\n', encoding='utf-8')
print(f'Created {archive.name}: {archive.stat().st_size} bytes; SHA-256 {digest}')
