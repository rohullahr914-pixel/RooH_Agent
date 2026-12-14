"""Fetch only permission-approved, robots-allowed PDFs. Redirects fail closed."""
import hashlib
import json
import time
from pathlib import Path
import httpx
from research_sources import ROOT, UA, allowed


def main():
    path = ROOT / 'data/textbook_sources.json'
    manifest = json.loads(path.read_text(encoding='utf-8'))
    out = ROOT / 'data/books'
    out.mkdir(exist_ok=True)
    with httpx.Client(headers={'User-Agent': UA}, timeout=90, follow_redirects=False) as client:
        for b in manifest['books']:
            if not b.get('approved_for_rag') or not b.get('permission_evidence'):
                print(b['id'], 'SKIPPED: documented RAG permission required')
                continue
            if not allowed(client, b['source_url']):
                print(b['id'], 'SKIPPED: robots disallows')
                continue
            temp = out / (b['id'] + '.part')
            try:
                digest = hashlib.sha256()
                size = 0
                with client.stream('GET', b['source_url']) as response:
                    response.raise_for_status()
                    if response.is_redirect:
                        raise RuntimeError('Redirect requires separate source/policy review')
                    with temp.open('wb') as file:
                        for block in response.iter_bytes():
                            size += len(block)
                            if size > 150_000_000:
                                raise RuntimeError('PDF exceeds size limit')
                            digest.update(block)
                            file.write(block)
                with temp.open('rb') as file:
                    if file.read(5) != b'%PDF-':
                        raise RuntimeError('Not a PDF')
                temp.replace(out / (b['id'] + '.pdf'))
                b['sha256'] = digest.hexdigest()
                b['status'] = 'downloaded_pending_review'
                path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
            finally:
                temp.unlink(missing_ok=True)
            time.sleep(2)


if __name__ == '__main__':
    main()
