"""One-to-one Hungarian matching within a radius (02_evaluation_protocol.md §2)."""
from __future__ import annotations



from src.utils.matching import hungarian_match  # noqa: E402,F401  (single implementation)


def prf(tp: int, fp: int, fn: int) -> dict:
    rec = tp / (tp + fn) if tp + fn else None
    prec = tp / (tp + fp) if tp + fp else None
    f1 = (2 * rec * prec / (rec + prec)) if rec and prec else (0.0 if rec is not None and prec is not None else None)
    return {"recall": rec, "precision": prec, "f1": f1, "tp": tp, "fp": fp, "fn": fn,
            "gt_total": tp + fn, "pred_total": tp + fp}
