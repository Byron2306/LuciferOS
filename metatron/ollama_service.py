#!/usr/bin/env python3
"""Simulated local Ollama-like model (safe, offline stub).
This is a restricted inference service intended for testing and demo.
It intentionally does not perform tool execution and is minimal by design.
"""
from flask import Flask, request, jsonify
import os

app = Flask(__name__)

@app.route('/predict', methods=['POST'])
def predict():
    data = request.get_json(force=True)
    prompt = data.get('prompt', '')
    # Very simple deterministic reply for testing
    reply = f"[OLLAMA-SAFE] Response to: {prompt[:200]}"
    # Banner that indicates 'suggest-only' nature
    return jsonify({"reply": reply, "metadata": {"mode": data.get('mode','analysis'), "note":"offline-simulated"}})

if __name__ == '__main__':
    host = os.getenv('OLLAMA_LISTEN', '0.0.0.0')
    port = int(os.getenv('OLLAMA_PORT', '5002'))
    app.run(host=host, port=port)
