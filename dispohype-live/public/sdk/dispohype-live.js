/*!
 * DispoHypeLive SDK — live video player (viewer) and camera (host)
 * One script tag. Renders the host or viewer UI into any element and talks to LiveKit.
 *
 *   <script src="https://live.dispohype.com/sdk/dispohype-live.js"></script>
 *   DispoHypeLive.init({ role: 'viewer', ui: false, container: '#player', room: 'evt-123' })
 *
 * Safe under Bubble: loading the script twice, re-rendering the HTML element,
 * and single-page navigation are all handled (see "Bubble lifecycle" below).
 */
(function () {
  'use strict';
  if (window.DispoHypeLive && window.DispoHypeLive.__dhl) return; // loaded twice: keep the first copy

  var VERSION = '0.3.0';
  var SCRIPT_SRC = (document.currentScript && document.currentScript.src) || '';
  var BASE = SCRIPT_SRC ? SCRIPT_SRC.replace(/\/sdk\/[^/]*$/, '') : '';
  // Self-hosted default: LiveKit signalling (/rtc) is on the same server as this script.
  var config = { livekitClientUrl: BASE + '/vendor/livekit-client.umd.js', livekitUrl: BASE.replace(/^http/, 'ws'), debug: false };
  var CONTROL_TOPIC = 'dhl.control';

  function log() { if (config.debug) console.log.apply(console, ['[DispoHypeLive]'].concat([].slice.call(arguments))); }

  // ---------- livekit-client loader (once per page) ----------
  var lkPromise = null;
  function loadLiveKit() {
    if (window.LivekitClient) return Promise.resolve(window.LivekitClient);
    if (lkPromise) return lkPromise;
    lkPromise = new Promise(function (resolve, reject) {
      var s = document.createElement('script');
      s.src = config.livekitClientUrl;
      s.async = true;
      s.onload = function () { window.LivekitClient ? resolve(window.LivekitClient) : reject(new Error('livekit-client failed to initialise')); };
      s.onerror = function () { lkPromise = null; reject(new Error('could not load ' + config.livekitClientUrl)); };
      document.head.appendChild(s);
    });
    return lkPromise;
  }

  // ---------- tiny helpers ----------
  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text; // never innerHTML with user data
    return e;
  }
  function resolveEl(c) { return typeof c === 'string' ? document.querySelector(c) : c; }
  function jwtPayload(token) {
    try {
      var p = token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/');
      return JSON.parse(decodeURIComponent(escape(atob(p))));
    } catch (e) { return null; }
  }
  function tokenFresh(creds) {
    if (!creds || !creds.token || !creds.url) return false;
    var p = jwtPayload(creds.token);
    return !!(p && p.exp && p.exp * 1000 - Date.now() > 15000);
  }
  function fmtCount(n) {
    if (n >= 1e6) return (n / 1e6).toFixed(n >= 1e7 ? 0 : 1).replace(/\.0$/, '') + 'M';
    if (n >= 1e3) return (n / 1e3).toFixed(n >= 1e4 ? 0 : 1).replace(/\.0$/, '') + 'K';
    return String(n);
  }
  function fmtTime(ms) {
    var s = Math.floor(ms / 1000), h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), x = s % 60;
    var mm = (h ? String(m).padStart(2, '0') : m) + ':' + String(x).padStart(2, '0');
    return h ? h + ':' + mm : mm;
  }
  function participantRole(p) {
    if (!p) return 'viewer';
    if (p.attributes && p.attributes.role) return p.attributes.role;
    try { return JSON.parse(p.metadata || '{}').role || 'viewer'; } catch (e) { return 'viewer'; }
  }
  function participantAvatar(p) {
    try { return JSON.parse(p.metadata || '{}').avatar || ''; } catch (e) { return ''; }
  }
  function isHost(p) { var r = participantRole(p); return r === 'host' || r === 'cohost'; }

  // ---------- icons (inline SVG, stroke-based) ----------
  var ICON = {
    mic: '<path d="M12 3a3 3 0 0 0-3 3v6a3 3 0 0 0 6 0V6a3 3 0 0 0-3-3z"/><path d="M19 11a7 7 0 0 1-14 0M12 18v3"/>',
    micOff: '<path d="M3 3l18 18M9 9v3a3 3 0 0 0 5.1 2.1M15 9.3V6a3 3 0 0 0-5.7-1.3"/><path d="M19 11a7 7 0 0 1-1.2 3.9M5 11a7 7 0 0 0 10.7 5.9M12 18v3"/>',
    cam: '<rect x="2.5" y="6.5" width="13" height="11" rx="2.5"/><path d="M15.5 10.5l6-3.5v10l-6-3.5"/>',
    camOff: '<path d="M3 3l18 18M15.5 11.5V9a2.5 2.5 0 0 0-2.5-2.5H8.8M5 6.7A2.5 2.5 0 0 0 2.5 9v6A2.5 2.5 0 0 0 5 17.5h8.5a2.5 2.5 0 0 0 2-1"/><path d="M15.5 10.5l6-3.5v10l-3-1.7"/>',
    flip: '<path d="M4 9V7a2 2 0 0 1 2-2h2l1.5-2h5L16 5h2a2 2 0 0 1 2 2v2"/><path d="M20 15v2a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2v-2"/><path d="M8 12h8M14 10l2 2-2 2M10 14l-2-2 2-2"/>',
    end: '<rect x="6" y="6" width="12" height="12" rx="2"/>',
    eye: '<path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
    full: '<path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/>',
    sound: '<path d="M11 5L6 9H3v6h3l5 4V5z"/><path d="M15.5 8.5a5 5 0 0 1 0 7M18.5 5.5a9 9 0 0 1 0 13"/>',
    exit: '<path d="M15 6l-6 6 6 6"/>'
  };
  function icon(name) {
    return '<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + ICON[name] + '</svg>';
  }
  function iconButton(name, label, cls) {
    var b = el('button', 'dhl-btn ' + (cls || ''));
    b.type = 'button';
    b.setAttribute('aria-label', label);
    b.title = label;
    b.innerHTML = icon(name); // static SVG only
    return b;
  }

  // ---------- styles (scoped under .dhl) ----------
  var CSS = '\
.dhl{--g:#00FF00;--bg:#000;--fg:#fff;--mut:rgba(255,255,255,.62);--line:rgba(255,255,255,.14);--glass:rgba(0,0,0,.46);\
position:relative;width:100%;height:100%;min-height:320px;background:var(--bg);color:var(--fg);overflow:hidden;\
font-family:"Inter","SF Pro Display",-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif;\
-webkit-font-smoothing:antialiased;-webkit-tap-highlight-color:transparent;user-select:none;-webkit-user-select:none;isolation:isolate}\
.dhl *,.dhl *::before,.dhl *::after{box-sizing:border-box}\
.dhl-video{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;background:#000}\
.dhl-video.dhl-mirror{transform:scaleX(-1)}\
@media (min-width:820px){.dhl-video{object-fit:contain}}\
.dhl-shade-top,.dhl-shade-bot{position:absolute;left:0;right:0;pointer-events:none;z-index:1}\
.dhl-shade-top{top:0;height:120px;background:linear-gradient(rgba(0,0,0,.55),transparent)}\
.dhl-shade-bot{bottom:0;height:170px;background:linear-gradient(transparent,rgba(0,0,0,.6))}\
.dhl-top{position:absolute;top:0;left:0;right:0;z-index:3;display:flex;align-items:center;gap:10px;\
padding:max(14px,env(safe-area-inset-top)) 14px 0}\
.dhl-who{display:flex;align-items:center;gap:10px;min-width:0;padding:4px 12px 4px 4px;border-radius:999px;background:var(--glass);\
backdrop-filter:blur(12px);-webkit-backdrop-filter:blur(12px);border:1px solid var(--line)}\
.dhl-ava{width:32px;height:32px;border-radius:50%;background:#1a1a1a center/cover no-repeat;flex:none;display:grid;place-items:center;\
font-weight:600;font-size:13px;color:var(--fg)}\
.dhl-name{font-size:14px;font-weight:600;letter-spacing:-.01em;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:42vw}\
.dhl-spacer{flex:1}\
.dhl-pill{display:inline-flex;align-items:center;gap:6px;height:28px;padding:0 10px;border-radius:8px;font-size:12px;font-weight:700;\
letter-spacing:.06em;text-transform:uppercase;background:var(--glass);border:1px solid var(--line);\
backdrop-filter:blur(12px);-webkit-backdrop-filter:blur(12px);font-variant-numeric:tabular-nums}\
.dhl-pill svg{width:15px;height:15px}\
.dhl-live{background:var(--g);color:#000;border-color:var(--g)}\
.dhl-live::before{content:"";width:6px;height:6px;border-radius:50%;background:#000;animation:dhl-pulse 1.6s ease-in-out infinite}\
.dhl-off{color:var(--mut)}\
@keyframes dhl-pulse{50%{opacity:.25}}\
.dhl-q{display:inline-flex;align-items:flex-end;gap:2px;height:14px}\
.dhl-q i{display:block;width:3px;border-radius:1px;background:rgba(255,255,255,.28)}\
.dhl-q i:nth-child(1){height:5px}.dhl-q i:nth-child(2){height:9px}.dhl-q i:nth-child(3){height:13px}\
.dhl-q[data-q="3"] i{background:var(--g)}.dhl-q[data-q="2"] i:nth-child(-n+2){background:var(--fg)}\
.dhl-q[data-q="1"] i:nth-child(1){background:#ff5a4f}\
.dhl-bottom{position:absolute;left:0;right:0;bottom:0;z-index:3;display:flex;align-items:center;justify-content:center;gap:14px;\
padding:0 16px max(18px,env(safe-area-inset-bottom))}\
.dhl-btn{appearance:none;border:1px solid var(--line);background:var(--glass);color:var(--fg);width:52px;height:52px;border-radius:50%;\
display:grid;place-items:center;cursor:pointer;backdrop-filter:blur(12px);-webkit-backdrop-filter:blur(12px);\
transition:transform .15s ease,background .2s ease,border-color .2s ease}\
.dhl-btn:active{transform:scale(.92)}\
.dhl-btn:focus-visible,.dhl-cta:focus-visible{outline:2px solid var(--g);outline-offset:2px}\
.dhl-btn.dhl-on-off{background:#fff;color:#000;border-color:#fff}\
.dhl-btn.dhl-danger{background:#fff;color:#000;border-color:#fff}\
.dhl-cta{appearance:none;border:0;height:52px;padding:0 28px;border-radius:999px;background:var(--g);color:#000;font:inherit;\
font-size:16px;font-weight:700;letter-spacing:-.01em;cursor:pointer;transition:transform .15s ease,opacity .2s ease}\
.dhl-cta:active{transform:scale(.96)}\
.dhl-cta[disabled]{opacity:.45;cursor:default}\
.dhl-cta.dhl-ghost{background:#fff}\
.dhl-center{position:absolute;inset:0;z-index:2;display:grid;place-items:center;padding:24px;text-align:center;pointer-events:none}\
.dhl-card{max-width:340px;pointer-events:auto}\
.dhl-title{font-size:22px;font-weight:700;letter-spacing:-.02em;margin:0 0 8px}\
.dhl-sub{font-size:14px;line-height:1.5;color:var(--mut);margin:0 0 20px}\
.dhl-spin{width:28px;height:28px;margin:0 auto 16px;border-radius:50%;border:2px solid rgba(255,255,255,.15);border-top-color:var(--g);\
animation:dhl-rot .9s linear infinite}\
@keyframes dhl-rot{to{transform:rotate(360deg)}}\
.dhl-toast{position:absolute;left:50%;top:calc(max(14px,env(safe-area-inset-top)) + 52px);z-index:4;transform:translate(-50%,-8px);\
opacity:0;transition:opacity .25s ease,transform .25s ease;padding:9px 14px;border-radius:10px;background:#fff;color:#000;\
font-size:13px;font-weight:600;white-space:nowrap;pointer-events:none}\
.dhl-toast.dhl-show{opacity:1;transform:translate(-50%,0)}\
.dhl-timer{font-variant-numeric:tabular-nums}\
.dhl-hidden{display:none!important}\
.dhl.dhl-pseudo-fs{position:fixed!important;inset:0!important;width:100vw!important;height:100dvh!important;z-index:2147483000}\
.dhl.dhl-bare{min-height:0}\
.dhl-bare .dhl-top,.dhl-bare .dhl-bottom,.dhl-bare .dhl-center,.dhl-bare .dhl-toast,.dhl-bare .dhl-shade-top,.dhl-bare .dhl-shade-bot{display:none!important}\
.dhl-bare .dhl-video{object-fit:var(--dhl-fit,cover)}\
.dhl-bare-unmute{position:absolute;left:50%;bottom:16px;transform:translateX(-50%);z-index:3;appearance:none;border:0;border-radius:999px;\
padding:10px 16px;background:rgba(0,0,0,.6);color:#fff;font:inherit;font-size:14px;font-weight:600;cursor:pointer}\
@media (prefers-reduced-motion:reduce){.dhl *{animation:none!important;transition:none!important}}\
';
  function injectCss() {
    if (document.getElementById('dhl-css')) return;
    var s = document.createElement('style');
    s.id = 'dhl-css';
    s.textContent = CSS;
    document.head.appendChild(s);
  }

  // ---------- Bubble bridge ----------
  // Events go to: (1) .on() listeners, (2) window CustomEvent "dispohype:<name>",
  // (3) Toolbox "JavaScript to Bubble" elements named  dhl_<name>  (function bubble_fn_dhl_<name>).
  var BUBBLE_VALUE = {
    room_connected: function (d) { return d.room; },
    room_disconnected: function (d) { return d.reason || 'disconnected'; },
    broadcast_started: function (d) { return d.room; },
    broadcast_ended: function (d) { return d.room; },
    viewer_count_changed: function (d) { return d.count; },
    connection_quality_changed: function (d) { return d.quality; },
    connection_error: function (d) { return d.message; },
    credentials_needed: function (d) { return d.room; },
    status_changed: function (d) { return d.status; },
    audio_blocked_changed: function (d) { return d.blocked ? 'yes' : 'no'; },
    server_starting: function (d) { return d.room; },
    server_ready: function (d) { return d.room; }
  };
  function toBubble(name, data) {
    var fn = window['bubble_fn_dhl_' + name];
    if (typeof fn !== 'function') return;
    try { fn(BUBBLE_VALUE[name] ? BUBBLE_VALUE[name](data) : JSON.stringify(data)); } catch (e) { log('bubble_fn error', e); }
  }

  // =====================================================================
  // Session: one live connection + its UI
  // =====================================================================
  function Session(opts) {
    this.opts = opts;
    this.role = opts.role === 'host' ? 'host' : 'viewer';
    this.room = opts.room || null;
    this.key = this.role + ':' + (opts.room || '');
    this.listeners = {};
    this.creds = opts.credentials || null;
    this.credWaiters = [];
    this.status = 'idle';
    this.live = false;           // host: publishing / viewer: host video on screen
    this.wantLive = false;       // host intends to be live (used for auto re-publish)
    this.destroyed = false;
    this.viewerCount = 0;
    this.tracks = { video: null, audio: null };
    this.facing = 'user';
    this.retry = 0;
    this.lk = null;
    this.lkRoom = null;
    this._timers = [];
    this._buildUi();
    this._bindGlobal();
  }

  Session.prototype.on = function (name, fn) { (this.listeners[name] = this.listeners[name] || []).push(fn); return this; };
  Session.prototype.off = function (name, fn) {
    var l = this.listeners[name]; if (!l) return this;
    this.listeners[name] = fn ? l.filter(function (f) { return f !== fn; }) : []; return this;
  };
  Session.prototype._emit = function (name, data) {
    data = data || {};
    log('event', name, data);
    (this.listeners[name] || []).forEach(function (fn) { try { fn(data); } catch (e) { console.error(e); } });
    (DispoHypeLive._global[name] || []).forEach(function (fn) { try { fn(data); } catch (e) { console.error(e); } });
    try { window.dispatchEvent(new CustomEvent('dispohype:' + name, { detail: data })); } catch (e) { /* old browsers */ }
    toBubble(name, data);
  };
  Session.prototype._setStatus = function (s) {
    if (this.status === s) return;
    this.status = s;
    this.root.setAttribute('data-status', s);
    this._emit('status_changed', { status: s, room: this.room });
  };

  // ---------- credentials ----------
  Session.prototype.provideCredentials = function (c) {
    if (c && c.token && !c.url && config.livekitUrl) c = { url: config.livekitUrl, token: c.token };
    if (!c || !c.token || !c.url) return;
    if (this.creds && this.creds.token === c.token) return; // Bubble re-rendered the bridge: ignore
    var p = jwtPayload(c.token);
    if (p && p.video && p.video.room) {
      if (this.room && p.video.room !== this.room) { log('credentials for another room ignored'); return; }
      this.room = p.video.room;
    }
    this.creds = { url: c.url, token: c.token };
    // Host: show own name/avatar from the server-signed token, so Bubble never has to
    // paste user-controlled text into HTML (avoids quoting/XSS problems).
    if (this.role === 'host' && p && !this.opts.name) {
      var meta = {}; try { meta = JSON.parse(p.metadata || '{}'); } catch (e) { /* ignore */ }
      this._setHostInfo(p.name || '', meta.avatar || '');
    }
    var w = this.credWaiters; this.credWaiters = [];
    w.forEach(function (fn) { fn(); });
  };
  Session.prototype._getCredentials = function () {
    var self = this;
    if (typeof this.opts.tokenProvider === 'function') {
      return Promise.resolve(this.opts.tokenProvider({ room: this.room, role: this.role })).then(function (c) {
        self.creds = null;
        self.provideCredentials(c);
        return self.creds;
      });
    }
    if (tokenFresh(this.creds)) return Promise.resolve(this.creds);
    return new Promise(function (resolve, reject) {
      var t = setTimeout(function () { reject(new Error('Timed out waiting for a live token')); }, 30000);
      self.credWaiters.push(function () { clearTimeout(t); resolve(self.creds); });
      self._emit('credentials_needed', { room: self.room, role: self.role });
    });
  };

  // ---------- connect / reconnect ----------
  Session.prototype.joinRoom = function () {
    var self = this;
    if (this.destroyed) return Promise.reject(new Error('destroyed'));
    if (this.lkRoom && (this.lkRoom.state === 'connected' || this.lkRoom.state === 'connecting' || this.lkRoom.state === 'reconnecting')) {
      return this._joining || Promise.resolve();
    }
    if (this._joining) return this._joining;
    this._setStatus('connecting');
    this._showCenter('connecting');
    this._joining = loadLiveKit().then(function (LK) {
      self.lk = LK;
      return self._getCredentials();
    }).then(function (creds) {
      return self._waitForServer(creds).then(function () { return creds; });
    }).then(function (creds) {
      if (self.destroyed) return;
      self._setStatus('connecting');
      var LK = self.lk;
      var room = new LK.Room({
        adaptiveStream: self.role === 'viewer', // viewers only download the quality their screen needs
        dynacast: true,                          // host stops encoding layers nobody watches
        disconnectOnPageLeave: true,
        videoCaptureDefaults: { facingMode: self.facing, resolution: LK.VideoPresets.h720.resolution },
        publishDefaults: {
          simulcast: true,
          videoSimulcastLayers: [LK.VideoPresets.h180, LK.VideoPresets.h360],
          videoCodec: 'vp8',
          red: true,
          dtx: true
        },
        audioCaptureDefaults: { echoCancellation: true, noiseSuppression: true, autoGainControl: true }
      });
      self.lkRoom = room;
      self._wireRoom(room);
      return room.connect(creds.url, creds.token, { autoSubscribe: self.role === 'viewer' }).then(function () {
        self.retry = 0;
        self._setStatus('connected');
        self._emit('room_connected', { room: room.name, identity: room.localParticipant.identity, role: self.role });
        self._afterConnect();
      });
    }).catch(function (err) {
      self._emit('connection_error', { message: String(err && err.message || err), room: self.room });
      if (!self.destroyed) self._scheduleRejoin(err);
    }).then(function () { self._joining = null; });
    return this._joining;
  };

  // The video server only runs while someone is live (it is started by the host's token
  // request and stops itself when idle). Wait until it answers before connecting.
  Session.prototype._waitForServer = function (creds) {
    var self = this;
    if (config.waitForServer === false) return Promise.resolve();
    var base = String(creds.url).replace(/^ws/, 'http').replace(/\/+$/, '');
    var started = Date.now(), lastWake = Date.now(), announced = false;
    var maxMs = this.role === 'host' ? 6 * 60000 : 60 * 60000;
    function ping() {
      var ctl = window.AbortController ? new AbortController() : null;
      var t = setTimeout(function () { if (ctl) ctl.abort(); }, 4000);
      // no-cors: we only need to know that the server answers at all.
      return fetch(base + '/', { mode: 'no-cors', cache: 'no-store', signal: ctl ? ctl.signal : undefined })
        .then(function () { clearTimeout(t); return true; }, function () { clearTimeout(t); return false; });
    }
    return new Promise(function (resolve, reject) {
      (function loop() {
        if (self.destroyed) return reject(new Error('destroyed'));
        ping().then(function (up) {
          if (up) {
            if (announced) self._emit('server_ready', { room: self.room, waitedMs: Date.now() - started });
            return resolve();
          }
          if (!announced) {
            announced = true;
            self._setStatus('server_starting');
            self._showCenter(self.role === 'host' ? 'server-starting' : 'waiting');
            self._emit('server_starting', { room: self.room });
          }
          if (Date.now() - started > maxMs) return reject(new Error('video server did not start'));
          if (self.role === 'host' && Date.now() - lastWake > 90000) { lastWake = Date.now(); self._rewake(); }
          self._serverT = setTimeout(loop, 3000);
        });
      })();
    });
  };
  // Still not up after 90 s (e.g. it was shutting down when asked): ask the token
  // service again, which starts the server again.
  Session.prototype._rewake = function () {
    if (typeof this.opts.tokenProvider === 'function') {
      Promise.resolve(this.opts.tokenProvider({ room: this.room, role: this.role })).catch(function () {});
    } else {
      this._emit('credentials_needed', { room: this.room, role: this.role });
    }
  };

  Session.prototype._scheduleRejoin = function (err) {
    var self = this;
    if (this.destroyed || this._ended) return;
    var msg = String(err && err.message || err || '');
    // Permanent failures: do not hammer the server.
    if (/401|403|unauthori|not allowed|permission/i.test(msg) || this.retry >= 8) {
      this._setStatus('failed');
      this._showCenter('failed', msg);
      return;
    }
    var delay = Math.min(15000, 1000 * Math.pow(2, this.retry++)) + Math.random() * 400;
    this._setStatus('reconnecting');
    this._toast('Reconnecting…');
    this.creds = tokenFresh(this.creds) ? this.creds : null; // ask for a fresh token if needed
    clearTimeout(this._rejoinT);
    this._rejoinT = setTimeout(function () {
      if (self.lkRoom) { self._unwire(); self.lkRoom = null; }
      self.joinRoom();
    }, delay);
  };

  Session.prototype._wireRoom = function (room) {
    var self = this, E = this.lk.RoomEvent;
    var h = this._handlers = {};
    h[E.Reconnecting] = function () { self._setStatus('reconnecting'); self._toast('Connection unstable — reconnecting…', true); };
    h[E.Reconnected] = function () { self._setStatus('connected'); self._toast('Back online'); self._refreshCount(); };
    h[E.Disconnected] = function (reason) {
      var R = self.lk.DisconnectReason || {};
      self._emit('room_disconnected', { room: self.room, reason: reasonName(self.lk, reason) });
      if (self.destroyed || self._leaving) return;
      if (reason === R.ROOM_DELETED || reason === R.PARTICIPANT_REMOVED || reason === R.DUPLICATE_IDENTITY) {
        self._setStatus('disconnected');
        self._showCenter(reason === R.DUPLICATE_IDENTITY ? 'duplicate' : 'removed');
        return;
      }
      self._scheduleRejoin(new Error('disconnected'));
    };
    h[E.ConnectionQualityChanged] = function (q, p) {
      if (!p || !p.isLocal) return;
      self._setQuality(q);
    };
    h[E.ParticipantConnected] = function (p) {
      self._refreshCount();
      if (self.role === 'viewer' && isHost(p)) self._setHostInfo(p.name || p.identity, participantAvatar(p));
    };
    h[E.ParticipantDisconnected] = function (p) {
      self._refreshCount();
      if (self.role === 'viewer' && isHost(p) && self.live) {
        // Host vanished without saying "ended": most likely their network dropped.
        self._hostGone(false);
      }
    };
    h[E.TrackSubscribed] = function (track, pub, p) { if (self.role === 'viewer') self._onRemoteTrack(track, p); };
    h[E.TrackUnsubscribed] = function (track, pub, p) {
      if (self.role !== 'viewer') return;
      track.detach();
      if (track.kind === 'video' && isHost(p)) self._hostGone(false);
    };
    h[E.TrackMuted] = function (pub, p) { if (self.role === 'viewer' && pub.kind === 'video' && isHost(p)) self._showCenter('paused'); };
    h[E.TrackUnmuted] = function (pub, p) { if (self.role === 'viewer' && pub.kind === 'video' && isHost(p)) self._hideCenter(); };
    h[E.AudioPlaybackStatusChanged] = function () { self._syncAudioGate(); };
    h[E.DataReceived] = function (payload, p, kind, topic) {
      if (topic !== CONTROL_TOPIC || !p || !isHost(p)) return; // only trust control messages from the host role
      var msg; try { msg = JSON.parse(new TextDecoder().decode(payload)); } catch (e) { return; }
      if (msg.t === 'ended' && self.role === 'viewer') self._hostGone(true);
    };
    h[E.MediaDevicesError] = function (e) { self._emit('connection_error', { message: 'Camera/mic error: ' + (e && e.message), room: self.room }); };
    Object.keys(h).forEach(function (k) { room.on(k, h[k]); });
  };
  Session.prototype._unwire = function () {
    var room = this.lkRoom, h = this._handlers || {};
    if (room) Object.keys(h).forEach(function (k) { room.off(k, h[k]); });
  };

  function reasonName(LK, r) {
    var R = LK.DisconnectReason || {};
    for (var k in R) if (R[k] === r && isNaN(Number(k))) return k.toLowerCase();
    return 'unknown';
  }

  Session.prototype._afterConnect = function () {
    var self = this;
    this._refreshCount();
    clearInterval(this._countT);
    this._countT = setInterval(function () { self._refreshCount(); }, 3000);
    if (this.role === 'host') {
      this._hideCenter();
      if (this.wantLive) this._publish(); // came back after a drop while live
      else this._renderHostReady();
    } else {
      this._syncAudioGate();
      var host = this._findHost();
      if (!host) this._showCenter('waiting');
      else {
        this._setHostInfo(host.name || host.identity, participantAvatar(host));
        // Already-published tracks arrive through TrackSubscribed; handle the race where they came first.
        host.trackPublications.forEach(function (pub) { if (pub.track && pub.isSubscribed) self._onRemoteTrack(pub.track, host); });
        if (!this.live) this._showCenter('waiting');
      }
    }
  };

  Session.prototype._findHost = function () {
    var found = null;
    if (!this.lkRoom) return null;
    this.lkRoom.remoteParticipants.forEach(function (p) { if (!found && isHost(p)) found = p; });
    return found;
  };

  Session.prototype._refreshCount = function () {
    var r = this.lkRoom; if (!r) return;
    // Viewers are visible participants (see server/src/livekit-token.js), so the local
    // participant list is exact and instant. (numParticipants lags by several seconds.)
    var n = r.remoteParticipants.size + 1;
    var hosts = 0;
    if (this.role === 'host') hosts = 1;
    r.remoteParticipants.forEach(function (p) { if (isHost(p)) hosts++; });
    var viewers = Math.max(0, n - hosts);
    if (viewers !== this.viewerCount) {
      this.viewerCount = viewers;
      this.ui.count.lastChild.textContent = fmtCount(viewers);
      this._emit('viewer_count_changed', { count: viewers, room: this.room });
    }
  };

  // ---------- host ----------
  Session.prototype.startPreview = function () {
    var self = this;
    if (this.tracks.video) return Promise.resolve();
    return loadLiveKit().then(function (LK) {
      self.lk = LK;
      return LK.createLocalTracks({
        audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true },
        video: { facingMode: self.facing, resolution: LK.VideoPresets.h720.resolution }
      });
    }).then(function (tracks) {
      tracks.forEach(function (t) { self.tracks[t.kind] = t; });
      if (self.tracks.video) {
        self.tracks.video.attach(self.ui.video);
        self.ui.video.classList.toggle('dhl-mirror', self.facing === 'user');
        self.tracks.video.on('ended', function () { self._toast('Camera stopped — tap the camera button', true); });
      }
      self._syncHostButtons();
      self._emit('preview_started', { room: self.room });
      // Connect now (without publishing): starts the server wait early, and keeps the
      // server from switching itself off while the host gets ready.
      if (self.role === 'host') self.joinRoom();
    }).catch(function (err) {
      var m = err && err.name === 'NotAllowedError'
        ? 'Camera or microphone permission was blocked. Allow it in your browser settings, then try again.'
        : err && err.name === 'NotFoundError' ? 'No camera or microphone was found on this device.'
        : String(err && err.message || err);
      self._showCenter('permission', m);
      self._emit('connection_error', { message: m, room: self.room });
      throw err;
    });
  };

  Session.prototype.startBroadcast = function () {
    var self = this;
    if (this.role !== 'host') return Promise.reject(new Error('Only the host can broadcast'));
    this.wantLive = true;
    this._ended = false;
    this.retry = 0;
    this.ui.cta.disabled = true;
    return this.startPreview().then(function () { return self.joinRoom(); }).then(function () {
      if (self.lkRoom && self.lkRoom.state === 'connected') return self._publish();
    }).catch(function (e) {
      self.wantLive = false; self.ui.cta.disabled = false; throw e;
    });
  };

  Session.prototype._publish = function () {
    // Memoised: _afterConnect (auto re-publish) and startBroadcast can both call this.
    var self = this;
    if (this._publishing) return this._publishing;
    this._publishing = this._doPublish().then(function (r) { self._publishing = null; return r; },
      function (e) { self._publishing = null; throw e; });
    return this._publishing;
  };
  Session.prototype._doPublish = function () {
    var self = this, lp = this.lkRoom.localParticipant, LK = this.lk;
    var jobs = [];
    ['video', 'audio'].forEach(function (k) {
      var t = self.tracks[k];
      if (!t || lp.getTrackPublication(t.source)) return;
      jobs.push(lp.publishTrack(t, k === 'video'
        ? { source: LK.Track.Source.Camera, simulcast: true }
        : { source: LK.Track.Source.Microphone }));
    });
    return Promise.all(jobs).then(function () {
      if (!self.live) {
        self.live = true;
        self.liveSince = self.liveSince || Date.now();
        self._startTimer();
        self._requestWakeLock();
        self._emit('broadcast_started', { room: self.room, at: self.liveSince });
      }
      self._renderHostLive();
    });
  };

  Session.prototype.endBroadcast = function () {
    var self = this;
    if (this.role !== 'host') return Promise.resolve();
    this.wantLive = false;
    var room = this.lkRoom;
    var bye = Promise.resolve();
    if (room && room.state === 'connected') {
      try {
        bye = room.localParticipant.publishData(new TextEncoder().encode(JSON.stringify({ t: 'ended' })),
          { reliable: true, topic: CONTROL_TOPIC }).catch(function () {});
      } catch (e) { /* ignore */ }
    }
    return bye.then(function () {
      var wasLive = self.live;
      self.live = false;
      self._ended = true;
      self._stopTimer();
      self._releaseWakeLock();
      self._stopTracks();
      return self.leaveRoom().then(function () {
        if (wasLive) self._emit('broadcast_ended', { room: self.room, durationMs: Date.now() - (self.liveSince || Date.now()) });
        self.liveSince = null;
        self._showCenter('host-ended');
        self._renderHostIdle();
      });
    });
  };

  Session.prototype.toggleMic = function () {
    var t = this.tracks.audio; if (!t) return Promise.resolve(false);
    var p = t.isMuted ? t.unmute() : t.mute();
    var self = this;
    return Promise.resolve(p).then(function () { self._syncHostButtons(); self._emit('mic_changed', { enabled: !t.isMuted }); return !t.isMuted; });
  };
  Session.prototype.toggleCamera = function () {
    var t = this.tracks.video; if (!t) return Promise.resolve(false);
    var self = this;
    return Promise.resolve(t.isMuted ? t.unmute() : t.mute()).then(function () {
      self._syncHostButtons(); self._emit('camera_changed', { enabled: !t.isMuted }); return !t.isMuted;
    });
  };
  Session.prototype.switchCamera = function () {
    var t = this.tracks.video, self = this; if (!t) return Promise.resolve();
    var next = this.facing === 'user' ? 'environment' : 'user';
    return t.restartTrack({ facingMode: next, resolution: this.lk.VideoPresets.h720.resolution }).then(function () {
      self.facing = next;
      self.ui.video.classList.toggle('dhl-mirror', next === 'user');
    }).catch(function () { self._toast('This device has only one camera'); });
  };

  Session.prototype._stopTracks = function () {
    var self = this;
    ['video', 'audio'].forEach(function (k) {
      var t = self.tracks[k];
      if (t) { try { t.detach(); t.stop(); } catch (e) { /* ignore */ } }
      self.tracks[k] = null;
    });
  };

  Session.prototype._requestWakeLock = function () {
    var self = this;
    if (!('wakeLock' in navigator)) return;
    navigator.wakeLock.request('screen').then(function (l) { self._wake = l; }).catch(function () {});
  };
  Session.prototype._releaseWakeLock = function () { if (this._wake) { this._wake.release().catch(function () {}); this._wake = null; } };

  // ---------- viewer ----------
  Session.prototype._onRemoteTrack = function (track, p) {
    if (!isHost(p)) return;
    if (track.kind === 'video') {
      track.attach(this.ui.video);
      this.ui.video.classList.remove('dhl-mirror');
      this._setHostInfo(p.name || p.identity, participantAvatar(p));
      this._hideCenter();
      if (!this.live) {
        this.live = true;
        this._ended = false;
        this.ui.live.classList.remove('dhl-hidden');
        this._emit('broadcast_started', { room: this.room, host: p.identity });
      }
    } else if (track.kind === 'audio') {
      var a = track.attach();
      a.setAttribute('playsinline', '');
      this.ui.audioBox.appendChild(a);
      this._syncAudioGate();
    }
  };
  Session.prototype._hostGone = function (ended) {
    if (!this.live && !ended) return;
    var was = this.live;
    this.live = false;
    this.ui.live.classList.add('dhl-hidden');
    this.ui.video.srcObject = null;
    if (ended) { if (was || !this._ended) this._emit('broadcast_ended', { room: this.room }); this._ended = true; this._showCenter('ended'); }
    else this._showCenter('host-lost');
  };
  Session.prototype._syncAudioGate = function () {
    var r = this.lkRoom;
    var blocked = !!(r && !r.canPlaybackAudio);
    this.ui.unmute.classList.toggle('dhl-hidden', !blocked || this.opts.unmuteButton === false);
    if (blocked !== this._audioBlocked) { this._audioBlocked = blocked; this._emit('audio_blocked_changed', { blocked: blocked }); }
  };
  Session.prototype.enableAudio = function () {
    var self = this;
    return this.lkRoom ? this.lkRoom.startAudio().then(function () { self._syncAudioGate(); }) : Promise.resolve();
  };
  Session.prototype.toggleFullscreen = function () {
    var root = this.root;
    var d = document;
    if (d.fullscreenElement || d.webkitFullscreenElement) {
      (d.exitFullscreen || d.webkitExitFullscreen).call(d); return;
    }
    if (root.classList.contains('dhl-pseudo-fs')) { root.classList.remove('dhl-pseudo-fs'); return; }
    var req = root.requestFullscreen || root.webkitRequestFullscreen;
    if (req) {
      Promise.resolve(req.call(root)).catch(function () { root.classList.add('dhl-pseudo-fs'); });
    } else {
      root.classList.add('dhl-pseudo-fs'); // iPhone Safari: no element fullscreen, fill the viewport instead
    }
  };

  // ---------- leave / destroy ----------
  Session.prototype.leaveRoom = function () {
    var self = this;
    this._leaving = true;
    clearTimeout(this._rejoinT);
    clearTimeout(this._serverT);
    clearInterval(this._countT);
    var room = this.lkRoom;
    this._unwire();
    this.lkRoom = null;
    return (room ? room.disconnect() : Promise.resolve()).catch(function () {}).then(function () {
      self._leaving = false;
      self._setStatus('idle');
    });
  };

  Session.prototype.destroy = function () {
    if (this.destroyed) return Promise.resolve();
    var self = this;
    var p = this.role === 'host' && this.live ? this.endBroadcast() : this.leaveRoom();
    this.destroyed = true;
    return p.catch(function () {}).then(function () {
      self._stopTracks();
      self._stopTimer();
      self._releaseWakeLock();
      clearInterval(self._watchT);
      self._unbindGlobal();
      if (self.root.parentNode) self.root.parentNode.removeChild(self.root);
      self._emit('destroyed', { room: self.room });
      self.listeners = {};
    });
  };

  // Bubble lifecycle: if the element we live in disappears (page change, hidden
  // group removed) and nobody re-mounts us within 8 s, clean up.
  Session.prototype.attachTo = function (container) {
    container.appendChild(this.root);
    this.container = container;
    var self = this, goneSince = 0;
    clearInterval(this._watchT);
    this._watchT = setInterval(function () {
      if (self.root.isConnected) { goneSince = 0; return; }
      goneSince = goneSince || Date.now();
      if (Date.now() - goneSince > 8000) { log('container removed, destroying'); DispoHypeLive._drop(self); self.destroy(); }
    }, 2000);
  };

  Session.prototype._bindGlobal = function () {
    var self = this;
    this._onOnline = function () { if (self.status === 'reconnecting' || self.status === 'failed') { self.retry = 0; clearTimeout(self._rejoinT); self.joinRoom(); } };
    this._onVisible = function () {
      if (document.visibilityState !== 'visible') return;
      if (self.wantLive && self._wake == null) self._requestWakeLock();
      var v = self.tracks.video;
      // iOS stops the camera while Safari is in the background: restart it on return.
      if (v && v.mediaStreamTrack && v.mediaStreamTrack.readyState === 'ended') {
        v.restartTrack({ facingMode: self.facing }).catch(function () {});
      }
      var a = self.tracks.audio;
      if (a && a.mediaStreamTrack && a.mediaStreamTrack.readyState === 'ended') a.restartTrack().catch(function () {});
    };
    window.addEventListener('online', this._onOnline);
    document.addEventListener('visibilitychange', this._onVisible);
  };
  Session.prototype._unbindGlobal = function () {
    window.removeEventListener('online', this._onOnline);
    document.removeEventListener('visibilitychange', this._onVisible);
  };

  // =====================================================================
  // UI
  // =====================================================================
  Session.prototype._buildUi = function () {
    var self = this, o = this.opts;
    // ui:false = bare player: only the video. Your page draws the rest and listens to events.
    var root = this.root = el('div', 'dhl dhl-' + this.role + (o.ui === false ? ' dhl-bare' : ''));
    if (o.fit) root.style.setProperty('--dhl-fit', o.fit);
    root.setAttribute('data-status', 'idle');
    var video = el('video', 'dhl-video');
    video.autoplay = true; video.muted = true; video.playsInline = true;
    video.setAttribute('playsinline', ''); video.setAttribute('webkit-playsinline', '');
    root.appendChild(video);
    root.appendChild(el('div', 'dhl-shade-top'));
    root.appendChild(el('div', 'dhl-shade-bot'));

    var top = el('div', 'dhl-top');
    var who = el('div', 'dhl-who');
    var ava = el('div', 'dhl-ava');
    var name = el('div', 'dhl-name');
    who.appendChild(ava); who.appendChild(name);
    top.appendChild(who);
    top.appendChild(el('div', 'dhl-spacer'));
    var live = el('span', 'dhl-pill dhl-live dhl-hidden', 'Live');
    var timer = el('span', 'dhl-timer');
    var count = el('span', 'dhl-pill'); count.innerHTML = icon('eye'); count.appendChild(el('span', '', '0'));
    count.setAttribute('aria-label', 'viewers');
    var q = el('span', 'dhl-pill dhl-hidden'); var qb = el('span', 'dhl-q'); qb.innerHTML = '<i></i><i></i><i></i>'; q.appendChild(qb);
    q.setAttribute('aria-label', 'connection quality');
    top.appendChild(live); top.appendChild(count); top.appendChild(q);
    root.appendChild(top);

    var toast = el('div', 'dhl-toast');
    root.appendChild(toast);

    var center = el('div', 'dhl-center');
    var card = el('div', 'dhl-card');
    center.appendChild(card);
    root.appendChild(center);

    var bottom = el('div', 'dhl-bottom');
    root.appendChild(bottom);
    var audioBox = el('div', 'dhl-hidden');
    root.appendChild(audioBox);

    this.ui = { video: video, top: top, ava: ava, name: name, live: live, timer: timer, count: count, q: q, qb: qb,
      toast: toast, center: center, card: card, bottom: bottom, audioBox: audioBox };

    this._setHostInfo(o.hostName || (this.role === 'host' ? (o.name || 'You') : ''), o.hostAvatar || o.avatar || '');

    if (this.role === 'host') {
      live.appendChild(timer);
      var mic = iconButton('mic', 'Microphone'), cam = iconButton('cam', 'Camera'), flip = iconButton('flip', 'Switch camera');
      var end = iconButton('end', 'End broadcast', 'dhl-danger');
      var cta = el('button', 'dhl-cta', 'Go live'); cta.type = 'button';
      mic.onclick = function () { self.toggleMic(); };
      cam.onclick = function () { self.toggleCamera(); };
      flip.onclick = function () { self.switchCamera(); };
      end.onclick = function () { if (!o.confirmEnd || window.confirm('End your live broadcast?')) self.endBroadcast(); };
      cta.onclick = function () { self.startBroadcast().catch(function () {}); };
      [mic, cam, flip, cta, end].forEach(function (b) { bottom.appendChild(b); });
      Object.assign(this.ui, { mic: mic, cam: cam, flip: flip, end: end, cta: cta });
      q.classList.remove('dhl-hidden');
      this._renderHostIdle();
    } else {
      var full = iconButton('full', 'Full screen');
      var unmute = el('button', 'dhl-cta dhl-ghost dhl-hidden'); unmute.type = 'button';
      unmute.innerHTML = '<span style="display:inline-flex;align-items:center;gap:8px">' + icon('sound') + '<span>Tap for sound</span></span>';
      full.onclick = function () { self.toggleFullscreen(); };
      unmute.onclick = function () { self.enableAudio(); };
      bottom.appendChild(unmute);
      bottom.appendChild(full);
      bottom.style.justifyContent = 'space-between';
      if (o.ui === false) { unmute.className = 'dhl-bare-unmute dhl-hidden'; unmute.textContent = 'Tap for sound'; root.appendChild(unmute); }
      Object.assign(this.ui, { full: full, unmute: unmute });
      this._showCenter('connecting');
    }
  };

  Session.prototype._setHostInfo = function (name, avatar) {
    this.ui.name.textContent = name || '';
    this.ui.ava.textContent = '';
    this.ui.ava.style.backgroundImage = '';
    if (avatar && /^(https:)?\/\//.test(avatar)) {
      this.ui.ava.style.backgroundImage = 'url("' + encodeURI(avatar.indexOf('//') === 0 ? 'https:' + avatar : avatar).replace(/"/g, '%22') + '")';
    } else if (name) this.ui.ava.textContent = name.trim().charAt(0).toUpperCase();
    this.ui.top.firstChild.classList.toggle('dhl-hidden', !name);
  };

  Session.prototype._setQuality = function (q) {
    var map = { excellent: 3, good: 2, poor: 1, lost: 0 };
    var key = String(q).toLowerCase();
    this.ui.qb.setAttribute('data-q', map[key] != null ? map[key] : 2);
    this.ui.q.classList.remove('dhl-hidden');
    this._emit('connection_quality_changed', { quality: key, room: this.room });
    if (key === 'poor' && this.role === 'host') this._toast('Weak connection — viewers may see lower quality');
  };

  Session.prototype._toast = function (msg, sticky) {
    var t = this.ui.toast;
    t.textContent = msg;
    t.classList.add('dhl-show');
    clearTimeout(this._toastT);
    if (!sticky) this._toastT = setTimeout(function () { t.classList.remove('dhl-show'); }, 2600);
  };

  var COPY = {
    connecting: ['', 'Connecting…', true],
    'server-starting': ['Starting the studio', 'Getting your video server ready. This takes about a minute.', true],
    waiting: ['Starting soon', 'The host isn’t live yet. Stay here — the stream will appear automatically.', false],
    'host-lost': ['Host reconnecting', 'The host’s connection dropped. Hang tight.', true],
    paused: ['Camera paused', 'The host turned their camera off for a moment.', false],
    ended: ['Live ended', 'Thanks for watching.', false],
    'host-ended': ['You’re offline', 'Your broadcast has ended.', false],
    'host-ready': ['Ready when you are', 'Check your framing and sound, then go live.', false],
    'host-start': ['Set up your camera', 'We’ll ask for camera and microphone access.', false],
    permission: ['Camera blocked', '', false],
    failed: ['Couldn’t connect', '', false],
    removed: ['You were removed', 'You can no longer view this live.', false],
    duplicate: ['Opened elsewhere', 'This live is open in another tab or device.', false]
  };
  Session.prototype._showCenter = function (kind, detail) {
    var c = COPY[kind] || ['', '', false], card = this.ui.card, self = this;
    card.textContent = '';
    if (c[2]) card.appendChild(el('div', 'dhl-spin'));
    if (c[0]) card.appendChild(el('h3', 'dhl-title', c[0]));
    var sub = detail || c[1];
    if (sub) card.appendChild(el('p', 'dhl-sub', sub));
    if (kind === 'host-start') {
      var b = el('button', 'dhl-cta', 'Enable camera'); b.type = 'button';
      b.onclick = function () { self.startPreview().then(function () { self._renderHostReady(); }).catch(function () {}); };
      card.appendChild(b);
    }
    if (kind === 'failed' || kind === 'ended' && this.role === 'viewer') {
      var r = el('button', 'dhl-cta dhl-ghost', kind === 'failed' ? 'Try again' : 'Rejoin'); r.type = 'button';
      r.onclick = function () { self.retry = 0; self._ended = false; self.leaveRoom().then(function () { self.joinRoom(); }); };
      card.appendChild(r);
    }
    this.ui.center.classList.remove('dhl-hidden');
    this.ui.center.setAttribute('data-kind', kind);
  };
  Session.prototype._hideCenter = function () { this.ui.center.classList.add('dhl-hidden'); };

  Session.prototype._renderHostIdle = function () {
    var u = this.ui;
    u.live.classList.add('dhl-hidden');
    u.end.classList.add('dhl-hidden');
    u.cta.classList.toggle('dhl-hidden', !this.tracks.video); // "Enable camera" comes first
    u.cta.disabled = false; u.cta.textContent = 'Go live';
    this._syncHostButtons();
    if (!this.tracks.video && this.status !== 'connecting') this._showCenter(this._ended ? 'host-ended' : 'host-start');
    if (this._ended) { var self = this; setTimeout(function () { if (!self.live && !self.destroyed) { self._ended = false; self._showCenter('host-start'); } }, 3500); }
  };
  Session.prototype._renderHostReady = function () {
    this._hideCenter();
    if (!this.live) { this.ui.cta.disabled = false; this.ui.cta.classList.remove('dhl-hidden'); }
    this._syncHostButtons();
    if (!this.tracks.video) this._showCenter('host-start');
  };
  Session.prototype._renderHostLive = function () {
    var u = this.ui;
    this._hideCenter();
    u.live.classList.remove('dhl-hidden');
    u.cta.classList.add('dhl-hidden');
    u.end.classList.remove('dhl-hidden');
    this._syncHostButtons();
  };
  Session.prototype._syncHostButtons = function () {
    var u = this.ui, a = this.tracks.audio, v = this.tracks.video;
    if (!u.mic) return;
    var has = !!v;
    [u.mic, u.cam, u.flip].forEach(function (b) { b.classList.toggle('dhl-hidden', !has); });
    var micOff = a && a.isMuted, camOff = v && v.isMuted;
    u.mic.innerHTML = icon(micOff ? 'micOff' : 'mic'); u.mic.classList.toggle('dhl-on-off', !!micOff);
    u.mic.setAttribute('aria-pressed', micOff ? 'true' : 'false');
    u.cam.innerHTML = icon(camOff ? 'camOff' : 'cam'); u.cam.classList.toggle('dhl-on-off', !!camOff);
    u.cam.setAttribute('aria-pressed', camOff ? 'true' : 'false');
    var multi = navigator.mediaDevices && /iPhone|iPad|Android|Mobile/i.test(navigator.userAgent);
    if (!multi) u.flip.classList.add('dhl-hidden');
  };
  Session.prototype._startTimer = function () {
    var self = this;
    this._stopTimer();
    var tick = function () { self.ui.timer.textContent = ' ' + fmtTime(Date.now() - self.liveSince); };
    tick(); this._timerT = setInterval(tick, 1000);
  };
  Session.prototype._stopTimer = function () { clearInterval(this._timerT); this.ui.timer.textContent = ''; };

  // =====================================================================
  // Public facade
  // =====================================================================
  var sessions = [];
  var DispoHypeLive = {
    __dhl: true,
    version: VERSION,
    _global: {},
    current: null,

    /** Optional: { livekitUrl (defaults to this script's server), livekitClientUrl, debug } */
    configure: function (c) { Object.assign(config, c || {}); return this; },

    /**
     * Mount a host or viewer stage.
     * @param {object} o
     *  role: 'host' | 'viewer'
     *  container: CSS selector or element
     *  room: room name (e.g. 'evt-' + Bubble event id). Optional if the token carries it.
     *  credentials: { url, token }       – or call provideCredentials() later (Bubble bridge)
     *  tokenProvider: async () => ({url, token})  – for non-Bubble pages (demo)
     *  name / avatar: host's own display (host role); hostName / hostAvatar: shown to viewers before video
     *  autoJoin: viewer connects immediately (default true)
     * Calling init() again with the same role+room re-uses the live session and just moves
     * it into the new container, so a Bubble re-render does not drop the stream.
     */
    init: function (o) {
      o = o || {};
      injectCss();
      var container = resolveEl(o.container);
      if (!container) throw new Error('DispoHypeLive.init: container not found: ' + o.container);
      var key = (o.role === 'host' ? 'host' : 'viewer') + ':' + (o.room || '');
      var existing = sessions.filter(function (s) { return !s.destroyed && s.key === key; })[0];
      if (!o.room && !existing) throw new Error('DispoHypeLive.init: room is required');
      if (existing) {
        if (existing.root.parentNode !== container) existing.attachTo(container);
        if (o.credentials) existing.provideCredentials(o.credentials);
        this.current = existing;
        return existing;
      }
      // Different room or role on the same page: close the old one first.
      sessions.slice().forEach(function (s) { if (!s.destroyed && (s.container === container || s.role === (o.role || 'viewer'))) { DispoHypeLive._drop(s); s.destroy(); } });
      var s = new Session(o);
      sessions.push(s);
      s.attachTo(container);
      this.current = s;
      if (s.role === 'viewer' && o.autoJoin !== false) s.joinRoom();
      return s;
    },

    _drop: function (s) {
      sessions = sessions.filter(function (x) { return x !== s; });
      if (this.current === s) this.current = sessions[sessions.length - 1] || null;
    },

    /** Bubble token bridge calls this whenever the dynamic token changes. */
    provideCredentials: function (c) {
      var p = c && c.token ? jwtPayload(c.token) : null;
      var room = p && p.video && p.video.room;
      var role = p && p.video && p.video.canPublish ? 'host' : 'viewer';
      var target = sessions.filter(function (s) { return !s.destroyed && s.role === role && (!s.room || s.room === room); })[0];
      if (target) target.provideCredentials(c);
      else pendingCreds = c; // the stage has not mounted yet: keep for init()
    },

    on: function (name, fn) { (this._global[name] = this._global[name] || []).push(fn); return this; },
    off: function (name, fn) { var l = this._global[name]; if (l) this._global[name] = fn ? l.filter(function (f) { return f !== fn; }) : []; return this; },

    joinRoom: function () { return req(this).joinRoom(); },
    leaveRoom: function () { return req(this).leaveRoom(); },
    startPreview: function () { return req(this).startPreview(); },
    startBroadcast: function () { return req(this).startBroadcast(); },
    endBroadcast: function () { return req(this).endBroadcast(); },
    toggleMic: function () { return req(this).toggleMic(); },
    toggleCamera: function () { return req(this).toggleCamera(); },
    switchCamera: function () { return req(this).switchCamera(); },
    enableAudio: function () { return req(this).enableAudio(); },
    getState: function () {
      var s = this.current;
      return s ? { role: s.role, room: s.room, status: s.status, live: s.live, viewerCount: s.viewerCount } : null;
    },
    destroy: function () {
      var all = sessions.slice(); sessions = []; this.current = null;
      return Promise.all(all.map(function (s) { return s.destroy(); }));
    }
  };
  var pendingCreds = null;
  var origInit = DispoHypeLive.init;
  DispoHypeLive.init = function (o) {
    var s = origInit.call(DispoHypeLive, o);
    if (pendingCreds) { var c = pendingCreds; pendingCreds = null; DispoHypeLive.provideCredentials(c); }
    return s;
  };
  function req(api) { if (!api.current) throw new Error('DispoHypeLive: call init() first'); return api.current; }

  window.DispoHypeLive = DispoHypeLive;
  // Let page code that loaded before the SDK queue work: window.dhlQueue = [fn, ...]
  var q = window.dhlQueue || [];
  window.dhlQueue = { push: function (fn) { try { fn(DispoHypeLive); } catch (e) { console.error(e); } } };
  q.forEach(function (fn) { window.dhlQueue.push(fn); });
  try { window.dispatchEvent(new CustomEvent('dispohype:ready')); } catch (e) { /* ignore */ }
})();
