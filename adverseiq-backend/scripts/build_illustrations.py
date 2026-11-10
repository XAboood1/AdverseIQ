"""Generate checked-in frontend illustrations from the same backend source of truth."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.services.illustrations import illustration, teaching_cases

if __name__ == "__main__":
    target = ROOT.parent / "adverse-frontend" / "src" / "data" / "illustrations.json"
    data = {
        key: {
            mode: illustration(key, mode).model_dump(mode="json")
            for mode in ("rapid", "mechanism", "hypothesis")
        }
        for key in teaching_cases()
    }
    # Stable illustration creation date; regenerating does not imply a new model experiment.
    for modes in data.values():
        for result in modes.values():
            result["provenance"]["generated_at"] = "2026-11-09T00:00:00Z"
    target.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(
        "Generated three teaching scenarios in all three modes (nine labelled illustrations)"
    )
