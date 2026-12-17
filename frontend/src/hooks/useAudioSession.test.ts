import { StrictMode } from 'react'
import { act, renderHook } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { sendBounded, useAudioSession } from './useAudioSession'
vi.mock('../audio/microphone', async (importOriginal) => ({ ...(await importOriginal<typeof import('../audio/microphone')>()), startCapture: vi.fn(), stopCapture: vi.fn() }))

describe('bounded transport', () => {
  it('sends when the next frame fits', () => { const socket = { readyState: WebSocket.OPEN, bufferedAmount: 10, send: vi.fn() }; expect(sendBounded(socket, new ArrayBuffer(640), 650)).toBe(true); expect(socket.send).toHaveBeenCalledOnce() })
  it('drops a frame that would exceed high water', () => { const socket = { readyState: WebSocket.OPEN, bufferedAmount: 11, send: vi.fn() }; expect(sendBounded(socket, new ArrayBuffer(640), 650)).toBe(false); expect(socket.send).not.toHaveBeenCalled() })
})

it('returns to idle after Stop under React StrictMode', async () => {
  const { result } = renderHook(() => useAudioSession(), { wrapper: StrictMode })
  await act(async () => { await result.current.stop() })
  expect(result.current.state).toBe('idle')
})


it('keeps the socket open for the final translation after Stop', async () => {
  const { startCapture, stopCapture } = await import('../audio/microphone')
  vi.mocked(startCapture).mockResolvedValue({} as never)
  vi.mocked(stopCapture).mockResolvedValue()
  const { PlaybackManager } = await import('../audio/playback')
  vi.spyOn(PlaybackManager.prototype, 'authorize').mockResolvedValue()
  vi.spyOn(PlaybackManager.prototype, 'stop').mockImplementation(() => {})
  class FakeSocket {
    static OPEN = 1
    static CLOSING = 2
    readyState = 1
    bufferedAmount = 0
    sent: string[] = []
    closed = false
    onopen?: () => void
    onmessage?: (event: MessageEvent) => void
    onerror?: () => void
    onclose?: (event: CloseEvent) => void
    constructor() { sockets.push(this) }
    send(value: string) { this.sent.push(value) }
    close() { this.closed = true; this.readyState = 3 }
  }
  const sockets: FakeSocket[] = []
  vi.stubGlobal('WebSocket', FakeSocket)
  try {
    const { result, unmount } = renderHook(() => useAudioSession())
    await act(async () => { await result.current.start() })
    const socket = sockets[0]!
    act(() => { socket.onopen?.(); socket.onmessage?.({ data: JSON.stringify({ type: 'ready' }) } as MessageEvent) })
    let stopping!: Promise<void>
    await act(async () => { stopping = result.current.stop(); await Promise.resolve(); await Promise.resolve() })
    expect(socket.sent.some((value) => JSON.parse(value).type === 'stop')).toBe(true)
    expect(socket.closed).toBe(false)
    await act(async () => {
      socket.onmessage?.({ data: JSON.stringify({ type: 'transcript_final', session_id: 's', utterance_id: 'u', revision: 1, text: 'hello', language: 'en', start_ms: 0, end_ms: 500, is_final: true, inference_latency_ms: 1 }) } as MessageEvent)
      socket.onmessage?.({ data: JSON.stringify({ type: 'translation_final', session_id: 's', utterance_id: 'u', source_revision: 1, revision: 1, text: 'hola', source_language: 'en', target_language: 'es', is_final: true, model_id: 'test', input_truncated: false, inference_latency_ms: 1 }) } as MessageEvent)
      socket.onmessage?.({ data: JSON.stringify({ type: 'stopped', frames_received: 1 }) } as MessageEvent)
      await stopping
    })
    expect(result.current.translation.finals.u?.text).toBe('hola')
    expect(result.current.state).toBe('idle')
    expect(socket.closed).toBe(true)
    unmount()
  } finally { vi.unstubAllGlobals(); vi.restoreAllMocks() }
})
