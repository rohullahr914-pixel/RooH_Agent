"""Extract -> human page/chapter/formula review -> index. No invented chapters."""
import argparse
import hashlib
import json
import sys
from pathlib import Path
import fitz

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.text import normalize
from backend.settings import Settings
from backend.retrieval import Repository, embed


def extract(book, ocr=False):
    pdf = ROOT / 'data/books' / (book['id'] + '.pdf')
    if hashlib.sha256(pdf.read_bytes()).hexdigest() != book['sha256']:
        raise ValueError('PDF digest mismatch')
    pages = []
    with fitz.open(pdf) as document:
        if document.needs_pass:
            raise ValueError('Encrypted document: no restriction bypass permitted')
        toc = document.get_toc()
        for i, page in enumerate(document):
            text = page.get_text(sort=True)
            letters = sum(c.isalpha() for c in text)
            suspicious = letters < 50 or text.count('\ufffd') > max(5, len(text) // 100)
            method = 'native'
            error = None
            if suspicious and ocr:
                try:
                    textpage = page.get_textpage_ocr(language='fas+eng', dpi=200, full=True)
                    text = page.get_text(textpage=textpage, sort=True)
                    method = 'tesseract-fas-eng'
                except Exception as exc:
                    error = type(exc).__name__
            pages.append({'pdf_page': i + 1, 'printed_page': None, 'chapter': None,
                'text': normalize(text), 'method': method, 'needs_ocr_or_layout_review': suspicious,
                'ocr_error': error, 'reviewed': False,
                'blocks': page.get_text('dict', flags=0)['blocks'],
                'tables': [t.extract() for t in page.find_tables().tables]})
        result = {'book_id': book['id'], 'sha256': book['sha256'], 'page_count': len(document), 'pdf_toc': toc, 'pages': pages,
            'review_instructions': 'Compare every page with PDF. Correct OCR, equations and tables in text; assign real chapter and printed_page; set reviewed=true. Retain original PDF as layout truth. Do not guess missing content.'}
    target = ROOT / 'data/extracted' / (book['id'] + '.json')
    target.parent.mkdir(exist_ok=True)
    if target.exists():
        raise ValueError('Extraction exists; preserve reviewed work. Move it explicitly before extracting again.')
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print('Extracted', len(pages), 'pages; all require review:', target)


def chunks(text, size=850, overlap=120):
    # Small enough for multilingual E5's 512-token window for typical Dari prose.
    # Formula-heavy content still requires human review; model truncation is checked below.
    pos = 0
    while pos < len(text):
        end = min(pos + size, len(text))
        if end < len(text):
            split = text.rfind(' ', pos + size // 2, end)
            if split > pos:
                end = split
        yield text[pos:end]
        if end == len(text):
            break
        pos = max(pos + 1, end - overlap)


def index(book):
    if not book.get('approved_for_rag') or not book.get('permission_evidence') or not book['verification']['complete'] or not all(book['verification'].get(k) for k in ['grade', 'language', 'edition']):
        raise ValueError('Permission and complete grade/language/edition verification required')
    data = json.loads((ROOT / 'data/extracted' / (book['id'] + '.json')).read_text(encoding='utf-8'))
    pdf = ROOT / 'data/books' / (book['id'] + '.pdf')
    if data['sha256'] != book['sha256'] or hashlib.sha256(pdf.read_bytes()).hexdigest() != book['sha256']:
        raise ValueError('Digest mismatch')
    if not all(p['reviewed'] and p['chapter'] and p['text'] for p in data['pages']):
        raise ValueError('Every page must be reviewed and assigned a chapter (front matter may use its actual heading)')
    s = Settings()
    if s.embedding_model != 'intfloat/multilingual-e5-small':
        raise ValueError('Schema is pinned to E5-small 384 dimensions; migrate before changing model')
    from backend.retrieval import model
    tokenizer = model(s.embedding_model).tokenizer
    rows = []
    for page in data['pages']:
        for n, text in enumerate(chunks(page['text'])):
            if len(tokenizer.encode('passage: ' + text)) > 512:
                raise ValueError('Chunk exceeds model token window; shorten extraction chunks')
            rows.append((f"{book['id']}-p{page['pdf_page']}-c{n}", page, text))
    vectors = embed([r[2] for r in rows], s.embedding_model)
    if s.storage_backend == 'sqlite':
        Repository(s).replace_book(book, rows, vectors)
        print('Indexed', len(rows), 'reviewed chunks into SQLite')
        return
    with Repository(s).connect() as db:
        db.execute('INSERT INTO textbooks(id,title,source_url,sha256,edition,language,approved,complete) VALUES(%s,%s,%s,%s,%s,%s,true,true) ON CONFLICT(id) DO UPDATE SET title=excluded.title,source_url=excluded.source_url,sha256=excluded.sha256,edition=excluded.edition,language=excluded.language,approved=true,complete=true', (book['id'], book['title'], book['source_url'], book['sha256'], book['edition'], book['verification']['language']))
        db.execute('DELETE FROM chunks WHERE book_id=%s', (book['id'],))
        for (cid, page, text), vector in zip(rows, vectors):
            db.execute('INSERT INTO chunks(id,book_id,chapter,pdf_page,printed_page,content,embedding,reviewed) VALUES(%s,%s,%s,%s,%s,%s,%s::vector,true)', (cid, book['id'], page['chapter'], page['pdf_page'], page['printed_page'], text, str(vector)))
    print('Indexed', len(rows), 'reviewed chunks')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['extract', 'index'])
    parser.add_argument('book_id')
    parser.add_argument('--ocr', action='store_true')
    args = parser.parse_args()
    manifest = json.loads((ROOT / 'data/textbook_sources.json').read_text(encoding='utf-8'))
    book = next(b for b in manifest['books'] if b['id'] == args.book_id)
    if not book.get('approved_for_rag') or not book.get('permission_evidence'):
        raise SystemExit('Documented permission for intended RAG use required before extraction')
    extract(book, args.ocr) if args.action == 'extract' else index(book)
