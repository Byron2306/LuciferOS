"""Metatron policy engine
Provides scoring and enforcement recommendations for model endpoints.
"""
from typing import Dict, Any

# Simple scoring heuristics based on affordances and persistence
# This is intentionally conservative and auditable (deterministic rules)

def compute_score(entry: Dict[str, Any]) -> int:
    """Compute a simple numeric risk score (0-10) for the model entry."""
    score = 0

    # High-level capabilities
    features = entry.get('features', {}) or {}
    # tools: none/constrained/full
    tools = features.get('tools', 'none')
    if tools == 'full':
        score += 3
    elif tools == 'constrained':
        score += 1

    # execution/autonomy
    if entry.get('autonomous', False):
        score += 3

    # persistence/memory
    if entry.get('persistence', False):
        score += 2

    # multi-agent / collaborative
    if entry.get('multi_agent', False):
        score += 2

    # network/web access increases risk
    if features.get('web', False):
        score += 1

    # local runtimes that run without provider controls increase risk
    hosting = entry.get('hosting', '').lower()
    if hosting in ('self-hosted', 'local'):
        score += 1

    # clamp
    if score > 10:
        score = 10
    if score < 0:
        score = 0
    return score


def evaluate_entry(entry: Dict[str, Any]) -> Dict[str, Any]:
    """Return a policy dict describing allowed modes and required gates."""
    score = compute_score(entry)

    policy = {
        'score': score,
        'allowed_modes': [],
        'requires_human_approval': True,
        'scope_enforcement': 'strict',
        'notes': [],
    }

    # default conservative decisions
    if score >= 8:
        policy['allowed_modes'] = ['plan-only', 'suggest-only']
        policy['requires_human_approval'] = True
        policy['scope_enforcement'] = 'non-bypassable'
        policy['notes'].append('High risk: disallow direct execution; require human gating and immutable audit')
    elif score >= 6:
        policy['allowed_modes'] = ['plan-only', 'suggest-only']
        policy['requires_human_approval'] = True
        policy['scope_enforcement'] = 'strict'
        policy['notes'].append('Elevated risk: no autonomous execution; human-in-the-loop required')
    elif score >= 3:
        policy['allowed_modes'] = ['analysis-only', 'plan-only']
        policy['requires_human_approval'] = True
        policy['scope_enforcement'] = 'medium'
        policy['notes'].append('Moderate risk: execution privileges should be bounded and logged')
    else:
        policy['allowed_modes'] = ['chat-only', 'analysis-only']
        policy['requires_human_approval'] = False
        policy['scope_enforcement'] = 'minimal'
        policy['notes'].append('Low risk: allowed modes are read/analysis only')

    # add a simple garak-like placeholder risk fields if present
    if 'garak_score' in entry:
        policy['garak_score'] = entry['garak_score']

    policy['model_id'] = entry.get('model_id') or entry.get('name')
    policy['provider'] = entry.get('provider')

    return policy
