#!/usr/bin/env python3
"""
ZoCash — prepare build APK la apati admin lan.
1. Pran konfigirasyon app la (non, koulè, splash, ikòn, vèsyon...) sou sèvè ZoCash la.
2. Kreye resous Android yo (ikòn, splash, ikòn notifikasyon, tèks, koulè).
3. Prepare kle siyati a (keystore). Si pa gen youn, li kreye l epi li voye l sou sèvè a pou sove l.
Varyab anviwònman: ZC_SERVER, ZC_BUILD_TOKEN, ZC_BUILD_ID
"""
import base64, json, os, secrets, subprocess, sys, time
from xml.sax.saxutils import escape
import requests
import icons

SERVER = os.environ['ZC_SERVER'].rstrip('/')
TOKEN = os.environ['ZC_BUILD_TOKEN']
BUILD = os.environ.get('ZC_BUILD_ID', '0')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.path.join(ROOT, 'app', 'src', 'main', 'res')
H = {'X-Build-Token': TOKEN, 'User-Agent': 'Mozilla/5.0 (ZoCashBuilder; GitHub Actions)', 'Accept': 'application/json, */*'}
API = SERVER + '/api/app/build.php'


def req(method, url, tries=6, **kw):
    """Rekèt HTTP ak plizyè esè (sèvè pataje a ka lan oswa koupe koneksyon an pou GitHub)."""
    kw.setdefault('headers', H)
    kw['timeout'] = (20, 120)
    last = None
    for i in range(tries):
        try:
            r = requests.request(method, url, **kw)
            if r.status_code in (502, 503, 504, 520, 522, 524) and i < tries - 1:
                last = 'HTTP %d' % r.status_code
            else:
                return r
        except requests.RequestException as e:
            last = '%s: %s' % (type(e).__name__, str(e)[:150])
        print('esè %d/%d echwe (%s), m ap reeseye...' % (i + 1, tries, last), flush=True)
        time.sleep(min(5 * (i + 1) ** 2, 60))
    raise SystemExit('Pa ka rive sou %s apre %d esè (%s). Verifye ke sèvè a/pare-feu a pa bloke GitHub.' % (url.split('?')[0], tries, last))


def status(st, msg=''):
    try:
        req('POST', API, tries=2, data={'action': 'status', 'build': BUILD, 'status': st, 'message': msg[-1500:]})
    except Exception as e:
        print('status error', e)


def download(url, dest):
    r = req('GET', url)
    if r.status_code != 200:
        raise SystemExit('Pa ka telechaje imaj %s (HTTP %d)' % (url, r.status_code))
    with open(dest, 'wb') as f:
        f.write(r.content)
    return dest


def main():
    status('running', 'Preparasyon resous yo')
    r = req('GET', API, params={'action': 'config', 'build': BUILD})
    if r.status_code != 200:
        raise SystemExit('Sèvè a reponn HTTP %d pou %s: %s' % (r.status_code, API, r.text[:300]))
    try:
        data = r.json()
    except ValueError:
        raise SystemExit('Sèvè a pa voye JSON (pare-feu/ModSecurity ka bloke GitHub): ' + r.text[:300])
    if not data.get('success'):
        raise SystemExit('Konfigirasyon refize: ' + str(data))
    c = data['config']

    # Tèks ak koulè
    def s(k):
        return escape(str(c.get(k, ''))).replace("'", "\\'").replace('"', '\\"')
    xml = ['<?xml version="1.0" encoding="utf-8"?>', '<resources>']
    for k in ['app_name', 'base_url', 'start_path', 'splash_text', 'channel_name', 'realtime_text', 'offline_text', 'retry']:
        xml.append('    <string name="%s">%s</string>' % (k, s(k)))
    for k in ['splash_bg', 'splash_text', 'brand', 'notif_color', 'icon_bg']:
        key = 'splash_text_color' if k == 'splash_text' else k
        xml.append('    <color name="%s">%s</color>' % (k, c.get(key, '#073B35')))
    xml.append('    <integer name="splash_ms">%d</integer>' % int(c.get('splash_ms', 1500)))
    xml.append('    <integer name="splash_lift">%d</integer>' % max(0, min(40, int(c.get('splash_lift', 12)))))
    xml.append('    <integer name="splash_logo_dp">%d</integer>' % max(64, min(240, int(c.get('splash_logo_dp', 120)))))
    styles = {'classic': 0, 'logo': 1, 'gradient': 2, 'card': 3, 'image': 4}
    style = styles.get(str(c.get('splash_style', 'classic')), 0)
    if style == 4 and not data.get('assets', {}).get('splash_image'):
        style = 0  # pa gen imaj: retounen sou stil klasik la
    xml.append('    <integer name="splash_style">%d</integer>' % style)
    xml.append('</resources>')
    with open(os.path.join(RES, 'values', 'config.xml'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(xml) + '\n')

    with open(os.path.join(ROOT, 'app', 'build-info.properties'), 'w') as f:
        f.write('applicationId=%s\nversionCode=%d\nversionName=%s\nminify=%s\n' % (c['package_id'], int(c['version_code']), c['version_name'], 'false' if str(c.get('minify', '1')) in ('0', 'false') else 'true'))

    # Imaj yo
    tmp = os.path.join(ROOT, 'build-assets')
    os.makedirs(tmp, exist_ok=True)
    a = data.get('assets', {})
    icon = download(a['icon'], os.path.join(tmp, 'icon')) if a.get('icon') else None
    if icon:
        icons.launcher(icon, RES, bg=c.get('icon_bg', '#FFFFFF'), scale=max(40, min(100, int(c.get('icon_logo', 70)))))
    sp = download(a['splash'], os.path.join(tmp, 'splash')) if a.get('splash') else icon
    if sp:
        icons.splash(sp, RES)
    if a.get('splash_image'):
        icons.splash_full(download(a['splash_image'], os.path.join(tmp, 'splash_full')), RES)
    if a.get('notif'):
        icons.notification(download(a['notif'], os.path.join(tmp, 'notif')), RES)

    # Kle siyati
    ks = data.get('keystore') or {}
    ks_path = os.path.join(ROOT, 'release.keystore')
    if ks.get('b64'):
        with open(ks_path, 'wb') as f:
            f.write(base64.b64decode(ks['b64']))
        alias, sp_, kp = ks['alias'], ks['store_pass'], ks['key_pass']
    else:
        alias, sp_ = 'zocash', secrets.token_urlsafe(18)
        kp = sp_
        dname = 'CN=%s, O=%s, C=HT' % (c.get('app_name', 'ZoCash'), c.get('app_name', 'ZoCash'))
        subprocess.check_call(['keytool', '-genkeypair', '-v', '-keystore', ks_path, '-alias', alias, '-keyalg', 'RSA', '-keysize', '2048',
                               '-validity', '10000', '-storepass', sp_, '-keypass', kp, '-dname', dname, '-storetype', 'PKCS12'])
        with open(ks_path, 'rb') as f:
            up = req('POST', API, data={'action': 'keystore', 'build': BUILD, 'alias': alias, 'store_pass': sp_, 'key_pass': kp,
                                                      'b64': base64.b64encode(f.read()).decode()})
        print('keystore saved on server:', up.status_code)
        if up.status_code != 200:
            raise SystemExit('Sèvè a pa sove kle siyati a (HTTP %d): %s' % (up.status_code, up.text[:200]))

    env = os.environ.get('GITHUB_ENV')
    lines = ['KS_PATH=' + ks_path, 'KS_PASS=' + sp_, 'KEY_ALIAS=' + alias, 'KEY_PASS=' + kp]
    if env:
        with open(env, 'a') as f:
            f.write('\n'.join(lines) + '\n')
    for secret in (sp_, kp):
        print('::add-mask::' + secret)
    status('running', 'Konpilasyon APK la (%s %s)' % (c['package_id'], c['version_name']))


if __name__ == '__main__':
    try:
        main()
    except SystemExit as e:
        status('failed', 'Preparasyon echwe: %s' % e)
        raise
    except Exception as e:
        status('failed', 'Preparasyon echwe: %s' % e)
        raise
