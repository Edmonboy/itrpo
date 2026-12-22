from app import create_app, db
from app.models import User, Project, Task
import pytest

@pytest.fixture()
def app():
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:", "SECRET_KEY": "test"})
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()

@pytest.fixture()
def client(app):
    return app.test_client()

def register(client, username="alice", email="alice@example.com", password="secret1"):
    return client.post("/auth/register", data={"username": username, "email": email, "password": password}, follow_redirects=True)

def login(client, identity="alice", password="secret1"):
    return client.post("/auth/login", data={"identity": identity, "password": password}, follow_redirects=True)

def test_register_login_and_protected_route(client):
    response = register(client)
    assert response.status_code == 200
    assert "Планировщик" in response.get_data(as_text=True)
    client.post("/auth/logout")
    response = client.get("/dashboard")
    assert response.status_code == 302
    login(client)
    assert client.get("/dashboard").status_code == 200

def test_duplicate_registration_is_rejected(client):
    register(client)
    client.post("/auth/logout")
    response = register(client)
    assert "уже существует" in response.get_data(as_text=True)

def test_task_crud_and_foreign_access_is_denied(app, client):
    register(client)
    response = client.post("/projects/create", data={"name": "Учёба"}, follow_redirects=True)
    assert "Учёба" in response.get_data(as_text=True)
    with app.app_context():
        project = Project.query.filter_by(name="Учёба").first()
        project_id = project.id
    response = client.post(f"/projects/{project_id}/tasks/create", data={"title": "Сдать проект", "priority": "high"}, follow_redirects=True)
    assert "Сдать проект" in response.get_data(as_text=True)
    with app.app_context():
        task_id = Task.query.first().id
        user = User.query.filter_by(username="alice").first()
        other = User(username="bob", email="bob@example.com")
        other.set_password("secret1")
        db.session.add(other)
        db.session.commit()
    client.post("/auth/logout")
    login(client, "bob")
    assert client.post(f"/tasks/{task_id}/delete").status_code == 403

def test_invalid_task_update_is_rejected(app, client):
    register(client)
    client.post("/projects/create", data={"name": "Учёба"})
    with app.app_context():
        project_id = Project.query.first().id
    client.post(f"/projects/{project_id}/tasks/create", data={"title": "Сдать проект"})
    with app.app_context():
        task_id = Task.query.first().id
    response = client.post(f"/tasks/{task_id}/update", data={"title": "Сдать проект", "status": "broken", "priority": "medium", "due_date": "2025-99-99"}, follow_redirects=True)
    assert "Некорректный статус или приоритет" in response.get_data(as_text=True)
