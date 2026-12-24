#!/usr/bin/env node
// Drives the real app the way a user does. Every command prints one JSON object. See --help.
import { execFileSync, spawn } from 'node:child_process'
import { closeSync, existsSync, mkdirSync, mkdtempSync, openSync, readFileSync, unlinkSync, writeFileSync } from 'node:fs'
import { once } from 'node:events'
import { createRequire } from 'node:module'
import { createServer } from 'node:net'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { setTimeout as sleep } from 'node:timers/promises'

const HERE = import.meta.dirname
const REPO = path.resolve(HERE, '../../..')
const EVIDENCE = path.join(REPO, '.verify')
const PORT = process.env.SHORTS_VERIFY_PORT ?? '8017'
const URL_BASE = `http://127.0.0.1:${PORT}`
const BROWSER_STATE = path.join(EVIDENCE, `browser-${PORT}.json`)
const BROWSER_LOG = path.join(EVIDENCE, `browser-${PORT}.log`)

const HELP = `Usage: node .claude/skills/verify-shorts/control.mjs <command>

Lifecycle
  up                         build the image, start app + stub providers, open a headless browser
  doctor                     read-only: is this instance worth driving?
  down [--dry-run]           stop everything 'up' started (evidence in .verify/ is kept);
                             --dry-run lists what would stop and changes nothing

Drive (targets are ARIA roles and accessible names)
  goto [route]               e.g. goto gallery (no leading slash)
  click <role> <name>        e.g. click button "נתח מוצר"
  fill <label> <value>       e.g. fill "כתובת אתר" http://providers:9000/site
  upload <file>              send a file to the page's file input
  wait <text>                wait until the text is visible

Observe
  snapshot                   ARIA tree of the page
  screenshot <name>          .verify/<name>.png
  requests                   calls the app made to the stub providers
  frame <video_url> <sec> <name>   .verify/<name>.png, one frame of a rendered /videos/... file
  save <video_url> <name>    .verify/<name>.mp4, a copy of a rendered /videos/... file
  logs                       app container logs

Journeys
  journey create-video       keys -> analyze -> actor -> render -> publish, with screenshots,
                             frames and the finished video`

class UserError extends Error {}

const compose = (...args) =>
  execFileSync('docker', ['compose', '-f', path.join(HERE, 'compose.yml'), ...args], {
    encoding: 'utf8',
    stdio: ['ignore', 'pipe', 'pipe'],
    env: { ...process.env, SHORTS_VERIFY_PORT: PORT },
    maxBuffer: 64 * 1024 * 1024,
  })

function loadPlaywright() {
  const require = createRequire(path.join(REPO, 'frontend', 'package.json'))
  try {
    return require('playwright').chromium
  } catch {
    throw new UserError('Playwright is missing. Run: npm --prefix frontend ci')
  }
}

function browserPath(chromium) {
  const candidates = [
    process.env.SHORTS_VERIFY_BROWSER,
    chromium.executablePath(),
    'C:/Program Files/Google/Chrome/Application/chrome.exe',
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    '/usr/bin/google-chrome',
    '/usr/bin/chromium',
  ]
  const found = candidates.find(c => c && existsSync(c))
  if (!found) throw new UserError('No Chromium found. Run: npx --prefix frontend playwright install chromium')
  return found
}

async function freePort() {
  const server = createServer().listen(0, '127.0.0.1')
  await once(server, 'listening')
  const { port } = server.address()
  server.close()
  return port
}

async function startBrowser() {
  const port = await freePort()
  const profile = mkdtempSync(path.join(tmpdir(), 'shorts-verify-'))
  mkdirSync(EVIDENCE, { recursive: true })
  const errorLog = openSync(BROWSER_LOG, 'w')
  const child = spawn(
    browserPath(loadPlaywright()),
    ['--headless=new', `--remote-debugging-port=${port}`, `--user-data-dir=${profile}`, '--no-first-run', '--window-size=1280,900', 'about:blank'],
    { detached: true, stdio: ['ignore', 'ignore', errorLog] },
  )
  closeSync(errorLog)
  child.unref()
  // Playwright hangs attaching to a tab that was launched straight onto a URL, so 'up' navigates afterwards.
  const endpoint = `http://127.0.0.1:${port}`
  writeFileSync(BROWSER_STATE, JSON.stringify({ endpoint, pid: child.pid }))
  for (let attempt = 0; attempt < 100; attempt++) {
    const ready = await fetch(`${endpoint}/json/version`).then(r => r.ok, () => false)
    if (ready) return
    if (child.exitCode !== null || child.signalCode !== null) break
    await sleep(200)
  }
  throw new UserError(`Browser did not open its debugging port. Run 'down', then 'up'. It said:\n${readFileSync(BROWSER_LOG, 'utf8').slice(-3000)}`)
}

async function withPage(action) {
  if (!existsSync(BROWSER_STATE)) throw new UserError("No browser is running. Run 'up' first.")
  const { endpoint } = JSON.parse(readFileSync(BROWSER_STATE, 'utf8'))
  const browser = await loadPlaywright()
    .connectOverCDP(endpoint, { timeout: 10_000 })
    .catch(e => {
      throw new UserError(`The browser is gone (${e.message.split('\n')[0]}). Run 'down', then 'up'.`)
    })
  try {
    const page = browser.contexts()[0]?.pages()[0]
    if (!page) throw new UserError("The browser has no page. Run 'down', then 'up'.")
    page.setDefaultTimeout(10_000)
    return await action(page)
  } finally {
    await browser.close()
  }
}

async function health() {
  try {
    return (await fetch(`${URL_BASE}/health`)).ok
  } catch {
    return false
  }
}

function stopBrowser() {
  if (!existsSync(BROWSER_STATE)) return
  const { pid } = JSON.parse(readFileSync(BROWSER_STATE, 'utf8'))
  try {
    if (process.platform === 'win32') execFileSync('taskkill', ['/PID', String(pid), '/T', '/F'], { stdio: 'ignore' })
    else process.kill(-pid)
  } catch {
    // Already gone.
  }
  unlinkSync(BROWSER_STATE)
}

function evidencePath(name, extension = 'png') {
  mkdirSync(EVIDENCE, { recursive: true })
  return path.join(EVIDENCE, `${path.basename(name)}.${extension}`)
}

function containerPath(videoUrl) {
  if (!videoUrl?.startsWith('/videos/')) throw new UserError('Expected a /videos/... path from this instance, such as video.url in the journey output.')
  return `/app/output/${videoUrl.slice('/videos/'.length)}`
}

function saveVideo(videoUrl, name) {
  const file = evidencePath(name, 'mp4')
  compose('cp', `app:${containerPath(videoUrl)}`, file)
  return file
}

const providerRequests = () =>
  JSON.parse(compose('exec', '-T', 'providers', 'curl', '-fsS', 'http://localhost:9000/requests'))

function extractFrame(videoUrl, seconds, name) {
  const source = containerPath(videoUrl)
  const file = evidencePath(name)
  compose('exec', '-T', 'app', 'ffmpeg', '-y', '-loglevel', 'error', '-ss', String(seconds), '-i', source, '-frames:v', '1', '/tmp/frame.png')
  compose('cp', 'app:/tmp/frame.png', file)
  return file
}

// Mean luma (0-255) of the strip just inside the top edge of the hook card.
function hookCardBrightness(videoUrl, seconds) {
  const source = containerPath(videoUrl)
  const filter = 'crop=200:8:440:316,signalstats,metadata=print:key=lavfi.signalstats.YAVG:file=-'
  const out = compose('exec', '-T', 'app', 'ffmpeg', '-loglevel', 'error', '-ss', String(seconds), '-i', source, '-frames:v', '1', '-vf', filter, '-f', 'null', '-')
  return Number(out.match(/YAVG=([\d.]+)/)[1])
}

function assert(condition, message) {
  if (!condition) throw new Error(`Assertion failed: ${message}`)
}

async function createVideo(page) {
  const evidence = []
  const shot = async name => {
    const file = evidencePath(name)
    await page.screenshot({ path: file })
    evidence.push(file)
  }
  const button = name => page.getByRole('button', { name })
  const before = providerRequests().length

  await page.goto(URL_BASE)
  await button('הגדרות API').click()
  const keys = ['Gemini API Key', 'FAL API Key', 'ElevenLabs API Key', 'Upload-Post API Key', 'Upload-Post User ID']
  for (const label of keys) await page.getByLabel(label).fill('stub')
  await button('שמור').click()

  await page.getByLabel('כתובת אתר').fill('http://providers:9000/site')
  await button('נתח מוצר').click()
  await button('בחר סקריפט: חוסכים 50% מהזמן').waitFor()
  await shot('create-video-1-scripts')
  await button('בחר סקריפט: חוסכים 50% מהזמן').click()

  await button('צור אפשרויות שחקן').click()
  await button('שחקן 1').click()
  await page.waitForFunction(() => document.querySelector('img')?.naturalWidth > 0)
  await shot('create-video-2-actor')
  await button('המשך').click()

  await button('צור וידאו').click()
  await button('המשך לשיתוף').or(page.getByText('יצירת הסרטון נכשלה')).first().waitFor({ timeout: 300_000 })
  const failed = await page.getByText('יצירת הסרטון נכשלה').isVisible()
  assert(!failed, `render failed:\n${await page.locator('.font-mono').innerText().catch(() => '')}`)
  await page.waitForFunction(() => document.querySelector('video')?.readyState >= 1)
  const video = await page.locator('video').evaluate(v => ({ url: v.getAttribute('src'), duration: v.duration, width: v.videoWidth, height: v.videoHeight }))
  assert(video.width === 1080 && video.height === 1920, `expected 1080x1920, got ${video.width}x${video.height}`)
  await shot('create-video-3-rendered')
  evidence.push(extractFrame(video.url, 2, 'create-video-4-actor-frame'))
  evidence.push(extractFrame(video.url, 5, 'create-video-5-broll-frame'))
  evidence.push(saveVideo(video.url, 'create-video'))
  assert(hookCardBrightness(video.url, 2) > 180, 'the hook card is on screen at 2s')
  assert(hookCardBrightness(video.url, 5) < 120, 'the hook card is gone at 5s')
  await button('המשך לשיתוף').click()

  await button('שתף ברשתות').click()
  await button('פרסם').click()
  await page.getByText('הסרטון נשלח בהצלחה!').waitFor()
  await shot('create-video-6-published')

  const sent = providerRequests().slice(before)
  const tts = sent.find(r => r.path.includes('text-to-speech'))
  const post = sent.find(r => r.path.startsWith('/upload-post/'))
  assert(tts?.body.text.includes('שלום חברים'), 'ElevenLabs received the Hebrew narration')
  assert(post, 'Upload-Post received the video')
  return { video, tts_model: tts.body.model_id, gemini: sent.find(r => r.path.startsWith('/gemini/')).path, published: post.body, evidence }
}

const commands = {
  async up() {
    if (await health()) throw new UserError(`Something already answers on ${URL_BASE}. Run 'down', or set SHORTS_VERIFY_PORT.`)
    compose('up', '--build', '--detach', '--wait', '--quiet-pull')
    await startBrowser()
    await commands.goto()
    return commands.doctor()
  },
  async doctor() {
    const services = compose('ps', '--format', 'json').trim().split('\n').filter(Boolean).map(line => JSON.parse(line))
    const running = Object.fromEntries(services.map(s => [s.Service, s.Health || s.State]))
    const app = await health()
    const asset = app ? (await (await fetch(URL_BASE)).text()).match(/\/assets\/[^"]+\.js/)?.[0] : undefined
    const type = asset ? (await fetch(URL_BASE + asset)).headers.get('content-type') : null
    const browser = await withPage(async page => page.url()).catch(e => `error: ${e.message}`)
    const ok = app && running.providers === 'healthy' && /javascript/.test(type ?? '') && !browser.startsWith('error')
    return { ok, url: URL_BASE, services: running, script_content_type: type, browser }
  },
  async down(flag) {
    if (flag === '--dry-run') {
      const containers = compose('ps', '--all', '--format', '{{.Name}}').trim().split('\n').filter(Boolean)
      const browser_pid = existsSync(BROWSER_STATE) ? JSON.parse(readFileSync(BROWSER_STATE, 'utf8')).pid : null
      return { dry_run: true, would_stop: { containers, browser_pid }, would_keep: [EVIDENCE, 'volume shorts-verify_whisper-models'] }
    }
    if (flag) throw new UserError(`Unknown option '${flag}'. Use 'down' or 'down --dry-run'.`)
    stopBrowser()
    compose('down', '--remove-orphans')
    return { ok: true, evidence: EVIDENCE }
  },
  goto: route => withPage(async page => {
    const target = new URL(route ?? '', `${URL_BASE}/`)
    if (target.origin !== URL_BASE) throw new UserError("goto takes a route without a leading slash, e.g. 'goto gallery' (Git Bash rewrites '/gallery').")
    const response = await page.goto(target.href, { waitUntil: 'load' })
    return { status: response?.status(), url: page.url() }
  }),
  click: (role, name) => withPage(async page => (await page.getByRole(role, { name }).first().click(), { ok: true, url: page.url() })),
  fill: (label, value) => withPage(async page => (await page.getByLabel(label).fill(value), { ok: true })),
  upload: file => withPage(async page => (await page.locator('input[type=file]').setInputFiles(file), { ok: true })),
  wait: text => withPage(async page => (await page.getByText(text).first().waitFor({ timeout: 60_000 }), { ok: true })),
  snapshot: () => withPage(async page => ({ url: page.url(), aria: await page.locator('body').ariaSnapshot() })),
  screenshot: name => withPage(async page => {
    const file = evidencePath(name ?? 'screenshot')
    await page.screenshot({ path: file })
    return { file }
  }),
  requests: async () => providerRequests(),
  frame: async (url, seconds, name) => ({ file: extractFrame(url, seconds ?? 1, name ?? 'frame') }),
  save: async (url, name) => ({ file: saveVideo(url, name ?? 'video') }),
  logs: async () => ({ logs: compose('logs', '--no-log-prefix', '--tail', '200', 'app') }),
  async journey(name) {
    if (name !== 'create-video') throw new UserError('Unknown journey. Available: create-video')
    return withPage(createVideo)
  },
}

const [command, ...args] = process.argv.slice(2)
if (!command || command === '--help' || command === 'help') {
  console.log(HELP)
} else if (!Object.hasOwn(commands, command)) {
  console.log(JSON.stringify({ ok: false, error: `Unknown command '${command}'. Run with --help.` }))
  process.exitCode = 1
} else {
  try {
    const result = await commands[command](...args)
    console.log(JSON.stringify(result, null, 2))
    if (result.ok === false) process.exitCode = 1
  } catch (e) {
    const detail = e.stderr ? `${e.message}\n${String(e.stderr).slice(-3000)}` : e.message
    console.log(JSON.stringify({ ok: false, error: detail, hint: e instanceof UserError ? undefined : "Run 'doctor', then 'logs'." }, null, 2))
    process.exitCode = 1
  }
  await sleep(0)
  process.exit()
}
