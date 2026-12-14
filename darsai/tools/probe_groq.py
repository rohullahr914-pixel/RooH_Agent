"""One live synthetic generation. No textbook content, keys or prompts are logged."""
import asyncio
import json
from pathlib import Path
import sys
import httpx

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from backend.settings import Settings
from backend.tutor import generate, validate_sections


async def main():
    settings = Settings(_env_file=root / '.env')
    report = {'test': 'synthetic_Groq_smoke_only', 'textbook_accuracy_evaluated': False}
    if not settings.groq_api_key:
        raise SystemExit('Groq key not configured')
    try:
        async with httpx.AsyncClient(timeout=25) as client:
            r = await client.get('https://api.groq.com/openai/v1/models', headers={'Authorization': 'Bearer ' + settings.groq_api_key})
        report['models_http_status'] = r.status_code
        if r.status_code != 200:
            report['passed'] = False
        else:
            models = {m['id'] for m in r.json()['data']}
            report['configured_model'] = settings.groq_model
            report['configured_model_available'] = settings.groq_model in models
            if settings.groq_model not in models:
                report['passed'] = False
            else:
                rows = [{'id': 'synthetic-1', 'book_id': 'synthetic', 'title': 'Synthetic fixture — not a textbook', 'chapter': 'Synthetic test', 'pdf_page': 1, 'printed_page': None,
                    'source_url': 'https://example.invalid/synthetic-only',
                    'content': 'این متن آزمایشی است و از کتاب درسی نیست. حاصل ضرب دو در سه برابر شش است.'}]
                data = await generate(settings, {'question': 'بر اساس متن آزمایشی، حاصل ضرب دو در سه چند است؟', 'mode': 'ask', 'level': 'simple'}, rows,
                    {'sections': [{'text': 'توضیح کوتاه به دری', 'citation_ids': ['synthetic-1'], 'quote': 'حاصل ضرب دو در سه برابر شش است'}]})
                sections = validate_sections(data, rows)
                report['validated_sections'] = len(sections)
                report['passed'] = bool(sections)
    except Exception as exc:
        # Exception strings may contain provider details; never log them.
        report['passed'] = False
        report['error_type'] = type(exc).__name__
        report['http_status'] = getattr(exc, 'status_code', None)
    (root / 'data/groq_probe.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report))
    raise SystemExit(0 if report.get('passed') else 1)


if __name__ == '__main__':
    asyncio.run(main())
