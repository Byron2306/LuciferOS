#!/usr/bin/env python3
"""Simple local mock model service to simulate a secure, local Ollama runtime.
Provides an example /predict endpoint.
"""
import os
import json
import logging
from flask import Flask, request, jsonify

LOG = logging.getLogger('metatron_ollama_model')
logging.basicConfig(level=logging.INFO)

app = Flask(__name__)

@app.route('/predict', methods=['POST'])
def predict():
    data = request.get_json(force=True)
    prompt = data.get('prompt', '')
    mode = data.get('mode', 'analysis')
    # Very small, safe deterministic mock
    resp = {'response': f'[LOCAL-OLLAMA-MOCK] Mode={mode} Reply to: {prompt[:300]}'}
    return jsonify(resp)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.getenv('METATRON_OLLAMA_MODEL_PORT', '5002')))
