import streamlit as st
import sqlite3
import pandas as pd
from datetime import date, datetime
import hashlib

# Database setup
DB_NAME = 'health_coach.db'

def get_db_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    c = conn.cursor()
    # Users table
    c.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            birthdate TEXT NOT NULL,
            height REAL NOT NULL,
            weight REAL NOT NULL
        )
    ''')
    # Food logs table
    c.execute('''
        CREATE TABLE IF NOT EXISTS food_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            date TEXT NOT NULL,
            food_item TEXT NOT NULL,
            meal_type TEXT NOT NULL,
            mood_goal TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')
    conn.commit()
    conn.close()

def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

def check_password(password, hashed):
    return hash_password(password) == hashed

# Initialization
init_db()

# Session State for tracking user login
if 'logged_in' not in st.session_state:
    st.session_state['logged_in'] = False
    st.session_state['user_id'] = None
    st.session_state['username'] = None

# Utility functions for Health calculation
def calculate_age(birthdate_str):
    birthdate = datetime.strptime(birthdate_str, '%Y-%m-%d').date()
    today = date.today()
    return today.year - birthdate.year - ((today.month, today.day) < (birthdate.month, birthdate.day))

def calculate_bmi(weight_kg, height_cm):
    if height_cm <= 0:
        return 0
    height_m = height_cm / 100.0
    return weight_kg / (height_m ** 2)

def get_bmi_category(bmi):
    if bmi < 18.5: return "Underweight"
    elif 18.5 <= bmi < 24.9: return "Normal"
    elif 25 <= bmi < 29.9: return "Overweight"
    else: return "Obese"

# Apply basic Streamlit config
st.set_page_config(page_title="AI Food & Health Coach", page_icon="🥗", layout="centered")
st.title("🥗 AI Personalized Food & Health Coach")

def login_signup_page():
    st.subheader("Login / Signup Portal")
    
    # Simple tabs via radio buttons
    auth_mode = st.radio("Choose action:", ["Login", "Signup"], horizontal=True)
    st.divider()
    
    username = st.text_input("Username")
    password = st.text_input("Password", type="password")
    
    if auth_mode == "Signup":
        st.write("### Personal Details")
        birthdate = st.date_input("Birthdate", min_value=date(1900, 1, 1), max_value=date.today())
        
        col1, col2 = st.columns(2)
        with col1:
            height = st.number_input("Height (cm)", min_value=50.0, max_value=300.0, value=170.0)
        with col2:
            weight = st.number_input("Weight (kg)", min_value=10.0, max_value=300.0, value=70.0)
        
        if st.button("Create Account"):
            if not username.strip() or not password.strip():
                st.error("Please enter both a valid username and password.")
            else:
                conn = get_db_connection()
                c = conn.cursor()
                
                # Enforce limit of 5 users for demo purposes
                c.execute("SELECT COUNT(*) as count FROM users")
                user_count = c.fetchone()['count']
                
                if user_count >= 5:
                    st.error("Signup limit reached: Maximum of 5 users allowed for this demo.")
                else:
                    try:
                        c.execute('''
                            INSERT INTO users (username, password, birthdate, height, weight)
                            VALUES (?, ?, ?, ?, ?)
                        ''', (username.strip(), hash_password(password), birthdate.strftime('%Y-%m-%d'), height, weight))
                        conn.commit()
                        
                        # Auto-login the new user
                        c.execute("SELECT id FROM users WHERE username = ?", (username.strip(),))
                        new_user = c.fetchone()
                        
                        st.session_state['logged_in'] = True
                        st.session_state['user_id'] = new_user['id']
                        st.session_state['username'] = username.strip()
                        
                        st.success("Signup successful! Redirecting to dashboard...")
                        st.rerun()
                    except sqlite3.IntegrityError:
                        st.error("Username already exists! Please choose a different one.")
                conn.close()

    elif auth_mode == "Login":
        if st.button("Login"):
            if not username.strip() or not password.strip():
                st.error("Please enter both username and password.")
            else:
                conn = get_db_connection()
                c = conn.cursor()
                c.execute("SELECT * FROM users WHERE username = ?", (username.strip(),))
                user = c.fetchone()
                conn.close()
                
                if user and check_password(password, user['password']):
                    st.session_state['logged_in'] = True
                    st.session_state['user_id'] = user['id']
                    st.session_state['username'] = user['username']
                    st.rerun()
                else:
                    st.error("Invalid username or password.")

def dashboard_page():
    st.sidebar.title(f"Welcome, {st.session_state['username']}!")
    if st.sidebar.button("Logout"):
        st.session_state['logged_in'] = False
        st.session_state['user_id'] = None
        st.session_state['username'] = None
        st.rerun()
        
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE id = ?", (st.session_state['user_id'],))
    user = c.fetchone()
    
    # Calculate health metrics
    age = calculate_age(user['birthdate'])
    bmi = calculate_bmi(user['weight'], user['height'])
    bmi_category = get_bmi_category(bmi)
    
    # Display Profile Card
    st.header("👤 Your Profile")
    col1, col2, col3 = st.columns(3)
    col1.metric("Current Age", f"{age} years")
    col2.metric("Your BMI", f"{bmi:.1f}")
    
    # Apply some logic to color-code or adjust category view
    col3.metric("BMI Category", bmi_category)
    
    st.divider()
    
    # Meal Logger Form
    st.header("📝 Log Your Meal")
    with st.form("food_log_form", clear_on_submit=True):
        food_item = st.text_area("What did you eat?", placeholder="E.g., 2 scrambled eggs, whole wheat toast, and black coffee")
        
        col_m1, col_m2 = st.columns(2)
        with col_m1:
            meal_type = st.selectbox("Time of Day", ["Breakfast", "Lunch", "Dinner", "Snack"])
        with col_m2:
            mood_goal = st.selectbox("Your Mindset/Goal", ["Weight Loss", "Energy", "Focus", "General Health"])
            
        submitted = st.form_submit_button("Save Food Log")
        
        if submitted:
            if not food_item.strip():
                st.error("Oops! Food item description cannot be empty.")
            else:
                c.execute('''
                    INSERT INTO food_logs (user_id, date, food_item, meal_type, mood_goal)
                    VALUES (?, ?, ?, ?, ?)
                ''', (st.session_state['user_id'], datetime.now().strftime('%Y-%m-%d %H:%M:%S'), food_item, meal_type, mood_goal))
                conn.commit()
                st.success(f"Successfully logged your {meal_type.lower()}!")
                
    st.divider()
    
    # Previous Logs View
    st.header("📋 Your Recent Logs")
    
    logs_df = pd.read_sql_query(
        "SELECT date as 'Date Logged', meal_type as 'Meal Time', food_item as 'Food Consumed', mood_goal as 'Goal Mode' FROM food_logs WHERE user_id = ? ORDER BY date DESC",
        conn, params=(st.session_state['user_id'],)
    )
    
    if logs_df.empty:
        st.info("You haven't logged any food yet. Start logging above!")
    else:
        st.dataframe(logs_df, use_container_width=True, hide_index=True)
        
    conn.close()

# Router
if st.session_state['logged_in']:
    dashboard_page()
else:
    login_signup_page()
