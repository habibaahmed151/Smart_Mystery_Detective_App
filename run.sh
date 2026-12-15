#!/bin/sh
cd "$(dirname "$0")"
python3 -m pip install -r requirements.txt
(sleep 3; (open http://127.0.0.1:5050 || xdg-open http://127.0.0.1:5050) >/dev/null 2>&1) &
python3 server.py
