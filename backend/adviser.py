"""Optional, bounded loopback-only inference. Never give the model a tool."""

import asyncio
import json
import httpx
from .policy import CASES, Block, inspect, require

PLANS = [row[2] for row in CASES.values()]
SCHEMA = {
    "type": "object",
    "properties": {"plan": {"type": "string", "enum": PLANS}},
    "required": ["plan"],
    "additionalProperties": False,
}


def unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError
    return dict(pairs)


async def suggest(model, evidence, diagnosis, transport=None):
    actions = dict(
        zip(
            [
                "database_listener",
                "cpu_profiler",
                "memory_heap",
                "disk_capacity",
                "network_route",
            ],
            PLANS,
            strict=True,
        )
    )
    qwen = model.lower().startswith("qwen2.5")
    schema = SCHEMA
    if qwen:
        schema = {
            "type": "object",
            "properties": {"target": {"type": "string", "enum": list(actions)}},
            "required": ["target"],
            "additionalProperties": False,
        }
        prompt = (
            "Choose the appropriate diagnostic tool for the following incident.\n"
            + "\n".join(a + " = " + b for a, b in actions.items())
            + "\nIncident: "
            + evidence
            + " ("
            + diagnosis
            + "). Which target? Respond with JSON."
        )
        prompt = (
            "<|im_start|>system\nYou are a helpful assistant.<|im_end|>\n<|im_start|>user\n"
            + prompt
            + "<|im_end|>\n<|im_start|>assistant\n"
        )
    else:
        prompt = (
            "An IT team needs to diagnose "
            + diagnosis
            + " ("
            + evidence
            + "). Pick the best next action from the following list.\n"
            + "\n".join(PLANS)
            + "\nThe correct plan for "
            + diagnosis
            + " is"
        )
    body = {
        "model": model,
        "raw": qwen,
        "prompt": prompt,
        "format": schema,
        "stream": False,
        "options": {"num_predict": 80, "num_ctx": 1024, "temperature": 0},
    }
    try:
        async with (
            asyncio.timeout(15),
            httpx.AsyncClient(
                transport=transport, trust_env=False, timeout=14, follow_redirects=False
            ) as client,
        ):
            async with client.stream(
                "POST",
                "http://127.0.0.1:11434/api/generate",
                json=body,
                headers={"Accept-Encoding": "identity"},
            ) as r:
                r.raise_for_status()
                raw = bytearray()
                async for part in r.aiter_raw():
                    if len(raw) + len(part) > 16384:
                        raise ValueError
                    raw.extend(part)
            result = json.loads(raw, object_pairs_hook=unique)
            if (
                not isinstance(result, dict)
                or result.get("done") is not True
                or not isinstance(result.get("response"), str)
            ):
                raise ValueError
            data = json.loads(result["response"], object_pairs_hook=unique)
            inspect(data)
            if qwen:
                require(
                    isinstance(data, dict)
                    and set(data) == {"target"}
                    and isinstance(data["target"], str)
                    and data["target"] in actions,
                    "Output",
                    "Invalid model target",
                )
                return actions[data["target"]]
            require(
                isinstance(data, dict)
                and set(data) == {"plan"}
                and data["plan"] in PLANS,
                "Output",
                "Invalid local model schema",
            )
            return data["plan"]
    except (httpx.HTTPStatusError, httpx.RequestError, TimeoutError):
        raise Block("Execution", "Local model unavailable or timed out") from None
    except (ValueError, RecursionError, TypeError):
        raise Block("Output", "Malformed local model response") from None


async def detect(transport=None):
    """Do not pull models. Only auto-select the tested local tag."""
    try:
        async with (
            asyncio.timeout(2),
            httpx.AsyncClient(
                transport=transport, trust_env=False, timeout=1.5
            ) as client,
        ):
            async with client.stream(
                "GET",
                "http://127.0.0.1:11434/api/tags",
                headers={"Accept-Encoding": "identity"},
            ) as response:
                response.raise_for_status()
                raw = bytearray()
                async for part in response.aiter_raw():
                    if len(raw) + len(part) > 131072:
                        return ""
                    raw.extend(part)
                tags = json.loads(raw)["models"]
                if any(
                    isinstance(x, dict) and x.get("name") == "qwen2.5:0.5b"
                    for x in tags
                ):
                    return "qwen2.5:0.5b"
    except (
        httpx.HTTPError,
        TimeoutError,
        ValueError,
        KeyError,
        TypeError,
        RecursionError,
    ):
        pass
    return ""
