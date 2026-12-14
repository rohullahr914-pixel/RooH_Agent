# Deploying DarsAI

**Legacy reference:** the user has selected SQLite and local accounts. Follow [SQLITE.md](SQLITE.md) for the current deployment. The Supabase account flow and old multi-argument Android command below are historical and do not apply to the current client/build script. The textbook review and device verification guidance remains relevant.

These steps activate source code that has not yet passed a complete live-service and Android release qualification. Do not skip the blockers in STATUS.md.

## Backend and authentication

1. Use Python 3.12+, install `backend/requirements.txt` into an isolated environment, and copy `.env.example` to `.env` in the DarsAI directory. Do not reuse RooH's `.env`.
2. Create a Supabase project. Enable email/password authentication, email confirmation and suitable password requirements. Configure your own SMTP and rate limits for public signup; the app handles confirmation by asking the user to verify email and then sign in.
3. Run `backend/schema.sql` as the database owner in Supabase's SQL editor. Enable pgvector in the `extensions` schema. The hybrid query uses reciprocal rank fusion and a conservative semantic candidate threshold; calibrate it using teacher-reviewed Dari questions.
4. The schema creates two non-login group roles with explicit RLS policies: `darsai_reader` for the API (SELECT and hybrid-search EXECUTE) and `darsai_ingest` for offline import (table CRUD). As database administrator, create separate private LOGIN identities/passwords and grant membership in the corresponding group. Never give the API login the ingest role, ownership or BYPASSRLS. Use the reader identity for the service's `DATABASE_URL`. Use the ingestion identity only when indexing. The schema denies client roles access; enabling RLS without the explicit group policies would otherwise also block a private non-owner backend login.
5. Configure `DATABASE_URL` with TLS (`sslmode=require`, preferably `verify-full` with the deployment's CA), `SUPABASE_URL`, public `SUPABASE_ANON_KEY`, and private `GROQ_API_KEY`. No Supabase service-role key is needed in the APK. Never put the database URL or Groq key in Flutter variables.
6. Check `GET https://api.groq.com/openai/v1/models` with your backend key. Set `GROQ_MODEL` to an available production model that passes Dari evaluation. Default `openai/gpt-oss-20b` prioritizes cost; it has not been evaluated here for Afghan Dari teaching. Provider changes can break JSON mode or token parameters; verify a live request.
7. Install/cache `intfloat/multilingual-e5-small` on the backend. It is MIT licensed, uses 384 dimensions and a 512-token limit. Initial download requires network access and CPU memory. Changing embedding model requires reindexing and potentially a SQL schema migration.
8. Start `uvicorn backend.main:app --host 127.0.0.1 --port 8000 --no-access-log`. Or `docker compose up --build -d` with the project directory as build context. Docker instructions have not been executed on this machine. For the container, make the bind-mounted `data` folder writable by UID 10001; keep model cache writable. Do not mount the whole workspace or secrets into the container.
9. Put an HTTPS reverse proxy in front of the API. Enforce a 16 KB request-body limit, timeouts and an IP rate limit at the edge. Native Android does not require CORS. Keep proxy header trust disabled unless deliberately configured for exactly your own proxy. SQLite must be shared on one host with a persistent local volume. Multiple hosts need a shared distributed quota store before scaling; independent SQLite ledgers do not enforce a global budget.
10. Ensure backup and rotation for database credentials and release keys. Disable access logs containing queries or tokens. Monitor aggregate errors/latency without recording student text. `/health` reports configuration booleans, not external-service health.

`DEV_AUTH_TOKEN` is an explicit local-only development bypass. It must be empty in production. A fixed token must never be built into an APK.

## Textbook licensing and ingestion

The manifest currently has no permitted books. Do not change permission flags merely to enable the app.

1. Obtain documented rights for downloading, OCR, indexing/embeddings, server retrieval, sending excerpts to Groq, displaying excerpts and (separately) offline distribution. Store the grant reference in `permission_evidence`; keep the full grant outside the public catalogue. Set `approved_for_rag` only for covered uses. Set `approved_for_distribution` only when offline redistribution is expressly covered. See PERMISSIONS.md.
2. Research metadata with `python tools/research_sources.py`. This overwrites the manifest with a fresh unapproved catalogue. Preserve reviewed metadata and permissions before rerunning; do not overwrite an active production manifest. HTML and robots policies are retrieved using a named user agent, with redirects disabled and policy failures closed.
3. `python tools/download_books.py` skips every unapproved book. It checks robots, rejects redirects requiring separate review, limits files to 150 MB, validates the PDF magic bytes and records SHA-256. It never bypasses passwords or access restrictions.
4. `python tools/ingest.py extract math --ocr` produces `data/extracted/math.json`. Install Tesseract plus `fas` and `eng` trained data for OCR; configure `TESSDATA_PREFIX` if needed. PyMuPDF OCR is attempted for pages with sparse or suspicious native text. Visually inspect every page, because legacy encoded Dari can look like extractable Latin text and defeat automatic scan detection. Explicitly OCR such pages during review. Original PDFs remain the visual authority.
5. Review text against the PDF, including every formula, diagram label and table. Preserve extracted block coordinates/tables. Correct text by hand where needed; no algorithm guarantees formula or RTL table fidelity. Set each page's actual `chapter`, optional actual `printed_page`, and `reviewed=true`. PDF page numbers are always one-based file page positions; printed page numbers stay null when unverified. Use actual front-matter headings instead of invented chapters.
6. Verify title, publisher marks, Grade 12, language, edition year, page count, final page, table of contents and chapter sequence. Record grade/language/edition checks in `verification` and set `complete=true` only after full review. An official link proves source provenance, not the present curriculum's equivalence. Confirm the current curriculum with an authorized educator or Ministry source.
7. With `DATABASE_URL` temporarily set to the private ingestion login (member of `darsai_ingest`), `python tools/ingest.py index math` verifies permission, completeness, digest, page review and token length, generates embeddings, then replaces that book's chunks in a database transaction. Restore the reader connection for the API. The importer refuses chunks over the embedding token window. Reduce chunk size in the ingestion code and re-extract/review when necessary. Text remains bound to one page and real chapter.
8. Restart or refresh the API with the reviewed manifest. Copy the public manifest to `mobile/assets/textbook_sources.json` only after removing private permission documents. The API strips private permission evidence from catalogue responses. The bundled catalogue is a fallback for offline source metadata; actual PDF contents are not assets.
9. Build a teacher-authored JSONL evaluation set from the now-authorized books. Record questions and expected one-based PDF pages. Include answerable, unanswerable, math, table, OCR, language, prompt injection and cross-subject cases. Run `tools/evaluate.py` with `DARSAI_EVAL_URL` and a short-lived `DARSAI_EVAL_TOKEN`. Its page-overlap metric is only an initial check. Have a Dari teacher score factual support, terminology, mathematical correctness and pedagogy before approving a release.

## Android

Install the current stable Flutter SDK (the source targets Flutter 3.50 APIs), Java 17, and Android command-line tools/SDK as prescribed by [Flutter](https://docs.flutter.dev/platform-integration/android/setup). Accept SDK licenses yourself after reviewing them. Use `flutter doctor -v`. No toolchain is assumed installed by this repository.

From `mobile`, resolve packages and commit the resulting `pubspec.lock` once verified. This delivery cannot supply a verified lockfile because Flutter dependency resolution did not run. `pdfx` includes native PDF dependencies; verify device compatibility and dependency licenses. Run:

```powershell
flutter pub get
flutter analyze
flutter test
```

Create a release signing identity with Java's `keytool`; keep the private key outside source control. Copy `android/key.properties.example` to `android/key.properties` and configure its private values. Back up the key and passwords securely; losing this key can prevent updates to installed apps. The Gradle release task rejects missing signing configuration.

From the DarsAI directory:

```powershell
.\tools\build-android.ps1 `
  -ApiUrl 'https://api.YOUR_DOMAIN' `
  -SupabaseUrl 'https://YOUR_PROJECT.supabase.co' `
  -SupabaseAnonKey 'YOUR_PUBLIC_ANON_KEY'
```

The script obtains the official Gradle wrapper from a temporary `flutter create` project, preserving DarsAI's application files. It runs dependency resolution, analysis and tests before building signed APKs per ABI. APKs appear under `mobile/build/app/outputs/flutter-apk`. No Groq secret is passed to Flutter. Gradle is pinned to 8.13, AGP to 8.11.1 and Kotlin to 2.2.0; this combination still needs a real build with the installed Flutter version.

For a Linux build host, generate the official wrapper similarly (`flutter create --platforms=android --project-name=darsai /tmp/darsai-wrapper`), copy `android/gradlew` and `android/gradle/wrapper/gradle-wrapper.jar` into this project's Android folder, make the wrapper executable, configure `local.properties`/signing, then run the same Flutter checks and release command. Gradle distribution and Maven/Google dependencies require network access.

Before shipping, verify signatures with `apksigner verify --verbose`, install on a physical low-end Android device, test both themes and enlarged Dari text, exercise every feature with authorized books and live services, verify login expiry, offline restart, corrupt/missing download recovery and deletion, and measure memory/battery/network use. No emulator or device testing has occurred here.
