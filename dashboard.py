from flask import Flask, render_template_string, request, send_file, jsonify, session, redirect
from auth_helpers import get_user, is_user_authenticated
import plotly.graph_objects as go
import plotly.express as px
import plotly.subplots as sp
import pandas as pd
import numpy as np
import io
import base64
from datetime import datetime
from io import BytesIO
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image
from reportlab.pdfgen import canvas
from io import BytesIO
from datetime import datetime
from PIL import Image as PILImage
import plotly.graph_objs as go
from reportlab.lib.utils import ImageReader
import plotly.io as pio
import os
import sys
import logging
import textwrap
from flask import send_file
import json
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.platypus import Table, TableStyle
import logging
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from reportlab.lib.units import inch
import json
import tempfile
from werkzeug.utils import secure_filename
import os
import textwrap
import traceback
from PIL import Image
import create_charts


# Set up logging
import os
import json
import pandas as pd
logging.basicConfig(level=logging.INFO)

# User directory and logo helpers
def get_user_dirs():
    from flask import session
    username = session.get('username')
    if not username:
        return None, None
    base_dir = os.path.join('/home/ramitdesai/Derriseai/firms', username)
    upload_dir = os.path.join(base_dir, 'uploads')
    output_dir = os.path.join(base_dir, 'output')
    return upload_dir, output_dir

def get_user_logo():
    from flask import session
    username = session.get('username')
    if not username:
        return None
    # Load status.json to get logo path
    status_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'status.json')
    with open(status_file, 'r') as f:
        users = json.load(f)
    for user in users:
        if user['username'] == username:
            # Use logo_pdf for PDF generation
            return user.get('logo_pdf', 'static/logos/pdf/default.png')
    return 'static/logos/pdf/default.png'

def get_user_company_details():
    from flask import session
    username = session.get('username')
    if not username:
        return None
    # Load status.json to get company details
    status_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'status.json')
    with open(status_file, 'r') as f:
        users = json.load(f)
    for user in users:
        if user['username'] == username:
            return user.get('company_details', {
                'name': 'Plan With Robin',
                'email': 'contact@planwithrobin.in',
                'contact': '+91 9665652923',
                'website': 'www.planwithrobin.in',
                'accent_color': [0.00000, 0.44314, 0.73725]
            })
    return {
        'name': 'Plan With Robin',
        'email': 'contact@planwithrobin.in',
        'contact': '+91 9665652923',
        'website': 'www.planwithrobin.in',
        'accent_color': [0.00000, 0.44314, 0.73725]
    }

# Initialize the Flask app
app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size

app.secret_key = 'your_secret_key_here'

# Add before_request handler to check authentication
@app.before_request
def check_dashboard_auth():
    if not is_user_authenticated(session):
        return redirect('/')

# Global variable to store uploaded data
uploaded_df = None
client_data = None
fund_comparison_totals = None

# Helper functions for chart generation (from dashboard.py)
def format_scheme_name(name, max_chars=20):
    words = name.split()
    lines = []
    current_line = []
    current_length = 0
    
    for word in words:
        if current_length + len(word) + (1 if current_line else 0) <= max_chars:
            current_line.append(word)
            current_length += len(word) + (1 if current_line else 0)
        else:
            if current_line:
                lines.append(' '.join(current_line))
            current_line = [word]
            current_length = len(word)
    
    if current_line:
        lines.append(' '.join(current_line))
    
    # Force at least two lines for long names
    if len(name) > max_chars and len(lines) == 1:
        midpoint = len(lines[0].split()) // 2
        words = lines[0].split()
        lines = [
            ' '.join(words[:midpoint]),
            ' '.join(words[midpoint:])
        ]
    
    return '<br>'.join(lines)

def format_large_numbers(value):
    """Format large numbers to display in Cr (Crores) or L (Lakhs) with 2 decimal places."""
    if value >= 10000000:  # 1 Crore = 10,000,000
        return f"{value/10000000:.2f}Cr"
    elif value >= 100000:  # 1 Lakh = 100,000
        return f"{value/100000:.2f}L"
    else:
        return f"{value:,.2f}"

def format_indian_currency(value):
    """Format numbers in Indian currency format (K, L, Cr)"""
    if value >= 10000000:  # 1 Crore and above
        return f"₹{value/10000000:.1f}Cr"
    elif value >= 100000:  # 1 Lakh and above
        return f"₹{value/100000:.1f}L"
    elif value >= 1000:  # 1 Thousand and above
        return f"₹{value/1000:.1f}K"
    else:
        return f"₹{value:,.0f}"

def format_indian_currency_exact(value):
    """Format numbers in Indian currency format without rounding for exact display"""
    if value >= 10000000:  # 1 Crore and above
        return f"₹{value/10000000:.2f}Cr"
    elif value >= 100000:  # 1 Lakh and above
        return f"₹{value/100000:.2f}L"
    elif value >= 1000:  # 1 Thousand and above
        return f"₹{value/1000:.2f}K"
    else:
        return f"₹{value:,.2f}"

def mask_pan_for_display(pan):
    """Mask PAN number for UI display - show only last 4 characters"""
    if pan and len(str(pan)) >= 4 and pan != 'N/A':
        pan_str = str(pan).strip()
        if len(pan_str) >= 4:
            return '*' * (len(pan_str) - 4) + pan_str[-4:]
        else:
            return pan_str
    else:
        return 'N/A'

def add_monthly_volatility(year_values, base_volatility=0.15):
    """Add varied monthly fluctuations between yearly values with different patterns per year."""
    monthly_values = []
    yearly_point_values = []
    
    for i in range(len(year_values) - 1):
        start_value = year_values[i]
        end_value = year_values[i + 1]
        
        # Generate 12 monthly points between start and end
        monthly_progression = np.linspace(start_value, end_value, 13)[:-1]  # Exclude the last point to avoid duplication
        
        # Add random volatility with varying patterns
        volatility = base_volatility * (1 + 0.3 * np.sin(i))
        monthly_noise = np.random.normal(0, volatility * start_value, 12)
        
        # Apply smoothing to avoid extreme jumps
        smoothed_noise = np.convolve(monthly_noise, np.ones(3)/3, mode='same')
        
        volatile_monthly = monthly_progression + smoothed_noise
        
        # Ensure values don't go negative and maintain general upward trend
        for j in range(1, len(volatile_monthly)):
            if volatile_monthly[j] < volatile_monthly[j-1] * 0.95:
                volatile_monthly[j] = volatile_monthly[j-1] * (0.98 + 0.04 * np.random.random())
        
        monthly_values.extend(volatile_monthly)
        yearly_point_values.append(end_value)
    
    yearly_point_values.append(year_values[-1])
    
    return monthly_values, yearly_point_values

# HTML Template (similar to withdrawal page design)
HTML_TEMPLATE = '''
<!DOCTYPE html>
<html>
<head>
    <title>Portfolio Dashboard</title>
    <script src="https://cdn.plot.ly/plotly-latest.min.js"></script>
    <style>
    :root {
      --bg-color: #0f1110;
      --bg-card: #090C09;
      --bg-highlight: #131915;
      --text-primary: #e0e0e0;
      --text-secondary: #a0a0a0;
      --accent-blue: #3b82f6;
      --accent-blue-hover: #2563eb;
      --success-green: #10b981;
      --error-red: #ef4444;
      --border-color: rgba(255, 255, 255, 0.1);
      --shadow-color: rgba(0, 0, 0, 0.4);
    }
    
    body {
        font-family: Arial, sans-serif;
        max-width: 1200px;
        margin: 0 auto;
        padding: 20px;
        background-color: #0f1110;
        color: #e0e0e0;
    }
    
    .header-section {
        text-align: center;
        margin: 20px auto;
        padding: 20px;
    }
    
    .header-section h1 {
        font-size: 2.5rem;
        font-weight: bold;
        color: #e0e0e0;
        margin: 0 0 10px 0;
    }
    
    .header-section p {
        font-size: 1.2rem;
        color: #a0a0a0;
        margin-top: 0;
    }
    
    .input-section {
        background-color: #090C09;
        padding: 20px;
        border-radius: 8px;
        margin-bottom: 20px;
        box-shadow: 0 2px 4px rgba(0,0,0,0.3);
    }
    
    .upload-area {
        border: 2px dashed #3b82f6;
        border-radius: 8px;
        padding: 40px;
        text-align: center;
        background-color: rgba(59, 130, 246, 0.1);
        cursor: pointer;
        transition: all 0.3s ease;
    }
    
    .upload-area:hover {
        background-color: rgba(59, 130, 246, 0.2);
    }
    
    .upload-area p {
        margin: 0;
        font-size: 1.1rem;
        color: #3b82f6;
    }
    
    .metrics-grid {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
        gap: 20px;
        margin-top: 20px;
    }
    
    .metric-card {
        background-color: #090C09;
        padding: 20px;
        border-radius: 8px;
        box-shadow: 0 2px 4px rgba(0,0,0,0.3);
        position: relative;
    }
    
    .metric-title {
        font-size: 0.9em;
        color: #a0a0a0;
        margin-bottom: 5px;
    }
    
    .metric-value {
        font-size: 1.4em;
        font-weight: bold;
        color: #e0e0e0;
    }
    
    .chart-container {
        background-color: #090C09;
        padding: 20px;
        border-radius: 8px;
        margin-top: 20px;
        box-shadow: 0 2px 4px rgba(0,0,0,0.3);
    }
    
    .chart-title {
        font-size: 1.2em;
        color: #e0e0e0;
        margin-bottom: 15px;
        text-align: center;
    }
    
    .client-info {
        background: linear-gradient(145deg, #1e2322, #090C09);
        padding: 2rem;
        border-radius: 12px;
        box-shadow: 0 8px 32px rgba(0, 0, 0, 0.2);
        border: 1px solid rgba(255, 255, 255, 0.05);
        text-align: center;
        margin-bottom: 20px;
    }
    
    .client-name {
        font-size: 1.5rem;
        color: #3b82f6;
        margin-bottom: 0.5rem;
    }
    
    .client-pan {
        font-size: 1.1rem;
        color: #a0a0a0;
    }
    
    .download-section {
        background-color: #090C09;
        padding: 20px;
        border-radius: 8px;
        margin-top: 20px;
        box-shadow: 0 2px 4px rgba(0,0,0,0.3);
        text-align: center;
    }
    
    .btn-download {
        background: linear-gradient(135deg, #2563eb, #1e40af);
        color: white;
        padding: 12px 24px;
        border: none;
        border-radius: 8px;
        font-size: 1rem;
        font-weight: 600;
        cursor: pointer;
        transition: all 0.3s ease;
        margin: 10px;
    }
    
    .btn-download:hover {
        background: linear-gradient(135deg, #3b82f6, #2563eb);
        transform: translateY(-2px);
        box-shadow: 0 4px 12px rgba(59, 130, 246, 0.3);
    }
    
    .analysis-table {
        width: 100%;
        border-collapse: collapse;
        margin-top: 20px;
        background-color: #090C09;
        border-radius: 8px;
        overflow: hidden;
    }
    
    .analysis-table th,
    .analysis-table td {
        padding: 12px;
        text-align: left;
        border-bottom: 1px solid rgba(255, 255, 255, 0.1);
    }
    
    .analysis-table th {
        background-color: #3b82f6;
        color: white;
        font-weight: 600;
    }
    
    .analysis-table tr:nth-child(even) {
        background-color: rgba(255, 255, 255, 0.05);
    }
    
    .hidden {
        display: none;
    }
    
    .loader-overlay {
        position: fixed;
        top: 0;
        left: 0;
        width: 100%;
        height: 100%;
        background: rgba(15, 17, 16, 0.9);
        display: none;
        justify-content: center;
        align-items: center;
        z-index: 9999;
    }
    
    .loader-content {
        text-align: center;
        color: #e0e0e0;
    }
    
    .loader-spinner {
        width: 50px;
        height: 50px;
        border: 5px solid #2d3748;
        border-top: 5px solid #3b82f6;
        border-radius: 50%;
        animation: spin 1s linear infinite;
        margin: 0 auto 1rem;
    }
    
    @keyframes spin {
        0% { transform: rotate(0deg); }
        100% { transform: rotate(360deg); }
    }
    
    input[type="file"] {
        display: none;
    }
    
    .section-header {
        text-align: center;
        margin: 40px 0 20px 0;
        padding: 20px 0;
        border-bottom: 2px solid #3b82f6;
    }
    
    .section-header h2 {
        color: #e0e0e0;
        font-size: 1.8rem;
        margin-bottom: 10px;
    }
    
    .footer {
        position: fixed;
        bottom: 0;
        left: 0;
        width: 100%;
        background-color: #0f1110;
        padding: 1rem 0;
        border-top: 1px solid rgba(255, 255, 255, 0.1);
        z-index: 1000;
        display: flex;
        justify-content: center;
        align-items: center;
    }
    
    .footer-container {
        width: 100%;
        max-width: 1200px;
        margin: 0;
        padding: 0 20px;
        display: flex;
        justify-content: center;
    }
    
    .footer-text {
        color: #a0a0a0;
        margin: 0;
        text-align: center;
        font-size: 14px;
        width: 100%;
    }
    
    .derrise-link {
        color: #3b82f6;
        text-decoration: none;
        font-weight: bold;
        transition: color 0.3s ease;
    }
    
    .derrise-link:hover {
        color: #63b3ed;
    }
    
    /* Toggle Switch Styles */
    .toggle-container {
        display: flex;
        align-items: center;
        justify-content: center;
        margin: 20px 0;
        padding: 15px;
        background-color: #090C09;
        border-radius: 8px;
        box-shadow: 0 2px 4px rgba(0,0,0,0.3);
    }
    
    .toggle-label {
        color: #e0e0e0;
        font-size: 1.1rem;
        margin-right: 15px;
    }
    
    .toggle-switch {
        position: relative;
        width: 60px;
        height: 30px;
    }
    
    .toggle-switch input {
        opacity: 0;
        width: 0;
        height: 0;
    }
    
    .slider {
        position: absolute;
        cursor: pointer;
        top: 0;
        left: 0;
        right: 0;
        bottom: 0;
        background-color: #2d3748;
        transition: 0.4s;
        border-radius: 30px;
    }
    
    .slider:before {
        position: absolute;
        content: "";
        height: 22px;
        width: 22px;
        left: 4px;
        bottom: 4px;
        background-color: white;
        transition: 0.4s;
        border-radius: 50%;
    }
    
    input:checked + .slider {
        background-color: #3b82f6;
    }
    
    input:checked + .slider:before {
        transform: translateX(30px);
    }
    
    .recommendation-section {
        display: none;
    }
    
    .recommendation-section.show {
        display: block;
    }
    
    .recommendation-section .chart-container {
        width: 100%;
        max-width: 100%;
    }
    
    .recommendation-section .chart-container > div {
        width: 100% !important;
    }
    
    .recommendation-section #fundComparisonChart {
        width: 100% !important;
        height: 600px !important;
    }
    
    /* Add margin bottom to body to avoid footer overlap */
    body {
        margin-bottom: 80px;
    }
    </style>
</head>
<body>
<div class="loader-overlay" id="loaderOverlay">
    <div class="loader-content">
        <div class="loader-spinner"></div>
        <p>Processing your portfolio data...</p>
    </div>
</div>

<!-- Header Section -->
<div class="header-section">
    <h1>Portfolio Dashboard</h1>
    <p>Comprehensive analysis of your investment portfolio with detailed insights and recommendations.</p>
    {% if from_portfolio %}
    <a href="/portfolio/" style="
        display: inline-block;
        margin-top: 15px;
        padding: 10px 20px;
        background-color: #3b82f6;
        color: white;
        text-decoration: none;
        border-radius: 8px;
        font-weight: 600;
        transition: background-color 0.3s;
    ">
        ← Back to Portfolio
    </a>
    {% endif %}
</div>

{% if not uploaded_data %}
<!-- File Upload Section -->
<div class="input-section">
    <h2 style="color: #e0e0e0; margin-bottom: 20px;">Upload Portfolio Data</h2>
    <form id="uploadForm" enctype="multipart/form-data" method="POST" action="/upload">
        <div class="upload-area" onclick="document.getElementById('fileInput').click()">
            <p>Drag and drop your Excel file here or click to browse</p>
            <p style="font-size: 0.9rem; color: #a0a0a0;">Supported formats: .xlsx, .xls</p>
        </div>
        <input type="file" id="fileInput" name="file" accept=".xlsx,.xls" onchange="uploadFile()">
    </form>
</div>
{% else %}

<!-- Client Information Section -->
{% if client_info %}
<div class="client-info">
    <div class="client-name">{{ client_info.name }}</div>
    <div class="client-pan">PAN: {{ client_info.pan }}</div>
</div>
{% endif %}

<!-- Summary Cards -->
<div class="metrics-grid">
    <div class="metric-card">
        <div class="metric-title">Total Invested</div>
        <div class="metric-value">{{ summary.total_invested }}</div>
    </div>
    <div class="metric-card">
        <div class="metric-title">Current Value</div>
        <div class="metric-value">{{ summary.current_value }}</div>
    </div>
    <div class="metric-card">
        <div class="metric-title">Total Gain/Loss</div>
        <div class="metric-value" style="color: {{ 'var(--success-green)' if summary.gain_loss_amount > 0 else 'var(--error-red)' }}">
            {{ summary.gain_loss }}
        </div>
    </div>
    <div class="metric-card">
        <div class="metric-title">Gain Percentage</div>
        <div class="metric-value" style="color: {{ 'var(--success-green)' if summary.gain_percentage > 0 else 'var(--error-red)' }}">
            {{ summary.gain_percentage }}%
        </div>
    </div>
</div>

<!-- Portfolio Analysis Section -->
<div class="section-header">
    <h2>Portfolio Analysis</h2>
</div>

<!-- Sector Distribution Chart (Pie Chart) -->
<div class="chart-container">
    <div class="chart-title">Sector Distribution</div>
    <div id="sectorDistributionChart"></div>
</div>

<!-- Tree Map Chart -->
<div class="chart-container">
    <div class="chart-title">Portfolio Tree Map</div>
    <div id="treeMapChart"></div>
</div>

<!-- Stacked Bar Chart -->
<div class="chart-container">
    <div class="chart-title">Investment Analysis</div>
    <div id="stackedBarChart"></div>
</div>

<!-- Portfolio Growth Chart -->
<div class="chart-container">
    <div class="chart-title">Portfolio Growth Projection</div>
    <div id="portfolioGrowthChart"></div>
</div>

<!-- Risk-Return Scatter Plot -->
<div class="chart-container">
    <div class="chart-title">Risk-Return Profile</div>
    <div id="riskReturnChart"></div>
</div>

<!-- 52-Week NAV Performance -->
<div class="chart-container">
    <div class="chart-title">52-Week NAV Performance</div>
    <div id="navPerformanceChart"></div>
</div>

<!-- Average AR Returns Chart -->
<div class="chart-container">
    <div class="chart-title">Average Annual Returns</div>
    <div id="avgArReturnsChart"></div>
</div>

<!-- Average SIP Returns Chart -->
<div class="chart-container">
    <div class="chart-title">Average SIP Returns</div>
    <div id="avgSipReturnsChart"></div>
</div>

<!-- Fund Analysis Section -->
<div class="section-header">
    <h2>Fund Analysis</h2>
</div>

<!-- Performance Analysis Chart -->
<div class="chart-container">
    <div class="chart-title">Performance Analysis</div>
    <div id="performanceChart"></div>
</div>

<!-- Risk Analysis Chart -->
<div class="chart-container">
    <div class="chart-title">Risk Analysis</div>
    <div id="riskAnalysisChart"></div>
</div>

<!-- Fund Analysis Table -->
<div class="chart-container">
    <div class="chart-title">Fund Analysis Details</div>
    <div style="overflow-x: auto;">
        <table class="analysis-table">
            <thead>
                <tr>
                    <th>Scheme Name</th>
                    <th>Alpha</th>
                    <th>Beta</th>
                    <th>Standard Deviation</th>
                    <th>Sharpe Ratio</th>
                    <th>Sortino</th>
                    <th>Expense Ratio (%)</th>
                </tr>
            </thead>
            <tbody>
                {% for fund in fund_analysis %}
                <tr>
                    <td>{{ fund.scheme_name }}</td>
                    <td>{{ fund.alpha }}</td>
                    <td>{{ fund.beta }}</td>
                    <td>{{ fund.standard_deviation }}</td>
                    <td>{{ fund.sharpe_ratio }}</td>
                    <td>{{ fund.sortino }}</td>
                    <td>{{ fund.expense_ratio }}</td>
                </tr>
                {% endfor %}
            </tbody>
        </table>
    </div>
</div>

<!-- Recommendation Toggle Switch -->
<div class="toggle-container">
    <span class="toggle-label">Show Recommendations</span>
    <label class="toggle-switch">
        <input type="checkbox" id="recommendationToggle" onchange="toggleRecommendations()">
        <span class="slider"></span>
    </label>
</div>

<!-- Fund Recommendations Section (Hidden by default) -->
<div id="recommendationSection" class="recommendation-section">
    <div class="section-header">
        <h2>Fund Recommendations</h2>
    </div>

    <!-- Fund Comparison Chart -->
    <div class="chart-container">
        <div class="chart-title">Fund Comparison Analysis</div>
        <div id="fundComparisonChart"></div>
    </div>

    <!-- Fund Comparison Table -->
    <div class="chart-container">
        <div class="chart-title">Fund Comparison Details</div>
        <div style="overflow-x: auto;">
            <table class="analysis-table">
                <thead>
                    <tr>
                        <th>Current Scheme</th>
                        <th>Top Fund</th>
                        <th>Investment</th>
                        <th>Curr %</th>
                        <th>Top %</th>
                        <th>Curr 10Y</th>
                        <th>Top 10Y</th>
                        <th>Add. Gain</th>
                    </tr>
                </thead>
                <tbody>
                    {% for comparison in fund_comparisons %}
                    <tr>
                        <td>{{ comparison.current_scheme }}</td>
                        <td>{{ comparison.top_fund }}</td>
                        <td>{{ comparison.current_investment }}</td>
                        <td>{{ comparison.current_returns }}</td>
                        <td>{{ comparison.top_fund_returns }}</td>
                        <td>{{ comparison.current_10y_projection }}</td>
                        <td>{{ comparison.top_fund_10y_projection }}</td>
                        <td>{{ comparison.additional_gain }}</td>
                    </tr>
                    {% endfor %}
                    {% if fund_comparison_totals %}
                    <tr style="font-weight: bold; background-color: #3b82f6; color: white;">
                        <td colspan="2">TOTAL</td>
                        <td>{{ fund_comparison_totals.total_investment }}</td>
                        <td>-</td>
                        <td>-</td>
                        <td>{{ fund_comparison_totals.total_curr_10y }}</td>
                        <td>{{ fund_comparison_totals.total_top_10y }}</td>
                        <td>{{ fund_comparison_totals.total_additional_gain }}</td>
                    </tr>
                    {% endif %}
                </tbody>
            </table>
        </div>
    </div>
</div>

<!-- Download Section -->
<div class="download-section">
    <h3 style="color: #e0e0e0; margin-bottom: 20px;">Download Report</h3>
    
    <!-- Toggle for recommendations -->
    <div class="toggle-container" style="margin-bottom: 15px;">
        <span class="toggle-label">Include Fund Recommendations</span>
        <label class="toggle-switch">
            <input type="checkbox" id="includeRecommendationsToggle" checked>
            <span class="slider"></span>
        </label>
    </div>
    
    <button class="btn-download" onclick="downloadPDF()">
        📄 Download PDF Report
    </button>
    <button class="btn-download" onclick="downloadExcel()">
        📊 Download Excel Report
    </button>
</div>

<!-- Chart Scripts -->
<script>
    // Sector Distribution Chart  
    {{ sector_distribution_chart | safe }}
    
    // Tree Map Chart
    {{ tree_map_chart | safe }}
    
    // Stacked Bar Chart
    {{ stacked_bar_chart | safe }}
    
    // Portfolio Growth Chart
    {{ portfolio_growth_chart | safe }}
    
    // Risk-Return Scatter Plot
    {{ risk_return_chart | safe }}
    
    // NAV Performance Chart
    {{ nav_performance_chart | safe }}
    
    // Average AR Returns Chart
    {{ avg_ar_returns_chart | safe }}
    
    // Average SIP Returns Chart
    {{ avg_sip_returns_chart | safe }}
    
    // Performance Analysis Chart
    {{ performance_chart | safe }}
    
    // Risk Analysis Chart
    {{ risk_analysis_chart | safe }}
    
    // Fund Comparison Chart
    {{ fund_comparison_chart | safe }}
    
    // Toggle function for recommendations
    function toggleRecommendations() {
        const toggle = document.getElementById('recommendationToggle');
        const section = document.getElementById('recommendationSection');
        
        if (toggle.checked) {
            section.classList.add('show');
            // Force resize of charts when section becomes visible
            setTimeout(() => {
                if (window.Plotly) {
                    const chartElement = document.getElementById('fundComparisonChart');
                    if (chartElement) {
                        Plotly.Plots.resize(chartElement);
                    }
                }
            }, 100);
        } else {
            section.classList.remove('show');
        }
    }
    
    // Download functions
    function downloadPDF() {
    showLoader();
    
    // Get recommendation toggle state
    const includeRecommendations = document.getElementById('includeRecommendationsToggle').checked;
    
    const formData = new FormData();
    formData.append('include_recommendations', includeRecommendations.toString());
    
    fetch('./download/pdf', {
        method: 'POST',
        body: formData
    })
    .then(response => response.blob())
    .then(blob => {
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.style.display = 'none';
        a.href = url;
        a.download = 'Portfolio_Analysis_Report.pdf';
        document.body.appendChild(a);
        a.click();
        window.URL.revokeObjectURL(url);
        hideLoader();
    })
    .catch(error => {
        console.error('Error:', error);
        alert('Error downloading PDF report');
        hideLoader();
    });
}
    
    function downloadExcel() {
        showLoader();
        fetch('./download/excel', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            }
        })
        .then(response => response.blob())
        .then(blob => {
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.style.display = 'none';
            a.href = url;
            a.download = 'Portfolio_Analysis_Data.xlsx';
            document.body.appendChild(a);
            a.click();
            window.URL.revokeObjectURL(url);
            hideLoader();
        })
        .catch(error => {
            console.error('Error:', error);
            alert('Error downloading Excel report');
            hideLoader();
        });
    }
</script>
            window.URL.revokeObjectURL(url);
            hideLoader();
        })
        .catch(error => {
            console.error('Error:', error);
            alert('Error downloading Excel report');
            hideLoader();
        });
    }
</script>
{% endif %}

<script>
    function uploadFile() {
        const fileInput = document.getElementById('fileInput');
        const file = fileInput.files[0];
        
        if (!file) return;
        
        showLoader();
        
        const formData = new FormData();
        formData.append('file', file);
        
        fetch('./upload', {
            method: 'POST',
            body: formData
        })
        .then(response => {
            if (response.ok) {
                window.location.reload();
            } else {
                throw new Error('Upload failed');
            }
        })
        .catch(error => {
            console.error('Error:', error);
            alert('Error uploading file. Please try again.');
            hideLoader();
        });
    }
    
    function showLoader() {
        document.getElementById('loaderOverlay').style.display = 'flex';
    }
    
    function hideLoader() {
        document.getElementById('loaderOverlay').style.display = 'none';
    }
    
    // Hide loader on page load
    window.addEventListener('load', hideLoader);
</script>

<footer class="footer">
    <div class="footer-container">
        <p class="footer-text">
            Developed by © 2025
            <a href="https://ramitdesai7.wixsite.com/derrise"
               target="_blank"
               class="derrise-link">
                Derrise
            </a>
            . All rights reserved.
        </p>
    </div>
</footer>
</body>
</html>
'''

# Chart generation functions (from dashboard.py)
def generate_donut_chart(df):
    try:
        # Ensure we have required columns
        required_columns = ['Sector', 'Category', 'Scheme Details', 'Invested Value\n(INR)', 'Gain/Loss']
        if not all(col in df.columns for col in required_columns):
            logging.warning(f"Required columns {required_columns} are missing for donut chart")
            return "console.log('Donut chart data not available');"

        # Group by Sector and sum the invested values
        df_grouped = df.groupby('Sector')['Invested Value\n(INR)'].sum().reset_index()

        fig = px.pie(
            df_grouped,
            values='Invested Value\n(INR)',
            names='Sector',
            hole=0.4,
            color_discrete_sequence=px.colors.qualitative.Set1
        )

        fig.update_traces(
            textposition='inside',
            textinfo='percent+label',
            textfont=dict(
                color='white',
                family="Arial",
                size=16
            ),
            hovertemplate='<b>%{label}</b><br>Amount: ₹%{value:,.2f}<br>Percentage: %{percent}<extra></extra>',
            hoverlabel=dict(
                bgcolor="rgba(255,255,255,0.2)",
                font_size=14,
                font_family="Rockwell"
            )
        )

        fig.update_layout(
            paper_bgcolor='rgba(0,0,0,0)',
            plot_bgcolor='rgba(0,0,0,0)',
            font_color='#FFFFFF',
            title_font_color='#FFFFFF',
            showlegend=False,
            height=350,
            width=350,
            margin=dict(l=10, r=10, t=0, b=0),
        )

        return f"Plotly.newPlot('portfolioAllocationChart', {fig.to_json()});"

    except Exception as e:
        logging.error(f"Error generating donut chart: {e}")
        return "console.log('Error generating donut chart');"

def generate_pie_chart(df):
    try:
        # Ensure we have required columns
        required_columns = ['Sector', 'Category', 'Scheme Details', 'Invested Value\n(INR)', 'Gain/Loss']
        if not all(col in df.columns for col in required_columns):
            return "console.log('Sector distribution chart data not available');"

        # Group by Sector, Category, and Scheme Details, and sum the values
        df_grouped = df.groupby(['Sector', 'Category', 'Scheme Details'])[['Invested Value\n(INR)', 'Gain/Loss']].sum().reset_index()

        # Calculate totals
        total_invested = df_grouped['Invested Value\n(INR)'].sum()
        total_gain_loss = df_grouped['Gain/Loss'].sum()

        def calculate_percentages(df_grouped, value_column, total_value):
            # Calculate sector percentages
            sector_totals = df_grouped.groupby('Sector')[value_column].sum().reset_index()
            sector_totals['Sector_Percentage'] = sector_totals[value_column] / abs(total_value) * 100
            sector_totals['Sector_Label'] = sector_totals['Sector'] + '<br>' + sector_totals['Sector_Percentage'].round(1).astype(str) + '%'

            # Merge sector percentages back
            df_grouped = pd.merge(df_grouped, sector_totals[['Sector', 'Sector_Percentage', 'Sector_Label']], on='Sector', how='left')

            # Calculate category totals and percentages
            df_grouped['Category_Total'] = df_grouped.groupby(['Sector', 'Category'])[value_column].transform('sum')
            df_grouped['Category_Percentage'] = df_grouped['Category_Total'] / abs(total_value) * 100
            df_grouped['Category_Label'] = df_grouped['Category'] + '<br>' + df_grouped['Category_Percentage'].round(1).astype(str) + '%'

            # Calculate scheme percentages
            df_grouped['Scheme_Percentage'] = df_grouped[value_column] / abs(total_value) * 100
            df_grouped['Scheme_Label'] = df_grouped['Scheme Details'] + '<br>' + df_grouped['Scheme_Percentage'].round(1).astype(str) + '%'

            return df_grouped

        # Calculate percentages for both charts
        df_grouped_invested = calculate_percentages(df_grouped, 'Invested Value\n(INR)', total_invested)

        # Add root level
        df_grouped_invested['All'] = ''

        # Define color schemes
        sector_colors = {
            'Equity': '#1f77b4',    # blue
            'Debt': '#d62728',      # red
            'Hybrid': '#2ca02c',    # green
            'Commodities': '#ff7f0e' # orange
        }
        
        # Create a color mapping for each unique sector
        unique_sectors = df_grouped['Sector'].unique()
        sector_color_map = {sector: sector_colors.get(sector, '#7f7f7f') for sector in unique_sectors}

        # Create sunburst chart
        fig = px.sunburst(
            df_grouped_invested,
            path=['All', 'Sector', 'Category', 'Scheme Details'],
            values='Invested Value\n(INR)',
            color='Sector',
            color_discrete_map=sector_color_map
        )

        fig.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font_color="#FFFFFF",
            title_font_color="#FFFFFF",
            legend_title_font_color="#FFFFFF",
            legend_font_color="#FFFFFF",
            legend_title_text="",
            title_text="Portfolio Analysis: Distribution and Performance",
            title_x=0.5,
            title_font=dict(size=25),
            showlegend=False,
            height=600
        )

        # Update hover templates and text display with percentages
        fig.update_traces(
            textinfo='label+percent root',
            hovertemplate='<b>%{label}</b><br>Value: ₹%{value:,.2f}<br>Percentage of total: %{percentRoot:.1f}%<br>Percentage within parent: %{percentParent:.1f}%<extra></extra>',
            hoverlabel=dict(
                bgcolor="rgba(255,255,255,0.2)",
                font_size=14,
                font_family="Rockwell"
            ),
            insidetextfont=dict(color='white', size=12),
            outsidetextfont=dict(color='white', size=12),
            textfont=dict(size=12)
        )

        return f"Plotly.newPlot('sectorDistributionChart', {fig.to_json()});"
    except Exception as e:
        logging.error(f"Error generating interactive sector-category-scheme chart: {e}")
        return "console.log('Error generating sector distribution chart');"

def generate_tree_map_chart(df):
    """Generate tree map chart based on sector and scheme details"""
    try:
        if not all(col in df.columns for col in ['Sector', 'Scheme Details', 'Market Value\n(INR)']):
            return "console.log('Tree map chart data not available');"

        df_clean = df.dropna(subset=['Sector', 'Scheme Details', 'Market Value\n(INR)'])
        df_clean = df_clean[df_clean['Market Value\n(INR)'] > 0]
        
        # Format scheme names
        df_clean['Formatted_Scheme'] = df_clean['Scheme Details'].apply(format_scheme_name)

        fig = px.treemap(
            df_clean,
            path=['Sector', 'Formatted_Scheme'],
            values='Market Value\n(INR)',
            title='Portfolio Distribution by Sector and Scheme'
        )

        fig.update_layout(
            paper_bgcolor='rgba(0,0,0,0)',
            plot_bgcolor='rgba(0,0,0,0)',
            font_color='#FFFFFF',
            title_font_color='#FFFFFF',
            title_x=0.5,
            margin=dict(l=20, r=20, t=50, b=20),
            height=600
        )

        fig.update_traces(
            textfont=dict(color='white', size=14),
            textposition="middle center"
        )

        return f"Plotly.newPlot('treeMapChart', {fig.to_json()});"

    except Exception as e:
        logging.error(f"Error generating tree map: {e}")
        return "console.log('Error generating tree map chart');"


def generate_risk_chart(df):
    try:
        required_columns = ['Scheme Details', 'NSE Risk']
        if not all(col in df.columns for col in required_columns):
            return "console.log('Risk chart data not available');"

        df_clean = df.drop_duplicates(subset=['Scheme Details'], keep='first')
        
        risk_categories = ['Low', 'Low to Moderate', 'Moderate', 'Moderately High', 'High', 'Very High']
        df_clean['NSE Risk'] = pd.Categorical(df_clean['NSE Risk'], categories=risk_categories, ordered=True)
        df_clean = df_clean[df_clean['NSE Risk'].notna()]

        df_clean['Size'] = 100
        
        # Format scheme names with line breaks
        df_clean['Formatted_Scheme'] = df_clean['Scheme Details'].apply(format_scheme_name)

        fig = px.treemap(
            df_clean,
            path=['NSE Risk', 'Formatted_Scheme'],
            values='Size',
            color='NSE Risk',
            color_discrete_map={
                'Low': 'rgba(46, 125, 50, 0.85)',
                'Low to Moderate': 'rgba(102, 187, 106, 0.85)',
                'Moderate': 'rgba(255, 152, 0, 0.85)',
                'Moderately High': 'rgba(245, 124, 0, 0.85)',
                'High': 'rgba(239, 83, 80, 0.85)',
                'Very High': 'rgba(183, 28, 28, 0.85)'
            }
        )

        fig.update_layout(
            title="Risk",
            paper_bgcolor='rgba(0,0,0,0)',
            plot_bgcolor='rgba(0,0,0,0)',
            font_color='#FFFFFF',
            title_font_color='#FFFFFF',
            title_x=0.5,
            margin=dict(l=20, r=20, t=50, b=20),
            showlegend=False,
            height=600
        )

        fig.update_traces(
            texttemplate=(
                '<b>%{label}</b><br><br>' +
                'Risk: %{parent}'
            ),
            hovertemplate=(
                '<b>%{label}</b><br>' +
                'Risk: %{parent}<br>' +
                '<extra></extra>'
            ),
            textposition="middle center",
            textfont=dict(
                color='#FFFFFF',
                family="Arial",
                size=14
            )
        )

        return f"Plotly.newPlot('riskAnalysisChart', {fig.to_json()});"

    except Exception as e:
        logging.error(f"Error generating risk tree chart: {e}")
        return "console.log('Error generating risk chart');"

def generate_portfolio_growth_chart(df):
    try:
        # Define scenarios and their colors
        scenarios = {
            'Expected': 12,  # 12% CAGR
            'Conservative': 9,  # 9% CAGR (12% - 3%)
            'Fixed Deposit': 7   # 7% CAGR (12% - 5%)
        }
        colors = {
            'Expected': '#4CAF50',
            'Conservative': '#2196F3',
            'Fixed Deposit': '#FF4B4B'
        }

        fig = go.Figure()
        max_values = []
        all_labels = []
        years = 10  # Fixed 10-year horizon
        
        # Get initial amount from dataframe
        market_col = next((col for col in df.columns if 'Market' in col), None)
        if not market_col:
            return "console.log('Portfolio growth chart data not available');"
            
        initial_amount = df[market_col].sum()

        for idx, (scenario, cagr) in enumerate(scenarios.items()):
            # Annual compounding calculation
            annual_rate = cagr / 100
            monthly_rate = annual_rate / 12
            months = years * 12
            
            # Calculate yearly values
            yearly_values = []
            for year in range(1, years + 1):
                # Lump sum growth (annual compounding)
                lump_sum = initial_amount * (1 + annual_rate) ** year
                yearly_values.append(lump_sum)

            if scenario != 'Fixed Deposit':
                # Generate monthly values with volatility
                monthly_values, yearly_point_values = add_monthly_volatility(yearly_values, base_volatility=0.15)
                
                # Create x-values for monthly data
                total_months = len(monthly_values)
                months = np.linspace(1, years, total_months)
                
                # Add volatile line with thinner lines and points
                fig.add_trace(go.Scatter(
                    x=months,
                    y=monthly_values,
                    name=f'{scenario} ({cagr}% CAGR)',
                    mode='lines+markers',
                    line=dict(
                        color=colors[scenario],
                        width=2.5,  # Made thinner
                        dash='solid'
                    ),
                    marker=dict(
                        color=colors[scenario],
                        size=4,  # Smaller markers
                    ),
                    hovertemplate='%{x:.1f} Years<br>Balance: ₹%{y:,.2f}<extra></extra>'
                ))

                # Add annotations for 3, 5, and 10 year data points
                for year_mark in [3, 5, 10]:
                    if year_mark <= years:
                        year_value = initial_amount * (1 + annual_rate) ** year_mark
                        fig.add_annotation(
                            x=year_mark,
                            y=year_value,
                            text=f"{format_indian_currency(year_value)}<br>({year_mark}Y)",
                            showarrow=True,
                            arrowhead=2,
                            arrowsize=1,
                            arrowwidth=2,
                            arrowcolor=colors[scenario],
                            bgcolor=colors[scenario],
                            bordercolor="white",
                            font=dict(color="white", size=10),
                            ay=-40,
                            ax=0
                        )

                max_values.extend(monthly_values)
            else:
                # Fixed Deposit (straight line) with thinner line and points
                fig.add_trace(go.Scatter(
                    x=list(range(1, years + 1)),
                    y=yearly_values,
                    name=f'{scenario} ({cagr}% CAGR)',
                    mode='lines+markers',
                    line=dict(
                        color=colors[scenario],
                        width=2.5,  # Made thinner
                        dash='dash'
                    ),
                    marker=dict(
                        color=colors[scenario],
                        size=4,  # Smaller markers
                    ),
                    hovertemplate='%{x} Years<br>Balance: ₹%{y:,.2f}<extra></extra>'
                ))

                # Add annotations for 3, 5, and 10 year data points for Fixed Deposit
                for year_mark in [3, 5, 10]:
                    if year_mark <= years:
                        year_value = initial_amount * (1 + annual_rate) ** year_mark
                        fig.add_annotation(
                            x=year_mark,
                            y=year_value,
                            text=f"{format_indian_currency(year_value)}<br>({year_mark}Y)",
                            showarrow=True,
                            arrowhead=2,
                            arrowsize=1,
                            arrowwidth=2,
                            arrowcolor=colors[scenario],
                            bgcolor=colors[scenario],
                            bordercolor="white",
                            font=dict(color="white", size=10),
                            ay=-40,
                            ax=0
                        )

                max_values.extend(yearly_values)

        # Update layout
        fig.update_layout(
            title=dict(
                text='Expected Annual Returns',
                font=dict(size=28, color='white', family='Arial'),
                x=0.5,
                y=0.95
            ),
            paper_bgcolor='rgba(0,0,0,0)',
            plot_bgcolor='rgba(0,0,0,0)',
            font_color='#FFFFFF',
            xaxis=dict(
                title='Year',
                showgrid=False,
                tickmode='linear',
                title_font=dict(size=18),
                dtick=1,
                range=[0.5, years + 0.5],
                tickfont=dict(size=16)
            ),
            yaxis=dict(
                title='Portfolio Value',
                showgrid=False,
                title_font=dict(size=18),
                tickfont=dict(size=16)
            ),
            legend=dict(
                bgcolor='rgba(23, 25, 24, 0.5)',
                bordercolor='#2d3131',
                borderwidth=1,
                font=dict(size=16),
                yanchor='top',
                y=0.99,
                xanchor='left',
                x=0.01
            ),
            margin=dict(l=100, r=100, t=100, b=80),
            hovermode='x unified',
            height=600
        )

        return f"Plotly.newPlot('portfolioGrowthChart', {fig.to_json()});"

    except Exception as e:
        logging.error(f"Error generating portfolio growth chart: {e}")
        return "console.log('Error generating portfolio growth chart');"

def generate_risk_return_scatter_chart(df):
    try:
        if not all(col in df.columns for col in ['Scheme Details', 'Alpha']):
            return "console.log('Risk-return scatter chart data not available');"

        df_clean = df.copy()
        df_clean["Alpha Category"] = df_clean["Alpha"].apply(
            lambda x: "Positive Alpha" if x > 0 else "Negative Alpha"
        )
        
        color_map = {"Positive Alpha": "#00FF00", "Negative Alpha": "#FE0B0B"}
        
        fig = px.scatter(
            df_clean,
            x="Scheme Details",
            y="Alpha",
            color="Alpha Category",
            color_discrete_map=color_map,
            title="Investment Performance: Scheme Details vs Alpha"
        )

        fig.update_traces(marker=dict(size=14, opacity=0.9, line=dict(width=1.5, color="#FFFFFF")))
        fig.update_layout(
            paper_bgcolor='rgba(0,0,0,0)',
            plot_bgcolor='rgba(0,0,0,0)',
            font=dict(family="Arial", size=16, color="#FFFFFF"),
            title=dict(text="Investment Performance: Scheme Details vs Alpha", font=dict(size=20, color="#FFFFFF"), x=0.5),
            xaxis=dict(title="Investment Schemes", tickangle=45, showgrid=False),
            yaxis=dict(title="Alpha (% Performance vs Benchmark)", showgrid=True, gridcolor="rgba(255, 255, 255, 0.15)", zeroline=True, zerolinecolor="#FFFFFF", zerolinewidth=2),
            height=600
        )

        return f"Plotly.newPlot('riskReturnChart', {fig.to_json()});"
        
    except Exception as e:
        logging.error(f"Error generating risk-return scatter plot: {e}")
        return "console.log('Error generating risk-return scatter chart');"

def generate_stacked_bar_chart(df):
    try:
        # Group by 'Scheme Details' and sum the values
        grouped_df = df.groupby("Scheme Details").agg(
            invested_value=("Invested Value\n(INR)", "sum"),
            gain=("Gain/Loss", lambda x: x[x >= 0].sum()),
            loss=("Gain/Loss", lambda x: abs(x[x < 0].sum()))
        ).reset_index()

        # Sort the DataFrame by 'invested_value' in descending order (removed .head(10))
        grouped_df = grouped_df.sort_values(by='invested_value', ascending=False)

        fig = go.Figure()

        # Add 'Invested Value' trace (blue color) with text inside bars
        fig.add_trace(
            go.Bar(
                x=grouped_df["Scheme Details"],
                y=grouped_df["invested_value"],
                name="Invested Value",
                marker_color="#1923FB",
                text=[format_indian_currency(val) for val in grouped_df["invested_value"]],
                textposition="inside",
                textfont=dict(color="white", size=12, family="Arial"),
            )
        )

        # Add 'Gain' trace (green color) with text on top of bars
        fig.add_trace(
            go.Bar(
                x=grouped_df["Scheme Details"],
                y=grouped_df["gain"],
                name="Gain",
                marker_color="#00FF00",
                text=[format_indian_currency(val) if val > 0 else "" for val in grouped_df["gain"]],
                textposition="outside",
                textfont=dict(color="#00FF00", size=12, family="Arial"),
            )
        )

        # Add 'Loss' trace (red color, downward)
        fig.add_trace(
            go.Bar(
                x=grouped_df["Scheme Details"],
                y=-grouped_df["loss"],
                name="Loss",
                marker_color="#FF0000",
            )
        )

        fig.update_layout(
            barmode="stack",
            paper_bgcolor='rgba(0,0,0,0)',
            plot_bgcolor='rgba(0,0,0,0)',
            title_text="Invested Value, Gain, and Loss by Scheme",
            font_color="#FFFFFF",
            title_font_color="#FFFFFF",
            xaxis_showgrid=False,
            yaxis_showgrid=False,
            xaxis_tickangle=45,  # Angle the x-axis labels for better readability
            bargap=0.2,
            xaxis=dict(
                showticklabels=True,  # Show x-axis labels (scheme names)
                tickfont=dict(size=10)  # Adjust font size for readability
            ),
            legend_title_text="",
            annotations=[
                dict(
                    x=1, y=0.93,
                    xref="paper", yref="paper",
                    xanchor="right", yanchor="bottom",
                    text=f"Total Invested: ₹{grouped_df['invested_value'].sum():,.2f}",
                    showarrow=False,
                    font=dict(color="#1923FB", size=12)
                ),
                dict(
                    x=1, y=0.87,
                    xref="paper", yref="paper",
                    xanchor="right", yanchor="bottom",
                    text=f"Total Gain: ₹{grouped_df['gain'].sum():,.2f}",
                    showarrow=False,
                    font=dict(color="#00FF00", size=12)
                ),
                dict(
                    x=1, y=0.80,
                    xref="paper", yref="paper",
                    xanchor="right", yanchor="bottom",
                    text=f"Total Loss: ₹{grouped_df['loss'].sum():,.2f}",
                    showarrow=False,
                    font=dict(color="#FF0000", size=12)
                )
            ]
        )

        return f"Plotly.newPlot('stackedBarChart', {fig.to_json()});"
    except Exception as e:
        logging.error(f"Error generating stacked bar chart: {e}")
        return "console.log('Error generating stacked bar chart');"

def generate_52_week_nav_chart(df):
    try:
        required_cols = ['Scheme Details', '52_Week_High_NAV', '52_Week_Low_NAV']
        if not all(col in df.columns for col in required_cols):
            return "console.log('52-week NAV chart data not available');"

        # Create an explicit copy of the DataFrame
        df_clean = df.copy()
        
        # Remove duplicates
        df_clean = df_clean.drop_duplicates(subset=['Scheme Details'])
        
        # Calculate percentage change using .loc
        df_clean.loc[:, 'pct_change'] = (
            (df_clean['52_Week_High_NAV'] - df_clean['52_Week_Low_NAV']) / 
            df_clean['52_Week_Low_NAV'] * 100
        ).round(2)
        
        # Sort by percentage change
        df_clean = df_clean.sort_values('pct_change', ascending=True)
        
        # Create figure
        fig = go.Figure()
        
        # Add bars for percentage change
        fig.add_trace(go.Bar(
            name='% Change Range',
            y=df_clean['Scheme Details'],
            x=df_clean['pct_change'],
            orientation='h',
            marker=dict(
                color='rgba(71, 169, 248, 0.6)',
                line=dict(color='rgba(71, 169, 248, 0.9)', width=1.5)
            ),
            hovertemplate='<b>%{y}</b><br>Change: %{x:.1f}%<extra></extra>'
        ))

        # Add text annotations for both low and high values
        annotations = []
        for idx, row in df_clean.iterrows():
            # Low value annotation
            annotations.append(
                dict(
                    x=0,
                    y=row['Scheme Details'],
                    text=f'₹{row["52_Week_Low_NAV"]:.2f}',
                    showarrow=False,
                    xanchor='right',
                    xshift=-15,
                    font=dict(
                        color='#ff6b6b',
                        size=12,
                        family='Arial'
                    )
                )
            )
            
            # High value annotation
            annotations.append(
                dict(
                    x=row['pct_change'],
                    y=row['Scheme Details'],
                    text=f'₹{row["52_Week_High_NAV"]:.2f}',
                    showarrow=False,
                    xanchor='left',
                    xshift=15,
                    font=dict(
                        color='#69db7c',
                        size=12,
                        family='Arial'
                    )
                )
            )
            
            # Percentage annotation in the middle of the bar
            annotations.append(
                dict(
                    x=row['pct_change']/2,
                    y=row['Scheme Details'],
                    text=f'{row["pct_change"]:.1f}%',
                    showarrow=False,
                    font=dict(
                        color='white',
                        size=12,
                        family='Arial',
                        weight='bold'
                    )
                )
            )
        
        fig.update_layout(
            title='52-Week NAV Range Analysis',
            paper_bgcolor='rgba(0,0,0,0)',
            plot_bgcolor='rgba(0,0,0,0)',
            font_color='white',
            showlegend=False,
            xaxis=dict(
                title='Percentage Change (%)',
                showgrid=False,
                zeroline=False,
                tickfont=dict(size=14, family='Arial')
            ),
            yaxis=dict(
                title='Fund Name',
                showgrid=False,
                zeroline=False,
                tickfont=dict(size=10, family='Arial')
            ),
            margin=dict(l=300, r=100, t=100, b=50),
            height=max(600, len(df_clean) * 45 + 150),
            annotations=annotations
        )
        
        return f"Plotly.newPlot('navPerformanceChart', {fig.to_json()});"
        
    except Exception as e:
        logging.error(f"Error generating 52-week NAV chart: {e}")
        return "console.log('Error generating 52-week NAV chart');"

def generate_avg_ar_returns_chart(df):
    try:
        if 'Avg_AR_Returns' not in df.columns or 'Scheme Details' not in df.columns:
            return "console.log('Average AR returns chart data not available');"

        df_clean = df.dropna(subset=['Avg_AR_Returns', 'Scheme Details']).sort_values('Avg_AR_Returns', ascending=False)

        fig = go.Figure(data=go.Bar(
            x=df_clean['Scheme Details'],
            y=df_clean['Avg_AR_Returns'],
            marker_color='#4CAF50',
            text=[f'{val:.1f}%' for val in df_clean['Avg_AR_Returns']],
            textposition='outside',
            textfont=dict(color='#4CAF50', size=12, family='Arial')
        ))

        fig.update_layout(
            title='Average Annual Returns by Scheme',
            paper_bgcolor='rgba(0,0,0,0)',
            plot_bgcolor='rgba(0,0,0,0)',
            font_color='#FFFFFF',
            xaxis=dict(
                title='Schemes',
                tickangle=45,
                showgrid=False,
                showline=False,
                tickfont=dict(size=10)
            ),
            yaxis=dict(
                title='Average Annual Returns (%)',
                showgrid=False,
                showline=False
            ),
            margin=dict(l=50, r=50, t=50, b=100),
            height=600
        )

        return f"Plotly.newPlot('avgArReturnsChart', {fig.to_json()});"

    except Exception as e:
        logging.error(f"Error generating avg AR returns chart: {e}")
        return "console.log('Error generating average AR returns chart');"

def generate_avg_sip_returns_chart(df):
    try:
        if 'Avg_SIP_Returns' not in df.columns or 'Scheme Details' not in df.columns:
            return "console.log('Average SIP returns chart data not available');"

        df_clean = df.dropna(subset=['Avg_SIP_Returns', 'Scheme Details']).sort_values('Avg_SIP_Returns', ascending=False)

        fig = go.Figure(data=go.Bar(
            x=df_clean['Scheme Details'],
            y=df_clean['Avg_SIP_Returns'],
            marker_color='#2196F3',
            text=[f'{val:.1f}%' for val in df_clean['Avg_SIP_Returns']],
            textposition='outside',
            textfont=dict(color='#2196F3', size=12, family='Arial')
        ))

        fig.update_layout(
            title='Average SIP Returns by Scheme',
            paper_bgcolor='rgba(0,0,0,0)',
            plot_bgcolor='rgba(0,0,0,0)',
            font_color='#FFFFFF',
            xaxis=dict(
                title='Schemes',
                tickangle=45,
                showgrid=False,
                showline=False,
                tickfont=dict(size=10)
            ),
            yaxis=dict(
                title='Average SIP Returns (%)',
                showgrid=False,
                showline=False
            ),
            margin=dict(l=50, r=50, t=50, b=100),
            height=600
        )

        return f"Plotly.newPlot('avgSipReturnsChart', {fig.to_json()});"

    except Exception as e:
        logging.error(f"Error generating avg SIP returns chart: {e}")
        return "console.log('Error generating average SIP returns chart');"

def generate_nse_risk_chart(df):
    try:
        if 'Overall Risk' in df.columns and 'Scheme Details' in df.columns:
            df_clean = df.drop_duplicates(subset=['Scheme Details'], keep='first')
            risk_categories = ['High', 'Moderate', 'Low']
            df_clean['Risk'] = pd.Categorical(df_clean['Overall Risk'], categories=risk_categories, ordered=True)
            df_clean = df_clean[df_clean['Risk'].notna()]
            df_clean['Size'] = 100
            df_clean['Formatted_Scheme'] = df_clean['Scheme Details'].apply(format_scheme_name)

            fig = px.treemap(
                df_clean,
                path=['Risk', 'Formatted_Scheme'],
                values='Size',
                color='Risk',
                color_discrete_map={
                    'Low': 'rgba(76, 175, 80, 0.85)',
                    'Moderate': 'rgba(255, 165, 0, 0.85)',
                    'High': 'rgba(255, 99, 71, 0.85)'
                }
            )
        else:
            # Fallback chart
            risk_col = next((col for col in ['Beta', 'Standard Deviation'] if col in df.columns), None)
            if not risk_col:
                return "console.log('NSE risk chart data not available');"
                
            df_clean = df.dropna(subset=[risk_col]).sort_values(risk_col, ascending=True).tail(15)
            
            fig = go.Figure(data=go.Bar(
                x=df_clean[risk_col],
                y=df_clean['Scheme Details'],
                orientation='h',
                marker_color='#FF6B35'
            ))

        fig.update_layout(
            title="Risk Analysis",
            paper_bgcolor='rgba(0,0,0,0)',
            plot_bgcolor='rgba(0,0,0,0)',
            font_color="#FFFFFF",
            title_font_color="#FFFFFF",
            margin=dict(l=300, r=50, t=50, b=50),
            height=600
        )

        return f"Plotly.newPlot('nseRiskChart', {fig.to_json()});"

    except Exception as e:
        logging.error(f"Error generating NSE risk chart: {e}")
        return "console.log('Error generating NSE risk chart');"

def process_fund_analysis(df):
    """Process fund analysis data for table display"""
    try:
        scheme_col = next((col for col in df.columns if 'Scheme' in col), None)
        if not scheme_col:
            return []
        
        fund_analysis = []
        for _, row in df.iterrows():
            analysis_row = {
                'scheme_name': row.get(scheme_col, 'N/A'),
                'alpha': f"{row.get('Alpha', 0):.2f}" if pd.notna(row.get('Alpha')) else 'N/A',
                'beta': f"{row.get('Beta', 0):.2f}" if pd.notna(row.get('Beta')) else 'N/A',
                'standard_deviation': f"{row.get('Standard Deviation', 0):.2f}" if pd.notna(row.get('Standard Deviation')) else 'N/A',
                'sharpe_ratio': f"{row.get('Sharpe ratio', 0):.2f}" if pd.notna(row.get('Sharpe ratio')) else 'N/A',
                'sortino': f"{row.get('Sortino', 0):.2f}" if pd.notna(row.get('Sortino')) else 'N/A',
                'expense_ratio': f"{row.get('Expense ratio (%)', 0):.2f}" if pd.notna(row.get('Expense ratio (%)')) else 'N/A'
            }
            fund_analysis.append(analysis_row)
        
        return fund_analysis  # Removed limit - show all funds
    
    except Exception as e:
        logging.error(f"Error processing fund analysis: {e}")
        return []

def process_fund_comparisons(df):
    """Process fund comparison data"""
    try:
        # Define column name outside f-string
        market_value_col = 'Market Value\n(INR)'
        
        # Check if required columns exist
        required_columns = ['Scheme Details', market_value_col, 'Avg_AR_Returns', 'top_fund', 'top_fund_Avg_AR_Returns']
        missing_columns = [col for col in required_columns if col not in df.columns]
        if missing_columns:
            logging.warning(f"Missing columns for fund comparison: {missing_columns}")
            return []
        
        # Calculate 10-year projected values for each scheme
        df_calc = df.copy()
        
        # Filter out rows with NaN values in critical columns
        df_calc = df_calc.dropna(subset=required_columns)
        
        # Additional filter to remove rows where scheme details or top fund are 'nan' strings
        df_calc = df_calc[df_calc['Scheme Details'].astype(str).str.lower() != 'nan']
        df_calc = df_calc[df_calc['top_fund'].astype(str).str.lower() != 'nan']
        
        if df_calc.empty:
            logging.warning("No valid data for fund comparison table")
            return []
        
        # Calculate 10-year projected value for current scheme
        df_calc['current_10yr_value'] = df_calc[market_value_col] * ((1 + df_calc['Avg_AR_Returns']/100) ** 10)
        
        # Calculate 10-year projected value for top fund
        df_calc['top_fund_10yr_value'] = df_calc[market_value_col] * ((1 + df_calc['top_fund_Avg_AR_Returns']/100) ** 10)
        
        # Sort by invested value in descending order
        df_calc = df_calc.sort_values(by=market_value_col, ascending=False)
        
        # Create table data
        table_data = []
        total_investment = 0
        total_curr_10y = 0
        total_top_10y = 0
        total_additional_gain = 0
        
        for idx, row in df_calc.iterrows():
            # Calculate additional gain
            additional_gain = row['top_fund_10yr_value'] - row['current_10yr_value']
            gain_percentage = (additional_gain / row['current_10yr_value']) * 100 if row['current_10yr_value'] > 0 else 0
            
            # Add to totals
            total_investment += row[market_value_col]
            total_curr_10y += row['current_10yr_value']
            total_top_10y += row['top_fund_10yr_value']
            total_additional_gain += additional_gain
            
            table_row = {
                'current_scheme': str(row['Scheme Details'])[:40] + "..." if len(str(row['Scheme Details'])) > 40 else str(row['Scheme Details']),
                'top_fund': str(row['top_fund'])[:40] + "..." if len(str(row['top_fund'])) > 40 else str(row['top_fund']),
                'current_investment': format_large_numbers(row[market_value_col]),
                'current_returns': f"{row['Avg_AR_Returns']:.2f}%",
                'top_fund_returns': f"{row['top_fund_Avg_AR_Returns']:.2f}%",
                'current_10y_projection': format_large_numbers(row['current_10yr_value']),
                'top_fund_10y_projection': format_large_numbers(row['top_fund_10yr_value']),
                'additional_gain': format_large_numbers(additional_gain),
                'gain_percentage': f"{gain_percentage:.2f}%"
            }
            table_data.append(table_row)
        
        # Store totals for later use
        global fund_comparison_totals
        fund_comparison_totals = {
            'total_investment': format_large_numbers(total_investment),
            'total_curr_10y': format_large_numbers(total_curr_10y),
            'total_top_10y': format_large_numbers(total_top_10y),
            'total_additional_gain': format_large_numbers(total_additional_gain)
        }
        
        return table_data
        
    except Exception as e:
        logging.error(f"Error processing fund comparison data: {e}")
        return []


def generate_fund_comparison_chart(df):
    try:
        # Calculate 10-year projected values for each scheme
        df_calc = df.copy()
        
        # Filter out rows with NaN values in critical columns
        df_calc = df_calc.dropna(subset=['Scheme Details', 'Market Value\n(INR)', 'Avg_AR_Returns', 'top_fund', 'top_fund_Avg_AR_Returns'])
        
        # Additional filter to remove rows where scheme details or top fund are 'nan' strings
        df_calc = df_calc[df_calc['Scheme Details'].astype(str).str.lower() != 'nan']
        df_calc = df_calc[df_calc['top_fund'].astype(str).str.lower() != 'nan']
        
        # Calculate 10-year projected value for current scheme
        df_calc['current_10yr_value'] = df_calc['Market Value\n(INR)'] * ((1 + df_calc['Avg_AR_Returns']/100) ** 10)
        
        # Calculate 10-year projected value for top fund
        df_calc['top_fund_10yr_value'] = df_calc['Market Value\n(INR)'] * ((1 + df_calc['top_fund_Avg_AR_Returns']/100) ** 10)
        
        # Sort by invested value in descending order
        df_calc = df_calc.sort_values(by='Market Value\n(INR)', ascending=False)
        
        # Create paired data structure
        current_values = []
        top_fund_values = []
        current_names = []
        top_fund_names = []
        x_positions_current = []
        x_positions_top = []
        
        # Collect data from dataframe
        for idx, (i, row) in enumerate(df_calc.iterrows()):
            current_values.append(row['current_10yr_value'])
            top_fund_values.append(row['top_fund_10yr_value'])
            current_names.append(str(row['Scheme Details'])[:30] + "..." if len(str(row['Scheme Details'])) > 30 else str(row['Scheme Details']))
            top_fund_names.append(str(row['top_fund'])[:30] + "..." if len(str(row['top_fund'])) > 30 else str(row['top_fund']))
            
            # Create paired positions (0,1), (3,4), (6,7), etc.
            x_positions_current.append(idx * 3)      # 0, 3, 6, 9...
            x_positions_top.append(idx * 3 + 1)     # 1, 4, 7, 10...
        
        fig = go.Figure()
        
        # Add current scheme bars
        fig.add_trace(
            go.Bar(
                x=x_positions_current,
                y=current_values,
                name="Current Scheme (10Y Projection)",
                marker_color="#2169DB",  # Keep the blue color
                text=[format_large_numbers(val) for val in current_values],
                textposition='outside',
                textfont=dict(color='white', size=18),  # Changed to white text
                width=0.8
            )
        )
        
        # Add top fund bars
        fig.add_trace(
            go.Bar(
                x=x_positions_top,
                y=top_fund_values,
                name="Top Fund (10Y Projection)",
                marker_color="#30A46C",  # Keep the green color
                text=[format_large_numbers(val) for val in top_fund_values],
                textposition='outside',
                textfont=dict(color='white', size=18),  # Changed to white text
                width=0.8
            )
        )
        
        # Calculate totals for annotations
        total_current_projection = df_calc['current_10yr_value'].sum()
        total_top_fund_projection = df_calc['top_fund_10yr_value'].sum()
        total_invested = df_calc['Market Value\n(INR)'].sum()
        
        # Create x-axis tick labels and positions
        all_tick_positions = []
        all_tick_labels = []
        
        for idx in range(len(current_names)):
            all_tick_positions.extend([x_positions_current[idx], x_positions_top[idx]])
            all_tick_labels.extend([current_names[idx], top_fund_names[idx]])
        
        # Find the maximum value to determine appropriate tick intervals
        max_value = max(max(current_values), max(top_fund_values))
        
        # Create custom y-axis ticks
        if max_value >= 10000000:  # If max value is in crores
            tick_interval = max_value / 8
            tick_vals = [i * tick_interval for i in range(9)]
        elif max_value >= 100000:  # If max value is in lakhs
            tick_interval = max_value / 8
            tick_vals = [i * tick_interval for i in range(9)]
        else:  # If max value is in thousands
            tick_interval = max_value / 8
            tick_vals = [i * tick_interval for i in range(9)]
        
        fig.update_layout(
            barmode="group",
            paper_bgcolor="rgba(0,0,0,0)",  # Changed to transparent background
            plot_bgcolor="rgba(0,0,0,0)",   # Changed to transparent background
            title_text="10-Year Projected Returns: Current Schemes vs Top Funds",
            font_color="white",             # Changed to white text
            title_font_color="white",       # Changed to white text
            xaxis_showgrid=False,
            yaxis_showgrid=False,
            bargap=0.2,  # Space between groups
            bargroupgap=0.1,  # Space within groups
            xaxis=dict(
                tickmode='array',
                tickvals=all_tick_positions,
                ticktext=all_tick_labels,
                tickangle=-45,
                title="Schemes",
                title_font_color="white",   # Changed to white text
                title_font=dict(size=18),
                tickfont=dict(size=14, color="white")  # Changed to white text
            ),
            yaxis=dict(
                title="Projected Value (INR)",
                title_font_color="white",   # Changed to white text
                showgrid=False,
                zeroline=True,
                zerolinecolor="white",      # Changed to white
                zerolinewidth=1,
                title_font=dict(size=18),
                tickfont=dict(size=14, color="white"),  # Changed to white text
                tickmode='array',
                tickvals=tick_vals,
                ticktext=[format_indian_currency(val) for val in tick_vals]
            ),
            legend_title_text="",
            legend=dict(
                orientation="h",
                yanchor="bottom",
                y=1.02,
                xanchor="right",
                x=1,
                bgcolor="rgba(0,0,0,0.3)",  # Semi-transparent dark background
                bordercolor="white",        # Changed to white border
                font=dict(size=12, color="white")  # Changed to white text
            ),
            annotations=[
                dict(
                    x=1, y=0.95,
                    xref="paper", yref="paper",
                    xanchor="right", yanchor="bottom",
                    text=f"Total Invested: {format_indian_currency(total_invested)}",
                    showarrow=False,
                    font=dict(color="#2169DB", size=12),
                    bgcolor="rgba(0,0,0,0.3)",  # Semi-transparent dark background
                    bordercolor="white",        # Changed to white border
                    borderwidth=1
                ),
                dict(
                    x=1, y=0.90,
                    xref="paper", yref="paper",
                    xanchor="right", yanchor="bottom",
                    text=f"Current Portfolio (10Y): {format_indian_currency(total_current_projection)}",
                    showarrow=False,
                    font=dict(color="#2169DB", size=12),
                    bgcolor="rgba(0,0,0,0.3)",  # Semi-transparent dark background
                    bordercolor="white",        # Changed to white border
                    borderwidth=1
                ),
                dict(
                    x=1, y=0.85,
                    xref="paper", yref="paper",
                    xanchor="right", yanchor="bottom",
                    text=f"Top Funds Portfolio (10Y): {format_indian_currency(total_top_fund_projection)}",
                    showarrow=False,
                    font=dict(color="#30A46C", size=12),
                    bgcolor="rgba(0,0,0,0.3)",  # Semi-transparent dark background
                    bordercolor="white",        # Changed to white border
                    borderwidth=1
                ),
                dict(
                    x=1, y=0.80,
                    xref="paper", yref="paper",
                    xanchor="right", yanchor="bottom",
                    text=f"Potential Additional Gain: {format_indian_currency(total_top_fund_projection - total_current_projection)}",
                    showarrow=False,
                    font=dict(color="#E02D3C", size=12),
                    bgcolor="rgba(0,0,0,0.3)",  # Semi-transparent dark background
                    bordercolor="white",        # Changed to white border
                    borderwidth=1
                )
            ]
        )
        
        return fig
        
    except Exception as e:
        logging.error(f"Error generating double bar chart: {e}")
        raise

def standardize_dataframe_for_charts(df):
    """
    Standardize dataframe column names to match what create_charts report_ functions expect
    """
    try:
        df_standardized = df.copy()
        
        # Map common column variations to expected names
        column_mappings = {
            'Scheme Details': ['Scheme', 'scheme', 'Scheme Name', 'scheme_name', 'Fund Name', 'fund_name'],
            'Invested Value\n(INR)': ['Invested', 'invested', 'Investment', 'investment', 'Invested Value', 'invested_value'],
            'Market Value\n(INR)': ['Market', 'market', 'Current Value', 'current_value', 'Market Value', 'market_value'],
            'Gain/Loss': ['Gain', 'gain', 'Loss', 'loss', 'PnL', 'pnl', 'Profit/Loss'],
            'Sector': ['sector', 'SECTOR', 'Asset Class', 'asset_class'],
            'Category': ['category', 'CATEGORY', 'Sub Category', 'sub_category'],
            'Avg_AR_Returns': ['Returns', 'returns', 'Annual Returns', 'annual_returns', 'CAGR', 'cagr'],
            'Avg_SIP_Returns': ['SIP Returns', 'sip_returns', 'SIP CAGR', 'sip_cagr'],
            'Alpha': ['alpha', 'ALPHA'],
            'Beta': ['beta', 'BETA'],
            'Sharpe ratio': ['Sharpe', 'sharpe', 'Sharpe Ratio', 'sharpe_ratio'],
            'Sortino': ['sortino', 'Sortino Ratio', 'sortino_ratio'],
            '52_Week_High_NAV': ['52 Week High', '52_week_high', '52W High', '52w_high'],
            '52_Week_Low_NAV': ['52 Week Low', '52_week_low', '52W Low', '52w_low'],
        }
        
        # Apply mappings
        for target_col, possible_cols in column_mappings.items():
            # First check if target column already exists
            if target_col in df_standardized.columns:
                continue
                
            # Look for matching columns
            for col in df_standardized.columns:
                if any(possible_col.lower() in col.lower() for possible_col in possible_cols):
                    df_standardized[target_col] = df_standardized[col]
                    break
        
        # Add missing columns with default values if they don't exist
        default_values = {
            'Scheme Details': df_standardized.index.astype(str) if 'Scheme Details' not in df_standardized.columns else None,
            'Sector': 'Equity' if 'Sector' not in df_standardized.columns else None,
            'Category': 'Large Cap' if 'Category' not in df_standardized.columns else None,
            'Avg_AR_Returns': 12.0 if 'Avg_AR_Returns' not in df_standardized.columns else None,
            'Avg_SIP_Returns': 14.0 if 'Avg_SIP_Returns' not in df_standardized.columns else None,
            'Alpha': 2.0 if 'Alpha' not in df_standardized.columns else None,
            'Beta': 1.0 if 'Beta' not in df_standardized.columns else None,
            'Sharpe ratio': 1.2 if 'Sharpe ratio' not in df_standardized.columns else None,
            'Sortino': 1.5 if 'Sortino' not in df_standardized.columns else None,
            '52_Week_High_NAV': 150.0 if '52_Week_High_NAV' not in df_standardized.columns else None,
            '52_Week_Low_NAV': 120.0 if '52_Week_Low_NAV' not in df_standardized.columns else None,
        }
        
        for col, default_val in default_values.items():
            if col not in df_standardized.columns and default_val is not None:
                df_standardized[col] = default_val
        
        # Calculate Gain/Loss if it doesn't exist
        if ('Gain/Loss' not in df_standardized.columns and 
            'Invested Value\n(INR)' in df_standardized.columns and 
            'Market Value\n(INR)' in df_standardized.columns):
            df_standardized['Gain/Loss'] = (df_standardized['Market Value\n(INR)'] - 
                                          df_standardized['Invested Value\n(INR)'])
        
        # Ensure numeric columns are properly typed
        numeric_cols = ['Invested Value\n(INR)', 'Market Value\n(INR)', 'Gain/Loss', 
                       'Avg_AR_Returns', 'Avg_SIP_Returns', 'Alpha', 'Beta', 
                       'Sharpe ratio', 'Sortino', '52_Week_High_NAV', '52_Week_Low_NAV']
        
        for col in numeric_cols:
            if col in df_standardized.columns:
                df_standardized[col] = pd.to_numeric(df_standardized[col], errors='coerce').fillna(0)
        
        logging.info(f"Standardized dataframe columns: {list(df_standardized.columns)}")
        return df_standardized
        
    except Exception as e:
        logging.error(f"Error standardizing dataframe: {e}")
        return df

def process_portfolio_data(df):
    try:
        # Extract client information - check for both lowercase and uppercase column names
        client_info = None
        name_col = None
        pan_col = None
        
        # Find name column (case-insensitive)
        for col in df.columns:
            if col.lower() == 'name':
                name_col = col
                break
        
        # Find PAN column (case-insensitive)
        for col in df.columns:
            if col.lower() == 'pan':
                pan_col = col
                break
        
        if name_col and pan_col:
            # Extract name
            raw_name = df[name_col].iloc[0] if not pd.isna(df[name_col].iloc[0]) else 'N/A'
            
            # Extract PAN and clean it (remove "PAN: " prefix if present)
            raw_pan = df[pan_col].iloc[0] if not pd.isna(df[pan_col].iloc[0]) else 'N/A'
            if raw_pan != 'N/A' and isinstance(raw_pan, str):
                # Remove "PAN: " prefix if present
                clean_pan = raw_pan.replace("PAN: ", "").strip()
            else:
                clean_pan = 'N/A'
            
            client_info = {
                'name': raw_name,
                'pan': clean_pan
            }
        
        # Calculate summary metrics
        invested_col = next((col for col in df.columns if 'Invested' in col), None)
        market_col = next((col for col in df.columns if 'Market' in col), None)
        
        if invested_col and market_col:
            total_invested = df[invested_col].sum()
            current_value = df[market_col].sum()
            gain_loss_amount = current_value - total_invested
            gain_percentage = (gain_loss_amount / total_invested) * 100 if total_invested > 0 else 0
            
            summary = {
                'total_invested': format_indian_currency_exact(total_invested),
                'current_value': format_indian_currency(current_value),
                'gain_loss': format_indian_currency(gain_loss_amount),
                'gain_loss_amount': gain_loss_amount,
                'gain_percentage': round(gain_percentage, 2)
            }
        else:
            summary = {
                'total_invested': '₹0',
                'current_value': '₹0', 
                'gain_loss': '₹0',
                'gain_loss_amount': 0,
                'gain_percentage': 0
            }
        
        return client_info, summary, df
    
    except Exception as e:
        logging.error(f"Error processing portfolio data: {e}")
        return None, None, df

def generate_portfolio_allocation_chart(df):
    """Generate portfolio allocation donut chart"""
    try:
        scheme_col = next((col for col in df.columns if 'Scheme' in col), None)
        value_col = next((col for col in df.columns if 'Market' in col), None)
        
        if not scheme_col or not value_col:
            return "console.log('Portfolio allocation chart data not available');"
        
        # Group by scheme and sum values
        allocation_data = df.groupby(scheme_col)[value_col].sum().sort_values(ascending=False)
        
        fig = go.Figure(data=[go.Pie(
            labels=allocation_data.index,
            values=allocation_data.values,
            hole=0.4,
            textinfo='label+percent',
            textposition='outside',
            marker_colors=px.colors.qualitative.Set3
        )])
        
        fig.update_layout(
            title='Portfolio Allocation by Scheme',
            plot_bgcolor='#171918',
            paper_bgcolor='#171918',
            font_color='white',
            title_font_size=20,
            showlegend=False,
            height=500
        )
        
        return f"Plotly.newPlot('portfolioAllocationChart', {fig.to_json()});"
    
    except Exception as e:
        logging.error(f"Error generating portfolio allocation chart: {e}")
        return "console.log('Error generating portfolio allocation chart');"

def generate_sector_distribution_chart(df):
    """Generate sector distribution chart"""
    try:
        sector_col = next((col for col in df.columns if 'Sector' in col), None)
        value_col = next((col for col in df.columns if 'Market' in col), None)
        
        if not sector_col or not value_col:
            return "console.log('Sector distribution chart data not available');"
        
        # Group by sector and sum values
        sector_data = df.groupby(sector_col)[value_col].sum().sort_values(ascending=False)
        
        fig = go.Figure(data=[go.Bar(
            x=sector_data.values,
            y=sector_data.index,
            orientation='h',
            marker_color='rgba(59, 130, 246, 0.8)'
        )])
        
        fig.update_layout(
            title='Sector Distribution',
            plot_bgcolor='#171918',
            paper_bgcolor='#171918',
            font_color='white',
            title_font_size=20,
            xaxis_title='Market Value (₹)',
            yaxis_title='Sector',
            height=600
        )
        
        return f"Plotly.newPlot('sectorDistributionChart', {fig.to_json()});"
    
    except Exception as e:
        logging.error(f"Error generating sector distribution chart: {e}")
        return "console.log('Error generating sector distribution chart');"

def generate_performance_chart(df):
    try:
        required_columns = ['Scheme Details', 'Alpha']
        if not all(col in df.columns for col in required_columns):
            return "console.log('Performance chart data not available');"

        df_clean = df.drop_duplicates(subset=['Scheme Details'], keep='first')
        
        # Clean and filter data
        df_clean = df_clean[df_clean['Alpha'].notna()]
        df_clean = df_clean[df_clean['Alpha'].apply(lambda x: isinstance(x, (int, float)))]
        df_clean = df_clean[df_clean['Scheme Details'].notna()]
        
        # Replace np.select with direct assignment
        df_clean['Performance'] = 'Unknown'  # Default value
        df_clean.loc[df_clean['Alpha'] < 0, 'Performance'] = 'Negative'
        df_clean.loc[(df_clean['Alpha'] >= 0) & (df_clean['Alpha'] < 3), 'Performance'] = 'Moderate'
        df_clean.loc[df_clean['Alpha'] >= 3, 'Performance'] = 'High'

        df_clean['Size'] = 100
        
        # Format scheme names with line breaks
        df_clean['Formatted_Scheme'] = df_clean['Scheme Details'].apply(format_scheme_name)

        fig = px.treemap(
            df_clean,
            path=['Performance', 'Formatted_Scheme'],
            values='Size',
            color='Performance',
            color_discrete_map={
                'Negative': 'rgba(239, 83, 80, 0.85)',
                'Moderate': 'rgba(255, 152, 0, 0.85)',
                'High': 'rgba(46, 125, 50, 0.85)'
            },
            custom_data=['Alpha']
        )

        fig.update_layout(
            title="Performance Analysis",
            paper_bgcolor='rgba(0,0,0,0)',
            plot_bgcolor='rgba(0,0,0,0)',
            font_color='#FFFFFF',
            title_font_color='#FFFFFF',
            title_x=0.5,
            margin=dict(l=20, r=20, t=50, b=20),
            height=600,
            showlegend=False
        )

        fig.update_traces(
            texttemplate=(
                '<b>%{label}</b><br><br>' +
                'Alpha: %{customdata[0]:.2f}'
            ),
            hovertemplate=(
                '<b>%{label}</b><br>' +
                'Alpha: %{customdata[0]:.2f}<br>' +
                'Performance: %{parent}<br>' +
                '<extra></extra>'
            ),
            textposition="middle center",
            textfont=dict(
                color='#FFFFFF',
                family="Arial",
                size=14
            ),
            tiling=dict(
                packing='binary',
                squarifyratio=1.5,
                pad=5
            )
        )

        return f"Plotly.newPlot('performanceChart', {fig.to_json()});"

    except Exception as e:
        logging.error(f"Error generating performance treemap: {e}")
        return "console.log('Error generating performance chart');"

def generate_risk_analysis_chart(df):
    try:
        required_columns = ['Scheme Details', 'NSE Risk']
        if not all(col in df.columns for col in required_columns):
            return "console.log('Risk chart data not available');"

        df_clean = df.drop_duplicates(subset=['Scheme Details'], keep='first')
        
        risk_categories = ['Low', 'Low to Moderate', 'Moderate', 'Moderately High', 'High', 'Very High']
        df_clean['NSE Risk'] = pd.Categorical(df_clean['NSE Risk'], categories=risk_categories, ordered=True)
        df_clean = df_clean[df_clean['NSE Risk'].notna()]

        df_clean['Size'] = 100
        
        # Format scheme names with line breaks
        df_clean['Formatted_Scheme'] = df_clean['Scheme Details'].apply(format_scheme_name)

        fig = px.treemap(
            df_clean,
            path=['NSE Risk', 'Formatted_Scheme'],
            values='Size',
            color='NSE Risk',
            color_discrete_map={
                'Low': 'rgba(46, 125, 50, 0.85)',
                'Low to Moderate': 'rgba(102, 187, 106, 0.85)',
                'Moderate': 'rgba(255, 152, 0, 0.85)',
                'Moderately High': 'rgba(245, 124, 0, 0.85)',
                'High': 'rgba(239, 83, 80, 0.85)',
                'Very High': 'rgba(183, 28, 28, 0.85)'
            }
        )

        fig.update_layout(
            title="Risk",
            paper_bgcolor='rgba(0,0,0,0)',
            plot_bgcolor='rgba(0,0,0,0)',
            font_color='#FFFFFF',
            title_font_color='#FFFFFF',
            title_x=0.5,
            margin=dict(l=20, r=20, t=50, b=20),
            showlegend=False,
            height=600
        )

        fig.update_traces(
            texttemplate=(
                '<b>%{label}</b><br><br>' +
                'Risk: %{parent}'
            ),
            hovertemplate=(
                '<b>%{label}</b><br>' +
                'Risk: %{parent}<br>' +
                '<extra></extra>'
            ),
            textposition="middle center",
            textfont=dict(
                color='#FFFFFF',
                family="Arial",
                size=14
            )
        )

        return f"Plotly.newPlot('riskAnalysisChart', {fig.to_json()});"

    except Exception as e:
        logging.error(f"Error generating risk tree chart: {e}")
        return "console.log('Error generating risk chart');"

# Routes
@app.route('/')

def dashboard():
    """Main dashboard route (user-specific)"""
    global uploaded_df, client_data
    from flask import session
    username = session.get('username')
    upload_dir, output_dir = get_user_dirs()
    file_param = request.args.get('file')
    if file_param and output_dir:
        try:
            file_path = os.path.join(output_dir, file_param)
            if os.path.exists(file_path) and file_param.endswith('.xlsx'):
                uploaded_df = pd.read_excel(file_path)
                show_upload = False
            else:
                show_upload = True
        except Exception as e:
            logging.error(f"Error loading file {file_param}: {e}")
            show_upload = True
    else:
        show_upload = uploaded_df is None

    if uploaded_df is None:
        return render_template_string(HTML_TEMPLATE, uploaded_data=False, show_upload=show_upload)

    try:
        # Process the data
        client_info, summary, processed_df = process_portfolio_data(uploaded_df)
        fund_analysis = process_fund_analysis(processed_df)
        fund_comparisons = process_fund_comparisons(processed_df)

        # Create masked PAN for UI display
        if client_info and client_info.get('pan'):
            client_info_for_ui = client_info.copy()
            client_info_for_ui['pan'] = mask_pan_for_display(client_info['pan'])
        else:
            client_info_for_ui = client_info

        # Generate all charts
        portfolio_allocation_chart = generate_donut_chart(processed_df)
        sector_distribution_chart = generate_pie_chart(processed_df)
        tree_map_chart = generate_tree_map_chart(processed_df)

        # Use dashboard functions for dashboard display (dark theme)
        performance_chart_fig = generate_performance_chart(processed_df)
        performance_chart = performance_chart_fig if isinstance(performance_chart_fig, str) else f"Plotly.newPlot('performanceChart', {performance_chart_fig.to_json()});"

        risk_analysis_chart_fig = generate_risk_analysis_chart(processed_df)
        risk_analysis_chart = risk_analysis_chart_fig if isinstance(risk_analysis_chart_fig, str) else f"Plotly.newPlot('riskAnalysisChart', {risk_analysis_chart_fig.to_json()});"

        fund_comparison_chart_fig = generate_fund_comparison_chart(processed_df)
        fund_comparison_chart = fund_comparison_chart_fig if isinstance(fund_comparison_chart_fig, str) else f"Plotly.newPlot('fundComparisonChart', {fund_comparison_chart_fig.to_json()});"

        portfolio_growth_chart = generate_portfolio_growth_chart(processed_df)
        risk_return_chart = generate_risk_return_scatter_chart(processed_df)
        stacked_bar_chart = generate_stacked_bar_chart(processed_df)
        nav_performance_chart = generate_52_week_nav_chart(processed_df)
        avg_ar_returns_chart = generate_avg_ar_returns_chart(processed_df)
        avg_sip_returns_chart = generate_avg_sip_returns_chart(processed_df)
        nse_risk_chart = generate_nse_risk_chart(processed_df)

        # Get user logo for PDF generation
        user_logo = get_user_logo()

        return render_template_string(
            HTML_TEMPLATE,
            uploaded_data=True,
            from_portfolio=bool(file_param),
            client_info=client_info_for_ui,
            summary=summary,
            fund_analysis=fund_analysis,
            fund_comparisons=fund_comparisons,
            fund_comparison_totals=fund_comparison_totals,
            portfolio_allocation_chart=portfolio_allocation_chart,
            sector_distribution_chart=sector_distribution_chart,
            tree_map_chart=tree_map_chart,
            performance_chart=performance_chart,
            risk_analysis_chart=risk_analysis_chart,
            portfolio_growth_chart=portfolio_growth_chart,
            risk_return_chart=risk_return_chart,
            stacked_bar_chart=stacked_bar_chart,
            nav_performance_chart=nav_performance_chart,
            avg_ar_returns_chart=avg_ar_returns_chart,
            avg_sip_returns_chart=avg_sip_returns_chart,
            nse_risk_chart=nse_risk_chart,
            fund_comparison_chart=fund_comparison_chart,
            user_logo=user_logo
        )

    except Exception as e:
        logging.error(f"Error in dashboard route: {e}")
        return render_template_string(HTML_TEMPLATE, uploaded_data=False, error="Error processing data")

@app.route('/upload', methods=['POST'])
def upload_file():
    """Handle file upload"""
    global uploaded_df, client_data
    
    if 'file' not in request.files:
        return jsonify({'error': 'No file selected'}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400
    
    if file and file.filename.lower().endswith(('.xlsx', '.xls')):
        try:
            # Read the Excel file
            uploaded_df = pd.read_excel(file)
            logging.info(f"File uploaded successfully. Shape: {uploaded_df.shape}")
            return jsonify({'success': True})
        
        except Exception as e:
            logging.error(f"Error reading Excel file: {e}")
            return jsonify({'error': 'Error reading Excel file'}), 400
    
    return jsonify({'error': 'Invalid file format'}), 400

@app.route('/download/pdf', methods=['POST'])
def download_pdf():
    """Generate and download PDF report in withdrawal page format"""
    global uploaded_df
    
    if uploaded_df is None:
        return jsonify({'error': 'No data available'}), 400
    
    try:
        # Process the data
        client_info, summary, processed_df = process_portfolio_data(uploaded_df)
        
        # Standardize dataframe for chart functions
        standardized_df = standardize_dataframe_for_charts(processed_df)
        
        # Check if recommendations should be included
        include_recommendations = request.form.get('include_recommendations', 'false').lower() == 'true'
        
        # Generate all charts using create_charts report functions
        charts = []
        
        try:
            # Use the report_ prefixed functions from create_charts for PDF (light theme)
            charts.extend([
                create_charts.report_generate_pie_chart(standardized_df),
                create_charts.report_generate_tree_map(standardized_df),
                create_charts.report_generate_stacked_bar_chart(standardized_df),
                create_charts.report_generate_line_chart(standardized_df),
                create_charts.report_generate_scatter_plot(standardized_df),
                create_charts.report_generate_52_week_nav_chart(standardized_df),
                create_charts.report_generate_avg_ar_returns_chart(standardized_df),
                create_charts.report_generate_avg_sip_returns_chart(standardized_df),
            ])
            
            # Add performance and risk charts using report functions (light theme for PDF)
            try:
                # Use report functions for PDF
                performance_chart_fig = create_charts.report_generate_performance_chart(processed_df)
                charts.append(performance_chart_fig)
            except Exception as e:
                logging.warning(f"Could not generate performance chart: {e}")
            
            try:
                # Use report functions for PDF
                risk_chart_fig = create_charts.report_generate_risk_chart(processed_df)
                charts.append(risk_chart_fig)
            except Exception as e:
                logging.warning(f"Could not generate risk chart: {e}")
                
        except Exception as e:
            logging.error(f"Error generating charts: {e}")
            # Fallback to empty charts if there's an error
            charts = [go.Figure() for _ in range(10)]  # Create 10 empty figures
        
        # Add fund comparison chart if recommendations are enabled
        if include_recommendations:
            try:
                # Use report function for PDF
                fund_comparison_fig = create_charts.report_generate_fund_comparison_chart(processed_df)
                charts.append(fund_comparison_fig)
            except Exception as e:
                logging.error(f"Error generating fund comparison chart: {e}")
                charts.append(go.Figure())  # Add empty figure as fallback
        
        # Prepare data for PDF (use original processed_df for client info)
        data = prepare_pdf_data(client_info, summary, standardized_df, include_recommendations)
        
        # Get fund analysis data for PDF
        fund_analysis_data = process_fund_analysis(processed_df)
        
        # Generate PDF
        logo_path = 'pwr_logo.png'
        pdf_buffer = create_portfolio_pdf(
            data=data,
            charts=charts,
            logo_path=logo_path,
            df=processed_df,
            include_recommendations=include_recommendations,
            fund_analysis=fund_analysis_data
        )
        
        # Generate filename
        client_name = client_info.get('name', 'Portfolio') if client_info else 'Portfolio'
        filename = f'{client_name}_Portfolio_Analysis_{datetime.now().strftime("%Y%m%d")}.pdf'
        
        return send_file(
            pdf_buffer,
            as_attachment=True,
            download_name=filename,
            mimetype='application/pdf'
        )
    
    except Exception as e:
        logging.error(f"Error generating PDF: {e}")
        return jsonify({'error': 'Error generating PDF'}), 500

def prepare_pdf_data(client_info, summary, df, include_recommendations):
    """Prepare data structure for PDF generation - matching app.py format"""
    
    # Extract client information - try multiple possible sources
    name = 'N/A'
    pan = 'N/A'
    
    if client_info:
        name = client_info.get('name', 'N/A')
        pan = client_info.get('pan', 'N/A')
    
    # Also try to get from dataframe if available (case-insensitive search)
    if name == 'N/A':
        for col in df.columns:
            if col.lower() in ['name', 'client name']:
                if not df[col].isna().all():
                    name = df[col].iloc[0]
                    break
    
    if pan == 'N/A':
        for col in df.columns:
            if col.lower() == 'pan':
                if not df[col].isna().all():
                    raw_pan = str(df[col].iloc[0])
                    # Remove "PAN: " prefix if present
                    pan = raw_pan.replace("PAN: ", "").strip()
                    break
    
    # Mask PAN number (show only last 4 characters, rest as *)
    if pan and len(str(pan)) >= 4 and pan != 'N/A':
        pan_str = str(pan).strip()
        if len(pan_str) >= 4:
            masked_pan = '*' * (len(pan_str) - 4) + pan_str[-4:]
        else:
            masked_pan = pan_str
    else:
        masked_pan = 'N/A'
    
    # Calculate portfolio metrics
    total_invested = df["Invested Value\n(INR)"].sum()
    current_value = df["Market Value\n(INR)"].sum()
    net_gain_loss = current_value - total_invested
    
    # Format values without the Rs. prefix to avoid duplication
    def format_for_pdf(value):
        """Format currency for PDF without Rs. prefix"""
        if value >= 10000000:  # 1 Crore and above
            return f"{value/10000000:.2f}Cr"
        elif value >= 100000:  # 1 Lakh and above
            return f"{value/100000:.2f}L"
        elif value >= 1000:  # 1 Thousand and above
            return f"{value/1000:.2f}K"
        else:
            return f"{value:,.2f}"
    
    details = {
        'Investor Name': str(name),
        'PAN': str(masked_pan),
        'Total Invested': f"Rs. {format_for_pdf(total_invested)}",
        'Current Market Value': f"Rs. {format_for_pdf(current_value)}",
        'Net Gain/Loss': f"Rs. {format_for_pdf(net_gain_loss)}",
        'Total Schemes': str(len(df['Scheme Details'].unique())),
        'Portfolio Date': datetime.now().strftime("%B %d, %Y")
    }
    
    return {
        'details': details,
        'include_recommendations': include_recommendations
    }

def generate_fund_analysis_table_data(df):
    """Generate data for fund analysis table with specified columns"""
    try:
        # Select the required columns
        required_columns = [
            'Scheme Details', 'Alpha', 'Beta', 'Standard Deviation', 
            'Sharpe ratio', 'Sortino', 'Expense ratio (%)'
        ]
        
        # Filter dataframe to only include available columns
        available_columns = [col for col in required_columns if col in df.columns]
        analysis_df = df[available_columns].copy()
        
        # Format numeric columns to 2 decimal places
        numeric_columns = ['Alpha', 'Beta', 'Standard Deviation', 'Sharpe ratio', 'Sortino', 'Expense ratio (%)']
        for col in numeric_columns:
            if col in analysis_df.columns:
                analysis_df[col] = analysis_df[col].apply(lambda x: f"{x:.2f}" if pd.notna(x) else 'N/A')
        
        # Convert to list of dictionaries
        table_data = analysis_df.to_dict('records')
        
        logging.info(f"Generated fund analysis table with {len(table_data)} rows")
        return table_data
        
    except Exception as e:
        logging.error(f"Error generating fund analysis table data: {e}")
        return []

def add_fund_analysis_table(canvas, table_data, x_start, y_start, table_width, max_height):
    """Add fund analysis table to the PDF with dynamic sizing based on row count."""
    if not table_data:
        logging.warning("No table data provided to add_fund_analysis_table")
        # Draw "No data available" message
        canvas.setFont("Helvetica", 12)
        canvas.setFillColorRGB(0.5, 0.5, 0.5)
        no_data_text = "No fund analysis data available"
        text_width = canvas.stringWidth(no_data_text, "Helvetica", 12)
        canvas.drawString(x_start + (table_width - text_width) / 2, y_start - 50, no_data_text)
        return y_start - 80
    
    try:
        logging.info(f"Adding fund analysis table with {len(table_data)} rows")
        
        # Calculate total rows
        total_rows = len(table_data) + 1  # +1 for header
        
        # Dynamic sizing based on number of rows
        default_row_height = 20
        default_header_height = 25
        default_font_size = 8
        default_header_font_size = 9
        
        # Calculate available height for table content
        available_height = max_height - 50  # Leave some margin
        
        # Calculate dynamic sizes
        if total_rows <= 15:
            row_height = default_row_height
            header_height = default_header_height
            font_size = default_font_size
            header_font_size = default_header_font_size
        elif total_rows <= 25:
            row_height = max(16, int(available_height / (total_rows + 2)))
            header_height = max(20, row_height + 3)
            font_size = max(6, default_font_size - 1)
            header_font_size = max(7, font_size + 1)
        elif total_rows <= 35:
            row_height = max(14, int(available_height / (total_rows + 2)))
            header_height = max(18, row_height + 2)
            font_size = max(5, default_font_size - 2)
            header_font_size = max(6, font_size + 1)
        else:
            row_height = max(12, int(available_height / (total_rows + 2)))
            header_height = max(16, row_height + 2)
            font_size = max(4, default_font_size - 3)
            header_font_size = max(5, font_size + 1)
        
        # Ensure minimum readable sizes
        font_size = max(4, font_size)
        header_font_size = max(5, header_font_size)
        row_height = max(10, row_height)
        header_height = max(14, header_height)
        
        logging.info(f"Dynamic sizing - Rows: {total_rows}, Row height: {row_height}, Font size: {font_size}")
        
        # Define column configuration for fund analysis
        column_config = [
            {'key': 'Scheme Details', 'title': 'Scheme', 'width_ratio': 2.5},
            {'key': 'Alpha', 'title': 'Alpha', 'width_ratio': 1.0},
            {'key': 'Beta', 'title': 'Beta', 'width_ratio': 1.0},
            {'key': 'Standard Deviation', 'title': 'Std Dev', 'width_ratio': 1.0},
            {'key': 'Sharpe ratio', 'title': 'Sharpe', 'width_ratio': 1.0},
            {'key': 'Sortino', 'title': 'Sortino', 'width_ratio': 1.0},
            {'key': 'Expense ratio (%)', 'title': 'Expense %', 'width_ratio': 1.0}
        ]
        
        # Calculate column widths
        total_ratio = sum(col['width_ratio'] for col in column_config)
        col_widths = [(col['width_ratio'] / total_ratio) * table_width for col in column_config]
        
        current_y = y_start
        
        # Draw table header
        canvas.setFillColorRGB(0.2, 0.6, 0.86)  # Blue header
        canvas.setStrokeColorRGB(0, 0, 0)
        canvas.setLineWidth(0.5)
        canvas.rect(x_start, current_y - header_height, table_width, header_height, fill=1, stroke=1)
        
        # Header text
        canvas.setFillColorRGB(1, 1, 1)  # White text
        canvas.setFont("Helvetica-Bold", header_font_size)
        
        x_pos = x_start + 3
        text_y = current_y - header_height + (header_height - header_font_size) / 2 + 2
        
        for i, col in enumerate(column_config):
            # Adjust header text truncation based on font size
            header_text = col['title']
            max_chars = max(8, int(col_widths[i] / (header_font_size * 0.6)))
            if len(header_text) > max_chars and max_chars > 3:
                header_text = header_text[:max_chars-2] + ".."
                
            canvas.drawString(x_pos, text_y, header_text)
            x_pos += col_widths[i]
        
        current_y -= header_height
        
        # Draw data rows
        canvas.setFont("Helvetica", font_size)
        row_count = 0
        
        # Calculate how many rows we can fit
        remaining_height = current_y - 120  # Leave space for footer
        max_data_rows = min(len(table_data), int(remaining_height / row_height))
        
        # Process data rows
        for row_idx, row_data in enumerate(table_data[:max_data_rows]):
            # Alternate row colors
            if row_idx % 2 == 0:
                canvas.setFillColorRGB(1, 1, 1)  # White
            else:
                canvas.setFillColorRGB(0.95, 0.95, 0.95)  # Light gray
            
            # Draw row background
            canvas.rect(x_start, current_y - row_height, table_width, row_height, fill=1, stroke=1)
            
            # Row text
            canvas.setFillColorRGB(0, 0, 0)  # Black text
            canvas.setFont("Helvetica", font_size)
            x_pos = x_start + 3
            text_y = current_y - row_height + (row_height - font_size) / 2 + 1
            
            for i, col in enumerate(column_config):
                value = str(row_data.get(col['key'], ''))
                
                # Adjust text truncation based on font size and column width
                max_chars = max(6, int(col_widths[i] / (font_size * 0.5)))
                if len(value) > max_chars and max_chars > 3:
                    value = value[:max_chars-2] + ".."
                
                canvas.drawString(x_pos, text_y, value)
                x_pos += col_widths[i]
            
            current_y -= row_height
            row_count += 1
        
        # Add note if not all rows could be displayed
        if len(table_data) > max_data_rows:
            canvas.setFont("Helvetica-Oblique", max(6, font_size - 1))
            canvas.setFillColorRGB(0.6, 0.6, 0.6)
            note_text = f"Note: Showing {max_data_rows} of {len(table_data)} data rows due to space constraints"
            canvas.drawString(x_start + 10, current_y - 15, note_text)
            current_y -= 20
        
        logging.info(f"Successfully added fund analysis table with {row_count} rows using dynamic sizing")
        return current_y
        
    except Exception as e:
        logging.error(f"Error adding fund analysis table: {e}")
        logging.error(traceback.format_exc())
        # Draw error message
        canvas.setFont("Helvetica", 10)
        canvas.setFillColorRGB(0.8, 0, 0)  # Red text for error
        error_text = f"Error displaying table: {str(e)[:50]}..."
        canvas.drawString(x_start + 10, y_start - 50, error_text)
        return y_start - 80

def process_fund_comparison_data(raw_data):
    """Process and validate fund comparison data for PDF table."""
    try:
        if not raw_data:
            logging.warning("No fund comparison data provided")
            return []
        
        logging.info(f"Processing fund comparison data - Raw data type: {type(raw_data)}, Length: {len(raw_data) if hasattr(raw_data, '__len__') else 'N/A'}")
        
        processed_data = []
        
        # Handle different data structures
        if isinstance(raw_data, list):
            # Check if it's a list of lists (nested structure)
            if len(raw_data) > 0 and isinstance(raw_data[0], list):
                # Extract the first list which contains the actual data
                actual_data = raw_data[0]
                logging.info(f"Found nested list structure, extracting first list with {len(actual_data)} items")
            else:
                actual_data = raw_data
            
            # Variables to track totals
            total_investment_val = 0
            total_curr_10y_val = 0
            total_top_10y_val = 0
            total_additional_gain_val = 0
            
            # Process each item in the data
            for item in actual_data:
                if isinstance(item, dict):
                    logging.info(f"Processing item with keys: {list(item.keys())}")
                    # Map from process_fund_comparisons output keys to expected keys
                    processed_item = {
                        'Current Scheme': str(item.get('current_scheme', item.get('Current Scheme', 'N/A'))),
                        'Top Fund': str(item.get('top_fund', item.get('Top Fund', 'N/A'))),
                        'Current Investment (₹)': str(item.get('current_investment', item.get('Current Investment (₹)', '0'))),
                        'Current Returns (%)': str(item.get('current_returns', item.get('Current Returns (%)', '0'))),
                        'Top Fund Returns (%)': str(item.get('top_fund_returns', item.get('Top Fund Returns (%)', '0'))),
                        'Current 10Y Projection (₹)': str(item.get('current_10y_projection', item.get('Current 10Y Projection (₹)', '0'))),
                        'Top Fund 10Y Projection (₹)': str(item.get('top_fund_10y_projection', item.get('Top Fund 10Y Projection (₹)', '0'))),
                        'Additional Gain (₹)': str(item.get('additional_gain', item.get('Additional Gain (₹)', '0'))),
                        'Gain Percentage (%)': str(item.get('gain_percentage', item.get('Gain Percentage (%)', '0')))
                    }
                    processed_data.append(processed_item)
                else:
                    logging.warning(f"Unexpected item type in data: {type(item)}")
            
            # Add totals row from global fund_comparison_totals
            global fund_comparison_totals
            if fund_comparison_totals:
                total_row = {
                    'Current Scheme': 'TOTAL',
                    'Top Fund': '',
                    'Current Investment (₹)': fund_comparison_totals['total_investment'],
                    'Current Returns (%)': '-',
                    'Top Fund Returns (%)': '-',
                    'Current 10Y Projection (₹)': fund_comparison_totals['total_curr_10y'],
                    'Top Fund 10Y Projection (₹)': fund_comparison_totals['total_top_10y'],
                    'Additional Gain (₹)': fund_comparison_totals['total_additional_gain'],
                    'Gain Percentage (%)': '-'
                }
                processed_data.append(total_row)
        
        # If it's a pandas DataFrame (convert to list of dicts)
        elif hasattr(raw_data, 'to_dict'):
            df_dict = raw_data.to_dict('records')
            return process_fund_comparison_data(df_dict)
        
        # If it's a dictionary, convert to list
        elif isinstance(raw_data, dict):
            processed_data = [raw_data]
        
        else:
            logging.error(f"Unsupported data type: {type(raw_data)}")
            return []
        
        logging.info(f"Successfully processed {len(processed_data)} fund comparison records")
        
        # Log first few items for debugging
        if processed_data:
            logging.info(f"First processed item keys: {list(processed_data[0].keys())}")
            logging.info(f"Sample processed item: {processed_data[0]['Current Scheme']}")
        
        return processed_data
        
    except Exception as e:
        logging.error(f"Error processing fund comparison data: {e}")
        logging.error(traceback.format_exc())
        return []

def add_fund_comparison_table(canvas, table_data, x_start, y_start, table_width, max_height):
    """Add fund comparison table to the PDF with dynamic sizing based on row count."""
    if not table_data:
        logging.warning("No table data provided to add_fund_comparison_table")
        # Draw "No data available" message
        canvas.setFont("Helvetica", 12)
        canvas.setFillColorRGB(0.5, 0.5, 0.5)
        no_data_text = "No fund comparison data available"
        text_width = canvas.stringWidth(no_data_text, "Helvetica", 12)
        canvas.drawString(x_start + (table_width - text_width) / 2, y_start - 50, no_data_text)
        return y_start - 80
    
    try:
        logging.info(f"Adding table with {len(table_data)} rows")
        
        # Separate data rows from TOTAL row
        data_rows = []
        total_row = None
        
        for row_data in table_data:
            if row_data.get('Current Scheme', '').upper() == 'TOTAL':
                total_row = row_data
            else:
                data_rows.append(row_data)
        
        # Calculate total rows (including header and potential total row)
        total_rows = len(data_rows) + 1  # +1 for header
        if total_row:
            total_rows += 1  # +1 for total row
        
        # Dynamic sizing based on number of rows
        # Default values for small tables
        default_row_height = 20
        default_header_height = 25
        default_font_size = 7
        default_header_font_size = 8
        
        # Calculate available height for table content
        available_height = max_height - 50  # Leave some margin
        
        # Calculate dynamic sizes
        if total_rows <= 15:  # Small table - use default sizes
            row_height = default_row_height
            header_height = default_header_height
            font_size = default_font_size
            header_font_size = default_header_font_size
        elif total_rows <= 25:  # Medium table - reduce sizes slightly
            row_height = max(16, int(available_height / (total_rows + 2)))
            header_height = max(20, row_height + 3)
            font_size = max(6, default_font_size - 1)
            header_font_size = max(7, font_size + 1)
        elif total_rows <= 35:  # Large table - reduce sizes more
            row_height = max(14, int(available_height / (total_rows + 2)))
            header_height = max(18, row_height + 2)
            font_size = max(5, default_font_size - 2)
            header_font_size = max(6, font_size + 1)
        else:  # Very large table - minimum sizes
            row_height = max(12, int(available_height / (total_rows + 2)))
            header_height = max(16, row_height + 2)
            font_size = max(4, default_font_size - 3)
            header_font_size = max(5, font_size + 1)
        
        # Ensure minimum readable sizes
        font_size = max(4, font_size)
        header_font_size = max(5, header_font_size)
        row_height = max(10, row_height)
        header_height = max(14, header_height)
        
        logging.info(f"Dynamic sizing - Rows: {total_rows}, Row height: {row_height}, Font size: {font_size}")
        
        # Define column configuration with better spacing
        column_config = [
            {'key': 'Current Scheme', 'title': 'Current Scheme', 'width_ratio': 1.6},
            {'key': 'Top Fund', 'title': 'Top Fund', 'width_ratio': 1.6},
            {'key': 'Current Investment (₹)', 'title': 'Investment', 'width_ratio': 1.0},
            {'key': 'Current Returns (%)', 'title': 'Curr %', 'width_ratio': 0.7},
            {'key': 'Top Fund Returns (%)', 'title': 'Top %', 'width_ratio': 0.7},
            {'key': 'Current 10Y Projection (₹)', 'title': 'Curr 10Y', 'width_ratio': 1.0},
            {'key': 'Top Fund 10Y Projection (₹)', 'title': 'Top 10Y', 'width_ratio': 1.0},
            {'key': 'Additional Gain (₹)', 'title': 'Add. Gain', 'width_ratio': 1.0}
        ]
        
        # Calculate column widths
        total_ratio = sum(col['width_ratio'] for col in column_config)
        col_widths = [(col['width_ratio'] / total_ratio) * table_width for col in column_config]
        
        current_y = y_start
        
        # Draw table header
        canvas.setFillColorRGB(0.2, 0.6, 0.86)  # Blue header
        canvas.setStrokeColorRGB(0, 0, 0)
        canvas.setLineWidth(0.5)
        canvas.rect(x_start, current_y - header_height, table_width, header_height, fill=1, stroke=1)
        
        # Header text
        canvas.setFillColorRGB(1, 1, 1)  # White text
        canvas.setFont("Helvetica-Bold", header_font_size)
        
        x_pos = x_start + 3
        text_y = current_y - header_height + (header_height - header_font_size) / 2 + 2
        
        for i, col in enumerate(column_config):
            # Adjust header text truncation based on font size
            header_text = col['title']
            max_chars = max(8, int(col_widths[i] / (header_font_size * 0.6)))
            if len(header_text) > max_chars and max_chars > 3:
                header_text = header_text[:max_chars-2] + ".."
                
            canvas.drawString(x_pos, text_y, header_text)
            x_pos += col_widths[i]
        
        current_y -= header_height
        
        # Draw data rows
        canvas.setFont("Helvetica", font_size)
        row_count = 0
        
        # Calculate how many rows we can fit
        remaining_height = current_y - 120  # Leave space for footer
        if total_row:
            remaining_height -= row_height  # Reserve space for total row
        
        max_data_rows = min(len(data_rows), int(remaining_height / row_height))
        
        # Process regular data rows
        for row_idx, row_data in enumerate(data_rows[:max_data_rows]):
            # Alternate row colors
            if row_idx % 2 == 0:
                canvas.setFillColorRGB(1, 1, 1)  # White
            else:
                canvas.setFillColorRGB(0.95, 0.95, 0.95)  # Light gray
            
            # Draw row background
            canvas.rect(x_start, current_y - row_height, table_width, row_height, fill=1, stroke=1)
            
            # Row text
            canvas.setFillColorRGB(0, 0, 0)  # Black text
            canvas.setFont("Helvetica", font_size)
            x_pos = x_start + 3
            text_y = current_y - row_height + (row_height - font_size) / 2 + 1
            
            for i, col in enumerate(column_config):
                value = str(row_data.get(col['key'], ''))
                
                # Adjust text truncation based on font size and column width
                max_chars = max(6, int(col_widths[i] / (font_size * 0.5)))
                if len(value) > max_chars and max_chars > 3:
                    value = value[:max_chars-2] + ".."
                
                canvas.drawString(x_pos, text_y, value)
                x_pos += col_widths[i]
            
            current_y -= row_height
            row_count += 1
        
        # Add TOTAL row if it exists and we have space
        if total_row and current_y - row_height > 120:
            # Special formatting for TOTAL row
            canvas.setFillColorRGB(0.85, 0.85, 0.85)  # Darker gray for total
            canvas.rect(x_start, current_y - row_height, table_width, row_height, fill=1, stroke=1)
            
            canvas.setFillColorRGB(0, 0, 0)  # Black text
            canvas.setFont("Helvetica-Bold", font_size)
            x_pos = x_start + 3
            text_y = current_y - row_height + (row_height - font_size) / 2 + 1
            
            for i, col in enumerate(column_config):
                value = str(total_row.get(col['key'], ''))
                
                # Adjust text truncation based on font size and column width
                max_chars = max(6, int(col_widths[i] / (font_size * 0.5)))
                if len(value) > max_chars and max_chars > 3:
                    value = value[:max_chars-2] + ".."
                
                canvas.drawString(x_pos, text_y, value)
                x_pos += col_widths[i]
            
            current_y -= row_height
            row_count += 1
        
        # Add note if not all rows could be displayed
        if len(data_rows) > max_data_rows:
            canvas.setFont("Helvetica-Oblique", max(6, font_size - 1))
            canvas.setFillColorRGB(0.6, 0.6, 0.6)
            note_text = f"Note: Showing {max_data_rows} of {len(data_rows)} data rows due to space constraints"
            canvas.drawString(x_start + 10, current_y - 15, note_text)
            current_y -= 20
        
        logging.info(f"Successfully added table with {row_count} rows using dynamic sizing")
        return current_y
        
    except Exception as e:
        logging.error(f"Error adding fund comparison table: {e}")
        logging.error(traceback.format_exc())
        # Draw error message
        canvas.setFont("Helvetica", 10)
        canvas.setFillColorRGB(0.8, 0, 0)  # Red text for error
        error_text = f"Error displaying table: {str(e)[:50]}..."
        canvas.drawString(x_start + 10, y_start - 50, error_text)
        return y_start - 80

def create_portfolio_pdf(data, charts, logo_path, df, include_recommendations, fund_analysis=None):
    """
    Generate a professional portfolio analysis PDF with enhanced styling and layout.
    Exactly matches app.py PDF generation structure.
    """
    import textwrap
    import tempfile
    

    # Get company details from status.json
    company_details = get_user_company_details()
    if not company_details:
        company_details = {
            'name': 'Plan With Robin',
            'email': 'contact@planwithrobin.in',
            'contact': '+91 9665652923',
            'website': 'www.planwithrobin.in',
            'accent_color': [0.00000, 0.44314, 0.73725]
        }

    # Professional Color Palette - White theme with dynamic accent color
    COLORS = {
        'background': (1, 1, 1),  # White
        'primary_text': (0, 0, 0),  # Black
        'secondary_text': (0.3, 0.3, 0.4),  # Dark gray
        'accent': tuple(company_details.get('accent_color', [0.00000, 0.44314, 0.73725])),  # Dynamic accent color
        'highlight': (0.95, 0.6, 0.2),  # Orange
        'footer': (1, 96/255, 98/255),  # Red
        'derrise_color': (1, 96/255, 98/255),  # Red
        'white_background': (1, 1, 1),  # White
        'black_text': (0, 0, 0),  # Black
        'table_header': (0.2, 0.6, 0.86),  # Blue
        'table_row_odd': (0.95, 0.95, 0.95),  # Light gray
        'table_row_even': (1, 1, 1)  # White
    }

    # Use the user-specific logo instead of the default
    user_logo = get_user_logo()
    if user_logo and os.path.exists(user_logo):
        logo_path = user_logo
    else:
        logo_path = 'pwr_logo.png'  # fallback

    # Create a BytesIO buffer
    buffer = BytesIO()
    width, height = letter
    c = canvas.Canvas(buffer, pagesize=letter)

    def set_background(is_first_page=False):
        """Set page background color to white for all pages."""
        c.setFillColorRGB(*COLORS['white_background'])
        c.rect(0, 0, width, height, fill=1, stroke=0)

    def add_page_header(title, is_first_page=False):
        """Add a professional page header with left-aligned title and right-aligned logo."""
        c.saveState()
        c.setStrokeColorRGB(*COLORS['accent'])
        c.setFillColorRGB(*COLORS['black_text'])
        
        c.setLineWidth(2)
        c.line(50, height-80, width-50, height-80)
        c.setFont("Helvetica-Bold", 16)
        c.drawString(50, height-50, title)
        
        # Add logo on the right side instead of text
        try:
            if os.path.exists(logo_path):
                # Calculate logo dimensions for header
                img = PILImage.open(logo_path)
                logo_width, logo_height = img.size
                # Set maximum dimensions for header logo (smaller than main logo)
                max_header_logo_width = 120  # Adjust this value as needed
                max_header_logo_height = 25  # Adjust this value as needed
                # Calculate scale factor to fit within max dimensions
                width_scale = max_header_logo_width / logo_width
                height_scale = max_header_logo_height / logo_height
                scale_factor = min(width_scale, height_scale)
                # Calculate new dimensions
                new_logo_width = int(logo_width * scale_factor)
                new_logo_height = int(logo_height * scale_factor)
                # Position logo on the right side, aligned with the title
                logo_x_position = width - 50 - new_logo_width  # 50px margin from right edge
                logo_y_position = height - 50 - new_logo_height + 15  # Align with title baseline
                c.drawImage(logo_path, logo_x_position, logo_y_position, 
                        width=new_logo_width, height=new_logo_height)
                logging.info(f"Header logo added at position ({logo_x_position}, {logo_y_position}) with size ({new_logo_width}x{new_logo_height})")
            else:
                # Fallback to text if logo doesn't exist
                c.setFont("Helvetica", 10)
                c.setFillColorRGB(0.4, 0.4, 0.4)
                c.drawString(width-200, height-50, company_details['name'])
                logging.warning("Logo file not found, using text fallback in header")
        except Exception as e:
            # Fallback to text if there's any error with the logo
            c.setFont("Helvetica", 10)
            c.setFillColorRGB(0.4, 0.4, 0.4)
            c.drawString(width-200, height-50, company_details['name'])
            logging.error(f"Error adding logo to header: {e}")
        
        c.restoreState()

    def add_page_footer(is_first_page=False):
        """Add a centered footer to the page with custom Derrise color."""
        c.saveState()
        c.setFont("Helvetica", 10)
        prefix = "Developed by © 2025 "
        derrise_text = "Derrise"
        suffix = ". All rights reserved."
        prefix_width = c.stringWidth(prefix, "Helvetica", 10)
        derrise_width = c.stringWidth(derrise_text, "Helvetica", 10)
        suffix_width = c.stringWidth(suffix, "Helvetica", 10)
        total_width = prefix_width + derrise_width + suffix_width
        start_x = (width - total_width) / 2
        
        c.setFillColorRGB(*COLORS['black_text'])
        c.drawString(start_x, 30, prefix)
        c.setFillColorRGB(*COLORS['derrise_color'])
        c.drawString(start_x + prefix_width, 30, derrise_text)
        c.setFillColorRGB(*COLORS['black_text'])
        c.drawString(start_x + prefix_width + derrise_width, 30, suffix)
        c.restoreState()

    # Generate chart image function
    def generate_chart_image(figure, scale=2, width=1200, height=800):
        """Generate chart image from plotly figure"""
        try:
            if not isinstance(figure, go.Figure):
                return None
                
            img_bytes = figure.to_image(format='png', width=width, height=height, scale=scale)
            
            if img_bytes is None or len(img_bytes) == 0:
                return None
                
            img = PILImage.open(io.BytesIO(img_bytes))
            
            if img.width == 0 or img.height == 0:
                return None
                
            return img
        except Exception as e:
            logging.error(f"Error generating chart image: {e}")
            return None

    # First Page - Professional Title Page (matching app.py)
    set_background(is_first_page=True)

    # Add logo
    try:
        if os.path.exists(logo_path):
            img = PILImage.open(logo_path)
            logo_width, logo_height = img.size
            max_logo_width = 250
            scale_factor = max_logo_width / logo_width
            new_logo_width = max_logo_width
            new_logo_height = int(logo_height * scale_factor)
            x_position = (width - new_logo_width) / 2
            c.drawImage(logo_path, x_position, height - 280, width=new_logo_width, height=new_logo_height)
    except Exception as e:
        logging.warning("Logo not found, skipping logo display")

    # Modern Title Design
    c.setFont("Helvetica-Bold", 48)
    c.setFillColorRGB(0.00000, 0.44314, 0.73725)
    title_text = "Investment Analysis"
    title_width = c.stringWidth(title_text, "Helvetica-Bold", 48)
    c.drawString((width - title_width) / 2, height - 350, title_text)

    # Refined Date
    today_date = datetime.today().strftime("%B %d, %Y")
    c.setFont("Helvetica", 16)
    c.setFillColorRGB(0.00000, 0.44314, 0.73725)
    date_width = c.stringWidth(today_date, "Helvetica", 16)
    c.drawString((width - date_width) / 2, height - 380, today_date)

    # Professional Investor Details Section
    details_section_width = 450
    section_x = (width - details_section_width) / 2
    
    c.setStrokeColorRGB(0.05, 0.05, 0.1)
    c.setLineWidth(1.5)
    c.rect(section_x, height - 670, details_section_width, 250, fill=0, stroke=1)

    # Details with professional formatting
    details = [
        ("Investor Name", str(data['details']['Investor Name'])),
        ("PAN", str(data['details']['PAN'])),
        ("Total Invested", str(data['details']['Total Invested'])),
        ("Current Market Value", str(data['details']['Current Market Value'])),
        ("Net Gain/Loss", str(data['details']['Net Gain/Loss']))
    ]

    y_position = height - 470
    for label, value in details:
        c.setFont("Helvetica-Bold", 12)
        c.setFillColorRGB(0.2, 0.2, 0.3)
        c.drawString(section_x + 35, y_position, label + ":")
        
        c.setFont("Helvetica", 12)
        c.setFillColorRGB(0.1, 0.1, 0.2)
        c.drawString(section_x + 215, y_position, value)
        
        y_position -= 40

    # Footer with contact information (dynamic)
    c.setFont("Helvetica", 10)
    c.setFillColorRGB(0.00000, 0.44314, 0.73725)
    footer_text = f"{company_details['name']} | {company_details['email']} | {company_details['contact']} | {company_details['website']}"
    footer_width = c.stringWidth(footer_text, "Helvetica", 10)
    c.drawString((width - footer_width) / 2, 50, footer_text)

    c.showPage()

    # Ensure charts are in the correct order (matching app.py)
    # List of chart figures
    charts_ordered = [
        charts[1],  # report_tree_map
        charts[2],  # report_stacked_bar_chart  
        charts[0],  # report_sector_chart
        charts[4],  # report_scatter_plot
        charts[3],  # report_avg_ar
        charts[5],  # report_avg_sip
        charts[6],  # report_line_chart
        charts[7],  # report_nav
        charts[8],  # risk_chart
        charts[9]   # performance_chart
    ]

    def add_disclaimer(canvas, x_position, y_position, width):
        disclaimer_text = "This chart is for illustrative purposes only and represents a hypothetical projection of portfolio growth. Actual investment performance may vary."
        
        canvas.setFillColorRGB(0.3, 0.3, 0.3)
        canvas.setFont("Helvetica-Oblique", 6)
        
        text_width = canvas.stringWidth(disclaimer_text, "Helvetica-Oblique", 6)
        canvas.drawString(x_position + width - text_width, y_position - 20, disclaimer_text)
        
        canvas.setFillColorRGB(0, 0, 0)

    # Create temporary directory for chart images
    temp_dir = tempfile.mkdtemp()
    
    # Add charts to PDF with specific layout (matching app.py)
    scaling_factor = 1.08

    for i in range(0, len(charts_ordered), 2):
        set_background()
        page_title = "Fund Analysis" if i >= 8 else "Portfolio Analysis"
        add_page_header(page_title)

        # Process first chart (top half)
        if i < len(charts_ordered) and charts_ordered[i] is not None:
            try:
                img = generate_chart_image(charts_ordered[i])
                
                if img is None:
                    logging.warning(f"Skipping chart {i} due to generation error")
                else:
                    # Calculate scaling to fit image on page
                    page_width = (width - 2 * inch) * scaling_factor
                    page_height = ((height / 2) - 1.5 * inch) * scaling_factor
                    
                    # Resize image to fit page width while maintaining aspect ratio
                    img_width, img_height = img.size
                    aspect_ratio = img_width / img_height
                    
                    if aspect_ratio > (page_width / page_height):
                        new_width = page_width
                        new_height = new_width / aspect_ratio
                    else:
                        new_height = page_height
                        new_width = new_height * aspect_ratio
                    
                    # Position first chart at top half of page
                    x_centered = (width - new_width) / 2
                    y_top = height - 1.35 * inch - new_height
                    
                    first_chart_path = os.path.join(temp_dir, f'chart_{i}.png')
                    img.save(first_chart_path, format='PNG')
                    
                    c.drawImage(first_chart_path, x_centered, y_top, width=new_width, height=new_height)
                    
                    # Add disclaimer if this is the line chart
                    if i == 6:  # Line chart position
                        add_disclaimer(c, x_centered, y_top, new_width)
                    
                    logging.info(f"Chart {i} added to PDF successfully.")
                
            except Exception as e:
                logging.error(f"Error processing chart {i}: {e}")

        # Process second chart (bottom half)
        if i + 1 < len(charts_ordered) and charts_ordered[i + 1] is not None:
            try:
                img = generate_chart_image(charts_ordered[i + 1])
                
                if img is None:
                    logging.warning(f"Skipping chart {i + 1} due to generation error")
                else:
                    # Calculate scaling to fit image on page
                    page_width = (width - 2 * inch) * scaling_factor
                    page_height = ((height / 2) - 1.5 * inch) * scaling_factor
                    
                    # Resize image to fit page width while maintaining aspect ratio
                    img_width, img_height = img.size
                    aspect_ratio = img_width / img_height
                    
                    if aspect_ratio > (page_width / page_height):
                        new_width = page_width
                        new_height = new_width / aspect_ratio
                    else:
                        new_height = page_height
                        new_width = new_height * aspect_ratio
                    
                    # Position second chart at bottom half of page
                    x_centered = (width - new_width) / 2
                    y_bottom = 0.7 * inch
                    
                    second_chart_path = os.path.join(temp_dir, f'chart_{i + 1}.png')
                    img.save(second_chart_path, format='PNG')
                    
                    c.drawImage(second_chart_path, x_centered, y_bottom, width=new_width, height=new_height)
                    
                    # Add disclaimer if this is the line chart  
                    if i + 1 == 6:  # Line chart position
                        add_disclaimer(c, x_centered, y_bottom, new_width)
                    
                    logging.info(f"Chart {i + 1} added to PDF successfully.")
            except Exception as e:
                logging.error(f"Error adding chart {i + 1} to PDF: {e}")
        elif i + 1 >= len(charts_ordered):
            # Add explanatory text on the last page (matching app.py)
            c.setFont("Helvetica", 10)
            c.setFillColorRGB(0.2, 0.2, 0.3)
            
            main_text = (
                "The fund analysis provides a comprehensive view of performance and risk, calculated using multiple key metrics: "
                "Alpha measures excess returns over a benchmark, Beta indicates sensitivity to market movements, "
                "Standard Deviation assesses return volatility, Sharpe Ratio evaluates risk-adjusted performance, "
                "and Sortino Ratio focuses on downside risk. This analysis also includes a review and risk rating "
                "retrieved for each fund."
            )

            bracketed_text = (
                "(If values are unavailable, default values are used: Alpha: 0.50, Beta: 1.00, Standard Deviation: 10.00, "
                "Sharpe Ratio: 0.90, Sortino Ratio: 1.00)."
            )

            text_width = 400
            x_position = (width - text_width) / 2
            y_position = 300

            # Draw main text
            wrapped_main_lines = textwrap.wrap(main_text, width=70)
            for line in wrapped_main_lines:
                line_width = c.stringWidth(line, "Helvetica", 10)
                line_x_position = x_position + (text_width - line_width) / 2
                c.drawString(line_x_position, y_position, line)
                y_position -= 15

            y_position -= 15

            # Draw bracketed text in smaller font
            c.setFont("Helvetica", 8)
            wrapped_bracketed_lines = textwrap.wrap(bracketed_text, width=80)
            for line in wrapped_bracketed_lines:
                line_width = c.stringWidth(line, "Helvetica", 8)
                line_x_position = x_position + (text_width - line_width) / 2
                c.drawString(line_x_position, y_position, line)
                y_position -= 12
        
        c.showPage()
    
    # Fund Analysis Page - New table with fund metrics (matching app.py)
    set_background()
    add_page_header("Fund Analysis")
    
    # Generate fund analysis table data
    fund_analysis_data = generate_fund_analysis_table_data(df)

    # Add fund analysis table
    table_x = 30
    table_y = height - 130
    table_width = width - 60
    
    # Add the table directly without title
    final_y = add_fund_analysis_table(c, fund_analysis_data, table_x, table_y, table_width, height - 180)
    logging.info(f"Fund analysis table added successfully. Table ends at y={final_y}")

    c.showPage()

    # Fund Comparison Pages - Only include if recommendations are enabled (matching app.py)
    if include_recommendations:
        # Fund Comparison Page 1 - Chart Only
        set_background()
        add_page_header("Fund Comparison Analysis")
        
        # Add fund comparison chart (centered on page)
        if len(charts) > 10 and charts[10]:  # Fund comparison chart
            try:
                img = generate_chart_image(charts[10])
                
                if img is not None:
                    # Calculate scaling to fit chart on most of the page
                    chart_width = width - 100  # Leave some margins
                    chart_height = height - 250  # Leave space for header and disclaimers
                    
                    # Resize image to fit
                    img_width, img_height = img.size
                    aspect_ratio = img_width / img_height
                    
                    if aspect_ratio > (chart_width / chart_height):
                        new_width = chart_width
                        new_height = new_width / aspect_ratio
                    else:
                        new_height = chart_height
                        new_width = new_height * aspect_ratio
                    
                    # Center the chart on page
                    x_centered = (width - new_width) / 2
                    y_top = height - 120 - new_height
                    
                    comparison_chart_path = os.path.join(temp_dir, 'fund_comparison_chart.png')
                    img.save(comparison_chart_path, format='PNG')
                    
                    c.drawImage(comparison_chart_path, x_centered, y_top, width=new_width, height=new_height)
                    
                    # Add disclaimer below the chart (same style as other chart disclaimers)
                    add_disclaimer(c, x_centered, y_top, new_width)
                    
                    c.setFont("Helvetica", 12)
                    c.setFillColorRGB(*COLORS['black_text'])  # Black text for white background
                    explanation_text = ("The chart illustrates the projected final value of each investment after 10 years, "
                                      "based on the fund's average annual return percentage. Each currently invested fund is "
                                      "compared against the top-performing fund in its respective sector, identified by the "
                                      "highest average annual return.")
                    
                    # Center-align disclaimer text
                    text_width = 500  # Adjust this value as needed
                    x_position = (width - text_width) / 2
                    y_position = 220  # Adjust vertical position as needed
                    
                    # Wrap text and center each line
                    wrapped_lines = textwrap.wrap(explanation_text, width=70)
                    for line in wrapped_lines:
                        line_width = c.stringWidth(line, "Helvetica", 12)
                        line_x_position = x_position + (text_width - line_width) / 2
                        c.drawString(line_x_position, y_position, line)
                        y_position -= 20 
                    
                    # Reset text color back to black
                    c.setFillColorRGB(0, 0, 0)
                    
                    logging.info("Fund comparison chart added to PDF successfully.")
                else:
                    logging.warning("Fund comparison chart could not be generated")
                
            except Exception as e:
                logging.error(f"Error adding fund comparison chart: {e}")
        else:
            logging.warning("No fund comparison chart provided")
            c.setFont("Helvetica", 12)
            c.setFillColorRGB(0.5, 0.5, 0.5)
            no_chart_text = "No fund comparison chart available"
            text_width = c.stringWidth(no_chart_text, "Helvetica", 12)
            c.drawString((width - text_width) / 2, height - 300, no_chart_text)
        
        c.showPage()
        
        # Fund Comparison Page 2 - Table Only
        set_background()
        add_page_header("Fund Comparison Summary")

        # Process fund comparison data (generate it from df if not provided)
        fund_comparison_data = process_fund_comparisons(df) if hasattr(df, 'columns') else []
        logging.info(f"Generated fund comparison data: {len(fund_comparison_data)} items")
        logging.info(f"Sample data structure: {fund_comparison_data[0] if fund_comparison_data else 'No data'}")
        
        processed_table_data = process_fund_comparison_data(fund_comparison_data)
        logging.info(f"Processed table data: {len(processed_table_data)} items")
        logging.info(f"Sample processed data: {processed_table_data[0] if processed_table_data else 'No processed data'}")

        # Add fund comparison table (full page)
        if processed_table_data:
            try:
                table_x = 30
                table_y = height - 130  # Start higher up since we removed the title
                table_width = width - 60
                
                # Add the table directly without title
                final_y = add_fund_comparison_table(c, processed_table_data, table_x, table_y, table_width, height - 180)
                logging.info(f"Fund comparison table added successfully. Table ends at y={final_y}")
                
                # Calculate total additional gain from the processed data (matching app.py)
                def parse_indian_currency(value_str):
                    """Parse Indian currency format with L (Lakhs) and CR/CRL (Crores) suffixes"""
                    try:
                        value_str = str(value_str).strip().upper()
                        if not value_str or value_str == '0' or value_str == 'N/A':
                            return 0
                        
                        # Remove ₹ symbol and extra spaces
                        value_str = value_str.replace('₹', '').replace(',', '').strip()
                        
                        # Check for Crores suffix
                        if 'CR' in value_str or 'CRL' in value_str:
                            # Extract numeric part before CR/CRL
                            numeric_part = value_str.replace('CRL', '').replace('CR', '').strip()
                            try:
                                numeric_value = float(numeric_part)
                                return numeric_value * 10000000  # 1 Crore = 10,000,000
                            except ValueError:
                                return 0
                        
                        # Check for Lakhs suffix
                        elif 'L' in value_str:
                            # Extract numeric part before L
                            numeric_part = value_str.replace('L', '').strip()
                            try:
                                numeric_value = float(numeric_part)
                                return numeric_value * 100000  # 1 Lakh = 100,000
                            except ValueError:
                                return 0
                        
                        # Check for Thousands suffix (K)
                        elif 'K' in value_str:
                            numeric_part = value_str.replace('K', '').strip()
                            try:
                                numeric_value = float(numeric_part)
                                return numeric_value * 1000  # 1 Thousand = 1,000
                            except ValueError:
                                return 0
                        
                        # If no suffix, try to parse as regular number
                        else:
                            try:
                                return float(value_str)
                            except ValueError:
                                return 0
                                
                    except Exception as e:
                        logging.warning(f"Error parsing currency value '{value_str}': {e}")
                        return 0
                
                total_additional_gain = 0
                try:
                    for row_data in processed_table_data:
                        if row_data.get('Current Scheme', '').upper() != 'TOTAL':
                            # Extract and parse Additional Gain value
                            additional_gain_str = str(row_data.get('Additional Gain (₹)', '0'))
                            additional_gain_value = parse_indian_currency(additional_gain_str)
                            total_additional_gain += additional_gain_value
                            logging.debug(f"Parsed '{additional_gain_str}' as {additional_gain_value}")
                except Exception as e:
                    logging.error(f"Error calculating total additional gain: {e}")
                    total_additional_gain = 0
                
                # Format the total additional gain in Indian currency format
                def format_indian_currency_summary(amount):
                    """Format amount in Indian currency with Crores and Lakhs"""
                    if amount >= 10000000:  # 1 Crore or more
                        crores = amount / 10000000
                        if crores >= 1:
                            return f"Rs. {crores:.2f} Cr"
                    elif amount >= 100000:  # 1 Lakh or more
                        lakhs = amount / 100000
                        return f"Rs. {lakhs:.2f} L"
                    elif amount >= 1000:  # 1 Thousand or more
                        thousands = amount / 1000
                        return f"Rs. {thousands:.2f} K"
                    else:
                        return f"Rs. {amount:,.0f}"
                
                formatted_total_gain = format_indian_currency_summary(total_additional_gain)
                
                # Add the summary sentence below the table
                summary_y_position = final_y - 40  # Position below the table with some spacing
                
                # Ensure we don't go too low on the page
                if summary_y_position > 100:  # Leave space for footer
                    c.setFont("Helvetica", 12)
                    c.setFillColorRGB(0, 0, 0)  # Black text
                    
                    # Create the sentence with parts
                    sentence_part1 = "Approximate additional returns achievable by investing in top-performing funds = "
                    sentence_part2 = formatted_total_gain
                    
                    # Calculate text widths
                    part1_width = c.stringWidth(sentence_part1, "Helvetica", 12)
                    part2_width = c.stringWidth(sentence_part2, "Helvetica-Bold", 12)
                    total_sentence_width = part1_width + part2_width
                    
                    # Center the entire sentence
                    sentence_x_start = (width - total_sentence_width) / 2
                    
                    # Draw the first part in normal black text
                    c.drawString(sentence_x_start, summary_y_position, sentence_part1)
                    
                    # Draw the total additional gain in bold red text
                    c.setFont("Helvetica-Bold", 12)
                    c.setFillColorRGB(1, 0, 0)  # Red color
                    c.drawString(sentence_x_start + part1_width, summary_y_position, sentence_part2)
                    
                    # Reset font and color
                    c.setFont("Helvetica", 12)
                    c.setFillColorRGB(0, 0, 0)  # Back to black
                    
                    logging.info(f"Added summary sentence with total additional gain: {formatted_total_gain}")
                else:
                    logging.warning("Not enough space to add summary sentence on current page")
                    
            except Exception as e:
                logging.error(f"Error adding fund comparison table: {e}")
                logging.error(traceback.format_exc())
        else:
            logging.warning("No processed fund comparison data available for table")
            c.setFont("Helvetica", 12)
            c.setFillColorRGB(0.5, 0.5, 0.5)
            no_data_text = "No fund comparison data available"
            text_width = c.stringWidth(no_data_text, "Helvetica", 12)
            c.drawString((width - text_width) / 2, height - 200, no_data_text)

        c.showPage()

    # Final page with disclaimer (matching app.py)
    set_background()
    add_page_header("Disclaimer")

    # Professional Disclaimer - updated for light mode
    c.setFont("Helvetica", 12)
    c.setFillColorRGB(*COLORS['black_text'])  # Black text for white background
    disclaimer = (
        "Investment in mutual funds is subject to market risks. "
        "Past performance does not guarantee future returns. "
        "Investors are advised to consult financial experts and carefully "
        "review offer documents before making investment decisions."
    )
    
    # Center-align disclaimer text
    text_width = 500  # Adjust this value as needed
    x_position = (width - text_width) / 2
    y_position = 500  # Adjust vertical position as needed
    
    # Wrap text and center each line
    wrapped_lines = textwrap.wrap(disclaimer, width=70)
    for line in wrapped_lines:
        line_width = c.stringWidth(line, "Helvetica", 12)
        line_x_position = x_position + (text_width - line_width) / 2
        c.drawString(line_x_position, y_position, line)
        y_position -= 20 

    # Enhanced Company Details (dynamic)
    c.setFont("Helvetica-Bold", 14)
    c.setFillColorRGB(*COLORS['accent'])
    y_position = 300
    company_info = [
        company_details['name'],
        f"Email: {company_details['email']}",
        f"Contact: {company_details['contact']}",
        f"Website: {company_details['website']}"
    ]
    for info in company_info:
        info_width = c.stringWidth(info, "Helvetica-Bold", 14)
        c.drawString((width - info_width) / 2, y_position, info)
        y_position -= 30

    # Add footer to final page
    add_page_footer()

    c.showPage()

    # Save and return PDF
    c.save()
    buffer.seek(0)
    
    # Clean up temp directory
    try:
        import shutil
        shutil.rmtree(temp_dir)
    except Exception as e:
        logging.warning(f"Could not clean up temp directory: {e}")
    
    return buffer

@app.route('/download/excel', methods=['POST'])
def download_excel():
    """Generate and download Excel report"""
    global uploaded_df
    
    if uploaded_df is None:
        return jsonify({'error': 'No data available'}), 400
    
    try:
        # Create Excel file
        buffer = io.BytesIO()
        with pd.ExcelWriter(buffer, engine='openpyxl') as writer:
            uploaded_df.to_excel(writer, sheet_name='Portfolio Data', index=False)
        
        buffer.seek(0)
        return send_file(
            buffer,
            as_attachment=True,
            download_name='Portfolio_Analysis_Data.xlsx',
            mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
    
    except Exception as e:
        logging.error(f"Error generating Excel: {e}")
        return jsonify({'error': 'Error generating Excel'}), 500

if __name__ == '__main__':
    app.run(debug=True, port=8050)
