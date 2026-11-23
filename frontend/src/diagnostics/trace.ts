import type { PipelineTrace } from '../types/protocol'

export function formatPipelineTrace(trace?: PipelineTrace): string {
  if (!trace) return 'Not measured this session'
  const queue = trace.queue_wait_ms === undefined ? '' : ` · queue ${trace.queue_wait_ms} ms`
  const temperature = trace.cold ? 'cold' : 'warm'
  return `${trace.duration_ms} ms${queue} · ${temperature}`
}
