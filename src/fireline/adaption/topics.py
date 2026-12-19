"""Offline topic retrieval over the original and Adaption-rewritten simulation questions."""
import json
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import linear_kernel

DATA = Path(__file__).resolve().parents[3] / "docs" / "adaption"
# Curated by source question, independent of API output order.
TOPICS = {
    "Wind shifts": "wind_shift",
    "Humidity rises": "overnight",
    "A steep": "slope",
    "Two spot": "spot_fire",
    "A unit's": "water",
}
# Author-written diagnostic queries. Never used to fit the index.
PROBES = {
    "wind_shift": ["Gusts changed direction on the east flank", "New wind direction near the crew", "Where did the wind shift?"],
    "overnight": ["Damp conditions after dark", "The night shift reports rising humidity", "Overnight weather has eased"],
    "slope": ["Dry forest on a hill", "Fire climbs the ridge", "Steep terrain threatens a breakout"],
    "spot_fire": ["New ignitions beyond the perimeter", "Several spot fires with limited units", "Another front opened downwind"],
    "water": ["Tank almost empty", "Low water reserves", "Running out of suppression capacity"],
}


def index_rows(augmented=True):
    rows = [json.loads(line) for line in (DATA / "smoke_output.jsonl").read_text(encoding="utf8").splitlines()]
    pairs = []
    for row in rows:
        topic, = [v for k, v in TOPICS.items() if row["prompt"].startswith(k)]
        pairs.append((topic, row["prompt"]))
        if augmented:
            pairs.append((topic, row["enhanced_prompt"]))
    return pairs


def route(queries, augmented=True):
    pairs = index_rows(augmented)
    vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5))
    matrix = vectorizer.fit_transform([text for _, text in pairs])
    similarities = linear_kernel(vectorizer.transform(queries), matrix)
    return [pairs[int(row.argmax())][0] if row.max() > 0 else "unknown" for row in similarities]


def benchmark():
    cases = [(topic, q) for topic, queries in PROBES.items() for q in queries]
    report = {"cases": [{"query": q, "expected": topic} for topic, q in cases]}
    for name, aug in [("original", False), ("augmented", True)]:
        predictions = route([q for _, q in cases], aug)
        for case, pred in zip(report["cases"], predictions):
            case[name] = pred
        report[name] = {
            "index_rows": len(index_rows(aug)),
            "accuracy": sum(c[name] == c["expected"] for c in report["cases"]) / len(cases),
        }
    return report
