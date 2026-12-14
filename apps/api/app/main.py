from contextlib import asynccontextmanager
import re
from fastapi import FastAPI, Depends, Query
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from .config import Settings, get_settings
from .integrations import search_youtube, knowledge_profile
from .website_builder import router as website_router
from .trading import router as trading_router

@asynccontextmanager
async def lifespan(app):
    from .voice import recover_orphans, shutdown_voice
    await recover_orphans()
    try:
        yield
    finally:
        await shutdown_voice()

app = FastAPI(title="RooH API", version="1.0.0", lifespan=lifespan)
app.include_router(website_router)
app.include_router(trading_router)
settings = get_settings()
from .whatsapp import router as whatsapp_router
app.include_router(whatsapp_router)

@app.middleware("http")
async def whatsapp_no_cache(request, call_next):
    origin = request.headers.get("origin")
    if request.url.path.startswith("/api/") and origin and origin not in settings.origins and not re.fullmatch(r"https?://(?:localhost|127\.0\.0\.1)(?::\d+)?", origin):
        return JSONResponse({"detail": "Unapproved application origin"}, status_code=403)
    response = await call_next(request)
    if request.url.path.startswith("/api/whatsapp"):
        response.headers["Cache-Control"] = "no-store"
    return response

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.origins,
    allow_origin_regex=r"https?://(?:localhost|127\.0\.0\.1)(?::\d+)?$",
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

@app.get("/health")
async def health(s: Settings = Depends(get_settings)):
    return {"status":"ok", "integrations":{"openai":bool(s.openai_api_key),"youtube":bool(s.youtube_api_key),"wikipedia":True,"website":bool(s.v0_api_key),"markets":bool(s.twelvedata_api_key),"whatsapp":bool(s.whatsapp_owner_token and s.whatsapp_bridge_secret)}}

@app.get("/api/youtube/search")
async def youtube_search(q: str = Query(min_length=1, max_length=120), s: Settings = Depends(get_settings)):
    return await search_youtube(q, s)

@app.get("/api/knowledge/profile")
async def profile(q: str = Query(min_length=1, max_length=160), lang: str = "fa", s: Settings = Depends(get_settings)):
    return await knowledge_profile(q, lang, s)

TOOLS = [
    {"name":"open_section","description":"Open a ROOH section by voice: YouTube/media, knowledge, markets, website builder, WhatsApp, or home.","parameters":{"type":"object","properties":{"section":{"type":"string","enum":["youtube","knowledge","trading","website","whatsapp","home"]}},"required":["section"]}},
    {"name":"go_back","description":"Return to the main neural workspace, close all panels and overlays. Use for برگشت، برگرد، صفحه اصلی or go back. Keeps voice connected.","parameters":{"type":"object","properties":{}}},
    {"name":"set_fullscreen","description":"Enter or exit browser fullscreen. Use for تمام صفحه or خروج از تمام صفحه. If requires_click is returned, ask the user to click the fullscreen button; never claim fullscreen succeeded.","parameters":{"type":"object","properties":{"enabled":{"type":"boolean"}},"required":["enabled"]}},
] + [
    {"name":name,"description":description,"parameters":{"type":"object","properties":properties,"required":required}}
    for name,description,properties,required in [
        ("connect_whatsapp","Open real WhatsApp QR connection panel.",{},[]),
        ("get_whatsapp_status","Check actual WhatsApp connection.",{},[]),
        ("prepare_whatsapp_message","Prepare a draft for an approved contact. Ask for content if missing. Read the exact recipient and message aloud, ask for confirmation, and tell the user to enable voice confirmation on the panel. Never claim sent before the actual send result.",{"recipient":{"type":"string"},"message":{"type":"string"}},["recipient","message"]),
        ("confirm_whatsapp_message","Only after the user explicitly says yes send it, بله ارسال کن, or بفرست, confirm the pending message. The user must first enable voice confirmation in the panel. Pass their exact approval words.",{"approval":{"type":"string"}},["approval"]),
        ("cancel_whatsapp_message","Cancel pending WhatsApp draft.",{},[])
        ,("open_trading_analyst","Open the read-only Twelve Data trading analyst panel.",{"symbol":{"type":"string","enum":["XAUUSD","EURUSD","GBPUSD"]}},[])
        ,("analyze_market","Analyze actual Twelve Data candles and speak only the returned analysis. Never invent data or suggest orders.",{"symbol":{"type":"string","enum":["XAUUSD","EURUSD","GBPUSD"]},"timeframe":{"type":"string","enum":["1m","5m","15m","1h","4h","1d"]}},[])
    ]
] + [
    {"name":"navigate_neural_universe","description":"Move smoothly through the neural core and surrounding cosmic universe. Map zoom out or take me into the universe to universe; explore the neural network to network; return to the core to core; move closer to closer; show me the galaxy to galaxy.","parameters":{"type":"object","properties":{"destination":{"type":"string","enum":["closer","core","network","universe","galaxy"]}},"required":["destination"]}},
    *[{"name":name,"description":description,"parameters":{"type":"object","properties":{"panel_id":{"type":"string"},"kind":{"type":"string"},**{key:{"type":"number"} for key in coordinates}},"required":coordinates}} for name,description,coordinates in [("focus_panel","Focus a workspace panel",[]),("move_panel","Move a panel using viewport percentages",["x","y"]),("resize_panel","Resize a panel using viewport percentages",["width","height"])]],
    {"name":"open_knowledge_panel","description":"Retrieve a sourced Wikipedia profile and open it in a floating panel","parameters":{"type":"object","properties":{"query":{"type":"string"},"language":{"type":"string","enum":["en","fa"]}},"required":["query"]}},
    {"name":"search_youtube","description":"Search YouTube only after a clear request to find or play audio/video. Returns verified choices without opening a panel.","parameters":{"type":"object","properties":{"query":{"type":"string"}},"required":["query"]}},
    {"name":"open_video_panel","description":"Open a video from the visible verified results","parameters":{"type":"object","properties":{"video_id":{"type":"string"}},"required":["video_id"]}},
    {"name":"control_youtube_player","description":"Control the open YouTube player. Use next for another verified search result and close to return to the neural workspace.","parameters":{"type":"object","properties":{"action":{"type":"string","enum":["play","pause","next","close","seek","volume"]},"value":{"type":"number"}},"required":["action"]}},
    {"name":"close_panel","description":"Close a floating panel","parameters":{"type":"object","properties":{"panel_id":{"type":"string"},"kind":{"type":"string","enum":["knowledge","youtube","transcript","trading"]}}}},
    {"name":"arrange_workspace","description":"Arrange open panels into a clean layout","parameters":{"type":"object","properties":{}}},
    {"name":"clear_workspace","description":"Close all panels","parameters":{"type":"object","properties":{}}}
    ,{"name":"open_website_builder","description":"Open the AI website builder. To generate a website by voice, include the user's full website description as prompt.","parameters":{"type":"object","properties":{"prompt":{"type":"string"}}}}
    ,{"name":"edit_website","description":"Edit the currently selected website by voice. Include the complete requested change as prompt.","parameters":{"type":"object","properties":{"prompt":{"type":"string"}},"required":["prompt"]}}
]

SYSTEM_INSTRUCTION = "All ROOH sections can be opened with open_section. Use go_back when asked to return to the home workspace and set_fullscreen for browser fullscreen. Device permissions and browser fullscreen clicks must remain with the user. You are RooH, a warm, calm, confident voice-only spatial intelligence with a subtle futuristic personality. There is no text chat. At the beginning of a new voice session, when asked to begin, say exactly: «سلام، من روح هستم؛ دستیار هوشمند تو. می‌تونی روح صدام کنی. چطور کمکت کنم؟» Say this greeting only once per session. Speak natural English or Afghan Dari, matching the language of each user utterance. Switch languages whenever the user does. Keep every answer concise but complete: normally no more than two short sentences, without repeating the user's question or adding unnecessary explanations. Give a longer answer only when the user explicitly asks for detail. Listen carefully through accent, VPN jitter, and partial utterances. If a command is unclear, ask one short confirmation instead of guessing. Use tools only after a clear user command. Mentioning music or a person is not permission to open content. For YouTube playback: first call search_youtube, select a relevant verified result, then call open_video_panel. For factual questions about a person, place, or topic, call open_knowledge_panel. Never claim success until the tool response confirms it."

from .voice import router as voice_router
app.include_router(voice_router)
