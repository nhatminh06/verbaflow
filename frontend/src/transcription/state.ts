import type { ServerControl, TranscriptEvent } from '../types/protocol'

export interface TranscriptionState {
  model: 'idle' | 'loading' | 'ready' | 'unavailable'
  speechActive: boolean
  partial?: TranscriptEvent
  finals: TranscriptEvent[]
  latencyMs?: number
  skippedPartials: number
  coalescedPartials: number
  error?: string
}

export const EMPTY_TRANSCRIPTION: TranscriptionState = {
  model: 'idle', speechActive: false, finals: [], skippedPartials: 0, coalescedPartials: 0,
}

export function transcriptionReducer(state: TranscriptionState, event: ServerControl | { type: 'reset' }): TranscriptionState {
  if (event.type === 'reset') return EMPTY_TRANSCRIPTION
  if (event.type === 'asr_loading') return { ...state, model: 'loading', error: undefined }
  if (event.type === 'asr_ready') return { ...state, model: 'ready', error: undefined }
  if (event.type === 'asr_unavailable' || event.type === 'asr_error') return { ...state, model: 'unavailable', error: event.detail ?? event.code }
  if (event.type === 'speech_segment_started') return { ...state, speechActive: true }
  if (event.type === 'speech_segment_ended') return { ...state, speechActive: false }
  if (event.type === 'asr_metrics') return { ...state, skippedPartials: event.skipped_partials, coalescedPartials: event.coalesced_partials }
  if (event.type === 'transcript_partial') {
    if (state.finals.some((item) => item.utterance_id === event.utterance_id)) return state
    if (state.partial?.utterance_id === event.utterance_id && state.partial.revision >= event.revision) return state
    return { ...state, partial: event, latencyMs: event.inference_latency_ms }
  }
  if (event.type === 'transcript_final') {
    if (state.finals.some((item) => item.utterance_id === event.utterance_id)) return state
    return { ...state, partial: state.partial?.utterance_id === event.utterance_id ? undefined : state.partial, finals: [...state.finals, event].slice(-50), latencyMs: event.inference_latency_ms }
  }
  return state
}
