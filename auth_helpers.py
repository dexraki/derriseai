# auth_helpers.py
import json
import os

def get_user(username):
    status_file = os.path.join(os.path.dirname(__file__), 'status.json')
    with open(status_file, 'r') as f:
        users = json.load(f)
    for user in users:
        if user['username'] == username:
            return user
    return None

def is_user_authenticated(session):
    if 'username' not in session:
        return False
    user = get_user(session['username'])
    if not user or user.get('status', 0) != 1:
        return False
    return True