"""
app.py — Flask server for Cloud Bus Pass System
Run with: python app.py
"""

from flask import Flask, render_template, request, jsonify, session
import json
import uuid
import datetime
import random
import string

app = Flask(__name__)
app.secret_key = "buspass-secret-key-2024"

# ─── In-Memory Database ────────────────────────────────────────────────────────
ROUTES = [
    {"id": "R001", "from": "Central Station", "to": "Airport",        "via": "Highway Express",   "duration": "45 min", "fare": 120, "seats": 40, "timings": ["06:00", "08:00", "10:00", "12:00", "14:00", "16:00", "18:00", "20:00"]},
    {"id": "R002", "from": "City Bus Stand",  "to": "Tech Park",      "via": "IT Corridor",        "duration": "30 min", "fare": 60,  "seats": 50, "timings": ["07:00", "09:00", "11:00", "13:00", "15:00", "17:00", "19:00"]},
    {"id": "R003", "from": "Railway Station", "to": "University",     "via": "College Road",       "duration": "20 min", "fare": 40,  "seats": 60, "timings": ["06:30", "08:30", "10:30", "12:30", "14:30", "16:30", "18:30"]},
    {"id": "R004", "from": "Market Square",   "to": "Hospital Zone",  "via": "Medical Lane",       "duration": "25 min", "fare": 50,  "seats": 45, "timings": ["07:30", "09:30", "11:30", "13:30", "15:30", "17:30", "19:30"]},
    {"id": "R005", "from": "Central Station", "to": "Beach Terminal", "via": "Coastal Highway",    "duration": "55 min", "fare": 150, "seats": 35, "timings": ["08:00", "10:00", "12:00", "14:00", "16:00", "18:00"]},
    {"id": "R006", "from": "North Gate",      "to": "South Terminal", "via": "City Ring Road",     "duration": "40 min", "fare": 80,  "seats": 55, "timings": ["06:00", "07:00", "09:00", "11:00", "13:00", "15:00", "17:00", "19:00"]},
]

BOOKINGS = {}   # ticket_id -> booking dict
USERS    = {}   # email -> user dict


# ─── Helpers ───────────────────────────────────────────────────────────────────

def generate_ticket_id():
    return "BUS-" + "".join(random.choices(string.ascii_uppercase + string.digits, k=8))

def generate_pnr():
    return "PNR" + "".join(random.choices(string.digits, k=9))

def get_route(route_id):
    return next((r for r in ROUTES if r["id"] == route_id), None)


# ─── Routes ────────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/routes", methods=["GET"])
def get_routes():
    from_loc = request.args.get("from", "").lower()
    to_loc   = request.args.get("to", "").lower()

    results = ROUTES
    if from_loc:
        results = [r for r in results if from_loc in r["from"].lower()]
    if to_loc:
        results = [r for r in results if to_loc in r["to"].lower()]

    return jsonify({"routes": results, "count": len(results)})


@app.route("/api/book", methods=["POST"])
def book_ticket():
    data = request.get_json(silent=True)
    if not data:
        return jsonify({"error": "No data provided"}), 400

    required = ["route_id", "timing", "passengers", "name", "email", "phone"]
    missing  = [f for f in required if not data.get(f)]
    if missing:
        return jsonify({"error": f"Missing fields: {', '.join(missing)}"}), 400

    route = get_route(data["route_id"])
    if not route:
        return jsonify({"error": "Invalid route"}), 404

    if data["timing"] not in route["timings"]:
        return jsonify({"error": "Invalid timing for this route"}), 400

    passengers = int(data["passengers"])
    if passengers < 1 or passengers > 10:
        return jsonify({"error": "Passengers must be between 1 and 10"}), 400

    # Check seat availability
    booked_seats = sum(
        b["passengers"] for b in BOOKINGS.values()
        if b["route_id"] == data["route_id"] and b["timing"] == data["timing"] and b["status"] == "Confirmed"
    )
    if booked_seats + passengers > route["seats"]:
        return jsonify({"error": "Not enough seats available"}), 409

    ticket_id  = generate_ticket_id()
    pnr        = generate_pnr()
    total_fare = route["fare"] * passengers
    booking    = {
        "ticket_id":  ticket_id,
        "pnr":        pnr,
        "route_id":   data["route_id"],
        "route":      route,
        "timing":     data["timing"],
        "passengers": passengers,
        "name":       data["name"],
        "email":      data["email"],
        "phone":      data["phone"],
        "total_fare": total_fare,
        "status":     "Confirmed",
        "booked_at":  datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "travel_date": data.get("travel_date", datetime.date.today().strftime("%Y-%m-%d")),
    }
    BOOKINGS[ticket_id] = booking

    return jsonify({
        "success": True,
        "ticket_id": ticket_id,
        "pnr": pnr,
        "booking": booking,
        "message": "Ticket booked successfully!"
    })


@app.route("/api/ticket/<ticket_id>", methods=["GET"])
def get_ticket(ticket_id):
    booking = BOOKINGS.get(ticket_id.upper())
    if not booking:
        return jsonify({"error": "Ticket not found"}), 404
    return jsonify({"booking": booking})


@app.route("/api/cancel/<ticket_id>", methods=["POST"])
def cancel_ticket(ticket_id):
    booking = BOOKINGS.get(ticket_id.upper())
    if not booking:
        return jsonify({"error": "Ticket not found"}), 404
    if booking["status"] == "Cancelled":
        return jsonify({"error": "Ticket already cancelled"}), 400

    booking["status"] = "Cancelled"
    booking["cancelled_at"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    refund = int(booking["total_fare"] * 0.9)

    return jsonify({
        "success": True,
        "message": "Ticket cancelled successfully",
        "refund": refund,
        "ticket_id": ticket_id
    })


@app.route("/api/all-bookings", methods=["GET"])
def all_bookings():
    return jsonify({"bookings": list(BOOKINGS.values()), "count": len(BOOKINGS)})


@app.route("/api/locations", methods=["GET"])
def locations():
    locs = set()
    for r in ROUTES:
        locs.add(r["from"])
        locs.add(r["to"])
    return jsonify({"locations": sorted(list(locs))})


if __name__ == "__main__":
    print("🚌 Cloud Bus Pass System running at http://127.0.0.1:5000")
    app.run(debug=True, host="0.0.0.0", port=5000)