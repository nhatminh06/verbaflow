export function floatToPcm16(samples: Float32Array): ArrayBuffer {
  const output = new ArrayBuffer(samples.length * 2)
  const view = new DataView(output)
  for (let index = 0; index < samples.length; index += 1) {
    const sample = Math.max(-1, Math.min(1, samples[index] ?? 0))
    const integer = sample < 0 ? Math.round(sample * 32768) : Math.round(sample * 32767)
    view.setInt16(index * 2, integer, true)
  }
  return output
}
