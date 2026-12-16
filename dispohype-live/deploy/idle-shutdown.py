#!/usr/bin/env python3
"""Stops this video server when nobody is live, so EC2 only bills while you stream.

Run every minute by the systemd timer installed by server-setup.sh.
Rules (minutes are configurable in .env):
  * never within BOOT_GRACE_MIN after boot (default 15): gives the host time to set up
  * someone publishing video in any room       -> keep running
  * people connected but nobody publishing      -> stop after LOBBY_MAX_MIN (default 60),
                                                    e.g. a host tab left open by mistake
  * nobody connected                            -> stop after IDLE_MIN (default 10)
"Stop" = OS power-off; EC2 then moves the instance to "stopped" (no compute charges).
The next host token request (AWS Lambda) starts it again.
Set DRY_RUN=1 to only print the decision.
"""
import base64, hashlib, hmac, json, os, subprocess, sys, time, urllib.request

ENV_FILE = os.environ.get('ENV_FILE', '/opt/dispohype/.env')
STATE = os.environ.get('STATE_FILE', '/run/dispohype-idle.json')   # /run is cleared on every boot
LIVEKIT = os.environ.get('LIVEKIT_HTTP', 'http://127.0.0.1:7880')


def load_env(path):
    env = {}
    try:
        for line in open(path):
            line = line.strip()
            if line and not line.startswith('#') and '=' in line:
                k, v = line.split('=', 1)
                env[k.strip()] = v.strip()
    except FileNotFoundError:
        pass
    env.update({k: v for k, v in os.environ.items() if k in ('LIVEKIT_API_KEY', 'LIVEKIT_API_SECRET', 'IDLE_MIN', 'LOBBY_MAX_MIN', 'BOOT_GRACE_MIN')})
    return env


def b64(b):
    return base64.urlsafe_b64encode(b).rstrip(b'=').decode()


def admin_token(key, secret):
    now = int(time.time())
    head = b64(json.dumps({'alg': 'HS256', 'typ': 'JWT'}).encode())
    body = b64(json.dumps({'iss': key, 'sub': 'idle-check', 'nbf': now - 10, 'exp': now + 60,
                           'video': {'roomList': True}}).encode())
    sig = b64(hmac.new(secret.encode(), f'{head}.{body}'.encode(), hashlib.sha256).digest())
    return f'{head}.{body}.{sig}'


def list_rooms(env):
    req = urllib.request.Request(LIVEKIT + '/twirp/livekit.RoomService/ListRooms', data=b'{}', method='POST',
                                 headers={'Content-Type': 'application/json',
                                          'Authorization': 'Bearer ' + admin_token(env['LIVEKIT_API_KEY'], env['LIVEKIT_API_SECRET'])})
    with urllib.request.urlopen(req, timeout=5) as r:
        return json.load(r).get('rooms', [])


def uptime_min():
    with open('/proc/uptime') as f:
        return float(f.read().split()[0]) / 60


def main():
    env = load_env(ENV_FILE)
    idle_min = float(env.get('IDLE_MIN', 10))
    lobby_max = float(env.get('LOBBY_MAX_MIN', 60))
    grace = float(env.get('BOOT_GRACE_MIN', 15))
    try:
        state = json.load(open(STATE))
    except Exception:
        state = {}
    now = time.time()

    try:
        rooms = list_rooms(env)
        publishers = sum(int(r.get('num_publishers', r.get('numPublishers', 0)) or 0) for r in rooms)
        participants = sum(int(r.get('num_participants', r.get('numParticipants', 0)) or 0) for r in rooms)
    except Exception as e:  # LiveKit not answering: count as empty, so a broken server still stops
        print(f'livekit check failed: {e}', file=sys.stderr)
        publishers = participants = 0

    if publishers > 0:
        mode = 'live'
    elif participants > 0:
        mode = 'lobby'
    else:
        mode = 'empty'
    if state.get('mode') != mode:
        state = {'mode': mode, 'since': now}
    minutes = (now - state['since']) / 60
    up = uptime_min()

    stop = False
    if up >= grace:
        if mode == 'empty' and minutes >= idle_min:
            stop = True
        elif mode == 'lobby' and minutes >= lobby_max:
            stop = True

    json.dump(state, open(STATE, 'w'))
    print(json.dumps({'mode': mode, 'for_min': round(minutes, 1), 'uptime_min': round(up, 1),
                      'publishers': publishers, 'participants': participants, 'stop': stop}))
    if stop and os.environ.get('DRY_RUN') != '1':
        subprocess.run(['systemctl', 'poweroff'], check=False)


if __name__ == '__main__':
    main()
