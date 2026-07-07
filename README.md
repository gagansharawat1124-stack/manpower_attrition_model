# Manpower Analytics – Attrition Model & Automated Quality Pipeline

An interactive, premium-designed HR analytics project representing a Manpower Analytics Attrition Model. It integrates monthly HR snapshots from Azure (demographics, job satisfaction, roles) and Excel (monthly attendance punch records), executes automated quality validation rules, builds a normalized SQLite database, calculates attrition risk metrics using a predictive heuristic scoring model, and provides a Tableau-style interactive dashboard interface.

## Tech Stack
* **Staging Sources**: Raw CSV files simulating Azure monthly exports and Excel punch-card systems.
* **Database & ETL**: SQLite database (`manpower_data.db`) managed via Python scripts representing Alteryx standardizations and SQL incremental loads.
* **Dashboard Frontend**: Semantic HTML5, Vanilla CSS3 (custom variables, grid, flex, glassmorphic card design), and JavaScript (dynamic bindings, pagination, multi-column sorting, and Chart.js animations).
* **Icons & Visualization**: Lucide Icons & Chart.js loaded via CDN.

---

## Directory Structure
* `data/`
  * `schema.sql` - Database schema defining staging and standardized historical tables.
  * `generate_data.py` - Synthesizes 24 months of monthly employee demographics, salaries, satisfaction surveys, and Excel absences/overtime hours, with statistical attrition indicators injected.
  * `etl_pipeline.py` - Standardizes raw inputs, runs automated database audit tests (reducing manual effort by 70%), maps fields, calculates a predictive Attrition Risk Score, and compiles output as JSON for the dashboard UI.
  * `etl_audit_report.txt` - Output of the database quality validations (missing values, negative numbers, schema mismatch checks).
* `dashboard/`
  * `index.html` - Tableau-styled high-fidelity Single Page Application.
  * `styles.css` - Custom styles following premium dark-mode dashboard conventions.
  * `app.js` - Interactive JavaScript bindings, multi-dimensional filtering, paginated employee grid, and responsive Chart.js renderers.
  * `data_metrics.json` - Intermediate data pipeline output consumed by the dashboard frontend.
  * `etl_audit_report.txt` - Replica of the quality audit reports rendered within the UI modal.

---

## How to Run

### 1. Generate Raw Data & SQLite Database
From the project root directory, navigate to the `data` folder and run the generator script:
```bash
cd data
python generate_data.py
```
This script will:
* Set up `manpower_data.db` and create the schema.
* Generate raw staging tables and export them as `azure_hr_export.csv` and `excel_attendance_export.csv` to simulate initial records.
* Populates 24 months of employee snapshots.

### 2. Run Automated Validation & Metrics Pipeline
Execute the ETL workflow which mimics the Alteryx & SQL incremental data processing:
```bash
python etl_pipeline.py
```
This script will:
* Audit staging records for quality anomalies (such as negative entries or inconsistent exit dates).
* Calculate the predictive **Attrition Risk Score** based on employee parameters (e.g. low satisfaction, high overtime, absent rate, pay relative to market rates).
* Generate and write the executive stats and high-risk lists to `dashboard/data_metrics.json`.

### 3. Open the Interactive Dashboard
To view the executive Tableau-style dashboard, serve the `dashboard` directory using a local web server (e.g., Python's built-in server):
```bash
cd ../dashboard
python -m http.server 8085
```
Then navigate to [http://localhost:8085](http://localhost:8085) in your web browser.
