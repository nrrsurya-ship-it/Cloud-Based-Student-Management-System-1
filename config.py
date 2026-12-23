import mysql.connector
import os
from dotenv import load_dotenv

load_dotenv()

DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "tiger",
    "database": "student_performance_db"
}

def get_db_connection():
    connection = mysql.connector.connect(**DB_CONFIG)
    return connection