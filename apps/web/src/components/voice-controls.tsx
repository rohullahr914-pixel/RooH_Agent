"use client";
import {useEffect,useRef} from "react";
import {Mic,MicOff,PhoneOff} from "lucide-react";
import {useRooH} from "@/lib/store";
import {useLiveVoice} from "@/hooks/use-live-voice";
import type {VoiceState} from "@/lib/types";

const labels:Record<VoiceState,string>={
  idle:"آماده",connecting:"در حال اتصال…",listening:"در حال شنیدن",processing:"در حال پردازش…",
  speaking:"در حال صحبت",interrupted:"پاسخ متوقف شد",reconnecting:"در حال بازیابی اتصال…",
  disconnected:"تماس پایان یافت",error:"خطا در اتصال",
};

export function VoiceControls({onEnd}:{onEnd:()=>void}){
  const {connect,disconnect,resumePlayback}=useLiveVoice(),{voice,micMuted,voicePlaybackBlocked,set}=useRooH();
  const started=useRef(false);
  useEffect(()=>{const timer=setTimeout(()=>{if(!started.current){started.current=true;void connect()}},0);return()=>clearTimeout(timer)},[connect]);
  useEffect(()=>{
    const ended=()=>onEnd();
    window.addEventListener("rooh:voice-ended",ended);
    return()=>window.removeEventListener("rooh:voice-ended",ended);
  },[onEnd]);
  function mute(){const next=!micMuted;set({micMuted:next});window.dispatchEvent(new CustomEvent("rooh:mute",{detail:next}))}
  const connected=!["idle","connecting","disconnected","error"].includes(voice);
  const muteLabel=micMuted?"فعال‌کردن میکروفون":"بی‌صداکردن میکروفون";
  return <div className="voice-controls compact" dir="rtl">
    {voicePlaybackBlocked&&<button onClick={resumePlayback}>فعال‌کردن پخش صدا</button>}
    <button className={`mic-button active ${micMuted?"muted":""}`} onClick={mute} aria-label={muteLabel} title={muteLabel} aria-pressed={micMuted} disabled={!connected}>{micMuted?<MicOff/>:<Mic/>}<i/></button>
    <button className="end-button" onClick={disconnect} aria-label="پایان مکالمه" title="پایان مکالمه"><PhoneOff/></button>
    <span className={`voice-pulse ${voice}`} aria-hidden="true"/>
    <span role="status" aria-live="polite">{micMuted&&connected?"میکروفون بی‌صداست":labels[voice]}</span>
  </div>
}
