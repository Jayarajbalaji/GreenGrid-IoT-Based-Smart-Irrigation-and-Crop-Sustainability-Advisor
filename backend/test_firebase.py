
from firebase_config import rtdb, firestore_db
from datetime import datetime, timezone

try:
    # Test Realtime Database
    rtdb.child("connection_test").set({
        "status": "connected",
        "database": "Realtime Database"
    })

    print("Realtime Database: WRITE SUCCESS")

    # Test Cloud Firestore
    test_ref = firestore_db.collection("system").document("connection_test")

    test_ref.set({
        "status": "connected",
        "database": "Cloud Firestore",
        "tested_at": datetime.now(timezone.utc)
    })

    print("Cloud Firestore: WRITE SUCCESS")

    # Read test data
    print("RTDB:", rtdb.child("connection_test").get())
    print("Firestore:", test_ref.get().to_dict())

    print("\nBOTH DATABASES CONNECTED SUCCESSFULLY!")

except Exception as error:
    print("CONNECTION ERROR:")
    print(error)
