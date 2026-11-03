"""Quote and number verification (plan §10.7)."""

import re
import unicodedata

_QUOTES = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"', "–": "-", "—": "-"})
# A number must end in a digit, so sentence punctuation after it ("by 40." / "in 2024,") is not part of it.
_NUM = re.compile(r"~?\d(?:[\d,.]*\d)?\s*%?")


def normalise(s: str) -> str:
    s = unicodedata.normalize("NFKC", s).translate(_QUOTES)
    s = re.sub(r"^\s*[-*•◦]\s*", "", s, flags=re.MULTILINE)  # list markers
    s = re.sub(r"\*\*|__|`", "", s)  # markdown emphasis
    s = re.sub(r"\\([^\w\s])", r"\1", s)  # markdown escapes: "\>90%" in a fact file is ">90%"
    return re.sub(r"\s+", " ", s).strip().lower()


def verify_quote(quote: str | None, source_file: str | None, files: dict[str, str]) -> str | None:
    """Return the path of the fact file that contains the quote verbatim, or None."""
    if not quote or len(quote.strip()) < 12:
        return None
    q = normalise(quote)
    if source_file in files and q in normalise(files[source_file]):
        return source_file
    return next((path for path, text in files.items() if q in normalise(text)), None)


def numbers_preserved(resume_text: str, source_quote: str) -> list[str]:
    """Numbers in the resume line that do not appear, identically (incl. '~'), in the source line."""
    src = {n.replace(" ", "") for n in _NUM.findall(source_quote)}
    return [n for n in (x.replace(" ", "") for x in _NUM.findall(resume_text)) if n not in src]
