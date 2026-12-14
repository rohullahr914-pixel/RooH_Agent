"use client";
import Image from "next/image";
import dynamic from "next/dynamic";
import { ArrowLeft, Camera, ChevronRight, Hand, LayoutGrid, Maximize, Mic, MessageSquare, Settings, X, AlertTriangle } from "lucide-react";
import { useEffect, useState, useRef } from "react";
import { useRooH } from "@/lib/store";
import { SpatialPanel } from "./spatial-panel";
import { SpatialContent } from "./spatial-content";
import { GestureControl } from "./gesture-control";
import { WhatsAppPanel } from "./whatsapp-panel";
import { WebsiteBuilder } from "./website-builder";
import { VoiceControls } from "./voice-controls";
import { LaboratoryConsole, type EnvironmentMode } from "./laboratory-console";
import { executeTool } from "@/lib/tool-executor";
import { setBrowserFullscreen } from "@/lib/browser-controls";
import { requestAudioMedia, requestVideoMedia, releaseAudioMedia, releaseVideoMedia } from "@/lib/media-session";

const CoreScene = dynamic(
  () => import("./core-scene").then((module) => module.CoreScene),
  { ssr: false },
);
type EntryState =
  "dormant" | "permission" | "awakening" | "returning" | "active";
const voiceLabels = {
  idle: "AI STANDBY",
  connecting: "AI CONNECTING",
  listening: "AI LISTENING",
  processing: "AI THINKING",
  speaking: "AI SPEAKING",
  interrupted: "AI INTERRUPTED",
  reconnecting: "AI RECONNECTING",
  disconnected: "AI OFFLINE",
  error: "AI ATTENTION",
};

export function RooHApp() {
  const entryTimer=useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  useEffect(()=>()=>{clearTimeout(entryTimer.current);releaseAudioMedia();releaseVideoMedia()},[]);
  const [mode, setMode] = useState<EnvironmentMode>("laboratory");
  const [consoleOpen, setConsoleOpen] = useState(true);
  const [settingsOpen, setSettingsOpen] = useState(false);
  useEffect(()=>{try{const saved=localStorage.getItem("rooh:environment");if(saved==="minimal"||saved==="command"||saved==="laboratory")setMode(saved)}catch{}},[]);
  function changeMode(next:EnvironmentMode){setMode(next);try{localStorage.setItem("rooh:environment",next)}catch{}}
  const [fullscreen, setFullscreen] = useState(false);
  const [, setFullscreenPending] = useState(false);
  useEffect(() => {
    const changed = () => {setFullscreen(Boolean(document.fullscreenElement));setFullscreenPending(false)};
    const pending = () => setFullscreenPending(true);
    document.addEventListener("fullscreenchange", changed);
    window.addEventListener("rooh:fullscreen-pending", pending);
    return () => {document.removeEventListener("fullscreenchange", changed);window.removeEventListener("rooh:fullscreen-pending", pending)};
  }, []);
  const [entry, setEntry] = useState<EntryState>("dormant"),
    [voiceEnabled, setVoiceEnabled] = useState(false),
    [handEnabled, setHandEnabled] = useState(false),
    [permissionBusy, setPermissionBusy] = useState(false);
  const {
      voice,
      camera,
      error,
      panels,
      quality,
      set,
    } = useRooH();
  useEffect(() => {
    const low =
      (navigator.hardwareConcurrency || 8) <= 4 ||
      matchMedia("(max-width: 720px)").matches;
    set({ quality: low ? "low" : "balanced" });
    // Camera and microphone permissions must be requested from a fresh user
    // gesture. Show the activation gateway on every visit instead of silently
    // entering with voice and hand control disabled for returning users.
    setEntry("permission");
  }, [set]);
  async function initialize() {
    setPermissionBusy(true);
    set({ error: undefined });
    if (!navigator.mediaDevices?.getUserMedia) {
      set({
        error:
          "Camera and microphone require localhost or a secure HTTPS connection.",
      });
      setPermissionBusy(false);
      return;
    }
    let microphone = false,
      cameraPermission = false;
    // Keep the first approved device streams alive. Closing the permission
    // probe and immediately opening the camera again is unreliable with some
    // Windows webcams and virtual-camera drivers.
    const [audioResult, videoResult] = await Promise.allSettled([
      requestAudioMedia(),
      requestVideoMedia(),
    ]);
    microphone =
      audioResult.status === "fulfilled" &&
      audioResult.value.getAudioTracks().some((track) => track.readyState === "live");
    cameraPermission =
      videoResult.status === "fulfilled" &&
      videoResult.value.getVideoTracks().some((track) => track.readyState === "live");
    localStorage.setItem("rooh:onboarded", "1");
    setEntry("awakening");
    setVoiceEnabled(microphone);
    setHandEnabled(cameraPermission);
    setPermissionBusy(false);
    if (!microphone || !cameraPermission) {
      set({
        error:
          microphone || cameraPermission
            ? `Access is incomplete: ${!microphone ? "microphone" : "camera"} permission was not granted.`
            : "Camera and microphone permissions were not granted. Allow both in your browser settings and try again.",
      });
    }
    entryTimer.current=setTimeout(() => setEntry("active"), 3200);
  }
  function limited() {
    localStorage.setItem("rooh:onboarded", "1");
    setEntry("awakening");
    entryTimer.current=setTimeout(() => setEntry("active"), 2600);
  }
  const gated = entry === "permission" || entry === "dormant";
  return (
    <main className={`rooh-shell entry-${entry} mode-${mode}`}>
      <div className="scene-layer">
        {mode!=="minimal" && <CoreScene entry={entry} />}
      </div>
      <div className="neural-vignette" />
      <div className="interface-grain" />
      <div className="corner-frame" aria-hidden="true">
        <i />
        <i />
        <i />
        <i />
      </div>
      {gated && (
        <section className="permission-gateway" aria-label="Initialize ROOH">
          <div className="gateway-card">
            <div className="gateway-logo">
              <Image unoptimized width={800} height={600} src="/rooh-logo-transparent.png" alt="ROOH" />
            </div>
            <div className="gateway-copy">
              <small className="gateway-kicker">
                <i /> ROOH / NEURAL LABORATORY
              </small>
              <h1>
                Intelligence,
                <br />
                <em>with presence.</em>
              </h1>
              <p>
                A living holographic intelligence. Speak naturally, explore
                knowledge, and shape your workspace with a gesture.
              </p>
              <div className="gateway-actions">
                <button
                  className="primary-entry"
                  onClick={initialize}
                  disabled={permissionBusy}
                >
                  <span>
                    {permissionBusy
                      ? "REQUESTING ACCESS…"
                      : "ACTIVATE VOICE + CAMERA + HAND CONTROL"}
                  </span>
                  <ChevronRight />
                </button>
                <button className="limited-entry" onClick={limited}>
                  EXPLORE WITHOUT CAMERA
                </button>
              </div>
              <div className="privacy-note">
                <span>MICROPHONE + CAMERA REQUESTED ON ENTRY</span>
                <i />
                <span>CONTROLS STAY WITH YOU</span>
              </div>
            </div>
            <div className="gateway-art-label" aria-hidden="true">
              <span>01 / THE LIVING INTELLIGENCE</span>
              <i />
              <span>NEURAL SYSTEM ONLINE</span>
            </div>
          </div>
          <footer>
            <span>VOICE</span>
            <span>KNOWLEDGE</span>
            <span>GESTURE</span>
            <em>ROOH / 2026</em>
          </footer>
        </section>
      )}
      {(entry === "awakening" || entry === "returning") && (
        <section className="arrival-sequence" aria-live="polite">
          <small>
            {entry === "returning"
              ? "WELCOME BACK · LABORATORY READY"
              : "NEURAL SYSTEM ASSEMBLING"}
          </small>
          {entry === "returning" && (
            <button onClick={initialize}>RESTORE VOICE + GESTURE</button>
          )}
          <button onClick={() => setEntry("active")}>SKIP</button>
        </section>
      )}
      <header className="neural-header">
        <div className="neural-brand">
          <Image unoptimized width={800} height={600} src="/rooh-logo-transparent.png" alt="" />
          <div>
            <small>HOLOGRAPHIC NEURAL LABORATORY</small>
          </div>
        </div>
      </header>
      {entry === "active" && (
        <a className="avatar-source-credit" href="/avatar/SOURCE.md" target="_blank" rel="noopener noreferrer">
          Infinite, 3D Head Scan · Lee Perry-Smith · CC BY 3.0
        </a>
      )}
      {!gated && <nav className="command-dock" aria-label="Laboratory commands">
        <button title="Back" aria-label="Back" onClick={()=>void executeTool("go_back",{})}><ArrowLeft/></button>
        {voiceEnabled ? <VoiceControls onEnd={()=>setVoiceEnabled(false)}/> : <button title="Enable voice" aria-label="Enable voice" onClick={()=>setVoiceEnabled(true)}><Mic/></button>}
        <button title="Hand tracking" aria-label="Hand tracking" aria-pressed={handEnabled} onClick={()=>{if(handEnabled)releaseVideoMedia();setHandEnabled(!handEnabled)}}><Hand/></button>
        <button title="Reset camera" aria-label="Reset camera" disabled={mode==="minimal"} onClick={()=>window.dispatchEvent(new CustomEvent("rooh:navigate",{detail:{destination:"core"}}))}><Camera/></button>
        <button title="Arrange workspace" aria-label="Arrange workspace" onClick={()=>useRooH.getState().arrange()}><LayoutGrid/></button>
        <button title="Conversation and system" aria-label="Conversation and system" aria-pressed={consoleOpen} onClick={()=>setConsoleOpen(!consoleOpen)}><MessageSquare/></button>
        <button title="Fullscreen" aria-label="Fullscreen" aria-pressed={fullscreen} onClick={()=>void setBrowserFullscreen(!fullscreen).catch(()=>set({error:"Fullscreen is unavailable."}))}><Maximize/></button>
        <button title="Settings" aria-label="Settings" aria-expanded={settingsOpen} onClick={()=>setSettingsOpen(!settingsOpen)}><Settings/></button>
      </nav>}
      {!gated && <div className="environment-switch" aria-label="Environment mode" role="group">{(["laboratory","command","minimal"] as const).map(item=><button key={item} aria-pressed={mode===item} onClick={()=>changeMode(item)}>{item==="laboratory"?"Neural lab":item==="command"?"Command center":"Minimal"}</button>)}</div>}
      {!gated && (consoleOpen||settingsOpen||mode!=="laboratory") && <LaboratoryConsole mode={mode} settingsOpen={settingsOpen} camera={camera} quality={quality}/>}
      <WhatsAppPanel />
      <WebsiteBuilder />
      <div className="panel-layer">
        {panels
          .filter((panel) => panel.kind !== "transcript")
          .map((panel) => (
            <SpatialPanel panel={panel} key={panel.id}>
              <SpatialContent kind={panel.kind} />
            </SpatialPanel>
          ))}
      </div>
      {entry === "active" && (
        <div className="spatial-prompt">
          <span>
            {voiceEnabled ? voiceLabels[voice] : "NEURAL SYSTEM READY"}
          </span>
          <small>
            {voiceEnabled
              ? "Try “ROOH, show me what you can explore.”"
              : "Explore with mouse or touch"}
          </small>
        </div>
      )}
      {handEnabled && (
        <GestureControl onDisable={() => setHandEnabled(false)} />
      )}
      {error && (
        <div role="alert" className="error-toast">
          <AlertTriangle />
          <span>{error}</span>
          <button
            onClick={() => set({ error: undefined })}
            aria-label="Dismiss alert"
          >
            <X />
          </button>
        </div>
      )}
    </main>
  );
}
