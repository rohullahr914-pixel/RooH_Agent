# ROOH technical audit and stabilization

Date: November 25, 2026 (America/Los_Angeles)

## Outcome

The requested feature removal and stabilization changes are implemented in the existing architecture. The reported ReactCurrentOwner crash is fixed and verified in Chrome against development and production servers. Full championship readiness is **not certified**: the WhatsApp browser client could not reach QR readiness, physical microphone/camera behavior needs a human rehearsal, and dependency advisories remain.

The workspace already contained substantial uncommitted changes when this audit began, including voice, market, website-builder, and visual work. Those were retained. Existing gallery binaries were already deleted before this audit; they were not restored. No messages were sent and no websites were published during testing.

## Removed features

- 3D Models Explorer: gallery, local/remote model search, asset registry, downloader/catalog, model rendering and manipulation, external embeds, object state, voice tools, API models route, schemas, panel/portal entries and associated styles.
- Vision / AI Eye / Camera Vision: camera-analysis panel/service/API, prompts, voice tools, events, panel state, documentation and dedicated tests.
- Sketchfab environment setting removed from configuration, example and local environment. Unused Groq and compressed-voice settings were also removed.
- MediaPipe remains because independent, local hand gesture recognition needs it. Core Three.js rendering, avatar/particle visuals, neural geometry, animation and camera navigation remain.
- Removed feature tests were removed or updated to match the intentional removal. Remaining tests were retained; removal, origin, tool validation, video cleanup and candle validation regression tests were added.

Deleted feature-only source files:

- `apps/api/app/vision.py`
- `apps/api/tests/test_vision.py`
- `apps/web/src/components/vision-panel.tsx`
- `apps/web/src/components/model-library.tsx`
- `apps/web/src/lib/vision.ts`
- `apps/web/src/lib/asset-registry.ts`
- `apps/web/src/lib/asset-registry.test.ts`
- `apps/web/src/lib/multi-source-models.ts`
- `apps/web/src/lib/downloaded-models.json`
- `apps/web/src/lib/downloaded-models.test.ts`
- `scripts/download-models.py`
- `VISION.md`

## Resolved issues

- Fixed the runtime ReactCurrentOwner failure caused by Next 15 App Router's React 19 runtime paired with Fiber 8's React 18 reconciler. React/React DOM now resolve consistently to 19.3.1, Fiber to 9.8.2, Drei to 10.7.9, and Framer Motion to 12.43.0. React types are aligned; optional refs explicitly initialize to undefined. Shared workspace dependencies prevent a second React 18 copy being resolved by hoisted dependencies.
- Updated Next from 14.2.35 to 15.5.29 and Vitest from 3.2.7 to 4.1.12. Earlier critical advisories are no longer present in the final audit, but remaining advisories are not dismissed.
- Added an explicit ESLint configuration and a noninteractive lint command with zero warnings permitted. Corrected hook dependencies, captured the camera element for cleanup, and replaced img elements with unoptimized Next Image elements so remote images do not introduce optimization requests or domain configuration failures.
- Isolated development and production caches, including fresh React 19 cache directories, and set the tracing root explicitly to this repository. Updated preview dynamic route parameters for Next 15. Added a production start command.
- Added root pytest configuration so backend tests import the app correctly from the repository root.
- Blocked unapproved browser origins before API execution, including paid market and website actions. Long-lived provider credentials remain server-side; voice exposes only an application session capability, not the provider's ephemeral key.
- Bounded browser requests with timeouts. Voice tool-result retries now apply to the expected 409 synchronization race, rather than all errors. Invalid tool-result JSON returns 422 without consuming the pending call.
- Migrated voice startup/shutdown to FastAPI lifespan and closed SQLite connections deterministically for voice budgets and website projects.
- Prevented overlapping website polls; completed projects no longer refetch their full history and files every 12 seconds. Requests abort when the selection changes or the overlay closes. A synchronous busy guard prevents duplicate generation submissions.
- Cancelled market requests on selection changes and unmount; added request deadlines, bounded caches, rejected non-finite candles, and reduced frontend EMA calculation from quadratic to linear work.
- Cached repeated AI market commentary for the same computed facts for 60 seconds, with a concurrency guard, to avoid duplicate paid requests.
- Guarded the asynchronous YouTube API-ready callback after teardown; closing a video panel now clears the active video. Camera leases are released when tracking initialization fails; the gesture cursor is hidden on cleanup. Hand control can be enabled again from the workspace.
- Bounded knowledge/market/preview caches, improved preview failure messages to avoid leaking upstream exception details, and strengthened ZIP export path filtering.
- Removed the unused concurrently dependency and obsolete feature documentation. Added a reusable real-browser smoke test.

## Feature status

| Feature | Verified result | Remaining verification |
| --- | --- | --- |
| AI voice / WebRTC / sideband WebSocket | Budget, origin, capability, signaling, deduplication, shutdown and failure tests pass. Live model access returned HTTP 200; OpenAI accepted the exact realtime session configuration and minted an expiring secret. | Actual microphone conversation, audible output, interruption and VPN/device behavior were not tested end to end. |
| Speech recognition / speech output | Realtime audio input/output flow retained; assistant transcript handling and audio helpers tested. | No separate transcription service is enabled by design; physical recognition quality and speech output need rehearsal. |
| WhatsApp authentication / messaging | Unit/transport tests pass; real bridge starts, uses no-store and rejects unauthorized access. System Chrome launches and reaches WhatsApp Web with HTTP 200. | Real client initialization failed before a QR appeared; base client also failed to reach readiness within 65 seconds. Phone linking, restoration, receipt and actual sends remain unverified. |
| YouTube search / playback | Credentialed search through ROOH returns eight real results. Verified-result selection and playback controls retained; callback/close cleanup fixed. | Audible playback, browser autoplay policy and geographic/video embedding restrictions need a browser rehearsal with a chosen video. |
| Market analysis | Live EUR/USD request returned 300 Twelve Data candles; the actual analysis code returned closed-candle facts and OpenAI commentary. Numeric validation and cache behavior improved. | XAU/USD entitlement and every symbol/timeframe combination were not individually exercised. |
| Wikipedia / knowledge | Live ROOH retrieval returned an Alan Turing profile, source URL and image; fallback/parser/cache tests pass. | Every language/topic was not individually exercised. |
| Website generation / preview | Live v0 authenticated read returned HTTP 200. Mocked create, completion poll, edit, export and publish tests pass; preview proxy compiles and keeps credentials server-side. | Fresh paid generation, generated-site preview and actual deployment were not performed. |
| Hand gestures | Gesture math/geometry tests pass; local MediaPipe resources retained and cleanup fixed. | Physical camera, GPU/CPU inference and real hand movements were not exercised. |
| Frontend / backend / sessions | Frontend lint/typecheck and backend lifecycle/API tests pass. API startup and development/production web startup pass. | Complete simultaneous voice + media + hand + WhatsApp session needs rehearsal. |
| Premium 3D UI | Real Chrome rendered a 1440×1000 WebGL canvas and active workspace without page runtime errors on both development and production. | Visual quality across every device/GPU/resolution was not exhaustively reviewed. |

## Validation results

- `npm run lint`: PASS, zero warnings/errors.
- `npm run typecheck`: PASS after aligning React runtime and types. Run separately from a build that is recreating generated route types.
- `npm test`: PASS, 47 tests across 8 files, using Vitest 4.1.12.
- `python -m pytest -q`: PASS, 57 tests; no deprecation warnings in the final run.
- `npm run build`: PASS on Next 15.5.29 with the React 19 renderer stack; all four pages generated and preview route compiled.
- `npm run test:web:smoke`: PASS on production at 127.0.0.1:3013. Equivalent development checks passed at localhost:3012 and then the original localhost:3000 URL.
- Python compileall and Node syntax checks for the launcher, bridge, audio worklet and browser smoke script: PASS.
- `git diff --check`: PASS; Git emits only existing LF/CRLF normalization notices.
- Root and web package manifests match the corresponding dependency sections of the lockfile.
- `python scripts/test-whatsapp-bridge.py`: PARTIAL/FAIL. Startup, no-store and authentication checks pass; QR readiness fails. The test has not been weakened.
- Dependency audit remains nonzero. The most recent install reports 25 findings (11 moderate, 14 high), with zero critical findings. These include WhatsApp/Puppeteer/archive/proxy dependencies, v0/Vercel dependencies, lint tooling and remaining Next/PostCSS advisories. Some registry resolutions requested unpublished/missing versions during attempted remediation. No force/legacy-peer-deps bypass was used, and no unvalidated forced downgrades were applied.

## Demo blockers and operating notes

1. Resolve the real WhatsApp QR/client initialization failure and link a test phone before demonstrating messaging.
2. Rehearse microphone input, audible responses, barge-in, YouTube playback and physical gestures on the demonstration computer and network.
3. Finish dependency vulnerability remediation before describing the project as security-cleared or exposing it beyond the trusted local environment. Browser-origin checks are not a complete multi-user authentication system.
4. Rehearse website creation and preview with the configured v0 account before relying on it live.
5. Existing voice limits remain $0.20/day and $1/month, with a 15-second idle limit, a 2-minute session limit and at most eight generation steps per session. These intentional limits can stop a long rehearsal; the persistent ledger is not reset to evade them.

Use `npm run dev` for the usual three-service development launcher. The web development cache is `.next-react19-dev`; production builds use `.next-react19-build`. Production web startup is `npm run start -w @rooh/web`. The browser smoke test uses installed Chrome/Edge or Puppeteer's browser; override its URL with `ROOH_SMOKE_URL` and executable with `ROOH_TEST_BROWSER`.
