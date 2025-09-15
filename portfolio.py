import os
from auth_helpers import get_user, is_user_authenticated
import flask
import json
import dash_bootstrap_components as dbc
from dash import dcc, html, dash_table, Input, Output, State, callback_context, no_update
import base64
import io
import dash
import logging
import re
from datetime import datetime
import pandas as pd
import pdfplumber
import PyPDF2
from fuzzywuzzy import process

# Set up logging
logging.basicConfig(level=logging.INFO)

# Define base directory - works on any platform

# Use the actual folder structure: /home/ramitdesai/Derriseai/firms/{username}/uploads and output
def get_user_dirs():
    import flask
    username = flask.session.get('username', None)
    if not username:
        return None, None
    base_dir = os.path.join('/home/ramitdesai/Derriseai/firms', username)
    upload_dir = os.path.join(base_dir, 'uploads')
    output_dir = os.path.join(base_dir, 'output')
    os.makedirs(upload_dir, exist_ok=True)
    os.makedirs(output_dir, exist_ok=True)
    return upload_dir, output_dir

def get_user_logo():
    import flask
    username = flask.session.get('username', None)
    if not username:
        return None
    # Load status.json to get logo path
    import os, json
    status_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'status.json')
    with open(status_file, 'r') as f:
        users = json.load(f)
    for user in users:
        if user['username'] == username:
            # Use logo_page for the logo on the page
            return user.get('logo_page', 'static/logos/pages/default.png')
    return 'static/logos/pages/default.png'

## Remove global upload/output dir creation, handled per user

# Alpha sector file path
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ALPHA_SECTOR_FILE_PATH = os.path.join(BASE_DIR, 'alphasector.xlsx')

# PDF processing functions (copied from your original code)
def create_directory_if_not_exists(directory):
    if not os.path.exists(directory):
        os.makedirs(directory)

def is_pdf_password_protected(pdf_path):
    try:
        with open(pdf_path, "rb") as file:
            reader = PyPDF2.PdfReader(file)
            if reader.is_encrypted:
                return True
        return False
    except Exception as e:
        logging.error(f"Error checking if PDF is password protected: {e}")
        return True

def determine_pdf_type(pdf_path, password=None):
    try:
        with open(pdf_path, 'rb') as file:
            reader = PyPDF2.PdfReader(file)
            if reader.is_encrypted:
                if password is None:
                    raise ValueError("PDF is password protected. Please provide password.")
                success = reader.decrypt(password)
                if not success:
                    raise ValueError("Incorrect password")
            text = reader.pages[0].extract_text()
            return "CAMS_CAS" if "CAMSCASWS" in text else "CAS_SUMMARY"
    except Exception as e:
        logging.error(f"Error determining PDF type: {e}")
        raise

def extract_pan_and_name_from_pdf(pdf_path, password=None):
    try:
        with open(pdf_path, 'rb') as file:
            reader = PyPDF2.PdfReader(file)
            if reader.is_encrypted:
                if password is None:
                    raise ValueError("PDF is password protected. Please provide password.")
                if not reader.decrypt(password):
                    raise ValueError("Incorrect password")
            text = reader.pages[0].extract_text()
            
            pdf_type = "CAMS_CAS" if "CAMSCASWS" in text else "CAS_SUMMARY"
            if pdf_type == "CAMS_CAS":
                name_match = re.search(r'Email Id:.*?\n(.*?)\n', text)
                name = name_match.group(1).strip() if name_match else "Name not found"
                pan_match = re.search(r'PAN:\s*([A-Z0-9]+)', text)
                pan = pan_match.group(1) if pan_match else "PAN not found"
            else:
                pan_start = text.find("PAN :") + len("PAN :")
                pan_end = text.find("\n", pan_start)
                pan = text[pan_start:pan_end].strip()
                name_start = pan_end + 1
                name_end = text.find("\n", name_start)
                name = text[name_start:name_end].strip()
            return name, pan
    except Exception as e:
        logging.error(f"Error extracting PAN and name from PDF: {e}")
        raise

def extract_data_from_cams_cas(pdf_path, password=None):
    # Open the PDF file with password if provided
    with pdfplumber.open(pdf_path, password=password) as pdf:
        text = ''
        
        # Extract text from each page
        for page in pdf.pages:
            text += page.extract_text()
        
        # Initialize lists to store the extracted data
        schemes = []
        invested_values = []
        market_values = []
        
        # Regular expressions to extract the required data
        scheme_pattern = re.compile(r'Folio No:.*?\n.*?\n.*?-([^(\n]*?Fund|[^(\n]*)')
        invested_value_pattern = re.compile(r'Total Cost Value: (\d{1,3}(?:,\d{3})*\.\d{2})')
        market_value_pattern = re.compile(r'Market Value on \d{2}-[A-Za-z]{3}-\d{4}: INR (\d{1,3}(?:,\d{3})*\.\d{2})')
        
        # Extract Scheme Details
        scheme_matches = scheme_pattern.findall(text)
        for match in scheme_matches:
            # Split on ' - ' to handle cases where scheme name is followed by plan type
            scheme_name = match.split(' - ')[0].strip()
            schemes.append(scheme_name)
        
        # Extract Invested Values
        invested_value_matches = invested_value_pattern.findall(text)
        for match in invested_value_matches:
            invested_values.append(float(match.replace(',', '')))
        
        # Extract Market Values
        market_value_matches = market_value_pattern.findall(text)
        for match in market_value_matches:
            market_values.append(float(match.replace(',', '')))
        
        # Create a DataFrame with the extracted data
        portfolio_data = {
            'Scheme Details': schemes,
            'Invested Value\n(INR)': invested_values,
            'Market Value\n(INR)': market_values
        }
        
        return pd.DataFrame(portfolio_data)

def extract_data_from_pdf(pdf_path, password=None):
    try:
        # First determine the PDF type using the existing function
        pdf_type = determine_pdf_type(pdf_path, password)
        
        if pdf_type == "CAMS_CAS":
            # Pass both the file path and password to extract_data_from_cams_cas
            return extract_data_from_cams_cas(pdf_path, password)
        else:
            # For non-CAMS_CAS PDFs
            with pdfplumber.open(pdf_path, password=password) as pdf:
                data = []
                for page in pdf.pages:
                    table = page.extract_table()
                    if table:
                        for row in table:
                            if len(row) == 8:
                                data.append(row)
                return data
    except Exception as e:
        logging.error(f"Error extracting data from PDF: {e}")
        raise

def consolidate_scheme_details(df):
    """
    Consolidate rows with the same Scheme Details by adding their numeric values.
    """
    try:
        if df.empty or 'Scheme Details' not in df.columns:
            return df
        
        # Define columns that should be summed
        numeric_columns_to_sum = [
            'Invested Value\n(INR)', 
            'Market Value\n(INR)', 
            'Balance Units',
            'Gain/Loss'
        ]
        
        # Define columns that should be kept from the first occurrence
        columns_to_keep_first = [
            'Folio No.', 'NAV Date', 'NAV', 'Sector', 'Category', 'Alpha', 'Beta', 
            'Doubled in', 'Standard Deviation', 'Sharpe ratio', 'Sortino', 'Mean',
            'Expense ratio (%)', 'Yield to maturity (%)', 'Modified duration (yrs)', 
            'Average maturity (yrs)', 'P/E', 'P/B', 'NSE Risk', '52_Week_High_NAV', 
            '52_Week_Low_NAV', 'Avg_SIP_Returns', 'Avg_AR_Returns', 'top_fund', 
            '2_top_fund', '3_top_fund', 'top_fund_Avg_AR_Returns', 
            '2_top_fund_Avg_AR_Returns', '3_top_fund_Avg_AR_Returns'
        ]
        
        # Create aggregation dictionary
        agg_dict = {}
        
        # Add numeric columns to sum
        for col in numeric_columns_to_sum:
            if col in df.columns:
                agg_dict[col] = 'sum'
        
        # Add columns to keep first value
        for col in columns_to_keep_first:
            if col in df.columns:
                agg_dict[col] = 'first'
        
        # Add any remaining columns as 'first'
        for col in df.columns:
            if col not in agg_dict and col != 'Scheme Details':
                agg_dict[col] = 'first'
        
        # Group by Scheme Details and aggregate
        consolidated_df = df.groupby('Scheme Details', as_index=False).agg(agg_dict)
        
        # Recalculate Gain/Loss after consolidation
        if 'Market Value\n(INR)' in consolidated_df.columns and 'Invested Value\n(INR)' in consolidated_df.columns:
            consolidated_df['Gain/Loss'] = (
                consolidated_df['Market Value\n(INR)'] - consolidated_df['Invested Value\n(INR)']
            )
            consolidated_df['Gain/Loss'].fillna(0, inplace=True)
        
        # Recalculate Gain/Loss (Absolute) if it exists
        if 'Gain/Loss (Absolute)' in consolidated_df.columns:
            consolidated_df['Gain/Loss (Absolute)'] = consolidated_df['Gain/Loss']
        
        print(f"Consolidated {len(df)} rows into {len(consolidated_df)} rows")
        print(f"Schemes consolidated: {len(df) - len(consolidated_df)} duplicate entries combined")
        
        return consolidated_df
        
    except Exception as e:
        logging.error(f"Error consolidating scheme details: {e}")
        raise

def convert_to_dataframe(data):
    try:
        if isinstance(data, pd.DataFrame):
            df = data
        else:
            df = pd.DataFrame(data[1:], columns=data[0])
        
        df.columns = df.columns.str.strip()

        def clean_and_convert(column):
            df[column] = df[column].replace({",": ""}, regex=True)
            df[column] = pd.to_numeric(df[column], errors="coerce")

        numeric_columns = ["Market Value\n(INR)", "Invested Value\n(INR)"]
        for col in numeric_columns:
            if col in df.columns:
                clean_and_convert(col)

        df = df[pd.notna(df["Invested Value\n(INR)"])]
        df = df[df["Invested Value\n(INR)"] > 0.00]

        if 'Scheme Details' in df.columns:
            df['Scheme Details'] = df['Scheme Details'].apply(
                lambda x: x.split('Fund')[0] + 'Fund' if 'Fund' in x else 
                (x.split('FUND')[0] + 'FUND' if 'FUND' in x else x)
            )

        # Consolidate duplicate schemes BEFORE adding other columns
        df = consolidate_scheme_details(df)

        # Define the exact column order
        columns = [
            'Folio No.', 'Scheme Details', 'Invested Value\n(INR)', 'Balance Units',
            'NAV Date', 'NAV', 'Market Value\n(INR)', 'Gain/Loss (Absolute)',
            'Sector', 'Category', 'Alpha', 'Beta', 'Doubled in',
            'Standard Deviation', 'Sharpe ratio', 'Sortino', 'Mean',
            'Expense ratio (%)', 'Yield to maturity (%)',
            'Modified duration (yrs)', 'Average maturity (yrs)',
            'P/E', 'P/B', 'NSE Risk', 'Gain/Loss', 'Year',
            'Assumed Return 12%', 'details', 'info', 'name', 'pan',
            '52_Week_High_NAV', '52_Week_Low_NAV', 'Avg_SIP_Returns', 'Avg_AR_Returns',
            'top_fund', '2_top_fund', '3_top_fund', 
            'top_fund_Avg_AR_Returns', '2_top_fund_Avg_AR_Returns', '3_top_fund_Avg_AR_Returns'
        ]
        
        # Add missing columns
        for col in columns:
            if col not in df.columns:
                df[col] = pd.NA
        
        # Return DataFrame with only specified columns in correct order
        return df[columns]

    except Exception as e:
        logging.error(f"Error converting data to DataFrame: {e}")
        raise

def improve_scheme_matching(df_summary, df_sector_alpha):
    # Preprocessing for better matching
    def clean_scheme_name(name):
        # Convert to lowercase for case-insensitive matching
        name = name.lower()
        
        # Standardize common variations
        name = name.replace("fof", "fund of fund")
        name = name.replace("regular plan", "")
        name = name.replace("direct plan", "")
        
        # Remove common suffixes/prefixes that don't affect identity
        name = re.sub(r'\s*-\s*regular\s*$', '', name)
        name = re.sub(r'\s*-\s*direct\s*$', '', name)
        
        # Standardize fund naming patterns
        for pattern, replacement in [
            (r'world gold (fof|fund of fund)', 'world gold fund'),
            (r'world mining fund of fund', 'world mining fund'),
        ]:
            name = re.sub(pattern, replacement, name)
        
        return name.strip()
    
    # Create clean versions of scheme names for matching
    df_summary['Clean Scheme Name'] = df_summary['Scheme Details'].apply(clean_scheme_name)
    df_sector_alpha['Clean Scheme Name'] = df_sector_alpha['Scheme Details'].apply(clean_scheme_name)
    
    # Create a mapping dictionary with more accurate matching
    scheme_map = {}
    for idx, row in df_sector_alpha.iterrows():
        scheme_map[row['Clean Scheme Name']] = row['Scheme Details']
    
    # Function to find best match with better threshold handling
    def get_better_match(scheme_name):
        clean_name = clean_scheme_name(scheme_name)
        
        # Direct match with cleaned names
        if clean_name in scheme_map:
            return scheme_map[clean_name]
        
        # Fuzzy matching with higher threshold for fund names
        matches = process.extractBests(clean_name, scheme_map.keys(), score_cutoff=85, limit=3)
        
        if matches:
            # If we have multiple close matches, apply additional rules
            if len(matches) > 1 and (matches[0][1] - matches[1][1] < 5):
                # If top matches are very close in score, use more specific matching
                for match, score in matches:
                    # Prioritize matches with more specific details
                    if "gold" in clean_name and "gold" in match:
                        return scheme_map[match]
                    if "mining" in clean_name and "mining" in match:
                        return scheme_map[match]
            
            # Use the top match if it's sufficiently confident
            return scheme_map[matches[0][0]]
        
        return None
    
    # Map each scheme to its best match in the alpha sector data
    df_summary['Matched Scheme'] = df_summary['Scheme Details'].apply(get_better_match)
    
    # Now merge the data based on the matched scheme names
    columns_to_merge = [
        'Sector', 'Category', 'Alpha', 'Beta', 'Doubled in',
        'Standard Deviation', 'Sharpe ratio', 'Sortino', 'Mean',
        'Expense ratio (%)', 'Yield to maturity (%)',
        'Modified duration (yrs)', 'Average maturity (yrs)',
        'P/E', 'P/B', 'NSE Risk', '52_Week_High_NAV', '52_Week_Low_NAV',
        'Avg_SIP_Returns', 'Avg_AR_Returns'
    ]
    
    df_sector_map = df_sector_alpha.set_index('Scheme Details')[columns_to_merge]
    
    # Apply the mapping and fill in the data
    for idx, row in df_summary.iterrows():
        if row['Matched Scheme'] is not None:
            for col in columns_to_merge:
                df_summary.at[idx, col] = df_sector_map.loc[row['Matched Scheme'], col]
    
    # Remove the temporary columns
    df_summary = df_summary.drop(['Clean Scheme Name', 'Matched Scheme'], axis=1)
    
    return df_summary

def add_top_funds_by_category(df_summary, df_sector_alpha):
    """
    Add top 3 funds by category based on Avg_AR_Returns to the summary DataFrame.
    """
    try:
        # Clean and prepare the sector alpha data
        df_sector_alpha_clean = df_sector_alpha.copy()
        
        # Convert Avg_AR_Returns to numeric, handling any non-numeric values
        df_sector_alpha_clean['Avg_AR_Returns_Numeric'] = pd.to_numeric(
            df_sector_alpha_clean['Avg_AR_Returns'], errors='coerce'
        )
        
        # Remove rows where Avg_AR_Returns is NaN or Category is missing
        df_sector_alpha_clean = df_sector_alpha_clean.dropna(subset=['Avg_AR_Returns_Numeric', 'Category'])
        
        # Group by category and get top 3 funds for each category
        category_top_funds = {}
        
        for category in df_sector_alpha_clean['Category'].unique():
            if pd.isna(category):
                continue
                
            category_funds = df_sector_alpha_clean[
                df_sector_alpha_clean['Category'] == category
            ].sort_values('Avg_AR_Returns_Numeric', ascending=False).head(3)
            
            top_funds_info = []
            for idx, fund in category_funds.iterrows():
                top_funds_info.append({
                    'Scheme Details': fund['Scheme Details'],
                    'Avg_AR_Returns': fund['Avg_AR_Returns']
                })
            
            category_top_funds[category] = top_funds_info
        
        # Add the top fund columns to the summary DataFrame
        for idx, row in df_summary.iterrows():
            category = row['Category']
            
            if pd.notna(category) and category in category_top_funds:
                top_funds = category_top_funds[category]
                
                # Add top fund (1st place)
                if len(top_funds) >= 1:
                    df_summary.at[idx, 'top_fund'] = top_funds[0]['Scheme Details']
                    df_summary.at[idx, 'top_fund_Avg_AR_Returns'] = top_funds[0]['Avg_AR_Returns']
                
                # Add 2nd top fund
                if len(top_funds) >= 2:
                    df_summary.at[idx, '2_top_fund'] = top_funds[1]['Scheme Details']
                    df_summary.at[idx, '2_top_fund_Avg_AR_Returns'] = top_funds[1]['Avg_AR_Returns']
                
                # Add 3rd top fund
                if len(top_funds) >= 3:
                    df_summary.at[idx, '3_top_fund'] = top_funds[2]['Scheme Details']
                    df_summary.at[idx, '3_top_fund_Avg_AR_Returns'] = top_funds[2]['Avg_AR_Returns']
        
        return df_summary
        
    except Exception as e:
        logging.error(f"Error adding top funds by category: {e}")
        raise

def add_sector_alpha(df_summary):
    try:
        df_sector_alpha = pd.read_excel(ALPHA_SECTOR_FILE_PATH)
        
        # Strip leading/trailing spaces from column names
        df_sector_alpha.columns = df_sector_alpha.columns.str.strip()
        
        print("Columns in alphasector.xlsx (after stripping spaces):", df_sector_alpha.columns.tolist())
        
        df_sector_alpha = df_sector_alpha.drop_duplicates(subset="Scheme Details")
        
        # Debug: Check if all required columns exist
        columns_to_merge = [
            'Scheme Details', 'Sector', 'Category', 'Alpha', 'Beta', 'Doubled in',
            'Standard Deviation', 'Sharpe ratio', 'Sortino', 'Mean',
            'Expense ratio (%)', 'Yield to maturity (%)',
            'Modified duration (yrs)', 'Average maturity (yrs)',
            'P/E', 'P/B', 'NSE Risk', '52_Week_High_NAV', '52_Week_Low_NAV',
            'Avg_SIP_Returns', 'Avg_AR_Returns'
        ]
        
        missing_columns = [col for col in columns_to_merge if col not in df_sector_alpha.columns]
        if missing_columns:
            print("Missing columns in alphasector.xlsx:", missing_columns)
            raise ValueError(f"Missing columns in alphasector.xlsx: {missing_columns}")
        
        # Use the improved matching logic
        df_summary = improve_scheme_matching(df_summary, df_sector_alpha)
        
        # Add the top funds by category
        df_summary = add_top_funds_by_category(df_summary, df_sector_alpha)
        
        return df_summary
        
    except Exception as e:
        logging.error(f"Error adding sector and alpha data: {e}")
        raise

def extract_gain_loss(df):
    try:
        df["Gain/Loss"] = df["Market Value\n(INR)"] - df["Invested Value\n(INR)"]
        df["Gain/Loss"].fillna(0, inplace=True)
        return df
    except Exception as e:
        logging.error(f"Error calculating gain/loss data: {e}")
        raise

def calculate_year_and_return(df):
    try:
        min_rows = 9
        num_rows = len(df)

        # Add additional rows if the DataFrame has fewer than min_rows
        if num_rows < min_rows:
            additional_rows = min_rows - num_rows
            additional_df = pd.DataFrame(index=range(additional_rows))
            df = pd.concat([df, additional_df], ignore_index=True)

        # Add a "Year" column starting from 1
        df["Year"] = range(1, len(df) + 1)

        # Initialize the "Assumed Return 12%" column with NA
        df["Assumed Return 12%"] = pd.NA

        # Calculate the assumed return with 12% CAGR
        if "Market Value\n(INR)" in df.columns and not df.empty:
            initial_value = df["Market Value\n(INR)"].sum()  # Initial value is the sum of market value
            cagr = 0.12  # CAGR of 12%

            # Calculate the value after each year using CAGR
            for i in range(len(df)):
                df.at[i, "Assumed Return 12%"] = round(
                    initial_value * ((1 + cagr) ** (i + 1)), 2  # (i + 1) to start from year 1
                )

        return df
    except Exception as e:
        logging.error(f"Error calculating year and return: {e}")
        raise

def save_to_excel(df, excel_path, user_name, pan, name):
    try:
        df["details"] = pd.NA
        df["info"] = pd.NA
        if not df.empty:
            df.at[0, "details"] = user_name
            df.at[0, "name"] = f"{name}"
            df.at[0, "pan"] = f"PAN: {pan}"
        df.to_excel(excel_path, index=False)
        logging.info(f"Data successfully saved to {excel_path}")
    except Exception as e:
        logging.error(f"Error saving DataFrame to Excel: {e}")
        raise

def get_client_files():
    upload_dir, output_dir = get_user_dirs()
    if not output_dir:
        return []
    """
    Get all Excel files in output directory with metadata
    """
    try:
        if not os.path.exists(output_dir):
            return []
        excel_files = [f for f in os.listdir(output_dir) if f.endswith(".xlsx")]
        client_data = []
        for file in excel_files:
            file_path = os.path.join(output_dir, file)
            modified_time = datetime.fromtimestamp(os.path.getmtime(file_path))
            client_name = file.rsplit('_', 1)[0] if '_' in file else file.replace('.xlsx', '')
            client_data.append({
                'filename': file,
                'client_name': client_name,
                'last_processed': modified_time,
                'file_path': file_path
            })
        client_data.sort(key=lambda x: x['last_processed'], reverse=True)
        return client_data
    except Exception as e:
        logging.error(f"Error getting client files: {e}")
        return []

def process_pdf(contents, filename, password, client_name, is_update=False, existing_filename=None):
    # Uses user-specific upload and output directories
    upload_dir, output_dir = get_user_dirs()
    if not upload_dir or not output_dir:
        raise Exception("User not authenticated.")
    """
    Process the uploaded PDF file and convert it to Excel
    """
    try:
        # Decode the uploaded file
        content_type, content_string = contents.split(',')
        decoded = base64.b64decode(content_string)

        # Save the uploaded file
        pdf_path = os.path.join(upload_dir, filename)
        with open(pdf_path, 'wb') as f:
            f.write(decoded)

        # Generate output filename
        if is_update and existing_filename:
            excel_filename = existing_filename
        else:
            timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
            excel_filename = f"{client_name}_{timestamp}.xlsx"
        excel_path = os.path.join(output_dir, excel_filename)

        # Extract data from PDF
        name, pan = extract_pan_and_name_from_pdf(pdf_path, password)
        data = extract_data_from_pdf(pdf_path, password)
        df_summary = convert_to_dataframe(data)
        df_summary_with_sector_alpha = add_sector_alpha(df_summary)
        df_with_gain_loss = extract_gain_loss(df_summary_with_sector_alpha)
        df_final = calculate_year_and_return(df_with_gain_loss)

        # Save to Excel
        save_to_excel(df_final, excel_path, "Portfolio Analysis User", pan, name)

        action = "updated" if is_update else "created"
        return True, f"PDF processed successfully. Excel file {action} as {excel_filename}"
    except Exception as e:
        logging.error(f"Error processing PDF: {e}")
        return False, f"Error processing PDF: {str(e)}"

def delete_client_file(filename):
    """
    Delete a client Excel file
    """
    try:
        upload_dir, output_dir = get_user_dirs()
        file_path = os.path.join(output_dir, filename)
        if os.path.exists(file_path):
            os.remove(file_path)
            return True, f"File {filename} deleted successfully"
        else:
            return False, f"File {filename} not found"
    except Exception as e:
        logging.error(f"Error deleting file: {e}")
        return False, f"Error deleting file: {str(e)}"

# UI Layout (copied from your original portfolio_analysis_page.py)
def portfolio_analysis_layout():
    # User status/session check
    ctx = flask.has_request_context()
    if ctx:
        username = flask.session.get('username', None)
        if not username:
            return html.Script("window.location.href = '/';")
        # Check user status from status.json
        status_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'status.json')
        with open(status_file, 'r') as f:
            users = json.load(f)
        user = next((u for u in users if u['username'] == username), None)
        if not user or user.get('status', 0) != 1:
            flask.session.clear()
            return html.Script("window.location.href = '/';")
    # Custom styles dictionary with professional blue gradient color scheme
    styles = {
        'primary_color': '#4299e1',
        'primary_light': '#4299e1',
        'primary_solid': '#4299e1',
        'primary_solid_light': '#4299e1',
        'bg_dark': '#0f1110',
        'bg_medium': '#1a2332',
        'bg_card': '0f1110',
        'text_primary': '#ffffff',
        'text_secondary': 'rgba(255,255,255,0.85)',
        'text_muted': 'rgba(255,255,255,0.6)',
        'card_border': '1px solid rgba(62, 90, 168, 0.3)',
        'gradient_overlay': 'linear-gradient(145deg, rgba(30,60,114,0.1) 0%, rgba(26,35,50,0.1) 100%)',
        'input_bg': '#1a2332',
        'input_border': '1px solid rgba(62, 90, 168, 0.4)',
        'hover_color': 'rgba(30,60,114,0.2)',
        'success_color': '#28a745',
        'danger_color': '#dc3545',
        'warning_color': '#ffc107',
        'info_color': '#17a2b8',
    }

    # Enhanced card style with professional appearance
    card_style = {
        'backgroundColor': styles['bg_card'],
        'borderRadius': '16px',
        'padding': '2rem',
        'height': '100%',
        'border': styles['card_border'],
        'transition': 'transform 0.3s ease-in-out, box-shadow 0.3s ease-in-out',
        'background': f"{styles['gradient_overlay']}, {styles['bg_card']}",
        'boxShadow': '0 8px 32px rgba(0,0,0,0.4), 0 2px 8px rgba(30,60,114,0.2)',
        'backdropFilter': 'blur(10px)',
    }

    # Enhanced button style with modern gradient
    button_style = {
        'background': styles['primary_color'],
        'border': 'none',
        'padding': '0.75rem 1.5rem',
        'fontSize': '1rem',
        'fontWeight': '600',
        'borderRadius': '12px',
        'transition': 'all 0.3s ease-in-out',
        'boxShadow': '0 6px 20px rgba(30,60,114,0.4)',
        'color': 'white',
        'cursor': 'pointer',
        'textTransform': 'uppercase',
        'letterSpacing': '0.5px',
    }

    # Action button styles with professional colors
    action_button_style = {
        'padding': '0.5rem 1rem',
        'fontSize': '0.875rem',
        'fontWeight': '600',
        'borderRadius': '8px',
        'border': 'none',
        'transition': 'all 0.3s ease-in-out',
        'marginBottom': '0.25rem',
        'cursor': 'pointer',
    }

    view_button_style = {
        **action_button_style,
        'background': styles['primary_light'],
        'color': 'white',
        'boxShadow': '0 3px 10px rgba(30,60,114,0.3)',
    }

    update_button_style = {
        **action_button_style,
        'backgroundColor': styles['success_color'],
        'color': 'white',
        'boxShadow': '0 3px 10px rgba(40,167,69,0.3)',
    }

    delete_button_style = {
        **action_button_style,
        'backgroundColor': styles['danger_color'],
        'color': 'white',
        'boxShadow': '0 3px 10px rgba(220,53,69,0.3)',
    }

    data_button_style = {
        **action_button_style,
        'backgroundColor': styles['info_color'],
        'color': 'white',
        'boxShadow': '0 3px 10px rgba(23,162,184,0.3)',
    }

    # Search input style with modern design
    search_input_style = {
        'backgroundColor': styles['input_bg'],
        'color': styles['text_primary'],
        'border': styles['input_border'],
        'borderRadius': '12px',
        'padding': '12px 16px',
        'height': '48px',
        'fontSize': '1rem',
        'boxShadow': '0 4px 12px rgba(0,0,0,0.2), inset 0 2px 4px rgba(30,60,114,0.1)',
        'backdropFilter': 'blur(5px)',
        'transition': 'all 0.3s ease',
        '::placeholder': {
            'color': styles['text_muted'],
            'opacity': 1
        }
    }

    # Modal content card style for improved form appearance
    modal_card_style = {
        'backgroundColor': styles['bg_card'],
        'borderRadius': '16px',
        'padding': '2rem',
        'border': styles['card_border'],
        'marginBottom': '1.5rem',
        'boxShadow': '0 12px 28px rgba(0,0,0,0.5), 0 4px 8px rgba(30,60,114,0.2)',
        'background': f"{styles['gradient_overlay']}, {styles['bg_card']}",
        'backdropFilter': 'blur(10px)',
    }

    # Form label style with professional typography
    form_label_style = {
        'color': styles['text_primary'],
        'fontWeight': '700',
        'fontSize': '0.9rem',
        'marginBottom': '0.5rem',
        'display': 'block',
        'letterSpacing': '0.5px',
        'textTransform': 'uppercase',
    }

    def get_logo_for_navbar():
        try:
            return get_user_logo()
        except Exception:
            return None

    user_logo = get_logo_for_navbar()
    return html.Div(style={
        'backgroundColor': styles['bg_dark'],
        'minHeight': '100vh',
        'display': 'flex',
        'flexDirection': 'column',
    }, children=[
        # Navbar with full width
        dbc.Container(fluid=True, className="px-0", style={
            'backgroundColor': styles['bg_dark'],
            'boxShadow': '0 4px 20px rgba(30,60,114,0.4), 0 2px 8px rgba(30,60,114,0.3)',
            'position': 'relative',
            'zIndex': '1000',
            'backdropFilter': 'blur(10px)',
            'borderBottom': f'2px solid {styles["primary_solid_light"]}',
        }, children=[
            dbc.Container(className="px-4 py-3", children=[
                dbc.Row([
                    dbc.Col([
                        html.A(
                            html.Img(
                                src=user_logo if user_logo else "../pwr_logo.png",
                                style={
                                    'height': '60px', 
                                    'filter': 'drop-shadow(0 4px 8px rgba(0,0,0,0.5))',
                                    'transition': 'transform 0.3s ease'
                                },
                                className="d-none d-md-block"
                            ),
                            href="/",
                            style={'textDecoration': 'none'}
                        ),
                        # Mobile logo (smaller)
                        html.A(
                            html.Img(
                                src=user_logo if user_logo else "../pwr_logo.png",
                                style={
                                    'height': '45px', 
                                    'filter': 'drop-shadow(0 4px 8px rgba(0,0,0,0.5))',
                                },
                                className="d-md-none"
                            ),
                            href="/",
                            style={'textDecoration': 'none'}
                        )
                    ], width="auto", className="d-flex align-items-center"),
                    dbc.Col([], width=True),
                    dbc.Col([
                        dbc.Button(
                            [html.I(className="fas fa-home me-2 d-none d-md-inline"), "Home"],
                            href="/",
                            style={
                                'background': styles['primary_light'],
                                'border': f'2px solid {styles["primary_solid_light"]}',
                                'color': 'white',
                                'padding': '10px 20px',
                                'fontWeight': 'bold',
                                'fontSize': '0.95rem',
                                'borderRadius': '12px',
                                'boxShadow': '0 4px 12px rgba(30,60,114,0.3)',
                                'transition': 'all 0.3s ease',
                                'textTransform': 'uppercase',
                                'letterSpacing': '0.5px',
                            },
                            className="float-end"
                        )
                    ], width="auto", className="d-flex align-items-center")
                ], align="center", className="g-0")
            ])
        ]),
        # Notification container with proper positioning
        html.Div(
            id="notification-container",
            className="position-fixed bottom-0 end-0 m-3",
            style={"zIndex": 1050}
        ),

        # Main Content with responsive layout
        dbc.Container(className="py-4 py-lg-5", style={
            'flex': '1', 
            'backgroundColor': 'transparent',
            'maxWidth': '100%'
        }, children=[
            # Header with responsive typography
            dbc.Row(className="mb-4 mb-lg-5", children=[
                dbc.Col([
                    html.Div(className="text-center", children=[
                        html.H1(
                            "Portfolio Analysis",
                            className="display-5 fw-bold mb-3",
                            style={
                                'color': styles['text_primary'], 
                                'fontSize': 'clamp(2rem, 5vw, 3rem)',
                                'letterSpacing': '1px',
                                'textShadow': '0 4px 15px rgba(30,60,114,0.3)',
                                'background': styles['primary_light'],
                                'backgroundClip': 'text',
                                'WebkitBackgroundClip': 'text',
                                'WebkitTextFillColor': 'transparent',
                                'marginBottom': '1rem'
                            }
                        ),
                        html.P(
                            "Upload and analyze client portfolio statements with advanced insights",
                            className="lead",
                            style={
                                'color': styles['text_secondary'],
                                'fontSize': 'clamp(1rem, 3vw, 1.2rem)',
                                'maxWidth': '900px',
                                'margin': '0 auto',
                                'letterSpacing': '0.3px',
                                'lineHeight': '1.6'
                            }
                        ),
                    ])
                ], width=12)
            ]),

            # Upload Section with responsive design
            dbc.Row(className="justify-content-center", children=[
                dbc.Col(xl=10, lg=11, md=12, children=[
                    html.Div(style=card_style, children=[
                        # Header with better mobile spacing
                        html.Div(className="d-flex flex-column flex-md-row justify-content-between align-items-start align-items-md-center mb-4", children=[
                            html.H4("Client Portfolio Dashboard", style={
                                'color': styles['text_primary'],
                                'marginBottom': '1rem',
                                'fontSize': 'clamp(1.3rem, 4vw, 1.8rem)',
                                'fontWeight': '700',
                                'letterSpacing': '0.5px',
                            }, className="mb-3 mb-md-0"),
                            
                            # Add New Client Button - responsive
                            dbc.Button(
                                [
                                    html.I(className="fas fa-plus me-2"), 
                                    html.Span("Add Client", className="d-none d-sm-inline"),
                                    html.Span("Add", className="d-sm-none")
                                ],
                                id="add-client-btn",
                                color="primary",
                                style=button_style
                            ),
                        ]),
                        
                        # Client Table Container - responsive
                        html.Div(id="client-table-container", className="table-responsive")
                    ])
                ])
            ]),
            
            # Modal for Adding/Updating Clients - Enhanced responsive design
            dbc.Modal([
                dbc.ModalHeader(
                    html.H4(id="modal-title", children="Add New Client", style={
                        'color': styles['text_primary'],
                        'fontSize': 'clamp(1.2rem, 4vw, 1.5rem)',
                        'fontWeight': '700'
                    }),
                    close_button=True,
                    style={
                        'backgroundColor': styles['bg_card'],
                        'borderBottom': f'2px solid {styles["primary_solid_light"]}',
                        'color': styles['text_primary'],
                        'padding': '1.5rem'
                    }
                ),
                dbc.ModalBody([
                    html.Div(style=modal_card_style, children=[
                        # Client Name Input - responsive
                        html.Label("Client Name", style=form_label_style),
                        dbc.Input(
                            id="modal-client-name-input",
                            placeholder="Enter Client Name",
                            className="mb-4",
                            style={
                                "backgroundColor": styles['input_bg'],
                                "color": styles['text_primary'],
                                "border": styles['input_border'],
                                "padding": "12px 16px",
                                "borderRadius": "12px",
                                "height": "48px",
                                "fontSize": "1rem",
                                "boxShadow": "0 4px 12px rgba(0,0,0,0.2), inset 0 2px 4px rgba(30,60,114,0.1)",
                                "transition": "all 0.3s ease",
                            }
                        ),
                        
                        # PDF Upload - enhanced design
                        dcc.Upload(
                            id="modal-upload-data",
                            children=html.Div([
                                html.I(className="fas fa-file-pdf fa-3x mb-3", style={
                                    'color': styles['primary_solid_light'],
                                    'filter': 'drop-shadow(0 2px 4px rgba(0,0,0,0.3))'
                                }),
                                html.Div("Drag & Drop PDF Here", style={
                                    'fontWeight': '700',
                                    'fontSize': 'clamp(1rem, 3vw, 1.1rem)',
                                    'color': styles['text_primary']
                                }),
                                html.Div("or", style={
                                    'color': styles['text_muted'], 
                                    'margin': '0.5rem 0',
                                    'fontSize': '0.9rem'
                                }),
                                dbc.Button(
                                    [html.I(className="fas fa-folder-open me-2"), "Browse Files"],
                                    color="primary",
                                    className="mt-2",
                                    style={
                                        **button_style,
                                        'padding': '0.5rem 1rem',
                                        'fontSize': '0.9rem'
                                    }
                                ),
                            ], style={
                                'height': 'clamp(150px, 20vh, 200px)',
                                'lineHeight': '1.4',
                                'borderWidth': '3px',
                                'borderStyle': 'dashed',
                                'borderRadius': '16px',
                                'borderColor': styles['primary_solid_light'],
                                'textAlign': 'center',
                                'padding': '2rem 1rem',
                                'backgroundColor': 'rgba(30,60,114,0.05)',
                                'color': styles['text_primary'],
                                'display': 'flex',
                                'flexDirection': 'column',
                                'justifyContent': 'center',
                                'alignItems': 'center',
                                'transition': 'all 0.3s ease',
                                'backdropFilter': 'blur(5px)',
                            }),
                            multiple=False,
                            className="mb-4"
                        ),
                        # Password field - enhanced design
                        html.Div([
                            html.Label("PDF Password (if required)", style=form_label_style),
                            dbc.Input(
                                id="modal-pdf-password",
                                type="password",
                                placeholder="Enter Password for Protected PDF",
                                className="mb-3",
                                style={
                                    "backgroundColor": styles['input_bg'],
                                    "color": styles['text_primary'],
                                    "border": styles['input_border'],
                                    "padding": "12px 16px",
                                    "borderRadius": "12px",
                                    "height": "48px",
                                    "fontSize": "1rem",
                                    "boxShadow": "0 4px 12px rgba(0,0,0,0.2), inset 0 2px 4px rgba(30,60,114,0.1)",
                                    "transition": "all 0.3s ease",
                                }
                            ),
                        ], id="modal-password-container", style={"display": "none"}),
                        
                        # Status area with better styling
                        html.Div(id="modal-upload-status", className="mt-3"),
                    ])
                ], style={
                    'backgroundColor': styles['bg_card'],
                    'padding': '0'
                }),
                dbc.ModalFooter([
                    dbc.Button(
                        [html.I(className="fas fa-times me-2 d-none d-sm-inline"), "Cancel"],
                        id="modal-cancel-btn",
                        className="me-2",
                        style={
                            'backgroundColor': '#6c757d',
                            'border': 'none',
                            'color': 'white',
                            'padding': '0.6rem 1.2rem',
                            'borderRadius': '8px',
                            'transition': 'all 0.3s ease'
                        }
                    ),
                    dbc.Button(
                        [html.I(className="fas fa-cog me-2 d-none d-sm-inline"), "Process PDF"],
                        id="modal-process-btn",
                        color="primary",
                        disabled=True,
                        style=button_style
                    )
                ], style={
                    'backgroundColor': styles['bg_card'], 
                    'borderTop': f'2px solid {styles["primary_solid_light"]}',
                    'padding': '1.5rem'
                })
            ], 
            id="client-modal", 
            size="lg", 
            is_open=False,
            style={'backgroundColor': 'rgba(15,20,25,0.95)'},
            backdrop="static"
            ),
            
            # Confirmation Modal for Delete - Enhanced design
            dbc.Modal([
                dbc.ModalHeader(
                    html.H4("Confirm Delete", style={
                        'color': styles['text_primary'],
                        'fontSize': 'clamp(1.2rem, 4vw, 1.4rem)',
                        'fontWeight': '700'
                    }),
                    close_button=True,
                    style={
                        'backgroundColor': styles['bg_card'],
                        'borderBottom': f'2px solid {styles["danger_color"]}',
                        'color': styles['text_primary'],
                        'padding': '1.5rem'
                    }
                ),
                dbc.ModalBody([
                    html.Div([
                        html.I(className="fas fa-exclamation-triangle fa-3x mb-3", style={
                            'color': styles['warning_color'],
                            'filter': 'drop-shadow(0 2px 4px rgba(0,0,0,0.3))'
                        }),
                        html.P("Are you sure you want to delete this client's data?", style={
                            'fontSize': 'clamp(1rem, 3vw, 1.1rem)',
                            'color': styles['text_primary'],
                            'textAlign': 'center',
                            'margin': '0'
                        })
                    ], style={'textAlign': 'center'})
                ], style={
                    'backgroundColor': styles['bg_card'],
                    'color': styles['text_primary'],
                    'padding': '2rem 1rem'
                }),
                dbc.ModalFooter([
                    dbc.Button(
                        [html.I(className="fas fa-times me-2 d-none d-sm-inline"), "Cancel"], 
                        id="delete-cancel-btn", 
                        className="me-2",
                        style={
                            'backgroundColor': '#6c757d',
                            'border': 'none',
                            'color': 'white',
                            'padding': '0.6rem 1.2rem',
                            'borderRadius': '8px',
                            'transition': 'all 0.3s ease'
                        }
                    ),
                    dbc.Button(
                        [html.I(className="fas fa-trash me-2 d-none d-sm-inline"), "Delete"], 
                        id="delete-confirm-btn", 
                        color="danger",
                        style={
                            'backgroundColor': styles['danger_color'],
                            'border': 'none',
                            'color': 'white',
                            'padding': '0.6rem 1.2rem',
                            'borderRadius': '8px',
                            'transition': 'all 0.3s ease',
                            'boxShadow': '0 4px 12px rgba(220,53,69,0.3)'
                        }
                    )
                ], style={
                    'backgroundColor': styles['bg_card'], 
                    'borderTop': f'2px solid {styles["danger_color"]}',
                    'padding': '1.5rem'
                })
            ], 
            id="delete-modal", 
            is_open=False,
            style={'backgroundColor': 'rgba(15,20,25,0.95)'},
            backdrop="static"
            ),
            
            # Hidden divs to store data
            html.Div(id="current-client-filename", style={"display": "none"}),
            html.Div(id="is-update-mode", style={"display": "none"}),
        ]),

        # Enhanced Footer with better responsive design
        html.Footer(
            dbc.Container(fluid=True, className="px-0", style={
                'backgroundColor': styles['bg_card'],
                'borderTop': f'2px solid {styles["primary_solid_light"]}',
                'boxShadow': '0 -4px 20px rgba(30,60,114,0.2)',
            }, children=[
                dbc.Container([
                    html.P(
                        children=[
                            "Developed by © 2025 ",
                            html.A(
                                "Derrise",
                                href="https://ramitdesai7.wixsite.com/derrise",
                                target="_blank",
                                style={
                                    'textDecoration': 'none',
                                    'fontWeight': 'bold',
                                    'fontSize': 'clamp(0.9rem, 3vw, 1rem)',
                                    'color': styles['primary_solid_light'],
                                    'transition': 'color 0.3s ease',
                                    'letterSpacing': '0.5px',
                                },
                                className="derrise-link"
                            ),
                            ". All rights reserved."
                        ],
                        className="text-center",
                        style={
                            'color': styles['text_secondary'],
                            'margin': '0',
                            'padding': '1.5rem 1rem',
                            'fontSize': 'clamp(0.85rem, 3vw, 0.95rem)',
                            'letterSpacing': '0.3px',
                            'lineHeight': '1.5',
                        }
                    )
                ])
            ])
        ),
    ])

# Initialize the Dash app with enhanced styling
app = dash.Dash(
    __name__, 
    external_stylesheets=[
        dbc.themes.BOOTSTRAP,
        "https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/css/all.min.css"
    ],
    suppress_callback_exceptions=True,
    requests_pathname_prefix='/portfolio/',
    meta_tags=[
        {"name": "viewport", "content": "width=device-width, initial-scale=1.0"},
        {"name": "description", "content": "Professional Portfolio Analysis Platform"},
    ]
)
# Set the same secret key as Flask app
app.server.secret_key = 'your_secret_key_here'

# Add custom CSS for enhanced styling and responsiveness
app.index_string = '''
<!DOCTYPE html>
<html>
<head>
{%metas%}
<title>{%title%}</title>
{%favicon%}
{%css%}
<style>
    /* Custom CSS for enhanced styling */
    body {
        font-family: 'Inter', 'Segoe UI', -apple-system, BlinkMacSystemFont, sans-serif !important;
        background: linear-gradient(135deg, #0f1419 0%, #1a2332 100%) !important;
    }
    
    /* Button hover effects */
    .btn:hover {
        transform: translateY(-2px) !important;
        background-color: rgba(255,255,255,0.1) !important;
    }
    
    /* Specific hover effects for bordered buttons */
    .btn[style*="border-color: #3d5aa8"]:hover {
        background-color: rgba(61,90,168,0.1) !important;
        border-color: #4a6bb8 !important;
        color: #4a6bb8 !important;
    }
    
    .btn[style*="border-color: #ffa500"]:hover {
        background-color: rgba(255,165,0,0.1) !important;
        border-color: #ffb733 !important;
        color: #ffb733 !important;
    }
    
    .btn[style*="border-color: #dc3545"]:hover {
        background-color: rgba(220,53,69,0.1) !important;
        border-color: #e55569 !important;
        color: #e55569 !important;
    }
    
    /* Table responsiveness */
    .table-responsive {
        border-radius: 12px !important;
        overflow: hidden !important;
    }
    
    /* Upload area hover effect */
    .upload-area:hover {
        border-color: #4a6bb8 !important;
        background-color: rgba(30,60,114,0.1) !important;
    }
    
    /* Modal backdrop blur */
    .modal-backdrop {
        backdrop-filter: blur(8px) !important;
    }
    
    /* Scrollbar styling */
    ::-webkit-scrollbar {
        width: 8px;
    }
    
    ::-webkit-scrollbar-track {
        background: rgba(26,35,50,0.3);
        border-radius: 10px;
    }
    
    ::-webkit-scrollbar-thumb {
        background: linear-gradient(135deg, #3d5aa8, #4a6bb8);
        border-radius: 10px;
    }
    
    ::-webkit-scrollbar-thumb:hover {
        background: linear-gradient(135deg, #4a6bb8, #5c7bc8);
    }
    
    /* Mobile optimizations */
    @media (max-width: 768px) {
        .container {
            padding-left: 1rem !important;
            padding-right: 1rem !important;
        }
        
        .modal-dialog {
            margin: 0.5rem !important;
        }
        
        .card {
            margin-bottom: 1rem !important;
        }
        
        .btn {
            padding: 0.5rem 0.8rem !important;
            font-size: 0.85rem !important;
        }
    }
    
    /* Enhanced card animations */
    .card-hover {
        transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1) !important;
    }
    
    .card-hover:hover {
        transform: translateY(-4px) !important;
        box-shadow: 0 12px 40px rgba(30,60,114,0.3) !important;
    }
    
    /* Toggle icon animation */
    .fas.fa-chevron-down {
        transition: transform 0.3s ease !important;
    }
    
    .fas.fa-chevron-up {
        transition: transform 0.3s ease !important;
        transform: rotate(180deg) !important;
    }
    
    /* Mobile toggle button hover */
    .btn:hover .fas.fa-chevron-down,
    .btn:hover .fas.fa-chevron-up {
        transform: scale(1.1) !important;
    }
    
    /* Loading states */
    .loading {
        opacity: 0.7 !important;
        pointer-events: none !important;
    }
    
    /* Text selection */
    ::selection {
        background-color: rgba(30,60,114,0.3) !important;
    }
    
    /* Link hover effects */
    .derrise-link:hover {
        color: #4a6bb8 !important;
        text-decoration: underline !important;
    }
    
    /* Focus states for accessibility */
    .btn:focus,
    .form-control:focus {
        box-shadow: 0 0 0 0.2rem rgba(61,90,168,0.25) !important;
        border-color: #4a6bb8 !important;
    }
</style>
</head>
<body>
{%app_entry%}
<footer>
{%config%}
{%scripts%}
{%renderer%}
</footer>
</body>
</html>
'''

app.layout = portfolio_analysis_layout

# Callbacks
@app.callback(
    [Output({"type": "mobile-options", "index": dash.dependencies.MATCH}, "style"),
     Output({"type": "toggle-icon", "index": dash.dependencies.MATCH}, "className")],
    [Input({"type": "toggle-btn", "index": dash.dependencies.MATCH}, "n_clicks")],
    [State({"type": "mobile-options", "index": dash.dependencies.MATCH}, "style")],
    prevent_initial_call=True
)
def toggle_mobile_options(n_clicks, current_style):
    """Toggle mobile options visibility"""
    if n_clicks:
        if current_style and current_style.get('display') == 'block':
            return {'display': 'none'}, "fas fa-chevron-down"
        else:
            return {'display': 'block'}, "fas fa-chevron-up"
    return {'display': 'none'}, "fas fa-chevron-down"

@app.callback(
    Output("client-table-container", "children"),
    [Input("client-modal", "is_open")],
    prevent_initial_call=False
)
def update_client_table(modal_is_open):
    """Update the client table with current files"""
    client_files = get_client_files()
    
    if not client_files:
        return html.Div([
            html.I(className="fas fa-folder-open fa-4x mb-4", 
                  style={'color': 'rgba(62,90,168,0.4)'}),
            html.H5("No clients found", style={
                'color': 'rgba(255,255,255,0.7)',
                'fontSize': 'clamp(1.2rem, 4vw, 1.5rem)',
                'fontWeight': '600'
            }),
            html.P("Add your first client to get started", 
                  style={
                      'color': 'rgba(255,255,255,0.5)',
                      'fontSize': 'clamp(0.9rem, 3vw, 1rem)'
                  })
        ], style={'textAlign': 'center', 'padding': 'clamp(2rem, 8vw, 4rem)'})
    
    # Enhanced responsive table styles
    table_style = {
        'backgroundColor': 'rgba(26,35,50,0.6)',
        'borderRadius': '12px',
        'overflow': 'hidden',
        'boxShadow': '0 8px 32px rgba(0,0,0,0.3)',
        'backdropFilter': 'blur(10px)',
        'width': '100%'
    }
    
    header_style = {
        'backgroundColor': 'rgba(30,60,114,0.4)',
        'color': '#ffffff',
        'fontWeight': '700',
        'padding': 'clamp(0.8rem, 3vw, 1.2rem)',
        'border': 'none',
        'fontSize': 'clamp(0.85rem, 3vw, 1rem)',
        'letterSpacing': '0.5px',
        'textTransform': 'uppercase'
    }
    
    cell_style = {
        'backgroundColor': 'rgba(26,35,50,0.7)',
        'color': '#ffffff',
        'padding': 'clamp(0.8rem, 3vw, 1.2rem)',
        'border': 'none',
        'borderBottom': '1px solid rgba(62,90,168,0.2)',
        'fontSize': 'clamp(0.85rem, 3vw, 0.95rem)',
        'verticalAlign': 'middle'
    }
    
    # Enhanced responsive button styles with borders instead of backgrounds
    base_btn_style = {
        'backgroundColor': 'transparent',
        'padding': 'clamp(0.4rem, 2vw, 0.6rem) clamp(0.6rem, 3vw, 1rem)',
        'borderRadius': '8px',
        'fontSize': 'clamp(0.75rem, 2.5vw, 0.85rem)',
        'fontWeight': '600',
        'transition': 'all 0.3s ease',
        'cursor': 'pointer',
        'marginBottom': '0.25rem',
        'display': 'inline-block',
        'borderWidth': '2px',
        'borderStyle': 'solid'
    }
    
    # View buttons with blue border
    dashboard_btn_style = {
        **base_btn_style,
        'borderColor': '#4299e1',
        'color': '#4299e1',
    }
    
    data_btn_style = {
        **base_btn_style,
        'borderColor': '#4299e1',
        'color': '#4299e1',
    }
    
    # Action buttons with respective colored borders
    update_btn_style = {
        **base_btn_style,
        'borderColor': '#ffa500',  # Orange
        'color': '#ffa500',
    }
    
    delete_btn_style = {
        **base_btn_style,
        'borderColor': '#dc3545',
        'color': '#dc3545',
    }
    
    # Create responsive table structure
    table_rows = []
    
    # Header row - new structure with View and Action columns
    table_rows.append(
        html.Tr([
            html.Th("Client", style=header_style, className="d-table-cell"),
            html.Th("Last Updated", style=header_style, className="d-none d-md-table-cell"),
            html.Th("View", style={**header_style, 'textAlign': 'center'}, className="d-none d-md-table-cell"),
            html.Th("Actions", style={**header_style, 'textAlign': 'center'}, className="d-none d-md-table-cell"),
        ])
    )
    
    # Data rows with responsive design and toggle mechanism
    for i, client in enumerate(client_files):
        # Desktop view buttons
        view_buttons_desktop = html.Div([
            html.A(
                [html.I(className="fas fa-chart-line me-1"), "Dashboard"],
                href=f"/dashboard?file={client['filename']}",
                target="_blank",
                style={
                    **dashboard_btn_style,
                    'textDecoration': 'none',
                    'display': 'inline-block',
                    'textAlign': 'center'
                }
            ),
            dbc.Button(
                [html.I(className="fas fa-file-excel me-1"), "Data"],
                id={"type": "data-btn", "index": client['filename']},
                size="sm",
                style=data_btn_style
            ),
        ], style={'textAlign': 'center'})
        
        # Desktop action buttons
        action_buttons_desktop = html.Div([
            dbc.Button(
                [html.I(className="fas fa-edit me-1"), "Update"],
                id={"type": "update-btn", "index": client['filename']},
                size="sm",
                style=update_btn_style
            ),
            dbc.Button(
                [html.I(className="fas fa-trash me-1"), "Delete"],
                id={"type": "delete-btn", "index": client['filename']},
                size="sm",
                style=delete_btn_style
            )
        ], style={'textAlign': 'center'})
        
        # Mobile toggle button - smaller and inline
        mobile_toggle = dbc.Button(
            [html.I(className="fas fa-chevron-down", id={"type": "toggle-icon", "index": i})],
            id={"type": "toggle-btn", "index": i},
            size="sm",
            style={
                'border': '2px solid #3d5aa8',
                'backgroundColor': 'transparent',
                'color': '#3d5aa8',
                'borderRadius': '6px',
                'padding': '0.25rem 0.4rem',
                'fontSize': '0.75rem',
                'height': '28px',
                'width': '32px',
                'display': 'inline-flex',
                'alignItems': 'center',
                'justifyContent': 'center',
                'marginLeft': '0.5rem',
                'transition': 'all 0.3s ease'
            }
        )
        
        # Mobile expandable options (initially hidden) - single section with all options
        mobile_options = html.Div([
            html.Hr(style={'margin': '0.75rem 0', 'borderColor': 'rgba(62,90,168,0.3)'}),
            
            # All options in one section
            html.Div([
                # View buttons
                html.A(
                    [html.I(className="fas fa-chart-line me-1"), "Dashboard"],
                    href=f"/dashboard?file={client['filename']}",
                    target="_blank",
                    style={
                        **dashboard_btn_style, 
                        'marginBottom': '0.5rem',
                        'width': '48%',
                        'minWidth': '120px',
                        'textDecoration': 'none',
                        'display': 'inline-block',
                        'textAlign': 'center'
                    }
                ),
                dbc.Button(
                    [html.I(className="fas fa-file-excel me-1"), "Data"],
                    id={"type": "data-btn-mobile", "index": client['filename']},
                    size="sm",
                    style={
                        **data_btn_style,
                        'marginBottom': '0.5rem',
                        'width': '48%',
                        'minWidth': '120px'
                    }
                ),
                # Action buttons
                dbc.Button(
                    [html.I(className="fas fa-edit me-1"), "Update"],
                    id={"type": "update-btn-mobile", "index": client['filename']},
                    size="sm",
                    style={
                        **update_btn_style, 
                        'marginBottom': '0.5rem',
                        'width': '48%',
                        'minWidth': '120px'
                    }
                ),
                dbc.Button(
                    [html.I(className="fas fa-trash me-1"), "Delete"],
                    id={"type": "delete-btn-mobile", "index": client['filename']},
                    size="sm",
                    style={
                        **delete_btn_style,
                        'marginBottom': '0.5rem',
                        'width': '48%',
                        'minWidth': '120px'
                    }
                ),
            ], style={
                'display': 'flex', 
                'flexWrap': 'wrap', 
                'gap': '0.25rem',
                'justifyContent': 'space-between'
            })
        ], id={"type": "mobile-options", "index": i}, style={'display': 'none'})
        
        table_rows.append(
            html.Tr([
                # Client name cell with responsive text and inline toggle
                html.Td([
                    # Mobile: Name, date, and toggle button in one line
                    html.Div([
                        html.Div([
                            html.Div(client['client_name'], style={
                                'fontWeight': '600',
                                'fontSize': 'clamp(0.9rem, 3vw, 1rem)',
                                'marginBottom': '0.15rem'
                            }),
                            html.Div(
                                client['last_processed'].strftime('%Y-%m-%d %H:%M'),
                                style={
                                    'color': 'rgba(255,255,255,0.7)',
                                    'fontSize': 'clamp(0.7rem, 2.5vw, 0.8rem)',
                                },
                                className="d-md-none"  # Only show date in mobile under the name
                            )
                        ], style={'flex': '1'}),
                        # Toggle button inline with name and date
                        html.Div([
                            mobile_toggle
                        ], style={'display': 'flex', 'alignItems': 'flex-start'}, className="d-md-none")
                    ], style={'display': 'flex', 'alignItems': 'flex-start', 'justifyContent': 'space-between'}, className="d-md-none"),
                    
                    # Desktop: Just the name
                    html.Div(client['client_name'], style={
                        'fontWeight': '600',
                        'fontSize': 'clamp(0.9rem, 3vw, 1rem)',
                    }, className="d-none d-md-block"),
                    
                    # Mobile options (expandable)
                    mobile_options
                ], style=cell_style),
                # Date cell - hidden on mobile
                html.Td(
                    client['last_processed'].strftime('%Y-%m-%d %H:%M'),
                    style=cell_style,
                    className="d-none d-md-table-cell"
                ),
                # View buttons - desktop only
                html.Td(view_buttons_desktop, style=cell_style, className="d-none d-md-table-cell"),
                # Action buttons - desktop only
                html.Td(action_buttons_desktop, style=cell_style, className="d-none d-md-table-cell"),
            ], id=f"table-row-{i}")
        )
    
    return html.Div([
        html.Table(table_rows, style=table_style, className="w-100")
    ], className="table-responsive")

@app.callback(
    [Output("client-modal", "is_open"),
     Output("modal-title", "children"),
     Output("modal-client-name-input", "value"),
     Output("is-update-mode", "children"),
     Output("current-client-filename", "children")],
    [Input("add-client-btn", "n_clicks"),
     Input({"type": "update-btn", "index": dash.dependencies.ALL}, "n_clicks"),
     Input({"type": "update-btn-mobile", "index": dash.dependencies.ALL}, "n_clicks"),
     Input("modal-cancel-btn", "n_clicks")],
    [State("client-modal", "is_open")],
    prevent_initial_call=True
)
def toggle_client_modal(add_clicks, update_clicks, update_clicks_mobile, cancel_clicks, is_open):
    """Toggle client modal and set mode (add/update)"""
    ctx = callback_context
    
    if not ctx.triggered:
        return False, "Add New Client", "", "false", ""
    
    trigger_id = ctx.triggered[0]['prop_id']
    trigger_value = ctx.triggered[0]['value']
    
    if "add-client-btn" in trigger_id and trigger_value:
        return True, "Add New Client", "", "false", ""
    
    elif ("update-btn" in trigger_id) and (any(update_clicks or []) or any(update_clicks_mobile or [])):
        # Find which update button was clicked
        import json
        try:
            # Parse the pattern matcher ID
            button_id = json.loads(trigger_id.split('.')[0])
            filename = button_id['index']
            client_name = filename.rsplit('_', 1)[0] if '_' in filename else filename.replace('.xlsx', '')
            return True, "Update Client Data", client_name, "true", filename
        except (json.JSONDecodeError, KeyError):
            # Fallback: use the button index to get filename
            client_files = get_client_files()
            all_update_clicks = (update_clicks or []) + (update_clicks_mobile or [])
            for i, clicks in enumerate(all_update_clicks):
                if clicks and i < len(client_files):
                    filename = client_files[i]['filename']
                    client_name = client_files[i]['client_name']
                    return True, "Update Client Data", client_name, "true", filename
    
    elif "modal-cancel-btn" in trigger_id and trigger_value:
        return False, "Add New Client", "", "false", ""
    
    return is_open, "Add New Client", "", "false", ""

@app.callback(
    [Output("modal-pdf-password", "style"),
     Output("modal-password-container", "style"),
     Output("modal-upload-status", "children"),
     Output("modal-process-btn", "disabled")],
    [Input("modal-upload-data", "contents"),
     Input("modal-upload-data", "filename")],
    prevent_initial_call=True
)
def check_modal_pdf_protection(contents, filename):
    """Check if uploaded PDF is password protected in modal"""
    if contents and filename:
        # Create temporary file to check if it's password protected
        content_type, content_string = contents.split(',')
        decoded = base64.b64decode(content_string)
        # Create upload directory if it doesn't exist
        upload_dir, _ = get_user_dirs()
        # Save temporarily
        temp_path = os.path.join(upload_dir, "temp_check.pdf")
        with open(temp_path, 'wb') as f:
            f.write(decoded)
        if is_pdf_password_protected(temp_path):
            # Show password field and update status
            return (
                {'display': 'block', 'width': '100%'},
                {'display': 'block'},
                html.Div([
                    html.I(className="fas fa-lock me-2", style={'color': '#ffc107'}),
                    "PDF is password protected. Please enter the password."
                ], style={"color": "#ffc107", "fontWeight": "bold"}),
                False  # Enable the process button
            )
        else:
            # Hide password field but show success message
            return (
                {'display': 'none'},
                {'display': 'none'},
                html.Div([
                    html.I(className="fas fa-check-circle me-2", style={'color': '#28a745'}),
                    "PDF uploaded successfully. Ready to process."
                ], style={"color": "#28a745", "fontWeight": "bold"}),
                False  # Enable the process button
            )
    
    # Default state - nothing uploaded
    return {'display': 'none'}, {'display': 'none'}, "", True

@app.callback(
    [Output("modal-upload-status", "children", allow_duplicate=True),
     Output("client-modal", "is_open", allow_duplicate=True)],
    [Input("modal-process-btn", "n_clicks")],
    [State("modal-upload-data", "contents"),
     State("modal-upload-data", "filename"),
     State("modal-pdf-password", "value"),
     State("modal-client-name-input", "value"),
     State("is-update-mode", "children"),
     State("current-client-filename", "children")],
    prevent_initial_call=True
)
def process_modal_pdf(n_clicks, contents, filename, password, client_name, is_update, current_filename):
    """Process PDF from modal"""
    if n_clicks and contents and filename and client_name:
        try:
            is_update_mode = is_update == "true"
            existing_filename = current_filename if is_update_mode else None
            
            # Process the PDF
            success, message = process_pdf(contents, filename, password, client_name, 
                                         is_update_mode, existing_filename)
            
            if success:
                # Close modal and show success message
                return (
                    html.Div([
                        html.I(className="fas fa-check-circle me-2", style={'color': '#28a745'}),
                        message
                    ], style={"color": "#28a745", "fontWeight": "bold"}),
                    False  # Close modal
                )
            else:
                # Show error message but keep modal open
                return (
                    html.Div([
                        html.I(className="fas fa-exclamation-circle me-2", style={'color': '#dc3545'}),
                        message
                    ], style={"color": "#dc3545", "fontWeight": "bold"}),
                    no_update
                )
                
        except Exception as e:
            logging.error(f"Error in modal process callback: {e}")
            return (
                html.Div([
                    html.I(className="fas fa-exclamation-circle me-2", style={'color': '#dc3545'}),
                    f"Error processing PDF: {str(e)}"
                ], style={"color": "#dc3545", "fontWeight": "bold"}),
                no_update
            )
    
    return no_update, no_update

# Global variable to track which file to delete
file_to_delete = None

@app.callback(
    Output("delete-modal", "is_open"),
    [Input({"type": "delete-btn", "index": dash.dependencies.ALL}, "n_clicks"),
     Input({"type": "delete-btn-mobile", "index": dash.dependencies.ALL}, "n_clicks"),
     Input("delete-cancel-btn", "n_clicks"),
     Input("delete-confirm-btn", "n_clicks")],
    [State("delete-modal", "is_open")],
    prevent_initial_call=True
)
def toggle_delete_modal(delete_clicks, delete_clicks_mobile, cancel_clicks, confirm_clicks, is_open):
    """Toggle delete confirmation modal"""
    global file_to_delete
    ctx = callback_context
    
    if not ctx.triggered:
        return False
    
    trigger_id = ctx.triggered[0]['prop_id']
    trigger_value = ctx.triggered[0]['value']
    
    # Only open modal if delete button was actually clicked (not just triggered)
    if "delete-btn" in trigger_id and trigger_value and (any(delete_clicks or []) or any(delete_clicks_mobile or [])):
        # Store which file should be deleted
        import json
        try:
            button_data = json.loads(trigger_id.split('.')[0])
            file_to_delete = button_data['index']
        except (json.JSONDecodeError, KeyError):
            # Fallback: find the clicked button
            all_delete_clicks = (delete_clicks or []) + (delete_clicks_mobile or [])
            client_files = get_client_files()
            for i, clicks in enumerate(all_delete_clicks):
                if clicks and clicks > 0 and i < len(client_files):
                    file_to_delete = client_files[i]['filename']
                    break
        return True
    elif ("delete-cancel-btn" in trigger_id or "delete-confirm-btn" in trigger_id) and trigger_value:
        return False
    
    return is_open

@app.callback(
    Output("client-table-container", "children", allow_duplicate=True),
    [Input("delete-confirm-btn", "n_clicks")],
    prevent_initial_call=True
)
def delete_client_data(confirm_clicks):
    """Delete client data when confirmed"""
    global file_to_delete
    
    if confirm_clicks and file_to_delete:
        success, message = delete_client_file(file_to_delete)
        if success:
            logging.info(f"Deleted file: {file_to_delete}")
        file_to_delete = None  # Reset after deletion
        
        # Return updated client table
        return update_client_table(False)
    
    return no_update

@app.callback(
    Output("notification-container", "children"),
    [Input({"type": "data-btn", "index": dash.dependencies.ALL}, "n_clicks"),
     Input({"type": "data-btn-mobile", "index": dash.dependencies.ALL}, "n_clicks")],
    prevent_initial_call=True
)
def open_excel_file(data_clicks, data_clicks_mobile):
    """Open Excel file when Data button is clicked"""
    ctx = callback_context
    
    all_data_clicks = (data_clicks or []) + (data_clicks_mobile or [])
    
    if not ctx.triggered or not any(all_data_clicks):
        return no_update
    
    trigger_id = ctx.triggered[0]['prop_id']
    trigger_value = ctx.triggered[0]['value']
    
    if "data-btn" in trigger_id and trigger_value:
        try:
            # More robust way to extract the button data
            # The trigger_id format is usually: '{"type":"data-btn","index":"filename"}.n_clicks'
            # Extract the JSON part before the dot
            json_part = trigger_id.split('.')[0]
            
            # Add debugging
            print(f"Trigger ID: {trigger_id}")
            print(f"JSON part: {json_part}")
            
            # Parse the JSON
            button_data = json.loads(json_part)
            filename = button_data['index']
            
            print(f"Extracted filename: {filename}")
            
            # Full path to the Excel file
            _, output_dir = get_user_dirs()
            excel_path = os.path.join(output_dir, filename)
            
            if os.path.exists(excel_path):
                # Try to open the Excel file with the default system application
                import subprocess
                import platform
                
                try:
                    if platform.system() == 'Darwin':  # macOS
                        subprocess.run(['open', excel_path])
                    elif platform.system() == 'Windows':  # Windows
                        os.startfile(excel_path)
                    else:  # Linux and other Unix-like systems
                        subprocess.run(['xdg-open', excel_path])
                    
                    # Return success notification
                    return dbc.Alert(
                        [
                            html.I(className="fas fa-check-circle me-2"),
                            f"Opening Excel file: {filename}"
                        ],
                        color="success",
                        dismissable=True,
                        duration=3000,
                        style={'margin': '0'}
                    )
                except Exception as e:
                    logging.error(f"Error opening Excel file: {e}")
                    # Return error notification
                    return dbc.Alert(
                        [
                            html.I(className="fas fa-exclamation-circle me-2"),
                            f"Error opening Excel file: {str(e)}"
                        ],
                        color="danger",
                        dismissable=True,
                        duration=5000,
                        style={'margin': '0'}
                    )
            else:
                # File doesn't exist
                return dbc.Alert(
                    [
                        html.I(className="fas fa-exclamation-triangle me-2"),
                        f"Excel file not found: {filename}"
                    ],
                    color="warning",
                    dismissable=True,
                    duration=4000,
                    style={'margin': '0'}
                )
                
        except json.JSONDecodeError as e:
            logging.error(f"JSON decode error: {e}")
            logging.error(f"Trigger ID that caused error: {trigger_id}")
            
            # Alternative approach - use the button index to find the file
            try:
                # Find which button was clicked by checking n_clicks values
                client_files = get_client_files()
                clicked_index = None
                
                for i, clicks in enumerate(data_clicks or []):
                    if clicks and clicks > 0:  # This button was clicked
                        clicked_index = i
                        break
                
                if clicked_index is not None and clicked_index < len(client_files):
                    filename = client_files[clicked_index]['filename']
                    _, output_dir = get_user_dirs()
                    excel_path = os.path.join(output_dir, filename)
                    
                    if os.path.exists(excel_path):
                        import subprocess
                        import platform
                        
                        if platform.system() == 'Darwin':  # macOS
                            subprocess.run(['open', excel_path])
                        elif platform.system() == 'Windows':  # Windows
                            os.startfile(excel_path)
                        else:  # Linux and other Unix-like systems
                            subprocess.run(['xdg-open', excel_path])
                        
                        return dbc.Alert(
                            [
                                html.I(className="fas fa-check-circle me-2"),
                                f"Opening Excel file: {filename}"
                            ],
                            color="success",
                            dismissable=True,
                            duration=3000,
                            style={'margin': '0'}
                        )
                    else:
                        return dbc.Alert(
                            [
                                html.I(className="fas fa-exclamation-triangle me-2"),
                                f"Excel file not found: {filename}"
                            ],
                            color="warning",
                            dismissable=True,
                            duration=4000,
                            style={'margin': '0'}
                        )
                else:
                    return dbc.Alert(
                        [
                            html.I(className="fas fa-exclamation-circle me-2"),
                            "Could not identify which file to open"
                        ],
                        color="danger",
                        dismissable=True,
                        duration=3000,
                        style={'margin': '0'}
                    )
                    
            except Exception as e2:
                logging.error(f"Fallback method also failed: {e2}")
                return dbc.Alert(
                    [
                        html.I(className="fas fa-exclamation-circle me-2"),
                        "Error processing request"
                    ],
                    color="danger",
                    dismissable=True,
                    duration=3000,
                    style={'margin': '0'}
                )
        
        except Exception as e:
            logging.error(f"Unexpected error in data button callback: {e}")
            return dbc.Alert(
                [
                    html.I(className="fas fa-exclamation-circle me-2"),
                    f"Unexpected error: {str(e)}"
                ],
                color="danger",
                dismissable=True,
                duration=5000,
                style={'margin': '0'}
            )
    
    return no_update

@app.server.before_request
def restrict_dash():
    if not is_user_authenticated(flask.session):
        return flask.redirect('/')

if __name__ == '__main__':
    app.run(debug=True)