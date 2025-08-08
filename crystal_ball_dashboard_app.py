
import streamlit as st
import pandas as pd
import numpy as np
from datetime import datetime, timedelta

st.set_page_config(layout="wide")

st.title("🧠 Fly Away Crystal Ball Dashboard")

# Sidebar Controls
st.sidebar.header("Filters")
region = st.sidebar.selectbox("Select Region", ["All", "US", "MX", "CA", "AU"])
start_date = st.sidebar.date_input("Start Date", datetime.today() - timedelta(days=30))
end_date = st.sidebar.date_input("End Date", datetime.today())

# Simulate sales data
skus = ['OFF-2PK', 'OFF-3PK', 'OFF-4PK', 'UFF-2PK', 'FFTK', 'FFL', 'UV-TRAP']
regions = ['US', 'MX', 'CA', 'AU']
dates = pd.date_range(start=start_date, end=end_date)

data = []
for date in dates:
    for sku in skus:
        for reg in regions:
            if region == "All" or region == reg:
                units = np.random.poisson(5)
                ad_cost = round(np.random.uniform(0.5, 2.5) * units, 2)
                cogs = {"OFF-2PK": 3.30, "OFF-3PK": 4.95, "OFF-4PK": 6.60,
                        "UFF-2PK": 6.50, "FFTK": 2.00, "FFL": 1.50, "UV-TRAP": 4.85}[sku]
                retail = {"OFF-2PK": 15.99, "OFF-3PK": 19.99, "OFF-4PK": 22.99,
                          "UFF-2PK": 24.99, "FFTK": 12.99, "FFL": 8.99, "UV-TRAP": 26.99}[sku]
                fba = {"OFF-2PK": 4.50, "OFF-3PK": 4.90, "OFF-4PK": 5.25,
                       "UFF-2PK": 6.50, "FFTK": 3.50, "FFL": 2.50, "UV-TRAP": 7.95}[sku]
                revenue = units * retail
                gross_profit = revenue - (units * cogs + units * fba + ad_cost)
                acos = ad_cost / revenue if revenue > 0 else 0
                data.append([date.date(), sku, reg, units, ad_cost, revenue, gross_profit, acos])

df = pd.DataFrame(data, columns=["Date", "SKU", "Region", "Units Sold", "Ad Cost", "Revenue", "Gross Profit", "ACOS"])

# Display metrics
total_revenue = df["Revenue"].sum()
total_profit = df["Gross Profit"].sum()
avg_acos = df["ACOS"].mean()

st.metric("Total Revenue", f"${total_revenue:,.2f}")
st.metric("Total Profit", f"${total_profit:,.2f}")
st.metric("Average ACOS", f"{avg_acos*100:.2f}%")

st.dataframe(df)

# Downloadable Excel export
st.download_button("Download Full Report as Excel", df.to_csv(index=False).encode(), "crystal_ball_report.csv", "text/csv")
