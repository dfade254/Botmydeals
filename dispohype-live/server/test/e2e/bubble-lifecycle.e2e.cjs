// Simulates Bubble: header script, HTML elements whose scripts run on render,
// token arriving later from a "backend workflow", re-renders, and Toolbox bubble_fn_ hooks.
// Needs a running stack: BASE=https://<lambda-url or local server>, LIVEKIT_WS=wss://<video domain> (default: BASE), BUBBLE_SHARED_SECRET.
const { chromium } = require('playwright');
const fs = require('fs');
const BASE = process.env.BASE || 'http://127.0.0.1:8787', sleep = ms => new Promise(r => setTimeout(r, ms));
const B = require('path').join(__dirname, '../../../bubble/');
const header = fs.readFileSync(B + '1-page-header.html', 'utf8')
  .split('https://YOUR-LAMBDA-URL.lambda-url.us-east-1.on.aws').join(BASE)
  .split('wss://live.dispohype.com').join(process.env.LIVEKIT_WS || BASE.replace(/^http/, 'ws'));
const stage = (role, id) => fs.readFileSync(B + (role === 'host' ? '3-host-camera.html' : '2-video-player.html'), 'utf8').replace("[Current page LiveEvent's unique id]", id);
const bridge = (tok) => fs.readFileSync(B + '4-token-bridge.html', 'utf8').replace("[Current User's live_token]", tok);
async function bubbleToken(role, uid, name) {   // what the Bubble backend workflow does
  const r = await fetch(BASE + '/api/token', { method: 'POST', headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + (process.env.BUBBLE_SHARED_SECRET || 'local-bubble-secret') },
    body: JSON.stringify({ room: 'evt-1700000000000x42', user_id: uid, name, role, avatar_url: '' }) });
  return (await r.json()).token;
}
// "render" an HTML element the way Bubble does: set innerHTML then run its scripts.
const render = async (page, slot, html) => page.evaluate(([slot, html]) => {
  const host = document.getElementById(slot); host.innerHTML = html;
  host.querySelectorAll('script').forEach(o => { const s = document.createElement('script'); s.textContent = o.textContent; o.replaceWith(s); });
}, [slot, html]);
(async () => {
  const b = await chromium.launch({ args: ['--use-fake-ui-for-media-stream','--use-fake-device-for-media-stream','--autoplay-policy=no-user-gesture-required'] });
  const mk = async (tag) => {
    const p = await (await b.newContext({ viewport: { width: 390, height: 844 }, permissions: ['camera','microphone'], ignoreHTTPSErrors: true })).newPage();
    p.on('pageerror', e => console.log(`[${tag}] PAGEERROR`, e.message)); p.on('console', m => { if (/error|warn|Dispo/i.test(m.text())) console.log(`[${tag}]`, m.text().replace(/access_token=[^m.text().slice(0, 220)' ]+/,'access_token=X').replace(/join_request=[^m.text().slice(0, 220)' ]+/,'join_request=X').slice(0, 400)); });
    await p.goto(BASE + '/index.html');
    await p.evaluate(async (header) => {
      document.head.innerHTML = ''; document.body.innerHTML = '<div id="slot-stage" style="height:844px"></div><div id="slot-bridge"></div>';
      document.body.style.cssText = 'margin:0;background:#111';
      window.got = []; window.dhlQueue = []; dhlQueue.push(D => D.configure({ debug: true }));
      ['room_connected','broadcast_started','broadcast_ended','viewer_count_changed','credentials_needed','status_changed','audio_blocked_changed'].forEach(n => window['bubble_fn_dhl_' + n] = v => got.push(n + '=' + v));
      const tmp = document.createElement('div'); tmp.innerHTML = header;
      for (const o of tmp.querySelectorAll('script')) {
        const s = document.createElement('script');
        if (o.src) { s.src = o.src; await new Promise(r => { s.onload = r; document.head.appendChild(s); }); }
        else { s.textContent = o.textContent; document.head.appendChild(s); }
      }
    }, header);
    return p;
  };
  const host = await mk('host'), viewer = await mk('viewer');
  await render(host, 'slot-stage', stage('host', '1700000000000x42'));
  await render(viewer, 'slot-stage', stage('viewer', '1700000000000x42'));
  await sleep(800);
  console.log('viewer waiting for token, got:', await viewer.evaluate(() => got.join(' | ')));
  // backend workflows finish and Bubble re-renders the bridges with the tokens
  await render(viewer, 'slot-bridge', bridge(await bubbleToken('viewer', '1700000000000x9', 'Viewer <b>One</b>')));
  await render(host, 'slot-bridge', bridge(await bubbleToken('host', '1700000000000x1', 'Dana "The Plug"')));
  await render(host, 'slot-bridge', bridge(await bubbleToken('host', '1700000000000x1', 'Dana "The Plug"'))); // rerender w/ new token: ignored
  await sleep(500);
  // Bubble buttons → Toolbox "Run javascript"
  await host.evaluate(() => DispoHypeLive.startPreview());
  await host.evaluate(() => DispoHypeLive.startBroadcast());
  await sleep(4000);
  // Bubble re-renders the stage element (e.g. a parent group's data source changed)
  await render(viewer, 'slot-stage', stage('viewer', '1700000000000x42'));
  await sleep(1500);
  console.log('viewer after stage re-render:', JSON.stringify(await viewer.evaluate(() => ({ w: document.querySelector('.dhl-video').videoWidth, roots: document.querySelectorAll('.dhl').length, s: DispoHypeLive.getState(), chromeVisible: [...document.querySelectorAll('.dhl-top,.dhl-bottom,.dhl-center')].some(e => e.offsetParent !== null) }))));
  await viewer.screenshot({ path: require('path').join(require('os').tmpdir(), 'dhl-bubble-viewer.png') });
  await host.evaluate(() => DispoHypeLive.endBroadcast());
  await sleep(2000);
  console.log('HOST bubble_fn calls:', await host.evaluate(() => got.join(' | ')));
  console.log('VIEWER bubble_fn calls:', await viewer.evaluate(() => got.join(' | ')));
  // SPA navigation: element removed, nobody remounts → auto cleanup after ~8s
  await viewer.evaluate(() => document.getElementById('slot-stage').innerHTML = '');
  await sleep(11000);
  console.log('viewer after element removed:', JSON.stringify(await viewer.evaluate(() => DispoHypeLive.getState())));
  await b.close();
})().catch(e => { console.error('FAIL', e); process.exit(1); });
