import { useCallback, useEffect, useReducer, useRef, useState } from 'react'
import { microphoneErrorMessage, startCapture, stopCapture, type CaptureResources } from '../audio/microphone'
import { PlaybackManager, type PlaybackItem, type PlaybackState } from '../audio/playback'
import { transcriptionReducer, EMPTY_TRANSCRIPTION } from '../transcription/state'
import { translationReducer, EMPTY_TRANSLATION } from '../translation/state'
import { HIGH_WATER_BYTES, type ClientControl, type Language, type PipelineTrace, type RetrievalMode, type ServerControl, type TargetLanguage, type TtsAudioMetadata } from '../types/protocol'

export type SessionState = 'idle' | 'requesting-permission' | 'connecting' | 'recording' | 'stopping' | 'error'
export interface Metrics { clientFrames: number; droppedFrames: number; serverFrames: number; rms: number; level: number; activity: boolean; elapsedMs: number }
export interface Playback { state: PlaybackState; current?: PlaybackItem; error: string; muted: boolean }
const EMPTY: Metrics = { clientFrames: 0, droppedFrames: 0, serverFrames: 0, rms: 0, level: 0, activity: false, elapsedMs: 0 }

export function sendBounded(socket: Pick<WebSocket, 'readyState' | 'bufferedAmount' | 'send'>, frame: ArrayBuffer, highWater = HIGH_WATER_BYTES): boolean {
  if (socket.readyState !== WebSocket.OPEN || socket.bufferedAmount + frame.byteLength > highWater) return false
  socket.send(frame)
  return true
}

export function useAudioSession() {
  const [state, setState] = useState<SessionState>('idle')
  const [error, setError] = useState('')
  const [metrics, setMetrics] = useState<Metrics>(EMPTY)
  const [transcription, dispatchTranscript] = useReducer(transcriptionReducer, EMPTY_TRANSCRIPTION)
  const [translation, dispatchTranslation] = useReducer(translationReducer, EMPTY_TRANSLATION)
  const [playback, setPlayback] = useState<Playback>({ state: 'idle', error: '', muted: false })
  const [traces, setTraces] = useState<Partial<Record<PipelineTrace['stage'], PipelineTrace>>>({})
  const socketRef = useRef<WebSocket>()
  const stopWaitRef = useRef<(completed: boolean) => void>()
  const captureRef = useRef<CaptureResources>()
  const aliveRef = useRef(true)
  const speakingRef = useRef(false)
  const audioRef = useRef<{ metadata: TtsAudioMetadata; chunks: ArrayBuffer[]; nextSequence: number }>()
  const chunkRef = useRef<{ utteranceId: string; sequence: number; byteLength: number; final: boolean }>()
  const playbackRef = useRef<PlaybackManager>()
  if (!playbackRef.current) playbackRef.current = new PlaybackManager(
    (playbackState, current) => { if (aliveRef.current) setPlayback((value) => ({ ...value, state: playbackState, current })) },
    (speaking) => { speakingRef.current = speaking },
  )

  const cleanup = useCallback(async (sendStop = false) => {
    stopWaitRef.current?.(false)
    const socket = socketRef.current
    socketRef.current = undefined
    if (sendStop && socket?.readyState === WebSocket.OPEN) socket.send(JSON.stringify({ type: 'stop' } satisfies ClientControl))
    if (socket && socket.readyState < WebSocket.CLOSING) socket.close(1000, 'client_stop')
    audioRef.current = undefined
    chunkRef.current = undefined
    playbackRef.current?.stop(true)
    const capture = captureRef.current
    captureRef.current = undefined
    await stopCapture(capture)
  }, [])

  const stop = useCallback(async () => {
    setState('stopping')
    playbackRef.current?.stop(true)
    const capture = captureRef.current
    captureRef.current = undefined
    await stopCapture(capture)
    const socket = socketRef.current
    if (socket?.readyState !== WebSocket.OPEN) {
      await cleanup()
      if (aliveRef.current) setState('idle')
      return
    }
    const completed = await new Promise<boolean>((resolve) => {
      const finish = (receivedStopped: boolean) => {
        window.clearTimeout(timer)
        if (stopWaitRef.current === finish) stopWaitRef.current = undefined
        resolve(receivedStopped)
      }
      const timer = window.setTimeout(() => finish(false), 180_000)
      stopWaitRef.current = finish
      try { socket.send(JSON.stringify({ type: 'stop' } satisfies ClientControl)) }
      catch { finish(false) }
    })
    await cleanup()
    if (aliveRef.current) {
      if (completed) setState('idle')
      else { setError('The session ended before translation finished. Try again.'); setState('error') }
    }
  }, [cleanup])

  const start = useCallback(async (language: Language = 'auto', targetLanguage: TargetLanguage = 'es', terminology = false, glossaryId = '', retrievalMode: RetrievalMode = 'hybrid', provisionalTranslation = false) => {
    if (state !== 'idle' && state !== 'error') return
    setError(''); setMetrics(EMPTY); setTraces({}); dispatchTranscript({ type: 'reset' }); dispatchTranslation({ type: 'reset' }); setState('requesting-permission')
    try {
      await playbackRef.current?.authorize()
      const capture = await startCapture((frame) => {
        if (speakingRef.current) return
        const socket = socketRef.current
        if (socket && sendBounded(socket, frame)) setMetrics((value) => ({ ...value, clientFrames: value.clientFrames + 1 }))
        else setMetrics((value) => ({ ...value, droppedFrames: value.droppedFrames + 1 }))
      })
      captureRef.current = capture
      setState('connecting')
      const scheme = location.protocol === 'https:' ? 'wss' : 'ws'
      const socket = new WebSocket(`${scheme}://${location.host}/api/audio/ws`)
      socket.binaryType = 'arraybuffer'; socketRef.current = socket
      socket.onopen = () => socket.send(JSON.stringify({ type: 'start', version: 1, encoding: 'pcm_s16le', sample_rate_hz: 16000, channels: 1, frame_ms: 20, asr: true, language, translate: true, target_language: targetLanguage, tts: true, terminology, ...(glossaryId ? { glossary_id: glossaryId } : {}), retrieval_mode: retrievalMode, provisional_translation: provisionalTranslation } satisfies ClientControl))
      socket.onmessage = (event) => {
        if (event.data instanceof ArrayBuffer) {
          const pending = audioRef.current
          const header = chunkRef.current
          chunkRef.current = undefined
          if (!pending || !header || header.utteranceId !== pending.metadata.utterance_id || header.sequence !== pending.nextSequence || header.byteLength !== event.data.byteLength) {
            setPlayback({ state: 'error', error: 'Invalid synthesized audio stream.', muted: false })
            return
          }
          pending.chunks.push(event.data); pending.nextSequence += 1
          if (header.final && pending.nextSequence === pending.metadata.chunk_count) {
            const item = { metadata: pending.metadata, chunks: pending.chunks }
            audioRef.current = undefined
            void playbackRef.current?.enqueue(item).then((accepted) => { if (!accepted) setPlayback((value) => ({ ...value, state: 'error', error: 'Playback queue is full.' })) })
          }
          return
        }
        if (typeof event.data !== 'string') return
        const message = JSON.parse(event.data) as ServerControl
        if (message.type === 'ready') setState('recording')
        else if (message.type === 'stopped') stopWaitRef.current?.(true)
        else if (message.type === 'stats') setMetrics((value) => ({ ...value, serverFrames: message.frames_received, rms: message.rms, level: message.level, activity: message.activity, elapsedMs: message.session_elapsed_ms }))
        else if (message.type.startsWith('asr_') || message.type.startsWith('speech_segment_') || message.type.startsWith('transcript_')) dispatchTranscript(message)
        else if (message.type.startsWith('translation_')) dispatchTranslation(message)
        else if (message.type === 'pipeline_trace') setTraces((value) => ({ ...value, [message.stage]: message }))
        else if (message.type === 'tts_audio_metadata') audioRef.current = { metadata: message, chunks: [], nextSequence: 0 }
        else if (message.type === 'tts_audio_chunk') chunkRef.current = { utteranceId: message.utterance_id, sequence: message.sequence, byteLength: message.byte_length, final: message.final }
        else if (message.type === 'synthesis_error' || message.type === 'tts_unavailable') setPlayback((value) => ({ ...value, state: 'error', error: `Speech output unavailable: ${message.code}` }))
        else if (message.type === 'error') { setError(`Server rejected the session: ${message.code}`); setState('error'); void cleanup() }
      }
      socket.onerror = () => { setError('Could not connect to the local audio server.'); setState('error'); void cleanup() }
      socket.onclose = (event) => { stopWaitRef.current?.(false); if (event.code !== 1000 && aliveRef.current) { setError(`Socket closed (${event.code}${event.reason ? `: ${event.reason}` : ''}).`); setState('error'); void cleanup() } }
    } catch (reason) {
      await cleanup()
      setError(microphoneErrorMessage(reason))
      setState('error')
    }
  }, [cleanup, state])

  useEffect(() => { aliveRef.current = true; return () => { aliveRef.current = false; void cleanup(true); void playbackRef.current?.close() } }, [cleanup])
  const clearTranscripts = useCallback(() => { dispatchTranscript({ type: 'reset' }); dispatchTranslation({ type: 'reset' }) }, [])
  const replay = useCallback(async (utteranceId: string) => {
    const accepted = await playbackRef.current?.replay(utteranceId)
    if (!accepted) setPlayback((value) => ({ ...value, error: 'Speech is not ready to replay.' }))
  }, [])
  const pausePlayback = useCallback(() => playbackRef.current?.pause(), [])
  const resumePlayback = useCallback(() => playbackRef.current?.resume(), [])
  const interruptPlayback = useCallback(() => playbackRef.current?.stop(true), [])
  const setMuted = useCallback((muted: boolean) => { playbackRef.current?.setMuted(muted); setPlayback((value) => ({ ...value, muted })) }, [])
  const setVolume = useCallback((volume: number) => playbackRef.current?.setVolume(volume), [])
  return { state, error, metrics, transcription, translation, playback, traces, start, stop, clearTranscripts, replay, pausePlayback, resumePlayback, interruptPlayback, setMuted, setVolume }
}
