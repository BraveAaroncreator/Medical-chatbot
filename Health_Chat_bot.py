import warnings
from difflib import get_close_matches
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler, LabelEncoder
import csv
import numpy as np
import pandas as pd
import random
import re
warnings.filterwarnings("ignore", category=DeprecationWarning)

# ------------------ Load Data ------------------
training = pd.read_csv('Data/Training.csv')
testing = pd.read_csv('Data/Testing.csv')

# Clean duplicate column names
training.columns = training.columns.str.replace(r"\.\d+$", "", regex=True)
testing.columns = testing.columns.str.replace(r"\.\d+$", "", regex=True)
training = training.loc[:, ~training.columns.duplicated()]
testing = testing.loc[:, ~testing.columns.duplicated()]

# Features and labels
cols = training.columns[:-1]
x = training[cols]
y = training['prognosis']

# Encode target
le = LabelEncoder()
y = le.fit_transform(y)

# ------------------ Scaling (optional for RF) ------------------
scaler = StandardScaler()
x_scaled = scaler.fit_transform(x)

# Train-test split
x_train, x_test, y_train, y_test = train_test_split(
    x_scaled, y, test_size=0.33, random_state=42)

# ------------------ Random Forest Model ------------------
model = RandomForestClassifier(
    n_estimators=300,
    max_depth=None,
    min_samples_split=2,
    random_state=42
)

model.fit(x_train, y_train)

# ------------------ Dictionaries ------------------
severityDictionary = {}
description_list = {}
precautionDictionary = {}
symptoms_dict = {symptom: idx for idx, symptom in enumerate(x)}


def getDescription():
    with open('MasterData/symptom_Description.csv') as csv_file:
        for row in csv.reader(csv_file):
            description_list[row[0]] = row[1]


def getSeverityDict():
    with open('MasterData/symptom_severity.csv') as csv_file:
        for row in csv.reader(csv_file):
            try:
                severityDictionary[row[0]] = int(row[1])
            except:
                pass


def getprecautionDict():
    with open('MasterData/symptom_precaution.csv') as csv_file:
        for row in csv.reader(csv_file):
            precautionDictionary[row[0]] = [row[1], row[2], row[3], row[4]]


# ------------------ Symptom Extractor ------------------
symptom_synonyms = {
    "stomach ache": "stomach_pain",
    "belly pain": "stomach_pain",
    "tummy pain": "stomach_pain",
    "loose motion": "diarrhea",
    "motions": "diarrhea",
    "high temperature": "fever",
    "temperature": "fever",
    "feaver": "fever",
    "coughing": "cough",
    "throat pain": "sore_throat",
    "cold": "cold",
    "breathing issue": "breathlessness",
    "shortness of breath": "breathlessness",
    "body ache": "muscle_pain",
}


def extract_symptoms(user_input, all_symptoms):
    extracted = []
    text = user_input.lower().replace("-", " ")

    # Synonyms
    for phrase, mapped in symptom_synonyms.items():
        if phrase in text:
            extracted.append(mapped)

    # Exact match
    for symptom in all_symptoms:
        if symptom.replace("_", " ") in text:
            extracted.append(symptom)

    # Close matches
    words = re.findall(r"\w+", text)
    for word in words:
        close = get_close_matches(
            word, [s.replace("_", " ") for s in all_symptoms], n=1, cutoff=0.8)
        if close:
            for sym in all_symptoms:
                if sym.replace("_", " ") == close[0]:
                    extracted.append(sym)

    return list(set(extracted))

# ------------------ Prediction ------------------


def predict_disease(symptoms_list):
    input_vector = np.zeros(len(symptoms_dict))
    for symptom in symptoms_list:
        if symptom in symptoms_dict:
            input_vector[symptoms_dict[symptom]] = 1

    # Scale input (still compatible)
    input_scaled = scaler.transform([input_vector])

    pred_proba = model.predict_proba(input_scaled)[0]
    pred_class = np.argmax(pred_proba)

    disease = le.inverse_transform([pred_class])[0]
    confidence = round(pred_proba[pred_class] * 100, 2)

    return disease, confidence, pred_proba


# ------------------ Empathy Quotes ------------------
quotes = [
    "🌸 Health is wealth, take care of yourself.",
    "💪 A healthy outside starts from the inside.",
    "☀️ Every day is a chance to get stronger and healthier.",
    "🌿 Take a deep breath, your health matters the most.",
    "🌺 Remember, self-care is not selfish."
]

# ------------------ Chatbot ------------------


def chatbot(user_name, user_age, user_gender):
    getSeverityDict()
    getDescription()
    getprecautionDict()

    print(f"🤖 Welcome back, {user_name}! Let's check on your health today.")
    print("Please answer a few quick questions so I can understand your condition better.\n")

    # Initial symptoms
    symptoms_input = input(
        "👉 Describe your symptoms (e.g., 'I have fever and stomach pain'): ").strip()

    symptoms_list = extract_symptoms(symptoms_input, cols)

    if not symptoms_list:
        print("\n❌ Sorry, I couldn't detect symptoms. Try describing more clearly.")
        return

    print(f"\n✅ Detected symptoms: {', '.join(symptoms_list)}")

    num_days = input("🕐 How many days have you had these symptoms?: ")
    severity_scale = input("📈 Severity (1–10)?: ")
    pre_exist = input("⚕️ Pre-existing conditions?: ").lower()
    lifestyle = input("💭 Lifestyle info?: ").lower()
    family = input("👨‍👩‍👧 Family history?: ").lower()

    # ---------------- Initial Prediction ----------------
    disease, confidence, proba = predict_disease(symptoms_list)

    print(
        f"\n🤔 Based on your symptoms, you may be showing signs of **{disease}**.")

    print("\nLet's refine this with a few more questions...\n")

    # Disease-specific questions
    disease_symptoms = list(
        training[training['prognosis'] == disease].iloc[0][:-1].index[
            training[training['prognosis'] == disease].iloc[0][:-1] == 1
        ]
    )

    random.shuffle(disease_symptoms)
    asked = 0
    max_questions = 12

    for sym in disease_symptoms:
        if sym not in symptoms_list and asked < max_questions:
            ans = input(
                f"👉 Do you also have **{sym.replace('_', ' ')}**? (yes/no): ").strip().lower()
            if ans == "yes":
                symptoms_list.append(sym)
            asked += 1

    # ---------------- Final Prediction ----------------
    disease, confidence, proba = predict_disease(symptoms_list)

    print("\n================== 🩺 HEALTH SUMMARY ==================")
    print(f"👤 {user_name} | Age: {user_age} | Gender: {user_gender}")
    print(f"🔍 Condition: **{disease}**")
    print(f"🎯 Confidence: {confidence}%")
    print(
        f"📖 About: {description_list.get(disease, 'No description available.')}")
    print("========================================================")

    if disease in precautionDictionary:
        print("\n🛡️ Recommended Precautions:")
        for i, prec in enumerate(precautionDictionary[disease], 1):
            print(f"{i}. {prec}")

    print("\n💬 " + random.choice(quotes))
    print(
        f"\n🤝 Thank you for chatting with me, {user_name}! Wishing you good health 🌿.")


# ------------------ Run ------------------
if __name__ == "__main__":
    chatbot("Aaron", 23, "Male")
