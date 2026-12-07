"""Job-URL cases ported from career-ops tests/linkedin-url.test.mjs @35b7c53; profile cases are ours."""

import pytest

from career_os.domain.linkedin_url import linkedin_guest_url, linkedin_job_id, linkedin_path_job_id, normalize

ID = "4402976479"
ACCEPTS = [
    f"https://www.linkedin.com/jobs/view/{ID}",
    f"https://www.linkedin.com/jobs/view/{ID}/",
    f"https://www.linkedin.com/jobs/view/staff-software-engineer-at-acme-{ID}",
    f"https://www.linkedin.com/jobs/view/engineer-2-at-acme-{ID}/",
    f"https://www.linkedin.com/jobs/view/{ID}/?refId=abc&trk=public_jobs",
    f"https://www.linkedin.com/jobs/search/?currentJobId={ID}&keywords=engineer",
    f"https://www.linkedin.com/comm/jobs/view/{ID}?trk=eml-job_card&trkEmail=eml-x",
    f"https://www.linkedin.com/jobs/collections/recommended/?currentJobId={ID}",
    f"https://linkedin.com/jobs/view/{ID}",
    f"https://uk.linkedin.com/jobs/view/{ID}",
    f"https://WWW.LinkedIn.COM/jobs/view/{ID}",
]
REJECTS = [
    f"https://example.com/jobs/view/{ID}",
    f"https://notlinkedin.com/jobs/view/{ID}",
    f"https://linkedin.com.evil.example/jobs/view/{ID}",
    f"https://linkedin.com.evil.example/jobs/search/?currentJobId={ID}",
    "https://www.linkedin.com/in/example-person",
    "https://www.linkedin.com/company/acme/jobs/",
    "https://www.linkedin.com/jobs/view/",
    "https://www.linkedin.com/jobs/view/staff-software-engineer-at-acme",
    "https://www.linkedin.com/jobs/view/not-a-number/",
    f"https://www.linkedin.com/comm/jobs/view/staff-engineer-{ID}",
    f"https://www.linkedin.com/jobs/view/{ID}/apply",
    f"https://www.linkedin.com/Jobs/View/{ID}",
    "https://www.linkedin.com/jobs/search/?keywords=engineer",
    "https://www.linkedin.com/jobs/search/?currentJobId=",
    "https://www.linkedin.com/jobs/search/?currentJobId=abc",
    f"https://www.linkedin.com/jobs/search/?currentJobId={ID}x",
]


@pytest.mark.parametrize("url", ACCEPTS)
def test_job_id_accepts(url):
    assert linkedin_job_id(url) == ID


@pytest.mark.parametrize("url", REJECTS)
def test_job_id_rejects(url):
    assert linkedin_job_id(url) is None


def test_path_wins_and_misc():
    assert linkedin_job_id(f"https://www.linkedin.com/jobs/view/{ID}/?currentJobId=111") == ID
    assert linkedin_job_id("https://linkedin.com./jobs/view/" + ID) is None  # strict host test
    assert linkedin_path_job_id(f"/comm/jobs/view/{ID}", "") == ID
    assert linkedin_guest_url(ID) == f"https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/{ID}"


@pytest.mark.parametrize(
    "url,want",
    [
        ("https://www.linkedin.com/in/Alex-Example/", "https://www.linkedin.com/in/alex-example"),
        ("http://linkedin.com/in/alex-example?utm_source=x#top", "https://www.linkedin.com/in/alex-example"),
        ("www.linkedin.com/in/alex-example", "https://www.linkedin.com/in/alex-example"),
        ("https://uk.linkedin.com/in/ALEX", "https://www.linkedin.com/in/alex"),
        ("  https://www.linkedin.com/in/alex-example/  ", "https://www.linkedin.com/in/alex-example"),
    ],
)
def test_normalize_profiles(url, want):
    assert normalize(url) == want


@pytest.mark.parametrize(
    "url",
    [
        "",
        "   ",
        "https://example.com/in/alex",
        "https://linkedin.com.evil.example/in/alex",
        "https://www.linkedin.com/company/acme",
        f"https://www.linkedin.com/jobs/view/{ID}",
        "https://www.linkedin.com/in/",
        "https://www.linkedin.com/in/alex/details",
        "ftp://www.linkedin.com/in/alex",
    ],
)
def test_normalize_rejects(url):
    assert normalize(url) is None
