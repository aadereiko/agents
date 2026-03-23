from __future__ import annotations

import os
from pathlib import Path

import anthropic
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

import opik

from config import validate_required, init_config
from agent import run_agent
from models import (
    ChatRequest,
    ChatResponse,
    RecommendRequest,
    RecommendResponse,
)
from prompts import build_system_prompt, build_user_message
from tools import get_tool_executors, get_tools

STATIC_DIR = Path(__file__).parent / "static"
OPIK_PROJECT = os.environ.get("OPIK_PROJECT_NAME", "where-to-go-agent")

app = FastAPI(title="Where to Go for Fun", version="1.0.0")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/")
async def index():
    return FileResponse(STATIC_DIR / "index.html")


def _get_client() -> anthropic.AsyncAnthropic:
    return anthropic.AsyncAnthropic(api_key=os.environ.get("ANTHROPIC_API_KEY", ""))


@app.on_event("startup")
def startup():
    validate_required()
    
    opik_url = os.environ.get("OPIK_URL_OVERRIDE", "")
    is_local = "localhost" in opik_url or "127.0.0.1" in opik_url

    if not is_local:
        opik_kwargs = {}
        if opik_url:
            opik_kwargs["url"] = opik_url
        opik_workspace = os.environ.get("OPIK_WORKSPACE", "")
        if opik_workspace:
            opik_kwargs["workspace"] = opik_workspace
        opik_api_key = os.environ.get("OPIK_API_KEY", "")
        if opik_api_key:
            opik_kwargs["api_key"] = opik_api_key
        opik.configure(**opik_kwargs)

    init_config()


@app.on_event("shutdown")
def shutdown():
    opik.flush_tracker()


@app.post("/recommend", response_model=RecommendResponse)
@opik.track(name="recommend_endpoint", project_name=OPIK_PROJECT, entrypoint=True)
async def recommend(request: RecommendRequest):
    user_message = build_user_message(request)

    opik.opik_context.update_current_span(
        metadata={"city": request.city, "endpoint": "/recommend"},
        tags=["recommend", request.city],
    )

    try:
        summary, tool_results = await run_agent(
            user_message=user_message,
            system_prompt=build_system_prompt(),
            tools=get_tools(),
            tool_executors=get_tool_executors(),
            client=_get_client(),
        )
    except anthropic.APIError as e:
        raise HTTPException(status_code=502, detail=f"LLM API error: {e}")

    recommendations = _extract_recommendations(tool_results)

    return RecommendResponse(
        city=request.city,
        recommendations=recommendations,
        summary=summary,
    )


@app.post("/chat", response_model=ChatResponse)
@opik.track(name="chat_endpoint", project_name=OPIK_PROJECT)
async def chat(request: ChatRequest):
    system = build_system_prompt()
    if request.preferences:
        system += f"\n\nUser preferences: {request.preferences.model_dump_json()}"

    # Use the last user message to drive the agent
    last_message = ""
    if request.messages:
        last_msg = request.messages[-1]
        last_message = last_msg.get("content", "") if isinstance(last_msg, dict) else str(last_msg)

    if not last_message:
        raise HTTPException(status_code=400, detail="No message provided")

    try:
        reply, tool_results = await run_agent(
            user_message=last_message,
            system_prompt=system,
            tools=get_tools(),
            tool_executors=get_tool_executors(),
            client=_get_client(),
        )
    except anthropic.APIError as e:
        raise HTTPException(status_code=502, detail=f"LLM API error: {e}")

    recommendations = _extract_recommendations(tool_results) or None

    return ChatResponse(reply=reply, recommendations=recommendations)


def _extract_recommendations(tool_results: list[dict]) -> list[dict]:
    """Build recommendation objects from tool results."""
    import json

    seen = set()
    recommendations = []

    for tr in tool_results:
        if tr.get("is_error"):
            continue
        try:
            places = json.loads(tr["result"])
        except (json.JSONDecodeError, TypeError):
            continue

        if isinstance(places, dict):
            continue

        for place in places:
            name = place.get("name", "")
            if not name or name in seen:
                continue
            seen.add(name)
            place_type = place.get("type", "")
            recommendations.append({
                "name": name,
                "address": place.get("full_address", ""),
                "category": _infer_category(place_type),
                "rating": None,
                "price_level": None,
                "why_recommended": "",
                "details_url": place.get("website") or None,
            })

    return recommendations


_CATEGORY_MAP = {
    "restaurant": "restaurant",
    "bar": "bar",
    "pub": "bar",
    "cafe": "cafe",
    "park": "park",
    "nightclub": "bar",
    "museum": "activity",
    "theatre": "activity",
    "cinema": "activity",
    "gallery": "activity",
    "stadium": "activity",
    "amusement_park": "activity",
}


def _infer_category(place_type: str) -> str:
    return _CATEGORY_MAP.get(place_type, "activity")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8090, reload=True)
