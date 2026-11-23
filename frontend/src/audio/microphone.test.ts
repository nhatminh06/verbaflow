import { describe, expect, it, vi } from 'vitest'
import { microphoneErrorMessage, stopCapture, type CaptureResources } from './microphone'

describe('stopCapture', () => {
  it('releases the handler, graph, every media track, and AudioContext', async () => {
    const tracks = [{ stop: vi.fn() }, { stop: vi.fn() }]
    const resources = {
      node: { port: { onmessage: vi.fn() }, disconnect: vi.fn() },
      source: { disconnect: vi.fn() },
      stream: { getTracks: () => tracks },
      context: { close: vi.fn().mockResolvedValue(undefined) },
    } as unknown as CaptureResources

    await stopCapture(resources)

    expect(resources.node.port.onmessage).toBeNull()
    expect(resources.node.disconnect).toHaveBeenCalledOnce()
    expect(resources.source.disconnect).toHaveBeenCalledOnce()
    expect(tracks.every((track) => track.stop.mock.calls.length === 1)).toBe(true)
    expect(resources.context.close).toHaveBeenCalledOnce()
  })
})

describe('microphoneErrorMessage', () => {
  it('gives recovery guidance for permission, missing-device, and busy-device failures', () => {
    expect(microphoneErrorMessage(new DOMException('', 'NotAllowedError'))).toContain('permission was denied')
    expect(microphoneErrorMessage(new DOMException('', 'NotFoundError'))).toContain('No microphone was found')
    expect(microphoneErrorMessage(new DOMException('', 'NotReadableError'))).toContain('already in use')
  })
})
