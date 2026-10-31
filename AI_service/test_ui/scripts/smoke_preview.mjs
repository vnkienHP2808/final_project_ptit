import assert from 'node:assert/strict'
import { chromium } from '@playwright/test'

// Run against the built UI served by the default, live-disabled gateway.
const browser = await chromium.launch({ channel: 'msedge', headless: true })
try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } })
  await page.route('**/*', route => new URL(route.request().url()).hostname === '127.0.0.1' ? route.continue() : route.abort())
  const config = await page.request.get('http://127.0.0.1:8010/dev-api/config')
  assert.equal((await config.json()).live_enabled, false)
  await page.goto('http://127.0.0.1:8010')
  await page.getByText('Gateway sẵn sàng').waitFor()
  assert.equal(await page.getByRole('button', { name: /API thật/ }).isDisabled(), true)
  await page.getByRole('button', { name: /Trả lời có nguồn Xem câu trả lời/ }).click()
  await page.getByText('Đã trả lời', { exact: true }).waitFor()
  await page.getByRole('button', { name: /C1 TÀI LIỆU MÔ PHỎNG/ }).click()
  assert.match(await page.getByRole('dialog', { name: 'Nguồn trích dẫn' }).textContent(), /Đoạn văn mẫu/)
  console.log(JSON.stringify({ built_preview: 'passed', url: page.url(), live_enabled: false, model_calls: 0 }))
} finally { await browser.close() }
