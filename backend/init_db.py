
"""Initialize InvoiceGuard database before starting Gunicorn."""

from app import create_app
from app.models import db

app = create_app("production")

with app.app_context():
    db.create_all()
    print("InvoiceGuard database initialized successfully.")
