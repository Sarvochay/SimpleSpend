# 🌸 SimpleSpend — Easy, Smart Expense & Savings Command Center

**SimpleSpend** is a premium, minimalist personal finance tracker built with an ultra-legible, modern **Rose & Charcoal Dark Theme**. It integrates dynamic database management, real-time category budgets, AI spending predictions, automated transaction anomaly scanning, a GitHub-style activity tracker, and beautiful professional PDF reports.

Designed for users who want complete visual clarity and control over their finances, **SimpleSpend** features a clean three-tab interface optimized for both desktop and mobile layouts.

---

## ✨ Features

### 1. 📂 Core Ledger & Budgets (Overview & Expenses)
*   **Real-time Analytics Cards**: Track your *Total Spent*, *Expected Monthly Expenses*, *Overspending Risk*, and *Projected Savings* at a glance.
*   **Dynamic Ledger**: Add, view, and delete transactions instantly. Categories are represented by sleek, color-coded badges. Filter by clicking category pills with smooth visual transitions.
*   **Smart Budgets**: Establish limits for standard categories (Food, Transport, Shopping, Entertainment, Utilities, and Others). The budget indicators glow green under normal usage, transition to amber when past 70%, and pulse in warning red when exceeding 90%.

### 2. 📊 Forecasting & Calendars (Charts & Forecasts)
*   **AI Spending Forecast Chart**: A stunning custom vector chart displaying your historic daily spending trajectory (solid gradient line) and extending it dynamically to forecast your end-of-month final expenses (dashed prediction line).
*   **Daily Tracker Heatmap**: A GitHub-style contribution calendar mapping the past 120 days of activity. Hover over any cell to see detailed daily spending levels. Green cells highlight **₹0 spend days (Saving Streaks! 🔥)**.

### 3. 🎯 Tools & Projections (Tools & Calculator)
*   **Mock Receipt Scanner**: Drag and drop any image onto the active scanner zone. A custom green laser sweeps over the card with smooth keyframe animations, parses mock item details, and pre-populates the ledger form.
*   **Wealth Growth Simulator**: Slide your daily savings goal from ₹0 to ₹1,000/day to view compounding returns for 1-Year (8% APY) and 5-Year (12% APY) horizons. Receive dynamic index, mutual fund, and savings recommendation cards based on your savings tier.

### 4. 📄 One-Click Audit PDF
*   Generate and download a comprehensive professional PDF Monthly Statement with custom ReportLab templates. Includes a formatted budget compliance audit, transaction anomaly logs, and a clean itemized ledger.

---

## 🛠️ Architecture & Tech Stack

*   **Backend**: Python / Flask. Extremely fast, lightweight, and robust.
*   **Database**: SQLite. Fresh database is initialized locally automatically upon startup.
*   **Frontend**: Vanilla HTML5, premium custom CSS3 styles, and modern ES6 JS. Responsive design optimized for both desktop and mobile viewports.
*   **PDF Compiler**: ReportLab (Python) with built-in HTML/XML sanitization for safe compiling.

---

## 🚀 Getting Started

### Prerequisites
Make sure you have **Python 3.10+** installed.

### 1. Install Dependencies
```bash
pip install flask flask-cors PyJWT reportlab
```

### 2. Start the Server
Navigate to the root directory and execute the application runner:
```bash
python run_app.py
```
The application will launch on **http://localhost:8080**.

### 3. Access the Dashboard
Open your browser and navigate to **[http://localhost:8080](http://localhost:8080)** to start logging, budgeting, and planning.

---

## 🔒 Security & AI Anomaly Checks
SimpleSpend is equipped with automated checks that run instantly when logging new expenses:
1.  **Sudden Large Charge**: Flags single transactions that are 3x higher than your historical average.
2.  **Unusual Category Spend**: Detects transactions that deviate significantly from standard category averages.
3.  **Velocity Fraud Check**: Raises alerts when multiple card purchases are logged within a rapid 2-minute window.
