from config import get_db_connection
from werkzeug.security import generate_password_hash
from getpass import getpass

username = input("Enter Admin Username: ").strip()
password = getpass("Enter Admin Password: ")

if not username or not password:
    print("Username and password cannot be empty.")

else:
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute(
            "SELECT user_id FROM users WHERE username = %s",
            (username,)
        )

        existing_user = cursor.fetchone()

        if existing_user:
            print("This username already exists.")

        else:
            password_hash = generate_password_hash(password)

            cursor.execute(
                """INSERT INTO users
                   (username, password_hash, role, student_id)
                   VALUES (%s, %s, %s, NULL)""",
                (username, password_hash, 'admin')
            )

            connection.commit()

            print("Admin account created successfully!")

    except Exception as e:
        print("Error:", e)

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()