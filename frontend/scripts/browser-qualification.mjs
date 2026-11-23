import { chromium } from 'playwright-core'

const executablePath = process.env.CHROME_PATH
const browser = await chromium.launch(executablePath ? { executablePath, headless: true } : { channel: 'chrome', headless: true })
const page = await browser.newPage()
const widths = [320, 390, 768, 1440, 1920]
const results = []

for (const width of widths) {
  await page.setViewportSize({ width, height: 900 })
  await page.goto('http://127.0.0.1:5173', { waitUntil: 'networkidle' })
  await page.locator('.empty-transcript').evaluate((element) => {
    element.textContent = 'LongUnbrokenTranscriptToken'.repeat(20)
  })
  const layout = await page.evaluate(() => {
    const smallTargets = [...document.querySelectorAll('button, select, summary, input:not([type="checkbox"]):not([type="range"])')]
      .filter((element) => {
        const rect = element.getBoundingClientRect()
        return rect.width > 0 && rect.height > 0 && (rect.width < 24 || rect.height < 24)
      })
      .map((element) => element.outerHTML.slice(0, 100))
    const overflowing = [...document.querySelectorAll('body *')]
      .filter((element) => {
        const rect = element.getBoundingClientRect()
        return rect.right > window.innerWidth + 0.5 || rect.left < -0.5
      })
      .slice(0, 12)
      .map((element) => ({ tag: element.tagName, className: element.className, text: element.textContent?.trim().slice(0, 40) }))
    return {
      viewport: window.innerWidth,
      scrollWidth: document.documentElement.scrollWidth,
      horizontalOverflow: document.documentElement.scrollWidth > window.innerWidth,
      smallTargets,
      overflowing,
    }
  })
  const focusOrder = []
  for (let index = 0; index < 8; index += 1) {
    await page.keyboard.press('Tab')
    focusOrder.push(await page.evaluate(() => {
      const active = document.activeElement
      if (!(active instanceof HTMLElement)) return 'none'
      return active.getAttribute('aria-label') || active.textContent?.trim() || active.tagName
    }))
  }
  results.push({ width, ...layout, focusOrder })
}

await page.setViewportSize({ width: 768, height: 900 })
await page.goto('http://127.0.0.1:5173', { waitUntil: 'networkidle' })
await page.getByRole('button', { name: 'Start microphone' }).click()
await page.waitForFunction(() => document.querySelector('.session-state')?.textContent?.includes('error'))
const microphoneFailure = {
  message: await page.locator('.status').textContent(),
  retryEnabled: await page.getByRole('button', { name: 'Start microphone' }).isEnabled(),
}

console.log(JSON.stringify({ browser: await browser.version(), results, microphoneFailure }, null, 2))
await browser.close()
if (
  results.some((result) => result.horizontalOverflow || result.smallTargets.length > 0)
  || !microphoneFailure.message
  || !microphoneFailure.retryEnabled
) process.exitCode = 1
