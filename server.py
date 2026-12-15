"""Run: python server.py, then open http://127.0.0.1:5000"""
from flask import Flask, jsonify, request, send_from_directory
import json
import os
import shutil
import sqlite3
import engine

app = Flask(__name__, static_folder="static")
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "investigation.sqlite3")
CHANGES = []


def db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("CREATE TABLE IF NOT EXISTS investigator_changes (id INTEGER PRIMARY KEY AUTOINCREMENT, payload TEXT NOT NULL)")
    return conn


def load_changes():
    with db() as conn:
        return [json.loads(row[0]) for row in conn.execute("SELECT payload FROM investigator_changes ORDER BY id")]


def save_change(change):
    with db() as conn:
        conn.execute("INSERT INTO investigator_changes(payload) VALUES (?)", (json.dumps(change),))
    CHANGES.append(change)


def state():
    return engine.snapshot(CHANGES)


@app.errorhandler(Exception)
def handle_error(error):
    app.logger.exception("Request failed")
    text = str(error) or "Unexpected server error"
    if not shutil.which("java"):
        text = "Java was not found on this computer, but the HermiT reasoner needs it. Install Java (JRE 11 or newer), then restart the server. Original error: " + text
    return jsonify({"error": text}), 500


@app.get("/")
def index():
    return send_from_directory("static", "index.html")


@app.get("/api/state")
def get_state():
    return jsonify(state())


@app.post("/api/evidence")
def add_evidence():
    d = request.get_json(silent=True) or {}
    required = ("type", "case", "description", "status", "reliability", "role")
    missing = [key for key in required if not d.get(key)]
    if missing:
        return jsonify({"error": "Missing required fields: " + ", ".join(missing)}), 400
    allowed_types = {"Fingerprint", "CCTV", "Statement", "AccessRecord", "FinancialRecord", "PurchaseRecord", "CommunicationRecord", "SecurityLog", "SystemReport", "AlibiRecord"}
    if d["type"] not in allowed_types:
        return jsonify({"error": "Unsupported evidence type."}), 400
    if d["status"] not in {"Verified", "Preliminary", "Unverified", "Pending", "Inconclusive"}:
        return jsonify({"error": "Invalid evidence status."}), 400
    if d["reliability"] not in {"High", "Medium", "Low"}:
        return jsonify({"error": "Invalid reliability level."}), 400
    if d["role"] not in {"Presence", "Motive", "Interest", "RoutineAccess", "Statement", "Anomaly"}:
        return jsonify({"error": "Invalid evidence role."}), 400
    current = engine.snapshot(CHANGES)
    case_ids = {c["id"] for c in current["cases"]}
    person_ids = {p["id"] for p in current["people"]}
    location_ids = {l["id"] for l in current["locations"]}
    if d["case"] not in case_ids:
        return jsonify({"error": "Selected case was not found."}), 400
    if d.get("person") and d["person"] not in person_ids:
        return jsonify({"error": "Selected person was not found."}), 400
    if d.get("location") and d["location"] not in location_ids:
        return jsonify({"error": "Selected location was not found."}), 400
    nums = [int(e["id"][1:]) for e in current["evidence"] if e["id"].startswith("E") and e["id"][1:].isdigit()]
    change = dict(op="new", id=f"E{max(nums, default=0)+1:03d}", **{k: d.get(k) for k in required},
                  person=d.get("person") or None, location=d.get("location") or None)
    save_change(change)
    return jsonify(state())


@app.post("/api/evidence/<eid>")
def edit_evidence(eid):
    d = request.get_json(silent=True) or {}
    current = engine.snapshot(CHANGES)
    evidence_ids = {e["id"] for e in current["evidence"]}
    if eid not in evidence_ids:
        return jsonify({"error": "Evidence item was not found."}), 404
    allowed = {
        "status": ("evidenceStatus", {"Verified", "Preliminary", "Unverified", "Pending", "Inconclusive"}),
        "role": ("evidenceRole", {"Presence", "Motive", "Interest", "RoutineAccess", "Statement", "Anomaly"}),
        "reliability": ("reliabilityLevel", {"High", "Medium", "Low"}),
    }
    for key, (field, values) in allowed.items():
        if key in d and d[key] not in values:
            return jsonify({"error": f"Invalid {key}."}), 400
    for key, (field, _values) in allowed.items():
        if key in d and d[key]:
            save_change(dict(op="set", id=eid, field=field, value=d[key]))
    if "person" in d:
        person_ids = {p["id"] for p in current["people"] if p["kind"] == "Suspect"}
        if d["person"] and d["person"] not in person_ids:
            return jsonify({"error": "Selected suspect was not found."}), 400
        save_change(dict(op="link", id=eid, person=d["person"] or None))
    return jsonify(state())


@app.post("/api/reset")
def reset():
    CHANGES.clear()
    with db() as conn:
        conn.execute("DELETE FROM investigator_changes")
    return jsonify(state())


CHANGES.extend(load_changes())

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5050"))   # 5000 is taken by AirPlay on macOS
    if not shutil.which("java"):
        print("WARNING: Java was not found on PATH. The HermiT reasoner needs Java; the page will show an error until it is installed.")
    print(f"\nSmart Mystery Detective is starting. Open http://127.0.0.1:{port} in your browser.\n")
    app.run(host="127.0.0.1", port=port, debug=False)
