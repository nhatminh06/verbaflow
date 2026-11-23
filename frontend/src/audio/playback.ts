import type { TtsAudioMetadata } from '../types/protocol'

export type PlaybackState = 'idle' | 'playing' | 'paused' | 'muted' | 'error'
export interface PlaybackItem { metadata: TtsAudioMetadata; chunks: ArrayBuffer[] }

export class PlaybackManager {
  private context?: AudioContext
  private gain?: GainNode
  private source?: AudioBufferSourceNode
  private queue: PlaybackItem[] = []
  private current?: PlaybackItem
  private completed = new Map<string, PlaybackItem>()
  private volume = 1
  private muted = false

  constructor(
    private readonly onState: (state: PlaybackState, item?: PlaybackItem) => void,
    private readonly onSpeaking: (speaking: boolean) => void,
    private readonly maxQueue = 8,
  ) {}

  async authorize(): Promise<void> {
    const context = this.context ?? new AudioContext({ latencyHint: 'interactive' })
    this.context = context
    if (!this.gain) {
      this.gain = context.createGain()
      this.gain.connect(context.destination)
      this.applyGain()
    }
    await context.resume()
  }

  async enqueue(item: PlaybackItem): Promise<boolean> {
    if (this.completed.has(item.metadata.utterance_id) || this.queue.some((queued) => queued.metadata.utterance_id === item.metadata.utterance_id) || this.current?.metadata.utterance_id === item.metadata.utterance_id) return false
    if (this.queue.length >= this.maxQueue) return false
    this.completed.set(item.metadata.utterance_id, item)
    while (this.completed.size > 50) this.completed.delete(this.completed.keys().next().value as string)
    this.queue.push(item)
    await this.playNext()
    return true
  }

  async replay(utteranceId: string): Promise<boolean> {
    const item = this.completed.get(utteranceId)
    if (!item || this.queue.length >= this.maxQueue) return false
    this.queue.push(item)
    await this.playNext()
    return true
  }

  async pause(): Promise<void> { if (this.context?.state === 'running') { await this.context.suspend(); this.onState('paused', this.current) } }
  async resume(): Promise<void> { if (this.context?.state === 'suspended') { await this.context.resume(); this.onState('playing', this.current) } }
  setVolume(value: number): void { this.volume = Math.min(1, Math.max(0, value)); this.applyGain() }
  setMuted(muted: boolean): void { this.muted = muted; this.applyGain() }

  stop(clearQueue = false): void {
    if (clearQueue) this.queue = []
    const source = this.source
    this.source = undefined; this.current = undefined
    if (source) { source.onended = null; source.stop(); source.disconnect() }
    this.onSpeaking(false); this.onState('idle')
  }

  async close(): Promise<void> {
    this.stop(true)
    this.completed.clear()
    await this.context?.close()
    this.context = undefined; this.gain = undefined
  }

  private async playNext(): Promise<void> {
    if (this.current || this.queue.length === 0) return
    const item = this.queue.shift()!
    try {
      await this.authorize()
      const context = this.context!
      const bytes = this.join(item.chunks)
      const samples = new Int16Array(bytes.buffer, bytes.byteOffset, bytes.byteLength / 2)
      const buffer = context.createBuffer(1, samples.length, item.metadata.sample_rate_hz)
      const channel = buffer.getChannelData(0)
      for (let index = 0; index < samples.length; index += 1) channel[index] = (samples[index] ?? 0) / 32768
      const source = context.createBufferSource()
      source.buffer = buffer; source.connect(this.gain!); this.source = source; this.current = item
      source.onended = () => { source.disconnect(); this.source = undefined; this.current = undefined; this.onSpeaking(false); this.onState('idle'); void this.playNext() }
      this.onSpeaking(true); this.onState('playing', item); source.start()
    } catch {
      this.current = undefined; this.onSpeaking(false); this.onState('error', item)
    }
  }

  private join(chunks: ArrayBuffer[]): Uint8Array {
    const output = new Uint8Array(chunks.reduce((size, chunk) => size + chunk.byteLength, 0))
    let offset = 0
    for (const chunk of chunks) { output.set(new Uint8Array(chunk), offset); offset += chunk.byteLength }
    return output
  }

  private applyGain(): void { if (this.gain) this.gain.gain.value = this.muted ? 0 : this.volume }
}
