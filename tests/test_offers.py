from waitlist.offers import Entry, offer_candidates


def test_excludes_cancelled_entries():
    entries = [Entry("Ada", 540, cancelled=True), Entry("Lin", 550)]
    assert offer_candidates(entries) == ("Lin",)


def test_sorts_by_request_time_and_preserves_ties():
    entries = [Entry("Bo", 550), Entry("Ada", 540), Entry("Lin", 550)]
    assert offer_candidates(entries) == ("Ada", "Bo", "Lin")


def test_empty_waitlist():
    assert offer_candidates([]) == ()


def test_filters_entries_on_either_side_of_cutoff():
    entries = [Entry("Ada", 599), Entry("Lin", 601)]
    assert offer_candidates(entries, since=600) == ("Lin",)
