import numpy as np
import pandas as pd
from shapely.geometry import LineString

from src.evaluation.matching import hungarian_match, prf
from src.evaluation.metrics import evaluate_split


def test_exact_matches():
    gt = np.array([[0, 0], [20, 0], [40, 0]])
    pred = gt + [1.0, 0.5]
    pairs, up, ug = hungarian_match(pred, gt, 10)
    assert len(pairs) == 3 and not up and not ug
    assert all(i == j for i, j, _ in pairs)


def test_radius_edge_inclusive_and_exclusive():
    gt = np.array([[0.0, 0.0]])
    assert len(hungarian_match(np.array([[10.0, 0.0]]), gt, 10)[0]) == 1
    pairs, up, ug = hungarian_match(np.array([[10.0001, 0.0]]), gt, 10)
    assert not pairs and up == [0] and ug == [0]


def test_duplicate_predictions_one_to_one():
    gt = np.array([[0.0, 0.0]])
    pred = np.array([[1.0, 0.0], [2.0, 0.0], [0.5, 0.0]])
    pairs, up, ug = hungarian_match(pred, gt, 10)
    assert len(pairs) == 1 and pairs[0][0] == 2 and sorted(up) == [0, 1] and not ug


def test_hungarian_beats_greedy():
    # greedy nearest would pair pred0-gt1 (1 m) and leave gt0 unmatched (pred1-gt0 = 12 m > 10)
    gt = np.array([[0.0, 0.0], [9.0, 0.0]])
    pred = np.array([[8.0, 0.0], [12.0, 0.0]])
    pairs, up, ug = hungarian_match(pred, gt, 10)
    assert len(pairs) == 2 and not up and not ug


def test_far_pairs_never_forced():
    gt = np.array([[0.0, 0.0], [100.0, 0.0]])
    pred = np.array([[50.0, 0.0]])
    pairs, up, ug = hungarian_match(pred, gt, 10)
    assert not pairs and up == [0] and sorted(ug) == [0, 1]


def test_empty_inputs():
    assert hungarian_match(np.empty((0, 2)), np.array([[0, 0]]), 10) == ([], [], [0])
    assert hungarian_match(np.array([[0, 0]]), np.empty((0, 2)), 10) == ([], [0], [])


def test_prf():
    m = prf(8, 2, 2)
    assert m["recall"] == 0.8 and m["precision"] == 0.8 and abs(m["f1"] - 0.8) < 1e-12


CFG = {"matching": {"match_radius_m": 10, "sensitivity_radii_m": [3, 5, 10, 15],
                    "corridor_buffer_m": 30, "exclude_dev_from_val": True}}
LINE = LineString([(0, 0), (500, 0)])


def test_evaluate_split_buffer_dev_exclusion_and_no_coords():
    gt = pd.DataFrame({"gt_id": ["a", "b", "c", "far", "dev_near"], "x": [50, 100, 150, 200, 300],
                       "y": [5, 5, 5, 200, 5], "has_luminaire": [True, True, True, True, True],
                       "source": ["field", "gsv_visual", "aerial", "field", "field"]})
    dev = pd.DataFrame({"gt_id": ["d1"], "x": [302.0], "y": [5.0], "has_luminaire": [True], "source": ["field"]})
    assets = pd.DataFrame({"asset_key": [1, 2, 3, 4], "x": [51, 103, 400, 301], "y": [5, 6, 5, 5],
                           "has_luminaire": [True, True, True, True]})
    m, rows = evaluate_split("VAL", assets, gt, LINE, CFG, eps_m=5, dev_gt=dev)
    lum = m["luminaire"]
    assert lum["gt_total"] == 3 and lum["tp"] == 2 and lum["fp"] == 1 and lum["fn"] == 1
    assert m["luminaire_recall_excl_gsv_visual"] == 0.5
    assert not {"x", "y"} & set(rows.columns)
    assert m["sensitivity_recall_by_radius"]["3"] == 1 / 3
