import os
from datetime import datetime, date
from functools import wraps
from flask import (Flask, render_template, request, redirect, url_for, flash, jsonify, abort)
from flask_sqlalchemy import SQLAlchemy
from flask_login import (LoginManager, UserMixin, login_user, logout_user, login_required, current_user)
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-secret-change-in-prod")
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///exam_portal.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"


def roles_required(*roles):
    def decorator(fn):
        @wraps(fn)
        @login_required
        def wrapper(*args, **kwargs):
            if current_user.role not in roles:
                abort(403)
            return fn(*args, **kwargs)
        return wrapper
    return decorator


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False)  
    department = db.Column(db.String(100), default="General")
    contact = db.Column(db.Integer, default="")
    is_approved = db.Column(db.Boolean, default=True)
    is_active_user = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    @property
    def is_active(self):
        return self.is_active_user


class Course(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(30), unique=True, nullable=False)
    name = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text, default="")
    status = db.Column(db.String(20), default="Active")  


class Examination(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey("course.id"), nullable=False)
    examiner_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    name = db.Column(db.String(150), nullable=False)
    exam_type = db.Column(db.String(50), default="Viva")  
    duration_minutes = db.Column(db.Integer, default=30)
    max_marks = db.Column(db.Float, default=100.0)
    status = db.Column(db.String(30), default="Draft")
    slot_creation_start = db.Column(db.String(20), default="")
    slot_creation_end = db.Column(db.String(20), default="")
    booking_start = db.Column(db.String(20), default="")
    booking_end = db.Column(db.String(20), default="")
    results_published = db.Column(db.Boolean, default=False)

    course = db.relationship("Course", backref="examinations")
    examiner = db.relationship("User", foreign_keys=[examiner_id])
    rubrics = db.relationship("RubricCriterion", backref="examination", cascade="all, delete-orphan")


class RubricCriterion(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    examination_id = db.Column(db.Integer, db.ForeignKey("examination.id"), nullable=False)
    title = db.Column(db.String(120), nullable=False)
    max_score = db.Column(db.Float, nullable=False)


class ExamSlot(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    examination_id = db.Column(db.Integer, db.ForeignKey("examination.id"), nullable=False)
    examiner_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    slot_date = db.Column(db.String(20), nullable=False)
    start_time = db.Column(db.String(10), nullable=False)
    end_time = db.Column(db.String(10), nullable=False)
    capacity = db.Column(db.Integer, default=1)
    status = db.Column(db.String(20), default="Open")  

    examination = db.relationship("Examination", backref="slots")
    examiner = db.relationship("User", foreign_keys=[examiner_id])


class Booking(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    slot_id = db.Column(db.Integer, db.ForeignKey("exam_slot.id"), nullable=False)
    examination_id = db.Column(db.Integer, db.ForeignKey("examination.id"), nullable=False)
    student_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    status = db.Column(db.String(20), default="Booked")  
    booked_at = db.Column(db.DateTime, default=datetime.utcnow)
    marks_obtained = db.Column(db.Float, nullable=True)
    remarks = db.Column(db.Text, default="")
    evaluated_by = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)

    slot = db.relationship("ExamSlot", backref="bookings")
    examination = db.relationship("Examination")
    student = db.relationship("User", foreign_keys=[student_id])


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


@app.route("/")
def index():
    if not current_user.is_authenticated:
        return redirect(url_for("login"))
    if current_user.role == "admin":
        return redirect(url_for("admin_dashboard"))
    if current_user.role == "examiner":
        return redirect(url_for("examiner_dashboard"))
    return redirect(url_for("student_dashboard"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = User.query.filter_by(email=email).first()
        if not user or not user.check_password(password):
            flash("Invalid email or password.", "danger")
            return redirect(url_for("login"))
        if not user.is_active_user:
            flash("Your account has been deactivated by Admin.", "warning")
            return redirect(url_for("login"))
        if user.role == "examiner" and not user.is_approved:
            flash("Examiner account pending Admin approval.", "info")
            return redirect(url_for("login"))
        login_user(user)
        return redirect(url_for("index"))
    return render_template("login.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        role = request.form.get("role", "student")
        if role not in ("student", "examiner"):
            role = "student"
        department = request.form.get("department", "General").strip()
        contact = request.form.get("contact", "").strip()

        if User.query.filter_by(email=email).first():
            flash("Email is already registered.", "warning")
            return redirect(url_for("register"))

        user = User(
            name=name,
            email=email,
            role=role,
            department=department,
            contact=contact,
            is_approved=(role == "student"),
            is_active_user=True,
        )
        user.set_password(password)
        db.session.add(user)
        db.session.commit()

        if role == "examiner":
            flash("Registered as Examiner. Wait for Admin approval before logging in.", "info")
        else:
            flash("Registration successful. Please log in.", "success")
        return redirect(url_for("login"))
    return render_template("register.html")


@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("Logged out.", "info")
    return redirect(url_for("login"))


@app.route("/admin")
@roles_required("admin")
def admin_dashboard():
    q = request.args.get("q", "").strip()
    courses = Course.query.order_by(Course.id.desc()).all()
    exams = Examination.query.order_by(Examination.id.desc()).all()
    examiners = User.query.filter_by(role="examiner").order_by(User.id.desc()).all()
    students = User.query.filter_by(role="student").order_by(User.id.desc()).all()
    slots = ExamSlot.query.order_by(ExamSlot.slot_date, ExamSlot.start_time).all()
    bookings = Booking.query.order_by(Booking.booked_at.desc()).all()

    search_results = {"students": [], "examiners": [], "exams": []}
    if q:
        ql = f"%{q}%"
        search_results["students"] = User.query.filter(
            User.role == "student", (User.name.ilike(ql)) | (User.email.ilike(ql))
        ).all()
        search_results["examiners"] = User.query.filter(
            User.role == "examiner", (User.name.ilike(ql)) | (User.email.ilike(ql))
        ).all()
        search_results["exams"] = Examination.query.filter(Examination.name.ilike(ql)).all()

    stats = {
        "courses": len(courses),
        "exams": len(exams),
        "students": len(students),
        "examiners": len(examiners),
        "slots": len(slots),
        "bookings": sum(1 for b in bookings if b.status != "Cancelled"),
    }
    return render_template(
        "admin_dashboard.html",
        stats=stats,
        courses=courses,
        exams=exams,
        examiners=examiners,
        students=students,
        slots=slots,
        bookings=bookings,
        q=q,
        search_results=search_results,
    )


@app.route("/admin/courses", methods=["POST"])
@roles_required("admin")
def admin_create_course():
    course = Course(
        code=request.form["code"].strip().upper(),
        name=request.form["name"].strip(),
        description=request.form.get("description", "").strip(),
        status=request.form.get("status", "Active"),
    )
    db.session.add(course)
    db.session.commit()
    flash("Course created.", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/courses/<int:course_id>/delete", methods=["POST"])
@roles_required("admin")
def admin_delete_course(course_id):
    course = Course.query.get_or_404(course_id)
    db.session.delete(course)
    db.session.commit()
    flash("Course removed.", "info")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/exams", methods=["POST"])
@roles_required("admin")
def admin_create_exam():
    examiner_id = request.form.get("examiner_id") or None
    exam = Examination(
        course_id=int(request.form["course_id"]),
        examiner_id=int(examiner_id) if examiner_id else None,
        name=request.form["name"].strip(),
        exam_type=request.form.get("exam_type", "Viva"),
        duration_minutes=int(request.form.get("duration_minutes", 30)),
        max_marks=float(request.form.get("max_marks", 100)),
        status=request.form.get("status", "Draft"),
        slot_creation_start=request.form.get("slot_creation_start", ""),
        slot_creation_end=request.form.get("slot_creation_end", ""),
        booking_start=request.form.get("booking_start", ""),
        booking_end=request.form.get("booking_end", ""),
        results_published=bool(request.form.get("results_published")),
    )
    db.session.add(exam)
    db.session.flush()

    titles = request.form.getlist("rubric_title[]")
    scores = request.form.getlist("rubric_max[]")
    for t, s in zip(titles, scores):
        if t.strip() and s:
            db.session.add(RubricCriterion(examination_id=exam.id, title=t.strip(), max_score=float(s)))

    db.session.commit()
    flash("Examination created with rubrics.", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/exams/<int:exam_id>/update", methods=["POST"])
@roles_required("admin")
def admin_update_exam(exam_id):
    exam = Examination.query.get_or_404(exam_id)
    exam.status = request.form.get("status", exam.status)
    exam.booking_end = request.form.get("booking_end", exam.booking_end)
    exam.results_published = bool(request.form.get("results_published"))
    examiner_id = request.form.get("examiner_id")
    if examiner_id:
        exam.examiner_id = int(examiner_id)
        for slot in exam.slots:
            slot.examiner_id = int(examiner_id)
    db.session.commit()
    flash("Examination updated.", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/exams/<int:exam_id>/delete", methods=["POST"])
@roles_required("admin")
def admin_delete_exam(exam_id):
    exam = Examination.query.get_or_404(exam_id)
    db.session.delete(exam)
    db.session.commit()
    flash("Examination removed.", "info")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/users/<int:user_id>/toggle", methods=["POST"])
@roles_required("admin")
def admin_toggle_user(user_id):
    user = User.query.get_or_404(user_id)
    action = request.form.get("action")
    if action == "approve":
        user.is_approved = True
    elif action == "deactivate":
        user.is_active_user = False
    elif action == "activate":
        user.is_active_user = True
    db.session.commit()
    flash("User status updated.", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/bookings/<int:booking_id>/reschedule", methods=["POST"])
@roles_required("admin")
def admin_reschedule_booking(booking_id):
    booking = Booking.query.get_or_404(booking_id)
    new_slot_id = int(request.form["slot_id"])
    new_slot = ExamSlot.query.get_or_404(new_slot_id)
    active_count = sum(1 for b in new_slot.bookings if b.status != "Cancelled")
    if active_count >= new_slot.capacity and booking.slot_id != new_slot.id:
        flash("Target slot is already at full capacity.", "warning")
        return redirect(url_for("admin_dashboard"))
    booking.slot_id = new_slot.id
    booking.examination_id = new_slot.examination_id
    db.session.commit()
    flash("Booking rescheduled.", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/examiner")
@roles_required("examiner")
def examiner_dashboard():
    if not current_user.is_approved:
        abort(403)
    exams = Examination.query.filter_by(examiner_id=current_user.id).all()
    slots = ExamSlot.query.filter_by(examiner_id=current_user.id).order_by(ExamSlot.slot_date).all()
    slot_ids = [s.id for s in slots]
    bookings = Booking.query.filter(Booking.slot_id.in_(slot_ids), Booking.status != "Cancelled").all() if slot_ids else []
    pending_evals = sum(1 for b in bookings if b.status != "Evaluated")
    return render_template(
        "examiner_dashboard.html",
        exams=exams,
        slots=slots,
        bookings=bookings,
        pending_evals=pending_evals,
    )


@app.route("/examiner/slots", methods=["POST"])
@roles_required("examiner")
def examiner_create_slot():
    exam = Examination.query.get_or_404(int(request.form["examination_id"]))
    if exam.examiner_id != current_user.id:
        abort(403)
    if exam.status not in ("Draft", "Slot Creation Open", "Booking Open"):
        flash("Slot creation is closed for this examination.", "warning")
        return redirect(url_for("examiner_dashboard"))

    slot = ExamSlot(
        examination_id=exam.id,
        examiner_id=current_user.id,
        slot_date=request.form["slot_date"],
        start_time=request.form["start_time"],
        end_time=request.form["end_time"],
        capacity=int(request.form.get("capacity", 1)),
        status="Open",
    )
    db.session.add(slot)
    db.session.commit()
    flash("Slot created.", "success")
    return redirect(url_for("examiner_dashboard"))


@app.route("/examiner/slots/<int:slot_id>/delete", methods=["POST"])
@roles_required("examiner")
def examiner_delete_slot(slot_id):
    slot = ExamSlot.query.get_or_404(slot_id)
    if slot.examiner_id != current_user.id:
        abort(403)
    active_bookings = [b for b in slot.bookings if b.status != "Cancelled"]
    if active_bookings:
        flash("Cannot delete a slot that has active student bookings.", "warning")
        return redirect(url_for("examiner_dashboard"))
    db.session.delete(slot)
    db.session.commit()
    flash("Slot removed.", "info")
    return redirect(url_for("examiner_dashboard"))


@app.route("/examiner/bookings/<int:booking_id>/evaluate", methods=["POST"])
@roles_required("examiner")
def examiner_evaluate_booking(booking_id):
    booking = Booking.query.get_or_404(booking_id)
    if booking.slot.examiner_id != current_user.id:
        abort(403)

    scores = [float(x) for x in request.form.getlist("criterion_score[]") if x != ""]
    total = sum(scores) if scores else float(request.form.get("marks_obtained", 0))
    booking.marks_obtained = min(total, booking.examination.max_marks)
    booking.remarks = request.form.get("remarks", "").strip()
    booking.status = "Evaluated"
    booking.evaluated_by = current_user.id
    db.session.commit()
    flash("Evaluation submitted.", "success")
    return redirect(url_for("examiner_dashboard"))


@app.route("/student")
@roles_required("student")
def student_dashboard():
    exams = Examination.query.filter(Examination.status.in_(["Booking Open", "Closed", "Completed"])).all()
    open_slots = ExamSlot.query.join(Examination).filter(
        Examination.status == "Booking Open",
        ExamSlot.status == "Open",
    ).order_by(ExamSlot.slot_date, ExamSlot.start_time).all()

    my_bookings = Booking.query.filter_by(student_id=current_user.id).order_by(Booking.booked_at.desc()).all()
    published_results = [
        b for b in my_bookings if b.status == "Evaluated" and b.examination.results_published
    ]
    return render_template(
        "student_dashboard.html",
        exams=exams,
        open_slots=open_slots,
        my_bookings=my_bookings,
        published_results=published_results,
    )


@app.route("/student/book/<int:slot_id>", methods=["POST"])
@roles_required("student")
def student_book_slot(slot_id):
    slot = ExamSlot.query.get_or_404(slot_id)
    exam = slot.examination

    if exam.status != "Booking Open" or slot.status != "Open":
        flash("Booking is not open for this slot.", "warning")
        return redirect(url_for("student_dashboard"))

    duplicate = Booking.query.filter(
        Booking.student_id == current_user.id,
        Booking.examination_id == exam.id,
        Booking.status != "Cancelled",
    ).first()
    if duplicate:
        flash("You already have an active booking for this examination.", "warning")
        return redirect(url_for("student_dashboard"))

    active_count = sum(1 for b in slot.bookings if b.status != "Cancelled")
    if active_count >= slot.capacity:
        slot.status = "Full"
        db.session.commit()
        flash("Slot just reached capacity.", "warning")
        return redirect(url_for("student_dashboard"))

    booking = Booking(slot_id=slot.id, examination_id=exam.id, student_id=current_user.id, status="Booked")
    db.session.add(booking)
    if active_count + 1 >= slot.capacity:
        slot.status = "Full"
    db.session.commit()
    flash("Examination slot booked.", "success")
    return redirect(url_for("student_dashboard"))


@app.route("/student/bookings/<int:booking_id>/cancel", methods=["POST"])
@roles_required("student")
def student_cancel_booking(booking_id):
    booking = Booking.query.get_or_404(booking_id)
    if booking.student_id != current_user.id:
        abort(403)
    deadline = booking.examination.booking_end
    if deadline and date.today().isoformat() > deadline:
        flash("Cancellation deadline has passed.", "danger")
        return redirect(url_for("student_dashboard"))

    booking.status = "Cancelled"
    if booking.slot.status == "Full":
        booking.slot.status = "Open"
    db.session.commit()
    flash("Booking cancelled.", "info")
    return redirect(url_for("student_dashboard"))


@app.route("/student/scorecard/<int:booking_id>")
@login_required
def view_scorecard(booking_id):
    booking = Booking.query.get_or_404(booking_id)
    if current_user.role == "student" and booking.student_id != current_user.id:
        abort(403)
    if booking.status != "Evaluated" or not booking.examination.results_published:
        flash("Result is not published yet.", "info")
        return redirect(url_for("index"))
    return render_template("scorecard.html", booking=booking)


@app.route("/api/stats")
@login_required
def api_stats():
    exams = Examination.query.all()
    bookings = Booking.query.filter(Booking.status != "Cancelled").all()
    evaluated = sum(1 for b in bookings if b.status == "Evaluated")
    return jsonify({
        "courses": Course.query.count(),
        "examinations": len(exams),
        "bookings": len(bookings),
        "evaluated": evaluated,
        "pending_evaluations": max(0, len(bookings) - evaluated),
    })


@app.route("/api/examinations")
@login_required
def api_examinations():
    exams = Examination.query.all()
    return jsonify([
        {
            "id": e.id,
            "name": e.name,
            "type": e.exam_type,
            "status": e.status,
            "max_marks": e.max_marks,
            "results_published": e.results_published,
        }
        for e in exams
    ])


def seed_database():
    with app.app_context():
        db.create_all()
        if User.query.filter_by(role="admin").first():
            return

        admin = User(
            name="Shivesh Pandey", 
            email="pandeyshivesh42@gmail.com", 
            role="admin" , 
            department="Registery")
        admin.set_password("Shivesh123")
        db.session.add(admin)
        db.session.commit()


if __name__ == "__main__":
    seed_database()
    app.run(debug=True)

        










    












            
        







