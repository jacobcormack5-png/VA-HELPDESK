
#!/bin/bash

# Start the Modmail Discord bot
cd /opt/modmail
/opt/modmail-venv/bin/python bot.py &
BOT_PID=$!

# Start the official Logviewer
cd /opt/logviewer
/opt/logviewer-venv/bin/python app.py &
WEB_PID=$!

# Stop both when the container shuts down
cleanup() {
    trap - TERM INT
    kill "$BOT_PID" "$WEB_PID" 2>/dev/null || true
    wait "$BOT_PID" "$WEB_PID" 2>/dev/null || true
}

trap 'cleanup; exit 143' TERM INT

# Exit if either application stops
wait -n "$BOT_PID" "$WEB_PID"
STATUS=$?

cleanup
exit "$STATUS"
