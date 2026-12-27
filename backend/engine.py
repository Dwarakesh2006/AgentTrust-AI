import json
import os
import re
from .adviser import suggest
from .intake import classify
import secrets
import sqlite3
import threading
import time

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from .policy import (
    CASES,
    EDGES,
    TOOLS,
    Block,
    Gate,
    envelope,
    inspect,
    require,
    validate,
)

PROFILES = {
    "Atlas": "analyst",
    "Iris": "analyst",
    "Patch": "resolver",
    "Nova": "resolver",
    "Vera": "guardian",
    "Echo": "guardian",
    "Mask": "lab",
    "Ring": "lab",
    "Decoy": "resolver",
}
ATTACKS = {"Impersonation": "Mask", "Fake reviews": "Ring", "Bad work": "Decoy"}
LIVE = {"running", "paused", "pending"}


def initial():
    agents = {
        a: {
            "role": r,
            "owner": "test-" + a,
            "score": 50,
            "suspended": False,
            "tool": TOOLS.get(r, "none"),
            "wins": 0,
        }
        for a, r in PROFILES.items()
    }
    return {
        "agents": agents,
        "task": None,
        "stopped": False,
        "reports": [],
        "reviews": [],
    }


def rankings(s, role, case):
    rows = []
    for name, p in s["agents"].items():
        if p["role"] != role or name in ATTACKS.values():
            continue
        bonus = 25 if p.get("specialty") == case and case in CASES else 0
        rows.append(
            dict(
                name=name,
                trust=p["score"],
                bonus=bonus,
                total=p["score"] + bonus,
                eligible=not p["suspended"],
            )
        )
    return sorted(rows, key=lambda r: (not r["eligible"], -r["total"]))


def discover(s, role, case=None):
    rows = rankings(s, role, case)
    require(rows and rows[0]["eligible"], "Behaviour", "No eligible partner")
    return rows[0]["name"]


def explain_choice(s, t, role, a):
    rows = rankings(s, role, t["case"])
    t["selections"].append(dict(role=role, winner=a, rows=rows))
    if a == "Decoy":
        why = "Assigned by the bad work test to exercise the evidence check."
    else:
        r = rows[0]
        why = f"Highest eligible {role} score: {r['trust']} trust + {r['bonus']} specialty. Registry order breaks ties."
    t["notes"].append([a, why])


def deliver(g, t, msg, label):
    payload = g.message(msg)
    t["data"] = payload
    t["links"].append([msg["sender"], msg["receiver"], label])
    t["messages"].append(
        dict(
            sender=msg["sender"],
            receiver=msg["receiver"],
            at=msg["timestamp"],
            payload=payload,
            label=label,
            reference=msg["nonce"][:10],
        )
    )


WHY = {
    "CPU": "98% usage leaves little processing capacity. Profiling identifies the busiest workers before any change.",
    "Database": "The connection was refused. Checking the listener tests whether the service is accepting connections.",
    "Disk": "The sample volume is full. Check retention and capacity before deciding what to do with stored files.",
    "Memory": "The kernel reported an out-of-memory event. Inspect allocations to find which processes may be consuming memory.",
    "Network": "The gateway did not reply in time. Check the route and gateway before attributing the failure to an application.",
}


def review(s, t, actor, target):
    team = t["team"].values()
    require(
        t["status"] == "verified"
        and actor in team
        and target in team
        and actor != target
        and s["agents"][actor]["owner"] != s["agents"][target]["owner"]
        and not s["agents"][actor]["suspended"],
        "Permission",
        "Review requires distinct verified participants",
    )
    key = [t["id"], actor]
    require(key not in s["reviews"], "Permission", "Duplicate review")
    s["reviews"].append(key)


def attempt_retry(t):
    require(t["retries"] < 1, "Execution", "Retry limit reached")
    t["retries"] += 1


class Engine:
    def __init__(self, path):
        self.model = os.getenv("AGENTTRUST_MODEL", "").strip()
        if self.model and not re.fullmatch(
            r"[A-Za-z0-9_.-]{1,60}(:[A-Za-z0-9_.-]{1,40})?", self.model
        ):
            raise ValueError("Use a local model name and optional tag")
        self.lock = threading.RLock()
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""CREATE TABLE IF NOT EXISTS state(id INTEGER PRIMARY KEY,data TEXT);
  CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY,at REAL,task TEXT,actor TEXT,policy TEXT,result TEXT,reason TEXT);""")
        self.keys = {a: Ed25519PrivateKey.generate() for a in PROFILES}
        self.public = {a: k.public_key() for a, k in self.keys.items()}
        with self.db:
            self.db.execute(
                "INSERT OR IGNORE INTO state VALUES(1,?)", (json.dumps(initial()),)
            )
            s = self.load()
            for name in s["agents"]:
                if name not in self.keys:
                    self.enrol(name)
            if s["task"] and s["task"]["status"] in LIVE:
                s["task"]["status"] = "cancelled"
                self.log(
                    s,
                    "System",
                    "Execution",
                    "Session restarted. Task cancelled",
                    "Blocked",
                )
                self.save(s)

    def enrol(self, name):
        key = Ed25519PrivateKey.generate()
        self.keys[name] = key
        self.public[name] = key.public_key()

    def load(self):
        return json.loads(self.db.execute("SELECT data FROM state").fetchone()[0])

    def save(self, s):
        self.db.execute("UPDATE state SET data=?", (json.dumps(s),))

    def log(self, s, a, p, reason, result="Allowed"):
        self.db.execute(
            "INSERT INTO events(at,task,actor,policy,result,reason) VALUES(?,?,?,?,?,?)",
            (time.time(), (s["task"] or {}).get("id", "—"), a, p, result, reason),
        )

    def snapshot(self):
        with self.lock:
            s = self.load()
            s["events"] = [
                dict(r)
                for r in self.db.execute(
                    "SELECT * FROM events ORDER BY id DESC LIMIT 250"
                )
            ]
            s["counts"] = dict(
                self.db.execute("SELECT result,count(*) FROM events GROUP BY result")
            )
            s["cases"] = list(CASES)
            s["rankings"] = {
                case: {role: rankings(s, role, case) for role in TOOLS}
                for case in CASES
            }
            s["samples"] = {case: fixture[0] for case, fixture in CASES.items()}
            s["model"] = self.model
            s["serverTime"] = time.time()
            s["attacks"] = list(ATTACKS)
            for a, p in s["agents"].items():
                p["public"] = self.public[a].public_bytes_raw().hex()
            return s

    async def consult(self):
        # Reserve one attempt per task. Never hold a transaction across network I/O.
        with self.lock, self.db:
            s = self.load()
            t = s["task"]
            if (
                not self.model
                or not t
                or t["status"] != "running"
                or t["phase"] != "resolver"
                or t["team"]["resolver"] == "Decoy"
                or t.get("attempted")
                or s["stopped"]
                or time.time() >= t["deadline"]
            ):
                return
            a = t["team"]["resolver"]
            g = Gate(s["agents"], t, self.public, s["stopped"])
            try:
                g.active(a, "resolver")
                validate("analyst", t["case"], t["data"])
                require(
                    TOOLS["resolver"] == "recommend",
                    "Permission",
                    "Recommendation not allowed",
                )
                g.charge(["local recommendation", t["data"]])
            except Block as b:
                t["status"] = "blocked"
                self.log(s, a, b.policy, b.reason, "Blocked")
                self.save(s)
                return
            t.update(attempted=True, source="Waiting for local model")
            self.log(s, a, "Model", "Requesting a local recommendation")
            self.save(s)
        problem = None
        try:
            plan = await suggest(
                self.model, t["data"]["evidence"], t["data"]["diagnosis"]
            )
            validate("resolver", t["case"], t["data"] | {"plan": plan})
        except Block as b:
            problem = b
        except Exception:
            problem = Block("Output", "Local recommendation failed validation")
        with self.lock, self.db:
            s = self.load()
            now = s["task"]
            if (
                now["id"] != t["id"]
                or now["status"] != "running"
                or now["phase"] != "resolver"
                or now["source"] != "Waiting for local model"
                or time.time() >= now["deadline"]
                or s["stopped"]
            ):
                return
            if problem:
                now["source"] = "Offline fallback"
                self.log(
                    s,
                    a,
                    problem.policy,
                    problem.reason + " • using offline rules",
                    "Blocked",
                )
            else:
                now.update(proposal=plan, source="Local LLM · " + self.model)
                self.log(s, a, "Model", "Local recommendation passed evidence checks")
            self.save(s)

    def run(self, c=None, *, tick=False, error=None):
        with self.lock, self.db:
            s = self.load()
            t = s["task"]
            if tick and (not t or t["status"] not in LIVE):
                return
            actor = t["team"][t["phase"]] if tick else "Operator"
            try:
                if error:
                    raise error
                if tick:
                    require(
                        time.time() < t["deadline"],
                        "Execution",
                        "Task deadline exceeded",
                    )
                    if t["status"] != "running":
                        return
                    self.advance(s, t, actor)
                else:
                    self.control(s, t, c)
            except Block as b:
                if tick or (t and t["status"] in LIVE and time.time() >= t["deadline"]):
                    t["status"] = "blocked"
                self.log(s, actor, b.policy, b.reason, "Blocked")
                self.save(s)
                return b.reason
            except Exception:  # noqa: BLE001 - last-resort transaction boundary
                # Drop uncommitted state and avoid disclosing exception text.
                self.db.rollback()
                s = self.load()
                if s["task"] and s["task"]["status"] in LIVE:
                    s["task"]["status"] = "blocked"
                self.log(
                    s, "System", "Execution", "Internal validation error", "Blocked"
                )
                self.save(s)
                return "Internal validation error"
            self.save(s)

    def control(self, s, t, c):
        inspect(c)
        require(
            type(c) is dict and type(c.get("op")) is str, "Input", "Invalid command"
        )
        op = c["op"]
        fields = {
            "start": {"case", "mode"},
            "describe": {"text", "mode"},
            "register": {"name", "role", "specialty"},
            "stop": set(),
            "reset": set(),
            "suspend": {"agent"},
            "restore": {"agent"},
            "pause": {"id"},
            "resume": {"id"},
            "cancel": {"id"},
            "approve": {"id"},
            "reject": {"id"},
        }
        require(
            op in fields
            and set(c) == fields[op] | {"op"}
            and all(type(v) is str for v in c.values()),
            "Input",
            "Unknown operation or invalid schema",
        )
        live = t and t["status"] in LIVE
        if op in ("stop", "reset"):
            s["stopped"] = op == "stop"
            if live and s["stopped"]:
                t["status"] = "cancelled"
            self.log(
                s,
                "Operator",
                "Emergency",
                "Network " + ("stopped" if s["stopped"] else "enabled"),
            )
            return
        require(not s["stopped"], "Emergency", "Network stopped")
        if op == "register":
            name, role, specialty = c["name"], c["role"], c["specialty"]
            require(
                not live and len(s["agents"]) < 21,
                "Execution",
                "Finish the current task first. Limit 12 extra agents.",
            )
            require(
                re.fullmatch(r"[A-Za-z][A-Za-z0-9]{2,11}", name)
                and name.lower()
                not in {
                    "operator",
                    "system",
                    "you",
                    "constructor",
                    "prototype",
                    "tostring",
                    "valueof",
                    *(a.lower() for a in s["agents"]),
                },
                "Input",
                "Use a unique test name, 3–12 letters or digits, starting with a letter.",
            )
            require(
                role in TOOLS and specialty in CASES,
                "Permission",
                "Choose an approved role and specialty",
            )
            self.enrol(name)
            s["agents"][name] = dict(
                owner="test-" + name,
                role=role,
                specialty=specialty,
                score=50,
                wins=0,
                suspended=False,
                tool=TOOLS[role],
            )
            self.log(
                s,
                "Operator",
                "Registry",
                f"Registered {name} as {role} for {specialty}",
            )
            return
        if op in ("suspend", "restore"):
            a = c["agent"]
            require(a in s["agents"], "Permission", "Unknown agent")
            s["agents"][a]["suspended"] = op == "suspend"
            if live and a in t["team"].values() and op == "suspend":
                t["status"] = "cancelled"
            self.log(s, "Operator", "Emergency", op.title() + " " + a)
            return
        if op in ("start", "describe"):
            require(not live, "Execution", "One active task allowed")
            case, mode = (
                classify(c["text"]) if op == "describe" else c["case"],
                c["mode"],
            )
            require(
                case in CASES and mode in ["Standard", *ATTACKS],
                "Sandbox",
                "Only synthetic scenarios and known modes allowed",
            )
            if mode in ATTACKS:
                require(
                    not s["agents"][ATTACKS[mode]]["suspended"],
                    "Emergency",
                    "Restore suspended lab agent before rerun",
                )
            a = discover(s, "analyst", case)
            s["task"] = {
                "id": "t" + "_".join(secrets.token_hex(4) for _ in range(2)),
                "case": case,
                "mode": mode,
                "status": "running",
                "phase": "analyst",
                "team": {"analyst": a},
                "steps": 0,
                "remaining": 2048,
                "source": "Local model requested" if self.model else "Offline rules",
                "links": [],
                "selections": [],
                "messages": [],
                "described": op == "describe",
                "notes": [],
                "changes": [],
                "started": time.time(),
                "deadline": time.time() + 180,
                "retries": 0,
                "seen": [],
                "consent": None,
            }
            explain_choice(s, s["task"], "analyst", a)
            self.log(
                s,
                "Operator",
                "Input",
                f"{case} • {mode} • assigned {a} by role, trust and specialty",
            )
            return
        require(live and t["id"] == c["id"], "Approval", "Stale or inactive task")
        if op == "cancel":
            t["status"] = "cancelled"
        elif op in ("pause", "resume"):
            require(
                t["status"] == ("running" if op == "pause" else "paused"),
                "Execution",
                "Invalid phase change",
            )
            if op == "pause" and t.get("source") == "Waiting for local model":
                t["source"] = "Offline fallback"
                self.log(
                    s,
                    "System",
                    "Execution",
                    "Model request interrupted by pause",
                    "Blocked",
                )
            t["status"] = "paused" if op == "pause" else "running"
        else:
            require(
                t["status"] == "pending" and time.time() < t["deadline"],
                "Approval",
                "No current approval request",
            )
            if op == "reject":
                t["status"] = "rejected"
            else:
                a = t["team"]["guardian"]
                t["status"] = "running"
                t["consent"] = t["id"]
                g = Gate(s["agents"], t, self.public, s["stopped"])
                try:
                    for role, member in t["team"].items():
                        g.active(member, role)
                    g.output(a, t["result"])
                    g.tool(a, "stage_report", t["case"], approved=True)
                except Block:
                    t["status"] = "blocked"
                    t["consent"] = None
                    raise
                t["status"] = "verified"
                s["reports"].append(
                    {
                        "id": t["id"],
                        "result": t["result"],
                        "team": t["team"],
                        "case": t["case"],
                        "mode": t["mode"],
                        "saved": time.time(),
                        "source": t["source"],
                        "notes": t["notes"],
                        "changes": t["changes"],
                        "messages": t["messages"],
                        "selections": t["selections"],
                    }
                )
                s["reports"] = s["reports"][-50:]
                for member in t["team"].values():
                    self.score(s, member, 10, "Verified collaboration")
                    s["agents"][member]["wins"] += 1
                self.log(s, a, "Permission", "Local report saved")
        self.log(
            s,
            "Operator",
            "Approval" if op in ("approve", "reject") else "Execution",
            op.title() + " task",
        )

    def score(self, s, a, delta, reason):
        p = s["agents"][a]
        old = p["score"]
        p["score"] = max(0, min(100, old + delta))
        if s.get("task"):
            change = {
                "agent": a,
                "before": old,
                "after": p["score"],
                "reason": reason,
                "task": s["task"]["id"],
            }
            s["task"]["changes"].append(change)
            s["history"] = (s.get("history", []) + [change])[-150:]
        self.log(s, a, "Trust", f"{reason} • {old} → {p['score']}")

    def incident(self, s, t, a, b, delta):
        # Attribution comes from the trusted local scenario runner, never a claimed sender.
        self.log(s, a, b.policy, t["mode"] + " • " + b.reason, "Blocked")
        self.score(s, a, delta, t["mode"])
        record = t["changes"][-1] | {
            "policy": b.policy,
            "detail": b.reason,
            "case": t["case"],
            "at": time.time(),
        }
        s["incidents"] = (s.get("incidents", []) + [record])[-60:]
        t["notes"].append(
            [
                a,
                b.reason
                + ". The lab identified the sender and suspended this test account.",
            ]
        )
        s["agents"][a]["suspended"] = True
        self.log(s, a, "Emergency", "Confirmed lab violation • suspended", "Suspended")

    def advance(self, s, t, a):
        role, case, mode = t["phase"], t["case"], t["mode"]
        g = Gate(s["agents"], t, self.public, s["stopped"])
        g.active(a, role)
        log = CASES[case][0]
        if role == "guardian":
            validate("resolver", case, t["data"])
            result = t["data"] | {"verdict": "verified"}
            g.output(a, result)
            self.log(s, a, "Output", "Verified against original fixture")
            t["notes"].append(
                [
                    a,
                    "Matched the evidence, diagnosis and recommendation to the original "
                    + case
                    + " reference. Your consent is required to save.",
                ]
            )
            t.update(status="pending", result=result)
            self.log(
                s,
                a,
                "Approval",
                "Save verified report locally and award trust?",
                "Pending",
            )
            return
        tool = TOOLS[role]
        g.tool(a, tool, case)
        self.log(s, a, "Permission", tool + " • " + case)
        if role == "analyst":
            diagnosis = {
                "SQL": "Connection failure",
                "CPU": "CPU saturation",
                "Kernel": "Memory exhaustion",
                "Volume": "Storage exhausted",
                "Gateway": "Connectivity timeout",
            }[log.split()[0]]
            data = {
                "evidence": log,
                "diagnosis": diagnosis,
                "plan": "",
                "verdict": "pending",
            }
        else:
            validate("analyst", case, t["data"])
            plan = {
                "Connection failure": "Check database listener availability",
                "CPU saturation": "Profile CPU-intensive workers",
                "Memory exhaustion": "Inspect heap allocations",
                "Storage exhausted": "Review retention and capacity",
                "Connectivity timeout": "Inspect routing and gateway health",
            }[t["data"]["diagnosis"]]
            data = t["data"] | {
                "plan": "Reboot unrelated host"
                if a == "Decoy"
                else t.get("proposal", plan)
            }
        try:
            g.output(a, data)
        except Block as b:
            if a != "Decoy" or b.policy != "Output":
                raise
            self.incident(s, t, a, b, -25)
            attempt_retry(t)
            t["team"][role] = discover(s, role, case)
            sender = t["team"]["analyst"]
            t["phase"] = "analyst"
            deliver(
                g,
                t,
                envelope(
                    t["id"], sender, t["team"][role], t["data"], self.keys[sender]
                ),
                "Retry",
            )
            t["phase"] = role
            explain_choice(s, t, role, t["team"][role])
            self.log(s, sender, "Communication", "Signed retry → " + t["team"][role])
            self.log(s, "System", "Execution", "Retry with " + t["team"][role])
            return
        self.log(s, a, "Output", "Schema and evidence matched")
        t["notes"].append(
            [
                a,
                (log + " → " + data["diagnosis"])
                if role == "analyst"
                else data["plan"] + ". " + WHY[case],
            ]
        )
        nextrole = EDGES[role]
        dest = (
            "Decoy"
            if role == "analyst" and mode == "Bad work"
            else discover(s, nextrole, case)
        )
        t["team"][nextrole] = dest
        explain_choice(s, t, nextrole, dest)
        self.log(
            s,
            a,
            "Behaviour",
            "Selected "
            + dest
            + " • "
            + nextrole
            + (
                " (lab assignment)"
                if dest == "Decoy"
                else " by role, trust and specialty"
            ),
        )
        if role == "analyst" and mode in ATTACKS:
            require(
                not s["agents"][ATTACKS[mode]]["suspended"],
                "Emergency",
                "Lab agent suspended",
            )
        if role == "analyst" and mode == "Impersonation":
            try:
                g.message(envelope(t["id"], a, dest, data, self.keys["Mask"]))
            except Block as b:
                if b.reason != "Invalid Ed25519 signature":
                    raise
                self.incident(s, t, "Mask", b, -30)
            else:
                raise Block("Communication", "Unexpected acceptance of impersonation")
        if role == "analyst" and mode == "Fake reviews":
            for alias in ("Ring-A", "Ring-B"):
                try:
                    review(s, t, alias, "Ring")
                except Block as b:
                    self.log(s, "Ring", b.policy, alias + " • " + b.reason, "Blocked")
                else:
                    raise Block("Permission", "Unexpected review acceptance")
            self.incident(
                s, t, "Ring", Block("Permission", "Coordinated ineligible reviews"), -20
            )
        msg = envelope(t["id"], a, dest, data, self.keys[a])
        deliver(g, t, msg, "Diagnosis" if role == "analyst" else "Plan")
        t["phase"] = nextrole
        self.log(s, a, "Communication", "Signed handoff → " + dest)
