import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]


def test_show_saved_prints_headline_numbers_from_saved_results():
    out = subprocess.run(
        [sys.executable, str(HERE / "show_saved.py")], capture_output=True, text=True, check=True, cwd=HERE
    ).stdout
    assert "composition:s=0.5                         53.54   rank 1 of 16" in out
    assert "composition:s=1.0                         54.90   rank 1 of 16" in out
    assert "Spearman  0.879 (0.812 to 0.921)" in out
    assert "R1     0.00            0.01" in out


def test_show_saved_reads_only_the_json_it_is_given(tmp_path):
    data = json.loads((HERE / "results" / "analysis.json").read_text())
    data["candidates"][0]["val_mean"] = 99.0  # fictional edit, only in the temp copy
    alt = tmp_path / "alt.json"
    alt.write_text(json.dumps(data))
    out = subprocess.run(
        [sys.executable, str(HERE / "show_saved.py"), "--json", str(alt)],
        capture_output=True, text=True, check=True, cwd=tmp_path,
    ).stdout
    assert "99.00" in out
    assert "Full tables and figures" not in out
