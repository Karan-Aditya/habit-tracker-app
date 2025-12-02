import streamlit as st
import pandas as pd
import plotly.express as px
from datetime import date
import os

# ---------- File paths ----------
DATA_FILE = "habit_data.csv"
HABITS_FILE = "habit_list.csv"

# ---------- Default habits (from your sheet) ----------
DEFAULT_HABITS = [
    "Wake Up at 7 AM",
    "No Early Phone 1hr",
    "Gym",
    "Drink Protein",
    "Eat on Time",
    "Study Data Science",
    "Study Gate",
    "Reduce ScreenTime",
    "Be Happy",
]

# ---------- Helpers ----------
def load_habits():
    """Load habits and always ensure DEFAULT_HABITS are present."""
    if os.path.exists(HABITS_FILE):
        df = pd.read_csv(HABITS_FILE)
        if "habit" not in df.columns:
            df = pd.DataFrame(columns=["habit"])
    else:
        df = pd.DataFrame(columns=["habit"])

    # normalize
    if not df.empty:
        df["habit"] = df["habit"].astype(str).str.strip()
    else:
        df = pd.DataFrame(columns=["habit"])

    # add any missing defaults
    existing = set(df["habit"].tolist())
    missing = [h for h in DEFAULT_HABITS if h not in existing]
    if missing:
        df = pd.concat(
            [df, pd.DataFrame({"habit": missing})],
            ignore_index=True
        )
        save_habits(df)

    return df


def save_habits(df):
    df.to_csv(HABITS_FILE, index=False)


def load_data():
    if os.path.exists(DATA_FILE):
        df = pd.read_csv(DATA_FILE, parse_dates=["date"])
        required_cols = {"date", "habit", "completed"}
        if not required_cols.issubset(df.columns):
            df = pd.DataFrame(columns=list(required_cols))
    else:
        df = pd.DataFrame(columns=["date", "habit", "completed"])
    return df


def save_data(df):
    df.to_csv(DATA_FILE, index=False)


# ---------- Streamlit App ----------
st.set_page_config("Habit Tracker", layout="wide")

st.title("✅ Daily Habit Tracker")

# Load current data
habits_df = load_habits()
data_df = load_data()

# ---------- Sidebar: manage habits ----------
with st.sidebar:
    st.header("⚙️ Manage Habits")

    st.caption("Default habits are pre-added. You can add more or delete any.")

    new_habit = st.text_input("Add new habit")
    if st.button("Add habit"):
        new_habit_clean = new_habit.strip()
        if new_habit_clean:
            if new_habit_clean in habits_df["habit"].tolist():
                st.warning("Habit already exists.")
            else:
                habits_df = pd.concat(
                    [habits_df, pd.DataFrame({"habit": [new_habit_clean]})],
                    ignore_index=True,
                )
                save_habits(habits_df)
                st.success(f"Added habit: {new_habit_clean}")
        else:
            st.warning("Please type a habit name before adding.")

    if not habits_df.empty:
        st.markdown("---")
        st.caption("Delete a habit (also removes its history).")
        habit_to_delete = st.selectbox(
            "Select habit to delete", habits_df["habit"].tolist()
        )
        if st.button("Delete selected habit"):
            habits_df = habits_df[habits_df["habit"] != habit_to_delete]
            save_habits(habits_df)

            # remove from data as well
            data_df = data_df[data_df["habit"] != habit_to_delete]
            save_data(data_df)

            st.success(f"Deleted habit: {habit_to_delete}")

    st.markdown("---")
    st.caption("Tip: open this page on your phone and tick habits every day!")

# ---------- Main: select date & tick habits ----------
st.subheader("📅 Today’s Habits")

selected_date = st.date_input("Select date", value=date.today())

if habits_df.empty:
    st.info("No habits yet. Add some habits in the left sidebar to get started.")
else:
    # Get existing data for this day
    if not data_df.empty:
        data_df["date"] = pd.to_datetime(data_df["date"]).dt.date
        today_rows = data_df[data_df["date"] == selected_date]
    else:
        today_rows = pd.DataFrame(columns=["date", "habit", "completed"])

    completed_today = set(
        today_rows.loc[today_rows["completed"] == 1, "habit"].tolist()
    )

    st.write("Tick the habits you completed for this day:")

    habit_status = {}
    for habit in habits_df["habit"]:
        default = habit in completed_today
        habit_status[habit] = st.checkbox(habit, value=default)

    if st.button("💾 Save today’s progress"):
        # Remove old records for this date
        if not data_df.empty:
            data_df = data_df[data_df["date"] != selected_date]

        # Add new rows
        new_rows = []
        for habit, done in habit_status.items():
            new_rows.append(
                {"date": selected_date, "habit": habit, "completed": int(done)}
            )
        data_df = pd.concat([data_df, pd.DataFrame(new_rows)], ignore_index=True)

        # Save
        save_data(data_df)
        st.success("Today's habits saved!")

# ---------- Analytics & charts ----------
st.markdown("---")
st.subheader("📊 Progress Dashboard")

if data_df.empty or habits_df.empty:
    st.info("Track some days first to see your progress dashboard.")
else:
    # Prepare data
    data_df["date"] = pd.to_datetime(data_df["date"]).dt.date
    overall_completion = data_df["completed"].mean() * 100

    # Habit-level summary
    habit_summary = (
        data_df.groupby("habit")["completed"]
        .agg(["sum", "count"])
        .reset_index()
        .rename(columns={"sum": "days_done", "count": "total_days"})
    )
    habit_summary["percent"] = (
        habit_summary["days_done"] / habit_summary["total_days"] * 100
    )

    best_row = habit_summary.sort_values("percent", ascending=False).iloc[0]
    worst_row = habit_summary.sort_values("percent").iloc[0]

    col1, col2, col3 = st.columns(3)
    col1.metric("Overall completion", f"{overall_completion:.1f}%")
    col2.metric("Best habit", best_row["habit"], f"{best_row['percent']:.1f}%")
    col3.metric("Worst habit", worst_row["habit"], f"{worst_row['percent']:.1f}%")

    st.markdown("### 🧍 Habit performance")

    fig_bar = px.bar(
        habit_summary,
        x="habit",
        y="percent",
        text="percent",
        labels={"habit": "Habit", "percent": "Completion (%)"},
        title="Completion % per habit",
    )
    fig_bar.update_traces(texttemplate="%{text:.1f}%", textposition="outside")
    fig_bar.update_yaxes(range=[0, 100])
    st.plotly_chart(fig_bar, use_container_width=True)

    st.markdown("### 📈 Daily completion trend")

    daily_summary = (
        data_df.groupby("date")["completed"].mean().reset_index(name="percent")
    )
    daily_summary["percent"] *= 100

    fig_line = px.line(
        daily_summary,
        x="date",
        y="percent",
        markers=True,
        labels={"date": "Date", "percent": "Completion (%)"},
        title="Overall daily completion %",
    )
    fig_line.update_yaxes(range=[0, 100])
    st.plotly_chart(fig_line, use_container_width=True)

    st.markdown("### 🎯 Individual habit progress")

    selected_habit = st.selectbox(
        "Select a habit", habit_summary["habit"].tolist()
    )

    habit_data = data_df[data_df["habit"] == selected_habit].copy()
    habit_daily = (
        habit_data.groupby("date")["completed"].mean().reset_index(name="percent")
    )
    habit_daily["percent"] *= 100

    fig_habit = px.line(
        habit_daily,
        x="date",
        y="percent",
        markers=True,
        labels={"date": "Date", "percent": "Completion (%)"},
        title=f"{selected_habit} – daily completion %",
    )
    fig_habit.update_yaxes(range=[0, 100])
    st.plotly_chart(fig_habit, use_container_width=True)

    st.caption("Data is stored locally in habit_data.csv and habit_list.csv.")
