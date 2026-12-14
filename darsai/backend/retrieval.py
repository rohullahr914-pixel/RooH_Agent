import threading
from functools import lru_cache
from .text import normalize

_lock = threading.Lock()


@lru_cache(maxsize=1)
def model(name):
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(name, trust_remote_code=False)


def embed(texts, name, query=False):
    with _lock:
        return model(name).encode([('query: ' if query else 'passage: ') + normalize(t) for t in texts], normalize_embeddings=True).tolist()


class PostgresRepository:
    def __init__(self, settings):
        self.settings = settings

    def connect(self):
        import psycopg
        from psycopg.rows import dict_row
        return psycopg.connect(self.settings.database_url, row_factory=dict_row, connect_timeout=10)

    def search(self, query, book_id, chapter=None, expected_sha=None):
        if not self.settings.database_url:
            return []
        with self.connect() as db:
            current = db.execute('SELECT sha256,embedding_model FROM textbooks WHERE id=%s AND approved AND complete', (book_id,)).fetchone()
            if not current or current['sha256'] != expected_sha or current['embedding_model'] != self.settings.embedding_model:
                return []
            vector = embed([query], self.settings.embedding_model, True)[0]
            return db.execute('SELECT * FROM hybrid_search(%s,%s::vector,%s,%s,6)', (normalize(query), str(vector), book_id, chapter)).fetchall()

    def chapters(self, book_id, expected_sha=None):
        if not self.settings.database_url:
            return []
        with self.connect() as db:
            return db.execute('SELECT chapter, min(pdf_page) AS first_page, max(pdf_page) AS last_page FROM chunks c JOIN textbooks b ON b.id=c.book_id WHERE b.id=%s AND b.sha256=%s AND b.embedding_model=%s AND b.approved AND b.complete AND c.reviewed GROUP BY chapter ORDER BY min(pdf_page)', (book_id, expected_sha, self.settings.embedding_model)).fetchall()


def Repository(settings):
    if settings.storage_backend == 'sqlite':
        from .sqlite_repository import SQLiteRepository
        return SQLiteRepository(settings)
    if settings.storage_backend == 'postgres':
        return PostgresRepository(settings)
    raise ValueError('Unknown storage backend')
