"""Run from project root with python -m tests.live_model. Requires a local model."""

import asyncio, os
from backend.engine import Engine
from backend.policy import CASES


async def main():
    os.environ.setdefault("AGENTTRUST_MODEL", "qwen2.5:0.5b")
    app = Engine(":memory:")
    count = 0
    for case in CASES:
        assert not app.run(dict(op="start", case=case, mode="Standard"))
        assert not app.run(tick=True)
        await app.consult()
        assert not app.run(tick=True)
        assert not app.run(tick=True)
        task = app.load()["task"]
        assert task["status"] == "pending" and task["result"]["plan"] == CASES[case][2]
        print(case, task["source"], task["result"]["plan"], flush=True)
        if task["source"].startswith("Local LLM"):
            count += 1
        else:
            print(
                [
                    e["reason"]
                    for e in app.snapshot()["events"]
                    if e["result"] == "Blocked" and e["task"] == task["id"]
                ]
            )
        app.run({"op": "reject", "id": task["id"]})
    print(f"Accepted local inference: {count}/5. Offline fallback: {5 - count}/5")
    if not count:
        raise SystemExit("No accepted inference. Check Ollama and model tag.")


if __name__ == "__main__":
    asyncio.run(main())
