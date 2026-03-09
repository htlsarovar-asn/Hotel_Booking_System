from flask import Flask, render_template, request, redirect, url_for, send_file, make_response
from datetime import datetime, timedelta
from db import get_db
from models import Bill
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from io import BytesIO
import json

app = Flask(__name__)


# -----------------------------
# HOTEL DETAILS
# -----------------------------
def get_hotel_details():

    db = get_db()
    cursor = db.cursor(dictionary=True)

    cursor.execute("SELECT * FROM hotel_details LIMIT 1")
    hotel = cursor.fetchone()

    db.close()

    if not hotel:
        hotel = {
            "hotel_name": "Hotel Name",
            "address": "Hotel Address"
        }

    return hotel


# -----------------------------
# SETTINGS
# -----------------------------
def get_settings():

    db = get_db()
    cursor = db.cursor(dictionary=True)

    cursor.execute("SELECT setting_key, setting_value FROM settings")
    rows = cursor.fetchall()

    db.close()

    settings = {
        "GST_ENABLED": "0",
        "GST_PERCENT": "0",
        "GST_NUMBER": ""
    }

    for row in rows:
        settings[row["setting_key"]] = row["setting_value"]

    return settings

# --------------------------------
# Home Page
# --------------------------------

# --------------------------------
# HOME / DASHBOARD
# --------------------------------
@app.route("/")
@app.route("/dashboard")
def dashboard():

    db = get_db()
    cursor = db.cursor(dictionary=True)

    # -----------------------------
    # TOTAL BILLS
    # -----------------------------
    cursor.execute("SELECT COUNT(*) AS total FROM bills")
    total_bills = cursor.fetchone()["total"]

    # -----------------------------
    # TODAY BILLS
    # -----------------------------
    cursor.execute("SELECT COUNT(*) AS total FROM bills WHERE DATE(created_at)=CURDATE()")
    today_bills = cursor.fetchone()["total"]

    # -----------------------------
    # TOTAL REVENUE
    # -----------------------------
    cursor.execute("SELECT SUM(total) AS revenue FROM bills")
    total_revenue = cursor.fetchone()["revenue"] or 0

    # -----------------------------
    # MONTH REVENUE
    # -----------------------------
    cursor.execute("SELECT SUM(total) AS revenue FROM bills WHERE MONTH(created_at)=MONTH(CURDATE())")
    month_revenue = cursor.fetchone()["revenue"] or 0


    # -----------------------------
    # CHART DATA (LAST 7 DAYS)
    # -----------------------------
    chart_labels = []
    chart_data = []

    for i in range(6, -1, -1):

        day = datetime.now() - timedelta(days=i)
        date_str = day.strftime("%Y-%m-%d")

        cursor.execute(
            "SELECT SUM(total) as revenue FROM bills WHERE DATE(created_at)=%s",
            (date_str,)
        )

        revenue = cursor.fetchone()["revenue"] or 0

        chart_labels.append(day.strftime("%d %b"))
        chart_data.append(float(revenue))


    # -----------------------------
    # LATEST BILLS
    # -----------------------------
    cursor.execute(
        "SELECT id, customer_name, total, created_at FROM bills ORDER BY id DESC LIMIT 5"
    )

    latest_bills = cursor.fetchall()

    db.close()


    return render_template(
        "dashboard.html",
        total_bills=total_bills,
        today_bills=today_bills,
        total_revenue=total_revenue,
        month_revenue=month_revenue,
        chart_labels=chart_labels,
        chart_data=chart_data,
        latest_bills=latest_bills
    )


# -----------------------------
# SETTINGS PAGE
# -----------------------------
@app.route("/settings", methods=["GET", "POST"])
def settings():

    db = get_db()
    cursor = db.cursor()

    if request.method == "POST":

        gst_enabled = "1" if request.form.get("gst_enabled") else "0"
        gst_percent = request.form.get("gst_percent")
        gst_number = request.form.get("gst_number")

        cursor.execute(
            "UPDATE settings SET setting_value=%s WHERE setting_key='GST_ENABLED'",
            (gst_enabled,)
        )

        cursor.execute(
            "UPDATE settings SET setting_value=%s WHERE setting_key='GST_PERCENT'",
            (gst_percent,)
        )

        cursor.execute(
            "UPDATE settings SET setting_value=%s WHERE setting_key='GST_NUMBER'",
            (gst_number,)
        )

        db.commit()

    db.close()

    settings = get_settings()

    return render_template(
        "settings.html",
        gst_enabled=settings["GST_ENABLED"] == "1",
        gst_percent=settings["GST_PERCENT"],
        gst_number=settings["GST_NUMBER"]
    )


# -----------------------------
# BILL FORM
# -----------------------------
@app.route("/bill")
def bill_form():

    settings = get_settings()

    return render_template(
        "bill_form.html",
        gst_enabled=settings["GST_ENABLED"] == "1",
        gst_percent=settings["GST_PERCENT"]
    )


# -----------------------------
# CREATE BILL
# -----------------------------


@app.route("/create_bill", methods=["POST"])
def create_bill():

    settings = get_settings()

    customer_name = request.form["customer_name"]
    bill_type = request.form["bill_type"]
    checkin = request.form["checkin"]
    checkout = request.form["checkout"]

    # -----------------------------
    # GET ITEMS FROM FORM
    # -----------------------------
    items = []

    for item in request.form.getlist("items[]"):
        items.append(json.loads(item))

    subtotal = 0
    description_lines = []

    for item in items:

        qty = int(item["qty"])
        rate = float(item["rate"])
        amount = qty * rate

        subtotal += amount

        description_lines.append(
            f"{item['name']}|{qty}|{amount}"
        )

    description = "\n".join(description_lines)

    # -----------------------------
    # GST CALCULATION
    # -----------------------------
    gst_percent = 0
    gst_amount = 0
    total = subtotal

    if settings["GST_ENABLED"] == "1":

        gst_percent = float(settings["GST_PERCENT"])
        gst_amount = subtotal * gst_percent / 100
        total = subtotal + gst_amount

    # -----------------------------
    # SAVE BILL
    # -----------------------------
    bill_id = Bill.create(
        customer_name,
        description,
        subtotal,
        gst_percent,
        gst_amount,
        total,
        bill_type,
        checkin,
        checkout
    )

    return redirect(url_for("bill_view", bill_id=bill_id))


# -----------------------------
# BILL LIST
# -----------------------------
@app.route("/bill-list")
def bill_list():

    db = get_db()
    cursor = db.cursor(dictionary=True)

    cursor.execute("SELECT * FROM bills ORDER BY id DESC")
    bills = cursor.fetchall()

    db.close()

    return render_template("bill_list.html", bills=bills)


# -----------------------------
# BILL HISTORY
# -----------------------------
@app.route("/bill-history")
def bill_history():

    db = get_db()
    cursor = db.cursor(dictionary=True)

    cursor.execute("SELECT * FROM bills ORDER BY id DESC")
    bills = cursor.fetchall()

    db.close()

    return render_template("bill_history.html", bills=bills)


# -----------------------------
# VIEW BILL
# -----------------------------
@app.route("/bill/<int:bill_id>")
def bill_view(bill_id):

    bill = Bill.get_by_id(bill_id)

    if not bill:
        return "Bill not found", 404

    hotel = get_hotel_details()
    settings = get_settings()

    # -----------------------------
    # CONVERT DESCRIPTION TO ITEMS
    # -----------------------------
    items = []

    if bill["description"]:

        lines = bill["description"].split("\n")

        for line in lines:

            parts = line.split("|")

            if len(parts) == 3:

                name = parts[0]
                qty = int(parts[1])
                amount = float(parts[2])

                items.append({
                    "name": name,
                    "qty": qty,
                    "amount": amount
                })

    return render_template(
        "bill.html",
        bill=bill,
        hotel=hotel,
        settings=settings,
        items=items
    )


# -----------------------------
# DELETE BILL
# -----------------------------
@app.route("/delete-bill/<int:bill_id>")
def delete_bill(bill_id):

    db = get_db()
    cursor = db.cursor()

    cursor.execute("DELETE FROM bills WHERE id=%s", (bill_id,))
    db.commit()

    db.close()

    return redirect(url_for("bill_history"))


# -----------------------------
# PRINT BILL
# -----------------------------
@app.route("/print-bill/<int:bill_id>")
def print_bill(bill_id):

    bill = Bill.get_by_id(bill_id)
    hotel = get_hotel_details()
    settings = get_settings()

    return make_response(
        render_template(
            "bill_print.html",
            bill=bill,
            hotel=hotel,
            settings=settings
        )
    )


# -----------------------------
# BILL PDF
# -----------------------------
@app.route("/bill/pdf/<int:bill_id>")
def bill_pdf(bill_id):

    bill = Bill.get_by_id(bill_id)

    if not bill:
        return "Bill not found", 404

    hotel = get_hotel_details()
    settings = get_settings()

    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)

    width, height = A4
    y = height - 50

    pdf.setFont("Helvetica-Bold", 16)
    pdf.drawCentredString(width / 2, y, hotel.get("hotel_name", "HOTEL NAME"))

    y -= 20
    pdf.setFont("Helvetica", 10)
    pdf.drawCentredString(width / 2, y, hotel.get("address", ""))

    y -= 40
    pdf.drawString(50, y, f"Bill No: {bill['id']}")

    y -= 15
    pdf.drawString(50, y, f"Customer: {bill['customer_name']}")

    if settings["GST_ENABLED"] == "1":
        y -= 15
        pdf.drawString(50, y, f"GSTIN: {settings['GST_NUMBER']}")

    y -= 40

    pdf.setFont("Helvetica-Bold", 11)
    pdf.drawString(50, y, "Description")
    pdf.drawRightString(width - 50, y, "Amount")

    pdf.line(50, y - 5, width - 50, y - 5)

    y -= 20
    pdf.setFont("Helvetica", 10)

    pdf.drawString(50, y, bill["description"])
    pdf.drawRightString(width - 50, y, f"₹ {bill['subtotal']}")

    if settings["GST_ENABLED"] == "1":

        y -= 20
        pdf.drawString(50, y, f"GST ({bill['gst_percent']}%)")
        pdf.drawRightString(width - 50, y, f"₹ {bill['gst_amount']}")

    y -= 25

    pdf.setFont("Helvetica-Bold", 12)
    pdf.drawString(50, y, "TOTAL")
    pdf.drawRightString(width - 50, y, f"₹ {bill['total']}")

    y -= 40
    pdf.setFont("Helvetica", 10)
    pdf.drawCentredString(width / 2, y, "Thank you for visiting!")

    pdf.showPage()
    pdf.save()

    buffer.seek(0)

    return send_file(
        buffer,
        as_attachment=True,
        download_name=f"bill_{bill_id}.pdf",
        mimetype="application/pdf"
    )


# -----------------------------
# RUN SERVER
# -----------------------------
if __name__ == "__main__":
    print("Starting server...")
    app.run(debug=True)