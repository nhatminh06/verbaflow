import { describe, expect, it, vi } from 'vitest'
import { PlaybackManager, type PlaybackItem } from './playback'

class FakeSource {
  buffer?: AudioBuffer
  onended: (() => void) | null = null
  connect = vi.fn()
  disconnect = vi.fn()
  start = vi.fn()
  stop = vi.fn(() => this.onended?.())
}

class FakeContext {
  state: AudioContextState = 'suspended'
  destination = {} as AudioDestinationNode
  source = new FakeSource()
  gain = { gain: { value: 1 }, connect: vi.fn() }
  resume = vi.fn(async () => { this.state = 'running' })
  suspend = vi.fn(async () => { this.state = 'suspended' })
  close = vi.fn(async () => { this.state = 'closed' })
  createGain = vi.fn(() => this.gain)
  createBuffer = vi.fn((_channels, length, sampleRate) => ({
    length,
    sampleRate,
    getChannelData: () => new Float32Array(length),
  }))
  createBufferSource = vi.fn(() => this.source)
}

function item(id = 'u1'): PlaybackItem {
  return {
    metadata: {
      type: 'tts_audio_metadata', session_id: 's1', utterance_id: id,
      translation_revision: 1, voice_id: 'voice', target_language: 'es',
      encoding: 'pcm_s16le', sample_rate_hz: 24_000, channels: 1,
      sample_width_bytes: 2, sample_count: 2, duration_ms: 1,
      chunk_count: 1, synthesis_latency_ms: 2,
    },
    chunks: [new Int16Array([0, 16_384]).buffer],
  }
}

describe('PlaybackManager', () => {
  it('plays at metadata sample rate and rejects duplicate default playback', async () => {
    const context = new FakeContext()
    vi.stubGlobal('AudioContext', vi.fn(() => context))
    const states: string[] = []
    const speaking: boolean[] = []
    const manager = new PlaybackManager((state) => states.push(state), (value) => speaking.push(value))

    expect(await manager.enqueue(item())).toBe(true)
    expect(await manager.enqueue(item())).toBe(false)
    expect(context.createBuffer).toHaveBeenCalledWith(1, 2, 24_000)
    expect(states).toContain('playing')
    expect(speaking).toContain(true)
  })

  it('supports pause, resume, persistent volume/mute, replay, and cleanup', async () => {
    const context = new FakeContext()
    vi.stubGlobal('AudioContext', vi.fn(() => context))
    const manager = new PlaybackManager(() => undefined, () => undefined)
    await manager.enqueue(item())
    manager.setVolume(0.4); manager.setMuted(true); manager.setMuted(false)
    expect(context.gain.gain.value).toBe(0.4)
    await manager.pause(); await manager.resume()
    manager.stop(true)
    expect(context.source.stop).toHaveBeenCalledOnce()
    expect(context.source.onended).toBeNull()
    context.source.onended?.()
    expect(await manager.replay('u1')).toBe(true)
    await manager.close()
    expect(context.close).toHaveBeenCalledOnce()
  })
})
