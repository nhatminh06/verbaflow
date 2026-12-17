import { useState } from 'react'
import { Metric } from './components/Metric'
import { GlossaryPanel } from './glossary/GlossaryPanel'
import { useAudioSession } from './hooks/useAudioSession'
import { formatPipelineTrace } from './diagnostics/trace'
import type { Language, RetrievalMode, TargetLanguage } from './types/protocol'
import './styles.css'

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
    <header><div className="brand"><span className="brand-mark" aria-hidden="true">v.</span><span>VerbaFlow</span></div><span className="local-badge">Local speech translation</span></header>
    <div className="page-intro"><h1>Conversation</h1><p>Speak in English or Spanish. Read and hear the translation on this device.</p></div>
    <div className="workspace">
    <section className="hero" aria-label="Session controls">
      <div className="session-heading"><h2>New session</h2><div className="session-state"><span className={`state-dot ${state}`}/><span>{state.replaceAll('-', ' ')}</span></div></div>
      <p className="session-help">Microphone access begins when you press Start. Audio stays on this device.</p>
      <div className="controls">
        <label className="language-control"><span>Speak in</span><select value={language} onChange={(event) => setLanguage(event.target.value as Language)} disabled={active}><option value="auto">Detect language</option><option value="en">English</option><option value="es">Spanish</option></select></label>
        <label className="language-control"><span>Translate to</span><select value={targetLanguage} onChange={(event) => setTargetLanguage(event.target.value as TargetLanguage)} disabled={active}><option value="es">Spanish</option><option value="en">English</option></select></label>
        <div className="session-actions">
        <button className="primary" onClick={() => void start(language, targetLanguage, terminology, glossaryId, retrievalMode, provisionalTranslation)} disabled={active || state === 'stopping'}>Start microphone</button>
        <button className="secondary" onClick={() => void stop()} disabled={!active}>Stop</button>
        </div>
      </div>
      <p className="status" role="status" aria-live="polite">{error || (state === 'recording' ? 'Listening for speech…' : state === 'requesting-permission' ? 'Waiting for microphone permission…' : state === 'connecting' ? 'Connecting to the local service…' : state === 'stopping' ? 'Finishing the last translation…' : 'Ready to start')}</p>
      <details className="session-options"><summary>Session options</summary><div className="options-content">
        <label className="terminology-toggle"><input type="checkbox" checked={terminology} disabled={active || !glossaryId} onChange={(event) => setTerminology(event.target.checked)}/>Use glossary terms</label>
        <label className="language-control"><span>Term matching</span><select value={retrievalMode} onChange={(event) => setRetrievalMode(event.target.value as RetrievalMode)} disabled={active || !terminology}><option value="exact">Exact</option><option value="semantic">Semantic</option><option value="hybrid">Hybrid</option></select></label>
        <label className="terminology-toggle"><input type="checkbox" checked={provisionalTranslation} disabled={active} onChange={(event) => setProvisionalTranslation(event.target.checked)}/>Show early translation</label>
        <p>Early translations may change. Only final translations are spoken.</p>
      </div></details>
      <p className="setup-note">Models load locally on first use. Prepare them before an offline demo; see the README.</p>
    </section>
    <section className="transcript-card" aria-label="Live transcription">
      <div className="card-heading"><div><h2>Transcript</h2><p>Original speech and its final translation</p></div><div className="transcript-actions"><button className="text-button" onClick={clearTranscripts} disabled={transcription.finals.length === 0 && !transcription.partial}>Clear</button></div></div>
      {transcription.error && <p className="asr-error" role="alert">ASR unavailable: {transcription.error}</p>}
      {translation.error && <p className="asr-error" role="alert">Translation unavailable: {translation.error}</p>}
      <div className="transcript-history">
        {transcription.finals.length === 0 && (!active || !transcription.partial) && <div className="empty-transcript"><span aria-hidden="true">↔</span><p>Your conversation will appear here.</p><small>Start the microphone, then speak a short sentence.</small></div>}
        {transcription.finals.map((item) => { const translated = translation.finals[item.utterance_id]; const terms = translated?.terminology ?? []; return <article className="final-transcript" key={item.utterance_id}><time>{formatDuration(item.start_ms)}–{formatDuration(item.end_ms)}</time><p>{item.text || <span className="empty-result">No speech recognized</span>}</p><small>{item.language.toUpperCase()} SOURCE • FINAL • {item.inference_latency_ms} ms</small><p className="translation-result">{translated?.text ?? (item.text ? 'Translation pending…' : 'Translation skipped')}</p>{translated && <><small>{translated.target_language.toUpperCase()} TRANSLATION • FINAL • {translated.inference_latency_ms} ms</small>{terms.length > 0 && <details className="term-evidence"><summary>{translated.terminology_applied ? 'Terminology applied' : 'Terminology fallback'} · {translated.retrieval_latency_ms ?? 0} ms</summary>{terms.map((term) => <p key={term.entry_id}><strong>{term.source_term}</strong> → {term.preferred_translation} · {term.method} · {term.applied ? 'preserved' : term.reason}</p>)}</details>}<button className="replay-button" onClick={() => void replay(item.utterance_id)}>Replay speech</button></>}</article> })}
        {active && transcription.partial && <article className="partial-transcript"><time>{formatDuration(transcription.partial.start_ms)}</time><p><span className="stable-prefix">{transcription.partial.stable_text}</span>{transcription.partial.stable_text && transcription.partial.provisional_text ? ' ' : ''}<span>{transcription.partial.provisional_text ?? transcription.partial.text ?? 'Listening…'}</span></p><small>Draft transcript · may change</small>{translation.partial?.utterance_id === transcription.partial.utterance_id && <p className="provisional-translation"><strong>Early translation — revisable:</strong> {translation.partial.text}</p>}</article>}
      </div>
      <div className="playback-controls" aria-label="Synthesized speech playback"><span role="status" aria-live="polite">{playback.error || (playback.state === 'idle' ? 'Speech playback is ready' : `Speech: ${playback.state}`)}{playback.muted ? ' (muted)' : ''}</span><button onClick={() => void (playback.state === 'paused' ? resumePlayback() : pausePlayback())} disabled={!['playing', 'paused'].includes(playback.state)}>{playback.state === 'paused' ? 'Resume' : 'Pause'}</button><button onClick={interruptPlayback} disabled={!['playing', 'paused'].includes(playback.state)}>Interrupt speech</button><button onClick={() => setMuted(!playback.muted)}>{playback.muted ? 'Unmute' : 'Mute'}</button><label>Volume <input aria-label="Speech volume" type="range" min="0" max="1" step="0.1" defaultValue="1" onChange={(event) => setVolume(Number(event.target.value))}/></label></div>
    </section>
    </div>
    <GlossaryPanel selectedId={glossaryId} onSelect={(id) => { setGlossaryId(id); if (!id) setTerminology(false) }}/>
    <details className="technical-details"><summary>Session details</summary><div className="asr-summary"><span>{transcription.speechActive ? 'Amplitude segment active' : 'Waiting for segment'}</span><span>ASR: {transcription.latencyMs ?? '—'} ms</span><span>Translation: {translation.latencyMs ?? '—'} ms</span><span>Skipped/coalesced: {transcription.skippedPartials + translation.skippedPartials}/{transcription.coalescedPartials}</span><span>ASR model: {transcription.model}</span><span>Translation model: {translation.model}</span></div><details className="pipeline-diagnostics"><summary>Measured pipeline diagnostics</summary><dl>{(['asr_final', 'translation_model_load', 'translation', 'tts_model_load', 'tts_synthesis', 'audio_delivery'] as const).map((stage) => <div key={stage}><dt>{stage.replaceAll('_', ' ')}</dt><dd>{formatPipelineTrace(traces[stage])}</dd></div>)}</dl></details>
    <section className="dashboard" aria-label="Live session metrics">
      <div className="signal-card">
        <div className="card-heading"><div><h2>Audio level</h2></div><span className={`activity-pill ${metrics.activity ? 'on' : ''}`}>{metrics.activity ? 'Active' : 'Quiet'}</span></div>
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
    <section className="specs"><h2>Audio format</h2><div className="spec-grid"><p><strong>16 kHz</strong><span>Sample rate</span></p><p><strong>Mono</strong><span>Channel</span></p><p><strong>PCM16 LE</strong><span>Encoding</span></p><p><strong>20 ms</strong><span>320 samples / 640 bytes</span></p></div></section></details>
    <footer><span>Audio and text stay in bounded local memory.</span><span>Protocol v1 · English ↔ Spanish</span></footer>
  </main>
}
