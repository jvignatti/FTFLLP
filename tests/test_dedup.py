import pandas as pd

from src.dedup.dbscan import consolidate

CFG = {"algorithm": "dbscan", "eps_m": 5, "min_samples": 1, "location": "score_weighted_mean",
       "triangulated_weight": 2.0, "has_luminaire_rule": "any_member_above_threshold"}


def _obs(points, lum=(0.3,), method="ground_plane"):
    rows = []
    for i, (x, y) in enumerate(points):
        rows.append({"obs_id": f"o{i}", "x": x, "y": y, "method": method, "pole_score": 0.5,
                     "luminaire_score": lum[i % len(lum)], "pano_id": f"p{i}", "image_id": i + 1,
                     "capture_date": "2023-07"})
    return pd.DataFrame(rows)


def test_three_m_apart_merge():
    a = consolidate(_obs([(0, 0), (3, 0)]), CFG, 0.15)
    assert len(a) == 1
    assert a.iloc[0].n_observations == 2 and a.iloc[0].n_panos == 2
    assert abs(a.iloc[0].x - 1.5) < 1e-9


def test_thirty_m_apart_separate():
    assert len(consolidate(_obs([(0, 0), (30, 0)]), CFG, 0.15)) == 2


def test_has_luminaire_any_member():
    a = consolidate(_obs([(0, 0), (2, 0)], lum=(0.05, 0.4)), CFG, 0.15)
    assert bool(a.iloc[0].has_luminaire) and a.iloc[0].luminaire_score == 0.4
    b = consolidate(_obs([(0, 0), (2, 0)], lum=(0.05, 0.1)), CFG, 0.15)
    assert not bool(b.iloc[0].has_luminaire)


def test_triangulated_members_weighted_higher():
    o = _obs([(0, 0), (4, 0)])
    o.loc[1, "method"] = "triangulation"
    a = consolidate(o, CFG, 0.15)
    assert abs(a.iloc[0].x - 8 / 3) < 1e-9


def test_unlocated_observations_dropped():
    o = _obs([(0, 0), (1, 0)])
    o.loc[1, "method"] = "none"
    assert consolidate(o, CFG, 0.15).iloc[0].n_observations == 1


def test_luminaire_crop_width_rules():
    from src.detection.owlv2 import luminaire_crop
    pole = (300, 100, 314, 450)          # 14 px wide, 350 px tall
    a = luminaire_crop(pole, 640, 640, {"top_frac": 0.40, "width_rule": "1.6x_bbox_width"})
    b = luminaire_crop(pole, 640, 640, {"top_frac": 0.40, "width_rule": "0.6x_bbox_height"})
    assert 22 <= a[2] - a[0] <= 24 and 210 <= b[2] - b[0] <= 212
    assert a[1] == b[1] == 100 and a[3] == b[3] == 240


def test_consensus_rule_is_cautious():
    cfg = dict(CFG, has_luminaire_rule="consensus_2")
    two_one_lit = _obs([(0, 0), (2, 0)], lum=(0.4, 0.05))
    assert not bool(consolidate(two_one_lit, cfg, 0.15).iloc[0].has_luminaire)
    two_both_lit = _obs([(0, 0), (2, 0)], lum=(0.4, 0.3))
    assert bool(consolidate(two_both_lit, cfg, 0.15).iloc[0].has_luminaire)
    single = _obs([(0, 0)], lum=(0.4,))
    assert bool(consolidate(single, cfg, 0.15).iloc[0].has_luminaire)


def test_crop_extends_above_box():
    from src.detection.owlv2 import luminaire_crop
    pole = (100, 200, 150, 400)   # 200 px tall
    c = luminaire_crop(pole, 640, 640, {"top_frac": 0.40, "width_rule": "1.6x_bbox_width", "extend_above_frac": 0.75})
    assert c[1] == 50 and c[3] == 280
