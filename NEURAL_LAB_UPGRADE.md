# Neural laboratory upgrade

## Architecture

The existing Next.js 15 / React 19 / React Three Fiber stack remains in place. `RooHApp` owns the entry permission flow, environment selection, voice activation, and command dock. `LaboratoryConsole` exposes actual store data, session transcripts, knowledge search through the existing API, window restoration, local privacy controls, and graphics settings. Minimal mode unmounts the WebGL scene entirely; command mode emphasizes the workspace; laboratory mode preserves the original room assets and interactions.

`useNeuralState` derives initialization, idle, listening, thinking, and speaking from the existing voice lifecycle. Tool execution emits correlated start/completion/error events; completion reflects a resolved tool call (which can mean a window opened or command dispatched, not an external action finished). Concurrent operations retain executing status until all tracked calls settle. No synthetic agents or model statistics are generated.

The existing scan-based avatar retains its GPU particle animation, area-weighted face sampling, blinking, cursor gaze, breathing, and output-audio-driven jaw motion. This revision adds spatial particle assembly and scan modulation. The original model attribution remains visible and linked. The hub uses darker metallic architectural surfaces. Existing robot models, room portals, voice/WebRTC transport, hand tracking, and service APIs remain intact.

## Interaction and persistence

The dock provides back, explicit voice activation, optional hand tracking, camera reset, arrangement, console visibility, fullscreen, and settings. Environment selection and panel geometry persist locally. Transcripts and permission state are excluded from persistence. Panels retain pointer dragging, minimizing, closing, and size toggles, with a new pointer resize handle. Focus a panel title and use arrow keys to move it; Shift + arrows resize it. The workspace tab restores minimized windows.

Responsive CSS keeps the dock within the mobile viewport and uses a compact bottom console. Reduced-motion preferences suppress interface animation. The existing scene pauses continuous rendering on hidden tabs and reduces quality after sustained slow frames. The FPS display counts actual rendered frames over elapsed render time, not a timer approximation.

## Validation

- ESLint and TypeScript checks passed.
- Frontend: 57 tests passed across 9 files.
- API: 57 tests passed.
- Production build succeeded (Next.js 15.5.29).
- Existing browser smoke test passed: permission gateway, rendered WebGL, active workspace, no browser JavaScript runtime errors.
- Headless desktop samples measured 48–60 FPS at 1440 × 1000 on this machine. This is a local observation, not a cross-device performance guarantee.
- `scripts/test-neural-lab.mjs` exercises window movement, minimize/restore/close, modes, persistence, mobile dock bounds, and screenshots. Passed against the production server, including zero browser runtime errors. Run with `ROOH_SMOKE_URL` pointing to a stable server.

Screenshots are in `artifacts/neural-lab/`.

## Remaining limitations

This is a substantial frontend upgrade, not completion of every capability in the creative brief. The existing backend is explicitly voice-only. Text chat generation, streaming Markdown/code responses, and regeneration need a backend capability and are not simulated. Session transcripts display available provider events; no persistent memory or agent network service is connected. The model name is not exposed by session metadata.

Graphics presets retain Low / Medium / High with the existing automatic downshift protection; no separate Ultra preset, GPU compute simulation, postprocessing bloom/AO pipeline, or real-time floor reflection pass was added. Jaw animation follows measured output amplitude rather than phoneme alignment. Gesture recognition retains its existing implementation; no new calibration/tutorial or two-hand window-resize gesture was added. Interface sounds and automatic camera parallax were not added.

Real microphone, audio playback/interruption, webcam gestures, mobile GPU rendering, WebGL context loss/recovery, and long-duration memory behavior need hardware-based verification. Existing API tests passed, but external voice/provider credentials and billable calls were not exercised. Existing server-side credential transport was preserved; no secrets were read or added to frontend source. No historical before screenshot was captured; the entry screenshot represents the upgraded entry experience.

## Preview server lifecycle

After a production rebuild, restart `next start` before using its URL. A running production process retains the previous build manifests; replacing `.next` underneath it can make its stylesheet URLs return 400/404 and leave the page unstyled. Development output is already isolated in `.next-react19-dev`. The extended browser check now verifies every linked stylesheet returns HTTP 200, the shell fills the viewport, the document does not overflow vertically, and global CSS is applied before interaction tests begin.
