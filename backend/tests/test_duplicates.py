from fastapi.testclient import TestClient

from app.main import app
from app.services.duplicate_detector import signatures

REFERENCE = (
    "1. Duplicate-Probe, A. (1999). Unique duplicate detection probe. Test Journal 9: 9-19. "
    "doi: 10.9999/dup-test.1999.9.9.19"
)


def test_signatures_prioritise_doi_and_title_year():
    data = {
        "doi": "https://doi.org/10.1111/ABC",
        "title": "Spider Diversity in Forests",
        "year": "2020",
        "original_citation": "Smith 2020",
    }
    result = signatures(data)
    assert result[0] == ("doi", "doi:10.1111/abc")
    assert result[1][0] == "title_year"


def test_duplicate_preview_and_import_are_skipped():
    with TestClient(app) as client:
        first = client.post("/api/references", json={"text": REFERENCE})
        assert first.status_code == 201
        assert first.json()["count"] == 1

        preview = client.post("/api/references/preview", json={"text": REFERENCE})
        assert preview.status_code == 200
        assert len(preview.json()["duplicates"]) == 1
        assert preview.json()["duplicates"][0]["reason"] == "doi"

        second = client.post("/api/references", json={"text": REFERENCE})
        assert second.status_code == 201
        assert second.json()["count"] == 0
        assert len(second.json()["skipped_duplicates"]) == 1
        assert second.json()["skipped_duplicates"][0]["reason"] == "doi"


def test_duplicates_within_same_batch_are_detected():
    with TestClient(app) as client:
        text = (
            "1. Jones, A. (2021). Spider phylogeny. Evolution 2: 3-4.\n"
            "2. Jones, A. (2021). Spider phylogeny. Evolution 2: 3-4."
        )
        result = client.post("/api/references", json={"text": text})
        assert result.json()["count"] == 1
        assert len(result.json()["skipped_duplicates"]) == 1
        assert result.json()["skipped_duplicates"][0]["reason"] in ("title_year", "citation")
