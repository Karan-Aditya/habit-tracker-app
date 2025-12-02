import streamlit as st
import sqlite3
import pandas as pd
from datetime import datetime, date, timedelta
from typing import Optional
import matplotlib.pyplot as plt

st.set_page_config(page_title="Habit Tracker", layout="wide")

DB_NAME = "habit_app.db"

# =========================
# DB HELPERS
# =========================
def get_connection():
    return sqlite3.connect(DB_NAME, check_same_thread=False)


def init_db():
    conn = get_connection()
    cur = conn.cursor()

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS habits (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            habit_name TEXT NOT NULL,
            habit_date TEXT NOT NULL,
            status TEXT NOT NULL,
            notes TEXT,
            created_at TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id)
        );
        """
    )

    conn.commit()
    conn.close()


def create_user(username: str, password: str) -> bool:
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO users (username, password, created_at) VALUES (?, ?, ?)",
            (username, password, datetime.utcnow().isoformat()),
        )
        conn.commit()
        conn.close()
        return True
    except sqlite3.IntegrityError:
        return False


def verify_user(username: str, password: str) -> bool:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT id FROM users WHERE username = ? AND password = ?",
        (username, password),
    )
    row = cur.fetchone()
    conn.close()
    return row is not None


def get_user_id(username: str) -> Optional[int]:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT id FROM users WHERE username = ?", (username,))
    row = cur.fetchone()
    conn.close()
    return row[0] if row else None


def add_habit(user_id: int, habit_name: str, habit_date: date, status: str, notes: str):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO habits (user_id, habit_name, habit_date, status, notes, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            user_id,
            habit_name,
            habit_date.isoformat(),
            status,
            notes,
            datetime.utcnow().isoformat(),
        ),
    )
    conn.commit()
    conn.close()


def get_habits(
    user_id: int,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> pd.DataFrame:
    conn = get_connection()
    cur = conn.cursor()

    if start_date and end_date:
        cur.execute(
            """
            SELECT id, habit_date, habit_name, status, notes
            FROM habits
            WHERE user_id = ?
              AND habit_date BETWEEN ? AND ?
            ORDER BY habit_date DESC, id DESC
            """,
            (user_id, start_date.isoformat(), end_date.isoformat()),
        )
    else:
        cur.execute(
            """
            SELECT id, habit_date, habit_name, status, notes
            FROM habits
            WHERE user_id = ?
            ORDER BY habit_date DESC, id DESC
            """,
            (user_id,),
        )

    rows = cur.fetchall()
    conn.close()
    return pd.DataFrame(rows, columns=["ID", "Date", "Habit", "Status", "Notes"])


def delete_habit_by_name(user_id: int, habit_name: str):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "DELETE FROM habits WHERE user_id = ? AND habit_name = ?",
        (user_id, habit_name),
    )
    conn.commit()
    conn.close()


# =========================
# DEFAULT HABITS (YOUR LIST)
# =========================
DEFAULT_HABITS = [
    "Wake Up at 7:00 AM",
    "No Early Phone 1hr",
    "Gym",
    "Drink Protein",
    "Eat on Time",
    "Study Data Science",
    "Study GATE",
    "Reduce ScreenTime",
    "Be Happy",
]


def ensure_default_habits_exist(user_id: int):
    """
    Make sure the 9 Excel-style default habits exist at least once
    for this user (any date). No duplicates.
    """
    conn = get_connection()
    cur = conn.cursor()

    cur.execute(
        "SELECT DISTINCT habit_name FROM habits WHERE user_id = ?",
        (user_id,),
    )
    existing = {row[0] for row in cur.fetchall()}

    today = date.today()

    for habit in DEFAULT_HABITS:
        if habit not in existing:
            cur.execute(
                """
                INSERT INTO habits (user_id, habit_name, habit_date, status, notes, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    habit,
                    today.isoformat(),
                    "Pending",
                    "Default habit",
                    datetime.utcnow().isoformat(),
                ),
            )

    conn.commit()
    conn.close()


# =========================
# AUTH PAGES
# =========================
def show_login_page():
    st.title("🔐 Habit Tracker - Login")

    if "logged_in" not in st.session_state:
        st.session_state.logged_in = False
        st.session_state.username = None

    login_tab, signup_tab = st.tabs(["Login", "Create new account"])

    with login_tab:
        st.subheader("Login to your account")
        with st.form("login_form"):
            username = st.text_input("Username")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Login")

        if submitted:
            if verify_user(username, password):
                st.session_state.logged_in = True
                st.session_state.username = username
                st.success(f"Welcome back, **{username}** 🎉")
                st.rerun()
            else:
                st.error("❌ Invalid username or password")

    with signup_tab:
        st.subheader("Create a new account")
        with st.form("signup_form"):
            new_username = st.text_input("Choose a username")
            new_password = st.text_input("Choose a password", type="password")
            confirm_password = st.text_input("Confirm password", type="password")
            submitted_signup = st.form_submit_button("Create account")

        if submitted_signup:
            if not new_username or not new_password:
                st.error("Username and password are required.")
            elif new_password != confirm_password:
                st.error("Passwords do not match.")
            else:
                ok = create_user(new_username, new_password)
                if ok:
                    st.success("✅ Account created! Now login from the *Login* tab.")
                else:
                    st.error("⚠️ Username already exists.")


# =========================
# HABIT PAGE (LIKE YOUR UI)
# =========================
def show_habit_page():
    username = st.session_state.username
    user_id = get_user_id(username)
    if user_id is None:
        st.error("User not found. Please login again.")
        return

    # Always make sure default habits exist at least once
    ensure_default_habits_exist(user_id)

    # ----- SIDEBAR -----
    with st.sidebar:
        st.title("⚙️ Manage Habits")
        st.write("Default habits are pre-added. You can add more or delete any.")

        # Add new habit
        new_habit = st.text_input("Add new habit")
        if st.button("Add habit"):
            if new_habit.strip():
                add_habit(
                    user_id,
                    new_habit.strip(),
                    date.today(),
                    "Pending",
                    "Added manually",
                )
                st.success("Habit added!")
                st.rerun()

        st.divider()

        # Delete habit (all history)
        all_df_for_sidebar = get_habits(user_id)
        habit_list = (
            sorted(all_df_for_sidebar["Habit"].unique().tolist())
            if not all_df_for_sidebar.empty
            else []
        )
        if habit_list:
            delete_name = st.selectbox("Select habit to delete", habit_list)
            if st.button("Delete selected habit"):
                delete_habit_by_name(user_id, delete_name)
                st.success("Habit deleted (all its history removed).")
                st.rerun()

        st.divider()
        st.write(f"👤 Logged in as **{username}**")
        if st.button("Logout"):
            st.session_state.clear()
            st.rerun()

        st.write("© 2025 Habit Tracker App\nDeveloped by AK")

    # ----- MAIN AREA -----
    st.title("✅ Daily Habit Tracker")
    st.subheader("📅 Today’s Habits")

    selected_date = st.date_input("Select date", value=date.today())

    # Get all habits for this user (after defaults ensured)
    df_all = get_habits(user_id)

    if df_all.empty:
        st.info("No habits yet. Try adding one from the sidebar.")
        return

    # 👉 KEY FIX: ensure EVERY habit has a row for the selected date
    all_habit_names = sorted(df_all["Habit"].unique().tolist())

    df_day = df_all[df_all["Date"] == selected_date.isoformat()]
    existing_today = set(df_day["Habit"])

    missing_today = [h for h in all_habit_names if h not in existing_today]

    if missing_today:
        conn = get_connection()
        cur = conn.cursor()
        for h in missing_today:
            cur.execute(
                """
                INSERT INTO habits (user_id, habit_name, habit_date, status, notes, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    h,
                    selected_date.isoformat(),
                    "Pending",
                    "",
                    datetime.utcnow().isoformat(),
                ),
            )
        conn.commit()
        conn.close()
        # reload for that date
        df_all = get_habits(user_id)
        df_day = df_all[df_all["Date"] == selected_date.isoformat()]

    st.markdown("Tick the habits you completed for this day:")

    checked_status = {}
    # sort df_day by Habit name so order is nice
    df_day = df_day.sort_values("Habit")
    for _, row in df_day.iterrows():
        checked_status[row["ID"]] = st.checkbox(
            row["Habit"],
            value=(row["Status"] == "Done"),
            key=f"habit_{row['ID']}",
        )

    if st.button("💾 Save today’s progress"):
        conn = get_connection()
        cur = conn.cursor()
        for hid, is_done in checked_status.items():
            status = "Done" if is_done else "Pending"
            cur.execute(
                "UPDATE habits SET status = ? WHERE id = ?",
                (status, hid),
            )
        conn.commit()
        conn.close()
        st.success("Today’s progress saved!")
        st.rerun()

    st.divider()

    # =========================
    # VISUALIZATIONS
    # =========================
    st.subheader("📊 Your Progress")

    vis_df = get_habits(user_id)
    if vis_df.empty:
        st.info("No data yet. Save at least one day to see charts.")
        return

    vis_df["Date"] = pd.to_datetime(vis_df["Date"])

    # Line chart: completion %
    completion_by_day = (
        vis_df.assign(DoneFlag=vis_df["Status"].eq("Done"))
        .groupby("Date")["DoneFlag"]
        .mean()
        .mul(100)
        .reset_index(name="Completion %")
    )

    st.markdown("**Daily Completion %**")
    st.line_chart(completion_by_day.set_index("Date"))

    # Pie chart: status distribution (small)
    st.markdown("**Overall Habit Status**")
    status_counts = vis_df["Status"].value_counts()

    colors = {
    "Completed": "#4CAF50",   # green
    "Pending": "#FFC107",     # yellow
    "Missed": "#F44336",      # red
    "Done": "#4CAF50",        # green
    }

    
    fig, ax = plt.subplots(figsize=(2,2))

    # ✅ Set BLACK background
    fig.patch.set_facecolor("black")
    ax.set_facecolor("black")

    # ✅ Donut chart
    wedges, texts, autotexts = ax.pie(
        status_counts.values,
        labels=status_counts.index,
        autopct="%1.0f%%",
        startangle=90,
        colors=[colors.get(s, "#9E9E9E") for s in status_counts.index],
        wedgeprops={"width": 0.4}   # donut thickness
    )   

    # ✅ Make all text WHITE
    for text in texts + autotexts:
        text.set_color("white")

    ax.axis("equal")

    # ✅ Center text (Total habits)
    ax.text(
        0, 0,
        f"{status_counts.sum()}\nTotal",
        ha="center",
        va="center",
        fontsize=10,
        color="white"
    )

    # ✅ Display in Streamlit
    st.pyplot(fig, transparent=True)


# =========================
# MAIN
# =========================
def main():
    init_db()
    if "logged_in" not in st.session_state or not st.session_state.logged_in:
        show_login_page()
    else:
        show_habit_page()


if __name__ == "__main__":
    main()
