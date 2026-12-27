// The backstory reader: one Devil's picture, four short pages, and a way on to the next bell.
import { TALES, BELLS } from './tales.js'; import { CAST } from './fighter.js'; import { progress } from './story.js'; import * as sfx from './sfx.js';
const $ = id => document.getElementById(id), LIST = [...BELLS, 'shogun']; let id, n, out, playAs;
const name = k => TALES[k].name || CAST[k][0], locked = k => k === 'shogun' && !progress.done();
function show() {
  const t = TALES[id], end = n === t.pages.length - 1, nx = LIST[LIST.indexOf(id) + 1], [x, y, z] = t.at[n], a = $('tart'); $('ttop').textContent = `${t.bell}, ${t.hour}`; $('tn').textContent = name(id); $('th').textContent = t.title; $('tt').textContent = t.pages[n]; $('tale').style.setProperty('--c', t.col || CAST[id][1]);
  a.style.backgroundImage = `url(assets/art/${id}_${id === 'shogun' ? 'face' : 'full'}.webp)`; a.style.backgroundPosition = a.style.transformOrigin = `${x}% ${y}%`; a.style.transform = `scale(${z})`; $('td').replaceChildren(...t.pages.map((_, i) => { const s = document.createElement('s'); if (i <= n) s.className = 'on'; return s; })); $('td').setAttribute('aria-label', `Page ${n + 1} of ${t.pages.length}`);
  $('tb').disabled = !n; $('tx').hidden = end; $('tg').hidden = !end; $('tg').textContent = id === 'shogun' ? 'The end' : `Play as ${name(id)}`; $('tnx').hidden = !end || !nx || locked(nx); if (nx) $('tnx').textContent = `Next bell: ${nx === 'shogun' ? 'the Shogun' : name(nx)}`; $('tk').hidden = !end || !nx || !locked(nx); if (end) progress.mark(id); $('tw').scrollTop = 0; (end ? $('tnx').hidden ? $('tg') : $('tnx') : $('tx')).focus({ preventScroll: true });
}
export function open(k, done, play) { id = k; n = 0; out = done; playAs = play; $('tart').style.transition = 'none'; $('tale').hidden = false; show(); void $('tart').offsetWidth; $('tart').style.transition = ''; sfx.play('gong', { v: .8 }); }
export const close = () => { $('tale').hidden = true; out?.(); };
const turn = d => { const m = n + d; if (m < 0 || m >= TALES[id].pages.length) return; n = m; sfx.play('ui', { v: .6 }); show(); };
export const key = e => { if (e.key === 'Escape') close(); else if (e.key === 'ArrowRight') turn(1); else if (e.key === 'ArrowLeft') turn(-1); };
$('tx').onclick = () => turn(1); $('tb').onclick = () => turn(-1); $('tpic').onclick = () => turn(1); $('tc').onclick = close; $('tnx').onclick = () => open(LIST[LIST.indexOf(id) + 1], out, playAs); $('tg').onclick = () => { if (id === 'shogun') return close(); $('tale').hidden = true; playAs(id); };
export { name, locked };
