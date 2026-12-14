import {setBrowserFullscreen} from "./browser-controls";
import {waTool,waVoiceApproval} from "./whatsapp";
import {api} from "./api";
import {useRooH} from "./store";

const text=(v:unknown,name:string)=>{if(typeof v!=="string"||!v.trim())throw new Error(`${name} is required`);return v.trim()};
const number=(v:unknown,fallback:number)=>typeof v==="number"&&Number.isFinite(v)?v:fallback;

export async function executeTool(name:string,args:Record<string,unknown>):Promise<unknown>{
  const id=crypto.randomUUID();
  if(typeof window!=="undefined")window.dispatchEvent(new CustomEvent("rooh:execution",{detail:{id,status:"executing"}}));
  try{const result=await runTool(name,args);if(typeof window!=="undefined")window.dispatchEvent(new CustomEvent("rooh:execution",{detail:{id,status:"completed"}}));return result}
  catch(error){if(typeof window!=="undefined")window.dispatchEvent(new CustomEvent("rooh:execution",{detail:{id,status:"error"}}));throw error}
}
async function runTool(name:string,args:Record<string,unknown>):Promise<unknown>{
  if(typeof window!=="undefined")window.dispatchEvent(new CustomEvent("rooh:tool-action",{detail:{name}}));
  if(name==="confirm_whatsapp_message")return await waVoiceApproval(text(args.approval,"approval"))||{confirmed:false,message:"Enable voice confirmation on the panel, then say the exact approval phrase."};
  if(["connect_whatsapp","get_whatsapp_status","prepare_whatsapp_message","cancel_whatsapp_message"].includes(name))return waTool(name,args);
  const s=useRooH.getState();
  if(name==="set_fullscreen"){
    if(typeof args.enabled!=="boolean")throw new Error("enabled must be a boolean");
    return setBrowserFullscreen(args.enabled);
  }
  if(name==="go_back"){
    window.dispatchEvent(new Event("rooh:close-overlays"));
    s.clear();
    window.dispatchEvent(new CustomEvent("rooh:navigate",{detail:{destination:"core"}}));
    return{returned:true,destination:"home"};
  }
  if(name==="open_section"){
    const section=String(args.section);
    if(section==="home")return executeTool("go_back",{});
    if(section==="website")return executeTool("open_website_builder",{});
    if(section==="whatsapp")return executeTool("connect_whatsapp",{});
    const titles={youtube:"Media",knowledge:"Knowledge",trading:"Market Analyst"} as const;
    if(!(section in titles))throw new Error("Unknown section");
    s.openPanel(section as keyof typeof titles,titles[section as keyof typeof titles]);
    return{opened:true,section};
  }
  if(name==="open_trading_analyst"||name==="analyze_market"){
    const symbol=String(args.symbol||"XAUUSD"),timeframe=String(args.timeframe||"1h");
    if(!["XAUUSD","EURUSD","GBPUSD"].includes(symbol)||!["1m","5m","15m","1h","4h","1d"].includes(timeframe))throw new Error("Unsupported market selection");
    s.openPanel("trading","Market Analyst");
    window.dispatchEvent(new CustomEvent("rooh:trading",{detail:{symbol,timeframe}}));
    if(name==="open_trading_analyst")return{opened:true,symbol,timeframe};
    const r=await fetch(`${api.base}/api/trading/analysis?symbol=${symbol}&timeframe=${timeframe}`,{method:"POST",signal:AbortSignal.timeout(45000)});
    const body=await r.json();if(!r.ok)throw new Error(body.detail||"Analysis unavailable");
    return body;
  }
  if(name==="open_website_builder"||name==="edit_website"){
    window.dispatchEvent(new CustomEvent("rooh:website-builder",{detail:{prompt:typeof args.prompt==="string"?args.prompt:"",edit:name==="edit_website",auto:true}}));
    return {opened:true,message:"Website builder opened. Generation requires the v0 API key on the server."};
  }
  if(name==="navigate_neural_universe"){
    const destination=String(args.destination||"core");
    if(!["closer","core","network","universe","galaxy"].includes(destination))throw new Error("Unknown neural-space destination");
    window.dispatchEvent(new CustomEvent("rooh:navigate",{detail:{destination}}));
    return{navigating:true,destination};
  }
  if(["focus_panel","move_panel","resize_panel"].includes(name)){
    const p=s.panels.find(p=>p.id===args.panel_id||p.kind===args.kind);if(!p)throw new Error("Panel not found");
    if(name==="focus_panel")s.focusPanel(p.id);
    const finite=(v:unknown)=>{if(typeof v!=="number"||!Number.isFinite(v))throw new Error("Coordinates must be finite numbers");return v};
    if(name==="move_panel")s.movePanel(p.id,finite(args.x),finite(args.y));
    if(name==="resize_panel")s.resizePanel(p.id,finite(args.width),finite(args.height));
    return{updated:true,panel_id:p.id};
  }
  switch(name){
    case"open_knowledge_panel":case"search_wikipedia":case"open_knowledge_profile":{
      const q=text(args.query,"query"),p=await api.profile(q,String(args.language||"fa"));
      s.set({profile:p});s.openPanel("knowledge",p.title);return{displayed:true,title:p.title,source:p.page_url};
    }
    case"search_youtube":{
      const query=text(args.query,"query"),d=await api.youtube(query);s.set({youtube:d.items,youtubeQuery:query,videoId:undefined,error:undefined});s.openPanel("youtube","Media");
      return{found:true,count:d.items.length,results:d.items.slice(0,5).map(x=>({video_id:x.id,title:x.title,channel:x.channel}))};
    }
    case"open_video_panel":case"open_youtube_video":{
      const id=text(args.video_id,"video_id");
      if(!s.youtube.some(x=>x.id===id))throw new Error("Search YouTube first and choose a video_id from verified results");
      s.set({videoId:id});s.openPanel("youtube","Media");return{opened:true,video_id:id};
    }
    case"control_youtube_player":{
      const action=text(args.action,"action");
      if(action==="close"){
        const panel=s.panels.find(item=>item.kind==="youtube");
        s.set({videoId:undefined});
        if(panel)s.closePanel(panel.id);
        return{closed:true};
      }
      if(action==="next"){
        if(!s.youtube.length)throw new Error("Search YouTube before asking for another video");
        const current=s.youtube.findIndex(item=>item.id===s.videoId),next=s.youtube[(current+1)%s.youtube.length];
        s.set({videoId:next.id,error:undefined});
        if(!s.panels.some(item=>item.kind==="youtube"))s.openPanel("youtube","Media");
        return{opened:true,video_id:next.id,title:next.title};
      }
      if(!s.videoId)throw new Error("Open a YouTube result before controlling playback");
      if(!["play","pause","seek","volume"].includes(action))throw new Error(`Unsupported YouTube action: ${action}`);
      window.dispatchEvent(new CustomEvent("rooh:youtube",{detail:args}));
      return{sent:true,action};
    }
    case"close_panel":{const p=s.panels.find(x=>x.id===args.panel_id||x.kind===args.kind);if(!p)throw new Error("Panel not found");s.closePanel(p.id);return{closed:true};}
    case"arrange_workspace":s.arrange();return{arranged:true,count:s.panels.length};
    case"clear_workspace":s.clear();return{cleared:true};
    default:throw new Error(`Unsupported workspace action: ${name}`);
  }
}
