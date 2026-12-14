# ระบบบริหารโครงการวิจัย

แอป Flask ภาษาไทยสำหรับติดตามโครงการและงานทีม ใช้ MySQL เป็นฐานข้อมูลหลักผ่าน SQLAlchemy และ PyMySQL

## เริ่มใช้งานบน Windows

### 1. เตรียมฐานข้อมูล

ติดตั้ง Python 3.11 หรือ 3.12 และเปิด MySQL Server 8.0 ขึ้นไป จากนั้นเข้าสู่ MySQL ด้วยบัญชีผู้ดูแลฐานข้อมูลและรันคำสั่งต่อไปนี้ เปลี่ยนรหัสผ่านตัวอย่างก่อนรัน

```sql
CREATE DATABASE IF NOT EXISTS research_pm CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'research_pm'@'127.0.0.1' IDENTIFIED BY 'replace-with-a-strong-password';
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, INDEX, REFERENCES
    ON research_pm.* TO 'research_pm'@'127.0.0.1';
```

บัญชีนี้ใช้เชื่อม MySQL จากเครื่องเดียวกัน หากใช้เซิร์ฟเวอร์ฐานข้อมูลแยกเครื่อง ให้ปรับ host ของบัญชีและตัวแปร `MYSQL_HOST` ให้ตรงกับสภาพแวดล้อม เมื่อเปิดแอปครั้งแรก SQLAlchemy จะสร้าง 5 ตารางในฐานข้อมูลที่เตรียมไว้

### 2. ติดตั้ง dependencies

เปิด PowerShell ในโฟลเดอร์ `research_pm_app` แล้วรัน

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 3. ตั้งค่าและเปิดแอป

```powershell
$env:MYSQL_HOST = '127.0.0.1'
$env:MYSQL_PORT = '3306'
$env:MYSQL_DATABASE = 'research_pm'
$env:MYSQL_USER = 'research_pm'
$env:MYSQL_PASSWORD = 'replace-with-your-password'
$env:SECRET_KEY = .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"

# เพิ่มข้อมูลตัวอย่างได้ตามต้องการ รันซ้ำแล้วจะข้ามรหัสเดิม
.\.venv\Scripts\python.exe seed_data.py

.\.venv\Scripts\python.exe app.py
```

เปิด [http://localhost:5000](http://localhost:5000) เปลี่ยนพอร์ต Flask ได้ด้วย `PORT` ใน PowerShell ตัวแอปที่รันด้วยคำสั่งนี้เปิดให้เข้าจากเครื่องเดียวกัน และระบบยังไม่มีบัญชีผู้ใช้หรือสิทธิ์อนุมัติตามบทบาท ช่องชื่อผู้อนุมัติเป็นข้อมูลที่ผู้ใช้งานกรอก

## ตั้งค่าฐานข้อมูลสำหรับ Vercel

กำหนด `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_DATABASE`, `MYSQL_USER`, `MYSQL_PASSWORD` และ `SECRET_KEY` ใน Environment Variables ของโปรเจกต์ Vercel ใช้ MySQL ที่ Vercel เชื่อมต่อได้ และกำหนด `SECRET_KEY` ให้คงที่เพื่อให้ session ใช้งานได้ข้ามคำขอ

หากใช้ฐานข้อมูลใหม่ ให้สร้างฐานข้อมูลตามขั้นตอนข้างต้น จากเครื่องที่เชื่อมต่อ MySQL ได้ ให้ตั้งค่าตัวแปร `MYSQL_*` สำหรับฐานข้อมูลนั้นแล้วรันคำสั่งนี้เพื่อสร้างตารางก่อนเปิดใช้งาน

```powershell
.\.venv\Scripts\python.exe -c "from app import app; from database import create_tables; create_tables(app)"
```

## การใช้งาน

- **ภาพรวม** แสดงจำนวนและสถานะโครงการ งบประมาณรวม ยอดใช้จ่ายล่าสุด และงานเกินกำหนดหรือครบกำหนดภายใน 30 วัน
- **โครงการ** ค้นหาด้วยชื่อ รหัส หรือชื่อหัวหน้าโครงการ กรองตามสถานะ และสร้าง แก้ไข หรือลบโครงการ การลบจะลบข้อมูลที่เกี่ยวข้องด้วย
- **แผนงานและความคืบหน้า** เพิ่ม Milestone หรืองานทีม มอบหมายสมาชิก เปลี่ยนสถานะ และดู Gantt งานที่เสร็จแล้ว และงานที่เกินกำหนด ตั้งเปอร์เซ็นต์ภาพรวมในฟอร์มแก้ไขโครงการ
- **งบประมาณ** ตั้งวงเงินในฟอร์มโครงการ เพิ่มรายการจ่าย และอนุมัติโดยระบุชื่อผู้อนุมัติ ระบบคิดยอดใช้แล้วจากรายการที่อนุมัติ ยอดรออนุมัติแสดงแยกและจะยังไม่หักออกจากยอดคงเหลือ
- **ทีมและเอกสาร** เพิ่มสมาชิกและข้อมูลติดต่อ ส่งข้อความในโครงการ เก็บรายงานและผลงาน พร้อมดาวน์โหลดไฟล์แนบสูงสุด 8 MiB ต่อรายการ ไฟล์แนบเก็บใน MySQL
- **รายงาน** ดูจำนวนโครงการตามสถานะและคณะ ดูยอดใช้จ่ายจากสูงไปต่ำ และดาวน์โหลดรายงานการเงิน CSV ที่รองรับภาษาไทย

## JSON API

เรียก `GET /api/csrf` แล้วเก็บคุกกี้ session ของคำตอบ ส่งคุกกี้เดิมพร้อม header `X-CSRF-Token` จากคำตอบ และกำหนด `Content-Type: application/json` เมื่อส่งคำขอ POST

| เส้นทาง | ข้อมูลหลัก |
| --- | --- |
| `POST /api/project/<id>/milestones` | `title`, `due_date` (YYYY-MM-DD), `description` (ไม่บังคับ), `start_date`, `assignee_id`, `kind` (`milestone` หรือ `task`), `status` |
| `POST /api/project/<id>/expenses` | `category`, `description`, `amount` (ส่งเป็นข้อความเช่น `"1250.75"`), `expense_date` (YYYY-MM-DD หรือใช้วันที่ปัจจุบัน), `notes` |

ทั้งสองเส้นทางคืนสถานะ HTTP 201 เมื่อสร้างสำเร็จ พร้อม JSON ของรายการใหม่ ข้อมูลไม่ถูกต้องจะคืน HTTP 422

## โครงสร้างฐานข้อมูล

`projects`, `milestones`, `expenses`, `team_members` และ `deliverables` งานทีมใช้ตาราง `milestones` ส่วนข้อความทีมใช้ตาราง `deliverables` และแสดงในแท็บทีมเพื่อให้ฐานข้อมูลมี 5 ตารางตามโครงสร้างที่กำหนด

หากมีไฟล์ `instance/research_pm.db` จากระบบ SQLite เดิม การตั้งค่า MySQL จะสร้างตารางใหม่และไม่มีการนำเข้าข้อมูลจากไฟล์เดิมโดยอัตโนมัติ

อ้างอิงการตั้งค่า [ไดรเวอร์ MySQL และ utf8mb4](https://docs.sqlalchemy.org/en/20/dialects/mysql.html) และ [การเริ่มต้น Flask-SQLAlchemy](https://flask-sqlalchemy.palletsprojects.com/en/stable/quickstart/)
