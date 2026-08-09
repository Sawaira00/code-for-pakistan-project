"""
Trendify — Python-only social media analytics app.
No JavaScript: HTML forms + server-side analysis + Firebase.
"""

import sys
import socket
from pathlib import Path

# IPv4 Force Patch (fixes getaddrinfo NameResolutionError on some networks)
old_getaddrinfo = socket.getaddrinfo
def new_getaddrinfo(*args, **kwargs):
    responses = old_getaddrinfo(*args, **kwargs)
    return [r for r in responses if r[0] == socket.AF_INET] or responses
socket.getaddrinfo = new_getaddrinfo

sys.path.insert(0, str(Path(__file__).resolve().parent))

from flask import Flask

from config import DEBUG, FLASK_HOST, FLASK_PORT, SECRET_KEY
from routes.analytics import analytics_bp
from routes.web import web_bp
from utils.formatters import format_number

app = Flask(__name__)
app.secret_key = SECRET_KEY
app.register_blueprint(web_bp)
app.register_blueprint(analytics_bp, url_prefix="/api")

app.jinja_env.filters["fmt"] = format_number


if __name__ == "__main__":
    url = f"http://127.0.0.1:{FLASK_PORT}"
    print("")
    print("  Trendify server is running")
    print(f"  Open in browser: {url}")
    print("  Stop server: Ctrl+C in this window")
    print("")
    # use_reloader=False avoids double-start issues on Windows
    app.run(
        host=FLASK_HOST,
        port=FLASK_PORT,
        debug=DEBUG,
        use_reloader=False,
    )
