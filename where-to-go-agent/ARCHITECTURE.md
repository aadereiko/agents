# Where to Go for Fun — Agent Architecture

## Overview

A REST API agent that recommends restaurants, bars, parks, events, and activities for any city. It uses Claude (Anthropic) as the reasoning engine with tool calling to fetch real venue data from OpenStreetMap — no paid APIs required besides the LLM. All configuration and prompts are managed through [Opik](https://github.com/comet-ml/opik).

## How It Works

```
User Request (POST /recommend)
        │
        ▼
┌─────────────┐
│   FastAPI    │  main.py — receives request, returns structured response
│   Endpoint   │
└──────┬──────┘
       │ builds user message from city + preferences
       ▼
┌─────────────┐
│  Agent Loop  │  agent.py — the core engine
│              │
│  ┌────────┐  │  1. Sends user message + system prompt + tools to Claude
│  │ Claude  │  │  2. Claude decides which tools to call (or responds directly)
│  │  API    │  │  3. Tools execute, results fed back to Claude
│  └────┬───┘  │  4. Repeat until Claude gives a final answer
│       │      │
│  ┌────▼───┐  │
│  │ Tools   │  │  tools.py — search_places, search_by_type, search_events
│  └────┬───┘  │
│       │      │
│  ┌────▼───┐  │
│  │  OSM   │  │  osm_places.py — Nominatim + Overpass API (free, no key)
│  └────────┘  │
└──────┬──────┘
       │ final text + tool results
       ▼
┌─────────────┐
│  Response    │  Structured JSON with summary + place recommendations
└─────────────┘
```

## Agent Loop (agent.py)

The core pattern, inspired by [pi-mono](https://github.com/badlogic/pi-mono)'s agent-loop:

```
while turns < max_turns:
    response = claude.messages.create(messages, tools)

    if response.stop_reason == "end_turn":
        return final_text     ← Claude is done

    if response.stop_reason == "tool_use":
        for each tool_call in response:
            result = execute_tool(tool_call)    ← sequential execution
            append result to messages
        continue loop         ← send results back to Claude
```

Key properties:
- **Sequential tool execution** — tools run one at a time, in order
- **Error recovery** — exceptions are caught and sent back to Claude as `is_error: true`, letting it retry or adjust
- **Safety cap** — `MAX_AGENT_TURNS` (default 10) prevents infinite loops

## File Responsibilities

```
where-to-go-agent/
│
├── main.py              # FastAPI app, endpoints, Opik setup, response extraction
│                        # POST /recommend — one-shot recommendations
│                        # POST /chat — conversational follow-ups
│                        # startup() — configures Opik, initializes config
│
├── agent.py             # Agent loop — Claude ↔ tool execution cycle
│                        # run_agent() is the single entry point
│
├── tools.py             # Tool definitions (Anthropic format) + executors
│                        # get_tools() → schema list for Claude
│                        # get_tool_executors() → name → async function map
│
├── osm_places.py        # OpenStreetMap API client
│                        # search_places() — Nominatim text search
│                        # search_by_type() — Overpass structured query
│                        # geocode_city() — city name → coordinates
│
├── models.py            # All Pydantic models
│                        # Request/Response: RecommendRequest, ChatRequest, etc.
│                        # Tool params: SearchPlacesParams, SearchByTypeParams, etc.
│
├── prompts.py           # System prompt assembly from Opik-managed prompts
│                        # build_system_prompt() — composes base + language + events
│                        # build_user_message() — formats user request
│
├── config.py            # AgentConfiguration (extends opik.AgentConfig)
│                        # init_config() — lazy init after Opik is configured
│                        # Manages prompts and agent params via Opik
│
├── static/index.html    # Web UI for interactive chat
│
├── .env                 # Environment variables (from .env.example)
│
└── requirements.txt     # anthropic, fastapi, uvicorn, pydantic, httpx, python-dotenv, opik
```

## Configuration & Startup Flow

Configuration is split between environment variables (secrets, infrastructure) and Opik-managed settings (agent behavior, prompts):

```
1. load_dotenv()                          ← .env loaded at import time
2. startup()
   ├── validate_required()                ← checks ANTHROPIC_API_KEY
   ├── opik.configure(url, workspace)     ← connects to Opik (cloud or local)
   └── init_config()                      ← lazy, runs AFTER Opik is ready
       ├── opik.Opik()                    ← creates client
       ├── _build_default_cfg()           ← reads env vars + loads/creates prompts
       ├── create_agent_config()          ← versions config in Opik
       └── load_config()                  ← fetches config (with Opik overrides)
```

**Why lazy init?** The Opik client needs a configured connection to load/create prompts. Environment variables are available at import time, but Opik API calls must wait until `opik.configure()` has run.

### Environment Variables (from os)

| Variable | Required | Default | Notes |
|----------|----------|---------|-------|
| `ANTHROPIC_API_KEY` | Yes | — | Anthropic API key |
| `CLAUDE_MODEL` | No | `claude-sonnet-4-20250514` | |
| `CLAUDE_TEMPERATURE` | No | `0.7` | |
| `CLAUDE_MAX_TOKENS` | No | `4096` | |
| `MAX_AGENT_TURNS` | No | `15` | Safety cap for agent loop |
| `SEARCH_RADIUS_KM` | No | `5` | Overpass API search radius |
| `PREFER_LOCAL_LANGUAGE` | No | `true` | Enables local language search tool |
| `INCLUDE_EVENTS` | No | `true` | Enables event search tool |
| `VERBOSE_LOGGING` | No | `false` | Detailed agent logging |
| `OPIK_PROJECT_NAME` | No | `where-to-go-agent` | Opik project for tracing |
| `OPIK_URL_OVERRIDE` | No | — | Opik server URL (`http://localhost:8080` for local) |
| `OPIK_WORKSPACE` | No | — | Opik workspace name |
| `OPIK_API_KEY` | No | — | Opik API key (not needed for local) |

### Opik-Managed Settings

These are stored in Opik and can be changed from the dashboard without redeploying:

- **Agent config** (`AgentConfiguration` via `opik.AgentConfig`) — model, temperature, max tokens, search radius, feature flags. Versioned in Opik; the agent loads the latest on startup.
- **Prompts** — three prompts managed in Opik, created automatically on first run:
  - `[Where To Go] Base prompt` — agent personality and instructions
  - `[Where To Go] Local Language` — local language search guidance
  - `[Where To Go] Events & Activities` — event search guidance

## Tools

| Tool | What it does | Data source | Gated by |
|------|-------------|-------------|----------|
| `search_places` | Free-text search ("rooftop bars in Warsaw") | Nominatim API | Always available |
| `search_by_type` | Category search (all restaurants within 5km) | Overpass API | Always available |
| `search_places_local` | Search in city's local language | Nominatim API | `PREFER_LOCAL_LANGUAGE=true` |
| `search_events` | Event/activity venue search | Nominatim API | `INCLUDE_EVENTS=true` |

Claude decides which tools to call based on the user's request. A typical flow:
1. `search_by_type(city="Warsaw", place_type="restaurant")` — find restaurants
2. `search_by_type(city="Warsaw", place_type="bar")` — find bars
3. `search_events(query="live music", city="Warsaw")` — find nightlife

## Data Flow

```
RecommendRequest
  ├── city: "Warsaw"
  ├── preferences: { budget: "medium", interests: ["food", "nightlife"] }
  └── additional_context: "It's a birthday"
        │
        ▼  build_user_message()
"I'm looking for fun things to do in Warsaw. My budget is medium.
 I'm interested in: food, nightlife. It's a birthday"
        │
        ▼  agent loop (2-5 Claude API calls)
Claude searches → gets real places → synthesizes recommendations
        │
        ▼
RecommendResponse
  ├── city: "Warsaw"
  ├── summary: "Here's a perfect birthday evening in Warsaw..."
  └── recommendations: [ { name, address, category, why_recommended, ... } ]
```

## Observability (Opik)

Every request is fully traced with [Opik](https://github.com/comet-ml/opik):

```
recommend_endpoint          ← top-level trace (city, preferences)
  └── agent_loop            ← full agent run (model, turns used, stop reason)
        ├── messages.create ← LLM call #1 (auto-logged: tokens, tools, messages)
        ├── tool_execution  ← search_by_type(restaurant) (input, output, errors)
        ├── tool_execution  ← search_by_type(bar)
        ├── messages.create ← LLM call #2 (with tool results)
        ├── tool_execution  ← search_events(live music)
        └── messages.create ← LLM call #3 (final synthesis)
```

**What's logged automatically:**
- Every Claude API call: model, tokens, messages, tools, response content
- Every tool execution: tool name, input params, output, errors
- Agent decisions: how many turns, stop reason, which tools were chosen
- Request metadata: city, endpoint, tags

**How it works:**
- `track_anthropic(client)` wraps the Anthropic client — auto-logs all LLM calls
- `@opik.track` on `run_agent()` creates the agent span with nested tool spans
- `@opik.track` on `_execute_tool()` traces each tool call individually
- `@opik.track` on endpoints creates the top-level trace per request

View traces in the Opik dashboard under the project set by `OPIK_PROJECT_NAME`.
