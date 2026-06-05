"""
FastAPI Server — Company Operations API
Run: uvicorn main:app --reload --port 8000
"""

from fastapi import FastAPI, HTTPException, Query
import sqlite3
from typing import Optional


app = FastAPI(title="Company Operations API", version="1.0")
DB_PATH = "company.db"


def get_db():
    """Get a database connection with row factory."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


# ──────────────────────────────────────────────
# ENDPOINT 1: Get employees (with optional filters)
# ──────────────────────────────────────────────
@app.get("/api/employees")
def get_employees(
    department_id: Optional[int] = None,
    status: Optional[str] = None,
    designation: Optional[str] = None,
):
    """Get employees, optionally filtered by department, status, or designation."""
    conn = get_db()
    query = "SELECT e.*, d.name as department_name FROM employees e JOIN departments d ON e.department_id = d.id WHERE 1=1"
    params = []

    if department_id:
        query += " AND e.department_id = ?"
        params.append(department_id)
    if status:
        query += " AND e.status = ?"
        params.append(status)
    if designation:
        query += " AND e.designation LIKE ?"
        params.append(f"%{designation}%")

    rows = conn.execute(query, params).fetchall()
    conn.close()
    return {"employees": [dict(r) for r in rows], "count": len(rows)}


# ──────────────────────────────────────────────
# ENDPOINT 2: Get departments with summary stats
# ──────────────────────────────────────────────
@app.get("/api/departments")
def get_departments():
    """Get all departments with employee count and total salary."""
    conn = get_db()
    rows = conn.execute("""
        SELECT d.*,
               COUNT(e.id) as employee_count,
               COALESCE(SUM(e.salary), 0) as total_salary
        FROM departments d
        LEFT JOIN employees e ON d.id = e.department_id AND e.status = 'active'
        GROUP BY d.id
    """).fetchall()
    conn.close()
    return {"departments": [dict(r) for r in rows]}


# ──────────────────────────────────────────────
# ENDPOINT 3: Get projects (with optional status filter)
# ──────────────────────────────────────────────
@app.get("/api/projects")
def get_projects(status: Optional[str] = None):
    """Get projects, optionally filtered by status."""
    conn = get_db()
    query = """
        SELECT p.*, d.name as department_name 
        FROM projects p 
        JOIN departments d ON p.department_id = d.id
    """
    params = []
    if status:
        query += " WHERE p.status = ?"
        params.append(status)
    
    rows = conn.execute(query, params).fetchall()
    conn.close()
    return {"projects": [dict(r) for r in rows], "count": len(rows)}



# ──────────────────────────────────────────────
# ENDPOINT 4: Get attendance for an employee
# ──────────────────────────────────────────────
@app.get("/api/attendance/{employee_id}")
def get_attendance(employee_id: int):
    """Get attendance records for a specific employee."""
    conn = get_db()
    
    # Check employee exists
    emp = conn.execute("SELECT name FROM employees WHERE id = ?", (employee_id,)).fetchone()
    if not emp:
        conn.close()
        raise HTTPException(status_code=404, detail=f"Employee {employee_id} not found")
    
    rows = conn.execute(
        "SELECT * FROM attendance WHERE employee_id = ? ORDER BY date DESC",
        (employee_id,)
    ).fetchall()
    conn.close()
    return {
        "employee_name": emp["name"],
        "records": [dict(r) for r in rows],
        "total_days": len(rows),
    }




# ──────────────────────────────────────────────
# ENDPOINT 5: Salary report by department
# ──────────────────────────────────────────────
@app.get("/api/salary-report")
def salary_report():
    """Get salary statistics grouped by department."""
    conn = get_db()
    rows = conn.execute("""
        SELECT 
            d.name as department,
            COUNT(e.id) as headcount,
            ROUND(AVG(e.salary), 2) as avg_salary,
            MIN(e.salary) as min_salary,
            MAX(e.salary) as max_salary,
            SUM(e.salary) as total_salary
        FROM employees e
        JOIN departments d ON e.department_id = d.id
        WHERE e.status = 'active'
        GROUP BY d.id
        ORDER BY total_salary DESC
    """).fetchall()
    conn.close()
    return {"report": [dict(r) for r in rows]}




# ──────────────────────────────────────────────
# ENDPOINT 6: Company-wide summary (dashboard)
# ──────────────────────────────────────────────
@app.get("/api/dashboard")
def dashboard():
    """Get a high-level company dashboard summary."""
    conn = get_db()
    
    total_employees = conn.execute("SELECT COUNT(*) FROM employees WHERE status='active'").fetchone()[0]
    total_departments = conn.execute("SELECT COUNT(*) FROM departments").fetchone()[0]
    total_projects = conn.execute("SELECT COUNT(*) FROM projects WHERE status='in_progress'").fetchone()[0]
    total_salary_bill = conn.execute("SELECT SUM(salary) FROM employees WHERE status='active'").fetchone()[0]
    
    conn.close()
    return {
        "total_active_employees": total_employees,
        "total_departments": total_departments,
        "active_projects": total_projects,
        "monthly_salary_bill": total_salary_bill,
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)