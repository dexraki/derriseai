from flask import Flask, render_template_string, jsonify, request, send_file, session, redirect, url_for
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import numpy as np
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
import io
import os
# from flask_login import login_required, current_user
import sys
from reportlab.platypus import PageBreak
import base64
# from database import increment_reports_generated
from flask import Blueprint
import json

mf_bp = Blueprint("mf", __name__)

# app = Flask(__name__)

def resource_path(relative_path):
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

import os
import pandas as pd

import numpy as np
from typing import List, Tuple

def format_indian_number(num) -> str:
    """Format number in Indian currency format with crore/lakh notation"""
    try:
        num = float(num)  # Convert to float if it's a string
    except ValueError:
        return str(num)  # Return as-is if conversion fails (e.g., non-numeric strings)

    abs_num = abs(num)
    if abs_num >= 10000000:
        return f"₹{abs_num/10000000:.2f}Cr"
    elif abs_num >= 100000:
        return f"₹{abs_num/100000:.2f}L"
    return f"₹{abs_num:,.0f}"

def get_company_details():
    username = session.get('username')
    if not username:
        return None
    
    # Load status.json
    status_path = resource_path('status.json')
    try:
        with open(status_path, 'r') as f:
            users = json.load(f)
        
        # Find the current user
        for user in users:
            if user['username'] == username:
                return user['company_details']
    except Exception as e:
        print(f"Error loading status.json: {e}")
    
    return None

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


# Define the function to load data
def load_data():
    # Dynamically determine the base directory
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

    # Construct the file path for mf_data.xlsx
    MF_DATA_FILE_PATH = os.path.join(BASE_DIR, 'data', 'mf_data.xlsx')

    # Check if the file exists
    if not os.path.exists(MF_DATA_FILE_PATH):
        raise FileNotFoundError(f"File not found: {MF_DATA_FILE_PATH}")

    # Load the Excel file
    df = pd.read_excel(MF_DATA_FILE_PATH)

    # Convert Launch date
    df['Launch'] = pd.to_datetime(df['Launch'].replace(['--', ''], pd.NaT), errors='coerce')

    # Convert numeric columns
    numeric_columns = ['3_Yr_SIP_Ret', '5_Yr_SIP_Ret', '10_Yr_SIP_Ret',
                       '15_Yr_SIP_Ret', '20_Yr_SIP_Ret', '52_Week_High_NAV',
                       '52_Week_Low_NAV']
    for col in numeric_columns:
        df[col] = pd.to_numeric(df[col].replace(['--', ''], pd.NA), errors='coerce')

    # Convert annual returns
    ar_columns = [col for col in df.columns if col.startswith('AR_')]
    for col in ar_columns:
        df[col] = pd.to_numeric(df[col].replace(['--', ''], pd.NA), errors='coerce')

    return df

# Load the data
try:
    df = load_data()
    print("Data loaded successfully.")
except FileNotFoundError as e:
    print(e)


MF_HTML_TEMPLATE = r'''
<!DOCTYPE html>
<html>
<head>
    <title>Advanced Mutual Fund Analytics</title>
    <script src="https://cdn.plot.ly/plotly-latest.min.js"></script>
    <script src="https://code.jquery.com/jquery-3.6.0.min.js"></script>
    <link href="https://cdn.jsdelivr.net/npm/tailwindcss@2.2.19/dist/tailwind.min.css" rel="stylesheet">
    <style>
        body {
            font-family: Arial, sans-serif;
            max-width: 1200px;
            margin: 0 auto;
            padding: 20px;
            background-color: #0f1110;
            color: #e0e0e0;
        }
        .chart-container {
            height: 500px;
            margin: 20px 0;
            background-color: #1a1d1c;
        }
        .metric-card {
            transition: all 0.3s ease;
            background-color: #1a1d1c !important;
        }
        .metric-card:hover {
            transform: translateY(-5px);
            box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.3), 0 2px 4px -1px rgba(0, 0, 0, 0.2);
        }
        .bg-white {
            background-color: #1a1d1c !important;
        }
        .text-gray-800 {
            color: #e0e0e0 !important;
        }
        .text-gray-600 {
            color: #a0a0a0 !important;
        }
        .hover\:bg-gray-50:hover {
            background-color: #2a2f2e !important;
        }
        .border-b {
            border-color: #2a2f2e !important;
        }
        input, select {
            background-color: #2a2f2e !important;
            color: #e0e0e0 !important;
            border-color: #3a3f3e !important;
        }
        input::placeholder {
            color: #808080 !important;
        }
        .selected-fund {
            background-color: rgba(59, 130, 246, 0.1) !important;
            border-left: 4px solid #3B82F6 !important;
        }
        .fund-item:hover {
            background-color: rgba(59, 130, 246, 0.05);
        }
        .selected-fund-item {
            background-color: #2a2f2e;
            border-radius: 0.375rem;
            padding: 0.5rem;
            margin-bottom: 0.5rem;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }
        .remove-fund-btn {
            color: #EF4444;
            padding: 0.25rem 0.5rem;
            border-radius: 0.25rem;
            transition: all 0.2s;
        }
        .remove-fund-btn:hover {
            background-color: rgba(239, 68, 68, 0.1);
        }
        .header-section {
        text-align: center;
        margin: 20px auto;
        padding: 20px;
    }

    .header-content {
        display: flex;
        align-items: center;
        justify-content: space-between;
        margin-bottom: 10px;
    }

    .header-content h1 {
        font-size: 2.5rem;
        font-weight: bold;
        color: #e0e0e0;
        margin: 0;
        margin-left: 22rem;
    }

    .back-button {
        padding: 5px 10px;
        background-color: transparent;
        border: 1px solid #ffffff;
        color: #ffffff;
        font-size: 1rem;
        font-weight: bold;
        text-align: center;
        text-decoration: none;
        border-radius: 8px;
        transition: all 0.3s ease;
        width: 58px;
        height: 52px;
        display: flex;
        align-items: center;
        justify-content: center;
    }

    .back-button:hover {
        background-color: #ffffff;
        color: #0f1110;
    }

    .header-section p {
        font-size: 1.2rem;
        color: #a0a0a0;
        margin-top: 0;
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
        .loader-container {
    display: flex;
    justify-content: center;
    align-items: center;
    padding: 2rem;
}

.loader {
    width: 48px;
    height: 48px;
    border: 5px solid #1a1d1c;
    border-bottom-color: #3B82F6;
    border-radius: 50%;
    display: inline-block;
    box-sizing: border-box;
    animation: rotation 1s linear infinite;
}

@keyframes rotation {
    0% {
        transform: rotate(0deg);
    }
    100% {
        transform: rotate(360deg);
    }
}

.loading-overlay {
    position: absolute;
    top: 0;
    left: 0;
    right: 0;
    bottom: 0;
    background: rgba(26, 29, 28, 0.7);
    display: flex;
    justify-content: center;
    align-items: center;
    border-radius: 0.5rem;
}

.chart-container {
    position: relative;
    /* ... existing chart-container styles ... */
}

#fundList.loading {
    position: relative;
    min-height: 200px;
}

.generate-report-loader {
    display: inline-block;
    margin-right: 0.5rem;
    width: 20px;
    height: 20px;
    border: 3px solid #ffffff;
    border-bottom-color: transparent;
    border-radius: 50%;
    animation: rotation 1s linear infinite;
}
    </style>
</head>
<body>
<!-- Header Section -->
    <div class="header-section">
        <div class="header-content">
            <h1>Mutual Fund Analysis</h1>
            <a href="/upload/{{ user_id }}" class="back-button">
                ←
            </a>
        </div>
        <p>Comprehensive fund analysis</p>
    </div>
    <div class="container mx-auto">


        <div class="bg-white rounded-lg shadow-lg p-6 mb-8">
            <div class="grid grid-cols-1 md:grid-cols-2 gap-4 mb-4">
                <div>
                    <input type="text" id="searchInput"
                           class="w-full px-4 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
                           placeholder="Search funds...">
                </div>
                <div>
                    <select id="sectorFilter"
                            class="w-full px-4 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500">
                        <option value="">All Sectors</option>
                        {% for sector in sectors %}
                        <option value="{{ sector }}">{{ sector }}</option>
                        {% endfor %}
                    </select>
                </div>
            </div>
            <div id="fundList" class="max-h-96 overflow-y-auto"></div>
        </div>

        <div id="fundDetails" class="hidden">
            <div class="grid grid-cols-4 gap-4 mb-8 bg-white rounded-lg shadow-lg p-6">
                <div class="text-center">
                    <div class="text-sm text-gray-600">FUND NAME</div>
                    <div id="fundName" class="text-lg font-semibold"></div>
                </div>
                <div class="text-center">
                    <div class="text-sm text-gray-600">SECTOR</div>
                    <div id="fundSector" class="text-lg font-semibold"></div>
                </div>
                <div class="text-center">
                    <div class="text-sm text-gray-600">CATEGORY</div>
                    <div id="fundCategory" class="text-lg font-semibold"></div>
                </div>
                <div class="text-center">
                    <div class="text-sm text-gray-600">LAUNCH DATE</div>
                    <div id="fundLaunch" class="text-lg font-semibold"></div>
                </div>
            </div>

            <div class="grid grid-cols-1 lg:grid-cols-2 gap-6">
                <div class="bg-white rounded-lg shadow-lg p-6">
                    <div id="performanceChart" class="chart-container"></div>
                </div>
                <div class="bg-white rounded-lg shadow-lg p-6">
                    <div id="sipReturnsChart" class="chart-container"></div>
                </div>
            </div>

            <div class="grid grid-cols-1 lg:grid-cols-2 gap-6 mt-6">
                <div class="bg-white rounded-lg shadow-lg p-6">
                    <div id="highLowChart" class="chart-container"></div>
                </div>
                <div class="bg-white rounded-lg shadow-lg p-6">
                    <div id="returnComparison" class="chart-container"></div>
                </div>
            </div>

            <div class="mt-6">
                <div class="bg-white rounded-lg shadow-lg p-6">
                    <div id="trendAnalysisChart" class="chart-container"></div>
                </div>
            </div>
        </div>
    </div>

     <div class="mt-8 mb-20 bg-white rounded-lg shadow-lg p-6">
    <h2 class="text-2xl font-bold mb-4">Generate Client Report</h2>
    <div class="grid grid-cols-1 md:grid-cols-2 gap-4 mb-4">
        <!-- Client Details Section -->
        <div class="space-y-4">
            <div>
                <label class="block text-gray-600 mb-2">Client Name</label>
                <input type="text" id="clientName"
                       class="w-full px-4 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
                       placeholder="Enter client name...">
            </div>
            <div>
                <label class="block text-gray-600 mb-2">Risk Profile</label>
                <select id="riskProfile"
                        class="w-full px-4 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500">
                    <option value="">Select Risk Profile</option>
                    <option value="Low">Low</option>
                    <option value="Moderately Low">Moderately Low</option>
                    <option value="Moderate">Moderate</option>
                    <option value="Moderately High">Moderately High</option>
                    <option value="High">High</option>
                    <option value="Very High">Very High</option>
                </select>
            </div>
            <div>
                <label class="block text-gray-600 mb-2">Portfolio Type</label>
                <select id="portfolioType"
                        class="w-full px-4 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500">
                    <option value="">Select Portfolio Type</option>
                    <option value="Conservative">Conservative</option>
                    <option value="Balanced">Balanced</option>
                    <option value="Aggressive ">Aggressive </option>
                </select>
            </div>
        </div>

        <!-- SIP Details Section -->
        <div class="space-y-4">
            <div>
                <label class="block text-gray-600 mb-2">Tenure (Years)</label>
                <input type="number" id="sipTenure"
                       class="w-full px-4 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
                       min="1" placeholder="Enter No. of Years">
            </div>
            <div>
                <label class="block text-gray-600 mb-2">Recommended Holding Duration</label>
                <select id="holdingDuration"
                        class="w-full px-4 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500">
                    <option value="">Select Duration</option>
                    <option value="0-1 Year">0-1 Year</option>
                    <option value="1-3 Years">1-3 Years</option>
                    <option value="3-5 Years">3-5 Years</option>
                    <option value="5+ Years">5+ Years</option>
                </select>
            </div>
        </div>
    </div>

    <!-- Selected Funds Section -->
    <div class="mt-6">
        <label class="block text-gray-600 mb-2">Selected Funds</label>
        <div id="selectedFunds" class="space-y-4">
            <!-- Selected funds will be populated here -->
        </div>
    </div>

    <div class="flex justify-end space-x-4 mt-6">
        <button id="clearSelectionBtn"
                class="px-4 py-2 bg-gray-500 text-white rounded-lg hover:bg-gray-600 focus:outline-none">
            Clear Selection
        </button>
        <button id="generateReportBtn"
                class="px-4 py-2 bg-blue-500 text-white rounded-lg hover:bg-blue-600 focus:outline-none">
            Download Report
        </button>
    </div>
</div>


    <div id="fundList" class="max-h-96 overflow-y-auto"></div>

    <script>

        let selectedFunds = new Set();

function createSegments(dates, values) {
    let segments = [];
    let currentSegment = {
        dates: [dates[0]],
        values: [values[0]],
        isPositive: values[0] >= 0
    };

    for (let i = 1; i < dates.length; i++) {
        const isCurrentPositive = values[i] >= 0;
        const wasLastPositive = values[i-1] >= 0;

        if (isCurrentPositive !== wasLastPositive) {
            const ratio = Math.abs(values[i-1]) / (Math.abs(values[i]) + Math.abs(values[i-1]));
            const interpolatedDate = dates[i-1];

            currentSegment.dates.push(interpolatedDate);
            currentSegment.values.push(0);
            segments.push(currentSegment);

            currentSegment = {
                dates: [interpolatedDate],
                values: [0],
                isPositive: isCurrentPositive
            };
        }

        currentSegment.dates.push(dates[i]);
        currentSegment.values.push(values[i]);

        if (i === dates.length - 1) {
            segments.push(currentSegment);
        }
    }

    return segments;
}

function debounce(func, wait) {
    let timeout;
    return function executedFunction(...args) {
        const later = () => {
            clearTimeout(timeout);
            func(...args);
        };
        clearTimeout(timeout);
        timeout = setTimeout(later, wait);
    };
}

function toggleFundSelection(fundName, event) {
            // Prevent the click event from bubbling up
            event.stopPropagation();

            if (selectedFunds.has(fundName)) {
                selectedFunds.delete(fundName);
            } else {
                selectedFunds.add(fundName);
            }

            updateSelectedFundsList();
            searchFunds(); // Refresh the list to update selection status
        }

function updateSelectedFundsList() {
    const selectedFundsDiv = $('#selectedFunds');
    const generateReportBtn = $('#generateReportBtn');
    selectedFundsDiv.empty();

    if (selectedFunds.size === 0) {
        generateReportBtn.prop('disabled', true)
            .addClass('opacity-50 cursor-not-allowed bg-gray-500')
            .removeClass('bg-blue-500 hover:bg-blue-600');
    } else {
        generateReportBtn.prop('disabled', false)
            .removeClass('opacity-50 cursor-not-allowed bg-gray-500')
            .addClass('bg-blue-500 hover:bg-blue-600');
    }

    selectedFunds.forEach(fund => {
        selectedFundsDiv.append(`
            <div class="selected-fund-item p-4 bg-gray-800 rounded-lg">
                <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
                    <div class="text-gray-200">${fund}</div>
                    <div class="flex space-x-2">
                        <input type="number"
                               class="fund-amount w-full px-3 py-1 rounded-md bg-gray-700 text-white"
                               placeholder="Amount"
                               min="0"
                               data-fund="${fund}">
                        <select class="investment-type w-full px-3 py-1 rounded-md bg-gray-700 text-white"
                                data-fund="${fund}">
                            <option value="lumpsum">Lumpsum Investment</option>
                            <option value="monthly">Monthly Investment</option>
                        </select>
                        <input type="number"
                               class="sip-date w-full px-3 py-1 rounded-md bg-gray-700 text-white"
                               placeholder="SIP Date"
                               min="1"
                               max="31"
                               data-fund="${fund}"
                               disabled>
                    </div>
                    <div class="flex justify-end">
                        <button onclick="toggleFundSelection('${fund}', event)"
                                class="remove-fund-btn">
                            Remove
                        </button>
                    </div>
                </div>
            </div>
        `);
    });

    // Add event listener to enable/disable SIP date based on investment type
    $('.investment-type').on('change', function() {
        const sipDateInput = $(this).closest('.selected-fund-item').find('.sip-date');
        if ($(this).val() === 'monthly') {
            sipDateInput.prop('disabled', false);
        } else {
            sipDateInput.prop('disabled', true);
            sipDateInput.val('');
        }
    });
}

function calculateTotalInvestments() {
    let totalMonthly = 0;
    let totalLumpsum = 0;

    $('.selected-fund-item').each(function() {
        const amount = parseFloat($(this).find('.fund-amount').val()) || 0;
        const type = $(this).find('.investment-type').val();

        if (type === 'monthly') {
            totalMonthly += amount;
        } else {
            totalLumpsum += amount;
        }
    });

    return { totalMonthly, totalLumpsum };
}

// Add loader to fund list when searching
function searchFunds() {
    const searchTerm = $('#searchInput').val();
    const sector = $('#sectorFilter').val();

    // Show loader
    const fundList = $('#fundList');
    fundList.html(`
        <div class="loader-container">
            <span class="loader"></span>
        </div>
    `);

    $.get(`/mf/api/search?search=${searchTerm}&sector=${sector}`, function(data) {
        fundList.empty();

        data.forEach(fund => {
            const isSelected = selectedFunds.has(fund.Funds);
            fundList.append(`
                <div class="fund-item p-4 cursor-pointer border-b ${isSelected ? 'selected-fund' : ''}"
                     onclick="showFundDetails('${fund.Funds}')">
                    <div class="flex justify-between items-center">
                        <div>
                            <div class="font-semibold text-gray-200">${fund.Funds}</div>
                            <div class="text-sm text-gray-400">${fund.Sector} - ${fund.Category}</div>
                        </div>
                        <button onclick="toggleFundSelection('${fund.Funds}', event)"
                                class="px-3 py-1 rounded-md ${isSelected ? 'bg-blue-600 text-white' : 'bg-gray-700 text-gray-200'} hover:opacity-90">
                            ${isSelected ? 'Selected' : 'Select'}
                        </button>
                    </div>
                </div>
            `);
        });
    }).fail(function() {
        fundList.html(`
            <div class="text-center p-4 text-gray-400">
                Failed to load funds. Please try again.
            </div>
        `);
    });
}

function showFundDetails(fundName) {
    $('#searchInput').val(fundName);
    $('#fundList').empty();

    // Show loaders in all chart containers
    const chartContainers = ['performanceChart', 'sipReturnsChart', 'highLowChart', 'returnComparison', 'trendAnalysisChart'];
    chartContainers.forEach(containerId => {
        $(`#${containerId}`).html(`
            <div class="loading-overlay">
                <span class="loader"></span>
            </div>
        `);
    });

    $('#fundDetails').removeClass('hidden');

    $.get(`/mf/api/fund/${encodeURIComponent(fundName)}`)
        .done(function(data) {
            if (!data) {
                console.error('No data received');
                return;
            }

            $('#fundDetails').removeClass('hidden');

            // Update general info
            $('#fundName').text(data.general_info.Fund_Name || 'N/A');
            $('#fundSector').text(data.general_info.Sector || 'N/A');
            $('#fundCategory').text(data.general_info.Category || 'N/A');
            $('#fundLaunch').text(data.general_info.Launch_Date || 'N/A');

            // Dark theme configuration
            const darkTheme = {
                paper_bgcolor: '#1a1d1c',
                plot_bgcolor: '#1a1d1c',
                font: {
                    color: '#e0e0e0',
                    family: 'Arial, sans-serif'
                },
                xaxis: {
                    gridcolor: 'transparent',
                    linecolor: '#2a2f2e',
                    tickcolor: '#2a2f2e',
                    title: { color: '#e0e0e0' }
                },
                yaxis: {
                    gridcolor: 'transparent',
                    linecolor: '#2a2f2e',
                    tickcolor: '#2a2f2e',
                    title: { color: '#e0e0e0' }
                },
                title: {
                    font: {
                        color: '#e0e0e0',
                        size: 24
                    }
                }
            };

            // Performance Chart
if (data.performance && data.performance.years && data.performance.years.length > 0) {
    const performanceTrace = {
        x: data.performance.years,
        y: data.performance.returns,
        type: 'bar',
        marker: {
            color: data.performance.returns.map(r => r >= 0 ? '#10B981' : '#EF4444'),
        },
        text: data.performance.returns.map(r => `${r.toFixed(1)}%`),
        textposition: 'outside',
        textfont: {
            color: 'white',
            size: 20
        }
    };

    const performanceLayout = {
        title: {
            text: 'Annual Returns',
            font: {
                color: 'white',
                size: 24
            },
            x: 0.5,
            y: 0.95
        },
        xaxis: {
            title: {
                text: 'Year',
                font: {
                    color: 'white',
                    size: 18
                }
            },
            tickfont: {
                color: 'white',
                size: 16
            },
            showgrid: false,
            tickangle: 0
        },
        yaxis: {
            title: {
                text: 'Returns (%)',
                font: {
                    color: 'white',
                    size: 18
                }
            },
            tickfont: {
                color: 'white',
                size: 16
            },
            showgrid: false,
            range: [
                Math.min(...data.performance.returns) - 8,
                Math.max(...data.performance.returns) + 8
            ]
        },
        paper_bgcolor: '#1a1d1c',
        plot_bgcolor: '#1a1d1c',
        margin: {
            t: 80,
            r: 50,
            b: 80,
            l: 80
        },
        showlegend: false,
        bargap: 0.3
    };

    const config = {
        responsive: true,
        displayModeBar: false
    };

    Plotly.newPlot('performanceChart', [performanceTrace], performanceLayout, config);
}

// SIP Returns Chart
if (data.sip_analysis && data.sip_analysis.periods && data.sip_analysis.periods.length > 0) {
    const sipTrace = {
        x: data.sip_analysis.periods,
        y: data.sip_analysis.returns,
        type: 'bar',
        marker: {
            color: '#2196F3'
        },
        text: data.sip_analysis.returns.map(r => `${r.toFixed(1)}%`),
        textposition: 'outside',
        textfont: {
            color: 'white',
            size: 20
        }
    };

    const sipLayout = {
        title: {
            text: 'SIP Returns Over Different Time Periods',
            font: {
                color: 'white',
                size: 24
            },
            x: 0.5,
            y: 0.95
        },
        xaxis: {
            title: {
                text: 'Time Period (Years)',
                font: {
                    color: 'white',
                    size: 18
                }
            },
            tickfont: {
                color: 'white',
                size: 16
            },
            showgrid: false,
            tickangle: 0
        },
        yaxis: {
            title: {
                text: 'Returns (%)',
                font: {
                    color: 'white',
                    size: 18
                }
            },
            tickfont: {
                color: 'white',
                size: 16
            },
            showgrid: false,
            range: [
                Math.min(...data.sip_analysis.returns) - 1,
                Math.max(...data.sip_analysis.returns) + 1
            ]
        },
        paper_bgcolor: '#1a1d1c',
        plot_bgcolor: '#1a1d1c',
        margin: {
            t: 80,
            r: 50,
            b: 80,
            l: 80
        },
        showlegend: false,
        bargap: 0.3
    };

    const config = {
        responsive: true,
        displayModeBar: false
    };

    Plotly.newPlot('sipReturnsChart', [sipTrace], sipLayout, config);
}

            // High/Low NAV Chart
            if (data.volatility.values &&
                data.volatility.values[0] != null &&
                data.volatility.values[1] != null) {
                const highLowData = [{
                    type: 'scatter',
                    x: ['Jan', 'Dec'],
                    y: [data.volatility.values[0], data.volatility.values[0]],
                    line: { color: '#10B981', width: 3 },
                    name: '52-Week High',
                    mode: 'lines+markers+text',
                    marker: { size: 8 },
                    text: [data.volatility.values[0].toFixed(2), data.volatility.values[0].toFixed(2)],
                    textposition: 'top',
                    hovertemplate: 'High: ₹%{y:.2f}<extra></extra>'
                }, {
                    type: 'scatter',
                    x: ['Jan', 'Dec'],
                    y: [data.volatility.values[1], data.volatility.values[1]],
                    line: { color: '#EF4444', width: 3 },
                    fill: 'tonexty',
                    fillcolor: 'rgba(99, 102, 241, 0.1)',
                    name: '52-Week Low',
                    mode: 'lines+markers+text',
                    marker: { size: 8 },
                    text: [data.volatility.values[1].toFixed(2), data.volatility.values[1].toFixed(2)],
                    textposition: 'bottom',
                    hovertemplate: 'Low: ₹%{y:.2f}<extra></extra>'
                }];

                const highLowLayout = {
                    ...darkTheme,
                    title: { text: '52-Week NAV Range' },
                    yaxis: {
                        title: 'NAV Value (₹)',
                        tickprefix: '₹',
                        ...darkTheme.yaxis
                    },
                    xaxis: {
                        showgrid: false,
                        ...darkTheme.xaxis
                    },
                    showlegend: true,
                    margin: { t: 50, r: 50, b: 50, l: 50 }
                };

                Plotly.newPlot('highLowChart', highLowData, highLowLayout);
            }

            // Return Comparison
            const availableReturns = [];
            const returnLabels = [];

            if (data.performance.returns.length > 0) {
                availableReturns.push(data.performance.returns[data.performance.returns.length - 1]);
                returnLabels.push('1-Year Return');
            }

            if (data.sip_analysis.returns.length > 0) {
                data.sip_analysis.returns.forEach((ret, idx) => {
                    availableReturns.push(ret);
                    returnLabels.push(`${data.sip_analysis.periods[idx]} SIP`);
                });
            }

            if (availableReturns.length > 0) {
                const returnComparison = {
                    type: 'bar',
                    x: returnLabels,
                    y: availableReturns,
                    marker: {
                        color: availableReturns.map(val => val >= 0 ? '#10B981' : '#EF4444')
                    },
                    text: availableReturns.map(val => val.toFixed(2) + '%'),
                    textposition: 'auto',
                    hovertemplate: '%{x}: %{y:.2f}%<extra></extra>'
                };

                const returnComparisonLayout = {
                    ...darkTheme,
                    title: { text: 'Return Comparison' },
                    yaxis: {
                        title: 'Returns (%)',
                        ticksuffix: '%',
                        ...darkTheme.yaxis,
                        range: [
                            Math.min(0, Math.min(...availableReturns) * 1.1),
                            Math.max(...availableReturns) * 1.1
                        ]
                    },
                    showlegend: false,
                    margin: { t: 50, r: 50, b: 50, l: 50 }
                };

                Plotly.newPlot('returnComparison', [returnComparison], returnComparisonLayout);
            }

            // Trend Analysis Chart
            if (data.trend_analysis.dates && data.trend_analysis.dates.length > 0) {
                const trendTrace = {
                    x: data.trend_analysis.dates,
                    y: data.trend_analysis.values,
                    type: 'scatter',
                    mode: 'lines+markers',
                    line: {
                        color: data.trend_analysis.values.map(val => val >= 0 ? '#6366F1' : '#EF4444'),
                        width: 3
                    },
                    marker: {
                        size: 8,
                        color: data.trend_analysis.values.map(val => val >= 0 ? '#6366F1' : '#EF4444')
                    },
                    name: 'Cumulative Returns',
                    hovertemplate: '%{x}: %{y:.2f}%<extra></extra>'
                };

                const trendLayout = {
                    ...darkTheme,
                    title: { text: 'Cumulative Returns Trend' },
                    xaxis: {
                        title: 'Time',
                        ...darkTheme.xaxis
                    },
                    yaxis: {
                        title: 'Cumulative Returns (%)',
                        ticksuffix: '%',
                        ...darkTheme.yaxis
                    },
                    showlegend: true,
                    margin: { t: 50, r: 50, b: 50, l: 50 }
                };

                Plotly.newPlot('trendAnalysisChart', [trendTrace], trendLayout);
            }
            $('.loading-overlay').remove();
        })
        .fail(function(jqXHR, textStatus, errorThrown) {
            console.error('Failed to load fund details:', textStatus, errorThrown);
            $('#fundDetails').addClass('hidden');
            chartContainers.forEach(containerId => {
                $(`#${containerId}`).html(`
                    <div class="text-center p-4 text-gray-400">
                        Failed to load chart data. Please try again.
                    </div>
                `);
            });
        });
}

    $('#generateReportBtn').click(function() {
    const clientName = $('#clientName').val();
    const riskProfile = $('#riskProfile').val();
    const portfolioType = $('#portfolioType').val();
    const holdingDuration = $('#holdingDuration').val();
    const sipTenure = $('#sipTenure').val();

    if (!clientName || !riskProfile || !portfolioType || !holdingDuration || !sipTenure) {
        alert('Please fill in all required fields');
        return;
    }

    const fundsData = [];
    let hasEmptyAmount = false;

    $('.selected-fund-item').each(function() {
        const fund = $(this).find('.fund-amount').data('fund');
        const amount = $(this).find('.fund-amount').val();
        const investmentType = $(this).find('.investment-type').val();
        const sipDate = $(this).find('.sip-date').val();

        if (!amount) {
            hasEmptyAmount = true;
            return false;
        }

        fundsData.push({
            fund,
            amount: parseFloat(amount),
            investmentType,
            sipDate: investmentType === 'monthly' ? sipDate : 'NA'
        });
    });

    if (hasEmptyAmount) {
        alert('Please enter investment amount for all selected funds');
        return;
    }

    const { totalMonthly, totalLumpsum } = calculateTotalInvestments();

    const reportData = {
        clientName,
        riskProfile,
        portfolioType,
        holdingDuration,
        sipTenure,
        totalMonthly,
        totalLumpsum,
        funds: fundsData
    };

    // Show loading state
    const btn = $(this);
    const originalText = btn.text();
    btn.prop('disabled', true)
       .addClass('opacity-50 cursor-not-allowed')
       .html(`
           <span class="generate-report-loader"></span>
           Generating Report...
       `);

    // Send to server
    $.ajax({
        url: '/mf/api/generate-report',
        method: 'POST',
        data: JSON.stringify(reportData),
        contentType: 'application/json',
        success: function(response) {
            // Download PDF
            const byteCharacters = atob(response.pdf);
            const byteNumbers = new Array(byteCharacters.length);
            for (let i = 0; i < byteCharacters.length; i++) {
                byteNumbers[i] = byteCharacters.charCodeAt(i);
            }
            const byteArray = new Uint8Array(byteNumbers);
            const blob = new Blob([byteArray], { type: 'application/pdf' });

            const url = window.URL.createObjectURL(blob);
            const link = document.createElement('a');
            link.href = url;
            link.download = `${clientName}_Portfolio_Allocation.pdf`;
            document.body.appendChild(link);
            link.click();
            document.body.removeChild(link);
            window.URL.revokeObjectURL(url);
        },
        error: function(xhr, status, error) {
            console.error('Error generating report:', error);
            alert('Failed to generate report. Please try again.');
        },
        complete: function() {
            btn.prop('disabled', false)
               .removeClass('opacity-50 cursor-not-allowed')
               .html(originalText);
        }
    });
});

function validateReportForm() {
    // Required input fields
    const clientName = $('#clientName').val();
    const riskProfile = $('#riskProfile').val();
    const portfolioType = $('#portfolioType').val();
    const holdingDuration = $('#holdingDuration').val();
    const sipTenure = $('#sipTenure').val();

    // Check if any selected funds exist
    const hasFunds = selectedFunds.size > 0;

    // Check if all selected funds have amounts
    let allFundsHaveValues = true;
    let allSipFundsHaveDates = true;

    $('.selected-fund-item').each(function() {
        const amount = $(this).find('.fund-amount').val();
        const investmentType = $(this).find('.investment-type').val();
        const sipDate = $(this).find('.sip-date').val();

        if (!amount || amount <= 0) {
            allFundsHaveValues = false;
        }

        if (investmentType === 'monthly' && (!sipDate || sipDate < 1 || sipDate > 31)) {
            allSipFundsHaveDates = false;
        }
    });

    // Check if all conditions are met
    const isFormValid = clientName &&
                        riskProfile &&
                        portfolioType &&
                        holdingDuration &&
                        sipTenure &&
                        hasFunds &&
                        allFundsHaveValues &&
                        allSipFundsHaveDates;

    // Enable or disable the button based on validation
    const generateReportBtn = $('#generateReportBtn');

    if (isFormValid) {
        generateReportBtn.prop('disabled', false)
            .removeClass('opacity-50 cursor-not-allowed bg-gray-500')
            .addClass('bg-blue-500 hover:bg-blue-600');
    } else {
        generateReportBtn.prop('disabled', true)
            .addClass('opacity-50 cursor-not-allowed bg-gray-500')
            .removeClass('bg-blue-500 hover:bg-blue-600');
    }

    return isFormValid;
}

// Function to attach input event listeners to all form elements
function setupFormValidation() {
    // Attach event listeners to all form inputs
    $('#clientName, #riskProfile, #portfolioType, #holdingDuration, #sipTenure').on('input change', validateReportForm);

    // Initial validation
    validateReportForm();
}

// Update the updateSelectedFundsList function to trigger validation
function updateSelectedFundsList() {
    const selectedFundsDiv = $('#selectedFunds');
    selectedFundsDiv.empty();

    if (selectedFunds.size === 0) {
        $('#generateReportBtn').prop('disabled', true)
            .addClass('opacity-50 cursor-not-allowed bg-gray-500')
            .removeClass('bg-blue-500 hover:bg-blue-600');
    }

    selectedFunds.forEach(fund => {
        selectedFundsDiv.append(`
            <div class="selected-fund-item p-4 bg-gray-800 rounded-lg">
                <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
                    <div class="text-gray-200">${fund}</div>
                    <div class="flex space-x-2">
                        <input type="number"
                               class="fund-amount w-full px-3 py-1 rounded-md bg-gray-700 text-white"
                               placeholder="Amount"
                               min="0"
                               data-fund="${fund}">
                        <select class="investment-type w-full px-3 py-1 rounded-md bg-gray-700 text-white"
                                data-fund="${fund}">
                            <option value="lumpsum">Lumpsum Investment</option>
                            <option value="monthly">Monthly Investment</option>
                        </select>
                        <input type="number"
                               class="sip-date w-full px-3 py-1 rounded-md bg-gray-700 text-white"
                               placeholder="SIP Date"
                               min="1"
                               max="31"
                               data-fund="${fund}"
                               disabled>
                    </div>
                    <div class="flex justify-end">
                        <button onclick="toggleFundSelection('${fund}', event)"
                                class="remove-fund-btn">
                            Remove
                        </button>
                    </div>
                </div>
            </div>
        `);
    });

    // Add event listener to enable/disable SIP date based on investment type
    $('.investment-type').on('change', function() {
        const sipDateInput = $(this).closest('.selected-fund-item').find('.sip-date');
        if ($(this).val() === 'monthly') {
            sipDateInput.prop('disabled', false);
        } else {
            sipDateInput.prop('disabled', true);
            sipDateInput.val('');
        }
        validateReportForm();
    });

    // Add event listeners to new fund amount inputs and SIP date inputs
    $('.fund-amount, .sip-date').on('input change', validateReportForm);

    // Revalidate the form
    validateReportForm();
}

// Update the document ready function
$(document).ready(function() {
    $('#searchInput').on('input', debounce(searchFunds, 300));
    $('#sectorFilter').on('change', searchFunds);

    // Initialize validation
    setupFormValidation();

    $('#clearSelectionBtn').click(function() {
        selectedFunds.clear();
        updateSelectedFundsList();
        searchFunds();
    });
});

// Remove the click handler from the document.ready section
$(document).ready(function() {
    $('#searchInput').on('input', debounce(searchFunds, 300));
    $('#sectorFilter').on('change', searchFunds);

    // Initialize generate report button state
    const generateReportBtn = $('#generateReportBtn');
    generateReportBtn.prop('disabled', true)
        .addClass('opacity-50 cursor-not-allowed bg-gray-500')
        .removeClass('bg-blue-500 hover:bg-blue-600');

    $('#clearSelectionBtn').click(function() {
        selectedFunds.clear();
        updateSelectedFundsList();
        searchFunds();
    });
});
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

@mf_bp.route('/')
def index():
    # Authentication check
    if 'username' not in session:
        return redirect(url_for('login'))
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
    sectors = sorted(df['Sector'].unique())
    return render_template_string(MF_HTML_TEMPLATE, sectors=sectors)

@mf_bp.route('/api/search')
# @login_required
def search_funds():
    search_term = request.args.get('search', '').lower()
    sector_filter = request.args.get('sector', '')

    filtered_df = df.copy()

    if sector_filter:
        filtered_df = filtered_df[filtered_df['Sector'] == sector_filter]

    if search_term:
        filtered_df = filtered_df[filtered_df['Funds'].str.lower().str.contains(search_term)]

    return jsonify(filtered_df[['Funds', 'Sector', 'Category']].to_dict('records'))

@mf_bp.route('/api/fund/<fund_name>')
# @login_required
def get_fund_details(fund_name):
    try:
        fund_data = df[df['Funds'] == fund_name].iloc[0]

        # Calculate rolling volatility
        ar_columns = [col for col in df.columns if col.startswith('AR_')]
        returns = [float(fund_data[col]) for col in ar_columns if pd.notna(fund_data[col])]
        volatility = np.std(returns) if returns else None

        # Calculate risk-adjusted returns
        avg_return = np.mean(returns) if returns else None

        # Filter out years with no data for performance
        performance_data = [(year.replace('AR_', ''), float(fund_data[col]))
                          for year, col in zip([year.replace('AR_', '') for year in ar_columns], ar_columns)
                          if pd.notna(fund_data[col])]

        # Prepare SIP returns, filtering out zeros and NA values
        sip_periods = ['3_Yr_SIP_Ret', '5_Yr_SIP_Ret', '10_Yr_SIP_Ret', '15_Yr_SIP_Ret', '20_Yr_SIP_Ret']
        sip_data = [(period.split('_')[0] + 'Y', float(fund_data[period]))
                    for period in sip_periods
                    if pd.notna(fund_data[period]) and float(fund_data[period]) != 0]

        # Handle volatility data
        high_nav = float(fund_data['52_Week_High_NAV']) if pd.notna(fund_data['52_Week_High_NAV']) else None
        low_nav = float(fund_data['52_Week_Low_NAV']) if pd.notna(fund_data['52_Week_Low_NAV']) else None

        response_data = {
            'general_info': {
                'Fund_Name': fund_data['Funds'],
                'Sector': fund_data['Sector'] if pd.notna(fund_data['Sector']) else 'N/A',
                'Category': fund_data['Category'] if pd.notna(fund_data['Category']) else 'N/A',
                'Launch_Date': fund_data['Launch'].strftime('%Y-%m-%d') if pd.notna(fund_data['Launch']) else 'N/A'
            },
            'performance': {
                'years': [data[0] for data in performance_data],
                'returns': [data[1] for data in performance_data]
            },
            'sip_analysis': {
                'periods': [data[0] for data in sip_data],
                'returns': [data[1] for data in sip_data]
            },
            'volatility': {
                'values': [high_nav, low_nav] if high_nav is not None and low_nav is not None else None
            },
            'risk_return': {
                'risk': [volatility] if volatility is not None else None,
                'return': [avg_return] if avg_return is not None else None
            },
            'trend_analysis': {
                'dates': [data[0] for data in performance_data],
                'values': np.cumsum([data[1] for data in performance_data]).tolist() if performance_data else []
            }
        }

        return jsonify(response_data)
    except Exception as e:
        return jsonify({'error': str(e)}), 400

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak, Table, TableStyle, Image
from reportlab.pdfgen import canvas
from io import BytesIO
from datetime import datetime
from PIL import Image as PILImage
import plotly.io as pio
from reportlab.lib.utils import ImageReader
import logging
import textwrap
import pandas as pd

class ProfessionalPDFGenerator:
    def __init__(self, company_details=None):
        self.width, self.height = letter
        self.company_details = company_details or {
            'name': 'Plan With Robin',
            'email': 'contact@planwithrobin.in',
            'contact': '+91 9665652923',
            'website': 'www.planwithrobin.in',
            'accent_color': [0.00000, 0.44314, 0.73725]
        }
        
        # Use the accent color from company details
        accent_color = self.company_details.get('accent_color', [0.00000, 0.44314, 0.73725])
        
        # Updated color palette for light theme
        self.COLORS = {
            'background': (1, 1, 1),
            'primary_text': (0, 0, 0),
            'secondary_text': (0.3, 0.3, 0.4),
            'accent': tuple(accent_color),
            'highlight': (0.95, 0.6, 0.2),
            'footer': (1, 96/255, 98/255),
            'derrise_color': (1, 96/255, 98/255),
            'white_background': (1, 1, 1),
            'black_text': (0, 0, 0),
            'table_header': (0.2, 0.6, 0.86),
            'table_row_odd': (0.95, 0.95, 0.95),
            'table_row_even': (1, 1, 1)
        }

    def create_investment_scenario_chart(self, fund_input, tenure):
        """Modified chart creation with enhanced formatting, volatility, and consistent styling for light theme"""
        investment_amount = float(fund_input['amount'])
        investment_type = fund_input['investmentType']
        fund_avg_return = df[df['Funds'] == fund_input['fund']]['Avg_AR_Returns'].iloc[0]

        scenarios = {
            'Past Avg. Returns': fund_avg_return,
            'Expected': 12.0,
            'Conservative': 9.0,
            'Fixed Deposit': 7.0,
        }

        # Updated colors for light theme
        colors = {
            'Past Avg. Returns': '#0066CC',  # Darker blue
            'Expected': '#008800',          # Darker green
            'Conservative': '#8800CC',      # Darker purple
            'Fixed Deposit': '#DD0000'      # Darker red
        }

        fig = go.Figure()
        max_values = []
        all_labels = []

        # Determine which years to show labels for based on the pattern
        years_to_label = determine_years_to_label(tenure)

        for idx, (scenario, cagr) in enumerate(scenarios.items()):
            annual_rate = cagr / 100
            monthly_rate = annual_rate / 12
            months = tenure * 12

            if investment_type == 'lumpsum':
                # Calculate yearly values for lump sum
                yearly_values = [investment_amount * (1 + annual_rate) ** year
                            for year in range(1, tenure + 1)]
            else:
                # Calculate yearly values for SIP
                yearly_values = [
                    investment_amount * ((1 + monthly_rate)**(year * 12) - 1) / monthly_rate * (1 + monthly_rate)
                    for year in range(1, tenure + 1)
                ]

            if scenario != 'Fixed Deposit':
                # Add volatility for non-FD scenarios
                monthly_values, yearly_point_values = add_monthly_volatility(yearly_values, base_volatility=0.15)

                total_months = len(monthly_values)
                months_x = np.linspace(1, tenure, total_months)

                fig.add_trace(go.Scatter(
                    x=months_x,
                    y=monthly_values,
                    name=f'{scenario} ({cagr:.1f}% CAGR)',
                    mode='lines',
                    line=dict(
                        color=colors[scenario],
                        width=1.5,
                        dash='solid'
                    ),
                    hovertemplate='%{x:.1f} Years<br>Balance: %{text}<extra></extra>',
                    text=[format_indian_number(val) for val in monthly_values]
                ))

                # Only add to all_labels if the year is in years_to_label
                year_labels = [f'Year {year}' for year in range(1, tenure + 1)]
                for year_idx, (year, value) in enumerate(zip(year_labels, yearly_point_values)):
                    # year_idx is 0-based, so add 1 to get the actual year number
                    if (year_idx + 1) in years_to_label:
                        all_labels.append({
                            'year': year,
                            'value': value,
                            'color': colors[scenario],
                            'text': format_indian_number(value),
                            'order_priority': len(scenarios) - 1 - idx
                        })

                max_values.extend(monthly_values)

            else:
                # Fixed Deposit scenario - no volatility
                year_labels = [f'Year {year}' for year in range(1, tenure + 1)]
                fig.add_trace(go.Scatter(
                    x=list(range(1, tenure + 1)),
                    y=yearly_values,
                    name=f'{scenario} ({cagr:.1f}% CAGR)',
                    mode='lines',
                    line=dict(
                        color=colors[scenario],
                        width=1.5,
                        dash='dash'
                    ),
                    hovertemplate='%{x} Years<br>Balance: %{text}<extra></extra>',
                    text=[format_indian_number(val) for val in yearly_values]
                ))

                # Only add to all_labels if the year is in years_to_label
                for year_idx, (year, value) in enumerate(zip(year_labels, yearly_values)):
                    # year_idx is 0-based, so add 1 to get the actual year number
                    if (year_idx + 1) in years_to_label:
                        all_labels.append({
                            'year': year,
                            'value': value,
                            'color': colors[scenario],
                            'text': format_indian_number(value),
                            'order_priority': len(scenarios) - 1 - idx
                        })

                max_values.extend(yearly_values)

        # Add markers for ALL yearly points (not just labeled ones)
        for scenario, color in colors.items():
            yearly_points = []
            for year in range(1, tenure + 1):
                # Find the corresponding yearly values for this scenario
                if scenario != 'Fixed Deposit':
                    if investment_type == 'lumpsum':
                        value = investment_amount * (1 + scenarios[scenario]/100) ** year
                    else:
                        monthly_rate = scenarios[scenario]/100/12
                        value = investment_amount * ((1 + monthly_rate)**(year * 12) - 1) / monthly_rate * (1 + monthly_rate)
                else:
                    if investment_type == 'lumpsum':
                        value = investment_amount * (1 + scenarios[scenario]/100) ** year
                    else:
                        monthly_rate = scenarios[scenario]/100/12
                        value = investment_amount * ((1 + monthly_rate)**(year * 12) - 1) / monthly_rate * (1 + monthly_rate)

                yearly_points.append(value)

            # Add all yearly points as markers
            fig.add_trace(go.Scatter(
                x=list(range(1, tenure + 1)),
                y=yearly_points,
                mode='markers',
                marker=dict(
                    size=8,
                    symbol='circle',
                    color=color,
                    line=dict(color='white', width=1)  # Changed from dark to white outline
                ),
                showlegend=False,
                hoverinfo='skip'
            ))

        overall_max = max(max_values)

        # Calculate tick values
        tick_count = 6
        tick_values = np.linspace(0, overall_max, tick_count)

        # Sort labels by year and priority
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
                    font=dict(family='Arial', size=20, color=label['color']),
                    bgcolor='rgba(255, 255, 255, 0.9)',  # Changed to white background with 0.9 opacity
                    bordercolor=label['color'],
                    borderwidth=1,
                    borderpad=4,
                    xanchor='center',
                    yanchor='bottom'
                )

        fig.update_layout(
            title=dict(
                text='Expected Annual Returns',
                font=dict(size=24, color='#333333')  # Changed to dark text
            ),
            xaxis_title=dict(text='Time Period', font=dict(color='#333333')),  # Changed to dark text
            yaxis_title=dict(text='Portfolio Value', font=dict(color='#333333')),  # Changed to dark text
            template='plotly',  # Changed from plotly_dark to plotly
            showlegend=True,
            yaxis=dict(
                showgrid=True,  # Changed to show grid
                gridcolor='rgba(0,0,0,0.1)',  # Light gray grid
                tickfont=dict(color='#333333', size=18),  # Changed to dark text
                tickmode='array',
                title_font=dict(size=18),
                tickvals=tick_values,
                ticktext=[format_indian_number(val) for val in tick_values],
            ),
            plot_bgcolor='#FFFFFF',  # Changed to white background
            paper_bgcolor='#FFFFFF',  # Changed to white background
            xaxis=dict(
                showgrid=True,  # Changed to show grid
                gridcolor='rgba(0,0,0,0.1)',  # Light gray grid
                tickfont=dict(color='#333333', size=18),  # Changed to dark text
                tickmode='array',
                title_font=dict(size=18),
                tickvals=list(range(1, tenure + 1)),
                ticktext=[f'Year {i}' for i in range(1, tenure + 1)],
            ),
            legend=dict(
                bgcolor='rgba(255, 255, 255, 0.9)',  # Changed to white background with opacity
                bordercolor='#CCCCCC',  # Light gray border
                borderwidth=1,
                font=dict(
                    family='Arial',
                    size=18,
                    color='#333333'  # Changed to dark text
                ),
                yanchor='top',
                y=0.99,
                xanchor='left',
                x=0.01
            ),
            margin=dict(t=60, l=100, r=100, b=60),
            hovermode='x unified',
        )

        return fig

    def generate_MF_report(self, data, logo_path):
        buffer = BytesIO()
        c = canvas.Canvas(buffer, pagesize=letter)

        self._create_cover_page(c, data, logo_path)
        self._create_allocation_page(c, data)
        self._create_fund_pages(c, data)
        self._create_disclaimer_page(c)

        c.save()
        buffer.seek(0)
        return buffer

    def _set_background(self, canvas, is_first_page=False):
        # Always white background for all pages
        canvas.setFillColorRGB(*self.COLORS['white_background'])
        canvas.rect(0, 0, self.width, self.height, fill=1, stroke=0)

    def _get_user_logo_path(self, username):
        if not username:
            return None
        
        # Load status.json
        status_path = resource_path('status.json')
        try:
            with open(status_path, 'r') as f:
                users = json.load(f)
            # Find the current user
            for user in users:
                if user['username'] == username:
                    # Use logo_pdf for PDF generation
                    logo_path = user.get('logo_pdf')
                    if logo_path:
                        return resource_path(logo_path)
        except Exception as e:
            print(f"Error loading user logo: {e}")
        return None

    def _add_page_header(self, canvas, title, is_first_page=False):
        # Get logo path from user data
        username = session.get('username')
        logo_path = self._get_user_logo_path(username)
        
        """Add professional page header with title and logo."""
        canvas.saveState()
        canvas.setStrokeColorRGB(*self.COLORS['accent'])
        canvas.setFillColorRGB(*self.COLORS['black_text'])

        canvas.setLineWidth(2)
        canvas.line(50, self.height-80, self.width-50, self.height-80)
        canvas.setFont("Helvetica-Bold", 16)
        canvas.drawString(50, self.height-50, title)

        # Add logo on the right side
        try:
            if logo_path and os.path.exists(logo_path):
                # Calculate logo dimensions for header
                img = PILImage.open(logo_path)
                logo_width, logo_height = img.size

                # Set maximum dimensions for header logo
                max_header_logo_width = 120
                max_header_logo_height = 25

                # Calculate scale factor
                width_scale = max_header_logo_width / logo_width
                height_scale = max_header_logo_height / logo_height
                scale_factor = min(width_scale, height_scale)

                # Calculate new dimensions
                new_logo_width = int(logo_width * scale_factor)
                new_logo_height = int(logo_height * scale_factor)

                # Position logo on the right side
                logo_x_position = self.width - 50 - new_logo_width
                logo_y_position = self.height - 50 - new_logo_height + 15

                canvas.drawImage(logo_path, logo_x_position, logo_y_position,
                            width=new_logo_width, height=new_logo_height)
            else:
                # Fallback to company name text
                canvas.setFont("Helvetica", 10)
                canvas.setFillColorRGB(0.4, 0.4, 0.4)
                company_name = self.company_details.get('name', 'Plan With Robin')
                text_width = canvas.stringWidth(company_name, "Helvetica", 10)
                canvas.drawString(self.width-50-text_width, self.height-50, company_name)
        except Exception as e:
            # Fallback to company name text if there's any error with the logo
            canvas.setFont("Helvetica", 10)
            canvas.setFillColorRGB(0.4, 0.4, 0.4)
            company_name = self.company_details.get('name', 'Plan With Robin')
            text_width = canvas.stringWidth(company_name, "Helvetica", 10)
            canvas.drawString(self.width-50-text_width, self.height-50, company_name)

        canvas.restoreState()

    def _add_page_footer(self, canvas, is_last_page=False):
        """Add a centered footer to the page. If last page, use Derrise copyright."""
        canvas.saveState()
        canvas.setFont("Helvetica", 10)
        if is_last_page:
            prefix = "Developed by © 2025 "
            derrise_text = "Derrise"
            suffix = ". All rights reserved."
            prefix_width = canvas.stringWidth(prefix, "Helvetica", 10)
            derrise_width = canvas.stringWidth(derrise_text, "Helvetica", 10)
            suffix_width = canvas.stringWidth(suffix, "Helvetica", 10)
            total_width = prefix_width + derrise_width + suffix_width
            start_x = (self.width - total_width) / 2
            canvas.setFillColorRGB(*self.COLORS['black_text'])
            canvas.drawString(start_x, 30, prefix)
            canvas.setFillColorRGB(*self.COLORS['derrise_color'])
            canvas.drawString(start_x + prefix_width, 30, derrise_text)
            canvas.setFillColorRGB(*self.COLORS['black_text'])
            canvas.drawString(start_x + prefix_width + derrise_width, 30, suffix)
        else:
            company_name = self.company_details.get('name', 'Plan With Robin')
            email = self.company_details.get('email', 'contact@planwithrobin.in')
            contact = self.company_details.get('contact', '+91 9665652923')
            website = self.company_details.get('website', 'www.planwithrobin.in')
            footer_text = f"{company_name} | {email} | {contact} | {website}"
            footer_width = canvas.stringWidth(footer_text, "Helvetica", 10)
            canvas.setFillColorRGB(*self.COLORS['black_text'])
            canvas.drawString((self.width - footer_width) / 2, 30, footer_text)
        canvas.restoreState()

    def _create_cover_page(self, canvas, data, logo_path):
        self._set_background(canvas, is_first_page=True)
        width, height = letter

        today_date = datetime.today().strftime("%B %d, %Y")

        # Use the company details
        company_name = self.company_details.get('name', 'Plan With Robin')
        email = self.company_details.get('email', 'contact@planwithrobin.in')
        contact = self.company_details.get('contact', '+91 9665652923')
        website = self.company_details.get('website', 'www.planwithrobin.in')
        
        # Add logo
        if logo_path and os.path.exists(logo_path):
            img = PILImage.open(logo_path)
            logo_width, logo_height = img.size
            max_logo_width = 250
            scale_factor = max_logo_width / logo_width
            new_logo_width = max_logo_width
            new_logo_height = int(logo_height * scale_factor)

            x_position = (self.width - new_logo_width) / 2
            canvas.drawImage(logo_path, x_position, self.height - 280,
                        width=new_logo_width, height=new_logo_height)

        # Title
        canvas.setFont("Helvetica-Bold", 48)
        canvas.setFillColorRGB(*self.COLORS['accent'])
        title_text = "Portfolio Allocation"
        title_width = canvas.stringWidth(title_text, "Helvetica-Bold", 48)
        canvas.drawString((self.width - title_width) / 2, self.height - 350, title_text)

        canvas.setFont("Helvetica", 16)
        canvas.setFillColorRGB(*self.COLORS['accent'])

        date_width = canvas.stringWidth(today_date, "Helvetica", 16)
        canvas.drawString((width - date_width) / 2, height - 380, today_date)

        # Client Details Section inside a rectangular box
        details_section_width = 450
        section_x = (self.width - details_section_width) / 2

        # Draw the rectangular box with increased height
        canvas.setStrokeColorRGB(0.05, 0.05, 0.1)
        canvas.setLineWidth(1.5)
        box_y = self.height - 700  # Position of the box
        box_height = 280  # Increased height
        canvas.rect(section_x, box_y, details_section_width, box_height, fill=0, stroke=1)

        # Calculate monthly investment per annum
        monthly_per_annum = float(data['totalMonthly']) * 12

        # Client Details with professional formatting and adjusted spacing
        details = [
            ("Client Name", data['clientName']),
            ("Risk Profile", data['riskProfile']),
            ("Portfolio Type", data['portfolioType']),
            ("Recommended Holding", f"{data['holdingDuration']}"),
            ("Total Monthly Investment", f"Rs. {data['totalMonthly']:,.2f}"),
            ("Total Monthly Investment", f"Rs. {monthly_per_annum:,.2f}"),
            ("Per Annum", ""),  # Keep as separate entry but will be handled with same x-alignment
            ("Total Lumpsum Investment", f"Rs. {data['totalLumpsum']:,.2f}")
        ]

        # Start position moved down in the box
        y_position = box_y + box_height - 30
        label_x = section_x + 35  # Consistent x position for all labels
        value_x = section_x + 235

        # Consistent spacing between lines
        line_spacing = 35

        for i, (label, value) in enumerate(details):
            if label == "Per Annum":
                # Handle "Per Annum" with same x-alignment but reduced y-spacing
                canvas.setFont("Helvetica-Bold", 13)
                canvas.setFillColorRGB(0.2, 0.2, 0.3)
                canvas.drawString(label_x, y_position + 15, f"{label}")  # Same x position as other labels
                y_position -= 15  # Smaller y-spacing for this line only
            else:
                canvas.setFont("Helvetica-Bold", 13)
                canvas.setFillColorRGB(0.2, 0.2, 0.3)
                canvas.drawString(label_x, y_position, f"{label}:")

                if value:  # Only draw value if it exists
                    canvas.setFont("Helvetica", 13)
                    canvas.setFillColorRGB(0.1, 0.1, 0.2)
                    canvas.drawString(value_x, y_position, str(value))
                y_position -= line_spacing

        canvas.setFillColorRGB(*self.COLORS['accent'])
        footer_text = f"{company_name} | {email} | {contact} | {website}"
        footer_width = canvas.stringWidth(footer_text, "Helvetica", 10)
        canvas.setFont("Helvetica", 10)
        canvas.drawString((self.width - footer_width) / 2, 50, footer_text)

        canvas.showPage()

    def _create_allocation_page(self, canvas, data):
        self._set_background(canvas)
        self._add_page_header(canvas, "Portfolio Allocation")

        # Starting position for content
        y_position = self.height - 150

        # Calculate total investment and allocations
        total_investment = sum(float(fund['amount']) for fund in data['funds'])

        # Prepare sector allocation
        sector_allocation = {}
        for fund in data['funds']:
            amount = float(fund['amount'])
            fund_data = next((f for f in data.get('funds_data', []) if f['name'] == fund['fund']), None)
            sector = fund_data['sector'] if fund_data else 'Unspecified'
            sector_allocation[sector] = sector_allocation.get(sector, 0) + amount

        # Sector-wise Allocation Header
        canvas.setFont("Helvetica-Bold", 16)
        canvas.setFillColorRGB(*self.COLORS['black_text'])
        canvas.drawString(50, y_position, "Sector-wise Allocation")

        # Create improved pie chart
        try:
            sectors = list(sector_allocation.keys())
            values = [sector_allocation[s] for s in sectors]
            percentages = [(v/total_investment)*100 for v in values]

            # Use a more appealing color palette
            pie_colors = ['#2E86DE', '#20bf6b', '#eb3b5a', '#f7b731', '#8854d0', '#26de81']

            # Modified pie chart section
            fig = go.Figure(data=[go.Pie(
                labels=sectors,
                values=[round(p) for p in percentages],
                textposition='outside',
                textinfo='label+percent',
                texttemplate='%{label}<br>%{percent}',
                textfont=dict(size=14, color='black'),  # Changed to black text
                hole=0.4,
                showlegend=False,
                pull=[0.05] * len(sectors),  # Slightly pull all sectors for better label placement
                marker=dict(
                    colors=pie_colors,
                    line=dict(color='#ffffff', width=1)
                ),
            )])

            fig.update_layout(
                width=400,  # Increased width to accommodate external labels
                height=400,  # Increased height to accommodate external labels
                margin=dict(l=50, r=50, t=50, b=50),  # Increased margins for labels
                paper_bgcolor='#ffffff',  # Changed to white background
                plot_bgcolor='#ffffff',  # Changed to white background
                font=dict(color='black'),  # Changed to black text
                annotations=[
                    dict(
                        showarrow=True,
                        arrowcolor='black',  # Changed to black
                        arrowsize=0.5,
                        arrowwidth=1,
                        arrowhead=2,
                    )
                ]
            )

            # Add connector lines styling
            fig.update_traces(
                textposition='outside',
                hoverinfo='label+percent',
                textfont_size=12,
            )

            # Increase DPI for better resolution
            img_bytes = fig.to_image(format="png", scale=2.0)
            img_buffer = BytesIO(img_bytes)

            # Draw pie chart in top right
            canvas.drawImage(ImageReader(img_buffer),
                        self.width-300, y_position-160,  # Adjusted position
                        width=200, height=180)  # Slightly smaller rendering size

        except Exception as e:
            logging.error(f"Error creating pie chart: {str(e)}")

        # Display sector allocations
        y_position -= 30
        canvas.setFont("Helvetica", 11)
        for sector, amount in sector_allocation.items():
            percentage = (amount / total_investment) * 100
            canvas.setFont("Helvetica-Bold", 11)
            canvas.setFillColorRGB(*self.COLORS['black_text'])
            canvas.drawString(70, y_position, f"{sector}")
            canvas.setFont("Helvetica", 11)
            canvas.drawString(70, y_position - 15, f"Rs {amount:,.2f} ({round(percentage)}%)")
            y_position -= 30

        # Fund Details Table
        y_position = self.height - 350
        canvas.setFont("Helvetica-Bold", 16)
        canvas.setFillColorRGB(*self.COLORS['black_text'])
        canvas.drawString(50, y_position, "Fund Details")

        # Table settings
        margin = 40
        available_width = self.width - (2 * margin)
        col_widths = [
            available_width * 0.28,  # Fund Name
            available_width * 0.12,  # Amount
            available_width * 0.12,  # Sector
            available_width * 0.12,  # Category
            available_width * 0.12,  # SIP Date
            available_width * 0.12,  # Duration
            available_width * 0.12   # Investment
        ]

        headers = ["Fund Name", "Amount", "Sector", "Category", "SIP Date", "Duration", "Investment"]
        row_height = 22  # Slightly reduced row height for more compact look

        # Reduced gap before table header
        y_position -= 10  # Minimal spacing after section title

        # Draw table header with new background color
        canvas.setFillColorRGB(*self.COLORS['table_header'])  # Using lighter blue for header
        canvas.rect(margin, y_position - row_height, sum(col_widths), row_height, fill=1)

        # Draw headers with improved styling
        current_x = margin
        canvas.setFillColorRGB(1, 1, 1)  # White text for better contrast
        canvas.setFont("Helvetica-Bold", 10)  # Slightly larger font for headers
        for header, width in zip(headers, col_widths):
            # Center text in header cells
            text_width = canvas.stringWidth(header, "Helvetica-Bold", 10)
            x_centered = current_x + (width - text_width) / 2
            canvas.drawString(x_centered, y_position - 15, header)
            current_x += width

        # Draw table rows
        y_position -= row_height  # Move directly to first row

        def wrap_text(text, width, font_name, font_size):
            canvas.setFont(font_name, font_size)
            words = text.split()
            lines = []
            current_line = []
            current_width = 0

            for word in words:
                word_width = canvas.stringWidth(word + " ", font_name, font_size)
                if current_width + word_width <= width - 10:
                    current_line.append(word)
                    current_width += word_width
                else:
                    if current_line:
                        lines.append(" ".join(current_line))
                    current_line = [word]
                    current_width = word_width

            if current_line:
                lines.append(" ".join(current_line))
            return lines

        # Calculate total height needed for table
        total_height = 0
        for fund in data['funds']:
            fund_name_lines = wrap_text(fund['fund'], col_widths[0], "Helvetica", 9)
            total_height += max(22, len(fund_name_lines) * 12)

        # Check if table will fit on page
        if y_position - total_height < 50:
            canvas.showPage()
            self._set_background(canvas)
            y_position = self.height - 100

        # Modified row rendering with proper vertical centering
        alternate_row = True
        row_heights = []

        # First pass to calculate row heights
        for fund in data['funds']:
            max_lines = 1
            # Check fund name lines
            fund_name_lines = wrap_text(fund['fund'], col_widths[0], "Helvetica", 9)
            max_lines = max(max_lines, len(fund_name_lines))
            row_heights.append(max_lines * 12 + 8)  # 12pt per line + 8px padding

        for row_idx, fund in enumerate(data['funds']):
            fund_data = next((f for f in data.get('funds_data', []) if f['name'] == fund['fund']), None)

            # Get calculated row height
            row_height = row_heights[row_idx]

            # Draw row background
            if alternate_row:
                canvas.setFillColorRGB(*self.COLORS['table_row_odd'])
            else:
                canvas.setFillColorRGB(*self.COLORS['table_row_even'])
            canvas.rect(margin, y_position - row_height, sum(col_widths), row_height, fill=1)

            current_x = margin
            canvas.setFillColorRGB(*self.COLORS['black_text'])

            # Fund name (wrapped and centered)
            fund_name_lines = wrap_text(fund['fund'], col_widths[0], "Helvetica", 9)
            text_block_height = len(fund_name_lines) * 12
            vertical_offset = (row_height - text_block_height) / 2

            for line_idx, line in enumerate(fund_name_lines):
                line_width = canvas.stringWidth(line, "Helvetica", 9)
                x_centered = current_x + (col_widths[0] - line_width) / 2
                y_pos = y_position - vertical_offset - (line_idx * 12) - 6
                canvas.drawString(x_centered, y_pos, line)

            # Move to next column
            current_x += col_widths[0]

            # Process other columns with the same vertical centering logic
            row_data = [
                f"Rs {float(fund['amount']):,.2f}",
                fund_data['sector'] if fund_data else 'N/A',
                fund_data['category'] if fund_data else 'N/A',
                fund['sipDate'] if fund['investmentType'] == 'monthly' else 'NA',
                f"{data['sipTenure']} Yrs",
                str(fund['investmentType'])
            ]

            for value, width in zip(row_data, col_widths[1:]):
                text = str(value)
                if len(text) > 15:
                    text = text[:12] + "..."

                lines = wrap_text(text, width, "Helvetica", 9)
                text_block_height = len(lines) * 12
                vertical_offset = (row_height - text_block_height) / 2

                for line_idx, line in enumerate(lines):
                    line_width = canvas.stringWidth(line, "Helvetica", 9)
                    x_centered = current_x + (width - line_width) / 2
                    y_pos = y_position - vertical_offset - (line_idx * 12) - 6
                    canvas.drawString(x_centered, y_pos, line)

                current_x += width

            # Draw subtle cell borders
            x = margin
            canvas.setStrokeColorRGB(0.8, 0.8, 0.8)  # Light gray borders
            canvas.setLineWidth(0.3)  # Thinner lines for a more refined look
            for width in col_widths:
                canvas.line(x, y_position, x, y_position - row_height)
                x += width
            canvas.line(x, y_position, x, y_position - row_height)
            canvas.line(margin, y_position, margin + sum(col_widths), y_position)
            canvas.line(margin, y_position - row_height, margin + sum(col_widths), y_position - row_height)

            y_position -= row_height
            alternate_row = not alternate_row

        # self._add_page_footer(canvas)
        canvas.showPage()

    def _create_fund_pages(self, canvas, data):
        for fund_data in data['funds_data']:
            fund_input = next((f for f in data['funds'] if f['fund'] == fund_data['name']), None)
            if not fund_input:
                continue

            self._set_background(canvas)
            self._add_page_header(canvas, "Fund Analysis")

            y_position = self.height - 115

            # Fund name
            canvas.setFont("Helvetica-Bold", 16)
            canvas.setFillColorRGB(*self.COLORS['black_text'])
            fund_name = str(fund_data['name'])
            fund_name_width = canvas.stringWidth(fund_name, "Helvetica-Bold", 16)
            canvas.drawString((self.width - fund_name_width) / 2, y_position, fund_name)

            # Launch date and investment details with Rs. format
            y_position -= 20
            canvas.setFont("Helvetica", 12)
            launch_date = str(fund_data['launch_date'])
            investment_info = f"Investment: Rs. {float(fund_input['amount']):,.2f} ({str(fund_input['investmentType']).title()})"

            date_width = canvas.stringWidth(launch_date, "Helvetica", 12)
            investment_width = canvas.stringWidth(investment_info, "Helvetica", 12)

            canvas.drawString((self.width - date_width) / 2, y_position, launch_date)
            y_position -= 20
            canvas.drawString((self.width - investment_width) / 2, y_position, investment_info)

            # Update 52W High/Low format
            y_position -= 25
            canvas.setFont("Helvetica", 12)

            left_label_x = self.width * 0.30
            left_value_x = self.width * 0.40
            right_label_x = self.width * 0.55
            right_value_x = self.width * 0.65

            canvas.drawString(left_label_x, y_position, "Sector:")
            canvas.drawString(left_value_x, y_position, str(fund_data['sector']))
            canvas.drawString(right_label_x, y_position, "52W High:")
            # Replace ₹ with Rs.
            high_value = str(fund_data['nav_high']).replace('₹', 'Rs. ')
            canvas.drawString(right_value_x, y_position, high_value)

            y_position -= 20
            canvas.drawString(left_label_x, y_position, "Category:")
            canvas.drawString(left_value_x, y_position, str(fund_data['category']))
            canvas.drawString(right_label_x, y_position, "52W Low:")
            # Replace ₹ with Rs.
            low_value = str(fund_data['nav_low']).replace('₹', 'Rs. ')
            canvas.drawString(right_value_x, y_position, low_value)

            # Charts layout
            chart_width = (self.width - 3 * inch) / 2
            first_row_y = self.height - 450

            if 'performance_chart' in fund_data:
                # Update to light theme color
                fund_data['performance_chart'].update_layout(
                    paper_bgcolor='#ffffff',
                    plot_bgcolor='#ffffff',
                    font=dict(color='black'),
                )
                # Remove plot lines for cleaner look
                fund_data['performance_chart'].update_xaxes(showgrid=False, zeroline=False)
                fund_data['performance_chart'].update_yaxes(showgrid=False, zeroline=False)
                self._add_chart(canvas, fund_data['performance_chart'], first_row_y, chart_width, x_position=inch)

            if 'sip_chart' in fund_data:
                # Update to light theme color
                fund_data['sip_chart'].update_layout(
                    paper_bgcolor='#ffffff',
                    plot_bgcolor='#ffffff',
                    font=dict(color='black'),
                )
                # Remove plot lines for cleaner look
                fund_data['sip_chart'].update_xaxes(showgrid=False, zeroline=False)
                fund_data['sip_chart'].update_yaxes(showgrid=False, zeroline=False)
                self._add_chart(canvas, fund_data['sip_chart'], first_row_y, chart_width, x_position=self.width/2 + 0.5*inch)

            assumed_returns_chart = self.create_investment_scenario_chart(fund_input, int(data['sipTenure']))
            if assumed_returns_chart:
                # Update to light theme color
                assumed_returns_chart.update_layout(
                    paper_bgcolor='#ffffff',
                    plot_bgcolor='#ffffff',
                    font=dict(color='black'),
                )
                # Remove plot lines for cleaner look
                assumed_returns_chart.update_xaxes(showgrid=False, zeroline=False)
                assumed_returns_chart.update_yaxes(showgrid=False, zeroline=False)
                self._add_chart(canvas, assumed_returns_chart, first_row_y - 255, self.width - 2 * inch)

            # self._add_page_footer(canvas)
            canvas.showPage()

    def _add_chart(self, canvas, chart_data, y_position, width, x_position=None):
        """Modified chart addition function with position-based dimensions"""
        # Reduce height for better aspect ratio
        chart_height = 220  # Reduced from 230
        if x_position is None:
            x_position = (self.width - width) / 2

        try:
            # Determine image dimensions based on y_position
            # If y_position matches the first row position (self.height - 450),
            # use 800x400 dimensions, otherwise use 1200x400
            if y_position == self.height - 450:
                img_bytes = chart_data.to_image(format="png",)
            else:
                img_bytes = chart_data.to_image(format="png", width=1200, height=800, scale=2)

            img_buffer = BytesIO(img_bytes)

            # Use white background with subtle light gray border
            canvas.setStrokeColorRGB(0.9, 0.9, 0.9)  # Light gray border
            canvas.setFillColorRGB(1, 1, 1)  # White background
            canvas.roundRect(x_position - 5, y_position - 5, width + 10, chart_height + 10, 6, fill=1, stroke=1)

            canvas.drawImage(ImageReader(img_buffer),
                            x_position, y_position,
                            width=width,
                            height=chart_height)

            # Check if this is the Expected Annual Returns chart (based on y position)
            if y_position == self.height - 450 - 255:  # This is the position of the scenario chart
                self._add_chart_disclaimer(canvas, x_position, y_position, width, chart_height)

            img_buffer.close()
        except Exception as e:
            logging.error(f"Error adding chart: {str(e)}")
            canvas.rect(x_position, y_position, width, chart_height)
            canvas.drawString(x_position + 10, y_position + chart_height / 2,
                            "Chart rendering failed")

    def _add_chart_disclaimer(self, canvas, x_position, y_position, width, chart_height):
        """Add disclaimer text to the bottom right of a chart"""
        disclaimer_text = "This chart is for illustrative purposes only and represents a hypothetical projection of portfolio growth. Actual investment performance may vary."

        # Save the current graphics state
        canvas.saveState()

        # Set darker text for light background
        canvas.setFillColorRGB(0.3, 0.3, 0.3)  # Dark gray text for white background
        canvas.setFont("Helvetica-Oblique", 6)  # Slightly larger font

        # Calculate position to align text to bottom right of chart
        text_width = canvas.stringWidth(disclaimer_text, "Helvetica-Oblique", 6)
        x_text = x_position + width - text_width - 5  # 5 pixels padding from right edge
        y_text = y_position - 15  # 5 pixels from bottom of chart

        # Draw the disclaimer text
        canvas.drawString(x_text, y_text, disclaimer_text)

        # Restore the previous graphics state
        canvas.restoreState()

    def _create_disclaimer_page(self, canvas):
        import textwrap
        self._set_background(canvas)
        self._add_page_header(canvas, "Disclaimer")
        disclaimer_text = (
            "Investment in mutual funds is subject to market risks. "
            "Past performance does not guarantee future returns. "
            "Investors are advised to consult financial experts and carefully "
            "review offer documents before making investment decisions."
        )
        text_width = 500
        x_position = (self.width - text_width) / 2
        y_position = 500
        canvas.setFont("Helvetica", 12)
        canvas.setFillColorRGB(*self.COLORS['black_text'])
        for line in textwrap.wrap(disclaimer_text, width=70):
            line_width = canvas.stringWidth(line, "Helvetica", 12)
            line_x_position = x_position + (text_width - line_width) / 2
            canvas.drawString(line_x_position, y_position, line)
            y_position -= 20
        company_name = self.company_details.get('name', 'Plan With Robin')
        email = self.company_details.get('email', 'contact@planwithrobin.in')
        contact = self.company_details.get('contact', '+91 9665652923')
        website = self.company_details.get('website', 'www.planwithrobin.in')
        company_info = [
            company_name,
            f"Email: {email}",
            f"Contact: {contact}",
            f"Website: {website}"
        ]
        y_position = 300
        for info in company_info:
            canvas.setFont("Helvetica-Bold", 14)
            canvas.setFillColorRGB(*self.COLORS['accent'])
            info_width = canvas.stringWidth(info, "Helvetica-Bold", 14)
            canvas.drawString((self.width - info_width) / 2, y_position, info)
            y_position -= 30
        self._add_page_footer(canvas, is_last_page=True)
        canvas.showPage()

# Add new route for PDF generation
@mf_bp.route('/api/generate-report', methods=['POST'])
def generate_report():

    try:
        data = request.get_json()
        client_name = data.get('clientName')
        company_details = get_company_details()
        fund_names = [fund['fund'] for fund in data.get('funds', [])]

        # Updated required fields list to include individual fund sipDate
        required_fields = ['clientName', 'riskProfile', 'portfolioType', 'holdingDuration',
                         'sipTenure', 'funds']

        for field in required_fields:
            if not data.get(field):
                return jsonify({'error': f'Missing required field: {field}'}), 400

        # Validate SIP date for monthly investments
        for fund in data.get('funds', []):
            if fund.get('investmentType') == 'monthly' and not fund.get('sipDate'):
                return jsonify({'error': f'Missing SIP date for monthly investment in fund: {fund.get("fund")}'}), 400

        # Calculate total investments
        total_monthly = sum(float(fund['amount']) for fund in data['funds']
                          if fund['investmentType'] == 'monthly')
        total_lumpsum = sum(float(fund['amount']) for fund in data['funds']
                           if fund['investmentType'] == 'lumpsum')

        # Initialize report data with funds_data list and include SIP dates
        report_data = {
            'clientName': data['clientName'],
            'riskProfile': data['riskProfile'],
            'portfolioType': data['portfolioType'],
            'holdingDuration': data['holdingDuration'],
            'sipTenure': data['sipTenure'],
            'totalMonthly': total_monthly,
            'totalLumpsum': total_lumpsum,
            'funds': data['funds'],  # This now includes sipDate for each fund
            'funds_data': []
        }

        if not client_name or not fund_names:
            return jsonify({'error': 'Missing required data'}), 400

        # Process each fund
        for fund_name in fund_names:
            try:
                # Get fund data from database/dataframe
                fund_data = df[df['Funds'] == fund_name].iloc[0]

                # Get the corresponding fund input data including SIP date
                fund_input = next((f for f in data['funds'] if f['fund'] == fund_name), None)

                # Prepare fund details
                fund_details = {
                    'name': fund_name,
                    'category': fund_data['Category'],
                    'sector': fund_data['Sector'],
                    'launch_date': fund_data['Launch'].strftime('%B %d, %Y') if pd.notna(fund_data['Launch']) else 'Not Available',
                    'nav_high': f"₹{fund_data['52_Week_High_NAV']:.2f}" if pd.notna(fund_data['52_Week_High_NAV']) else 'N/A',
                    'nav_low': f"₹{fund_data['52_Week_Low_NAV']:.2f}" if pd.notna(fund_data['52_Week_Low_NAV']) else 'N/A',
                    'sipDate': fund_input.get('sipDate') if fund_input and fund_input.get('investmentType') == 'monthly' else 'N/A'
                }

                # Generate performance chart
                ar_columns = [col for col in df.columns if col.startswith('AR_')]
                performance_data = [
                    (year.replace('AR_', ''), float(fund_data[col]))
                    for year, col in zip(
                        [year.replace('AR_', '') for year in ar_columns],
                        ar_columns
                    )
                    if pd.notna(fund_data[col])
                ]

                # Performance Chart
                if performance_data:
                    years, returns = zip(*performance_data)
                    performance_fig = go.Figure()
                    performance_fig.add_trace(go.Bar(
                        x=years,
                        y=returns,
                        marker_color=['#00AA00' if r >= 0 else '#CC0000' for r in returns],  # Darker colors for light theme
                        text=[f"{r:.1f}%" for r in returns],
                        textposition='outside',
                        textfont=dict(color='#333333', size=20)  # Changed to dark text
                    ))

                    performance_fig.update_layout(
                        title=dict(
                            text="Annual Returns",
                            font=dict(color='#333333', size=24),  # Changed to dark text
                            x=0.5,
                            y=0.95
                        ),
                        xaxis=dict(
                            title="Year",
                            titlefont=dict(color='#333333', size=18),  # Changed to dark text
                            tickfont=dict(color='#333333', size=16),  # Changed to dark text
                            showgrid=True,  # Changed to show grid
                            gridcolor='rgba(0,0,0,0.1)',  # Light gray grid
                            tickangle=0
                        ),
                        yaxis=dict(
                            title="Returns (%)",
                            titlefont=dict(color='#333333', size=18),  # Changed to dark text
                            tickfont=dict(color='#333333', size=16),  # Changed to dark text
                            showgrid=True,  # Changed to show grid
                            gridcolor='rgba(0,0,0,0.1)',  # Light gray grid
                            range=[min(returns) - 8, max(returns) + 8]
                        ),
                        width=600,
                        height=600,
                        paper_bgcolor='#FFFFFF',  # Changed to white background
                        plot_bgcolor='#FFFFFF',  # Changed to white background
                        margin=dict(t=80, r=50, b=80, l=80),
                        showlegend=False,
                        bargap=0.3
                    )

                    fund_details['performance_chart'] = performance_fig

                # Generate SIP Returns chart
                sip_periods = ['3_Yr_SIP_Ret', '5_Yr_SIP_Ret', '10_Yr_SIP_Ret']
                sip_data = [
                    (period.split('_')[0], float(fund_data[period]))
                    for period in sip_periods
                    if pd.notna(fund_data[period]) and float(fund_data[period]) != 0
                ]

                if sip_data:
                    periods, sip_returns = zip(*sip_data)
                    sip_fig = go.Figure()
                    sip_fig.add_trace(go.Bar(
                        x=periods,
                        y=sip_returns,
                        marker_color='#0055AA',  # Darker blue for light theme
                        text=[f"{r:.1f}%" for r in sip_returns],
                        textposition='outside',
                        textfont=dict(color='#333333', size=20)  # Changed to dark text
                    ))

                    sip_fig.update_layout(
                        title=dict(
                            text="SIP Returns Over Different Time Periods",
                            font=dict(color='#333333', size=24),  # Changed to dark text
                            x=0.5,
                            y=0.95
                        ),
                        xaxis=dict(
                            title="Time Period (Years)",
                            titlefont=dict(color='#333333', size=18),  # Changed to dark text
                            tickfont=dict(color='#333333', size=16),  # Changed to dark text
                            showgrid=True,  # Changed to show grid
                            gridcolor='rgba(0,0,0,0.1)',  # Light gray grid
                            tickangle=0
                        ),
                        yaxis=dict(
                            title="Returns (%)",
                            titlefont=dict(color='#333333', size=18),  # Changed to dark text
                            tickfont=dict(color='#333333', size=16),  # Changed to dark text
                            showgrid=True,  # Changed to show grid
                            gridcolor='rgba(0,0,0,0.1)',  # Light gray grid
                            range=[min(sip_returns) - 1, max(sip_returns) + 1]
                        ),
                        width=600,
                        height=600,
                        paper_bgcolor='#FFFFFF',  # Changed to white background
                        plot_bgcolor='#FFFFFF',  # Changed to white background
                        margin=dict(t=80, r=50, b=80, l=80),
                        showlegend=False,
                        bargap=0.3
                    )

                    fund_details['sip_chart'] = sip_fig

                # Append the fund details to funds_data list
                report_data['funds_data'].append(fund_details)

            except Exception as e:
                logging.error(f"Error processing fund {fund_name}: {str(e)}")
                return jsonify({'error': f'Error processing fund {fund_name}: {str(e)}'}), 500

        # Initialize PDF generator and generate the report
        try:
            pdf_generator = ProfessionalPDFGenerator(company_details)
            username = session.get('username')
            logo_path = pdf_generator._get_user_logo_path(username)
            if not logo_path or not os.path.exists(logo_path):
                logo_path = resource_path('static/turf/robin.png')
            
            pdf_buffer = pdf_generator.generate_MF_report(report_data, logo_path)

            pdf_buffer.seek(0)
            pdf_base64 = base64.b64encode(pdf_buffer.read()).decode('utf-8')

            # Increment the reports generated count for the current user
            # increment_reports_generated(current_user.id)

            return jsonify({
                'status': 'success',
                'pdf': pdf_base64,
                'filename': f'{client_name}_Portfolio_Allocation_{datetime.now().strftime("%Y%m%d")}.pdf'
            })

        except Exception as e:
            logging.error(f"Error generating PDF: {str(e)}")
            return jsonify({'error': f'Error generating PDF: {str(e)}'}), 500

    except Exception as e:
        logging.error(f"Unexpected error: {str(e)}")
        return jsonify({'error': str(e)}), 500


@mf_bp.route("/")
def mf_index():
    return "MF Page"