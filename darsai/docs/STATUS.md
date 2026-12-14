# Verified delivery status

Updated November 25, 2026. **This is a source-code delivery, not a production-qualified application. No APK has been built or delivered.**

## Completed and checked

| Item | Evidence |
| --- | --- |
| Official source discovery | 14 Grade 12 PDF links parsed from the Ministry catalogue after checking robots.txt; source URLs are in `data/textbook_sources.json` |
| Backend behavior and security tests | `python -m pytest -q`: **27 passed** locally, including real SQLite FTS5/vector retrieval and local authentication with explicitly synthetic test data |
| Python syntax | Backend and tools passed `compileall` |
| Dart syntax | All application and test files parsed with the tree-sitter Dart grammar without syntax errors |
| Live Groq connection | User-supplied key configured privately; model-list request returned HTTP 200, `openai/gpt-oss-20b` was available, and one synthetic response passed source-reference validation. See `data/groq_probe.json`. This was not a textbook accuracy test. |
| SQLite migration | SQLite is now the default knowledge and account store. Account creation/login/refresh/logout and hybrid FTS5/cosine retrieval are tested without Supabase or PostgreSQL. See SQLITE.md. |
| Source implementation | Flutter screens, local persistence, PDF reader, authentication client, API, retrieval/schema, quizzes/grading, extraction/OCR/indexing tools and deployment files are present |
| Existing project preservation | DarsAI lives under its own directory; existing RooH application files were not edited for this task |

The backend tests cover authentication requirements, permission denial, PDF distribution denial, evidence-based abstention, missing Groq configuration, citation forgery, normalized-empty quotes, malformed provider output, answer caching, cache revocation, MCQ answer hiding/grading, descriptive feedback, grading retry caching, user isolation, data erasure, atomic concurrent quotas, global generation limits, input validation, streamed request-body limits and Dari normalization. A Windows database-handle leak found during testing was fixed by explicitly closing SQLite connections.

## Unresolved release blockers

Local service smoke check: the backend was started on `http://127.0.0.1:8787` and returned HTTP 200 for `/health` and `/v1/books`. Health reported SQLite/local authentication, configured Groq and zero ready books. The catalogue returned 14 metadata entries. Interactive API documentation is available at `/docs` while this local process is running. This is a local development service, not public hosting.

1. **Textbook permissions:** no affirmative grant for the intended app/RAG/AI processing and offline redistribution was established. Sampled Ministry notices reserve reproduction/distribution rights. All 14 books remain blocked. Zero full textbook PDFs were downloaded, zero pages were ingested and zero textbook vectors were produced. See PERMISSIONS.md.
2. **Curriculum/content verification:** edition, language and completeness are not verified book by book. Current curriculum equivalence needs an authorized educator or Ministry confirmation. The English link's filename uses `Ps` despite appearing in the Dari catalogue. No fabricated chapters or passages substitute for missing verified content.
3. **Model/content integration:** Groq is configured and a live synthetic generation succeeded. SQLite replaces Supabase/PostgreSQL for this version, so those services are no longer blockers. Actual SQLite queries, cosine/RRF ranking, filtering, transactional replacement and local authentication have passed tests. The multilingual model download and real textbook retrieval quality remain unverified. Existing RooH credentials were not repurposed.
4. **Android toolchain:** Flutter, Dart, Java and the Android SDK were not installed in this environment. SDK installation attempts encountered DNS errors and incomplete downloads. No successful Flutter dependency resolution, static type analysis, Flutter test run, Android compile, emulator run or physical-device test occurred. A syntax-only parser cannot verify package compatibility or runtime behavior.
5. **Release identity and hosting:** a private Android signing key and real HTTPS API/authentication endpoints are not configured. The release task intentionally fails without signing configuration. There is no signed APK or package signature/hash to report.
6. **Pedagogical evaluation:** no teacher-reviewed evaluation corpus is available. Textbook answer accuracy, step-by-step mathematics and Afghan Dari terminology have not been measured. The evaluation tool exists, but no textbook accuracy score is claimed.
7. **Visual/performance qualification:** the UI source implements RTL layouts, themes, subject cards, math rendering and responsive grids. It has not been rendered on a device here. Font download failed; the declared Vazirmatn family currently falls back to platform fonts unless the font helper succeeds and the font is registered. Accessibility, battery, network usage and low-end-device performance remain unmeasured.

## Implementation limitations requiring review

- OCR uses PyMuPDF/Tesseract (`fas+eng`) and scan heuristics. Some legacy embedded-font text can look valid to a heuristic while being unreadable. Every page, equation and table must be checked before indexing; extraction alone does not preserve mathematical meaning reliably.
- Citation checks prove that referenced chunks exist and contain an exact short quote. They do not prove that every AI explanation follows logically from the quote. Human evaluation is required.
- Supplementary external knowledge is disabled in the current tutor. Without licensed textbook evidence the tutor abstains. Questions are currently independent: history is retained locally for reading, but prior conversations are not automatically sent to Groq. Students must restate context when following up.
- The library searches textbook titles/identifiers. Full PDF text search, resumable partial downloads and background download management are not implemented. Offline reading, bookmarks and reading positions have source implementations but remain untested on Android.
- Local learning records are not encrypted; use is intended for one learner per device. Logging out clears credentials but preserves local history. The erase action removes learning data, but does not delete the self-hosted login account. Email verification and password recovery are not implemented.
- Quotas use one persistent SQLite volume and work across local worker processes. Multiple independent servers need a shared quota store. Request limits are not an account-wide currency budget.
- This delivery has no verified `pubspec.lock`, Android Gradle wrapper binary, dependency vulnerability report or completed third-party license review. The build script obtains the official wrapper from Flutter and then runs checks. PyMuPDF licensing and native PDF dependency notices need deployment review.
- Docker, deployment instructions and the Android Gradle version combination are provided but have not been executed end to end.

`tools/preflight.py` now passes Groq, SQLite storage and local account configuration. Licensed reviewed books, the Android build environment and signing remain blocked. Follow SQLITE.md, run live corpus evaluation, complete device testing and only then describe the result as release-ready.
