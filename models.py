from db import get_db
import datetime


class Bill:

    # CREATE BILL
    @staticmethod
    def create(customer_name, description, subtotal, gst_percent, gst_amount, total, bill_type, checkin, checkout):

        db = get_db()
        cursor = db.cursor()

        # Auto generate invoice number
        invoice_no = "INV-" + datetime.datetime.now().strftime("%Y%m%d%H%M%S")

        cursor.execute("""
        INSERT INTO bills 
        (invoice_no, customer_name, description, subtotal, gst_percent, gst_amount, total, bill_type, checkin, checkout)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """, (
            invoice_no,
            customer_name,
            description,
            subtotal,
            gst_percent,
            gst_amount,
            total,
            bill_type,
            checkin,
            checkout
        ))

        db.commit()
        bill_id = cursor.lastrowid

        db.close()

        return bill_id


    # GET BILL BY ID
    @staticmethod
    def get_by_id(bill_id):

        db = get_db()
        cursor = db.cursor(dictionary=True)

        cursor.execute("SELECT * FROM bills WHERE id=%s", (bill_id,))
        bill = cursor.fetchone()

        db.close()

        return bill


    # GET ALL BILLS (Invoice History)
    @staticmethod
    def get_all():

        db = get_db()
        cursor = db.cursor(dictionary=True)

        cursor.execute("SELECT * FROM bills ORDER BY id DESC")
        bills = cursor.fetchall()

        db.close()

        return bills