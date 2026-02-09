"""Threat Intel ingestion and normalization for Metatron
Stubs for MISP and VirusTotal connectors. This module will:
- Pull indicators from vetted sources
- Normalize to canonical format
- Suggest detection rules (YARA / Suricata) and write to suggestions queue for human review

Note: actual API integrations require API keys stored in Vault or env vars. This module provides safe stubs and local-file ingestion for testing.
"""
import os
import json
import logging
from datetime import datetime

LOG = logging.getLogger('metatron_intel')
REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
SUGGESTED_PATH = os.getenv('METATRON_INTEL_SUGGESTIONS', os.path.join(REPO_ROOT, 'data', 'intel', 'suggested_rules.json'))

os.makedirs(os.path.dirname(SUGGESTED_PATH), exist_ok=True)


class MISPClient:
    def __init__(self, url=None, api_key=None):
        self.url = url or os.getenv('MISP_URL')
        self.api_key = api_key or os.getenv('MISP_API_KEY')

    def pull_recent(self):
        # Placeholder: in production call MISP API and return indicators
        LOG.info('MISP pull stub called')
        return []


class VirusTotalClient:
    def __init__(self, api_key=None):
        self.api_key = api_key or os.getenv('VIRUSTOTAL_API_KEY')

    def pull_iocs(self):
        LOG.info('VirusTotal pull stub called')
        return []


def normalize_indicator(ind):
    # Turn raw indicator into canonical form
    # Example output: {type: 'url'/'ip'/'hash', value: '...', source: 'misp', observed: '2026-02-05T..Z'}
    if not ind: return None
    # Very simple heuristic
    typ = 'unknown'
    v = ind
    if '/' in v or v.startswith('http'):
        typ = 'url'
    elif v.count('.') == 3 and all(p.isdigit() for p in v.split('.')[:4]):
        typ = 'ip'
    elif len(v) in (32,40,64):
        typ = 'hash'
    return {'type': typ, 'value': v, 'observed': datetime.utcnow().isoformat() + 'Z'}


def suggest_rule_for_indicator(ind):
    # Generate a naive YARA/Suricata suggestion.
    # These are suggestions ONLY and must be reviewed.
    if not ind: return None
    rule = {
        'id': f"suggest-{int(datetime.utcnow().timestamp())}",
        'indicator': ind,
        'suggested_by': 'ingest_stub',
        'suggested_at': datetime.utcnow().isoformat() + 'Z',
        'yara': f"rule suspicious_{ind['type']}_{ind['value'][:8]} {{\n  strings:\n    $s0 = \"{ind['value']}\"\n  condition:\n    $s0\n}}",
        'suricata': None,
        'status': 'pending_review'
    }
    return rule


def append_suggestion(sugg):
    try:
        arr = []
        if os.path.exists(SUGGESTED_PATH):
            with open(SUGGESTED_PATH) as fh:
                arr = json.load(fh) or []
        arr.append(sugg)
        with open(SUGGESTED_PATH, 'w') as fh:
            json.dump(arr, fh, indent=2)
        LOG.info('Appended suggestion %s', sugg.get('id'))
        return True
    except Exception as e:
        LOG.exception('Failed to append suggestion')
        return False


def ingest_from_file(path):
    """Utility to ingest a simple newline-delimited file of indicators for testing."""
    try:
        with open(path) as fh:
            lines = [l.strip() for l in fh if l.strip()]
    except Exception as e:
        LOG.exception('Failed to read file %s', path)
        return 0
    count = 0
    for l in lines:
        ind = normalize_indicator(l)
        if not ind: continue
        s = suggest_rule_for_indicator(ind)
        append_suggestion(s)
        count += 1
    return count
