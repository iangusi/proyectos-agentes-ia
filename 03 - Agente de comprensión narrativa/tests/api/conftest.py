import pytest
from fastapi.testclient import TestClient

import storage
from api.main import app
from storage.fake_repo import FakeRepositorio
from storage.fake_vector_repo import FakeVectorRepositorio


@pytest.fixture(autouse=True)
def _inyectar_repos_fake(repo, vector_repo):
    storage.establecer_repositorio(repo)
    storage.establecer_repositorio_vectorial(vector_repo)
    yield
    storage.establecer_repositorio(None)
    storage.establecer_repositorio_vectorial(None)


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)
