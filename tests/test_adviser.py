import asyncio
import json
import httpx
import pytest
from backend import adviser, engine
from backend.policy import CASES


def setup(monkeypatch, case="CPU", mode="Standard"):
    monkeypatch.setenv("AGENTTRUST_MODEL", "test-local:1b")
    e = engine.Engine(":memory:")
    assert e.run(dict(op="start", case=case, mode=mode)) is None
    assert e.run(tick=True) is None
    return e


@pytest.mark.parametrize("case", CASES)
@pytest.mark.parametrize(
    "kind", ["ok", "wrong", "timeout", "secret", "malformed", "large"]
)
def test_transport(monkeypatch, case, kind):
    e = setup(monkeypatch, case)
    calls = []

    def handler(request):
        calls.append(request)
        assert str(request.url) == "http://127.0.0.1:11434/api/generate"
        payload = json.loads(request.content)
        assert (
            CASES[case][0] in payload["prompt"]
            and payload["options"]["num_predict"] == 80
        )
        if kind == "timeout":
            raise httpx.ReadTimeout("error")
        plan = CASES[case][2]
        if kind == "wrong":
            plan = next(p for p in adviser.PLANS if p != plan)
        if kind == "secret":
            plan = "api_key=sensitive"
        body = json.dumps(
            dict(done=True, response=json.dumps(dict(plan=plan)))
        ).encode()
        if kind == "malformed":
            body = b"invalid"
        if kind == "large":
            body = b"x" * 17000
        return httpx.Response(200, stream=httpx.ByteStream(body))

    async def ask(*args):
        return await adviser.suggest(*args, transport=httpx.MockTransport(handler))

    monkeypatch.setattr(engine, "suggest", ask)
    asyncio.run(e.consult())
    asyncio.run(e.consult())
    assert len(calls) == 1
    for _ in range(2):
        assert not e.run(tick=True)
    t = e.load()["task"]
    assert t["source"] == (
        "Local LLM · test-local:1b" if kind == "ok" else "Offline fallback"
    )
    assert "sensitive" not in json.dumps(e.snapshot())
    assert t["result"]["plan"] == CASES[case][2]
    assert not e.run(dict(op="approve", id=t["id"]))
    assert e.load()["reports"][0]["source"] == t["source"]


@pytest.mark.parametrize("op", ["stop", "pause", "cancel"])
def test_late_result(monkeypatch, op):
    e = setup(monkeypatch)

    async def ask(*args):
        cmd = {"op": op}
        if op != "stop":
            cmd["id"] = e.load()["task"]["id"]
        assert not e.run(cmd)
        return CASES["CPU"][2]

    monkeypatch.setattr(engine, "suggest", ask)
    asyncio.run(e.consult())
    assert "proposal" not in e.load()["task"]
    assert len(e.load()["task"]["links"]) == 1


def test_retry_history(monkeypatch):
    e = setup(monkeypatch, mode="Bad work")

    async def ask(*args):
        return CASES["CPU"][2]

    monkeypatch.setattr(engine, "suggest", ask)
    for _ in range(3):
        asyncio.run(e.consult())
        assert not e.run(tick=True)
    t = e.load()["task"]
    assert t["links"] == [
        ["Atlas", "Decoy", "Diagnosis"],
        ["Atlas", "Patch", "Retry"],
        ["Patch", "Vera", "Plan"],
    ]
    assert t["status"] == "pending" and t["source"].startswith("Local LLM")
    assert not e.run(dict(op="approve", id=t["id"]))
    s = e.snapshot()
    assert [(x["before"], x["after"]) for x in s["history"]] == [(50, 25)] + [
        (50, 60)
    ] * 3
    assert s["incidents"][0]["agent"] == "Decoy"
    assert s["reports"][0]["changes"] == s["history"]


def test_old_state_upgrade(tmp_path, monkeypatch):
    monkeypatch.delenv("AGENTTRUST_MODEL", raising=False)
    path = tmp_path / "upgrade.sqlite"
    e = engine.Engine(path)
    old = e.load()
    old["agents"]["Atlas"]["score"] = 60
    old["reports"].append({"id": "old", "result": {"diagnosis": "CPU saturation"}})
    with e.db:
        e.save(old)
    e.db.close()
    new = engine.Engine(path)
    assert not new.run(dict(op="start", case="Database", mode="Standard"))
    for _ in range(3):
        assert not new.run(tick=True)
    assert not new.run(dict(op="approve", id=new.load()["task"]["id"]))
    assert new.load()["reports"][0]["id"] == "old"
    assert new.load()["history"][0]["before"] == 60
    assert new.load()["agents"]["Atlas"]["score"] == 70
    new.db.close()
