"use client";

import {useEffect,useRef,useState} from "react";

import {createChart,ColorType,CrosshairMode,type IChartApi,type ISeriesApi} from "lightweight-charts";

import {api} from "@/lib/api";

import {useRooH} from "@/lib/store";

import "./trading-panel.css";



type Candle={time:number;open:number;high:number;low:number;close:number;volume:number};

type Symbol="XAUUSD"|"EURUSD"|"GBPUSD";

type Frame="1m"|"5m"|"15m"|"1h"|"4h"|"1d";

const symbols:Symbol[]=["XAUUSD","EURUSD","GBPUSD"],frames:Frame[]=["1m","5m","15m","1h","4h","1d"];

const ema=(values:number[],period:number)=>{let out=values[0];return values.map((value,i)=>{if(i)out+=(value-out)*2/(period+1);return out})};

function metrics(data:Candle[]){const closes=data.map(x=>x.close);if(data.length<35)return null;const e12=ema(closes,12),e26=ema(closes,26),macd=e12.at(-1)!-e26.at(-1)!;const delta=closes.slice(-15).map((v,i,a)=>i?v-a[i-1]:0).slice(1);const gain=delta.reduce((a,v)=>a+Math.max(v,0),0)/14,loss=delta.reduce((a,v)=>a+Math.max(-v,0),0)/14;return{rsi:gain===0&&loss===0?50:loss?100-100/(1+gain/loss):100,macd,ema20:ema(closes,20).at(-1)!,support:Math.min(...data.slice(-30).map(x=>x.low)),resistance:Math.max(...data.slice(-30).map(x=>x.high))}}

export function TradingPanel(){

 const [facts,setFacts]=useState<Record<string,string|number>|null>(null);

 const analysisRequest=useRef<AbortController | undefined>(undefined);

 const [symbol,setSymbol]=useState<Symbol>("XAUUSD"),[frame,setFrame]=useState<Frame>("1h"),[data,setData]=useState<Candle[]>([]),[status,setStatus]=useState("Loading Twelve Data candles…"),[analysis,setAnalysis]=useState(""),[busy,setBusy]=useState(false),[attempt,setAttempt]=useState(0);

 const el=useRef<HTMLDivElement>(null),chart=useRef<IChartApi | undefined>(undefined),series=useRef<ISeriesApi<"Candlestick"> | undefined>(undefined);

 useEffect(()=>{const on=(e:Event)=>{const d=(e as CustomEvent).detail;if(symbols.includes(d.symbol))setSymbol(d.symbol);if(frames.includes(d.timeframe))setFrame(d.timeframe)};window.addEventListener("rooh:trading",on);return()=>window.removeEventListener("rooh:trading",on)},[]);

 useEffect(()=>{if(!el.current)return;const c=createChart(el.current,{autoSize:true,layout:{background:{type:ColorType.Solid,color:"#071827"},textColor:"#9bd9e8"},grid:{vertLines:{color:"#123448"},horzLines:{color:"#123448"}},crosshair:{mode:CrosshairMode.Normal},timeScale:{timeVisible:true,secondsVisible:false}});chart.current=c;series.current=c.addCandlestickSeries({upColor:"#37e7be",downColor:"#ff6986",wickUpColor:"#37e7be",wickDownColor:"#ff6986",borderVisible:false});return()=>{c.remove();chart.current=undefined;series.current=undefined}},[]);

 useEffect(()=>{series.current?.setData(data.map(c=>({...c,time:c.time as never})));if(data.length)chart.current?.timeScale().fitContent()},[data]);

 useEffect(()=>{let previous:number|undefined;return useRooH.subscribe(state=>{const gesture=state.gesture,box=el.current?.getBoundingClientRect();if(!gesture?.pinching||!box||!chart.current){previous=undefined;return}const x=gesture.pointer.x*innerWidth,y=gesture.pointer.y*innerHeight;if(x<box.left||x>box.right||y<box.top||y>box.bottom){previous=undefined;return}if(previous!==undefined){const scale=chart.current.timeScale(),range=scale.getVisibleLogicalRange();if(range)scale.scrollToPosition((x-previous)/8,false)}previous=x})},[]);

 useEffect(()=>{const controller=new AbortController();let dead=false,timer:ReturnType<typeof setTimeout>|undefined;setData([]);setAnalysis("");setFacts(null);analysisRequest.current?.abort();setBusy(false);setStatus("Loading Twelve Data candles…");const load=async()=>{try{const r=await fetch(`${api.base}/api/trading/candles?symbol=${symbol}&timeframe=${frame}&limit=300`,{signal:AbortSignal.any([controller.signal,AbortSignal.timeout(25000)])});const body=await r.json();if(!r.ok)throw new Error(body.detail||"Market feed unavailable");if(dead)return;setData(body.candles);setStatus("Twelve Data · updated every 60 seconds")}catch(e){if(dead)return;setStatus(e instanceof Error?e.message:"Market feed unavailable")}finally{if(!dead)timer=setTimeout(load,60000)}};void load();return()=>{dead=true;controller.abort();analysisRequest.current?.abort();clearTimeout(timer)}},[symbol,frame,attempt]);

 const m=metrics(data);async function requestAnalysis(){analysisRequest.current?.abort();const controller=new AbortController();analysisRequest.current=controller;setBusy(true);setAnalysis("");try{const r=await fetch(`${api.base}/api/trading/analysis?symbol=${symbol}&timeframe=${frame}`,{method:"POST",signal:AbortSignal.any([controller.signal,AbortSignal.timeout(45000)])});const body=await r.json();if(!r.ok)throw new Error(body.detail||"Analysis unavailable");if(controller.signal.aborted)return;setFacts(body.facts);setAnalysis(body.analysis)}catch(e){if(!controller.signal.aborted)setAnalysis(e instanceof Error?e.message:"Analysis unavailable")}finally{if(!controller.signal.aborted)setBusy(false)}}

 return <section className="trading-panel"><div className="trading-toolbar"><strong>MARKET INTELLIGENCE</strong><select value={symbol} onChange={e=>setSymbol(e.target.value as Symbol)} aria-label="Market symbol">{symbols.map(x=><option key={x}>{x}</option>)}</select><select value={frame} onChange={e=>setFrame(e.target.value as Frame)} aria-label="Timeframe">{frames.map(x=><option key={x}>{x}</option>)}</select><button onClick={()=>setAttempt(x=>x+1)}>Refresh data</button></div><div className="trading-status" role="status">{status}</div><div ref={el} className="trading-chart" aria-label={`${symbol} candlestick chart`}/><small>Chart preview · Full analysis below uses closed candles and Wilder smoothing.</small><div className="trading-metrics">{m?<><span>RSI 14 <b>{m.rsi.toFixed(1)}</b></span><span>MACD <b>{m.macd.toFixed(4)}</b></span><span>EMA 20 <b>{m.ema20.toFixed(4)}</b></span><span>Support <b>{m.support.toFixed(4)}</b></span><span>Resistance <b>{m.resistance.toFixed(4)}</b></span></>:<span>Indicators appear when at least 35 actual candles load.</span>}</div><div className="trading-analysis"><button disabled={busy||!m} onClick={requestAnalysis}>{busy?"Analyzing market candles…":"Full technical analysis"}</button>{facts&&<><div className="trading-facts">{Object.entries(facts).filter(([key])=>!['symbol','timeframe','last_candle_utc'].includes(key)).map(([key,value])=><div key={key}><small>{key.replaceAll('_',' ').toUpperCase()}</small><b>{typeof value==='number'?value.toLocaleString('en-US',{maximumFractionDigits:6}):value}</b></div>)}</div><small>Analysis candle (UTC): {new Date(Number(facts.last_candle_utc)*1000).toISOString()} · Closed candles only</small></>}{analysis&&<p>{analysis}</p>}</div><small>Source: Twelve Data · Latest candle: {data.length?new Date(data.at(-1)!.time*1000).toLocaleString():"waiting"} · No orders or trade execution</small></section>

}

