import os
import cv2
import numpy as np
import pickle
import base64
from datetime import datetime, date
from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
from database.db_config import get_db_connection
import bcrypt

app = Flask(__name__)
app.secret_key = 'face_attendance_secret_key_2024'

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATASET_DIR = os.path.join(BASE_DIR, 'dataset')
HAARCASCADE_DIR = os.path.join(BASE_DIR, 'haarcascade')
ATTENDANCE_DIR = os.path.join(BASE_DIR, 'attendance_records')

os.makedirs(DATASET_DIR, exist_ok=True)
os.makedirs(HAARCASCADE_DIR, exist_ok=True)
os.makedirs(ATTENDANCE_DIR, exist_ok=True)

CASCADE_PATH = os.path.join(HAARCASCADE_DIR, 'haarcascade_frontalface_default.xml')
if not os.path.exists(CASCADE_PATH):
    import urllib.request
    url = 'https://raw.githubusercontent.com/opencv/opencv/master/data/haarcascades/haarcascade_frontalface_default.xml'
    urllib.request.urlretrieve(url, CASCADE_PATH)

face_cascade = cv2.CascadeClassifier(CASCADE_PATH)
recognizer = cv2.face.LBPHFaceRecognizer_create()
TRAINED_MODEL_PATH = os.path.join(BASE_DIR, 'trained_model.yml')


def hash_password(password):
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())


def check_password(password, hashed):
    return bcrypt.checkpw(password.encode('utf-8'), hashed.encode('utf-8'))


def login_required(f):
    def wrapper(*args, **kwargs):
        if 'admin_logged_in' not in session:
            flash('Please login first', 'error')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    wrapper.__name__ = f.__name__
    return wrapper


def decode_image(data_uri):
    _, encoded = data_uri.split(',', 1)
    return base64.b64decode(encoded)


def process_face_frame(img_bytes, emp_id):
    nparr = np.frombuffer(img_bytes, np.uint8)
    frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    if frame is None:
        return False
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    faces = face_cascade.detectMultiScale(gray, 1.3, 5)
    if len(faces) == 0:
        return False
    emp_dir = os.path.join(DATASET_DIR, str(emp_id))
    os.makedirs(emp_dir, exist_ok=True)
    existing = len(os.listdir(emp_dir))
    for (x, y, w, h) in faces:
        face_img = gray[y:y+h, x:x+w]
        face_img = cv2.resize(face_img, (200, 200))
        cv2.imwrite(os.path.join(emp_dir, f'{existing}.jpg'), face_img)
        existing += 1
        if existing >= 15:
            break
    return True


def predict_face(img_bytes):
    nparr = np.frombuffer(img_bytes, np.uint8)
    frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    if frame is None:
        return None
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    faces = face_cascade.detectMultiScale(gray, 1.3, 5)
    if len(faces) == 0:
        return None
    if not os.path.exists(TRAINED_MODEL_PATH):
        return None
    recognizer.read(TRAINED_MODEL_PATH)
    for (x, y, w, h) in faces:
        face_img = gray[y:y+h, x:x+w]
        face_img = cv2.resize(face_img, (200, 200))
        label_id, confidence = recognizer.predict(face_img)
        if confidence < 70:
            conn = get_db_connection()
            if conn:
                cursor = conn.cursor(dictionary=True)
                cursor.execute('SELECT employee_id FROM employees WHERE id = %s', (int(label_id),))
                emp = cursor.fetchone()
                cursor.close()
                conn.close()
                if emp:
                    return emp['employee_id']
    return None


def train_model():
    faces = []
    labels = []
    for emp_id in os.listdir(DATASET_DIR):
        emp_dir = os.path.join(DATASET_DIR, emp_id)
        if not os.path.isdir(emp_dir):
            continue
        for img_name in os.listdir(emp_dir):
            img_path = os.path.join(emp_dir, img_name)
            img = cv2.imread(img_path, cv2.IMREAD_GRAYSCALE)
            if img is not None:
                img = cv2.resize(img, (200, 200))
                faces.append(img)
                labels.append(int(emp_id))
    if len(faces) == 0:
        return False
    recognizer.train(faces, np.array(labels))
    recognizer.write(TRAINED_MODEL_PATH)
    return True


def get_departments():
    conn = get_db_connection()
    if not conn:
        return []
    cursor = conn.cursor()
    cursor.execute('SELECT DISTINCT department FROM employees ORDER BY department')
    depts = [row[0] for row in cursor.fetchall()]
    cursor.close()
    conn.close()
    return depts


# --- Routes ---

@app.route('/')
def index():
    return render_template('index.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        conn = get_db_connection()
        if not conn:
            flash('Database connection error', 'error')
            return render_template('login.html')
        cursor = conn.cursor(dictionary=True)
        cursor.execute('SELECT * FROM admins WHERE username = %s', (username,))
        admin = cursor.fetchone()
        cursor.close()
        conn.close()
        if admin and check_password(password, admin['password_hash']):
            session['admin_logged_in'] = True
            session['admin_username'] = username
            flash('Login successful!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid credentials', 'error')
    return render_template('login.html')


@app.route('/logout')
def logout():
    session.clear()
    flash('Logged out successfully', 'success')
    return redirect(url_for('login'))


@app.route('/dashboard')
@login_required
def dashboard():
    conn = get_db_connection()
    if not conn:
        return render_template('dashboard.html', stats={}, today_records=[])
    cursor = conn.cursor(dictionary=True)
    cursor.execute('SELECT COUNT(*) as total FROM employees')
    total_employees = cursor.fetchone()['total']
    cursor.execute('SELECT COUNT(*) as total FROM attendance WHERE date = %s', (date.today(),))
    today_attendance = cursor.fetchone()['total']
    cursor.execute("SELECT COUNT(*) as total FROM attendance WHERE date = %s AND status = 'Present'", (date.today(),))
    today_present = cursor.fetchone()['total']
    cursor.execute("""
        SELECT e.employee_id, e.first_name, e.last_name, e.department, e.designation,
               a.time_in, a.status
        FROM attendance a JOIN employees e ON a.employee_id = e.employee_id
        WHERE a.date = %s ORDER BY a.time_in DESC
    """, (date.today(),))
    today_records = cursor.fetchall()
    cursor.close()
    conn.close()
    stats = {
        'total_employees': total_employees,
        'today_attendance': today_attendance,
        'today_present': today_present,
        'departments': get_departments()
    }
    return render_template('dashboard.html', stats=stats, today_records=today_records)


@app.route('/register', methods=['GET', 'POST'])
@login_required
def register():
    if request.method == 'POST':
        emp_data = {
            'employee_id': request.form['employee_id'],
            'first_name': request.form['first_name'],
            'last_name': request.form['last_name'],
            'email': request.form['email'],
            'phone': request.form['phone'],
            'department': request.form['department'],
            'designation': request.form['designation'],
            'gender': request.form['gender'],
            'date_of_birth': request.form.get('date_of_birth'),
            'date_of_joining': request.form['date_of_joining'],
            'address': request.form.get('address', '')
        }
        conn = get_db_connection()
        if not conn:
            flash('Database connection error', 'error')
            return render_template('register.html')
        cursor = conn.cursor()
        try:
            cursor.execute("""
                INSERT INTO employees
                (employee_id, first_name, last_name, email, phone, department,
                 designation, gender, date_of_birth, date_of_joining, address)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                emp_data['employee_id'], emp_data['first_name'],
                emp_data['last_name'], emp_data['email'],
                emp_data['phone'], emp_data['department'],
                emp_data['designation'], emp_data['gender'],
                emp_data['date_of_birth'] or None,
                emp_data['date_of_joining'], emp_data['address']
            ))
            conn.commit()
            flash('Employee registered successfully! Now capture their face.', 'success')
            return redirect(url_for('capture_face', employee_id=emp_data['employee_id']))
        except Exception as e:
            conn.rollback()
            flash(f'Error: {str(e)}', 'error')
        finally:
            cursor.close()
            conn.close()
    return render_template('register.html')


@app.route('/capture_face/<employee_id>')
@login_required
def capture_face(employee_id):
    conn = get_db_connection()
    if not conn:
        flash('Database connection error', 'error')
        return redirect(url_for('register'))
    cursor = conn.cursor(dictionary=True)
    cursor.execute('SELECT id, first_name, last_name FROM employees WHERE employee_id = %s', (employee_id,))
    emp = cursor.fetchone()
    cursor.close()
    conn.close()
    if not emp:
        flash('Employee not found', 'error')
        return redirect(url_for('register'))
    return render_template('capture_face.html', employee=emp)


@app.route('/save_face_frame/<int:emp_id>', methods=['POST'])
@login_required
def save_face_frame(emp_id):
    data = request.get_json()
    if not data or 'image' not in data:
        return jsonify({'success': False})
    img_bytes = decode_image(data['image'])
    success = process_face_frame(img_bytes, emp_id)
    return jsonify({'success': success})


@app.route('/finish_capture/<int:emp_id>', methods=['POST'])
@login_required
def finish_capture(emp_id):
    ok = train_model()
    return jsonify({'success': ok})


@app.route('/mark_attendance', methods=['GET', 'POST'])
@login_required
def mark_attendance():
    emp_data = None
    if request.method == 'POST':
        method = request.form.get('method', 'face')
        if method == 'face':
            employee_id = request.form.get('recognized_id')
            if not employee_id:
                flash('Face not recognized. Try again or use Manual entry.', 'error')
                return render_template('mark_attendance.html', emp_data=None)
        else:
            employee_id = request.form.get('employee_id')
            if not employee_id:
                flash('Please enter Employee ID', 'error')
                return render_template('mark_attendance.html', emp_data=None)
        conn = get_db_connection()
        if not conn:
            flash('Database connection error', 'error')
            return render_template('mark_attendance.html', emp_data=None)
        cursor = conn.cursor(dictionary=True)
        cursor.execute('SELECT * FROM employees WHERE employee_id = %s', (employee_id,))
        emp = cursor.fetchone()
        if not emp:
            flash('Employee not found', 'error')
            cursor.close()
            conn.close()
            return render_template('mark_attendance.html', emp_data=None)
        current_time = datetime.now().time()
        today = date.today()
        cursor.execute('SELECT * FROM attendance WHERE employee_id = %s AND date = %s', (employee_id, today))
        existing = cursor.fetchone()
        late_threshold = datetime.strptime('09:15', '%H:%M').time()
        status = 'Present' if current_time <= late_threshold else 'Late'
        if existing:
            if existing['time_out'] is None:
                cursor.execute('UPDATE attendance SET time_out = %s WHERE id = %s', (current_time, existing['id']))
                conn.commit()
                message = f"Check-out: {emp['first_name']} {emp['last_name']} at {current_time.strftime('%H:%M:%S')}"
            else:
                message = f"Already marked. In: {existing['time_in']}, Out: {existing['time_out']}"
        else:
            cursor.execute("""
                INSERT INTO attendance (employee_id, date, time_in, status, marked_by)
                VALUES (%s, %s, %s, %s, %s)
            """, (employee_id, today, current_time, status, method.capitalize()))
            conn.commit()
            message = f"Check-in: {emp['first_name']} {emp['last_name']} at {current_time.strftime('%H:%M:%S')} ({status})"
        emp_data = emp
        cursor.close()
        conn.close()
        flash(message, 'success')
    return render_template('mark_attendance.html', emp_data=emp_data)


@app.route('/recognize_frame', methods=['POST'])
@login_required
def recognize_frame():
    data = request.get_json()
    if not data or 'image' not in data:
        return jsonify({'employee_id': None})
    img_bytes = decode_image(data['image'])
    emp_id = predict_face(img_bytes)
    return jsonify({'employee_id': emp_id})


@app.route('/employees')
@login_required
def employees_list():
    conn = get_db_connection()
    if not conn:
        return render_template('employees.html', employees=[])
    cursor = conn.cursor(dictionary=True)
    cursor.execute('SELECT * FROM employees ORDER BY employee_id')
    employees = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template('employees.html', employees=employees)


@app.route('/employee/<employee_id>')
@login_required
def employee_detail(employee_id):
    conn = get_db_connection()
    if not conn:
        return redirect(url_for('employees_list'))
    cursor = conn.cursor(dictionary=True)
    cursor.execute('SELECT * FROM employees WHERE employee_id = %s', (employee_id,))
    employee = cursor.fetchone()
    if not employee:
        flash('Employee not found', 'error')
        cursor.close()
        conn.close()
        return redirect(url_for('employees_list'))
    cursor.execute("SELECT * FROM attendance WHERE employee_id = %s ORDER BY date DESC LIMIT 30", (employee_id,))
    records = cursor.fetchall()
    cursor.execute("""
        SELECT COUNT(*) as total,
               SUM(CASE WHEN status = 'Present' THEN 1 ELSE 0 END) as present,
               SUM(CASE WHEN status = 'Late' THEN 1 ELSE 0 END) as late,
               SUM(CASE WHEN status = 'Absent' THEN 1 ELSE 0 END) as absent
        FROM attendance WHERE employee_id = %s
    """, (employee_id,))
    stats = cursor.fetchone()
    cursor.close()
    conn.close()
    return render_template('employee_detail.html', employee=employee, records=records, stats=stats)


@app.route('/delete_employee/<employee_id>', methods=['POST'])
@login_required
def delete_employee(employee_id):
    conn = get_db_connection()
    if not conn:
        return redirect(url_for('employees_list'))
    cursor = conn.cursor()
    cursor.execute('SELECT id FROM employees WHERE employee_id = %s', (employee_id,))
    emp = cursor.fetchone()
    if emp:
        emp_dir = os.path.join(DATASET_DIR, str(emp[0]))
        if os.path.exists(emp_dir):
            import shutil
            shutil.rmtree(emp_dir)
        cursor.execute('DELETE FROM employees WHERE employee_id = %s', (employee_id,))
        conn.commit()
        train_model()
        flash('Employee deleted successfully', 'success')
    cursor.close()
    conn.close()
    return redirect(url_for('employees_list'))


@app.route('/attendance_records')
@login_required
def attendance_records():
    conn = get_db_connection()
    if not conn:
        return render_template('attendance_records.html', records=[], departments=[])
    date_filter = request.args.get('date', date.today().isoformat())
    dept_filter = request.args.get('department', '')
    query = """
        SELECT a.*, e.first_name, e.last_name, e.department, e.designation
        FROM attendance a JOIN employees e ON a.employee_id = e.employee_id
        WHERE a.date = %s
    """
    params = [date_filter]
    if dept_filter:
        query += ' AND e.department = %s'
        params.append(dept_filter)
    query += ' ORDER BY e.first_name, a.time_in'
    cursor = conn.cursor(dictionary=True)
    cursor.execute(query, params)
    records = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template('attendance_records.html', records=records, selected_date=date_filter, departments=get_departments())


@app.route('/api/employee/<employee_id>')
def api_employee(employee_id):
    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Database error'}), 500
    cursor = conn.cursor(dictionary=True)
    cursor.execute('SELECT * FROM employees WHERE employee_id = %s', (employee_id,))
    emp = cursor.fetchone()
    cursor.close()
    conn.close()
    if not emp:
        return jsonify({'error': 'Not found'}), 404
    return jsonify(emp)


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
