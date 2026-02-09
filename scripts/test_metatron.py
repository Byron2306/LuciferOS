#!/usr/bin/env python3
"""Quick local test util to exercise metatron policy engine without running the agent."""
from metatron import policy
import json

samples = json.load(open('metatron/directory.json'))
for name, entry in samples.items():
    p = policy.evaluate_entry(entry)
    print(name, '->', p['score'], p['allowed_modes'])
