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
