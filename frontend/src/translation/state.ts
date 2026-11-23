import type { ServerControl, TranslationEvent } from '../types/protocol'

export interface TranslationState {
  model: 'idle' | 'loading' | 'ready' | 'unavailable'
  finals: Record<string, TranslationEvent>
  partial?: TranslationEvent
  latencyMs?: number
  skippedPartials: number
  error?: string
}

export const EMPTY_TRANSLATION: TranslationState = {
  model: 'idle', finals: {}, skippedPartials: 0,
}

export function translationReducer(state: TranslationState, event: ServerControl | { type: 'reset' }): TranslationState {
  if (event.type === 'reset') return EMPTY_TRANSLATION
  if (event.type === 'translation_model_loading') return { ...state, model: 'loading', error: undefined }
  if (event.type === 'translation_model_ready') return { ...state, model: 'ready', error: undefined }
  if (event.type === 'translation_unavailable') {
    return { ...state, model: 'unavailable', error: event.detail ?? event.code }
  }
  if (event.type === 'translation_error') {
    const loadFailure = event.code === 'model_load_failed' || event.code === 'model_load_timeout'
    return { ...state, model: loadFailure ? 'unavailable' : state.model, error: event.detail ?? event.code }
  }
  if (event.type === 'translation_metrics') return { ...state, skippedPartials: event.skipped_partials }
  if (event.type === 'translation_partial') {
    if (state.finals[event.utterance_id]) return state
    if (state.partial?.utterance_id === event.utterance_id && state.partial.revision >= event.revision) return state
    return { ...state, partial: event, latencyMs: event.inference_latency_ms }
  }
  if (event.type === 'translation_final') {
    const prior = state.finals[event.utterance_id]
    if (prior && prior.revision >= event.revision) return state
    return {
      ...state,
      model: 'ready',
      partial: state.partial?.utterance_id === event.utterance_id ? undefined : state.partial,
      finals: { ...state.finals, [event.utterance_id]: event },
      latencyMs: event.inference_latency_ms,
    }
  }
  return state
}
