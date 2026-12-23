"""Small in-memory BM25 index over the shop's Markdown sections."""
from collections import Counter
from dataclasses import dataclass
from functools import cache
from math import log
import re

from .config import ROOT

TOP_K = 2
STOP = set("""для или под при есть нет как какой какая какие сколько нужно нужен нужна
можно что где когда чем это меня мой мне еще уже будет про после курс курса курсе
курсу курсы курсов курсам обучение обучения расскажи узнать хочу надо ли на""".split())
# Strip one common inflection, without modifying technical names or short roots.
ENDING = re.compile(r"(.{3,}?)(иями|ами|ями|ого|его|ому|ему|ыми|ими|ение|ения|ению|ений|"
                    r"ать|ить|ять|ется|ются|иям|иях|ов|ев|ам|ям|ах|ях|ой|ей|ом|ем|ые|ие|ий|ый|"
                    r"ая|яя|ую|юю|ое|ее|ых|их|а|я|ы|и|у|ю|е|о|ь)$")


def tokens(text):
    for word in re.findall(r"[a-zа-я0-9]+", text.casefold().replace("ё", "е")):
        if word in STOP or len(word) == 1 and not word.isdigit():
            continue
        if re.fullmatch("[а-я]+", word):
            word = ENDING.sub(r"\1", word)
        yield word


@dataclass(frozen=True)
class Section:
    source: str
    heading: str
    text: str


def sections():
    for source in ("rules", "courses"):
        text = (ROOT / "shop" / f"{source}.md").read_text(encoding="utf-8")
        for part in re.split(r"(?m)^#{1,6}\s+", text):
            heading, _, body = part.partition("\n")
            if body.strip():
                yield Section(source, heading.strip(), body.strip())


class Index:
    def __init__(self, chunks):
        self.rows = []
        df = Counter()
        for chunk in chunks:
            terms = Counter(tokens(f"{chunk.heading} {chunk.heading} {chunk.text}"))
            df.update(terms.keys())
            self.rows.append((chunk, terms, terms.total()))
        n = len(self.rows)
        self.avg = sum(length for _, _, length in self.rows) / n
        self.idf = {term: log(1 + (n - freq + .5) / (freq + .5))
                    for term, freq in df.items()}

    def search(self, query, source="all", limit=TOP_K):
        words = set(tokens(query))
        hits = []
        for chunk, tf, length in self.rows:
            if source not in ("all", chunk.source):
                continue
            k1, b = 1.5, .75
            norm = k1 * (1 - b + b * length / self.avg)
            score = sum(self.idf[w] * tf[w] * (k1 + 1) / (tf[w] + norm)
                        for w in words if tf[w])
            if score > 0:
                hits.append(dict(source=chunk.source + ".md", heading=chunk.heading,
                                 text=chunk.text, score=round(score, 4)))
        return sorted(hits, key=lambda hit: -hit["score"])[:limit]


@cache
def index():
    return Index(sections())
