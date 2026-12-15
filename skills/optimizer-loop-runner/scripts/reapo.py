"""ReAPO single-round port for ConvoAI. Adapted from UiPath agents-gym-core
82b3e722, prompt_optimization/react_optimizer/optimizer.py.
Copyright (c) 2025 UiPath. MIT, see LICENSE-ReAPO.
Injected model and direct tools replace benchmark services. No MCP or resume.
"""

from datetime import UTC, datetime
import json
from pathlib import Path
from typing import Any
from uuid import uuid4
from langchain_core.messages import BaseMessage, HumanMessage, ToolMessage
from langgraph.prebuilt import create_react_agent

MAX_CONTEXT_CHARS = 600_000
MAX_TOOL_MESSAGE_CHARS = 100_000


def _utc_now() -> str:
    """Return a stable UTC timestamp for optimizer metadata."""
    return datetime.now(UTC).isoformat()


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    """Atomically write JSON metadata."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_name(f".{path.name}.{uuid4().hex}.tmp")
    temporary_path.write_text(json.dumps(payload, indent=2) + "\n")
    temporary_path.replace(path)


def _msg_chars(msg: BaseMessage) -> int:
    """Estimate the character count of a message."""
    content = msg.content if hasattr(msg, "content") else ""
    if isinstance(content, str):
        return len(content)
    if isinstance(content, list):
        return sum(len(str(block)) for block in content)
    return len(str(content))


def _normalize_tool_content(messages: list[BaseMessage]) -> list[BaseMessage]:
    """Flatten MCP text-content blocks into plain strings for model invocation."""
    for msg in messages:
        if isinstance(msg, ToolMessage) and isinstance(msg.content, list):
            texts = [
                block.get("text", "") if isinstance(block, dict) else str(block)
                for block in msg.content
            ]
            msg.content = "\n".join(texts)
    return messages


def _truncate_tool_content(messages: list[BaseMessage]) -> list[BaseMessage]:
    """Apply the per-tool-result character budget before model invocation."""
    bounded: list[BaseMessage] = []
    for msg in messages:
        content = msg.content if isinstance(msg, ToolMessage) else None
        if isinstance(content, str) and len(content) > MAX_TOOL_MESSAGE_CHARS:
            half = MAX_TOOL_MESSAGE_CHARS // 2
            marker = "\n\n[... oversized tool result truncated ...]\n\n"
            content = content[:half] + marker + content[-half:]
            bounded.append(msg.model_copy(update={"content": content}))
        else:
            bounded.append(msg)
    return bounded


def _build_pre_model_hook(max_chars: int = MAX_CONTEXT_CHARS):
    """Build a pre_model_hook that trims old messages to stay within context budget.

    Strategy:
    - Always keep the first message, the protocol (langgraph adds the system prompt itself)
    - Keep as many recent messages as fit within the budget
    - When trimming, summarize what was lost (the first experiment or score line of each run result)
    - Uses `llm_input_messages` so the full history stays in state for tool reference
    """

    def pre_model_hook(state: dict[str, Any]) -> dict[str, Any]:
        messages: list[BaseMessage] = state.get("messages", [])
        if not messages:
            return {"llm_input_messages": messages}

        messages = _truncate_tool_content(_normalize_tool_content(messages))

        total = sum(_msg_chars(m) for m in messages)
        if total <= max_chars:
            return {"llm_input_messages": messages}

        # Always preserve the protocol (the system prompt is not in the state)
        n_preserved = min(1, len(messages))
        preserved = messages[:n_preserved]
        preserved_chars = sum(_msg_chars(m) for m in preserved)
        remaining = messages[n_preserved:]

        # Keep messages from the end until we exhaust the budget
        budget = max_chars - preserved_chars - 2000  # reserve space for summary
        kept: list[BaseMessage] = []
        for msg in reversed(remaining):
            size = _msg_chars(msg)
            if budget - size < 0 and kept:
                break
            kept.insert(0, msg)
            budget -= size
        while kept and isinstance(kept[0], ToolMessage):  # its tool call was trimmed
            kept.pop(0)

        n_trimmed = len(remaining) - len(kept)
        if n_trimmed > 0:
            # Build a summary of trimmed content so the optimizer doesn't lose key info
            trimmed_msgs = remaining[: len(remaining) - len(kept)]
            summary_parts = [
                f"[Context management: {n_trimmed} earlier messages were trimmed to fit context window.",
                "Key information from trimmed messages:",
            ]

            # Extract scores and round info from trimmed tool messages
            for msg in trimmed_msgs:
                content = msg.content if hasattr(msg, "content") else ""
                if not isinstance(content, str):
                    continue
                # Capture score summaries
                if "AGGREGATED SCORES" in content or "Run completed" in content:
                    # Keep the first experiment-name or score line
                    for line in content.split("\n"):
                        if "Experiment:" in line or "runs_mean" in line or "%" in line:
                            summary_parts.append(f"  {line.strip()}")
                            break

            summary_parts.append("Use the original evidence in the first message.]")
            trim_notice = HumanMessage(content="\n".join(summary_parts))
            return {"llm_input_messages": preserved + [trim_notice] + kept}

        return {"llm_input_messages": preserved + kept}

    return pre_model_hook


async def run_react_optimizer(
    llm, tools, system_prompt, user_prompt, output_path, optimizer_model
):
    """One accepted edit or explicit abstention. Never mark an interrupted run complete."""
    output_path.mkdir(mode=0o700)
    metadata = dict(
        session_id=uuid4().hex,
        optimizer_model=optimizer_model,
        started_at=_utc_now(),
        status="running",
        steps=0,
        upstream="UiPath/agents-gym-core@82b3e722",
    )
    path = output_path / "run_metadata.json"
    _write_json(path, metadata)
    try:
        agent = create_react_agent(
            model=llm,
            tools=tools,
            prompt=system_prompt,
            pre_model_hook=_build_pre_model_hook(),
        )
        stream_input = {"messages": [HumanMessage(content=user_prompt)]}
        async for event in agent.astream(
            stream_input, config={"recursion_limit": 20}, stream_mode="updates"
        ):
            for node_name, update in event.items():
                if node_name == "agent":
                    metadata["steps"] += 1
                if node_name == "tools":
                    for msg in update.get("messages", []):
                        if msg.status == "error":
                            raise ValueError("ReAPO rejected tool arguments")
                        metadata["decision"] = msg.name
        if not metadata.get("decision"):
            raise RuntimeError("Missing ReAPO decision")
        metadata["status"] = "completed"
    except BaseException:
        metadata["status"] = "failed"
        raise
    finally:
        metadata["ended_at"] = _utc_now()
        _write_json(path, metadata)
