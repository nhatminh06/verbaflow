# Models, datasets, dependencies, and distribution

This is an engineering inventory, not legal advice. Re-check upstream terms before any distribution.

| Asset | Pinned identity | Declared license / provenance | Distribution note |
|---|---|---|---|
| faster-whisper code | package 1.2.1; model repo revision `d90ca5f…` | MIT code; CTranslate2 Whisper model from Systran/Hugging Face | Preserve notices/model provenance. |
| Marian EN→ES | `5bc4493…` | Apache-2.0 model card | Preserve Apache notice/model card. |
| Marian ES→EN | `c96e2c5…` | Apache-2.0 model card | Preserve Apache notice/model card. |
| multilingual MiniLM | `bf3bf13…` | Apache-2.0 model card | Preserve notice/model card. |
| Piper runtime | package 1.8.0 | GPL-3.0-or-later; embeds eSpeak NG | A distributed combined application needs a concrete GPL compliance plan and qualified review. |
| Piper voice repository | `375a0fe…`; ONNX/config SHA-256 enforced | per-voice model cards | Files are downloaded, not committed. |
| `en_US-ljspeech-medium` | model/config `6f52a7…` / `141d61…` | official card: public-domain LJ Speech; trained from scratch | Replaces restricted Lessac lineage; retain model card/provenance. |
| `es_ES-carlfm-x_low` | model/config `d69677…` / `d9bdfa…` | official card: public-domain dataset; trained from scratch; dataset author also labels collection public domain | Adopted with provenance; x-low quality and author-asserted rights still merit human/legal review. |
| FLEURS fixtures | manifest URLs and SHA-256 | CC-BY-4.0 | Local ignored files; attribution required for public examples. |

Python and npm lockfiles enumerate exact resolved packages. `npm audit --omit=dev` found zero production vulnerabilities on 2026-11-08; the development tree reported 15 findings. Python package metadata is incomplete for some transitive packages and does not replace a license scanner/legal review.

## Candidate comparison

| Candidate | Dataset | Base ancestry | Decision |
|---|---|---|---|
| English Lessac medium | Lessac Blizzard research agreement | trained on restricted Lessac data | Rejected: non-transfer/noncommercial restrictions. |
| English LJSpeech medium | public-domain LJ Speech | trained from scratch | Adopted. |
| Spanish DaveFX medium | Nabu Casa CC0 Dave data | fine-tuned from Lessac medium | Rejected: inherited Lessac uncertainty. |
| Spanish Sharvard medium | CC BY 3.0 | fine-tuned from Lessac medium | Rejected for inherited lineage. |
| Spanish Daniela high | CC BY-SA 4.0 | fine-tuned from Lessac high | Rejected for inherited lineage and share-alike complexity. |
| Spanish MLS 10246/9972 low | MLS CC BY 4.0 | fine-tuned from U.S. English Ryan low | Not adopted: Ryan ancestry was not established. |
| Spanish ALD medium | nominally public-domain dataset | fine-tuned from DaveFX | Rejected: inherits DaveFX→Lessac. |
| Spanish Claude high | card says Apache-2.0 dataset | details delegated to external Space | Not adopted: ancestry insufficiently explicit. |
| Spanish CarlFM x-low | author/model card assert public domain | trained from scratch | Adopted; quality downgrade disclosed. |

Authoritative evidence: Piper [repository/license](https://github.com/OHF-Voice/piper1-gpl), [voice guidance](https://github.com/OHF-Voice/piper1-gpl/blob/main/docs/VOICES.md), [LJSpeech card](https://huggingface.co/rhasspy/piper-voices/blob/main/en/en_US/ljspeech/medium/MODEL_CARD), [LJ Speech dataset](https://keithito.com/LJ-Speech-Dataset/), [CarlFM card](https://huggingface.co/rhasspy/piper-voices/blob/main/es/es_ES/carlfm/x_low/MODEL_CARD), and [CarlFM dataset declaration](https://github.com/carlfm01/my-speech-datasets).

## Distribution decision

**NOT READY.** The restricted voice lineage was removed, but that is not definitive legal clearance. Before distribution, decide the source/binary/container format; satisfy applicable GPL source, license, notice, installation-information, and corresponding-source obligations; inventory transitive licenses; retain voice/dataset provenance; complete manual device/accessibility checks; and obtain qualified review.
