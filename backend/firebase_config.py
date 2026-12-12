
import os
import firebase_admin
from firebase_admin import credentials, db, firestore

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# Backend directory
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Firebase service account key (supports env override without exposing secrets)
KEY_PATH = os.environ.get(
    "FIREBASE_SERVICE_ACCOUNT_PATH",
    os.path.join(BASE_DIR, "serviceAccountKey.json")
)

# Realtime Database URL (supports env override)
DATABASE_URL = os.environ.get(
    "FIREBASE_DATABASE_URL",
    "https://uzhavanai-ai-default-rtdb.asia-southeast1.firebasedatabase.app/"
)

# Initialize Firebase only once
if not firebase_admin._apps:
    cred = credentials.Certificate(KEY_PATH)

    firebase_admin.initialize_app(
        cred,
        {
            "databaseURL": DATABASE_URL
        }
    )

# Connect both databases
rtdb = db.reference("/")
firestore_db = firestore.client()

print("Firebase Realtime Database connected!")
print("Cloud Firestore connected!")
