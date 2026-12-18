import re
from dataclasses import dataclass

CLAUSE_RE = re.compile(r"(?m)^(\d+(?:\.\d+)*)\s*[.)]?\s+")


@dataclass
class ParsedClause:
    path: str
    text: str
    order_index: int


def parse_clauses(raw: bytes) -> list[ParsedClause]:
    text = raw.decode("utf-8", errors="ignore").strip()
    if not text:
        return []
    matches = list(CLAUSE_RE.finditer(text))
    if not matches:
        return [ParsedClause(path="1", text=text, order_index=0)]

    clauses: list[ParsedClause] = []
    for i, m in enumerate(matches):
        start = m.start()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        body = text[start:end].strip()
        if body:
            clauses.append(ParsedClause(path=m.group(1), text=body, order_index=i))
    return clauses


def chunk_text(text: str, max_words: int = 200, overlap: int = 30) -> list[str]:
    words = text.split()
    if len(words) <= max_words:
        return [text] if words else []
    chunks: list[str] = []
    step = max(1, max_words - overlap)
    for i in range(0, len(words), step):
        piece = " ".join(words[i : i + max_words])
        chunks.append(piece)
        if i + max_words >= len(words):
            break
    return chunks