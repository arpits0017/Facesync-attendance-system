import os
import mysql.connector
import bcrypt
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from database.db_config import DB_CONFIG


def setup():
    print("=" * 50)
    print("Face Attendance System - Setup")
    print("=" * 50)

    # Connect to MySQL server
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        cursor = conn.cursor()
        print("[OK] Connected to MySQL server")
    except mysql.connector.Error as err:
        print(f"[ERROR] Could not connect to MySQL: {err}")
        print("Make sure MySQL server is running.")
        return False

    # Create database and tables
    try:
        with open('database/schema.sql', 'r') as f:
            for statement in f.read().split(';'):
                stmt = statement.strip()
                if stmt:
                    cursor.execute(stmt + ';')
        print("[OK] Database and tables created")
    except mysql.connector.Error as err:
        print(f"[ERROR] Failed to create database: {err}")
        cursor.close()
        conn.close()
        return False

    # Create default admin
    try:
        cursor.execute('USE face_attendance_db')
        cursor.execute('SELECT COUNT(*) FROM admins WHERE username = %s', ('admin',))
        if cursor.fetchone()[0] == 0:
            password_hash = bcrypt.hashpw(b'admin123', bcrypt.gensalt())
            cursor.execute(
                'INSERT INTO admins (username, password_hash) VALUES (%s, %s)',
                ('admin', password_hash.decode('utf-8'))
            )
            conn.commit()
            print("[OK] Default admin created (username: admin, password: admin123)")
        else:
            print("[OK] Admin user already exists")
    except mysql.connector.Error as err:
        print(f"[ERROR] Failed to create admin: {err}")
        cursor.close()
        conn.close()
        return False

    # Create required directories
    os.makedirs('dataset', exist_ok=True)
    os.makedirs('haarcascade', exist_ok=True)
    os.makedirs('attendance_records', exist_ok=True)
    print("[OK] Required directories created")

    # Download haarcascade for face detection
    cascade_path = os.path.join('haarcascade', 'haarcascade_frontalface_default.xml')
    if not os.path.exists(cascade_path):
        try:
            import urllib.request
            url = 'https://raw.githubusercontent.com/opencv/opencv/master/data/haarcascades/haarcascade_frontalface_default.xml'
            urllib.request.urlretrieve(url, cascade_path)
            print("[OK] Haarcascade downloaded")
        except Exception as e:
            print(f"[WARN] Could not download haarcascade: {e}")
            print("  The app will auto-download on first run.")
    else:
        print("[OK] Haarcascade already present")

    cursor.close()
    conn.close()

    print("\n" + "=" * 50)
    print("Setup complete! Run the app with:")
    print("  python app.py")
    print("=" * 50)
    return True


if __name__ == '__main__':
    setup()
