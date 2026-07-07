-- SQLite Schema for Manpower Analytics Attrition Database

-- 1. Staging table for monthly Azure HR export
CREATE TABLE IF NOT EXISTS staging_azure_hr (
    EmployeeID TEXT,
    EmployeeName TEXT,
    Department TEXT,
    JobRole TEXT,
    Gender TEXT,
    Age INTEGER,
    MaritalStatus TEXT,
    MonthlyIncome INTEGER,
    PerformanceRating INTEGER, -- 1 to 5
    SurveySatisfaction INTEGER, -- 1 to 5 (Job/Env satisfaction combined)
    JobInvolvement INTEGER, -- 1 to 4
    WorkLifeBalance INTEGER, -- 1 to 4
    YearsAtCompany REAL,
    YearsSinceLastPromotion INTEGER,
    AttritionStatus TEXT, -- 'Active' or 'Resigned'
    RecordMonth TEXT -- Format: 'YYYY-MM'
);

-- 2. Staging table for Excel punch-card/attendance export
CREATE TABLE IF NOT EXISTS staging_excel_attendance (
    EmployeeID TEXT,
    RecordMonth TEXT, -- Format: 'YYYY-MM'
    DaysWorked INTEGER,
    DaysAbsent INTEGER,
    OvertimeHours REAL,
    StandardHours REAL
);

-- 3. Standardized Historical Employees Table (Dimension Table)
CREATE TABLE IF NOT EXISTS historical_employees (
    EmployeeID TEXT PRIMARY KEY,
    EmployeeName TEXT,
    Gender TEXT,
    AgeAtHire INTEGER,
    MaritalStatus TEXT,
    HireDate TEXT, -- Format: 'YYYY-MM-DD'
    ExitDate TEXT, -- Format: 'YYYY-MM-DD' (NULL if active)
    ExitReason TEXT -- (NULL if active)
);

-- 4. Standardized Historical Monthly Metrics Table (Fact Table)
CREATE TABLE IF NOT EXISTS historical_metrics (
    EmployeeID TEXT,
    RecordMonth TEXT, -- Format: 'YYYY-MM'
    Department TEXT,
    JobRole TEXT,
    MonthlyIncome INTEGER,
    PerformanceRating INTEGER,
    SurveySatisfaction INTEGER,
    JobInvolvement INTEGER,
    WorkLifeBalance INTEGER,
    DaysWorked INTEGER,
    DaysAbsent INTEGER,
    OvertimeHours REAL,
    StandardHours REAL,
    AttritionRiskScore REAL, -- Calculated: 0 to 100
    AttritionRiskCategory TEXT, -- Calculated: 'Low', 'Medium', 'High'
    PRIMARY KEY (EmployeeID, RecordMonth)
);
