# fetch_amazon_data.py
# Runs from: C:\Users\justi\CrystalBallDashboard
# Requires: pip install python-dotenv requests boto3 pandas

import os
import sys
import json
import datetime
import pandas as pd
import requests
from dotenv import load_dotenv

try:
    import boto3  # only used after LWA works
except ImportError:
    boto3 = None


def die(msg, code=1):
    print(msg)
    sys.exit(code)


def post_form(url: str, data: dict):
    """POST x-www-form-urlencoded and return (status_code, text, json_or_none)."""
    headers = {"Content-Type": "application/x-www-form-urlencoded"}
    resp = requests.post(url, data=data, headers=headers)
    try:
        js = resp.json()
    except Exception:
        js = None
    return resp.status_code, resp.text, js


def check_env_value(name: str, required: bool = True) -> str:
    val = os.getenv(name, "").strip()
    if required and not val:
        die(f"Missing {name} in .env. Add it and re-run.")
    return val


def main():
    # 0) Load .env from current working dir
    load_dotenv()

    # 1) Read required env vars (LWA pair and refresh)
    LWA_CLIENT_ID = check_env_value("LWA_CLIENT_ID")
    LWA_CLIENT_SECRET = check_env_value("LWA_CLIENT_SECRET")
    SP_REFRESH_TOKEN = check_env_value("SP_REFRESH_TOKEN")

    # Optional AWS bits (for later STS/SP-API signing)
    AWS_ACCESS_KEY_ID = os.getenv("AWS_ACCESS_KEY_ID", "").strip()
    AWS_SECRET_ACCESS_KEY = os.getenv("AWS_SECRET_ACCESS_KEY", "").strip()
    AWS_ROLE_ARN = os.getenv("AWS_ROLE_ARN", "").strip()
    REGION = os.getenv("REGION", "us-east-1").strip()

    # 2) Print quick sanity (length + last 6 chars only; never the whole secret)
    print("Loaded credentials:")
    print(f"  LWA_CLIENT_ID length: {len(LWA_CLIENT_ID)} ... {LWA_CLIENT_ID[-6:] if LWA_CLIENT_ID else ''}")
    print(f"  LWA_CLIENT_SECRET length: {len(LWA_CLIENT_SECRET)} ... {LWA_CLIENT_SECRET[-6:] if LWA_CLIENT_SECRET else ''}")
    print(f"  SP_REFRESH_TOKEN length: {len(SP_REFRESH_TOKEN)} ... {SP_REFRESH_TOKEN[-6:] if SP_REFRESH_TOKEN else ''}")

    # 3) First, validate the LWA client pair alone (no refresh token yet).
    # If this fails with 401 invalid_client, your client id/secret are from the wrong security profile.
    token_url = "https://api.amazon.com/auth/o2/token"
    cc_payload = {
        "grant_type": "client_credentials",
        "client_id": LWA_CLIENT_ID,
        "client_secret": LWA_CLIENT_SECRET,
        # any SP-API scope works to validate the pair; notifications is harmless
        "scope": "sellingpartnerapi::notifications"
    }
    print("\nTesting LWA client credentials (client_credentials grant)...")
    cc_status, cc_text, _ = post_form(token_url, cc_payload)
    print("LWA client_credentials response:", cc_status, cc_text[:400])

    if cc_status == 401:
        die("\nERROR: invalid_client (401). The LWA Client ID/Secret do not match a valid security profile "
            "linked to your SP-API app. Open your Amazon Developer Console, go to the Fly Away Crystal Ball app, "
            "open its linked LWA Security Profile, and copy the Client ID/Secret from there into .env.", 2)
    elif cc_status >= 400:
        die(f"\nERROR: LWA client_credentials failed with status {cc_status}. Fix the Client ID/Secret and retry.", 2)
    else:
        print("OK: LWA Client ID/Secret pair is valid.")

    # 4) Now exchange the refresh token (this proves the refresh token belongs to THIS app/profile).
    rt_payload = {
        "grant_type": "refresh_token",
        "refresh_token": SP_REFRESH_TOKEN,
        "client_id": LWA_CLIENT_ID,
        "client_secret": LWA_CLIENT_SECRET,
    }
    print("\nExchanging refresh token (refresh_token grant)...")
    rt_status, rt_text, rt_json = post_form(token_url, rt_payload)
    print("LWA refresh_token response:", rt_status, rt_text[:400])

    if rt_status == 401 and rt_json and rt_json.get("error") == "invalid_grant":
        die("\nERROR: invalid_grant (401). The SP_REFRESH_TOKEN is not for this LWA app. "
            "Re-authorize the Fly Away Crystal Ball app in Seller Central and paste the NEW refresh token into .env.", 3)
    if rt_status >= 400:
        die(f"\nERROR: LWA refresh_token failed with status {rt_status}. Response above. Fix and retry.", 3)

    access_token = rt_json.get("access_token")
    if not access_token:
        die("ERROR: LWA response did not include access_token. Check .env values and try again.", 3)

    print("OK: LWA access token acquired.")

    # 5) (Optional) Assume role via STS now that we know creds work. Not required for this demo.
    if AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY and AWS_ROLE_ARN and boto3:
        try:
            print("\nAttempting AWS STS assume_role ...")
            sts = boto3.client(
                "sts",
                aws_access_key_id=AWS_ACCESS_KEY_ID,
                aws_secret_access_key=AWS_SECRET_ACCESS_KEY,
                region_name=REGION
            )
            assumed = sts.assume_role(RoleArn=AWS_ROLE_ARN, RoleSessionName="spapi-session")
            creds = assumed["Credentials"]
            print("OK: STS assume_role succeeded. (AccessKeyId ending ...", creds["AccessKeyId"][-6:], ")")
        except Exception as e:
            print("WARN: STS assume_role failed (you can fix later):", repr(e))
    else:
        print("\nSkipping STS assume_role (AWS creds or boto3 not present).")

    # 6) For now, simulate output so the rest of your pipeline runs.
    # Once LWA + STS are green, we’ll replace this with real Orders/Reports API calls.
    print("\nGenerating simulated Amazon sales data (replace with real SP-API soon)...")
    today = datetime.date.today()
    skus = ['OFF-2PK', 'OFF-3PK', 'OFF-4PK', 'UFF-2PK', 'FFTK', 'FFL', 'UV-TRAP']
    regions = ['US', 'MX', 'CA', 'AU']
    dates = pd.date_range(end=today, periods=30)

    rows = []
    for d in dates:
        for sku in skus:
            for r in regions:
                # deterministic pseudo-random (stable per day/sku/region) so you can sanity check
                h = abs(hash(f"{sku}|{r}|{d.date()}"))
                units = (h % 7)  # 0..6
                ad_cents = (h // 7) % 2500  # up to $25.00
                rows.append({
                    "Date": d.date(),
                    "SKU": sku,
                    "Region": r,
                    "Units Sold": int(units),
                    "Ad Cost": round(ad_cents / 100.0, 2)
                })

    df = pd.DataFrame(rows)
    out_path = os.path.join(os.getcwd(), "amazon_sales_data.csv")
    df.to_csv(out_path, index=False)
    print(f"OK: Simulated data written to {out_path}")
    print("\nNEXT: Once LWA + refresh are green, I will swap simulation with real SP-API calls (Orders/Reports/Inventory).")


if __name__ == "__main__":
    main()
