# Current deployment: SQLite and local accounts

This guide supersedes the original Supabase-first instructions in DEPLOYMENT.md. SQLite was selected at the user's request. There is no Supabase account, cloud database or external authentication dependency in the current Android client.

## Start the backend

Use Python 3.12 or 3.13. Work from the DarsAI directory. Create a virtual environment and install `backend/requirements.txt`. The existing private `.env` already contains the user-supplied Groq key; preserve it. Do not overwrite it with the example or place it in an APK/archive. Optional configuration:

```dotenv
STORAGE_BACKEND=sqlite
KNOWLEDGE_PATH=data/knowledge.sqlite3
AUTH_BACKEND=local
AUTH_PATH=data/auth.sqlite3
STATE_PATH=data/state.sqlite3
```

Run `python -m uvicorn backend.main:app --host 127.0.0.1 --port 8787 --no-access-log`. Metadata is available at `/v1/books`, status at `/health` and interactive API documentation at `/docs`. Three private SQLite databases are created automatically: reviewed textbook data, authentication, and quotas/caches/quizzes. The schemas and triggers are part of the source. Keep all three on persistent local storage, protect directory permissions and back them up using SQLite's backup API or while the service is stopped.

The service still needs an internet connection to Groq for AI generation. SQLite removes the database hosting cost; it does not make the AI tutor work offline. Offline textbook reading remains on the Android device.

For embeddings/OCR/indexing, additionally install `backend/requirements-rag.txt`, Tesseract and `fas+eng` language data. This requires downloading the E5 model and its dependencies. Basic accounts, catalogue and health endpoints run without these large packages. Missing embeddings cause a clear retrieval-service error; the backend does not silently pretend keyword-only search is hybrid retrieval.

## Accounts

The Android client uses `/v1/auth/signup`, `/v1/auth/login`, `/v1/auth/refresh` and `/v1/auth/logout` on the same backend. Email is currently a login identifier; it is not verified and no email is sent. Password recovery/email verification are not implemented. Tell pilot users this limitation before collecting accounts. Do not claim ownership verification for an address.

Passwords use salted scrypt with N=32768, r=8 and p=3. The service limits concurrent password hashing to two operations. Random access and refresh tokens are stored only as SHA-256 hashes in the authentication database. Access tokens last 15 minutes; refresh sessions last 30 days. Refresh tokens rotate atomically, and reuse of a rotated token revokes that session. Logout revokes the current session. The app stores its credentials in Android secure storage. Signup/login/refresh endpoints have IP limits, and teaching endpoints additionally have per-user quotas. Keep `DEV_AUTH_TOKEN` empty outside local testing.

Account deletion and password recovery are administrative tasks in this version. The in-app erase action deletes learning data, not the account's login record. An administrator must implement a consent-aware recovery/deletion workflow before a broad public launch.

## Search and indexing

`backend/sqlite_schema.sql` creates the FTS5 external-content index and update/delete triggers. Each reviewed chunk has a real chapter, one-based PDF page, optional verified printed page, text and 384-dimensional float32 vector. For one selected book, the backend combines the 30 best BM25 matches with the 30 best cosine matches using reciprocal rank fusion. It checks edition digest, embedding model, review state and approval before retrieving anything. It does not load unapproved chunks or cross subject/chapter boundaries.

This is an exact vector scan within one book, suitable for an initial small curriculum corpus. Benchmark before large-scale use; SQLite is not a replacement for a dedicated large approximate-vector index. Vectors have deterministic validation for dimension and finite values. Reindexing a book and maintaining the FTS index occur in one transaction.

The tests execute real SQLite FTS5, vector math, filtering, trigger updates and rollback with explicitly synthetic test vectors/text. They do not claim that the multilingual model has been downloaded or evaluated. Retrieval quality and the 0.72 cosine threshold still require teacher-reviewed calibration.

Textbook permission/review requirements in PERMISSIONS.md still apply. Once a particular textbook has documented permitted uses, download it with `tools/download_books.py`, extract with `tools/ingest.py extract BOOK --ocr`, review every page/heading/formula/table, complete its manifest checks, and run `tools/ingest.py index BOOK`. With SQLite mode this now writes to `data/knowledge.sqlite3`; no PostgreSQL credentials are needed. Do not set permission flags based solely on public download availability or the project owner's authorization to build software.

## Android and HTTPS deployment

Install Flutter, Java 17 and Android SDK, run `flutter doctor -v`, and configure a private release key using `mobile/android/key.properties.example`. From DarsAI, run:

```powershell
.\tools\build-android.ps1 -ApiUrl 'https://YOUR_REAL_API_HOST'
```

Only the public HTTPS API URL is compiled into the app. The script no longer asks for Supabase URL/keys. It obtains the official Gradle wrapper from Flutter, runs analysis and Flutter tests, then builds signed APKs. It fails without release signing configuration. These steps remain blocked on this machine by missing toolchains and download/network failures; no APK is claimed.

For internet deployment, put the backend behind an HTTPS reverse proxy with a 16 KB request-body limit, IP abuse controls and sane timeouts. Bind Uvicorn to localhost and expose only the proxy. Keep data files and `.env` outside web-server static directories. There is no CORS requirement for the native client. Do not trust arbitrary forwarded headers. Multiple processes on one host can share the SQLite files; independent hosts cannot enforce a common quota ledger without a shared implementation. Test storage permissions if using Docker's non-root UID 10001.

For tests, install `backend/requirements-dev.txt` and run `python -m pytest -q`. Run `tools/preflight.py` for remaining release prerequisites. Follow STATUS.md for verified results, and complete live textbook and physical-device testing before release.

The optional PostgreSQL adapter is retained for a future migration. It requires `STORAGE_BACKEND=postgres`, `backend/requirements-postgres.txt`, a private database URL and `backend/schema.sql`. The current Android client is designed for local backend authentication; returning to Supabase authentication requires adapting the client as well.
