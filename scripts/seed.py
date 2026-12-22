"""Idempotent demo data loader. Passwords are supplied through environment variables."""
import os
from app import create_app, db
from app.models import User, Project, Task

app = create_app()

with app.app_context():
    admin_password = os.getenv("SEED_ADMIN_PASSWORD")
    demo_password = os.getenv("SEED_DEMO_PASSWORD")
    if not admin_password or not demo_password:
        raise SystemExit("Set SEED_ADMIN_PASSWORD and SEED_DEMO_PASSWORD before running the seed script.")
    admin = User.query.filter_by(username="admin").first()
    if not admin:
        admin = User(username="admin", email="admin@example.local", role="admin")
        admin.set_password(admin_password)
        db.session.add(admin)
    demo = User.query.filter_by(username="demo").first()
    if not demo:
        demo = User(username="demo", email="demo@example.local")
        demo.set_password(demo_password)
        db.session.add(demo)
    db.session.flush()
    project = Project.query.filter_by(name="Демонстрационный проект", owner_id=admin.id).first()
    if not project:
        project = Project(name="Демонстрационный проект", description="Пример проекта TaskFlow", owner=admin)
        project.members.append(demo)
        db.session.add(project)
        db.session.flush()
        db.session.add(Task(title="Познакомиться с TaskFlow", description="Открыть проект и изменить статус задачи", project=project, assignee=demo, priority="medium"))
    db.session.commit()
    print("Demo data is ready: users admin and demo, demonstration project and task.")
