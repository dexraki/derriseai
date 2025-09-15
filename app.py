from flask import Flask, render_template_string, send_from_directory, render_template, request, redirect, url_for, session
from withdrawal_page import withdrawal_bp
from mf_page import mf_bp
from werkzeug.middleware.dispatcher import DispatcherMiddleware
from werkzeug.serving import run_simple
import os

# Import the Dash apps
from portfolio import app as portfolio_dash_app
from dashboard import app as dashboard_flask_app
from auth_helpers import get_user, is_user_authenticated


app = Flask(__name__)
app.secret_key = 'your_secret_key_here'  # Change this to a secure random value
app.register_blueprint(withdrawal_bp, url_prefix="/withdrawal")
app.register_blueprint(mf_bp, url_prefix="/mf")

# Enforce user status check on all pages except login/logout/static
@app.before_request
def check_user_status():
    allowed_endpoints = {'login', 'logout', 'serve_logo', 'serve_static_files', 'static'}
    if request.endpoint in allowed_endpoints or request.endpoint is None:
        return
    if 'username' in session:
        user = get_user(session['username'])
        if not user or user.get('status', 0) != 1:
            session.clear()
            return redirect(url_for('login'))
    else:
        return redirect(url_for('login'))

# Serve static files from the root directory
@app.route('/pwr_logo.png')
def serve_logo():
    return send_from_directory('.', 'pwr_logo.png')

@app.route('/<path:filename>')
def serve_static_files(filename):
    # Only serve specific file types for security
    allowed_extensions = ['.png', '.jpg', '.jpeg', '.gif', '.ico', '.css', '.js']
    if any(filename.endswith(ext) for ext in allowed_extensions):
        return send_from_directory('.', filename)
    return "File not found", 404

import json
from werkzeug.security import check_password_hash, generate_password_hash

# Helper to load users from status.json
def load_users():
    with open('status.json', 'r') as f:
        return json.load(f)

# Helper to get user by username


# Login route
@app.route('/', methods=['GET', 'POST'])
def login():
    if 'username' in session:
        return redirect(url_for('home'))
    error = None
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = get_user(username)
        if user and (user.get('password_hashed') and check_password_hash(user['password_hashed'], password) or user.get('password') == password):
            if user['status'] == 1:
                session['username'] = user['username']
                session['logo'] = user.get('logo', '')
                return redirect(url_for('home'))
            else:
                error = 'Subscription inactive. Please contact support.'
        else:
            error = 'Invalid username or password.'
    return render_template('login.html', error=error)

# Logout route
@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

# Home/dashboard route (after login)
# Update the home route to use the helper
@app.route('/home')
def home():
    if not is_user_authenticated(session):
        return redirect(url_for('login'))
    
    user = get_user(session['username'])
    # Use logo_page for the logo on the page
    logo_page = user.get('logo_page', '')
    return render_template('dashboard.html', username=session['username'], logo=logo_page)

if __name__ == '__main__':
    # Create the dispatcher middleware to integrate Dash apps
    application = DispatcherMiddleware(app, {
        '/portfolio': portfolio_dash_app.server,
        '/dashboard': dashboard_flask_app
    })
    
    # Run the combined application
    run_simple('localhost', 8050, application, use_reloader=True, use_debugger=True)