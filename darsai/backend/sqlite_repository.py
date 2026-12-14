"""FTS5 BM25 + exact cosine/RRF. Intended for a small Grade 12 corpus."""
import math
import re
import sqlite3
import struct
from contextlib import contextmanager
from pathlib import Path
from .text import normalize


class SQLiteRepository:
    def __init__(self, settings, encoder=None):
        self.settings = settings
        self.encoder = encoder
        Path(settings.knowledge_path).parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.executescript(Path(__file__).with_name('sqlite_schema.sql').read_text(encoding='utf-8'))

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.settings.knowledge_path, timeout=15)
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        try:
            with db:
                yield db
        finally:
            db.close()

    @staticmethod
    def pack(vector):
        if len(vector) != 384 or any(not math.isfinite(x) for x in vector):
            raise ValueError('Expected finite 384-dimensional embedding')
        return struct.pack('<384f', *vector)

    def replace_book(self, book, rows, vectors):
        if len(rows) != len(vectors):
            raise ValueError('Embedding/chunk count mismatch')
        if not book.get('approved_for_rag') or not book.get('permission_evidence') or not book['verification'].get('complete'):
            raise ValueError('Verified rights and complete review required')
        with self.connect() as db:
            db.execute('''INSERT INTO textbooks VALUES(?,?,?,?,?,?,1,1,?) ON CONFLICT(id) DO UPDATE SET
                title=excluded.title,source_url=excluded.source_url,sha256=excluded.sha256,edition=excluded.edition,
                language=excluded.language,approved=1,complete=1,embedding_model=excluded.embedding_model''',
                (book['id'], book['title'], book['source_url'], book['sha256'], book['edition'], book['verification']['language'], self.settings.embedding_model))
            db.execute('DELETE FROM chunks WHERE book_id=?', (book['id'],))
            for (cid, page, text), vector in zip(rows, vectors):
                if not page.get('reviewed'):
                    raise ValueError('Unreviewed page')
                db.execute('INSERT INTO chunks VALUES(?,?,?,?,?,?,?,1)', (cid, book['id'], page['chapter'], page['pdf_page'], page.get('printed_page'), normalize(text), self.pack(vector)))

    def chapters(self, book_id, expected_sha=None):
        with self.connect() as db:
            return [dict(r) for r in db.execute('''SELECT chapter,min(pdf_page) first_page,max(pdf_page) last_page
                FROM chunks c JOIN textbooks b ON b.id=c.book_id WHERE b.id=? AND b.sha256=?
                AND b.embedding_model=? AND b.approved=1 AND b.complete=1 AND c.reviewed=1
                GROUP BY chapter ORDER BY min(pdf_page)''', (book_id, expected_sha, self.settings.embedding_model))]

    def search(self, query, book_id, chapter=None, expected_sha=None):
        with self.connect() as db:
            current = db.execute('SELECT * FROM textbooks WHERE id=? AND approved=1 AND complete=1', (book_id,)).fetchone()
            if not current or current['sha256'] != expected_sha or current['embedding_model'] != self.settings.embedding_model:
                return []
            rows = [dict(r) for r in db.execute('''SELECT c.*,b.title,b.source_url FROM chunks c JOIN textbooks b ON b.id=c.book_id
                WHERE c.book_id=? AND c.reviewed=1 AND (? IS NULL OR c.chapter=?)''', (book_id, chapter, chapter))]
            if not rows:
                return []
            terms = re.findall(r'[^\W_]+', normalize(query), flags=re.UNICODE)[:40]
            match = ' OR '.join('"' + t.replace('"', '""') + '"' for t in terms)
            lexical = []
            if match:
                lexical = [r['id'] for r in db.execute('''SELECT c.id FROM chunks_fts JOIN chunks c ON c.rowid=chunks_fts.rowid
                    WHERE chunks_fts MATCH ? AND c.book_id=? AND c.reviewed=1 AND (? IS NULL OR c.chapter=?)
                    ORDER BY bm25(chunks_fts) LIMIT 30''', (match, book_id, chapter, chapter))]
        if self.encoder:
            vector = self.encoder(query)
        else:
            from .retrieval import embed
            vector = embed([query], self.settings.embedding_model, True)[0]
        self.pack(vector)  # Validate dimensions and non-finite inputs.
        query_norm = math.sqrt(sum(x*x for x in vector))
        ranked = []
        for row in rows:
            values = struct.unpack('<384f', row['embedding'])
            norm = math.sqrt(sum(x*x for x in values))
            similarity = sum(a*b for a,b in zip(vector, values)) / (norm * query_norm) if norm and query_norm else 0
            if similarity >= .72:
                ranked.append((row['id'], similarity))
        ranked.sort(key=lambda item: (-item[1], item[0]))
        scores = {}
        for candidates in [lexical, [cid for cid, _ in ranked[:30]]]:
            for rank, cid in enumerate(candidates, 1):
                scores[cid] = scores.get(cid, 0) + 1 / (60 + rank)
        by_id = {r['id']: r for r in rows}
        result = []
        for cid in sorted(scores, key=lambda cid: (-scores[cid], cid))[:6]:
            row = by_id[cid]
            row.pop('embedding')
            row.pop('reviewed')
            result.append({**row, 'score': scores[cid], 'retrieval': 'sqlite_fts5_cosine_rrf'})
        return result
