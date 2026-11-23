# M5 terminology-aware retrieval

VerbaFlow stores user-created glossaries locally in SQLite and snapshots the selected glossary and revision when a WebSocket session starts. Later edits cannot silently change an in-flight session. No glossary text, translation, embedding, or audio is uploaded or remotely retained.

## Design

- Directional English/Spanish entries contain a preferred translation, target alternatives, example context, disambiguation note, case sensitivity, and enabled state. Duplicate directional terms are rejected.
- Import/export is atomic JSON or CSV, limited to 1 MB and 2,000 entries. Unknown fields are rejected, SQL is parameterized, and CSV export neutralizes spreadsheet formulas.
- Exact retrieval uses Unicode NFC and word boundaries; longest non-overlapping phrase wins.
- Semantic retrieval uses pinned `paraphrase-multilingual-MiniLM-L12-v2` revision `bf3bf13…`, normalized cosine similarity, threshold 0.72, top 5, and a revision-keyed cache. The small bounded corpus does not justify a vector-database dependency.
- Marian always produces the baseline first. VerbaFlow changes it only when the preferred term is already present or a user-declared target alternative can safely be replaced at a word boundary. Otherwise it emits explicit fallback evidence. Glossary text is data, never executable instructions or a prompt.

## Reproduce

```bash
cd backend
uv sync --dev
uv run pytest -q
uv run ruff check .
uv run verbaflow-terminology-evaluate --output evaluation/m5_results.json

cd ../frontend
npm ci
npm run test -- --run
npm run lint
npm run typecheck
npm run build
```

The evaluator uses 12 hand-authored held-out robotics sentences (six per direction), including exact matches, paraphrases, and no-match controls. It runs the same pinned Marian adapters for all modes. This is a small engineering regression corpus, not a general translation-quality claim.

## Measured ablation (2026-11-08, macOS arm64 CPU)

| Mode | BLEU | chrF | precision | recall | preferred present | median latency |
|---|---:|---:|---:|---:|---:|---:|
| baseline | 48.90 | 65.88 | n/a | 0.00 | n/a | 48.33 ms |
| exact | 60.87 | 74.92 | 1.00 | 0.80 | 0.875 | 45.78 ms |
| semantic | 50.63 | 66.49 | 1.00 | 0.30 | 1.00 | 59.71 ms |
| hybrid | 60.87 | 74.92 | 1.00 | 0.80 | 0.875 | 58.20 ms |

Raw evidence is in `backend/evaluation/m5_results.json`. Peak RSS was 1,994,604,544 macOS `ru_maxrss` bytes. Cold Marian loads were 25.57 s and 60.30 s; medians are warm-dominated. Semantic-only retrieved just 30% of expected items and hybrid added latency without beating exact retrieval. “robot arm” and “teach pendant” were safely normalized. Spanish `efector final` produced unapproved `final effector`, so the baseline was preserved and flagged rather than guessed.

## Manual browser check

1. Start both services on loopback; create or import `backend/evaluation/m5_demo_glossary.json`.
2. Add/edit/delete an entry, reload to confirm persistence, and export JSON and CSV.
3. Select the glossary, enable terminology, choose exact, and start a session.
4. Speak “Inspect the robot arm”; confirm final text shows glossary revision and evidence.
5. Edit during the session; confirm its revision stays fixed. Restart and confirm the new revision.
6. Disable terminology and confirm baseline Marian translation still works.

The data/UI/API/model paths were automated, but physical technical microphone playback was impossible here (no audio devices or browser controller). It remains unverified, not replaced by synthetic evidence.
