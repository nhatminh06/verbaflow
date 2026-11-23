import workletUrl from './audio-worklet.ts?worker&url'

export interface CaptureResources { stream: MediaStream; context: AudioContext; node: AudioWorkletNode; source: MediaStreamAudioSourceNode }

export function microphoneErrorMessage(reason: unknown): string {
  if (reason instanceof DOMException) {
    if (reason.name === 'NotAllowedError') return 'Microphone permission was denied. Allow access in browser settings and try again.'
    if (reason.name === 'NotFoundError') return 'No microphone was found. Connect or enable an input device and try again.'
    if (reason.name === 'NotReadableError') return 'The microphone is unavailable or already in use. Close other audio applications and try again.'
  }
  return reason instanceof Error ? reason.message : 'Microphone startup failed.'
}

export async function startCapture(onFrame: (frame: ArrayBuffer) => void): Promise<CaptureResources> {
  if (!navigator.mediaDevices?.getUserMedia || !window.AudioWorkletNode) throw new Error('This browser does not support AudioWorklet microphone capture.')
  const stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: false, noiseSuppression: false, autoGainControl: false } })
  try {
    const context = new AudioContext({ latencyHint: 'interactive' })
    await context.audioWorklet.addModule(workletUrl)
    const source = context.createMediaStreamSource(stream)
    const node = new AudioWorkletNode(context, 'verbaflow-audio', { numberOfInputs: 1, numberOfOutputs: 0, channelCount: 1, channelCountMode: 'explicit' })
    node.port.onmessage = (event: MessageEvent<ArrayBuffer>) => onFrame(event.data)
    source.connect(node)
    return { stream, context, node, source }
  } catch (error) {
    stream.getTracks().forEach((track) => track.stop())
    throw error
  }
}

export async function stopCapture(resources?: CaptureResources): Promise<void> {
  if (!resources) return
  resources.node.port.onmessage = null
  resources.source.disconnect()
  resources.node.disconnect()
  resources.stream.getTracks().forEach((track) => track.stop())
  await resources.context.close()
}
