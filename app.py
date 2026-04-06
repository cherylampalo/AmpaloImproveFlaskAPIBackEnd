from flask import Flask, request, jsonify, url_for, send_from_directory
from flask_mysqldb import MySQL
from flask_bcrypt import Bcrypt
from flask_jwt_extended import JWTManager, create_access_token, jwt_required, decode_token, get_jwt_identity
from flask_mail import Mail, Message
from datetime import timedelta
import os

app = Flask(__name__, static_folder='static')

# ---------------- CONFIG ----------------
app.config['MYSQL_HOST'] = 'localhost'
app.config['MYSQL_USER'] = 'root'
app.config['MYSQL_PASSWORD'] = ''
app.config['MYSQL_DB'] = 'subjectdb'

app.config['JWT_SECRET_KEY'] = 'your_secret_key'
app.config['JWT_ACCESS_TOKEN_EXPIRES'] = timedelta(hours=1)

# Email config (example Gmail SMTP)
app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USERNAME'] = 'your_email@gmail.com'
app.config['MAIL_PASSWORD'] = 'your_email_password'

mysql = MySQL(app)
bcrypt = Bcrypt(app)
jwt = JWTManager(app)
mail = Mail(app)

UPLOAD_FOLDER = 'uploads'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

# ---------------- USER REGISTRATION ----------------
@app.route('/api/register', methods=['POST'])
def register():
    data = request.get_json()
    username = data['username']
    email = data['email']
    password = bcrypt.generate_password_hash(data['password']).decode('utf-8')

    cur = mysql.connection.cursor()
    cur.execute("INSERT INTO users (username, email, password, is_verified) VALUES (%s, %s, %s, %s)",
                (username, email, password, True))  # Auto-verify for now
    mysql.connection.commit()
    cur.close()

    # Try to send verification email (optional - won't fail registration if email fails)
    try:
        token = create_access_token(identity=email, expires_delta=timedelta(hours=24))
        verify_link = url_for('verify_email', token=token, _external=True)
        msg = Message('Verify Your Account', sender=app.config['MAIL_USERNAME'], recipients=[email])
        msg.body = f'Click the link to verify: {verify_link}'
        mail.send(msg)
    except Exception as e:
        print(f"Email sending failed: {e}")
        # Registration still succeeds even if email fails

    return jsonify({"message": "User registered successfully. You can now login."}), 201

# ---------------- EMAIL VERIFICATION ----------------
@app.route('/api/verify/<token>', methods=['GET'])
def verify_email(token):
    decoded = decode_token(token)
    email = decoded['sub']

    cur = mysql.connection.cursor()
    cur.execute("UPDATE users SET is_verified=%s WHERE email=%s", (True, email))
    mysql.connection.commit()
    cur.close()

    return jsonify({"message": "Account verified successfully"}), 200

# ---------------- LOGIN ----------------
@app.route('/api/login', methods=['POST'])
def login():
    data = request.get_json()
    email = data['email']
    password = data['password']

    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM users WHERE email=%s", [email])
    user = cur.fetchone()
    cur.close()

    if user and bcrypt.check_password_hash(user[2], password):
        if not user[3]:  # is_verified column
            return jsonify({"message": "Account not verified"}), 403
        token = create_access_token(identity=email)
        return jsonify({"token": token}), 200
    else:
        return jsonify({"message": "Invalid credentials"}), 401

# ---------------- LOGOUT ----------------
@app.route('/api/logout', methods=['POST'])
@jwt_required()
def logout():
    return jsonify({"message": "User logged out"}), 200

# ---------------- FORGOT PASSWORD ----------------
@app.route('/api/forgot-password', methods=['POST'])
def forgot_password():
    data = request.get_json()
    email = data['email']

    # Check if user exists
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM users WHERE email=%s", [email])
    user = cur.fetchone()
    cur.close()

    if not user:
        return jsonify({"message": "If this email exists, a reset link will be sent"}), 200

    try:
        token = create_access_token(identity=email, expires_delta=timedelta(hours=1))
        reset_link = url_for('reset_password', token=token, _external=True)
        msg = Message('Reset Your Password', sender=app.config['MAIL_USERNAME'], recipients=[email])
        msg.body = f'Click the link to reset password: {reset_link}'
        mail.send(msg)
    except Exception as e:
        print(f"Email sending failed: {e}")

    return jsonify({"message": "Password reset link sent"}), 200

@app.route('/api/reset-password/<token>', methods=['POST'])
def reset_password(token):
    decoded = decode_token(token)
    email = decoded['sub']

    data = request.get_json()
    new_password = bcrypt.generate_password_hash(data['password']).decode('utf-8')

    cur = mysql.connection.cursor()
    cur.execute("UPDATE users SET password=%s WHERE email=%s", (new_password, email))
    mysql.connection.commit()
    cur.close()

    return jsonify({"message": "Password updated successfully"}), 200

# ---------------- USER PROFILE ----------------
@app.route('/api/profile', methods=['PUT'])
@jwt_required()
def update_profile():
    current_user_email = get_jwt_identity()
    username = request.form.get('username')
    profile_pic = request.files.get('profile_pic')

    filename = None
    if profile_pic:
        filename = profile_pic.filename
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        profile_pic.save(filepath)

    cur = mysql.connection.cursor()
    cur.execute("UPDATE users SET username=%s, profile_pic=%s WHERE email=%s",
                (username, filename, current_user_email))
    mysql.connection.commit()
    cur.close()

    return jsonify({"message": "Profile updated"}), 200

# ---------------- SUBJECT CRUD WITH IMAGE ----------------
@app.route('/api/subjects', methods=['POST'])
@jwt_required()
def create_subject():
    section_code = request.form['section_code']
    description = request.form['description']
    units = request.form['units']
    image = request.files['image']

    filename = image.filename
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    image.save(filepath)

    cur = mysql.connection.cursor()
    cur.execute("INSERT INTO subjects (section_code, description, units, image) VALUES (%s, %s, %s, %s)",
                (section_code, description, units, filename))
    mysql.connection.commit()
    cur.close()

    return jsonify({"message": "Subject created with image"}), 201

@app.route('/api/subjects', methods=['GET'])
@jwt_required()
def get_subjects():
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM subjects")
    rows = cur.fetchall()
    cur.close()
    return jsonify([{"id": r[0], "section_code": r[1], "description": r[2], "units": r[3], "image": r[4]} for r in rows])

@app.route('/api/subjects/<int:id>', methods=['PUT'])
@jwt_required()
def update_subject(id):
    section_code = request.form['section_code']
    description = request.form['description']
    units = request.form['units']
    image = request.files.get('image')

    filename = None
    if image:
        filename = image.filename
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        image.save(filepath)

    cur = mysql.connection.cursor()
    cur.execute("UPDATE subjects SET section_code=%s, description=%s, units=%s, image=%s WHERE id=%s",
                (section_code, description, units, filename, id))
    mysql.connection.commit()
    cur.close()

    return jsonify({"message": "Subject updated"}), 200

@app.route('/api/subjects/<int:id>', methods=['DELETE'])
@jwt_required()
def delete_subject(id):
    cur = mysql.connection.cursor()
    cur.execute("DELETE FROM subjects WHERE id=%s", [id])
    mysql.connection.commit()
    cur.close()
    return jsonify({"message": "Subject deleted"}), 200

# ---------------- FRONTEND ROUTES ----------------
@app.route('/')
def index():
    return send_from_directory('static', 'index.html')

@app.route('/static/<path:path>')
def serve_static(path):
    return send_from_directory('static', path)

@app.route('/uploads/<filename>')
def serve_upload(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

# ---------------- USER PROFILE GET ----------------
@app.route('/api/profile', methods=['GET'])
@jwt_required()
def get_profile():
    # Get current user from JWT token
    current_user_email = get_jwt_identity()

    cur = mysql.connection.cursor()
    cur.execute("SELECT username, email, profile_pic FROM users WHERE email=%s", [current_user_email])
    user = cur.fetchone()
    cur.close()

    if user:
        return jsonify({
            "username": user[0],
            "email": user[1],
            "profile_pic": user[2]
        }), 200
    else:
        return jsonify({"message": "User not found"}), 404

# ---------------- MAIN ----------------
if __name__ == '__main__':
    app.run(port=5100, debug=True)
