from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime

db = SQLAlchemy()

class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(20), nullable=False) # student, hod, admin
    department = db.Column(db.String(50)) # CSA, Management, B.tech, Agriculture, Nursing, etc.

    grievances = db.relationship('Grievance', backref='student', lazy=True)

    def __repr__(self):
        return f'<User {self.username}>'

class Grievance(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(50), nullable=False) # academic, faculty class, hostel facilities, etc.
    department = db.Column(db.String(50))  # Added for HOD filtering
    status = db.Column(db.String(20), default='Pending') # Pending, Resolved, Forwarded
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    resolved_at = db.Column(db.DateTime)
    admin_comment = db.Column(db.Text)
    forwarded_to = db.Column(db.String(50)) # HOD, Head Warden, Librarian, etc.

    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)

    def __repr__(self):
        return f'<Grievance {self.title}>'
