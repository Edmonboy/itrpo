from datetime import date
from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import or_
from app import db
from app.models import Comment, Project, Task, User

main_bp = Blueprint("main", __name__)
STATUSES = {"new": "Новая", "in_progress": "В работе", "done": "Готова", "archived": "Архив"}
PRIORITIES = {"low": "Низкий", "medium": "Средний", "high": "Высокий"}


def project_visible(project):
    return current_user.is_admin or project.owner_id == current_user.id or current_user in project.members


def task_visible(task):
    return project_visible(task.project)


@main_bp.route("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))
    return render_template("landing.html")


@main_bp.route("/dashboard")
@login_required
def dashboard():
    query = request.args.get("q", "").strip()
    status = request.args.get("status", "")
    if current_user.is_admin:
        visible_projects = Project.query.order_by(Project.created_at.desc()).all()
    else:
        visible_projects = Project.query.filter(
            or_(Project.owner_id == current_user.id, Project.members.any(User.id == current_user.id))
        ).order_by(Project.created_at.desc()).all()
    project_ids = [p.id for p in visible_projects]
    tasks_query = Task.query.filter(Task.project_id.in_(project_ids)) if project_ids else Task.query.filter(False)
    if query:
        tasks_query = tasks_query.filter(or_(Task.title.ilike(f"%{query}%"), Task.description.ilike(f"%{query}%")))
    if status in STATUSES:
        tasks_query = tasks_query.filter_by(status=status)
    tasks = tasks_query.order_by(Task.due_date.is_(None), Task.due_date, Task.created_at.desc()).all()
    return render_template("dashboard.html", projects=visible_projects, tasks=tasks, statuses=STATUSES, priorities=PRIORITIES, query=query, status=status)


@main_bp.route("/projects/create", methods=["POST"])
@login_required
def create_project():
    name = request.form.get("name", "").strip()
    description = request.form.get("description", "").strip()
    if len(name) < 2 or len(name) > 150:
        flash("Название проекта должно содержать от 2 до 150 символов.", "error")
        return redirect(url_for("main.dashboard"))
    project = Project(name=name, description=description or None, owner=current_user)
    project.members.append(current_user)
    db.session.add(project)
    db.session.commit()
    flash("Проект создан.", "success")
    return redirect(url_for("main.dashboard"))


@main_bp.route("/projects/<int:project_id>/tasks/create", methods=["POST"])
@login_required
def create_task(project_id):
    project = db.get_or_404(Project, project_id)
    if not project_visible(project):
        return "Недостаточно прав", 403
    title = request.form.get("title", "").strip()
    if not 3 <= len(title) <= 150:
        flash("Название задачи должно содержать от 3 до 150 символов.", "error")
        return redirect(url_for("main.dashboard"))
    due = request.form.get("due_date") or None
    try:
        due_date = date.fromisoformat(due) if due else None
    except ValueError:
        flash("Некорректная дата.", "error")
        return redirect(url_for("main.dashboard"))
    status = request.form.get("status", "new")
    priority = request.form.get("priority", "medium")
    if status not in STATUSES or priority not in PRIORITIES:
        flash("Некорректный статус или приоритет.", "error")
        return redirect(url_for("main.dashboard"))
    task = Task(title=title, description=request.form.get("description", "").strip() or None,
                due_date=due_date, status=status, priority=priority, project=project,
                assignee_id=current_user.id)
    db.session.add(task)
    db.session.commit()
    flash("Задача добавлена.", "success")
    return redirect(url_for("main.dashboard"))


@main_bp.route("/tasks/<int:task_id>/update", methods=["POST"])
@login_required
def update_task(task_id):
    task = db.get_or_404(Task, task_id)
    if not task_visible(task):
        return "Недостаточно прав", 403
    title = request.form.get("title", "").strip()
    if not 3 <= len(title) <= 150:
        flash("Название задачи должно содержать от 3 до 150 символов.", "error")
        return redirect(url_for("main.dashboard"))
    task.title = title
    task.description = request.form.get("description", "").strip() or None
    status = request.form.get("status", task.status)
    priority = request.form.get("priority", task.priority)
    if status not in STATUSES or priority not in PRIORITIES:
        flash("Некорректный статус или приоритет.", "error")
        return redirect(url_for("main.dashboard"))
    due = request.form.get("due_date") or None
    try:
        task.due_date = date.fromisoformat(due) if due else None
    except ValueError:
        flash("Некорректная дата.", "error")
        return redirect(url_for("main.dashboard"))
    task.status = status
    task.priority = priority
    db.session.commit()
    flash("Задача обновлена.", "success")
    return redirect(url_for("main.dashboard"))


@main_bp.route("/projects/<int:project_id>/members", methods=["POST"])
@login_required
def add_member(project_id):
    project = db.get_or_404(Project, project_id)
    if project.owner_id != current_user.id and not current_user.is_admin:
        return "Недостаточно прав", 403
    username = request.form.get("username", "").strip()
    user = User.query.filter_by(username=username).first()
    if not user:
        flash("Пользователь не найден.", "error")
    elif user not in project.members:
        project.members.append(user)
        db.session.commit()
        flash("Участник добавлен.", "success")
    return redirect(url_for("main.dashboard"))


@main_bp.route("/tasks/<int:task_id>/delete", methods=["POST"])
@login_required
def delete_task(task_id):
    task = db.get_or_404(Task, task_id)
    if not task_visible(task):
        return "Недостаточно прав", 403
    db.session.delete(task)
    db.session.commit()
    flash("Задача удалена.", "success")
    return redirect(url_for("main.dashboard"))


@main_bp.route("/tasks/<int:task_id>/comments", methods=["POST"])
@login_required
def add_comment(task_id):
    task = db.get_or_404(Task, task_id)
    if not task_visible(task):
        return "Недостаточно прав", 403
    body = request.form.get("body", "").strip()
    if body:
        db.session.add(Comment(body=body, task=task, author=current_user))
        db.session.commit()
    return redirect(url_for("main.dashboard"))
