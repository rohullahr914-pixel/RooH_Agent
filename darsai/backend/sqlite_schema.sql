PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS textbooks(
 id TEXT PRIMARY KEY,title TEXT NOT NULL,source_url TEXT NOT NULL,
 sha256 TEXT NOT NULL,edition TEXT NOT NULL,language TEXT NOT NULL,
 approved INTEGER NOT NULL DEFAULT 0,complete INTEGER NOT NULL DEFAULT 0,
 embedding_model TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS chunks(
 id TEXT PRIMARY KEY,book_id TEXT NOT NULL REFERENCES textbooks(id) ON DELETE CASCADE,
 chapter TEXT NOT NULL,pdf_page INTEGER NOT NULL CHECK(pdf_page>0),printed_page TEXT,
 content TEXT NOT NULL,embedding BLOB NOT NULL,reviewed INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS chunks_book ON chunks(book_id,chapter);
CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(content,content='chunks',content_rowid='rowid',tokenize='unicode61');
CREATE TRIGGER IF NOT EXISTS chunks_ai AFTER INSERT ON chunks BEGIN
 INSERT INTO chunks_fts(rowid,content) VALUES(new.rowid,new.content);
END;
CREATE TRIGGER IF NOT EXISTS chunks_ad AFTER DELETE ON chunks BEGIN
 INSERT INTO chunks_fts(chunks_fts,rowid,content) VALUES('delete',old.rowid,old.content);
END;
CREATE TRIGGER IF NOT EXISTS chunks_au AFTER UPDATE ON chunks BEGIN
 INSERT INTO chunks_fts(chunks_fts,rowid,content) VALUES('delete',old.rowid,old.content);
 INSERT INTO chunks_fts(rowid,content) VALUES(new.rowid,new.content);
END;
