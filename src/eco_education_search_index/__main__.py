"""Run an in-memory education catalog search example."""

import json

from . import EcoEducationSearchIndexStore


def main() -> None:
    store = EcoEducationSearchIndexStore(":memory:")
    store.index_document(
        {
            "id": "course-python-foundations",
            "kind": "course",
            "title": "Python Foundations",
            "description": "Build programming fundamentals through guided practice.",
            "subject": "Computer Science",
            "level": "beginner",
            "cohort_id": "autumn-2026",
            "tags": ["programming", "python"],
        }
    )
    results = store.search("python programming", kind="course", level="beginner")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
