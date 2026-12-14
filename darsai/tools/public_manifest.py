import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
data = json.loads((root / 'data/textbook_sources.json').read_text(encoding='utf-8'))
data['books'] = [{k: v for k, v in b.items() if k not in {'local_path', 'permission_evidence'}} for b in data['books']]
target = root / 'mobile/assets/textbook_sources.json'
target.parent.mkdir(exist_ok=True)
target.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
print('Public source metadata updated; private grant evidence excluded.')
