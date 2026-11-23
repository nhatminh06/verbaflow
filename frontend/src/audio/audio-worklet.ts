import { floatToPcm16 } from './pcm'
import { FrameAssembler, StreamingResampler } from './resampler'

declare const sampleRate: number
declare abstract class AudioWorkletProcessor {
  readonly port: MessagePort
  abstract process(inputs: Float32Array[][]): boolean
}
declare function registerProcessor(name: string, processorCtor: new () => AudioWorkletProcessor): void

class VerbaFlowProcessor extends AudioWorkletProcessor {
  private readonly resampler = new StreamingResampler(sampleRate)
  private readonly assembler = new FrameAssembler()

  process(inputs: Float32Array[][]): boolean {
    const channels = inputs[0]
    if (!channels || channels.length === 0 || !channels[0]) return true
    const mono = new Float32Array(channels[0].length)
    for (const channel of channels) for (let i = 0; i < mono.length; i += 1) mono[i] = (mono[i] ?? 0) + (channel[i] ?? 0) / channels.length
    for (const frame of this.assembler.push(this.resampler.process(mono))) {
      const pcm = floatToPcm16(frame)
      this.port.postMessage(pcm, [pcm])
    }
    return true
  }
}

registerProcessor('verbaflow-audio', VerbaFlowProcessor)
