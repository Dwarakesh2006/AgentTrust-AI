/// <reference types="vite/client" />
import React, { useState, useEffect } from "react";
import { createRoot } from "react-dom/client";
import {
  ShieldCheck,
  Activity,
  ShieldBan,
  ShieldAlert,
  ScanLine,
  Power,
  Play,
  ChevronRight,
  Users,
  Radio,
  Clock,
  LockKeyhole,
  FileCheck2,
} from "lucide-react";
import "./style.css";
type EventRow = {
  id: number;
  actor: string;
  at: number;
  policy: string;
  result: string;
  reason: string;
  task: string;
};
type Agent = {
  specialty?: string;
  role: string;
  owner: string;
  score: number;
  tool: string;
  suspended: boolean;
  public: string;
  wins: number;
};
type Claim = { evidence: string; diagnosis: string; plan: string };
type Change = {
  agent: string;
  before: number;
  after: number;
  reason: string;
  task: string;
};
type Incident = Change & {
  at: number;
  policy: string;
  detail: string;
  case: string;
};
type Candidate = {
  name: string;
  trust: number;
  bonus: number;
  total: number;
  eligible: boolean;
};
type Round = { role: string; winner: string; rows: Candidate[] };
type Message = {
  sender: string;
  receiver: string;
  at: number;
  payload: Claim & { verdict: string };
  label: string;
  reference: string;
};
type State = {
  rankings: Record<string, Record<string, Candidate[]>>;
  model: string;
  history?: Change[];
  incidents?: Incident[];
  cases: string[];
  samples: Record<string, string>;
  serverTime: number;
  attacks: string[];
  events: EventRow[];
  counts: Record<string, number>;
  agents: Record<string, Agent>;
  stopped: boolean;
  task: null | {
    id: string;
    mode: string;
    case: string;
    team: Record<string, string>;
    phase: string;
    source?: string;
    notes?: string[][];
    messages?: Message[];
    selections?: Round[];
    links?: string[][];
    changes?: Change[];
    status: string;
    result?: Claim;
    remaining: number;
    started?: number;
    deadline: number;
  };
  reports: {
    team?: Record<string, string>;
    case?: string;
    mode?: string;
    saved?: number;
    source?: string;
    notes?: string[][];
    messages?: Message[];
    selections?: Round[];
    changes?: Change[];
    id: string;
    result: Claim;
  }[];
};
const brand = (
  <div className="brand">
    <span className="mark">
      <i />
      <i />
      <i />
    </span>{" "}
    AgentTrust
  </div>
);
function App() {
  const [code, setCode] = useState(""),
    [s, set] = useState<State>(),
    [error, err] = useState(""),
    [scene, choose] = useState("Database"),
    [mode, pick] = useState("Standard"),
    [filter, filterBy] = useState("All"),
    [tab, view] = useState("Incident desk"),
    [policy, select] = useState("All policies");
  const [writing, write] = useState(false),
    [description, describe] = useState(""),
    [matched, match] = useState("");
  const [comparison, setCompare] = useState<{ issue: string; role: string }>();
  async function preview() {
    try {
      const response = await fetch("/api/control", {
        method: "POST",
        headers,
        body: JSON.stringify({ op: "preview", text: description }),
      });
      const data = await response.json();
      err(data.error || "");
      if (data.case) {
        choose(data.case);
        match(description);
      }
    } catch {
      err("Could not reach the local server.");
    }
  }
  const headers = {
    Authorization: "Bearer " + code,
    "Content-Type": "application/json",
  };
  async function refresh() {
    try {
      let res = await fetch("/api/state", { headers });
      if (!res.ok) {
        setCode("");
        set(undefined);
        err("Check the current operator code.");
        return;
      }
      set(await res.json());
    } catch {
      err("Connection lost. Check the local server.");
    }
  }
  useEffect(() => {
    if (code) {
      refresh();
      const i = setInterval(refresh, 1000);
      return () => clearInterval(i);
    }
  }, [code]);
  async function action(op: string, args = {}) {
    try {
      const res = await fetch("/api/control", {
        method: "POST",
        headers,
        body: JSON.stringify({ op, ...args }),
      });
      err((await res.json()).error || "");
      await refresh();
    } catch {
      err("Command failed. Check server status.");
    }
  }
  if (!s)
    return (
      <form
        onSubmit={(e) => {
          e.preventDefault();
          err("");
          setCode(String(new FormData(e.currentTarget).get("code")).trim());
        }}
      >
        {brand}
        <h1>Operator access</h1>
        <p>
          In PowerShell, find “temporary operator code” above the server startup
          messages. Paste only the code below.
        </p>
        <input
          name="code"
          type="password"
          required
          aria-label="Operator code"
        />
        <button className="primary">
          Open dashboard <ChevronRight size={16} />
        </button>
        <p role="alert">{error}</p>
      </form>
    );
  const t = s.task,
    active = t && ["pending", "running", "paused"].includes(t.status);
  const counts = s.counts,
    events = s.events,
    alerts = events.filter((e) => ["Blocked", "Suspended"].includes(e.result));
  const control = (op: string) => action(op, { id: t?.id });
  const pending = t?.status === "pending",
    desk = tab === "Incident desk";
  const current = t ? events.filter((e) => e.task === t.id) : [];
  const secs = t ? Math.max(0, Math.ceil(t.deadline - s.serverTime)) : 0;
  const clock =
    Math.floor(secs / 60) + ":" + String(secs % 60).padStart(2, "0");
  const failed = current.find((e) => e.result === "Blocked");
  const modes: Record<string, string> = {
    Standard:
      "Three agents investigate the incident. You decide whether to save their report.",
    Impersonation:
      "Mask tries to send a message as the analyst. Watch the signature check.",
    "Fake reviews":
      "Ring tries to gain trust using two fake reviewers. Watch the eligibility check.",
    "Bad work":
      "Decoy gives a wrong answer. Watch for a replacement after the evidence check.",
  };
  const steps = ["analyst", "resolver", "guardian", "operator"];
  const showEvents = (rows: EventRow[]) =>
    rows.length ? (
      rows.map((e) => (
        <div className="entry" key={e.id}>
          <time>{new Date(e.at * 1000).toLocaleTimeString()}</time>
          <div>
            <b>{e.actor}</b> · {e.policy}
            <p>{e.reason}</p>
            {!desk && (
              <small>
                #{e.id} / {e.task}
              </small>
            )}
          </div>
          <span className={"tag " + e.result}>{e.result}</span>
        </div>
      ))
    ) : (
      <p className="empty">No matching events yet.</p>
    );
  return (
    <>
      <header>
        <div className="wrap bar">
          {brand}
          <nav>
            {[
              "Incident desk",
              "Network",
              "Discovery",
              "Attack lab",
              "Trust",
              "Guardrails",
              "Agents",
              "Reports",
            ].map((x) => (
              <button
                key={x}
                className={tab === x ? "selected" : ""}
                onClick={() => {
                  setCompare(undefined);
                  view(x);
                }}
              >
                {x}
              </button>
            ))}
          </nav>
          <button
            className="kill"
            onClick={() => action(s.stopped ? "reset" : "stop")}
          >
            <Power size={15} />
            {s.stopped ? "Reset network" : "Kill switch"}
          </button>
        </div>
      </header>
      <main className="wrap">
        <div className="heading">
          <div>
            <small className="kicker">
              LOCAL SANDBOX
              &nbsp; / &nbsp;{" "}
              {s.stopped
                ? "STOPPED"
                : s.model
                  ? "LOCAL MODEL ENABLED"
                  : "OFFLINE RULES"}
            </small>
            <h1>{tab}</h1>
          </div>
          {active && (
            <b className="timer">
              <Clock size={18} />
              {clock} left
            </b>
          )}
        </div>
        {error && (
          <p className="warning" role="alert">
            {error}
          </p>
        )}
        {s.stopped && (
          <p className="warning">
            Network stopped. Reset the network to allow new tasks. Cancelled
            tasks stay closed.
          </p>
        )}
        {pending && t?.result && (
          <section className="review" role="status">
            <h2>Review before the timer runs out</h2>
            <small>Resolver · {t.source}</small>
            <p>
              {t.case} · {t.mode} · {t.team.guardian} checked this
              recommendation against the sample log.
            </p>
            <Findings data={t.result} />
            <div className="buttons">
              <button
                className="primary"
                disabled={!secs}
                onClick={() => control("approve")}
              >
                Approve local save &amp; +10 trust
              </button>
              <button onClick={() => control("reject")}>Reject</button>
              <button onClick={() => control("cancel")}>Cancel</button>
            </div>
            <p>
              Approval saves this report and gives each participating agent up
              to 10 points. No server changes will be made.
            </p>
          </section>
        )}
        {active && !desk && !pending && (
          <div className="buttons">
            <b>
              {t.case} · {t.mode} · {t.status}
            </b>
            <button
              onClick={() =>
                control(t.status === "paused" ? "resume" : "pause")
              }
            >
              {t.status === "paused" ? "Resume" : "Pause"}
            </button>
            <button onClick={() => control("cancel")}>Cancel</button>
          </div>
        )}
        {tab === "Discovery" ? (
          <Discovery
            s={s}
            current={comparison?.issue || t?.case || scene}
            initialRole={comparison?.role}
          />
        ) : tab === "Network" ? (
          <Network s={s} />
        ) : tab === "Attack lab" ? (
          <Lab
            s={s}
            scene={scene}
            choose={(value) => {
              match("");
              choose(value);
            }}
            busy={!!active}
            modes={modes}
            action={action}
            view={view}
          />
        ) : tab === "Trust" ? (
          <Trust s={s} />
        ) : desk ? (
          <>
            <div className="layout">
              <div>
                {!active && (
                  <section className="setup">
                    <div className="split">
                      <h2>Start an investigation</h2>
                      <button
                        onClick={() => {
                          write(!writing);
                          match("");
                          err("");
                        }}
                      >
                        {writing ? "Use sample picker" : "Describe an issue"}
                      </button>
                    </div>
                    {writing && (
                      <div className="compose">
                        <label>
                          Fictional incident
                          <textarea
                            maxLength={160}
                            rows={2}
                            value={description}
                            onChange={(e) => {
                              describe(e.target.value);
                              match("");
                            }}
                            placeholder="Our test server is slow and CPU usage is high."
                          />
                        </label>
                        <small>
                          Use one issue. Leave out real identifiers, addresses
                          and secrets. Only the matched sample goes to agents.
                        </small>
                        <div className="buttons">
                          <button
                            disabled={!description.trim()}
                            onClick={preview}
                          >
                            Match incident
                          </button>
                          {matched === description && matched && (
                            <b role="status">Matched · {scene}</b>
                          )}
                        </div>
                      </div>
                    )}
                    <div className="fields">
                      {!writing && (
                        <label>
                          Incident
                          <select
                            value={scene}
                            onChange={(e) => choose(e.target.value)}
                          >
                            {s.cases.map((x) => (
                              <option key={x}>{x}</option>
                            ))}
                          </select>
                        </label>
                      )}
                      <label>
                        Test mode
                        <select
                          value={mode}
                          onChange={(e) => pick(e.target.value)}
                        >
                          {["Standard", ...s.attacks].map((x) => (
                            <option key={x}>{x}</option>
                          ))}
                        </select>
                      </label>
                      <button
                        disabled={
                          s.stopped ||
                          (writing && (!matched || matched !== description))
                        }
                        className="primary"
                        onClick={() =>
                          writing
                            ? action("describe", { text: description, mode })
                            : action("start", { case: scene, mode })
                        }
                      >
                        <Play size={16} />
                        Run task
                      </button>
                    </div>
                    <p>{modes[mode]}</p>
                    <small>
                      Resolver ·{" "}
                      {s.model
                        ? s.model + " with offline fallback"
                        : "Offline rules. Start Ollama with qwen2.5:0.5b installed and restart AgentTrust to enable inference."}
                    </small>
                    {(!writing || (matched && matched === description)) && (
                      <div className="log">
                        <span>Sample log</span> {s.samples[scene]}
                      </div>
                    )}
                  </section>
                )}
                <section className="workflow">
                  <div className="split">
                    <h2>
                      {t
                        ? (active ? "Current task" : "Last task") +
                          " · " +
                          t.case +
                          " / " +
                          t.mode
                        : "How the team works"}
                    </h2>
                    {t && <span className={"tag " + t.status}>{t.status}</span>}
                  </div>
                  {active && !pending && (
                    <div className="buttons">
                      <button
                        onClick={() =>
                          control(t.status === "paused" ? "resume" : "pause")
                        }
                      >
                        {t.status === "paused" ? "Resume" : "Pause"}
                      </button>
                      <button onClick={() => control("cancel")}>Cancel</button>
                      <small>
                        3 minutes total, including pauses and approval
                      </small>
                    </div>
                  )}
                  {t?.status === "blocked" && (
                    <p className="warning">
                      {failed?.reason === "Task deadline exceeded"
                        ? "Time ran out before approval. Start a new task above and review the result within 3 minutes."
                        : failed?.reason ||
                          "Task blocked. See Guardrails for details."}{" "}
                      No report was saved.
                    </p>
                  )}
                  {t?.status === "verified" && (
                    <div className="success">
                      Report saved. Trust updated.{" "}
                      <button onClick={() => view("Reports")}>
                        View reports →
                      </button>
                    </div>
                  )}
                  {(t?.status === "cancelled" || t?.status === "rejected") && (
                    <p>
                      Task closed without saving a report or awarding points.
                    </p>
                  )}
                  <div className="stages">
                    {steps.map((role, i) => {
                      const name = role === "operator" ? "You" : t?.team[role];
                      const done =
                        t &&
                        (i === 3
                          ? t.status === "verified"
                          : i === 2
                            ? !!t.result
                            : i < steps.indexOf(t.phase));
                      const now =
                        active &&
                        !done &&
                        (pending ? i === 3 : t.phase === role);
                      return (
                        <div
                          key={role}
                          className={now ? "now" : done ? "done" : ""}
                        >
                          <Avatar role={role} />
                          <small>
                            {
                              [
                                "ANALYSIS",
                                "SOLUTION",
                                "VERIFICATION",
                                "APPROVAL",
                              ][i]
                            }
                          </small>
                          <h3>{name || "Unassigned"}</h3>
                          <p>
                            {
                              [
                                "Read the log and identify the issue.",
                                "Suggest a fix for the issue.",
                                "Check the facts and proposed fix.",
                                "Decide whether to save the report.",
                              ][i]
                            }
                          </p>
                          <b>
                            {done
                              ? "✓ Complete"
                              : now
                                ? t.status === "paused"
                                  ? "Paused"
                                  : pending
                                    ? "Your turn"
                                    : "Working…"
                                : !t
                                  ? ""
                                  : active
                                    ? "Waiting"
                                    : "Closed"}
                          </b>
                        </div>
                      );
                    })}
                  </div>
                  {t && (
                    <small>
                      Task {t.id} · {t.remaining} budget units left
                    </small>
                  )}
                  {t && (
                    <div className="buttons">
                      <button onClick={() => view("Network")}>
                        See signed messages →
                      </button>
                      <button onClick={() => view("Trust")}>
                        Trust changes
                      </button>
                    </div>
                  )}
                </section>
                {t && <Notes notes={t.notes} source={t.source} />}
              </div>
              <aside>
                <section>
                  <div className="split">
                    <h2>{t ? "Task activity" : "Your first run"}</h2>
                    <Activity size={19} />
                  </div>
                  {t ? (
                    <>
                      <p>Newest first · This task only</p>
                      <div className="feed" aria-live="polite">
                        {showEvents(current)}
                      </div>
                    </>
                  ) : (
                    <ol>
                      <li>Choose an incident and keep Standard mode.</li>
                      <li>
                        Run the task. Watch three agents pass their findings to
                        each other.
                      </li>
                      <li>
                        Review their answer within 3 minutes of starting.
                        Approve to save it in Reports.
                      </li>
                    </ol>
                  )}
                  <button className="link" onClick={() => view("Guardrails")}>
                    All validation events →
                  </button>
                </section>
              </aside>
            </div>
          </>
        ) : tab === "Guardrails" ? (
          <>
            <div className="stats">
              {Object.entries({
                "Total events": Object.values(counts).reduce(
                  (a, b) => a + b,
                  0,
                ),
                Allowed: counts.Allowed,
                Blocked: counts.Blocked,
                "Approval requests": counts.Pending,
                Suspensions: counts.Suspended,
              }).map(([k, n]) => (
                <div key={k}>
                  {k}
                  <strong>{n || 0}</strong>
                </div>
              ))}
            </div>
            <p>
              All-time totals include past requests, even after approval or
              expiry. Showing the latest 250 events.
            </p>
            <div className="layout">
              <section>
                <h2>Validation events</h2>
                <div className="buttons">
                  {["All", "Allowed", "Blocked", "Pending", "Suspended"].map(
                    (x) => (
                      <button
                        key={x}
                        className={filter === x ? "primary" : ""}
                        onClick={() => filterBy(x)}
                      >
                        {x}
                      </button>
                    ),
                  )}
                  <select
                    aria-label="Policy"
                    value={policy}
                    onChange={(e) => select(e.target.value)}
                  >
                    {[
                      "All policies",
                      ...new Set(events.map((e) => e.policy)),
                    ].map((x) => (
                      <option key={x}>{x}</option>
                    ))}
                  </select>
                </div>
                {showEvents(
                  events.filter(
                    (e) =>
                      (filter === "All" || filter === e.result) &&
                      (policy === "All policies" || policy === e.policy),
                  ),
                )}
              </section>
              <aside>
                <section>
                  <h2>Security alerts</h2>
                  {showEvents(alerts.slice(0, 5))}
                </section>
              </aside>
            </div>
          </>
        ) : tab === "Agents" ? (
          <>
            <Registration
              s={s}
              busy={!!active}
              action={action}
              view={view}
              compare={(issue, role) => {
                setCompare({ issue, role });
                view("Discovery");
              }}
            />
            <p>
              Agents start at 50 trust. The system selects available agents by
              role, specialty and trust. Suspending a participant cancels its
              active task.
            </p>
            <div className="cards">
              {Object.entries(s.agents).map(([a, p]) => (
                <section key={a}>
                  <Avatar role={p.role} />
                  <h2>
                    {a} · {p.role}
                  </h2>
                  <small>
                    {p.suspended
                      ? "Suspended"
                      : ["Decoy", "Ring", "Mask"].includes(a)
                        ? "Test agent"
                        : "Available for selection"}
                  </small>
                  <p>
                    {p.score}/100 trust · {p.wins} approved
                  </p>
                  <meter min="0" max="100" value={p.score} />
                  <p>
                    {p.specialty && (
                      <>
                        Specialty · {p.specialty}
                        <br />
                      </>
                    )}
                    Owner · {p.owner}
                    <br />
                    Tool · {p.tool}
                  </p>
                  <details>
                    <summary>Public key</summary>
                    {p.public}
                  </details>
                  <button
                    disabled={s.stopped}
                    onClick={() =>
                      action(p.suspended ? "restore" : "suspend", { agent: a })
                    }
                  >
                    {p.suspended ? "Restore" : "Suspend"}
                  </button>
                </section>
              ))}
            </div>
          </>
        ) : (
          <>
            {!s.reports.length && (
              <section>
                <h2>No saved reports yet</h2>
                <p>
                  {pending
                    ? "Review the current result above."
                    : "Only approved tasks appear here. Start a task and approve the result within 3 minutes."}
                </p>
                <button onClick={() => view("Incident desk")}>
                  Go to incident desk
                </button>
              </section>
            )}
            {[...s.reports].reverse().map((r) => (
              <section key={r.id}>
                <h2>{r.case ? r.case + " / " + r.mode : r.result.diagnosis}</h2>
                <p>
                  {r.saved && new Date(r.saved * 1000).toLocaleString()} ·{" "}
                  {r.id}
                </p>
                <Findings data={r.result} />
                {r.changes && <Graph changes={r.changes} />}
                {r.messages && (
                  <details>
                    <summary>
                      Signed conversation · {r.messages.length} messages
                    </summary>
                    <Conversation messages={r.messages} />
                  </details>
                )}
                {r.selections && (
                  <details>
                    <summary>Selection history</summary>
                    <Rounds rounds={r.selections} />
                  </details>
                )}
                {r.notes && (
                  <details>
                    <summary>Decision details · {r.source}</summary>
                    <Notes notes={r.notes} source={r.source} />
                  </details>
                )}
                {r.team && <p>{Object.values(r.team).join(" → ")}</p>}
              </section>
            ))}
          </>
        )}
        {tab !== "Guardrails" && alerts.length > 0 && (
          <footer role="status">
            Latest alert · {alerts[0].actor} · {alerts[0].reason} ·{" "}
            {new Date(alerts[0].at * 1000).toLocaleString()}{" "}
            <button className="link" onClick={() => view("Guardrails")}>
              Inspect alerts →
            </button>
          </footer>
        )}
      </main>
    </>
  );
}
function Findings({ data }: { data: Claim }) {
  return (
    <div className="facts">
      {[
        ["Sample log", data.evidence],
        ["Diagnosis", data.diagnosis],
        ["Recommended action", data.plan],
      ].map(([k, v]) => (
        <div key={k}>
          <small>{k}</small>
          <b>{v}</b>
        </div>
      ))}
    </div>
  );
}
function Avatar({ role }: { role: string }) {
  return (
    <div className={"avatar " + role} aria-hidden="true">
      {role === "operator" ? (
        <Users />
      ) : role === "guardian" ? (
        <ShieldCheck />
      ) : role === "analyst" ? (
        <ScanLine />
      ) : role === "resolver" ? (
        <Activity />
      ) : (
        <ShieldAlert />
      )}
    </div>
  );
}
createRoot(document.getElementById("root")!).render(<App />);

function Notes({ notes, source }: { notes?: string[][]; source?: string }) {
  return (
    <section>
      <h2>Why these decisions?</h2>
      <p>Resolver · {source || "Earlier run"}</p>
      {notes?.map(([actor, reason], i) => (
        <div className="note" key={i}>
          <b>{actor}</b>
          <span>{reason}</span>
        </div>
      ))}
    </section>
  );
}

function Network({ s }: { s: State }) {
  const t = s.task,
    links = t?.links || [];
  const positions: Record<string, number[]> = {};
  let rows = 0;
  ["analyst", "resolver", "guardian"].forEach((role, column) => {
    const names = Object.keys(s.agents).filter(
      (name) => s.agents[name].role === role && name !== "Decoy",
    );
    names.sort(
      (x, y) => Number(y === t?.team[role]) - Number(x === t?.team[role]),
    );
    names.forEach(
      (name, i) => (positions[name] = [100 + 275 * column, 103 + 96 * i]),
    );
    rows = Math.max(rows, names.length);
  });
  const labY = 81 + 96 * rows;
  ["Mask", "Decoy", "Ring"].forEach(
    (a, i) => (positions[a] = [100 + 275 * i, labY + 76]),
  );
  const [replay, setReplay] = useState(0);
  const [who, pick] = useState("");
  const selected = who || t?.team[t.phase] || "Atlas";
  const agent = s.agents[selected];
  return (
    <>
      <div className="layout">
        <section>
          <div className="split">
            <h2>
              {t
                ? t.case + " / " + t.mode + " · " + t.status
                : "Available agents"}
            </h2>
            <button
              disabled={!links.length}
              onClick={() => setReplay((n) => n + 1)}
            >
              Replay handoffs
            </button>
          </div>
          <p>
            Only accepted messages draw a line. Select an agent for its role and
            trust.
          </p>
          <div className="mapscroll">
            <svg
              className="map"
              viewBox={"0 0 750 " + (labY + 135)}
              aria-label="Agent communication diagram"
            >
              {["ANALYSIS", "RESOLUTION", "VERIFICATION"].map((name, i) => (
                <text className="lane" key={name} x={100 + 275 * i} y="33">
                  {name}
                </text>
              ))}
              <path
                d={"M25 " + labY + "H725"}
                stroke="#b3c6c6"
                strokeDasharray="5 5"
              />
              <text x="375" y={labY + 22} className="lane">
                LAB ACCOUNTS
              </text>
              {links.map(([a, b, label], i) => {
                const [x, y] = positions[a],
                  [u, v] = positions[b];
                const path =
                  "M" +
                  (x + 67) +
                  " " +
                  y +
                  " C" +
                  (x + 143) +
                  " " +
                  y +
                  " " +
                  (u - 143) +
                  " " +
                  v +
                  " " +
                  (u - 67) +
                  " " +
                  v;
                return (
                  <g key={t?.id + "-" + i + "-" + replay}>
                    <title>{a + " → " + b + " · " + label}</title>
                    <path
                      d={path}
                      fill="none"
                      stroke="#198375"
                      strokeWidth="2.5"
                    />
                    <path
                      d={path}
                      fill="none"
                      pathLength="100"
                      className={"pulse " + (replay ? "delay" + i : "")}
                    />
                    <path
                      d={"M" + (u - 75) + " " + (v - 5) + "l9 5 -9 5Z"}
                      fill="#126255"
                    />
                  </g>
                );
              })}
              {Object.entries(positions).map(([a, [x, y]]) => {
                const p = s.agents[a],
                  member = Object.values(t?.team || {}).includes(a),
                  on = t?.status === "running" && t.team[t.phase] === a;
                return (
                  <g
                    key={a}
                    className="node"
                    role="button"
                    aria-label={"Inspect " + a}
                    tabIndex={0}
                    onClick={() => pick(a)}
                    onKeyDown={(e) => {
                      if (e.key === "Enter" || e.key === " ") {
                        e.preventDefault();
                        pick(a);
                      }
                    }}
                    transform={"translate(" + x + " " + y + ")"}
                  >
                    <rect
                      x="-65"
                      y="-32"
                      width="130"
                      height="64"
                      rx="11"
                      fill={
                        p.suspended
                          ? "#ffe4db"
                          : on
                            ? "#fff1bd"
                            : member
                              ? "#d7f3e8"
                              : "white"
                      }
                      stroke={selected === a ? "#133d42" : "#b8ceca"}
                      strokeWidth={selected === a ? 3 : 1}
                    />
                    <text y="-3" fontSize="17" fontWeight="bold">
                      {a}
                    </text>
                    <text y="18" fontSize="13">
                      {p.suspended
                        ? "Suspended"
                        : on
                          ? "Working"
                          : p.score + " trust"}
                    </text>
                  </g>
                );
              })}
            </svg>
          </div>
          {t?.messages?.length ? (
            <Conversation messages={t.messages} />
          ) : links.length ? (
            links.map(([a, b, label], i) => (
              <div className="note" key={i}>
                <small>{label}</small>
                <b>
                  {a} → {b} · Signature verified
                </b>
              </div>
            ))
          ) : (
            <p>
              Run a task in Incident desk or Attack lab to see signed handoffs.
            </p>
          )}
        </section>
        <aside>
          <section>
            <Avatar role={agent.role} />
            <h2>
              {selected} · {agent.role}
            </h2>
            <p>
              {agent.suspended ? "Suspended" : agent.owner} · {agent.score}/100
              trust
            </p>
            <p>Permitted tool · {agent.tool}</p>
            <p>
              {agent.wins} approved · {agent.specialty || "General"}
            </p>
          </section>
          {t && <Notes notes={t.notes} source={t.source} />}
        </aside>
      </div>
    </>
  );
}
function Graph({ changes }: { changes: Change[] }) {
  return (
    <div className="chart">
      {changes.map(({ agent, before, after, reason }, i) => (
        <div key={i} className="chartrow">
          <div>
            <b>{agent}</b>
            <br />
            <small>{reason}</small>
          </div>
          <div className="rails">
            {[before, after].map((n, j) => (
              <div key={j}>
                <small>{j ? "After" : "Before"}</small>
                <svg viewBox="0 0 100 5" preserveAspectRatio="none">
                  <rect width="100" height="5" fill="#ecf0ef" />
                  <rect
                    width={n}
                    height="5"
                    fill={
                      !j ? "#9cabb6" : after < before ? "#b4412c" : "#187365"
                    }
                  />
                </svg>
                <b>{n}</b>
              </div>
            ))}
          </div>
          <strong className={after < before ? "loss" : ""}>
            {after > before ? "+" : ""}
            {after - before}
          </strong>
        </div>
      ))}
    </div>
  );
}
function Trust({ s }: { s: State }) {
  const history = [...(s.history || [])].reverse();
  const [task, choose] = useState("");
  const ids = [...new Set(history.map((x) => x.task))];
  const id = ids.includes(task) ? task : ids[0];
  const changes = history.filter((x) => x.task === id);
  return (
    <>
      <section>
        <div className="split">
          <h2>Trust before and after</h2>
          {id && (
            <label>
              Task
              <select value={id} onChange={(e) => choose(e.target.value)}>
                {ids.map((x, i) => (
                  <option key={x} value={x}>
                    {i === 0 ? "Latest · " : ""}
                    {x}
                  </option>
                ))}
              </select>
            </label>
          )}
        </div>
        <p>
          All scores use a 0–100 scale. Approved work adds up to 10 points.
          Confirmed lab violations deduct points immediately.
        </p>
        {id ? (
          <Graph changes={changes} />
        ) : (
          <p className="log">
            Approve a new report or run an attack to record the first change.
          </p>
        )}
      </section>
      <section>
        <h2>Recent changes</h2>
        <p>
          Up to 150 score changes recorded since this upgrade. Select a task to
          compare participants.
        </p>
        {history.map((x, i) => (
          <div className="history" key={i}>
            <button
              className="link"
              onClick={() => {
                choose(x.task);
                window.scrollTo(0, 0);
              }}
            >
              {x.task}
            </button>
            <b>{x.agent}</b>
            <span>{x.reason}</span>
            <b>
              {x.before} → {x.after}
            </b>
          </div>
        ))}
      </section>
    </>
  );
}
const attackers: Record<string, string> = {
  Impersonation: "Mask",
  "Fake reviews": "Ring",
  "Bad work": "Decoy",
};
function Lab({
  s,
  scene,
  choose,
  busy,
  modes,
  action,
  view,
}: {
  s: State;
  scene: string;
  choose: (x: string) => void;
  busy: boolean;
  modes: Record<string, string>;
  action: (op: string, args: Record<string, string>) => Promise<void>;
  view: (x: string) => void;
}) {
  const records = [...(s.incidents || [])].reverse();
  const t = s.task;
  return (
    <>
      <section>
        <div className="split">
          <div>
            <h2>Test one attack at a time</h2>
            <p>
              Use synthetic data only. Suspensions and trust changes persist
              across runs.
            </p>
          </div>
          <label>
            Lab incident
            <select
              value={scene}
              disabled={busy}
              onChange={(e) => choose(e.target.value)}
            >
              {s.cases.map((x) => (
                <option key={x}>{x}</option>
              ))}
            </select>
          </label>
        </div>
        <div className="lab">
          {s.attacks.map((mode) => {
            const name = attackers[mode],
              p = s.agents[name];
            return (
              <div key={mode}>
                <small>
                  {name} · {p.score}/100 trust ·{" "}
                  {p.suspended ? "Suspended" : "Ready"}
                </small>
                <h3>{mode}</h3>
                <p>{modes[mode]}</p>
                <button
                  className={p.suspended ? "" : "primary"}
                  disabled={busy || s.stopped}
                  onClick={() =>
                    p.suspended
                      ? action("restore", { agent: name })
                      : action("start", { case: scene, mode })
                  }
                >
                  {p.suspended
                    ? "Restore " + name
                    : "Run " + mode.toLowerCase()}
                </button>
              </div>
            );
          })}
        </div>
      </section>
      {t && (
        <section>
          <div className="split">
            <h2>
              {t.case} / {t.mode} · {t.status}
            </h2>
            <button onClick={() => view("Network")}>Watch network →</button>
          </div>
          <p>
            {Object.values(t.team).join(" → ")} · {t.source}
          </p>
          {t.mode !== "Standard" && !records.some((r) => r.task === t.id) && (
            <p>No confirmed attack recorded for this task yet.</p>
          )}
          {t.links
            ?.filter((l) => l[2] === "Retry")
            .map((l) => (
              <p className="success" key={l[1]}>
                Recovery · {l[0]} signed a fresh handoff to {l[1]}.
              </p>
            ))}
        </section>
      )}
      <h2>Confirmed lab incidents</h2>
      <p>
        Latest 60 detections since this upgrade. Restoring an agent keeps its
        reduced score.
      </p>
      {records.map((r) => (
        <section key={r.task}>
          <div className="split">
            <h2>
              {r.reason} · {r.case}
            </h2>
            <span className="tag Blocked">Blocked</span>
          </div>
          <p>
            {new Date(r.at * 1000).toLocaleString()} · {r.task}
          </p>
          <p>{modes[r.reason]}</p>
          <b>
            {r.policy} · {r.detail}
          </b>
          <p>{r.agent} was suspended during this run.</p>
          <Graph changes={[r]} />
        </section>
      ))}
    </>
  );
}

type Action = (op: string, fields: Record<string, string>) => Promise<void>;
type Navigate = (name: string) => void;
function Conversation({ messages }: { messages: Message[] }) {
  return (
    <div className="thread">
      <h3>Signed conversation</h3>
      <p>
        Rendered from accepted message fields. Blocked attempts stay in
        Guardrails.
      </p>
      {messages.map((m) => (
        <div className="bubble" key={m.reference}>
          <div className="split">
            <b>
              {m.sender} → {m.receiver}
            </b>
            <small>
              {m.label} · {new Date(m.at * 1000).toLocaleTimeString()}
            </small>
          </div>
          <p>
            I found “{m.payload.evidence}”. My diagnosis is{" "}
            {m.payload.diagnosis.toLowerCase()}.{" "}
            {m.payload.plan
              ? "I recommend the following step. " + m.payload.plan + "."
              : "Please suggest a solution."}
          </p>
          <details>
            <summary>Signature verified · View message fields</summary>
            <pre>{JSON.stringify(m.payload, null, 2)}</pre>
            <small>Message reference · {m.reference}</small>
          </details>
        </div>
      ))}
    </div>
  );
}
function Rounds({ rounds }: { rounds: Round[] }) {
  return (
    <div className="rounds">
      {rounds.map((r, i) => (
        <div key={i}>
          <h3>
            {r.role} · {r.winner || "No eligible agent"}
          </h3>
          {r.winner === "Decoy" ? (
            <p>
              Forced lab assignment to test bad work. Normal selection resumes
              after rejection.
            </p>
          ) : (
            r.rows.map((p) => (
              <div className="rankline" key={p.name}>
                <b>{p.name}</b>
                <div>
                  <meter min={0} max={125} value={p.eligible ? p.total : 0} />
                  <small>
                    {p.trust} trust + {p.bonus} specialty
                  </small>
                </div>
                <span>
                  {p.eligible ? p.total : "Suspended"}{" "}
                  {r.winner === p.name ? "✓" : ""}
                </span>
              </div>
            ))
          )}
        </div>
      ))}
    </div>
  );
}
function Discovery({
  s,
  current,
  initialRole,
}: {
  s: State;
  current: string;
  initialRole?: string;
}) {
  const [scene, setScene] = useState(current),
    [role, setRole] = useState(initialRole || "resolver");
  const rows = s.rankings[scene][role];
  return (
    <div className="layout">
      <section>
        <h2>Compare candidates</h2>
        <p>
          Switch incidents or roles to preview the next selection. The system
          chooses the highest eligible score automatically.
        </p>
        <div className="fields">
          <label>
            Compare incident
            <select value={scene} onChange={(e) => setScene(e.target.value)}>
              {s.cases.map((c) => (
                <option key={c}>{c}</option>
              ))}
            </select>
          </label>
          <label>
            Compare role
            <select value={role} onChange={(e) => setRole(e.target.value)}>
              {Object.keys(s.rankings[scene]).map((c) => (
                <option key={c}>{c}</option>
              ))}
            </select>
          </label>
        </div>
        <Rounds
          rounds={[
            { role, winner: rows.find((x) => x.eligible)?.name || "", rows },
          ]}
        />
        <p>
          ✓ Predicted winner · Trust contributes up to 100 points. A matching
          specialty adds 25 selection points without changing reputation.
          Earlier registration wins a tie. Lab identities are excluded.
        </p>
      </section>
      <aside>
        <section>
          <h2>Actual choices</h2>
          <p>
            {s.task
              ? s.task.case +
                " / " +
                s.task.mode +
                " · Scores at selection time"
              : "Run an investigation to capture the candidates."}
          </p>
          <Rounds rounds={s.task?.selections || []} />
        </section>
      </aside>
    </div>
  );
}
function Registration({
  compare,
  s,
  busy,
  action,
  view,
}: {
  s: State;
  busy: boolean;
  action: Action;
  view: Navigate;
  compare: (issue: string, role: string) => void;
}) {
  const [name, setName] = useState(""),
    [role, setRole] = useState("resolver"),
    [specialty, setSpecialty] = useState("CPU"),
    [submitted, send] = useState("");
  return (
    <section>
      <h2>Register a test agent</h2>
      <p>
        Choose a fictional name. The server assigns a test owner, signing key,
        role permissions and 50 trust. Up to 12 additional agents.
      </p>
      <div className="fields">
        <label>
          Agent name
          <input
            value={name}
            maxLength={12}
            onChange={(e) => {
              setName(e.target.value);
              send("");
            }}
            placeholder="Orion"
          />
        </label>
        <label>
          Agent role
          <select value={role} onChange={(e) => setRole(e.target.value)}>
            {["analyst", "resolver", "guardian"].map((x) => (
              <option key={x}>{x}</option>
            ))}
          </select>
        </label>
        <label>
          Specialty
          <select
            value={specialty}
            onChange={(e) => setSpecialty(e.target.value)}
          >
            {s.cases.map((x) => (
              <option key={x}>{x}</option>
            ))}
          </select>
        </label>
        <button
          className="primary"
          disabled={
            busy ||
            s.stopped ||
            !name.trim() ||
            Object.keys(s.agents).length >= 21
          }
          onClick={() => {
            const n = name.trim();
            send(Object.hasOwn(s.agents, n) ? "" : n);
            action("register", { name: n, role, specialty });
          }}
        >
          Register agent
        </button>
      </div>
      {busy && <p>Finish the current task before registering.</p>}
      {submitted && Object.hasOwn(s.agents, submitted) && (
        <div className="success" role="status">
          {submitted} registered.{" "}
          <button
            onClick={() =>
              compare(s.agents[submitted].specialty!, s.agents[submitted].role)
            }
          >
            Compare candidates →
          </button>
        </div>
      )}
    </section>
  );
}
