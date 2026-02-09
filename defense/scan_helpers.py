import os
import subprocess
import logging

LOG = logging.getLogger("openclaw_defense.scan")

YARA_RULE_DIR = os.path.join(os.path.dirname(__file__), 'yara')
YARA_RULE_FILE = os.path.join(YARA_RULE_DIR, 'rules.yar')


def run_yara_scan(path):
    """Run yara-python against a file path and return matches (list of dicts)."""
    try:
        import yara
    except Exception as e:
        LOG.info("yara-python not available: %s", e)
        return {"error": "yara-python not installed"}

    try:
        rules = yara.compile(filepath=YARA_RULE_FILE)
        matches = rules.match(path)
        results = []
        for m in matches:
            results.append({"rule": m.rule, "meta": m.meta})
        return {"matches": results}
    except Exception as e:
        LOG.info("YARA scan failed: %s", e)
        return {"error": str(e)}


def run_clamav_scan(path):
    """Run clamscan (or clamd) on a file; fallback to running a ClamAV container if clamscan not present.

    Best-effort approach:
    - If `clamscan` available on host, use it
    - Else if `docker compose` available and a `clamav` service exists, copy file into ./data/scan and run `docker compose run --rm clamav clamscan /scan/<file>`
    - Else fallback to direct `docker run` call
    """
    try:
        # Prefer system clamscan if available
        subprocess.run(["clamscan", "--version"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        cmd = ["clamscan", "-v", "--no-summary", path]
        p = subprocess.run(cmd, capture_output=True, text=True)
        return {"retcode": p.returncode, "output": p.stdout + p.stderr}
    except Exception:
        # not available or failed; try compose-based container run
        try:
            # ensure ./data/scan exists and copy file in
            data_scan = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'data', 'scan'))
            os.makedirs(data_scan, exist_ok=True)
            fname = os.path.basename(path)
            dest = os.path.join(data_scan, fname)
            import shutil
            shutil.copy2(path, dest)
            # Use docker compose if available
            try:
                p = subprocess.run(["docker", "compose", "run", "--rm", "clamav", "clamscan", f"/scan/{fname}"], capture_output=True, text=True, timeout=120)
                return {"retcode": p.returncode, "output": p.stdout + p.stderr}
            except Exception:
                # fallback to docker run image directly mounted to /scan
                p = subprocess.run(["docker", "run", "--rm", "-v", f"{data_scan}:/scan:ro", "mkodockx/clamav:alpine", "clamscan", f"/scan/{fname}"], capture_output=True, text=True, timeout=120)
                return {"retcode": p.returncode, "output": p.stdout + p.stderr}
        except Exception as e:
            LOG.info("ClamAV scan failed: %s", e)
            return {"error": str(e)}

    # Should not reach here
    return {"error": "unknown failure"}


if __name__ == '__main__':
    import sys
    import json
    if len(sys.argv) < 2:
        print('usage: scan_helpers.py <path>')
        sys.exit(2)
    p = sys.argv[1]
    yara_res = run_yara_scan(p)
    clamav_res = run_clamav_scan(p)
    print(json.dumps({'yara': yara_res, 'clamav': clamav_res}))
