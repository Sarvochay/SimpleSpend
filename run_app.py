import os
import sys
import hmac
import hashlib
import sqlite3
import datetime
import calendar
from functools import wraps
from flask import Flask, request, jsonify, send_from_directory, send_file
from flask_cors import CORS
import jwt

# ReportLab imports for generating high-quality PDFs
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from html import escape as html_escape

def safe_xml(text):
    if not text:
        return ""
    return html_escape(str(text))

app = Flask(__name__)
# Enable CORS for cross-origin local testing
CORS(app, supports_credentials=True)

# Database Configuration
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_DIR = os.path.join(BASE_DIR, "backend", "data")
os.makedirs(DB_DIR, exist_ok=True)
DB_PATH = os.path.join(DB_DIR, "data.db")

JWT_SECRET = 'veloce-secret-key-2026'

# Delete database if exists to ensure a clean database on start (standard demo behavior)
if os.path.exists(DB_PATH):
    try:
        os.remove(DB_PATH)
        print("Existing SimpleSpend database cleared.")
    except Exception as e:
        print(f"Error resetting database: {e}")

# Database connection helper
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

# Initialize tables
def init_db():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            monthly_income REAL DEFAULT 50000.0
        );
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            merchant TEXT NOT NULL,
            amount REAL NOT NULL,
            category TEXT NOT NULL,
            date TEXT NOT NULL,
            is_anomaly INTEGER DEFAULT 0,
            anomaly_reason TEXT,
            FOREIGN KEY(user_id) REFERENCES users(id)
        );
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS budgets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            category TEXT NOT NULL,
            limit_amount REAL NOT NULL,
            UNIQUE(user_id, category),
            FOREIGN KEY(user_id) REFERENCES users(id)
        );
    """)
    conn.commit()
    conn.close()
    print("SimpleSpend database schemas initialized successfully.")

init_db()

# Password Hashing Helpers
def hash_password(password):
    salt = os.urandom(16).hex()
    hashed = hashlib.sha256((password + salt).encode('utf-8')).hexdigest()
    return f"{salt}:{hashed}"

def check_password(hashed_password_string, user_input_password):
    try:
        salt, hashed = hashed_password_string.split(':')
        test_hashed = hashlib.sha256((user_input_password + salt).encode('utf-8')).hexdigest()
        return hmac.compare_digest(test_hashed, hashed)
    except Exception:
        return False

# JWT Helpers
def sign_token(user_id, email):
    payload = {
        'id': user_id,
        'email': email,
        'exp': datetime.datetime.utcnow() + datetime.timedelta(hours=24)
    }
    return jwt.encode(payload, JWT_SECRET, algorithm='HS256')

def decode_token(token):
    try:
        return jwt.decode(token, JWT_SECRET, algorithms=['HS256'])
    except Exception:
        return None

# Auth Middleware Decorator
def verify_token(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = None
        auth_header = request.headers.get('Authorization')
        if auth_header and auth_header.startswith('Bearer '):
            token = auth_header.split(' ')[1]
        
        if not token:
            return jsonify({'error': 'No token provided'}), 401
        
        decoded = decode_token(token)
        if not decoded:
            return jsonify({'error': 'Invalid token'}), 401
        
        request.user = decoded
        return f(*args, **kwargs)
    return decorated

# ==================== Veloce API Routes ====================

@app.route("/api/signup", methods=["POST"])
def signup():
    data = request.json or {}
    name = data.get("name")
    email = data.get("email")
    password = data.get("password")
    income = data.get("monthly_income", 50000.0)
    
    print(f"Signup request for: {name} ({email})")
    
    if not name or not email or not password:
        return jsonify({"error": "All fields are required"}), 400
        
    conn = get_db()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT * FROM users WHERE email = ?", (email,))
        if cursor.fetchone():
            conn.close()
            return jsonify({"error": "User already exists"}), 400
            
        hashed_password = hash_password(password)
        cursor.execute(
            "INSERT INTO users (name, email, password, monthly_income) VALUES (?, ?, ?, ?)",
            (name, email, hashed_password, float(income))
        )
        conn.commit()
        conn.close()
        return jsonify({"message": "Account created successfully"}), 201
    except Exception as e:
        conn.close()
        print(f"Signup error: {e}")
        return jsonify({"error": "Server error"}), 500

@app.route("/api/login", methods=["POST"])
def login():
    data = request.json or {}
    email = data.get("email")
    password = data.get("password")
    
    if not email or not password:
        return jsonify({"error": "Email and password are required"}), 400
        
    conn = get_db()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT * FROM users WHERE email = ?", (email,))
        user = cursor.fetchone()
        conn.close()
        
        if not user:
            return jsonify({"error": "Invalid email or password"}), 401
            
        if not check_password(user["password"], password):
            return jsonify({"error": "Invalid email or password"}), 401
            
        token = sign_token(user["id"], user["email"])
        return jsonify({
            "token": token,
            "name": user["name"],
            "income": user["monthly_income"],
            "message": "Login successful"
        })
    except Exception as e:
        print(f"Login error: {e}")
        return jsonify({"error": "Server error"}), 500

@app.route("/api/expenses", methods=["GET"])
@verify_token
def get_expenses():
    user_id = request.user.get("id")
    conn = get_db()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT * FROM expenses WHERE user_id = ? ORDER BY date DESC", (user_id,))
        rows = cursor.fetchall()
        conn.close()
        return jsonify([dict(row) for row in rows])
    except Exception as e:
        conn.close()
        return jsonify({"error": "Could not fetch expenses"}), 500

@app.route("/api/expenses", methods=["POST"])
@verify_token
def add_expense():
    user_id = request.user.get("id")
    data = request.json or {}
    merchant = data.get("merchant")
    amount = float(data.get("amount", 0))
    category = data.get("category")
    date_str = data.get("date") # Expected ISO 8601, e.g., '2026-05-23T10:45:00.000Z'
    
    if not merchant or amount <= 0 or not category:
        return jsonify({"error": "Merchant, positive amount, and category are required"}), 400
        
    if not date_str:
        date_str = datetime.datetime.utcnow().isoformat() + "Z"
        
    conn = get_db()
    cursor = conn.cursor()
    
    is_anomaly = 0
    anomaly_reason = None
    
    try:
        # Check 1: Sudden Huge Payment (> 3x historical average expense amount)
        cursor.execute("SELECT AVG(amount) FROM expenses WHERE user_id = ?", (user_id,))
        avg_row = cursor.fetchone()
        avg_spend = avg_row[0] if avg_row and avg_row[0] else None
        
        if avg_spend and amount > (3 * avg_spend):
            is_anomaly = 1
            anomaly_reason = f"Sudden large transaction: ₹{amount:.2f} is more than 3x your average spending of ₹{avg_spend:.2f}."
        elif amount > 10000.0:  # Flat safety limit for high transactions in demo
            is_anomaly = 1
            anomaly_reason = f"High-value charge: ₹{amount:.2f} exceeds standard single-transaction alert threshold."
            
        # Check 2: Unusual Category Amount (> 2.5x category average)
        if not is_anomaly:
            cursor.execute("SELECT AVG(amount) FROM expenses WHERE user_id = ? AND category = ?", (user_id, category))
            cat_row = cursor.fetchone()
            cat_avg = cat_row[0] if cat_row and cat_row[0] else None
            if cat_avg and amount > (2.5 * cat_avg):
                is_anomaly = 1
                anomaly_reason = f"Unusual category spending: ₹{amount:.2f} is significantly higher than your average for {category} (₹{cat_avg:.2f})."
                
        # Check 3: Velocity Check (Multiple rapid transactions within 2 minutes)
        if not is_anomaly:
            cursor.execute("SELECT date FROM expenses WHERE user_id = ? ORDER BY date DESC LIMIT 1", (user_id,))
            last_exp = cursor.fetchone()
            if last_exp:
                try:
                    # Parse timestamp cleanly, stripping trailing 'Z' if present
                    last_time = datetime.datetime.fromisoformat(last_exp[0].replace("Z", ""))
                    current_time = datetime.datetime.fromisoformat(date_str.replace("Z", ""))
                    time_diff = (current_time - last_time).total_seconds()
                    # 120 seconds = 2 minutes
                    if 0 <= time_diff <= 120:
                        is_anomaly = 1
                        anomaly_reason = "Rapid card transactions: Multiple purchases logged within 2 minutes."
                except Exception as parse_err:
                    print(f"Time parsing error during anomaly velocity check: {parse_err}")

        # Insert new expense
        cursor.execute(
            """INSERT INTO expenses (user_id, merchant, amount, category, date, is_anomaly, anomaly_reason)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (user_id, merchant, amount, category, date_str, is_anomaly, anomaly_reason)
        )
        conn.commit()
        
        # Retrieve the inserted expense
        expense_id = cursor.lastrowid
        cursor.execute("SELECT * FROM expenses WHERE id = ?", (expense_id,))
        inserted_row = cursor.fetchone()
        conn.close()
        
        return jsonify({
            "message": "Expense logged successfully",
            "expense": dict(inserted_row),
            "is_anomaly": bool(is_anomaly),
            "anomaly_reason": anomaly_reason
        }), 201
        
    except Exception as e:
        conn.close()
        print(f"Add expense error: {e}")
        return jsonify({"error": "Failed to log expense"}), 500

@app.route("/api/expenses/<expense_id>", methods=["DELETE"])
@verify_token
def delete_expense(expense_id):
    user_id = request.user.get("id")
    conn = get_db()
    cursor = conn.cursor()
    try:
        cursor.execute("DELETE FROM expenses WHERE id = ? AND user_id = ?", (expense_id, user_id))
        conn.commit()
        changes = cursor.rowcount
        conn.close()
        
        if changes == 0:
            return jsonify({"error": "Expense not found"}), 404
            
        return jsonify({"message": "Expense deleted successfully"})
    except Exception as e:
        conn.close()
        return jsonify({"error": "Server error"}), 500

@app.route("/api/budgets", methods=["GET"])
@verify_token
def get_budgets():
    user_id = request.user.get("id")
    conn = get_db()
    cursor = conn.cursor()
    try:
        # Retrieve active budgets
        cursor.execute("SELECT * FROM budgets WHERE user_id = ?", (user_id,))
        budgets_rows = cursor.fetchall()
        budgets_map = {row["category"]: row["limit_amount"] for row in budgets_rows}
        
        # Calculate current spent amounts per category for the current month
        now = datetime.datetime.utcnow()
        start_of_month = datetime.datetime(now.year, now.month, 1).isoformat()
        
        cursor.execute(
            "SELECT category, SUM(amount) as spent FROM expenses WHERE user_id = ? AND date >= ? GROUP BY category",
            (user_id, start_of_month)
        )
        spent_rows = cursor.fetchall()
        spent_map = {row["category"]: row["spent"] for row in spent_rows}
        
        # Combine maps
        categories = ["Food", "Transport", "Shopping", "Entertainment", "Utilities", "Others"]
        result = []
        for cat in categories:
            limit = budgets_map.get(cat, 0.0) # 0 means not set
            spent = spent_map.get(cat, 0.0)
            result.append({
                "category": cat,
                "limit_amount": limit,
                "spent": spent,
                "percentage": round((spent / limit * 100), 1) if limit > 0 else 0
            })
            
        conn.close()
        return jsonify(result)
    except Exception as e:
        conn.close()
        print(f"Get budgets error: {e}")
        return jsonify({"error": "Could not fetch budgets"}), 500

@app.route("/api/budgets", methods=["POST"])
@verify_token
def set_budget():
    user_id = request.user.get("id")
    data = request.json or {}
    category = data.get("category")
    limit_amount = float(data.get("limit_amount", 0))
    
    if not category or limit_amount <= 0:
        return jsonify({"error": "Category and a positive limit amount are required"}), 400
        
    conn = get_db()
    cursor = conn.cursor()
    try:
        cursor.execute(
            """INSERT INTO budgets (user_id, category, limit_amount)
               VALUES (?, ?, ?)
               ON CONFLICT(user_id, category) DO UPDATE SET limit_amount = excluded.limit_amount""",
            (user_id, category, limit_amount)
        )
        conn.commit()
        conn.close()
        return jsonify({"message": f"Budget for {category} set to ₹{limit_amount:.2f}"})
    except Exception as e:
        conn.close()
        print(f"Set budget error: {e}")
        return jsonify({"error": "Failed to set budget"}), 500

@app.route("/api/predictions", methods=["GET"])
@verify_token
def get_predictions():
    user_id = request.user.get("id")
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        # Retrieve user profile for monthly income
        cursor.execute("SELECT monthly_income FROM users WHERE id = ?", (user_id,))
        user_row = cursor.fetchone()
        monthly_income = user_row["monthly_income"] if user_row else 50000.0
        
        now = datetime.datetime.utcnow()
        year = now.year
        month = now.month
        day = now.day
        
        days_in_month = calendar.monthrange(year, month)[1]
        
        start_of_month = datetime.datetime(year, month, 1).isoformat()
        
        # Calculate current month's total expenditure
        cursor.execute(
            "SELECT SUM(amount) FROM expenses WHERE user_id = ? AND date >= ?",
            (user_id, start_of_month)
        )
        total_row = cursor.fetchone()
        spent_so_far = total_row[0] if total_row and total_row[0] else 0.0
        
        # Calculate daily spending average in this month
        days_elapsed = day
        daily_average = spent_so_far / days_elapsed if days_elapsed > 0 else 0.0
        
        # Extrapolate End-Of-Month Spending
        predicted_eom_expenses = daily_average * days_in_month
        predicted_eom_balance = max(0.0, monthly_income - predicted_eom_expenses)
        expected_savings = predicted_eom_balance
        
        # Calculate Overspending Risk/Probability
        # Get all budgets
        cursor.execute("SELECT category, limit_amount FROM budgets WHERE user_id = ?", (user_id,))
        budgets_rows = cursor.fetchall()
        budgets_map = {row["category"]: row["limit_amount"] for row in budgets_rows}
        
        # Get category spend
        cursor.execute(
            "SELECT category, SUM(amount) FROM expenses WHERE user_id = ? AND date >= ? GROUP BY category",
            (user_id, start_of_month)
        )
        cat_spent = cursor.fetchall()
        cat_spent_map = {row[0]: row[1] for row in cat_spent}
        
        total_overspending_percentage = 0.0
        active_budgets_count = len(budgets_map)
        
        if active_budgets_count > 0:
            total_ratio = 0.0
            for cat, limit in budgets_map.items():
                spent = cat_spent_map.get(cat, 0.0)
                # Extrapolate category spending
                projected_cat_spend = (spent / days_elapsed) * days_in_month if days_elapsed > 0 else 0.0
                ratio = projected_cat_spend / limit
                total_ratio += min(1.5, ratio) # cap extreme ratios
            
            avg_ratio = total_ratio / active_budgets_count
            if avg_ratio >= 1.0:
                total_overspending_percentage = 90.0 + (avg_ratio - 1.0) * 20.0
            else:
                total_overspending_percentage = avg_ratio * 90.0
                
            total_overspending_percentage = max(0.0, min(100.0, total_overspending_percentage))
        else:
            # If no budgets set, base risk on simple spending-to-income ratio
            ratio = predicted_eom_expenses / monthly_income if monthly_income > 0 else 0
            total_overspending_percentage = min(100.0, ratio * 100.0)
            
        # Predict Future Bills (Mock list based on standard user patterns)
        future_bills = [
            {"service": "Broadband Fiber Bill", "date": "In 3 days", "amount": 899.0, "category": "Utilities"},
            {"service": "Netflix UHD Family Plan", "date": "In 7 days", "amount": 649.0, "category": "Entertainment"},
            {"service": "Electricity Grid Charge", "date": "In 11 days", "amount": 2850.0, "category": "Utilities"}
        ]
        
        # Generate SVG line chart coordinate points
        # Historic points (1 to day)
        # Forecast points (day to days_in_month)
        historic_chart_data = []
        forecast_chart_data = []
        
        # Pull expenses per day
        cursor.execute(
            """SELECT STRFTIME('%d', date) as exp_day, SUM(amount) 
               FROM expenses 
               WHERE user_id = ? AND date >= ? 
               GROUP BY exp_day""",
            (user_id, start_of_month)
        )
        day_spends = {int(row[0]): row[1] for row in cursor.fetchall()}
        
        cumulative_spent = 0.0
        for d in range(1, day + 1):
            cumulative_spent += day_spends.get(d, 0.0)
            historic_chart_data.append({"day": d, "amount": cumulative_spent})
            
        # Extrapolate forecast line from today to end of month
        predicted_cumulative = cumulative_spent
        # Initialize forecast line with the last historic point to ensure continuity
        forecast_chart_data.append({"day": day, "amount": predicted_cumulative})
        
        for d in range(day + 1, days_in_month + 1):
            predicted_cumulative += daily_average
            forecast_chart_data.append({"day": d, "amount": predicted_cumulative})
            
        conn.close()
        
        return jsonify({
            "monthly_income": monthly_income,
            "spent_so_far": spent_so_far,
            "predicted_eom_expenses": round(predicted_eom_expenses, 2),
            "predicted_eom_balance": round(predicted_eom_balance, 2),
            "expected_savings": round(expected_savings, 2),
            "overspending_probability": round(total_overspending_percentage, 1),
            "future_bills": future_bills,
            "historic_chart": historic_chart_data,
            "forecast_chart": forecast_chart_data
        })
        
    except Exception as e:
        if conn:
            conn.close()
        print(f"Analytics error: {e}")
        return jsonify({"error": "Analytics calculations failed"}), 500

@app.route("/api/download-audit", methods=["GET"])
@verify_token
def download_audit():
    user_id = request.user.get("id")
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        # Retrieve user profile
        cursor.execute("SELECT name, email, monthly_income FROM users WHERE id = ?", (user_id,))
        user_row = cursor.fetchone()
        if not user_row:
            conn.close()
            return jsonify({"error": "User not found"}), 404
            
        user_name = user_row["name"]
        user_email = user_row["email"]
        income = user_row["monthly_income"]
        
        # Get all expenses for current month
        now = datetime.datetime.utcnow()
        start_of_month = datetime.datetime(now.year, now.month, 1).isoformat()
        cursor.execute(
            "SELECT * FROM expenses WHERE user_id = ? AND date >= ? ORDER BY date DESC",
            (user_id, start_of_month)
        )
        expenses_rows = cursor.fetchall()
        expenses_list = [dict(row) for row in expenses_rows]
        
        # Calculate sum
        total_spent = sum(item["amount"] for item in expenses_list)
        projected_savings = max(0.0, income - total_spent)
        
        # Get category budgets vs spending
        cursor.execute("SELECT * FROM budgets WHERE user_id = ?", (user_id,))
        budgets_rows = cursor.fetchall()
        budgets_map = {row["category"]: row["limit_amount"] for row in budgets_rows}
        
        categories = ["Food", "Transport", "Shopping", "Entertainment", "Utilities", "Others"]
        budget_compliance_data = []
        for cat in categories:
            limit = budgets_map.get(cat, 0.0)
            spent = sum(item["amount"] for item in expenses_list if item["category"] == cat)
            status = "Compliant"
            if limit > 0 and spent > limit:
                status = "OVER BUDGET"
            elif limit == 0:
                status = "No Cap Set"
            budget_compliance_data.append({
                "category": cat,
                "limit": limit,
                "spent": spent,
                "status": status
            })
            
        # Get flagged anomaly transactions
        anomalies_list = [item for item in expenses_list if item["is_anomaly"] == 1]
        
        conn.close()
        
        # Generate the ReportLab PDF
        file_path = os.path.join(BASE_DIR, 'backend', f'audit_{user_id}.pdf')
        os.makedirs(os.path.dirname(file_path), exist_ok=True)
        
        doc = SimpleDocTemplate(
            file_path, 
            pagesize=letter, 
            rightMargin=40, 
            leftMargin=40, 
            topMargin=40, 
            bottomMargin=40
        )
        story = []
        styles = getSampleStyleSheet()
        
        # Styling Tokens
        title_style = ParagraphStyle(
            'AuditTitle',
            parent=styles['Heading1'],
            fontSize=24,
            leading=28,
            textColor=colors.HexColor('#2563eb'), # Minimalist Blue
            alignment=1, # Center
            spaceAfter=5
        )
        
        sub_title_style = ParagraphStyle(
            'AuditSub',
            parent=styles['Normal'],
            fontSize=10,
            leading=14,
            textColor=colors.HexColor('#6B7280'),
            alignment=1,
            spaceAfter=25
        )
        
        h2_style = ParagraphStyle(
            'AuditHeader2',
            parent=styles['Heading2'],
            fontSize=14,
            leading=18,
            textColor=colors.HexColor('#1F2937'),
            spaceBefore=15,
            spaceAfter=10,
            keepWithNext=True
        )
        
        text_style = ParagraphStyle(
            'AuditBody',
            parent=styles['Normal'],
            fontSize=9,
            leading=13,
            textColor=colors.HexColor('#374151')
        )
        
        bold_text_style = ParagraphStyle(
            'AuditBodyBold',
            parent=text_style,
            fontName='Helvetica-Bold'
        )
        
        badge_compliant = ParagraphStyle(
            'BadgeCompliant',
            parent=text_style,
            fontName='Helvetica-Bold',
            textColor=colors.HexColor('#10B981') # Emerald green
        )
        
        badge_over = ParagraphStyle(
            'BadgeOver',
            parent=text_style,
            fontName='Helvetica-Bold',
            textColor=colors.HexColor('#EF4444') # Red warning
        )
        
        # PDF Document Header
        story.append(Paragraph("SimpleSpend Expense Audit", title_style))
        story.append(Paragraph(f"Monthly Expense & Budget Report — {now.strftime('%B %Y')}", sub_title_style))
        
        # Overview Cards Grid
        story.append(Paragraph("Account Audit Summary", h2_style))
        summary_grid = [
            [
                Paragraph("<b>Audited User Name:</b>", text_style), Paragraph(safe_xml(user_name), text_style),
                Paragraph("<b>Audit Date:</b>", text_style), Paragraph(now.strftime("%B %d, %Y"), text_style)
            ],
            [
                Paragraph("<b>User Account Email:</b>", text_style), Paragraph(safe_xml(user_email), text_style),
                Paragraph("<b>Declared Income:</b>", text_style), Paragraph(f"₹{income:,.2f}", text_style)
            ],
            [
                Paragraph("<b>Month-to-Date Spend:</b>", text_style), Paragraph(f"₹{total_spent:,.2f}", text_style),
                Paragraph("<b>Unspent Surplus:</b>", text_style), Paragraph(f"₹{projected_savings:,.2f}", text_style)
            ]
        ]
        t_summary = Table(summary_grid, colWidths=[120, 140, 110, 150])
        t_summary.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,-1), colors.HexColor('#F9FAFB')),
            ('ALIGN', (0,0), (-1,-1), 'LEFT'),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
            ('BOTTOMPADDING', (0,0), (-1,-1), 8),
            ('TOPPADDING', (0,0), (-1,-1), 8),
            ('INNERGRID', (0,0), (-1,-1), 0.5, colors.HexColor('#E5E7EB')),
            ('BOX', (0,0), (-1,-1), 1, colors.HexColor('#D1D5DB')),
        ]))
        story.append(t_summary)
        story.append(Spacer(1, 20))
        
        # Budget Compliance Tracker Section
        story.append(Paragraph("Monthly Category Budget Compliance", h2_style))
        budget_table_headers = [
            Paragraph("<b>Category</b>", bold_text_style),
            Paragraph("<b>Budget Limit</b>", bold_text_style),
            Paragraph("<b>Actual Spend</b>", bold_text_style),
            Paragraph("<b>Audit Status</b>", bold_text_style)
        ]
        budget_table_data = [budget_table_headers]
        for item in budget_compliance_data:
            limit_lbl = f"₹{item['limit']:,.2f}" if item['limit'] > 0 else "No Limit Set"
            status_p = Paragraph(item['status'], badge_compliant if "Compliant" in item['status'] or "No Cap" in item['status'] else badge_over)
            budget_table_data.append([
                Paragraph(item['category'], text_style),
                Paragraph(limit_lbl, text_style),
                Paragraph(f"₹{item['spent']:,.2f}", text_style),
                status_p
            ])
            
        t_compliance = Table(budget_table_data, colWidths=[130, 130, 130, 130])
        t_compliance.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#EEF2F6')),
            ('ALIGN', (0,0), (-1,-1), 'LEFT'),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
            ('BOTTOMPADDING', (0,0), (-1,-1), 6),
            ('TOPPADDING', (0,0), (-1,-1), 6),
            ('LINEBELOW', (0,0), (-1,-1), 0.5, colors.HexColor('#E5E7EB')),
            ('BOX', (0,0), (-1,-1), 1, colors.HexColor('#CBD5E1')),
        ]))
        story.append(t_compliance)
        story.append(Spacer(1, 20))
        
        # Security Anomaly Detection Panel
        story.append(Paragraph("Flagged Security & Anomaly Logs", h2_style))
        if len(anomalies_list) > 0:
            anomaly_headers = [
                Paragraph("<b>Merchant</b>", bold_text_style),
                Paragraph("<b>Amount</b>", bold_text_style),
                Paragraph("<b>Date Logged</b>", bold_text_style),
                Paragraph("<b>Suspicion Log Reason</b>", bold_text_style)
            ]
            anomaly_table_data = [anomaly_headers]
            for item in anomalies_list:
                try:
                    formatted_dt = datetime.datetime.fromisoformat(item["date"].replace("Z", "")).strftime("%b %d, %H:%M")
                except Exception:
                    formatted_dt = item["date"]
                anomaly_table_data.append([
                    Paragraph(safe_xml(item['merchant']), text_style),
                    Paragraph(f"₹{item['amount']:,.2f}", badge_over),
                    Paragraph(safe_xml(formatted_dt), text_style),
                    Paragraph(safe_xml(item['anomaly_reason'] or "Unknown anomaly flags raised."), text_style)
                ])
                
            t_anomaly = Table(anomaly_table_data, colWidths=[100, 70, 90, 260])
            t_anomaly.setStyle(TableStyle([
                ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#FEF2F2')), # Soft red
                ('ALIGN', (0,0), (-1,-1), 'LEFT'),
                ('VALIGN', (0,0), (-1,-1), 'TOP'),
                ('BOTTOMPADDING', (0,0), (-1,-1), 8),
                ('TOPPADDING', (0,0), (-1,-1), 8),
                ('LINEBELOW', (0,0), (-1,-1), 0.5, colors.HexColor('#FCA5A5')),
                ('BOX', (0,0), (-1,-1), 1, colors.HexColor('#F87171')),
            ]))
            story.append(t_anomaly)
        else:
            story.append(Paragraph("✓ <b>All Clear:</b> No suspicious transaction activity or anomalies detected for this monthly cycle.", badge_compliant))
            
        story.append(Spacer(1, 20))
        
        # Itemized Transaction History
        story.append(Paragraph("Itemized Spending Ledger", h2_style))
        ledger_headers = [
            Paragraph("<b>Date</b>", bold_text_style),
            Paragraph("<b>Merchant</b>", bold_text_style),
            Paragraph("<b>Category</b>", bold_text_style),
            Paragraph("<b>Amount</b>", bold_text_style)
        ]
        ledger_table_data = [ledger_headers]
        for item in expenses_list[:40]: # cap listing count in PDF limit
            try:
                formatted_dt = datetime.datetime.fromisoformat(item["date"].replace("Z", "")).strftime("%b %d, %Y")
            except Exception:
                formatted_dt = item["date"]
            ledger_table_data.append([
                Paragraph(safe_xml(formatted_dt), text_style),
                Paragraph(safe_xml(item['merchant']), text_style),
                Paragraph(safe_xml(item['category']), text_style),
                Paragraph(f"₹{item['amount']:,.2f}", text_style)
            ])
            
        t_ledger = Table(ledger_table_data, colWidths=[120, 160, 120, 120])
        t_ledger.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#F8FAFC')),
            ('ALIGN', (0,0), (-1,-1), 'LEFT'),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
            ('BOTTOMPADDING', (0,0), (-1,-1), 5),
            ('TOPPADDING', (0,0), (-1,-1), 5),
            ('LINEBELOW', (0,0), (-1,-1), 0.5, colors.HexColor('#E2E8F0')),
            ('BOX', (0,0), (-1,-1), 1, colors.HexColor('#E2E8F0')),
        ]))
        story.append(t_ledger)
        
        doc.build(story)
        
        return send_file(
            file_path,
            as_attachment=True,
            download_name=f"SimpleSpend_Monthly_Report_{now.strftime('%b_%Y')}.pdf",
            mimetype="application/pdf"
        )
        
    except Exception as e:
        print(f"PDF download error: {e}")
        return jsonify({"error": "Failed to compile financial audit document"}), 500

# ==================== Static File Routes ====================

@app.route('/')
def serve_index():
    return send_from_directory('public', 'index.html')

@app.route('/<path:filename>')
def serve_public(filename):
    return send_from_directory('public', filename)

if __name__ == "__main__":
    PORT = 8080
    print(f"Starting SimpleSpend Minimalist Server on http://localhost:{PORT}")
    app.run(host="0.0.0.0", port=PORT, debug=True)
