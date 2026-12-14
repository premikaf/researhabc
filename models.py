from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from sqlalchemy.dialects.mysql import MEDIUMBLOB
from sqlalchemy.ext.hybrid import hybrid_property

from database import db


PROJECT_STATUSES = {
    "planning": "วางแผน", "active": "กำลังดำเนินการ",
    "completed": "เสร็จสิ้น", "on_hold": "พักโครงการ",
}
TASK_STATUSES = {
    "pending": "รอดำเนินการ", "in_progress": "กำลังทำ", "completed": "เสร็จแล้ว",
}
DOCUMENT_TYPES = {
    "document": "เอกสารโครงการ", "progress": "รายงานความคืบหน้า",
    "research": "รายงานผลการวิจัย", "deliverable": "ผลงานส่งมอบ",
}


def today():
    return datetime.now(ZoneInfo("Asia/Bangkok")).date()


def utc_now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Project(db.Model):
    __tablename__ = "projects"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(500), nullable=False)
    code = db.Column(db.String(100), unique=True, nullable=False)
    description = db.Column(db.Text)
    objectives = db.Column(db.Text)
    scope = db.Column(db.Text)
    principal_investigator = db.Column(db.String(200), nullable=False)
    co_investigators = db.Column(db.Text)
    department = db.Column(db.String(200))
    faculty = db.Column(db.String(200))
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    created_at = db.Column(db.DateTime, default=utc_now, nullable=False)
    updated_at = db.Column(db.DateTime, default=utc_now, onupdate=utc_now, nullable=False)
    status = db.Column(db.String(50), default="planning", nullable=False)
    total_budget = db.Column(db.Numeric(14, 2), default=0, nullable=False)
    progress = db.Column(db.Integer, default=0, nullable=False)
    milestones = db.relationship("Milestone", back_populates="project", cascade="all, delete-orphan", passive_deletes=True)
    expenses = db.relationship("Expense", cascade="all, delete-orphan", passive_deletes=True)
    team_members = db.relationship("TeamMember", cascade="all, delete-orphan", passive_deletes=True)
    deliverables = db.relationship("Deliverable", cascade="all, delete-orphan", passive_deletes=True)

    @hybrid_property
    def used_budget(self):
        return sum(expense.amount for expense in self.expenses if expense.approved)

    @used_budget.expression
    def used_budget(cls):
        return (
            db.select(db.func.coalesce(db.func.sum(Expense.amount), 0))
            .where(Expense.project_id == cls.id, Expense.approved.is_(True))
            .correlate_except(Expense)
            .scalar_subquery()
        )


class TeamMember(db.Model):
    __tablename__ = "team_members"

    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    name = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(200))
    phone = db.Column(db.String(50))
    responsibility = db.Column(db.Text)


class Milestone(db.Model):
    __tablename__ = "milestones"

    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    assignee_id = db.Column(db.ForeignKey("team_members.id", ondelete="SET NULL"), index=True)
    kind = db.Column(db.String(20), default="milestone", nullable=False)
    title = db.Column(db.String(300), nullable=False)
    description = db.Column(db.Text)
    start_date = db.Column(db.Date)
    due_date = db.Column(db.Date, nullable=False)
    completed_date = db.Column(db.Date)
    status = db.Column(db.String(50), default="pending", nullable=False)
    assignee = db.relationship("TeamMember")
    project = db.relationship("Project", back_populates="milestones")

    def to_dict(self):
        return {
            "id": self.id, "project_id": self.project_id, "title": self.title,
            "description": self.description, "kind": self.kind, "status": self.status,
            "assignee_id": self.assignee_id, "due_date": self.due_date.isoformat(),
            "start_date": self.start_date.isoformat() if self.start_date else None,
            "completed_date": self.completed_date.isoformat() if self.completed_date else None,
        }


class Expense(db.Model):
    __tablename__ = "expenses"

    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    category = db.Column(db.String(100), nullable=False)
    description = db.Column(db.String(500), nullable=False)
    amount = db.Column(db.Numeric(14, 2), nullable=False)
    expense_date = db.Column(db.Date, nullable=False, default=today)
    approved = db.Column(db.Boolean, default=False, nullable=False)
    approved_by = db.Column(db.String(200))
    notes = db.Column(db.Text)

    def to_dict(self):
        return {
            "id": self.id, "project_id": self.project_id, "category": self.category,
            "description": self.description, "amount": str(self.amount),
            "expense_date": self.expense_date.isoformat(), "approved": self.approved,
            "approved_by": self.approved_by, "notes": self.notes,
        }


class Deliverable(db.Model):
    __tablename__ = "deliverables"

    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    title = db.Column(db.String(300), nullable=False)
    type = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    due_date = db.Column(db.Date)
    status = db.Column(db.String(50), default="in_progress", nullable=False)
    created_at = db.Column(db.DateTime, default=utc_now, nullable=False)
    filename = db.Column(db.String(255))
    content = db.deferred(db.Column(db.LargeBinary().with_variant(MEDIUMBLOB(), "mysql")))
