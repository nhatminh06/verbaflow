# Development integration evidence

These tools are development-only. None is required by application runtime, tests, or builds.

| Integration | Availability and provenance | M4 use | Evidence/artifact |
|---|---|---|---|
| Ponytail | Official `DietrichGebert/ponytail`, commit `96608e…`; Codex plugin 5.3.3 installed and enabled | Read its coding and review skills; applied smallest-complete-change guidance and reviewed connected M4 code | `codex plugin list`; installed user plugin. Hooks were inspected before installation and require a trusted `/hooks` session/restart for hook injection. |
| Graphify | Official `denizakdemir/graphify`, commit `6c8002…`; `graphify` 0.9.104 installed as a uv tool | Extracted code-only graph, clustered communities, generated god nodes, queried translation→TTS→socket and frontend resource ownership; updated after implementation | Ignored local `graphify-out/`; project skill/hooks in `.codex/`; final update contained 955 nodes, 2,133 edges, 69 communities. |
| UI/UX Pro Max | Official `nextlevelbuilder/ui-ux-pro-max-skill`, commit `4f2db…`; project skill installed at `.agents/skills/ui-ux-pro-max` | Queried local design system, audio playback/accessibility, and React lifecycle guidance | Preserved existing dark/green identity; added semantic controls, visible live status, focusable native controls, responsive layout, and cleanup. The live CLI rejected documented `--dry-run`, so only its official skill bundle was installed. |

Graphify’s first extraction reported 97 code files, 13 documentation files skipped by `--code-only`, 40 unsupported config/data files, and warned that the graph was incomplete. Final `graphify update .` rebuilt after JS/TS inputs changed and warned that 41 of 160 files were unsupported. It is navigational evidence, not proof of runtime correctness. A focused call query connected `TtsCoordinator` to `audio_socket`, `build_router`, `create_app`, flush/close boundaries, and the full-turn/timeout/multi-final tests.

Ponytail review is reported in the milestone status. No code or repository content was published by these integrations.

## M5 usage

- Graphify was refreshed after M5 and rebuilt 1,082 nodes, 2,560 edges, and 66 communities. Its focused glossary→translation→TTS query confirmed `TerminologyRetriever` and `TranslationCoordinator` remain upstream of `TtsCoordinator`; it also warned that 42 unsupported files are absent, so the graph is navigation rather than validation.
- UI/UX Pro Max searches covered compact terminology editors, inline validation, keyboard/focus behavior, responsive tables, labels, feedback, and React state. The implementation retained the established dark/green UI and used native labeled controls, visible focus, errors, empty states, and a responsive dense list.
- Ponytail’s coding and connected-review instructions were applied to storage, retrieval, coordinator, routes, UI, tests, and protocol. The review favored bounded in-memory cosine lookup and conservative alternative normalization; no extra vector service, constrained decoder, or prompt framework was introduced.

## M6 usage

- Graphify’s pre-change query traced `AsrCoordinator` task ownership through `TranslationCoordinator`, final-only `TtsCoordinator`, frontend reducers, playback gating, and cleanup. The post-change refresh rebuilt 1,110 nodes, 2,618 edges, and 69 communities; 43 unsupported files were explicitly absent from the graph.
- UI/UX Pro Max searches covered contextual live updates, screen-reader-safe status, cancellable rapid state changes, semantic compact controls, React reducer state, and measured-before-optimized rendering. M6 uses restrained weight/labels rather than a three-color scheme and does not announce every partial through a new live region.
- Ponytail kept scheduling inside the existing one-task coordinators and used a small deterministic stabilizer. Connected review found no need for a queue, worker service, adaptive-controller abstraction, new model, or target-prefix algorithm. The native-thread cancellation and small evaluation sample limitations remain explicit.

## M7 usage

- Graphify's pre-change query mapped the ASR→translation→TTS→socket path on the existing 1,110-node graph. After M7, `uvx --from graphifyy graphify update .` incrementally re-extracted 34 changed files and rebuilt 1,137 nodes, 2,724 edges, and 65 communities. A focused post-change query connected `TtsCoordinator.warmup`, its semaphore and cancellation tests, `PipelineTrace`, the benchmark/fetch tools, `useAudioSession`, and the frontend formatter/test. Graphify warned that 43 of 197 files are unsupported and absent; the graph is navigation evidence, not runtime proof.
- UI/UX Pro Max searches covered measured/unavailable/loading diagnostics and screen-reader update rates. M7 uses a collapsed native `details`, stable layout, exact “Not measured this session” fallback, tabular numbers, and no new live region that would announce every trace.
- Ponytail coding and connected-review guidance kept the latency change to an optional load method plus the existing coordinator/semaphore. Review covered task cancellation, native-thread limits, queue ownership, bounded latest-per-stage frontend state, privacy-safe fields, benchmark provenance, and connected tests. It found no justification for a telemetry service, database, new queue, alternate model, or broad dependency migration.

## M8 usage

- Graphify queried the installed 1,137-node project graph before source navigation, locating model/config, glossary, microphone-error, application, and protocol relationships. The installed binary was used directly; a rejected `uvx` launcher was not counted as tool use. The graph was refreshed after release changes and remains navigation evidence, not runtime proof.
- UI/UX Pro Max searches covered contextual live status, focus visibility, target size, responsive long text, and accessible audio/error controls. These findings drove the exact-width Chrome checks, contrast correction, responsive glossary/control rules, and actionable permission recovery.
- Ponytail full mode scoped changes to existing middleware, settings, model adapters, CSS/components, and documentation. It avoided a rate-limit service, packaging layer, CI provider, alternate model family, forced dependency migration, or publication workflow.
