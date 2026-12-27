// Solves steady wind over the whole city on the GPU and stores it: node scripts/bake_wind.mjs [city] (dev server must be running)
import puppeteer from 'puppeteer-core'
import { writeFileSync } from 'node:fs'
const city = process.argv[2] ?? 'nyc'
const b = await puppeteer.launch({ executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true, protocolTimeout: 900000, args: ['--enable-unsafe-webgpu', '--use-angle=metal'] })
const p = await b.newPage(); p.on('console', m => m.type() === 'error' && console.log(m.text().slice(0, 1500))); await p.goto(`http://localhost:5199/?bakewind&city=${city}`); const t = Date.now()
await p.waitForFunction(() => window.__wind, { timeout: 900000, polling: 1000 })
const n = await p.evaluate(() => window.__wind.length), parts = []; for (let i = 0; i < n; i += 4e6) parts.push(await p.evaluate((a, b) => window.__wind.slice(a, b), i, i + 4e6))
const buf = Buffer.from(parts.join(''), 'base64'); writeFileSync(`data/world/${city}/wind.bin`, buf); console.log('wind.bin', buf.length, `${(Date.now() - t) / 1000}s`, await p.evaluate(() => window.__windStats)); await b.close()
