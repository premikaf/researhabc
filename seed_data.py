from datetime import timedelta
from decimal import Decimal

from app import create_app
from database import db
from models import Deliverable, Expense, Milestone, Project, TeamMember, today


def seed():
    current = today()
    samples = [
        ("RP-001", "การพัฒนาระบบติดตามคุณภาพน้ำชุมชน", "รศ. ดร. ปาริชาติ วัฒนกุล", "วิทยาศาสตร์", "active", 62, "320000.00"),
        ("RP-002", "แนวทางส่งเสริมการเรียนรู้ด้วยข้อมูลเปิด", "ผศ. ดร. กิตติ ธารา", "ศึกษาศาสตร์", "planning", 18, "185000.00"),
        ("RP-003", "การศึกษาเครือข่ายสุขภาวะของชุมชนเมือง", "ดร. นลิน สิริพร", "สาธารณสุขศาสตร์", "completed", 100, "240000.00"),
    ]
    inserted = 0
    for code, title, investigator, faculty, status, progress, budget in samples:
        if db.session.scalar(db.select(Project.id).filter_by(code=code)) is not None:
            continue
        completed = status == "completed"
        project = Project(
            code=code, title=title, principal_investigator=investigator, faculty=faculty,
            objectives="เก็บข้อมูลและพัฒนาแนวทางที่ทีมสามารถนำไปใช้ได้",
            scope="ศึกษากลุ่มตัวอย่างและสรุปผลภายในระยะเวลาที่กำหนด",
            start_date=current - timedelta(days=45),
            end_date=current + timedelta(days=-2 if completed else 90),
            status=status, progress=progress, total_budget=Decimal(budget),
        )
        member = TeamMember(name="ณัฐชา แสงดี", role="ผู้ประสานงาน", responsibility="ประสานทีมและติดตามกำหนดส่ง")
        project.team_members.append(member)
        project.milestones.extend([
            Milestone(title="จัดทำแผนการเก็บข้อมูล", due_date=current - timedelta(days=5),
                      completed_date=current - timedelta(days=6) if status != "planning" else None,
                      status="completed" if status != "planning" else "pending", assignee=member),
            Milestone(title="จัดทำรายงานความคืบหน้า", kind="task", assignee=member,
                      start_date=current - timedelta(days=10), due_date=current + timedelta(days=-3 if completed else 12),
                      status="completed" if completed else "in_progress", completed_date=current - timedelta(days=4) if completed else None),
        ])
        project.expenses.append(
            Expense(category="วัสดุ", description="วัสดุสำหรับเก็บข้อมูล", amount=Decimal("24500.00"),
                    approved=status != "planning", approved_by=investigator if status != "planning" else None)
        )
        project.deliverables.append(
            Deliverable(title="รายงานความคืบหน้า", type="progress", due_date=project.end_date,
                        status="completed" if completed else "in_progress")
        )
        db.session.add(project)
        inserted += 1
    db.session.commit()
    return inserted


if __name__ == "__main__":
    with create_app().app_context():
        print(f"Sample projects added: {seed()}")
