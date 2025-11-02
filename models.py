from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime

db = SQLAlchemy()

class User(UserMixin, db.Model):
    __tablename__ = "users"  # ✅ double underscore sahi hai (__tablename__)
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(200), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationship
    tasks = db.relationship("Task", back_populates="owner", cascade="all, delete-orphan")

    def __repr__(self):  # ✅ double underscore for repr method
        return f"<User {self.email}>"

class Task(db.Model):
    __tablename__ = "tasks"  # ✅ double underscore sahi kiya gaya
    
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    due_date = db.Column(db.DateTime, nullable=True)
    priority = db.Column(db.String(10), default="Low")  # Low, Medium, High
    category = db.Column(db.String(100), nullable=True)
    is_completed = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, onupdate=datetime.utcnow)

    # Foreign key (✅ points correctly to users.id)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)

    # Relationship
    owner = db.relationship("User", back_populates="tasks")

    def __repr__(self):  # ✅ double underscore
        return f"<Task {self.title}>"
