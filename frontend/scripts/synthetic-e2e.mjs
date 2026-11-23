import assert from 'node:assert/strict'
import { chromium } from 'playwright-core'

const { FAKE_WAV, LANGUAGE, TARGET_LANGUAGE } = process.env
assert(FAKE_WAV && ['en', 'es'].includes(LANGUAGE) && ['en', 'es'].includes(TARGET_LANGUAGE))
const browser = await chromium.launch({
  channel: 'chrome',
  headless: true,
  args: [
    '--use-fake-device-for-media-stream',
    '--use-fake-ui-for-media-stream',
    `--use-file-for-fake-audio-capture=${FAKE_WAV}`,
  ],
})

try {
  const page = await browser.newPage()
  const events = []
  const errors = []
  const playback = []
  await page.addInitScript(() => {
    window.__audioStarts = 0
    window.__audioStops = 0
    const original = AudioBufferSourceNode.prototype.start
    AudioBufferSourceNode.prototype.start = function (...args) {
      window.__audioStarts += 1
      return original.apply(this, args)
    }
    const stop = AudioBufferSourceNode.prototype.stop
    AudioBufferSourceNode.prototype.stop = function (...args) {
      window.__audioStops += 1
      return stop.apply(this, args)
    }
    const close = AudioContext.prototype.close
    AudioContext.prototype.close = function (...args) {
      return new Promise((resolve, reject) => setTimeout(() => close.apply(this, args).then(resolve, reject), 1000))
    }
  })
  page.on('pageerror', (error) => errors.push(error.message))
  page.on('websocket', (socket) => {
    socket.on('framereceived', ({ payload }) => {
      if (typeof payload === 'string') {
        try { events.push(JSON.parse(payload)) } catch { errors.push('invalid server JSON') }
      } else events.push({ type: 'binary', bytes: payload.length, nonzero: payload.some((byte) => byte !== 0) })
    })
  })
  await page.goto('http://127.0.0.1:5173', { waitUntil: 'networkidle' })
  await page.getByLabel('Recognition language').selectOption(LANGUAGE)
  await page.getByLabel('Translate to').selectOption(TARGET_LANGUAGE)
  await page.getByRole('button', { name: 'Start microphone' }).click()
  await page.waitForFunction(() => document.querySelector('.session-state')?.textContent?.includes('recording'), null, { timeout: 30000 })
  await page.waitForFunction(() => document.querySelectorAll('.final-transcript .translation-result').length > 0 && !document.querySelector('.translation-result')?.textContent?.includes('pending'), null, { timeout: 90000 })
  await page.waitForFunction(() => window.__audioStarts > 0, null, { timeout: 90000 })
  playback.push(await page.locator('.playback-controls [role="status"]').textContent())
  const source = await page.locator('.final-transcript > p').first().textContent()
  const translation = await page.locator('.translation-result').first().textContent()
  const metrics = await page.locator('.metrics').textContent()
  await page.getByRole('button', { name: 'Stop', exact: true }).click()
  await page.waitForFunction(() => window.__audioStops > 0, null, { timeout: 750 })
  await page.waitForFunction(() => document.querySelector('.session-state')?.textContent?.includes('idle'), null, { timeout: 10000 })
  assert.match(await page.locator('.playback-controls [role="status"]').textContent(), /Speech: idle/)
  await page.getByRole('button', { name: 'Start microphone' }).click()
  await page.waitForFunction(() => document.querySelector('.session-state')?.textContent?.includes('recording'), null, { timeout: 30000 })
  await page.getByRole('button', { name: 'Stop', exact: true }).click()
  await page.waitForFunction(() => document.querySelector('.session-state')?.textContent?.includes('idle'), null, { timeout: 10000 })
  assert(events.some((event) => event.type === 'ready'))
  assert(events.some((event) => event.type === 'transcript_final' && event.text?.trim()))
  assert(events.some((event) => event.type === 'translation_final' && event.text?.trim()))
  const audio = events.find((event) => event.type === 'tts_audio_metadata')
  assert(audio?.sample_count > 0 && audio.encoding === 'pcm_s16le' && audio.channels === 1 && [16000, 22050].includes(audio.sample_rate_hz))
  assert(events.some((event) => event.type === 'binary' && event.bytes > 0 && event.nonzero))
  assert.equal(events.filter((event) => event.type === 'ready').length, 2)
  assert(source?.trim() && translation?.trim())
  assert.deepEqual(errors, [])
  console.log(JSON.stringify({ language: LANGUAGE, target: TARGET_LANGUAGE, source, translation, metrics, playback, audioStarts: await page.evaluate(() => window.__audioStarts), eventTypes: [...new Set(events.map((event) => event.type))], errors }, null, 2))
} finally {
  await browser.close()
}
