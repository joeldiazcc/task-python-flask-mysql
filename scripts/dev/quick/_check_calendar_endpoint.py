from app import app
from flask import url_for
with app.test_request_context('/'):
    print('Resolved calendar_view ->', url_for('calendar_view'))
