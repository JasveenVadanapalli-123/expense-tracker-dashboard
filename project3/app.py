import streamlit as st
import pandas as pd
import sqlite3
from datetime import date

DB_PATH = "expenses.db"

# --- Page Configuration ---
st.set_page_config(page_title="Expense Tracker", page_icon="💰", layout="wide")
st.title("💰 Personal Finance & Expense Dashboard")

# --- Database Functions (SQLite) ---
def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,
                category TEXT NOT NULL,
                description TEXT,
                amount REAL NOT NULL
            )
        """)

def add_expense(exp_date, category, description, amount):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "INSERT INTO expenses (date, category, description, amount) VALUES (?, ?, ?, ?)",
            (str(exp_date), category, description, amount)
        )

def get_expenses():
    with sqlite3.connect(DB_PATH) as conn:
        return pd.read_sql_query("SELECT * FROM expenses ORDER BY date DESC, id DESC", conn)

def delete_expense(expense_id):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("DELETE FROM expenses WHERE id = ?", (int(expense_id),))

init_db()

# --- Sidebar: Add Expense & Budget Settings ---
st.sidebar.header("➕ Add New Expense")
with st.sidebar.form("expense_form", clear_on_submit=True):
    exp_date = st.date_input("Date", value=date.today())
    category = st.selectbox(
        "Category",
        ["Food & Dining", "Transport", "Shopping", "Bills & Utilities", "Entertainment", "Other"]
    )
    description = st.text_input("Description (e.g., Lunch, Metro)")
    amount = st.number_input("Amount (₹)", min_value=1.0, step=10.0)
    submitted = st.form_submit_button("Add Expense")

    if submitted:
        add_expense(exp_date, category, description if description else category, amount)
        st.sidebar.success("Saved to SQLite database!")
        st.rerun()

st.sidebar.divider()
st.sidebar.header("🎯 Monthly Budget Goal")
monthly_budget = st.sidebar.number_input("Set Monthly Budget (₹)", min_value=500.0, value=15000.0, step=500.0)

# --- Load & Filter Data ---
df = get_expenses()

if df.empty:
    st.info("No expenses in the database yet. Use the sidebar on the left to add your first expense!")
else:
    df["date_obj"] = pd.to_datetime(df["date"]).dt.date

    # Date Range & Category Filters
    st.subheader("🔍 Filter Transactions")
    f_col1, f_col2, f_col3 = st.columns(3)
    with f_col1:
        start_date = st.date_input("Start Date", value=df["date_obj"].min())
    with f_col2:
        end_date = st.date_input("End Date", value=df["date_obj"].max())
    with f_col3:
        selected_categories = st.multiselect(
            "Filter by Category",
            options=df["category"].unique(),
            default=df["category"].unique()
        )

    filtered_df = df[
        (df["date_obj"] >= start_date) &
        (df["date_obj"] <= end_date) &
        (df["category"].isin(selected_categories))
    ]

    st.divider()

    # --- Top KPI Metrics & Budget Progress ---
    total_spent = filtered_df["amount"].sum()
    remaining_budget = monthly_budget - total_spent
    top_category = (
        filtered_df.groupby("category")["amount"].sum().idxmax()
        if not filtered_df.empty else "N/A"
    )

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Total Spent (Filtered)", f"₹{total_spent:,.2f}")
    col2.metric("Remaining Budget", f"₹{remaining_budget:,.2f}")
    col3.metric("Top Category", top_category)
    col4.metric("Transactions", len(filtered_df))

    # Budget Progress Bar & Alert
    usage_ratio = min(total_spent / monthly_budget, 1.0)
    st.progress(usage_ratio, text=f"Budget Used: {(total_spent / monthly_budget) * 100:.1f}%")
    if total_spent > monthly_budget:
        st.error(f"⚠️ Budget exceeded by ₹{total_spent - monthly_budget:,.2f}!")
    elif total_spent >= 0.8 * monthly_budget:
        st.warning("⚠️ You have used over 80% of your monthly budget.")

    st.divider()

    # --- Charts & Data Table ---
    left_col, right_col = st.columns(2)

    with left_col:
        st.subheader("📊 Spending by Category")
        if not filtered_df.empty:
            category_totals = filtered_df.groupby("category")["amount"].sum()
            st.bar_chart(category_totals)

    with right_col:
        st.subheader("🧾 Transaction History")
        display_df = filtered_df[["id", "date", "category", "description", "amount"]]
        st.dataframe(display_df, use_container_width=True, hide_index=True)

    # --- Delete Entry & Export ---
    st.divider()
    action_col1, action_col2 = st.columns(2)

    with action_col1:
        st.subheader("🗑️ Delete an Entry")
        if not filtered_df.empty:
            delete_options = {
                f"ID {row['id']} | {row['date']} - {row['description']} (₹{row['amount']})": row["id"]
                for _, row in filtered_df.iterrows()
            }
            selected_to_delete = st.selectbox("Select transaction to remove", list(delete_options.keys()))
            if st.button("Delete Selected Expense", type="primary"):
                delete_expense(delete_options[selected_to_delete])
                st.success("Transaction deleted!")
                st.rerun()

    with action_col2:
        st.subheader("📥 Export Data")
        csv_data = filtered_df.drop(columns=["date_obj"]).to_csv(index=False).encode("utf-8")
        st.download_button(
            label="Download Filtered Report (CSV)",
            data=csv_data,
            file_name="expense_report.csv",
            mime="text/csv"
        )
