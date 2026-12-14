import {afterEach,beforeEach,describe,expect,it,vi} from "vitest";

const mocks=vi.hoisted(()=>({
  set:vi.fn(),muted:false,cleanups:[] as (()=>void)[],media:vi.fn(),release:vi.fn(),
}));
vi.mock("react",()=>({
  useRef:()=>({current:undefined}),
  useCallback:(callback:unknown)=>callback,
  useEffect:(effect:()=>()=>void)=>{mocks.cleanups.push(effect())},
}));
vi.mock("../lib/api",()=>({api:{base:"http://localhost:8000"}}));
vi.mock("../lib/tool-executor",()=>({executeTool:vi.fn()}));
vi.mock("../lib/whatsapp",()=>({waNewSession:vi.fn().mockResolvedValue({})}));
vi.mock("../lib/media-session",()=>({requestAudioMedia:mocks.media,releaseAudioMedia:mocks.release}));
vi.mock("../lib/store",()=>({useRooH:Object.assign(
  (select:(state:{set:typeof mocks.set})=>unknown)=>select({set:mocks.set}),
  {getState:()=>({micMuted:mocks.muted})},
)}));
import {useLiveVoice} from "./use-live-voice";

class Peer {
  static latest:Peer;
  connectionState="new";
  onconnectionstatechange=()=>{};
  ontrack=(_event:unknown)=>{};
  channel={readyState:"connecting",onopen:()=>{},onclose:()=>{},onmessage:()=>{},close:vi.fn()};
  constructor(){Peer.latest=this}
  addTrack=vi.fn();
  createDataChannel=()=>this.channel;
  createOffer=async()=>({sdp:"v=0"});
  setLocalDescription=async()=>{};
  setRemoteDescription=async()=>{};
  close=vi.fn();
  connected(){this.connectionState="connected";this.onconnectionstatechange()}
  open(){this.channel.readyState="open";this.channel.onopen()}
}
const track={enabled:true,onended:()=>{},stop:vi.fn()};
let fetcher:ReturnType<typeof vi.fn>;
beforeEach(()=>{
  vi.useFakeTimers();vi.clearAllMocks();mocks.muted=false;
  track.enabled=true;
  mocks.media.mockResolvedValue({getAudioTracks:()=>[track],getTracks:()=>[track]});
  const browser=Object.assign(new EventTarget(),{isSecureContext:true,RTCPeerConnection:Peer});
  vi.stubGlobal("window",browser);
  vi.stubGlobal("RTCPeerConnection",Peer);
  vi.stubGlobal("AudioContext",class {
    resume=async()=>{};close=async()=>{};
    createAnalyser=()=>({fftSize:256,getFloatTimeDomainData:()=>{}});
    createMediaStreamSource=()=>({connect:()=>{}});
  });
  vi.stubGlobal("requestAnimationFrame",()=>1);
  vi.stubGlobal("cancelAnimationFrame",vi.fn());
  vi.stubGlobal("document",{body:{appendChild:vi.fn()},createElement:()=>({play:vi.fn().mockResolvedValue(undefined),pause:vi.fn(),remove:vi.fn(),setAttribute:vi.fn()})});
  fetcher=vi.fn(async(url:string)=>{
    if(url.endsWith("/connect"))return new Response("v=0");
    if(url.endsWith("/sessions"))return Response.json({id:"session",token:"token",idle_seconds:15});
    return Response.json({closed:false});
  });
  vi.stubGlobal("fetch",fetcher);
});
afterEach(()=>{
  mocks.cleanups.splice(0).forEach(cleanup=>cleanup());
  vi.useRealTimers();vi.unstubAllGlobals();
});

describe("WebRTC voice lifecycle",()=>{
  it("does not wait for autoplay permission before negotiating the call",async()=>{
    vi.stubGlobal("AudioContext",class {
      resume=()=>new Promise<void>(()=>{});close=async()=>{};
      createAnalyser=()=>({fftSize:256,getFloatTimeDomainData:()=>{}});
      createMediaStreamSource=()=>({connect:()=>{}});
    });
    await useLiveVoice().connect();
    expect(fetcher).toHaveBeenCalledWith(expect.stringContaining('/connect'),expect.anything());
  });
  it("lets the user unlock playback without dropping a connected call",async()=>{
    const audio={play:vi.fn().mockRejectedValueOnce(new DOMException('blocked','NotAllowedError')).mockResolvedValue(undefined),pause:vi.fn(),remove:vi.fn(),setAttribute:vi.fn(),srcObject:null};
    vi.stubGlobal('document',{body:{appendChild:vi.fn()},createElement:()=>audio});
    const hook=useLiveVoice();await hook.connect();Peer.latest.connected();Peer.latest.open();
    Peer.latest.ontrack({streams:[{}]});await Promise.resolve();
    expect(mocks.set).toHaveBeenCalledWith(expect.objectContaining({voicePlaybackBlocked:true}));
    expect(Peer.latest.close).not.toHaveBeenCalled();
    hook.resumePlayback();await Promise.resolve();
    expect(mocks.set).toHaveBeenCalledWith({voicePlaybackBlocked:false,error:undefined});
  });
  it("keeps the microphone disabled until both transport and data channel are ready",async()=>{
    await useLiveVoice().connect();
    expect(track.enabled).toBe(false);
    // A mute toggle during setup must not enable the microphone early.
    window.dispatchEvent(new CustomEvent("rooh:mute",{detail:false}));
    expect(track.enabled).toBe(false);
    Peer.latest.open();expect(track.enabled).toBe(false);
    Peer.latest.connected();expect(track.enabled).toBe(true);
    expect(mocks.set).toHaveBeenLastCalledWith({voice:"listening",error:undefined});
  });
  it("preserves mute when the connection becomes ready",async()=>{
    mocks.muted=true;await useLiveVoice().connect();
    Peer.latest.connected();Peer.latest.open();
    expect(track.enabled).toBe(false);
  });
  it("allows a brief network interruption to recover",async()=>{
    await useLiveVoice().connect();Peer.latest.connected();Peer.latest.open();
    Peer.latest.connectionState="disconnected";Peer.latest.onconnectionstatechange();
    expect(mocks.set).toHaveBeenLastCalledWith({voice:"reconnecting",error:undefined});
    await vi.advanceTimersByTimeAsync(3000);
    expect(Peer.latest.close).not.toHaveBeenCalled();
    Peer.latest.connected();await vi.advanceTimersByTimeAsync(6000);
    expect(Peer.latest.close).not.toHaveBeenCalled();
  });
  it("times out when signaling succeeds but the data channel never opens",async()=>{
    await useLiveVoice().connect();Peer.latest.connected();
    await vi.advanceTimersByTimeAsync(45000);
    expect(Peer.latest.close).toHaveBeenCalledOnce();
    expect(track.stop).toHaveBeenCalledOnce();
    expect(mocks.set).toHaveBeenLastCalledWith(expect.objectContaining({voice:"error"}));
  });
  it("survives a monitoring failure and stays open beyond two minutes",async()=>{
    await useLiveVoice().connect();Peer.latest.connected();Peer.latest.open();
    fetcher.mockRejectedValueOnce(new TypeError("network"));
    await vi.advanceTimersByTimeAsync(121000);
    expect(Peer.latest.close).not.toHaveBeenCalled();
  });
  it("closes and releases the microphone when recovery expires",async()=>{
    await useLiveVoice().connect();Peer.latest.connected();Peer.latest.open();
    Peer.latest.connectionState="disconnected";Peer.latest.onconnectionstatechange();
    await vi.advanceTimersByTimeAsync(8000);
    expect(Peer.latest.close).toHaveBeenCalledOnce();
    expect(track.stop).toHaveBeenCalledOnce();
  });
  it("ends after three consecutive monitoring failures",async()=>{
    await useLiveVoice().connect();Peer.latest.connected();Peer.latest.open();
    fetcher.mockRejectedValue(new TypeError("network"));
    await vi.advanceTimersByTimeAsync(3000);
    expect(Peer.latest.close).toHaveBeenCalledOnce();
    expect(mocks.set).toHaveBeenLastCalledWith(expect.objectContaining({voice:"error"}));
  });
  it("explains denied microphone permission without starting a paid session",async()=>{
    mocks.media.mockRejectedValue(new DOMException("Permission denied","NotAllowedError"));
    await useLiveVoice().connect();
    expect(fetcher).not.toHaveBeenCalled();
    expect(mocks.set).toHaveBeenLastCalledWith(expect.objectContaining({voice:"error",error:expect.stringContaining("میکروفون")}));
  });
});
