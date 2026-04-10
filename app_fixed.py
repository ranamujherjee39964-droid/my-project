from flask import Flask, render_template, url_for, flash, redirect, request
from flask_bcrypt import Bcrypt
from flask_login import (
    LoginManager,
    login_user,
    current_user,
    logout_user,
    login_required,
)
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import or_, and_
from models import db, User, Grievance
from forms import (
    RegistrationForm,
    LoginForm,
    GrievanceForm,
    AdminResolveForm,
    AdminForwardForm,
)
from config import Config
from datetime import datetime


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    db.init_app(app)
    bcrypt = Bcrypt(app)
    login_manager = LoginManager(app)
    login_manager.login_view = "login"
    login_manager.login_message_category = "info"

    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))

    with app.app_context():
        db.create_all()

    @app.route("/")
    @app.route("/home")
    def home():
        if current_user.is_authenticated:
            role_redirects = {
                "admin": "admin_dashboard",
                "hod": "hod_dashboard",
                "head_warden": "head_warden_dashboard",
                "transport_manager": "transport_manager_dashboard",
                "infrastructure_manager": "infrastructure_manager_dashboard",
                "librarian": "librarian_dashboard",
                "student": "student_dashboard",
            }
            return redirect(url_for(role_redirects.get(current_user.role, "home")))
        return render_template("home.html")

    @app.route("/guest_grievances")
    def guest_grievances():
        public_grievances = (
            Grievance.query.with_entities(
                Grievance.id,
                Grievance.title,
                Grievance.category,
                Grievance.department,
                Grievance.status,
                Grievance.created_at,
                Grievance.description,
            )
            .order_by(Grievance.created_at.desc())
            .limit(50)
            .all()
        )

        grievances_list = []
        for g in public_grievances:
            grievances_list.append(
                {
                    "id": g.id,
                    "title": g.title,
                    "category": g.category,
                    "department": g.department,
                    "status": g.status,
                    "created_at": g.created_at.isoformat() if g.created_at else None,
                    "description": g.description,
                }
            )

        return render_template(
            "guest_grievances.html", public_grievances=grievances_list
        )

    @app.route("/guest_view")
    def guest_view():
        total_grievances = Grievance.query.count()
        pending_count = Grievance.query.filter_by(status="Pending").count()
        resolved_count = Grievance.query.filter_by(status="Resolved").count()
        recent_grievances = (
            Grievance.query.filter(Grievance.status != "Pending")
            .order_by(Grievance.created_at.desc())
            .limit(5)
            .all()
        )
        return render_template(
            "guest_view.html",
            total_grievances=total_grievances,
            pending_count=pending_count,
            resolved_count=resolved_count,
            recent_grievances=recent_grievances,
        )

    @app.route("/register", methods=["GET", "POST"])
    def register():
        if current_user.is_authenticated:
            return redirect(url_for("home"))
        form = RegistrationForm()
        if form.validate_on_submit():
            hashed_password = bcrypt.generate_password_hash(form.password.data).decode(
                "utf-8"
            )
            user = User(
                name=form.name.data,
                username=form.username.data,
                email=form.email.data,
                password=hashed_password,
                role=form.role.data,
                department=form.department.data if form.department.data != "" else None,
            )
            db.session.add(user)
            db.session.commit()
            flash(f"Account created for {form.username.data}!", "success")
            return redirect(url_for("login"))
        return render_template("register.html", title="Register", form=form)

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if current_user.is_authenticated:
            return redirect(url_for("home"))
        form = LoginForm()
        if form.validate_on_submit():
            user = User.query.filter_by(username=form.username.data).first()
            if user and bcrypt.check_password_hash(user.password, form.password.data):
                login_user(user)
                flash("Login successful!", "success")
                return redirect(url_for("home"))
            else:
                flash("Login Unsuccessful.", "danger")
        return render_template("login.html", title="Login", form=form)

    @app.route("/logout")
    @login_required
    def logout():
        logout_user()
        flash("Logged out.", "info")
        return redirect(url_for("home"))

    @app.route("/student_dashboard")
    @login_required
    def student_dashboard():
        grievances = (
            Grievance.query.filter_by(user_id=current_user.id)
            .order_by(Grievance.created_at.desc())
            .all()
        )
        return render_template(
            "student_dashboard.html", title="Student Dashboard", grievances=grievances
        )

    @app.route("/submit_grievance", methods=["GET", "POST"])
    @login_required
    def submit_grievance():
        if current_user.role != "student":
            flash("Only students can submit grievances.", "danger")
            return redirect(url_for("home"))

        form = GrievanceForm()

        if form.validate_on_submit():

            category = form.category.data.lower()

            category_to_forward = {
                "academic": "HOD",
                "faculty class": "HOD",
                "hostel facilities": "Head Warden",
                "hostel mess": "Head Warden",
                "transport": "Transport Manager",
                "infrastructure": "Infrastructure Manager",
                "library": "Librarian",
                "administrative": "HOD",
            }

            forwarded_to = category_to_forward.get(category, "HOD")

            grievance = Grievance(
                title=form.title.data,
                description=form.description.data,
                category=form.category.data,
                department=form.department.data,
                user_id=current_user.id,
                forwarded_to=forwarded_to,
                status="Forwarded",
            )

            db.session.add(grievance)
            db.session.commit()

            flash(f"Grievance submitted to {forwarded_to}!", "success")
            return redirect(url_for("student_dashboard"))

        return render_template(
            "submit_grievance.html", title="Submit Grievance", form=form
        )

    @app.route("/admin_dashboard")
    @login_required
    def admin_dashboard():
        if current_user.role != "admin":
            flash("Admin access required.", "danger")
            return redirect(url_for("home"))

        grievances = Grievance.query.order_by(Grievance.created_at.desc()).all()
        total = Grievance.query.count()
        pending = Grievance.query.filter_by(status="Pending").count()
        resolved = Grievance.query.filter_by(status="Resolved").count()
        forwarded = Grievance.query.filter_by(status="Forwarded").count()

        return render_template(
            "admin_dashboard.html",
            title="Admin",
            grievances=grievances,
            total=total,
            pending=pending,
            resolved=resolved,
            forwarded=forwarded,
        )

    @app.route("/view_grievance/<int:grievance_id>", methods=["GET", "POST"])
    @login_required
    def view_grievance(grievance_id):
        if current_user.role != "admin":
            flash("Admin access required.", "danger")
            return redirect(url_for("home"))
        grievance = Grievance.query.get_or_404(grievance_id)
        form = AdminResolveForm()
        forward_form = AdminForwardForm()

        category_to_forward = {
            "academic": "HOD",
            "faculty class": "HOD",
            "hostel facilities": "Head Warden",
            "hostel mess": "Head Warden",
            "transport": "Transport Manager",
            "infrastructure": "Infrastructure Manager",
            "library": "Librarian",
            "administrative": "HOD",
        }
        recommended = category_to_forward.get(grievance.category.lower(), "HOD")
        forward_form.forward_to.default = recommended
        forward_form.process()

        if form.validate_on_submit():
            grievance.status = "Resolved"
            grievance.resolved_at = datetime.utcnow()
            grievance.admin_comment = form.admin_comment.data
            db.session.commit()
            flash("Resolved!", "success")
            return redirect(url_for("admin_dashboard"))

        if "forward_submit" in request.form and forward_form.validate():
            forwarded = forward_form.forward_to.data or recommended
            grievance.status = "Forwarded"
            grievance.forwarded_to = forwarded
            grievance.admin_comment = f"Forwarded to {forwarded}"
            db.session.commit()
            flash(f"Forwarded to {forwarded}!", "info")
            return redirect(url_for("admin_dashboard"))

        return render_template(
            "view_grievance.html",
            title="View Grievance",
            grievance=grievance,
            resolve_form=form,
            forward_form=forward_form,
            recommended=recommended,
        )

    @app.route("/hod_dashboard")
    @login_required
    def hod_dashboard():
        if current_user.role not in ["hod", "admin"]:
            flash("HOD access required.", "danger")
            return redirect(url_for("home"))

        if not current_user.department:
            flash("HOD must have department assigned.", "danger")
            return redirect(url_for("home"))

        grievances = (
            Grievance.query.filter(
                or_(
                    and_(
                        Grievance.department == current_user.department,
                        Grievance.category.in_(
                            ["academic", "faculty class", "administrative"]
                        ),
                    ),
                    Grievance.forwarded_to == "HOD",
                )
            )
            .order_by(Grievance.created_at.desc())
            .all()
        )

        total = len(grievances)
        pending = len([g for g in grievances if g.status == "Pending"])
        resolved = len([g for g in grievances if g.status == "Resolved"])

        return render_template(
            "hod_dashboard.html",
            title="HOD Dashboard",
            grievances=grievances,
            department=current_user.department,
            total_count=total,
            pending_count=pending,
            resolved_count=resolved,
        )

    @app.route("/librarian_dashboard")
    @login_required
    def librarian_dashboard():
        if current_user.role not in ["librarian", "admin"]:
            flash("Access denied.", "danger")
            return redirect(url_for("home"))
        grievances = (
            Grievance.query.filter_by(forwarded_to="Librarian")
            .order_by(Grievance.created_at.desc())
            .all()
        )
        total = len(grievances)
        pending = len([g for g in grievances if g.status == "Pending"])
        resolved = len([g for g in grievances if g.status == "Resolved"])
        return render_template(
            "librarian_dashboard.html",
            title="Librarian Dashboard",
            grievances=grievances,
            total=total,
            pending=pending,
            resolved=resolved,
        )

    @app.route("/head_warden_dashboard")
    @login_required
    def head_warden_dashboard():
        if current_user.role not in ["head_warden", "admin"]:
            flash("Access denied.", "danger")
            return redirect(url_for("home"))
        grievances = (
            Grievance.query.filter_by(forwarded_to="Head Warden")
            .order_by(Grievance.created_at.desc())
            .all()
        )
        total = len(grievances)
        pending = len([g for g in grievances if g.status == "Pending"])
        resolved = len([g for g in grievances if g.status == "Resolved"])
        return render_template(
            "head_warden_dashboard.html",
            grievances=grievances,
            total=total,
            pending=pending,
            resolved=resolved,
        )

    @app.route("/transport_manager_dashboard")
    @login_required
    def transport_manager_dashboard():
        if current_user.role not in ["transport_manager", "admin"]:
            flash("Access denied.", "danger")
            return redirect(url_for("home"))
        grievances = (
            Grievance.query.filter_by(forwarded_to="Transport Manager")
            .order_by(Grievance.created_at.desc())
            .all()
        )
        total = len(grievances)
        pending = len([g for g in grievances if g.status == "Pending"])
        resolved = len([g for g in grievances if g.status == "Resolved"])
        return render_template(
            "transport_manager_dashboard.html",
            grievances=grievances,
            total=total,
            pending=pending,
            resolved=resolved,
        )

    @app.route("/infrastructure_manager_dashboard")
    @login_required
    def infrastructure_manager_dashboard():
        if current_user.role not in ["infrastructure_manager", "admin"]:
            flash("Access denied.", "danger")
            return redirect(url_for("home"))
        grievances = (
            Grievance.query.filter_by(forwarded_to="Infrastructure Manager")
            .order_by(Grievance.created_at.desc())
            .all()
        )
        total = len(grievances)
        pending = len([g for g in grievances if g.status == "Pending"])
        resolved = len([g for g in grievances if g.status == "Resolved"])
        return render_template(
            "infrastructure_manager_dashboard.html",
            grievances=grievances,
            total=total,
            pending=pending,
            resolved=resolved,
        )

    return app


if __name__ == "__main__":
    app = create_app()
    app.run(debug=True)
print(app.url_map)
