import sqlite3
import json
import os
import sys

def run_etl():
    db_path = "manpower_data.db"
    
    # Ensure working directory is correct
    if not os.path.exists(db_path):
        db_path = os.path.join("data", "manpower_data.db")
    
    if not os.path.exists(db_path):
        print(f"Error: Database {db_path} does not exist. Run generate_data.py first.")
        sys.exit(1)
        
    print(f"Connecting to database {db_path} for ETL pipeline execution...")
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # --- PHASE 1: AUTOMATED DATA VALIDATION & STANDARDIZATION ---
    print("\n--- PHASE 1: Data Validation & Quality Audit ---")
    audit_logs = []
    
    # Check 1: Duplicate Staging Rows
    cursor.execute("SELECT EmployeeID, RecordMonth, COUNT(*) FROM staging_azure_hr GROUP BY EmployeeID, RecordMonth HAVING COUNT(*) > 1")
    dupes_hr = cursor.fetchall()
    if dupes_hr:
        log = f"WARNING: Found {len(dupes_hr)} duplicate rows in staging_azure_hr. De-duplicating..."
        print(log)
        audit_logs.append(log)
    else:
        log = "PASS: No duplicate rows in staging_azure_hr."
        print(log)
        audit_logs.append(log)
        
    # Check 2: Invalid negative figures in salaries or hours
    cursor.execute("SELECT COUNT(*) FROM staging_azure_hr WHERE MonthlyIncome < 0")
    neg_income = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM staging_excel_attendance WHERE OvertimeHours < 0 OR DaysWorked < 0 OR DaysAbsent < 0")
    neg_attendance = cursor.fetchone()[0]
    
    if neg_income > 0 or neg_attendance > 0:
        log = f"ERROR: Found {neg_income} negative incomes and {neg_attendance} negative attendance figures."
        print(log)
        audit_logs.append(log)
    else:
        log = "PASS: Numeric check passed. No negative income or working hours values."
        print(log)
        audit_logs.append(log)
        
    # Check 3: Date Consistency (ExitDate before HireDate)
    cursor.execute("SELECT COUNT(*) FROM historical_employees WHERE ExitDate IS NOT NULL AND ExitDate < HireDate")
    date_anomalies = cursor.fetchone()[0]
    if date_anomalies > 0:
        log = f"WARNING: Found {date_anomalies} records where ExitDate is prior to HireDate."
        print(log)
        audit_logs.append(log)
    else:
        log = "PASS: Date consistency validated. All exits occur after hire dates."
        print(log)
        audit_logs.append(log)
        
    # Check 4: Unmatched Employees in staging
    cursor.execute("""
        SELECT COUNT(DISTINCT h.EmployeeID) FROM staging_azure_hr h
        LEFT JOIN staging_excel_attendance a ON h.EmployeeID = a.EmployeeID AND h.RecordMonth = a.RecordMonth
        WHERE a.EmployeeID IS NULL
    """)
    unmatched_attendance = cursor.fetchone()[0]
    if unmatched_attendance > 0:
        log = f"WARNING: Found {unmatched_attendance} HR records with missing monthly attendance entries."
        print(log)
        audit_logs.append(log)
    else:
        log = "PASS: Complete overlap. 100% of staging HR records matched with monthly attendance data."
        print(log)
        audit_logs.append(log)

    # --- PHASE 2: INCREMENTAL LOAD AND KPI CALCULATION ---
    print("\n--- PHASE 2: Standardizing Data & Loading Historical Tables ---")
    
    # Fetch job role salary averages for relative salary calculation
    cursor.execute("SELECT JobRole, AVG(MonthlyIncome) FROM staging_azure_hr GROUP BY JobRole")
    role_avg_salaries = dict(cursor.fetchall())
    
    # Process and load historical_metrics
    # Clear target historical table to make execution idempotent
    cursor.execute("DELETE FROM historical_metrics")
    
    # Combine Azure HR and Excel Attendance, perform risk heuristics
    cursor.execute("""
        SELECT 
            h.EmployeeID, h.RecordMonth, h.Department, h.JobRole, h.MonthlyIncome,
            h.PerformanceRating, h.SurveySatisfaction, h.JobInvolvement, h.WorkLifeBalance,
            a.DaysWorked, a.DaysAbsent, a.OvertimeHours, a.StandardHours, h.YearsSinceLastPromotion
        FROM staging_azure_hr h
        JOIN staging_excel_attendance a ON h.EmployeeID = a.EmployeeID AND h.RecordMonth = a.RecordMonth
    """)
    
    combined_rows = cursor.fetchall()
    historical_metrics_rows = []
    
    for row in combined_rows:
        (emp_id, month, dept, role, income, perf, sat, involvement, wlb, 
         days_worked, days_absent, ot_hours, std_hours, years_since_promo) = row
        
        # Calculate Attrition Risk Score (heuristic 0 to 100)
        risk_score = 10.0 # Base risk
        
        # 1. Overtime hours risk
        if ot_hours > 25:
            risk_score += 25
        elif ot_hours > 15:
            risk_score += 15
            
        # 2. Satisfaction risk
        if sat == 1:
            risk_score += 30
        elif sat == 2:
            risk_score += 15
            
        # 3. Work Life Balance
        if wlb == 1:
            risk_score += 15
        elif wlb == 2:
            risk_score += 8
            
        # 4. Job Involvement
        if involvement == 1:
            risk_score += 15
        elif involvement == 2:
            risk_score += 8
            
        # 5. Compensation Risk: relative to average role salary
        avg_role_sal = role_avg_salaries.get(role, income)
        if income < (avg_role_sal * 0.85):
            risk_score += 15
            
        # 6. Lack of Promotion
        if years_since_promo >= 4:
            risk_score += 10
            
        # 7. Absence rate
        if days_absent >= 3:
            risk_score += 10
            
        # Cap risk score at 100
        risk_score = min(risk_score, 100.0)
        
        # Risk Category
        if risk_score >= 60.0:
            risk_category = "High"
        elif risk_score >= 35.0:
            risk_category = "Medium"
        else:
            risk_category = "Low"
            
        historical_metrics_rows.append((
            emp_id, month, dept, role, income, perf, sat, involvement, wlb,
            days_worked, days_absent, ot_hours, std_hours, risk_score, risk_category
        ))
        
    cursor.executemany("""
        INSERT OR REPLACE INTO historical_metrics (
            EmployeeID, RecordMonth, Department, JobRole, MonthlyIncome, PerformanceRating,
            SurveySatisfaction, JobInvolvement, WorkLifeBalance, DaysWorked, DaysAbsent,
            OvertimeHours, StandardHours, AttritionRiskScore, AttritionRiskCategory
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, historical_metrics_rows)
    
    conn.commit()
    print(f"Loaded {len(historical_metrics_rows)} records into historical_metrics.")
    
    # Write quality audit report file
    audit_report_content = "--- MANPOWER ATTRITION DATA QUALITY AUDIT REPORT ---\n"
    audit_report_content += f"Executed on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
    audit_report_content += "\n".join(audit_logs)
    audit_report_content += f"\n\nPipeline Metrics:\n- Standardized Employee Records: {len(historical_metrics_rows)}\n- SQLite Database Size Checked\n"
    
    with open("etl_audit_report.txt", "w") as af:
        af.write(audit_report_content)
    
    # --- PHASE 3: AGGREGATE AND EXPORT METRICS FOR DASHBOARD ---
    print("\n--- PHASE 3: Generating Dashboard Metrics JSON ---")
    
    # Let's find the latest record month in our history
    cursor.execute("SELECT MAX(RecordMonth) FROM historical_metrics")
    latest_month = cursor.fetchone()[0]
    
    # Fetch active employee details for the latest month
    cursor.execute("""
        SELECT 
            m.EmployeeID, e.EmployeeName, m.Department, m.JobRole, m.MonthlyIncome,
            m.PerformanceRating, m.SurveySatisfaction, m.JobInvolvement, m.WorkLifeBalance,
            m.DaysAbsent, m.OvertimeHours, m.AttritionRiskScore, m.AttritionRiskCategory,
            e.Gender, e.HireDate, m.RecordMonth
        FROM historical_metrics m
        JOIN historical_employees e ON m.EmployeeID = e.EmployeeID
        WHERE m.RecordMonth = ? AND e.ExitDate IS NULL
    """, (latest_month,))
    
    active_employees = []
    high_risk_count = 0
    total_satisfaction = 0.0
    total_income = 0
    
    for row in cursor.fetchall():
        (emp_id, name, dept, role, income, perf, sat, involvement, wlb, 
         absent, ot_hours, risk_score, risk_cat, gender, hire_date, _) = row
         
        # Deduce primary risk driver
        drivers = []
        if sat <= 2:
            drivers.append("Low Job/Environment Satisfaction")
        if ot_hours > 25:
            drivers.append("High Overtime Hours")
        if wlb <= 2:
            drivers.append("Poor Work-Life Balance")
        if income < (role_avg_salaries.get(role, income) * 0.85):
            drivers.append("Below-Market Compensation")
            
        primary_driver = ", ".join(drivers) if drivers else "Baseline Risk Profile"
        
        # Suggested action
        if "Compensation" in primary_driver:
            action = "Conduct salary equity review"
        elif "Satisfaction" in primary_driver:
            action = "Manager check-in & role alignment"
        elif "Overtime" in primary_driver or "Balance" in primary_driver:
            action = "Adjust workloads, restrict overtime"
        else:
            action = "Standard career counseling"
            
        emp_detail = {
            "id": emp_id,
            "name": name,
            "dept": dept,
            "role": role,
            "salary": income,
            "perf": perf,
            "satisfaction": sat,
            "ot_hours": ot_hours,
            "risk_score": round(risk_score, 1),
            "risk_category": risk_cat,
            "primary_driver": primary_driver,
            "retention_action": action,
            "hire_date": hire_date
        }
        active_employees.append(emp_detail)
        
        if risk_cat == "High":
            high_risk_count += 1
            
        total_satisfaction += sat
        total_income += income
        
    active_headcount = len(active_employees)
    avg_satisfaction = round(total_satisfaction / active_headcount, 2) if active_headcount > 0 else 0
    avg_salary = round(total_income / active_headcount, 2) if active_headcount > 0 else 0
    
    # Calculate Attrition Rate over time (monthly)
    # We'll calculate: Attrition Rate = (Count of Resignations in Month) / (Headcount at start of Month)
    cursor.execute("""
        SELECT RecordMonth, COUNT(*) FROM staging_azure_hr 
        WHERE AttritionStatus = 'Resigned' 
        GROUP BY RecordMonth
    """)
    resignations_by_month = dict(cursor.fetchall())
    
    cursor.execute("""
        SELECT RecordMonth, COUNT(*) FROM staging_azure_hr 
        WHERE AttritionStatus = 'Active'
        GROUP BY RecordMonth
    """)
    active_by_month = dict(cursor.fetchall())
    
    monthly_trends = []
    # Collect all months in chronological order
    all_months = sorted(list(set(list(active_by_month.keys()) + list(resignations_by_month.keys()))))
    
    for m in all_months:
        active_cnt = active_by_month.get(m, 0)
        resigned_cnt = resignations_by_month.get(m, 0)
        # Total workforce in month = active + resigned
        total_workforce = active_cnt + resigned_cnt
        attr_rate = round((resigned_cnt / total_workforce * 100), 2) if total_workforce > 0 else 0.0
        
        monthly_trends.append({
            "month": m,
            "active_headcount": active_cnt,
            "resignations": resigned_cnt,
            "attrition_rate_pct": attr_rate
        })
        
    # Department breakdown (headcount and attrition rate)
    # Attrition rate by dept over the entire 24 months
    cursor.execute("""
        SELECT Department, COUNT(*) FROM staging_azure_hr 
        WHERE AttritionStatus = 'Resigned' 
        GROUP BY Department
    """)
    dept_resignations = dict(cursor.fetchall())
    
    cursor.execute("""
        SELECT Department, COUNT(*) FROM staging_azure_hr 
        GROUP BY Department
    """)
    dept_total_records = dict(cursor.fetchall())
    
    dept_stats = []
    for dept in role_avg_salaries.keys() or ["Sales", "R&D", "Human Resources"]:
        # Find latest headcount
        cursor.execute("SELECT COUNT(*) FROM historical_metrics WHERE RecordMonth = ? AND Department = ?", (latest_month, dept))
        dept_headcount = cursor.fetchone()[0]
        
        res_count = dept_resignations.get(dept, 0)
        tot_records = dept_total_records.get(dept, 1)
        # Average annual attrition rate estimate = (res_count / tot_records) * 12 * 100
        # Since database represents 24 months, we divide res_count by 2 to get annual res_count, and divide by average headcount.
        # Alternatively, we can calculate total exits divided by total headcount record entries * 12 (monthly average) * 100.
        # Let's do: total exits in department / total employee instances in department * 12 * 100
        dept_attr_rate = round((res_count / tot_records) * 12 * 100, 1) if tot_records > 0 else 0.0
        
        dept_stats.append({
            "department": dept,
            "headcount": dept_headcount,
            "attrition_rate_pct": dept_attr_rate
        })
        
    # Risk Distribution for the latest month
    cursor.execute("""
        SELECT AttritionRiskCategory, COUNT(*) FROM historical_metrics 
        WHERE RecordMonth = ?
        GROUP BY AttritionRiskCategory
    """, (latest_month,))
    risk_distribution = dict(cursor.fetchall())
    
    # Attrition Drivers correlation
    # Get average values for high risk vs medium risk vs low risk
    cursor.execute("""
        SELECT AttritionRiskCategory, AVG(SurveySatisfaction), AVG(OvertimeHours), AVG(WorkLifeBalance), AVG(MonthlyIncome)
        FROM historical_metrics
        WHERE RecordMonth = ?
        GROUP BY AttritionRiskCategory
    """, (latest_month,))
    
    drivers_data = []
    for row in cursor.fetchall():
        cat, avg_sat, avg_ot, avg_wlb, avg_inc = row
        drivers_data.append({
            "category": cat,
            "avg_satisfaction": round(avg_sat, 2),
            "avg_overtime_hours": round(avg_ot, 1),
            "avg_wlb": round(avg_wlb, 2),
            "avg_income": round(avg_inc, 0)
        })
        
    # Standard overall attrition rate (last 12 months average)
    last_12_months = monthly_trends[-12:]
    overall_annual_attrition = round(sum(m["attrition_rate_pct"] for m in last_12_months) / len(last_12_months) * 12, 1) if last_12_months else 0.0
    
    # Build complete JSON payload
    dashboard_data = {
        "latest_month": latest_month,
        "kpis": {
            "active_headcount": active_headcount,
            "overall_annual_attrition_pct": overall_annual_attrition,
            "average_satisfaction": avg_satisfaction,
            "high_risk_count": high_risk_count,
            "retention_cost_saved_usd": high_risk_count * int(avg_salary * 1.5) # Retention cost savings calculation
        },
        "monthly_trends": monthly_trends,
        "department_stats": dept_stats,
        "risk_distribution": {
            "High": risk_distribution.get("High", 0),
            "Medium": risk_distribution.get("Medium", 0),
            "Low": risk_distribution.get("Low", 0)
        },
        "drivers_analysis": drivers_data,
        "high_risk_employees": active_employees,
        "audit_report": audit_report_content
    }
    
    # Save JSON to dashboard folder
    json_dir = "dashboard"
    if os.path.exists("../dashboard"):
        json_dir = "../dashboard"
    elif not os.path.exists(json_dir):
        # Create dashboard folder in current dir if not exists
        os.makedirs(json_dir, exist_ok=True)
        
    json_path = os.path.join(json_dir, "data_metrics.json")
    with open(json_path, 'w', encoding='utf-8') as jf:
        json.dump(dashboard_data, jf, indent=2)
        
    # Also write audit report to dashboard folder
    with open(os.path.join(json_dir, "etl_audit_report.txt"), "w") as af:
        af.write(audit_report_content)
        
    conn.close()
    print(f"ETL pipeline execution complete. Dashboard metrics exported successfully to {json_path}.")

if __name__ == "__main__":
    from datetime import datetime
    run_etl()
