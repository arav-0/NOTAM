"""Benchmark evaluation against the 330-NOTAM synthetic dataset."""

from app.api.routes import run_dataset_evaluation


def test_330_dataset_meets_prototype_targets():
    res = run_dataset_evaluation()
    assert res["dataset_size"] == 330
    m = res["metrics"]
    assert m["field_extraction_accuracy"] >= 0.95
    assert m["category_classification_accuracy"] >= 0.95
    assert m["dedup_f1"] >= 0.85
    assert m["conflict_precision"] >= 0.90
    assert m["conflict_recall"] >= 0.90
    assert res["elapsed_ms"] < 10000
