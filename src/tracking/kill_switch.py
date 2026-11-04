"""Mechanical accept/reject (CLAUDE.md Kill Switch + config/evaluation.yaml). No judgment here."""
from __future__ import annotations


def _gains(iter_num: int, ks: dict) -> dict:
    if iter_num <= 5:
        return ks["iter_1_to_5"]
    if iter_num <= 15:
        return ks["iter_6_to_15"]
    return {"min_median_error_gain_m": None, **ks["iter_16_to_20"]}


def decide(iter_num: int, target: str, val: dict, predecessor_val: dict | None,
           history: list[dict], eval_cfg: dict) -> dict:
    """val / predecessor_val: VAL metrics dicts. history: prior registry rows (dicts) in order.

    Returns {accepted, verdict, reasons[], checks{}, hard_stop: str|None, miss: bool}.
    """
    ks, cons = eval_cfg["kill_switch"], eval_cfg["constraints"]
    rec = val["luminaire"]["recall"] or 0.0
    prec = val["luminaire"]["precision"] or 0.0
    med = val["localization"]["median_m"]
    checks = {
        "precision_floor_check": prec >= cons["precision_floor"],
        "recall_hard_floor_check": rec >= cons["luminaire_recall_hard_floor"],
        "median_ceiling_check": med is not None and med <= cons["localization_median_hard_ceiling_m"],
    }
    reasons, hard = [], None

    if iter_num == 1:
        reasons.append("iter_001 is the reference baseline (OD-009: exempt from 0.50 recall floor)")
        out = {"accepted": True, "verdict": "REFERENCE", "reasons": reasons, "checks": checks,
               "hard_stop": None, "miss": False, "recall_delta": None, "median_delta_m": None}
        return out

    if iter_num > ks["max_iterations_per_phase"]:
        return {"accepted": False, "verdict": "HARD_STOP", "reasons": ["phase iteration cap"], "checks": checks,
                "hard_stop": "max_iterations_per_phase", "miss": False, "recall_delta": None, "median_delta_m": None}

    g = _gains(iter_num, ks)
    p_rec = predecessor_val["luminaire"]["recall"] or 0.0
    p_med = predecessor_val["localization"]["median_m"]
    d_rec = rec - p_rec
    d_med = (p_med - med) if (p_med is not None and med is not None) else None
    improved = d_rec >= g["min_recall_gain"] - 1e-12
    if target == "localization" and g.get("min_median_error_gain_m") is not None and d_med is not None:
        improved = improved or d_med >= g["min_median_error_gain_m"] - 1e-12
    reasons.append(f"recall delta {d_rec:+.4f} (need >= {g['min_recall_gain']})")
    if target == "localization":
        reasons.append(f"median error gain {d_med if d_med is None else round(d_med, 3)} m "
                       f"(need >= {g.get('min_median_error_gain_m')})")
    ok = checks["precision_floor_check"] and checks["recall_hard_floor_check"]
    if not checks["precision_floor_check"]:
        reasons.append(f"precision {prec:.3f} < floor {cons['precision_floor']}")
    if not checks["recall_hard_floor_check"]:
        reasons.append(f"recall {rec:.3f} < hard floor {cons['luminaire_recall_hard_floor']}")
    accepted = bool(improved and ok)
    miss = not improved

    # consecutive misses (registry history excludes the reference)
    streak = 0
    for h in reversed([h for h in history if h.get("iter_id") != "iter_001"]):
        if str(h.get("kill_switch_verdict", "")).startswith("MISS"):
            streak += 1
        else:
            break
    if miss and streak + 1 >= ks["consecutive_failures_before_stop"]:
        hard = "consecutive_misses"
    # OD-009: if no iteration reaches the floor by iter_005 -> full stop
    if iter_num >= 5 and hard is None:
        best = max([rec] + [float(h.get("luminaire_recall") or 0) for h in history if h.get("iter_id") != "iter_001"])
        if best < cons["luminaire_recall_hard_floor"]:
            hard = "recall_floor_not_reached_by_iter_005"

    verdict = ("ACCEPT" if accepted else ("MISS" if miss else "REJECT_CONSTRAINT"))
    return {"accepted": accepted, "verdict": verdict, "reasons": reasons, "checks": checks,
            "hard_stop": hard, "miss": miss, "recall_delta": d_rec, "median_delta_m": d_med}
