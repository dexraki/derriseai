def get_user_logo_pdf(username):
    """
    Returns the logo_pdf path for the given username from status.json.
    """
    import os, json
    status_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'status.json')
    with open(status_file, 'r') as f:
        users = json.load(f)
    for user in users:
        if user['username'] == username:
            return user.get('logo_pdf', 'static/logos/pdf/default.png')
    return 'static/logos/pdf/default.png'
