"""GET /meta carries the Offer stage plumbing (TP 4.2)."""


def test_meta_has_offer_column_and_stage_keys(client) -> None:
    m = client.get("/meta").json()
    assert m["columns"] == [
        "queue",
        "to_apply",
        "applied",
        "screening",
        "interview",
        "offer",
        "rejected",
        "removed",
    ]
    assert m["labels"]["offer"] == "Offer"
    assert m["transitions"]["offer"] == ["interview", "rejected"]
    assert "offer" in m["closableFrom"]
    assert m["rejectionFrom"]["offer"] == "rejected_after_interview"
    assert m["stageOf"] == {
        "queue": "in_progress",
        "to_apply": "in_progress",
        "applied": "applied",
        "screening": "screen",
        "interview": "interview",
        "offer": "offer",
        "rejected": "rejected",
        "removed": "skipped",
    }
    assert m["stageLabels"]["in_progress"] == "In progress"
    assert len(m["boardColumns"]) == 7
    assert m["boardColumns"] == [
        "in_progress",
        "applied",
        "screen",
        "interview",
        "offer",
        "rejected",
        "skipped",
    ]
    assert m["offerOutcomes"] == {"pending": "Pending", "accepted": "Accepted", "declined": "Declined"}
    assert set(m["stageLabels"]) == set(m["boardColumns"])
