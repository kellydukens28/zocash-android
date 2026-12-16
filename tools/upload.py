#!/usr/bin/env python3
"""Voye APK siyen an sou sèvè ZoCash la (oswa make build la echwe)."""
import glob, os, sys, time
import requests

SERVER = os.environ['ZC_SERVER'].rstrip('/')
H = {'X-Build-Token': os.environ.get('ZC_BUILD_TOKEN', ''), 'User-Agent': 'Mozilla/5.0 (ZoCashBuilder; GitHub Actions)'}
BUILD = os.environ.get('ZC_BUILD_ID', '0')
API = SERVER + '/api/app/build.php'

def summary():
    """Rale liy erè ki enpòtan yo nan jounal yo (prepare, gradle, upload)."""
    out = []
    for name in ('prep.log', 'build.log', 'upload.log'):
        if not os.path.exists(name):
            continue
        lines = open(name, encoding='utf-8', errors='replace').read().splitlines()
        keep = []
        for i, l in enumerate(lines):
            t = l.strip()
            if (': error:' in t or t.startswith('e: ') or 'ERROR:' in t or 'Traceback' in t or t.startswith('SystemExit')
                    or 'Preparasyon echwe' in t or 'Sèvè a' in t or ' erè ' in t or 'HTTP ' in t and 'error' in t.lower()):
                keep.append(t)
            if t.startswith('* What went wrong'):
                keep.extend(x.strip() for x in lines[i + 1:i + 8] if x.strip() and not x.startswith('* Try'))
        if not keep and lines:
            keep = [x.strip() for x in lines[-6:] if x.strip()]
        if keep:
            out.append('[%s] ' % name + ' | '.join(dict.fromkeys(keep))[:900])
    names = {'mask': 'Kache token', 'checkout': 'Telechaje kòd la', 'java': 'Enstale Java 17', 'python': 'Enstale Python',
             'sdkcheck': 'Tcheke Android SDK', 'sdk': 'Enstale Android SDK', 'gradle': 'Enstale Gradle 8.11.1',
             'prepare': 'Prepare resous (koneksyon ak sèvè a)', 'build': 'Konpile APK ak AAB', 'upload': 'Voye APK sou sèvè a'}
    try:
        import json
        steps = json.loads(os.environ.get('ZC_STEPS', '{}') or '{}')
        bad = [k for k, v in steps.items() if (v or {}).get('outcome') == 'failure']
        if bad:
            out.insert(0, 'Etap ki echwe: ' + ', '.join(names.get(k, k) for k in bad))
    except Exception:
        pass
    if os.path.exists('pip.log') and not os.path.exists('prep.log'):
        out.append('[pip] ' + open('pip.log', errors='replace').read()[-600:])
    return '\n'.join(out) or 'Build la echwe nan yon etap enstalasyon GitHub (pa nan kòd ZoCash la).'


if len(sys.argv) > 1 and sys.argv[1] == 'fail':
    msg = summary()
    for line in msg.splitlines():
        print('::error title=ZoCash build::' + line.replace('%', '%25').replace('\r', '').replace('\n', ' '))
    try:
        requests.post(API, headers=H, data={'action': 'status', 'build': BUILD, 'status': 'failed', 'message': msg[-1500:]}, timeout=30)
    except Exception as e:
        print('status error', e)
    sys.exit(0)

def status(msg):
    try:
        requests.post(API, headers=H, data={'action': 'status', 'build': BUILD, 'status': 'running', 'message': msg}, timeout=(10, 20))
    except Exception as e:
        print('status error', e)


def send_extra(kind, path, mime):
    """Voye AAB la oswa mapping la APRE APK la. Si sa pa pase, build la rete bon (APK a deja sou sèvè a)."""
    if not path or not os.path.exists(path):
        print('%s: pa jwenn fichye a' % kind)
        return False
    name = os.path.basename(path)
    data = open(path, 'rb').read()
    if kind == 'mapping':
        # Konprese mapping lan: pi piti, epi pare-feu (ModSecurity) pa analize tèks la
        import gzip
        data = gzip.compress(data, 9)
        name += '.gz'
        mime = 'application/gzip'
    for attempt in range(2):
        try:
            r = requests.post(API, headers=H, data={'action': 'artifact', 'kind': kind, 'build': BUILD},
                              files={'file': (name, data, mime)}, timeout=(15, 120))
            print(kind, len(data), r.status_code, r.text[:200])
            if r.status_code == 200:
                return True
        except Exception as e:
            print(kind, 'erè', e)
    print('::warning title=ZoCash build::%s pa t ka voye sou sèvè a (APK a pare kanmenm)' % kind)
    return False


apks = glob.glob('app/build/outputs/apk/release/*.apk')
apks = [a for a in apks if 'unsigned' not in a] or apks
if not apks:
    requests.post(API, headers=H, data={'action': 'status', 'build': BUILD, 'status': 'failed', 'message': 'Pa jwenn APK la apre build la.'}, timeout=30)
    sys.exit(1)
status('Ap voye APK la sou sèvè a')
r = None
last_err = ''
for attempt in range(5):
    if attempt:
        wait = 5 * attempt * attempt   # 5, 20, 45, 80 s: kite koneksyon an refè
        print('apk nouvo eseye nan %d s (eseye %d/5)' % (wait, attempt + 1))
        time.sleep(wait)
    try:
        with open(apks[0], 'rb') as f:
            r = requests.post(API, headers=H, data={'action': 'upload', 'build': BUILD, 'run_url': os.environ.get('RUN_URL', '')},
                              files={'apk': ('app.apk', f, 'application/vnd.android.package-archive')}, timeout=(20, 300))
        print('apk', os.path.getsize(apks[0]), r.status_code, r.text[:300])
        if r.status_code == 200:
            break
        last_err = 'HTTP %d %s' % (r.status_code, r.text[:160])
        if r.status_code in (401, 403, 404, 409, 422):
            break   # sèvè a reponn klè: pa bezwen eseye ankò
    except Exception as e:
        r = None
        last_err = '%s: %s' % (type(e).__name__, str(e)[:200])
        print('apk erè', last_err)
apk_ok = r is not None and r.status_code == 200

# AAB (Google Play) ak mapping: yo voye MENM SI APK la pa t pase (se AAB a Play mande).
aabs = glob.glob('app/build/outputs/bundle/release/*.aab')
send_extra('aab', aabs[0] if aabs else None, 'application/octet-stream')
send_extra('mapping', 'app/build/outputs/mapping/release/mapping.txt', 'text/plain')

if not apk_ok:
    raise SystemExit('Sèvè a pa resevwa APK la (%s). AAB la voye apa (admin → bouton AAB) epi li sove sou GitHub tou: paj run la, pati Artifacts.' % (last_err or 'pa gen repons'))
