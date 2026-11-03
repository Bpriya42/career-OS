"""Cached ground-truth context (plan §10.3). Stable content only: no dates, ids or JD text."""

from career_os.profile import LoadedFile, Profile
from career_os.prompts.preamble import ROLE_PREAMBLE


def _file(f: LoadedFile) -> str:
    return f'<file path="{f.rel_path}">\n{f.text}\n</file>'


def ground_truth_system(
    p: Profile, lane_keys: list[str], *, standards=False, rubric=False, template=False, gold=False
) -> tuple[str, dict[str, str]]:
    files = [p.archetype, p.master, *[p.lanes[k] for k in sorted(set(lane_keys))]]
    if standards:
        files.append(p.standards)
    if rubric:
        files.append(p.rubric)
    if template:
        files.append(p.template)
    if gold:
        files.extend(p.gold)
    text = "\n\n".join([ROLE_PREAMBLE, *(_file(f) for f in files)])
    opened = {f.rel_path: f.sha256 for f in files}
    return text, opened  # the provider wraps it: Anthropic adds cache_control (§10.1a)
