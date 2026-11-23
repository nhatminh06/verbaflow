import { describe, expect, it } from 'vitest'
import { floatToPcm16 } from './pcm'

function values(input: number[]): number[] { const out = floatToPcm16(Float32Array.from(input)); const view = new DataView(out); return input.map((_, index) => view.getInt16(index * 2, true)) }
describe('floatToPcm16', () => {
  it('encodes silence and signs little-endian', () => expect(values([0, .5, -.5])).toEqual([0, 16384, -16384]))
  it('clips both bounds', () => expect(values([2, -2, 1, -1])).toEqual([32767, -32768, 32767, -32768]))
})
