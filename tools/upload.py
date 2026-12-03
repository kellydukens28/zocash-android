#!/usr/bin/env python3
"""Voye APK siyen an sou sèvè ZoCash la (oswa make build la echwe)."""
import glob, os, sys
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
                    or 'Preparasyon echwe' in t or 'Sèvè a' in t or 'HTTP ' in t and 'error' in t.lower()):
                keep.append(t)
            if t.startswith('* What went wrong'):
                keep.extend(x.strip() for x in lines[i + 1:i + 8] if x.strip() and not x.startswith('* Try'))
        if not keep and lines:
            keep = [x.strip() for x in lines[-6:] if x.strip()]
        if keep:
            out.append('[%s] ' % name + ' | '.join(dict.fromkeys(keep))[:900])
    return '\n'.join(out) or 'Build la echwe anvan prepare/gradle (gade jounal GitHub la).'


if len(sys.argv) > 1 and sys.argv[1] == 'fail':
    msg = summary()
    for line in msg.splitlines():
        print('::error title=ZoCash build::' + line.replace('%', '%25').replace('\r', '').replace('\n', ' '))
    try:
        requests.post(API, headers=H, data={'action': 'status', 'build': BUILD, 'status': 'failed', 'message': msg[-1500:]}, timeout=30)
    except Exception as e:
        print('status error', e)
    sys.exit(0)

apks = glob.glob('app/build/outputs/apk/release/*.apk')
apks = [a for a in apks if 'unsigned' not in a] or apks
if not apks:
    requests.post(API, headers=H, data={'action': 'status', 'build': BUILD, 'status': 'failed', 'message': 'Pa jwenn APK la apre build la.'}, timeout=30)
    sys.exit(1)
with open(apks[0], 'rb') as f:
    r = requests.post(API, headers=H, data={'action': 'upload', 'build': BUILD, 'run_url': os.environ.get('RUN_URL', '')},
                      files={'apk': ('app.apk', f, 'application/vnd.android.package-archive')}, timeout=300)
print(r.status_code, r.text[:300])
r.raise_for_status()
