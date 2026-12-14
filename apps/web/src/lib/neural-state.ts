"use client";
import {useEffect,useState} from "react";
import {useRooH} from "./store";
export type NeuralState="INITIALIZING"|"IDLE"|"LISTENING"|"THINKING"|"SPEAKING"|"EXECUTING"|"COMPLETED"|"ERROR";
export function useNeuralState():NeuralState{
 const voice=useRooH(s=>s.voice),error=useRooH(s=>s.error);
 const [execution,setExecution]=useState<NeuralState>();
 useEffect(()=>{const active=new Set<string>();let timer:ReturnType<typeof setTimeout>;const changed=(event:Event)=>{const {id,status}=(event as CustomEvent<{id:string;status:string}>).detail;clearTimeout(timer);if(status==="executing")active.add(id);else active.delete(id);setExecution(active.size?"EXECUTING":status==="error"?"ERROR":"COMPLETED");if(!active.size)timer=setTimeout(()=>setExecution(undefined),1800)};window.addEventListener("rooh:execution",changed);return()=>{clearTimeout(timer);window.removeEventListener("rooh:execution",changed)}},[]);
 if(error||voice==="error")return "ERROR";
 if(voice==="speaking")return "SPEAKING";
 if(voice==="processing")return "THINKING";
 if(execution)return execution;
 if(voice==="listening")return "LISTENING";
 if(voice==="connecting"||voice==="reconnecting")return "INITIALIZING";
 return "IDLE";
}
