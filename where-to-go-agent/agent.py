from __future__ import annotations

import json
import os
from collections.abc import Callable

import anthropic
import opik
from opik.integrations.anthropic import track_anthropic

import config
from config import load_config_tracked


@opik.track(name="agent_loop")
async def run_agent(
    user_message: str,
    system_prompt: str,
    tools: list[dict],
    tool_executors: dict[str, Callable],
    client: anthropic.AsyncAnthropic,
) -> tuple[str, list[dict]]:
    """Run the agent loop. Returns (final_text, tool_results_log)."""
    load_config_tracked()

    traced_client = track_anthropic(client, project_name=os.environ.get("OPIK_PROJECT_NAME", "where-to-go-agent"))

    messages: list[dict] = [{"role": "user", "content": user_message}]
    all_tool_results: list[dict] = []

    opik.opik_context.update_current_span(
        metadata={
            "model": config.cfg.claude_model,
            "temperature": config.cfg.claude_temperature,
            "max_tokens": config.cfg.claude_max_tokens,
            "max_turns": config.cfg.max_agent_turns,
            "tool_count": len(tools),
        },
        tags=["agent"],
    )

    verbose = config.cfg.verbose_logging

    for turn in range(config.cfg.max_agent_turns):
        if verbose:
            print(f"[agent] Turn {turn + 1}/{config.cfg.max_agent_turns}")

        response = await traced_client.messages.create(
            model=config.cfg.claude_model,
            max_tokens=config.cfg.claude_max_tokens,
            temperature=config.cfg.claude_temperature,
            system=system_prompt,
            tools=tools,
            messages=messages,
        )

        # Extract text from response
        text_parts = [b.text for b in response.content if b.type == "text"]

        if response.stop_reason == "end_turn":
            if verbose:
                print(f"[agent] Finished after {turn + 1} turns (end_turn)")
            opik.opik_context.update_current_span(
                metadata={"turns_used": turn + 1, "stop_reason": "end_turn"},
            )
            return "\n".join(text_parts), all_tool_results

        # Process tool calls
        tool_use_blocks = [b for b in response.content if b.type == "tool_use"]
        if not tool_use_blocks:
            return "\n".join(text_parts), all_tool_results

        # Append assistant message (must include all content blocks)
        messages.append({"role": "assistant", "content": response.content})

        # Execute each tool sequentially and collect results
        tool_result_blocks = []
        for block in tool_use_blocks:
            if verbose:
                print(f"[agent] Calling tool: {block.name} with {block.input}")

            result, is_error = await _execute_tool(
                block.name, block.input, tool_executors
            )

            if verbose:
                status = "ERROR" if is_error else "OK"
                print(f"[agent] Tool {block.name} -> {status}")

            tool_result_blocks.append({
                "type": "tool_result",
                "tool_use_id": block.id,
                "content": result if isinstance(result, str) else json.dumps(result),
                "is_error": is_error,
            })
            all_tool_results.append({
                "tool": block.name,
                "input": block.input,
                "result": result if isinstance(result, str) else json.dumps(result),
                "is_error": is_error,
            })

        messages.append({"role": "user", "content": tool_result_blocks})

    # Exceeded max turns
    opik.opik_context.update_current_span(
        metadata={"turns_used": config.cfg.max_agent_turns, "stop_reason": "max_turns_exceeded"},
    )
    return "I've done extensive research. Here's what I found so far.", all_tool_results


@opik.track(name="tool_execution")
async def _execute_tool(
    tool_name: str,
    tool_input: dict,
    tool_executors: dict[str, Callable],
) -> tuple[str, bool]:
    """Execute a single tool call, traced as a child span."""
        
    opik.opik_context.update_current_span(
        metadata={"tool_name": tool_name, "tool_input": tool_input},
        tags=["tool", tool_name],
    )

    executor = tool_executors.get(tool_name)
    if not executor:
        result = f"Unknown tool: {tool_name}"
        opik.opik_context.update_current_span(
            metadata={"is_error": True, "error": result},
        )
        return result, True

    try:
        result = await executor(**tool_input)
        is_error = False
    except Exception as e:
        result = f"Error executing {tool_name}: {e}"
        is_error = True

    opik.opik_context.update_current_span(
        metadata={"is_error": is_error},
    )
    return result, is_error
