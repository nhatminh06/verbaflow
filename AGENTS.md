# AGENTS.md — VerbaFlow Repository Instructions

## Mission
Build a **local-first, privacy-conscious, near-real-time multilingual speech translation** app. Prioritize a working vertical slice, reproducible measurement, and understanding over framework count. This is **not** an autonomous agent or a chatbot project.

## Instruction precedence and task context
- Read `docs/ROADMAP.md` before making architectural decisions.
- For milestone delivery, follow `.agents/skills/verbaflow-milestone/SKILL.md` when available and explicitly invoked; otherwise read it directly.
- Implement **only the active milestone**. Respect the future interfaces but don't build future features early.
- If documents and existing code conflict, inspect the repository and report the discrepancy; do not silently rewrite functioning code.

## Engineering baseline
- Default environment: Linux, local development, Python 3.12+, `uv`, Node.js 20+ compatible LTS, TypeScript. Detect actual installed versions and adapt within supported ranges.
- Backend: FastAPI, Python, pytest, Ruff, type annotations. Frontend: React, Vite, TypeScript, Vitest, ESLint. Prefer simple direct code and minimal dependencies.
- API and protocol contracts must be typed, versioned, documented, and independently testable.
- Explicitly separate audio capture, transport, processing, inference adapters, translation, TTS, and evaluation modules.
- Use state machines for microphone and socket lifecycles; guarantee cleanup on error/unmount/disconnect.
- Use bounded queues and resource limits, report drops/errors visibly, and never block a browser audio callback on a network operation.
- Minimize privileged operations and external API dependencies. No paid services are required for M1.

## Privacy and security — mandatory
- Microphone permission is opt-in, user-triggered, and clearly visible.
- No raw audio files, transcripts, secrets, or user identifiers in logs by default.
- No retention, remote upload, analytics, tracking, or cloud service unless a later milestone explicitly adds it with user approval.
- Bind local development services to loopback interfaces. Validate WebSocket message shape and size, origin, protocol version, and session limits. Never trust client-provided metrics.
- Refuse automatic arbitrary shell execution or unsafe external tool calls.
- Never publish repository contents, push, deploy, change visibility, modify remotes, or overwrite unrelated files without authorization.

## Quality and evidentiary standards
- Every milestone requires offline-capable deterministic tests for core logic, plus manual steps for real mic/device behavior.
- Treat synthetic audio as synthetic; never imply real-world ASR/translation quality from synthetic-only fixtures.
- Report exact commands run, what passed, what failed or was skipped, and why.
- Do not fabricate screenshots, metrics, benchmark tables, provenance, or tool-use claims.
- Prefer ablations and baseline comparisons over unsupported claims of AI quality.
- Keep README, protocol contract, setup, troubleshooting, and milestone status current with code.

## Development commands expected once M1 scaffolding exists
Run from `backend/`:
- `uv sync --dev`
- `uv run pytest`
- `uv run ruff check .`

Run from `frontend/`:
- `npm ci` (after lockfile exists)
- `npm run test -- --run`
- `npm run lint`
- `npm run typecheck`
- `npm run build`

Run only commands actually configured by the implementation. If a command does not exist, create a useful script during M1 or document a justified alternative; never claim it passed.

## Codex workflow
1. Inventory the repo, installed tools, relevant configurations and existing work.
2. State a short implementation plan tied to acceptance gates.
3. Make the smallest coherent set of changes to complete the milestone.
4. Run lint, typecheck, tests, and build. Fix issues introduced by this milestone.
5. Write a milestone report including evidence, known limitations, and next-milestone handoff.
6. Stop once the milestone is complete. Don't proceed to a later one without explicit instruction.

## Ponytail and Graphify policy
- The user requested Ponytail and Graphify. Check whether **actual callable** tools/plugins/integrations with these exact names (or an unambiguously documented matching tool) are available in the current environment.
- If available, inspect their declared capabilities first and use each **only where applicable to M1**, without assuming what it does; record concrete output/citations/artifacts.
- If unavailable, do not invent functions or install arbitrary packages with the same name. Implement normally using local tools and record `unavailable` in the milestone report.
- Never let either integration become an undisclosed dependency for tests or app runtime. See the integrations section of `docs/ROADMAP.md`.

## Code review priorities
- Audio frame duration/encoding correctness and resampler continuity across browser render quanta.
- No memory growth from blocked network, bounded client buffering, WebSocket input validation.
- Stop/disconnect/error paths release microphone tracks, AudioContext, AudioWorkletNode, and sockets.
- Session messages must never masquerade as translation output before translation exists.
- Testability without microphone hardware or a model download.

## graphify

This project has a knowledge graph at graphify-out/ with god nodes, community structure, and cross-file relationships.

When the user types `/graphify`, use the installed graphify skill or instructions before doing anything else.

Rules:
- When graphify-out/graph.json exists, run `graphify query "<question>"` before your first grep, search or source-file read for a codebase question, and put this rule in every subagent prompt that explores code. Read raw files only for lines the graph or an earlier read already located. Use `graphify path "<A>" "<B>"` for relationships and `graphify explain "<concept>"` for focused concepts. These return a scoped subgraph, usually much smaller than GRAPH_REPORT.md or raw grep output.
- Dirty graphify-out/ files are expected after hooks or incremental updates; dirty graph files are not a reason to skip graphify. Only skip graphify if the task is about stale or incorrect graph output, or the user explicitly says not to use it.
- If graphify-out/wiki/index.md exists, use it for broad navigation instead of raw source browsing.
- Read graphify-out/GRAPH_REPORT.md only for broad architecture review or when query/path/explain do not surface enough context.
- After modifying code, run `graphify update .` to keep the graph current (AST-only, no API cost).
- A committed graphify-out/graph.json is rewritten whole on every build, so a large diff to it in a pull request is expected. Do not flag it as churn or suggest skipping the graph rebuild or its hooks.

## Project freeze maintenance invariants

VerbaFlow's supported scope is local, turn-based English↔Spanish microphone capture, ASR, optional glossary-assisted Marian translation, and Piper speech output. Preserve local inference, the versioned typed WebSocket contract, bounded queues and session limits, resource cleanup, deterministic initialization, and single-flight model loading. Do not upload microphone audio or persist recordings by default. Keep physical-device evidence separate from automation and replay timing separate from live latency; never invent evaluation or performance results. Respect software, model, dataset, and voice licenses. Add no unnecessary dependencies or post-freeze features without explicit authorization. Do not push, publish, deploy, or change visibility without approval. Use Ponytail and Graphify when callable and useful, and UI/UX Pro Max for approved frontend changes when available.
