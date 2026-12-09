import unittest

from eco_education_search_index import EcoEducationSearchIndexStore


class EducationSearchTests(unittest.TestCase):
    def setUp(self) -> None:
        self.store = EcoEducationSearchIndexStore(":memory:")
        self.store.index_document(
            {
                "id": "course-101",
                "kind": "course",
                "title": "Python for Data Science",
                "description": "Learn analysis, visualization, and practical modeling.",
                "subject": "Computer Science",
                "level": "beginner",
                "cohort_id": "fall-2026",
                "tags": ["python", "programming"],
            }
        )
        self.store.index_document(
            {
                "id": "resource-101",
                "kind": "resource",
                "title": "Data Science Reading List",
                "description": "A python companion with books and articles for data science.",
                "subject": "Computer Science",
                "level": "beginner",
                "tags": ["reading", "python"],
            }
        )
        self.store.index_document(
            {
                "id": "cohort-101",
                "kind": "cohort",
                "title": "Fall Science Study Group",
                "description": "Peer learning cohort for the fall term.",
                "subject": "Biology",
                "level": "intermediate",
                "cohort_id": "fall-2026",
                "tags": ["peer-learning"],
            }
        )

    def test_title_weighted_ranking_and_domain_filters(self) -> None:
        results = self.store.search(
            "python data science",
            kind="course",
            subject="computer science",
            level="beginner",
            cohort_id="fall-2026",
            tags=["python", "programming"],
        )
        self.assertEqual([result["id"] for result in results], ["course-101"])
        self.assertGreater(results[0]["score"], 0)
        self.assertEqual(self.store.search("python data science")[0]["id"], "course-101")

    def test_upsert_replaces_old_terms_and_metadata(self) -> None:
        self.store.index_document(
            {
                "id": "course-101",
                "kind": "course",
                "title": "Literature and Composition",
                "description": "A writing course.",
                "subject": "Humanities",
                "level": "advanced",
                "tags": ["writing"],
            }
        )
        self.assertEqual(self.store.search("python", kind="course"), [])
        updated = self.store.search("composition", subject="Humanities")
        self.assertEqual(updated[0]["id"], "course-101")
        self.assertEqual(updated[0]["level"], "advanced")

    def test_validates_documents_queries_filters_and_limits(self) -> None:
        with self.assertRaises(ValueError):
            self.store.index_document({"id": "bad", "kind": "learner", "title": "Learner"})
        for query, filters in (
            ("   ", {}),
            ("---", {}),
            ("python", {"kind": "learner"}),
            ("python", {"kind": []}),
            ("python", {"subject": ""}),
            ("python", {"tags": "python"}),
            ("python", {"limit": 101}),
        ):
            with self.subTest(query=query, filters=filters):
                with self.assertRaises(ValueError):
                    self.store.search(query, **filters)


if __name__ == "__main__":
    unittest.main()
