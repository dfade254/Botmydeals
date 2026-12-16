// Needs a running stack: BASE=https://your-domain (or local docker compose) with DEMO_PASSCODE=letmein.
const { chromium } = require('playwright');
const BASE = process.env.BASE || 'http://127.0.0.1:8787';
const sleep = (ms) => new Promise(r => setTimeout(r, ms));
(async () => {
  const browser = await chromium.launch({ args: ['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream', '--autoplay-policy=no-user-gesture-required'] });
  const mk = async (label, mobile) => {
    const ctx = await browser.newContext(mobile ? { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, permissions: ['camera','microphone'], ignoreHTTPSErrors: true } : { viewport: { width: 1280, height: 800 }, permissions: ['camera','microphone'], ignoreHTTPSErrors: true });
    const p = await ctx.newPage();
    p.on('console', m => { const t = m.text(); if (/DispoHypeLive|error/i.test(t)) console.log(`[${label}] ${t.slice(0, 200)}`); });
    p.on('pageerror', e => console.log(`[${label}] PAGEERROR ${e.message}`));
    return p;
  };
  const host = await mk('host', true), viewer = await mk('viewer', true), viewer2 = await mk('viewer2', false);
  const events = { host: [], viewer: [] };
  for (const [n, p] of [['host', host], ['viewer', viewer]]) {
    await p.exposeFunction('__ev', (e, d) => events[n].push(e + ' ' + JSON.stringify(d)));
    await p.addInitScript(() => { ['room_connected','broadcast_started','broadcast_ended','viewer_count_changed','connection_error','status_changed','room_disconnected'].forEach(e => window.addEventListener('dispohype:' + e, ev => window.__ev(e, ev.detail))); });
  }
  await host.goto(BASE + '/host.html?room=e2e-room&debug=1');
  await host.fill('#pass', 'letmein'); await host.click('button.go');
  await host.waitForSelector('.dhl-cta:has-text("Enable camera")'); 
  await host.screenshot({ path: require('path').join(require('os').tmpdir(), 'dhl-host-0-start.png') });
  await host.click('.dhl-cta:has-text("Enable camera")');
  await sleep(1500);
  await host.screenshot({ path: require('path').join(require('os').tmpdir(), 'dhl-host-1-preview.png') });
  // viewer joins before host is live -> "Starting soon"
  await viewer.goto(BASE + '/watch.html?room=e2e-room#p=letmein'); await viewer.click('button.go');
  await sleep(2500);
  await viewer.screenshot({ path: require('path').join(require('os').tmpdir(), 'dhl-viewer-0-waiting.png') });
  console.log('viewer center before live:', await viewer.textContent('.dhl-center'));
  await host.click('.dhl-cta:has-text("Go live")');
  await sleep(4000);
  const vstate = await viewer.evaluate(() => { const v = document.querySelector('.dhl-video'); return { w: v.videoWidth, h: v.videoHeight, t: v.currentTime, paused: v.paused, state: DispoHypeLive.getState() }; });
  console.log('viewer video:', JSON.stringify(vstate));
  await viewer2.goto(BASE + '/watch.html?room=e2e-room#p=letmein'); await viewer2.click('button.go');
  await sleep(7000);
  console.log('host state:', JSON.stringify(await host.evaluate(() => DispoHypeLive.getState())));
  console.log('viewer state:', JSON.stringify(await viewer.evaluate(() => DispoHypeLive.getState())));
  await host.screenshot({ path: require('path').join(require('os').tmpdir(), 'dhl-host-2-live.png') });
  await viewer.screenshot({ path: require('path').join(require('os').tmpdir(), 'dhl-viewer-1-live.png') });
  await viewer2.screenshot({ path: require('path').join(require('os').tmpdir(), 'dhl-viewer2-desktop-live.png') });
  // camera flip + mic toggle shouldn't break anything
  await host.evaluate(() => DispoHypeLive.toggleMic());
  await host.evaluate(() => DispoHypeLive.switchCamera());
  await sleep(1000);
  // simulate Bubble rerender: re-init into a NEW container; stream must survive
  await viewer.evaluate(() => { const old = document.getElementById('stage'); const n = document.createElement('div'); n.id = 'stage'; n.className = 'stage'; old.replaceWith(n); DispoHypeLive.init({ role: 'viewer', container: n, room: 'e2e-room' }); });
  await sleep(1500);
  console.log('viewer after rerender:', JSON.stringify(await viewer.evaluate(() => { const v = document.querySelector('.dhl-video'); return { w: v.videoWidth, live: DispoHypeLive.getState().live, roots: document.querySelectorAll('.dhl').length }; })));
  await host.evaluate(() => DispoHypeLive.endBroadcast());
  await sleep(2500);
  console.log('viewer center after end:', await viewer.textContent('.dhl-center'));
  await viewer.screenshot({ path: require('path').join(require('os').tmpdir(), 'dhl-viewer-2-ended.png') });
  console.log('HOST EVENTS\n ' + events.host.join('\n '));
  console.log('VIEWER EVENTS\n ' + events.viewer.join('\n '));
  await browser.close();
})().catch(e => { console.error('E2E FAIL', e); process.exit(1); });
