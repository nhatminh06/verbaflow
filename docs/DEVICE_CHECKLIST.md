# Physical-device release checklist

Record browser/OS, microphone, speaker/headphones, ambient conditions, and tester. Do not convert synthetic replay into a device pass.

- [ ] Chrome: first permission grant, denial/retry, permission revocation/restoration, missing microphone, English→Spanish, Spanish→English.
- [ ] Safari and Firefox: same checks, including AudioWorklet startup.
- [ ] Built-in and USB/Bluetooth microphone: correct levels, no stuck recording indicator.
- [ ] Speaker and headphones: audible translated output, mute, volume, stop, interruption.
- [ ] Speak during playback: half-duplex blocks feedback/upload as designed.
- [ ] Refresh, close tab, navigate away, and disconnect backend: tracks/context/socket release.
- [ ] Remove/reconnect microphone and sleep/wake: actionable recovery without duplicate sessions.
- [ ] Two tabs reach the cap; closing one releases capacity.
- [ ] 320/390 px portrait and phone landscape: readable controls, captions, glossary, diagnostics.
- [ ] VoiceOver/NVDA keyboard flow and live updates are understandable and not noisy.
- [ ] Capture a consented success/failure demo; exclude private speech and identifiers.

Current result: **PARTIAL**. The tester confirmed two native Chrome physical-microphone and audible-output scenarios. On the first Stop test, audio continued after Stop while restart worked; after the cancellation fix and browser refresh, the tester confirmed prompt stop, no resumed audio, and a working next session. Safari, VoiceOver, and other hardware checks remain unverified. A full pass requires every applicable item with evidence and no critical defect.

2026-11-22 physical acceptance preflight: backend and frontend are healthy on loopback. The user confirmed that native Chrome real-mic English→Spanish and Spanish→English produced text and audible speech. These two narrow scenarios are PASS by tester report. The first explicit Stop attempt failed because audio continued; restart worked. After the fix, the physical Stop/restart retest passed. Native Safari and VoiceOver were not completed; Firefox is not installed. Computer-use access to Safari was denied, and no OS or browser permission was changed.

Automated Chrome 157 qualification on 2026-11-22 already covered fake microphone permission, both fixture-driven language directions through real local ASR/Marian/Piper and browser playback start, Stop during playback, restart, responsive layout, keyboard traversal, and a simulated permission denial. These do **not** need to be repeated merely for automation evidence. The rows below remain necessary to establish actual microphone capture, audible and intelligible speaker output, OS permission changes, native Safari/Firefox behavior, VoiceOver, and hardware recovery. Record these as manual observations; leave other checks UNVERIFIED until performed.

## Exact Mac procedure

Start the backend in Terminal 1:

```bash
cd backend
uv sync --locked --dev
uv run verbaflow-prepare-models
uv run uvicorn verbaflow_api.main:app --host 127.0.0.1 --port 8000
```

Preparation must exit 0 and report `ready` for ASR, embeddings, both translation directions, `tts_en`, and `tts_es`. On failure save the full JSON and backend output.

Start the frontend in Terminal 2:

```bash
cd frontend
npm ci
npm run dev -- --host 127.0.0.1
```

Open `http://127.0.0.1:5173`. Keep both terminals plus browser DevTools Console and Network visible. For every row record `PASS` or `FAIL`; synthetic replay cannot fill these fields.

| # | Action | Expected observation | Result / diagnostic evidence on failure |
|---:|---|---|---|
| 1 | In Chrome choose English→Spanish, click **Start microphone**, and grant permission. | Recording indicator appears, state becomes recording, level responds, and network stays loopback-only. | ___; screenshot, Console, WS frames, backend log. |
| 2 | Say “Hello, how are you today?”, “I have a meeting at three in the afternoon”, and “Please restart the computer and check the network connection”; pause after each. | Final English and semantically appropriate Spanish translation for each, plus audible `es_ES-carlfm-x_low` speech. Exact wording may vary. | ___; record texts, voice ID/sample rate, pronunciation, diagnostics. |
| 3 | Choose Spanish→English and say “Hola, cómo estás hoy?”, “Tengo una reunión a las tres de la tarde”, and “Por favor, reinicia la computadora y verifica la conexión de red”; pause after each. | Final Spanish and semantically appropriate English translation for each, plus audible `en_US-ljspeech-medium` speech. | ___; capture the same evidence. |
| 4 | Speak while translated audio is playing and watch frame count. | Playback is audible; mic uplink/frame count pauses during TTS and resumes afterward. | ___; capture before/during/after diagnostics and WS frames. |
| 5 | During audible output use stop, mute, and volume. | Audio stops promptly; no stale replay; committed text remains; mute/volume work. | ___; record stop delay, Console, diagnostics. |
| 6 | Stop the session, confirm the mic indicator clears, then start/stop twice rapidly. | Track/socket/context release each time; no duplicate audio, stuck indicator, capacity error, or growing queue. | ___; OS indicator, WS close codes, backend session log. |
| 7 | Deny mic in site settings, reload/start, revoke an earlier grant, then restore Allow and retry. Also select a missing/disconnected input if available. | Actionable permission/device message and usable retry; recovery starts one clean session. | ___; permission panel, error UI, Console, Network. |
| 8 | Refresh/close the tab while recording; optionally unplug/reconnect an external mic. | Recording indicator clears, backend releases capacity, and reopening starts normally. | ___; OS indicator and backend disconnect/next-start evidence. |
| 9 | Repeat 1–8 in Safari; use Safari Settings → Websites → Microphone for permission recovery. | Same behavior without AudioWorklet failure. | ___; Safari/version, Web Inspector Console/Network. |
| 10 | Install/current Firefox if desired and repeat 1–8 using its address-bar permission control. | Same behavior without unsupported API or permission dead end. | ___; Firefox/version, Console/Network. |
| 11 | Chrome DevTools device toolbar: test 375/768/1440 px and 320 px portrait plus landscape at 200% zoom. | No horizontal page scroll, clipped control, overlap, or inaccessible glossary/diagnostics. | ___; screenshots and offending element. |
| 12 | Press Command-F5 for VoiceOver; use Control-Option-Right/Left and Control-Option-Space without a mouse through all controls and updates. | Understandable names/states, visible ordered focus, no trap, and transcript updates do not continuously interrupt speech. | ___; record spoken labels/focus order and screen recording on failure. |

Also record headphones versus speakers, feedback/echo, clipping, delay, pronunciation, and naturalness. Device/accessibility PASS requires every applicable row with no critical defect.
