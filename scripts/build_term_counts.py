"""Build the word list used by the TF-IDF baseline. Only needed to update the list.

Download the "Text" version of the O*NET database from https://www.onetcenter.org/database.html,
then run: uv run python scripts/build_term_counts.py path/to/db_31_1_text.zip
"""

import csv
import io
import json
import sys
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

import cherryproof_nlp
from cherryproof_nlp.matching.tfidf import words

OUTPUT = Path(cherryproof_nlp.__file__).parent / "data" / "term_counts.json"
COLUMNS = {
    "Occupation Data.txt": ("Title", "Description"),
    "Task Statements.txt": ("Task",),
    "Software Skills.txt": ("Workplace Example", "Element Name"),
}
# Leaving out words of only one or two occupations keeps the file small. The engine treats a word
# that is not listed as rare, so little is lost.
FEWEST_OCCUPATIONS = 3

archive = zipfile.ZipFile(sys.argv[1])
occupations: dict[str, set[str]] = defaultdict(set)
for name, columns in COLUMNS.items():
    [path] = [item for item in archive.namelist() if item.endswith("/" + name)]
    with archive.open(path) as file:
        for row in csv.DictReader(io.TextIOWrapper(file, "utf-8"), delimiter="\t"):
            text = " ".join(row[column] for column in columns)
            occupations[row["O*NET-SOC Code"]].update(words(text))

counts = Counter(word for found in occupations.values() for word in found)
kept = {word: n for word, n in sorted(counts.items()) if n >= FEWEST_OCCUPATIONS}
data = {
    "source": "O*NET 31.1 Database, U.S. Department of Labor, CC BY 4.0. Only counts were kept.",
    "documents": len(occupations),
    "counts": kept,
}
OUTPUT.write_text(json.dumps(data, ensure_ascii=False, indent=0) + "\n", "utf-8", newline="\n")
print(f"{len(kept)} words from {len(occupations)} occupations written to {OUTPUT}")
