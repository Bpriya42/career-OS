import pkgutil

from career_os.obs.prompts import all_specs, read_lock


def test_every_prompt_module_has_a_spec():
    import career_os.prompts as pkg

    names = {m.name for m in pkgutil.iter_modules(pkg.__path__)}
    with_spec = {s.module.rsplit(".", 1)[1] for s in all_specs().values()}
    assert names - with_spec == set()


def test_lock_matches_specs():
    lock, problems = read_lock(), []
    for pid, spec in all_specs().items():
        cur = lock.get(pid)
        if cur is None:
            problems.append(f"{pid}: not in registry.lock.json; run `uv run career-os-prompts lock`")
        elif cur["version"] == spec.version and cur["hash"] != spec.hash:
            problems.append(f"{pid}: prompt text changed; bump PROMPT version in {spec.module}")
        elif cur["version"] != spec.version:
            problems.append(f"{pid}: version bumped; run `uv run career-os-prompts lock`")
    assert problems == []
