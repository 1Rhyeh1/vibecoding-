"""Section heading detection for English academic PDFs."""
import re

SECTION_ALIASES = [
    ("Abstract", ["abstract", "summary"]),
    ("Introduction", ["introduction", "motivation"]),
    ("Related Work", ["related work", "related works", "background", "prior work"]),
    ("Method", ["method", "methods", "methodology", "approach", "proposed method", "our approach", "model", "framework", "implementation details"]),
    ("Experiments", ["experiments", "experiment", "experimental setup", "experimental details", "experimental setup and results", "evaluation", "setup", "datasets"]),
    ("Results", ["results", "main results", "analysis", "empirical results", "ablation", "ablations", "ablation study"]),
    ("Discussion", ["discussion"]),
    ("Conclusion", ["conclusion", "conclusions", "concluding remarks"]),
    ("Limitations", ["limitations", "limitation", "future work", "broader impact"]),
    ("References", ["references", "bibliography", "works cited"]),
    ("Appendix", ["appendix", "appendices", "supplementary material", "supplementary"]),
]

NUMBER_PREFIX = re.compile(r"^\d+(\.\d+)*\s*[\.:]?\s+")
TRAILING_COLON = re.compile(r"[:：]\s*$")
HEADING_MAX_LEN = 64


def _normalize(line):
    text = NUMBER_PREFIX.sub("", line.strip())
    text = TRAILING_COLON.sub("", text)
    text = re.sub(r"\s+", " ", text.lower())
    return text


def detect_section(line):
    """Return a canonical section name when the line is a heading, else None."""
    stripped = (line or "").strip()
    if not stripped or len(stripped) > HEADING_MAX_LEN:
        return None
    if stripped.endswith(".") and not stripped.endswith("..."):
        return None
    normalized = _normalize(stripped)
    for canonical, aliases in SECTION_ALIASES:
        if normalized in aliases:
            return canonical
    return None