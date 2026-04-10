from flask import Flask, render_template, url_for, flash, redirect, request
from flask_bcrypt import Bcrypt
from flask_login import LoginManager, login_user, current_user, logout_user, login_required
from models import db, User, Grievance
from forms import RegistrationForm, LoginForm, GrievanceForm, AdminResolveForm, AdminForwardForm
from config import Config
from datetime import datetime

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    
    # Initialize extensions
    db.init_app(app)
    bcrypt = Bcrypt(app)
    login_manager = LoginManager(app)
    login_manager.login_view = 'login'
    login_manager.login_message_category = 'info'

    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))

    with app.app_context():
        db.create_all()

    # --- Routes ---

    @app.route("/")
    @app.route("/home")
    def home():
        if current_user.is_authenticated:
            if current_user.role == 'admin':
                return redirect(url_for('admin_dashboard'))
            elif current_user.role == 'hod':
                return redirect(url_for('hod_dashboard'))
            elif current_user.role == 'head_warden':
                return redirect(url_for('head_warden_dashboard'))
            elif current_user.role == 'transport_manager':
                return redirect(url_for('transport_manager_dashboard'))
            elif current_user.role == 'infrastructure_manager':
                return redirect(url_for('infrastructure_manager_dashboard'))
            elif current_user.role == 'librarian':
                return redirect(url_for('librarian_dashboard'))
            else: # student
                return redirect(url_for('student_dashboard'))
        return render_template('home.html')

    @app.route("/guest_grievances")
    def guest_grievances():
        # Show only non-sensitive grievances (no student names, limited description)
        public_grievances = db.session.query(
            Grievance.id,
            Grievance.title,
            Grievance.category, 
            Grievance.department,
            Grievance.status,
            Grievance.created_at,
            Grievance.description
        ).order_by(
            Grievance.created_at.desc()
        ).all()
        
        # Convert to dicts for JSON
        grievances_list = []
        for g in public_grievances:
            grievances_list.append({
                'id': g.id,
                'title': g.title,
                'category': g.category,
                'department': g.department,
                'status': g.status,
                'created_at': g.created_at.isoformat(),
                'description': g.description
            })
        
        return render_template('guest_grievances.html', public_grievances=grievances_list)

    @app.route("/register", methods=['GET', 'POST'])
    def register():
        if current_user.is_authenticated:
            return redirect(url_for('home'))
        form = RegistrationForm()
        if form.validate_on_submit():
            hashed_password = bcrypt.generate_password_hash(form.password.data).decode('utf-8')
            user = User(
                name=form.name.data,
                username=form.username.data,
                email=form.email.data,
                password=hashed_password,
                role=form.role.data,
                department=form.department.data if form.department.data != '' else None
            )
            db.session.add(user)
            db.session.commit()
            flash(f'Account created for {form.username.data}! You can now log in.', 'success')
            return redirect(url_for('login'))
        return render_template('register.html', title='Register', form=form)

    @app.route("/login", methods=['GET', 'POST'])
    def login():
        if current_user.is_authenticated:
            return redirect(url_for('home'))
        form = LoginForm()
        if form.validate_on_submit():
            user = User.query.filter_by(username=form.username.data).first()
            if user and bcrypt.check_password_hash(user.password, form.password.data):
                login_user(user)
                next_page = request.args.get('next')
                flash('Login successful!', 'success')
                if user.role == 'admin':
                    return redirect(url_for('admin_dashboard'))
                elif user.role == 'hod':
                    return redirect(url_for('hod_dashboard'))
                else:
                    return redirect(next_page) if next_page else redirect(url_for('student_dashboard'))
            else:
                flash('Login Unsuccessful. Please check username and password', 'danger')
        return render_template('login.html', title='Login', form=form)

    @app.route("/logout")
    @login_required
    def logout():
        logout_user()
        flash('You have been logged out.', 'info')
        return redirect(url_for('home'))

    @app.route("/student_dashboard")
    @login_required
    def student_dashboard():
        if current_user.role != 'student':
            flash('You do not have access to this page.', 'danger')
            return redirect(url_for('home'))
        
        grievances = Grievance.query.filter_by(user_id=current_user.id).order_by(Grievance.created_at.desc()).all()
        return render_template('student_dashboard.html', title='Student Dashboard', grievances=grievances)

    @app.route("/submit_grievance", methods=['GET', 'POST'])
    @login_required
    def submit_grievance():
        if current_user.role != 'student':
            flash('Only students can submit grievances.', 'danger')
            return redirect(url_for('home'))
        
        form = GrievanceForm()
        if form.validate_on_submit():
            grievance = Grievance(
                title=form.title.data,
                description=form.description.data,
                category=form.category.data,
                department=form.department.data,
                user_id=current_user.id
            )
            db.session.add(grievance)
            db.session.commit()
            flash('Your grievance has been submitted!', 'success')
            return redirect(url_for('student_dashboard'))
        return render_template('submit_grievance.html', title='Submit Grievance', form=form)

    @app.route("/admin_dashboard")
    @login_required
    def admin_dashboard():
        if current_user.role != 'admin':
            flash('You do not have administrator access.', 'danger')
            return redirect(url_for('home'))
        
        all_grievances = Grievance.query.order_by(Grievance.created_at.desc()).all()
        total_grievances = Grievance.query.count()
        pending_grievances = Grievance.query.filter_by(status='Pending').count()
        resolved_grievances = Grievance.query.filter_by(status='Resolved').count()
        forwarded_count = Grievance.query.filter_by(status='Forwarded').count()

        return render_template('admin_dashboard.html', 
                              title='Admin Dashboard', 
                              grievances=all_grievances,
                              total_grievances=total_grievances,
                              pending_count=pending_grievances,
                              resolved_count=resolved_grievances,
                              forwarded_count=forwarded_count)

    @app.route("/view_grievance/<int:grievance_id>", methods=['GET', 'POST'])
    @login_required
    def view_grievance(grievance_id):
        if current_user.role != 'admin':
            flash('You do not have access to view this grievance.', 'danger')
            return redirect(url_for('home'))

        grievance = Grievance.query.get_or_404(grievance_id)
        resolve_form = AdminResolveForm()
        forward_form = AdminForwardForm()

        # Auto-recommend forward_to based on category
        category_to_forward = {
            'academic': 'HOD',
            'faculty class': 'HOD',
            'hostel facilities': 'Head Warden',
            'hostel mess': 'Head Warden',
            'transport': 'Transport Manager',
            'infrastructure': 'Infrastructure Manager',
            'library': 'Librarian',
            'administrative': 'HOD'
        }
        recommended_forward = category_to_forward.get(grievance.category.lower(), 'HOD')
        forward_form.forward_to.default = recommended_forward
        forward_form.process()

        if 'mark_resolved' in request.form and resolve_form.validate():
            grievance.status = 'Resolved'
            grievance.resolved_at = datetime.utcnow()
            grievance.admin_comment = resolve_form.admin_comment.data
            db.session.commit()
            flash('Grievance marked as resolved!', 'success')
            return redirect(url_for('admin_dashboard'))
        
        if 'forward_submit' in request.form and forward_form.validate():
            forwarded = forward_form.forward_to.data
            if not forwarded:
                forwarded = recommended_forward
                flash(f'Auto-forwarded to recommended authority: {forwarded}', 'info')
            else:
                flash(f'Grievance forwarded to {forwarded}!', 'info')
            grievance.status = 'Forwarded'
            grievance.forwarded_to = forwarded
            grievance.admin_comment = (grievance.admin_comment or "") + \
                                      f"\nForwarded to {forwarded}{' with note: ' + forward_form.forward_comment.data if forward_form.forward_comment.data else ''}"
            db.session.commit()
            return redirect(url_for('admin_dashboard'))

        return render_template('view_grievance.html', 
                               title='Grievance Details', 
                               grievance=grievance, 
                               resolve_form=resolve_form,
                               forward_form=forward_form,
                               recommended_forward=recommended_forward)

    @app.route("/hod_dashboard")
    @login_required
    def hod_dashboard():
        if current_user.role != 'hod' and current_user.role != 'admin':
            flash('You do not have access to this page.', 'danger')
            return redirect(url_for('home'))
        
        if current_user.role == 'hod' and not current_user.department:
            flash('HOD must have a department assigned.', 'danger')
            return redirect(url_for('home'))
        
        # HOD sees only academic grievances for their department + forwarded to HOD
        hod_grievances = Grievance.query.filter(
            Grievance.category.in_(['academic', 'faculty class', 'administrative']),
            ((Grievance.department == current_user.department) | 
             (Grievance.forwarded_to == 'HOD'))
        ).order_by(Grievance.created_at.desc()).all()
        
        total_count = len(hod_grievances)
        pending_count = len([g for g in hod_grievances if g.status == 'Pending'])
        resolved_count = len([g for g in hod_grievances if g.status == 'Resolved'])
        
        return render_template('hod_dashboard.html', 
                              title='HOD Dashboard',
                              grievances=hod_grievances,
                              department=current_user.department,
                              total_count=total_count,
                              pending_count=pending_count,
                              resolved_count=resolved_count)

    @app.route("/hod_view_grievance/<int:grievance_id>", methods=['GET', 'POST'])
    @login_required
    def hod_view_grievance(grievance_id):
        if current_user.role not in ['hod', 'admin']:
            flash('Access denied.', 'danger')
            return redirect(url_for('home'))

        grievance = Grievance.query.get_or_404(grievance_id)
        # Check if HOD owns this grievance
        if grievance.department != current_user.department and grievance.forwarded_to != 'HOD':
            flash('You do not have access to this grievance.', 'danger')
            return redirect(url_for('hod_dashboard'))

        resolve_form = AdminResolveForm()
        resolve_form.csrf_enabled = False

        if resolve_form.validate_on_submit():
            grievance.status = 'Resolved'
            grievance.resolved_at = datetime.utcnow()
            grievance.admin_comment = (grievance.admin_comment or "") + f"\nResolved by HOD {current_user.name}: {resolve_form.admin_comment.data or 'No comment'}"
            db.session.commit()
            flash('Grievance resolved!', 'success')
            return redirect(url_for('hod_dashboard'))

        return render_template('hod_view_grievance.html', 
                               title='Grievance Details', 
                               grievance=grievance, 
                               resolve_form=resolve_form)

    @app.route("/head_warden_dashboard")
    @login_required
    def head_warden_dashboard():
        if current_user.role not in ['head_warden', 'admin']:
            flash('Access denied.', 'danger')
            return redirect(url_for('home'))
        
        grievances = Grievance.query.filter_by(forwarded_to='Head Warden').order_by(Grievance.created_at.desc()).all()
        total_count = len(grievances)
        pending_count = len([g for g in grievances if g.status == 'Pending'])
        resolved_count = len([g for g in grievances if g.status == 'Resolved'])
        
        return render_template('head_warden_dashboard.html', grievances=grievances, total_count=total_count, pending_count=pending_count, resolved_count=resolved_count)

    @app.route("/transport_manager_dashboard")
    @login_required
    def transport_manager_dashboard():
        if current_user.role not in ['transport_manager', 'admin']:
            flash('Access denied.', 'danger')
            return redirect(url_for('home'))
        
        grievances = Grievance.query.filter_by(forwarded_to='Transport Manager').order_by(Grievance.created_at.desc()).all()
        total_count = len(grievances)
        pending_count = len([g for g in grievances if g.status == 'Pending'])
        resolved_count = len([g for g in grievances if g.status == 'Resolved'])
        
        return render_template('transport_manager_dashboard.html', grievances=grievances, total_count=total_count, pending_count=pending_count, resolved_count=resolved_count)

    @app.route("/infrastructure_manager_dashboard")
    @login_required
    def infrastructure_manager_dashboard():
        if current_user.role not in ['infrastructure_manager', 'admin']:
            flash('Access denied.', 'danger')
            return redirect(url_for('home'))
        
        grievances = Grievance.query.filter_by(forwarded_to='Infrastructure Manager').order_by(Grievance.created_at.desc()).all()
        total_count = len(grievances)
        pending_count = len([g for g in grievances if g.status == 'Pending'])
        resolved_count = len([g for g in grievances if g.status == 'Resolved'])
        
        return render_template('infrastructure_manager_dashboard.html', grievances=grievances, total_count=total_count, pending_count=pending_count, resolved_count=resolved_count)

@app.route("/librarian_dashboard")
@login_required
def librarian_dashboard():
    grievances = Grievance.query.filter_by(forwarded_to='Librarian').order_by(Grievance.created_at.desc()).all()
    total_count = len(grievances)
    pending_count = len([g for g in grievances if g.status == 'Pending'])
    resolved_count = len([g for g in grievances if g.status == 'Resolved'])
    
    return render_template('librarian_dashboard.html', grievances=grievances, title='Librarian Dashboard', total_count=total_count, pending_count=pending_count, resolved_count=resolved_count)

@app.route("/guest_view")
def guest_view():
    total_grievances = Grievance.query.count()
    pending_count = Grievance.query.filter_by(status='Pending').count()
    resolved_count = Grievance.query.filter_by(status='Resolved').count()
    recent_grievances = Grievance.query.filter(Grievance.status != 'Pending').order_by(Grievance.created_at.desc()).limit(5).all()
    return render_template('guest_view.html', total_grievances=total_grievances, pending_count=pending_count, resolved_count=resolved_count, recent_grievances=recent_grievances)

    return app

