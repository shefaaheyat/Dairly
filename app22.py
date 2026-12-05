
import calendar
import json
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path

import streamlit as st


# =====================================================
# 1. CONFIGURATION
# =====================================================

st.set_page_config(
    page_title="Dairly",
    page_icon="🌷",
    layout="wide",
)

DB_FILE = Path("dairly.db")
OLD_ENTRIES_FILE = Path("lumimood_data.json")
OLD_GOALS_FILE = Path("lumimood_goals.json")

MOODS = {
    "Happy": "😊",
    "Calm": "🌿",
    "Excited": "✨",
    "Grateful": "💗",
    "Confident": "🦋",
    "Sad": "🌧️",
    "Anxious": "☁️",
    "Tired": "🌙",
    "Angry": "🔥",
    "Overwhelmed": "🫧",
}

STICKERS = [
    "🌷", "🦋", "✨", "💗", "🌙", "🌸", "🍓",
    "🧸", "☁️", "🎀", "🌿", "⭐", "🪷", "🕊️",
]

QUOTES = [
    ("Keep learning, keep creating, keep growing.", "Learning"),
    ("Small steps still move you forward.", "Growth"),
    ("You deserve to give yourself time.", "Self-care"),
    ("There is beauty in beginning again.", "New beginnings"),
    ("Your story is still being written.", "Hope"),
    ("Make room for things that make you happy.", "Happiness"),
    ("A little progress is still progress.", "Motivation"),
    ("Let yourself grow at your own pace.", "Growth"),
    ("You can be a work in progress and still be proud.", "Confidence"),
    ("Some days are for blooming, others are for resting.", "Balance"),
    ("Your ideas deserve to be explored.", "Creativity"),
    ("Be curious about the person you are becoming.", "Self-discovery"),
    ("You don't need to have everything figured out today.", "Peace"),
    ("Give yourself credit for showing up.", "Motivation"),
    ("There is always something new to learn.", "Learning"),
]

THEMES = {
    "Rose": {
        "background": "#fff4f7",
        "card": "#ffffff",
        "text": "#49323c",
        "accent": "#d783a0",
        "sidebar": "#fff0f4",
    },
    "Lavender": {
        "background": "#f6f1ff",
        "card": "#ffffff",
        "text": "#40334f",
        "accent": "#a78bd4",
        "sidebar": "#f1eafd",
    },
    "Sage": {
        "background": "#f1f7f0",
        "card": "#ffffff",
        "text": "#34483b",
        "accent": "#83a88b",
        "sidebar": "#e8f1e7",
    },
}


# =====================================================
# 2. DATABASE CONNECTION
# =====================================================

@contextmanager
def get_connection():
    connection = sqlite3.connect(
        DB_FILE,
        timeout=10,
        check_same_thread=False,
    )

    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON;")

    try:
        with connection:
            yield connection
    finally:
        connection.close()


# =====================================================
# 3. DATABASE INITIALIZATION
# =====================================================

def initialize_database():

    with get_connection() as connection:

        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS entries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                entry_date TEXT NOT NULL,
                mood TEXT NOT NULL,
                sticker TEXT NOT NULL,
                text TEXT NOT NULL,
                gratitude TEXT NOT NULL,
                favorite INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS goals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                goal_type TEXT NOT NULL,
                completed INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS goal_history (
                goal_id INTEGER NOT NULL,
                completion_date TEXT NOT NULL,
                PRIMARY KEY (goal_id, completion_date),
                FOREIGN KEY (goal_id) REFERENCES goals(id)
                    ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS app_meta (
                meta_key TEXT PRIMARY KEY,
                meta_value TEXT NOT NULL
            );
            """
        )


# =====================================================
# 4. IMPORT OLD JSON DATA ONCE
# =====================================================

def import_old_data():

    def read_json(path):
        if not path.exists():
            return []

        try:
            with open(path, "r", encoding="utf-8") as file:
                data = json.load(file)

            return data if isinstance(data, list) else []

        except (json.JSONDecodeError, OSError):
            return []

    with get_connection() as connection:

        already_imported = connection.execute(
            "SELECT meta_value FROM app_meta WHERE meta_key = ?",
            ("legacy_import_complete",),
        ).fetchone()

        if already_imported:
            return

        old_entries = read_json(OLD_ENTRIES_FILE)
        old_goals = read_json(OLD_GOALS_FILE)

        for entry in old_entries:

            connection.execute(
                """
                INSERT INTO entries (
                    entry_date,
                    mood,
                    sticker,
                    text,
                    gratitude,
                    favorite,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(entry.get("date", str(date.today()))),
                    str(entry.get("mood", "Calm")),
                    str(entry.get("sticker", "🌷")),
                    str(entry.get("text", "")),
                    str(entry.get("gratitude", "")),
                    1 if entry.get("favorite", False) else 0,
                    str(entry.get("id", datetime.now().isoformat())),
                ),
            )

        for goal in old_goals:

            goal_type = goal.get("type", "One-time goal")

            cursor = connection.execute(
                """
                INSERT INTO goals (
                    name,
                    goal_type,
                    completed,
                    created_at
                )
                VALUES (?, ?, ?, ?)
                """,
                (
                    str(goal.get("name", "Untitled goal")),
                    goal_type,
                    1 if goal.get("completed", False) else 0,
                    str(goal.get("id", datetime.now().isoformat())),
                ),
            )

            new_goal_id = cursor.lastrowid

            if goal_type == "Daily habit":

                for completed_date in goal.get("history", []):

                    connection.execute(
                        """
                        INSERT OR IGNORE INTO goal_history (
                            goal_id,
                            completion_date
                        )
                        VALUES (?, ?)
                        """,
                        (new_goal_id, str(completed_date)),
                    )

        connection.execute(
            """
            INSERT INTO app_meta (meta_key, meta_value)
            VALUES (?, ?)
            """,
            ("legacy_import_complete", "yes"),
        )


initialize_database()
import_old_data()


# =====================================================
# 5. DATABASE OPERATIONS
# =====================================================

def get_entries():

    with get_connection() as connection:

        rows = connection.execute(
            """
            SELECT *
            FROM entries
            ORDER BY entry_date DESC, id DESC
            """
        ).fetchall()

        return [dict(row) for row in rows]


def get_goals():

    with get_connection() as connection:

        rows = connection.execute(
            """
            SELECT *
            FROM goals
            ORDER BY id DESC
            """
        ).fetchall()

        goals = [dict(row) for row in rows]

        for goal in goals:

            history = connection.execute(
                """
                SELECT completion_date
                FROM goal_history
                WHERE goal_id = ?
                ORDER BY completion_date DESC
                """,
                (goal["id"],),
            ).fetchall()

            goal["history"] = [
                row["completion_date"] for row in history
            ]

        return goals


def add_entry(entry_date, mood, sticker, text, gratitude, favorite):

    with get_connection() as connection:

        connection.execute(
            """
            INSERT INTO entries (
                entry_date,
                mood,
                sticker,
                text,
                gratitude,
                favorite,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                entry_date,
                mood,
                sticker,
                text,
                gratitude,
                int(favorite),
                datetime.now().isoformat(),
            ),
        )


def delete_entry(entry_id):

    with get_connection() as connection:

        connection.execute(
            "DELETE FROM entries WHERE id = ?",
            (entry_id,),
        )


def update_entry_favorite(entry_id, favorite):

    with get_connection() as connection:

        connection.execute(
            """
            UPDATE entries
            SET favorite = ?
            WHERE id = ?
            """,
            (int(favorite), entry_id),
        )


def add_goal(name, goal_type):

    with get_connection() as connection:

        connection.execute(
            """
            INSERT INTO goals (
                name,
                goal_type,
                completed,
                created_at
            )
            VALUES (?, ?, 0, ?)
            """,
            (name, goal_type, datetime.now().isoformat()),
        )


def delete_goal(goal_id):

    with get_connection() as connection:

        connection.execute(
            "DELETE FROM goals WHERE id = ?",
            (goal_id,),
        )


def set_one_time_goal_completed(goal_id, completed):

    with get_connection() as connection:

        connection.execute(
            """
            UPDATE goals
            SET completed = ?
            WHERE id = ?
            """,
            (int(completed), goal_id),
        )


def set_daily_goal_completed(goal_id, completion_date, completed):

    with get_connection() as connection:

        if completed:

            connection.execute(
                """
                INSERT OR IGNORE INTO goal_history (
                    goal_id,
                    completion_date
                )
                VALUES (?, ?)
                """,
                (goal_id, completion_date),
            )

        else:

            connection.execute(
                """
                DELETE FROM goal_history
                WHERE goal_id = ? AND completion_date = ?
                """,
                (goal_id, completion_date),
            )


# =====================================================
# 6. SESSION STATE
# =====================================================

if "theme" not in st.session_state:
    st.session_state.theme = "Rose"

if st.session_state.theme not in THEMES:
    st.session_state.theme = "Rose"


# =====================================================
# 7. THEME AND STYLING
# =====================================================

theme = THEMES[st.session_state.theme]

st.markdown(
    f"""
    <style>

    .stApp {{
        background-color: {theme["background"]};
        color: {theme["text"]};
    }}

    h1, h2, h3, h4, p, label {{
        color: {theme["text"]};
    }}

    div.stButton > button {{
        border-radius: 14px;
        border: 1px solid {theme["accent"]};
        transition: 0.2s ease;
    }}

    div.stButton > button:hover {{
        border-color: {theme["accent"]};
        color: {theme["accent"]};
    }}

    div[data-testid="stMetric"] {{
        background-color: {theme["card"]};
        border: 1px solid {theme["accent"]};
        padding: 15px;
        border-radius: 16px;
    }}

    section[data-testid="stSidebar"] {{
        background-color: {theme["sidebar"]} !important;
    }}

    section[data-testid="stSidebar"] > div {{
        background-color: {theme["sidebar"]} !important;
    }}

    section[data-testid="stSidebar"] h1,
    section[data-testid="stSidebar"] h2,
    section[data-testid="stSidebar"] h3,
    section[data-testid="stSidebar"] p,
    section[data-testid="stSidebar"] label,
    section[data-testid="stSidebar"] span {{
        color: #694653 !important;
    }}

    div[data-testid="stForm"] {{
        border-radius: 16px;
    }}

    </style>
    """,
    unsafe_allow_html=True,
)


# =====================================================
# 8. SIDEBAR NAVIGATION
# =====================================================

with st.sidebar:

    st.markdown("# 🎀 Dairly")
    st.caption("Your little space to bloom.")

    st.divider()

    page = st.radio(
        "Navigation",
        [
            "🏠 Home",
            "📖 My Journal",
            "📅 Mood Calendar",
            "🎯 Daily Goals",
            "💖 My Memories",
            "📊 Personal Insights",
        ],
        label_visibility="collapsed",
    )

    st.divider()
    st.subheader("🎨 Choose your theme")

    selected_theme = st.selectbox(
        "Appearance",
        list(THEMES.keys()),
        index=list(THEMES.keys()).index(st.session_state.theme),
    )

    if selected_theme != st.session_state.theme:
        st.session_state.theme = selected_theme
        st.rerun()

    st.divider()
    st.caption("Dairly • Your everyday reflection space ♡")


# =====================================================
# 9. SHARED FUNCTIONS
# =====================================================

def show_daily_quote():

    quote_index = date.today().toordinal() % len(QUOTES)
    quote, category = QUOTES[quote_index]

    with st.container(border=True):

        st.markdown(
            "<h1 style='text-align:center;'>🌷 ✨ 🦋</h1>",
            unsafe_allow_html=True,
        )

        st.markdown(
            f"<h2 style='text-align:center;'>{quote}</h2>",
            unsafe_allow_html=True,
        )

        st.markdown(
            (
                "<p style='text-align:center;'>"
                f"♡ {category} • Your daily Dairly reminder ♡"
                "</p>"
            ),
            unsafe_allow_html=True,
        )


def confirm_delete(item_type, item_id):

    key = f"confirm_delete_{item_type}_{item_id}"

    if st.button(
        "Delete",
        key=f"delete_{item_type}_{item_id}",
    ):
        st.session_state[key] = True
        st.rerun()

    if st.session_state.get(key, False):

        st.warning("Are you sure you want to delete this permanently?")

        col1, col2 = st.columns(2)

        with col1:

            if st.button(
                "Yes, delete",
                key=f"yes_{item_type}_{item_id}",
            ):

                if item_type == "entry":
                    delete_entry(item_id)
                else:
                    delete_goal(item_id)

                st.session_state.pop(key, None)
                st.rerun()

        with col2:

            if st.button(
                "Cancel",
                key=f"cancel_{item_type}_{item_id}",
            ):

                st.session_state.pop(key, None)
                st.rerun()


# =====================================================
# 10. HOME
# =====================================================

if page == "🏠 Home":

    st.title("🎀 Dairly")
    st.caption("A little space to understand, express and grow.")

    st.subheader("Your daily reminder")
    show_daily_quote()

    entries = get_entries()
    goals = get_goals()

    today_entries = [
        entry for entry in entries
        if entry["entry_date"] == str(date.today())
    ]

    st.subheader("Your little overview")

    c1, c2, c3 = st.columns(3)

    c1.metric("📖 Journal entries", len(entries))
    c2.metric("🌷 Today's entries", len(today_entries))
    c3.metric("🎯 Your goals", len(goals))

    st.divider()
    st.subheader("Welcome to your space")

    st.write(
        "Use the menu on the left to explore your journal, "
        "record your goals, save memories and view your progress."
    )

    st.info(
        "Remember: you don't have to make every day productive. "
        "Some days are simply for resting and reflecting. ♡"
    )


# =====================================================
# 11. MY JOURNAL
# =====================================================

elif page == "📖 My Journal":

    st.title("📖 My Journal")
    st.write("A place for your thoughts and little moments.")

    with st.form("journal_form", clear_on_submit=True):

        selected_date = st.date_input("Date", value=date.today())

        mood = st.selectbox(
            "How are you feeling?",
            list(MOODS.keys()),
        )

        sticker = st.selectbox("Choose a sticker", STICKERS)

        journal_text = st.text_area(
            "Write your thoughts...",
            height=150,
            placeholder="What's on your mind today?",
        )

        gratitude = st.text_input(
            "One thing you're grateful for..."
        )

        favorite = st.checkbox(
            "Save this entry to My Memories 💖"
        )

        submitted = st.form_submit_button("Save my entry 🌷")

        if submitted:

            if not journal_text.strip() and not gratitude.strip():

                st.warning("Write something before saving.")

            else:

                add_entry(
                    str(selected_date),
                    mood,
                    sticker,
                    journal_text.strip(),
                    gratitude.strip(),
                    favorite,
                )

                st.success("Your entry has been saved! 💗")
                st.rerun()

    st.divider()
    st.subheader("Recent entries")

    entries = get_entries()

    if entries:

        for entry in entries[:15]:

            title = (
                f'{entry["sticker"]} '
                f'{entry["entry_date"]} — '
                f'{MOODS.get(entry["mood"], "💭")} '
                f'{entry["mood"]}'
            )

            with st.expander(title):

                if entry["text"]:
                    st.write(entry["text"])

                if entry["gratitude"]:
                    st.markdown("**Grateful for:**")
                    st.write(entry["gratitude"])

                favorite = st.checkbox(
                    "Save to My Memories 💖",
                    value=bool(entry["favorite"]),
                    key=f"favorite_entry_{entry['id']}",
                )

                if favorite != bool(entry["favorite"]):

                    update_entry_favorite(entry["id"], favorite)
                    st.rerun()

                confirm_delete("entry", entry["id"])

    else:

        st.info("Your journal is waiting for your first entry. 🌷")


# =====================================================
# 12. MOOD CALENDAR
# =====================================================

elif page == "📅 Mood Calendar":

    st.title("📅 Mood Calendar")

    today = date.today()
    years = list(range(today.year - 3, today.year + 2))

    c1, c2 = st.columns(2)

    with c1:

        year = st.selectbox(
            "Year",
            years,
            index=years.index(today.year),
        )

    with c2:

        month = st.selectbox(
            "Month",
            range(1, 13),
            index=today.month - 1,
            format_func=lambda value: calendar.month_name[value],
        )

    st.subheader(f"{calendar.month_name[month]} {year}")

    month_calendar = calendar.monthcalendar(year, month)

    weekday_columns = st.columns(7)
    weekdays = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

    for column, weekday in zip(weekday_columns, weekdays):
        column.markdown(f"**{weekday}**")

    entries = get_entries()

    for week in month_calendar:

        columns = st.columns(7)

        for column, day_number in zip(columns, week):

            if day_number == 0:
                column.write(" ")
                continue

            selected_day = date(year, month, day_number)

            day_entries = [
                entry for entry in entries
                if entry["entry_date"] == str(selected_day)
            ]

            if day_entries:

                emoji = MOODS.get(day_entries[0]["mood"], "🌷")
                column.markdown(f"**{day_number}** {emoji}")

            else:

                column.write(str(day_number))

    st.divider()

    monthly_entries = [
        entry for entry in entries
        if entry["entry_date"].startswith(f"{year}-{month:02d}")
    ]

    st.metric("Entries this month", len(monthly_entries))

    if monthly_entries:

        for entry in monthly_entries:

            st.write(
                f'{entry["entry_date"]} — '
                f'{MOODS.get(entry["mood"], "💭")} '
                f'{entry["mood"]}'
            )

    else:

        st.info("No entries recorded this month yet.")


# =====================================================
# 13. DAILY GOALS
# =====================================================

elif page == "🎯 Daily Goals":

    st.title("🎯 Daily Goals")
    st.write("Small steps, meaningful progress.")

    with st.form("goal_form", clear_on_submit=True):

        goal_name = st.text_input(
            "What would you like to achieve?"
        )

        goal_type = st.radio(
            "Goal type",
            ["Daily habit", "One-time goal"],
            horizontal=True,
        )

        submitted_goal = st.form_submit_button("Add goal ✨")

        if submitted_goal:

            if goal_name.strip():

                add_goal(goal_name.strip(), goal_type)

                st.success("Goal added!")
                st.rerun()

            else:

                st.warning("Please enter a goal.")

    st.divider()
    st.subheader("Your goals")

    goals = get_goals()

    if goals:

        for goal in goals:

            st.markdown(f"### {goal['name']}")

            if goal["goal_type"] == "Daily habit":

                completed_today = str(date.today()) in goal["history"]

                checked = st.checkbox(
                    "Completed today",
                    value=completed_today,
                    key=f"daily_{goal['id']}",
                )

                if checked != completed_today:

                    set_daily_goal_completed(
                        goal["id"],
                        str(date.today()),
                        checked,
                    )

                    st.rerun()

                st.caption(
                    f"Completed on {len(goal['history'])} day(s)"
                )

            else:

                checked = st.checkbox(
                    "Mark as completed",
                    value=bool(goal["completed"]),
                    key=f"once_{goal['id']}",
                )

                if checked != bool(goal["completed"]):

                    set_one_time_goal_completed(
                        goal["id"],
                        checked,
                    )

                    st.rerun()

                st.caption(
                    "Completed 🌷" if goal["completed"]
                    else "In progress ✨"
                )

            confirm_delete("goal", goal["id"])

            st.divider()

    else:

        st.info("Add your first goal to get started! 🌷")


# =====================================================
# 14. MY MEMORIES
# =====================================================

elif page == "💖 My Memories":

    st.title("💖 My Memories")
    st.write("Little moments you chose to keep.")

    entries = get_entries()

    memories = [
        entry for entry in entries
        if entry["favorite"]
    ]

    if memories:

        for entry in memories:

            with st.container(border=True):

                st.subheader(
                    f'{entry["sticker"]} {entry["entry_date"]}'
                )

                if entry["text"]:
                    st.write(entry["text"])

                if entry["gratitude"]:

                    st.markdown("**Grateful for:**")
                    st.write(entry["gratitude"])

                st.caption(
                    f'Mood: {MOODS.get(entry["mood"], "💭")} '
                    f'{entry["mood"]}'
                )

                if st.button(
                    "Remove from memories",
                    key=f"remove_memory_{entry['id']}",
                ):

                    update_entry_favorite(entry["id"], False)
                    st.rerun()

    else:

        st.info(
            "No saved memories yet. "
            "Save a journal entry to see it here."
        )


# =====================================================
# 15. PERSONAL INSIGHTS
# =====================================================

elif page == "📊 Personal Insights":

    st.title("📊 Personal Insights")

    entries = get_entries()
    goals = get_goals()

    if entries:

        mood_counts = {}

        for entry in entries:

            mood_name = entry["mood"]

            mood_counts[mood_name] = (
                mood_counts.get(mood_name, 0) + 1
            )

        st.subheader("Your recorded moods")

        sorted_moods = sorted(
            mood_counts.items(),
            key=lambda item: item[1],
            reverse=True,
        )

        for mood_name, count in sorted_moods:

            emoji = MOODS.get(mood_name, "💭")

            st.write(f"{emoji} **{mood_name}** — {count}")
            st.progress(count / len(entries))

        st.divider()
        st.subheader("Your journal statistics")

        c1, c2, c3 = st.columns(3)

        c1.metric("Total entries", len(entries))

        c2.metric(
            "Saved memories",
            sum(1 for entry in entries if entry["favorite"]),
        )

        c3.metric("Different moods", len(mood_counts))

        st.subheader("Mood distribution")
        st.bar_chart(mood_counts)

        different_days = len({
            entry["entry_date"] for entry in entries
        })

        st.write(
            f"You have journaled on "
            f"**{different_days} different days**."
        )

    else:

        st.info("Start journaling to see your personal insights.")

    st.divider()
    st.subheader("🎯 Goal progress")

    if goals:

        for goal in goals:

            if goal["goal_type"] == "Daily habit":

                completed = len(goal["history"])

                st.write(
                    f'**{goal["name"]}** — '
                    f'{completed} completed day(s)'
                )

            else:

                status = (
                    "Completed 🌷"
                    if goal["completed"]
                    else "In progress ✨"
                )

                st.write(f'**{goal["name"]}** — {status}')

    else:

        st.caption("You haven't added any goals yet.")


# =====================================================
# 16. FOOTER
# =====================================================

st.divider()

st.markdown(
    "<h3 style='text-align:center;'>🎀 Dairly</h3>",
    unsafe_allow_html=True,
)

st.markdown(
    "<p style='text-align:center;'>"
    "Your thoughts. Your moments. Your journey. ♡"
    "</p>",
    unsafe_allow_html=True,
)
