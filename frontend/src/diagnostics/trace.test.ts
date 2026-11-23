import { describe, expect, it } from 'vitest'
import { formatPipelineTrace } from './trace'

describe('formatPipelineTrace', () => {
  it('does not invent an unavailable measurement', () => {
    expect(formatPipelineTrace()).toBe('Not measured this session')
  })

  it('labels measured queue wait and cold state', () => {
    expect(formatPipelineTrace({
      type: 'pipeline_trace',
      session_id: 'session-test',
      stage: 'tts_synthesis',
      status: 'completed',
      duration_ms: 82,
      queue_wait_ms: 4,
      cold: true,
    })).toBe('82 ms · queue 4 ms · cold')
  })
})
