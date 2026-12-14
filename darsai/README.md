# DarsAI · Radman Labs

**هر درس، یک قدم به سوی آینده**

Founder: Rohullah Radman — روح‌الله رادمان

Flutter Android client and FastAPI textbook tutor, built separately from the existing RooH project. The client uses Riverpod, Material 3, Persian/Dari RTL localization, local SQLite history/progress, secure token storage, a PDF reader, bookmarks, and LaTeX rendering. At the user's request, the backend now defaults to **SQLite**, with self-hosted accounts, FTS5 keyword search plus cosine vector retrieval, Groq generation, source validation, quizzes/grading and persistent usage limits. Supabase and PostgreSQL are not required for this version. The original PostgreSQL adapter remains optional.

**Delivery status: source implementation; not a verified production release. No APK is currently delivered.** Read [verification and blockers](docs/STATUS.md) before relying on any feature. No unlicensed textbook is bundled, extracted or indexed. The app therefore shows the official source catalogue but cannot currently teach from those books.

## Contents

| Path | Purpose |
| --- | --- |
| `mobile/` | Flutter application and Android project |
| `backend/` | FastAPI service, SQLite schema/authentication/retrieval, tests and optional PostgreSQL adapter |
| `data/textbook_sources.json` | 14 official Grade 12 source links and permission/verification state |
| `data/moe.gov.af-robots.txt` | Robots policy captured during research |
| `tools/` | Source research, permission-gated download, extraction/OCR, indexing, evaluation, build checks |
| `.env.example` | Backend environment template, without credentials |
| `docs/SQLITE.md` | Current SQLite setup, authentication, ingestion and release steps |
| `docs/STATUS.md` | Verified results, limitations and unresolved blockers |
| `docs/SECURITY.md` | Threat boundaries, privacy, cost and operational controls |

Run from this `darsai` directory:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt
Copy-Item .env.example .env
# Configure your own backend variables in .env.
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

Install `backend/requirements-dev.txt` for tests and `backend/requirements-rag.txt` for PDF processing and multilingual embeddings. Backend checks: `python -m pytest -q`. Flutter checks, after SDK installation: `flutter pub get`, `flutter analyze`, `flutter test` from `mobile`. Production prerequisites: `python tools/preflight.py`. The APK build script requires a release signing identity and an HTTPS API endpoint.

Official research sources: [Ministry catalogue](https://moe.gov.af/dr/كتب-نصاب-تعليمى), [NEXA resources](https://nexa.gov.af/fa/kankor-resource), [sample textbook rights notice, PDF page 4](https://www.moe.gov.af/sites/default/files/2020-03/G12-Dr-Math.pdf). Public access has not been treated as permission for redistribution, OCR, embeddings or third-party AI processing.

The Groq model is configurable, defaulting to `openai/gpt-oss-20b`; a live synthetic smoke test succeeded. Multilingual E5-small uses 384-dimensional embeddings and query/passage prefixes; see its [model card](https://huggingface.co/intfloat/multilingual-e5-small). SQLite stores vectors as float32 blobs and combines [FTS5 BM25](https://www.sqlite.org/fts5.html) with exact cosine ranking through reciprocal rank fusion. The SQL/vector engine has real SQLite tests; live multilingual retrieval still requires the model download and authorized books.
