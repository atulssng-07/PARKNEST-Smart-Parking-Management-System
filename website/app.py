from flask import Flask, render_template, jsonify, request
import sqlite3

app = Flask(__name__)

DB_PATH = "parking.db"

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

@app.route("/")
def home():
    return render_template("home.html")

@app.route("/api/slots")
def get_slots():
    conn = get_db_connection()
    slots = conn.execute("SELECT * FROM slots").fetchall()
    conn.close()
    slot_list = [dict(s) for s in slots]
    return jsonify(slot_list)

@app.route("/book/<int:slot_id>", methods=["POST"])
def book_slot(slot_id):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT status FROM slots WHERE id=?", (slot_id,))
    status = cur.fetchone()
    if status and status["status"] == "Free":
        cur.execute("UPDATE slots SET status='Reserved' WHERE id=?", (slot_id,))
        conn.commit()
        conn.close()
        return jsonify({"success": True, "message": "Slot reserved!"})
    else:
        conn.close()
        return jsonify({"success": False, "message": "Slot not available."})

if __name__ == "__main__":
    app.run(debug=True)
