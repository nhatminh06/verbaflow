import { describe, expect, it } from 'vitest'
import type { TranslationEvent } from '../types/protocol'
import { EMPTY_TRANSLATION, translationReducer } from './state'

const finalEvent: TranslationEvent = {
  type: 'translation_final', session_id: 's', utterance_id: 'u', source_revision: 2,
  revision: 2, text: 'hola', source_language: 'en', target_language: 'es', is_final: true,
  model_id: 'test/model', input_truncated: false, inference_latency_ms: 12,
}

describe('translationReducer', () => {
  it('commits a final paired by utterance and ignores an older revision', () => {
    const committed = translationReducer(EMPTY_TRANSLATION, finalEvent)
    const stale = translationReducer(committed, { ...finalEvent, revision: 1, text: 'stale' })
    expect(stale.finals.u?.text).toBe('hola')
    expect(stale.model).toBe('ready')
  })

  it('never replaces a final with a provisional event', () => {
    const committed = translationReducer(EMPTY_TRANSLATION, finalEvent)
    const result = translationReducer(committed, { ...finalEvent, type: 'translation_partial', revision: 3, is_final: false })
    expect(result).toBe(committed)
  })

  it('exposes model load and failure state', () => {
    const loading = translationReducer(EMPTY_TRANSLATION, { type: 'translation_model_loading', source_language: 'en', target_language: 'es', model_state: 'unloaded' })
    const failed = translationReducer(loading, { type: 'translation_error', code: 'model_load_failed', detail: 'offline' })
    expect(loading.model).toBe('loading')
    expect(failed).toMatchObject({ model: 'unavailable', error: 'offline' })
  })

  it('keeps a ready model ready after an inference-only failure', () => {
    const ready = translationReducer(EMPTY_TRANSLATION, { type: 'translation_model_ready', source_language: 'en', target_language: 'es', model_state: 'ready' })
    const failed = translationReducer(ready, { type: 'translation_error', code: 'inference_timeout' })
    expect(failed).toMatchObject({ model: 'ready', error: 'inference_timeout' })
  })

  it('replaces provisional translations by revision and rejects stale arrivals', () => {
    const first = { ...finalEvent, type: 'translation_partial' as const, is_final: false, revision: 1, text: 'hol' }
    let state = translationReducer(EMPTY_TRANSLATION, first)
    state = translationReducer(state, { ...first, revision: 3, text: 'hola mundo' })
    state = translationReducer(state, { ...first, revision: 2, text: 'stale' })
    expect(state.partial?.text).toBe('hola mundo')
    expect(state.finals).toEqual({})
  })
})
