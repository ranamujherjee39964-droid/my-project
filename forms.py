from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SelectField, TextAreaField, SubmitField
from wtforms.validators import DataRequired, Email, EqualTo, ValidationError
from models import User

class RegistrationForm(FlaskForm):
    name = StringField('Full Name', validators=[DataRequired()])
    username = StringField('Username', validators=[DataRequired()])
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Password', validators=[DataRequired()])
    confirm_password = PasswordField('Confirm Password', validators=[DataRequired(), EqualTo('password')])
    role = SelectField('Registering As', choices=[
        ('student', 'Student'), 
        ('hod', 'HOD'), 
        ('admin', 'Admin'),
        ('head_warden', 'Head Warden'),
        ('transport_manager', 'Transport Manager'),
        ('infrastructure_manager', 'Infrastructure Specialist'),
        ('librarian', 'Librarian')
    ], validators=[DataRequired()])
    department = SelectField('Department (if applicable)', choices=[
        ('', 'N/A (for Admin / if not student/HOD)'),
        ('CSA', 'CSA'),
        ('Management', 'Management'),
        ('B.tech', 'B.tech'),
        ('Agriculture', 'Agriculture'),
        ('Nursing', 'Nursing')
    ])
    submit = SubmitField('Register')

    def validate_department(self, department):
        if self.role.data != 'admin' and not department.data:
            raise ValidationError('Department required for students and HOD.')


    def validate_username(self, username):
        user = User.query.filter_by(username=username.data).first()
        if user:
            raise ValidationError('That username is taken. Please choose a different one.')

    def validate_email(self, email):
        user = User.query.filter_by(email=email.data).first()
        if user:
            raise ValidationError('That email is taken. Please choose a different one.')

class LoginForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired()])
    password = PasswordField('Password', validators=[DataRequired()])
    submit = SubmitField('Login')

class GrievanceForm(FlaskForm):
    title = StringField('Grievance Title', validators=[DataRequired()])
    description = TextAreaField('Detailed Description', validators=[DataRequired()])
    category = SelectField('Category', choices=[
        ('academic', 'Academic'),
        ('faculty class', 'Faculty Class'),
        ('hostel facilities', 'Hostel Facilities'),
        ('hostel mess', 'Hostel Mess'),
        ('infrastructure', 'Infrastructure'),
        ('transport', 'Transport'),
        ('administrative', 'Administrative'),
        ('library', 'Library')
    ], validators=[DataRequired()])
    department = SelectField('Department', choices=[
        ('CSA', 'CSA'),
        ('Management', 'Management'),
        ('B.tech', 'B.tech'),
        ('Agriculture', 'Agriculture'),
        ('Nursing', 'Nursing')
    ], validators=[DataRequired()])
    submit = SubmitField('Submit Grievance')

class AdminResolveForm(FlaskForm):
    admin_comment = TextAreaField('Admin Comment')
    mark_resolved = SubmitField('Mark as Resolved')

class AdminForwardForm(FlaskForm):
    forward_to = SelectField('Forward To', choices=[
        ('', 'Auto (Recommended)'),
        ('HOD', 'HOD'),
        ('Head Warden', 'Head Warden'),
        ('Librarian', 'Librarian'),
        ('Infrastructure Specialist', 'Infrastructure Specialist'),
        ('Transport Manager', 'Transport Manager')
    ])  # Optional, auto-filled
    forward_comment = TextAreaField('Forwarding Note (Optional)')
    submit = SubmitField('Forward Grievance')
