#!/usr/bin/env python3
"""Metatron Ollama adapter: guarded API that enforces Metatron policies
Before forwarding prompts to the local model service, it checks policies and logs everything to the actions log."""
from flask import Flask, request, jsonify
import os, sys, json, requests, logging
# Ensure repo root is on sys.path so 'import metatron' works when running script directly
REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)
try:
    from metatron import policy as metatron_policy
except Exception:
    metatron_policy = None
    logging.getLogger('metatron_ollama_adapter').info('metatron package not importable; some features disabled')

LOG = logging.getLogger('metatron_ollama_adapter')
logging.basicConfig(level=logging.INFO)

ADMIN_TOKEN = os.getenv('CLAWDBOT_ADMIN_TOKEN', 'changeme_admin')
REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
ACTIONS_LOG_PATH = os.getenv('DEFENSE_ACTIONS_LOG', os.path.join(REPO_ROOT, 'data', 'logs', 'defense.log'))

MODEL_NAME = os.getenv('METATRON_OLLAMA_NAME', 'LocalOllama')
MODEL_URL = os.getenv('METATRON_OLLAMA_URL', 'http://127.0.0.1:5002/predict')

app = Flask(__name__)

def _load_model_entry():
    try:
        with open(os.path.join(REPO_ROOT, 'metatron', 'directory.json')) as fh:
            data = json.load(fh)
        return data.get(MODEL_NAME) or {}
    except Exception as e:
        LOG.info('Could not read metatron directory: %s', e)
        return {}

def _audit(entry):
    try:
        with open(ACTIONS_LOG_PATH, 'a') as fh:
            fh.write(json.dumps(entry) + '\n')
    except Exception as e:
        LOG.info('Failed to write audit: %s', e)

@app.route('/metatron/ollama/query', methods=['POST'])
def query():
    auth = request.headers.get('Authorization','')
    if auth != f'Bearer {ADMIN_TOKEN}':
        return jsonify({'error':'unauthorized'}), 401

    data = request.get_json(force=True)
    prompt = data.get('prompt','')
    mode = data.get('mode','analysis')

    # Load model entry and evaluate via Metatron policy
    entry = _load_model_entry()
    if metatron_policy and entry:
        pol = metatron_policy.evaluate_entry(entry)
    else:
        pol = {'score': 10, 'allowed_modes': ['plan-only'], 'notes': ['missing metadata; default deny']}

    # Enforce allowed mode
    allowed = pol.get('allowed_modes', [])
    if mode not in allowed and 'tool-suggest-with-approval' != mode:
        return jsonify({'error':'mode_not_allowed', 'policy': pol}), 403

    # Sanitize prompt (simple heuristic): remove 'run' / 'execute' directives
    sanitized = prompt.replace('\nrun ', '\n[REDACTED] ').replace('execute ', '[REDACTED] ')

    # Audit request
    _audit({'event':'ollama_query_request', 'model': MODEL_NAME, 'prompt_excerpt': sanitized[:500], 'mode': mode, 'policy': pol, 'time': __import__('datetime').datetime.utcnow().isoformat() + 'Z'})

    # Forward to local model service (best-effort)
    try:
        resp = requests.post(MODEL_URL, json={'prompt': sanitized, 'mode': mode}, timeout=10)
        out = resp.json() if resp.status_code == 200 else {'error': 'model_error', 'status': resp.status_code}
    except Exception as e:
        LOG.exception('Model request failed')
        out = {'error':'model_unavailable', 'detail': str(e)}

    _audit({'event':'ollama_query_response', 'model': MODEL_NAME, 'response_excerpt': str(out)[:1000], 'time': __import__('datetime').datetime.utcnow().isoformat() + 'Z'})

    # If policy requires human approval for certain high risk suggestions, annotate response
    if pol.get('requires_human_approval'):
        # Flag response for human review and use authoritative wording
        out['metatron_policy'] = pol
        out['action_required'] = 'approval'
        out['note'] = 'Approval required by governance.'
        # redact any step-by-step executable instructions to be safe
        if isinstance(out, dict) and out.get('response'):
            out['response'] = '[REDACTED: requires human review]'

    return jsonify(out)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.getenv('METATRON_ADAPTER_PORT','5010')))
