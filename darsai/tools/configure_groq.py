"""Import only a user-supplied Groq key; never print values or variable names."""
import argparse
import re
from pathlib import Path
from dotenv import dotenv_values, set_key

parser = argparse.ArgumentParser()
parser.add_argument('source', type=Path)
args = parser.parse_args()
content = args.source.read_text(encoding='utf-8-sig').strip()
values = dotenv_values(args.source)
key = values.get('GROQ_API_KEY')
if not key:
    matches = re.findall(r'\bgsk_[A-Za-z0-9]+\b', content)
    if len(matches) != 1:
        raise SystemExit('Expected exactly one Groq key; no values were printed.')
    key = matches[0]
destination = Path(__file__).resolve().parents[1] / '.env'
destination.touch(exist_ok=True)
set_key(destination, 'GROQ_API_KEY', key)
print('Groq key configured in private backend .env. Value omitted.')
