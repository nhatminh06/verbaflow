import { StrictMode } from 'react'
import { act, renderHook } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { sendBounded, useAudioSession } from './useAudioSession'

describe('bounded transport', () => {
  it('sends when the next frame fits', () => { const socket = { readyState: WebSocket.OPEN, bufferedAmount: 10, send: vi.fn() }; expect(sendBounded(socket, new ArrayBuffer(640), 650)).toBe(true); expect(socket.send).toHaveBeenCalledOnce() })
  it('drops a frame that would exceed high water', () => { const socket = { readyState: WebSocket.OPEN, bufferedAmount: 11, send: vi.fn() }; expect(sendBounded(socket, new ArrayBuffer(640), 650)).toBe(false); expect(socket.send).not.toHaveBeenCalled() })
})

it('returns to idle after Stop under React StrictMode', async () => {
  const { result } = renderHook(() => useAudioSession(), { wrapper: StrictMode })
  await act(async () => { await result.current.stop() })
  expect(result.current.state).toBe('idle')
})
