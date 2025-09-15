from flask import Flask, render_template_string, request, session, redirect, url_for
import numpy as np
import plotly.graph_objects as go
import plotly.subplots as sp
from datetime import datetime, timedelta
import json
import plotly.graph_objects as go
from plotly.subplots import make_subplots
# from flask_login import login_required, current_user
import numpy as np
from typing import List, NamedTuple
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image
from reportlab.lib.units import inch
from io import BytesIO
import base64
from flask import send_file
import plotly.io as pio
from datetime import datetime
# from database import increment_reports_generated

from flask import Blueprint

withdrawal_bp = Blueprint("withdrawal", __name__)


import os
import json


def get_company_details(username):
    try:
        # Assuming status.json is in the same directory
        with open('status.json', 'r') as f:
            users = json.load(f)
            for user in users:
                if user['username'] == username:
                    return user['company_details']
    except Exception as e:
        print(f"Error reading status.json: {e}")
    return None

# app = Flask(__name__)

class PortfolioResult(NamedTuple):
    year: int
    start_balance: float
    end_balance: float
    withdrawal: float
    investment: float
    returns: float
    withdrawal_success: bool  # Added withdrawal_success field

def calculate_inflation_adjusted_value(value, years, inflation_rate):
    inflation_factor = (1 + inflation_rate/100) ** years
    return value / inflation_factor

def calculate_tax(total_gain, tax_type=None, income_slab=None):
    """Calculate tax on investment gains"""
    if tax_type is None:
        return total_gain, {
            "tax_breakdown": "No tax selected",
            "final_gain": total_gain
        }

    tax_details = {
        "initial_gain": total_gain,
        "tax_breakdown": []
    }

    # Calculate capital gains tax according to tax type
    if tax_type == 'long':
        # Use the actual total_gain passed (which should already account for inflation if needed)
        non_taxable = 125000
        taxable_amount = max(0, total_gain - non_taxable)  # Apply non-taxable limit
        capital_tax = taxable_amount * 0.125

        # Calculate cess and surcharge
        cess = total_gain * 0.045
        surcharge = cess * 0.10
        total_capital_tax = capital_tax + cess + surcharge

        tax_details["non_taxable"] = non_taxable
        tax_details["taxable_amount"] = taxable_amount
        tax_details["capital_tax"] = capital_tax
        tax_details["cess"] = cess
        tax_details["surcharge"] = surcharge
        tax_details["total_capital_tax"] = total_capital_tax
    else:  # Short term
        capital_tax = total_gain * 0.20

        # Calculate cess and surcharge
        cess = total_gain * 0.0225
        surcharge = cess * 0.10
        total_capital_tax = capital_tax + cess + surcharge

        tax_details["capital_tax"] = capital_tax
        tax_details["cess"] = cess
        tax_details["surcharge"] = surcharge
        tax_details["total_capital_tax"] = total_capital_tax

    gain_after_capital_tax = total_gain - total_capital_tax
    tax_details["gain_after_capital_tax"] = gain_after_capital_tax

    # Calculate income tax if income_slab is provided
    if income_slab is not None:
        income_tax = gain_after_capital_tax * (income_slab / 100)
        final_gain = gain_after_capital_tax - income_tax
        tax_details["income_tax"] = income_tax
        tax_details["income_tax_rate"] = income_slab
    else:
        final_gain = gain_after_capital_tax

    tax_details["final_gain"] = final_gain

    return final_gain, tax_details

def calculate_portfolio_plan(initial_amount, return_rate, monthly_withdrawal, monthly_investment, years,
                         step_up_months=None, step_up_percent=None, inflation_rate=None, tax_rate=None):
    results = []
    annual_rate = return_rate / 100
    monthly_rate = annual_rate / 12
    total_months = years * 12

    # Initialize values
    current_monthly_invest = monthly_investment
    current_monthly_withdraw = monthly_withdrawal
    balance = initial_amount
    next_step_up = step_up_months if step_up_months and step_up_percent else None
    inflation_rate_decimal = inflation_rate / 100 if inflation_rate else 0
    tax_rate = tax_rate / 100 if tax_rate else 0

    total_invested = initial_amount
    current_year = 1

    # Annual tracking
    annual_data = {
        'start_balance': initial_amount,
        'investment': 0,
        'withdrawal': 0,
        'returns': 0,
        'success': True
    }

    # Check if we're dealing with a simple scenario (no step-ups)
    # Note: We still use the formula approach even if inflation is specified
    # as inflation shouldn't affect the nominal calculation
    simple_scenario = not next_step_up

    if simple_scenario and monthly_investment == 0 and monthly_withdrawal == 0:
        # Simple compounding without monthly transactions
        for year in range(1, years + 1):
            start_balance = balance if year == 1 else results[year-2].end_balance

            # Calculate annual return
            annual_return = start_balance * annual_rate

            # Apply tax if applicable
            if tax_rate:
                annual_return *= (1 - tax_rate)

            end_balance = start_balance + annual_return

            results.append(PortfolioResult(
                year=year,
                start_balance=start_balance,
                end_balance=end_balance,
                withdrawal=0,
                investment=0,
                returns=annual_return,
                withdrawal_success=True
            ))

        total_withdrawals = 0
        total_investments = 0
        success_rate = 100.0
    elif simple_scenario and (monthly_investment != 0 or monthly_withdrawal != 0):
        # For simple scenarios with monthly investments/withdrawals, use the formula approach
        # regardless of inflation setting (inflation doesn't affect nominal values)

        # Calculate Annual Breakdown
        for year in range(1, years + 1):
            # Lump sum part
            lump_year = initial_amount * (1 + annual_rate) ** year
            # Monthly part up to this year
            months_in_year = year * 12

            # Use formula for sip and withdrawal calculations
            sip_part = 0
            withdrawal_part = 0

            if monthly_investment > 0:
                sip_part = monthly_investment * (((1 + monthly_rate)**months_in_year - 1) / monthly_rate) * (1 + monthly_rate)

            if monthly_withdrawal > 0:
                withdrawal_part = monthly_withdrawal * (((1 + monthly_rate)**months_in_year - 1) / monthly_rate) * (1 + monthly_rate)

            end_balance = lump_year + sip_part - withdrawal_part

            # Start balance is previous year's end balance
            if year == 1:
                start_balance = initial_amount
            else:
                start_balance = results[year-2].end_balance  # Adjusting for 0-based index

            # Calculate returns for the year (approximate)
            annual_investment = monthly_investment * 12
            annual_withdrawal = monthly_withdrawal * 12
            returns = end_balance - start_balance - annual_investment + annual_withdrawal

            # Apply tax if applicable
            if tax_rate:
                returns *= (1 - tax_rate)
                end_balance = start_balance + returns + annual_investment - annual_withdrawal

            results.append(PortfolioResult(
                year=year,
                start_balance=start_balance,
                end_balance=end_balance,
                withdrawal=annual_withdrawal,
                investment=annual_investment,
                returns=returns,
                withdrawal_success=True
            ))

        total_withdrawals = monthly_withdrawal * total_months
        total_investments = monthly_investment * total_months
        success_rate = 100.0
    else:
        # Monthly calculation for scenarios with step-ups
        # This branch should only be used when step-ups are configured
        for month in range(1, total_months + 1):
            # Apply step-up if configured
            if next_step_up and month > 1 and (month - 1) % next_step_up == 0:
                current_monthly_invest *= (1 + step_up_percent/100)

            # Store monthly contribution (without inflation effect for withdrawal calculation)
            this_month_investment = current_monthly_invest
            this_month_withdrawal = current_monthly_withdraw

            # Apply inflation to withdrawals if configured, but only for user display
            # This doesn't affect the actual portfolio calculation
            if inflation_rate_decimal and month > 1 and (month - 1) % 12 == 0:
                current_monthly_withdraw *= (1 + inflation_rate_decimal)

            # Process transactions
            balance += this_month_investment
            total_invested += this_month_investment
            annual_data['investment'] += this_month_investment

            # Withdrawal logic
            withdrawal_success = True
            if this_month_withdrawal > 0:
                if balance >= this_month_withdrawal:
                    balance -= this_month_withdrawal
                    annual_data['withdrawal'] += this_month_withdrawal
                else:
                    annual_data['withdrawal'] += balance
                    balance = 0
                    annual_data['success'] = False
                    withdrawal_success = False

            # Apply returns (monthly compounding)
            monthly_return = balance * monthly_rate

            # Apply tax on returns if applicable
            if tax_rate:
                monthly_return *= (1 - tax_rate)

            balance += monthly_return
            annual_data['returns'] += monthly_return

            # Yearly breakdown
            if month % 12 == 0:
                results.append(PortfolioResult(
                    year=month//12,
                    start_balance=annual_data['start_balance'],
                    end_balance=balance,
                    withdrawal=annual_data['withdrawal'],
                    investment=annual_data['investment'],
                    returns=annual_data['returns'],
                    withdrawal_success=annual_data['success']
                ))

                # Reset annual data
                annual_data = {
                    'start_balance': balance,
                    'investment': 0,
                    'withdrawal': 0,
                    'returns': 0,
                    'success': True
                }

                current_year += 1

        # Calculate totals
        total_withdrawals = sum(r.withdrawal for r in results)
        total_investments = total_invested - initial_amount  # Only count monthly investments
        success_rate = (sum(1 for r in results if r.withdrawal_success) / years * 100)

    # Calculate inflation-adjusted values separately
    inflation_adjusted_values = None
    if inflation_rate:
        final_balance = results[-1].end_balance
        inflation_factor = (1 + inflation_rate_decimal) ** years
        inflation_adjusted_final_balance = final_balance / inflation_factor
        inflation_adjusted_values = {
            'inflation_adjusted_final_balance': inflation_adjusted_final_balance
        }

    return results, total_withdrawals, total_investments, success_rate, [], inflation_adjusted_values

def format_indian_number(number):
    sign = '-' if number < 0 else ''
    number = abs(number)
    if number >= 1e7:
        return f"₹{sign}{number/1e7:.2f}Cr"
    elif number >= 1e5:
        return f"₹{sign}{number/1e5:.2f}L"
    else:
        return f"₹{sign}{number:,.2f}"
# HTML template with embedded CSS

HTML_TEMPLATE = '''
<!DOCTYPE html>
<html>
<head>
    <title>Professional Withdrawal Plan Analysis</title>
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
        .input-section {
            background-color: #090C09;
            padding: 20px;
            border-radius: 8px;
            margin-bottom: 20px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.3);
        }
        .result-table {
            width: 100%;
            border-collapse: collapse;
            margin-top: 20px;
            background-color: #090C09;
            box-shadow: 0 2px 4px rgba(0,0,0,0.3);
        }
        .result-table th, .result-table td {
            border: 1px solid #2c3e50;
            padding: 12px;
            text-align: right;
        }
        .result-table th {
            background-color: #2c3e50;
            color: #e0e0e0;
        }
        .result-table tr:nth-child(even) {
            background-color: #1f2322;
        }
        .chart-container {
            background-color: #090C09;
            padding: 20px;
            border-radius: 8px;
            margin-top: 20px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.3);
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
        h1, h2 {
            color: #e0e0e0;
        }
        .input-group {
            margin-bottom: 15px;
        }
        input[type="number"] {
            width: 200px;
            padding: 8px;
            border: 1px solid #2c3e50;
            border-radius: 4px;
            background-color: #1f2322;
            color: #e0e0e0;
        }
        input[type="submit"] {
            background-color: #2c3e50;
            color: #e0e0e0;
            padding: 10px 20px;
            border: none;
            border-radius: 4px;
            cursor: pointer;
        }
        input[type="submit"]:hover {
            background-color: #34495e;
        }
        .alert {
            padding: 15px;
            margin-bottom: 20px;
            border-radius: 4px;
        }
        .alert-warning {
            background-color: #332d1a;
            border: 1px solid #473d1a;
            color: #ffd700;
        }
        .alert-success {
            background-color: #1a332d;
            border: 1px solid #1a4733;
            color: #00ff7f;
        }
        label {
            color: #e0e0e0;
        }
        .input-section {
    background: linear-gradient(145deg, #1e2322, #090C09);
    padding: 2rem;
    border-radius: 12px;
    box-shadow: 0 8px 32px rgba(0, 0, 0, 0.2);
    border: 1px solid rgba(255, 255, 255, 0.05);
}

.analysis-form {
    display: flex;
    flex-direction: column;
}

.form-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
    gap: 1.5rem;
}

.input-group {
    display: flex;
    flex-direction: column;
}

.input-label {
    display: flex;
    flex-direction: column;
    gap: 0.5rem;
}

.label-text {
    font-size: 0.9rem;
    color: #a0a0a0;
    font-weight: 500;
    letter-spacing: 0.5px;
}

.input-wrapper {
    position: relative;
    display: flex;
    align-items: center;
}

.form-input {
    width: 100%;
    padding: 0.75rem;
    padding-left: 2rem;
    border: 1px solid rgba(255, 255, 255, 0.1);
    border-radius: 8px;
    background-color: rgba(0, 0, 0, 0.2);
    color: #e0e0e0;
    font-size: 1rem;
    transition: all 0.3s ease;
}

.form-input:focus {
    outline: none;
    border-color: #3498db;
    box-shadow: 0 0 0 2px rgba(52, 152, 219, 0.2);
}

.currency-symbol,
.percentage-symbol,
.year-symbol {
    position: absolute;
    color: #a0a0a0;
    font-size: 0.9rem;
}

.currency-symbol {
    left: 0.75rem;
}

.percentage-symbol,
.year-symbol {
    right: 0.75rem;
}

.submit-button {
    background: linear-gradient(135deg, #2980b9, #3498db);
    color: white;
    padding: 1rem 2rem;
    border: none;
    border-radius: 8px;
    font-size: 1rem;
    font-weight: 600;
    cursor: pointer;
    transition: all 0.3s ease;
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 0.5rem;
    margin-top: 1rem;
    width: 100%;
    max-width: 300px;
    margin-left: auto;
    margin-right: auto;
}

.submit-button:hover {
    background: linear-gradient(135deg, #3498db, #2980b9);
    transform: translateY(-2px);
    box-shadow: 0 4px 12px rgba(52, 152, 219, 0.3);
}

.button-icon {
    font-size: 1.2rem;
}
.header-section {
    text-align: center;
    margin: 20px auto;
    padding: 20px;
}

.header-content {
    display: flex; /* Enable flexbox */
    align-items: center; /* Align items vertically */
    justify-content: space-between; /* Space between header and back button */
    margin-bottom: 10px; /* Add space below header content */
}

.header-content h1 {
    font-size: 2.5rem;
    font-weight: bold;
    color: #e0e0e0;
    margin: 0; /* Remove extra margin */
    margin-left:26rem;
}

.back-button {
    padding: 5px 10px;
    background-color: transparent;
    border: 2px solid #ffffff; /* White border */
    color: #ffffff; /* Arrow color */
    font-size: 1rem; /* Font size */
    font-weight: bold;
    text-align: center;
    text-decoration: none;
    border-radius: 8px; /* Rounded corners */
    transition: all 0.3s ease; /* Smooth transition for hover effects */
    width: 40px; /* Adjust size */
    height: 40px; /* Adjust size */
    display: flex; /* Flexbox for centering text inside */
    align-items: center; /* Vertical centering */
    justify-content: center; /* Horizontal centering */
}

/* Hover Effect */
.back-button:hover {
    background-color: #ffffff; /* White background */
    color: #0f1110; /* Black arrow */
}

.header-section p {
    font-size: 1.2rem;
    color: #a0a0a0;
    margin-top: 0;
}
 .calculator-form {
        display: flex;
        background: #090C09;
        border-radius: 16px;
        box-shadow: 0 4px 12px rgba(0,0,0,0.05);
        overflow: hidden;
        margin-top: 2rem;
    }

    .form-description {
        flex: 1;
        padding: 30px;
        background: linear-gradient(183deg, #000837, #0407259e);
    }

    .form-description h2 {
        color: #4299e1;
        margin: 0 0 16px 0;
        font-size: 24px;
    }

    .form-description p {
        color: #e2e8f0;
        line-height: 1.6;
        margin: 0;
    }

    .form-inputs {
        flex: 1.5;
        padding: 30px;
        background: #090C09;
    }

    .input-group {
        margin-bottom: 20px;
        text-align: left;
    }

    .input-group label {
        display: block;
        color: #e2e8f0;
        font-weight: 600;
        margin-bottom: 8px;
        font-size: 13px;
    }

    .input-wrapper {
        position: relative;
        display: flex;
        align-items: center;
    }

    .input-wrapper input {
        width: 94%;
        padding: 8px 15px;
        font-size: 13px;
        color: #e2e8f0;
        background: #0f1110;
        border: 2px solid #2d3748;
        border-radius: 5px;
        transition: all 0.3s ease;
    }

    .input-wrapper input:focus {
        border-color: #3b82f6;
        outline: none;
        box-shadow: 0 0 0 2px rgba(59, 130, 246, 0.1);
    }

    .calculate-button {
        background: linear-gradient(135deg, #2563eb, #1e40af);
        color: white;
        padding: 10px 20px;
        font-size: 14px;
        font-weight: 600;
        border: none;
        border-radius: 5px;
        cursor: pointer;
        width: 100%;
        transition: background-color 0.3s ease, transform 0.2s ease;
    }

    .calculate-button:hover {
        transform: translateY(-2px);
    }

    .calculate-button:active {
        transform: translateY(0);
    }

    /* Responsive adjustments */
    @media (max-width: 768px) {
        .calculator-form {
            flex-direction: column;
        }

        .form-description,
        .form-inputs {
            padding: 20px;
        }
    }
/* PDF Download Form Specific Styles */
.input-section#pdfDownloadForm {
    max-width: 350px;
    margin: 1rem auto;
    padding: 1.5rem;
    background: #090C09;
    border-radius: 8px;
    box-shadow: 0 4px 6px rgba(0,0,0,0.3);
    transition: transform 0.2s ease;
}

/* Header Styles */
.input-section#pdfDownloadForm h2 {
    color: #e0e0e0;
    font-size: 1.4rem;
    margin-bottom: 1rem;
    text-align: center;
    font-weight: 600;
    padding-bottom: 0.5rem;
    border-bottom: 2px solid #4299e1;
}

/* Form Styles */
#pdfDownloadForm .input-group {
    margin-bottom: 1rem;
}

#pdfDownloadForm .input-group input {
    width: 94%;
    padding: 0.6rem;
    border: 1px solid #2d3748;
    border-radius: 6px;
    font-size: 0.9rem;
    background-color: #0f1110;
    color: #e0e0e0;
}

#pdfDownloadForm .input-group input:focus {
    border-color: #4299e1;
    outline: none;
}

/* Button Styles */
#pdfDownloadForm .btn-download {
    width: 100%;
    padding: 0.6rem 1rem;
    background: linear-gradient(135deg, #2563eb, #1e40af);
    color: white;
    border: none;
    border-radius: 6px;
    font-size: 0.9rem;
    font-weight: 500;
    cursor: pointer;
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 0.5rem;
    transition: all 0.2s ease;
    margin-top: 0.5rem;
}

/* Loader Styles */
#pdfDownloadForm .download-loader {
    text-align: center;
    margin: 0.5rem 0;
    padding: 0.5rem;
}

@keyframes spin {
    0% { transform: rotate(0deg); }
    100% { transform: rotate(360deg); }
}

#pdfDownloadForm .spinner {
    width: 24px;
    height: 24px;
    margin: 0 auto 0.5rem;
    border: 2px solid #2d3748;
    border-top: 2px solid #4299e1;
    border-radius: 50%;
    animation: spin 1s linear infinite;
}

/* Success Message Styles */
#pdfDownloadForm .download-success {
    text-align: center;
    margin: 0.5rem 0;
    padding: 0.5rem;
    background: rgba(72, 187, 120, 0.2);
    border: 1px solid #48bb78;
    border-radius: 6px;
    color: #9ae6b4;
    font-size: 0.9rem;
}
 .tab-container {
            margin-top: 2rem;
        }

        .tabs {
            display: flex;
            gap: 1rem;
            margin-bottom: 2rem;
        }

        .tab {
            padding: 1rem 2rem;
            background: #090C09;
            border: 2px solid #2d3748;
            border-radius: 8px;
            color: #e0e0e0;
            cursor: pointer;
            transition: all 0.3s ease;
        }

        .tab.active {
            background: #2563eb;
            border-color: #2563eb;
        }

        .calculator-forms {
            display: flex;
            gap: 2rem;
            flex-wrap: wrap;
        }

        .calculator-form {
            flex: 1;
            min-width: 300px;
        }


/* Responsive Adjustments */
@media (max-width: 400px) {
    .input-section#pdfDownloadForm {
        margin: 0.5rem;
        padding: 1rem;
    }

    .input-section#pdfDownloadForm h2 {
        font-size: 1.2rem;
    }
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
            justify-content: center; /* Center horizontally */
            align-items: center; /* Center vertically */
        }

        .footer-container {
            width: 100%;
            max-width: 1200px;
            margin: 0;
            padding: 0 20px;
            display: flex;
            justify-content: center; /* Center the content */
        }

        .footer-text {
            color: #a0a0a0;
            margin: 0;
            text-align: center;
            font-size: 14px;
            width: 100%; /* Ensure text takes full width */
        }

        .derrise-link {
            color: #4299e1;
            text-decoration: none;
            font-weight: bold;
            transition: color 0.3s ease;
        }

        .derrise-link:hover {
            color: #63b3ed;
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
            border-top: 5px solid #4299e1;
            border-radius: 50%;
            animation: spin 1s linear infinite;
            margin: 0 auto 1rem;
        }

        @keyframes spin {
            0% { transform: rotate(0deg); }
            100% { transform: rotate(360deg); }
        }
        .tax-modal {
            display: none;
            position: fixed;
            z-index: 1000;
            left: 0;
            top: 0;
            width: 100%;
            height: 100%;
            overflow: auto;
            background-color: rgba(0,0,0,0.7);
        }

        .tax-modal-content {
            background-color: rgb(12, 11, 16);
            margin: 10% auto;
            padding: 20px;
            border: 1px solid #3d3d3d;
            width: 80%;
            max-width: 600px;
            border-radius: 5px;
            color: white;
        }

        /* Improved Tax Dropdown Styling */
.tax-dropdown {
    width: 100%;
    padding: 0.75rem;
    border: 2px solid #2d3748;
    border-radius: 8px;
    background-color: #0f1110;
    color: #e0e0e0;
    font-size: 1rem;
    appearance: none;
    -webkit-appearance: none;
    background-image: url("data:image/svg+xml;charset=US-ASCII,<svg xmlns='http://www.w3.org/2000/svg' width='16' height='16' fill='%23a0a0a0'><path d='M8 11L3 6l1-1 4 4 4-4 1 1z'/></svg>");
    background-repeat: no-repeat;
    background-position: right 0.75rem center;
    transition: border-color 0.3s ease;
}

.tax-dropdown:focus {
    border-color: #4299e1;
    outline: none;
    box-shadow: 0 0 0 2px rgba(66, 153, 225, 0.2);
}

        .close-modal {
            color: #aaa;
            float: right;
            font-size: 28px;
            font-weight: bold;
            cursor: pointer;
        }

        .close-modal:hover {
            color: white;
        }

        .tax-breakdown-item {
            margin: 8px 0;
            padding: 5px 0;
            border-bottom: 1px solid #333;
        }

        .final-value {
            font-weight: bold;
            color: #FF6062;
            font-size: 1.1em;
            padding: 10px 0;
        }

        /* Tax breakdown button */
        .tax-breakdown-btn {
            background: none;
            border: none;
            color: #62a9ff;
            text-decoration: underline;
            cursor: pointer;
            padding: 0;
            font: inherit;
        }

        .dropdown-white-text .Select-control {
            background-color: rgb(12, 11, 16);
            color: white;
        }

        .dropdown-white-text .Select-value-label,
        .dropdown-white-text .Select-placeholder {
            color: white !important;
        }

        .dropdown-white-text .Select-menu-outer {
            background-color: rgb(20, 20, 25);
        }

        .dropdown-white-text .Select-option {
            background-color: rgb(20, 20, 25);
            color: white;
        }

        .dropdown-white-text .Select-option.is-selected,
        .dropdown-white-text .Select-option.is-focused {
            background-color: rgb(50, 50, 60);
        }
         /* Tax Breakdown Button */
    .tax-breakdown-btn {
      background: linear-gradient(135deg, #1f2937, #111827);
      color: var(--text-primary);
      border: 1px solid var(--border-color);
      border-radius: 6px;
      padding: 8px 14px;
      font-size: 14px;
      font-weight: 500;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 8px;
      transition: all 0.2s ease;
      box-shadow: 0 2px 4px var(--shadow-color);
    }

    .tax-breakdown-btn:hover {
      background: linear-gradient(135deg, #273344, #1a2234);
      transform: translateY(-1px);
      box-shadow: 0 4px 6px var(--shadow-color);
    }

    .tax-breakdown-btn svg {
      width: 16px;
      height: 16px;
    }

    /* Tax Modal */
    .tax-modal {
      display: none;
      position: fixed;
      z-index: 1000;
      left: 0;
      top: 0;
      width: 100%;
      height: 100%;
      overflow: auto;
      background-color: rgba(0, 0, 0, 0.7);
      backdrop-filter: blur(4px);
    }

    .tax-modal-content {
      background: linear-gradient(145deg, #0c0d12, #12151c);
      margin: 8% auto;
      padding: 0;
      width: 90%;
      max-width: 500px;
      border-radius: 12px;
      box-shadow: 0 12px 28px rgba(0, 0, 0, 0.5);
      border: 1px solid rgba(255, 255, 255, 0.08);
      overflow: hidden;
      animation: modalFadeIn 0.3s ease;
    }

    @keyframes modalFadeIn {
      from { opacity: 0; transform: translateY(-20px); }
      to { opacity: 1; transform: translateY(0); }
    }

    .modal-header {
      background: linear-gradient(to right, #1e293b, #0f172a);
      padding: 16px 24px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      border-bottom: 1px solid rgba(255, 255, 255, 0.08);
    }

    .modal-header h2 {
      color: var(--text-primary);
      margin: 0;
      font-size: 18px;
      font-weight: 600;
    }

    .close-modal {
      color: var(--text-secondary);
      background: none;
      border: none;
      font-size: 24px;
      cursor: pointer;
      transition: color 0.2s ease;
      width: 32px;
      height: 32px;
      display: flex;
      align-items: center;
      justify-content: center;
      border-radius: 50%;
    }

    .close-modal:hover {
      color: var(--text-primary);
      background-color: rgba(255, 255, 255, 0.1);
    }

    .modal-body {
      padding: 24px;
    }

    .tax-breakdown-section {
      margin-bottom: 24px;
    }

    .section-title {
      color: var(--accent-blue);
      font-size: 15px;
      font-weight: 600;
      margin-bottom: 12px;
    }

    .breakdown-item {
      display: flex;
      justify-content: space-between;
      padding: 10px 0;
      border-bottom: 1px solid rgba(255, 255, 255, 0.06);
    }

    .item-label {
      color: var(--text-secondary);
      font-size: 14px;
    }

    .item-value {
      color: var(--text-primary);
      font-weight: 500;
      font-size: 14px;
    }

    .final-value-container {
      background: rgba(59, 130, 246, 0.1);
      border-radius: 8px;
      padding: 16px;
      margin-top: 16px;
      border-left: 3px solid var(--accent-blue);
    }

    .final-value {
      display: flex;
      justify-content: space-between;
      align-items: center;
    }

    .final-value .item-label {
      color: var(--text-primary);
      font-size: 16px;
      font-weight: 600;
    }

    .final-value .item-value {
      color: var(--accent-blue);
      font-size: 18px;
      font-weight: 700;
    }

    .tax-info {
      font-size: 13px;
      color: var(--text-secondary);
      margin-top: 16px;
      padding: 12px;
      background-color: rgba(255, 255, 255, 0.05);
      border-radius: 6px;
    }

    .tax-info svg {
      margin-right: 6px;
      vertical-align: middle;
    }
   /* Tax Breakdown Button - Positioned in top right */
.tax-breakdown-btn {
  background: linear-gradient(135deg, #1f2937, #111827);
  color: var(--text-primary);
  border: 1px solid var(--border-color);
  border-radius: 6px;
  padding: 6px 10px;
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  transition: all 0.2s ease;
  box-shadow: 0 2px 4px var(--shadow-color);
  position: absolute;
  top: 12px;
  right: 12px;
}

.tax-breakdown-btn:hover {
  background: linear-gradient(135deg, #273344, #1a2234);
  transform: translateY(-1px);
  box-shadow: 0 4px 6px var(--shadow-color);
}

.tax-breakdown-btn svg {
  width: 16px;
  height: 16px;
}

/* Make parent card position relative for proper button positioning */
.metric-card {
  position: relative;
}

/* Tax Modal - Improved positioning */
.tax-modal {
  display: none;
  position: fixed;
  z-index: 1000;
  left: 0;
  top: 0;
  width: 100%;
  height: 100%;
  overflow: hidden;
  background-color: rgba(0, 0, 0, 0.7);
  backdrop-filter: blur(4px);
}

.tax-modal-content {
  background: linear-gradient(145deg, #0c0d12, #12151c);
  margin: 10vh auto;
  padding: 0;
  width: 90%;
  max-width: 500px;
  max-height: 80vh;
  border-radius: 12px;
  box-shadow: 0 12px 28px rgba(0, 0, 0, 0.5);
  border: 1px solid rgba(255, 255, 255, 0.08);
  overflow: hidden;
  animation: modalFadeIn 0.3s ease;
  display: flex;
  flex-direction: column;
}

.modal-body {
  padding: 24px;
  overflow-y: auto;
  max-height: calc(80vh - 70px);
}

/* Total tax calculation - Now using the blue highlight style */
.total-tax-container {
  background: rgba(59, 130, 246, 0.1);
  border-radius: 8px;
  padding: 16px;
  margin-top: 16px;
  border-left: 3px solid var(--accent-blue);
}

.total-tax-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.total-tax-row .item-label {
  color: var(--text-primary);
  font-size: 16px;
  font-weight: 600;
}

.total-tax-row .item-value {
  color: var(--accent-blue);
  font-size: 18px;
  font-weight: 700;
}

/* Approximate gain styling - now as a regular row */
.approximate-gain {
  display: flex;
  justify-content: space-between;
  margin-top: 16px;
  padding-top: 16px;
  border-top: 1px solid rgba(255, 255, 255, 0.08);
}

.approximate-gain .item-label {
  color: var(--text-secondary);
  font-weight: 500;
  font-size: 14px;
}

.approximate-gain .item-value {
  color: var(--text-primary);
  font-weight: 500;
  font-size: 14px;
}


    </style>
</head>
<body>
<div class="loader-overlay" id="loaderOverlay">
    <div class="loader-content">
        <div class="loader-spinner"></div>
        <p>Analyzing your portfolio...</p>
    </div>
</div>
<!-- Header Section -->
<div class="header-section">
    <div class="header-content">
        <h1>Investment Plan</h1>
        <a href="/upload/{{ user_id }}" class="back-button">←</a>
    </div>
    <p>Analyze your investment and withdrawal plans with precision and clarity.</p>
</div>

<div class="calculator-form">
    <div class="form-description">
        <h2>Investment Plan</h2>
        <p>Calculate how your portfolio will perform based on your initial investment, expected returns, planned monthly investments, and withdrawals. This analysis helps you plan for both wealth accumulation and sustainable withdrawals.</p>
    </div>
    <div class="form-inputs">
        <form method="POST" class="analysis-form" id="analysisForm">
            <div class="input-group">
                <label for="initial_amount">Lumsum Investment (₹)</label>
                <div class="input-wrapper">
                    <input
                        type="number"
                        name="initial_amount"
                        value="{{ initial_amount if initial_amount is not none else 1000000 }}"
                        required
                        min="0"
                    >
                </div>
            </div>

            <div class="input-group">
                <label for="return_rate">Expected Return Rate (%)</label>
                <div class="input-wrapper">
                    <input
                        type="number"
                        name="return_rate"
                        value="{{ return_rate if return_rate is not none else 8 }}"
                        required
                        min="1"
                        max="30"
                        step="0.1"
                    >
                </div>
            </div>

            <div class="input-group">
                <label for="monthly_investment">Monthly Investment (₹)</label>
                <div class="input-wrapper">
                    <input
                        type="number"
                        name="monthly_investment"
                        value="{{ monthly_investment if monthly_investment is not none else 5000 }}"
                        required
                        min="0"
                    >
                </div>
            </div>

            <div class="input-group">
    <label for="step_up_months">Step Up Every (months)</label>
    <div class="input-wrapper">
        <input
            type="number"
            name="step_up_months"
            min="0"
            placeholder="Optional"
            value="{{ step_up_months if step_up_months is not none else '' }}">
    </div>
</div>

<div class="input-group">
    <label for="step_up_percent">Step Up Percentage</label>
    <div class="input-wrapper">
        <input
            type="number"
            name="step_up_percent"
            min="0"
            step="0.1"
            placeholder="Optional"
            value="{{ step_up_percent if step_up_percent is not none else '' }}">
    </div>
</div>

            <div class="input-group">
                <label for="monthly_withdrawal">Monthly Withdrawal (₹)</label>
                <div class="input-wrapper">
                    <input
                        type="number"
                        name="monthly_withdrawal"
                        value="{{ monthly_withdrawal if monthly_withdrawal is not none else 0 }}"
                        required
                        min="0"
                    >
                </div>
            </div>

            <div class="input-group">
                <label for="years">Analysis Period (Years)</label>
                <div class="input-wrapper">
                    <input
                        type="number"
                        name="years"
                        value="{{ years if years is not none else 30 }}"
                        required
                        min="1"
                    >
                </div>
            </div>



<div class="input-group">
    <label for="inflation_rate">Inflation Rate (% p.a.)</label>
    <div class="input-wrapper">
        <input
            type="number"
            name="inflation_rate"
            min="0"
            step="0.1"
            value="{{ inflation_rate if inflation_rate is not none else '' }}"
            placeholder="Optional">
    </div>
</div>

            <div class="input-group">
                <label for="tax_type">Taxation</label>
                <div class="input-wrapper">
                    <select name="tax_type" id="tax_type" class="tax-dropdown">
                        <option value="">No Tax</option>
                        <option value="short" {% if tax_type == 'short' %}selected{% endif %}>Short Term Gain Tax (20%)</option>
                        <option value="long" {% if tax_type == 'long' %}selected{% endif %}>Long Term Gain Tax (12.5%)</option>
                    </select>
                </div>
            </div>

            <div class="input-group" id="income_slab_group">
                <label for="income_slab">Income Tax Slab</label>
                <div class="input-wrapper">
                    <select name="income_slab" id="income_slab" class="tax-dropdown">
                        <option value="0">Select Income Tax Slab (0%)</option>
                        <option value="5" {% if income_slab == 5 %}selected{% endif %}>5%</option>
                        <option value="10" {% if income_slab == 10 %}selected{% endif %}>10%</option>
                        <option value="15" {% if income_slab == 15 %}selected{% endif %}>15%</option>
                        <option value="20" {% if income_slab == 20 %}selected{% endif %}>20%</option>
                        <option value="25" {% if income_slab == 25 %}selected{% endif %}>25%</option>
                        <option value="30" {% if income_slab == 30 %}selected{% endif %}>30%</option>
                    </select>
                </div>
            </div>

            <button type="submit" class="calculate-button">
                Analyze Portfolio Plan
            </button>
        </form>
    </div>
</div>

{% if results %}
<div class="metrics-grid">
    <div class="metric-card">
        <div class="metric-title">Lumsum Investment</div>
        <div class="metric-value">{{ format_indian_number(initial_amount) }}</div>
    </div>
    <div class="metric-card">
        <div class="metric-title">Total Monthly Investment</div>
        <div class="metric-value">{{ format_indian_number(total_investments) }}</div>
    </div>
    <div class="metric-card">
        <div class="metric-title">Total Monthly Withdrawal</div>
        <div class="metric-value">{{ format_indian_number(total_withdrawals) }}</div>
    </div>
    <div class="metric-card">
        <div class="metric-title">Approximate Final Balance</div>
        <div class="metric-value">{{ format_indian_number(results[-1].end_balance) }}</div>
    </div>
</div>

<div class="metrics-grid">
    <div class="metric-card">
        <div class="metric-title">Total Investment</div>
        <div class="metric-value">{{ format_indian_number(initial_amount + total_investments) }}</div>
    </div>
    <div class="metric-card">
        <div class="metric-title">Approximate Total Gain</div>
        <div class="metric-value">{{ format_indian_number(total_gain) }}</div>
    </div>
    {% if inflation_rate is not none %}
<div class="metric-card">
    <div class="metric-title">Inflation Adjusted Final Balance</div>
    <div class="metric-value">{{ format_indian_number(inflation_adjusted_final_balance) }}</div>
</div>
<div class="metric-card">
    <div class="metric-title">Approximate Gain After Inflation</div>
    <div class="metric-value">{{ format_indian_number(inflation_adjusted_gain) }}</div>
</div>
{% endif %}

{% if tax_type %}
<div class="metric-card">
    <div class="metric-title">Approximate Gain After Tax</div>
    <div class="metric-value">
        {{ format_indian_number(gain_after_tax) }}
    </div>
</div>
<div class="metric-card">
    <div class="metric-title">Total Tax</div>
    <div class="metric-value">
        {{ format_indian_number(total_tax) }}
        <button class="tax-breakdown-btn" onclick="openTaxModal()">
            <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <rect width="18" height="18" x="3" y="3" rx="2" />
                <path d="M3 9h18" />
                <path d="M9 21V9" />
            </svg>

        </button>
    </div>
</div>
{% endif %}
</div>

<!-- Tax Breakdown Modal - Enhanced Version -->
<div id="taxModal" class="tax-modal">
    <div class="tax-modal-content">
        <div class="modal-header">
            <h2>Tax Calculation Breakdown</h2>
            <button class="close-modal" onclick="closeTaxModal()">&times;</button>
        </div>
        <div class="modal-body" id="taxBreakdownContent">
            <!-- Dynamic content will be inserted here by JavaScript -->
        </div>
    </div>
</div>

{% if withdrawal_success_rate != 100 %}
<div class="metric-card">
    <div class="metric-title">Withdrawal Success Rate</div>
    <div class="metric-value">{{ "{:.1f}%".format(withdrawal_success_rate) }}</div>
</div>
{% endif %}

{% if alerts %}
{% for alert in alerts %}
<div class="alert {{ alert.type }}">
    {{ alert.message }}
</div>
{% endfor %}
{% endif %}

<div class="chart-container">
    <div id="balanceChart"></div>
</div>

<div class="chart-container">
    <div id="cashFlowChart"></div>
</div>

<div class="chart-container">
    <div id="breakdownChart"></div>
</div>
<div class="chart-container">
    <div id="cumulativeReturnsChart"></div>
</div>
<div class="chart-container">
    <div id="scenarioAnalysisChart"></div>
</div>

<div class="chart-container">
    <div id="monthlyInvestmentImpactChart"></div>
</div>
<!-- Add this HTML section to your template where you want the step-up charts to appear -->
{% if step_up_months and step_up_percent %}
<div class="step-up-charts-section">
    <div class="section-header">
        <h2>Step-Up Investment Analysis</h2>
        <p class="section-description">
            Analysis of how increasing your monthly investment by {{ step_up_percent }}% every {{ step_up_months }} months impacts your portfolio growth over time.
        </p>
    </div>

    <div class="chart-container">
        <div id="stepUpComparisonChart"></div>
    </div>

    <div class="chart-container">
        <div id="stepUpInvestmentAmountChart"></div>
    </div>

    <div class="chart-container">
        <div id="cumulativeInvestmentComparisonChart"></div>
    </div>

    <div class="chart-container">
        <div id="roiComparisonChart"></div>
    </div>

    <script>
        {% if step_up_comparison_chart %}
        Plotly.newPlot('stepUpComparisonChart', {{ step_up_comparison_chart | safe }});
        {% endif %}

        {% if step_up_investment_amount_chart %}
        Plotly.newPlot('stepUpInvestmentAmountChart', {{ step_up_investment_amount_chart | safe }});
        {% endif %}

        {% if cumulative_investment_comparison_chart %}
        Plotly.newPlot('cumulativeInvestmentComparisonChart', {{ cumulative_investment_comparison_chart | safe }});
        {% endif %}

        {% if roi_comparison_chart %}
        Plotly.newPlot('roiComparisonChart', {{ roi_comparison_chart | safe }});
        {% endif %}
    </script>
</div>
{% endif %}
{% if tax_type %}
<div class="chart-container">
    <div id="taxComparisonChart"></div>
</div>
<script>
    {% if tax_comparison_chart %}
    Plotly.newPlot('taxComparisonChart', {{ tax_comparison_chart | safe }});
    {% endif %}
</script>
{% endif %}
{% if inflation_rate %}
<div class="chart-container">
    <div id="inflationComparisonChart"></div>
</div>
<script>
    {% if inflation_comparison_chart %}
    {{ inflation_comparison_chart | safe }}
    {% endif %}
</script>
{% endif %}

<div class="input-section" id="pdfDownloadForm">
    <form id="downloadForm" method="POST" action="/withdrawal/download_pdf">
        <input type="hidden" name="initial_amount" value="{{ initial_amount }}">
        <input type="hidden" name="return_rate" value="{{ return_rate }}">
        <input type="hidden" name="monthly_investment" value="{{ monthly_investment }}">
        <input type="hidden" name="monthly_withdrawal" value="{{ monthly_withdrawal }}">
        <input type="hidden" name="years" value="{{ years }}">
        <input type="hidden" name="user_id" value="{{ user_id }}">
        <input type="hidden" name="step_up_months" value="{{ step_up_months if step_up_months else '' }}">
<input type="hidden" name="step_up_percent" value="{{ step_up_percent if step_up_percent else '' }}">
<input type="hidden" name="inflation_rate" value="{{ inflation_rate if inflation_rate else '' }}">
        <!-- Add tax fields -->
        <input type="hidden" name="tax_type" value="{{ tax_type if tax_type else '' }}">
        <input type="hidden" name="income_slab" value="{{ income_slab if income_slab else '' }}">

        <div class="input-group">
            <input type="text"
                   name="client_name"
                   required
                   placeholder="Enter your name"
                   pattern="[A-Za-z\s]+"
                   title="Please enter a valid name (letters and spaces only)">
        </div>

        <div id="downloadLoader" class="download-loader" style="display: none;">
            <div class="spinner"></div>
            <p>Generating PDF...</p>
        </div>

        <div id="downloadSuccess" class="download-success" style="display: none;">
            <p>Downloaded Successfully!</p>
        </div>

        <button type="submit" class="btn-download">
            Download Portfolio Analysis Report (PDF)
        </button>
    </form>
</div>

<script>
    {{ balance_chart | safe }}
    {{ cash_flow_chart | safe }}
    {{ breakdown_chart | safe }}
    {{ cumulative_returns_chart | safe }}
    {{ scenario_analysis_chart | safe }}
    {{ monthly_investment_impact_chart | safe }}

// Tax calculation modal functions
function openTaxModal() {
    const modal = document.getElementById('taxModal');
    const content = document.getElementById('taxBreakdownContent');

    try {
        // Get tax details from data
        const taxDetails = JSON.parse('{{ tax_details | safe }}');

        // Create content for modal using the enhanced UI
        let html = '';

        // Investment Gains Section
        html += '<div class="tax-breakdown-section">';
        html += '<div class="section-title">Investment Gains</div>';
        html += `<div class="breakdown-item">
                    <div class="item-label">Initial Gain:</div>
                    <div class="item-value">${formatIndianCurrency(taxDetails.initial_gain)}</div>
                 </div>`;

        // Long term capital gains specific items
        if ('non_taxable' in taxDetails) {
            html += `<div class="breakdown-item">
                        <div class="item-label">Non-taxable Amount:</div>
                        <div class="item-value">${formatIndianCurrency(taxDetails.non_taxable)}</div>
                     </div>`;
            html += `<div class="breakdown-item">
                        <div class="item-label">Taxable Amount:</div>
                        <div class="item-value">${formatIndianCurrency(taxDetails.taxable_amount)}</div>
                     </div>`;
        }
        html += '</div>'; // End of Investment Gains Section

        // Tax Components Section
        html += '<div class="tax-breakdown-section">';
        html += '<div class="section-title">Tax Components</div>';

        if ('non_taxable' in taxDetails) {
            // Long Term
            html += `<div class="breakdown-item">
                        <div class="item-label">Capital Gains Tax (12.5%):</div>
                        <div class="item-value">${formatIndianCurrency(taxDetails.capital_tax)}</div>
                     </div>`;
            html += `<div class="breakdown-item">
                        <div class="item-label">Health & Education Cess (4.5%):</div>
                        <div class="item-value">${formatIndianCurrency(taxDetails.cess)}</div>
                     </div>`;
        } else if ('capital_tax' in taxDetails) {
            // Short Term
            html += `<div class="breakdown-item">
                        <div class="item-label">Capital Gains Tax (20%):</div>
                        <div class="item-value">${formatIndianCurrency(taxDetails.capital_tax)}</div>
                     </div>`;
            html += `<div class="breakdown-item">
                        <div class="item-label">Health & Education Cess (2.25%):</div>
                        <div class="item-value">${formatIndianCurrency(taxDetails.cess)}</div>
                     </div>`;
        }

        // Common components for both tax types
        html += `<div class="breakdown-item">
                    <div class="item-label">Surcharge (10% of Cess):</div>
                    <div class="item-value">${formatIndianCurrency(taxDetails.surcharge)}</div>
                 </div>`;
        html += `<div class="breakdown-item">
                    <div class="item-label">Total Capital Gains Tax:</div>
                    <div class="item-value">${formatIndianCurrency(taxDetails.total_capital_tax)}</div>
                 </div>`;
        html += `<div class="breakdown-item">
                    <div class="item-label">Gain After Capital Tax:</div>
                    <div class="item-value">${formatIndianCurrency(taxDetails.gain_after_capital_tax)}</div>
                 </div>`;

        // Income tax if applicable
        let incomeTaxAmount = 0;
        if ('income_tax' in taxDetails) {
            html += `<div class="breakdown-item">
                        <div class="item-label">Income Tax (${taxDetails.income_tax_rate}%):</div>
                        <div class="item-value">${formatIndianCurrency(taxDetails.income_tax)}</div>
                     </div>`;
            incomeTaxAmount = taxDetails.income_tax;
        } else {
            html += `<div class="breakdown-item">
                        <div class="item-label">Income Tax (0%):</div>
                        <div class="item-value">₹0.00</div>
                     </div>`;
        }

        // Approximate Gain After Total Tax (moved to regular item)
        html += `<div class="approximate-gain">
                    <div class="item-label">Approximate Gain After Total Tax:</div>
                    <div class="item-value">${formatIndianCurrency(taxDetails.final_gain)}</div>
                 </div>`;

        html += '</div>'; // End of Tax Components Section

        // Total Tax calculation as the highlighted final element
        const totalTax = taxDetails.total_capital_tax + incomeTaxAmount;
        html += `<div class="total-tax-container">
                    <div class="total-tax-row">
                        <div class="item-label">Total Tax:</div>
                        <div class="item-value">${formatIndianCurrency(totalTax)}</div>
                    </div>
                 </div>`;

        content.innerHTML = html;
        modal.style.display = 'block';
        document.body.style.overflow = 'hidden';
    } catch (error) {
        console.error("Error opening tax modal:", error);
        // Fallback display in case of parsing issues
        content.innerHTML = `<div class="tax-breakdown-section">
                                <p>There was an error displaying the tax breakdown. Please try again.</p>
                             </div>`;
        modal.style.display = 'block';
        document.body.style.overflow = 'hidden';
    }
}

// Close modal function
function closeTaxModal() {
    document.getElementById('taxModal').style.display = 'none';
    document.body.style.overflow = 'auto';
}

// Format currency in Indian format
function formatIndianCurrency(num) {
    if (num === undefined || num === null) return '₹0.00';

    const formatter = new Intl.NumberFormat('en-IN', {
        style: 'currency',
        currency: 'INR',
        maximumFractionDigits: 2
    });
    return formatter.format(num);
}

// Close modal when clicking outside
window.onclick = function(event) {
    const modal = document.getElementById('taxModal');
    if (event.target == modal) {
        closeTaxModal();
    }
}

    // Form submission and tax field visibility handling
    document.addEventListener('DOMContentLoaded', function() {
    // Handle tax type selection and income slab visibility
    const taxTypeSelect = document.getElementById('tax_type');
    const incomeTaxGroup = document.getElementById('income_slab_group');

    // Initial state check
    updateIncomeTaxVisibility();

    // Add event listener for changes
    taxTypeSelect.addEventListener('change', updateIncomeTaxVisibility);

    function updateIncomeTaxVisibility() {
        if (taxTypeSelect.value === "") {
            // Hide income tax slab when "No Tax" is selected
            incomeTaxGroup.style.display = 'none';
        } else {
            // Show income tax slab for other tax options
            incomeTaxGroup.style.display = 'block';
        }
    }

    // Handle step-up fields for monthly investment
    const monthlyInvestmentInput = document.querySelector('input[name="monthly_investment"]');
    const stepUpMonthsInput = document.querySelector('input[name="step_up_months"]');
    const stepUpPercentInput = document.querySelector('input[name="step_up_percent"]');

    function updateStepUpFields() {
        // Disable step-up fields if monthly investment is 0
        const isDisabled = parseFloat(monthlyInvestmentInput.value) === 0;

        stepUpMonthsInput.disabled = isDisabled;
        stepUpPercentInput.disabled = isDisabled;

        // Clear values when disabled
        if(isDisabled) {
            stepUpMonthsInput.value = '';
            stepUpPercentInput.value = '';
        }
    }

    // Initial check for step-up fields
    if(monthlyInvestmentInput) {
        updateStepUpFields();

        // Update on input change
        monthlyInvestmentInput.addEventListener('input', updateStepUpFields);
    }

    // Handle main analysis form submission
    const analysisForm = document.getElementById('analysisForm');
    if (analysisForm) {
        analysisForm.addEventListener('submit', function(e) {
            // Show loader
            document.getElementById('loaderOverlay').style.display = 'flex';

            // Fix for Income Tax Slab value
            const incomeSlab = document.getElementById('income_slab');

            // If no tax is selected, or income slab is not selected properly, set it to 0
            if (taxTypeSelect.value === "" || incomeSlab.value === "") {
                incomeSlab.value = "0";
            }

            // Store form submission state in sessionStorage
            sessionStorage.setItem('formSubmitted', 'true');
        });
    }

    // Check if we need to show loader after refresh
    if (sessionStorage.getItem('formSubmitted') === 'true') {
        document.getElementById('loaderOverlay').style.display = 'flex';
        // Clear the flag
        sessionStorage.removeItem('formSubmitted');
    }

    // Handle PDF download form
    const downloadForm = document.getElementById("downloadForm");
    if (downloadForm) {
        downloadForm.addEventListener("submit", async function(event) {
            event.preventDefault();

            const form = this;
            const loader = document.getElementById('downloadLoader');
            const successMessage = document.getElementById('downloadSuccess');
            const formData = new FormData(form);

            try {
                loader.style.display = 'block';
                const response = await fetch("/withdrawal/download_pdf", {
                    method: "POST",
                    body: formData
                });

                if (!response.ok) {
                    throw new Error('Network response was not ok');
                }

                const blob = await response.blob();
                const clientName = formData.get("client_name");

                const link = document.createElement('a');
                link.href = URL.createObjectURL(blob);
                link.download = `${clientName}_Investment_Plan.pdf`;
                document.body.appendChild(link);
                link.click();
                document.body.removeChild(link);

                loader.style.display = 'none';
                successMessage.style.display = 'block';

                setTimeout(() => {
                    successMessage.style.display = 'none';
                }, 3000);

            } catch (error) {
                console.error('Error during download:', error);
                loader.style.display = 'none';
                alert('An error occurred during download. Please try again.');
            }
        });
    }
});

window.addEventListener('load', function() {
    const loader = document.getElementById('loaderOverlay');
    if (loader && loader.style.display === 'flex') {
        loader.style.display = 'none';
    }
});
</script>
{% endif %}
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
        <p class="company-info">
            {{ company_details.name }} | 
            {{ company_details.email }} | 
            {{ company_details.contact }} | 
            {{ company_details.website }}
        </p>
    </div>
</footer>
</body>
</html>
'''

class Result:
    def __init__(self, year, start_balance, withdrawal, returns, end_balance, withdrawal_success):
        self.year = year
        self.start_balance = start_balance
        self.withdrawal = withdrawal
        self.returns = returns
        self.end_balance = end_balance
        self.withdrawal_success = withdrawal_success

from typing import List
import plotly.graph_objects as go
import numpy as np

def format_indian_number_axis(value):
    """Format numbers in Indian style with L and K suffixes for axis labels"""
    abs_value = abs(value)
    if abs_value >= 100000:  # 1 Lakh or more
        return f'₹{abs_value/100000:.1f}L'
    elif abs_value >= 1000:  # 1 Thousand or more
        return f'₹{abs_value/1000:.1f}K'
    else:
        return f'₹{abs_value:.0f}'

def create_cash_flow_chart(results: List[PortfolioResult]) -> str:
    """Create a bar chart comparing annual investments, withdrawals and returns with volatility."""
    years = [r.year for r in results]
    withdrawals = [-r.withdrawal for r in results]
    investments = [r.investment for r in results]

    # Add volatility to returns (keeping original average but allowing negatives)
    base_returns = [r.returns for r in results]
    volatility = np.random.normal(loc=1.0, scale=0.3, size=len(base_returns))  # 30% volatility
    returns = [ret * vol for ret, vol in zip(base_returns, volatility)]

    fig = go.Figure()

    # Calculate max values for label positioning
    all_values = investments + returns + [abs(w) for w in withdrawals]
    max_value = max(all_values)
    label_spacing = max_value * 0.12  # Increased spacing between labels

    # Find the maximum bar height for each year to align labels
    max_heights = []
    for i in range(len(years)):
        max_heights.append(max(returns[i], investments[i], abs(withdrawals[i])))

    global_max_height = max(max_heights)

    # Investment bars
    fig.add_trace(
        go.Bar(
            x=years,
            y=investments,
            name='Investments',
            marker_color='rgba(0, 89, 179, 0.8)',  # Darker blue
            showlegend=True,
            hovertemplate='Year %{x}<br>Investment: ₹%{text}<extra></extra>',
            text=[f'{format_indian_number(i)}' for i in investments],
            textposition='none'
        )
    )

    # Withdrawal bars
    fig.add_trace(
        go.Bar(
            x=years,
            y=withdrawals,
            name='Withdrawals',
            marker_color='rgba(220, 53, 69, 0.8)',  # Darker red
            showlegend=True,
            hovertemplate='Year %{x}<br>Withdrawal: ₹%{text}<extra></extra>',
            text=[f'{format_indian_number(abs(w))}' for w in withdrawals],
            textposition='none'
        )
    )

    # Returns bars
    fig.add_trace(
        go.Bar(
            x=years,
            y=returns,
            name='Returns',
            marker_color='rgba(0, 126, 51, 0.8)',  # Darker green
            showlegend=True,
            hovertemplate='Year %{x}<br>Returns: ₹%{text}<extra></extra>',
            text=[f'{format_indian_number(r)}' for r in returns],
            textposition='none'
        )
    )

    # Add vertically stacked labels for each year
    for i, year in enumerate(years):
        # Base position slightly above the highest bar
        base_position = global_max_height + label_spacing

        # Returns (green) - Top
        fig.add_annotation(
            x=year,
            y=base_position + (label_spacing * 2),
            text=f"{format_indian_number(returns[i])}",
            showarrow=False,
            font=dict(family='Arial', size=15, color='rgb(0, 126, 51)'),
            bgcolor='rgba(255, 255, 255, 0.9)',
            bordercolor='rgb(0, 126, 51)',
            borderwidth=1,
            borderpad=4,
            xanchor='center',
            yanchor='bottom'
        )

        # Investment (blue) - Middle
        fig.add_annotation(
            x=year,
            y=base_position + label_spacing,
            text=f"{format_indian_number(investments[i])}",
            showarrow=False,
            font=dict(family='Arial', size=15, color='rgb(0, 89, 179)'),
            bgcolor='rgba(255, 255, 255, 0.9)',
            bordercolor='rgb(0, 89, 179)',
            borderwidth=1,
            borderpad=4,
            xanchor='center',
            yanchor='bottom'
        )

        # Withdrawal (red) - Bottom
        fig.add_annotation(
            x=year,
            y=base_position,
            text=f"-{format_indian_number(abs(withdrawals[i]))}",
            showarrow=False,
            font=dict(family='Arial', size=15, color='rgb(220, 53, 69)'),
            bgcolor='rgba(255, 255, 255, 0.9)',
            bordercolor='rgb(220, 53, 69)',
            borderwidth=1,
            borderpad=4,
            xanchor='center',
            yanchor='bottom'
        )

    # Calculate dynamic ranges with adjusted padding for stacked labels
    max_positive = global_max_height * 1.6  # Increased padding for more space
    min_negative = min(withdrawals) * 1.2

    # Calculate tick values explicitly
    num_ticks = 6
    tick_values = np.linspace(min_negative, max_positive, num_ticks)

    fig.update_layout(
        title={
            'text': 'Annual Cash Flows',
            'y': 0.95,
            'x': 0.5,
            'xanchor': 'center',
            'yanchor': 'top',
            'font': dict(size=24, color='#333333')
        },
        template='plotly_white',
        paper_bgcolor='#FFFFFF',
        plot_bgcolor='#FFFFFF',
        font=dict(color='#333333', size=14),
        showlegend=True,
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="center",
            x=0.5,
            bgcolor='rgba(255, 255, 255, 0.9)',
            bordercolor='#CCCCCC',
            borderwidth=1,
            font=dict(family='Arial', size=12, color='#333333')
        ),
        barmode='group',
        margin=dict(t=120, l=100, r=100, b=80)
    )

    # Update axes
    fig.update_xaxes(
        showgrid=False,
        tickmode='linear',
        range=[min(years) - 0.5, max(years) + 0.5],
        tickfont=dict(color='#333333'),
        title=dict(
            text='Year',
            font=dict(size=14, color='#333333'),
            standoff=20  # Add some space between the axis and its label
        )
    )

    fig.update_yaxes(
        showgrid=False,
        range=[min_negative, max_positive],
        tickfont=dict(color='#333333'),
        tickmode='array',
        tickvals=tick_values,
        ticktext=[format_indian_number_axis(val) for val in tick_values],
        title=dict(
            text='Amount',
            font=dict(size=14, color='#333333'),
            standoff=20  # Add some space between the axis and its label
        )
    )

    return fig.to_json()

def create_inflation_comparison_chart(results, inflation_rate):
    """
    Creates a chart comparing regular investment growth with inflation-adjusted growth
    with added volatility and data labels similar to step_up_comparison_chart
    Updated for light background and improved visibility
    """
    # Extract data for plotting
    years_list = [r.year for r in results]
    regular_balance = [r.end_balance for r in results]
    inflation_adjusted = [calculate_inflation_adjusted_value(r.end_balance, r.year, inflation_rate)
                          for r in results]

    # Create figure
    fig = go.Figure()

    # Configuration for scenarios
    scenarios = {
        'Investment Growth': {
            'yearly_values': regular_balance,
            'color': '#007E33'  # Darker green
        },
        'Inflation-Adjusted Growth': {
            'yearly_values': inflation_adjusted,
            'color': '#FF6F00'  # Darker orange
        }
    }

    max_values = []
    all_labels = []

    # Determine which years to label based on total years
    years = len(years_list)
    years_to_label = determine_years_to_label(years)

    # Add traces with volatility for each scenario
    for idx, (scenario_name, scenario_data) in enumerate(scenarios.items()):
        yearly_values = scenario_data['yearly_values']
        color = scenario_data['color']

        # Add volatility while maintaining the correct year-end values
        monthly_values, yearly_point_values = add_monthly_volatility(yearly_values, base_volatility=0.15)

        total_months = len(monthly_values)
        months = np.linspace(1, years, total_months)

        # Add the main line trace with volatility
        fig.add_trace(go.Scatter(
            x=months,
            y=monthly_values,
            name=scenario_name,
            mode='lines',
            line=dict(width=2, color=color),
            hovertemplate='%{x:.1f} Years<br>Balance: ₹%{y:,.0f}<extra></extra>'
        ))

        # Add year markers directly on the line
        fig.add_trace(go.Scatter(
            x=years_list,
            y=yearly_point_values,
            mode='markers',
            marker=dict(
                size=6,
                symbol='circle',
                color=color,
                line=dict(color='#FFFFFF', width=1)
            ),
            showlegend=False,
            hoverinfo='skip'
        ))

        # Collect label information for placement
        for year_idx, (year, value) in enumerate(zip(years_list, yearly_point_values)):
            if year in years_to_label:
                all_labels.append({
                    'year': year,
                    'value': value,
                    'color': color,
                    'text': f'{format_indian_number(value)}',
                    'order_priority': len(scenarios) - 1 - idx
                })

        max_values.extend(monthly_values)

    # Calculate maximum value for setting chart scale
    overall_max = max(max_values) * 1.2

    # Calculate tick values
    tick_count = 6
    tick_values = np.linspace(0, overall_max, tick_count)

    # Sort labels by year and priority for proper positioning
    all_labels.sort(key=lambda x: (x['year'], -x['order_priority']))

    # Label positioning logic
    label_height = overall_max * 0.07
    years_with_labels = set(label['year'] for label in all_labels)

    for year in years_with_labels:
        year_labels = [label for label in all_labels if label['year'] == year]
        max_value_at_year = max((label['value'] for label in year_labels), default=0)
        base_position = max_value_at_year + (label_height * 3.5)

        for idx, label in enumerate(reversed(year_labels)):
            fig.add_annotation(
                x=label['year'],
                y=base_position + (idx * label_height),
                text=label['text'],
                showarrow=False,
                font=dict(family='Arial', size=15, color=label['color']),
                bgcolor='rgba(255, 255, 255, 0.9)',
                bordercolor=label['color'],
                borderwidth=1,
                borderpad=4,
                xanchor='center',
                yanchor='bottom'
            )

    # Update layout
    fig.update_layout(
        title=dict(
            text=f"Investment Growth vs. Inflation-Adjusted Growth ({inflation_rate}% inflation)",
            font=dict(size=24, color='#333333'),
            y=0.95,
            x=0.5,
            xanchor='center',
            yanchor='top'
        ),
        template='plotly_white',
        paper_bgcolor='#FFFFFF',
        plot_bgcolor='#FFFFFF',
        font=dict(color='#333333', size=14),
        xaxis=dict(
            title=dict(text="Year", font=dict(color='#333333')),
            showgrid=False,
            tickfont=dict(color='#333333')),
        yaxis=dict(
            title=dict(text="Portfolio Value", font=dict(color='#333333')),
            showgrid=False,
            tickfont=dict(color='#333333'),
            tickmode='array',
            tickvals=tick_values,
            ticktext=[format_indian_number_axis(val) for val in tick_values]
        ),
        legend=dict(
            bgcolor='rgba(255, 255, 255, 0.9)',
            bordercolor='#CCCCCC',
            borderwidth=1,
            font=dict(family='Arial', size=12, color='#333333'),
            y=1.1,
            x=0.5,
            xanchor='center',
            orientation='h'
        ),
        margin=dict(t=120, l=100, r=100, b=80),
        hovermode='x unified'
    )

    return fig.to_json()

def determine_years_to_label(tenure):
    """
    Determine which years to show labels for based on the pattern:
    - Always include 5 (if tenure >= 5)
    - Always include the final year
    - Add intermediate years based on the pattern
    """
    if tenure < 5:
        return list(range(1, tenure + 1))  # Show all years if less than 5

    if tenure == 5:
        return [5]
    elif tenure == 6:
        return [6]
    elif tenure == 7:
        return [5, 7]
    elif tenure == 8:
        return [5, 8]
    elif tenure == 9:
        return [5, 7, 9]
    elif tenure == 10:
        return [5, 8, 10]
    elif tenure == 11:
        return [5, 8, 11]
    elif tenure == 12:
        return [5, 8, 12]
    elif tenure == 13:
        return [5, 8, 11, 13]
    elif tenure == 14:
        return [5, 8, 11, 14]
    elif tenure == 15:
        return [5, 8, 11, 13, 15]
    else:
        # For tenures > 15, extend the pattern
        result = [5]
        current = 5
        gap = 3

        while current + gap <= tenure:
            current += gap
            result.append(current)

            # Increase gap by 1 after each 2 additions
            if len(result) % 2 == 0 and gap < 3:
                gap += 1

        # Always add the final year if it's not already included
        if result[-1] != tenure:
            result.append(tenure)

        return result

def withdrawal_create_scenario_analysis_chart(initial_amount, monthly_investment, monthly_withdrawal, years, expected_cagr, step_up_months=None, step_up_percent=None):
    # Get actual portfolio results to ensure consistency
    results, _, _, _, _, _ = calculate_portfolio_plan(
        initial_amount=initial_amount,
        return_rate=expected_cagr,
        monthly_withdrawal=monthly_withdrawal,
        monthly_investment=monthly_investment,
        years=years,
        step_up_months=step_up_months,
        step_up_percent=step_up_percent
    )
    expected_final_value = results[-1].end_balance

    # Create scenarios with consistent final values
    scenarios = {
        'Expected': expected_cagr,
        'Conservative': expected_cagr - 3,
        'Fixed Deposit': expected_cagr - 5
    }
    colors = {
        'Expected': '#007E33',  # Darker green
        'Conservative': '#0059B3',  # Darker blue
        'Fixed Deposit': '#CC0000'  # Darker red
    }

    fig = go.Figure()
    max_values = []
    all_labels = []

    # Determine which years to show labels for based on the pattern
    years_to_label = determine_years_to_label(years)

    for idx, (scenario, cagr) in enumerate(scenarios.items()):
        # Calculate portfolio for each scenario to get accurate values
        scenario_results, _, _, _, _, _ = calculate_portfolio_plan(
            initial_amount=initial_amount,
            return_rate=cagr,
            monthly_withdrawal=monthly_withdrawal,
            monthly_investment=monthly_investment,
            years=years,
            step_up_months=step_up_months,
            step_up_percent=step_up_percent
        )

        # Extract yearly values
        yearly_values = [r.end_balance for r in scenario_results]

        if scenario != 'Fixed Deposit':
            # Add volatility while maintaining the correct year-end values
            monthly_values, yearly_point_values = add_monthly_volatility(yearly_values, base_volatility=0.15)

            total_months = len(monthly_values)
            months = np.linspace(1, years, total_months)

            # Add the main line trace
            fig.add_trace(go.Scatter(
                x=months,
                y=monthly_values,
                name=f'{scenario} ({cagr:.1f}% CAGR)',
                mode='lines',
                line=dict(
                    color=colors[scenario],
                    width=2,
                    dash='solid'
                ),
                hovertemplate='%{x:.1f} Years<br>Balance: ₹%{y:,.0f}<extra></extra>'
            ))

            # Add year markers directly on the line, not as a separate trace
            fig.add_trace(go.Scatter(
                x=list(range(1, years + 1)),
                y=yearly_point_values,
                mode='markers',
                marker=dict(
                    size=6,
                    symbol='circle',
                    color=colors[scenario],
                    line=dict(color='#FFFFFF', width=1)
                ),
                showlegend=False,
                hoverinfo='skip'
            ))

            year_labels = [f'Year {year}' for year in range(1, years + 1)]
            for year_idx, (year, value) in enumerate(zip(year_labels, yearly_point_values)):
                # year_idx is 0-based, so add 1 to get the actual year number
                if (year_idx + 1) in years_to_label:
                    all_labels.append({
                        'year': year,
                        'value': value,
                        'color': colors[scenario],
                        'text': f'{format_indian_number(value)}',
                        'order_priority': len(scenarios) - 1 - idx
                    })

            max_values.extend(monthly_values)

        else:
            year_labels = [f'Year {year}' for year in range(1, years + 1)]

            # For Fixed Deposit, add both line and markers together
            fig.add_trace(go.Scatter(
                x=list(range(1, years + 1)),
                y=yearly_values,
                name=f'{scenario} ({cagr:.1f}% CAGR)',
                mode='lines+markers',  # Include markers directly with the line
                line=dict(
                    color=colors[scenario],
                    width=2,
                    dash='dash'
                ),
                marker=dict(
                    size=6,
                    symbol='circle',
                    color=colors[scenario],
                    line=dict(color='#FFFFFF', width=1)
                ),
                hovertemplate='%{x} Years<br>Balance: ₹%{y:,.0f}<extra></extra>'
            ))

            for year_idx, (year, value) in enumerate(zip(year_labels, yearly_values)):
                # year_idx is 0-based, so add 1 to get the actual year number
                if (year_idx + 1) in years_to_label:
                    all_labels.append({
                        'year': year,
                        'value': value,
                        'color': colors[scenario],
                        'text': f'{format_indian_number(value)}',
                        'order_priority': len(scenarios) - 1 - idx
                    })

            max_values.extend(yearly_values)

    overall_max = max(max_values)

    tick_count = 6
    tick_values = np.linspace(0, overall_max, tick_count)

    all_labels.sort(key=lambda x: (x['year'], -x['order_priority']))

    # Label positioning
    label_height = overall_max * 0.07
    years_with_labels = set(label['year'] for label in all_labels)

    for year in years_with_labels:
        year_labels = [label for label in all_labels if label['year'] == year]
        max_value_at_year = max((label['value'] for label in year_labels), default=0)
        base_position = max_value_at_year + (label_height * 3.5)

        for idx, label in enumerate(reversed(year_labels)):
            fig.add_annotation(
                x=int(year.split()[-1]),
                y=base_position + (idx * label_height),
                text=label['text'],
                showarrow=False,
                font=dict(family='Arial', size=15, color=label['color']),
                bgcolor='rgba(255, 255, 255, 0.9)',
                bordercolor=label['color'],
                borderwidth=1,
                borderpad=4,
                xanchor='center',
                yanchor='bottom'
            )

    # Update step-up information in title if applicable
    title_text = 'Expected Annual Returns'
    if step_up_months and step_up_percent:
        title_text += f' (with {step_up_percent}% step-up every {step_up_months} months)'

    fig.update_layout(
        title=dict(
            text=title_text,
            font=dict(size=24, color='#333333')
        ),
        xaxis_title=dict(text='Time Period', font=dict(color='#333333')),
        yaxis_title=dict(text='Portfolio Value', font=dict(color='#333333')),
        template='plotly_white',
        showlegend=True,
        yaxis=dict(
            showgrid=False,
            tickfont=dict(color='#333333'),
            tickmode='array',
            tickvals=tick_values,
            ticktext=[format_indian_number_axis(val) for val in tick_values],
        ),
        plot_bgcolor='#FFFFFF',
        paper_bgcolor='#FFFFFF',
        xaxis=dict(
            showgrid=False,
            tickfont=dict(color='#333333'),
            tickmode='array',
            tickvals=list(range(1, years + 1)),
            ticktext=[f'Year {i}' for i in range(1, years + 1)],
        ),
        legend=dict(
            bgcolor='rgba(255, 255, 255, 0.9)',
            bordercolor='#CCCCCC',
            borderwidth=1,
            font=dict(
                family='Arial',
                size=12,
                color='#333333'
            ),
            yanchor='top',
            y=0.99,
            xanchor='left',
            x=0.01
        ),
        margin=dict(t=60, l=100, r=100, b=60),
        hovermode='x unified'
    )

    return fig.to_json()

def withdrawal_create_monthly_investment_impact_chart(monthly_investment, years_to_goal, expected_cagr):
    if monthly_investment == 0:
        amounts = [30000, 25000, 20000, 15000, 10000]  # Ordered from highest to lowest
        colors = {
            30000: '#9C27B0',  # Darker purple
            25000: '#0059B3',  # Darker blue
            20000: '#007E33',  # Darker green
            15000: '#FF6F00',  # Darker orange
            10000: '#CC0000'   # Darker red
        }
    else:
        variations = [1.5, 1.25, 1, 0.75, 0.5]
        amounts = [monthly_investment * variation for variation in variations]
        colors = {
            monthly_investment * 1.5: '#9C27B0',  # Darker purple
            monthly_investment * 1.25: '#0059B3', # Darker blue
            monthly_investment * 1.0: '#007E33',  # Darker green
            monthly_investment * 0.75: '#FF6F00', # Darker orange
            monthly_investment * 0.5: '#CC0000'   # Darker red
        }

    fig = go.Figure()
    max_values = []
    all_labels = []

    # Determine which years to show labels for based on the pattern
    years_to_label = determine_years_to_label(years_to_goal)

    for idx, current_monthly in enumerate(amounts):
        # Correct initialization to 0
        balance = 0  # Fixed: Start with 0 initial balance
        yearly_targets = [balance]  # Initial value at year 0

        for year in range(years_to_goal):
            for _ in range(12):
                balance += current_monthly
                balance *= (1 + expected_cagr/100/12)
            yearly_targets.append(balance)

        # Generate monthly values with volatility
        monthly_values, yearly_point_values = add_monthly_volatility(
            yearly_targets,
            base_volatility=0.12
        )

        # Create x-axis values for monthly data starting from month 1
        total_months = len(monthly_values)
        months = np.linspace(1/12, years_to_goal, total_months)

        # Add the volatile line
        fig.add_trace(go.Scatter(
            x=months,
            y=monthly_values,
            name=format_indian_number(current_monthly) + '/month',
            line=dict(
                color=colors[current_monthly],
                width=2,
                dash='solid'
            ),
            mode='lines',
            hovertemplate='Year %{x:.1f}<br>Balance: ₹%{y:,.0f}<extra></extra>'
        ))

        # Add markers for yearly points starting from year 1
        fig.add_trace(go.Scatter(
            x=list(range(1, years_to_goal + 1)),
            y=yearly_point_values[1:],  # Skip year 0
            mode='markers',
            marker=dict(
                size=8,
                symbol='circle',
                color=colors[current_monthly],
                line=dict(color='#FFFFFF', width=1)
            ),
            showlegend=False,
            hoverinfo='skip'
        ))

        max_values.extend(monthly_values)

        # Add labels only for specified years
        for year_idx, value in enumerate(yearly_point_values[1:], start=1):
            if year_idx in years_to_label:
                all_labels.append({
                    'year': f'Year {year_idx}',
                    'value': value,
                    'color': colors[current_monthly],
                    'text': f'{format_indian_number(value)}',
                    'order_priority': idx
                })

    overall_max = max(max_values)

    # Calculate tick values
    tick_count = 6
    tick_values = np.linspace(0, overall_max, tick_count)

    all_labels.sort(key=lambda x: (x['year'], -x['order_priority']))

    # Label positioning
    label_height = overall_max * 0.12
    years_with_labels = set(label['year'] for label in all_labels)

    for year in years_with_labels:
        year_labels = [label for label in all_labels if label['year'] == year]
        max_value_at_year = max((label['value'] for label in year_labels), default=0)
        base_position = max_value_at_year + (label_height * 2.5)

        for idx, label in enumerate(year_labels):
            fig.add_annotation(
                x=int(year.split()[-1]),
                y=base_position + (idx * label_height),
                text=label['text'],
                showarrow=False,
                font=dict(
                    family='Arial',
                    size=15,
                    color=label['color']
                ),
                bgcolor='rgba(255, 255, 255, 0.9)',
                bordercolor=label['color'],
                borderwidth=1,
                borderpad=4,
                xanchor='center',
                yanchor='bottom'
            )

    max_investment_balance = max(yearly_point_values[-1] for _, yearly_point_values in
                               [add_monthly_volatility(
                                   [sum([amt * (1 + expected_cagr/100/12)**(m) for m in range(y*12)])
                                    for y in range(1, years_to_goal + 1)
                                   ], 0.12)
                                for amt in amounts])
    min_investment_balance = min(yearly_point_values[-1] for _, yearly_point_values in
                               [add_monthly_volatility(
                                   [sum([amt * (1 + expected_cagr/100/12)**(m) for m in range(y*12)])
                                    for y in range(1, years_to_goal + 1)
                                   ], 0.12)
                                for amt in amounts])
    max_diff = max_investment_balance - min_investment_balance

    fig.update_layout(
        title=dict(
            text='Impact of Different Monthly Investment Amounts',
            font=dict(size=24, color='#333333')
        ),
        xaxis_title=dict(text='Time Period', font=dict(color='#333333')),
        yaxis_title=dict(text='Portfolio Value', font=dict(color='#333333')),
        template='plotly_white',
        showlegend=True,
        yaxis=dict(
            showgrid=False,
            tickfont=dict(color='#333333'),
            tickmode='array',
            tickvals=tick_values,
            ticktext=[format_indian_number_axis(val) for val in tick_values]
        ),
        plot_bgcolor='#FFFFFF',
        paper_bgcolor='#FFFFFF',
        xaxis=dict(
            showgrid=False,
            tickfont=dict(color='#333333'),
            tickmode='array',
            tickvals=list(range(1, years_to_goal + 1)),  # Start from 1
            ticktext=[f'Year {i}' for i in range(1, years_to_goal + 1)]  # Start from 1
        ),
        legend=dict(
            bgcolor='rgba(255, 255, 255, 0.9)',
            bordercolor='#CCCCCC',
            borderwidth=1,
            font=dict(
                family='Arial',
                size=12,
                color='#333333'
            ),
            yanchor='top',
            y=0.99,
            xanchor='left',
            x=0.01
        ),
        margin=dict(t=60, l=100, r=100, b=60),
        hovermode='x unified'
    )

    fig.add_annotation(
        text=f'Difference between highest and lowest investment:<br>₹{format_indian_number(max_diff)}',
        xref="paper", yref="paper",
        x=0.60, y=0.98,
        showarrow=False,
        font=dict(
            family='Arial',
            size=12,
            color='#333333'
        ),
        bgcolor='rgba(255, 255, 255, 0.9)',
        bordercolor='#CCCCCC',
        borderwidth=1,
        align='left',
        xanchor='right',
        yanchor='top'
    )

    return fig.to_json()
# Function to create step-up comparison chart
# Function to create step-up comparison chart
def create_step_up_comparison_chart(initial_amount, monthly_investment, return_rate, years,
                                  step_up_months, step_up_percent):
    """
    Creates a chart comparing portfolio growth with and without step-up investments
    with added volatility and improved label positioning - adapted for white background
    """
    # Calculate portfolio without step-up
    results_without_stepup, _, _, _, _, _ = calculate_portfolio_plan(
        initial_amount=initial_amount,
        return_rate=return_rate,
        monthly_withdrawal=0,
        monthly_investment=monthly_investment,
        years=years
    )

    # Calculate portfolio with step-up
    results_with_stepup, _, _, _, _, _ = calculate_portfolio_plan(
        initial_amount=initial_amount,
        return_rate=return_rate,
        monthly_withdrawal=0,
        monthly_investment=monthly_investment,
        years=years,
        step_up_months=step_up_months,
        step_up_percent=step_up_percent
    )

    # Extract data for plotting
    years_list = list(range(1, years + 1))
    balance_without_stepup = [r.end_balance for r in results_without_stepup]
    balance_with_stepup = [r.end_balance for r in results_with_stepup]

    # Create figure
    fig = go.Figure()

    # Configuration for scenarios - Modified order to place "With Step-Up" first for top label placement
    scenarios = {
        'With Step-Up': {
            'yearly_values': balance_with_stepup,
            'color': '#007E33'  # Darker green for better visibility on white
        },
        'Without Step-Up': {
            'yearly_values': balance_without_stepup,
            'color': '#0059B3'  # Darker blue for better visibility on white
        }
    }

    max_values = []
    all_labels = []

    # Determine which years to label based on total years
    years_to_label = determine_years_to_label(years)

    # Add traces with volatility for each scenario
    for idx, (scenario_name, scenario_data) in enumerate(scenarios.items()):
        yearly_values = scenario_data['yearly_values']
        color = scenario_data['color']

        # Add volatility while maintaining the correct year-end values
        monthly_values, yearly_point_values = add_monthly_volatility(yearly_values, base_volatility=0.15)

        total_months = len(monthly_values)
        months = np.linspace(1, years, total_months)

        # Add the main line trace with volatility
        fig.add_trace(go.Scatter(
            x=months,
            y=monthly_values,
            name=scenario_name,
            mode='lines',
            line=dict(width=2, color=color),
            hovertemplate='%{x:.1f} Years<br>Balance: ₹%{y:,.0f}<extra></extra>'
        ))

        # Add year markers directly on the line
        fig.add_trace(go.Scatter(
            x=years_list,
            y=yearly_point_values,
            mode='markers',
            marker=dict(
                size=6,
                symbol='circle',
                color=color,
                line=dict(color='#FFFFFF', width=1)
            ),
            showlegend=False,
            hoverinfo='skip'
        ))

        # Collect label information for placement
        for year_idx, (year, value) in enumerate(zip(years_list, yearly_point_values)):
            if year in years_to_label:
                all_labels.append({
                    'year': year,
                    'value': value,
                    'color': color,
                    'text': f'{format_indian_number(value)}',
                    'order_priority': len(scenarios) - 1 - idx
                })

        max_values.extend(monthly_values)

    # Calculate maximum value for setting chart scale
    overall_max = max(max_values) * 1.2

    # Calculate tick values
    tick_count = 6
    tick_values = np.linspace(0, overall_max, tick_count)

    # Sort labels by year and priority for proper positioning
    all_labels.sort(key=lambda x: (x['year'], -x['order_priority']))

    # Label positioning logic
    label_height = overall_max * 0.07
    years_with_labels = set(label['year'] for label in all_labels)

    for year in years_with_labels:
        year_labels = [label for label in all_labels if label['year'] == year]
        max_value_at_year = max((label['value'] for label in year_labels), default=0)
        base_position = max_value_at_year + (label_height * 3.5)

        for idx, label in enumerate(reversed(year_labels)):
            fig.add_annotation(
                x=label['year'],
                y=base_position + (idx * label_height),
                text=label['text'],
                showarrow=False,
                font=dict(family='Arial', size=15, color=label['color']),
                bgcolor='rgba(255, 255, 255, 0.9)',
                bordercolor=label['color'],
                borderwidth=1,
                borderpad=4,
                xanchor='center',
                yanchor='bottom'
            )

    # Update layout
    fig.update_layout(
        title=dict(
            text=f"Impact of Step-Up Investments ({step_up_percent}% every {step_up_months} months)",
            font=dict(size=24, color='#333333'),
            y=0.95,
            x=0.5,
            xanchor='center',
            yanchor='top'
        ),
        template='plotly_white',
        paper_bgcolor='#FFFFFF',
        plot_bgcolor='#FFFFFF',
        font=dict(color='#333333', size=14),
        xaxis=dict(
            title=dict(text="Year", font=dict(color='#333333')),
            showgrid=False,
            tickfont=dict(color='#333333')),
        yaxis=dict(
            title=dict(text="Portfolio Value", font=dict(color='#333333')),
            showgrid=False,
            tickfont=dict(color='#333333'),
            tickmode='array',
            tickvals=tick_values,
            ticktext=[format_indian_number_axis(val) for val in tick_values]
        ),
        legend=dict(
            bgcolor='rgba(255, 255, 255, 0.9)',
            bordercolor='#CCCCCC',
            borderwidth=1,
            font=dict(family='Arial', size=12, color='#333333'),
            y=1.1,
            x=0.5,
            xanchor='center',
            orientation='h'
        ),
        margin=dict(t=120, l=100, r=100, b=80),
        hovermode='x unified'
    )

    return fig.to_json()

# Function to create step-up investment amount chart
def create_step_up_investment_amount_chart(monthly_investment, years, step_up_months, step_up_percent):
    months = list(range(1, years * 12 + 1))
    investment_amounts = []

    current_investment = monthly_investment
    for month in months:
        if month > 1 and (month - 1) % step_up_months == 0:
            current_investment *= (1 + step_up_percent / 100)
        investment_amounts.append(current_investment)

    # Step-up points
    step_up_points_x = []
    step_up_points_y = []

    for month in months:
        if month > 1 and (month - 1) % step_up_months == 0:
            step_up_points_x.append(month)
            step_up_points_y.append(investment_amounts[month - 1])

    # Year markers
    year_marks = [yr * 12 for yr in range(1, years + 1)]

    fig = go.Figure()

    # Main line
    fig.add_trace(
        go.Scatter(
            x=months,
            y=investment_amounts,
            mode='lines',
            line=dict(width=2, color='#007E33'),  # Darker green
            name='Monthly Investment',
            hovertemplate='Month %{x}<br>Amount: ₹%{text}<extra></extra>',
            text=[f'{format_indian_number(val)}' for val in investment_amounts]
        )
    )

    # Step-up points
    fig.add_trace(
        go.Scatter(
            x=step_up_points_x,
            y=step_up_points_y,
            mode='markers',
            marker=dict(size=8, color='#FF6F00', line=dict(width=1, color='#FFFFFF')),  # Darker orange
            name='Step-Up Points',
            hovertemplate='Month %{x}<br>New Amount: ₹%{text}<extra></extra>',
            text=[f'{format_indian_number(val)}' for val in step_up_points_y]
        )
    )

    # Annotations above step-up points
    for x, y in zip(step_up_points_x, step_up_points_y):
        fig.add_annotation(
            x=x,
            y=y,
            text=f"{format_indian_number(y)}",
            showarrow=False,
            font=dict(family='Arial', size=12, color='#FF6F00'),
            bgcolor='rgba(255, 255, 255, 0.9)',
            bordercolor='#FF6F00',
            borderwidth=1,
            borderpad=4,
            xanchor='center',
            yanchor='bottom'
        )

    # Y-axis ticks
    max_value = max(investment_amounts) * 1.2
    tick_values = np.linspace(0, max_value, 6)

    fig.update_layout(
        title=dict(
            text="Monthly Investment Amount Over Time with Step-Up",
            font=dict(size=24, color='#333333'),
            y=0.95,
            x=0.5,
            xanchor='center',
            yanchor='top'
        ),
        template='plotly_white',
        paper_bgcolor='#FFFFFF',
        plot_bgcolor='#FFFFFF',
        font=dict(color='#333333', size=14),
        xaxis=dict(
            title=dict(text="Month", font=dict(color='#333333')),
            showgrid=False,
            tickfont=dict(color='#333333'),
            tickmode='array',
            tickvals=year_marks,
            ticktext=[f'Year {month//12}' for month in year_marks]
        ),
        yaxis=dict(
            title=dict(text="Monthly Investment Amount", font=dict(color='#333333')),
            showgrid=False,
            tickfont=dict(color='#333333'),
            tickmode='array',
            tickvals=tick_values,
            ticktext=[format_indian_number_axis(val) for val in tick_values]
        ),
        legend=dict(
            bgcolor='rgba(255, 255, 255, 0.9)',
            bordercolor='#CCCCCC',
            borderwidth=1,
            font=dict(family='Arial', size=12, color='#333333'),
            y=0.99,
            x=0.01,
            xanchor='left',
            yanchor='top'
        ),
        margin=dict(t=60, l=100, r=100, b=60),
        hovermode='x unified'
    )

    # Info box
    fig.add_annotation(
        x=0.5,
        y=0.98,
        xref='paper',
        yref='paper',
        text=f"Investment increases<br>by {step_up_percent}% every<br>{step_up_months} months",
        showarrow=False,
        font=dict(family='Arial', size=14, color='#333333'),
        bgcolor='rgba(255, 255, 255, 0.9)',
        bordercolor='#FF6F00',
        borderwidth=1,
        borderpad=4,
        xanchor='center',
        yanchor='top'
    )

    return fig.to_json()

# Function to create cumulative investment comparison chart
def create_cumulative_investment_comparison_chart(monthly_investment, years, step_up_months, step_up_percent):
    """
    Creates a chart comparing cumulative investments with and without step-up
    - Updated for white background
    - Removed grid lines
    - Info box more centered
    - Added data labels for difference values
    - Fixed last year label visibility
    """
    # Calculate monthly data points
    months = list(range(1, years * 12 + 1))
    cum_investment_without_stepup = [monthly_investment * month for month in months]

    # Calculate cumulative investment with step-up
    cum_investment_with_stepup = []
    current_investment = monthly_investment
    total_investment = 0

    for month in months:
        if month > 1 and (month - 1) % step_up_months == 0:
            current_investment *= (1 + step_up_percent/100)
        total_investment += current_investment
        cum_investment_with_stepup.append(total_investment)

    # Calculate the difference
    investment_difference = [with_step - without_step
                            for with_step, without_step
                            in zip(cum_investment_with_stepup, cum_investment_without_stepup)]

    # Create figure
    fig = go.Figure()

    # Add without step-up line
    fig.add_trace(
        go.Scatter(
            x=months,
            y=cum_investment_without_stepup,
            mode='lines',
            line=dict(width=2, color='#0059B3'),  # Darker blue
            name='Without Step-Up',
            hovertemplate='Month %{x}<br>Total: %{text}<extra></extra>',
            text=[f'{format_indian_number(val)}' for val in cum_investment_without_stepup]
        )
    )

    # Add with step-up line
    fig.add_trace(
        go.Scatter(
            x=months,
            y=cum_investment_with_stepup,
            mode='lines',
            line=dict(width=2, color='#007E33'),  # Darker green
            name='With Step-Up',
            hovertemplate='Month %{x}<br>Total: %{text}<extra></extra>',
            text=[f'{format_indian_number(val)}' for val in cum_investment_with_stepup]
        )
    )

    # Add difference area
    fig.add_trace(
        go.Scatter(
            x=months,
            y=investment_difference,
            mode='none',
            fill='tozeroy',
            fillcolor='rgba(255, 111, 0, 0.2)',  # Lighter orange fill
            name='Additional Investment',
            hovertemplate='Month %{x}<br>Difference: %{text}<extra></extra>',
            text=[f'{format_indian_number(val)}' for val in investment_difference]
        )
    )

    # Calculate year markers for annotations and x-axis
    year_marks = [yr * 12 for yr in range(1, years + 1)]

    # Add annotations for all years including the last year
    for month in year_marks:
        if month <= len(months):
            month_index = month - 1

            # Label without step-up
            fig.add_annotation(
                x=month,
                y=cum_investment_without_stepup[month_index],
                text=f"{format_indian_number(cum_investment_without_stepup[month_index])}",
                showarrow=False,
                font=dict(family='Arial', size=15, color='#0059B3'),
                bgcolor='rgba(255, 255, 255, 0.9)',
                bordercolor='#0059B3',
                borderwidth=1,
                borderpad=4,
                xanchor='center',
                yanchor='bottom'
            )

            # Label with step-up
            fig.add_annotation(
                x=month,
                y=cum_investment_with_stepup[month_index],
                text=f"{format_indian_number(cum_investment_with_stepup[month_index])}",
                showarrow=False,
                font=dict(family='Arial', size=15, color='#007E33'),
                bgcolor='rgba(255, 255, 255, 0.9)',
                bordercolor='#007E33',
                borderwidth=1,
                borderpad=4,
                xanchor='center',
                yanchor='bottom'
            )

            # Add difference label
            fig.add_annotation(
                x=month,
                y=investment_difference[month_index] / 2,  # Position in middle of difference
                text=f"{format_indian_number(investment_difference[month_index])}",
                showarrow=False,
                font=dict(family='Arial', size=14, color='#FF6F00'),
                bgcolor='rgba(255, 255, 255, 0.9)',
                bordercolor='#FF6F00',
                borderwidth=1,
                borderpad=4,
                xanchor='center',
                yanchor='middle'
            )

    # Calculate tick values, ensure max value is high enough to show all labels
    max_value = max(cum_investment_with_stepup) * 1.3  # Increased to 1.3 for better visibility of last label
    tick_count = 6
    tick_values = np.linspace(0, max_value, tick_count)

    # Update layout
    fig.update_layout(
        title=dict(
            text="Cumulative Investment Comparison",
            font=dict(size=24, color='#333333'),
            y=0.95,
            x=0.5,
            xanchor='center',
            yanchor='top'
        ),
        template='plotly_white',
        paper_bgcolor='#FFFFFF',
        plot_bgcolor='#FFFFFF',
        font=dict(color='#333333', size=14),
        xaxis=dict(
            title=dict(text="Month", font=dict(color='#333333')),
            showgrid=False,
            tickfont=dict(color='#333333'),
            tickmode='array',
            tickvals=year_marks,
            ticktext=[f'Year {month//12}' for month in year_marks]
        ),
        yaxis=dict(
            title=dict(text="Cumulative Investment", font=dict(color='#333333')),
            showgrid=False,
            tickfont=dict(color='#333333'),
            tickmode='array',
            tickvals=tick_values,
            ticktext=[format_indian_number_axis(val) for val in tick_values],
            range=[0, max_value]  # Ensure y-axis range accommodates all labels
        ),
        legend=dict(
            bgcolor='rgba(255, 255, 255, 0.9)',
            bordercolor='#CCCCCC',
            borderwidth=1,
            font=dict(family='Arial', size=12, color='#333333'),
            y=0.99,
            x=0.01,
            xanchor='left',
            yanchor='top'
        ),
        margin=dict(t=60, l=100, r=100, b=60),
        hovermode='x unified'
    )

    # Add final savings calculation - centered more
    final_difference = investment_difference[-1]
    percentage_more = (final_difference / cum_investment_without_stepup[-1]) * 100

    fig.add_annotation(
        x=0.5,  # Center horizontally
        y=0.98,
        xref='paper',
        yref='paper',
        text=f"Final additional investment:<br>{format_indian_number(final_difference)}<br>({percentage_more:.1f}% more)",
        showarrow=False,
        font=dict(family='Arial', size=14, color='#333333'),
        bgcolor='rgba(255, 255, 255, 0.9)',
        bordercolor='#FF6F00',
        borderwidth=1,
        borderpad=4,
        xanchor='center',  # Center alignment
        yanchor='top'
    )

    return fig.to_json()

def withdrawal_create_scenario_analysis_chart(initial_amount, monthly_investment, monthly_withdrawal, years, expected_cagr, step_up_months=None, step_up_percent=None):
    # Get actual portfolio results to ensure consistency
    results, _, _, _, _, _ = calculate_portfolio_plan(
        initial_amount=initial_amount,
        return_rate=expected_cagr,
        monthly_withdrawal=monthly_withdrawal,
        monthly_investment=monthly_investment,
        years=years,
        step_up_months=step_up_months,
        step_up_percent=step_up_percent
    )
    expected_final_value = results[-1].end_balance

    # Create scenarios with consistent final values
    scenarios = {
        'Expected': expected_cagr,
        'Conservative': expected_cagr - 3,
        'Fixed Deposit': expected_cagr - 5
    }
    colors = {
        'Expected': '#007E33',  # Darker green
        'Conservative': '#0059B3',  # Darker blue
        'Fixed Deposit': '#CC0000'  # Darker red
    }

    fig = go.Figure()
    max_values = []
    all_labels = []

    # Determine which years to show labels for based on the pattern
    years_to_label = determine_years_to_label(years)

    for idx, (scenario, cagr) in enumerate(scenarios.items()):
        # Calculate portfolio for each scenario to get accurate values
        scenario_results, _, _, _, _, _ = calculate_portfolio_plan(
            initial_amount=initial_amount,
            return_rate=cagr,
            monthly_withdrawal=monthly_withdrawal,
            monthly_investment=monthly_investment,
            years=years,
            step_up_months=step_up_months,
            step_up_percent=step_up_percent
        )

        # Extract yearly values
        yearly_values = [r.end_balance for r in scenario_results]

        if scenario != 'Fixed Deposit':
            # Add volatility while maintaining the correct year-end values
            monthly_values, yearly_point_values = add_monthly_volatility(yearly_values, base_volatility=0.15)

            total_months = len(monthly_values)
            months = np.linspace(1, years, total_months)

            # Add the main line trace
            fig.add_trace(go.Scatter(
                x=months,
                y=monthly_values,
                name=f'{scenario} ({cagr:.1f}% CAGR)',
                mode='lines',
                line=dict(
                    color=colors[scenario],
                    width=2,
                    dash='solid'
                ),
                hovertemplate='%{x:.1f} Years<br>Balance: ₹%{y:,.0f}<extra></extra>'
            ))

            # Add year markers directly on the line, not as a separate trace
            fig.add_trace(go.Scatter(
                x=list(range(1, years + 1)),
                y=yearly_point_values,
                mode='markers',
                marker=dict(
                    size=6,
                    symbol='circle',
                    color=colors[scenario],
                    line=dict(color='#FFFFFF', width=1)
                ),
                showlegend=False,
                hoverinfo='skip'
            ))

            year_labels = [f'Year {year}' for year in range(1, years + 1)]
            for year_idx, (year, value) in enumerate(zip(year_labels, yearly_point_values)):
                # year_idx is 0-based, so add 1 to get the actual year number
                if (year_idx + 1) in years_to_label:
                    all_labels.append({
                        'year': year,
                        'value': value,
                        'color': colors[scenario],
                        'text': f'{format_indian_number(value)}',
                        'order_priority': len(scenarios) - 1 - idx
                    })

            max_values.extend(monthly_values)

        else:
            year_labels = [f'Year {year}' for year in range(1, years + 1)]

            # For Fixed Deposit, add both line and markers together
            fig.add_trace(go.Scatter(
                x=list(range(1, years + 1)),
                y=yearly_values,
                name=f'{scenario} ({cagr:.1f}% CAGR)',
                mode='lines+markers',  # Include markers directly with the line
                line=dict(
                    color=colors[scenario],
                    width=2,
                    dash='dash'
                ),
                marker=dict(
                    size=6,
                    symbol='circle',
                    color=colors[scenario],
                    line=dict(color='#FFFFFF', width=1)
                ),
                hovertemplate='%{x} Years<br>Balance: ₹%{y:,.0f}<extra></extra>'
            ))

            for year_idx, (year, value) in enumerate(zip(year_labels, yearly_values)):
                # year_idx is 0-based, so add 1 to get the actual year number
                if (year_idx + 1) in years_to_label:
                    all_labels.append({
                        'year': year,
                        'value': value,
                        'color': colors[scenario],
                        'text': f'{format_indian_number(value)}',
                        'order_priority': len(scenarios) - 1 - idx
                    })

            max_values.extend(yearly_values)

    overall_max = max(max_values)

    tick_count = 6
    tick_values = np.linspace(0, overall_max, tick_count)

    all_labels.sort(key=lambda x: (x['year'], -x['order_priority']))

    # Label positioning
    label_height = overall_max * 0.07
    years_with_labels = set(label['year'] for label in all_labels)

    for year in years_with_labels:
        year_labels = [label for label in all_labels if label['year'] == year]
        max_value_at_year = max((label['value'] for label in year_labels), default=0)
        base_position = max_value_at_year + (label_height * 3.5)

        for idx, label in enumerate(reversed(year_labels)):
            fig.add_annotation(
                x=int(year.split()[-1]),
                y=base_position + (idx * label_height),
                text=label['text'],
                showarrow=False,
                font=dict(family='Arial', size=15, color=label['color']),
                bgcolor='rgba(255, 255, 255, 0.9)',
                bordercolor=label['color'],
                borderwidth=1,
                borderpad=4,
                xanchor='center',
                yanchor='bottom'
            )

    # Update step-up information in title if applicable
    title_text = 'Expected Annual Returns'
    if step_up_months and step_up_percent:
        title_text += f' (with {step_up_percent}% step-up every {step_up_months} months)'

    fig.update_layout(
        title=dict(
            text=title_text,
            font=dict(size=24, color='#333333')
        ),
        xaxis_title=dict(text='Time Period', font=dict(color='#333333')),
        yaxis_title=dict(text='Portfolio Value', font=dict(color='#333333')),
        template='plotly_white',
        showlegend=True,
        yaxis=dict(
            showgrid=False,
            tickfont=dict(color='#333333'),
            tickmode='array',
            tickvals=tick_values,
            ticktext=[format_indian_number_axis(val) for val in tick_values],
        ),
        plot_bgcolor='#FFFFFF',
        paper_bgcolor='#FFFFFF',
        xaxis=dict(
            showgrid=False,
            tickfont=dict(color='#333333'),
            tickmode='array',
            tickvals=list(range(1, years + 1)),
            ticktext=[f'Year {i}' for i in range(1, years + 1)],
        ),
        legend=dict(
            bgcolor='rgba(255, 255, 255, 0.9)',
            bordercolor='#CCCCCC',
            borderwidth=1,
            font=dict(
                family='Arial',
                size=12,
                color='#333333'
            ),
            yanchor='top',
            y=0.99,
            xanchor='left',
            x=0.01
        ),
        margin=dict(t=60, l=100, r=100, b=60),
        hovermode='x unified'
    )

    return fig.to_json()

def withdrawal_create_monthly_investment_impact_chart(monthly_investment, years_to_goal, expected_cagr):
    if monthly_investment == 0:
        amounts = [30000, 25000, 20000, 15000, 10000]  # Ordered from highest to lowest
        colors = {
            30000: '#9C27B0',  # Darker purple
            25000: '#0059B3',  # Darker blue
            20000: '#007E33',  # Darker green
            15000: '#FF6F00',  # Darker orange
            10000: '#CC0000'   # Darker red
        }
    else:
        variations = [1.5, 1.25, 1, 0.75, 0.5]
        amounts = [monthly_investment * variation for variation in variations]
        colors = {
            monthly_investment * 1.5: '#9C27B0',  # Darker purple
            monthly_investment * 1.25: '#0059B3', # Darker blue
            monthly_investment * 1.0: '#007E33',  # Darker green
            monthly_investment * 0.75: '#FF6F00', # Darker orange
            monthly_investment * 0.5: '#CC0000'   # Darker red
        }

    fig = go.Figure()
    max_values = []
    all_labels = []

    # Determine which years to show labels for based on the pattern
    years_to_label = determine_years_to_label(years_to_goal)

    for idx, current_monthly in enumerate(amounts):
        # Correct initialization to 0
        balance = 0  # Fixed: Start with 0 initial balance
        yearly_targets = [balance]  # Initial value at year 0

        for year in range(years_to_goal):
            for _ in range(12):
                balance += current_monthly
                balance *= (1 + expected_cagr/100/12)
            yearly_targets.append(balance)

        # Generate monthly values with volatility
        monthly_values, yearly_point_values = add_monthly_volatility(
            yearly_targets,
            base_volatility=0.12
        )

        # Create x-axis values for monthly data starting from month 1
        total_months = len(monthly_values)
        months = np.linspace(1/12, years_to_goal, total_months)

        # Add the volatile line
        fig.add_trace(go.Scatter(
            x=months,
            y=monthly_values,
            name=format_indian_number(current_monthly) + '/month',
            line=dict(
                color=colors[current_monthly],
                width=2,
                dash='solid'
            ),
            mode='lines',
            hovertemplate='Year %{x:.1f}<br>Balance: ₹%{y:,.0f}<extra></extra>'
        ))

        # Add markers for yearly points starting from year 1
        fig.add_trace(go.Scatter(
            x=list(range(1, years_to_goal + 1)),
            y=yearly_point_values[1:],  # Skip year 0
            mode='markers',
            marker=dict(
                size=8,
                symbol='circle',
                color=colors[current_monthly],
                line=dict(color='#FFFFFF', width=1)
            ),
            showlegend=False,
            hoverinfo='skip'
        ))

        max_values.extend(monthly_values)

        # Add labels only for specified years
        for year_idx, value in enumerate(yearly_point_values[1:], start=1):
            if year_idx in years_to_label:
                all_labels.append({
                    'year': f'Year {year_idx}',
                    'value': value,
                    'color': colors[current_monthly],
                    'text': f'{format_indian_number(value)}',
                    'order_priority': idx
                })

    overall_max = max(max_values)

    # Calculate tick values
    tick_count = 6
    tick_values = np.linspace(0, overall_max, tick_count)

    all_labels.sort(key=lambda x: (x['year'], -x['order_priority']))

    # Label positioning
    label_height = overall_max * 0.12
    years_with_labels = set(label['year'] for label in all_labels)

    for year in years_with_labels:
        year_labels = [label for label in all_labels if label['year'] == year]
        max_value_at_year = max((label['value'] for label in year_labels), default=0)
        base_position = max_value_at_year + (label_height * 2.5)

        for idx, label in enumerate(year_labels):
            fig.add_annotation(
                x=int(year.split()[-1]),
                y=base_position + (idx * label_height),
                text=label['text'],
                showarrow=False,
                font=dict(
                    family='Arial',
                    size=15,
                    color=label['color']
                ),
                bgcolor='rgba(255, 255, 255, 0.9)',
                bordercolor=label['color'],
                borderwidth=1,
                borderpad=4,
                xanchor='center',
                yanchor='bottom'
            )

    max_investment_balance = max(yearly_point_values[-1] for _, yearly_point_values in
                               [add_monthly_volatility(
                                   [sum([amt * (1 + expected_cagr/100/12)**(m) for m in range(y*12)])
                                    for y in range(1, years_to_goal + 1)
                                   ], 0.12)
                                for amt in amounts])
    min_investment_balance = min(yearly_point_values[-1] for _, yearly_point_values in
                               [add_monthly_volatility(
                                   [sum([amt * (1 + expected_cagr/100/12)**(m) for m in range(y*12)])
                                    for y in range(1, years_to_goal + 1)
                                   ], 0.12)
                                for amt in amounts])
    max_diff = max_investment_balance - min_investment_balance

    fig.update_layout(
        title=dict(
            text='Impact of Different Monthly Investment Amounts',
            font=dict(size=24, color='#333333')
        ),
        xaxis_title=dict(text='Time Period', font=dict(color='#333333')),
        yaxis_title=dict(text='Portfolio Value', font=dict(color='#333333')),
        template='plotly_white',
        showlegend=True,
        yaxis=dict(
            showgrid=False,
            tickfont=dict(color='#333333'),
            tickmode='array',
            tickvals=tick_values,
            ticktext=[format_indian_number_axis(val) for val in tick_values]
        ),
        plot_bgcolor='#FFFFFF',
        paper_bgcolor='#FFFFFF',
        xaxis=dict(
            showgrid=False,
            tickfont=dict(color='#333333'),
            tickmode='array',
            tickvals=list(range(1, years_to_goal + 1)),  # Start from 1
            ticktext=[f'Year {i}' for i in range(1, years_to_goal + 1)]  # Start from 1
        ),
        legend=dict(
            bgcolor='rgba(255, 255, 255, 0.9)',
            bordercolor='#CCCCCC',
            borderwidth=1,
            font=dict(
                family='Arial',
                size=12,
                color='#333333'
            ),
            yanchor='top',
            y=0.99,
            xanchor='left',
            x=0.01
        ),
        margin=dict(t=60, l=100, r=100, b=60),
        hovermode='x unified'
    )

    fig.add_annotation(
        text=f'Difference between highest and lowest investment:<br>{format_indian_number(max_diff)}',
        xref="paper", yref="paper",
        x=0.60, y=0.98,
        showarrow=False,
        font=dict(
            family='Arial',
            size=12,
            color='#333333'
        ),
        bgcolor='rgba(255, 255, 255, 0.9)',
        bordercolor='#CCCCCC',
        borderwidth=1,
        align='left',
        xanchor='right',
        yanchor='top'
    )

    return fig.to_json()

from typing import List
import plotly.graph_objects as go
import numpy as np

def format_indian_number_axis(value):
    """Format numbers in Indian style with L and K suffixes for axis labels"""
    abs_value = abs(value)
    if abs_value >= 100000:  # 1 Lakh or more
        return f'₹{abs_value/100000:.1f}L'
    elif abs_value >= 1000:  # 1 Thousand or more
        return f'₹{abs_value/1000:.1f}K'
    else:
        return f'₹{abs_value:.0f}'

import numpy as np
from typing import List
import plotly.graph_objects as go

import numpy as np
from typing import List, Tuple

import numpy as np
from typing import List, Tuple

import numpy as np
from typing import List, Tuple

def add_monthly_volatility(year_values: List[float], base_volatility: float = 0.15) -> Tuple[List[float], List[float]]:
    """
    Add varied monthly fluctuations between yearly values with different patterns per year.

    Args:
        year_values: List of yearly target values
        base_volatility: Base volatility factor to scale the fluctuations

    Returns:
        Tuple of (monthly values list, yearly point values list)
    """
    monthly_values = []
    yearly_point_values = []

    for i in range(len(year_values) - 1):
        start_val = year_values[i]
        end_val = year_values[i + 1]

        # Generate 12 points per year
        t = np.linspace(0, 1, 12)
        base_trend = start_val + (end_val - start_val) * t

        # Create year-specific volatility patterns
        volatility = np.zeros_like(t)

        # Vary the frequency and phase for each year
        year_freq = 2 + (i % 3) * 2  # Alternates between 2, 4, and 6
        year_phase = i * np.pi / 4    # Different starting phase each year

        # Vary the volatility amplitude for each year
        year_volatility = base_volatility * (0.8 + 0.4 * np.sin(i))

        # Primary wave with varying frequency
        volatility += np.sin(t * year_freq * np.pi + year_phase) * year_volatility * start_val * 1.5

        # Secondary wave with different pattern
        volatility += np.sin(t * (year_freq/2) * np.pi + year_phase * 2) * year_volatility * start_val * 0.7

        # Add random component that varies by year
        random_scale = 0.5 + 0.5 * np.cos(i)  # Varies between years
        random_jumps = np.random.normal(0, year_volatility * start_val * random_scale, len(t))

        # Smooth the random jumps
        random_jumps = np.convolve(random_jumps, np.ones(3)/3, mode='same')

        # Combine all components
        monthly = base_trend + volatility + random_jumps

        monthly[-1] = end_val

        # Ensure we hit the yearly targets
        monthly[0] = start_val
        if i == len(year_values) - 2:
            monthly[-1] = end_val

        yearly_point_values.append(start_val)
        monthly_values.extend(monthly[:-1] if i < len(year_values) - 2 else monthly)

    yearly_point_values.append(year_values[-1])

    return monthly_values, yearly_point_values

def create_cash_flow_chart(results: List[PortfolioResult]) -> str:
    """Create a bar chart comparing annual investments, withdrawals and returns with volatility."""
    years = [r.year for r in results]
    withdrawals = [-r.withdrawal for r in results]
    investments = [r.investment for r in results]

    # Add volatility to returns (keeping original average but allowing negatives)
    base_returns = [r.returns for r in results]
    volatility = np.random.normal(loc=1.0, scale=0.3, size=len(base_returns))  # 30% volatility
    returns = [ret * vol for ret, vol in zip(base_returns, volatility)]

    fig = go.Figure()

    # Calculate max values for label positioning
    all_values = investments + returns + [abs(w) for w in withdrawals]
    max_value = max(all_values)
    label_spacing = max_value * 0.12  # Increased spacing between labels

    # Find the maximum bar height for each year to align labels
    max_heights = []
    for i in range(len(years)):
        max_heights.append(max(returns[i], investments[i], abs(withdrawals[i])))

    global_max_height = max(max_heights)

    # Investment bars
    fig.add_trace(
        go.Bar(
            x=years,
            y=investments,
            name='Investments',
            marker_color='rgba(0, 89, 179, 0.8)',  # Darker blue
            showlegend=True,
            hovertemplate='Year %{x}<br>Investment: ₹%{text}<extra></extra>',
            text=[f'{format_indian_number(i)}' for i in investments],
            textposition='none'
        )
    )

    # Withdrawal bars
    fig.add_trace(
        go.Bar(
            x=years,
            y=withdrawals,
            name='Withdrawals',
            marker_color='rgba(220, 53, 69, 0.8)',  # Darker red
            showlegend=True,
            hovertemplate='Year %{x}<br>Withdrawal: ₹%{text}<extra></extra>',
            text=[f'{format_indian_number(abs(w))}' for w in withdrawals],
            textposition='none'
        )
    )

    # Returns bars
    fig.add_trace(
        go.Bar(
            x=years,
            y=returns,
            name='Returns',
            marker_color='rgba(0, 126, 51, 0.8)',  # Darker green
            showlegend=True,
            hovertemplate='Year %{x}<br>Returns: ₹%{text}<extra></extra>',
            text=[f'{format_indian_number(r)}' for r in returns],
            textposition='none'
        )
    )

    # Add vertically stacked labels for each year
    for i, year in enumerate(years):
        # Base position slightly above the highest bar
        base_position = global_max_height + label_spacing

        # Returns (green) - Top
        fig.add_annotation(
            x=year,
            y=base_position + (label_spacing * 2),
            text=f"{format_indian_number(returns[i])}",
            showarrow=False,
            font=dict(family='Arial', size=15, color='rgb(0, 126, 51)'),
            bgcolor='rgba(255, 255, 255, 0.9)',
            bordercolor='rgb(0, 126, 51)',
            borderwidth=1,
            borderpad=4,
            xanchor='center',
            yanchor='bottom'
        )

        # Investment (blue) - Middle
        fig.add_annotation(
            x=year,
            y=base_position + label_spacing,
            text=f"{format_indian_number(investments[i])}",
            showarrow=False,
            font=dict(family='Arial', size=15, color='rgb(0, 89, 179)'),
            bgcolor='rgba(255, 255, 255, 0.9)',
            bordercolor='rgb(0, 89, 179)',
            borderwidth=1,
            borderpad=4,
            xanchor='center',
            yanchor='bottom'
        )

        # Withdrawal (red) - Bottom
        fig.add_annotation(
            x=year,
            y=base_position,
            text=f"-{format_indian_number(abs(withdrawals[i]))}",
            showarrow=False,
            font=dict(family='Arial', size=15, color='rgb(220, 53, 69)'),
            bgcolor='rgba(255, 255, 255, 0.9)',
            bordercolor='rgb(220, 53, 69)',
            borderwidth=1,
            borderpad=4,
            xanchor='center',
            yanchor='bottom'
        )

    # Calculate dynamic ranges with adjusted padding for stacked labels
    max_positive = global_max_height * 1.6  # Increased padding for more space
    min_negative = min(withdrawals) * 1.2

    # Calculate tick values explicitly
    num_ticks = 6
    tick_values = np.linspace(min_negative, max_positive, num_ticks)

    fig.update_layout(
        title={
            'text': 'Annual Cash Flows',
            'y': 0.95,
            'x': 0.5,
            'xanchor': 'center',
            'yanchor': 'top',
            'font': dict(size=24, color='#333333')
        },
        template='plotly_white',
        paper_bgcolor='#FFFFFF',
        plot_bgcolor='#FFFFFF',
        font=dict(color='#333333', size=14),
        showlegend=True,
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="center",
            x=0.5,
            bgcolor='rgba(255, 255, 255, 0.9)',
            bordercolor='#CCCCCC',
            borderwidth=1,
            font=dict(family='Arial', size=12, color='#333333')
        ),
        barmode='group',
        margin=dict(t=120, l=100, r=100, b=80)
    )

    # Update axes
    fig.update_xaxes(
        showgrid=False,
        tickmode='linear',
        range=[min(years) - 0.5, max(years) + 0.5],
        tickfont=dict(color='#333333'),
        title=dict(
            text='Year',
            font=dict(size=14, color='#333333'),
            standoff=20  # Add some space between the axis and its label
        )
    )

    fig.update_yaxes(
        showgrid=False,
        range=[min_negative, max_positive],
        tickfont=dict(color='#333333'),
        tickmode='array',
        tickvals=tick_values,
        ticktext=[format_indian_number_axis(val) for val in tick_values],
        title=dict(
            text='Amount',
            font=dict(size=14, color='#333333'),
            standoff=20  # Add some space between the axis and its label
        )
    )

    return fig.to_json()

def create_inflation_comparison_chart(results, inflation_rate):
    """
    Creates a chart comparing regular investment growth with inflation-adjusted growth
    with added volatility and data labels similar to step_up_comparison_chart
    Updated for light background and improved visibility
    """
    # Extract data for plotting
    years_list = [r.year for r in results]
    regular_balance = [r.end_balance for r in results]
    inflation_adjusted = [calculate_inflation_adjusted_value(r.end_balance, r.year, inflation_rate)
                          for r in results]

    # Create figure
    fig = go.Figure()

    # Configuration for scenarios
    scenarios = {
        'Investment Growth': {
            'yearly_values': regular_balance,
            'color': '#007E33'  # Darker green
        },
        'Inflation-Adjusted Growth': {
            'yearly_values': inflation_adjusted,
            'color': '#FF6F00'  # Darker orange
        }
    }

    max_values = []
    all_labels = []

    # Determine which years to label based on total years
    years = len(years_list)
    years_to_label = determine_years_to_label(years)

    # Add traces with volatility for each scenario
    for idx, (scenario_name, scenario_data) in enumerate(scenarios.items()):
        yearly_values = scenario_data['yearly_values']
        color = scenario_data['color']

        # Add volatility while maintaining the correct year-end values
        monthly_values, yearly_point_values = add_monthly_volatility(yearly_values, base_volatility=0.15)

        total_months = len(monthly_values)
        months = np.linspace(1, years, total_months)

        # Add the main line trace with volatility
        fig.add_trace(go.Scatter(
            x=months,
            y=monthly_values,
            name=scenario_name,
            mode='lines',
            line=dict(width=2, color=color),
            hovertemplate='%{x:.1f} Years<br>Balance: ₹%{y:,.0f}<extra></extra>'
        ))

        # Add year markers directly on the line
        fig.add_trace(go.Scatter(
            x=years_list,
            y=yearly_point_values,
            mode='markers',
            marker=dict(
                size=6,
                symbol='circle',
                color=color,
                line=dict(color='#FFFFFF', width=1)
            ),
            showlegend=False,
            hoverinfo='skip'
        ))

        # Collect label information for placement
        for year_idx, (year, value) in enumerate(zip(years_list, yearly_point_values)):
            if year in years_to_label:
                all_labels.append({
                    'year': year,
                    'value': value,
                    'color': color,
                    'text': f'{format_indian_number(value)}',
                    'order_priority': len(scenarios) - 1 - idx
                })

        max_values.extend(monthly_values)

    # Calculate maximum value for setting chart scale
    overall_max = max(max_values) * 1.2

    # Calculate tick values
    tick_count = 6
    tick_values = np.linspace(0, overall_max, tick_count)

    # Sort labels by year and priority for proper positioning
    all_labels.sort(key=lambda x: (x['year'], -x['order_priority']))

    # Label positioning logic
    label_height = overall_max * 0.07
    years_with_labels = set(label['year'] for label in all_labels)

    for year in years_with_labels:
        year_labels = [label for label in all_labels if label['year'] == year]
        max_value_at_year = max((label['value'] for label in year_labels), default=0)
        base_position = max_value_at_year + (label_height * 3.5)

        for idx, label in enumerate(reversed(year_labels)):
            fig.add_annotation(
                x=label['year'],
                y=base_position + (idx * label_height),
                text=label['text'],
                showarrow=False,
                font=dict(family='Arial', size=15, color=label['color']),
                bgcolor='rgba(255, 255, 255, 0.9)',
                bordercolor=label['color'],
                borderwidth=1,
                borderpad=4,
                xanchor='center',
                yanchor='bottom'
            )

    # Update layout
    fig.update_layout(
        title=dict(
            text=f"Investment Growth vs. Inflation-Adjusted Growth ({inflation_rate}% inflation)",
            font=dict(size=24, color='#333333'),
            y=0.95,
            x=0.5,
            xanchor='center',
            yanchor='top'
        ),
        template='plotly_white',
        paper_bgcolor='#FFFFFF',
        plot_bgcolor='#FFFFFF',
        font=dict(color='#333333', size=14),
        xaxis=dict(
            title=dict(text="Year", font=dict(color='#333333')),
            showgrid=False,
            tickfont=dict(color='#333333')),
        yaxis=dict(
            title=dict(text="Portfolio Value", font=dict(color='#333333')),
            showgrid=False,
            tickfont=dict(color='#333333'),
            tickmode='array',
            tickvals=tick_values,
            ticktext=[format_indian_number_axis(val) for val in tick_values]
        ),
        legend=dict(
            bgcolor='rgba(255, 255, 255, 0.9)',
            bordercolor='#CCCCCC',
            borderwidth=1,
            font=dict(family='Arial', size=12, color='#333333'),
            y=1.1,
            x=0.5,
            xanchor='center',
            orientation='h'
        ),
        margin=dict(t=120, l=100, r=100, b=80),
        hovermode='x unified'
    )

    return fig.to_json()
def create_balance_chart(results: List[PortfolioResult]) -> str:
    """Create a line chart showing portfolio balance trajectory with dips in second year and every third year."""
    initial_value = results[0].start_balance
    final_value = results[-1].end_balance
    years = len(results)

    # Generate base yearly values with dips
    yearly_base = [initial_value]
    prev_value = initial_value

    for i in range(1, years - 1):  # Exclude final year from the loop
        progress = i / (years - 1)
        target = initial_value + (final_value - initial_value) * progress

        if i == 1:  # Second year (special case)
            variation = prev_value * 0.10  # 10% drop for second year
            new_value = prev_value - variation
        elif i % 3 == 0:  # Every third year after that (dips)
            variation = prev_value * 0.12  # 12% variation for periodic dips
            new_value = prev_value - variation
        else:  # Other years (rises)
            new_value = target + target * 0.03  # Slightly above target line

        yearly_base.append(new_value)
        prev_value = new_value

    # Force final value
    yearly_base.append(final_value)

    # Generate monthly values and exact yearly points
    monthly_values, yearly_point_values = add_monthly_volatility(yearly_base)

    # Create x-values for monthly data
    total_months = len(monthly_values)
    months = np.linspace(1, years, total_months)

    fig = go.Figure()

    # Add monthly volatile line
    fig.add_trace(go.Scatter(
        x=months,
        y=monthly_values,
        name='Portfolio Balance',
        mode='lines',
        line=dict(color='rgba(76, 175, 80, 0.8)', width=2)
    ))

    # Add yearly markers
    fig.add_trace(go.Scatter(
        x=list(range(1, years + 1)),
        y=yearly_point_values,
        mode='markers+text',
        text=[format_indian_number(val) for val in yearly_point_values],
        textposition='top center',
        marker=dict(size=8, color='rgba(76, 175, 80, 0.8)'),
        showlegend=False
    ))

    y_max = max(monthly_values) * 1.1
    y_min = min(monthly_values) * 0.9
    tick_count = 6
    tick_values = np.linspace(y_min, y_max, tick_count)

    fig.update_layout(
        title={
            'text': 'Portfolio Growth Trajectory',
            'y': 0.95,
            'x': 0.5,
            'xanchor': 'center',
            'yanchor': 'top',
            'font': dict(size=24, color='#333333')
        },
        xaxis=dict(
            title='Year',
            showgrid=False,
            tickmode='linear',
            dtick=1,
            range=[0.5, years + 0.5],
            color='#333333'
        ),
        yaxis=dict(
            title='Balance',
            showgrid=False,
            range=[y_min, y_max],
            tickmode='array',
            tickvals=tick_values,
            ticktext=[format_indian_number(val) for val in tick_values],
            color='#333333'
        ),
        template='plotly_white',
        paper_bgcolor='#FFFFFF',
        plot_bgcolor='#FFFFFF',
        font=dict(color='#333333', size=14),
        showlegend=False,
        margin=dict(t=100, l=100, r=100, b=80)
    )

    return fig.to_json()

def create_cumulative_returns_chart(results: List[PortfolioResult]) -> str:
    """Create a line chart showing cumulative returns over time with periodic dips"""
    years = [r.year for r in results]
    returns = [r.returns for r in results]
    base_cum_returns = np.cumsum(returns)

    # Modify cumulative returns to include dips
    modified_cum_returns = [base_cum_returns[0]]  # Start with first value
    prev_value = base_cum_returns[0]

    for i in range(1, len(base_cum_returns) - 1):
        target = base_cum_returns[i]

        if i == 1:  # Second year dip
            new_value = prev_value - (prev_value * 0.10)  # 10% drop
        elif i % 3 == 0:  # Every third year dip
            new_value = prev_value - (prev_value * 0.12)  # 12% drop
        else:
            # Move towards target with slight buffer
            progress = i / (len(base_cum_returns) - 1)
            new_value = target + (target * 0.03)  # 3% buffer

        modified_cum_returns.append(new_value)
        prev_value = new_value

    # Ensure final value matches original
    modified_cum_returns.append(base_cum_returns[-1])

    # Generate monthly values with volatility
    monthly_values, yearly_point_values = add_monthly_volatility(modified_cum_returns)

    # Create x-values for monthly data
    total_months = len(monthly_values)
    months = np.linspace(min(years), max(years), total_months)

    fig = go.Figure()

    # Add the volatile monthly line
    fig.add_trace(
        go.Scatter(
            x=months,
            y=monthly_values,
            name='Cumulative Returns',
            mode='lines',
            line=dict(color='rgba(52, 152, 219, 0.8)', width=2),
            fill='tozeroy',
            fillcolor='rgba(52, 152, 219, 0.2)'
        )
    )

    # Add yearly markers with values
    fig.add_trace(
        go.Scatter(
            x=years,
            y=yearly_point_values,
            mode='markers+text',
            text=[format_indian_number(val) for val in yearly_point_values],
            textposition='top center',
            marker=dict(size=8, color='rgba(52, 152, 219, 1)'),
            showlegend=False
        )
    )

    # Calculate y-axis ranges and ticks
    max_val = max(monthly_values)
    y_min = min(monthly_values) * 0.9
    y_max = max_val * 1.15

    # Calculate tick values
    tick_count = 6
    tick_values = np.linspace(y_min, y_max, tick_count)

    fig.update_layout(
        height=400,
        title={
            'text': 'Cumulative Returns Over Time',
            'y': 0.95,
            'x': 0.5,
            'xanchor': 'center',
            'yanchor': 'top',
            'font': dict(size=24, color='#333333')
        },
        template='plotly_white',
        paper_bgcolor='#FFFFFF',
        plot_bgcolor='#FFFFFF',
        font=dict(color='#333333', size=14),
        showlegend=False,
        margin=dict(t=120, l=100, r=100, b=80)
    )

    fig.update_xaxes(
        title='Year',
        showgrid=False,
        tickmode='linear',
        dtick=1,
        range=[min(years) - 0.5, max(years) + 0.5],
        color='#333333'
    )

    fig.update_yaxes(
        title='Cumulative Returns',
        showgrid=False,
        range=[y_min, y_max],
        tickmode='array',
        tickvals=tick_values,
        ticktext=[format_indian_number_axis(val) for val in tick_values],
        color='#333333'
    )

    return fig.to_json()

def create_tax_comparison_chart(initial_amount, years, tax_type, income_slab, return_rate,
                               monthly_investment, monthly_withdrawal, inflation_rate=None,
                               step_up_months=None, step_up_percent=None):
    # Get accurate portfolio plan WITH WITHDRAWALS AND STEP-UPS
    results, total_withdrawals, total_investments, _, _, inflation_adjusted_values = calculate_portfolio_plan(
        initial_amount=initial_amount,
        return_rate=return_rate,
        monthly_withdrawal=monthly_withdrawal,
        monthly_investment=monthly_investment,
        years=years,
        step_up_months=step_up_months,
        step_up_percent=step_up_percent,
        inflation_rate=inflation_rate
    )

    # Calculate cumulative gains MATCHING CARD CALCULATION
    cumulative_gains_no_tax = []
    cumulative_gains_with_tax = []

    for idx, r in enumerate(results):
        # Get the total invested amount up to this year with possible step-ups
        if step_up_months and step_up_percent:
            # Calculate total investment with step-ups for this specific year
            year_investment = initial_amount
            current_monthly = monthly_investment

            for y in range(1, r.year + 1):
                if y > 1:
                    step_ups_applied = ((y-1) * 12) // step_up_months
                    if step_ups_applied > 0:
                        current_monthly = monthly_investment * (1 + step_up_percent/100)**step_ups_applied

                if y < r.year:
                    # For previous years, add the full year's investment
                    year_investment += current_monthly * 12
                else:
                    # For the current year, use the investment amount in the result
                    year_investment += r.investment
        else:
            # Without step-ups, use the original calculation
            year_investment = initial_amount + (r.investment * r.year)

        # Use inflation-adjusted values if available
        if inflation_rate and inflation_adjusted_values and idx < len(inflation_adjusted_values.get('yearly_balances', [])):
            end_balance = inflation_adjusted_values['yearly_balances'][idx]
            year_investment = calculate_inflation_adjusted_value(
                year_investment, r.year, inflation_rate
            )
        else:
            end_balance = r.end_balance

        # Calculate gain: end_balance - total invested
        gain = end_balance - year_investment
        cumulative_gains_no_tax.append(gain)

        if tax_type:
            gain_after_tax, _ = calculate_tax(gain, tax_type, income_slab)
            cumulative_gains_with_tax.append(gain_after_tax)
        else:
            cumulative_gains_with_tax.append(gain)

    years_list = [r.year for r in results]

    fig = go.Figure()

    fig.add_trace(go.Scatter(
        x=years_list,
        y=cumulative_gains_no_tax,
        name='Cumulative Gains Without Tax',
        line=dict(color='#4CAF50', width=3),
        mode='lines+markers+text',
        text=[format_indian_number(val) for val in cumulative_gains_no_tax],
        textposition="top center",
        textfont=dict(color='#4CAF50')
    ))

    if tax_type:
        fig.add_trace(go.Scatter(
            x=years_list,
            y=cumulative_gains_with_tax,
            name='Cumulative Gains With Tax',
            line=dict(color='#FF4B4B', width=3, dash='dot'),
            mode='lines+markers+text',
            text=[format_indian_number(val) for val in cumulative_gains_with_tax],
            textposition="bottom center",
            textfont=dict(color='#FF4B4B')
        ))

    tax_impact = cumulative_gains_no_tax[-1] - cumulative_gains_with_tax[-1] if tax_type else 0

    # Update title to include inflation adjustment if applicable
    title_text = f'Cumulative Investment Gains (at {return_rate}% CAGR)'
    if step_up_months and step_up_percent:
        title_text += f' [with {step_up_percent}% step-up every {step_up_months} months]'
    if tax_type:
        title_text += f'<br><sub>Total Tax Impact: {format_indian_number(tax_impact)} over {years} years</sub>'

    fig.update_layout(
        title=title_text,
        template='plotly_white',
        plot_bgcolor='#FFFFFF',
        paper_bgcolor='#FFFFFF',
        xaxis_title='Years',
        yaxis_title='Cumulative Gains',
        font=dict(color='#333333'),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="center",
            x=0.5,
            font=dict(color='#333333')
        ),
        xaxis=dict(showgrid=False, zeroline=False, color='#333333'),
        yaxis=dict(showgrid=False, zeroline=False, color='#333333')
    )

    return fig.to_json()

#black:
def create_cash_flow_chart_black(results: List[PortfolioResult]) -> str:
    """Create a bar chart comparing annual investments, withdrawals and returns with volatility."""
    years = [r.year for r in results]
    withdrawals = [-r.withdrawal for r in results]
    investments = [r.investment for r in results]

    # Add volatility to returns (keeping original average but allowing negatives)
    base_returns = [r.returns for r in results]
    volatility = np.random.normal(loc=1.0, scale=0.3, size=len(base_returns))  # 30% volatility
    returns = [ret * vol for ret, vol in zip(base_returns, volatility)]

    fig = go.Figure()

    # Calculate max values for label positioning
    all_values = investments + returns + [abs(w) for w in withdrawals]
    max_value = max(all_values)
    label_spacing = max_value * 0.12  # Increased spacing between labels

    # Find the maximum bar height for each year to align labels
    max_heights = []
    for i in range(len(years)):
        max_heights.append(max(returns[i], investments[i], abs(withdrawals[i])))

    global_max_height = max(max_heights)

    # Investment bars
    fig.add_trace(
        go.Bar(
            x=years,
            y=investments,
            name='Investments',
            marker_color='rgba(52, 152, 219, 0.8)',
            showlegend=True,
            hovertemplate='Year %{x}<br>Investment: ₹%{text}<extra></extra>',
            text=[f'{format_indian_number(i)}' for i in investments],
            textposition='none'
        )
    )

    # Withdrawal bars
    fig.add_trace(
        go.Bar(
            x=years,
            y=withdrawals,
            name='Withdrawals',
            marker_color='rgba(231, 76, 60, 0.8)',
            showlegend=True,
            hovertemplate='Year %{x}<br>Withdrawal: ₹%{text}<extra></extra>',
            text=[f'{format_indian_number(abs(w))}' for w in withdrawals],
            textposition='none'
        )
    )

    # Returns bars
    fig.add_trace(
        go.Bar(
            x=years,
            y=returns,
            name='Returns',
            marker_color='rgba(76, 175, 80, 0.8)',
            showlegend=True,
            hovertemplate='Year %{x}<br>Returns: ₹%{text}<extra></extra>',
            text=[f'{format_indian_number(r)}' for r in returns],
            textposition='none'
        )
    )

    # Add vertically stacked labels for each year
    for i, year in enumerate(years):
        # Base position slightly above the highest bar
        base_position = global_max_height + label_spacing

        # Returns (green) - Top
        fig.add_annotation(
            x=year,
            y=base_position + (label_spacing * 2),
            text=f"{format_indian_number(returns[i])}",
            showarrow=False,
            font=dict(family='Arial', size=15, color='rgb(76, 175, 80)'),
            bgcolor='rgba(26, 29, 28, 0.8)',
            bordercolor='rgb(76, 175, 80)',
            borderwidth=1,
            borderpad=4,
            xanchor='center',
            yanchor='bottom'
        )

        # Investment (blue) - Middle
        fig.add_annotation(
            x=year,
            y=base_position + label_spacing,
            text=f"{format_indian_number(investments[i])}",
            showarrow=False,
            font=dict(family='Arial', size=15, color='rgb(52, 152, 219)'),
            bgcolor='rgba(26, 29, 28, 0.8)',
            bordercolor='rgb(52, 152, 219)',
            borderwidth=1,
            borderpad=4,
            xanchor='center',
            yanchor='bottom'
        )

        # Withdrawal (red) - Bottom
        fig.add_annotation(
            x=year,
            y=base_position,
            text=f"-{format_indian_number(abs(withdrawals[i]))}",
            showarrow=False,
            font=dict(family='Arial', size=15, color='rgb(231, 76, 60)'),
            bgcolor='rgba(26, 29, 28, 0.8)',
            bordercolor='rgb(231, 76, 60)',
            borderwidth=1,
            borderpad=4,
            xanchor='center',
            yanchor='bottom'
        )

    # Calculate dynamic ranges with adjusted padding for stacked labels
    max_positive = global_max_height * 1.6  # Increased padding for more space
    min_negative = min(withdrawals) * 1.2

    # Calculate tick values explicitly
    num_ticks = 6
    tick_values = np.linspace(min_negative, max_positive, num_ticks)

    fig.update_layout(
        title={
            'text': 'Annual Cash Flows',
            'y': 0.95,
            'x': 0.5,
            'xanchor': 'center',
            'yanchor': 'top',
            'font': dict(size=24, color='#ffffff')
        },
        template='plotly_dark',
        paper_bgcolor='#090C09',
        plot_bgcolor='#090C09',
        font=dict(color='#e0e0e0', size=14),
        showlegend=True,
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="center",
            x=0.5,
            bgcolor='rgba(26, 29, 28, 0.8)',
            bordercolor='#2d3131',
            borderwidth=1,
            font=dict(family='Arial', size=12, color='#ffffff')
        ),
        barmode='group',
        margin=dict(t=120, l=100, r=100, b=80)
    )

    # Update axes
    fig.update_xaxes(
        showgrid=False,
        tickmode='linear',
        range=[min(years) - 0.5, max(years) + 0.5],
        tickfont=dict(color='#ffffff'),
        title=dict(
            text='Year',
            font=dict(size=14, color='#ffffff'),
            standoff=20  # Add some space between the axis and its label
        )
    )

    fig.update_yaxes(
        showgrid=False,
        range=[min_negative, max_positive],
        tickfont=dict(color='#ffffff'),
        tickmode='array',
        tickvals=tick_values,
        ticktext=[format_indian_number_axis(val) for val in tick_values],
        title=dict(
            text='Amount',
            font=dict(size=14, color='#ffffff'),
            standoff=20  # Add some space between the axis and its label
        )
    )

    return fig.to_json()


def withdrawal_create_scenario_analysis_chart_black(initial_amount, monthly_investment, monthly_withdrawal, years, expected_cagr, step_up_months=None, step_up_percent=None):
    # Get actual portfolio results to ensure consistency
    results, _, _, _, _, _ = calculate_portfolio_plan(
        initial_amount=initial_amount,
        return_rate=expected_cagr,
        monthly_withdrawal=monthly_withdrawal,
        monthly_investment=monthly_investment,
        years=years,
        step_up_months=step_up_months,
        step_up_percent=step_up_percent
    )
    expected_final_value = results[-1].end_balance

    # Create scenarios with consistent final values
    scenarios = {
        'Expected': expected_cagr,
        'Conservative': expected_cagr - 3,
        'Fixed Deposit': expected_cagr - 5
    }
    colors = {
        'Expected': '#4CAF50',
        'Conservative': '#2196F3',
        'Fixed Deposit': '#FF4B4B'
    }

    fig = go.Figure()
    max_values = []
    all_labels = []

    # Determine which years to show labels for based on the pattern
    years_to_label = determine_years_to_label(years)

    for idx, (scenario, cagr) in enumerate(scenarios.items()):
        # Calculate portfolio for each scenario to get accurate values
        scenario_results, _, _, _, _, _ = calculate_portfolio_plan(
            initial_amount=initial_amount,
            return_rate=cagr,
            monthly_withdrawal=monthly_withdrawal,
            monthly_investment=monthly_investment,
            years=years,
            step_up_months=step_up_months,
            step_up_percent=step_up_percent
        )

        # Extract yearly values
        yearly_values = [r.end_balance for r in scenario_results]

        if scenario != 'Fixed Deposit':
            # Add volatility while maintaining the correct year-end values
            monthly_values, yearly_point_values = add_monthly_volatility(yearly_values, base_volatility=0.15)

            total_months = len(monthly_values)
            months = np.linspace(1, years, total_months)

            # Add the main line trace
            fig.add_trace(go.Scatter(
                x=months,
                y=monthly_values,
                name=f'{scenario} ({cagr:.1f}% CAGR)',
                mode='lines',
                line=dict(
                    color=colors[scenario],
                    width=2,
                    dash='solid'
                ),
                hovertemplate='%{x:.1f} Years<br>Balance: ₹%{y:,.0f}<extra></extra>'
            ))

            # Add year markers directly on the line, not as a separate trace
            fig.add_trace(go.Scatter(
                x=list(range(1, years + 1)),
                y=yearly_point_values,
                mode='markers',
                marker=dict(
                    size=6,
                    symbol='circle',
                    color=colors[scenario],
                    line=dict(color='#090C09', width=1)
                ),
                showlegend=False,
                hoverinfo='skip'
            ))

            year_labels = [f'Year {year}' for year in range(1, years + 1)]
            for year_idx, (year, value) in enumerate(zip(year_labels, yearly_point_values)):
                # year_idx is 0-based, so add 1 to get the actual year number
                if (year_idx + 1) in years_to_label:
                    all_labels.append({
                        'year': year,
                        'value': value,
                        'color': colors[scenario],
                        'text': f'{format_indian_number(value)}',
                        'order_priority': len(scenarios) - 1 - idx
                    })

            max_values.extend(monthly_values)

        else:
            year_labels = [f'Year {year}' for year in range(1, years + 1)]

            # For Fixed Deposit, add both line and markers together
            fig.add_trace(go.Scatter(
                x=list(range(1, years + 1)),
                y=yearly_values,
                name=f'{scenario} ({cagr:.1f}% CAGR)',
                mode='lines+markers',  # Include markers directly with the line
                line=dict(
                    color=colors[scenario],
                    width=2,
                    dash='dash'
                ),
                marker=dict(
                    size=6,
                    symbol='circle',
                    color=colors[scenario],
                    line=dict(color='#090C09', width=1)
                ),
                hovertemplate='%{x} Years<br>Balance: ₹%{y:,.0f}<extra></extra>'
            ))

            for year_idx, (year, value) in enumerate(zip(year_labels, yearly_values)):
                # year_idx is 0-based, so add 1 to get the actual year number
                if (year_idx + 1) in years_to_label:
                    all_labels.append({
                        'year': year,
                        'value': value,
                        'color': colors[scenario],
                        'text': f'{format_indian_number(value)}',
                        'order_priority': len(scenarios) - 1 - idx
                    })

            max_values.extend(yearly_values)

    overall_max = max(max_values)

    tick_count = 6
    tick_values = np.linspace(0, overall_max, tick_count)

    all_labels.sort(key=lambda x: (x['year'], -x['order_priority']))

    # Label positioning
    label_height = overall_max * 0.07
    years_with_labels = set(label['year'] for label in all_labels)

    for year in years_with_labels:
        year_labels = [label for label in all_labels if label['year'] == year]
        max_value_at_year = max((label['value'] for label in year_labels), default=0)
        base_position = max_value_at_year + (label_height * 3.5)

        for idx, label in enumerate(reversed(year_labels)):
            fig.add_annotation(
                x=int(year.split()[-1]),
                y=base_position + (idx * label_height),
                text=label['text'],
                showarrow=False,
                font=dict(family='Arial', size=15, color=label['color']),
                bgcolor='rgba(26, 29, 28, 0.8)',
                bordercolor=label['color'],
                borderwidth=1,
                borderpad=4,
                xanchor='center',
                yanchor='bottom'
            )

    # Update step-up information in title if applicable
    title_text = 'Expected Annual Returns'
    if step_up_months and step_up_percent:
        title_text += f' (with {step_up_percent}% step-up every {step_up_months} months)'

    fig.update_layout(
        title=dict(
            text=title_text,
            font=dict(size=24, color='#ffffff')
        ),
        xaxis_title=dict(text='Time Period', font=dict(color='#ffffff')),
        yaxis_title=dict(text='Portfolio Value', font=dict(color='#ffffff')),
        template='plotly_dark',
        showlegend=True,
        yaxis=dict(
            showgrid=False,
            tickfont=dict(color='#ffffff'),
            tickmode='array',
            tickvals=tick_values,
            ticktext=[format_indian_number_axis(val) for val in tick_values],
        ),
        plot_bgcolor='#090C09',
        paper_bgcolor='#090C09',
        xaxis=dict(
            showgrid=False,
            tickfont=dict(color='#ffffff'),
            tickmode='array',
            tickvals=list(range(1, years + 1)),
            ticktext=[f'Year {i}' for i in range(1, years + 1)],
        ),
        legend=dict(
            bgcolor='rgba(26, 29, 28, 0.5)',
            bordercolor='#2d3131',
            borderwidth=1,
            font=dict(
                family='Arial',
                size=12,
                color='#ffffff'
            ),
            yanchor='top',
            y=0.99,
            xanchor='left',
            x=0.01
        ),
        margin=dict(t=60, l=100, r=100, b=60),
        hovermode='x unified'
    )

    return fig.to_json()

# Function to create step-up comparison chart
# Function to create step-up comparison chart
def create_step_up_comparison_chart_black(initial_amount, monthly_investment, return_rate, years,
                                  step_up_months, step_up_percent):
    """
    Creates a chart comparing portfolio growth with and without step-up investments
    with added volatility and improved label positioning
    """
    # Calculate portfolio without step-up
    results_without_stepup, _, _, _, _, _ = calculate_portfolio_plan(
        initial_amount=initial_amount,
        return_rate=return_rate,
        monthly_withdrawal=0,
        monthly_investment=monthly_investment,
        years=years
    )

    # Calculate portfolio with step-up
    results_with_stepup, _, _, _, _, _ = calculate_portfolio_plan(
        initial_amount=initial_amount,
        return_rate=return_rate,
        monthly_withdrawal=0,
        monthly_investment=monthly_investment,
        years=years,
        step_up_months=step_up_months,
        step_up_percent=step_up_percent
    )

    # Extract data for plotting
    years_list = list(range(1, years + 1))
    balance_without_stepup = [r.end_balance for r in results_without_stepup]
    balance_with_stepup = [r.end_balance for r in results_with_stepup]

    # Create figure
    fig = go.Figure()

    # Configuration for scenarios - Modified order to place "With Step-Up" first for top label placement
    scenarios = {
        'With Step-Up': {
            'yearly_values': balance_with_stepup,
            'color': '#4CAF50'
        },
        'Without Step-Up': {
            'yearly_values': balance_without_stepup,
            'color': '#2196F3'
        }
    }

    max_values = []
    all_labels = []

    # Determine which years to label based on total years
    years_to_label = determine_years_to_label(years)

    # Add traces with volatility for each scenario
    for idx, (scenario_name, scenario_data) in enumerate(scenarios.items()):
        yearly_values = scenario_data['yearly_values']
        color = scenario_data['color']

        # Add volatility while maintaining the correct year-end values
        monthly_values, yearly_point_values = add_monthly_volatility(yearly_values, base_volatility=0.15)

        total_months = len(monthly_values)
        months = np.linspace(1, years, total_months)

        # Add the main line trace with volatility
        fig.add_trace(go.Scatter(
            x=months,
            y=monthly_values,
            name=scenario_name,
            mode='lines',
            line=dict(width=2, color=color),
            hovertemplate='%{x:.1f} Years<br>Balance: ₹%{y:,.0f}<extra></extra>'
        ))

        # Add year markers directly on the line
        fig.add_trace(go.Scatter(
            x=years_list,
            y=yearly_point_values,
            mode='markers',
            marker=dict(
                size=6,
                symbol='circle',
                color=color,
                line=dict(color='#090C09', width=1)
            ),
            showlegend=False,
            hoverinfo='skip'
        ))

        # Collect label information for placement
        for year_idx, (year, value) in enumerate(zip(years_list, yearly_point_values)):
            if year in years_to_label:
                all_labels.append({
                    'year': year,
                    'value': value,
                    'color': color,
                    'text': f'{format_indian_number(value)}',
                    'order_priority': len(scenarios) - 1 - idx
                })

        max_values.extend(monthly_values)

    # Calculate maximum value for setting chart scale
    overall_max = max(max_values) * 1.2

    # Calculate tick values
    tick_count = 6
    tick_values = np.linspace(0, overall_max, tick_count)

    # Sort labels by year and priority for proper positioning
    all_labels.sort(key=lambda x: (x['year'], -x['order_priority']))

    # Label positioning logic
    label_height = overall_max * 0.07
    years_with_labels = set(label['year'] for label in all_labels)

    for year in years_with_labels:
        year_labels = [label for label in all_labels if label['year'] == year]
        max_value_at_year = max((label['value'] for label in year_labels), default=0)
        base_position = max_value_at_year + (label_height * 3.5)

        for idx, label in enumerate(reversed(year_labels)):
            fig.add_annotation(
                x=label['year'],
                y=base_position + (idx * label_height),
                text=label['text'],
                showarrow=False,
                font=dict(family='Arial', size=15, color=label['color']),
                bgcolor='rgba(26, 29, 28, 0.8)',
                bordercolor=label['color'],
                borderwidth=1,
                borderpad=4,
                xanchor='center',
                yanchor='bottom'
            )

    # Update layout
    fig.update_layout(
        title=dict(
            text=f"Impact of Step-Up Investments ({step_up_percent}% every {step_up_months} months)",
            font=dict(size=24, color='#ffffff'),
            y=0.95,
            x=0.5,
            xanchor='center',
            yanchor='top'
        ),
        template='plotly_dark',
        paper_bgcolor='#090C09',
        plot_bgcolor='#090C09',
        font=dict(color='#e0e0e0', size=14),
        xaxis=dict(
            title=dict(text="Year", font=dict(color='#ffffff')),
            showgrid=False,
            tickfont=dict(color='#ffffff')),
        yaxis=dict(
            title=dict(text="Portfolio Value", font=dict(color='#ffffff')),
            showgrid=False,
            tickfont=dict(color='#ffffff'),
            tickmode='array',
            tickvals=tick_values,
            ticktext=[format_indian_number_axis(val) for val in tick_values]
        ),
        legend=dict(
            bgcolor='rgba(26, 29, 28, 0.8)',
            bordercolor='#2d3131',
            borderwidth=1,
            font=dict(family='Arial', size=12, color='#ffffff'),
            y=1.1,
            x=0.5,
            xanchor='center',
            orientation='h'
        ),
        margin=dict(t=120, l=100, r=100, b=80),
        hovermode='x unified'
    )

    return fig.to_json()

# Function to create step-up investment amount chart
def create_step_up_investment_amount_chart_black(monthly_investment, years, step_up_months, step_up_percent):
    months = list(range(1, years * 12 + 1))
    investment_amounts = []

    current_investment = monthly_investment
    for month in months:
        if month > 1 and (month - 1) % step_up_months == 0:
            current_investment *= (1 + step_up_percent / 100)
        investment_amounts.append(current_investment)

    # Step-up points
    step_up_points_x = []
    step_up_points_y = []

    for month in months:
        if month > 1 and (month - 1) % step_up_months == 0:
            step_up_points_x.append(month)
            step_up_points_y.append(investment_amounts[month - 1])

    # Year markers
    year_marks = [yr * 12 for yr in range(1, years + 1)]

    fig = go.Figure()

    # Main line
    fig.add_trace(
        go.Scatter(
            x=months,
            y=investment_amounts,
            mode='lines',
            line=dict(width=2, color='#4CAF50'),
            name='Monthly Investment',
            hovertemplate='Month %{x}<br>Amount: ₹%{text}<extra></extra>',
            text=[f'{format_indian_number(val)}' for val in investment_amounts]
        )
    )

    # Step-up points
    fig.add_trace(
        go.Scatter(
            x=step_up_points_x,
            y=step_up_points_y,
            mode='markers',
            marker=dict(size=8, color='#FF9E3D', line=dict(width=1, color='#090C09')),
            name='Step-Up Points',
            hovertemplate='Month %{x}<br>New Amount: ₹%{text}<extra></extra>',
            text=[f'{format_indian_number(val)}' for val in step_up_points_y]
        )
    )

    # Annotations above step-up points
    for x, y in zip(step_up_points_x, step_up_points_y):
        fig.add_annotation(
            x=x,
            y=y,
            text=f"{format_indian_number(y)}",
            showarrow=False,
            font=dict(family='Arial', size=12, color='#FF9E3D'),
            bgcolor='rgba(26, 29, 28, 0.8)',
            bordercolor='#FF9E3D',
            borderwidth=1,
            borderpad=4,
            xanchor='center',
            yanchor='bottom'
        )

    # Y-axis ticks
    max_value = max(investment_amounts) * 1.2
    tick_values = np.linspace(0, max_value, 6)

    fig.update_layout(
        title=dict(
            text="Monthly Investment Amount Over Time with Step-Up",
            font=dict(size=24, color='#ffffff'),
            y=0.95,
            x=0.5,
            xanchor='center',
            yanchor='top'
        ),
        template='plotly_dark',
        paper_bgcolor='#090C09',
        plot_bgcolor='#090C09',
        font=dict(color='#e0e0e0', size=14),
        xaxis=dict(
            title=dict(text="Month", font=dict(color='#ffffff')),
            showgrid=False,
            tickfont=dict(color='#ffffff'),
            tickmode='array',
            tickvals=year_marks,
            ticktext=[f'Year {month//12}' for month in year_marks]
        ),
        yaxis=dict(
            title=dict(text="Monthly Investment Amount", font=dict(color='#ffffff')),
            showgrid=False,
            tickfont=dict(color='#ffffff'),
            tickmode='array',
            tickvals=tick_values,
            ticktext=[format_indian_number_axis(val) for val in tick_values]
        ),
        legend=dict(
            bgcolor='rgba(26, 29, 28, 0.8)',
            bordercolor='#2d3131',
            borderwidth=1,
            font=dict(family='Arial', size=12, color='#ffffff'),
            y=0.99,
            x=0.01,
            xanchor='left',
            yanchor='top'
        ),
        margin=dict(t=60, l=100, r=100, b=60),
        hovermode='x unified'
    )

    # Info box
    fig.add_annotation(
        x=0.5,
        y=0.98,
        xref='paper',
        yref='paper',
        text=f"Investment increases<br>by {step_up_percent}% every<br>{step_up_months} months",
        showarrow=False,
        font=dict(family='Arial', size=14, color='#ffffff'),
        bgcolor='rgba(26, 29, 28, 0.8)',
        bordercolor='#FF9E3D',
        borderwidth=1,
        borderpad=4,
        xanchor='center',
        yanchor='top'
    )

    return fig.to_json()

# Function to create cumulative investment comparison chart
def create_cumulative_investment_comparison_chart_black(monthly_investment, years, step_up_months, step_up_percent):
    """
    Creates a chart comparing cumulative investments with and without step-up
    - Info box more centered
    - Added data labels for difference values
    - Fixed last year label visibility
    """
    # Calculate monthly data points
    months = list(range(1, years * 12 + 1))
    cum_investment_without_stepup = [monthly_investment * month for month in months]

    # Calculate cumulative investment with step-up
    cum_investment_with_stepup = []
    current_investment = monthly_investment
    total_investment = 0

    for month in months:
        if month > 1 and (month - 1) % step_up_months == 0:
            current_investment *= (1 + step_up_percent/100)
        total_investment += current_investment
        cum_investment_with_stepup.append(total_investment)

    # Calculate the difference
    investment_difference = [with_step - without_step
                            for with_step, without_step
                            in zip(cum_investment_with_stepup, cum_investment_without_stepup)]

    # Create figure
    fig = go.Figure()

    # Add without step-up line
    fig.add_trace(
        go.Scatter(
            x=months,
            y=cum_investment_without_stepup,
            mode='lines',
            line=dict(width=2, color='#2196F3'),
            name='Without Step-Up',
            hovertemplate='Month %{x}<br>Total: %{text}<extra></extra>',
            text=[f'{format_indian_number(val)}' for val in cum_investment_without_stepup]
        )
    )

    # Add with step-up line
    fig.add_trace(
        go.Scatter(
            x=months,
            y=cum_investment_with_stepup,
            mode='lines',
            line=dict(width=2, color='#4CAF50'),
            name='With Step-Up',
            hovertemplate='Month %{x}<br>Total: %{text}<extra></extra>',
            text=[f'{format_indian_number(val)}' for val in cum_investment_with_stepup]
        )
    )

    # Add difference area
    fig.add_trace(
        go.Scatter(
            x=months,
            y=investment_difference,
            mode='none',
            fill='tozeroy',
            fillcolor='rgba(255, 158, 61, 0.3)',
            name='Additional Investment',
            hovertemplate='Month %{x}<br>Difference: %{text}<extra></extra>',
            text=[f'{format_indian_number(val)}' for val in investment_difference]
        )
    )

    # Calculate year markers for annotations and x-axis
    year_marks = [yr * 12 for yr in range(1, years + 1)]

    # Add annotations for all years including the last year
    for month in year_marks:
        if month <= len(months):
            month_index = month - 1

            # Label without step-up
            fig.add_annotation(
                x=month,
                y=cum_investment_without_stepup[month_index],
                text=f"{format_indian_number(cum_investment_without_stepup[month_index])}",
                showarrow=False,
                font=dict(family='Arial', size=15, color='#2196F3'),
                bgcolor='rgba(26, 29, 28, 0.8)',
                bordercolor='#2196F3',
                borderwidth=1,
                borderpad=4,
                xanchor='center',
                yanchor='bottom'
            )

            # Label with step-up
            fig.add_annotation(
                x=month,
                y=cum_investment_with_stepup[month_index],
                text=f"{format_indian_number(cum_investment_with_stepup[month_index])}",
                showarrow=False,
                font=dict(family='Arial', size=15, color='#4CAF50'),
                bgcolor='rgba(26, 29, 28, 0.8)',
                bordercolor='#4CAF50',
                borderwidth=1,
                borderpad=4,
                xanchor='center',
                yanchor='bottom'
            )

            # Add difference label
            fig.add_annotation(
                x=month,
                y=investment_difference[month_index] / 2,  # Position in middle of difference
                text=f"{format_indian_number(investment_difference[month_index])}",
                showarrow=False,
                font=dict(family='Arial', size=14, color='#FF9E3D'),
                bgcolor='rgba(26, 29, 28, 0.8)',
                bordercolor='#FF9E3D',
                borderwidth=1,
                borderpad=4,
                xanchor='center',
                yanchor='middle'
            )

    # Calculate tick values, ensure max value is high enough to show all labels
    max_value = max(cum_investment_with_stepup) * 1.3  # Increased to 1.3 for better visibility of last label
    tick_count = 6
    tick_values = np.linspace(0, max_value, tick_count)

    # Update layout
    fig.update_layout(
        title=dict(
            text="Cumulative Investment Comparison",
            font=dict(size=24, color='#ffffff'),
            y=0.95,
            x=0.5,
            xanchor='center',
            yanchor='top'
        ),
        template='plotly_dark',
        paper_bgcolor='#090C09',
        plot_bgcolor='#090C09',
        font=dict(color='#e0e0e0', size=14),
        xaxis=dict(
            title=dict(text="Month", font=dict(color='#ffffff')),
            showgrid=False,
            tickfont=dict(color='#ffffff'),
            tickmode='array',
            tickvals=year_marks,
            ticktext=[f'Year {month//12}' for month in year_marks]
        ),
        yaxis=dict(
            title=dict(text="Cumulative Investment", font=dict(color='#ffffff')),
            showgrid=False,
            tickfont=dict(color='#ffffff'),
            tickmode='array',
            tickvals=tick_values,
            ticktext=[format_indian_number_axis(val) for val in tick_values],
            range=[0, max_value]  # Ensure y-axis range accommodates all labels
        ),
        legend=dict(
            bgcolor='rgba(26, 29, 28, 0.8)',
            bordercolor='#2d3131',
            borderwidth=1,
            font=dict(family='Arial', size=12, color='#ffffff'),
            y=0.99,
            x=0.01,
            xanchor='left',
            yanchor='top'
        ),
        margin=dict(t=60, l=100, r=100, b=60),
        hovermode='x unified'
    )

    # Add final savings calculation - centered more
    final_difference = investment_difference[-1]
    percentage_more = (final_difference / cum_investment_without_stepup[-1]) * 100

    fig.add_annotation(
        x=0.5,  # Center horizontally
        y=0.98,
        xref='paper',
        yref='paper',
        text=f"Final additional investment:<br>₹{format_indian_number(final_difference)}<br>({percentage_more:.1f}% more)",
        showarrow=False,
        font=dict(family='Arial', size=14, color='#ffffff'),
        bgcolor='rgba(26, 29, 28, 0.8)',
        bordercolor='#FF9E3D',
        borderwidth=1,
        borderpad=4,
        xanchor='center',  # Center alignment
        yanchor='top'
    )

    return fig.to_json()

def withdrawal_create_monthly_investment_impact_chart_black(monthly_investment, years_to_goal, expected_cagr):
    if monthly_investment == 0:
        amounts = [30000, 25000, 20000, 15000, 10000]  # Ordered from highest to lowest
        colors = {
            30000: '#BA68C8',
            25000: '#2196F3',
            20000: '#4CAF50',
            15000: '#FF9E3D',
            10000: '#FF4B4B'
        }
    else:
        variations = [1.5, 1.25, 1, 0.75, 0.5]
        amounts = [monthly_investment * variation for variation in variations]
        colors = {
            monthly_investment * 1.5: '#BA68C8',
            monthly_investment * 1.25: '#2196F3',
            monthly_investment * 1.0: '#4CAF50',
            monthly_investment * 0.75: '#FF9E3D',
            monthly_investment * 0.5: '#FF4B4B'
        }

    fig = go.Figure()
    max_values = []
    all_labels = []

    # Determine which years to show labels for based on the pattern
    years_to_label = determine_years_to_label(years_to_goal)

    for idx, current_monthly in enumerate(amounts):
        # Correct initialization to 0
        balance = 0  # Fixed: Start with 0 initial balance
        yearly_targets = [balance]  # Initial value at year 0

        for year in range(years_to_goal):
            for _ in range(12):
                balance += current_monthly
                balance *= (1 + expected_cagr/100/12)
            yearly_targets.append(balance)

        # Generate monthly values with volatility
        monthly_values, yearly_point_values = add_monthly_volatility(
            yearly_targets,
            base_volatility=0.12
        )

        # Create x-axis values for monthly data starting from month 1
        total_months = len(monthly_values)
        months = np.linspace(1/12, years_to_goal, total_months)

        # Add the volatile line
        fig.add_trace(go.Scatter(
            x=months,
            y=monthly_values,
            name=format_indian_number(current_monthly) + '/month',
            line=dict(
                color=colors[current_monthly],
                width=2,
                dash='solid'
            ),
            mode='lines',
            hovertemplate='Year %{x:.1f}<br>Balance: ₹%{y:,.0f}<extra></extra>'
        ))

        # Add markers for yearly points starting from year 1
        fig.add_trace(go.Scatter(
            x=list(range(1, years_to_goal + 1)),
            y=yearly_point_values[1:],  # Skip year 0
            mode='markers',
            marker=dict(
                size=8,
                symbol='circle',
                color=colors[current_monthly],
                line=dict(color='#090C09', width=1)
            ),
            showlegend=False,
            hoverinfo='skip'
        ))

        max_values.extend(monthly_values)

        # Add labels only for specified years
        for year_idx, value in enumerate(yearly_point_values[1:], start=1):
            if year_idx in years_to_label:
                all_labels.append({
                    'year': f'Year {year_idx}',
                    'value': value,
                    'color': colors[current_monthly],
                    'text': f'{format_indian_number(value)}',
                    'order_priority': idx
                })

    overall_max = max(max_values)

    # Calculate tick values
    tick_count = 6
    tick_values = np.linspace(0, overall_max, tick_count)

    all_labels.sort(key=lambda x: (x['year'], -x['order_priority']))

    # Label positioning
    label_height = overall_max * 0.12
    years_with_labels = set(label['year'] for label in all_labels)

    for year in years_with_labels:
        year_labels = [label for label in all_labels if label['year'] == year]
        max_value_at_year = max((label['value'] for label in year_labels), default=0)
        base_position = max_value_at_year + (label_height * 2.5)

        for idx, label in enumerate(year_labels):
            fig.add_annotation(
                x=int(year.split()[-1]),
                y=base_position + (idx * label_height),
                text=label['text'],
                showarrow=False,
                font=dict(
                    family='Arial',
                    size=15,
                    color=label['color']
                ),
                bgcolor='rgba(26, 29, 28, 0.8)',
                bordercolor=label['color'],
                borderwidth=1,
                borderpad=4,
                xanchor='center',
                yanchor='bottom'
            )

    max_investment_balance = max(yearly_point_values[-1] for _, yearly_point_values in
                               [add_monthly_volatility(
                                   [sum([amt * (1 + expected_cagr/100/12)**(m) for m in range(y*12)])
                                    for y in range(1, years_to_goal + 1)
                                   ], 0.12)
                                for amt in amounts])
    min_investment_balance = min(yearly_point_values[-1] for _, yearly_point_values in
                               [add_monthly_volatility(
                                   [sum([amt * (1 + expected_cagr/100/12)**(m) for m in range(y*12)])
                                    for y in range(1, years_to_goal + 1)
                                   ], 0.12)
                                for amt in amounts])
    max_diff = max_investment_balance - min_investment_balance

    fig.update_layout(
        title=dict(
            text='Impact of Different Monthly Investment Amounts',
            font=dict(size=24, color='#ffffff')
        ),
        xaxis_title=dict(text='Time Period', font=dict(color='#ffffff')),
        yaxis_title=dict(text='Portfolio Value', font=dict(color='#ffffff')),
        template='plotly_dark',
        showlegend=True,
        yaxis=dict(
            showgrid=False,
            tickfont=dict(color='#ffffff'),
            tickmode='array',
            tickvals=tick_values,
            ticktext=[format_indian_number_axis(val) for val in tick_values]
        ),
        plot_bgcolor='#090C09',
        paper_bgcolor='#090C09',
        xaxis=dict(
            showgrid=False,
            tickfont=dict(color='#ffffff'),
            tickmode='array',
            tickvals=list(range(1, years_to_goal + 1)),  # Start from 1
            ticktext=[f'Year {i}' for i in range(1, years_to_goal + 1)]  # Start from 1
        ),
        legend=dict(
            bgcolor='rgba(26, 29, 28, 0.5)',
            bordercolor='#2d3131',
            borderwidth=1,
            font=dict(
                family='Arial',
                size=12,
                color='#ffffff'
            ),
            yanchor='top',
            y=0.99,
            xanchor='left',
            x=0.01
        ),
        margin=dict(t=60, l=100, r=100, b=60),
        hovermode='x unified'
    )

    fig.add_annotation(
        text=f'Difference between highest and lowest investment:<br>₹{format_indian_number(max_diff)}',
        xref="paper", yref="paper",
        x=0.60, y=0.98,
        showarrow=False,
        font=dict(
            family='Arial',
            size=12,
            color='#ffffff'
        ),
        bgcolor='rgba(26, 29, 28, 0.8)',
        bordercolor='#2d3131',
        borderwidth=1,
        align='left',
        xanchor='right',
        yanchor='top'
    )

    return fig.to_json()

def create_inflation_comparison_chart_black(results, inflation_rate):
    """
    Creates a chart comparing regular investment growth with inflation-adjusted growth
    with added volatility and data labels similar to step_up_comparison_chart
    """
    # Extract data for plotting
    years_list = [r.year for r in results]
    regular_balance = [r.end_balance for r in results]
    inflation_adjusted = [calculate_inflation_adjusted_value(r.end_balance, r.year, inflation_rate)
                          for r in results]

    # Create figure
    fig = go.Figure()

    # Configuration for scenarios
    scenarios = {
        'Investment Growth': {
            'yearly_values': regular_balance,
            'color': '#4CAF50'
        },
        'Inflation-Adjusted Growth': {
            'yearly_values': inflation_adjusted,
            'color': '#FF9800'
        }
    }

    max_values = []
    all_labels = []

    # Determine which years to label based on total years
    years = len(years_list)
    years_to_label = determine_years_to_label(years)

    # Add traces with volatility for each scenario
    for idx, (scenario_name, scenario_data) in enumerate(scenarios.items()):
        yearly_values = scenario_data['yearly_values']
        color = scenario_data['color']

        # Add volatility while maintaining the correct year-end values
        monthly_values, yearly_point_values = add_monthly_volatility(yearly_values, base_volatility=0.15)

        total_months = len(monthly_values)
        months = np.linspace(1, years, total_months)

        # Add the main line trace with volatility
        fig.add_trace(go.Scatter(
            x=months,
            y=monthly_values,
            name=scenario_name,
            mode='lines',
            line=dict(width=2, color=color),
            hovertemplate='%{x:.1f} Years<br>Balance: ₹%{y:,.0f}<extra></extra>'
        ))

        # Add year markers directly on the line
        fig.add_trace(go.Scatter(
            x=years_list,
            y=yearly_point_values,
            mode='markers',
            marker=dict(
                size=6,
                symbol='circle',
                color=color,
                line=dict(color='#090C09', width=1)
            ),
            showlegend=False,
            hoverinfo='skip'
        ))

        # Collect label information for placement
        for year_idx, (year, value) in enumerate(zip(years_list, yearly_point_values)):
            if year in years_to_label:
                all_labels.append({
                    'year': year,
                    'value': value,
                    'color': color,
                    'text': f'{format_indian_number(value)}',
                    'order_priority': len(scenarios) - 1 - idx
                })

        max_values.extend(monthly_values)

    # Calculate maximum value for setting chart scale
    overall_max = max(max_values) * 1.2

    # Calculate tick values
    tick_count = 6
    tick_values = np.linspace(0, overall_max, tick_count)

    # Sort labels by year and priority for proper positioning
    all_labels.sort(key=lambda x: (x['year'], -x['order_priority']))

    # Label positioning logic
    label_height = overall_max * 0.07
    years_with_labels = set(label['year'] for label in all_labels)

    for year in years_with_labels:
        year_labels = [label for label in all_labels if label['year'] == year]
        max_value_at_year = max((label['value'] for label in year_labels), default=0)
        base_position = max_value_at_year + (label_height * 3.5)

        for idx, label in enumerate(reversed(year_labels)):
            fig.add_annotation(
                x=label['year'],
                y=base_position + (idx * label_height),
                text=label['text'],
                showarrow=False,
                font=dict(family='Arial', size=15, color=label['color']),
                bgcolor='rgba(26, 29, 28, 0.8)',
                bordercolor=label['color'],
                borderwidth=1,
                borderpad=4,
                xanchor='center',
                yanchor='bottom'
            )

    # Update layout
    fig.update_layout(
        title=dict(
            text=f"Investment Growth vs. Inflation-Adjusted Growth ({inflation_rate}% inflation)",
            font=dict(size=24, color='#ffffff'),
            y=0.95,
            x=0.5,
            xanchor='center',
            yanchor='top'
        ),
        template='plotly_dark',
        paper_bgcolor='#090C09',
        plot_bgcolor='#090C09',
        font=dict(color='#e0e0e0', size=14),
        xaxis=dict(
            title=dict(text="Year", font=dict(color='#ffffff')),
            showgrid=False,
            tickfont=dict(color='#ffffff')),
        yaxis=dict(
            title=dict(text="Portfolio Value", font=dict(color='#ffffff')),
            showgrid=False,
            tickfont=dict(color='#ffffff'),
            tickmode='array',
            tickvals=tick_values,
            ticktext=[format_indian_number_axis(val) for val in tick_values]
        ),
        legend=dict(
            bgcolor='rgba(26, 29, 28, 0.8)',
            bordercolor='#2d3131',
            borderwidth=1,
            font=dict(family='Arial', size=12, color='#ffffff'),
            y=1.1,
            x=0.5,
            xanchor='center',
            orientation='h'
        ),
        margin=dict(t=120, l=100, r=100, b=80),
        hovermode='x unified'
    )

    return fig.to_json()

def create_balance_chart_black(results: List[PortfolioResult]) -> str:
    """Create a line chart showing portfolio balance trajectory with dips in second year and every third year."""
    initial_value = results[0].start_balance
    final_value = results[-1].end_balance
    years = len(results)

    # Generate base yearly values with dips
    yearly_base = [initial_value]
    prev_value = initial_value

    for i in range(1, years - 1):  # Exclude final year from the loop
        progress = i / (years - 1)
        target = initial_value + (final_value - initial_value) * progress

        if i == 1:  # Second year (special case)
            variation = prev_value * 0.10  # 10% drop for second year
            new_value = prev_value - variation
        elif i % 3 == 0:  # Every third year after that (dips)
            variation = prev_value * 0.12  # 12% variation for periodic dips
            new_value = prev_value - variation
        else:  # Other years (rises)
            new_value = target + target * 0.03  # Slightly above target line

        yearly_base.append(new_value)
        prev_value = new_value

    # Force final value
    yearly_base.append(final_value)

    # Generate monthly values and exact yearly points
    monthly_values, yearly_point_values = add_monthly_volatility(yearly_base)

    # Create x-values for monthly data
    total_months = len(monthly_values)
    months = np.linspace(1, years, total_months)

    fig = go.Figure()

    # Add monthly volatile line
    fig.add_trace(go.Scatter(
        x=months,
        y=monthly_values,
        name='Portfolio Balance',
        mode='lines',
        line=dict(color='rgba(76, 175, 80, 0.8)', width=2)
    ))

    # Add yearly markers
    fig.add_trace(go.Scatter(
        x=list(range(1, years + 1)),
        y=yearly_point_values,
        mode='markers+text',
        text=[format_indian_number(val) for val in yearly_point_values],
        textposition='top center',
        marker=dict(size=8, color='rgba(76, 175, 80, 0.8)'),
        showlegend=False
    ))

    y_max = max(monthly_values) * 1.1
    y_min = min(monthly_values) * 0.9
    tick_count = 6
    tick_values = np.linspace(y_min, y_max, tick_count)

    fig.update_layout(
        title={
            'text': 'Portfolio Growth Trajectory',
            'y': 0.95,
            'x': 0.5,
            'xanchor': 'center',
            'yanchor': 'top',
            'font': dict(size=24)
        },
        xaxis=dict(
            title='Year',
            showgrid=False,
            tickmode='linear',
            dtick=1,
            range=[0.5, years + 0.5]
        ),
        yaxis=dict(
            title='Balance',
            showgrid=False,
            range=[y_min, y_max],
            tickmode='array',
            tickvals=tick_values,
            ticktext=[format_indian_number(val) for val in tick_values]
        ),
        template='plotly_white',
        paper_bgcolor='#090C09',
        plot_bgcolor='#090C09',
        font=dict(color='#e0e0e0', size=14),
        showlegend=False,
        margin=dict(t=100, l=100, r=100, b=80)
    )

    return fig.to_json()

def create_cumulative_returns_chart_black(results: List[PortfolioResult]) -> str:
    """Create a line chart showing cumulative returns over time with periodic dips"""
    years = [r.year for r in results]
    returns = [r.returns for r in results]
    base_cum_returns = np.cumsum(returns)

    # Modify cumulative returns to include dips
    modified_cum_returns = [base_cum_returns[0]]  # Start with first value
    prev_value = base_cum_returns[0]

    for i in range(1, len(base_cum_returns) - 1):
        target = base_cum_returns[i]

        if i == 1:  # Second year dip
            new_value = prev_value - (prev_value * 0.10)  # 10% drop
        elif i % 3 == 0:  # Every third year dip
            new_value = prev_value - (prev_value * 0.12)  # 12% drop
        else:
            # Move towards target with slight buffer
            progress = i / (len(base_cum_returns) - 1)
            new_value = target + (target * 0.03)  # 3% buffer

        modified_cum_returns.append(new_value)
        prev_value = new_value

    # Ensure final value matches original
    modified_cum_returns.append(base_cum_returns[-1])

    # Generate monthly values with volatility
    monthly_values, yearly_point_values = add_monthly_volatility(modified_cum_returns)

    # Create x-values for monthly data
    total_months = len(monthly_values)
    months = np.linspace(min(years), max(years), total_months)

    fig = go.Figure()

    # Add the volatile monthly line
    fig.add_trace(
        go.Scatter(
            x=months,
            y=monthly_values,
            name='Cumulative Returns',
            mode='lines',
            line=dict(color='rgba(52, 152, 219, 0.8)', width=2),
            fill='tozeroy',
            fillcolor='rgba(52, 152, 219, 0.2)'
        )
    )

    # Add yearly markers with values
    fig.add_trace(
        go.Scatter(
            x=years,
            y=yearly_point_values,
            mode='markers+text',
            text=[format_indian_number(val) for val in yearly_point_values],
            textposition='top center',
            marker=dict(size=8, color='rgba(52, 152, 219, 1)'),
            showlegend=False
        )
    )

    # Calculate y-axis ranges and ticks
    max_val = max(monthly_values)
    y_min = min(monthly_values) * 0.9
    y_max = max_val * 1.15

    # Calculate tick values
    tick_count = 6
    tick_values = np.linspace(y_min, y_max, tick_count)

    fig.update_layout(
        height=400,
        title={
            'text': 'Cumulative Returns Over Time',
            'y': 0.95,
            'x': 0.5,
            'xanchor': 'center',
            'yanchor': 'top',
            'font': dict(size=24)
        },
        template='plotly_white',
        paper_bgcolor='#090C09',
        plot_bgcolor='#090C09',
        font=dict(color='#e0e0e0', size=14),
        showlegend=False,
        margin=dict(t=120, l=100, r=100, b=80)
    )

    fig.update_xaxes(
        title='Year',
        showgrid=False,
        tickmode='linear',
        dtick=1,
        range=[min(years) - 0.5, max(years) + 0.5]
    )

    fig.update_yaxes(
        title='Cumulative Returns',
        showgrid=False,
        range=[y_min, y_max],
        tickmode='array',
        tickvals=tick_values,
        ticktext=[format_indian_number_axis(val) for val in tick_values]
    )

    return fig.to_json()

def create_tax_comparison_chart_black(initial_amount, years, tax_type, income_slab, return_rate,
                               monthly_investment, monthly_withdrawal, inflation_rate=None,
                               step_up_months=None, step_up_percent=None):
    # Get accurate portfolio plan WITH WITHDRAWALS AND STEP-UPS
    results, total_withdrawals, total_investments, _, _, inflation_adjusted_values = calculate_portfolio_plan(
        initial_amount=initial_amount,
        return_rate=return_rate,
        monthly_withdrawal=monthly_withdrawal,
        monthly_investment=monthly_investment,
        years=years,
        step_up_months=step_up_months,
        step_up_percent=step_up_percent,
        inflation_rate=inflation_rate
    )

    # Calculate cumulative gains MATCHING CARD CALCULATION
    cumulative_gains_no_tax = []
    cumulative_gains_with_tax = []

    for idx, r in enumerate(results):
        # Get the total invested amount up to this year with possible step-ups
        if step_up_months and step_up_percent:
            # Calculate total investment with step-ups for this specific year
            year_investment = initial_amount
            current_monthly = monthly_investment

            for y in range(1, r.year + 1):
                if y > 1:
                    step_ups_applied = ((y-1) * 12) // step_up_months
                    if step_ups_applied > 0:
                        current_monthly = monthly_investment * (1 + step_up_percent/100)**step_ups_applied

                if y < r.year:
                    # For previous years, add the full year's investment
                    year_investment += current_monthly * 12
                else:
                    # For the current year, use the investment amount in the result
                    year_investment += r.investment
        else:
            # Without step-ups, use the original calculation
            year_investment = initial_amount + (r.investment * r.year)

        # Use inflation-adjusted values if available
        if inflation_rate and inflation_adjusted_values and idx < len(inflation_adjusted_values.get('yearly_balances', [])):
            end_balance = inflation_adjusted_values['yearly_balances'][idx]
            year_investment = calculate_inflation_adjusted_value(
                year_investment, r.year, inflation_rate
            )
        else:
            end_balance = r.end_balance

        # Calculate gain: end_balance - total invested
        gain = end_balance - year_investment
        cumulative_gains_no_tax.append(gain)

        if tax_type:
            gain_after_tax, _ = calculate_tax(gain, tax_type, income_slab)
            cumulative_gains_with_tax.append(gain_after_tax)
        else:
            cumulative_gains_with_tax.append(gain)

    years_list = [r.year for r in results]

    fig = go.Figure()

    fig.add_trace(go.Scatter(
        x=years_list,
        y=cumulative_gains_no_tax,
        name='Cumulative Gains Without Tax',
        line=dict(color='#4CAF50', width=3),
        mode='lines+markers+text',
        text=[format_indian_number(val) for val in cumulative_gains_no_tax],
        textposition="top center",
        textfont=dict(color='#4CAF50')
    ))

    if tax_type:
        fig.add_trace(go.Scatter(
            x=years_list,
            y=cumulative_gains_with_tax,
            name='Cumulative Gains With Tax',
            line=dict(color='#FF4B4B', width=3, dash='dot'),
            mode='lines+markers+text',
            text=[format_indian_number(val) for val in cumulative_gains_with_tax],
            textposition="bottom center",
            textfont=dict(color='#FF4B4B')
        ))

    tax_impact = cumulative_gains_no_tax[-1] - cumulative_gains_with_tax[-1] if tax_type else 0

    # Update title to include inflation adjustment if applicable
    title_text = f'Cumulative Investment Gains (at {return_rate}% CAGR)'
    if step_up_months and step_up_percent:
        title_text += f' [with {step_up_percent}% step-up every {step_up_months} months]'
    if tax_type:
        title_text += f'<br><sub>Total Tax Impact: {format_indian_number(tax_impact)} over {years} years</sub>'

    fig.update_layout(
        title=title_text,
        template='plotly_dark',
        plot_bgcolor='#090C09',
        paper_bgcolor='#090C09',
        xaxis_title='Years',
        yaxis_title='Cumulative Gains',
        font=dict(color='#e0e0e0'),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="center",
            x=0.5
        ),
        xaxis=dict(showgrid=False, zeroline=False),
        yaxis=dict(showgrid=False, zeroline=False)
    )

    return fig.to_json()

def create_breakdown_chart_black(results) -> str:
    """Create a portfolio breakdown chart showing the flow of money."""
    initial_balance = results[0].start_balance
    total_investments = sum(r.investment for r in results)
    total_withdrawals = sum(r.withdrawal for r in results)
    total_returns = sum(r.returns for r in results)
    final_balance = results[-1].end_balance

    labels = ['Lumsum Investment', 'Total Monthly Investment', 'Investment Returns', 'Total Monthly Withdrawal', 'Approximate Final Balance']
    values = [initial_balance, total_investments, total_returns, -total_withdrawals, final_balance]
    colors = ['#3498db', '#9b59b6', '#27ae60', '#e74c3c', '#2c3e50']

    text_labels = [
        f"{label}<br>{format_indian_number(abs(value))}"
        for label, value in zip(labels, values)
    ]

    fig = go.Figure(data=[go.Pie(
        labels=labels,
        values=[abs(v) for v in values],
        hole=.4,
        marker_colors=colors,
        text=text_labels,
        textposition='outside',
        textinfo='text',
        hoverinfo='label+percent',
        pull=[0.05] * len(labels)
    )])

    fig.update_layout(
        title={
            'text': 'Portfolio Value Breakdown',
            'y': 0.95,
            'x': 0.5,
            'xanchor': 'center',
            'yanchor': 'top',
            'font': dict(size=24)
        },
        template='plotly_white',
        paper_bgcolor='#090C09',
        plot_bgcolor='#090C09',
        font=dict(color='#e0e0e0', size=14),
        showlegend=False,
        margin=dict(t=100, l=80, r=80, b=80),
        annotations=[
            dict(
                text="Portfolio<br>Breakdown",
                x=0.5,
                y=0.5,
                font=dict(size=15),
                showarrow=False
            )
        ]
    )

    return fig.to_json()



def create_breakdown_chart(results) -> str:
    """Create a portfolio breakdown chart showing the flow of money."""
    initial_balance = results[0].start_balance
    total_investments = sum(r.investment for r in results)
    total_withdrawals = sum(r.withdrawal for r in results)
    total_returns = sum(r.returns for r in results)
    final_balance = results[-1].end_balance

    labels = ['Lumsum Investment', 'Total Monthly Investment', 'Investment Returns', 'Total Monthly Withdrawal', 'Approximate Final Balance']
    values = [initial_balance, total_investments, total_returns, -total_withdrawals, final_balance]
    colors = ['#3498db', '#9b59b6', '#27ae60', '#e74c3c', '#2c3e50']

    text_labels = [
        f"{label}<br>{format_indian_number(abs(value))}"
        for label, value in zip(labels, values)
    ]

    fig = go.Figure(data=[go.Pie(
        labels=labels,
        values=[abs(v) for v in values],
        hole=.4,
        marker_colors=colors,
        text=text_labels,
        textposition='outside',
        textinfo='text',
        hoverinfo='label+percent',
        pull=[0.05] * len(labels)
    )])

    fig.update_layout(
        title={
            'text': 'Portfolio Value Breakdown',
            'y': 0.95,
            'x': 0.5,
            'xanchor': 'center',
            'yanchor': 'top',
            'font': dict(size=24, color='#333333')
        },
        template='plotly_white',
        paper_bgcolor='#FFFFFF',
        plot_bgcolor='#FFFFFF',
        font=dict(color='#333333', size=14),
        showlegend=False,
        margin=dict(t=100, l=80, r=80, b=80),
        annotations=[
            dict(
                text="Portfolio<br>Breakdown",
                x=0.5,
                y=0.5,
                font=dict(size=15, color='#333333'),
                showarrow=False
            )
        ]
    )

    return fig.to_json()


def calculate_withdrawal_plan(initial_amount, return_rate, monthly_withdrawal, years):
    results = []
    annual_withdrawal = monthly_withdrawal * 12

    current_balance = initial_amount
    total_withdrawals = 0
    successful_withdrawals = 0

    alerts = []

    for year in range(1, years + 1):
        start_balance = current_balance

        # Calculate annual withdrawal
        withdrawal = min(annual_withdrawal, current_balance)
        withdrawal_success = withdrawal >= annual_withdrawal

        if withdrawal_success:
            successful_withdrawals += 1

        current_balance -= withdrawal
        total_withdrawals += withdrawal

        # Calculate returns
        returns = current_balance * (return_rate / 100)
        current_balance += returns

        results.append(Result(
            year=year,
            start_balance=start_balance,
            withdrawal=withdrawal,
            returns=returns,
            end_balance=current_balance,
            withdrawal_success=withdrawal_success
        ))

    withdrawal_success_rate = (successful_withdrawals / years) * 100

    # Generate alerts based on analysis
    if withdrawal_success_rate < 100:
        alerts.append({
            'type': 'alert-warning',
            'message': f'Warning: The withdrawal plan may not be sustainable. {withdrawal_success_rate:.1f}% of planned withdrawals were fully met.'
        })

    if results[-1].end_balance < initial_amount:
        alerts.append({
            'type': 'alert-warning',
            'message': 'The Approximate Final Balance is less than the initial investment, indicating potential depletion of capital.'
        })

    if withdrawal_success_rate == 100 and results[-1].end_balance >= initial_amount:
        alerts.append({
            'type': 'alert-success',
            'message': 'The withdrawal plan appears sustainable with the current parameters.'
        })

    return results, total_withdrawals, withdrawal_success_rate, alerts

@withdrawal_bp.route('/', methods=['GET', 'POST'])
def index():
    # Authentication check
    if 'username' not in session:
        return redirect(url_for('login'))

    # Get company details
    company_details = get_company_details(session['username'])
    if not company_details:
        # Fallback to default values
        company_details = {
            'name': 'Plan With Robin',
            'email': 'contact@planwithrobin.in',
            'contact': '+91 9665652923',
            'website': 'www.planwithrobin.in',
            'accent_color': [0.00000, 0.44314, 0.73725]
        }

    # Subscription status check (import get_user from app.py)
    try:
        from app import get_user
        user = get_user(session['username'])
        if not user or user['status'] != 1:
            session.clear()
            return redirect(url_for('login'))
    except Exception:
        session.clear()
        return redirect(url_for('login'))
    if request.method == 'POST':
        initial_amount = float(request.form['initial_amount'])
        return_rate = float(request.form['return_rate'])
        monthly_withdrawal = float(request.form['monthly_withdrawal'])
        monthly_investment = float(request.form['monthly_investment'])
        years = int(request.form['years'])
        tax_type = request.form.get('tax_type', None)
        income_slab = request.form.get('income_slab', None)

        # New parameters for step-up and inflation
        step_up_months = request.form.get('step_up_months', type=int) or None
        step_up_percent = request.form.get('step_up_percent', type=float) or None
        inflation_rate = request.form.get('inflation_rate', type=float) or None

        if income_slab:
            income_slab = float(income_slab)

        # Calculate portfolio results with new parameters
        results, total_withdrawals, total_investments, withdrawal_success_rate, alerts, inflation_adjusted_values = calculate_portfolio_plan(
            initial_amount=initial_amount,
            return_rate=return_rate,
            monthly_withdrawal=monthly_withdrawal,
            monthly_investment=monthly_investment,
            years=years,
            step_up_months=step_up_months,
            step_up_percent=step_up_percent,
            inflation_rate=inflation_rate
        )

        # Calculate total gain
        final_balance = results[-1].end_balance
        total_gain = final_balance - initial_amount - total_investments

        # Handle inflation-adjusted values if applicable
        final_balance = results[-1].end_balance
        total_gain = final_balance - initial_amount - total_investments

        # Handle inflation-adjusted values if applicable
        inflation_adjusted_final_balance = None
        inflation_adjusted_gain = None
        inflation_comparison_chart = None
        if inflation_rate and inflation_adjusted_values:
            inflation_adjusted_final_balance = inflation_adjusted_values['inflation_adjusted_final_balance']
            inflation_adjusted_gain = inflation_adjusted_final_balance - initial_amount - total_investments
            inflation_comparison_chart = create_inflation_comparison_chart_black(results, inflation_rate)

        # Tax calculations
        # Use inflation-adjusted gain for tax calculation if available
        taxable_gain = inflation_adjusted_gain if (inflation_rate and inflation_adjusted_values) else total_gain
        gain_after_tax, tax_details = calculate_tax(taxable_gain, tax_type, income_slab)
        total_tax = taxable_gain - gain_after_tax if tax_type else 0

        # Generate tax comparison chart if applicable
        tax_comparison_chart = None
        if tax_type:
            tax_comparison_chart = create_tax_comparison_chart_black(
                initial_amount, years, tax_type, income_slab,
                return_rate, monthly_investment, monthly_withdrawal,
                inflation_rate, step_up_months, step_up_percent
            )

        # Generate step-up analysis charts if applicable
        step_up_comparison_chart = None
        step_up_investment_amount_chart = None
        cumulative_investment_comparison_chart = None
        roi_comparison_chart = None
        if step_up_months and step_up_percent:
            step_up_comparison_chart = create_step_up_comparison_chart_black(
                initial_amount=initial_amount,
                monthly_investment=monthly_investment,
                return_rate=return_rate,
                years=years,
                step_up_months=step_up_months,
                step_up_percent=step_up_percent
            )
            step_up_investment_amount_chart = create_step_up_investment_amount_chart_black(
                monthly_investment=monthly_investment,
                years=years,
                step_up_months=step_up_months,
                step_up_percent=step_up_percent
            )
            cumulative_investment_comparison_chart = create_cumulative_investment_comparison_chart_black(
                monthly_investment=monthly_investment,
                years=years,
                step_up_months=step_up_months,
                step_up_percent=step_up_percent
            )

        # Generate all charts
        balance_chart = create_balance_chart_black(results)
        cash_flow_chart = create_cash_flow_chart_black(results)
        breakdown_chart = create_breakdown_chart_black(results)
        cumulative_returns_chart = create_cumulative_returns_chart_black(results)
        scenario_analysis_chart = withdrawal_create_scenario_analysis_chart_black(
            initial_amount, monthly_investment, monthly_withdrawal,
            years, return_rate, step_up_months, step_up_percent
        )
        monthly_investment_impact_chart = withdrawal_create_monthly_investment_impact_chart_black(
            monthly_investment, years, return_rate
        )

        return render_template_string(
            HTML_TEMPLATE,
            results=results,
            initial_amount=initial_amount,
            monthly_withdrawal=monthly_withdrawal,
            monthly_investment=monthly_investment,
            return_rate=return_rate,
            years=years,
            total_withdrawals=total_withdrawals,
            total_investments=total_investments,
            withdrawal_success_rate=withdrawal_success_rate,
            alerts=alerts,
            tax_comparison_chart=tax_comparison_chart,
            balance_chart=f"Plotly.newPlot('balanceChart', {balance_chart});",
            cash_flow_chart=f"Plotly.newPlot('cashFlowChart', {cash_flow_chart});",
            breakdown_chart=f"Plotly.newPlot('breakdownChart', {breakdown_chart});",
            cumulative_returns_chart=f"Plotly.newPlot('cumulativeReturnsChart', {cumulative_returns_chart});",
            scenario_analysis_chart=f"Plotly.newPlot('scenarioAnalysisChart', {scenario_analysis_chart});",
            monthly_investment_impact_chart=f"Plotly.newPlot('monthlyInvestmentImpactChart', {monthly_investment_impact_chart});",
            format_indian_number=format_indian_number,
            tax_type=tax_type,
            income_slab=income_slab,
            total_gain=total_gain,
            gain_after_tax=gain_after_tax,
            total_tax=total_tax,
            tax_details=json.dumps(tax_details),
            inflation_rate=inflation_rate,
            inflation_adjusted_final_balance=inflation_adjusted_final_balance,
            inflation_adjusted_gain=inflation_adjusted_gain,
            inflation_comparison_chart=f"Plotly.newPlot('inflationComparisonChart', {inflation_comparison_chart});" if inflation_comparison_chart else None,
            step_up_months=step_up_months,
            step_up_percent=step_up_percent,
            step_up_comparison_chart=step_up_comparison_chart,
            step_up_investment_amount_chart=step_up_investment_amount_chart,
            cumulative_investment_comparison_chart=cumulative_investment_comparison_chart,
            company_details=company_details  # Pass company details to template
        )

    return render_template_string(
        HTML_TEMPLATE,
        format_indian_number=format_indian_number,
        company_details=company_details
    )
def format_indian_number_pdf(num: float) -> str:
    """Format number in Indian currency format with crore/lakh notation."""
    abs_num = abs(num)
    if abs_num >= 10000000:
        return f"Rs. {abs_num / 10000000:.2f}Cr"
    elif abs_num >= 100000:
        return f"Rs. {abs_num / 100000:.2f}L"
    return f"Rs. {abs_num:,.0f}"


from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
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

def resource_path(relative_path):
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)


def create_investment_pdf(data, charts, logo_path, results, company_details):
    """
    Generate a professional investment analysis PDF with enhanced styling and layout.
    """
    # Replace hardcoded values with company_details
    company_name = company_details.get('name', 'Plan With Robin')
    company_email = company_details.get('email', 'contact@planwithrobin.in')
    company_contact = company_details.get('contact', '+91 9665652923')
    company_website = company_details.get('website', 'www.planwithrobin.in')
    accent_color = company_details.get('accent_color', [0.00000, 0.44314, 0.73725])

    # Always use logo_pdf for PDF generation
    from withdrawal_logo_helper import get_user_logo_pdf
    from flask import session
    logo_path = get_user_logo_pdf(session.get('username'))

    # Create a BytesIO buffer
    buffer = BytesIO()
    width, height = letter
    c = canvas.Canvas(buffer, pagesize=letter)

    # Professional Color Palette - Updated for white theme
    COLORS = {
        'background': (1, 1, 1),  # Changed to white
        'primary_text': (0, 0, 0),  # Changed to black
        'secondary_text': (0.3, 0.3, 0.4),  # Darkened for visibility on white
        'accent': tuple(accent_color),  # Use the accent color from company details
        'highlight': (0.95, 0.6, 0.2),  # Kept the same
        'footer': (1, 96/255, 98/255),  # Kept the same
        'derrise_color': (1, 96/255, 98/255),  # Kept the same
        'white_background': (1, 1, 1),  # Kept the same
        'black_text': (0, 0, 0),  # Kept the same
        'table_header': (0.2, 0.6, 0.86),  # Lighter blue for table headers
        'table_row_odd': (0.95, 0.95, 0.95),  # Light gray for odd rows
        'table_row_even': (1, 1, 1)  # White for even rows
    }

    def set_background(is_first_page=False):
        """Set page background color to white for all pages."""
        c.setFillColorRGB(*COLORS['white_background'])
        c.rect(0, 0, width, height, fill=1, stroke=0)

    def add_page_header(title, is_first_page=False):
        """Add professional page header with title and logo."""
        c.saveState()
        c.setStrokeColorRGB(*COLORS['accent'])
        c.setFillColorRGB(*COLORS['black_text'])

        c.setLineWidth(2)
        c.line(50, height-80, width-50, height-80)
        c.setFont("Helvetica-Bold", 16)
        c.drawString(50, height-50, title)

        # Add logo on the right side instead of "Plan With Robin" text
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
                # Fallback to "Plan With Robin" text if logo doesn't exist
                c.setFont("Helvetica", 10)
                c.setFillColorRGB(0.4, 0.4, 0.4)
                c.drawString(width-200, height-50, company_name)  # Use company name instead of hardcoded text
                logging.warning("Logo file not found, using company name text fallback in header")

        except Exception as e:
            # Fallback to "Plan With Robin" text if there's any error with the logo
            c.setFont("Helvetica", 10)
            c.setFillColorRGB(0.4, 0.4, 0.4)
            c.drawString(width-200, height-50, company_name)  # Use company name instead of hardcoded text
            logging.error(f"Error adding logo to header: {e}")

        c.restoreState()

    def add_page_footer(is_first_page=False):
        """Add centered footer with Derrise branding."""
        c.saveState()
        c.setFont("Helvetica", 10)
        prefix = "Developed by © 2024 "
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

    # First Page
    set_background(is_first_page=True)

    # Add logo
    img = PILImage.open(logo_path)
    logo_width, logo_height = img.size
    max_logo_width = 250
    scale_factor = max_logo_width / logo_width
    new_logo_width = max_logo_width
    new_logo_height = int(logo_height * scale_factor)
    x_position = (width - new_logo_width) / 2
    c.drawImage(logo_path, x_position, height - 280, width=new_logo_width, height=new_logo_height)

    # Title
    c.setFont("Helvetica-Bold", 48)
    c.setFillColorRGB(*accent_color)
    title_text = "Investment Plan"
    title_width = c.stringWidth(title_text, "Helvetica-Bold", 48)
    c.drawString((width - title_width) / 2, height - 350, title_text)

    # Date
    today_date = datetime.today().strftime("%B %d, %Y")
    c.setFont("Helvetica", 16)
    c.setFillColorRGB(*accent_color)
    date_width = c.stringWidth(today_date, "Helvetica", 16)
    c.drawString((width - date_width) / 2, height - 380, today_date)

    # Function to get max widths for labels and values
    def get_max_widths():
        max_label_width = 0
        max_value_width = 0

        # Check name width
        c.setFont("Helvetica-Bold", 12)
        name_label_width = c.stringWidth("Name:", "Helvetica-Bold", 12)
        name_value_width = c.stringWidth(data['details']['Name'], "Helvetica-Bold", 12)

        max_label_width = max(max_label_width, name_label_width)
        max_value_width = max(max_value_width, name_value_width)

        # Check other fields width
        c.setFont("Helvetica-Bold", 10)
        for label, value in data['details'].items():
            if label != 'Name':
                label_width = c.stringWidth(f"{label}:", "Helvetica-Bold", 10)
                value_width = c.stringWidth(str(value), "Helvetica", 10)
                max_label_width = max(max_label_width, label_width)
                max_value_width = max(max_value_width, value_width)

        return max_label_width, max_value_width

    # Get maximum widths
    max_label_width, max_value_width = get_max_widths()

    # Calculate spacing and padding with increased spacing
    spacing = 80  # Increased from 40 to 80 for more separation between columns
    horizontal_padding = 50  # Padding on each side of the content

    # Calculate total content width and rectangle width
    total_content_width = max_label_width + spacing + max_value_width
    rectangle_width = total_content_width + (horizontal_padding * 2)

    # Calculate starting positions to center everything
    section_x = (width - rectangle_width) / 2
    content_start_x = section_x + horizontal_padding
    value_start_x = content_start_x + max_label_width + spacing

    # Calculate the starting y position for details
    y_start = height - 420

    # Draw name first
    y_position = y_start
    c.setFont("Helvetica-Bold", 12)
    c.setFillColorRGB(0.2, 0.2, 0.3)
    c.drawString(content_start_x, y_position, "Name:")
    c.setFont("Helvetica-Bold", 12)
    c.setFillColorRGB(0.1, 0.1, 0.2)
    c.drawString(value_start_x, y_position, data['details']['Name'])

    # Draw remaining details
    for label, value in data['details'].items():
        if label != 'Name':
            y_position -= 25
            c.setFont("Helvetica-Bold", 10)
            c.setFillColorRGB(0.2, 0.2, 0.3)
            c.drawString(content_start_x, y_position, f"{label}:")
            c.setFont("Helvetica", 10)
            c.setFillColorRGB(0.1, 0.1, 0.2)
            c.drawString(value_start_x, y_position, str(value))

    # Calculate rectangle height based on content
    rectangle_height = y_start - y_position + 25  # Add padding

    # Draw the rectangle with calculated dimensions
    c.setStrokeColorRGB(0.05, 0.05, 0.1)
    c.setLineWidth(1.5)
    c.rect(section_x, y_position - 10, rectangle_width, rectangle_height, fill=0, stroke=1)

    # Footer
    c.setFillColorRGB(*COLORS['accent'])
    footer_text = f"{company_name} | {company_email} | {company_contact} | {company_website}"
    footer_width = c.stringWidth(footer_text, "Helvetica", 10)
    c.drawString((width - footer_width) / 2, 50, footer_text)

    # Move to next page
    c.showPage()

    def add_disclaimer(canvas, x_position, y_position, width):
        disclaimer_text = "This chart is for illustrative purposes only and represents a hypothetical projection of portfolio growth. Actual investment performance may vary."

        # Set dark color for white background
        canvas.setFillColorRGB(0.3, 0.3, 0.3)  # Dark gray text for white background
        canvas.setFont("Helvetica-Oblique", 6)  # Slightly larger font

        # Position text with right alignment
        text_width = canvas.stringWidth(disclaimer_text, "Helvetica-Oblique", 6)
        canvas.drawString(x_position + width - text_width, y_position - 20, disclaimer_text)

        # Reset fill color to default
        canvas.setFillColorRGB(0, 0, 0)  # Reset to black for other elements

    scaling_factor = 1.08
    height_scaling_factor = 1.15

    # Enhanced image quality settings with more conservative values
    img_width = 1200  # Reduced from 1600 for better stability
    img_height = 600  # Reduced from 800
    img_scale = 1.5   # Reduced from 2

    # Process charts in pairs - exclude the tax chart if it's the last one
    chart_count = len(charts)
    charts_to_process = charts

    # Check if the last chart is a tax chart (to avoid duplicate)
    if 'tax_type' in data and data['tax_type'] and 'tax_details' in data and data['tax_details']:
        charts_to_process = charts[:-1]  # Exclude the last chart (tax chart)

    for i in range(0, len(charts_to_process), 2):
        set_background()
        page_title = "Investment Plan" if i >= 6 else "Investment Plan"
        add_page_header(page_title)

        # Process charts in pairs
        for j in range(2):
            if i + j >= len(charts_to_process):
                break

            try:
                # Convert plotly figure to image with error handling
                img_bytes = pio.to_image(
                    charts_to_process[i + j],
                    format="png",
                    width=img_width,
                    height=img_height,
                    scale=img_scale
                )

                # Create a new BytesIO object for each image
                img_buffer = BytesIO(img_bytes)
                img = PILImage.open(img_buffer)

                # Calculate dimensions
                page_width = (width - 2 * inch) * scaling_factor
                page_height = ((height / 2) - 1.5 * inch) * scaling_factor * height_scaling_factor
                img_width_actual, img_height_actual = img.size
                aspect_ratio = img_width_actual / img_height_actual

                if aspect_ratio > (page_width / page_height):
                    new_width = page_width
                    new_height = new_width / aspect_ratio
                else:
                    new_height = page_height
                    new_width = new_height * aspect_ratio

                # Position chart
                x_centered = (width - new_width) / 2
                if j == 0:
                    y_position = height - 1.75 * inch - new_height
                else:
                    y_position = 1.5 * inch

                # Create a new BytesIO buffer for the processed image
                temp_buffer = BytesIO()
                img.save(
                    temp_buffer,
                    format='PNG',
                    optimize=True,  # Enable optimization
                    quality=90      # Slightly reduced quality for better stability
                )
                temp_buffer.seek(0)

                # Draw the image with error handling
                try:
                    c.drawImage(
                        ImageReader(temp_buffer),
                        x_centered,
                        y_position,
                        width=new_width,
                        height=new_height
                    )
                    # Add disclaimer after successfully drawing the chart
                    add_disclaimer(c, x_centered, y_position, new_width)
                except Exception as e:
                    logging.error(f"Error drawing image to PDF: {str(e)}")
                    # Draw a placeholder rectangle if image fails
                    c.rect(x_centered, y_position, new_width, new_height)
                    c.setFont("Helvetica", 12)
                    c.drawString(x_centered + 10, y_position + new_height/2, "Chart rendering failed")

                # Clean up
                img_buffer.close()
                temp_buffer.close()

            except Exception as e:
                logging.error(f"Error processing chart {i+j}: {str(e)}")
                # Draw placeholder for failed chart
                x_centered = (width - page_width) / 2
                y_position = height - 1.75 * inch - page_height if j == 0 else 1.5 * inch
                c.rect(x_centered, y_position, page_width, page_height)
                c.setFont("Helvetica", 12)
                c.drawString(x_centered + 10, y_position + page_height/2, "Chart rendering failed")

        # add_page_footer()
        c.showPage()


    set_background()
    add_page_header("Yearly Breakdown")

    # Create table data with all columns from HTML template
    # table_data = [
    #     ['Year', 'Starting Balance', 'Investment', 'Withdrawal', 'Return', 'Ending Balance', 'Status']
    # ]

    # for result in results:
    #     table_data.append([
    #         str(result.year),
    #         format_indian_number_pdf(result.start_balance),
    #         format_indian_number_pdf(result.investment),
    #         format_indian_number_pdf(result.withdrawal),
    #         format_indian_number_pdf(result.returns),
    #         format_indian_number_pdf(result.end_balance),
    #         '✓' if result.withdrawal_success else '×'
    #     ])

    # # Calculate table dimensions
    # margin = 1.25 * inch  # Increased margins for better whitespace
    # table_width = width - (2 * margin)
    # row_height = 30  # Row height for readability

    # # Define column widths dynamically to fit the content
    # col_widths = [
    #     table_width * 0.1,   # Year
    #     table_width * 0.18,  # Starting Balance
    #     table_width * 0.18,  # Investment
    #     table_width * 0.18,  # Withdrawal
    #     table_width * 0.18,  # Return
    #     table_width * 0.18,  # Ending Balance
    #     table_width * 0.1    # Status
    # ]

    # # Create table with adjusted column widths
    # table = Table(table_data, colWidths=col_widths, rowHeights=[row_height] * len(table_data))

    # # Enhanced professional styling for the table - updated for white theme
    # table.setStyle(TableStyle([
    #     # Header styling
    #     ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2C8DC0')),  # Lighter blue for header
    #     ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
    #     ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
    #     ('FONTSIZE', (0, 0), (-1, 0), 10),
    #     ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
    #     ('VALIGN', (0, 0), (-1, 0), 'MIDDLE'),

    #     # Body styling
    #     ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),  # Changed to black text
    #     ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
    #     ('FONTSIZE', (0, 1), (-1, -1), 9),
    #     ('ALIGN', (0, 1), (-1, -1), 'CENTER'),
    #     ('VALIGN', (0, 1), (-1, -1), 'MIDDLE'),

    #     # Grid and borders
    #     ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#CCCCCC')),  # Lighter grid lines
    #     ('LINEABOVE', (0, 0), (-1, 0), 1.5, colors.HexColor('#2C8DC0')),

    #     # Row backgrounds for alternating colors
    #     ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.HexColor('#F5F5F5'), colors.HexColor('#FFFFFF')]),  # Light gray and white

    #     # Padding for improved readability
    #     ('TOPPADDING', (0, 0), (-1, -1), 6),
    #     ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    #     ('LEFTPADDING', (0, 0), (-1, -1), 5),
    #     ('RIGHTPADDING', (0, 0), (-1, -1), 5),

    #     # Conditional formatting for status column
    #     ('TEXTCOLOR', (-1, 1), (-1, -1), colors.HexColor('#008066')),  # Darker green for better visibility
    #     ('FONTNAME', (-1, 1), (-1, -1), 'Helvetica-Bold'),
    # ]))

    # c.setFont("Helvetica", 10)
    # c.setFillColor(colors.black)  # Changed to black text
    # c.drawString(
    #     margin,
    #     height - margin - 50,
    #     "Annual breakdown of investment performance showing balance progression and withdrawal success"
    # )

    # # Draw the table with center alignment
    # table_width = sum(col_widths)
    # x_position = (width - table_width) / 2  # Center the table horizontally
    # y_position = height - (2 * margin) - (row_height * len(table_data))  # Adjust Y position for top alignment

    # table.wrapOn(c, width, height)
    # table.drawOn(c, x_position, y_position)

    # # Centered footnote
    # c.setFont("Times-Italic", 9)
    # c.setFillColorRGB(0.4, 0.4, 0.4)
    # footnote = "✓ indicates successful withdrawal meeting target amount | × indicates partial withdrawal"
    # text_width = c.stringWidth(footnote, "Times-Italic", 9)
    # c.drawString((width - text_width) / 2, margin - 20, footnote)

    # add_page_footer()
    # c.showPage()

    # Check if tax details are present to add a special tax page
    if 'tax_type' in data and data['tax_type'] and 'tax_details' in data and data['tax_details']:
        # Create a special tax page first
        set_background()
        add_page_header("Taxation")

        # Draw the tax comparison chart if it's the last chart in the list
        last_chart = charts[-1]  # This should be the tax comparison chart

        try:
            # Convert tax chart to image
            img_bytes = pio.to_image(
                last_chart,
                format="png",
                width=img_width,
                height=img_height,
                scale=img_scale
            )

            # Create BytesIO for tax chart
            img_buffer = BytesIO(img_bytes)
            img = PILImage.open(img_buffer)

            # Calculate dimensions for the chart
            page_width = (width - 2 * inch) * scaling_factor
            page_height = ((height / 2) - 0.5 * inch) * scaling_factor
            img_width_actual, img_height_actual = img.size
            aspect_ratio = img_width_actual / img_height_actual

            if aspect_ratio > (page_width / page_height):
                new_width = page_width
                new_height = new_width / aspect_ratio
            else:
                new_height = page_height
                new_width = new_height * aspect_ratio

            # Position tax chart at the top
            x_centered = (width - new_width) / 2
            y_position = height - 1.75 * inch - new_height

            # Draw tax chart
            temp_buffer = BytesIO()
            img.save(temp_buffer, format='PNG', optimize=True, quality=90)
            temp_buffer.seek(0)

            c.drawImage(
                ImageReader(temp_buffer),
                x_centered,
                y_position,
                width=new_width,
                height=new_height
            )

            # Add disclaimer
            add_disclaimer(c, x_centered, y_position, new_width)

            # Clean up
            img_buffer.close()
            temp_buffer.close()

        except Exception as e:
            logging.error(f"Error processing tax chart: {str(e)}")
            x_centered = (width - page_width) / 2
            y_position = height - 1.75 * inch - page_height
            c.rect(x_centered, y_position, page_width, page_height)
            c.setFont("Helvetica", 12)
            c.drawString(x_centered + 10, y_position + page_height/2, "Tax chart rendering failed")

        # Add tax breakdown section
        tax_details = data['tax_details']
        tax_type = data['tax_type']

        # Title for tax breakdown
        c.setFont("Helvetica-Bold", 14)
        c.setFillColorRGB(*COLORS['black_text'])  # Changed to black text
        title_text = "Tax Calculation Breakdown"
        c.drawString(70, height / 2 - 60, title_text)

        # Create tax breakdown content
        c.setFont("Helvetica", 10)
        margin = 1 * inch
        y_pos = height / 2 - 100
        col_width = (width - 2 * margin) / 2

        # Investment Gains Section
        c.setFont("Helvetica-Bold", 12)
        c.setFillColorRGB(*COLORS['accent'])
        c.drawString(margin, y_pos, "Investment Gains")
        y_pos -= 20

        # Reset to normal text
        c.setFont("Helvetica", 10)
        c.setFillColorRGB(*COLORS['black_text'])  # Changed to black text

        # Initial gain
        c.drawString(margin, y_pos, "Initial Gain:")
        c.drawString(margin + col_width, y_pos, format_indian_number_pdf(tax_details.get('initial_gain', 0)))
        y_pos -= 15

        # Long term specific items
        if 'non_taxable' in tax_details:
            c.drawString(margin, y_pos, "Non-taxable Amount:")
            c.drawString(margin + col_width, y_pos, format_indian_number_pdf(tax_details.get('non_taxable', 0)))
            y_pos -= 15

            c.drawString(margin, y_pos, "Taxable Amount:")
            c.drawString(margin + col_width, y_pos, format_indian_number_pdf(tax_details.get('taxable_amount', 0)))
            y_pos -= 25
        else:
            y_pos -= 10

        # Tax Components Section
        c.setFont("Helvetica-Bold", 12)
        c.setFillColorRGB(*COLORS['accent'])
        c.drawString(margin, y_pos, "Tax Components")
        y_pos -= 20

        # Reset to normal text
        c.setFont("Helvetica", 10)
        c.setFillColorRGB(*COLORS['black_text'])  # Changed to black text

        if 'non_taxable' in tax_details:
            # Long Term
            c.drawString(margin, y_pos, "Capital Gains Tax (12.5%):")
            c.drawString(margin + col_width, y_pos, format_indian_number_pdf(tax_details.get('capital_tax', 0)))
            y_pos -= 15

            c.drawString(margin, y_pos, "Health & Education Cess (4.5%):")
            c.drawString(margin + col_width, y_pos, format_indian_number_pdf(tax_details.get('cess', 0)))
            y_pos -= 15
        elif 'capital_tax' in tax_details:
            # Short Term
            c.drawString(margin, y_pos, "Capital Gains Tax (20%):")
            c.drawString(margin + col_width, y_pos, format_indian_number_pdf(tax_details.get('capital_tax', 0)))
            y_pos -= 15

            c.drawString(margin, y_pos, "Health & Education Cess (2.25%):")
            c.drawString(margin + col_width, y_pos, format_indian_number_pdf(tax_details.get('cess', 0)))
            y_pos -= 15

        # Common components
        c.drawString(margin, y_pos, "Surcharge (10% of Cess):")
        c.drawString(margin + col_width, y_pos, format_indian_number_pdf(tax_details.get('surcharge', 0)))
        y_pos -= 15

        c.drawString(margin, y_pos, "Total Capital Gains Tax:")
        c.drawString(margin + col_width, y_pos, format_indian_number_pdf(tax_details.get('total_capital_tax', 0)))
        y_pos -= 15

        c.drawString(margin, y_pos, "Gain After Capital Tax:")
        c.drawString(margin + col_width, y_pos, format_indian_number_pdf(tax_details.get('gain_after_capital_tax', 0)))
        y_pos -= 15

        # Income tax if applicable
        income_tax_amount = 0
        if 'income_tax' in tax_details:
            c.drawString(margin, y_pos, f"Income Tax ({tax_details.get('income_tax_rate', 0)}%):")
            c.drawString(margin + col_width, y_pos, "Rs. " + format_indian_number_pdf(tax_details.get('income_tax', 0)).replace("₹", ""))
            income_tax_amount = tax_details.get('income_tax', 0)
        else:
            c.drawString(margin, y_pos, "Income Tax (0%):")
            c.drawString(margin + col_width, y_pos, "Rs. 0.00")
        y_pos -= 15

        # Approximate Gain After Total Tax
        c.drawString(margin, y_pos, "Approximate Gain After Total Tax:")
        c.drawString(margin + col_width, y_pos, format_indian_number_pdf(tax_details.get('final_gain', 0)))
        y_pos -= 25

        # Total Tax as highlight
        total_tax = tax_details.get('total_capital_tax', 0) + income_tax_amount

        # Draw background rectangle for total tax
        c.setFont("Helvetica-Bold", 12)
        c.setFillColorRGB(*COLORS['highlight'])
        c.drawString(margin, y_pos, "Total Tax:")
        c.drawString(margin + col_width, y_pos, format_indian_number_pdf(total_tax))

        # add_page_footer()
        c.showPage()

    # Final page with disclaimer
    set_background()
    add_page_header("Disclaimer")

    # Disclaimer text
    disclaimer = (
        "Investment in mutual funds is subject to market risks. "
        "Past performance does not guarantee future returns. "
        "Investors are advised to consult financial experts and carefully "
        "review offer documents before making investment decisions."
    )

    text_width = 500
    x_position = (width - text_width) / 2
    y_position = 500

    wrapped_lines = textwrap.wrap(disclaimer, width=70)
    for line in wrapped_lines:
        line_width = c.stringWidth(line, "Helvetica", 12)
        line_x_position = x_position + (text_width - line_width) / 2
        c.setFont("Helvetica", 12)
        c.setFillColorRGB(*COLORS['black_text'])  # Changed to black text
        c.drawString(line_x_position, y_position, line)
        y_position -= 20

    # Company details
    company_info = [
        company_name,
        f"Email: {company_email}",
        f"Contact: {company_contact}",
        f"Website: {company_website}"
    ]

    y_position = 300
    for info in company_info:
        c.setFont("Helvetica-Bold", 14)
        c.setFillColorRGB(*COLORS['accent'])
        info_width = c.stringWidth(info, "Helvetica-Bold", 14)
        c.drawString((width - info_width) / 2, y_position, info)
        y_position -= 30

    add_page_footer()
    c.save()
    buffer.seek(0)
    return buffer


# Flask route remains the same
@withdrawal_bp.route("/download_pdf", methods=["POST"])
def download_pdf():
    # Get user logo from session or status.json
    logo_path = None
    username = session.get('username', '')
    # Get company details
    company_details = get_company_details(username)
    if not company_details:
        # Fallback to default values if company details not found
        company_details = {
            'name': 'Plan With Robin',
            'email': 'contact@planwithrobin.in',
            'contact': '+91 9665652923',
            'website': 'www.planwithrobin.in',
            'accent_color': [0.00000, 0.44314, 0.73725]
        }
    if 'logo' in session:
        logo_path = session['logo']
    else:
        try:
            from app import get_user
            user = get_user(username)
            if user:
                logo_path = user.get('logo', 'pwr_logo.png')
            else:
                logo_path = 'pwr_logo.png'
        except Exception:
            logo_path = 'pwr_logo.png'
    # Extract all form parameters
    initial_amount = float(request.form['initial_amount'])
    return_rate = float(request.form['return_rate'])
    monthly_withdrawal = float(request.form['monthly_withdrawal'])
    monthly_investment = float(request.form['monthly_investment'])
    years = int(request.form['years'])
    client_name = request.form['client_name']

    tax_type = request.form.get('tax_type', None)
    income_slab = request.form.get('income_slab', None)
    step_up_months = request.form.get('step_up_months', type=int) or None
    step_up_percent = request.form.get('step_up_percent', type=float) or None
    inflation_rate = request.form.get('inflation_rate', type=float) or None

    # Validate and convert income_slab to float
    if income_slab and income_slab.strip():
        try:
            income_slab = float(income_slab)
        except ValueError:
            income_slab = None
    else:
        income_slab = None

    # Recalculate results with all parameters
    results, total_withdrawals, total_investments, withdrawal_success_rate, alerts, inflation_adjusted_values = calculate_portfolio_plan(
        initial_amount=initial_amount,
        return_rate=return_rate,
        monthly_withdrawal=monthly_withdrawal,
        monthly_investment=monthly_investment,
        years=years,
        step_up_months=step_up_months,
        step_up_percent=step_up_percent,
        inflation_rate=inflation_rate
    )

    # Generate base charts
    charts = [
        go.Figure(data=json.loads(create_balance_chart(results))),
        go.Figure(data=json.loads(create_cash_flow_chart(results))),
        go.Figure(data=json.loads(create_breakdown_chart(results))),
        go.Figure(data=json.loads(create_cumulative_returns_chart(results))),
        go.Figure(data=json.loads(withdrawal_create_scenario_analysis_chart(
            initial_amount, monthly_investment, monthly_withdrawal, years, return_rate,
            step_up_months, step_up_percent))),
        go.Figure(data=json.loads(withdrawal_create_monthly_investment_impact_chart(
            monthly_investment, years, return_rate)))
    ]

    # Add step-up charts if applicable
    if step_up_months and step_up_percent:
        step_up_comparison = go.Figure(data=json.loads(create_step_up_comparison_chart(
            initial_amount, monthly_investment, return_rate,
            years, step_up_months, step_up_percent
        )))
        step_up_investment = go.Figure(data=json.loads(create_step_up_investment_amount_chart(
            monthly_investment, years, step_up_months, step_up_percent
        )))
        cumulative_investment = go.Figure(data=json.loads(create_cumulative_investment_comparison_chart(
            monthly_investment, years, step_up_months, step_up_percent
        )))
        charts.extend([step_up_comparison, step_up_investment, cumulative_investment])

    # Add inflation chart if applicable
    if inflation_rate:
        inflation_chart = go.Figure(data=json.loads(create_inflation_comparison_chart(
            results, inflation_rate)))
        charts.append(inflation_chart)

    tax_details = None
    if tax_type:
        final_balance = results[-1].end_balance
        total_gain = final_balance - initial_amount - total_investments

        gain_after_tax, tax_details = calculate_tax(total_gain, tax_type, income_slab)

        tax_comparison_chart = create_tax_comparison_chart(
            initial_amount, years, tax_type, income_slab, return_rate,
            monthly_investment, monthly_withdrawal,
            inflation_rate, step_up_months, step_up_percent
        )
        charts.append(go.Figure(data=json.loads(tax_comparison_chart)))

    details = {
        'Name': client_name,
        'Years Analyzed': str(years),
        'Expected Return Rate': f'{return_rate}%'
    }

    if initial_amount > 0:
        details['Initial Lumsum Investment'] = format_indian_number_pdf(initial_amount)
    if monthly_investment > 0:
        details['Monthly Investment'] = format_indian_number_pdf(monthly_investment)
    if monthly_withdrawal > 0:
        details['Monthly Withdrawal'] = format_indian_number_pdf(monthly_withdrawal)
    if total_investments > 0:
        details['Total Monthly Investment'] = format_indian_number_pdf(total_investments)
    if total_withdrawals > 0:
        details['Total Monthly Withdrawal'] = format_indian_number_pdf(total_withdrawals)
    if results[-1].end_balance > 0:
        details['Approximate Final Balance'] = format_indian_number_pdf(results[-1].end_balance)

    # Add step-up details if applicable
    if step_up_months and step_up_percent:
        details['Investment Step-up'] = f'{step_up_percent}% every {step_up_months} months'

    # Add inflation rate if applicable
    if inflation_rate:
        details['Inflation Rate'] = f'{inflation_rate}%'
        if inflation_adjusted_values and 'final_value_real' in inflation_adjusted_values:
            details['Inflation-Adjusted Final Balance'] = format_indian_number_pdf(inflation_adjusted_values['final_value_real'])

    if monthly_withdrawal > 0 and withdrawal_success_rate > 0:
        details['Withdrawal Success Rate'] = f'{withdrawal_success_rate:.1f}%'

    if tax_type:
        final_balance = results[-1].end_balance
        total_gain = final_balance - initial_amount - total_investments

        details['Total Gain'] = format_indian_number_pdf(total_gain)

    data = {
        'details': details,
        'alerts': alerts,
        'tax_details': tax_details,
        'tax_type': tax_type
    }



    pdf_buffer = create_investment_pdf(
        data=data,
        charts=charts,
        logo_path=logo_path,
        results=results,
        company_details=company_details  # Pass company details
    )

    # increment_reports_generated(current_user.id)

    return send_file(
        pdf_buffer,
        download_name=f'{client_name}_Investment_Plan_{datetime.now().strftime("%Y%m%d")}.pdf',
        mimetype='application/pdf'
    )

@withdrawal_bp.route("/")
def withdrawal_index():
    return "Withdrawal Page"