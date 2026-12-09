# eco-education-search-index

A local, SQLite-backed education catalog search engine. Index learning resources, courses, and cohorts; retrieve relevant results using weighted lexical ranking and validated catalog filters.

## Quick start

Requires Python 3.11 or newer. The core uses only the standard library.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -e '.[dev]'
python -m eco_education_search_index
```

```python
from eco_education_search_index import EcoEducationSearchIndexStore

catalog = EcoEducationSearchIndexStore("education-catalog.sqlite")
catalog.index_document({
    "id": "course-python-foundations",
    "kind": "course",
    "title": "Python Foundations",
    "description": "Programming fundamentals with guided practice.",
    "subject": "Computer Science",
    "level": "beginner",
    "cohort_id": "autumn-2026",
    "tags": ["python", "programming"],
})
results = catalog.search(
    "python programming",
    kind="course",
    subject="Computer Science",
    level="beginner",
    cohort_id="autumn-2026",
    tags=["python"],
)
```

Documents require a unique ID, a `resource`, `course`, or `cohort` kind, and a title. Optional metadata includes description, subject, level, cohort ID, and tags. Re-indexing an ID atomically replaces its document and terms. Queries require searchable words; kind, subject, level, cohort, tags, and result count are validated before use. Tag filters require all requested tags to match.

Ranking uses document-frequency inverse rarity, term frequency, and field weights (title first, then subject, tags, and description). Multiword queries match any query term; documents matching more terms accrue more relevance. Filters are exact metadata matches (case-insensitive); the query itself is Unicode-aware and case-insensitive.

## Development

```powershell
python -m unittest discover -s tests -v
ruff check .
python -m compileall -q src tests
python -m pip wheel --no-deps --no-build-isolation . -w dist
```

See [architecture](docs/architecture.md) and the [project page](https://simoouahbiGHALINOA.github.io/eco-education-search-index/).
