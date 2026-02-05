#!/bin/sh
cd /path/to/clone

# Start Nginx in foreground (but backgrounded in shell)
nginx -g "daemon off;" &

# Start Python services with logging
python3 notifier.py > custom_output_notifier.log 2>&1 &
python3 telegram_msg.py > custom_output_telegram.log 2>&1 &
python3 notifier_tilda.py > custom_output_notifier_tilda.log 2>&1 &

# Keep shell running
tail -f /dev/null
