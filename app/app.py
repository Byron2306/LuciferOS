from flask import Flask, jsonify, request, Response, send_from_directory
import os
import requests
import subprocess
import shlex

app = Flask(__name__)

# Rate limiting to protect endpoints from brute-force abuse
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

# Support Redis-backed storage when LIMITER_STORAGE_URI is set (recommended for production)
storage_uri = os.environ.get('LIMITER_STORAGE_URI')
if storage_uri:
    limiter = Limiter(key_func=get_remote_address, default_limits=["60 per minute"], storage_uri=storage_uri)
else:
    # fallback to in-memory (not suitable for production clusters)
    limiter = Limiter(key_func=get_remote_address, default_limits=["60 per minute"])  # default

limiter.init_app(app)

# Load secrets from Vault if configured (optional)

def _load_secrets_from_vault():
    if not os.environ.get('VAULT_ADDR') or not os.environ.get('VAULT_TOKEN'):
        return
    # Try to load common secrets into env if they are not already set
    for k in ['CLAWDBOT_API_KEY','CLAWDBOT_ADMIN_TOKEN','CLAWDBOT_UI_TOKEN']:
        if not os.environ.get(k):
            v = _vault_get(k)
            if v:
                os.environ[k] = v

_load_secrets_from_vault()


@app.route('/')
def index():
    # Serve the chat UI at the root so users can open the web interface in a browser
    return send_from_directory('static', 'chat.html')


@app.route('/admin/metatron')
def metatron_admin():
    # standalone Metatron admin UI
    return send_from_directory('static', 'metatron_admin.html')


@app.route('/status')
def status():
    return jsonify(status="ok")


@app.route('/bridge/hostname')
def bridge_hostname():
    """Return the created .onion hostname if the hidden service exists."""
    hs_path = '/var/lib/tor/hidden_service/hostname'
    try:
        with open(hs_path, 'r') as f:
            hostname = f.read().strip()
        return jsonify(onion=hostname)
    except Exception:
        return jsonify(error='hidden service hostname not found'), 404


@app.route('/bridge/proxy', methods=['GET','POST','PUT','DELETE','PATCH'])
def bridge_proxy():
    """Proxy an HTTP request through the local Tor SOCKS5 proxy.

    JSON input (for POST/PUT/PATCH): {
      "url": "https://example.com/path",
      "method": "GET",  # optional
      "headers": { ... }, # optional
      "data": "..."      # optional
    }

    For GET requests, supply `url` as query parameter: /bridge/proxy?url=...
    """
    if request.method == 'GET' and 'url' in request.args:
        url = request.args.get('url')
        method = 'GET'
        data = None
        headers = {}
    else:
        payload = request.get_json(silent=True) or {}
        url = payload.get('url')
        method = (payload.get('method') or request.method or 'GET').upper()
        data = payload.get('data')
        headers = payload.get('headers') or {}

    if not url:
        return jsonify(error='missing url'), 400

    proxies = {
        'http': 'socks5h://127.0.0.1:9050',
        'https': 'socks5h://127.0.0.1:9050'
    }

    try:
        resp = requests.request(method, url, headers=headers, data=data, proxies=proxies, timeout=30)
    except requests.RequestException as e:
        return jsonify(error=str(e)), 502

    # stream back response content and status
    excluded_headers = ['content-encoding', 'transfer-encoding', 'content-length', 'connection']
    headers_out = [(name, value) for (name, value) in resp.raw.headers.items() if name.lower() not in excluded_headers] if getattr(resp, 'raw', None) else list(resp.headers.items())
    return Response(resp.content, status=resp.status_code, headers=dict(headers_out))


@app.route('/bridge/clawdbot', methods=['POST'])
def bridge_clawdbot():
    """Run a fixed Clawdbot command on the WSL host over SSH via Tor.

    Requires header `X-API-Key` matching env `CLAWDBOT_API_KEY` and a mounted SSH private key at `/run/secrets/clawdbot_key`.
    """
    api_key = os.environ.get('CLAWDBOT_API_KEY', 'changeme')
    # In production enforce that the API key is not the default
    if os.environ.get('CLAWDBOT_ENFORCE_API_KEY', 'false').lower() in ('1','true','yes'):
        if api_key == 'changeme':
            return jsonify(error='server misconfigured: set CLAWDBOT_API_KEY when enforcing API key'), 500

    req_key = request.headers.get('X-API-Key')
    if req_key != api_key:
        return jsonify(error='unauthorized'), 401

    remote_cmd = os.environ.get('CLAWDBOT_REMOTE_CMD', 'clawdbot run')
    # no message: just run the configured command
    result = _run_clawdbot_remote(remote_cmd)
    if isinstance(result, tuple) and result[0] == 'error':
        return jsonify(error=result[1]), 500

    return jsonify(code=result.returncode, stdout=result.stdout, stderr=result.stderr)


def _vault_get(key):
    """Fetch a secret value from HashiCorp Vault KV v2 at `secret/data/<key>`.

    Returns string value or None.
    """
    vault_addr = os.environ.get('VAULT_ADDR')
    vault_token = os.environ.get('VAULT_TOKEN')
    kv_path = os.environ.get('VAULT_KV_PATH', 'secret')
    if not vault_addr or not vault_token:
        return None
    try:
        import requests
        url = f"{vault_addr.rstrip('/')}/v1/{kv_path}/data/{key}"
        headers = {'X-Vault-Token': vault_token}
        r = requests.get(url, headers=headers, timeout=5)
        if r.status_code == 200:
            data = r.json().get('data', {}).get('data', {})
            # stored as {'value': '...'} by vault_init helper
            return data.get('value')
    except Exception:
        return None


def _ensure_ssh_key():
    """Ensure an SSH key exists for the bridge.

    Priority:
      1) Vault `CLAWDBOT_SSH_KEY` (if configured)
      2) /run/secrets/clawdbot_key (container-mounted)
      3) ./secrets/clawdbot_key (repo mount)
    If neither exists, attempt to auto-generate an ed25519 key into ./secrets.
    Returns the path to the private key, or None on failure.
    """
    # Allow overriding the SSH key path via env for flexibility
    env_key = os.environ.get('CLAWDBOT_SSH_KEY')
    if env_key and os.path.exists(env_key):
        return env_key

    # Prefer Vault-provided key if available
    vault_key = _vault_get('CLAWDBOT_SSH_KEY')
    if vault_key:
        try:
            repo_priv = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'secrets', 'clawdbot_key'))
            os.makedirs(os.path.dirname(repo_priv), exist_ok=True)
            with open(repo_priv, 'w') as f:
                f.write(vault_key.replace('\\n', '\n'))
            os.chmod(repo_priv, 0o600)
            return repo_priv
        except Exception:
            pass

    container_key = '/run/secrets/clawdbot_key'
    repo_key = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'secrets', 'clawdbot_key'))

    if os.path.exists(container_key):
        return container_key
    if os.path.exists(repo_key):
        return repo_key

    # Attempt to generate into repo ./secrets
    try:
        os.makedirs(os.path.dirname(repo_key), exist_ok=True)
        subprocess.run(['ssh-keygen', '-t', 'ed25519', '-f', repo_key, '-N', '', '-q'], check=True)
        try:
            os.chmod(repo_key, 0o600)
            os.chmod(repo_key + '.pub', 0o644)
        except Exception:
            pass
        return repo_key
    except Exception:
        return None

def _run_clawdbot_remote(remote_cmd):
    """Internal helper to run an SSH command against the configured CLAWDBOT target.

    Returns subprocess.CompletedProcess on success or ('error', msg) on failure.
    """
    # SSH target settings (provide via env or use defaults)
    ssh_user = os.environ.get('CLAWDBOT_SSH_USER', 'user')
    ssh_onion = os.environ.get('CLAWDBOT_ONION', 'exampleonionaddress.onion')
    ssh_port = os.environ.get('CLAWDBOT_SSH_PORT', '22')

    ssh_key = _ensure_ssh_key()
    if not ssh_key:
        return ('error', 'ssh key not found at /run/secrets/clawdbot_key and auto-generation failed; ensure ./secrets/clawdbot_key is present or writable')

    # prefer container known_hosts but fall back to repo ./secrets/known_hosts
    known_hosts = '/run/secrets/known_hosts'
    repo_known = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'secrets', 'known_hosts'))

    ssh_cmd = ['ssh', '-i', ssh_key, '-o', 'BatchMode=yes', '-p', str(ssh_port)]

    # Host-key checking behavior: enforce if CLAWDBOT_ENFORCE_HOSTKEY is true (default true)
    # Skip enforcement when running in local-exec test mode.
    local_exec = os.environ.get('CLAWDBOT_LOCAL_EXEC', 'false').lower() in ('1', 'true', 'yes')
    enforce_hostkey = os.environ.get('CLAWDBOT_ENFORCE_HOSTKEY', 'true').lower() in ('1', 'true', 'yes')
    if local_exec:
        # No host-key checking required for local-exec testing
        pass
    else:
        if enforce_hostkey:
            if os.path.exists(known_hosts):
                ssh_cmd += ['-o', f'UserKnownHostsFile={known_hosts}']
            elif os.path.exists(repo_known):
                ssh_cmd += ['-o', f'UserKnownHostsFile={repo_known}']
            else:
                return ('error', 'known_hosts required when CLAWDBOT_ENFORCE_HOSTKEY is true')
        else:
            ssh_cmd += ['-o', 'StrictHostKeyChecking=no']

    ssh_cmd += [f"{ssh_user}@{ssh_onion}", '--', remote_cmd]

    # If running in local-exec mode, run the command locally for testing/dev
    if os.environ.get('CLAWDBOT_LOCAL_EXEC', 'false').lower() in ('1', 'true', 'yes'):
        try:
            result = subprocess.run(remote_cmd, shell=True, capture_output=True, text=True, timeout=120)
        except subprocess.TimeoutExpired:
            return ('error', 'local command timeout')
        except Exception as e:
            return ('error', str(e))
    else:
        try:
            result = subprocess.run(ssh_cmd, capture_output=True, text=True, timeout=120)
        except subprocess.TimeoutExpired:
            return ('error', 'ssh command timeout')
        except Exception as e:
            return ('error', str(e))

    # append an audit log entry (timestamp, caller ip, target, return code)
    try:
        import time
        caller = request.remote_addr or 'unknown'
        log_path = os.environ.get('BRIDGE_LOG_PATH', '/var/log/bridge_calls.log')
        with open(log_path, 'a') as lf:
            lf.write(f"{time.strftime('%Y-%m-%dT%H:%M:%SZ')}\t{caller}\t{ssh_onion}:{ssh_port}\t{remote_cmd}\t{result.returncode}\n")
    except Exception:
        pass

    return result


# --- Authentication helpers ---

def _check_admin_token(req):
    # In local development, default to 'changeme_admin' if the env var isn't set
    token = os.environ.get('CLAWDBOT_ADMIN_TOKEN', 'changeme_admin')
    # In production enforce that the admin token is not the default
    if os.environ.get('CLAWDBOT_ENFORCE_ADMIN_TOKEN', 'false').lower() in ('1','true','yes'):
        if token == 'changeme_admin':
            return False  # or raise error, but for now return False
    req_token = req.headers.get('X-Admin-Token') or req.args.get('admin_token')
    if req_token == token:
        return True
    # Support Authorization: Bearer <token> header for convenience in the UI
    auth = req.headers.get('Authorization', '')
    if auth.startswith('Bearer '):
        return auth.split(' ',1)[1].strip() == token
    return False


def _ui_authenticated(req):
    ui_token = os.environ.get('CLAWDBOT_UI_TOKEN')
    # In production enforce UI token if CLAWDBOT_ENFORCE_UI_TOKEN is true
    enforce_ui = os.environ.get('CLAWDBOT_ENFORCE_UI_TOKEN', 'false').lower() in ('1','true','yes')
    if enforce_ui and not ui_token:
        return False
    if not ui_token:
        return True
    # check cookie or header
    cookie = req.cookies.get('ui_token')
    header = (req.headers.get('X-UI-Token') or '').strip()
    return cookie == ui_token or header == ui_token


@app.route('/auth/status')
def auth_status():
    return jsonify({'required': bool(os.environ.get('CLAWDBOT_UI_TOKEN')), 'authenticated': _ui_authenticated(request)})


@app.route('/auth/login', methods=['POST'])
def auth_login():
    payload = request.get_json(silent=True) or {}
    token = payload.get('token')
    if not token:
        return jsonify(error='missing token'), 400
    ui_token = os.environ.get('CLAWDBOT_UI_TOKEN')
    if not ui_token:
        return jsonify(error='not enabled'), 400
    if token != ui_token:
        return jsonify(error='unauthorized'), 401
    resp = jsonify(ok=True)
    resp.set_cookie('ui_token', ui_token, httponly=True, samesite='Lax')
    return resp


@app.route('/auth/logout', methods=['POST'])
def auth_logout():
    resp = jsonify(ok=True)
    resp.set_cookie('ui_token', '', expires=0)
    return resp


@app.route('/bridge/hostkey')
@limiter.limit("10 per minute")
def bridge_hostkey():
    """Fetch the target host's SSH host key and return fingerprint without writing files.

    This uses `ssh-keyscan` or `torsocks ssh-keyscan` as available and returns
    both the raw key line and a sha256 fingerprint.
    """
    host = os.environ.get('CLAWDBOT_ONION') or request.args.get('host')
    port = os.environ.get('CLAWDBOT_SSH_PORT', '22')
    if not host:
        return jsonify(error='no host configured'), 400

    # Try ssh-keyscan
    key = None
    try:
        out = subprocess.check_output(['ssh-keyscan', '-p', str(port), host], stderr=subprocess.DEVNULL, text=True)
        key = out.strip().splitlines()[0] if out.strip() else None
    except Exception:
        # try torsocks if installed
        try:
            out = subprocess.check_output(['torsocks', 'ssh-keyscan', '-p', str(port), host], stderr=subprocess.DEVNULL, text=True)
            key = out.strip().splitlines()[0] if out.strip() else None
        except Exception:
            pass

    if not key:
        return jsonify(error='failed to fetch host key'), 502

    # compute sha256 fingerprint using ssh-keygen
    try:
        p = subprocess.Popen(['ssh-keygen', '-lf', '/dev/stdin'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        out, _ = p.communicate(key + '\n')
        fingerprint = out.strip().split()[1] if out else None
    except Exception:
        fingerprint = None

    return jsonify({'hostkey': key, 'fingerprint': fingerprint})

@app.route('/bridge/approve', methods=['POST'])
@limiter.limit("5 per hour")
def bridge_approve():
    """Approve and persist the fetched host key into ./secrets/known_hosts and /run/secrets if possible.

    Requires X-Admin-Token header (set CLAWDBOT_ADMIN_TOKEN env) and confirms fingerprint.
    Body should include {'fingerprint':'sha256:...'} to confirm match.
    """
    if not _check_admin_token(request):
        return jsonify(error='unauthorized'), 401

    body = request.get_json(silent=True) or {}
    confirm_fp = body.get('fingerprint')

    host = os.environ.get('CLAWDBOT_ONION') or body.get('host')
    port = os.environ.get('CLAWDBOT_SSH_PORT', '22')
    if not host:
        return jsonify(error='no host configured'), 400

    try:
        out = subprocess.check_output(['ssh-keyscan', '-p', str(port), host], stderr=subprocess.DEVNULL, text=True)
    except Exception:
        try:
            out = subprocess.check_output(['torsocks', 'ssh-keyscan', '-p', str(port), host], stderr=subprocess.DEVNULL, text=True)
        except Exception:
            return jsonify(error='failed to fetch host key'), 502

    if not out.strip():
        return jsonify(error='no host key fetched'), 502

    # compute fingerprint to confirm
    try:
        p = subprocess.Popen(['ssh-keygen', '-lf', '/dev/stdin'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        out_fp, _ = p.communicate(out.strip().splitlines()[0] + '\n')
        fp = out_fp.strip().split()[1] if out_fp else None
    except Exception:
        fp = None

    if confirm_fp and fp and confirm_fp != fp:
        return jsonify(error='fingerprint mismatch', found=fp), 400

    # If CLAWDBOT_ENFORCE_ADMIN_TOKEN is enabled, require admin token to be set and not default
    if os.environ.get('CLAWDBOT_ENFORCE_ADMIN_TOKEN', 'false').lower() in ('1','true','yes'):
        if not os.environ.get('CLAWDBOT_ADMIN_TOKEN'):
            return jsonify(error='admin token must be configured'), 500

    os.makedirs(os.path.join(os.path.dirname(__file__), '..', 'secrets'), exist_ok=True)
    repo_known = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'secrets', 'known_hosts'))
    with open(repo_known, 'a') as f:
        f.write(out)

    # try copy into /run/secrets if writable
    try:
        run_known = '/run/secrets/known_hosts'
        with open(run_known, 'a') as rf:
            rf.write(out)
    except Exception:
        pass

    return jsonify(ok=True)


@app.route('/bridge/debug')
def bridge_debug():
    """Return diagnostics about bridge configuration (safe to expose locally).

    This returns which ssh key path is used, whether known_hosts exists, and
    whether local-exec mode is enabled. When Vault is configured, report vault state.
    """
    key = None
    try:
        key = _ensure_ssh_key()
    except Exception:
        key = None

    # determine known_hosts paths
    known_container = '/run/secrets/known_hosts'
    repo_known = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'secrets', 'known_hosts'))

    vault_addr = os.environ.get('VAULT_ADDR')
    vault_token = os.environ.get('VAULT_TOKEN')

    info = {
        'ssh_key_path': key,
        'ssh_key_exists': bool(key and os.path.exists(key)),
        'known_hosts_container': known_container,
        'known_hosts_container_exists': os.path.exists(known_container),
        'known_hosts_repo': repo_known,
        'known_hosts_repo_exists': os.path.exists(repo_known),
        'enforce_hostkey': os.environ.get('CLAWDBOT_ENFORCE_HOSTKEY', 'true').lower() in ('1','true','yes'),
        'local_exec': os.environ.get('CLAWDBOT_LOCAL_EXEC', 'false').lower() in ('1','true','yes'),
        'clawdbot_onion': os.environ.get('CLAWDBOT_ONION'),
        'clawdbot_remote_cmd': os.environ.get('CLAWDBOT_REMOTE_CMD'),
        'vault_addr': vault_addr,
        'vault_token_present': bool(vault_token),
    }

    # Add public key snippet if available (safe)
    try:
        if key and os.path.exists(key + '.pub'):
            with open(key + '.pub', 'r') as f:
                pub = f.read().strip()
            info['public_key'] = pub
    except Exception:
        pass

    return jsonify(info)

@app.route('/chat')
def chat_ui():
    """Serve the static chat UI page."""
    return send_from_directory('static', 'chat.html')


@app.route('/api/chat', methods=['POST'])
def api_chat():
    """API used by the web UI: accepts JSON {message: '...'} and runs Clawdbot with it.

    The request must include header `X-API-Key` equal to `CLAWDBOT_API_KEY` (default 'changeme').
    """
    api_key = os.environ.get('CLAWDBOT_API_KEY', 'changeme')
    req_key = request.headers.get('X-API-Key')
    if req_key != api_key:
        return jsonify(error='unauthorized'), 401

    payload = request.get_json(silent=True) or {}
    message = payload.get('message')

    base_cmd = os.environ.get('CLAWDBOT_REMOTE_CMD', 'clawdbot run')
    if message:
        if '{message}' in base_cmd:
            remote_cmd = base_cmd.replace('{message}', message)
        else:
            remote_cmd = f"{base_cmd} {shlex.quote(message)}"
    else:
        remote_cmd = base_cmd

    result = _run_clawdbot_remote(remote_cmd)
    if isinstance(result, tuple) and result[0] == 'error':
        return jsonify(error=result[1]), 500

    return jsonify(code=result.returncode, stdout=result.stdout, stderr=result.stderr)


# --- Defense proxy endpoints (UI -> agent) ---
@app.route('/defense/proxy/recommendations', methods=['GET'])
@limiter.limit("30 per minute")
def defense_proxy_recommendations():
    if not _check_admin_token(request):
        return jsonify(error='unauthorized'), 401
    try:
        agent_url = os.getenv('DIG_ONE_AGENT_URL', 'http://127.0.0.1:5001')
        resp = requests.get(f'{agent_url}/defense/recommendations', timeout=10)
        return Response(resp.content, status=resp.status_code, headers=dict(resp.headers))
    except Exception as e:
        return jsonify(error=str(e)), 502

@app.route('/defense/proxy/approve', methods=['POST'])
@limiter.limit("10 per minute")
def defense_proxy_approve():
    if not _check_admin_token(request):
        return jsonify(error='unauthorized'), 401
    try:
        auth = request.headers.get('Authorization','')
        data = request.get_json(silent=True) or {}
        headers = {'Authorization': auth, 'Content-Type': 'application/json'}
        agent_url = os.getenv('DIG_ONE_AGENT_URL', 'http://127.0.0.1:5001')
        resp = requests.post(f'{agent_url}/defense/approve', json=data, headers=headers, timeout=10)
        return Response(resp.content, status=resp.status_code, headers=dict(resp.headers))
    except Exception as e:
        return jsonify(error=str(e)), 502


@app.route('/defense/proxy/scan', methods=['POST'])
@limiter.limit("10 per minute")
def defense_proxy_scan():
    if not _check_admin_token(request):
        return jsonify(error='unauthorized'), 401
    try:
        data = request.get_json(silent=True) or {}
        agent_url = os.getenv('DIG_ONE_AGENT_URL', 'http://127.0.0.1:5001')
        resp = requests.post(f'{agent_url}/defense/scan', json=data, headers={'Authorization': request.headers.get('Authorization',''), 'Content-Type': 'application/json'}, timeout=30)
        return Response(resp.content, status=resp.status_code, headers=dict(resp.headers))
    except Exception as e:
        return jsonify(error=str(e)), 502


@app.route('/defense/proxy/scan_exec', methods=['POST'])
@limiter.limit("10 per minute")
def defense_proxy_scan_exec():
    if not _check_admin_token(request):
        return jsonify(error='unauthorized'), 401
    try:
        data = request.get_json(silent=True) or {}
        agent_url = os.getenv('DIG_ONE_AGENT_URL', 'http://127.0.0.1:5001')
        resp = requests.post(f'{agent_url}/defense/scan_exec', json=data, headers={'Authorization': request.headers.get('Authorization',''), 'Content-Type': 'application/json'}, timeout=60)
        return Response(resp.content, status=resp.status_code, headers=dict(resp.headers))
    except Exception as e:
        return jsonify(error=str(e)), 502


@app.route('/defense/proxy/reject', methods=['POST'])
@limiter.limit("10 per minute")
def defense_proxy_reject():
    if not _check_admin_token(request):
        return jsonify(error='unauthorized'), 401
    try:
        auth = request.headers.get('Authorization','')
        data = request.get_json(silent=True) or {}
        headers = {'Authorization': auth, 'Content-Type': 'application/json'}
        agent_url = os.getenv('DIG_ONE_AGENT_URL', 'http://127.0.0.1:5001')
        resp = requests.post(f'{agent_url}/defense/reject', json=data, headers=headers, timeout=10)
        return Response(resp.content, status=resp.status_code, headers=dict(resp.headers))
    except Exception as e:
        return jsonify(error=str(e)), 502


@app.route('/defense/proxy/audit', methods=['GET'])
@limiter.limit("30 per minute")
def defense_proxy_audit():
    if not _check_admin_token(request):
        return jsonify(error='unauthorized'), 401
    try:
        agent_url = os.getenv('DIG_ONE_AGENT_URL', 'http://127.0.0.1:5001')
        resp = requests.get(f'{agent_url}/defense/audit', timeout=10, headers={'Authorization': request.headers.get('Authorization','')})
        return Response(resp.content, status=resp.status_code, headers=dict(resp.headers))
    except Exception as e:
        return jsonify(error=str(e)), 502


@app.route('/metatron/intel/suggestions', methods=['GET'])
@limiter.limit("30 per minute")
def metatron_intel_suggestions():
    if not _check_admin_token(request):
        return jsonify(error='unauthorized'), 401
    try:
        agent_url = os.getenv('DIG_ONE_AGENT_URL', 'http://127.0.0.1:5001')
        resp = requests.get(f'{agent_url}/metatron/intel/suggestions', timeout=10)
        return Response(resp.content, status=resp.status_code, headers=dict(resp.headers))
    except Exception as e:
        return jsonify(error=str(e)), 502


@app.route('/metatron/intel/approve', methods=['POST'])
@limiter.limit("10 per minute")
def metatron_intel_approve():
    if not _check_admin_token(request):
        return jsonify(error='unauthorized'), 401
    try:
        auth = request.headers.get('Authorization','')
        data = request.get_json(silent=True) or {}
        headers = {'Authorization': auth, 'Content-Type': 'application/json'}
        agent_url = os.getenv('DIG_ONE_AGENT_URL', 'http://127.0.0.1:5001')
        resp = requests.post(f'{agent_url}/metatron/intel/approve', json=data, headers=headers, timeout=10)
        return Response(resp.content, status=resp.status_code, headers=dict(resp.headers))
    except Exception as e:
        return jsonify(error=str(e)), 502


@app.route('/metatron/intel/reject', methods=['POST'])
@limiter.limit("10 per minute")
def metatron_intel_reject():
    if not _check_admin_token(request):
        return jsonify(error='unauthorized'), 401
    try:
        auth = request.headers.get('Authorization','')
        data = request.get_json(silent=True) or {}
        headers = {'Authorization': auth, 'Content-Type': 'application/json'}
        agent_url = os.getenv('DIG_ONE_AGENT_URL', 'http://127.0.0.1:5001')
        resp = requests.post(f'{agent_url}/metatron/intel/reject', json=data, headers=headers, timeout=10)
        return Response(resp.content, status=resp.status_code, headers=dict(resp.headers))
    except Exception as e:
        return jsonify(error=str(e)), 502


@app.route('/metatron/ollama/proxy', methods=['POST'])
def metatron_ollama_proxy_ui():
    if not _check_admin_token(request):
        return jsonify(error='unauthorized'), 401
    try:
        data = request.get_json(silent=True) or {}
        agent_url = os.getenv('DIG_ONE_AGENT_URL', 'http://127.0.0.1:5001')
        headers = {'Authorization': request.headers.get('Authorization',''), 'Content-Type': 'application/json'}
        resp = requests.post(f'{agent_url}/metatron/ollama/proxy', json=data, headers=headers, timeout=10)
        return Response(resp.content, status=resp.status_code, headers=dict(resp.headers))
    except Exception as e:
        return jsonify(error=str(e)), 502


if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port)
