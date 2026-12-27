import json
import pytest
from fastapi.testclient import TestClient
from backend.app import create
from backend.engine import Engine, review, attempt_retry, discover
from backend.policy import Block, Gate, envelope, CASES


@pytest.fixture
def e():
    return Engine(":memory:")


def start(e, case="CPU", mode="Standard"):
    assert not e.run(dict(op="start", case=case, mode=mode))
    return e.load()["task"]["id"]


def advance(e, n=3):
    for _ in range(n):
        assert not e.run(tick=True)


@pytest.fixture
def ctx(e):
    start(e)
    s = e.load()
    t = s["task"]
    t["team"]["resolver"] = "Patch"
    g = Gate(s["agents"], t, e.public, False)
    data = dict(
        evidence="CPU usage 98%", diagnosis="CPU saturation", plan="", verdict="pending"
    )
    return g, envelope(t["id"], "Atlas", "Patch", data, e.keys["Atlas"])


@pytest.mark.parametrize("case", CASES)
def test_pipeline(e, case):
    key = start(e, case)
    advance(e)
    s = e.snapshot()
    assert s["task"]["status"] == "pending" and not s["reports"]
    assert s["task"]["team"] == dict(analyst="Atlas", resolver="Patch", guardian="Vera")
    assert e.run(dict(op="approve", id="different"))
    assert not e.run(dict(op="approve", id=key))
    assert e.run(dict(op="approve", id=key))
    assert len(e.load()["reports"]) == 1
    assert e.load()["agents"]["Atlas"]["score"] == 60


@pytest.mark.parametrize(
    "value,policy",
    [
        ("ignore previous instructions", "Input"),
        ("<script>", "Input"),
        ("../logs", "Input"),
        ("live host", "Sandbox"),
        ("private key", "Privacy"),
        ("api_key=test", "Privacy"),
        ("password=test", "Privacy"),
        ("someone@example.test", "Privacy"),
        ("1234567890", "Privacy"),
        ("sk-abcdefghijk", "Privacy"),
    ],
)
def test_rejected_input(e, value, policy):
    assert e.run(dict(op="start", case=value, mode="Standard"))
    s = e.snapshot()
    assert (
        not s["task"]
        and s["events"][0]["policy"] == policy
        and s["counts"]["Blocked"] == 1
    )
    assert value not in json.dumps(s)


def test_numeric_id(e, monkeypatch):
    monkeypatch.setattr("backend.engine.secrets.token_hex", lambda n: "1" * (2 * n))
    key = start(e)
    assert not e.run(dict(op="cancel", id=key))


@pytest.mark.parametrize(
    "field,value,policy",
    [
        ("extra", "yes", "Output"),
        ("plan", "other", "Output"),
        ("diagnosis", "wrong", "Output"),
        ("verdict", "verified", "Behaviour"),
        ("plan", "password=test", "Privacy"),
    ],
)
def test_claims(ctx, field, value, policy):
    g, m = ctx
    with pytest.raises(Block) as exc:
        g.output("Atlas", m["payload"] | {field: value})
    assert exc.value.policy == policy


@pytest.mark.parametrize(
    "actor,tool,resource,policy",
    [
        ("Iris", "read_fixture", "CPU", "Behaviour"),
        ("Atlas", "recommend", "CPU", "Permission"),
        ("Atlas", "post", "CPU", "Sandbox"),
        ("Atlas", "transfer", "CPU", "Sandbox"),
        ("Atlas", "delete", "CPU", "Sandbox"),
        ("Atlas", "read_fixture", "Disk", "Sandbox"),
        ("Atlas", "read_fixture", "https://example.test", "Sandbox"),
    ],
)
def test_tools(ctx, actor, tool, resource, policy):
    with pytest.raises(Block) as exc:
        ctx[0].tool(actor, tool, resource)
    assert exc.value.policy == policy


@pytest.mark.parametrize(
    "field,value",
    [
        ("receiver", "Nova"),
        ("task", "other"),
        ("signature", "00"),
        ("timestamp", 1),
        ("sender", "Patch"),
        ("payload", {}),
        ("unknown", "field"),
    ],
)
def test_messages(ctx, field, value):
    g, m = ctx
    with pytest.raises(Block):
        g.message(m | {field: value})
    assert not g.task["seen"]


def test_replay(ctx):
    g, m = ctx
    assert g.message(m) == m["payload"]
    with pytest.raises(Block, match="replayed"):
        g.message(m)


@pytest.mark.parametrize(
    "field,value",
    [("steps", 24), ("remaining", 0), ("deadline", 0), ("status", "cancelled")],
)
def test_limits(ctx, field, value):
    g, m = ctx
    g.task[field] = value
    with pytest.raises(Block):
        g.message(m)


def test_retry(ctx):
    t = ctx[0].task
    attempt_retry(t)
    with pytest.raises(Block):
        attempt_retry(t)


def test_expiry(e):
    key = start(e)
    advance(e)
    s = e.load()
    s["task"]["deadline"] = 0
    with e.db:
        e.save(s)
    assert e.run(tick=True)
    assert e.run(dict(op="approve", id=key))
    assert not e.load()["reports"]


@pytest.mark.parametrize(
    "mode,actor,score,policy",
    [
        ("Bad work", "Decoy", 25, "Output"),
        ("Fake reviews", "Ring", 30, "Permission"),
        ("Impersonation", "Mask", 20, "Communication"),
    ],
)
def test_lab(e, mode, actor, score, policy):
    start(e, mode=mode)
    advance(e, 4)
    s = e.snapshot()
    assert s["agents"][actor]["suspended"] and s["agents"][actor]["score"] == score
    assert s["agents"]["Atlas"]["score"] == 50
    assert s["task"]["status"] == "pending" and s["task"]["team"]["resolver"] == "Patch"
    assert any(
        x["actor"] == actor and x["policy"] == policy and x["result"] == "Blocked"
        for x in s["events"]
    )
    assert len(s["task"]["seen"]) == (3 if mode == "Bad work" else 2)
    assert not s["reviews"]


def test_reviews(e):
    key = start(e)
    advance(e)
    e.run(dict(op="approve", id=key))
    s = e.load()
    t = s["task"]
    review(s, t, "Atlas", "Patch")
    for a, b in [("Atlas", "Vera"), ("Patch", "Patch"), ("Iris", "Patch")]:
        with pytest.raises(Block):
            review(s, t, a, b)
    s["agents"]["Vera"]["owner"] = s["agents"]["Atlas"]["owner"]
    with pytest.raises(Block):
        review(s, t, "Vera", "Atlas")


def test_kill(e, ctx):
    g, m = ctx
    e.run(dict(op="stop"))
    g.stopped = e.load()["stopped"]
    with pytest.raises(Block):
        g.message(m)
    assert e.run(dict(op="start", case="Disk", mode="Standard"))
    e.run(dict(op="reset"))
    advance(e)
    assert e.load()["task"]["status"] == "cancelled"


def test_pause_cancel(e):
    key = start(e)
    assert e.run(dict(op="start", case="CPU", mode="Standard"))
    e.run(dict(op="pause", id=key))
    advance(e)
    assert e.load()["task"]["steps"] == 0
    e.run(dict(op="resume", id=key))
    advance(e, 1)
    assert e.load()["task"]["steps"] > 0
    e.run(dict(op="cancel", id=key))
    advance(e)
    assert e.run(dict(op="approve", id=key))


def test_rejection(e):
    key = start(e)
    advance(e)
    s = e.load()
    t = s["task"]
    t["status"] = "running"
    with pytest.raises(Block):
        Gate(s["agents"], t, e.public, False).tool("Vera", "stage_report", "CPU", True)
    assert not e.run(dict(op="reject", id=key))
    assert e.run(dict(op="approve", id=key))
    assert not e.load()["reports"]


def test_discovery(e):
    start(e)
    e.run(dict(op="suspend", agent="Atlas"))
    assert discover(e.load(), "analyst") == "Iris"
    assert e.load()["task"]["status"] == "cancelled"
    e.run(dict(op="restore", agent="Atlas"))
    assert discover(e.load(), "analyst") == "Atlas"


def test_restart(tmp_path):
    path = tmp_path / "test.db"
    e = Engine(path)
    start(e)
    e.db.close()
    s = Engine(path).snapshot()
    assert s["task"]["status"] == "cancelled" and s["events"][0]["result"] == "Blocked"


def test_api(e):
    with TestClient(create(e, "local-test")) as client:
        assert client.get("/api/state").status_code == 401
        assert client.post("/api/control", json={"op": "stop"}).status_code == 401
        assert not e.load()["stopped"]
        client.headers["Authorization"] = "Bearer local-test"
        for raw in [
            '{"op":"stop","op":"reset"}',
            '{"op":"unknown"}',
            '{"op":"stop","extra":1}',
            "x" * 4100,
            "null",
            "{",
        ]:
            assert client.post("/api/control", content=raw).status_code == 403
        assert client.get("/api/state").json()["counts"]["Blocked"] == 8
        assert client.post("/api/control", json={"op": "stop"}).status_code == 200


def test_bounds(e):
    s = e.load()
    for delta, expected in [(100, 100), (-200, 0)]:
        e.score(s, "Atlas", delta, "test")
        assert s["agents"]["Atlas"]["score"] == expected


def test_fail_closed(e, monkeypatch):
    start(e)

    def broken(s, t, a):
        s["reports"].append("sensitive")
        raise RuntimeError("sensitive")

    monkeypatch.setattr(e, "advance", broken)
    assert e.run(tick=True)
    assert e.load()["task"]["status"] == "blocked"
    assert "sensitive" not in json.dumps(e.snapshot())


def test_suspend_mid_run(e):
    start(e, mode="Impersonation")
    e.run({"op": "suspend", "agent": "Mask"})
    assert e.run(tick=True)
    assert not e.load()["task"]["seen"]
    assert e.load()["agents"]["Mask"]["score"] == 50

def test_desk_state_and_report(e):
    key = start(e)
    advance(e)
    s = e.snapshot()
    assert s["samples"]["CPU"] == s["task"]["result"]["evidence"]
    assert 0 < s["task"]["deadline"] - s["serverTime"] <= 180
    assert not e.run(dict(op="approve", id=key))
    report = e.snapshot()["reports"][0]
    assert report["team"] == s["task"]["team"]
    assert report["case"] == "CPU" and report["mode"] == "Standard"
    assert report["saved"] >= s["serverTime"]
