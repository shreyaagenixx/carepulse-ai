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

# --- AI Helper Functions ---
def execute_ai_analysis(food, goal):
    food_lower = food.lower()
    unhealthy_keywords = ['pizza', 'burger', 'fries', 'soda', 'cake', 'candy', 'chips', 'chocolate']
    is_unhealthy = any(kw in food_lower for kw in unhealthy_keywords)
    
    if is_unhealthy:
        health_level = "🔴 Unhealthy"
        if goal == "Weight Loss":
            next_meal = "Grilled paneer salad or Light soup"
            portion = "Small serving"
            alternative = "Whole wheat sandwich or Lettuce wrap"
        else:
            next_meal = "Balanced meal with lean protein"
            portion = "Moderate serving"
            alternative = "Baked or grilled options instead of fried"
    else:
        health_level = "🟢 Healthy"
        next_meal = "Keep it up! A balanced meal next."
        portion = "Standard serving"
        alternative = "Already a good choice!"
        
    return health_level, next_meal, portion, alternative

def get_mood_rec(mood):
    recs = {
        "😴 Tired": ("Complex carbs and iron (e.g., spinach, lentils, oats)", "Drink a glass of water right now!"),
        "😰 Stressed": ("Magnesium-rich foods (e.g., dark chocolate, almonds)", "Take a deep breath and sip herbal tea."),
        "⚡ Energetic": ("Protein snack to maintain energy (e.g., Greek yogurt)", "Keep hydrating to sustain momentum!"),
        "😋 Hungry": ("Fiber-rich snack (e.g., apple with peanut butter, carrots)", "Drink water first—thirst often mimics hunger!")
    }
    return recs.get(mood, ("Healthy snack", "Drink water"))

def dashboard_page():
    # Background color styling minimalism
    st.markdown("""
        <style>
        .stApp {
            background-color: #f9fbff;
        }
        </style>
    """, unsafe_allow_html=True)

    # 1. HEADER SECTION
    col_head1, col_head2 = st.columns([5, 1])
    with col_head1:
        st.title("🤖 AI Food & Health Coach")
        st.write(f"**Welcome back, {st.session_state['username']}!**")
    with col_head2:
        st.write("")
        if st.button("🚪 Logout"):
            st.session_state['logged_in'] = False
            st.session_state['user_id'] = None
            st.session_state['username'] = None
            st.rerun()

    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE id = ?", (st.session_state['user_id'],))
    user = c.fetchone()
    
    age = calculate_age(user['birthdate'])
    bmi = calculate_bmi(user['weight'], user['height'])
    bmi_category = get_bmi_category(bmi)
    
    st.divider()

    # 2. HEALTH OVERVIEW CARD & 3. DAILY HEALTH SCORE
    st.subheader("📊 Health Overview")
    with st.container():
        c1, c2, c3 = st.columns(3)
        c1.metric("👤 Age", f"{age} yrs")
        c2.metric("📏 Height / Weight", f"{user['height']} cm / {user['weight']} kg")
        
        badge_color = "normal" if bmi_category == "Normal" else "inverse"
        c3.metric("⚖️ BMI", f"{bmi:.1f}", bmi_category, delta_color=badge_color)

        logs_df = pd.read_sql_query(
            "SELECT date as 'Date Logged', meal_type as 'Meal Time', food_item as 'Food Consumed', mood_goal as 'Goal Mode' FROM food_logs WHERE user_id = ? ORDER BY date DESC",
            conn, params=(st.session_state['user_id'],)
        )
        
        score = 0
        if bmi_category == "Normal": score += 30
        if not logs_df.empty: 
            score += 20
            score += 20 # Goal alignment
            
        healthy_kws = ['salad', 'fruit', 'vegetable', 'dal', 'roti', 'chicken', 'fish', 'nuts', 'water', 'veg']
        all_food = " ".join(logs_df['Food Consumed'].tolist()).lower() if not logs_df.empty else ""
        if any(kw in all_food for kw in healthy_kws): score += 30
        score = min(score, 100)
        
        st.write("")
        st.write(f"**Your Health Score: {score}/100**")
        st.progress(score / 100.0)

    st.divider()
    
    # 4. FOOD LOGGING SECTION & 5. AI NUTRITION ASSISTANT
    st.subheader("🍽️ Log & Analyze Your Meal")
    with st.container():
        food_item = st.text_area("What did you eat today?", placeholder="E.g., 2 slices of pizza and a soda")
        f_col1, f_col2 = st.columns(2)
        with f_col1:
            goal = st.selectbox("Your Goal", ["Weight Loss", "Energy", "Focus", "Muscle Gain", "General Health"])
        with f_col2:
            meal_time = st.selectbox("Time of Day", ["Breakfast", "Lunch", "Dinner", "Snack"])
            
        if st.button("✨ Analyze Meal"):
            if not food_item.strip():
                st.error("Please enter what you ate!")
            else:
                c.execute('''
                    INSERT INTO food_logs (user_id, date, food_item, meal_type, mood_goal)
                    VALUES (?, ?, ?, ?, ?)
                ''', (st.session_state['user_id'], datetime.now().strftime('%Y-%m-%d %H:%M:%S'), food_item, meal_time, goal))
                conn.commit()
                
                # Fetch updated logs
                logs_df = pd.read_sql_query(
                    "SELECT date as 'Date Logged', meal_type as 'Meal Time', food_item as 'Food Consumed', mood_goal as 'Goal Mode' FROM food_logs WHERE user_id = ? ORDER BY date DESC",
                    conn, params=(st.session_state['user_id'],)
                )

                h_level, n_meal, portion, alternative = execute_ai_analysis(food_item, goal)
                
                st.markdown("#### 🤖 AI Nutrition Assistant Analysis")
                with st.container(border=True):
                    al_col1, al_col2 = st.columns(2)
                    al_col1.write(f"**Healthiness:** {h_level}")
                    al_col1.write(f"**Portion:** {portion}")
                    al_col2.write(f"**Next meal:** {n_meal}")
                    al_col2.write(f"**Alternative:** {alternative}")

    st.divider()

    # 6. MOOD-BASED RECOMMENDATION
    st.subheader("🧠 How are you feeling right now?")
    m1, m2, m3, m4 = st.columns(4)
    mood = None
    if m1.button("😴 Tired"): mood = "😴 Tired"
    if m2.button("😰 Stressed"): mood = "😰 Stressed"
    if m3.button("⚡ Energetic"): mood = "⚡ Energetic"
    if m4.button("😋 Hungry"): mood = "😋 Hungry"
    
    if mood:
        rec_food, hydration = get_mood_rec(mood)
        st.info(f"**Based on feeling {mood[2:]}:**\n- **Recommended:** {rec_food}\n- **Reminder:** {hydration}")
        
    st.divider()
    
    # 7. NEXT MEAL PREDICTOR
    st.subheader("🔮 Next Meal Predictor")
    if not logs_df.empty:
        last_log = logs_df.iloc[0]
        st.write(f"Since your last logged meal was **{last_log['Meal Time']}** for **{last_log['Goal Mode']}**:")
        if last_log['Meal Time'] == "Breakfast":
            st.success("Recommended Next Meal: A balanced lunch with lean protein and veggies.")
        elif last_log['Meal Time'] == "Lunch":
            st.success("Recommended Next Meal: A light dinner or a healthy afternoon snack.")
        elif last_log['Meal Time'] == "Dinner":
            st.success("Recommended Next Meal: A healthy morning breakfast to start your day right.")
        else:
            st.success("Recommended Next Meal: Your next main scheduled meal!")
    else:
        st.write("Log a meal first to see predictions.")

    st.divider()
    
    # Previous Logs View
    st.subheader("📋 Your Recent Logs")
    if logs_df.empty:
        st.info("No food logged yet.")
    else:
        st.dataframe(logs_df, use_container_width=True, hide_index=True)
        
    conn.close()

# Router
if st.session_state['logged_in']:
    dashboard_page()
else:
    login_signup_page()
