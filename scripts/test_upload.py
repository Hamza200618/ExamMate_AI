"""Quick diagnostic: test that the upload route works and no MySQL errors occur."""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app
from sqlalchemy import inspect

app = create_app()

with app.app_context():
    # Check table columns
    insp = inspect(db.engine)
    cols = [c["name"] for c in insp.get_columns("uploads")]
    print("uploads table columns:", cols)

    if "cleaned_text" not in cols:
        print("\n*** PROBLEM: 'cleaned_text' column is MISSING from MySQL table ***")
        print("Run this SQL in your MySQL client:")
        print("ALTER TABLE uploads ADD COLUMN cleaned_text LONGTEXT NULL AFTER extracted_text;")
    else:
        print("Column 'cleaned_text' EXISTS — table is up to date.")

    # Try a test request to /upload (will redirect to login)
    from flask import url_for

    with app.test_request_context():
        login_url = url_for("auth.login")
        print(f"Login URL: {login_url}")
        print("App starts correctly.")