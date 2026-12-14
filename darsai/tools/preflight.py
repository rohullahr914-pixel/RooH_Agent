"""Exit nonzero until external production prerequisites really exist."""
import json
import os
import shutil
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from backend.settings import Settings
settings = Settings(_env_file=root / '.env')
manifest = json.loads((root / 'data/textbook_sources.json').read_text(encoding='utf-8'))
checks = {
    'Groq key configured on backend': bool(settings.groq_api_key),
    'Knowledge storage configured': settings.storage_backend == 'sqlite' or bool(settings.database_url),
    'Account storage configured': settings.auth_backend == 'local' or bool(settings.supabase_url and settings.supabase_anon_key),
    'Flutter executable available': bool(shutil.which('flutter')),
    'Java executable available': bool(shutil.which('java')),
    'Release signing configured': (root / 'mobile/android/key.properties').is_file(),
    'At least one licensed, complete, reviewed book': any(b.get('approved_for_rag') and b.get('permission_evidence') and b.get('verification', {}).get('complete') for b in manifest['books']),
}
for name, passed in checks.items():
    print(('PASS' if passed else 'BLOCKED') + ': ' + name)
raise SystemExit(0 if all(checks.values()) else 1)
