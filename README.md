# Personal AI Operating System (Personal AI OS)

[![Tests](https://github.com/kiranjoyalwaye-cpu/personal-ai-os/actions/workflows/test.yml/badge.svg)](https://github.com/kiranjoyalwaye-cpu/personal-ai-os/actions/workflows/test.yml) [![MIT License](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

[Get started](#install-and-run) · [Contribute](CONTRIBUTING.md) · [Roadmap](ROADMAP.md) · [Security](SECURITY.md)

A local-first cognitive infrastructure kernel that externalizes memory, identity, goals, and reasoning from a stateless language model. The goal is an inspectable, governed personal AI system, not another chatbot.

![Personal AI OS desktop workspace: warm terracotta voice presence beside a cream focused artifact, with explicit microphone controls and text fallback](docs/images/desktop.jpg)

*Actual running Personal AI OS interface, captured in local mode with an empty demonstration workspace. Not a concept mockup.*

<details>
<summary>See the compact handheld interface</summary>

<img src="docs/images/compact.jpg" alt="Actual compact Personal AI OS interface with a vertical fold layout and voice controls" width="390">

</details>

**Want to contribute?** [Choose a beginner-friendly task](https://github.com/kiranjoyalwaye-cpu/personal-ai-os/issues?q=is%3Aopen+is%3Aissue+label%3A%22good+first+issue%22), or read the [contribution guide](CONTRIBUTING.md).


## What works in v1

| Module | Capability |
|---|---|
| Memory | Persistent records, importance and emotion scores, query-aware recall, explicit decay maintenance and deletion |
| Identity | Preferences, personality hints, long-term characteristics, and version history |
| Goals | Create, track progress, pause, complete, cancel and remove goals |
| Reasoning | Keyless offline context inspection or an explicitly selected stateless language model |
| Multi-agent control room | Six staged roles, individual or full pipeline runs, role outputs, execution metadata, memory references and run history |
| Governance | Owner pause/resume, persistent override, and approval/rejection of curator-proposed changes |
| Recovery | Manual/periodic checkpoints and rollback of memory, identity and goals |
| Audit | Append-only local records of state changes and agent decisions |
| Interfaces | CLI, REST API, and responsive browser dashboard |

```mermaid
flowchart LR
  Owner --> GUI[Dashboard / CLI]
  GUI --> Kernel
  Kernel <--> State[(Local JSON state)]
  Kernel --> Coordinator
  Coordinator --> Analyst --> Researcher --> Planner --> Critic --> Auditor --> Curator
  Curator --> Review{Owner review}
  Review -->|Approved| Kernel
  Review -->|Rejected| Audit
  Kernel --> Audit
  Kernel --> Snapshots
```

Agents are deliberately restricted: they cannot execute commands, invoke tools, change kernel state directly, or operate without the owner. In offline mode the pipeline runs deterministic role-specific logic, clearly labeled as such. Configure a compatible model for language-model reasoning; it is optional, and the kernel is usable without it. No model training or artificial consciousness is claimed.

## Install and run

Python 3.10+ is required.

```bash
git clone https://github.com/kiranjoyalwaye-cpu/personal-ai-os.git
cd personal-ai-os
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn gui.backend.server:app --host 127.0.0.1 --port 8000
```

On Windows PowerShell, activate with `.\.venv\Scripts\Activate.ps1` instead of `source`.

Open **http://127.0.0.1:8000/** for the voice-first ambient workspace, **http://127.0.0.1:8000/archive.html** for the detailed archive, and **http://127.0.0.1:8000/agents.html** for the multi-agent control room. The same server hosts the frontend and the API; no second web server is needed. API documentation is at **http://127.0.0.1:8000/docs**.

### The voice-first workspace

The home surface is a two-panel paper folio: voice presence on one side, one focused artifact on the other. On a handheld it folds into a vertical split with a crimson activity edge. It respects reduced-motion settings and supports touch/pointer swipes, arrow controls and keyboard browsing.

- Tap the microphone to speak. The browser's Speech Recognition API handles transcription and permission; browsers differ in support and may use an external speech service. No microphone or camera is automatically activated. Tap the mic indicator to mute immediately. **Type instead** is always available.
- Try “show goals”, “show memories”, “remember that I prefer morning study”, or “Goal: finish a project”. Explicit memory, goal and identity commands prepare pending changes; approve or dismiss them in the focus panel. No change is saved until approval.
- Choose a collection or swipe to browse one artifact at a time. The ambient workspace loads only the selected collection, in pages of up to 50 records, rather than loading your entire history on startup. Open local files in the folder picker, filter photos/media/documents and sort alphabetically or by modification date. Preview images, audio and video using browser-local object URLs; no file is uploaded or copied. This is a session preview shelf, not a filesystem manager.
- Preferences lets you explicitly enable a configured language model, opt into sharing saved context, and read replies aloud with browser speech synthesis. The model receives the current message and last turn if enabled; saved state is only included if separately approved. Unconfigured or unsupported models use local commands or display a recoverable error.
- Detailed storage editing, backups, audit and six-agent controls remain available in the Archive and Control room. They use the same warm palette without cluttering the main workspace.

### First run (no API key required)

1. Open the Archive to add a memory and a goal, or prepare them using the voice/text workspace.
2. Open the control room. Type `remember: I prefer morning study sessions` and run the full pipeline in offline mode.
3. Inspect the six role outputs and the curator's pending memory proposal.
4. Approve or reject the proposal. Only approving writes it to the memory engine.
5. Pause and resume the pipeline. Add a human override to pause it and retain a direction for the next run; resume explicitly.
6. Create a snapshot on the dashboard, change your state, then restore it if desired.

### CLI mode

Stop the dashboard before starting a CLI that writes to the same state directory. Run:

```bash
python -m ai_os.main
```

Commands: `/remember text`, `/identity trait`, `/goal text`, `/delete memory_id`, `/show memory`, `/show goals`, `/show identity`, `/snapshot`, `/rollback snapshot_id`, `/decay` (explicit confirmation), `/model request`, `/model-context request` (explicit context confirmation), and `/exit`. Plain text uses local offline reasoning.

### Optional language-model integration

Use an OpenAI-compatible chat completions endpoint. Configure credentials in your shell; do not commit them.

```bash
# Local inference server example; install/start a compatible server separately.
export PAIOS_MODEL_ENDPOINT="http://127.0.0.1:11434/v1/chat/completions"
export PAIOS_MODEL_NAME="your-installed-model"
# export PAIOS_MODEL_API_KEY="..." # only if your configured endpoint requires it
```

To use the default OpenAI endpoint instead, leave `PAIOS_MODEL_ENDPOINT` unset, and set `OPENAI_API_KEY` and optionally `PAIOS_MODEL_NAME`. A custom endpoint never receives the default OpenAI API key automatically. For non-loopback servers, HTTPS is required. Your provider must support the chat completions interface, and the curator requires JSON object responses. The actual model ID depends on your provider.

Start the dashboard after configuring the environment; select **Use configured language model** in the control room. Stored identity, goals and memories are withheld unless you explicitly select **Share saved context with model**. When enabled, the system sends bounded current traits, recent goals and query-ranked keyword recall rather than entire historical records. Ordinary conversation and explicit local commands do not run all six model stages; the full pipeline remains an explicit control-room action. Model stages use a socket timeout of at most 60 seconds and stop beginning new stages after a 120-second pipeline budget; a stalled provider is reported as an error, not hidden behind a mock response. The request, prior agent outputs and current override are sent for model-mode runs. A configured model can incur charges. There is no automatic model call during offline use. Provider errors appear in the control room rather than silently returning a mock response.

## Persistence and safety

- The default data directory is `~/.local/share/paios`; override with `PAIOS_STORAGE=/path/to/private/data`. If upgrading a previous checkout, select its existing `storage` directory explicitly to retain the old data. The repository no longer tracks runtime data.
- Memory, identity, goals, proposals, agent history and snapshots are local JSON files. Files are atomically replaced and in-process operations are serialized. Use a single application process per data directory. Do not run multiple writer processes, Uvicorn workers, or concurrent CLI instances against one directory.
- Files are private by default on POSIX; they are not encrypted. Keep the directory on protected storage. Back it up with the application stopped.
- Direct owner controls create/update/delete records immediately. Agent suggestions are allow-listed, validated and recorded pending explicit approval. Rejected proposals never apply domain changes.
- An override pauses execution before the next stage and is supplied to subsequent runs after resume. A model request already in flight cannot be interrupted; pause is checked between stages.
- Memory decay is explicit, not triggered silently by every query. Deletion affects active state; historical snapshots, audit and proposal/agent history may retain content. For complete erasure, review/remove those historical files as well, with the application stopped.
- Snapshot rollback restores the captured memory, identity, and goal state; audit history, overrides, and proposal history remain intact. All JSON files are individually atomic, but this is not a cross-file transactional database. Take backups for recovery from process/filesystem failure.
- The local dashboard restricts browser origins, host headers, and renders user/model text without interpreting HTML. This is a **single-user local service**; it has no account authentication. Do not expose it publicly, and do not bind on a network interface without adding an authentication and transport security layer.
- Execution metadata is visible (role, input counts, memory IDs, time); no hidden model chain-of-thought is exposed.

## Community and contributing

Personal AI OS welcomes contributors who care about local-first AI, human control, and accessible, thoughtful design. Start with the [contribution guide](CONTRIBUTING.md) and [architecture overview](docs/architecture.md), check the [roadmap](ROADMAP.md), or open a [structured issue](https://github.com/kiranjoyalwaye-cpu/personal-ai-os/issues/new/choose). First-time contributors are welcome.

- [Code of Conduct](CODE_OF_CONDUCT.md) describes our community standards.
- [Support](SUPPORT.md) explains how to get help.
- [Accessibility](ACCESSIBILITY.md) describes current support, known limitations, and how to report barriers.
- [Security Policy](SECURITY.md) explains how to report vulnerabilities safely.
- [Changelog](CHANGELOG.md) records notable changes.

## Tests and development

```bash
python -m pytest -q
python -m compileall -q ai_os multi_agent gui
```

The test suite covers memory and decay, goal and identity persistence, snapshots and restore, API endpoints, owner proposal review, pause/resume/override, model-context opt-in, and CLI execution with synthetic data. CI runs on Python 3.10–3.13. A live model provider requires its own credentials and configuration; the test suite uses a stub, so it never spends API credits.

Use the [synthetic performance benchmark](docs/performance.md) to measure initial workspace payload, memory paging and local recall without touching your own state or making model calls.

Architecture is intentionally modular: `ai_os/` contains the kernel; `multi_agent/` has roles, control state and coordination; `gui/backend/` exposes FastAPI routes; `gui/frontend/` holds the dashboard. Runtime state is not part of source control.

The CI browser-smoke job additionally launches the real UI in Chromium and exercises the archive, agent controls, voice-first conversation and proposal review, local media filtering, preferences, compact view, mocked microphone permission and text fallback. Real microphone/transcription behavior depends on the browser and its permission settings. To run it locally, install `playwright` and Chromium (`python -m playwright install chromium`), start a fresh dashboard with an empty temporary `PAIOS_STORAGE` on port 8765, and run `python scripts/browser_smoke.py`. Never run this synthetic-data test against your real state.

## License

Personal AI OS is available under the [MIT License](LICENSE). Copyright © 2026 Kiran Joy Pynadath. Contributions are welcome under the same license. Third-party dependencies remain subject to their respective licenses.

## Official source verification

Verify commit-addressed official source archives, SHA-256 fingerprints, and GitHub artifact attestations using the [provenance guide](docs/provenance.md). Provenance does not identify downstream users, prevent lawful MIT reuse, or introduce any tracking.
