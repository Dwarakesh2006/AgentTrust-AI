# AgentTrust AI

**A trust-aware, guardrail-enforced AI agent network for synthetic IT incident investigation.**

AgentTrust AI is a multi-agent orchestration and security prototype built for **Dumroo Hackathon — Problem Statement 2: AI Agent Network**. It brings agent discovery, collaborative problem-solving, reputation scoring, security enforcement and human oversight together in one web dashboard.

Instead of giving agents unrestricted access to external systems, AgentTrust lets them investigate fictional incidents using controlled local evidence. A centralized backend validates each agent's allowed actions and messages before they are accepted.

> This is a sandboxed hackathon prototype, not a production security platform. All incident data, agent identities and attack exercises are synthetic.

![AgentTrust incident desk showing the task submission form and task activity](docs/screenshots/incident-desk.jpg)

## Table of contents

- [Problem and solution](#problem-and-solution)
- [Features](#features)
- [Architecture and workflow](#architecture-and-workflow)
- [Installation](#installation)
- [How to use AgentTrust](#how-to-use-agenttrust)
- [Attack simulations and trust scoring](#attack-simulations-and-trust-scoring)
- [Centralized guardrails](#centralized-guardrails)
- [Project structure](#project-structure)
- [Testing](#testing)
- [Deployment](#deployment)
- [Limitations](#limitations)

## Problem and solution

In collaborative AI systems, an agent may need to discover another agent, exchange information and decide whether it can trust the other agent's output. Without controls, a malicious agent may impersonate a trusted participant, manipulate its reputation or provide incorrect results.

AgentTrust addresses this problem through:

- Registered agent identities and predefined roles.
- Automatic partner discovery based on eligibility, reputation and specialty.
- A three-agent investigation with cryptographically signed handoffs.
- Backend validation against known synthetic evidence.
- Reputation updates only after verified collaboration or attributed lab violations.
- Operator review, suspension and a network-wide emergency stop.

The project demonstrates both successful cooperation and recovery from simulated attacks, without making real transactions or modifying external systems.

## Features

| Feature | Implementation |
| --- | --- |
| Agent registry | Named test identities, roles, public-key-backed messaging, specialties and reputation |
| Interactive discovery | Candidate rankings, eligibility, selected agents and selection rationale |
| Multi-agent collaboration | Analyst → Resolver → Guardian, followed by human review |
| Natural-language intake | Short English descriptions mapped to one of five fictional incident types |
| AI-assisted reasoning | Optional local Ollama inference; deterministic offline fallback |
| Live network view | Accepted handoffs, replay animation and readable signed conversation |
| Trust ledger | Before-and-after scores, changes and reasons |
| Attack lab | Impersonation, fake reviews and incorrect work exercises |
| Guardrails dashboard | Real backend validation events, blocks, approval requests and security alerts |
| Human oversight | Approve/reject reports, pause/resume/cancel, suspend/restore agents and stop the network |
| Reports | Locally saved verified evidence, diagnosis, recommendation and decision history |

## Architecture and workflow

```mermaid
flowchart TD
    H[Human operator] --> UI[React dashboard]
    UI --> API[FastAPI control API]
    API --> G[Central guardrails and orchestration]
    G --> D[Role and trust-based discovery]
    D --> A[Analyst: read synthetic evidence]
    A -->|Validated signed handoff| R[Resolver: choose recommendation]
    R -.->|Optional bounded local inference| O[Ollama on localhost]
    R -->|Validated signed handoff| V[Guardian: verify evidence and recommendation]
    V --> P{Human approval}
    P -->|Approve and revalidate| S[Save local report and update trust]
    P -->|Reject or cancel| X[Do not save report]
    G -->|Record decisions| L[(SQLite state and security events)]
    S --> L
    L --> UI
    G -->|Policy violation| B[Block, record reason and surface alert]
    B --> L
```

The guardrails run across the workflow, not only at intake or in an LLM prompt. The backend orchestrates these registered logical agents inside a single application process.

### Agent responsibilities

| Role | Example agents | Allowed tool | Responsibility |
| --- | --- | --- | --- |
| Analyst | Atlas, Iris | `read_fixture` | Read the assigned synthetic incident evidence and identify the issue |
| Resolver | Patch, Nova | `recommend` | Select an approved diagnostic recommendation; optionally consult Ollama |
| Guardian | Vera, Echo | `stage_report` | Verify evidence, diagnosis and plan, and request human approval before saving |

Mask, Ring and Decoy are dedicated attack-lab identities, excluded from normal discovery. The operator can also register up to 12 additional test agents with approved roles and specialties.

### Example: a CPU investigation

1. **Submit:** Select CPU or enter “The test server has high CPU usage.”
2. **Discover:** The backend ranks eligible analysts by trust and specialty, then selects a resolver and guardian as work progresses.
3. **Analyze:** The analyst reads the fixed evidence, `CPU usage 98%`, and identifies CPU saturation.
4. **Communicate:** Validated Ed25519-signed messages pass between the selected agents. The backend checks sender, receiver, assigned task, message age, nonce and payload.
5. **Recommend:** The resolver selects “Profile CPU-intensive workers,” optionally with help from a local model.
6. **Verify:** The guardian checks the evidence, diagnosis and recommendation against the authoritative fixture. An unsupported answer is blocked.
7. **Approve:** The operator reviews the verified recommendation and approves or rejects it.
8. **Record:** Approval saves the report locally, credits eligible participants and updates the trust ledger. No command is executed against a real server.

![Network view showing accepted agent handoffs and decision explanations](docs/screenshots/network.jpg)

*Recorded network view after a bad-work exercise recovered using the legitimate resolver.*

### Discovery and selection

Agents start with a reputation score of 50 (range 0–100). Candidates must have the correct assigned role and must not be suspended or reserved for an attack scenario. A matching incident specialty adds 25 **selection points**, not permanent trust. The highest eligible total wins; registry order breaks ties. The Discovery view shows both current candidate rankings and the choices actually made during a task.

![Discovery view showing resolver rankings and the actual choices](docs/screenshots/discovery.jpg)

## Installation

### Prerequisites

- Python 3.12 recommended (the recorded Windows setup also used Python 3.13).
- Git, if cloning the repository.
- A web browser.
- Internet access to download Python dependencies.
- **Optional:** Ollama for local LLM reasoning. Node.js is only required when rebuilding the frontend.

### 1. Download the project

Clone the GitHub repository:

```powershell
git clone https://github.com/Dwarakesh2006/AgentTrust-AI.git
cd AgentTrust-AI
```

Or extract the project ZIP and open a terminal in the folder containing `requirements.txt`, `backend/`, `frontend/` and `tests/`. If the repository contains an extra `AgentTrust/` directory, enter that directory first.

### 2. Install dependencies

On Windows PowerShell:

```powershell
python -m pip install -r requirements.txt
```

An isolated environment is recommended if you have other Python projects. To use one instead:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m backend.app
```

If you use the virtual environment command to start the server, skip the duplicate startup command below. On Linux/macOS, use `python3` if necessary; the virtual-environment interpreter is `.venv/bin/python`.

### 3. Start the application

```powershell
python -m backend.app
```

The server prints a temporary operator code and starts the application at:

**[http://127.0.0.1:8000](http://127.0.0.1:8000)**

1. Keep the terminal running.
2. Open the address in your browser.
3. Copy the *current* temporary operator code from the server terminal into the Operator access screen.
4. Enter the dashboard.

A new local code is generated on each server start. Do not share or commit it to GitHub. If the login fails, check that the code came from the currently running server and that there are no extra spaces.

The final package includes the built frontend in `frontend/dist/`, so there is no need to start a separate frontend server or install Node.js for normal use.

### 4. Optional: enable real local AI reasoning

AgentTrust also works without Ollama. Offline mode uses deterministic rules; it is not LLM inference.

To enable local AI inference, install [Ollama](https://ollama.com/download), open it and run:

```powershell
ollama list
ollama pull qwen2.5:0.5b
```

Only pull the model if it is not already installed. To check whether the Ollama service is listening:

```powershell
Invoke-RestMethod http://127.0.0.1:11434/api/tags
```

If it is not running, start the Ollama application or run `ollama serve` in another terminal. Restart AgentTrust so it can discover the installed model.

To exercise the real model across all five incident types:

```powershell
python -m tests.live_model
```

The check reports accepted local inferences and offline fallbacks separately. It exits with an error if no model inference is accepted. The resolver has no arbitrary tool execution access: it returns a bounded recommendation which must pass the backend evidence and schema checks. Unavailable, malformed or incorrect inference falls back to offline rules. The UI and saved report identify the actual reasoning source used.

### Optional: rebuild the frontend

Only needed after editing the frontend:

```powershell
cd frontend
npm ci
npm run build
cd ..
```

Restart the Python server to serve the updated build.

## How to use AgentTrust

### 1. Run your first task

- Open **Incident desk**.
- Select an incident type (CPU, Database, Memory, Disk or Network), or click **Describe an issue**.
- Choose **Standard** and click **Run task**.
- Watch the investigation progress, agent choices and task activity.
- Open **Network** to see accepted connections and exchanged structured messages.
- Review the pending report and approve it before the task deadline, or reject it.
- Open **Reports** and **Trust** to inspect the results.

Natural-language descriptions should concern exactly one fictional incident, in short plain English. They select a predefined fixture rather than supplying live diagnostic data.

| Incident | Synthetic evidence | Approved recommendation |
| --- | --- | --- |
| CPU | CPU usage 98% | Profile CPU-intensive workers |
| Database | SQL connection refused | Check database listener availability |
| Memory | Kernel OOM event | Inspect heap allocations |
| Disk | Volume full 100% | Review retention and capacity |
| Network | Gateway ping timed out | Inspect routing and gateway health |

![Saved CPU report with verified evidence, recommendation and trust updates](docs/screenshots/verified-report.jpg)

### 2. Explore the dashboard

| Page | What to inspect |
| --- | --- |
| Incident desk | Start a task, describe a problem, progress and operator approval |
| Network | Agent links, roles, accepted messages and decision explanations |
| Discovery | Candidate trust, specialty bonus and selections |
| Attack lab | Run controlled security exercises and view confirmed incidents |
| Trust | Compare reputation before and after a task |
| Guardrails | Filter real allowed, blocked, pending and suspended validation events |
| Agents | Inspect identities, register a test agent and suspend/restore agents |
| Reports | Review approved investigation results |

### 3. Register an agent

On the **Agents** page, enter a unique test name (3–12 letters or digits, beginning with a letter), choose an approved role and select a specialty. Register the agent when no task is active. Its initial trust is 50. The server manages the signing identity; the form does not install an independent executable or connect a remote agent.

![Agent registry and registration interface](docs/screenshots/agent-registration.jpg)

## Attack simulations and trust scoring

All attack examples are predefined, local and intentionally synthetic. No external service is attacked. Run one exercise at a time from **Attack lab**. Restore a suspended lab identity on the Agents page if you need to repeat its exercise.

| Scenario | Simulated behavior | Enforcement | Trust impact |
| --- | --- | --- | ---: |
| Impersonation (Mask) | Tries to send a message as the analyst | Rejects invalid Ed25519 signature and suspends the attributed lab identity | −30 |
| Fake reviews (Ring) | Attempts to gain trust through ineligible coordinated reviews | Rejects reviews without eligible verified participation and suspends Ring | −20 |
| Bad work (Decoy) | Proposes an unsupported recommendation | Blocks output inconsistent with the evidence; suspends Decoy and retries with an eligible resolver | −25 |
| Successful collaboration | Valid cooperation followed by operator approval | Saves verified report and rewards the completing participants | +10 each |

An individual task is limited to one retry. Reputation stays within 0–100; restoring an agent does not reset its lost reputation. Review eligibility and duplicate-review checks help prevent the specific tested reputation-manipulation scenarios. They are not a general Sybil-resistance guarantee.

![Attack lab records for fake reviews and impersonation](docs/screenshots/attack-simulations.jpg)

![Bad-work attack blocked with resolver recovery](docs/screenshots/bad-work.jpg)

![Trust dashboard comparing the scores before and after a recorded task](docs/screenshots/trust-ledger.jpg)

In the recorded run, Mask fell from 50 to 20, Ring from 50 to 30 and Decoy from 50 to 25. The trusted collaborators reached 90 after four approved investigations. The screenshots capture the real application during that run; counts and scores will differ on a fresh installation.

## Centralized guardrails

The engine applies deny-by-default checks to supported actions and records backend validation events. Invalid operations are blocked with a reason and surfaced in the operator dashboard. The attack-lab runner automatically suspends confirmed, attributed malicious test identities. The emergency **Kill switch** cancels the active task and prevents new execution until the network is re-enabled.

| Guardrail | Backend mechanism |
| --- | --- |
| Input | Strict operation fields and value types, bounded text and nesting, duplicate JSON key rejection, pattern-based malicious input and injection checks |
| Output | Strict Pydantic claim schema; exact comparison with the assigned evidence, diagnosis and approved plan |
| Behaviour | An active selected agent may act only within its assigned role and workflow stage |
| Permission | Operator API authentication; one explicit allowed tool per role; verified-review eligibility |
| Privacy | Screening for credential and personal-data patterns in supported payloads; raw natural-language input is not retained as a task description |
| Execution | One active task, 180-second task deadline, at most one retry, 24 charged steps and a 2,048-byte protocol budget; bounded API body and model response |
| Communication | Authorized routing, Ed25519 signatures, current task binding, 30-second freshness window and replay-nonce checks |
| Human approval | Explicit approval bound to the current task, with participant and report revalidation before saving |
| Sandbox | Read-only synthetic fixtures, fixed local capabilities; no tools for shell commands, public posts, payments or destructive external actions |
| Emergency | Attributed attack quarantine, operator suspension/restoration and network-level stop |

The execution budget is measured in serialized bytes for the offline protocol, not exact model tokens. Optional inference separately requests at most 80 generated tokens, a 1,024-token context and enforces a 15-second timeout and 16 KiB response limit.

![Guardrails dashboard with backend validation events and security alerts](docs/screenshots/guardrails.jpg)

*This screenshot from the recorded demonstration shows 88 events: 74 allowed, 7 blocked, 4 approval requests and 3 suspensions. These are recorded application events, not fixed dashboard placeholders.*

## Project structure

```text
AgentTrust/
├── backend/
│   ├── app.py          # FastAPI application, operator access and control API
│   ├── engine.py       # Task orchestration, trust, registry, persistence
│   ├── policy.py       # Central policy gate and signed-message validation
│   ├── intake.py       # Bounded natural-language incident classification
│   └── adviser.py      # Optional bounded Ollama inference
├── frontend/
│   ├── main.tsx        # React dashboard
│   ├── style.css       # Interface styles
│   ├── package.json
│   └── dist/           # Built frontend served by FastAPI
├── tests/
│   ├── test_guardrails.py
│   ├── test_adviser.py
│   ├── test_upgrade.py
│   ├── live_model.py
│   ├── browser_smoke.py
│   └── live_browser.py
├── docs/
│   └── screenshots/    # Screenshots captured from the working application
├── requirements.txt
└── README.md
```

**Technology stack:** Python, FastAPI, Uvicorn, Pydantic, SQLite, Ed25519 (cryptography), HTTPX, React, TypeScript, Vite and optional Ollama.

The app creates a local `local.sqlite` database for state, reports and audit events. Keep this runtime database, temporary operator codes and private credentials out of GitHub.

## Testing

From the project root, run the automated test suite:

```powershell
python -m pytest -q
```

The test files cover normal collaboration and backend controls including malicious inputs, invalid outputs, role and tool restrictions, privacy patterns, execution budgets, communication authenticity/replay, human approval, synthetic resources, suspensions and emergency stopping. Local-model tests exercise bounded and invalid responses using test transports; the separate optional live-model check requires a real local Ollama service.

```powershell
python -m tests.live_model
```

The recorded UI demonstrates all three attack scenarios and standard CPU collaboration. Run the suite on your installation before deployment; a passing test suite demonstrates only the behavior exercised by those tests, not protection against every possible attack.

## Deployment

AgentTrust serves the React frontend and Python API from one FastAPI service. For a temporary hosted demonstration, deploy the GitHub repository as a Python web service on Render. Keep the app access-controlled; it is not designed for public anonymous use.

### Render configuration

1. Push the project to GitHub, including `frontend/dist/`, `requirements.txt` and this README with its screenshots.
2. In Render, create a **Web Service**, connect the GitHub repository and select the Python runtime.
3. Configure the following:

| Field | Value |
| --- | --- |
| Branch | `main` (or your actual branch) |
| Root directory | Leave blank if `requirements.txt` is at the repository root; otherwise use its containing directory |
| Build command | `python -m pip install -r requirements.txt` |
| Instance | Suitable single-instance Python service for demonstration |

4. Generate a private operator code on your own computer:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

5. Add a Render environment variable named `OPERATOR_CODE` whose value is that generated string. Do not put it in the source code, README, screenshots or GitHub.
6. Use the following **start command** (one line):

```bash
python -c 'import os,uvicorn; from backend.app import create,Engine; key=os.environ["OPERATOR_CODE"].strip(); len(key)>=32 or exit("Set a longer OPERATOR_CODE"); uvicorn.run(create(Engine("local.sqlite"),key),host="0.0.0.0",port=int(os.environ["PORT"]),access_log=False)'
```

This uses the app factory directly so the service listens on the hosted port and uses the configured operator code. The ordinary local startup command instead binds to localhost and generates a new temporary code; it does not read `OPERATOR_CODE`.

7. Deploy and wait for the service to become healthy.
8. Open the generated HTTPS Render URL and enter the same operator code you set in the environment. Redeploy after changing it. Use the current deployed value, not a local server's temporary code.
9. Run Standard mode and all three attack tests again on the hosted service.

**Hosting notes:** The default hosted configuration uses offline rules unless a supported local model service is running inside the hosting environment and configured for the app. Ollama on your laptop is not accessible as the hosted server's localhost. Free hosting may sleep or lose its ephemeral SQLite data on restart/redeploy. Use one backend process; production deployment would require durable storage and substantially stronger access controls. This guide describes the configuration, not a confirmation that a particular public deployment succeeded.

## Limitations

- The network runs logical agents within one trusted backend, not independent untrusted code across machines. Backend allowlists and synthetic fixtures restrict available actions; there is no operating-system isolation for arbitrary agent programs.
- Prompt-injection and privacy screening are finite pattern checks. Unknown, encoded or obfuscated attacks and sensitive data outside those patterns are not guaranteed to be detected.
- Factual verification is exact comparison against five synthetic fixtures. The system does not verify unrestricted statements or external-world facts.
- The optional LLM selects from predefined recommendations. It may fail or provide incorrect suggestions; fallback is deterministic and restricted.
- Ed25519 signing keys are generated and held by the trusted server and rotate at restart; this is not a remote-agent certificate infrastructure.
- Trust scoring is a demonstration heuristic. It does not guarantee prevention of all collusion, reputation manipulation or repeated easy-task reward inflation.
- Automatic suspension uses known lab attribution. The system does not claim to identify or quarantine every unknown malicious agent autonomously.
- Security events are local SQLite records shown in the dashboard, not an immutable remote audit trail. Alerts are in-app, not email/SMS notifications.
- Operator authentication is a shared bearer code. There is no comprehensive production account management, rate limiting, distributed coordination or persistent cloud database configuration.
- A protocol deadline and inference bounds are not a full CPU/memory quota system. Tests cover defined cases; security against untested attacks is not claimed.

## Future scope

- Independently authenticated remote agents and isolated execution environments.
- Durable, tamper-evident audit storage and individual operator accounts.
- Stronger reputation-abuse defenses, expanded adversarial testing and improved resource isolation.
- Richer evidence sources and verification while preserving explicit permission and human control.

---

Built for Dumroo Hackathon — Problem Statement 2.
