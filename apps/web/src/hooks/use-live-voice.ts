"use client";
import {useCallback,useEffect,useRef} from "react";
import {api} from "../lib/api";
import {executeTool} from "../lib/tool-executor";
import {useRooH} from "../lib/store";
import {releaseAudioMedia,requestAudioMedia} from "../lib/media-session";
import {waNewSession} from "../lib/whatsapp";
import type {VoiceState} from "../lib/types";

type Session={id:string;token:string;idle_seconds:number};
type Runtime={session?:Session;pc?:RTCPeerConnection;dc?:RTCDataChannel;media?:MediaStream;
  audio?:HTMLAudioElement;ctx?:AudioContext;raf?:number;poll?:ReturnType<typeof setInterval>;
  recovery?:ReturnType<typeof setTimeout>;setup?:ReturnType<typeof setTimeout>;ready:boolean;
  abort:AbortController;closed:boolean;seen:Set<string>;inputSpeaking:boolean;outputSpeaking:boolean};

export function useLiveVoice(){
  const runtime=useRef<Runtime | undefined>(undefined);
  const set=useRooH(s=>s.set);
  const state=useCallback((voice:VoiceState,error?:string)=>set({voice,error}),[set]);
  const request=useCallback(async(run:Runtime,path:string,body?:unknown)=>{
    const r=await fetch(`${api.base}/api/voice/sessions/${run.session!.id}${path}`,{
      method:body===undefined?"GET":"POST",cache:"no-store",signal:AbortSignal.any([run.abort.signal,AbortSignal.timeout(10000)]),
      headers:{Authorization:`Bearer ${run.session!.token}`,"Content-Type":"application/json"},
      body:body===undefined?undefined:JSON.stringify(body)});
    const data=await r.json().catch(()=>({}));
    if(!r.ok)throw Object.assign(new Error(data.detail||"Voice server unavailable."),{status:r.status});
    return data;
  },[]);
  const stop=useCallback((run:Runtime,reason="Voice session ended.",failed=false)=>{
    if(run.closed)return;
    run.closed=true;
    clearInterval(run.poll);clearTimeout(run.recovery);clearTimeout(run.setup);
    if(run.raf)cancelAnimationFrame(run.raf);
    run.abort.abort();
    run.dc?.close();run.pc?.close();run.media?.getTracks().forEach(t=>t.stop());releaseAudioMedia();
    if(run.audio){run.audio.pause();run.audio.srcObject=null;run.audio.remove()}
    if(run.ctx)void run.ctx.close().catch(()=>{});
    if(run.session)void fetch(`${api.base}/api/voice/sessions/${run.session.id}/end`,{
      method:"POST",keepalive:true,headers:{Authorization:`Bearer ${run.session.token}`},
    }).catch(()=>{});
    if(runtime.current===run){runtime.current=undefined;set({voice:failed?"error":"disconnected",error:failed?reason:undefined,amplitude:0});
      window.dispatchEvent(new CustomEvent("rooh:output-amplitude",{detail:0}));
      window.dispatchEvent(new CustomEvent("rooh:voice-ended",{detail:reason}));}
    void waNewSession().catch(()=>{});
  },[set]);
  const disconnect=useCallback(()=>{if(runtime.current)stop(runtime.current)},[stop]);
  const resumePlayback=useCallback(()=>{
    const run=runtime.current;if(!run||run.closed)return;
    // Run both operations directly inside the click's user activation.
    void run.ctx?.resume().catch(()=>{});
    void run.audio?.play().then(()=>set({voicePlaybackBlocked:false,error:undefined}))
      .catch(()=>set({voicePlaybackBlocked:true,error:"برای شنیدن پاسخ، دکمهٔ فعال‌کردن پخش صدا را بزنید."}));
  },[set]);
  const connect=useCallback(async()=>{
    if(runtime.current&&!runtime.current.closed)return;
    const run:Runtime={abort:new AbortController(),closed:false,seen:new Set(),inputSpeaking:false,outputSpeaking:false,ready:false};
    runtime.current=run;set({voicePlaybackBlocked:false});state("connecting");
    // The server owns inactivity limits; a second browser timer can end a
    // response while its audio or tool result is still in flight.
    const ready=()=>{
      if(run.closed||run.ready||run.pc?.connectionState!=="connected"||run.dc?.readyState!=="open")return;
      run.ready=true;clearTimeout(run.setup);
      void request(run,"/ready",{}).catch(error=>{if(!run.closed)stop(run,error instanceof Error?error.message:"Voice connection failed.",true)});
      run.media?.getAudioTracks().forEach(t=>{t.enabled=!useRooH.getState().micMuted});
      state("listening");
    };
    try{
      if(!window.isSecureContext||!window.RTCPeerConnection)throw new Error("Voice requires HTTPS or localhost and a WebRTC-capable browser.");
      run.setup=setTimeout(()=>stop(run,"Voice connection timed out. Please try again.",true),45000);
      const media=await requestAudioMedia();
      if(run.closed){if(!runtime.current)releaseAudioMedia();return}
      run.media=media;media.getAudioTracks().forEach(t=>{t.enabled=false;t.onended=()=>{if(!run.closed)stop(run,"میکروفون قطع شد. اتصال دستگاه و مجوز مرورگر را بررسی کنید.",true)}});
      void waNewSession().catch(()=>{});
      const ctx=new AudioContext();run.ctx=ctx;
      // A suspended analyser must not block WebRTC setup. Browsers can require
      // another user gesture before allowing the audio context to resume.
      void ctx.resume().catch(()=>{});if(run.closed)return;
      const input=ctx.createAnalyser();input.fftSize=256;ctx.createMediaStreamSource(media).connect(input);
      let output:AnalyserNode|undefined;
      const sample=()=>{
        if(run.closed)return;
        const level=(node:AnalyserNode)=>{const data=new Float32Array(node.fftSize);node.getFloatTimeDomainData(data);return Math.min(1,Math.sqrt(data.reduce((a,v)=>a+v*v,0)/data.length)*5)};
        set({amplitude:useRooH.getState().micMuted?0:level(input)});
        if(output)window.dispatchEvent(new CustomEvent("rooh:output-amplitude",{detail:level(output)}));
        run.raf=requestAnimationFrame(sample);
      };sample();
      const audio=document.createElement("audio");audio.autoplay=true;audio.setAttribute("playsinline","");audio.hidden=true;run.audio=audio;
      document.body.appendChild(audio);
      const pc=new RTCPeerConnection();run.pc=pc;
      pc.ontrack=event=>{
        if(run.closed)return;
        const remote=event.streams[0]||new MediaStream([event.track]);audio.srcObject=remote;
        // This branch only measures audio; the HTML audio element plays it.
        output=ctx.createAnalyser();output.fftSize=256;ctx.createMediaStreamSource(remote).connect(output);
        void audio.play().catch(error=>{
          if(run.closed)return;
          if(error instanceof DOMException&&error.name==="NotAllowedError"){
            set({voicePlaybackBlocked:true,error:"برای شنیدن پاسخ، دکمهٔ فعال‌کردن پخش صدا را بزنید."});
          }else stop(run,"پخش پاسخ صوتی ممکن نشد. دوباره تلاش کنید.",true);
        });
      };
      // Hold the microphone until the server sideband is attached.
      media.getAudioTracks().forEach(t=>{t.enabled=false;pc.addTrack(t,media)});
      pc.onconnectionstatechange=()=>{
        if(run.closed)return;
        if(pc.connectionState==="connected"){
          clearTimeout(run.recovery);run.recovery=undefined;
          if(run.ready)state(run.outputSpeaking?"speaking":"listening");
          ready();
        }else if(pc.connectionState==="disconnected"){
          state("reconnecting");
          run.recovery??=setTimeout(()=>stop(run,"ارتباط صوتی برقرار نشد. دوباره تلاش کنید.",true),8000);
        }else if(["failed","closed"].includes(pc.connectionState))stop(run,"ارتباط صوتی قطع شد. دوباره تلاش کنید.",true);
      };
      const dc=pc.createDataChannel("oai-events");run.dc=dc;
      dc.onopen=ready;
      dc.onclose=()=>{if(!run.closed)stop(run,"Voice data connection closed.",true)};
      dc.onmessage=async event=>{
        if(run.closed)return;
        try{
          const message=JSON.parse(event.data);
          switch(message.type){
            case "input_audio_buffer.speech_started":run.inputSpeaking=true;state("listening");break;
            case "input_audio_buffer.speech_stopped":run.inputSpeaking=false;state("processing");break;
            case "response.created":state("processing");break;
            case "output_audio_buffer.started":run.outputSpeaking=true;state("speaking");break;
            case "output_audio_buffer.stopped":case "output_audio_buffer.cleared":run.outputSpeaking=false;state("listening");break;
            case "response.output_audio_transcript.done":
              if(message.transcript)useRooH.getState().addTranscript("assistant",message.transcript);break;
            case "response.done":{
              if(message.response?.status==="failed")throw new Error("OpenAI could not complete the voice response.");
              const calls=message.response?.status==="completed"?(message.response.output||[]).filter((item:{type:string})=>item.type==="function_call"):[];
              for(const call of calls){
                if(run.seen.has(call.call_id))continue;run.seen.add(call.call_id);state("processing");
                let result;
                try{result=await executeTool(call.name,JSON.parse(call.arguments||"{}"))}
                catch(error){result={ok:false,error:error instanceof Error?error.message:"Tool failed"}}
                if(run.closed)return;
                const serialized=JSON.stringify(result);
                const body={call_id:call.call_id,output:serialized.length<=5500?serialized:JSON.stringify({ok:false,error:"Tool result too large; ask for a narrower result."})};
                // The data channel can arrive just before the sideband event.
                let delivered=false;
                for(let i=0;i<5&&!delivered;i++){
                  try{await request(run,"/tool-result",body);delivered=true}
                  catch(error){if(i===4||run.closed||(error as {status?:number}).status!==409)throw error;await new Promise(resolve=>setTimeout(resolve,100))}
                }
              }
              if(!calls.length&&!run.outputSpeaking){state("listening")}
              break;
            }
            case "error":if(!["response_cancel_not_active","conversation_already_has_active_response"].includes(message.error?.code))throw new Error("OpenAI voice error. Check your connection and API access.");break;
          }
        }catch(error){if(!run.closed)stop(run,error instanceof Error?error.message:"Voice processing failed.",true)}
      };
      const offer=await pc.createOffer();await pc.setLocalDescription(offer);
      const tokenResponse=await fetch(`${api.base}/api/voice/sessions`,{method:"POST",signal:run.abort.signal,cache:"no-store"});
      const token=await tokenResponse.json();
      if(!tokenResponse.ok)throw new Error(token.detail||"Voice session unavailable.");
      run.session=token;
      if(run.closed){void fetch(`${api.base}/api/voice/sessions/${token.id}/end`,{method:"POST",headers:{Authorization:`Bearer ${token.token}`}}).catch(()=>{});return}
      const answer=await fetch(`${api.base}/api/voice/sessions/${token.id}/connect`,{
        method:"POST",signal:run.abort.signal,body:offer.sdp,
        headers:{Authorization:`Bearer ${token.token}`,"Content-Type":"application/sdp"}});
      if(!answer.ok){const error=await answer.json().catch(()=>({}));throw new Error(error.detail||"Could not connect voice.")}
      if(run.closed)return;
      await pc.setRemoteDescription({type:"answer",sdp:await answer.text()});
      if(run.closed)return;
      ready();
      let polling=false,failures=0;
      run.poll=setInterval(async()=>{
        if(polling||run.closed)return;polling=true;
        try{const status=await request(run,"");failures=0;if(status.closed)stop(run,`Voice ended: ${status.reason.replaceAll("_"," ")}.`)}
        catch(error){if(!run.closed&&(++failures>=3||[401,403,404].includes((error as {status?:number}).status||0)))stop(run,"ارتباط با سرویس صدا قطع شد. دوباره تلاش کنید.",true)}
        finally{polling=false}
      },1000);
    }catch(error){if(!run.closed){
      const name=error instanceof Error?error.name:"";
      const message=name==="NotAllowedError"?"اجازهٔ دسترسی به میکروفون داده نشد. مجوز میکروفون را در تنظیمات مرورگر فعال کنید.":name==="NotFoundError"?"میکروفونی پیدا نشد. دستگاه را وصل کنید و دوباره تلاش کنید.":name==="NotReadableError"?"میکروفون در دسترس نیست؛ برنامه‌های دیگر را بررسی کنید و دوباره تلاش کنید.":error instanceof Error?error.message:"شروع مکالمه ممکن نشد. دوباره تلاش کنید.";
      stop(run,message,true);
    }}
  },[request,set,state,stop]);
  useEffect(()=>{
    const mute=(event:Event)=>{const run=runtime.current;run?.media?.getAudioTracks().forEach(t=>{t.enabled=Boolean(run?.ready)&&!(event as CustomEvent<boolean>).detail});set({amplitude:0})};
    const leave=()=>disconnect();
    window.addEventListener("rooh:mute",mute);window.addEventListener("pagehide",leave);
    return()=>{window.removeEventListener("rooh:mute",mute);window.removeEventListener("pagehide",leave);disconnect()};
  },[disconnect,set]);
  return{connect,disconnect,resumePlayback};
}
