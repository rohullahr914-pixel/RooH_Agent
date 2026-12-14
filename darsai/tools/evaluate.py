"""Run teacher-authored cases against a live backend; never invent a gold set.

JSONL records: question, book_id, optional chapter, expected_pages (PDF 1-based).
Requires DARSAI_EVAL_URL and DARSAI_EVAL_TOKEN in environment.
Citation page recall is only a smoke check, not a claim of pedagogical accuracy.
"""
import argparse
import json
import os
from pathlib import Path
import httpx

parser = argparse.ArgumentParser()
parser.add_argument('cases', type=Path)
parser.add_argument('--output', type=Path, default=Path('data/evaluation.json'))
args = parser.parse_args()
url = os.environ['DARSAI_EVAL_URL'].rstrip('/')
token = os.environ['DARSAI_EVAL_TOKEN']
if not url.startswith('https://'):
    raise SystemExit('HTTPS required')
cases = [json.loads(line) for line in args.cases.read_text(encoding='utf-8').splitlines() if line.strip()]
if not cases:
    raise SystemExit('A nonempty teacher-reviewed gold set is required')
results = []
with httpx.Client(timeout=70) as client:
    for case in cases:
        payload = {k: case[k] for k in ['question', 'book_id', 'chapter'] if k in case}
        r = client.post(url + '/v1/tutor', headers={'Authorization': 'Bearer ' + token}, json=payload)
        answer = r.json()
        pages = {c['pdf_page'] for section in answer.get('sections', []) for c in section['citations']}
        expected = set(case['expected_pages'])
        passed = r.status_code == 200 and bool(pages & expected) if expected else answer.get('abstained') is True
        results.append({'case': case, 'http_status': r.status_code, 'citation_smoke_pass': passed, 'answer': answer, 'teacher_review': 'pending'})
args.output.write_text(json.dumps({'results': results, 'notice': 'Page overlap does not prove answer entailment or teaching quality.'}, ensure_ascii=False, indent=2), encoding='utf-8')
print(sum(r['citation_smoke_pass'] for r in results), '/', len(results), 'citation checks passed; human review remains required')
raise SystemExit(0 if all(r['citation_smoke_pass'] for r in results) else 1)
