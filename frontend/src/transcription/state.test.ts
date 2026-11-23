import { describe, expect, it } from 'vitest'
import type { TranscriptEvent } from '../types/protocol'
import { EMPTY_TRANSCRIPTION, transcriptionReducer } from './state'

const partial: TranscriptEvent = { type: 'transcript_partial', session_id: 's', utterance_id: 'u', revision: 1, text: 'hel', language: 'en', start_ms: 0, end_ms: 1000, is_final: false, inference_latency_ms: 20 }
const final: TranscriptEvent = { ...partial, type: 'transcript_final', revision: 2, text: 'hello', is_final: true }

describe('transcription state', () => {
  it('tracks loading, ready, and errors', () => { let state = transcriptionReducer(EMPTY_TRANSCRIPTION, { type: 'asr_loading', model_state: 'loading' }); expect(state.model).toBe('loading'); state = transcriptionReducer(state, { type: 'asr_ready', model_state: 'ready' }); expect(state.model).toBe('ready'); state = transcriptionReducer(state, { type: 'asr_error', code: 'failed' }); expect(state.model).toBe('unavailable') })
  it('revises provisional text and commits one immutable final', () => { let state = transcriptionReducer(EMPTY_TRANSCRIPTION, partial); state = transcriptionReducer(state, { ...partial, revision: 2, text: 'hello?' }); expect(state.partial?.text).toBe('hello?'); state = transcriptionReducer(state, final); state = transcriptionReducer(state, { ...final, revision: 3, text: 'changed' }); expect(state.finals).toHaveLength(1); expect(state.finals[0]?.text).toBe('hello') })
  it('resets and bounds history', () => { let state = EMPTY_TRANSCRIPTION; for (let i = 0; i < 55; i += 1) state = transcriptionReducer(state, { ...final, utterance_id: String(i) }); expect(state.finals).toHaveLength(50); expect(transcriptionReducer(state, { type: 'reset' })).toEqual(EMPTY_TRANSCRIPTION) })
  it('retains display-stable and provisional parts without finalizing them', () => { const state = transcriptionReducer(EMPTY_TRANSCRIPTION, { ...partial, stable_text: 'hello', provisional_text: 'world', stability: 'display_stable' }); expect(state.partial).toMatchObject({ stable_text: 'hello', provisional_text: 'world', is_final: false }); expect(state.finals).toHaveLength(0) })
})
