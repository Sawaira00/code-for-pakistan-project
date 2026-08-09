import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

SECRET_KEY = os.environ.get("SECRET_KEY", "trendify-dev-secret-change-in-production")

FIREBASE_WEB_API_KEY = os.environ.get(
    "FIREBASE_WEB_API_KEY",
    "AIzaSyDgIilbnqV7XHawJCa-v4jlYHJD7yyUyaY",
)

FIREBASE_DATABASE_URL = os.environ.get(
    "FIREBASE_DATABASE_URL",
    "https://trendify-a0658-default-rtdb.firebaseio.com",
)

SERVICE_ACCOUNT_PATH = os.environ.get(
    "GOOGLE_APPLICATION_CREDENTIALS",
    os.path.join(BASE_DIR, "serviceAccountKey.json"),
)

FLASK_HOST = os.environ.get("FLASK_HOST", "127.0.0.1")
FLASK_PORT = int(os.environ.get("FLASK_PORT", "8080"))
DEBUG = os.environ.get("FLASK_DEBUG", "true").lower() == "true"

TOPICS = [
    "Politics", "Sports", "Technology", "Entertainment", "Fashion", "Food",
    "Health", "Education", "Finance", "Travel", "Science", "Business",
    "Gaming", "Climate", "AI/ML",
]

PLATFORMS = ["Twitter", "Instagram", "TikTok", "Facebook"]
