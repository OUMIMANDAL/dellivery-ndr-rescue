import os

import pytest

PATH = os.path.join(os.path.dirname(__file__), "..", "data", "sample_conversations.jsonl")


@pytest.mark.skipif(not os.path.exists(PATH), reason="sample conversations not present")
def test_outcome_accuracy_on_sample_conversations():
    from scripts import eval_harness
    r = eval_harness.run(PATH, limit=300)
    assert r["accuracy"] >= 0.95, r["failures"][:5]
