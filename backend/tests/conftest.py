import pytest

from app import create_app
from app.cli import seed_data
from app.config import TestConfig
from app.extensions import db

PWD = "Demo12345"


@pytest.fixture()
def app():
    app = create_app(TestConfig)
    with app.app_context():
        db.create_all()
        seed_data(PWD)
        yield app
        db.session.remove()
        db.drop_all()


class Api:
    def __init__(self, client):
        self.c = client

    def login(self, email):
        r = self.c.post("/api/auth/login", json={"email": email, "password": PWD}, headers={"X-Requested-With": "fetch"})
        assert r.status_code == 200, r.get_json()
        return r.get_json()

    def _h(self):
        return {"X-Requested-With": "fetch"}

    def get(self, url):
        return self.c.get(url)

    def post(self, url, json=None):
        return self.c.post(url, json=json, headers=self._h())

    def put(self, url, json=None):
        return self.c.put(url, json=json, headers=self._h())

    def patch(self, url, json=None):
        return self.c.patch(url, json=json, headers=self._h())

    def delete(self, url):
        return self.c.delete(url, headers=self._h())


@pytest.fixture()
def api_factory(app):
    return lambda: Api(app.test_client())
