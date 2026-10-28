"use client";
import {useEffect,useState} from 'react';
import {motion,AnimatePresence} from 'framer-motion';
import {WhatsAppRequestError,waArm,waCancel,waConfirm,waDraft,waRequest,waStream,waUnlockLocal} from '@/lib/whatsapp';
import './whatsapp.css';

type Connection={state:string;qr?:string|null;expires_at?:number|null;account?:string|null;error?:string|null};
type Problem={message:string;transient:boolean};
export function WhatsAppPanel(){
 const [open,setOpen]=useState(false),[state,setState]=useState<Connection>({state:'DISCONNECTED'});
 const [,setRevision]=useState(0),[error,setError]=useState<Problem|null>(null),[streamError,setStreamError]=useState(''),[notice,setNotice]=useState('');
 const [autoConnect,setAutoConnect]=useState(true),[name,setName]=useState(''),[phone,setPhone]=useState(''),[contacts,setContacts]=useState<{id:string;name:string;phone:string}[]>([]),[now,setNow]=useState(Date.now()),[requesting,setRequesting]=useState(false);
 const {draft,armed,unlocked}=waDraft();
 const busy=requesting||['INITIALIZING','RECONNECTING','AUTHENTICATING'].includes(state.state);
 const run=async(action:()=>Promise<unknown>)=>{try{setError(null);await action()}catch(e){setError({message:e instanceof Error?e.message:'WhatsApp unavailable',transient:e instanceof TypeError||e instanceof WhatsAppRequestError&&e.status>=500})}};
 useEffect(()=>{
   const show=(e:Event)=>{setAutoConnect((e as CustomEvent).detail?.autoConnect!==false);setOpen(true)},update=()=>setRevision(x=>x+1);
   const result=(e:Event)=>{const d=(e as CustomEvent).detail;setNotice(`Message result: ${d.status}. ${d.status==='SENT'?'Accepted by WhatsApp; recipient delivery is not confirmed.':'Check WhatsApp before sending again.'}`)};
   window.addEventListener('rooh:whatsapp-open',show);window.addEventListener('rooh:whatsapp-update',update);window.addEventListener('rooh:whatsapp-result',result);
   const timer=setInterval(()=>setNow(Date.now()),1000);
   return()=>{clearInterval(timer);window.removeEventListener('rooh:whatsapp-open',show);window.removeEventListener('rooh:whatsapp-update',update);window.removeEventListener('rooh:whatsapp-result',result)};
 },[]);
 useEffect(()=>{
   if(!unlocked)return;
   const controller=new AbortController();let retry:ReturnType<typeof setTimeout>;let previous='';
   const receive=(s:Connection)=>{
     if(controller.signal.aborted)return;
     if(s.state==='CONNECTED'&&previous!=='CONNECTED'){setOpen(false);window.dispatchEvent(new Event('rooh:whatsapp-connected'))}
     previous=s.state;setState(s);setStreamError('');
     // A current server event supersedes an earlier service outage, while
     // contact validation errors and message results retain their meaning.
     setError(current=>current?.transient?null:current);
     if(s.state!=='CONNECTED')void waCancel().catch(()=>{});
   };
   const connect=()=>{void waStream(controller.signal,receive).catch(e=>{
     if(controller.signal.aborted)return;
     setState({state:'ERROR'});setStreamError(e.message);void waCancel().catch(()=>{});
     retry=setTimeout(connect,3000);
   })};
   connect();void waRequest('/contacts').then(setContacts).catch(()=>{});
   return()=>{controller.abort();clearTimeout(retry)};
 },[unlocked]);
 const connectAccount=async()=>{
   setRequesting(true);setError(null);
   try{
     await waUnlockLocal();
     const current:Connection=await waRequest('/status');
     if(autoConnect&&['DISCONNECTED','ERROR'].includes(current.state))await waRequest('/connect',{});
     setState(await waRequest('/status'));
   }finally{setRequesting(false)}
 };
 useEffect(()=>{
   if(!open)return;
   void run(connectAccount);
   // The user's panel-open action starts the QR flow once. Server events
   // update the panel without starting another connection attempt.
   // eslint-disable-next-line react-hooks/exhaustive-deps
 },[open,autoConnect]);
 const remaining=draft?Math.max(0,Math.ceil(draft.expires-now/1000)):0;
 const qrVisible=Boolean(state.qr&&state.expires_at&&state.expires_at>now);
 return <>
   <button className="wa-launch" onClick={()=>{setAutoConnect(true);setOpen(x=>!x)}}>◉ WhatsApp{state.state==='CONNECTED'?' ✓':''}</button>
   <AnimatePresence>{open&&<motion.section className="wa-panel" initial={{opacity:0,scale:.9,y:30}} animate={{opacity:1,scale:1,y:0}} exit={{opacity:0,scale:.9}} aria-label="WhatsApp connection">
     <header><b>WhatsApp</b><button onClick={()=>setOpen(false)} aria-label="Close WhatsApp panel">×</button></header>
     {state.state==='CONNECTED'&&<p role="status">واتساپ وصل است ✓</p>}
     {(!unlocked||requesting||['DISCONNECTED','INITIALIZING','RECONNECTING'].includes(state.state))&&!error&&!streamError&&<p className="wa-progress" role="status" dir="rtl">در حال آماده‌سازی کد QR…</p>}
     {qrVisible&&<div className="wa-qr"><img src={state.qr!} alt="کد اتصال واتساپ؛ با گوشی اسکن کنید" width={280} height={280}/><p dir="rtl">با واتساپ گوشی اسکن کن</p><small>WhatsApp → Linked devices → Link a device</small></div>}
     {state.state==='WAITING_FOR_QR'&&!qrVisible&&<p role="status" dir="rtl">کد تازه تا چند لحظهٔ دیگر ظاهر می‌شود…</p>}
     {state.state==='AUTHENTICATING'&&<p role="status" dir="rtl">در حال وصل‌شدن…</p>}
       {draft&&<article><b>Confirm exact message · {remaining}s</b><p>{draft.recipient} · {draft.phone}</p><blockquote>{draft.message}</blockquote><button disabled={!remaining||armed} onClick={()=>void run(waArm)}>{armed?'Say “Yes, send it” now':'Enable voice confirmation'}</button><button disabled={!remaining} onClick={()=>void run(async()=>{if(!armed)await waArm();await waConfirm('yes, send it')})}>Confirm & send</button><button onClick={()=>void run(waCancel)}>Cancel</button></article>}
       {state.state==='CONNECTED'&&<details><summary>Approved contacts ({contacts.length})</summary>
         {contacts.map(c=><p key={c.id}>{c.name} · {c.phone} <button onClick={()=>void run(async()=>{await waRequest(`/contacts/${c.id}/remove`,{});await waCancel();setContacts(await waRequest('/contacts'))})}>Remove</button></p>)}
         <form onSubmit={e=>{e.preventDefault();void run(async()=>{await waRequest('/contacts',{name,phone});setContacts(await waRequest('/contacts'));setName('');setPhone('')})}}><input aria-label="Contact name" placeholder="Name" value={name} onChange={e=>setName(e.target.value)} required maxLength={80}/><input aria-label="International phone number" placeholder="+14155552671" value={phone} onChange={e=>setPhone(e.target.value)} required pattern="\+[1-9][0-9]{7,14}"/><button>Add approved contact</button></form>
       </details>}
     {state.state==='CONNECTED'&&<button onClick={()=>void run(async()=>{await waCancel();await waRequest('/disconnect',{});setState(await waRequest('/status'));setOpen(false)})}>قطع اتصال</button>}
     {(error?.message||streamError||state.error)&&<div role="alert"><p>{error?.message||streamError||state.error}</p><button disabled={busy} onClick={()=>void run(connectAccount)}>تلاش دوباره</button></div>}
     {notice&&<p role="status">{notice}</p>}
   </motion.section>}</AnimatePresence>
 </>;
}
