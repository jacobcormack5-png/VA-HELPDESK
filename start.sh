
#!/usr/bin/env bash

set -u

# Start Modmail
cd /opt/modmail
/opt/modmail/.venv/bin/python bot.py &
BOT_PID=$!

# Start Logviewer
cd /opt/logviewer
HOST=0.0.0.0 PORT=8000 /opt/logviewer/.venv/bin/python app.py &
LOGVIEWER_PID=$!

# Stop both applications if either exits
cleanup() {
    kill "$BOT_PID" "$LOGVIEWER_PID" 2>/dev/null || true
    wait "$BOT_PID" "$LOGVIEWER_PID" 2>/dev/null || true
}

trap cleanup EXIT INT TERM

wait -n "$BOT_PID" "$LOGVIEWER_PID"
STATUS=$?

exit "$STATUS"
