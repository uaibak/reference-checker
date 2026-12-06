from fastapi.testclient import TestClient

from app.main import app


def test_import_list_detail_dashboard_and_report():
    with TestClient(app) as client:
        imported = client.post(
            "/api/references",
            json={
                "text": (
                    "1. Smith, J. A. & Lee, B. (2020). Spider diversity in forests. "
                    "Ecology Letters 23(4): 500-512. doi: 10.1111/ele.2020.23.4.500\n"
                    "2. Doe, J. (2021). Molecular phylogenetics of spiders. "
                    "Systematic Biology 70: 12-25."
                )
            },
        )
        assert imported.status_code == 201
        body = imported.json()
        assert body["count"] == 2

        references = client.get("/api/references")
        assert references.status_code == 200
        assert len(references.json()) >= 2

        detail = client.get(f"/api/references/{body['references'][0]['id']}")
        assert detail.status_code == 200
        assert detail.json()["original_citation"].startswith("1. Smith")

        dashboard = client.get("/api/dashboard")
        assert dashboard.status_code == 200
        assert dashboard.json()["total_references"] >= 2

        report = client.get("/api/reports/export?format=csv")
        assert report.status_code == 200
        assert "original_citation" in report.text


def test_scholar_is_reported_as_error_when_not_configured():
    with TestClient(app) as client:
        imported = client.post(
            "/api/references",
            json={"text": "1. Smith, J. (2020). Title. Journal 1: 1-2."},
        ).json()
        run = client.post(
            "/api/verification/runs",
            json={"reference_ids": [imported["references"][0]["id"]], "sources": ["scholar"]},
        )
        assert run.status_code == 202

        run_id = run.json()["id"]
        for _ in range(30):
            status = client.get(f"/api/verification/runs/{run_id}").json()
            if status["status"] != "RUNNING":
                break
        assert status["status"] == "COMPLETED"
        assert status["error_count"] == 1

        detail = client.get(f"/api/references/{imported['references'][0]['id']}").json()
        assert detail["scholar_status"] == "SEARCH ERROR"
        assert detail["combined_status"] == "VERIFICATION INCOMPLETE"
