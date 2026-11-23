import json

import pytest

from verbaflow_api.tools.pipeline_benchmark import summarize


def test_summary_serializes_and_uses_nearest_rank_p95() -> None:
    summary = summarize([1.0, 2.0, 3.0, 100.0])
    assert summary == {"n": 4, "min": 1.0, "p50": 2.5, "p95": 100.0, "max": 100.0}
    assert json.loads(json.dumps(summary))["p50"] == 2.5


def test_summary_rejects_missing_measurements() -> None:
    with pytest.raises(ValueError, match="empty_measurements"):
        summarize([])
