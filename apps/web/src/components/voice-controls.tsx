"use client";
import {useEffect} from "react";
import {Mic,MicOff,PhoneOff} from "lucide-react";
import {useRooH} from "@/lib/store";
import {useLiveVoice} from "@/hooks/use-live-voice";

export function VoiceControls({onEnd}:{onEnd:()=>void}){
  const {connect,disconnect}=useLiveVoice(),{voice,micMuted,set}=useRooH();
  useEffect(()=>{void connect()},[connect]);
  function mute(){const next=!micMuted;set({micMuted:next});window.dispatchEvent(new CustomEvent("rooh:mute",{detail:next}))}
  function end(){disconnect();onEnd()}
  return <div className="voice-controls compact"><button className={`mic-button active ${micMuted?"muted":""}`} onClick={mute} aria-label={micMuted?"Unmute microphone":"Mute microphone"}>{micMuted?<MicOff/>:<Mic/>}<i/></button><button className="end-button" onClick={end} aria-label="End voice session"><PhoneOff/></button><span className={`voice-pulse ${voice}`}/></div>
}
