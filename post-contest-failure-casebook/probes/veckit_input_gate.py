"""Ask one veckit tree (argument 1) whether it accepts a prediction file (argument 2).

Calls the same input reader the scorer uses (score_h5ad._prediction) with no gene list
and no reordering. Prints JSON with accepted true/false and the scorer's message.
"""
import importlib.util
import json
import sys
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
prediction = Path(sys.argv[2]).resolve()
sys.path.insert(0, str(tree))
spec = importlib.util.spec_from_file_location("score_h5ad", tree / "score_h5ad.py")
score_h5ad = importlib.util.module_from_spec(spec)
spec.loader.exec_module(score_h5ad)

try:
    score_h5ad._prediction(prediction, None, need_coords=False, allow_reorder=False)
    result = {"accepted": True, "message": ""}
except ValueError as exc:
    result = {"accepted": False, "message": str(exc)}
print(json.dumps(result, indent=2))
