from fastapi import FastAPI, BackgroundTasks, Form, UploadFile, File
from database import orders_collection
from email_utils import send_email
from models import is_valid_email
import uuid, os

app = FastAPI()

UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

@app.post("/create-order")
def create_order(
    background_tasks: BackgroundTasks,
    customer_email: str = Form(...),
    product_name: str = Form(...),
    file: UploadFile = File(None)
):
    # Validate email
    if not is_valid_email(customer_email):
        return {"error": "Invalid email format"}

    order_id = str(uuid.uuid4())[:8]

    file_path = None
    if file:
        file_path = f"{UPLOAD_DIR}/{file.filename}"
        with open(file_path, "wb") as f:
            f.write(file.file.read())

    order_data = {
        "order_id": order_id,
        "order_status": "SUCCESS",
        "mail_status": "PENDING",
        "email": customer_email,
        "product_name": product_name,
    }
    orders_collection.insert_one(order_data)

    subject = f"Order Confirmation - {order_id}"
    message = f"""
Your order has been placed successfully.

Order ID: {order_id}
Product: {product_name}
"""

    background_tasks.add_task(
        send_order_email_background,
        order_id,
        customer_email,
        subject,
        message,
        file_path
    )

    return {
        "order_id": order_id,
        "order_status": "SUCCESS",
        "mail_status": "PENDING",
        "message": "Order created. Email is being sent."
    }

MAX_RETRIES = 3

def send_order_email_background(order_id, to_email, subject, message, file_path):
    db_order = orders_collection.find_one({"order_id": order_id})
    for attempt in range(1, MAX_RETRIES+1):
        try:
            send_email(to_email, subject, message, file_path)
            orders_collection.update_one(
                {"order_id": order_id},
                {"$set": {"mail_status": "SENT"}}
            )
            print(" Email sent:", order_id)
            return
        except Exception as e:
            print(f"Attempt {attempt} failed:", e)
            if attempt == MAX_RETRIES:
                orders_collection.update_one(
                    {"order_id": order_id},
                    {"$set": {"mail_status": "FAILED", "error": str(e)}}
                )

@app.get("/order-status/{order_id}")
def get_order_status(order_id: str):
    order = orders_collection.find_one({"order_id": order_id}, {"_id": 0})
    if not order:
        return {"error": "Order not found"}
    return order
