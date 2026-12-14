export type VoiceState="idle"|"connecting"|"listening"|"processing"|"speaking"|"interrupted"|"reconnecting"|"disconnected"|"error";
export type CameraState="disabled"|"requesting"|"active"|"hand-detected"|"gesture-active"|"tracking-lost"|"error";
export type PanelKind="knowledge"|"youtube"|"transcript"|"trading";
export type Transcript={id:string;role:"user"|"assistant";text:string};
export type YouTubeItem={id:string;title:string;channel:string;thumbnail:string};
export type Profile={title:string;description?:string;extract:string;page_url:string;image?:{url:string;width?:number;height?:number};language:string};
export type SpatialPanel={id:string;kind:PanelKind;title:string;x:number;y:number;width:number;height:number;z:number;minimized?:boolean};
export type GestureFrame={pointer:{x:number;y:number};hands:number;pinching:boolean;openPalm:boolean;pose?:"open-palm"|"fist"|"point"|"neutral";holdProgress?:number;rotation?:number;spread?:number;target?:"panel"|"control"|"scene"|"region"};
