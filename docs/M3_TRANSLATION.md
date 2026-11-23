# M3 local English ↔ Spanish translation

## Runtime contract

M3 translates final M2 transcripts only by default. `auto` uses ASR's detected language; a user-locked English or Spanish source wins over detection. Same-language, empty, and unsupported-language inputs produce typed skip events. The client shows committed source and translation together by utterance ID and exposes loading, error, latency, and target language.

Two process-shared model slots load independently:

| Direction | Model | Pinned Hugging Face commit |
|---|---|---|
| EN→ES | `Helsinki-NLP/opus-mt-en-es` | `5bc4493d463cf000c1f0b50f8d56886a392ed4ab` |
| ES→EN | `Helsinki-NLP/opus-mt-es-en` | `c96e2c5399ebfae4fc43d9669556b9afa74bb69d` |

Decoding uses greedy generation (`num_beams=1`), a 2,000-character input cap, 512 input tokens, and 512 output tokens. One translation runs process-wide at a time. The default timeout is 20 seconds. Configure cache and behavior with `VERBAFLOW_TRANSLATION_CACHE_DIR`, `VERBAFLOW_TRANSLATION_CONCURRENCY`, `VERBAFLOW_TRANSLATION_TIMEOUT_SECONDS`, `VERBAFLOW_TRANSLATION_MAX_INPUT_CHARS`, `VERBAFLOW_TRANSLATION_MAX_INPUT_TOKENS`, `VERBAFLOW_TRANSLATION_MAX_OUTPUT_TOKENS`, and `VERBAFLOW_PROVISIONAL_TRANSLATION`.

## Fixed evaluation

`verbaflow-translate-evaluate` obtains WMT13 through sacreBLEU, selects 25 indices without replacement using seed `20261108`, and reports corpus BLEU, chrF2, latency, throughput, failures, examples, model/config, and environment. WMT13 is cited by the runner as Bojar et al., *Findings of the 2013 Workshop on Statistical Machine Translation*. The test data is not committed.

```bash
cd backend
uv run verbaflow-translate-evaluate --direction en-es --count 25 --seed 20261108 --cache-dir .models
uv run verbaflow-translate-evaluate --direction es-en --count 25 --seed 20261108 --cache-dir .models
```

The subset is deliberately small for a local milestone smoke benchmark. BLEU/chrF reflect overlap with one reference and do not measure correctness, fluency, safety, or human-level quality. Cold model load is included in total throughput and the first sample but does not affect the reported median/p95 materially.

Manual review should include names, numbers, negation, ambiguity, and terminology. Observed examples preserve “444 days,” the list of countries, and several names, while errors include awkward idioms (“This is the culture I'm for”), literal wording, and an ES→EN lexical error (“obstaculizar” rendered as “Obstacle”). Speech-pipeline output also inherits ASR mistakes: Spanish `ingerimos` was recognized as `ingenimos` and translated as “engineer.”
