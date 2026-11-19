"""Remote Rocketship client: config files, request shape, parsing, errors. No network."""

import json
import urllib.error

import pytest

from career_os import remote_rocketship as rr

FILTERS = {
    "jobTitleFilters": ["AI Engineer"],
    "locationFilters": ["United States"],
    "page": 7,
    "itemsPerPage": 3,
}


def job(i: int, **kw) -> dict:
    return {
        "id": i,
        "url": f"https://boards.greenhouse.io/acme/jobs/{i}",
        "roleTitle": "AI Engineer",
        "company": {"name": "Acme"},
        "created_at": "2026-11-18T10:00:00+00:00",
    } | kw


class FakePost:
    def __init__(self, pages: list[dict]):
        self.pages, self.bodies = pages, []

    def __call__(self, body, key):
        self.bodies.append((body, key))
        return self.pages[len(self.bodies) - 1]


def test_key_and_saved_search_come_from_the_skill_folder(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("REMOTE_ROCKETSHIP_CONFIG_DIR", str(tmp_path))
    assert rr.api_key() is None and rr.saved_filters() is None
    (tmp_path / "api-key").write_text("openclaw_abc\n", encoding="utf-8")
    (tmp_path / "preferences.json").write_text(json.dumps({"lastQueryFilters": FILTERS}), encoding="utf-8")
    assert rr.api_key() == "openclaw_abc"
    assert rr.saved_filters() == FILTERS
    monkeypatch.setenv("REMOTE_ROCKETSHIP_API_KEY", "from_env")
    assert rr.api_key() == "from_env"


def test_unreadable_preferences_mean_no_saved_search(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("REMOTE_ROCKETSHIP_CONFIG_DIR", str(tmp_path))
    (tmp_path / "preferences.json").write_text("{not json", encoding="utf-8")
    assert rr.saved_filters() is None
    (tmp_path / "preferences.json").write_text(json.dumps({"lastQueryFilters": {}}), encoding="utf-8")
    assert rr.saved_filters() is None


def test_fetch_pages_through_with_its_own_page_size_and_no_descriptions() -> None:
    post = FakePost(
        [
            {"jobOpenings": [job(1), job(2)], "pagination": {"hasNextPage": True}},
            {"jobOpenings": [job(3)], "pagination": {"hasNextPage": True}},
        ]
    )
    out = rr.fetch("k", FILTERS, post=post)
    assert [p.listing_key for p in out] == ["rr:1", "rr:2", "rr:3"]
    assert [b["filters"]["page"] for b, _ in post.bodies] == [1, 2]  # stops at MAX_PAGES
    assert all(b["filters"]["itemsPerPage"] == rr.PER_PAGE for b, _ in post.bodies)
    assert all(b["includeJobDescription"] is False and k == "k" for b, k in post.bodies)
    assert post.bodies[0][0]["filters"]["jobTitleFilters"] == ["AI Engineer"]


def test_fetch_stops_when_there_is_no_next_page() -> None:
    post = FakePost([{"jobOpenings": [job(1)], "pagination": {"hasNextPage": False}}])
    assert len(rr.fetch("k", FILTERS, post=post)) == 1 and len(post.bodies) == 1


def test_parse_maps_fields_and_skips_incomplete_jobs() -> None:
    payload = {"jobOpenings": [job(1), job(2, location="Austin, TX"), job(3, url=""), job(4, company={})]}
    a, b = rr.parse(payload, FILTERS)
    assert (a.title, a.company, a.portal, a.posted_at) == (
        "AI Engineer",
        "Acme",
        "remoterocketship",
        job(1)["created_at"],
    )
    assert a.location == "Remote (United States)"  # no location from the API: the searched one
    assert b.location == "Austin, TX"
    assert rr.parse({"jobOpenings": [job(5)]}, {})[0].location == "Remote"


@pytest.mark.parametrize(
    ("code", "text"),
    [
        (401, "refused the API key"),
        (403, "membership is not active"),
        (429, "daily limit"),
        (500, "HTTP 500"),
    ],
)
def test_http_errors_become_plain_sentences_without_the_key(monkeypatch, code, text) -> None:
    def boom(req, timeout):
        raise urllib.error.HTTPError(rr.API_URL, code, "x", {}, None)

    monkeypatch.setattr(rr.urllib.request, "urlopen", boom)
    with pytest.raises(rr.RemoteRocketshipError, match=text) as e:
        rr.fetch("secret_key_value", FILTERS)
    assert "secret_key_value" not in str(e.value)


def test_network_failure_is_a_plain_sentence(monkeypatch) -> None:
    def boom(req, timeout):
        raise urllib.error.URLError("down")

    monkeypatch.setattr(rr.urllib.request, "urlopen", boom)
    with pytest.raises(rr.RemoteRocketshipError, match="did not respond"):
        rr.fetch("k", FILTERS)
