export const OUTPUT_RATE = 16_000
export const FRAME_SAMPLES = 320

/** Streaming linear interpolator. Phase and one source sample carry across chunks. */
export class StreamingResampler {
  private readonly step: number
  private position = 0
  private previous: number | undefined

  constructor(inputRate: number, outputRate = OUTPUT_RATE) {
    if (inputRate <= 0 || outputRate <= 0 || outputRate > inputRate) throw new Error('invalid sample rates')
    this.step = inputRate / outputRate
  }

  process(chunk: Float32Array): Float32Array {
    if (chunk.length === 0) return new Float32Array()
    const source = new Float32Array(chunk.length + (this.previous === undefined ? 0 : 1))
    let offset = 0
    if (this.previous !== undefined) { source[0] = this.previous; offset = 1 }
    source.set(chunk, offset)
    const result: number[] = []
    while (this.position + 1 < source.length) {
      const left = Math.floor(this.position)
      const fraction = this.position - left
      result.push((source[left] ?? 0) + ((source[left + 1] ?? 0) - (source[left] ?? 0)) * fraction)
      this.position += this.step
    }
    this.position -= source.length - 1
    this.previous = source[source.length - 1]
    return Float32Array.from(result)
  }
}

export class FrameAssembler {
  private carry: number[] = []

  push(samples: Float32Array): Float32Array[] {
    this.carry.push(...samples)
    const frames: Float32Array[] = []
    while (this.carry.length >= FRAME_SAMPLES) frames.push(Float32Array.from(this.carry.splice(0, FRAME_SAMPLES)))
    return frames
  }
}
