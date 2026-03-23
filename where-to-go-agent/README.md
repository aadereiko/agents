# Where To Go Agent

An AI-powered travel recommendation agent that suggests fun places and activities in any city. Built with Claude (Anthropic), FastAPI, and OpenStreetMap data, with full observability via [Opik](https://www.comet.com/docs/opik/).

## Prerequisites

- Python 3.11+
- An [Anthropic API key](https://console.anthropic.com/)
- (Optional) A running [Opik](https://github.com/comet-ml/opik) instance for tracing

## Setup

1. **Clone and navigate to the agent directory:**

   ```bash
   cd sandbox/agents/where-to-go-agent
   ```

2. **Create a virtual environment and install dependencies:**

   ```bash
   python -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

3. **Configure environment variables:**

   ```bash
   cp .env.example .env
   ```

   Edit `.env` and fill in the required values:

   | Variable | Required | Description |
   |---|---|---|
   | `ANTHROPIC_API_KEY` | Yes | Your Anthropic API key |
   | `CLAUDE_MODEL` | No | Model to use (default: `claude-sonnet-4-20250514`) |
   | `CLAUDE_TEMPERATURE` | No | Sampling temperature (default: `0.7`) |
   | `CLAUDE_MAX_TOKENS` | No | Max response tokens (default: `4096`) |
   | `MAX_AGENT_TURNS` | No | Max agent loop iterations (default: `10`) |
   | `SEARCH_RADIUS_KM` | No | Search radius in km (default: `5`) |
   | `PREFER_LOCAL_LANGUAGE` | No | Use local language for search (default: `true`) |
   | `INCLUDE_EVENTS` | No | Include event venues (default: `true`) |
   | `VERBOSE_LOGGING` | No | Detailed agent logging (default: `false`) |
   | `OPIK_PROJECT_NAME` | No | Opik project name (default: `where-to-go-agent`) |
   | `OPIK_URL_OVERRIDE` | No | Opik server URL (e.g. `http://localhost:8080` for local) |
   | `OPIK_WORKSPACE` | No | Opik workspace name |
   | `OPIK_API_KEY` | No | Opik API key (not needed for local instances) |

## Running

```bash
python main.py
```

The server starts on **http://localhost:8090** with hot reload enabled.

## Usage

### Web UI

Open http://localhost:8090 in your browser for the interactive chat interface.

### API Endpoints

**POST /recommend** - Get place recommendations for a city:

```bash
curl -X POST http://localhost:8090/recommend \
  -H "Content-Type: application/json" \
  -d '{"city": "Warsaw", "preferences": {"budget": "medium", "interests": ["food", "nightlife"]}}'
```

**POST /chat** - Conversational interface:

```bash
curl -X POST http://localhost:8090/chat \
  -H "Content-Type: application/json" \
  -d '{"messages": [{"role": "user", "content": "What are the best bars in Berlin?"}]}'
```

## Opik Integration

The agent is fully instrumented with Opik for observability:

- **Prompts** are managed in Opik and created automatically on first run (`[Where To Go] Base prompt`, `[Where To Go] Local Language`, `[Where To Go] Events & Activities`). Edit them in the Opik UI to update agent behavior without code changes.
- **Agent configuration** is versioned via Opik's `AgentConfig`, allowing you to tune parameters like model, temperature, and search radius from the Opik dashboard.
- **Traces** capture the full agent loop: LLM calls, tool executions, and final responses.

### Local Opik

To use a local Opik instance, set in your `.env`:

```
OPIK_URL_OVERRIDE=http://localhost:8080
```

No `OPIK_API_KEY` is needed for local installations.
