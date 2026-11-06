"""Module layering rules from architecture §5, checked by parsing every module with ast."""

import ast
import re
from pathlib import Path

PKG = Path(__file__).resolve().parents[1] / "src" / "career_os"
SQL = re.compile(
    r"\b(SELECT\b.+\bFROM|INSERT INTO|UPDATE \w+ SET|DELETE FROM|CREATE (TABLE|INDEX)|ALTER TABLE)\b"
)
VENDOR_SDKS = {"anthropic", "openai"}


def modules() -> dict[str, ast.Module]:
    out = {}
    for path in sorted(PKG.rglob("*.py")):
        rel = path.relative_to(PKG.parent).with_suffix("").as_posix().replace("/", ".")
        out[rel.removesuffix(".__init__")] = ast.parse(path.read_text(encoding="utf-8"))
    return out


def imports(tree: ast.Module) -> set[str]:
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names.add(node.module)
            names.update(f"{node.module}.{a.name}" for a in node.names)
    return names


def within(name: str, prefix: str) -> bool:
    return name == prefix or name.startswith(prefix + ".")


MODULES = modules()


def test_package_was_found() -> None:
    assert "career_os.rules" in MODULES and "career_os.domain.lanes" in MODULES


def test_rule_1_domain_and_rules_are_pure() -> None:
    allowed = ("career_os.domain", "career_os.rules")
    bad = [
        f"{mod} imports {imp}"
        for mod, tree in MODULES.items()
        if within(mod, "career_os.domain") or mod == "career_os.rules"
        for imp in imports(tree)
        if within(imp, "career_os") and not any(within(imp, a) for a in allowed)
    ]
    assert bad == []


def test_rule_2_nothing_imports_api() -> None:
    # app.py mounts the routers (plan §9.2), so it is the one allowed importer.
    bad = [
        f"{mod} imports {imp}"
        for mod, tree in MODULES.items()
        if not within(mod, "career_os.api") and mod != "career_os.app"
        for imp in imports(tree)
        if within(imp, "career_os.api")
    ]
    assert bad == []


def test_rule_3_only_db_contains_sql() -> None:
    bad = [
        f"{mod}: {node.value[:60]!r}"
        for mod, tree in MODULES.items()
        if not within(mod, "career_os.db")
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and SQL.search(node.value)
    ]
    assert bad == []


def test_rule_4_only_providers_import_vendor_sdks() -> None:
    bad = [
        f"{mod} imports {imp}"
        for mod, tree in MODULES.items()
        if not within(mod, "career_os.llm.providers")
        for imp in imports(tree)
        if imp.split(".")[0] in VENDOR_SDKS
    ]
    assert bad == []


def test_rule_5_only_the_llm_client_imports_the_providers() -> None:
    # `career_os.llm.providers.base` (the neutral types) is shared; the vendor-backed modules are not.
    bad = [
        f"{mod} imports {imp}"
        for mod, tree in MODULES.items()
        if mod != "career_os.llm.client" and not within(mod, "career_os.llm.providers")
        for imp in imports(tree)
        if within(imp, "career_os.llm.providers") and imp != "career_os.llm.providers.base"
    ]
    assert bad == []


def provider_calls_outside_invoke(tree: ast.Module) -> list[str]:
    """Calls of `.structured(` / `.research(` on `self._provider(...)` that are not inside `_invoke`."""
    bad = []
    for fn in ast.walk(tree):
        if not isinstance(fn, ast.FunctionDef) or fn.name == "_invoke":
            continue
        for node in ast.walk(fn):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr in {"structured", "research"}
                and isinstance(node.func.value, ast.Call)
                and getattr(node.func.value.func, "attr", "") == "_provider"
            ):
                bad.append(f"{fn.name} calls a provider directly")
    return bad


def test_rule_6_providers_are_called_only_in_invoke() -> None:
    # The closures `call(p, ...)` in structured()/research() call `p.structured`, not `self._provider(...)`.
    assert provider_calls_outside_invoke(MODULES["career_os.llm.client"]) == []
    source = (PKG / "llm" / "client.py").read_text(encoding="utf-8")
    assert source.count("self._provider(") == 1


def test_rule_6_detector_catches_a_direct_provider_call() -> None:
    sneaky = ast.parse(
        "class Llm:\n"
        "    def _invoke(self):\n"
        "        return self._provider('x').structured()\n"
        "    def shortcut(self):\n"
        "        return self._provider('x').research()\n"
    )
    assert provider_calls_outside_invoke(sneaky) == ["shortcut calls a provider directly"]


# `subprocess` and the string "node" belong to the bridge runner. Three modules run other tools (pdflatex,
# git) may import it too. KNOWN_EXCEPTIONS are existing modules outside WP A5 files that use it only for
# `subprocess.run` on pdflatex/git probes or `TimeoutExpired`; the owning work packages should drop them.
SUBPROCESS_ALLOWED = {
    "career_os.bridge.runner",
    "career_os.latex.compile",
    "career_os.latex.verify_toolchain",
    "career_os.twin_write",
}
KNOWN_EXCEPTIONS = {"career_os.latex.fit", "career_os.api.health"}


def test_rule_7_only_the_bridge_runner_spawns_processes() -> None:
    bad = [
        f"{mod} imports subprocess"
        for mod, tree in MODULES.items()
        if mod not in SUBPROCESS_ALLOWED | KNOWN_EXCEPTIONS and "subprocess" in imports(tree)
    ]
    assert bad == []
    stale = [m for m in KNOWN_EXCEPTIONS if m not in MODULES or "subprocess" not in imports(MODULES[m])]
    assert stale == [], f"remove from KNOWN_EXCEPTIONS: {stale}"


def test_rule_7_the_string_node_is_only_in_the_bridge() -> None:
    bad = [
        mod
        for mod, tree in MODULES.items()
        if not within(mod, "career_os.bridge")
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant) and node.value == "node"
    ]
    assert bad == []
