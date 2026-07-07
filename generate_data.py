import sqlite3
import csv
import random
import os
from datetime import datetime, timedelta

def create_db_schema(db_path, schema_path):
    print(f"Creating schema in database: {db_path}")
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    with open(schema_path, 'r') as f:
        schema_sql = f.read()
    cursor.executescript(schema_sql)
    conn.commit()
    conn.close()

def generate_demographics():
    first_names_m = ["James", "John", "Robert", "Michael", "William", "David", "Richard", "Joseph", "Thomas", "Charles", "Daniel", "Matthew", "Anthony", "Mark", "Donald", "Steven", "Paul", "Andrew", "Joshua", "Kevin"]
    first_names_f = ["Mary", "Patricia", "Jennifer", "Linda", "Elizabeth", "Barbara", "Susan", "Jessica", "Sarah", "Karen", "Lisa", "Nancy", "Sandra", "Ashley", "Kimberly", "Emily", "Donna", "Michelle", "Carol", "Amanda"]
    last_names = ["Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller", "Davis", "Rodriguez", "Martinez", "Hernandez", "Lopez", "Gonzalez", "Wilson", "Anderson", "Thomas", "Taylor", "Moore", "Jackson", "Martin"]
    
    gender = random.choice(["Male", "Female"])
    name = f"{random.choice(first_names_m if gender == 'Male' else first_names_f)} {random.choice(last_names)}"
    age = random.randint(22, 60)
    marital = random.choice(["Single", "Married", "Divorced"])
    return name, gender, age, marital

def get_job_details(dept):
    roles = {
        "Sales": [("Sales Representative", 4500, 7500), ("Sales Executive", 7000, 11000), ("Sales Manager", 12000, 18000)],
        "R&D": [("Research Scientist", 6000, 9500), ("Software Engineer", 6500, 10500), ("Senior Developer", 10000, 14000), ("R&D Manager", 13000, 19000)],
        "Human Resources": [("HR Coordinator", 4000, 6000), ("HR Specialist", 5500, 8500), ("HR Manager", 11000, 16000)]
    }
    role, min_sal, max_sal = random.choice(roles[dept])
    salary = int(random.uniform(min_sal, max_sal))
    return role, salary

def main():
    db_path = "manpower_data.db"
    schema_path = "schema.sql"
    
    # Ensure working directory is correct
    if not os.path.exists(schema_path):
        # Check if running from project root
        schema_path = os.path.join("data", "schema.sql")
        db_path = os.path.join("data", "manpower_data.db")
    
    create_db_schema(db_path, schema_path)
    
    # Define time period (24 months: July 2024 to June 2026)
    start_date = datetime(2024, 7, 1)
    months = []
    for i in range(24):
        current_m = start_date + timedelta(days=i*30.5)
        months.append(current_m.strftime("%Y-%m"))
    # Normalize months to ensure exact formatting
    months = sorted(list(set(months)))[:24]
    
    departments = ["Sales", "R&D", "Human Resources"]
    
    # Initial employee pool
    active_employees = []
    next_emp_id = 1001
    
    # Generate initial pool of 160 employees active in Month 0
    for _ in range(160):
        name, gender, age, marital = generate_demographics()
        dept = random.choice(departments)
        role, salary = get_job_details(dept)
        
        # Years at company initially
        years_at_company = round(random.uniform(0.5, 8.0), 1)
        # Years since last promotion (capped by years at company)
        years_since_promotion = random.randint(0, min(int(years_at_company), 5))
        
        # Performance and survey metrics
        perf_rating = random.choices([2, 3, 4, 5], weights=[0.1, 0.6, 0.25, 0.05])[0]
        sat_score = random.randint(2, 5) # 1-5 scale
        job_involvement = random.randint(2, 4)
        wlb = random.randint(2, 4)
        
        emp = {
            "id": f"EMP{next_emp_id}",
            "name": name,
            "gender": gender,
            "age": age,
            "marital": marital,
            "dept": dept,
            "role": role,
            "salary": salary,
            "years_at_company": years_at_company,
            "years_since_promotion": years_since_promotion,
            "perf_rating": perf_rating,
            "sat_score": sat_score,
            "job_involvement": job_involvement,
            "wlb": wlb,
            "hire_date": (start_date - timedelta(days=int(years_at_company * 365))).strftime("%Y-%m-%d"),
            "exit_date": None,
            "exit_reason": None,
            "status": "Active"
        }
        active_employees.append(emp)
        next_emp_id += 1

    azure_hr_rows = []
    excel_attendance_rows = []
    
    # Keep track of all employee dimensions to save in historical_employees at the end
    all_employees_dim = {emp["id"]: emp for emp in active_employees}
    
    for month in months:
        # Evaluate each active employee for potential attrition
        exiting_this_month = []
        
        for emp in active_employees:
            # Increment their experience slightly every month
            emp["years_at_company"] = round(emp["years_at_company"] + (1.0/12.0), 3)
            
            # Risk calculation factors (to simulate attrition realistically)
            base_exit_prob = 0.015 # 1.5% base monthly exit rate (approx 18% annual)
            
            # Risk Multipliers
            # Overtime and workload
            # Generate attendance data first to determine this month's workload
            days_worked = random.randint(18, 22)
            days_absent = random.randint(0, 3)
            # High overtime probability for R&D/Sales, lower for HR
            if emp["dept"] == "Sales":
                overtime_hours = round(random.uniform(5, 30), 1)
            elif emp["dept"] == "R&D":
                overtime_hours = round(random.uniform(5, 40), 1)
            else:
                overtime_hours = round(random.uniform(0, 10), 1)
            
            # Apply risk multipliers
            ot_multiplier = 1.0
            if overtime_hours > 25:
                ot_multiplier = 2.5
            elif overtime_hours > 15:
                ot_multiplier = 1.5
                
            sat_multiplier = 1.0
            if emp["sat_score"] == 1:
                sat_multiplier = 4.0
            elif emp["sat_score"] == 2:
                sat_multiplier = 2.0
            elif emp["sat_score"] >= 4:
                sat_multiplier = 0.5
                
            wlb_multiplier = 1.0
            if emp["wlb"] == 1:
                wlb_multiplier = 2.0
            elif emp["wlb"] == 2:
                wlb_multiplier = 1.3
                
            promo_multiplier = 1.0
            if emp["years_since_promotion"] >= 4:
                promo_multiplier = 1.8
            elif emp["years_since_promotion"] >= 2:
                promo_multiplier = 1.2
                
            # Income relative to role/average
            salary_multiplier = 1.0
            if emp["salary"] < 5500: # Low salary
                salary_multiplier = 1.6
            elif emp["salary"] > 11000: # High salary
                salary_multiplier = 0.4
                
            # Final exit probability
            exit_prob = base_exit_prob * ot_multiplier * sat_multiplier * wlb_multiplier * promo_multiplier * salary_multiplier
            
            # Cap probability at 85% per month
            exit_prob = min(exit_prob, 0.85)
            
            is_exiting = random.random() < exit_prob
            
            if is_exiting:
                emp["status"] = "Resigned"
                exiting_this_month.append(emp)
                # Assign exit reason
                reasons = ["Career Progression", "Work-Life Balance", "Compensation", "Management Issues", "Relocation"]
                weights = [0.4, 0.25, 0.2, 0.1, 0.05]
                # Adjust reasons based on multipliers
                if ot_multiplier > 1.5 or wlb_multiplier > 1.5:
                    reasons = ["Work-Life Balance", "Career Progression", "Compensation", "Management Issues", "Relocation"]
                    weights = [0.6, 0.15, 0.1, 0.1, 0.05]
                elif salary_multiplier > 1.3:
                    reasons = ["Compensation", "Career Progression", "Work-Life Balance", "Management Issues", "Relocation"]
                    weights = [0.6, 0.2, 0.1, 0.05, 0.05]
                emp["exit_reason"] = random.choices(reasons, weights=weights)[0]
                # Exit date in the current month
                day = random.randint(15, 28)
                emp["exit_date"] = f"{month}-{day:02d}"
            
            # Record staging Azure HR row
            azure_hr_rows.append((
                emp["id"], emp["name"], emp["dept"], emp["role"], emp["gender"], 
                emp["age"], emp["marital"], emp["salary"], emp["perf_rating"], 
                emp["sat_score"], emp["job_involvement"], emp["wlb"], 
                round(emp["years_at_company"], 1), emp["years_since_promotion"], 
                emp["status"], month
            ))
            
            # Record staging Excel Attendance row
            excel_attendance_rows.append((
                emp["id"], month, days_worked, days_absent, overtime_hours, 160.0
            ))
            
            # Drift/fluctuate employee state parameters for the NEXT month
            if not is_exiting:
                # Age increment on birthday (approximate)
                if random.random() < (1.0/12.0):
                    emp["age"] += 1
                # Check for promotion
                if random.random() < 0.04 and emp["years_since_promotion"] >= 1:
                    emp["years_since_promotion"] = 0
                    emp["salary"] = int(emp["salary"] * 1.12) # 12% salary raise
                    # Promote job role
                    if "Representative" in emp["role"]:
                        emp["role"] = emp["role"].replace("Representative", "Executive")
                    elif "Executive" in emp["role"]:
                        emp["role"] = emp["role"].replace("Executive", "Manager")
                else:
                    # Update years since promotion slightly
                    if random.random() < (1.0/12.0):
                        emp["years_since_promotion"] += 1
                
                # Small fluctuations in survey satisfaction, job involvement and WLB
                if random.random() < 0.15:
                    emp["sat_score"] = max(1, min(5, emp["sat_score"] + random.choice([-1, 1])))
                if random.random() < 0.10:
                    emp["wlb"] = max(1, min(4, emp["wlb"] + random.choice([-1, 1])))
        
        # Remove exited employees and hire replacements to maintain staff levels
        active_employees = [e for e in active_employees if e["status"] == "Active"]
        
        replacements_count = len(exiting_this_month)
        for _ in range(replacements_count):
            name, gender, age, marital = generate_demographics()
            dept = random.choice(departments)
            role, salary = get_job_details(dept)
            
            emp = {
                "id": f"EMP{next_emp_id}",
                "name": name,
                "gender": gender,
                "age": age,
                "marital": marital,
                "dept": dept,
                "role": role,
                "salary": salary,
                "years_at_company": 0.0,
                "years_since_promotion": 0,
                "perf_rating": 3,
                "sat_score": random.randint(3, 5),
                "job_involvement": random.randint(2, 4),
                "wlb": random.randint(2, 4),
                "hire_date": f"{month}-01",
                "exit_date": None,
                "exit_reason": None,
                "status": "Active"
            }
            active_employees.append(emp)
            all_employees_dim[emp["id"]] = emp
            next_emp_id += 1

    # Write Staging Data directly to SQLite
    print(f"Populating SQLite tables...")
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Clear existing data to make execution idempotent and prevent primary key violations
    cursor.execute("DELETE FROM staging_azure_hr")
    cursor.execute("DELETE FROM staging_excel_attendance")
    cursor.execute("DELETE FROM historical_employees")
    
    # Insert staging Azure HR
    cursor.executemany("""
        INSERT INTO staging_azure_hr (
            EmployeeID, EmployeeName, Department, JobRole, Gender, Age, MaritalStatus, 
            MonthlyIncome, PerformanceRating, SurveySatisfaction, JobInvolvement, 
            WorkLifeBalance, YearsAtCompany, YearsSinceLastPromotion, AttritionStatus, RecordMonth
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, azure_hr_rows)
    
    # Insert staging Excel Attendance
    cursor.executemany("""
        INSERT INTO staging_excel_attendance (
            EmployeeID, RecordMonth, DaysWorked, DaysAbsent, OvertimeHours, StandardHours
        ) VALUES (?, ?, ?, ?, ?, ?)
    """, excel_attendance_rows)
    
    # Populate historical employee base dimension records
    cursor.executemany("""
        INSERT INTO historical_employees (
            EmployeeID, EmployeeName, Gender, AgeAtHire, MaritalStatus, HireDate, ExitDate, ExitReason
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, [
        (e["id"], e["name"], e["gender"], e["age"] - int(float(e["years_at_company"])), e["marital"], e["hire_date"], e["exit_date"], e["exit_reason"])
        for e in all_employees_dim.values()
    ])
    
    conn.commit()
    conn.close()
    
    # Export CSVs to simulate raw exports
    print(f"Exporting raw CSV exports for Alteryx simulation...")
    csv_dir = os.path.dirname(db_path)
    
    # Azure HR
    azure_csv_path = os.path.join(csv_dir, "azure_hr_export.csv")
    with open(azure_csv_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow([
            "EmployeeID", "EmployeeName", "Department", "JobRole", "Gender", "Age", "MaritalStatus", 
            "MonthlyIncome", "PerformanceRating", "SurveySatisfaction", "JobInvolvement", 
            "WorkLifeBalance", "YearsAtCompany", "YearsSinceLastPromotion", "AttritionStatus", "RecordMonth"
        ])
        writer.writerows(azure_hr_rows)
        
    # Excel Attendance
    attendance_csv_path = os.path.join(csv_dir, "excel_attendance_export.csv")
    with open(attendance_csv_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(["EmployeeID", "RecordMonth", "DaysWorked", "DaysAbsent", "OvertimeHours", "StandardHours"])
        writer.writerows(excel_attendance_rows)
        
    print(f"Generation successful. Generated {len(all_employees_dim)} unique employee profiles, {len(azure_hr_rows)} monthly history records.")

if __name__ == "__main__":
    main()
