#!/usr/bin/env python3
"""Repackage the PID (interstitial lung disease) bundle.

The editable JSONC sources live in pid_interstitial/ (one canonical manifest plus
one JSONC profile per diagnosis, citations in // comments beside the values they
justify). This script packages them into pid_interstitial.zip with _manifest.json
at the ZIP root, matching the layout the loader expects.
"""
import zipfile
from pathlib import Path

SRC = Path(__file__).with_name("pid_interstitial")
OUT = Path(__file__).with_name("pid_interstitial.zip")

files = sorted(SRC.glob("*.json"))
assert any(f.name == "_manifest.json" for f in files), "manifest missing"
profiles = [f for f in files if f.name != "_manifest.json"]

with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    for f in files:  # _manifest.json sorts first, so it lands at the ZIP root
        z.write(f, f.name)

print(f"Wrote {OUT}: 1 manifest, {len(profiles)} profiles, "
      f"{sum(1 for _ in files)} files.")
