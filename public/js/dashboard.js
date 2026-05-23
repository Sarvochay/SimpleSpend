document.addEventListener('DOMContentLoaded', () => {
    // 1. Session Protection Check
    const token = localStorage.getItem('token');
    if (!token) {
        window.location.href = 'index.html';
        return;
    }

    // Set User Profile Greeting
    const userName = localStorage.getItem('userName') || 'User';
    document.getElementById('userNameBadge').innerHTML = `<i class="fa-regular fa-user"></i> Welcome, ${userName}`;

    // Standard Variables
    let allExpenses = [];
    let currentCategoryFilter = 'All';

    // Tab Switching Controller Logic
    const tabButtons = document.querySelectorAll('.tab-bar .tab-btn');
    const tabContents = document.querySelectorAll('.tab-content');

    tabButtons.forEach(btn => {
        btn.addEventListener('click', () => {
            const targetTab = btn.getAttribute('data-tab');

            tabButtons.forEach(b => b.classList.remove('active'));
            btn.classList.add('active');

            tabContents.forEach(content => {
                content.classList.remove('active');
                if (content.id === targetTab) {
                    content.classList.add('active');
                }
            });

            if (targetTab === 'tab-analytics') {
                refreshDashboard();
            }
        });
    });

    // 2. Element Selectors & Event Handlers
    const logoutBtn = document.getElementById('logoutBtn');
    const downloadPdfBtn = document.getElementById('downloadPdfBtn');
    const addExpenseBtn = document.getElementById('addExpenseBtn');
    const setBudgetsBtn = document.getElementById('setBudgetsBtn');
    
    const expenseModal = document.getElementById('expenseModal');
    const closeExpenseModal = document.getElementById('closeExpenseModal');
    const budgetModal = document.getElementById('budgetModal');
    const closeBudgetModal = document.getElementById('closeBudgetModal');
    
    const expenseForm = document.getElementById('expenseForm');
    const budgetForm = document.getElementById('budgetForm');
    
    const dropZone = document.getElementById('dropZone');
    const scannerFile = document.getElementById('scannerFile');
    const scanOverlay = document.getElementById('scanOverlay');
    
    const savingsSlider = document.getElementById('savingsSlider');

    // Logout
    logoutBtn.addEventListener('click', () => {
        localStorage.clear();
        window.location.href = 'index.html';
    });

    // Download PDF Report
    downloadPdfBtn.addEventListener('click', () => {
        const token = localStorage.getItem('token');
        const a = document.createElement('a');
        a.href = `${window.API_BASE_URL}/api/download-audit`;
        
        fetch(a.href, {
            headers: { 'Authorization': `Bearer ${token}` }
        })
        .then(response => {
            if (!response.ok) {
                throw new Error("Failed to download PDF");
            }
            return response.blob();
        })
        .then(blob => {
            const url = window.URL.createObjectURL(blob);
            const downloadLink = document.createElement('a');
            downloadLink.href = url;
            downloadLink.download = `SimpleSpend_Monthly_Report.pdf`;
            document.body.appendChild(downloadLink);
            downloadLink.click();
            window.URL.revokeObjectURL(url);
            downloadLink.remove();
        })
        .catch(err => {
            console.error(err);
            alert("Error generating your report. Check if the server is active.");
        });
    });

    // Modal Triggers
    addExpenseBtn.addEventListener('click', () => {
        // Set date to current timezone local datetime string for input field
        const localNow = new Date();
        const offset = localNow.getTimezoneOffset() * 60000;
        const localISOTime = (new Date(localNow - offset)).toISOString().slice(0, 16);
        document.getElementById('expDate').value = localISOTime;
        
        expenseModal.style.display = 'flex';
    });
    closeExpenseModal.addEventListener('click', () => expenseModal.style.display = 'none');
    
    setBudgetsBtn.addEventListener('click', () => budgetModal.style.display = 'flex');
    closeBudgetModal.addEventListener('click', () => budgetModal.style.display = 'none');

    // Close modals on clicking outside content
    window.addEventListener('click', (e) => {
        if (e.target === expenseModal) expenseModal.style.display = 'none';
        if (e.target === budgetModal) budgetModal.style.display = 'none';
    });

    // 3. Category Filter Chips Clicking
    document.querySelectorAll('#categoryFilterBar .filter-chip').forEach(chip => {
        chip.addEventListener('click', (e) => {
            document.querySelectorAll('#categoryFilterBar .filter-chip').forEach(c => c.classList.remove('active'));
            e.target.classList.add('active');
            currentCategoryFilter = e.target.getAttribute('data-category');
            renderLedgerTable();
        });
    });

    // 4. Expense Logging Form Submit
    expenseForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        const merchant = document.getElementById('expMerchant').value;
        const amount = document.getElementById('expAmount').value;
        const category = document.getElementById('expCategory').value;
        const dateInput = document.getElementById('expDate').value;
        
        // Convert to ISO string with 'Z' UTC suffix
        const dateStr = new Date(dateInput).toISOString();

        try {
            const response = await fetch(`${window.API_BASE_URL}/api/expenses`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'Authorization': `Bearer ${localStorage.getItem('token')}`
                },
                body: JSON.stringify({ merchant, amount, category, date: dateStr })
            });

            const data = await response.json();
            if (response.ok) {
                expenseModal.style.display = 'none';
                expenseForm.reset();
                
                // If the expense has anomaly triggers, show alert immediately
                if (data.is_anomaly) {
                    showAnomalyAlert(data.anomaly_reason);
                }
                
                // Refresh dashboard counters and lists
                refreshDashboard();
            } else {
                alert(data.error || 'Failed to record expense.');
            }
        } catch (err) {
            alert('Server error logging expense.');
        }
    });

    // 5. Budget Config Form Submit
    budgetForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        const category = document.getElementById('budCategory').value;
        const limit_amount = document.getElementById('budLimit').value;

        try {
            const response = await fetch(`${window.API_BASE_URL}/api/budgets`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'Authorization': `Bearer ${localStorage.getItem('token')}`
                },
                body: JSON.stringify({ category, limit_amount })
            });

            if (response.ok) {
                budgetModal.style.display = 'none';
                budgetForm.reset();
                refreshDashboard();
            } else {
                const data = await response.json();
                alert(data.error || 'Failed to adjust budgets.');
            }
        } catch (err) {
            alert('Server error adjusting budgets.');
        }
    });

    // 6. Mock Receipt drag & drop upload scanner logic
    dropZone.addEventListener('click', () => scannerFile.click());
    dropZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        dropZone.style.borderColor = 'var(--color-success)';
    });
    dropZone.addEventListener('dragleave', () => {
        dropZone.style.borderColor = 'rgba(139, 92, 246, 0.3)';
    });
    dropZone.addEventListener('drop', (e) => {
        e.preventDefault();
        dropZone.style.borderColor = 'rgba(139, 92, 246, 0.3)';
        if (e.dataTransfer.files.length > 0) {
            handleScannerAnalysis(e.dataTransfer.files[0]);
        }
    });
    scannerFile.addEventListener('change', (e) => {
        if (e.target.files.length > 0) {
            handleScannerAnalysis(e.target.files[0]);
        }
    });

    function handleScannerAnalysis(file) {
        // Toggle neon scanning animation active
        dropZone.classList.add('scanner-active');
        scanOverlay.style.display = 'block';

        // Mock list of popular billing details
        const mockReceipts = [
            { merchant: "Google Cloud Console", amount: 15450.00, category: "Utilities" },
            { merchant: "Zara Fashion Retail", amount: 4890.00, category: "Shopping" },
            { merchant: "Uber Premium Rides", amount: 840.00, category: "Transport" },
            { merchant: "Starbucks Roastery Cafe", amount: 460.00, category: "Food" },
            { merchant: "Cinepolis IMAX Tickets", amount: 1250.00, category: "Entertainment" },
            { merchant: "Microsoft Copilot Subscription", amount: 1620.00, category: "Others" }
        ];

        // Random select
        const mockMatch = mockReceipts[Math.floor(Math.random() * mockReceipts.length)];

        // Run mock OCR delay (2.5 seconds)
        setTimeout(() => {
            dropZone.classList.remove('scanner-active');
            scanOverlay.style.display = 'none';

            // Auto-populate Log Expense Modal with extracted receipt details
            document.getElementById('expMerchant').value = mockMatch.merchant;
            document.getElementById('expAmount').value = mockMatch.amount;
            document.getElementById('expCategory').value = mockMatch.category;
            
            // Set date to local current time
            const localNow = new Date();
            const offset = localNow.getTimezoneOffset() * 60000;
            const localISOTime = (new Date(localNow - offset)).toISOString().slice(0, 16);
            document.getElementById('expDate').value = localISOTime;

            // Trigger log expense modal to open with populated values
            expenseModal.style.display = 'flex';
        }, 2200);
    }

    // 7. Interactive Compound Wealth Growth Simulator logic
    savingsSlider.addEventListener('input', (e) => {
        const val = parseInt(e.target.value);
        document.getElementById('sliderAmountText').textContent = `₹${val}`;
        calculateCompoundSim(val);
    });

    function calculateCompoundSim(dailySavings) {
        const monthlySavings = dailySavings * 30;
        
        // 1 Year ROI: Compounded monthly at 8% annual
        // Formula: S = P * (((1 + r)^n - 1) / r) * (1 + r)
        const r1 = 0.08 / 12;
        const n1 = 12;
        const sum1 = monthlySavings * (((Math.pow(1 + r1, n1) - 1) / r1) * (1 + r1));

        // 5 Year ROI: Compounded monthly at 12% annual
        const r5 = 0.12 / 12;
        const n5 = 60;
        const sum5 = monthlySavings * (((Math.pow(1 + r5, n5) - 1) / r5) * (1 + r5));

        // Update numbers with Indian numbering style
        document.getElementById('sim1YrValue').textContent = `₹${Math.round(sum1).toLocaleString('en-IN')}`;
        document.getElementById('sim5YrValue').textContent = `₹${Math.round(sum5).toLocaleString('en-IN')}`;

        // Update Investment Suggestions dynamically
        const suggestionsContainer = document.getElementById('investmentSuggestionsContainer');
        suggestionsContainer.innerHTML = '';

        let suggestions = [];
        if (dailySavings === 0) {
            suggestions = [
                { title: "No Capital Configured", text: "Slide the daily savings meter to discover diversified investment suggestions.", icon: "fa-circle-info" }
            ];
        } else if (dailySavings <= 150) {
            suggestions = [
                { title: "High-Yield Savings & Liquid SIPs", text: "Ideal for low daily amounts. Gives 7.2% secure interest, instant withdrawals.", icon: "fa-building-columns" },
                { title: "Micro-Mutual Index SIP", text: "Diversified Nifty 50 trackers suited for small systematic additions.", icon: "fa-seedling" }
            ];
        } else if (dailySavings <= 500) {
            suggestions = [
                { title: "Aggressive Equity Index Fund", text: "Harness compounding at 12-14% yields tracking top industrial companies.", icon: "fa-chart-pie" },
                { title: "ELSS Tax Saver Account", text: "Deduct up to ₹1.5L from taxes while securing high-performing investments.", icon: "fa-shield-heart" }
            ];
        } else {
            suggestions = [
                { title: "Custom Bluechip Portfolio & SIPs", text: "Direct equity SIP investments in top defensive growth companies.", icon: "fa-gem" },
                { title: "Gold ETF & Real Estate REITs", text: "Perfect for hedging against market inflation and generating recurring dividends.", icon: "fa-coins" }
            ];
        }

        suggestions.forEach(s => {
            const card = document.createElement('div');
            card.className = 'invest-card';
            card.innerHTML = `
                <div class="invest-icon">
                    <i class="fa-solid ${s.icon}"></i>
                </div>
                <div class="invest-details">
                    <h4>${s.title}</h4>
                    <p>${s.text}</p>
                </div>
            `;
            suggestionsContainer.appendChild(card);
        });
    }

    // Initialize slider calculations on load
    calculateCompoundSim(parseInt(savingsSlider.value));

    // 8. Dynamic Dashboard Syncing & Calculations
    async function refreshDashboard() {
        try {
            const token = localStorage.getItem('token');
            const headers = { 'Authorization': `Bearer ${token}` };

            // Fetch Expenses
            const expRes = await fetch(`${window.API_BASE_URL}/api/expenses`, { headers });
            if (expRes.ok) {
                allExpenses = await expRes.json();
                renderLedgerTable();
                renderHeatmapCalendar();
            }

            // Fetch Budgets
            const budRes = await fetch(`${window.API_BASE_URL}/api/budgets`, { headers });
            if (budRes.ok) {
                const budgets = await budRes.json();
                renderBudgetProgressBars(budgets);
            }

            // Fetch Analytics & Predictions
            const predRes = await fetch(`${window.API_BASE_URL}/api/predictions`, { headers });
            if (predRes.ok) {
                const pred = await predRes.json();
                updateAnalyticsDisplay(pred);
                drawForecastSvgChart(pred.historic_chart, pred.forecast_chart);
            }
        } catch (err) {
            console.error('Error refreshing Veloce dashboard stats:', err);
        }
    }

    // Render expense items in table
    function renderLedgerTable() {
        const body = document.getElementById('ledgerTableBody');
        body.innerHTML = '';

        const filtered = allExpenses.filter(exp => 
            currentCategoryFilter === 'All' || exp.category === currentCategoryFilter
        );

        if (filtered.length === 0) {
            body.innerHTML = `
                <tr>
                    <td colspan="5" style="text-align: center; color: var(--text-dim); padding: 2rem;">
                        <i class="fa-solid fa-folder-open" style="font-size: 1.5rem; margin-bottom: 0.5rem; display: block;"></i> No matching transactions in this ledger.
                    </td>
                </tr>
            `;
            return;
        }

        filtered.forEach(exp => {
            const row = document.createElement('tr');
            if (exp.is_anomaly) {
                row.className = 'ledger-row-anomaly';
            }

            const dt = new Date(exp.date);
            const dateStr = dt.toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' });
            
            // Highlight anomaly flag inside column if present
            const anomalyFlag = exp.is_anomaly ? 
                `<i class="fa-solid fa-triangle-exclamation ledger-alert-flag" title="${exp.anomaly_reason}"></i>` : '';

            row.innerHTML = `
                <td>${dateStr}</td>
                <td>${anomalyFlag}${escapeHtml(exp.merchant)}</td>
                <td><span class="ledger-category-badge">${exp.category}</span></td>
                <td style="font-weight: 600; color: ${exp.is_anomaly ? 'var(--color-warning)' : 'inherit'}">₹${exp.amount.toFixed(2)}</td>
                <td style="text-align: right;">
                    <button class="ledger-action-del" onclick="deleteExpenseItem(${exp.id})">
                        <i class="fa-solid fa-trash-can"></i>
                    </button>
                </td>
            `;
            body.appendChild(row);
        });
    }

    // Helper to escape HTML characters safely
    function escapeHtml(text) {
        return text
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#039;");
    }

    // Delete purchase item via API
    window.deleteExpenseItem = async function(id) {
        if (!confirm("Are you sure you want to permanently erase this transaction?")) return;
        
        try {
            const response = await fetch(`${window.API_BASE_URL}/api/expenses/${id}`, {
                method: 'DELETE',
                headers: { 'Authorization': `Bearer ${localStorage.getItem('token')}` }
            });
            
            if (response.ok) {
                refreshDashboard();
            } else {
                alert('Could not erase transaction.');
            }
        } catch (err) {
            alert('Server error erasing transaction.');
        }
    };

    // Render budget targets progress bars
    function renderBudgetProgressBars(budgets) {
        const list = document.getElementById('budgetProgressList');
        list.innerHTML = '';

        budgets.forEach(b => {
            const percent = b.limit_amount > 0 ? b.percentage : 0;
            let barClass = '';
            
            if (percent >= 90) {
                barClass = 'danger';
            } else if (percent >= 70) {
                barClass = 'warning';
            }

            const limitText = b.limit_amount > 0 ? `₹${b.limit_amount}` : 'Not Configured';
            const progressContainer = document.createElement('div');
            progressContainer.className = 'budget-progress-container';
            progressContainer.innerHTML = `
                <div class="budget-progress-labels">
                    <span style="font-weight: 500;">${b.category}</span>
                    <span style="color: var(--text-muted);">₹${b.spent.toFixed(0)} / ${limitText}</span>
                </div>
                <div class="budget-progress-track">
                    <div class="budget-progress-fill ${barClass}" style="width: ${Math.min(100, percent)}%"></div>
                </div>
            `;
            list.appendChild(progressContainer);
        });
    }

    // Render GitHub Contribution grid spending heatmap
    function renderHeatmapCalendar() {
        const grid = document.getElementById('heatmapGrid');
        grid.innerHTML = '';

        // Past 120 days array
        const daysToShow = 119; // 17 weeks
        const daysList = [];
        
        const now = new Date();
        for (let i = daysToShow; i >= 0; i--) {
            const d = new Date(now);
            d.setDate(now.getDate() - i);
            daysList.push(d);
        }

        // Map historical daily spending
        const spendMap = {};
        allExpenses.forEach(exp => {
            const dateStr = new Date(exp.date).toDateString();
            spendMap[dateStr] = (spendMap[dateStr] || 0) + exp.amount;
        });

        daysList.forEach(day => {
            const dateStr = day.toDateString();
            const spend = spendMap[dateStr] || 0;
            const cell = document.createElement('div');
            cell.className = 'heatmap-cell';
            
            // Formatting tooltips
            const dayLabel = day.toLocaleDateString('en-IN', { day: '2-digit', month: 'short' });
            
            if (spend === 0) {
                cell.className += ' intensity-streak';
                cell.setAttribute('data-tooltip', `${dayLabel}: Saving Streak! 🔥`);
            } else if (spend <= 500) {
                cell.className += ' intensity-low';
                cell.setAttribute('data-tooltip', `${dayLabel}: ₹${Math.round(spend)} spent`);
            } else if (spend <= 1500) {
                cell.className += ' intensity-medium';
                cell.setAttribute('data-tooltip', `${dayLabel}: ₹${Math.round(spend)} spent`);
            } else if (spend <= 3000) {
                cell.className += ' intensity-high';
                cell.setAttribute('data-tooltip', `${dayLabel}: ₹${Math.round(spend)} spent`);
            } else {
                cell.className += ' intensity-max';
                cell.setAttribute('data-tooltip', `${dayLabel}: ₹${Math.round(spend)} spent (Heavy!)`);
            }

            grid.appendChild(cell);
        });
    }

    // Render predictions metrics details
    function updateAnalyticsDisplay(pred) {
        document.getElementById('mtdSpendVal').textContent = `₹${pred.spent_so_far.toLocaleString('en-IN', {maximumFractionDigits: 2})}`;
        document.getElementById('predictedSpendVal').textContent = `₹${pred.predicted_eom_expenses.toLocaleString('en-IN', {maximumFractionDigits: 2})}`;
        document.getElementById('projectedSavingsVal').textContent = `₹${pred.expected_savings.toLocaleString('en-IN', {maximumFractionDigits: 2})}`;
        
        const overspendLabel = document.getElementById('overspendProbVal');
        overspendLabel.textContent = `${pred.overspending_probability}%`;

        // Update warnings colors for risk card metrics
        const riskCard = document.getElementById('overspendCard');
        riskCard.className = 'glass-panel metric-card';
        if (pred.overspending_probability >= 75) {
            riskCard.classList.add('warning');
            overspendLabel.style.color = 'var(--color-error)';
        } else if (pred.overspending_probability >= 40) {
            riskCard.classList.add('warning');
            overspendLabel.style.color = 'var(--color-warning)';
        } else {
            riskCard.classList.add('success');
            overspendLabel.style.color = 'var(--color-success)';
        }

        // Update chart top card expected savings
        document.getElementById('savingsForecastLabel').textContent = `Expected Savings: ₹${Math.round(pred.expected_savings).toLocaleString('en-IN')}`;

        // Trigger AI alert logs warning banners if any item is anomalous
        const newestAnomaly = allExpenses.find(exp => exp.is_anomaly === 1);
        if (newestAnomaly) {
            showAnomalyAlert(newestAnomaly.anomaly_reason);
        } else {
            document.getElementById('anomalyBanner').style.display = 'none';
        }
    }

    function showAnomalyAlert(reason) {
        document.getElementById('anomalyBannerReason').textContent = reason;
        document.getElementById('anomalyBanner').style.display = 'block';
    }

    // Render beautiful dynamic SVG forecasting trend line chart
    function drawForecastSvgChart(historic, forecast) {
        const svg = document.getElementById('forecastSvg');
        // Clear all previous lines
        svg.innerHTML = `
            <defs>
                <linearGradient id="gradient-violet" x1="0%" y1="0%" x2="100%" y2="0%">
                    <stop offset="0%" stop-color="#ff5a79" stop-opacity="0.8" />
                    <stop offset="100%" stop-color="#db1b49" stop-opacity="0.8" />
                </linearGradient>
            </defs>
        `;

        if (historic.length === 0) return;

        // Viewport dims matching viewBox
        const width = 600;
        const height = 200;
        const padding = 20;

        const maxDays = 30; // standard month scale
        
        // Find max amount across historic + forecast to scale height
        const maxHistoric = historic.length > 0 ? historic[historic.length - 1].amount : 0;
        const maxForecast = forecast.length > 0 ? forecast[forecast.length - 1].amount : 0;
        const maxAmount = Math.max(1000.0, maxHistoric, maxForecast) * 1.1; // 10% ceiling headroom

        // Coordinate scaling functions
        const getX = (day) => padding + ((day - 1) / (maxDays - 1)) * (width - 2 * padding);
        const getY = (amount) => height - padding - (amount / maxAmount) * (height - 2 * padding);

        // Draw horizontal grid lines
        for (let i = 0.25; i <= 0.75; i += 0.25) {
            const hVal = maxAmount * i;
            const y = getY(hVal);
            const gridLine = document.createElementNS("http://www.w3.org/2000/svg", "line");
            gridLine.setAttribute("x1", padding);
            gridLine.setAttribute("y1", y);
            gridLine.setAttribute("x2", width - padding);
            gridLine.setAttribute("y2", y);
            gridLine.setAttribute("class", "chart-grid");
            svg.appendChild(gridLine);
        }

        // Draw baseline axis
        const axisLine = document.createElementNS("http://www.w3.org/2000/svg", "line");
        axisLine.setAttribute("x1", padding);
        axisLine.setAttribute("y1", height - padding);
        axisLine.setAttribute("x2", width - padding);
        axisLine.setAttribute("y2", height - padding);
        axisLine.setAttribute("class", "chart-axis");
        svg.appendChild(axisLine);

        // Generate and draw Historical Cumulative line (Solid Blue)
        let histD = `M ${getX(historic[0].day)} ${getY(historic[0].amount)}`;
        for (let i = 1; i < historic.length; i++) {
            histD += ` L ${getX(historic[i].day)} ${getY(historic[i].amount)}`;
        }
        
        const histPath = document.createElementNS("http://www.w3.org/2000/svg", "path");
        histPath.setAttribute("d", histD);
        histPath.setAttribute("class", "chart-path-historic");
        svg.appendChild(histPath);

        // Generate and draw Future Forecast line if points exist (Dashed Grey)
        if (forecast.length > 1) {
            let foreD = `M ${getX(forecast[0].day)} ${getY(forecast[0].amount)}`;
            for (let i = 1; i < forecast.length; i++) {
                foreD += ` L ${getX(forecast[i].day)} ${getY(forecast[i].amount)}`;
            }
            
            const forePath = document.createElementNS("http://www.w3.org/2000/svg", "path");
            forePath.setAttribute("d", foreD);
            forePath.setAttribute("class", "chart-path-forecast");
            svg.appendChild(forePath);

            // Draw clean blue dot at intersection point
            const dot = document.createElementNS("http://www.w3.org/2000/svg", "circle");
            dot.setAttribute("cx", getX(forecast[0].day));
            dot.setAttribute("cy", getY(forecast[0].amount));
            dot.setAttribute("class", "chart-dot");
            svg.appendChild(dot);
        }
    }

    // 9. Initial Load Dashboard Trigger
    refreshDashboard();
});