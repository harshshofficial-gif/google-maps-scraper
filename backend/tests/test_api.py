import pytest
from unittest.mock import patch, MagicMock

def test_trigger_scrape_success(client):
    with patch("app.api.routes.scrape_company_task.delay") as mock_task:
        mock_task.return_value.id = "test-job-id"
        response = client.post(
            "/api/v1/scrape",
            json={"company": "Test Company", "location_filter": "India Only", "enable_ai_scoring": True}
        )
        assert response.status_code == 200
        data = response.json()
        assert data["job_id"] == "test-job-id"
        assert data["status"] == "PENDING"
        mock_task.assert_called_once_with("Test Company", "India Only", True)

def test_trigger_scrape_validation_error(client):
    response = client.post(
        "/api/v1/scrape",
        json={"company": "   ", "location_filter": "All"}
    )
    assert response.status_code == 400
    assert "cannot be empty" in response.json()["detail"]

def test_get_scrape_status_pending(client):
    with patch("app.api.routes.AsyncResult") as mock_async_result:
        mock_instance = MagicMock()
        mock_instance.status = "PENDING"
        mock_async_result.return_value = mock_instance
        
        response = client.get("/api/v1/status/test-job-id")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "PENDING"
        assert "pending in queue" in data["message"]

def test_get_scrape_status_progress(client):
    with patch("app.api.routes.AsyncResult") as mock_async_result:
        mock_instance = MagicMock()
        mock_instance.status = "PROGRESS"
        mock_instance.info = {"percent": 45, "status": "Enriching leads..."}
        mock_async_result.return_value = mock_instance
        
        response = client.get("/api/v1/status/test-job-id")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "PROGRESS"
        assert data["progress"] == 45
        assert data["message"] == "Enriching leads..."

def test_get_scrape_status_success(client):
    with patch("app.api.routes.AsyncResult") as mock_async_result:
        mock_instance = MagicMock()
        mock_instance.status = "SUCCESS"
        mock_instance.result = {"download_url": "/api/v1/download/test.xlsx"}
        mock_async_result.return_value = mock_instance
        
        response = client.get("/api/v1/status/test-job-id")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "SUCCESS"
        assert data["progress"] == 100
        assert data["result"]["download_url"] == "/api/v1/download/test.xlsx"

def test_download_local_file_not_found(client):
    response = client.get("/api/v1/download/nonexistent.xlsx")
    assert response.status_code == 404

def test_download_local_file_traversal(client):
    response = client.get("/api/v1/download/../../etc/passwd")
    # Due to os.path.basename, it will strip to 'passwd', which won't exist
    assert response.status_code == 404
