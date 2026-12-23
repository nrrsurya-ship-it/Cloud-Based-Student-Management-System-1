import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report
import joblib
import os

# Sample academic dataset
# This is illustrative training data, not actual college data.

data = {
    "attendance_percentage": [
        95, 90, 85, 80, 75, 70, 65, 60,
        55, 50, 98, 92, 88, 82, 78, 72,
        68, 62, 58, 45
    ],

    "internal_marks_percentage": [
        96, 90, 84, 80, 76, 70, 64, 56,
        50, 40, 98, 92, 86, 78, 72, 66,
        60, 52, 44, 36
    ],

    "final_marks": [
        92, 88, 85, 80, 76, 70, 65, 58,
        52, 45, 95, 90, 86, 79, 74, 68,
        62, 55, 48, 40
    ]
}

df = pd.DataFrame(data)


# Define performance categories
def get_performance(marks):

    if marks >= 75:
        return "Excellent"

    elif marks >= 60:
        return "Good"

    elif marks >= 50:
        return "Average"

    else:
        return "Needs Improvement"


df["performance"] = df["final_marks"].apply(get_performance)


# Input features
X = df[
    ["attendance_percentage", "internal_marks_percentage"]
]

# Target output
y = df["performance"]


# Split dataset
X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.25,
    random_state=42,
    stratify=y
)


# Create and train model
model = RandomForestClassifier(
    n_estimators=100,
    random_state=42
)

model.fit(X_train, y_train)


# Evaluate model
predictions = model.predict(X_test)

accuracy = accuracy_score(y_test, predictions)

print("Machine Learning Model Training Completed!")

print("Model Accuracy:", round(accuracy * 100, 2), "%")

print("\nClassification Report:")

print(
    classification_report(
        y_test,
        predictions,
        zero_division=0
    )
)


# Save model
model_path = os.path.join(
    os.path.dirname(__file__),
    "student_performance_model.pkl"
)

joblib.dump(model, model_path)

print("\nModel saved successfully!")
print("Location:", model_path)