from __future__ import annotations

import os

import opik
from opik import Prompt
from dotenv import load_dotenv
from typing import Annotated


load_dotenv()


class AgentConfiguration(opik.AgentConfig):
    # LLM
    claude_model: Annotated[str, "Claude model identifier to use for inference"]
    claude_temperature: Annotated[float, "Sampling temperature for LLM responses"]
    claude_max_tokens: Annotated[int, "Maximum number of tokens in LLM responses"]

    # Agent behavior
    max_agent_turns: Annotated[int, "Maximum number of agent loop iterations before stopping"]
    search_radius_km: Annotated[int, "Search radius in kilometers for Overpass API queries"]
    prefer_local_language: Annotated[bool, "Prefer local language search for non-English cities"]
    include_events: Annotated[bool, "Include event venues and activities in search results"]
    verbose_logging: Annotated[bool, "Enable detailed logging of agent decisions and tool calls"]

    base_prompt: Annotated[Prompt, "Base prompt for the agent"]
    local_language_prompt: Annotated[Prompt, "Additional prompt section for local language search"]
    events_prompt: Annotated[Prompt, "Additional prompt section for including events"]


def validate_required():
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise RuntimeError(
            "Missing ANTHROPIC_API_KEY environment variable. "
            "Copy .env.example to .env and fill in your API key."
        )


def _load_or_create_prompt(client: opik.Opik, name: str, default_template: str) -> Prompt:
    try:
        prompt = client.get_prompt(name=name)
        if prompt is not None:
            return prompt
    except Exception as e:
        print(f"Warning: Could not load prompt '{name}' from Opik: {e}")

    print(f"Creating prompt '{name}' in Opik...")
    return client.create_prompt(name=name, prompt=default_template)


def _build_default_cfg(client: opik.Opik) -> AgentConfiguration:
    return AgentConfiguration(
        claude_model=os.environ.get("CLAUDE_MODEL", "claude-sonnet-4-20250514"),
        claude_temperature=float(os.environ.get("CLAUDE_TEMPERATURE", "0.7")),
        claude_max_tokens=int(os.environ.get("CLAUDE_MAX_TOKENS", "4096")),
        max_agent_turns=int(os.environ.get("MAX_AGENT_TURNS", "15")),
        search_radius_km=int(os.environ.get("SEARCH_RADIUS_KM", "5")),
        prefer_local_language=os.environ.get("PREFER_LOCAL_LANGUAGE", "true").lower() == "true",
        include_events=os.environ.get("INCLUDE_EVENTS", "true").lower() == "true",
        verbose_logging=os.environ.get("VERBOSE_LOGGING", "false").lower() == "true",
        base_prompt=_load_or_create_prompt(
            client,
            "[Where To Go] Base prompt",
            "You are a helpful assistant that recommends fun activities and places to visit in a city. "
            "You will be given information about the user's preferences and the city they are visiting, "
            "and you should provide personalized recommendations for things to do and see.",
        ),
        local_language_prompt=_load_or_create_prompt(
            client,
            "[Where To Go] Local Language",
            "When the user is visiting a non-English speaking city, prioritize search results in the local language. "
            "This often surfaces hidden gems and more authentic experiences that may not be as prominently featured "
            "in English-language search results.",
        ),
        events_prompt=_load_or_create_prompt(
            client,
            "[Where To Go] Events & Activities",
            "In addition to recommending popular tourist attractions, also include events and activities happening "
            "in the city during the user's visit. This can include concerts, festivals, exhibitions, and other local "
            "happenings that would provide a unique and enjoyable experience for the user.",
        ),
    )


def create_agent_config(client: opik.Opik, default_cfg: AgentConfiguration) -> str:
    return client.create_agent_config_version(default_cfg)


def load_config(client: opik.Opik, default_cfg: AgentConfiguration) -> AgentConfiguration:
    return client.get_agent_config(fallback=default_cfg)


cfg: AgentConfiguration | None = None


def init_config() -> AgentConfiguration:
    """Initialize config after Opik has been configured."""
    global cfg
    client = opik.Opik()
    default_cfg = _build_default_cfg(client)
    create_agent_config(client, default_cfg)
    cfg = default_cfg
    return cfg


def load_config_tracked() -> AgentConfiguration:
    """Load config from Opik. Must be called inside a @opik.track-decorated function."""
    global cfg
    client = opik.Opik()
    default_cfg = cfg or _build_default_cfg(client)
    cfg = load_config(client, default_cfg)  
    return cfg