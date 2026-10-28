import express from 'express';
import rateLimit from 'express-rate-limit';
import QRCode from 'qrcode';
import WA from 'whatsapp-web.js';
import {timingSafeEqual} from 'node:crypto';
import {mkdirSync,appendFileSync,readFileSync,existsSync} from 'node:fs';
import {resolve} from 'node:path';
const secret=process.env.WHATSAPP_BRIDGE_SECRET;
if(!secret||secret.length<32)throw Error('WHATSAPP_BRIDGE_SECRET must contain at least 32 characters');
const dir=resolve(process.env.WHATSAPP_DATA_DIR||'../../.rooh-private');mkdirSync(dir,{recursive:true,mode:0o700});
const chromePath=process.env.WHATSAPP_CHROME_PATH||[`${process.env.PROGRAMFILES}/Google/Chrome/Application/chrome.exe`,`${process.env.LOCALAPPDATA}/Google/Chrome/Application/chrome.exe`].find(path=>existsSync(path));
const journal=resolve(dir,'sends.jsonl'), attempts=new Map();
if(existsSync(journal))for(const line of readFileSync(journal,'utf8').trim().split('\n')){if(line){const row=JSON.parse(line);attempts.set(row.id,row)}}
let client,initializing=false,generation=0,seq=0;
let snapshot={state:'DISCONNECTED',qr:null,expires_at:null,account:null,error:null};
const streams=new Set();
function update(patch){snapshot={...snapshot,...patch};if(snapshot.state!=='WAITING_FOR_QR'){snapshot.qr=null;snapshot.expires_at=null}for(const res of streams)res.write(`data: ${JSON.stringify(snapshot)}\n\n`)}
async function connect(){if(initializing||['CONNECTED','WAITING_FOR_QR','AUTHENTICATING'].includes(snapshot.state))return;initializing=true;const epoch=++generation;update({state:client?'RECONNECTING':'INITIALIZING',error:null});try{if(client)await client.destroy().catch(()=>{});client=new WA.Client({authStrategy:new WA.LocalAuth({dataPath:resolve(dir,'auth')}),puppeteer:{headless:true,...(chromePath?{executablePath:chromePath}:{})},qrMaxRetries:8,authTimeoutMs:60000,takeoverOnConflict:false});
client.on('qr',async raw=>{const serial=++seq;const qr=await QRCode.toDataURL(raw,{width:320,margin:4});if(epoch===generation&&serial===seq)update({state:'WAITING_FOR_QR',qr,expires_at:Date.now()+20000})});
client.on('authenticated',()=>{if(epoch===generation){seq++;update({state:'AUTHENTICATING'})}});
client.on('ready',()=>{if(epoch===generation){seq++;update({state:'CONNECTED',account:client.info?.wid?.user||null});client.pupBrowser?.once('disconnected',()=>{if(epoch===generation){seq++;update({state:'ERROR',account:null,error:'WhatsApp browser closed. Reconnect explicitly.'})}})}});
client.on('auth_failure',()=>{if(epoch===generation){seq++;update({state:'ERROR',error:'Authentication failed. Reconnect and scan again.'})}});
client.on('disconnected',()=>{if(epoch===generation){seq++;update({state:'DISCONNECTED',account:null,error:'Connection lost. Reconnect explicitly; no messages will be retried.'})}});
let timer;try{await Promise.race([client.initialize(),new Promise((_,reject)=>{timer=setTimeout(()=>reject(Error('INITIALIZATION_TIMEOUT')),75000)})])}finally{clearTimeout(timer)}}catch(error){if(epoch===generation){generation++;seq++;update({state:'ERROR',error:error.message==='INITIALIZATION_TIMEOUT'?'WhatsApp Web initialization timed out. Check internet access to web.whatsapp.com, then reconnect.':error.message?.includes('Could not find Chrome')?'Chromium is missing. Install Puppeteer Chrome or configure WHATSAPP_CHROME_PATH.':'Browser could not start. Check Chromium installation, network, and session conflicts.'});void client?.destroy().catch(()=>{})}}finally{initializing=false}}
const app=express();app.disable('x-powered-by');app.use((req,res,next)=>{res.set('Cache-Control','no-store');const supplied=Buffer.from(req.headers.authorization?.replace(/^Bearer /,'')||'');const expected=Buffer.from(secret);if(supplied.length!==expected.length||!timingSafeEqual(supplied,expected))return res.sendStatus(401);next()});app.use(rateLimit({windowMs:60000,limit:100}));app.use(express.json({limit:'16kb'}));
app.get('/status',(_,res)=>res.json({...snapshot,qr:snapshot.expires_at>Date.now()?snapshot.qr:null}));
app.get('/events',(req,res)=>{res.set({'Content-Type':'text/event-stream','Connection':'keep-alive'});res.flushHeaders();streams.add(res);res.write(`data: ${JSON.stringify(snapshot)}\n\n`);const timer=setInterval(()=>res.write(': heartbeat\n\n'),15000);req.on('close',()=>{clearInterval(timer);streams.delete(res)})});
app.post('/connect',(_,res)=>{void connect();res.json({accepted:true})});
app.post('/disconnect',async(_,res)=>{generation++;seq++;update({state:'DISCONNECTED',account:null});try{await client?.logout();await client?.destroy().catch(()=>{});res.json({disconnected:true})}catch{res.status(503).json({error:'Could not unlink. Remove ROOH in phone Linked Devices.'})}});
app.post('/validate',async(req,res)=>{if(snapshot.state!=='CONNECTED')return res.sendStatus(409);if(!/^\+[1-9]\d{7,14}$/.test(req.body.phone||''))return res.sendStatus(400);try{res.json({valid:Boolean(await client.getNumberId(req.body.phone.slice(1)))})}catch{res.sendStatus(503)}});
function record(row){appendFileSync(journal,JSON.stringify(row)+'\n',{mode:0o600,flush:true});attempts.set(row.id,row)}
app.post('/send',async(req,res)=>{const {id,phone,message}=req.body;if(!/^[a-f0-9]{32}$/.test(id||'')||!/^\+[1-9]\d{7,14}$/.test(phone||'')||typeof message!=='string'||!message.trim()||message.length>4000)return res.sendStatus(400);if(attempts.has(id))return res.json(attempts.get(id));if(snapshot.state!=='CONNECTED')return res.status(409).json({error:'Disconnected'});record({id,status:'UNCERTAIN'});try{const target=await client.getNumberId(phone.slice(1));if(!target){record({id,status:'FAILED'});return res.json(attempts.get(id))}const sent=await client.sendMessage(target._serialized,message);record({id,status:'SENT',message_id:sent.id._serialized});res.json(attempts.get(id))}catch{res.json({id,status:'UNCERTAIN'})}});
const server=app.listen(Number(process.env.WHATSAPP_BRIDGE_PORT||3010),'127.0.0.1');server.on('error',()=>{console.error('Bridge port unavailable; another instance may be running.');process.exit(1)});
setInterval(()=>{if(snapshot.qr&&snapshot.expires_at<=Date.now())update({qr:null,expires_at:null})},1000).unref();
async function close(){generation++;server.close();for(const res of streams)res.end();await client?.destroy().catch(()=>{});process.exit(0)}process.on('SIGINT',close);process.on('SIGTERM',close);

process.on("message",message=>{if(message?.type==="shutdown")void close()});
