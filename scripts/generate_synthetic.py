#!/usr/bin/env python3
"""Write the SYNTHETIC replay suite to datasets/synthetic/ (deterministic, seeded)."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.services.synthetic import generate_suite  # noqa: E402

n = int(sys.argv[1]) if len(sys.argv) > 1 else 12
suite = generate_suite(n)
out = ROOT / "datasets" / "synthetic" / "replay_suite_v1.json"
out.write_text(json.dumps({"data_kind": "synthetic", "generator": "backend/app/services/synthetic.py",
                           "note": "SYNTHETIC — not real-world evidence", "scenarios": suite}, ensure_ascii=False))
print(f"wrote {len(suite)} scenarios -> {out.relative_to(ROOT)} ({out.stat().st_size // 1024} KiB)")
