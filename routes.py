import csv
import secrets
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from io import BytesIO, StringIO

from flask import Blueprint, Response, abort, flash, jsonify, redirect, render_template, request, send_file, session, url_for
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload, selectinload

from database import db
from models import DOCUMENT_TYPES, PROJECT_STATUSES, TASK_STATUSES, Deliverable, Expense, Milestone, Project, TeamMember, today


main = Blueprint("main", __name__)


def field(data, name, limit, required=False):
    value = data.get(name)
    if value is not None and not isinstance(value, str):
        raise ValueError(f"ข้อมูล {name} ต้องเป็นข้อความ")
    value = (value or "").strip()
    if required and not value:
        raise ValueError(f"กรุณากรอก {name}")
    if len(value) > limit:
        raise ValueError(f"{name} ต้องมีความยาวไม่เกิน {limit} ตัวอักษร")
    return value


def choice(data, name, options, default=None):
    value = data.get(name, default)
    if not isinstance(value, str) or value not in options:
        raise ValueError(f"กรุณาเลือก {name} จากรายการ")
    return value


def read_date(data, name, required=True):
    value = field(data, name, 10, required)
    if not value:
        return None
    try:
        parsed = date.fromisoformat(value)
        if parsed.isoformat() != value:
            raise ValueError
        return parsed
    except ValueError as error:
        raise ValueError(f"กรุณากรอกวันที่ {name} ในรูปแบบ YYYY-MM-DD") from error


def money(value):
    try:
        amount = Decimal(str(value))
        if not amount.is_finite() or not 0 <= amount <= Decimal("999999999999.99"):
            raise ValueError
        rounded = amount.quantize(Decimal(".01"))
        if rounded != amount:
            raise ValueError
        return rounded
    except (InvalidOperation, ValueError) as error:
        raise ValueError("กรุณากรอกจำนวนเงินตั้งแต่ 0 และใช้ทศนิยมไม่เกิน 2 ตำแหน่ง") from error


def project_form(project=None):
    if request.method == "POST":
        data = request.form
        try:
            values = {
                "title": field(data, "title", 500, True),
                "code": field(data, "code", 100, True),
                "principal_investigator": field(data, "principal_investigator", 200, True),
                "co_investigators": field(data, "co_investigators", 10000),
                "description": field(data, "description", 10000),
                "objectives": field(data, "objectives", 10000),
                "scope": field(data, "scope", 10000),
                "department": field(data, "department", 200),
                "faculty": field(data, "faculty", 200),
                "start_date": read_date(data, "start_date"),
                "end_date": read_date(data, "end_date"),
                "status": choice(data, "status", PROJECT_STATUSES, "planning"),
                "total_budget": money(data.get("total_budget") or "0"),
                "progress": int(data.get("progress") or 0),
            }
            if values["end_date"] < values["start_date"]:
                raise ValueError("วันสิ้นสุดต้องตรงกับหรืออยู่หลังวันเริ่มต้น")
            if not 0 <= values["progress"] <= 100:
                raise ValueError("ความคืบหน้าต้องอยู่ระหว่าง 0 ถึง 100")
            if project is None:
                project = Project(**values)
                db.session.add(project)
            else:
                for key, value in values.items():
                    setattr(project, key, value)
            db.session.commit()
            flash("บันทึกโครงการแล้ว", "success")
            return redirect(url_for("main.view_project", id=project.id), code=303)
        except IntegrityError:
            db.session.rollback()
            flash("รหัสโครงการซ้ำ กรุณาตรวจสอบรหัสอีกครั้ง", "error")
        except ValueError as error:
            flash(str(error), "error")
        return render_template("project_form.html", project=project, values=data), 422
    return render_template("project_form.html", project=project, values={})


@main.get("/")
def index():
    projects = db.session.execute(
        db.select(Project, Project.used_budget.label("spent")).order_by(Project.updated_at.desc(), Project.id.desc())
    ).all()
    current_date = today()
    urgent = db.session.scalars(
        db.select(Milestone).join(Milestone.project).options(joinedload(Milestone.project))
        .where(
            Milestone.status != "completed", Milestone.due_date <= current_date + timedelta(days=30),
            Project.status.in_(("planning", "active")),
        )
        .order_by(Milestone.due_date, Milestone.id).limit(10)
    ).all()
    return render_template(
        "dashboard.html", projects=projects[:5], total_projects=len(projects),
        active_projects=sum(project.status == "active" for project, _ in projects),
        completed_projects=sum(project.status == "completed" for project, _ in projects),
        total_budget=sum(project.total_budget for project, _ in projects),
        used_budget=sum(spent for _, spent in projects), urgent=urgent, today=current_date,
    )


@main.get("/projects")
def projects_list():
    query = (request.args.get("q") or "").strip()[:500]
    status = request.args.get("status", "")
    statement = db.select(Project, Project.used_budget.label("spent")).order_by(
        Project.created_at.desc(), Project.id.desc()
    )
    if query:
        statement = statement.where(db.or_(
            Project.title.contains(query, autoescape=True),
            Project.code.contains(query, autoescape=True),
            Project.principal_investigator.contains(query, autoescape=True),
        ))
    if status in PROJECT_STATUSES:
        statement = statement.where(Project.status == status)
    projects = db.session.execute(statement).all()
    return render_template("projects.html", projects=projects, query=query, status=status)


@main.route("/project/new", methods=["GET", "POST"])
def new_project():
    return project_form()


@main.route("/project/<int:id>/edit", methods=["GET", "POST"])
def edit_project(id):
    return project_form(db.get_or_404(Project, id))


def gantt_rows(project, milestones):
    starts = [project.start_date] + [task.start_date or task.due_date for task in milestones]
    finishes = [project.end_date] + [task.due_date for task in milestones]
    earliest, latest = min(starts), max(finishes)
    span = (latest - earliest).days + 1
    rows = []
    for item, start, finish in zip([project, *milestones], starts, finishes):
        left = (start - earliest).days * 100 / span
        width = ((finish - start).days + 1) * 100 / span
        rows.append((item, start, finish, left, width))
    return rows, earliest, latest


@main.get("/project/<int:id>")
def view_project(id):
    project = db.get_or_404(Project, id)
    milestones = db.session.scalars(
        db.select(Milestone).where(Milestone.project_id == id)
        .options(joinedload(Milestone.assignee)).order_by(Milestone.due_date, Milestone.id)
    ).all()
    expenses = sorted(project.expenses, key=lambda item: (item.expense_date, item.id), reverse=True)
    documents = sorted(project.deliverables, key=lambda item: (item.created_at, item.id), reverse=True)
    active_tab = request.args.get("tab", "timeline")
    if active_tab not in ("timeline", "budget", "team", "documents"):
        active_tab = "timeline"
    return render_template(
        "project_detail.html", project=project, milestones=milestones, expenses=expenses,
        team_members=sorted(project.team_members, key=lambda item: item.id),
        documents=[item for item in documents if item.type != "message"],
        messages=[item for item in documents if item.type == "message"],
        pending_budget=sum(item.amount for item in expenses if not item.approved),
        completed_count=sum(item.status == "completed" for item in milestones),
        overdue_count=sum(item.status != "completed" and item.due_date < today() for item in milestones),
        active_tab=active_tab, gantt=gantt_rows(project, milestones), today=today(),
    )


@main.post("/project/<int:id>/delete")
def delete_project(id):
    db.session.delete(db.get_or_404(Project, id))
    db.session.commit()
    flash("ลบโครงการแล้ว", "success")
    return redirect(url_for("main.projects_list"), code=303)


@main.get("/api/csrf")
def api_csrf():
    response = jsonify(csrf_token=csrf_from_session())
    response.headers["Cache-Control"] = "no-store"
    return response


def csrf_from_session():
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_hex(32)
    return session["_csrf"]


def detail_redirect(project_id, tab):
    return redirect(url_for("main.view_project", id=project_id, tab=tab), code=303)


def persist_entry(project_id, tab, build):
    data = request.get_json(silent=True) if request.is_json else request.form
    try:
        if not hasattr(data, "get"):
            raise ValueError("รูปแบบข้อมูลไม่ถูกต้อง")
        entry = build(data)
        db.session.add(entry)
        db.session.commit()
    except ValueError as error:
        if request.is_json:
            return jsonify(error=str(error)), 422
        flash(str(error), "error")
        return detail_redirect(project_id, tab)
    if request.is_json:
        return jsonify(entry.to_dict()), 201
    flash("บันทึกข้อมูลแล้ว", "success")
    return detail_redirect(project_id, tab)


@main.post("/api/project/<int:project_id>/milestones")
def add_milestone(project_id):
    db.get_or_404(Project, project_id)

    def build(data):
        start = read_date(data, "start_date", False)
        due = read_date(data, "due_date")
        if start and start > due:
            raise ValueError("วันเริ่มงานต้องมาก่อนหรือเท่ากับวันครบกำหนด")
        assignee_id = data.get("assignee_id")
        assignee = None
        if assignee_id:
            if not str(assignee_id).isascii() or not str(assignee_id).isdigit() or len(str(assignee_id)) > 10:
                raise ValueError("กรุณาเลือกสมาชิกจากโครงการนี้")
            assignee = db.session.get(TeamMember, int(assignee_id))
            if assignee is None or assignee.project_id != project_id:
                raise ValueError("กรุณาเลือกสมาชิกจากโครงการนี้")
        status = choice(data, "status", TASK_STATUSES, "pending")
        return Milestone(
            project_id=project_id, assignee=assignee,
            title=field(data, "title", 300, True), description=field(data, "description", 10000),
            kind=choice(data, "kind", ("milestone", "task"), "milestone"),
            start_date=start, due_date=due, status=status,
            completed_date=today() if status == "completed" else None,
        )

    return persist_entry(project_id, "timeline", build)


@main.post("/api/project/<int:project_id>/expenses")
def add_expense(project_id):
    db.get_or_404(Project, project_id)

    def build(data):
        amount = money(data.get("amount"))
        if amount <= 0:
            raise ValueError("รายจ่ายต้องมากกว่า 0 บาท")
        return Expense(
            project_id=project_id, amount=amount, category=field(data, "category", 100, True),
            description=field(data, "description", 500, True),
            expense_date=read_date(data, "expense_date", False) or today(),
            notes=field(data, "notes", 10000),
        )

    return persist_entry(project_id, "budget", build)


@main.post("/project/<int:id>/expense/<int:item_id>/approve")
def approve_expense(id, item_id):
    expense = db.first_or_404(
        db.select(Expense).where(Expense.id == item_id, Expense.project_id == id).with_for_update()
    )
    try:
        if not expense.approved:
            expense.approved_by = field(request.form, "approved_by", 200, True)
            expense.approved = True
            db.session.commit()
            flash("อนุมัติรายจ่ายแล้ว", "success")
    except ValueError as error:
        flash(str(error), "error")
    return detail_redirect(id, "budget")


@main.post("/project/<int:id>/team")
def add_member(id):
    db.get_or_404(Project, id)
    try:
        data = request.form
        member = TeamMember(
            project_id=id, name=field(data, "name", 200, True), role=field(data, "role", 100, True),
            email=field(data, "email", 200), phone=field(data, "phone", 50),
            responsibility=field(data, "responsibility", 10000),
        )
        db.session.add(member)
        db.session.commit()
        flash("เพิ่มสมาชิกแล้ว", "success")
    except ValueError as error:
        flash(str(error), "error")
    return detail_redirect(id, "team")


@main.post("/project/<int:id>/documents")
def add_document(id):
    db.get_or_404(Project, id)
    data = request.form
    try:
        document = Deliverable(project_id=id)
        if data.get("type") == "message":
            document.type = "message"
            document.title = field(data, "author", 200, True)
            document.description = field(data, "description", 10000, True)
            document.status = "completed"
            tab = "team"
        else:
            tab = "documents"
            document.type = choice(data, "type", DOCUMENT_TYPES)
            document.title = field(data, "title", 300, True)
            document.description = field(data, "description", 10000)
            document.due_date = read_date(data, "due_date", False)
            document.status = choice(data, "status", TASK_STATUSES, "in_progress")
            upload = request.files.get("file")
            if upload and upload.filename:
                filename = upload.filename.replace(chr(92), "/").rsplit("/", 1)[-1].strip()
                if not filename or len(filename) > 255 or any(ord(char) < 32 for char in filename):
                    raise ValueError("ชื่อไฟล์ไม่ถูกต้อง")
                content = upload.read(8 * 1024 * 1024 + 1)
                if len(content) > 8 * 1024 * 1024:
                    raise ValueError("ไฟล์ต้องมีขนาดไม่เกิน 8 MiB")
                document.filename = filename
                document.content = content
        db.session.add(document)
        db.session.commit()
        flash("บันทึกข้อมูลแล้ว", "success")
    except ValueError as error:
        tab = "team" if data.get("type") == "message" else "documents"
        flash(str(error), "error")
    return detail_redirect(id, tab)


@main.get("/project/<int:id>/documents/<int:item_id>/download")
def download_document(id, item_id):
    document = db.first_or_404(db.select(Deliverable).filter_by(id=item_id, project_id=id))
    if not document.filename or document.content is None:
        abort(404)
    response = send_file(
        BytesIO(document.content), download_name=document.filename,
        as_attachment=True, mimetype="application/octet-stream",
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@main.post("/project/<int:id>/<kind>/<int:item_id>/status")
def update_status(id, kind, item_id):
    if kind == "milestone":
        item = db.first_or_404(db.select(Milestone).filter_by(id=item_id, project_id=id))
        tab = "timeline"
    elif kind == "document":
        item = db.first_or_404(
            db.select(Deliverable).filter_by(id=item_id, project_id=id).where(Deliverable.type != "message")
        )
        tab = "documents"
    else:
        abort(404)
    try:
        status = choice(request.form, "status", TASK_STATUSES)
        if kind == "milestone":
            assignee = request.form.get("assignee_id", "")
            if assignee:
                member = db.first_or_404(db.select(TeamMember).filter_by(id=assignee, project_id=id))
                item.assignee_id = member.id
            elif "assignee_id" in request.form:
                item.assignee_id = None
            if status == "completed":
                item.completed_date = item.completed_date or today()
            else:
                item.completed_date = None
        item.status = status
        db.session.commit()
        flash("อัปเดตสถานะแล้ว", "success")
    except ValueError as error:
        flash(str(error), "error")
    return detail_redirect(id, tab)


@main.get("/reports")
def reports():
    status_stats = db.session.execute(
        db.select(Project.status, db.func.count(Project.id), db.func.sum(Project.total_budget)).group_by(Project.status)
    ).all()
    faculty_stats = db.session.execute(
        db.select(Project.faculty, db.func.count(Project.id))
        .where(Project.faculty != "").group_by(Project.faculty).order_by(Project.faculty)
    ).all()
    financial = db.session.execute(
        db.select(Project, Project.used_budget.label("spent"))
        .options(selectinload(Project.expenses)).order_by(Project.used_budget.desc(), Project.code)
    ).all()
    rows = [
        (project, spent, sum(item.amount for item in project.expenses if not item.approved))
        for project, spent in financial
    ]
    return render_template("reports.html", status_stats=status_stats, faculty_stats=faculty_stats, financial=rows)


@main.get("/reports/finance.csv")
def finance_csv():
    output = StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(["รหัสโครงการ", "ชื่อโครงการ", "งบประมาณ", "อนุมัติแล้ว", "รออนุมัติ", "คงเหลือ"])
    rows = db.session.execute(
        db.select(Project, Project.used_budget.label("spent"))
        .options(selectinload(Project.expenses)).order_by(Project.code)
    )
    for project, spent in rows:
        code, title = (f"'{value}" if value.startswith(("=", "+", "-", "@")) else value for value in (project.code, project.title))
        pending = sum(item.amount for item in project.expenses if not item.approved)
        writer.writerow([code, title, project.total_budget, spent, pending, project.total_budget - spent])
    return Response(
        "\ufeff" + output.getvalue(), content_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="research-budget.csv"'},
    )
