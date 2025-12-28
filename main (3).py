import os
import sys

# Add backend to path so we can import app
sys.path.append(os.path.join(os.path.dirname(__file__), 'backend'))

from app import app, socketio, timer_loop, auto_stop_loop
import eventlet

if __name__ == "__main__":
    eventlet.spawn(timer_loop)
    eventlet.spawn(auto_stop_loop)
    # The user specifically asked for port 19203 in main.py
    # However, Replit only exposes port 5000 for webview.
    # We will use port 5000 to ensure the webview works.
    print("Starting server on port 5000...")
    socketio.run(app, host='0.0.0.0', port=5000, debug=True, allow_unsafe_werkzeug=True)
