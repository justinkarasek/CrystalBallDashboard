import os
import requests
import csv
import time
from datetime import datetime, timedelta, timezone
from dotenv import load_dotenv

load_dotenv()

LWA_CLIENT_ID = os.getenv("LWA_CLIENT_ID")
LWA_CLIENT_SECRET = os.getenv("LWA_CLIENT_SECRET")
SP_REFRESH_TOKEN = os.getenv("SP_REFRESH_TOKEN")
AWS_ACCESS_KEY = os.getenv("AWS_ACCESS_KEY_ID")
AWS_SECRET_KEY = os.getenv("AWS_SECRET_ACCESS_KEY")
ROLE_ARN = os.getenv("ROLE_ARN")
REGION = "us-east-1"

BASE_URL = "https://sellingpartnerapi-na.amazon.com"

def get_access_token():
    print("[INFO] Getting SP-API access token...")
    r = requests.post(
        "https://api.amazon.com/auth/o2/token",
        data={
            "grant_type": "refresh_token",
            "refresh_token": SP_REFRESH_TOKEN,
            "client_id": LWA_CLIENT_ID,
            "client_secret": LWA_CLIENT_SECRET,
        },
    )
    r.raise_for_status()
    return r.json()["access_token"]

def get_orders(access_token):
    print("[INFO] Fetching orders...")
    created_after = (datetime.now(timezone.utc) - timedelta(days=30)).isoformat()
    params = {"CreatedAfter": created_after, "MarketplaceIds": "ATVPDKIKX0DER"}
    headers = {"x-amz-access-token": access_token}

    r = requests.get(f"{BASE_URL}/orders/v0/orders", params=params, headers=headers)
    if r.status_code == 403:
        raise Exception("[ERROR] 403 Unauthorized – check roles/scopes & refresh token.")
    if r.status_code == 429:
        print("[WARN] Rate limit hit, retrying in 60s...")
        time.sleep(60)
        return get_orders(access_token)
    r.raise_for_status()

    data = r.json()
    if "Orders" not in data:
        print("[DEBUG] Full API Response:", data)
        raise Exception("[ERROR] 'Orders' key not found in response.")
    return data["Orders"]

def get_order_items(access_token, order_id):
    headers = {"x-amz-access-token": access_token}
    r = requests.get(f"{BASE_URL}/orders/v0/orders/{order_id}/orderItems", headers=headers)
    if r.status_code == 403:
        raise Exception(f"[ERROR] 403 Unauthorized for order {order_id} – check scopes.")
    if r.status_code == 429:
        print(f"[WARN] Rate limit hit for order {order_id}, retrying in 60s...")
        time.sleep(60)
        return get_order_items(access_token, order_id)
    r.raise_for_status()

    data = r.json()
    if "OrderItems" not in data:
        print(f"[DEBUG] Full API Response for {order_id}:", data)
        raise Exception(f"[ERROR] 'OrderItems' key not found in response for order {order_id}.")
    return data["OrderItems"]

def main():
    token = get_access_token()
    orders = get_orders(token)
    print(f"[INFO] Retrieved {len(orders)} orders.")

    with open("amazon_orders_items.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["OrderId", "ASIN", "SKU", "Title", "QuantityOrdered"])

        for order in orders:
            order_id = order["AmazonOrderId"]
            items = get_order_items(token, order_id)
            for item in items:
                writer.writerow([
                    order_id,
                    item.get("ASIN", ""),
                    item.get("SellerSKU", ""),
                    item.get("Title", ""),
                    item.get("QuantityOrdered", ""),
                ])

    print("[INFO] amazon_orders_items.csv saved successfully.")

if __name__ == "__main__":
    main()
