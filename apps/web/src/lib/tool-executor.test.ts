import {afterEach,beforeEach,describe,expect,it,vi} from "vitest";
import {executeTool} from "./tool-executor";
import {useRooH} from "./store";

describe("voice workspace navigation",()=>{
  beforeEach(()=>{
    useRooH.getState().clear();
    vi.stubGlobal("window",{dispatchEvent:vi.fn(),innerWidth:1200});
  });
  afterEach(()=>vi.unstubAllGlobals());
  it.each(["youtube","knowledge","trading"])("opens %s by voice",async section=>{
    await executeTool("open_section",{section});
    expect(useRooH.getState().panels.some(p=>p.kind===section)).toBe(true);
  });
  it("returns home and closes overlays without disconnecting voice",async()=>{
    useRooH.getState().set({voice:"listening"});
    useRooH.getState().openPanel("knowledge","Knowledge");
    await executeTool("go_back",{});
    expect(useRooH.getState().panels).toEqual([]);
    expect(useRooH.getState().voice).toBe("listening");
    const events=vi.mocked(window.dispatchEvent).mock.calls.map(([event])=>event.type);
    expect(events).toContain("rooh:close-overlays");
  });
  it("reports the required click when browser rejects voice fullscreen",async()=>{
    vi.stubGlobal("document",{fullscreenElement:null,documentElement:{requestFullscreen:vi.fn().mockRejectedValue(new Error("User gesture required"))}});
    expect(await executeTool("set_fullscreen",{enabled:true})).toMatchObject({fullscreen:false,requires_click:true});
  });
  it("exits fullscreen",async()=>{
    const exitFullscreen=vi.fn().mockResolvedValue(undefined);
    vi.stubGlobal("document",{fullscreenElement:{},exitFullscreen});
    expect(await executeTool("set_fullscreen",{enabled:false})).toEqual({fullscreen:false});
    expect(exitFullscreen).toHaveBeenCalledOnce();
  });
});


describe("removed tools",()=>{
  it.each(["load_3d_model","list_3d_models","activate_vision","analyze_vision"])("rejects %s",async name=>{
    await expect(executeTool(name,{})).rejects.toThrow("Unsupported workspace action");
  });
});
