"use client";
import {WhatsAppPanel} from "./whatsapp-panel";
import dynamic from "next/dynamic";
import {AlertTriangle,Camera,Box,Hand,Maximize,Mic,X} from "lucide-react";
import {useEffect,useState} from "react";
import {useRooH} from "@/lib/store";
import {SpatialPanel} from "./spatial-panel";
import {SpatialContent} from "./spatial-content";
import {VoiceControls} from "./voice-controls";
import {GestureControl} from "./gesture-control";
const CoreScene=dynamic(()=>import("./core-scene").then(x=>x.CoreScene),{ssr:false});
const voiceLabels={idle:"NEURAL SYSTEM IDLE",connecting:"CONNECTING TO GEMINI",listening:"LISTENING TO YOU",processing:"NEURAL PROCESSING",speaking:"ROOH RESPONDING",interrupted:"VOICE INTERRUPTED",reconnecting:"RECONNECTING",disconnected:"VOICE SESSION OFFLINE",error:"NEURAL CORE ATTENTION"};
const cameraLabels={disabled:"CAMERA OFF",requesting:"CAMERA STARTING",active:"CAMERA ON","hand-detected":"HAND DETECTED","gesture-active":"GESTURE ACTIVE","tracking-lost":"SHOW YOUR HAND",error:"CAMERA ERROR"};
export function RooHApp(){
  const [voiceEnabled,setVoiceEnabled]=useState(false),[handEnabled,setHandEnabled]=useState(false);
  const {voice,camera,error,panels,objects,externalModel,selectedId,set}=useRooH();
  const selected=objects.find(o=>o.id===selectedId),active=voiceEnabled||handEnabled;
  useEffect(()=>{const low=(navigator.hardwareConcurrency||8)<=4||matchMedia("(max-width: 720px)").matches;set({quality:low?"low":"high"})},[set]);
  return <main className="rooh-shell"><WhatsAppPanel/>
    <div className="neural-vignette"/><div className="scene-layer"><CoreScene/></div>
    <header className="neural-header"><div className="neural-brand"><b>ROOH</b><small>SPATIAL NEURAL INTELLIGENCE</small></div><div className="neural-readout"><span className={`connection-indicator ${voice}`}><i/>{voiceEnabled?voiceLabels[voice]:"NEURAL CORE STANDBY"}</span><small>{cameraLabels[camera]}</small></div><button className="fullscreen-action" onClick={()=>document.documentElement.requestFullscreen?.()} aria-label="Fullscreen" title="Fullscreen"><Maximize/></button></header>
    <div className="panel-layer">{panels.filter(p=>p.kind!=="transcript").map(p=><SpatialPanel panel={p} key={p.id}><SpatialContent kind={p.kind}/></SpatialPanel>)}</div>
    {externalModel&&<section className="external-model"><header><span><b>{externalModel.name}</b><small>SKETCHFAB · {externalModel.license||"SOURCE LICENSE"}</small></span><button onClick={()=>set({externalModel:undefined})} aria-label="Close model"><X/></button></header><iframe src={externalModel.viewer_url} title={externalModel.name} allow="autoplay; fullscreen; xr-spatial-tracking" allowFullScreen/></section>}
    {selected&&<div className="model-credit"><b>{selected.label}</b><span>{selected.attribution}</span><small>{selected.license}</small></div>}
    <div className="bottom-console"><div className={`neural-state ${voice}`}>{active?(voiceEnabled?voiceLabels[voice]:cameraLabels[camera]):"ROOH IS READY"}</div><div className="neural-hint">{active?"VOICE AND GESTURE CONTROLS ARE INDEPENDENT":"Choose how you want to interact"}</div><div className="activation-row"><button className="mode-button" onClick={()=>useRooH.getState().openPanel("vision","ROOH Vision")} aria-label="Open vision camera"><Camera/><span>VISION</span></button><button className="mode-button model-library-button" onClick={()=>useRooH.getState().openPanel("models","مدل‌های سه‌بعدی")} aria-label="باز کردن کتابخانه مدل‌های سه‌بعدی"><Box/><span>مدل‌های سه‌بعدی</span></button>{voiceEnabled?<VoiceControls onEnd={()=>setVoiceEnabled(false)}/>:<button className="mode-button" onClick={()=>setVoiceEnabled(true)} aria-label="Activate voice"><Mic/><span>VOICE</span></button>}<button className={`mode-button ${handEnabled?"active":""}`} onClick={()=>setHandEnabled(value=>!value)} aria-pressed={handEnabled} aria-label={handEnabled?"Disable hand control":"Activate hand control"}><Hand/><span>{handEnabled?"HAND ON":"HAND"}</span></button></div></div>
    {handEnabled&&<GestureControl onDisable={()=>setHandEnabled(false)}/>} 
    {error&&<div role="alert" className="error-toast"><AlertTriangle/><span>{error}</span><button onClick={()=>set({error:undefined})} aria-label="Dismiss alert"><X/></button></div>}
  </main>;
}
