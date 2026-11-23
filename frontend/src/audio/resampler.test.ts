import { describe, expect, it } from 'vitest'
import { FrameAssembler, StreamingResampler } from './resampler'

function run(rate: number, seconds: number, chunks: number[]): Float32Array[] {
  const resampler = new StreamingResampler(rate); const assembler = new FrameAssembler(); const result: Float32Array[] = []; let made = 0; let chunkIndex = 0
  while (made < rate * seconds) { const size = Math.min(chunks[chunkIndex++ % chunks.length] ?? 128, rate * seconds - made); const input = Float32Array.from({ length: size }, (_, i) => Math.sin(2 * Math.PI * 440 * (made + i) / rate)); result.push(...assembler.push(resampler.process(input))); made += size }
  return result
}
describe('streaming resampling and framing', () => {
  it.each([48000, 44100])('keeps ten-second duration at %i Hz within one frame', (rate) => { const frames = run(rate, 10, [128]); expect(Math.abs(frames.length * 320 - 160000)).toBeLessThanOrEqual(320); expect(frames.every((frame) => frame.length === 320)).toBe(true) })
  it('is continuous across irregular callback chunks', () => { const regular = run(44100, 2, [128]); const irregular = run(44100, 2, [17, 256, 93]); expect(irregular.length).toBe(regular.length); expect(irregular[5]?.[100]).toBeCloseTo(regular[5]?.[100] ?? 0, 4) })
})
