import os
import random
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from werkzeug.security import generate_password_hash, check_password_hash

try:
    from flask_sqlalchemy import SQLAlchemy
except Exception:
    raise ImportError(
        "Install Flask-SQLAlchemy with: pip install Flask-SQLAlchemy")

# Chatbot imports (your existing module)
from Health_Chat_bot import (
    extract_symptoms, predict_disease, getDescription, getSeverityDict,
    getprecautionDict, description_list, precautionDictionary, cols, quotes, training
)

# ===== FLASK SETUP =====
app = Flask(__name__)
app.secret_key = "your_secret_key"

basedir = os.path.abspath(os.path.dirname(__file__))
instance_path = os.path.join(basedir, 'instance')
os.makedirs(instance_path, exist_ok=True)
db_path = os.path.join(instance_path, 'users.db')
app.config['SQLALCHEMY_DATABASE_URI'] = "sqlite:///" + \
    db_path.replace("\\", "/")
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# ===== DATABASE =====


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False)
    age = db.Column(db.Integer, nullable=False)
    gender = db.Column(db.String(10), nullable=False)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)


# ===== INIT CHATBOT DICTIONARIES =====
getDescription()
getSeverityDict()
getprecautionDict()

# ===== FIXED 10 FOLLOW-UP QUESTIONS (exact list you provided) =====
FIXED_FOLLOWUP_QUESTIONS = [
    "Where exactly does it hurt or are you experiencing symptoms?",
    "How long have you been experiencing these symptoms?",
    "How would you describe the sensation or pain?",
    "Does the pain or sensation spread to any other part of your body?",
    "On a scale of 1 to 10, how bad is the symptom or pain?",
    "Is the symptom constant or does it come and go?",
    "What makes the symptoms better or worse?",
    "Are you experiencing any other symptoms along with this one?",
    "Do you have any existing medical conditions or a family history of specific illnesses?",
    "Are you currently taking any medications or supplements?"
]

# ===== ROUTES =====


@app.route("/")
def home():
    if "user_id" in session:
        return redirect(url_for("chat"))
    return redirect(url_for("login"))

# ===== LOGIN =====


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]
        user = User.query.filter_by(username=username).first()
        if user and check_password_hash(user.password, password):
            # initialize session state
            session["user_id"] = user.id
            session["name"] = user.name
            session["age"] = user.age
            session["gender"] = user.gender
            session["username"] = user.username
            # list of dicts: {"bot":..., "user":..., "detected":...}
            session["chat_history"] = []
            session["symptoms_list"] = []
            session["followup_questions"] = []
            session["current_question"] = 0
            session["theme"] = session.get("theme", "light")
            return redirect(url_for("chat"))
        flash("❌ Invalid username or password", "danger")
        return redirect(url_for("login"))
    return render_template("login.html")

# ===== SIGNUP =====


@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        name = request.form["name"]
        age = request.form["age"]
        gender = request.form["gender"]
        username = request.form["username"]
        password = request.form["password"]

        if User.query.filter_by(username=username).first():
            flash("❌ Username already exists", "danger")
            return redirect(url_for("signup"))

        hashed_password = generate_password_hash(password)
        new_user = User(name=name, age=age, gender=gender,
                        username=username, password=hashed_password)
        db.session.add(new_user)
        db.session.commit()
        flash("✅ Account created! Please login.", "success")
        return redirect(url_for("login"))

    return render_template("signup.html")

# ===== CHAT PAGE =====


@app.route("/chat", methods=["GET"])
def chat():
    if "user_id" not in session:
        return redirect(url_for("login"))

    return render_template(
        "index.html",
        name=session.get("name"),
        age=session.get("age"),
        gender=session.get("gender"),
        username=session.get("username"),
        chat_history=session.get("chat_history", []),
        theme=session.get("theme", "light")
    )

# ===== UPDATE PERSONAL INFO =====


@app.route("/update-info", methods=["POST"])
def update_info():
    if "user_id" not in session:
        return jsonify({"status": "error", "message": "Not logged in"})
    data = request.get_json()
    user = User.query.get(session["user_id"])
    if not user:
        return jsonify({"status": "error", "message": "User not found"})

    user.name = data.get("name", user.name)
    user.age = data.get("age", user.age)
    user.gender = data.get("gender", user.gender)
    if data.get("username"):
        user.username = data["username"]
    if data.get("password"):
        if data["password"].strip():
            user.password = generate_password_hash(data["password"])
    db.session.commit()

    # update session
    session["name"] = user.name
    session["age"] = user.age
    session["gender"] = user.gender
    session["username"] = user.username
    return jsonify({"status": "success"})

# ===== SET THEME (persist in session) =====


@app.route("/set-theme", methods=["POST"])
def set_theme():
    if "user_id" not in session:
        session["theme"] = request.json.get("theme", "light")
        return jsonify({"status": "ok"})
    theme = request.json.get("theme", "light")
    session["theme"] = theme
    return jsonify({"status": "ok"})

# ===== RESET CHAT =====


@app.route("/reset", methods=["POST"])
def reset_chat():
    if "user_id" not in session:
        return redirect(url_for("login"))
    session["chat_history"] = []
    session["symptoms_list"] = []
    session["followup_questions"] = []
    session["current_question"] = 0
    return jsonify({"status": "ok"})

# ===== PREDICTION & FOLLOW-UP FLOW =====


@app.route("/predict", methods=["POST"])
def predict():
    if "user_id" not in session:
        return redirect(url_for("login"))

    user_input = request.form.get("symptoms", "").strip()
    if not user_input:
        return redirect(url_for("chat"))

    chat_history = session.get("chat_history", [])
    symptoms_list = session.get("symptoms_list", [])

    # Add user's message to history
    chat_history.append({"user": user_input})

    # Extract symptom keywords
    new_symptoms = extract_symptoms(user_input, cols)
    if new_symptoms:
        detected_str = ", ".join(new_symptoms)
        chat_history[-1]["detected"] = detected_str
        for s in new_symptoms:
            if s not in symptoms_list:
                symptoms_list.append(s)

    # Initialize follow-up questions if not yet
    if not session.get("followup_questions"):
        session["followup_questions"] = FIXED_FOLLOWUP_QUESTIONS.copy()
        session["current_question"] = 0

    current_q_idx = session.get("current_question", 0)

    if current_q_idx < len(session["followup_questions"]):
        next_question = session["followup_questions"][current_q_idx]
        session["current_question"] = current_q_idx + 1
        chat_history.append({"bot": next_question})
        session["chat_history"] = chat_history
        session["symptoms_list"] = symptoms_list
        return render_template(
            "index.html",
            name=session.get("name"),
            age=session.get("age"),
            gender=session.get("gender"),
            username=session.get("username"),
            chat_history=chat_history,
            theme=session.get("theme", "light")
        )

    # ===== FINAL PREDICTION =====
    final_disease, confidence, _ = predict_disease(symptoms_list)
    desc = description_list.get(final_disease, "No description available.")
    precs = precautionDictionary.get(final_disease, [])
    quote = random.choice(quotes)

    chat_history.append(
        {"bot": f"✅ Final Prediction: {final_disease} ({confidence}%)"})
    chat_history.append({"bot": f"About: {desc}"})
    if precs:
        chat_history.append({"bot": "🛡️ Suggested Precautions:"})
        for p in precs:
            chat_history.append({"bot": f"- {p}"})
    chat_history.append({"bot": f"💡 {quote}"})

    # ✅ Append medical disclaimer
    disclaimer_text = (
        "⚠️ Medical Disclaimer:\n"
        " This prediction does not replace a doctor "
        "Please visit a hospital for proper diagnosis."

    )
    chat_history.append({"bot": disclaimer_text})

    # Clear follow-up session state
    session["chat_history"] = chat_history
    session.pop("followup_questions", None)
    session.pop("current_question", None)
    session.pop("symptoms_list", None)

    # ✅ RETURN must be inside the function
    return render_template(
        "index.html",
        name=session.get("name"),
        age=session.get("age"),
        gender=session.get("gender"),
        username=session.get("username"),
        chat_history=chat_history,
        theme=session.get("theme", "light")
    )


# ===== LOGOUT =====


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# ===== INIT DB =====
with app.app_context():
    db.create_all()

if __name__ == "__main__":
    app.run(debug=True)
