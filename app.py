
 
import os
import uuid
import time
import cloudinary
import cloudinary.uploader
import cloudinary.utils
 
from flask import Flask, render_template, request, session, redirect, url_for, send_file
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename
from mysql.connector import Error
from config import get_db_connection
from ml_model.recommendations import generate_subject_recommendations
from ml_model.predict_performance import predict_student_performance
from io import BytesIO
 
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch

print("Cloud Name loaded:", bool(os.getenv("CLOUDINARY_CLOUD_NAME")), flush=True)
print("API Key loaded:", bool(os.getenv("CLOUDINARY_API_KEY")), flush=True)
print("API Secret loaded:", bool(os.getenv("CLOUDINARY_API_SECRET")), flush=True)
 
# ---------------- CLOUDINARY CONFIGURATION ----------------

cloudinary.config(
    cloud_name=os.getenv("CLOUDINARY_CLOUD_NAME"),
    api_key=os.getenv("CLOUDINARY_API_KEY"),
    api_secret=os.getenv("CLOUDINARY_API_SECRET"),
    secure=True
)

app = Flask(__name__)

app.secret_key = os.getenv("SECRET_KEY")
 
 
# ---------------- HOME PAGE ----------------
 
@app.route("/")
def home():
    return render_template("index.html")
 
 
# ---------------- LOGIN PAGE ----------------
 
@app.route('/login', methods=['GET', 'POST'])
def login():
 
    if request.method == 'POST':
        print("LOGIN REQUEST RECEIVED", flush=True)
 
        username = request.form['username'].strip()
        password = request.form['password']
 
        connection = None
        cursor = None
 
        try:
            connection = get_db_connection()
            cursor = connection.cursor()
 
            cursor.execute(
                """SELECT username, password_hash, role, student_id
                   FROM users
                   WHERE username = %s""",
                (username,)
            )
 
            user = cursor.fetchone()
 
            print("LOGIN USERNAME:", repr(username))
            print("USER FOUND:", user is not None)
 
            if user:
 
                password_match = check_password_hash(
                    user[1], password
                )
 
                print("PASSWORD MATCH:", password_match)
                print("USER ROLE:", user[2])
 
                if password_match:
 
                    session.clear()
 
                    session['username'] = user[0]
                    session['role'] = user[2]
 
                    # STUDENT LOGIN
                    if user[2] == 'student':
 
                        session['student_id'] = user[3]
 
                        return redirect(
                            url_for('student_dashboard')
                        )
 
                    # FACULTY LOGIN
                    elif user[2] == 'faculty':
 
                        session['student_id'] = None
 
                        return redirect(
                            url_for('faculty_dashboard')
                        )
 
                    # ADMIN LOGIN
                    elif user[2] == 'admin':
 
                        session['student_id'] = None
 
                        return redirect(
                            url_for('admin_dashboard')
                        )
 
            return render_template(
                'login.html',
                message="Invalid Username or Password!"
            )
 
        except Error as e:
 
            print("Login Error:", e)
 
            return render_template(
                'login.html',
                message="Something went wrong. Please try again."
            )
 
        finally:
 
            if cursor:
                cursor.close()
 
            if connection:
                connection.close()
 
    return render_template('login.html')
 
 
 
 
# ---------------- STUDENT DASHBOARD ----------------
 
@app.route('/student_dashboard')
def student_dashboard():
 
    if 'username' not in session:
        return redirect(url_for('login'))
 
    connection = None
    cursor = None
 
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
 
        cursor.execute(
            """SELECT register_number, student_name, email,
                      department, academic_year, semester
               FROM students
               WHERE student_id = %s""",
            (session['student_id'],)
        )
 
        student = cursor.fetchone()
 
        if student is None:
            return "Student details not found!"
 
        return render_template(
            'student_dashboard.html',
            username=student[1],
            student=student
        )
 
    except Error as e:
 
        print("Dashboard Error:", e)
        return "Unable to load student dashboard!"
 
    finally:
 
        if cursor:
            cursor.close()
 
        if connection:
            connection.close()
 
# ---------------- REGISTRATION PAGE ----------------
 
@app.route('/register', methods=['GET', 'POST'])
def register():
 
    if request.method == 'POST':
 
        register_number = request.form['register_number'].strip()
        student_name = request.form['student_name'].strip()
        email = request.form['email'].strip()
        department = request.form['department']
        academic_year = request.form['academic_year']
        semester = request.form['semester']
 
        password = request.form['password']
        confirm_password = request.form['confirm_password']
 
        if password != confirm_password:
 
            return render_template(
                'register.html',
                message="Passwords do not match!"
            )
 
        hashed_password = generate_password_hash(password)
 
        connection = None
        cursor = None
 
        try:
            connection = get_db_connection()
            cursor = connection.cursor()
 
            # CHECK EXISTING STUDENT
 
            cursor.execute(
                """SELECT student_id FROM students
                   WHERE register_number = %s OR email = %s""",
                (register_number, email)
            )
 
            if cursor.fetchone():
 
                return render_template(
                    'register.html',
                    message="Register number or email already exists!"
                )
 
            # INSERT STUDENT DETAILS
 
            cursor.execute(
                """INSERT INTO students
                (register_number, student_name, email,
                 department, academic_year, semester)
                VALUES (%s, %s, %s, %s, %s, %s)""",
 
                (
                    register_number,
                    student_name,
                    email,
                    department,
                    academic_year,
                    semester
                )
            )
 
            student_id = cursor.lastrowid
 
            # INSERT LOGIN DETAILS
 
            cursor.execute(
                """INSERT INTO users
                (username, password_hash, role, student_id)
                VALUES (%s, %s, %s, %s)""",
 
                (
                    register_number,
                    hashed_password,
                    'student',
                    student_id
                )
            )
 
            connection.commit()
 
            return render_template(
                'register.html',
                message="Registration successful! You can now login."
            )
 
        except Error as e:
 
            if connection:
                connection.rollback()
 
            print("Database Error:", e)
 
            return render_template(
                'register.html',
                message="Registration failed. Please try again."
            )
 
        finally:
 
            if cursor:
                cursor.close()
 
            if connection:
                connection.close()
 
    return render_template('register.html')
 
# ---------------- ATTENDANCE PAGE ----------------
 
@app.route('/attendance')
def attendance():
 
    if 'username' not in session:
        return redirect(url_for('login'))
 
    connection = None
    cursor = None
 
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
 
        cursor.execute(
            """SELECT month, year, total_working_days,
                      days_present, attendance_percentage
               FROM attendance
               WHERE student_id = %s
               ORDER BY year DESC, month DESC""",
            (session['student_id'],)
        )
 
        attendance_records = cursor.fetchall()
 
        return render_template(
            'attendance.html',
            username=session['username'],
            attendance=attendance_records
        )
 
    except Error as e:
        print("Attendance Error:", e)
        return "Unable to load attendance!"
 
    finally:
        if cursor:
            cursor.close()
 
        if connection:
            connection.close()
 
# ---------------- MARKS PAGE ----------------
 
@app.route('/marks')
def marks():
 
    if 'username' not in session:
        return redirect(url_for('login'))
 
    connection = None
    cursor = None
 
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
 
        cursor.execute(
            """SELECT s.subject_name,
                      s.semester,
                      m.assessment_name,
                      m.marks_obtained,
                      m.max_marks,
                      (m.marks_obtained / m.max_marks) * 100,
                      m.assessment_date
 
               FROM marks m
 
               JOIN subjects s
               ON m.subject_id = s.subject_id
 
               WHERE m.student_id = %s
 
               ORDER BY s.semester, s.subject_name""",
 
            (session['student_id'],)
        )
 
        marks_records = cursor.fetchall()
 
        return render_template(
            'marks.html',
            username=session['username'],
            marks=marks_records
        )
 
    except Error as e:
 
        print("Marks Error:", e)
        return "Unable to load marks!"
 
    finally:
 
        if cursor:
            cursor.close()
 
        if connection:
            connection.close()
 
 
@app.route('/performance')
def performance():
 
    if 'username' not in session:
        return redirect(url_for('login'))
 
    connection = None
    cursor = None
 
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
 
        student_id = session['student_id']
 
        # Calculate overall performance
        cursor.execute("""
            SELECT
                COUNT(DISTINCT subject_id),
                COALESCE(SUM(marks_obtained), 0),
                COALESCE(SUM(max_marks), 0)
            FROM marks
            WHERE student_id = %s
        """, (student_id,))
 
        result = cursor.fetchone()
 
        total_subjects = result[0]
        total_marks = float(result[1])
        maximum_marks = float(result[2])
 
        # Fetch subject-wise marks
        cursor.execute("""
            SELECT
                s.subject_name,
                SUM(m.marks_obtained),
                SUM(m.max_marks)
            FROM marks m
            JOIN subjects s
            ON m.subject_id = s.subject_id
            WHERE m.student_id = %s
            GROUP BY s.subject_id, s.subject_name
            ORDER BY s.subject_name
        """, (student_id,))
 
        subject_records = cursor.fetchall()
 
        subject_names = [row[0] for row in subject_records]
        subject_marks = [float(row[1]) for row in subject_records]
        subject_max_marks = [float(row[2]) for row in subject_records]
 
        # Calculate subject-wise percentages
        subject_performance = []
 
        for row in subject_records:
 
            subject_name = row[0]
            obtained = float(row[1])
            maximum = float(row[2])
 
            if maximum > 0:
                subject_percentage = (obtained / maximum) * 100
            else:
                subject_percentage = 0
 
            subject_performance.append(
                (subject_name, subject_percentage)
            )
 
        # Generate personalized recommendations
        recommendations = generate_subject_recommendations(
            subject_performance
        )
 
        # Calculate grade distribution
        cursor.execute("""
            SELECT grade, COUNT(*)
            FROM (
                SELECT
                    student_id,
                    CASE
                        WHEN SUM(marks_obtained) / SUM(max_marks) * 100 >= 90 THEN 'A+'
                        WHEN SUM(marks_obtained) / SUM(max_marks) * 100 >= 80 THEN 'A'
                        WHEN SUM(marks_obtained) / SUM(max_marks) * 100 >= 70 THEN 'B'
                        WHEN SUM(marks_obtained) / SUM(max_marks) * 100 >= 60 THEN 'C'
                        WHEN SUM(marks_obtained) / SUM(max_marks) * 100 >= 50 THEN 'D'
                        ELSE 'F'
                    END AS grade
                FROM marks
                GROUP BY student_id
                HAVING SUM(max_marks) > 0
            ) AS student_grades
            GROUP BY grade
        """)
 
        grade_records = cursor.fetchall()
 
        grade_labels = [row[0] for row in grade_records]
        grade_counts = [int(row[1]) for row in grade_records]
 
        # Calculate overall percentage
        if maximum_marks > 0:
            percentage = (total_marks / maximum_marks) * 100
        else:
            percentage = 0
 
        # Calculate grade
        if percentage >= 90:
            grade = "A+"
        elif percentage >= 80:
            grade = "A"
        elif percentage >= 70:
            grade = "B"
        elif percentage >= 60:
            grade = "C"
        elif percentage >= 50:
            grade = "D"
        else:
            grade = "F"
 
        # Fetch attendance percentage
        cursor.execute("""
            SELECT COALESCE(AVG(attendance_percentage), 0)
            FROM attendance
            WHERE student_id = %s
        """, (student_id,))
 
        attendance_result = cursor.fetchone()
        attendance_percentage = float(attendance_result[0])
 
        # Machine Learning Prediction
        predicted_performance = None
 
        if maximum_marks > 0:
            predicted_performance = predict_student_performance(
                attendance_percentage,
                percentage
            )
 
            predicted_performance = str(predicted_performance)
 
        return render_template(
            'performance.html',
            username=session['username'],
            total_subjects=total_subjects,
            total_marks=total_marks,
            maximum_marks=maximum_marks,
            percentage=round(percentage, 2),
            grade=grade,
            attendance_percentage=round(attendance_percentage, 2),
            predicted_performance=predicted_performance,
            subject_names=subject_names,
            subject_marks=subject_marks,
            subject_max_marks=subject_max_marks,
            grade_labels=grade_labels,
            grade_counts=grade_counts,
            recommendations=recommendations
        )
 
    except Error as e:
        print("Performance Error:", e)
        return "Unable to load performance!"
 
    except Exception as e:
        print("ML Prediction Error:", e)
        return "Unable to generate performance prediction!"
 
    finally:
        if cursor:
            cursor.close()
 
        if connection:
            connection.close()
 
 
 
# ---------------- FACULTY DASHBOARD ----------------
 
@app.route('/faculty_dashboard')
def faculty_dashboard():
 
    if 'username' not in session or session.get('role') != 'faculty':
        return redirect(url_for('login'))
 
    connection = None
    cursor = None
 
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
 
        cursor.execute("""
            SELECT student_id, register_number, student_name,
                   email, department, academic_year, semester
            FROM students
            ORDER BY student_name
        """)
 
        students = cursor.fetchall()
 
        return render_template(
            'faculty_dashboard.html',
            username=session['username'],
            students=students
        )
 
    except Error as e:
        print("Faculty Dashboard Error:", e)
        return "Unable to load faculty dashboard!"
 
    finally:
        if cursor:
            cursor.close()
 
        if connection:
            connection.close()
 
# ---------------- ADD STUDENT MARKS ----------------
 
@app.route('/add_marks', methods=['GET', 'POST'])
def add_marks():
 
    if 'username' not in session or session.get('role') != 'faculty':
        return redirect(url_for('login'))
 
    connection = None
    cursor = None
    message = ""
 
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
 
        # Get student details
        cursor.execute("""
            SELECT student_id, register_number, student_name
            FROM students
            ORDER BY student_name
        """)
        students = cursor.fetchall()
 
        # Get subject details
        cursor.execute("""
            SELECT subject_id, subject_code, subject_name
            FROM subjects
            ORDER BY subject_name
        """)
        subjects = cursor.fetchall()
 
        if request.method == 'POST':
 
            student_id = request.form['student_id']
            subject_id = request.form['subject_id']
            assessment_name = request.form['assessment_name']
            marks_obtained = float(request.form['marks_obtained'])
            max_marks = float(request.form['max_marks'])
            assessment_date = request.form['assessment_date']
 
            if max_marks <= 0:
                message = "Maximum marks must be greater than zero."
 
            elif marks_obtained < 0 or marks_obtained > max_marks:
                message = "Obtained marks must be between 0 and maximum marks."
 
            else:
                cursor.execute("""
                    INSERT INTO marks
                    (student_id, subject_id, assessment_name,
                     marks_obtained, max_marks, assessment_date)
                    VALUES (%s, %s, %s, %s, %s, %s)
                """, (
                    student_id,
                    subject_id,
                    assessment_name,
                    marks_obtained,
                    max_marks,
                    assessment_date
                ))
 
                connection.commit()
                message = "Student marks saved successfully!"
 
        return render_template(
            'add_marks.html',
            students=students,
            subjects=subjects,
            message=message
        )
 
    except (Error, ValueError) as e:
        print("Add Marks Error:", e)
        return "Unable to save student marks. Please check the entered details."
 
    finally:
        if cursor:
            cursor.close()
 
        if connection:
            connection.close()
 
@app.route('/update_marks', methods=['GET', 'POST'])
def update_marks():
 
    if 'username' not in session or session.get('role') != 'faculty':
        return redirect(url_for('login'))
 
    connection = None
    cursor = None
    message = ""
 
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
 
        if request.method == 'POST':
 
            mark_id = request.form['mark_id']
            marks_obtained = float(request.form['marks_obtained'])
 
            cursor.execute("""
                SELECT max_marks
                FROM marks
                WHERE mark_id = %s
            """, (mark_id,))
 
            result = cursor.fetchone()
 
            if result is None:
                message = "Marks record not found."
 
            else:
                max_marks = float(result[0])
 
                if marks_obtained < 0 or marks_obtained > max_marks:
                    message = "Invalid marks. Check maximum marks."
 
                else:
                    cursor.execute("""
                        UPDATE marks
                        SET marks_obtained = %s
                        WHERE mark_id = %s
                    """, (marks_obtained, mark_id))
 
                    connection.commit()
                    message = "Student marks updated successfully!"
 
        cursor.execute("""
            SELECT
                m.mark_id,
                s.register_number,
                s.student_name,
                sub.subject_name,
                m.assessment_name,
                m.marks_obtained,
                m.max_marks,
                m.assessment_date
            FROM marks m
            JOIN students s ON m.student_id = s.student_id
            JOIN subjects sub ON m.subject_id = sub.subject_id
            ORDER BY s.student_name, sub.subject_name
        """)
 
        marks = cursor.fetchall()
 
        return render_template(
            'update_marks.html',
            marks=marks,
            message=message
        )
 
    except (Error, ValueError) as e:
        print("Update Marks Error:", e)
        return "Unable to update marks. Please check the database."
 
    finally:
        if cursor:
            cursor.close()
 
        if connection:
            connection.close()
 
@app.route('/faculty_attendance', methods=['GET', 'POST'])
def faculty_attendance():
 
    if 'username' not in session or session.get('role') != 'faculty':
        return redirect(url_for('login'))
 
    connection = None
    cursor = None
    message = ""
 
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
 
        # Get registered students
        cursor.execute("""
            SELECT student_id, register_number, student_name
            FROM students
            ORDER BY student_name
        """)
 
        students = cursor.fetchall()
 
        if request.method == 'POST':
 
            student_id = int(request.form['student_id'])
            month = int(request.form['month'])
            year = int(request.form['year'])
            total_working_days = int(request.form['total_working_days'])
            days_present = int(request.form['days_present'])
 
            if total_working_days <= 0:
                message = "Total working days must be greater than zero."
 
            elif days_present < 0 or days_present > total_working_days:
                message = "Invalid days present. Please check the values."
 
            else:
 
                attendance_percentage = (
                    days_present / total_working_days
                ) * 100
 
                cursor.execute("""
                    INSERT INTO attendance
                    (student_id, month, year, total_working_days,
                     days_present, attendance_percentage)
                    VALUES (%s, %s, %s, %s, %s, %s)
 
                    ON DUPLICATE KEY UPDATE
                    total_working_days = VALUES(total_working_days),
                    days_present = VALUES(days_present),
                    attendance_percentage = VALUES(attendance_percentage)
                """, (
                    student_id,
                    month,
                    year,
                    total_working_days,
                    days_present,
                    attendance_percentage
                ))
 
                connection.commit()
                message = f"Student attendance saved successfully! Attendance Percentage: {attendance_percentage:.2f}%"
 
        return render_template(
            'faculty_attendance.html',
            students=students,
            message=message
        )
 
    except (Error, ValueError) as e:
        print("Faculty Attendance Error:", e)
        return "Unable to save attendance. Please check the entered details."
 
    finally:
        if cursor:
            cursor.close()
 
        if connection:
            connection.close()
 
@app.route('/attendance_records')
def attendance_records():
 
    if 'username' not in session or session.get('role') != 'faculty':
        return redirect(url_for('login'))
 
    connection = None
    cursor = None
 
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
 
        cursor.execute("""
            SELECT
                s.register_number,
                s.student_name,
                a.month,
                a.year,
                a.total_working_days,
                a.days_present,
                a.attendance_percentage
            FROM attendance a
            JOIN students s ON a.student_id = s.student_id
            ORDER BY a.year DESC, a.month DESC, s.student_name
        """)
 
        attendance_records = cursor.fetchall()
 
        return render_template(
            'attendance_records.html',
            attendance_records=attendance_records
        )
 
    except Error as e:
        print("Attendance Records Error:", e)
        return "Unable to load attendance records."
 
    finally:
        if cursor:
            cursor.close()
 
        if connection:
            connection.close()
 
# ---------------- FACULTY PERFORMANCE MONITORING ----------------
 
@app.route('/faculty_performance')
def faculty_performance():
 
    if 'username' not in session or session.get('role') != 'faculty':
        return redirect(url_for('login'))
 
    connection = None
    cursor = None
 
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
 
        # Fetch all students with marks and attendance percentages
        cursor.execute("""
            SELECT
                s.student_id,
                s.register_number,
                s.student_name,
 
                COALESCE((
                    SELECT
                        SUM(marks_obtained) * 100.0 /
                        NULLIF(SUM(max_marks), 0)
                    FROM marks
                    WHERE student_id = s.student_id
                ), 0) AS percentage,
 
                COALESCE((
                    SELECT AVG(attendance_percentage)
                    FROM attendance
                    WHERE student_id = s.student_id
                ), 0) AS attendance_percentage
 
            FROM students s
            ORDER BY s.student_name
        """)
 
        students = cursor.fetchall()
 
        # Generate ML predictions for each student
        students_with_prediction = []
 
        for student in students:
 
            marks_percentage = float(student[3])
            attendance_percentage = float(student[4])
 
            if marks_percentage > 0:
 
                prediction = predict_student_performance(
                    attendance_percentage,
                    marks_percentage
                )
 
                prediction = str(prediction)
 
            else:
                prediction = "Insufficient Data"
 
            # Add every student along with their prediction
            students_with_prediction.append(
                student + (prediction,)
            )
 
        # Send results to HTML page
        return render_template(
            'faculty_performance.html',
            students=students_with_prediction
        )
 
    except Error as e:
        print("Faculty Performance Database Error:", e)
        return "Unable to load faculty performance!"
 
    except Exception as e:
        print("Faculty Performance ML Error:", e)
        return "Unable to generate student predictions!"
 
    finally:
        if cursor:
            cursor.close()
 
        if connection:
            connection.close()
 
 
 
# ---------------- ADMIN DASHBOARD ----------------
 
@app.route('/admin_dashboard')
def admin_dashboard():
 
    if 'username' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))
 
    connection = None
    cursor = None
 
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
 
        # Total Students
        cursor.execute("SELECT COUNT(*) FROM students")
        total_students = cursor.fetchone()[0]
 
        # Total Faculty
        cursor.execute(
            "SELECT COUNT(*) FROM users WHERE role = 'faculty'"
        )
        total_faculty = cursor.fetchone()[0]
 
        # Total Subjects
        cursor.execute("SELECT COUNT(*) FROM subjects")
        total_subjects = cursor.fetchone()[0]
 
        return render_template(
            'admin_dashboard.html',
            username=session['username'],
            total_students=total_students,
            total_faculty=total_faculty,
            total_subjects=total_subjects
        )
 
    except Error as e:
        print("Admin Dashboard Error:", e)
        return "Unable to load Admin Dashboard!"
 
    finally:
        if cursor:
            cursor.close()
 
        if connection:
            connection.close()
 
# ---------------- ADMIN STUDENT MANAGEMENT ----------------
 
@app.route('/admin_students')
def admin_students():
 
    if 'username' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))
 
    connection = None
    cursor = None
 
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
 
        cursor.execute("""
            SELECT
                student_id,
                register_number,
                student_name,
                email,
                department,
                academic_year,
                semester
            FROM students
            ORDER BY student_id
        """)
 
        students = cursor.fetchall()
 
        return render_template(
            'admin_students.html',
            students=students
        )
 
    except Error as e:
        print("Admin Student Management Error:", e)
        return "Unable to load student records!"
 
    finally:
        if cursor:
            cursor.close()
 
        if connection:
            connection.close()
 
# ---------------- ADMIN ADD STUDENT ----------------
 
@app.route('/admin_add_student', methods=['GET', 'POST'])
def admin_add_student():
 
    if 'username' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))
 
    if request.method == 'POST':
 
        register_number = request.form['register_number'].strip()
        student_name = request.form['student_name'].strip()
        email = request.form['email'].strip()
        department = request.form['department'].strip()
        academic_year = request.form['academic_year']
        semester = request.form['semester']
 
        password = request.form['password']
        confirm_password = request.form['confirm_password']
 
        if password != confirm_password:
            return render_template(
                'admin_add_student.html',
                message="Passwords do not match!"
            )
 
        hashed_password = generate_password_hash(password)
 
        connection = None
        cursor = None
 
        try:
            connection = get_db_connection()
            cursor = connection.cursor()
 
            cursor.execute(
                """SELECT student_id FROM students
                   WHERE register_number = %s OR email = %s""",
                (register_number, email)
            )
 
            if cursor.fetchone():
                return render_template(
                    'admin_add_student.html',
                    message="Register number or email already exists!"
                )
 
            cursor.execute(
                """INSERT INTO students
                (register_number, student_name, email,
                 department, academic_year, semester)
                VALUES (%s, %s, %s, %s, %s, %s)""",
                (
                    register_number,
                    student_name,
                    email,
                    department,
                    academic_year,
                    semester
                )
            )
 
            student_id = cursor.lastrowid
 
            cursor.execute(
                """INSERT INTO users
                (username, password_hash, role, student_id)
                VALUES (%s, %s, %s, %s)""",
                (
                    register_number,
                    hashed_password,
                    'student',
                    student_id
                )
            )
 
            connection.commit()
 
            return render_template(
                'admin_add_student.html',
                message="Student added successfully!"
            )
 
        except Error as e:
 
            if connection:
                connection.rollback()
 
            print("Admin Add Student Error:", e)
 
            return render_template(
                'admin_add_student.html',
                message="Unable to add student. Please try again."
            )
 
        finally:
 
            if cursor:
                cursor.close()
 
            if connection:
                connection.close()
 
    return render_template('admin_add_student.html')
 
# ---------------- ADMIN EDIT STUDENT ----------------
 
@app.route('/admin_edit_student/<int:student_id>', methods=['GET', 'POST'])
def admin_edit_student(student_id):
 
    if 'username' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))
 
    connection = None
    cursor = None
 
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
 
        if request.method == 'POST':
 
            register_number = request.form['register_number'].strip()
            student_name = request.form['student_name'].strip()
            email = request.form['email'].strip()
            department = request.form['department'].strip()
            academic_year = request.form['academic_year']
            semester = request.form['semester']
 
            if not register_number or not student_name:
                return "Register number and student name are required!"
 
            # Check whether register number already exists
            cursor.execute(
                """SELECT student_id FROM students
                   WHERE register_number = %s
                   AND student_id != %s""",
                (register_number, student_id)
            )
 
            existing_student = cursor.fetchone()
 
            if existing_student:
                return "Register number already exists!"
 
            # Update student details
            cursor.execute(
                """UPDATE students
                   SET register_number = %s,
                       student_name = %s,
                       email = %s,
                       department = %s,
                       academic_year = %s,
                       semester = %s
                   WHERE student_id = %s""",
                
                    register_number,
                    student_name,
                    email,
                    department,
                    academic_year,
                    semester,
                    student_id
                )
            
 
            connection.commit()
 
            return redirect(url_for('admin_students'))
 
        cursor.execute(
            """SELECT student_id, register_number, student_name,
                      email, department, academic_year, semester
               FROM students
               WHERE student_id = %s""",
            (student_id,)
        )
 
        student = cursor.fetchone()
 
        if not student:
            return "Student not found!"
 
        return render_template(
            'admin_edit_student.html',
            student=student
        )
 
    except Error as e:
 
        if connection:
            connection.rollback()
 
        print("Admin Edit Student Error:", e)
        return "Unable to update student details!"
 
    finally:
 
        if cursor:
            cursor.close()
 
        if connection:
            connection.close()
 
# ---------------- ADMIN FACULTY MANAGEMENT ----------------
 
@app.route('/admin_faculty')
def admin_faculty():
 
    if 'username' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))
 
    connection = None
    cursor = None
 
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
 
        cursor.execute("""
            SELECT
                f.faculty_id,
                u.username,
                f.faculty_name,
                f.email,
                f.department
            FROM faculty f
            JOIN users u ON f.user_id = u.user_id
            ORDER BY f.faculty_id
        """)
 
        faculties = cursor.fetchall()
 
        return render_template(
            'admin_faculty.html',
            faculties=faculties
        )
 
    except Error as e:
        print("Admin Faculty Management Error:", e)
        return "Unable to load faculty records!"
 
    finally:
        if cursor:
            cursor.close()
 
        if connection:
            connection.close()
 
# ---------------- ADMIN SUBJECT MANAGEMENT ----------------
 
@app.route('/admin_subjects')
def admin_subjects():
 
    if 'username' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))
 
    connection = None
    cursor = None
 
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
 
        cursor.execute("""
            SELECT subject_id, subject_code, subject_name, semester
            FROM subjects
            ORDER BY semester, subject_code
        """)
 
        subjects = cursor.fetchall()
 
        return render_template(
            'admin_subjects.html',
            subjects=subjects
        )
 
    except Error as e:
        print("Admin Subject Management Error:", e)
        return "Unable to load subject records!"
 
    finally:
        if cursor:
            cursor.close()
 
        if connection:
            connection.close()
 
# ---------------- ADMIN PERFORMANCE REPORTS ----------------
 
@app.route('/admin_performance_reports')
def admin_performance_reports():
 
    if 'username' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))
 
    connection = None
    cursor = None
 
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
 
        cursor.execute("""
            SELECT
                student_id,
                register_number,
                student_name,
                department,
                academic_year,
                semester
            FROM students
            ORDER BY register_number
        """)
 
        students = cursor.fetchall()
 
        return render_template(
            'admin_performance_reports.html',
            students=students
        )
 
    except Error as e:
        print("Admin Performance Reports Error:", e)
        return "Unable to load student performance reports!"
 
    finally:
        if cursor:
            cursor.close()
 
        if connection:
            connection.close()

# ---------------- SECURE CLOUDINARY PDF REPORT DOWNLOAD ----------------

@app.route('/download_cloudinary_report/<int:report_id>')
def download_cloudinary_report(report_id):

    if 'username' not in session:
        return redirect(url_for('login'))

    role = session.get('role')

    if role not in ['admin', 'faculty', 'student']:
        return "Access Denied!", 403

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute("""
            SELECT
                r.student_id,
                r.file_name,
                r.public_id,
                s.department
            FROM cloudinary_reports r
            JOIN students s ON r.student_id = s.student_id
            WHERE r.report_id = %s
        """, (report_id,))

        report = cursor.fetchone()

        if not report:
            return "Report not found.", 404

        student_id = report[0]
        file_name = report[1]
        public_id = report[2]
        student_department = report[3]

        # Student can download only their own report
        if role == 'student':

            if int(session.get('student_id', 0)) != int(student_id):
                return "Access Denied!", 403

        # Faculty can download reports from their department
        elif role == 'faculty':

            cursor.execute("""
                SELECT f.department
                FROM faculty f
                JOIN users u ON f.user_id = u.user_id
                WHERE u.username = %s
            """, (session['username'],))

            faculty = cursor.fetchone()

            if not faculty:
                return "Faculty details not found!", 403

            if faculty[0] != student_department:
                return "Access Denied!", 403

        # Admin can download any report

        download_url = cloudinary.utils.private_download_url(
            public_id,
            "pdf",
            resource_type="image",
            type="authenticated",
            expires_at=int(time.time()) + 300,
            attachment=True
        )

        return redirect(download_url)

    except Exception as e:
        print("Cloudinary Report Download Error:", e, flush=True)
        return "Unable to download report.", 500

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()
 
# ---------------- GENERATE STUDENT PERFORMANCE PDF ----------------
 
@app.route('/generate_student_pdf/<int:student_id>')
def generate_student_pdf(student_id):
 
    if 'username' not in session:
        return redirect(url_for('login'))
 
    role = session.get('role')
 
    if role == 'student':
 
        if session.get('student_id') != student_id:
            return "Access Denied!"
 
    elif role not in ['admin', 'faculty']:
        return "Access Denied!"
 
    connection = None
    cursor = None
 
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
        # Faculty Department Permission Check
        if role == 'faculty':
 
            cursor.execute("""
            SELECT f.department
            FROM faculty f
            JOIN users u ON f.user_id = u.user_id
            WHERE u.username = %s
            """, (session['username'],))
 
            faculty_result = cursor.fetchone()
 
            if not faculty_result:
                return "Faculty details not found!"
 
            faculty_department = faculty_result[0]
 
            cursor.execute("""
            SELECT department
            FROM students
            WHERE student_id = %s
            """, (student_id,))
 
            student_result = cursor.fetchone()
 
            if not student_result:
                return "Student not found!"
 
            student_department = student_result[0]
 
            if faculty_department != student_department:
                return "Access Denied! You cannot view students from another department."
 
        # Get student details
        cursor.execute("""
            SELECT register_number, student_name,
                   department, academic_year, semester
            FROM students
            WHERE student_id = %s
        """, (student_id,))
 
        student = cursor.fetchone()
 
        if not student:
            return "Student not found!"
 
        register_number = student[0]
        student_name = student[1]
        department = student[2] or "-"
        academic_year = student[3] or "-"
        semester = student[4] or "-"
 
        # Get subject-wise marks
        cursor.execute("""
            SELECT
                s.subject_code,
                s.subject_name,
                SUM(m.marks_obtained),
                SUM(m.max_marks)
            FROM marks m
            JOIN subjects s ON m.subject_id = s.subject_id
            WHERE m.student_id = %s
            GROUP BY s.subject_id, s.subject_code, s.subject_name
            ORDER BY s.subject_name
        """, (student_id,))
 
        subject_rows = cursor.fetchall()
 
        total_marks = 0
        maximum_marks = 0
 
        subject_data = []
 
        for row in subject_rows:
            obtained = float(row[2] or 0)
            maximum = float(row[3] or 0)
 
            total_marks += obtained
            maximum_marks += maximum
 
            subject_percentage = (
                (obtained / maximum) * 100 if maximum > 0 else 0
            )
 
            subject_data.append([
                row[0],
                row[1],
                f"{obtained:g} / {maximum:g}",
                f"{subject_percentage:.2f}%"
            ])
 
        # Overall percentage and grade
        percentage = (
            (total_marks / maximum_marks) * 100
            if maximum_marks > 0 else 0
        )
 
        if maximum_marks == 0:
            grade = "N/A"
        elif percentage >= 90:
            grade = "A+"
        elif percentage >= 80:
            grade = "A"
        elif percentage >= 70:
            grade = "B"
        elif percentage >= 60:
            grade = "C"
        elif percentage >= 50:
            grade = "D"
        else:
            grade = "F"
 
        # Get attendance
        cursor.execute("""
            SELECT AVG(attendance_percentage)
            FROM attendance
            WHERE student_id = %s
        """, (student_id,))
 
        attendance_result = cursor.fetchone()
        attendance_percentage = (
            float(attendance_result[0])
            if attendance_result[0] is not None else 0
        )
 
        # ML prediction
        if maximum_marks > 0:
            predicted_performance = predict_student_performance(
                attendance_percentage,
                percentage
            )
        else:
            predicted_performance = "Not available"
 
        # Create PDF
        buffer = BytesIO()
 
        document = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            rightMargin=40,
            leftMargin=40,
            topMargin=40,
            bottomMargin=40
        )
 
        styles = getSampleStyleSheet()
        story = []
 
        story.append(Paragraph(
            "STUDENT PERFORMANCE REPORT",
            styles["Title"]
        ))
 
        story.append(Spacer(1, 20))
 
        # Student information
        student_info = [
            ["Register Number", register_number],
            ["Student Name", student_name],
            ["Department", department],
            ["Academic Year", str(academic_year)],
            ["Semester", str(semester)]
        ]
 
        info_table = Table(student_info, colWidths=[150, 300])
 
        info_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (0, -1), colors.lightblue),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("PADDING", (0, 0), (-1, -1), 8)
        ]))
 
        story.append(info_table)
        story.append(Spacer(1, 20))
 
        # Overall performance
        story.append(Paragraph(
            "Overall Performance",
            styles["Heading2"]
        ))
 
        summary_data = [
            ["Total Marks", f"{total_marks:g} / {maximum_marks:g}"],
            ["Overall Percentage", f"{percentage:.2f}%"],
            ["Grade", grade],
            ["Attendance", f"{attendance_percentage:.2f}%"],
            ["ML Prediction", str(predicted_performance)]
        ]
 
        summary_table = Table(summary_data, colWidths=[180, 270])
 
        summary_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (0, -1), colors.lightblue),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("PADDING", (0, 0), (-1, -1), 8)
        ]))
 
        story.append(summary_table)
        story.append(Spacer(1, 20))
 
        # Subject-wise performance
        story.append(Paragraph(
            "Subject-wise Performance",
            styles["Heading2"]
        ))
 
        marks_data = [
            ["Subject Code", "Subject Name", "Marks", "Percentage"]
        ]
 
        if subject_data:
            marks_data.extend(subject_data)
        else:
            marks_data.append(["-", "No marks recorded", "-", "-"])
 
        marks_table = Table(
            marks_data,
            colWidths=[85, 155, 105, 105]
        )
 
        marks_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.darkblue),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("PADDING", (0, 0), (-1, -1), 7),
            ("ALIGN", (0, 0), (-1, -1), "CENTER")
        ]))
 
        story.append(marks_table)
        story.append(Spacer(1, 20))
 
        story.append(Paragraph(
            "Generated by Student Performance Prediction System",
            styles["Normal"]
        ))
 
        document.build(story)

        # ---------------- UPLOAD PDF TO CLOUDINARY ----------------
        cloudinary_report_uploaded = False
        cloudinary_report_public_id = None
        try:
            buffer.seek(0)

            report_file_name = f"{register_number}_performance_report.pdf"

            upload_result = cloudinary.uploader.upload(
                buffer,
                resource_type="image",
                type="authenticated",
                public_id=f"student_reports/{register_number}_{uuid.uuid4().hex}"
            )

            cursor.execute("""
                INSERT INTO cloudinary_reports
                (student_id, file_name, public_id, secure_url, uploaded_by)
                VALUES (%s, %s, %s, %s, %s)
            """, (
                student_id,
                report_file_name,
                upload_result["public_id"],
                upload_result["secure_url"],
                session.get("username")
            ))

            connection.commit()

            print("PDF uploaded to Cloudinary successfully!", flush=True)
            cloudinary_report_uploaded = True
            cloudinary_report_public_id = upload_result["public_id"]

        except Exception as upload_error:
            print("Cloudinary PDF Upload Error:", upload_error, flush=True)

        # ---------------- DOWNLOAD PDF ----------------

        if cloudinary_report_uploaded:

            download_url = cloudinary.utils.private_download_url(
                cloudinary_report_public_id,
                "pdf",
                resource_type="image",
                type="authenticated",
                expires_at=int(time.time()) + 300,
                attachment=True
            )

            return redirect(download_url)

        else:
            # If Cloudinary upload fails, preserve local PDF download
            buffer.seek(0)

            return send_file(
                buffer,
                as_attachment=True,
                download_name=f"{register_number}_performance_report.pdf",
                mimetype="application/pdf"
            )
 
    except Exception as e:
        print("PDF Generation Error:", e)
        return "Unable to generate PDF report. Check the VS Code terminal."
 
    finally:
        if cursor:
            cursor.close()
 
        if connection:
            connection.close()
 
# ---------------- STUDENT PERFORMANCE HISTORY ----------------
 
@app.route('/performance_history')
def performance_history():
 
    if 'username' not in session or session.get('role') != 'student':
        return redirect(url_for('login'))
 
    connection = None
    cursor = None
 
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
 
        student_id = session['student_id']
 
        cursor.execute("""
            SELECT
                s.subject_name,
                m.assessment_name,
                m.marks_obtained,
                m.max_marks,
                m.assessment_date
            FROM marks m
            JOIN subjects s ON m.subject_id = s.subject_id
            WHERE m.student_id = %s
            ORDER BY m.assessment_date ASC, s.subject_name
        """, (student_id,))
 
        records = cursor.fetchall()
 
        history = []
 
        for row in records:
 
            obtained = float(row[2])
            maximum = float(row[3])
 
            percentage = (
                (obtained / maximum) * 100
                if maximum > 0 else 0
            )
 
            history.append({
                'subject_name': row[0],
                'assessment_name': row[1],
                'marks_obtained': obtained,
                'max_marks': maximum,
                'assessment_date': row[4],
                'percentage': round(percentage, 2)
            })
 
        return render_template(
            'performance_history.html',
            username=session['username'],
            history=history
        )
 
    except Error as e:
        print("Performance History Error:", e)
        return "Unable to load Performance History!"
 
    finally:
        if cursor:
            cursor.close()
 
        if connection:
            connection.close()
 
# ---------------- ADMIN PERFORMANCE HISTORY ----------------
 
@app.route('/admin_performance_history')
def admin_performance_history():
 
    if 'username' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))
 
    connection = None
    cursor = None
 
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
 
        cursor.execute("""
            SELECT
                student_id,
                register_number,
                student_name,
                department,
                semester
            FROM students
            ORDER BY student_name
        """)
 
        students = cursor.fetchall()
 
        return render_template(
            'admin_performance_history.html',
            students=students
        )
 
    except Error as e:
        print("Admin Performance History Error:", e)
        return "Unable to load Admin Performance History!"
 
    finally:
        if cursor:
            cursor.close()
 
        if connection:
            connection.close()
 
# ---------------- ADMIN VIEW STUDENT PERFORMANCE HISTORY ----------------
 
@app.route('/admin_student_performance_history/<int:student_id>')
def admin_student_performance_history(student_id):
 
    if 'username' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))
 
    connection = None
    cursor = None
 
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
 
        # Get student details
        cursor.execute("""
            SELECT register_number, student_name, department, semester
            FROM students
            WHERE student_id = %s
        """, (student_id,))
 
        student = cursor.fetchone()
 
        if not student:
            return "Student not found!"
 
        # Get performance history
        cursor.execute("""
            SELECT
                s.subject_name,
                m.assessment_name,
                m.marks_obtained,
                m.max_marks,
                m.assessment_date
            FROM marks m
            JOIN subjects s ON m.subject_id = s.subject_id
            WHERE m.student_id = %s
            ORDER BY m.assessment_date ASC, s.subject_name
        """, (student_id,))
 
        records = cursor.fetchall()
 
        history = []
 
        for row in records:
 
            obtained = float(row[2])
            maximum = float(row[3])
 
            percentage = (
                (obtained / maximum) * 100
                if maximum > 0 else 0
            )
 
            history.append({
                'subject_name': row[0],
                'assessment_name': row[1],
                'marks_obtained': obtained,
                'max_marks': maximum,
                'assessment_date': row[4],
                'percentage': round(percentage, 2)
            })
 
        return render_template(
            'performance_history.html',
            username=session['username'],
            history=history,
            student=student,
            admin_view=True
        )
 
    except Error as e:
        print("Admin Student History Error:", e)
        return "Unable to load student performance history!"
 
    finally:
        if cursor:
            cursor.close()
 
        if connection:
            connection.close()
 
# ---------------- FACULTY STUDENT PERFORMANCE HISTORY ----------------
 
@app.route('/faculty_student_performance_history/<int:student_id>')
def faculty_student_performance_history(student_id):
 
    if 'username' not in session or session.get('role') != 'faculty':
        return redirect(url_for('login'))
 
    connection = None
    cursor = None
 
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
 
        # Get Faculty Department
        cursor.execute("""
            SELECT department
            FROM faculty
            WHERE user_id = (
                SELECT user_id
                FROM users
                WHERE username = %s
            )
        """, (session['username'],))
 
        faculty_result = cursor.fetchone()
 
        if not faculty_result:
            return "Faculty details not found!"
 
        faculty_department = faculty_result[0]
 
        # Get Student Details
        cursor.execute("""
            SELECT register_number, student_name,
                   department, semester
            FROM students
            WHERE student_id = %s
        """, (student_id,))
 
        student = cursor.fetchone()
 
        if not student:
            return "Student not found!"
 
        # Verify Department Permission
        if (faculty_department or "").strip().upper() != \
           (student[2] or "").strip().upper():
            return "Access Denied! You cannot view students from another department."
 
        # Get Performance History
        cursor.execute("""
            SELECT
                s.subject_name,
                m.assessment_name,
                m.marks_obtained,
                m.max_marks,
                m.assessment_date
            FROM marks m
            JOIN subjects s ON m.subject_id = s.subject_id
            WHERE m.student_id = %s
            ORDER BY m.assessment_date ASC, s.subject_name
        """, (student_id,))
 
        records = cursor.fetchall()
 
        history = []
 
        for row in records:
 
            obtained = float(row[2])
            maximum = float(row[3])
 
            percentage = (
                (obtained / maximum) * 100
                if maximum > 0 else 0
            )
 
            history.append({
                'subject_name': row[0],
                'assessment_name': row[1],
                'marks_obtained': obtained,
                'max_marks': maximum,
                'assessment_date': row[4],
                'percentage': round(percentage, 2)
            })
 
        return render_template(
            'performance_history.html',
            username=session['username'],
            history=history,
            student=student,
            faculty_view=True
        )
 
    except Error as e:
        print("Faculty Performance History Error:", e)
        return "Unable to load Faculty Performance History!"
 
    finally:
        if cursor:
            cursor.close()
 
        if connection:
            connection.close()
 
# ---------------- ADMIN ADD SUBJECT ----------------
 
@app.route('/admin_add_subject', methods=['GET', 'POST'])
def admin_add_subject():
 
    if 'username' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))
 
    if request.method == 'POST':
 
        subject_code = request.form['subject_code'].strip()
        subject_name = request.form['subject_name'].strip()
        semester = request.form['semester']
 
        connection = None
        cursor = None
 
        try:
            connection = get_db_connection()
            cursor = connection.cursor()
 
            cursor.execute("""
                INSERT INTO subjects
                (subject_code, subject_name, semester)
                VALUES (%s, %s, %s)
            """, (subject_code, subject_name, semester))
 
            connection.commit()
 
            return redirect(url_for('admin_subjects'))
 
        except Error as e:
 
            if connection:
                connection.rollback()
 
            print("Admin Add Subject Error:", e)
            return "Unable to add subject. Check whether the subject code already exists."
 
        finally:
            if cursor:
                cursor.close()
 
            if connection:
                connection.close()
 
    return render_template('admin_add_subject.html')
 
# ---------------- ADMIN EDIT SUBJECT ----------------
 
@app.route('/admin_edit_subject/<int:subject_id>', methods=['GET', 'POST'])
def admin_edit_subject(subject_id):
 
    if 'username' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))
 
    connection = None
    cursor = None
 
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
 
        if request.method == 'POST':
 
            subject_code = request.form['subject_code'].strip()
            subject_name = request.form['subject_name'].strip()
            semester = request.form['semester']
 
            cursor.execute("""
                UPDATE subjects
                SET subject_code = %s,
                    subject_name = %s,
                    semester = %s
                WHERE subject_id = %s
            """, (subject_code, subject_name, semester, subject_id))
 
            connection.commit()
 
            return redirect(url_for('admin_subjects'))
 
        cursor.execute("""
            SELECT subject_id, subject_code, subject_name, semester
            FROM subjects
            WHERE subject_id = %s
        """, (subject_id,))
 
        subject = cursor.fetchone()
 
        if not subject:
            return "Subject not found!"
 
        return render_template(
            'admin_edit_subject.html',
            subject=subject
        )
 
    except Error as e:
 
        if connection:
            connection.rollback()
 
        print("Admin Edit Subject Error:", e)
        return "Unable to update subject. Check whether the subject code already exists."
 
    finally:
 
        if cursor:
            cursor.close()
 
        if connection:
            connection.close()
 
# ---------------- ADMIN DELETE SUBJECT ----------------
 
@app.route('/admin_delete_subject/<int:subject_id>', methods=['POST'])
def admin_delete_subject(subject_id):
 
    if 'username' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))
 
    connection = None
    cursor = None
 
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
 
        # Check whether subject exists
        cursor.execute(
            "SELECT subject_id FROM subjects WHERE subject_id = %s",
            (subject_id,)
        )
 
        subject = cursor.fetchone()
 
        if not subject:
            return "Subject not found!"
 
        # Check whether subject is used in student marks
        cursor.execute(
            "SELECT COUNT(*) FROM marks WHERE subject_id = %s",
            (subject_id,)
        )
 
        marks_count = cursor.fetchone()[0]
 
        if marks_count > 0:
            return """
            <h3>Cannot Delete Subject</h3>
            <p>This subject is already used in student marks.</p>
            <a href="/admin_subjects">Back to Subject Management</a>
            """
 
        # Delete subject
        cursor.execute(
            "DELETE FROM subjects WHERE subject_id = %s",
            (subject_id,)
        )
 
        connection.commit()
 
        return redirect(url_for('admin_subjects'))
 
    except Error as e:
 
        if connection:
            connection.rollback()
 
        print("Admin Delete Subject Error:", e)
        return "Unable to delete subject!"
 
    finally:
 
        if cursor:
            cursor.close()
 
        if connection:
            connection.close()
# ---------------- ADMIN ADD FACULTY ----------------
 
@app.route('/admin_add_faculty', methods=['GET', 'POST'])
def admin_add_faculty():
 
    if 'username' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))
 
    if request.method == 'POST':
 
        faculty_name = request.form['faculty_name'].strip()
        email = request.form['email'].strip()
        department = request.form['department'].strip()
        username = request.form['username'].strip()
        password = request.form['password']
        confirm_password = request.form['confirm_password']
 
        if password != confirm_password:
            return render_template(
                'admin_add_faculty.html',
                message="Passwords do not match!"
            )
 
        hashed_password = generate_password_hash(password)
 
        connection = None
        cursor = None
 
        try:
            connection = get_db_connection()
            cursor = connection.cursor()
 
            cursor.execute(
                "SELECT user_id FROM users WHERE username = %s",
                (username,)
            )
 
            if cursor.fetchone():
                return render_template(
                    'admin_add_faculty.html',
                    message="Username already exists!"
                )
 
            cursor.execute(
                """INSERT INTO users
                   (username, password_hash, role, student_id)
                   VALUES (%s, %s, %s, NULL)""",
                (username, hashed_password, 'faculty')
            )
 
            user_id = cursor.lastrowid
 
            cursor.execute(
                """INSERT INTO faculty
                   (user_id, faculty_name, email, department)
                   VALUES (%s, %s, %s, %s)""",
                (user_id, faculty_name, email, department)
            )
 
            connection.commit()
 
            return render_template(
                'admin_add_faculty.html',
                message="Faculty added successfully!"
            )
 
        except Error as e:
 
            if connection:
                connection.rollback()
 
            print("Admin Add Faculty Error:", e)
 
            return render_template(
                'admin_add_faculty.html',
                message="Unable to add faculty. Please try again."
            )
 
        finally:
 
            if cursor:
                cursor.close()
 
            if connection:
                connection.close()
 
    return render_template('admin_add_faculty.html')
 
# ---------------- ADMIN EDIT FACULTY ----------------
 
@app.route('/admin_edit_faculty/<int:faculty_id>', methods=['GET', 'POST'])
def admin_edit_faculty(faculty_id):
 
    if 'username' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))
 
    connection = None
    cursor = None
 
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
 
        if request.method == 'POST':
 
            faculty_name = request.form['faculty_name'].strip()
            email = request.form['email'].strip()
            department = request.form['department'].strip()
 
            cursor.execute(
                """UPDATE faculty
                   SET faculty_name = %s,
                       email = %s,
                       department = %s
                   WHERE faculty_id = %s""",
                (
                    faculty_name,
                    email,
                    department,
                    faculty_id
                )
            )
 
            connection.commit()
 
            return redirect(url_for('admin_faculty'))
 
        cursor.execute(
            """SELECT faculty_id, faculty_name, email, department
               FROM faculty
               WHERE faculty_id = %s""",
            (faculty_id,)
        )
 
        faculty = cursor.fetchone()
 
        if not faculty:
            return "Faculty not found!"
 
        return render_template(
            'admin_edit_faculty.html',
            faculty=faculty
        )
 
    except Error as e:
 
        if connection:
            connection.rollback()
 
        print("Admin Edit Faculty Error:", e)
        return "Unable to update faculty details!"
 
    finally:
 
        if cursor:
            cursor.close()
 
        if connection:
            connection.close()
 
# ---------------- ADMIN DELETE FACULTY ----------------
 
@app.route('/admin_delete_faculty/<int:faculty_id>', methods=['POST'])
def admin_delete_faculty(faculty_id):
 
    if 'username' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))
 
    connection = None
    cursor = None
 
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
 
        cursor.execute(
            "SELECT user_id FROM faculty WHERE faculty_id = %s",
            (faculty_id,)
        )
 
        faculty = cursor.fetchone()
 
        if not faculty:
            return "Faculty not found!"
 
        user_id = faculty[0]
 
        cursor.execute(
            "DELETE FROM faculty WHERE faculty_id = %s",
            (faculty_id,)
        )
 
        cursor.execute(
            "DELETE FROM users WHERE user_id = %s AND role = 'faculty'",
            (user_id,)
        )
 
        connection.commit()
 
        return redirect(url_for('admin_faculty'))
 
    except Error as e:
        if connection:
            connection.rollback()
 
        print("Admin Delete Faculty Error:", e)
        return "Unable to delete faculty!"
 
    finally:
        if cursor:
            cursor.close()
 
        if connection:
            connection.close()
 
# ---------------- ADMIN DELETE STUDENT ----------------
 
@app.route('/admin_delete_student/<int:student_id>', methods=['POST'])
def admin_delete_student(student_id):
 
    if 'username' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))
 
    connection = None
    cursor = None
 
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
 
        # Check whether student exists
        cursor.execute(
            "SELECT student_id FROM students WHERE student_id = %s",
            (student_id,)
        )
 
        student = cursor.fetchone()
 
        if not student:
            return "Student not found!"
 
        # Delete student marks
        cursor.execute(
            "DELETE FROM marks WHERE student_id = %s",
            (student_id,)
        )
 
        # Delete student attendance
        cursor.execute(
            "DELETE FROM attendance WHERE student_id = %s",
            (student_id,)
        )
 
        # Delete associated student login account
        cursor.execute(
            """DELETE FROM users
               WHERE student_id = %s AND role = 'student'""",
            (student_id,)
        )
 
        # Finally delete student record
        cursor.execute(
            "DELETE FROM students WHERE student_id = %s",
            (student_id,)
        )
 
        connection.commit()
 
        return redirect(url_for('admin_students'))
 
    except Error as e:
 
        if connection:
            connection.rollback()
 
        print("Admin Delete Student Error:", e)
 
        return "Unable to delete student!"
 
    finally:
 
        if cursor:
            cursor.close()
 
        if connection:
            connection.close()
# ---------------- LOGOUT ----------------
 
@app.route('/logout')
def logout():
 
    session.clear()
 
    return redirect(url_for('home'))
 
 
 
@app.route('/ai_assistant', methods=['GET', 'POST'])
def ai_assistant():
 
    if 'username' not in session:
        return redirect(url_for('login'))
 
    username = session.get('username')
    role = session.get('role')
 
    message = ''
    reply = ''
 
    if request.method == 'POST':
 
        original_message = request.form.get('message', '').strip()
        message = original_message
        question = original_message.lower()
 
        if not question:
            reply = "Please enter a question."
 
        else:
 
            connection = None
            cursor = None
 
            try:
 
                connection = get_db_connection()
                cursor = connection.cursor()
 
                # =========================
                # STUDENT AI ASSISTANT
                # =========================
 
                if role == 'student':
 
                    student_id = session.get('student_id')
 
                    if 'attendance' in question:
 
                        cursor.execute("""
                            SELECT
                                SUM(days_present),
                                SUM(total_working_days)
                            FROM attendance
                            WHERE student_id = %s
                        """, (student_id,))
 
                        result = cursor.fetchone()
 
                        if result and result[1] and result[1] > 0:
 
                            percentage = (
                                float(result[0]) /
                                float(result[1])
                            ) * 100
 
                            reply = (
                                f"Your attendance percentage is "
                                f"{percentage:.2f}%."
                            )
 
                        else:
                            reply = "No attendance records found."
 
                    elif 'mark' in question or 'score' in question:
 
                        cursor.execute("""
                            SELECT
                                s.subject_name,
                                SUM(m.marks_obtained),
                                SUM(m.max_marks)
                            FROM marks m
                            JOIN subjects s
                            ON m.subject_id = s.subject_id
                            WHERE m.student_id = %s
                            GROUP BY s.subject_id, s.subject_name
                        """, (student_id,))
 
                        results = cursor.fetchall()
 
                        if results:
 
                            reply = "Your subject-wise marks: "
 
                            for row in results:
 
                                obtained = float(row[1])
                                maximum = float(row[2])
 
                                percentage = (
                                    obtained / maximum * 100
                                    if maximum > 0 else 0
                                )
 
                                reply += (
                                    f"{row[0]}: "
                                    f"{obtained:.2f}/{maximum:.2f} "
                                    f"({percentage:.2f}%). "
                                )
 
                        else:
                            reply = "No marks records found."
 
                    elif 'performance' in question or 'grade' in question:
 
                        cursor.execute("""
                            SELECT
                                SUM(marks_obtained),
                                SUM(max_marks)
                            FROM marks
                            WHERE student_id = %s
                        """, (student_id,))
 
                        result = cursor.fetchone()
 
                        if result and result[1] and result[1] > 0:
 
                            percentage = (
                                float(result[0]) /
                                float(result[1])
                            ) * 100
 
                            if percentage >= 90:
                                grade = "A+"
                            elif percentage >= 80:
                                grade = "A"
                            elif percentage >= 70:
                                grade = "B"
                            elif percentage >= 60:
                                grade = "C"
                            elif percentage >= 50:
                                grade = "D"
                            else:
                                grade = "F"
 
                            reply = (
                                f"Your overall marks percentage is "
                                f"{percentage:.2f}%. "
                                f"Your grade is {grade}."
                            )
 
                        else:
                            reply = "No performance records found."
 
                    elif 'history' in question:
 
                        cursor.execute("""
                            SELECT COUNT(*)
                            FROM marks
                            WHERE student_id = %s
                        """, (student_id,))
 
                        result = cursor.fetchone()
 
                        reply = (
                            f"You have {result[0]} assessment records. "
                            "Visit Performance History for complete details."
                        )
 
                    else:
 
                        reply = (
                            "I can help you with attendance, marks, "
                            "overall performance, grades and assessment history."
                        )
 
                # =========================
                # FACULTY AI ASSISTANT
                # =========================
 
                elif role == 'faculty':
 
                    if 'attendance' in question:
 
                        cursor.execute("""
                            SELECT
                                COUNT(*),
                                SUM(days_present),
                                SUM(total_working_days)
                            FROM attendance
                        """)
 
                        result = cursor.fetchone()
 
                        if result and result[0] > 0:
 
                            percentage = (
                                float(result[1] or 0) /
                                float(result[2] or 1)
                            ) * 100
 
                            reply = (
                                f"Attendance overview: "
                                f"{result[0]} attendance records found. "
                                f"Combined recorded attendance is "
                                f"{percentage:.2f}%."
                            )
 
                        else:
                            reply = "No attendance records are available."
 
                    elif 'mark' in question or 'score' in question:
 
                        cursor.execute("""
                            SELECT
                                COUNT(*),
                                SUM(marks_obtained),
                                SUM(max_marks)
                            FROM marks
                        """)
 
                        result = cursor.fetchone()
 
                        if result and result[0] > 0:
 
                            percentage = (
                                float(result[1] or 0) /
                                float(result[2] or 1)
                            ) * 100
 
                            reply = (
                                f"There are {result[0]} assessment records. "
                                f"The combined recorded marks percentage is "
                                f"{percentage:.2f}%."
                            )
 
                        else:
                            reply = "No marks records are available."
 
                    elif 'student' in question:
 
                        cursor.execute("""
                            SELECT COUNT(*)
                            FROM students
                        """)
 
                        result = cursor.fetchone()
 
                        reply = (
                            f"There are {result[0]} students "
                            "in the student database. "
                            "Visit your Faculty Dashboard to view student details."
                        )
 
                    elif 'performance' in question:
 
                        cursor.execute("""
                            SELECT
                                COUNT(DISTINCT student_id),
                                COUNT(*)
                            FROM marks
                        """)
 
                        result = cursor.fetchone()
 
                        reply = (
                            f"{result[0]} students have assessment records, "
                            f"with {result[1]} total assessment entries. "
                            "Visit Performance Monitoring for detailed reports."
                        )
 
                    else:
 
                        reply = (
                            "Hello Faculty! I can help with student information, "
                            "marks, attendance and performance statistics. "
                            "Try asking: How many students are there? "
                            "Show marks overview. What is the attendance overview?"
                        )
 
                # =========================
                # ADMIN AI ASSISTANT
                # =========================
 
                elif role == 'admin':
 
                    if 'student' in question:
 
                        cursor.execute("""
                            SELECT COUNT(*)
                            FROM students
                        """)
 
                        result = cursor.fetchone()
 
                        reply = (
                            f"Currently, there are {result[0]} "
                            "students registered in the system."
                        )
 
                    elif 'faculty' in question:
 
                        cursor.execute("""
                            SELECT COUNT(*)
                            FROM faculty
                        """)
 
                        result = cursor.fetchone()
 
                        reply = (
                            f"Currently, there are {result[0]} "
                            "faculty records in the system."
                        )
 
                    elif 'subject' in question:
 
                        cursor.execute("""
                            SELECT COUNT(*)
                            FROM subjects
                        """)
 
                        result = cursor.fetchone()
 
                        reply = (
                            f"There are {result[0]} subjects "
                            "registered in the system."
                        )
 
                    elif 'attendance' in question:
 
                        cursor.execute("""
                            SELECT
                                COUNT(*),
                                SUM(days_present),
                                SUM(total_working_days)
                            FROM attendance
                        """)
 
                        result = cursor.fetchone()
 
                        if result and result[0] > 0:
 
                            percentage = (
                                float(result[1] or 0) /
                                float(result[2] or 1)
                            ) * 100
 
                            reply = (
                                f"The system contains {result[0]} "
                                f"attendance records. Combined recorded "
                                f"attendance is {percentage:.2f}%."
                            )
 
                        else:
                            reply = "No attendance records found."
 
                    elif 'mark' in question or 'performance' in question:
 
                        cursor.execute("""
                            SELECT
                                COUNT(*),
                                SUM(marks_obtained),
                                SUM(max_marks)
                            FROM marks
                        """)
 
                        result = cursor.fetchone()
 
                        if result and result[0] > 0:
 
                            percentage = (
                                float(result[1] or 0) /
                                float(result[2] or 1)
                            ) * 100
 
                            reply = (
                                f"The system contains {result[0]} "
                                f"assessment records. Combined recorded "
                                f"marks percentage is {percentage:.2f}%."
                            )
 
                        else:
                            reply = "No performance records found."
 
                    elif 'report' in question or 'pdf' in question:
 
                        reply = (
                            "Visit Performance Reports to view "
                            "and generate student PDF reports."
                        )
 
                    else:
 
                        cursor.execute("""
                            SELECT COUNT(*) FROM students
                        """)
                        students_count = cursor.fetchone()[0]
 
                        cursor.execute("""
                            SELECT COUNT(*) FROM faculty
                        """)
                        faculty_count = cursor.fetchone()[0]
 
                        cursor.execute("""
                            SELECT COUNT(*) FROM subjects
                        """)
                        subjects_count = cursor.fetchone()[0]
 
                        reply = (
                            "Welcome Admin! System Overview: "
                            f"{students_count} students, "
                            f"{faculty_count} faculty members and "
                            f"{subjects_count} subjects. "
                            "Ask me about students, faculty, subjects, "
                            "attendance, marks or performance."
                        )
 
                else:
 
                    reply = "Your account role could not be identified."
 
            except Error as e:
 
                print("AI Assistant Database Error:", e)
 
                reply = (
                    "Unable to retrieve information from the database. "
                    "Please try again."
                )
 
            finally:
 
                if cursor:
                    cursor.close()
 
                if connection:
                    connection.close()
 
    return render_template(
        'ai_assistant.html',
        username=username,
        role=role,
        message=message,
        reply=reply
    )
 
# ---------------- ADMIN DOCUMENT MANAGEMENT ----------------

@app.route('/admin_documents', methods=['GET', 'POST'])
def admin_documents():

    if 'username' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        if request.method == 'POST':

            student_id = request.form.get('student_id')
            document_type = request.form.get('document_type')
            uploaded_file = request.files.get('document')

            if not student_id or not document_type:
                return "Please select a student and document type."

            if not uploaded_file or not uploaded_file.filename:
                return "Please select a document."

            filename = secure_filename(uploaded_file.filename)

            allowed_extensions = {'pdf', 'png', 'jpg', 'jpeg'}

            if (
                '.' not in filename or
                filename.rsplit('.', 1)[1].lower() not in allowed_extensions
            ):
                return "Only PDF, PNG and JPG files are allowed."

            if not uploaded_file.mimetype in [
                'application/pdf',
                'image/png',
                'image/jpeg'
            ]:
                return "Invalid file type."

            cursor.execute(
                "SELECT student_id FROM students WHERE student_id = %s",
                (student_id,)
            )

            if not cursor.fetchone():
                return "Student not found."

            # Upload as an authenticated Cloudinary asset
            upload_result = cloudinary.uploader.upload(
                uploaded_file,
                resource_type="image",
                type="authenticated",
                folder="student_documents",
                public_id=uuid.uuid4().hex
            )

            cursor.execute("""
                INSERT INTO student_documents
                (student_id, file_name, document_type, public_id, uploaded_by)
                VALUES (%s, %s, %s, %s, %s)
            """, (
                student_id,
                filename,
                document_type,
                upload_result['public_id'],
                session.get('username')
            ))

            connection.commit()

            print("Student document uploaded successfully!", flush=True)

            return redirect(url_for('admin_documents'))

        # Retrieve uploaded documents
        cursor.execute("""
            SELECT
                d.document_id,
                d.student_id,
                s.student_name,
                d.file_name,
                d.document_type,
                d.created_at
            FROM student_documents d
            JOIN students s ON d.student_id = s.student_id
            ORDER BY d.created_at DESC
        """)

        documents = cursor.fetchall()

        # Retrieve students for the upload form
        cursor.execute("""
            SELECT student_id, register_number, student_name
            FROM students
            ORDER BY student_name
        """)

        students = cursor.fetchall()

        return render_template(
            'admin_documents.html',
            documents=documents,
            students=students
        )

    except Exception as e:
        if connection:
            connection.rollback()

        import traceback
        traceback.print_exc()
        print("Admin Document Error:", repr(e), flush=True)

        return "Unable to manage documents. Check server logs."

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()

# ---------------- DELETE STUDENT DOCUMENT ----------------

@app.route('/delete_student_document/<int:document_id>', methods=['POST'])
def delete_student_document(document_id):

    if 'username' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute("""
            SELECT public_id
            FROM student_documents
            WHERE document_id = %s
        """, (document_id,))

        document = cursor.fetchone()

        if not document:
            return "Document not found.", 404

        public_id = document[0]

        result = cloudinary.uploader.destroy(
            public_id,
            resource_type="image",
            type="authenticated",
            invalidate=True
        )

        if result.get('result') not in ['ok', 'not found']:
            return "Cloudinary could not delete the document.", 500

        cursor.execute("""
            DELETE FROM student_documents
            WHERE document_id = %s
        """, (document_id,))

        connection.commit()

        return redirect(url_for('admin_documents'))

    except Exception as e:
        if connection:
            connection.rollback()

        print("Document Delete Error:", e, flush=True)
        return "Unable to delete document.", 500

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()

# ---------------- SECURE STUDENT DOCUMENT DOWNLOAD ----------------

@app.route('/download_student_document/<int:document_id>')
def download_student_document(document_id):

    if 'username' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute("""
            SELECT public_id, file_name
            FROM student_documents
            WHERE document_id = %s
        """, (document_id,))

        document = cursor.fetchone()

        if not document:
            return "Document not found.", 404

        public_id = document[0]
        file_name = document[1]

        file_format = file_name.rsplit('.', 1)[-1].lower()

        download_url = cloudinary.utils.private_download_url(
            public_id,
            file_format,
            resource_type="image",
            type="authenticated",
            expires_at=int(time.time()) + 300,
            attachment=True
        )

        return redirect(download_url)

    except Exception as e:
        print("Document Download Error:", e, flush=True)
        return "Unable to download document.", 500

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()




# ---------------- RUN APPLICATION ----------------
 
if __name__ == "__main__":
 
    app.run(debug=True)