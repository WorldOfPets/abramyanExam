from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def test_health(tmp_path) -> None:
    settings = Settings(data_dir=tmp_path, teacher_token="test-token")
    response = TestClient(create_app(settings)).get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
