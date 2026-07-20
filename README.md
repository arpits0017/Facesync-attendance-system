# Face Recognition Attendance System

A web-based attendance management system using face recognition technology, built with Python Flask, OpenCV, and MySQL.

## Features

- **Employee Registration**: Register employees with personal and work details
- **Face Registration**: Capture face samples via webcam for each employee
- **Face Recognition Attendance**: Mark attendance automatically via face recognition
- **Manual Attendance**: Fallback manual attendance by Employee ID
- **Attendance Reports**: View and filter attendance records by date and department
- **Employee Management**: View, edit, and delete employee records
- **Check-in / Check-out**: Supports both entry and exit time tracking
- **Late Detection**: Automatically marks late arrivals (after 9:15 AM)

## Prerequisites

- Python 3.8+
- MySQL Server
- Webcam

## Installation

### 1. Clone / Navigate to project

```bash
cd face_attendance_system
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure MySQL

Edit `database/db_config.py` to set your MySQL credentials:

```python
DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',
    'password': 'your_password',
    'database': 'face_attendance_db'
}
```

### 4. Run setup

```bash
python setup.py
```

This will:
- Create the database and tables
- Create a default admin account
- Download face detection model

### 5. Start the application

```bash
python app.py
```

Open your browser and navigate to: `http://localhost:5000`

## Default Admin Credentials

- **Username**: admin
- **Password**: admin123

## Usage

1. **Login** with admin credentials
2. **Register employees** with their details (ID, name, department, etc.)
3. **Capture face** samples for each employee via webcam
4. **Mark attendance** via face recognition or manual ID entry
5. **View records** filtered by date and department

## Database Schema

- `employees` - Employee personal and work information
- `attendance` - Daily attendance records (check-in/check-out)
- `admins` - Admin login credentials

## Project Structure

```
face_attendance_system/
├── app.py                 # Main Flask application
├── setup.py               # Database and project setup
├── requirements.txt       # Python dependencies
├── database/
│   ├── schema.sql         # MySQL schema
│   └── db_config.py       # Database configuration
├── static/
│   └── style.css          # Stylesheet
├── templates/             # HTML templates
│   ├── base.html
│   ├── index.html
│   ├── login.html
│   ├── dashboard.html
│   ├── register.html
│   ├── mark_attendance.html
│   ├── employees.html
│   ├── employee_detail.html
│   └── attendance_records.html
├── dataset/               # Face images (per employee)
├── haarcascade/           # Face detection model
└── attendance_records/    # Backup records
```
