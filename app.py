from flask import Flask, render_template, redirect, url_for, flash, request, abort
from config import Config
from models import db, User, Task
from forms import RegisterForm, LoginForm, TaskForm
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import LoginManager, login_user, login_required, logout_user, current_user
from datetime import datetime
from sqlalchemy import case
import dateutil.parser 
from sqlalchemy.exc import SQLAlchemyError

app = Flask(__name__)
app.config.from_object(Config)

db.init_app(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"


# -------------------- User Loader --------------------
@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))  # modern SQLAlchemy 2.x way


# -------------------- Login --------------------
@app.route("/", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data.lower()).first()
        if user and check_password_hash(user.password_hash, form.password.data):
            login_user(user)
            flash("Logged in successfully.", "success")
            return redirect(url_for("dashboard"))
        flash("Invalid credentials.", "danger")
    return render_template("login.html", form=form)


# -------------------- Register --------------------
@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    form = RegisterForm()
    if form.validate_on_submit():
        existing = User.query.filter_by(email=form.email.data.lower()).first()
        if existing:
            flash("Email already registered. Try logging in.", "warning")
            return redirect(url_for("login"))
        hashed = generate_password_hash(form.password.data, method="pbkdf2:sha256", salt_length=16)
        user = User(name=form.name.data, email=form.email.data.lower(), password_hash=hashed)
        db.session.add(user)
        try:
            db.session.commit()
            flash("Registration successful. Please log in.", "success")
            return redirect(url_for("login"))
        except SQLAlchemyError:
            db.session.rollback()
            flash("Database error during registration.", "danger")
    return render_template("register.html", form=form)


# -------------------- Logout --------------------
@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("Logged out.", "info")
    return redirect(url_for("login"))


# -------------------- Dashboard --------------------
@app.route("/dashboard")
@login_required
def dashboard():
    status = request.args.get("status")
    sort = request.args.get("sort")

    q = Task.query.filter_by(user_id=current_user.id)

    if status == "completed":
        q = q.filter_by(is_completed=True)
    elif status == "pending":
        q = q.filter_by(is_completed=False)

    if sort == "due":
        q = q.order_by(Task.due_date.asc().nulls_last())
    elif sort == "priority":
        q = q.order_by(
            case(
                (Task.priority == "High", 1),
                (Task.priority == "Medium", 2),
                else_=3
            )
        )
    else:
        q = q.order_by(Task.created_at.desc())

    tasks = q.all()
    return render_template("dashboard.html", tasks=tasks)


# -------------------- Add Task --------------------
@app.route("/tasks/add", methods=["GET", "POST"])
@login_required
def add_task():
    form = TaskForm()
    if form.validate_on_submit():
        due = None
        if form.due_date.data:
            try:
                due = dateutil.parser.parse(form.due_date.data)
            except Exception:
                flash("Invalid due date format. Use YYYY-MM-DD HH:MM.", "warning")
                return render_template("add_edit_task.html", form=form, action="Add")

        t = Task(
            title=form.title.data.strip(),
            description=form.description.data.strip() if form.description.data else None,
            due_date=due,
            priority=form.priority.data,
            category=form.category.data.strip() if form.category.data else None,
            is_completed=form.is_completed.data,
            owner=current_user
        )

        db.session.add(t)
        try:
            db.session.commit()
            flash("Task added successfully.", "success")
            return redirect(url_for("dashboard"))
        except SQLAlchemyError:
            db.session.rollback()
            flash("Database error while adding task.", "danger")

    return render_template("add_edit_task.html", form=form, action="Add")


# -------------------- Edit Task --------------------
@app.route("/tasks/<int:task_id>/edit", methods=["GET", "POST"])
@login_required
def edit_task(task_id):
    task = Task.query.get_or_404(task_id)
    if task.user_id != current_user.id:
        abort(403)

    form = TaskForm(obj=task)
    if request.method == "GET" and task.due_date:
        form.due_date.data = task.due_date.strftime("%Y-%m-%d %H:%M")

    if form.validate_on_submit():
        task.title = form.title.data.strip()
        task.description = form.description.data.strip() if form.description.data else None

        if form.due_date.data:
            try:
                task.due_date = dateutil.parser.parse(form.due_date.data)
            except Exception:
                flash("Invalid due date format.", "warning")
                return render_template("add_edit_task.html", form=form, action="Edit")
        else:
            task.due_date = None

        task.priority = form.priority.data
        task.category = form.category.data.strip() if form.category.data else None
        task.is_completed = form.is_completed.data

        try:
            db.session.commit()
            flash("Task updated successfully.", "success")
            return redirect(url_for("dashboard"))
        except SQLAlchemyError:
            db.session.rollback()
            flash("Database error while updating task.", "danger")

    return render_template("add_edit_task.html", form=form, action="Edit")


# -------------------- Delete Task --------------------
@app.route("/tasks/<int:task_id>/delete", methods=["GET", "POST"])
@login_required
def delete_task(task_id):
    task = Task.query.get_or_404(task_id)
    if task.user_id != current_user.id:
        abort(403)

    if request.method == "POST":
        db.session.delete(task)
        try:
            db.session.commit()
            flash("Task deleted.", "info")
            return redirect(url_for("dashboard"))
        except SQLAlchemyError:
            db.session.rollback()
            flash("Database error while deleting task.", "danger")

    return render_template("confirm_delete.html", task=task)


# -------------------- Toggle Complete --------------------
@app.route("/tasks/<int:task_id>/toggle", methods=["POST"])
@login_required
def toggle_task(task_id):
    task = Task.query.get_or_404(task_id)
    if task.user_id != current_user.id:
        abort(403)
    task.is_completed = not task.is_completed
    try:
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        flash("Error toggling task status.", "danger")
    return redirect(url_for("dashboard"))


# -------------------- CLI: Init DB --------------------
@app.cli.command("init-db")
def init_db():
    with app.app_context():
        db.create_all()
        print("✅ Initialized the database.")


# -------------------- Main --------------------
if __name__ == "__main__":
    with app.app_context():
        db.create_all()
    app.run(debug=True)
