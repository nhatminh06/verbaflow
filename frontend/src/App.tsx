import { useState } from 'react'
import { Metric } from './components/Metric'
import { GlossaryPanel } from './glossary/GlossaryPanel'
import { useAudioSession } from './hooks/useAudioSession'
import { formatPipelineTrace } from './diagnostics/trace'
import type { Language, RetrievalMode, TargetLanguage } from './types/protocol'
import './styles.css'
import './styles-m4.css'
import './styles-m5.css'
import './styles-m6.css'

function formatDuration(milliseconds: number): string {
  const seconds = Math.floor(milliseconds / 1000)
  return `${String(Math.floor(seconds / 60)).padStart(2, '0')}:${String(seconds % 60).padStart(2, '0')}`
}

export default function App() {
  const { state, error, metrics, transcription, translation, playback, traces, start, stop, clearTranscripts, replay, pausePlayback, resumePlayback, interruptPlayback, setMuted, setVolume } = useAudioSession()
  const [language, setLanguage] = useState<Language>('auto')
  const [targetLanguage, setTargetLanguage] = useState<TargetLanguage>('es')
  const [glossaryId, setGlossaryId] = useState('')
  const [terminology, setTerminology] = useState(false)
  const [retrievalMode, setRetrievalMode] = useState<RetrievalMode>('hybrid')
  const [provisionalTranslation, setProvisionalTranslation] = useState(false)
  const active = ['requesting-permission', 'connecting', 'recording'].includes(state)
  return <main>
    <header><div className="brand"><span className="brand-mark">V</span><span>VerbaFlow <small>LAB / M08 RC</small></span></div><span className="local-badge">● LOCAL STREAMING PIPELINE</span></header>
    <section className="hero">
      <p className="eyebrow">BIDIRECTIONAL ENGLISH ↔ SPANISH TRANSLATION</p>
      <h1>Speak locally.<br/><em>Read the paired result.</em></h1>
      <p className="lede">Audio, transcription, translation, and synthesized playback remain local. Final translations are spoken once; microphone uplink pauses while playback is active.</p>
      <div className="controls">
        <label className="language-control"><span>Recognition language</span><select value={language} onChange={(event) => setLanguage(event.target.value as Language)} disabled={active}><option value="auto">Auto</option><option value="en">English</option><option value="es">Spanish</option></select></label>
        <label className="language-control"><span>Translate to</span><select value={targetLanguage} onChange={(event) => setTargetLanguage(event.target.value as TargetLanguage)} disabled={active}><option value="es">Spanish</option><option value="en">English</option></select></label>
        <label className="language-control"><span>Terminology</span><select value={retrievalMode} onChange={(event) => setRetrievalMode(event.target.value as RetrievalMode)} disabled={active || !terminology}><option value="exact">Exact</option><option value="semantic">Semantic</option><option value="hybrid">Hybrid</option></select></label>
        <label className="terminology-toggle"><input type="checkbox" checked={terminology} disabled={active || !glossaryId} onChange={(event) => setTerminology(event.target.checked)}/>Assist terms</label>
        <label className="terminology-toggle"><input type="checkbox" checked={provisionalTranslation} disabled={active} onChange={(event) => setProvisionalTranslation(event.target.checked)}/>Early translation</label>
        <button className="primary" onClick={() => void start(language, targetLanguage, terminology, glossaryId, retrievalMode, provisionalTranslation)} disabled={active || state === 'stopping'}>Start microphone</button>
        <button className="secondary" onClick={() => void stop()} disabled={!active}>Stop</button>
        <div className="session-state"><span className={`state-dot ${state}`}/><span><small>SESSION STATE</small>{state.replaceAll('-', ' ')}</span></div>
      </div>
      <p className="status" role="status" aria-live="polite">{error || `Microphone: ${state === 'recording' ? 'capturing' : state}. Socket: ${state === 'recording' ? 'connected' : state === 'connecting' ? 'connecting' : 'not active'}.`}</p>
      <p className="setup-note">Models load locally on first use. Prepare them before an offline demo; see the README.</p>
    </section>
    <section className="transcript-card" aria-label="Live transcription">
      <div className="card-heading"><div><p className="eyebrow">LOCAL WHISPER + MARIAN</p><h2>Source and translation</h2></div><div className="transcript-actions"><span className={`model-pill ${transcription.model}`}>ASR {transcription.model.toUpperCase()}</span><span className={`model-pill ${translation.model}`}>MT {translation.model.toUpperCase()}</span><button className="text-button" onClick={clearTranscripts} disabled={transcription.finals.length === 0 && !transcription.partial}>Clear</button></div></div>
      {transcription.error && <p className="asr-error" role="alert">ASR unavailable: {transcription.error}</p>}
      {translation.error && <p className="asr-error" role="alert">Translation unavailable: {translation.error}</p>}
      <div className="transcript-history">
        {transcription.finals.length === 0 && !transcription.partial && <p className="empty-transcript">Finalized utterances appear here after local inference.</p>}
        {transcription.finals.map((item) => { const translated = translation.finals[item.utterance_id]; const terms = translated?.terminology ?? []; return <article className="final-transcript" key={item.utterance_id}><time>{formatDuration(item.start_ms)}–{formatDuration(item.end_ms)}</time><p>{item.text || <span className="empty-result">No speech recognized</span>}</p><small>{item.language.toUpperCase()} SOURCE • FINAL • {item.inference_latency_ms} ms</small><p className="translation-result">{translated?.text ?? (item.text ? 'Translation pending…' : 'Translation skipped')}</p>{translated && <><small>{translated.target_language.toUpperCase()} TRANSLATION • FINAL • {translated.inference_latency_ms} ms</small>{terms.length > 0 && <details className="term-evidence"><summary>{translated.terminology_applied ? 'Terminology applied' : 'Terminology fallback'} · {translated.retrieval_latency_ms ?? 0} ms</summary>{terms.map((term) => <p key={term.entry_id}><strong>{term.source_term}</strong> → {term.preferred_translation} · {term.method} · {term.applied ? 'preserved' : term.reason}</p>)}</details>}<button className="replay-button" onClick={() => void replay(item.utterance_id)}>Replay speech</button></>}</article> })}
        {transcription.partial && <article className="partial-transcript"><time>{formatDuration(transcription.partial.start_ms)}</time><p><span className="stable-prefix">{transcription.partial.stable_text}</span>{transcription.partial.stable_text && transcription.partial.provisional_text ? ' ' : ''}<span>{transcription.partial.provisional_text ?? transcription.partial.text ?? 'Listening…'}</span></p><small>{transcription.partial.stable_text ? 'DISPLAY-STABLE PREFIX + PROVISIONAL SUFFIX' : 'PROVISIONAL'} • REV {transcription.partial.revision}</small>{translation.partial?.utterance_id === transcription.partial.utterance_id && <p className="provisional-translation"><strong>Early translation — revisable:</strong> {translation.partial.text}</p>}</article>}
      </div>
      <div className="asr-summary"><span>{transcription.speechActive ? 'Amplitude segment active' : 'Waiting for segment'}</span><span>ASR: {transcription.latencyMs ?? '—'} ms</span><span>Translation: {translation.latencyMs ?? '—'} ms</span><span>Skipped/coalesced: {transcription.skippedPartials + translation.skippedPartials}/{transcription.coalescedPartials}</span></div>
      <details className="pipeline-diagnostics"><summary>Measured pipeline diagnostics</summary><dl>{(['asr_final', 'translation_model_load', 'translation', 'tts_model_load', 'tts_synthesis', 'audio_delivery'] as const).map((stage) => <div key={stage}><dt>{stage.replaceAll('_', ' ')}</dt><dd>{formatPipelineTrace(traces[stage])}</dd></div>)}</dl></details>
      <div className="playback-controls" aria-label="Synthesized speech playback"><span role="status" aria-live="polite">Speech: {playback.error || playback.state}{playback.muted ? ' (muted)' : ''}</span><button onClick={() => void (playback.state === 'paused' ? resumePlayback() : pausePlayback())} disabled={!['playing', 'paused'].includes(playback.state)}>{playback.state === 'paused' ? 'Resume' : 'Pause'}</button><button onClick={interruptPlayback} disabled={!['playing', 'paused'].includes(playback.state)}>Interrupt speech</button><button onClick={() => setMuted(!playback.muted)}>{playback.muted ? 'Unmute' : 'Mute'}</button><label>Volume <input aria-label="Speech volume" type="range" min="0" max="1" step="0.1" defaultValue="1" onChange={(event) => setVolume(Number(event.target.value))}/></label></div>
    </section>
    <GlossaryPanel selectedId={glossaryId} onSelect={(id) => { setGlossaryId(id); if (!id) setTerminology(false) }}/>
    <section className="dashboard" aria-label="Live session metrics">
      <div className="signal-card">
        <div className="card-heading"><div><p className="eyebrow">SERVER-CONFIRMED LEVEL</p><h2>Amplitude activity</h2></div><span className={`activity-pill ${metrics.activity ? 'on' : ''}`}>{metrics.activity ? 'ACTIVE' : 'QUIET'}</span></div>
        <div className="meter" role="meter" aria-label="Audio level" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(metrics.level * 100)}><div style={{ width: `${Math.min(100, metrics.level * 100)}%` }}/></div>
        <p className="disclaimer">Energy threshold with smoothing and hangover. This is an amplitude indicator—not speech recognition, voice classification, or VAD quality evidence.</p>
      </div>
      <dl className="metrics">
        <Metric label="SESSION" value={formatDuration(metrics.elapsedMs)} accent />
        <Metric label="CLIENT FRAMES" value={metrics.clientFrames} />
        <Metric label="SERVER FRAMES" value={metrics.serverFrames} />
        <Metric label="DROPPED" value={metrics.droppedFrames} accent={metrics.droppedFrames > 0} />
        <Metric label="RMS" value={metrics.rms.toFixed(4)} />
        <Metric label="SOCKET" value={state === 'recording' ? 'OPEN' : 'CLOSED'} />
      </dl>
    </section>
    <section className="specs"><div><p className="eyebrow">STREAM CONTRACT / V1</p><h2>Simple enough to verify.</h2></div><div className="spec-grid"><p><strong>16 kHz</strong><span>Sample rate</span></p><p><strong>MONO</strong><span>Explicit downmix</span></p><p><strong>PCM16 LE</strong><span>Encoding</span></p><p><strong>20 ms</strong><span>320 samples / 640 bytes</span></p></div></section>
    <footer><span>Audio and text are held only in bounded local memory.</span><span>Loopback development • Protocol v1 + ASR/MT/TTS events</span></footer>
  </main>
}
