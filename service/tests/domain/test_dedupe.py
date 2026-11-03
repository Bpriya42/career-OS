"""URL normalisation and the company+title+location key (plan §7.11, FR-5, golden case 11)."""

import pytest

from career_os.domain.dedupe import dup_key, norm_url

GH = "https://job-boards.greenhouse.io/acmerobotics/jobs/4012345007"


@pytest.mark.parametrize(
    "variant",
    [
        GH + "?utm_source=linkedin&utm_medium=social",
        GH + "?gh_src=a1b2c3d4",
        GH + "/",
        GH.replace("https://", "https://www.") + "?ref=newsletter",
        GH.upper().replace("HTTPS", "https") + "?trackingId=xyz",
    ],
)
def test_golden_11_tracking_params_do_not_make_a_new_url(variant) -> None:
    assert norm_url(variant) == norm_url(GH) == "job-boards.greenhouse.io/acmerobotics/jobs/4012345007"


def test_meaningful_query_params_are_kept() -> None:
    a = norm_url("https://globexlabs.wd5.myworkdayjobs.com/en-US/careers/job?gh_jid=111&utm_campaign=x")
    b = norm_url("https://globexlabs.wd5.myworkdayjobs.com/en-US/careers/job?gh_jid=222")
    assert a == "globexlabs.wd5.myworkdayjobs.com/en-us/careers/job?gh_jid=111"
    assert a != b


def test_lever_source_params_are_dropped() -> None:
    url = "https://jobs.lever.co/globexlabs/5f1c2d3e-aaaa-bbbb-cccc-1234567890ab"
    assert norm_url(url + "?lever-source=LinkedIn&lever-origin=applied") == norm_url(url)


@pytest.mark.parametrize(
    "url",
    [
        "https://www.linkedin.com/jobs/view/3987654321/?trk=public_jobs_topcard&refId=abc%3D%3D",
        "https://www.linkedin.com/jobs/collections/recommended/?currentJobId=3987654321&eBP=x",
        "https://www.linkedin.com/jobs/search/?currentJobId=3987654321&keywords=ml%20engineer",
    ],
)
def test_linkedin_urls_collapse_to_the_job_view(url) -> None:
    assert norm_url(url) == "linkedin.com/jobs/view/3987654321"


def test_empty_url() -> None:
    assert norm_url(None) == norm_url("") == ""


def test_dup_key_ignores_case_and_punctuation() -> None:
    a = dup_key("Acme Robotics, Inc.", "Machine Learning Engineer — New Grad", "San Francisco, CA")
    b = dup_key("acme robotics inc", "Machine-Learning Engineer, New Grad", "San Francisco CA")
    assert a == b == "acme robotics inc|machine learning engineer new grad|san francisco ca"


def test_dup_key_keeps_different_roles_apart() -> None:  # D12: similar titles are allowed
    assert dup_key("Globex Labs", "ML Engineer", "Remote") != dup_key(
        "Globex Labs", "ML Engineer II", "Remote"
    )
