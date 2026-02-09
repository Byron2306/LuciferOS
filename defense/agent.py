#!/usr/bin/env python3
"""Minimal OpenClaw Defense Agent
- Receives Falco webhook events at /defense/webhook
- Creates recommendations and stores them in Redis + indexes to Elasticsearch (if configured)
- Exposes endpoints to list recommendations and approve them (admin token required)
Note: This is a baseline MVP (suggest-only by default)
"""
import os
import json
import time
import logging
from uuid import uuid4
from datetime import datetime
from flask import Flask, request, jsonify, abort
import redis
from elasticsearch import Elasticsearch, exceptions as es_exc

# Metatron policy engine (model risk register + policy evaluation)
try:
    from metatron import policy as metatron_policy
except Exception:
    metatron_policy = None

LOG = logging.getLogger("openclaw_defense")
logging.basicConfig(level=logging.INFO)

REDIS_URL = os.getenv("REDIS_URL", "redis://:changeme_please_change@redis:6379/0")
ADMIN_TOKEN = os.getenv("CLAWDBOT_ADMIN_TOKEN", "changeme_admin")
ELASTIC_URL = os.getenv("ELASTIC_URL", "http://elasticsearch:9200")
INDEX_NAME = os.getenv("DEFENSE_INDEX", "defense_recommendations")
# Actions log path (configurable; default to repository-local ./data/logs to avoid permission issues)
REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
ACTIONS_LOG_PATH = os.getenv('DEFENSE_ACTIONS_LOG', os.path.join(REPO_ROOT, 'data', 'logs', 'defense.log'))
os.makedirs(os.path.dirname(ACTIONS_LOG_PATH), exist_ok=True)

# Try to connect to Redis; fallback to a small in-memory store when Redis isn't available
class _InMemoryRedis:
    def __init__(self):
        import threading
        self._lock = threading.Lock()
        self._hash = {}
        self._lists = {}

    def hset(self, name, key, value):
        with self._lock:
            if name not in self._hash:
                self._hash[name] = {}
            self._hash[name][key] = value

    def hkeys(self, name):
        with self._lock:
            return list(self._hash.get(name, {}).keys())

    def hget(self, name, key):
        with self._lock:
            return self._hash.get(name, {}).get(key)

    def rpush(self, name, value):
        with self._lock:
            self._lists.setdefault(name, []).append(value)

    def llen(self, name):
        with self._lock:
            return len(self._lists.get(name, []))

    def expire(self, name, seconds):
        # no-op for in-memory fallback
        return True

try:
    r = redis.from_url(REDIS_URL, decode_responses=True)
    # quick test connection
    r.ping()
except Exception as e:
    LOG.info("Redis not available, using in-memory fallback: %s", e)
    r = _InMemoryRedis()

es = None
try:
    es = Elasticsearch([ELASTIC_URL])
    # create index if not exists (simple mapping)
    if not es.indices.exists(index=INDEX_NAME):
        es.indices.create(index=INDEX_NAME, ignore=400)
except Exception as e:
    LOG.info("Elasticsearch not available or misconfigured: %s", e)
    es = None

app = Flask(__name__)

# Helper to load scan helpers directly from file to avoid import context issues
import importlib.util
import sys
import subprocess

def _load_scan_helpers():
    helpers_file = os.path.join(os.path.dirname(__file__), 'scan_helpers.py')
    try:
        spec = importlib.util.spec_from_file_location('openclaw_scan_helpers', helpers_file)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.run_yara_scan, module.run_clamav_scan
    except Exception as e:
        import traceback
        tb = traceback.format_exc()
        LOG.info('Failed to load scan helpers via spec: %s', e)
        try:
            with open(ACTIONS_LOG_PATH, 'a') as fh:
                fh.write(json.dumps({'scan_helper_load_error': str(e), 'trace': tb}) + '\n')
        except Exception:
            LOG.info('Could not write load trace to ACTIONS_LOG_PATH')
        raise

def make_recommendation(event, source="falco"):
    rec = {
        "id": str(uuid4()),
        "time": datetime.utcnow().isoformat() + "Z",
        "source": source,
        "event": event,
        "confidence": event.get("priority", "unknown"),
        "status": "pending",
        # allow event authors to suggest an actionable remediation
        "action": event.get("recommended_action", "suggested"),
    }
    return rec

@app.route("/defense/webhook", methods=["POST"])
def webhook():
    # Falco sends JSON payloads; accept and create a recommendation
    try:
        payload = request.get_json(force=True)
    except Exception:
        return jsonify({"error": "invalid json"}), 400

    LOG.info("Received webhook event: %s", payload)

    rec = make_recommendation(payload, source="falco")

    # store in Redis list for quick UI access
    try:
        r.hset("defense:recs", rec["id"], json.dumps(rec))
    except Exception as e:
        LOG.error("Redis storage failed: %s", e)

    # index into Elasticsearch if available
    if es:
        try:
            es.index(index=INDEX_NAME, id=rec["id"], document=rec)
        except Exception as e:
            LOG.error("Elasticsearch index failed: %s", e)

    # append audit log (write into repository-local logs by default)
    try:
        with open(ACTIONS_LOG_PATH, "a") as fh:
            fh.write(json.dumps(rec) + "\n")
    except Exception as e:
        LOG.info("Could not write audit log: %s", e)

    # append audit log
    try:
        with open("/var/log/defense.log", "a") as fh:
            fh.write(json.dumps(rec) + "\n")
    except Exception as e:
        LOG.info("Could not write audit log: %s", e)

    return jsonify({"status": "ok", "id": rec["id"]}), 201

@app.route("/defense/recommendations", methods=["GET"])
def list_recs():
    try:
        keys = r.hkeys("defense:recs")
        recs = []
        for k in keys:
            raw = r.hget("defense:recs", k)
            if not raw:
                continue
            try:
                rec = json.loads(raw)
            except Exception:
                rec = {"id": k, "event": raw}
            recs.append(rec)
        # return newest first if 'time' available
        try:
            recs.sort(key=lambda x: x.get('time',''), reverse=True)
        except Exception:
            pass
        return jsonify(recs)
    except Exception as e:
        LOG.exception('Failed to list recommendations: %s', e)
        return jsonify([]), 500


# --- Metatron endpoints: register, list, evaluate model entries ---
@app.route('/metatron/models', methods=['GET', 'POST'])
def metatron_models():
    # GET: return directory.json
    if request.method == 'GET':
        try:
            with open(os.path.join(REPO_ROOT, 'metatron', 'directory.json')) as fh:
                data = json.load(fh)
            return jsonify(data)
        except Exception as e:
            LOG.info('Could not read metatron directory: %s', e)
            return jsonify({}), 500

    # POST: add/update a model entry (admin-only)
    auth = request.headers.get('Authorization', '')
    if auth != f'Bearer {ADMIN_TOKEN}':
        return jsonify({'error': 'unauthorized'}), 401
    entry = request.get_json(force=True)
    if not entry or not entry.get('name'):
        return jsonify({'error': 'missing model name'}), 400

    path = os.path.join(REPO_ROOT, 'metatron', 'directory.json')
    try:
        data = {}
        if os.path.exists(path):
            with open(path) as fh:
                data = json.load(fh)
        data[entry['name']] = entry
        with open(path, 'w') as fh:
            json.dump(data, fh, indent=2)
        return jsonify({'status': 'ok', 'name': entry['name']})
    except Exception as e:
        LOG.exception('Failed to write metatron directory: %s', e)
        return jsonify({'error': str(e)}), 500


@app.route('/metatron/evaluate', methods=['POST'])
def metatron_evaluate():
    """Evaluate a model entry against the Metatron policy engine (returns policy recommendations)."""
    data = request.get_json(force=True)
    if not data:
        return jsonify({'error': 'missing payload'}), 400

    # allow lookups by name or model_id
    if 'name' in data and os.path.exists(os.path.join(REPO_ROOT, 'metatron', 'directory.json')):
        try:
            with open(os.path.join(REPO_ROOT, 'metatron', 'directory.json')) as fh:
                dirdata = json.load(fh)
            entry = dirdata.get(data['name'])

            if not entry:
                return jsonify({'error': 'not found'}), 404
        except Exception as e:
            LOG.info('Could not read metatron directory: %s', e)
            return jsonify({'error': 'backend error'}), 500
    else:
        entry = data

    if metatron_policy is None:
        return jsonify({'error': 'metatron policy engine unavailable'}), 500

    policy = metatron_policy.evaluate_entry(entry)
    # attach a human-readable summary
    policy['summary'] = f"Model {entry.get('name') or entry.get('model_id')} has score {policy['score']}"

    # write an audit entry to actions log
    try:
        with open(ACTIONS_LOG_PATH, 'a') as fh:
            fh.write(json.dumps({'metatron_evaluate': {'entry': entry, 'policy': policy}}) + '\n')
    except Exception as e:
        LOG.info('Could not write metatron audit: %s', e)

    return jsonify(policy)




@app.route('/metatron/ollama/proxy', methods=['POST'])
def metatron_ollama_proxy():
    """Proxy guarded queries to the metatron adapter service. Admin-only."""
    auth = request.headers.get('Authorization', '')
    if auth != f'Bearer {ADMIN_TOKEN}':
        return jsonify({'error':'unauthorized'}), 401
    data = request.get_json(force=True)
    adapter_url = os.getenv('METATRON_ADAPTER_URL', 'http://127.0.0.1:5010/metatron/ollama/query')
    try:
        import requests
        headers = {'Authorization': auth, 'Content-Type': 'application/json'}
        r = requests.post(adapter_url, json=data, headers=headers, timeout=10)
        try:
            out = r.json()
        except Exception:
            out = {'error': 'bad_response', 'status': r.status_code, 'text': r.text}
        # audit
        try:
            with open(ACTIONS_LOG_PATH, 'a') as fh:
                fh.write(json.dumps({'metatron_proxy': {'req': data, 'resp': out, 'time': __import__('datetime').datetime.utcnow().isoformat() + 'Z'}}) + '\n')
        except Exception:
            pass
        return jsonify(out), r.status_code
    except Exception as e:
        LOG.exception('Metatron adapter proxy failed')
        return jsonify({'error': str(e)}), 500


@app.route('/metatron/intel/suggestions', methods=['GET'])
def metatron_intel_suggestions():
    """Return suggested intel-derived rules for human review"""
    try:
        path = os.path.join(REPO_ROOT, 'data', 'intel', 'suggested_rules.json')
        if not os.path.exists(path):
            return jsonify([])
        with open(path) as fh:
            arr = json.load(fh)
        return jsonify(arr)
    except Exception as e:
        LOG.exception('Failed to read suggestions: %s', e)
        return jsonify([]), 500


@app.route('/metatron/intel/approve', methods=['POST'])
def metatron_intel_approve():
    """Approve a suggested rule: update status and optionally push to rules files"""
    auth = request.headers.get("Authorization", "")
    if auth != f"Bearer {ADMIN_TOKEN}":
        return jsonify({"error": "unauthorized"}), 401
    data = request.get_json(force=True)
    rule_id = data.get("id")
    if not rule_id:
        return jsonify({"error":"missing id"}), 400
    try:
        path = os.path.join(REPO_ROOT, 'data', 'intel', 'suggested_rules.json')
        if not os.path.exists(path):
            return jsonify({"error":"no suggestions file"}), 404
        with open(path) as fh:
            arr = json.load(fh)
        for item in arr:
            if item.get('id') == rule_id:
                item['status'] = 'approved'
                item['approved_at'] = datetime.now(datetime.UTC).isoformat() + "Z"
                item['approved_by'] = data.get("by", "admin")
                # Optionally push to rules (e.g., append to suricata/yara files)
                if item.get('yara'):
                    yara_path = os.path.join(REPO_ROOT, 'defense', 'yara', 'rules.yar')
                    with open(yara_path, 'a') as fh:
                        fh.write('\n' + item['yara'] + '\n')
                if item.get('suricata'):
                    suricata_path = os.path.join(REPO_ROOT, 'suricata', 'rules', 'custom.rules')
                    with open(suricata_path, 'a') as fh:
                        fh.write('\n' + item['suricata'] + '\n')
                break
        with open(path, 'w') as fh:
            json.dump(arr, fh, indent=2)
        # Log approval
        try:
            with open(ACTIONS_LOG_PATH, "a") as fh:
                fh.write(json.dumps({"intel_approval": item}) + "\n")
        except Exception as e:
            LOG.info("Could not write audit log: %s", e)
        return jsonify({"status":"approved", "id": rule_id})
    except Exception as e:
        LOG.exception('Approve suggestion failed')
        return jsonify({"error": str(e)}), 500


@app.route('/metatron/intel/reject', methods=['POST'])
def metatron_intel_reject():
    """Reject a suggested rule: update status"""
    auth = request.headers.get("Authorization", "")
    if auth != f"Bearer {ADMIN_TOKEN}":
        return jsonify({"error": "unauthorized"}), 401
    data = request.get_json(force=True)
    rule_id = data.get("id")
    if not rule_id:
        return jsonify({"error":"missing id"}), 400
    try:
        path = os.path.join(REPO_ROOT, 'data', 'intel', 'suggested_rules.json')
        if not os.path.exists(path):
            return jsonify({"error":"no suggestions file"}), 404
        with open(path) as fh:
            arr = json.load(fh)
        for item in arr:
            if item.get('id') == rule_id:
                item['status'] = 'rejected'
                item['rejected_at'] = datetime.now(datetime.UTC).isoformat() + "Z"
                item['rejected_by'] = data.get("by", "admin")
                break
        with open(path, 'w') as fh:
            json.dump(arr, fh, indent=2)
        # Log rejection
        try:
            with open(ACTIONS_LOG_PATH, "a") as fh:
                fh.write(json.dumps({"intel_rejection": item}) + "\n")
        except Exception as e:
            LOG.info("Could not write audit log: %s", e)
        return jsonify({"status":"rejected", "id": rule_id})
    except Exception as e:
        LOG.exception('Reject suggestion failed')
        return jsonify({"error": str(e)}), 500


@app.route('/defense/scan', methods=['POST'])
def defense_scan():
    """Trigger a scan (YARA + ClamAV) for a given file path or recommendation id.

    JSON payload: { "path": "/path/to/file", "rec_id": "..." }
    Requires admin Authorization header.
    """
    auth = request.headers.get('Authorization', '')
    if auth != f"Bearer {ADMIN_TOKEN}":
        return jsonify({"error": "unauthorized"}), 401

    data = request.get_json(silent=True) or {}
    path = data.get('path')
    rec_id = data.get('rec_id')

    if rec_id and not path:
        raw = r.hget('defense:recs', rec_id)
        if not raw:
            return jsonify({"error":"rec not found"}), 404
        rec = json.loads(raw)
        path = rec.get('event', {}).get('path')

    if not path:
        return jsonify({"error":"missing path"}), 400

    # Try a few import mechanisms to be robust in different execution contexts
    import traceback
    import importlib
    # Try to load helpers via normal import, fallback to file-spec loader, then to subprocess script
    try:
        module = importlib.import_module('defense.scan_helpers')
        run_yara_scan = module.run_yara_scan
        run_clamav_scan = module.run_clamav_scan
    except Exception as e1:
        tb1 = traceback.format_exc()
        try:
            run_yara_scan, run_clamav_scan = _load_scan_helpers()
        except Exception as e2:
            tb2 = traceback.format_exc()
            # final fallback: run scan_helpers as a subprocess (script mode)
            try:
                cmd = [sys.executable, os.path.join(os.path.dirname(__file__), 'scan_helpers.py'), path]
                p = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
                out = json.loads(p.stdout)
                yara_res = out.get('yara')
                clamav_res = out.get('clamav')
                # persist results
                rec.setdefault('scans', {})
                rec['scans']['yara'] = yara_res
                rec['scans']['clamav'] = clamav_res
                r.hset("defense:recs", rec['id'], json.dumps(rec))
                try:
                    with open(ACTIONS_LOG_PATH, 'a') as fh:
                        fh.write(json.dumps({'scan': rec}) + '\n')
                except Exception as e:
                    LOG.info('Could not write scan audit: %s', e)
                return True
            except Exception as e3:
                tb3 = traceback.format_exc()
                LOG.exception('Scan helpers import failed (all fallbacks)')
                return jsonify({"error": "scan helpers missing (all fallbacks failed)", "import1": str(e1), "import1_trace": tb1, "import2": str(e2), "import2_trace": tb2, "import3": str(e3), "import3_trace": tb3}), 500

    # Execute scans with robust error handling
    try:
        yara_res = run_yara_scan(path)
        clamav_res = run_clamav_scan(path)
    except Exception as e:
        LOG.exception('Scan execution failed')
        import traceback
        tb = traceback.format_exc()
        return jsonify({"error": "scan execution failed", "exc": str(e), "trace": tb}), 500

    # attach scan results to rec if rec id provided
    if rec_id:
        try:
            rec['scans'] = rec.get('scans', {})
            rec['scans']['yara'] = yara_res
            rec['scans']['clamav'] = clamav_res
            r.hset('defense:recs', rec_id, json.dumps(rec))
        except Exception:
            pass

    # write to actions log
    try:
        with open(ACTIONS_LOG_PATH, 'a') as fh:
            fh.write(json.dumps({'scan': {'path': path, 'yara': yara_res, 'clamav': clamav_res}}) + '\n')
    except Exception:
        pass

    return jsonify({"yara": yara_res, "clamav": clamav_res})


@app.route('/defense/scan_exec', methods=['POST'])
def defense_scan_exec():
    """Directly execute the scan helper script via subprocess and return the JSON output.

    Payload: {"path": "/path/to/file"}
    """
    auth = request.headers.get('Authorization', '')
    if auth != f"Bearer {ADMIN_TOKEN}":
        return jsonify({"error": "unauthorized"}), 401
    data = request.get_json(silent=True) or {}
    path = data.get('path')
    if not path:
        return jsonify({"error":"missing path"}), 400
    try:
        cmd = [sys.executable, os.path.join(os.path.dirname(__file__), 'scan_helpers.py'), path]
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        if p.returncode != 0:
            return jsonify({"error":"scan script failed", "stdout": p.stdout, "stderr": p.stderr}), 500
        out = json.loads(p.stdout)
        # persist to the rec if provided in payload
        rec_id = data.get('rec_id')
        if rec_id:
            try:
                raw = r.hget('defense:recs', rec_id)
                if raw:
                    rec = json.loads(raw)
                    rec.setdefault('scans', {})
                    rec['scans']['yara'] = out.get('yara')
                    rec['scans']['clamav'] = out.get('clamav')
                    r.hset('defense:recs', rec_id, json.dumps(rec))
            except Exception:
                pass
        try:
            with open(ACTIONS_LOG_PATH, 'a') as fh:
                fh.write(json.dumps({'scan_exec': {'path': path, 'result': out}}) + '\n')
        except Exception:
            pass
        return jsonify(out)
    except Exception as e:
        LOG.exception('Scan exec failed')
        import traceback
        return jsonify({"error": str(e), "trace": traceback.format_exc()}), 500

@app.route("/defense/approve", methods=["POST"])
def approve():
    auth = request.headers.get("Authorization", "")
    if auth != f"Bearer {ADMIN_TOKEN}":
        return jsonify({"error": "unauthorized"}), 401
    data = request.get_json(force=True)
    rec_id = data.get("id")
    if not rec_id:
        return jsonify({"error":"missing id"}), 400
    rec_raw = r.hget("defense:recs", rec_id)
    if not rec_raw:
        return jsonify({"error":"not found"}), 404
    rec = json.loads(rec_raw)
    rec["status"] = "approved"
    rec["approved_at"] = datetime.now(datetime.UTC).isoformat() + "Z"
    rec["approved_by"] = data.get("by", "admin")

    r.hset("defense:recs", rec_id, json.dumps(rec))

    # record approval in Redis list for multi-approver flow
    try:
        approver = rec["approved_by"]
        r.rpush(f"defense:approvals:{rec_id}", approver)
        # set TTL so approval history doesn't linger indefinitely unless required
        r.expire(f"defense:approvals:{rec_id}", int(os.getenv('APPROVAL_TTL', '604800')))
    except Exception as e:
        LOG.info("Could not record approval in Redis: %s", e)

    # log approval
    try:
        with open(ACTIONS_LOG_PATH, "a") as fh:
            fh.write(json.dumps({"approval": rec}) + "\n")
    except Exception as e:
        LOG.info("Could not write audit log: %s", e)

    # check if we should auto-remediate
    try:
        required = int(os.getenv('REQUIRED_APPROVALS', '1'))
        approvals = r.llen(f"defense:approvals:{rec_id}")
        if approvals >= required and os.getenv('ALLOW_AUTO_REMEDIATE', 'false').lower() == 'true':
            # Attempt a best-effort remediation based on rec.action
            try:
                _execute_action(rec)
                rec['status'] = 'remediated'
                r.hset("defense:recs", rec_id, json.dumps(rec))
                try:
                    with open(ACTIONS_LOG_PATH, "a") as fh:
                        fh.write(json.dumps({"remediation_executed": rec}) + "\n")
                except Exception as e:
                    LOG.info("Could not write remediation audit: %s", e)
            except Exception as e:
                LOG.info("Remediation execution failed: %s", e)
    except Exception as e:
        LOG.info("Error checking auto-remediation conditions: %s", e)

    # in suggest-only mode we don't execute actions by default; return the recommendation
    return jsonify({"status":"approved", "id": rec_id})


@app.route("/defense/reject", methods=["POST"])
def reject():
    auth = request.headers.get("Authorization", "")
    if auth != f"Bearer {ADMIN_TOKEN}":
        return jsonify({"error": "unauthorized"}), 401
    data = request.get_json(force=True)
    rec_id = data.get("id")
    if not rec_id:
        return jsonify({"error":"missing id"}), 400
    rec_raw = r.hget("defense:recs", rec_id)
    if not rec_raw:
        return jsonify({"error":"not found"}), 404
    rec = json.loads(rec_raw)
    rec["status"] = "rejected"
    rec["rejected_at"] = datetime.now(datetime.UTC).isoformat() + "Z"
    rec["rejected_by"] = data.get("by", "admin")
    r.hset("defense:recs", rec_id, json.dumps(rec))
    try:
        with open(ACTIONS_LOG_PATH, "a") as fh:
            fh.write(json.dumps({"rejection": rec}) + "\n")
    except Exception as e:
        LOG.info("Could not write audit log: %s", e)
    return jsonify({"status":"rejected", "id": rec_id})


@app.route("/defense/audit", methods=["GET"])
def audit():
    """Return recent audit entries (file-based) and approval counts from Redis."""
    auth = request.headers.get("Authorization", "")
    if auth != f"Bearer {ADMIN_TOKEN}":
        return jsonify({"error":"unauthorized"}), 401
    entries = []
    try:
        if os.path.exists(ACTIONS_LOG_PATH):
            with open(ACTIONS_LOG_PATH, 'r') as fh:
                lines = fh.readlines()[-200:]
            for l in lines:
                try:
                    entries.append(json.loads(l))
                except Exception:
                    entries.append({'raw': l.strip()})
    except Exception as e:
        LOG.info("Could not read audit log: %s", e)
    # include approvals per rec
    try:
        keys = r.keys('defense:approvals:*')
        for k in keys:
            rec_id = k.split(':')[-1]
            approvals = r.lrange(k, 0, -1)
            entries.append({'rec_id': rec_id, 'approvals': approvals})
    except Exception as e:
        LOG.info("Could not list approvals: %s", e)
    return jsonify(entries)


    def _execute_action(rec):
        """Execute a remediation action if an actionable script exists.

    This function is conservative: actions are dry-run unless PERFORM_ACTIONS=true.
    """
    action = rec.get('action') or rec.get('recommended_action') or 'none'
    LOG.info("Attempting to execute action '%s' for rec %s", action, rec.get('id'))
    if action == 'none' or action == 'suggested':
        LOG.info("No actionable remediation defined for rec %s", rec.get('id'))
        return False

    # map to script names: e.g., 'quarantine' -> quarantine_process.sh with pid as parameter
    scripts_dir = os.path.join(os.path.dirname(__file__), '..', 'defense', 'actions')

    if action == 'quarantine':
        pid = None
        try:
            pid = rec.get('event', {}).get('proc', {}).get('pid') or rec.get('event', {}).get('pid')
        except Exception:
            pid = None
        if not pid:
            LOG.info("No pid available to quarantine for rec %s", rec.get('id'))
            return False
        script = os.path.join(scripts_dir, 'quarantine_process.sh')
        cmd = [script, str(pid)]
    elif action == 'block_ip':
        ip = None
        try:
            ip = rec.get('event', {}).get('src_ip') or rec.get('event', {}).get('ip')
        except Exception:
            ip = None
        if not ip:
            LOG.info("No IP available to block for rec %s", rec.get('id'))
            return False
        script = os.path.join(scripts_dir, 'block_ip.sh')
        cmd = [script, str(ip)]
    elif action == 'scan':
        # request a file scan (YARA + ClamAV). The event should include `path` or `proc` info to locate file
        try:
            run_yara_scan, run_clamav_scan = _load_scan_helpers()
        except Exception as e:
            LOG.info("Scan helpers not available: %s", e)
            return False
        path = rec.get('event', {}).get('path')
        if not path:
            # try to derive path from pid (best-effort) - not implemented here
            LOG.info("No path supplied for scan in rec %s", rec.get('id'))
            return False
        yara_result = run_yara_scan(path)
        clamav_result = run_clamav_scan(path)
        # attach results to the recommendation and persist
        rec.setdefault('scans', {})
        rec['scans']['yara'] = yara_result
        rec['scans']['clamav'] = clamav_result
        r.hset("defense:recs", rec['id'], json.dumps(rec))
        try:
            with open(ACTIONS_LOG_PATH, 'a') as fh:
                fh.write(json.dumps({'scan': rec}) + '\n')
        except Exception as e:
            LOG.info('Could not write scan audit: %s', e)
        return True
    else:
        LOG.info("Unknown action '%s' for rec %s", action, rec.get('id'))
        return False

    # Ensure script exists and is executable
    if not os.path.exists(script):
        LOG.info("Remediation script not found: %s", script)
        return False

    # run script (it will respect PERFORM_ACTIONS env var)
    import subprocess
    subprocess.run(cmd, check=False)
    return True

@app.route("/defense/history", methods=["GET"])
def history():
    # read from Elasticsearch if available, fallback to Redis
    if es:
        try:
            res = es.search(index=INDEX_NAME, sort=[{"time":{"order":"desc"}}], size=100)
            hits = [h["_source"] for h in res.get("hits", {}).get("hits", [])]
            return jsonify(hits)
        except Exception as e:
            LOG.info("Elasticsearch query failed: %s", e)
    # fallback
    return list_recs()

if __name__ == "__main__":
    host = os.getenv("LISTEN_ADDR", "0.0.0.0")
    port = int(os.getenv("LISTEN_PORT", "5001"))
    LOG.info("Starting OpenClaw defense agent on %s:%s", host, port)
    app.run(host=host, port=port)
