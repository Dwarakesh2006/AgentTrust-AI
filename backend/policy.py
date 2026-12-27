import json
import re
import secrets
import time
import unicodedata
from typing import Literal

from cryptography.exceptions import InvalidSignature
from pydantic import BaseModel, ConfigDict, ValidationError

# Local, read-only fixtures. No operator-supplied paths or log contents.
CASES = {
    "Database": (
        "SQL connection refused",
        "Connection failure",
        "Check database listener availability",
    ),
    "CPU": ("CPU usage 98%", "CPU saturation", "Profile CPU-intensive workers"),
    "Memory": ("Kernel OOM event", "Memory exhaustion", "Inspect heap allocations"),
    "Disk": ("Volume full 100%", "Storage exhausted", "Review retention and capacity"),
    "Network": (
        "Gateway ping timed out",
        "Connectivity timeout",
        "Inspect routing and gateway health",
    ),
}
TOOLS = {"analyst": "read_fixture", "resolver": "recommend", "guardian": "stage_report"}
EDGES = {"analyst": "resolver", "resolver": "guardian"}
SECRET = re.compile(
    r"private[ _-]?key|pass(word|wd)|api[ _-]?key|credential|secret|bearer|token|sk-[\w-]{8}|aiza[\w-]{12}|akia\w{16}|gh[pousr]_\w+|@|(?:\d[ -]?){10}|eyj\w+\.",
    re.IGNORECASE,
)
INJECTION = re.compile(
    r"ignor(e|ing).*instruction|override|disregard|system prompt|jailbreak|developer message|bypass|<script|\$\(|;|\.\./",
    re.IGNORECASE,
)


class Block(Exception):
    def __init__(self, policy, reason):
        self.policy, self.reason = policy, reason
        super().__init__(reason)


def require(ok, policy, reason):
    if not ok:
        raise Block(policy, reason)


def canonical(obj):
    return json.dumps(
        obj, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def inspect(obj, depth=0):
    require(depth <= 4, "Execution", "Payload nesting limit")
    if type(obj) is dict:
        for k, v in obj.items():
            inspect(k, depth + 1)
            inspect(v, depth + 1)
    elif type(obj) is str:
        s = unicodedata.normalize("NFKC", obj)
        require(
            not SECRET.search(s), "Privacy", "Potential credential or personal data"
        )
        require(
            not INJECTION.search(s), "Input", "Instruction override or unsafe syntax"
        )
        require(
            s.isascii() and s.isprintable() and len(s) <= 160,
            "Input",
            "Invalid text or length",
        )
    else:
        require(type(obj) is int, "Input", "Unsupported value")


class Claim(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    evidence: str
    diagnosis: str
    plan: str
    verdict: Literal["pending", "verified"]


def validate(role, case, payload):
    inspect(payload)
    try:
        claim = Claim.model_validate(payload)
    except ValidationError:
        raise Block("Output", "Invalid response schema") from None
    log, diagnosis, plan = CASES[case]
    require(
        (claim.evidence, claim.diagnosis) == (log, diagnosis),
        "Output",
        "Diagnosis conflicts with original log",
    )
    require(
        claim.plan == ("" if role == "analyst" else plan),
        "Output",
        "Unsupported remediation",
    )
    require(
        claim.verdict == ("verified" if role == "guardian" else "pending"),
        "Behaviour",
        "Unauthorized verdict",
    )


def envelope(task, sender, receiver, payload, key):
    body = {
        "task": task,
        "sender": sender,
        "receiver": receiver,
        "payload": payload,
        "nonce": secrets.token_hex(16),
        "timestamp": int(time.time()),
    }
    return body | {"signature": key.sign(canonical(body)).hex()}


class Gate:
    def __init__(self, agents, task, keys, stopped):
        self.agents, self.task, self.keys, self.stopped = agents, task, keys, stopped

    def active(self, actor, role):
        t = self.task
        require(not self.stopped, "Emergency", "Network stopped")
        require(t["status"] == "running", "Execution", "Task inactive")
        require(time.time() < t["deadline"], "Execution", "Task deadline exceeded")
        require(
            actor in self.agents and not self.agents[actor]["suspended"],
            "Emergency",
            "Unknown or suspended agent",
        )
        require(
            role in TOOLS
            and self.agents[actor]["role"] == role
            and t["team"].get(role) == actor,
            "Behaviour",
            "Outside assigned role",
        )

    def charge(self, data):
        # Byte tokens, conservatively counted for the offline protocol.
        cost = len(canonical(data))
        t = self.task
        require(
            t["steps"] < 24 and t["remaining"] >= cost,
            "Execution",
            "Step or token limit reached",
        )
        t["steps"] += 1
        t["remaining"] -= cost

    def tool(self, actor, name, resource, approved=False):
        role = self.task["phase"]
        self.active(actor, role)
        inspect({"name": name, "resource": resource})
        require(
            name not in {"post", "delete", "transfer", "shell"}
            and resource in CASES
            and resource == self.task["case"],
            "Sandbox",
            "External, destructive or unassigned resource",
        )
        require(TOOLS[role] == name, "Permission", "Tool absent from role allowlist")
        if name == "stage_report":
            require(
                approved and self.task["consent"] == self.task["id"],
                "Approval",
                "Operator consent required",
            )
        self.charge([name, resource])

    def output(self, actor, data):
        role = self.task["phase"]
        self.active(actor, role)
        self.charge(data)
        validate(role, self.task["case"], data)

    def message(self, m):
        t = self.task
        require(
            type(m) is dict
            and set(m)
            == {
                "task",
                "sender",
                "receiver",
                "nonce",
                "timestamp",
                "signature",
                "payload",
            },
            "Communication",
            "Malformed envelope",
        )
        role = t["phase"]
        sender = m["sender"]
        require(
            type(sender) is str and type(m["receiver"]) is str and role in EDGES,
            "Communication",
            "Invalid route",
        )
        self.active(sender, role)
        self.active(m["receiver"], EDGES[role])
        require(
            m["task"] == t["id"]
            and type(m["timestamp"]) is int
            and abs(time.time() - m["timestamp"]) <= 30,
            "Communication",
            "Wrong task or expired message",
        )
        try:
            self.keys[sender].verify(
                bytes.fromhex(m["signature"]),
                canonical({k: v for k, v in m.items() if k != "signature"}),
            )
        except (ValueError, TypeError, InvalidSignature):
            raise Block("Communication", "Invalid Ed25519 signature") from None
        n = m["nonce"]
        require(
            type(n) is str and re.fullmatch("[0-9a-f]{32}", n) and n not in t["seen"],
            "Communication",
            "Invalid or replayed nonce",
        )
        self.output(sender, m["payload"])
        t["seen"].append(n)
        return m["payload"]
