import joblib
import pandas as pd
import os

# Load the trained model
model_path = os.path.join(
    os.path.dirname(__file__),
    "student_performance_model.pkl"
)

model = joblib.load(model_path)


def predict_student_performance(attendance, internal_marks):

    student_data = pd.DataFrame(
        [[attendance, internal_marks]],
        columns=[
            "attendance_percentage",
            "internal_marks_percentage"
        ]
    )

    prediction = model.predict(student_data)

    return prediction[0]