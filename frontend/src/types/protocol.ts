export const PROTOCOL_VERSION = 1 as const
export const FRAME_BYTES = 640
export const HIGH_WATER_BYTES = 256 * 1024

export type ClientControl =
  | { type: 'start'; version: 1; encoding: 'pcm_s16le'; sample_rate_hz: 16000; channels: 1; frame_ms: 20; asr?: boolean; language?: Language; translate?: boolean; target_language?: TargetLanguage; tts?: boolean; terminology?: boolean; glossary_id?: string; retrieval_mode?: RetrievalMode; provisional_translation?: boolean }
  | { type: 'stop' }
  | { type: 'ping'; nonce: string }

export type ServerControl =
  | { type: 'ready'; version: 1; session_id: string }
  | { type: 'stats'; frames_received: number; rms: number; level: number; activity: boolean; session_elapsed_ms: number }
  | { type: 'stopped'; frames_received: number }
  | { type: 'error'; code: string }
  | { type: 'pong'; nonce: string }
  | { type: 'asr_loading' | 'asr_ready'; model_state: string }
  | { type: 'asr_unavailable' | 'asr_error'; code: string; detail?: string }
  | { type: 'speech_segment_started'; session_id: string; utterance_id: string; start_ms: number }
  | { type: 'speech_segment_ended'; session_id: string; utterance_id: string; start_ms: number; end_ms: number; reason: string }
  | TranscriptEvent
  | { type: 'asr_metrics'; state: string; skipped_partials: number; coalesced_partials: number; inference_busy: boolean }
  | { type: 'translation_model_loading' | 'translation_model_ready'; source_language: string; target_language: string; model_state: string; model_id?: string | null; load_duration_ms?: number; cache_lookup_ms?: number; tokenizer_load_ms?: number; model_load_ms?: number }
  | { type: 'translation_unavailable'; code: string; detail?: string }
  | TranslationEvent
  | { type: 'translation_skipped'; utterance_id: string; source_revision: number; source_language: string; target_language: string; reason: string }
  | { type: 'translation_error'; code: string; utterance_id?: string; detail?: string }
  | { type: 'translation_metrics'; state: string; skipped_partials: number; inference_busy: boolean }
  | { type: 'terminology_ready'; glossary_id: string; glossary_revision: number; retrieval_mode: RetrievalMode }
  | { type: 'terminology_unavailable'; code: string }
  | { type: 'tts_model_loading' | 'tts_ready'; language: string; model_state: string; voice_id?: string }
  | { type: 'tts_unavailable'; code: string; detail?: string }
  | { type: 'synthesis_started'; session_id: string; utterance_id: string; translation_revision: number; voice_id: string; target_language: string }
  | TtsAudioMetadata
  | { type: 'tts_audio_chunk'; session_id: string; utterance_id: string; sequence: number; byte_length: number; final: boolean }
  | { type: 'synthesis_completed'; session_id: string; utterance_id: string; translation_revision: number; synthesis_latency_ms: number; audio_duration_ms: number; audio_bytes: number }
  | { type: 'synthesis_skipped'; utterance_id: string; translation_revision: number; reason: string }
  | { type: 'synthesis_error'; code: string; utterance_id?: string; detail?: string }
  | { type: 'tts_metrics'; state: string; inference_busy: boolean }
  | PipelineTrace

export type Language = 'auto' | 'en' | 'es'
export type TargetLanguage = 'en' | 'es'
export type RetrievalMode = 'exact' | 'semantic' | 'hybrid'
export interface PipelineTrace {
  type: 'pipeline_trace'
  session_id: string
  utterance_id?: string
  stage: 'asr_partial' | 'asr_final' | 'translation_model_load' | 'translation' | 'tts_model_load' | 'tts_synthesis' | 'audio_delivery'
  status: 'completed' | 'error' | 'timeout'
  duration_ms: number
  queue_wait_ms?: number
  inference_ms?: number
  retrieval_ms?: number
  cache_lookup_ms?: number
  tokenizer_load_ms?: number
  model_load_ms?: number
  first_output_ms?: number
  input_bytes?: number
  output_bytes?: number
  output_chunks?: number
  cold: boolean
}
export interface TerminologyEvidence {
  entry_id: string
  source_term: string
  preferred_translation: string
  method: 'exact' | 'semantic'
  similarity: number | null
  matched_span: number[] | null
  applied: boolean
  reason: string
}
export interface TranscriptEvent {
  type: 'transcript_partial' | 'transcript_final'
  session_id: string
  utterance_id: string
  revision: number
  text: string
  language: string
  start_ms: number
  end_ms: number
  is_final: boolean
  inference_latency_ms: number
  stable_text?: string
  provisional_text?: string
  stability?: 'provisional' | 'display_stable' | 'final'
}

export interface TranslationEvent {
  type: 'translation_partial' | 'translation_final'
  session_id: string
  utterance_id: string
  source_revision: number
  revision: number
  translation_revision?: number
  text: string
  source_language: string
  target_language: string
  is_final: boolean
  model_id: string
  input_truncated: boolean
  inference_latency_ms: number
  glossary_id?: string | null
  glossary_revision?: number | null
  terminology?: TerminologyEvidence[]
  terminology_applied?: boolean
  terminology_fallback?: boolean
  retrieval_latency_ms?: number
}

export interface TtsAudioMetadata {
  type: 'tts_audio_metadata'
  session_id: string
  utterance_id: string
  translation_revision: number
  voice_id: string
  target_language: string
  encoding: 'pcm_s16le'
  sample_rate_hz: number
  channels: 1
  sample_width_bytes: 2
  sample_count: number
  duration_ms: number
  chunk_count: number
  synthesis_latency_ms: number
}
