"""Diagnose upload errors by simulating the full upload flow."""
import sys
import os
import io

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app
from flask_login import login_user
from models.user import User

app = create_app()

with app.app_context():
    # Find a test user
    user = User.query.first()
    if not user:
        print("ERROR: No user found in database. Create an account first.")
        sys.exit(1)
    print(f"Testing with user: {user.username} (ID: {user.id})")

    # Create a test client and log in
    client = app.test_client()
    with client.session_transaction() as sess:
        sess["_user_id"] = str(user.id)
        sess["_fresh"] = True

    # Try uploading a valid PDF
    pdf_content = b"%PDF-1.4 test content for ExamMate AI upload."
    data = {
        "file": (io.BytesIO(pdf_content), "test_notes.pdf"),
        "csrf_token": sess.get("csrf_token", "test"),
    }
    resp = client.post("/upload", data=data, content_type="multipart/form-data")
    print(f"Status: {resp.status_code}")
    print(f"Location: {resp.location}")

    # Follow redirect
    if resp.status_code == 302:
        resp2 = client.get(resp.location)
        print(f"Redirect status: {resp2.status_code}")
        # Check for flash message
        if b"successfully" in resp2.data:
            print("SUCCESS: Upload worked!")
        elif b"error" in resp2.data or b"unexpected" in resp2.data:
            print("FAILURE: Flash error detected in response page")
            # Print the error section
            import re
            match = re.search(r'alert[^>]*>(.*?)</div>', resp2.data.decode("utf-8", errors="replace"), re.DOTALL)
            if match:
                print(f"Error text: {match.group(1).strip()}")
    else:
        # Print body for direct error
        print(f"Response body (first 1000 chars): {resp.data[:1000].decode('utf-8', errors='replace')}")