#!/usr/bin/env python3
"""Guardian: lightweight self-healing monitor
- Watches checksums of critical files and can restore from signed golden snapshots.
- Exposes simple admin HTTP endpoints to check status and trigger a repair.
"""
import os, hashlib, json, time, threading, logging
from flask import Flask, jsonify, request

LOG = logging.getLogger('metatron_guardian')
logging.basicConfig(level=logging.INFO)

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
GOLDEN_DIR = os.getenv('METATRON_GOLDEN_DIR', os.path.join(REPO_ROOT, 'image-builder', 'out', 'golden'))
CHECK_INTERVAL = int(os.getenv('METATRON_GUARD_INTERVAL', '60'))
ADMIN_TOKEN = os.getenv('CLAWDBOT_ADMIN_TOKEN', 'changeme_admin')
ACTIONS_LOG_PATH = os.getenv('DEFENSE_ACTIONS_LOG', os.path.join(REPO_ROOT, 'data', 'logs', 'defense.log'))

CRITICAL_FILES = [
    os.path.join(REPO_ROOT, 'defense', 'agent.py'),
    os.path.join(REPO_ROOT, 'metatron', 'policy.py'),
    os.path.join(REPO_ROOT, 'metatron', 'directory.json'),
]

app = Flask(__name__)


def checksum(path):
    h = hashlib.sha256()
    try:
        with open(path, 'rb') as fh:
            while True:
                chunk = fh.read(8192)
                if not chunk:
                    break
                h.update(chunk)
        return h.hexdigest()
    except Exception:
        return None


class Guardian(threading.Thread):
    def __init__(self, files):
        super().__init__(daemon=True)
        self.files = files
        self._stop = threading.Event()
        self.state = {f: checksum(f) for f in files}

    def run(self):
        while not self._stop.is_set():
            for f in self.files:
                cur = checksum(f)
                if cur is None:
                    LOG.warning('Critical file missing: %s', f)
                    self.alert_and_record('missing', f)
                elif self.state.get(f) and cur != self.state.get(f):
                    LOG.warning('Checksum mismatch detected: %s', f)
                    self.alert_and_record('tamper', f)
                # update state
                self.state[f] = cur
            time.sleep(CHECK_INTERVAL)

    def stop(self):
        self._stop.set()

    def alert_and_record(self, kind, path):
        entry = {'guardian_event': kind, 'path': path, 'time': __import__('datetime').datetime.utcnow().isoformat() + 'Z'}
        try:
            with open(ACTIONS_LOG_PATH, 'a') as fh:
                fh.write(json.dumps(entry) + '\n')
        except Exception as e:
            LOG.info('Could not write guardian alert: %s', e)

    def repair(self):
        # naive repair: if golden/ exists and contains files, copy them in (no signature verify in scaffold)
        repaired = []
        if not os.path.isdir(GOLDEN_DIR):
            return {'status':'no_golden', 'msg': 'no golden dir'}
        verify = os.getenv('METATRON_VERIFY_SIGNATURE', 'false').lower() in ('1','true','yes')
        gpg_key = os.getenv('GPG_PUBLIC_KEY', '')
        for root, dirs, files in os.walk(GOLDEN_DIR):
            for fn in files:
                src = os.path.join(root, fn)
                # compute relative path from golden dir
                rel = os.path.relpath(src, GOLDEN_DIR)
                dst = os.path.join(REPO_ROOT, rel)
                try:
                    # If verification requested and a .sig exists for this file, verify it
                    sig = src + '.sig'
                    if verify and os.path.exists(sig):
                        if not gpg_key:
                            raise Exception('GPG_PUBLIC_KEY not provided for signature verification')
                        # import provided key temporarily
                        import subprocess, tempfile
                        tk = tempfile.NamedTemporaryFile('w', delete=False)
                        tk.write(gpg_key)
                        tk.flush()
                        subprocess.run(['gpg','--batch','--import',tk.name], check=False)
                        # verify signature
                        r = subprocess.run(['gpg','--batch','--verify', sig, src], capture_output=True, text=True)
                        if r.returncode != 0:
                            raise Exception('signature verification failed: '+ (r.stderr or r.stdout))
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    with open(src, 'rb') as rfh, open(dst, 'wb') as wfh:
                        wfh.write(rfh.read())
                    repaired.append(dst)
                except Exception as e:
                    LOG.info('Repair copy failed: %s', e)
        entry = {'guardian_repair': repaired, 'time': __import__('datetime').datetime.utcnow().isoformat() + 'Z'}
        try:
            with open(ACTIONS_LOG_PATH, 'a') as fh:
                fh.write(json.dumps(entry) + '\n')
        except Exception as e:
            LOG.info('Could not write guardian repair log: %s', e)
        return {'status':'done', 'repaired': repaired}


guardian = Guardian(CRITICAL_FILES)

@app.route('/guardian/status', methods=['GET'])
def status():
    return jsonify({'running': guardian.is_alive(), 'files': guardian.state})

@app.route('/guardian/repair', methods=['POST'])
def repair():
    auth = request.headers.get('Authorization','')
    if auth != f'Bearer {ADMIN_TOKEN}':
        return jsonify({'error':'unauthorized'}), 401
    res = guardian.repair()
    return jsonify(res)

if __name__ == '__main__':
    guardian.start()
    app.run(host='0.0.0.0', port=int(os.getenv('METATRON_GUARD_PORT','5011')))
