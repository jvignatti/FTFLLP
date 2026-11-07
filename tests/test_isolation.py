"""Hard blocker 3: ground truth isolation (CLAUDE.md, Ground Truth Isolation).

Enforced by code inspection, not trust:
  1. No file under src/ except src/evaluation/ mentions the GT env var or imports src.evaluation.ground_truth.
  2. src/evaluation/ writes only to eval_* tables (no INSERT/UPDATE/DELETE on pipeline tables, no
     imports of the pipeline storage writers).
  3. Configs contain no coordinates (corridors referenced by file path only).
  4. Registered GT hashes, if any, match the files that would be read at evaluation time.
  5. Nothing outside the evaluation package reaches ground_truth via notebooks/ or tests/ helpers.
"""
from __future__ import annotations

import ast
import os
import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
EVAL = SRC / "evaluation"
GT_ENV = "FTFLLP_" + "GT_DIR"  # split so this file itself is not a false positive anywhere
PIPELINE_TABLES = ("panoramas", "images", "detections", "observations", "assets", "asset_observations", "audit")


def _py(dirpath: Path):
    return [p for p in dirpath.rglob("*.py") if "__pycache__" not in p.parts]


def _outside_eval():
    return [p for p in _py(SRC) if EVAL not in p.parents]


def _imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    mods = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            mods |= {a.name for a in n.names}
        elif isinstance(n, ast.ImportFrom) and n.module:
            mods.add(n.module)
            mods |= {f"{n.module}.{a.name}" for a in n.names}
    return mods


def test_gt_env_var_only_in_evaluation():
    bad = [str(p.relative_to(ROOT)) for p in _outside_eval() if GT_ENV in p.read_text(encoding="utf-8")]
    assert not bad, f"GT env var referenced outside src/evaluation: {bad}"


def test_ground_truth_module_only_imported_in_evaluation():
    bad = []
    for p in _outside_eval():
        mods = _imports(p)
        if any(m == "src.evaluation.ground_truth" or m.startswith("src.evaluation.ground_truth.") for m in mods):
            bad.append(str(p.relative_to(ROOT)))
        txt = p.read_text(encoding="utf-8")
        if re.search(r"evaluation\s*import\s*(\(|[^\n]*\b)ground_truth\b", txt):
            bad.append(str(p.relative_to(ROOT)))
    assert not bad, f"ground_truth imported outside src/evaluation: {bad}"


def test_only_ground_truth_module_reads_env_var_inside_evaluation():
    users = [p.name for p in _py(EVAL) if GT_ENV in p.read_text(encoding="utf-8")]
    assert users == ["ground_truth.py"], users


def test_evaluation_writes_only_eval_tables():
    write_re = re.compile(r"\b(INSERT\s+INTO|UPDATE|DELETE\s+FROM|TRUNCATE|DROP\s+TABLE|ALTER\s+TABLE)\s+(\w+)", re.I)
    bad = []
    for p in _py(EVAL):
        txt = p.read_text(encoding="utf-8")
        for verb, table in write_re.findall(txt):
            if not table.lower().startswith("eval_"):
                bad.append(f"{p.name}: {verb} {table}")
        mods = _imports(p)
        for m in mods:
            if m.startswith("src.storage.postgis.write") or m.startswith("src.storage.postgis.apply"):
                bad.append(f"{p.name}: imports {m}")
        if re.search(r"\.to_parquet\(|\.to_file\(", txt) and p.name not in ("fn_pack.py",):
            bad.append(f"{p.name}: writes files")
    assert not bad, bad


def test_fn_pack_writes_no_coordinates():
    txt = (EVAL / "fn_pack.py").read_text(encoding="utf-8")
    m = re.search(r"idx\.append\(\{(.*?)\}\)", txt, re.S)
    assert m, "fn_pack index row not found"
    keys = set(re.findall(r'"(\w+)"\s*:', m.group(1)))
    forbidden = {"x", "y", "lat", "lon", "lng", "geometry", "geom", "coords"}
    assert not keys & forbidden, keys & forbidden


def test_evaluation_outputs_carry_no_coordinates():
    """metrics.evaluate_split match rows: ids + distances only."""
    txt = (EVAL / "metrics.py").read_text(encoding="utf-8")
    for row in re.findall(r"rows \+?= \[\{(.*?)\}", txt, re.S):
        keys = set(re.findall(r'"(\w+)"\s*:', row))
        assert not keys & {"x", "y", "lat", "lon", "geometry"}, keys


_COORD_PAIR = re.compile(r"-?\d{1,3}\.\d{4,}\s*,\s*-?\d{1,3}\.\d{4,}")


def _walk(o, path=""):
    if isinstance(o, dict):
        for k, v in o.items():
            yield from _walk(v, f"{path}.{k}")
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from _walk(v, f"{path}[{i}]")
    else:
        yield path, o


def test_configs_contain_no_coordinates():
    bad = []
    for p in (ROOT / "config").rglob("*.yaml"):
        txt = p.read_text(encoding="utf-8")
        if _COORD_PAIR.search(txt):
            bad.append(f"{p.name}: coordinate-like pair")
        data = yaml.safe_load(txt) or {}
        for path, v in _walk(data):
            key = path.lower().rsplit(".", 1)[-1]
            if key in ("lat", "lon", "lng", "latitude", "longitude", "coordinates", "bbox", "center"):
                bad.append(f"{p.name}: {path}")
            if isinstance(v, float) and re.search(r"\b(lat|lon|coord)", path.lower()):
                bad.append(f"{p.name}: {path}")
        for path, v in _walk(data):
            if path.endswith(".file") and isinstance(v, str) and "corridor" in path:
                assert v.endswith(".geojson")
    assert not bad, bad


def test_gitignore_guards_ground_truth():
    gi = (ROOT / ".gitignore").read_text(encoding="utf-8")
    for pat in ("ground_truth/", "*_dev.geojson", "*_val.geojson", "data/raw/*", ".env"):
        assert pat in gi, pat


def test_registered_gt_hashes_match_files():
    """If GT is registered and reachable, the file read at evaluation time must match its hash."""
    import json
    reg = json.loads((ROOT / "data" / "raw" / "file_hashes.json").read_text(encoding="utf-8"))["ground_truth"]
    if not reg:
        pytest.skip("no GT registered yet")
    d = os.environ.get(GT_ENV)
    if not d:
        pytest.skip("GT dir env var unset")
    gt_dir = Path(d).resolve()
    assert ROOT not in gt_dir.parents and gt_dir != ROOT, "GT dir must be outside the repo"
    import hashlib
    for name, digest in reg.items():
        p = gt_dir / name
        assert p.exists(), f"registered GT file missing: {name}"
        assert hashlib.sha256(p.read_bytes()).hexdigest() == digest, f"GT hash mismatch: {name}"


def test_ground_truth_load_verifies_hash_before_parsing():
    src = (EVAL / "ground_truth.py").read_text(encoding="utf-8")
    body = src[src.index("def load("):]
    assert body.index("verify(") < body.index("read_file("), "hash must be verified before GT is parsed"


def test_no_gt_files_inside_repo():
    hits = [str(p.relative_to(ROOT)) for p in ROOT.rglob("*.geojson")
            if ".venv" not in p.parts and re.search(r"(_dev|_val|_gt|_b\d)\.geojson$", p.name)]
    assert not hits, f"GT-like files inside the repo: {hits}"


def test_notebooks_do_not_touch_gt():
    for p in (ROOT / "notebooks").rglob("*"):
        if p.is_file() and p.suffix in (".py", ".ipynb"):
            txt = p.read_text(encoding="utf-8", errors="ignore")
            assert GT_ENV not in txt and "ground_truth" not in txt, p


HOLDOUT_ENV = "FTFLLP_" + "HOLDOUT_DIR"


def test_holdout_dir_only_in_holdout_module():
    """JC's exam labels (OD-016) have the same isolation as GT."""
    bad = [str(p.relative_to(ROOT)) for p in _py(SRC)
           if p.name != "holdout.py" and (HOLDOUT_ENV in p.read_text(encoding="utf-8")
                                         or "FTFLLP_" + "HOLDOUT" in p.read_text(encoding="utf-8"))]
    assert not bad, f"holdout location referenced outside src/evaluation/holdout.py: {bad}"


def test_holdout_module_imported_only_inside_evaluation():
    bad = []
    for p in _outside_eval():
        mods = _imports(p)
        txt = p.read_text(encoding="utf-8")
        if any(m.startswith("src.evaluation.holdout") for m in mods) or re.search(r"evaluation\s*import\s*[^\n]*\bholdout\b", txt):
            bad.append(str(p.relative_to(ROOT)))
    assert not bad, f"holdout imported outside src/evaluation: {bad}"


def test_no_human_labels_inside_repo():
    """Raw review decisions and label snapshots must live in the holdout dir, not the repo tree."""
    hits = [str(p.relative_to(ROOT)) for p in (ROOT / "data").rglob("*")
            if p.name in ("decisions.jsonl", "labels_snapshot.json", "exam_poles.json")]
    assert not hits, hits
