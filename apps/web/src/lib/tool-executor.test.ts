import {beforeEach,describe,expect,it} from "vitest";
import {executeTool} from "./tool-executor";
import {useRooH} from "./store";

describe("3D tool execution",()=>{
  beforeEach(()=>useRooH.getState().clear());

  it.each([
    ["منظومه شمسی","solar-system"],
    ["کره زمین","earth"],
    ["موتور جت","jet-engine"],
    ["لپ تاپ","geometry"],
    ["پهپاد","geometry"],
  ])("loads %s without an internet asset",async(query,kind)=>{
    const result=await executeTool("load_3d_model",{query});
    const object=useRooH.getState().objects.at(-1);
    expect(result).toMatchObject({loaded:true,source:"built-in",offline:true});
    expect(object).toMatchObject({kind});
    expect(object?.assetUrl).toBeUndefined();
  });
});
