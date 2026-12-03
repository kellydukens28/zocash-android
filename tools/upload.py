#!/usr/bin/env python3
"""Voye APK siyen an sou sèvè ZoCash la (oswa make build la echwe)."""
import glob, os, sys
import requests

SERVER = os.environ['ZC_SERVER'].rstrip('/')
H = {'X-Build-Token': os.environ['ZC_BUILD_TOKEN']}
BUILD = os.environ.get('ZC_BUILD_ID', '0')
API = SERVER + '/api/app/build.php'

if len(sys.argv) > 1 and sys.argv[1] == 'fail':
    log = os.environ.get('ZC_LOG', 'Build la echwe. Gade jounal GitHub Actions la.')
    requests.post(API, headers=H, data={'action': 'status', 'build': BUILD, 'status': 'failed', 'message': log[-1500:]}, timeout=30)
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
