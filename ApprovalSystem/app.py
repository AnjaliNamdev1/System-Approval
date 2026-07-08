from flask import Flask, render_template, request, redirect, url_for, session, flash
from psycopg2.extras import RealDictCursor
from config import Config
from database import get_db_connection, init_db
from datetime import datetime
from flask_mail import Mail, Message

app = Flask(__name__)
app.config.from_object(Config)


ALLOWED_ROLES = ['Employee', 'Level 1 Approver', 'Level 2 Approver', 'Admin']
mail = Mail(app)

def send_email(recipient_email, recipient_role, subject, detail_body):
    msg = Message(subject=subject, recipients=[recipient_email])
    msg.body = detail_body

    try:
        mail.send(msg)
        print("\n" + "- " * 20)
        print(f"SMTP NOTIFICATION -> [ROLE: {recipient_role}]")
        print(f"SUBJECT: {subject}")
        print(f"BODY: {detail_body}")
        print(f"Mail dispatched successfully to {recipient_email}")
        print("- " * 20 + "\n")
    except Exception as e:
        print("Error sending email: " + str(e))


@app.route('/')
def index():
    return redirect(url_for('dashboard')) if 'user_id' in session else redirect(url_for('login'))


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        conn = get_db_connection()
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        cursor.execute('SELECT * FROM web_users WHERE username = %s AND password = %s;', (username, password))
        user = cursor.fetchone()
        cursor.close()
        conn.close()

        if user:
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['role'] = user['role']
            return redirect(url_for('dashboard'))

        flash('Invalid credentials.', 'danger')
    return render_template('login.html')


@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        username = request.form['username'].strip()
        password = request.form['password']
        role = request.form['role']

        if role not in ALLOWED_ROLES:
            flash('Invalid role modification attempt.', 'danger')
            return redirect(url_for('signup'))

        if not username or not password:
            flash('All credential spaces must be filled out.', 'danger')
            return redirect(url_for('signup'))

        conn = get_db_connection()
        cursor = conn.cursor()

        try:
            cursor.execute('''
                INSERT INTO web_users (username, password, role) 
                VALUES (%s, %s, %s);
            ''', (username, password, role))
            conn.commit()
            flash('Account created successfully! Please log in.', 'success')
            return redirect(url_for('login'))
        except Exception as e:
            conn.rollback()
            flash('Username is already taken. Please try another name.', 'danger')
        finally:
            cursor.close()
            conn.close()

    return render_template('signup.html', roles=ALLOWED_ROLES)


@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    role = session['role']
    user_id = session['user_id']
    conn = get_db_connection()
    cursor = conn.cursor(cursor_factory=RealDictCursor)

    if role == 'Employee':
        cursor.execute('SELECT * FROM web_requests WHERE employee_id = %s ORDER BY id DESC;', (user_id,))
    elif role == 'Level 1 Approver':
        cursor.execute('''
            SELECT r.*, u.username as employee_name 
            FROM web_requests r
            JOIN web_users u ON r.employee_id = u.id
            WHERE r.status = 'Pending L1' 
            ORDER BY r.id DESC;
        ''')
    elif role == 'Level 2 Approver':
        cursor.execute('''
            SELECT r.*, u.username as employee_name 
            FROM web_requests r
            JOIN web_users u ON r.employee_id = u.id
            WHERE r.status = 'Pending L2' 
            ORDER BY r.id DESC;
        ''')
    elif role == 'Admin':
        cursor.execute('''
            SELECT r.*, u.username as employee_name 
            FROM web_requests r
            JOIN web_users u ON r.employee_id = u.id
            ORDER BY r.id DESC;
        ''')
    else:
        cursor.execute('SELECT * FROM web_requests WHERE 1=0;')
        flash("Warning: Your account role is not recognized by the system configuration.", "danger")

    requests_data = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template('dashboard.html', requests=requests_data, role=role)


@app.route('/create', methods=['GET', 'POST'])
def create_request():
    if 'user_id' not in session or session['role'] != 'Employee':
        return "Access Forbidden", 403

    if request.method == 'POST':
        title = request.form['title']
        description = request.form['description']
        amount = float(request.form['amount'])
        date = request.form['date']

        conn = get_db_connection()
        cursor = conn.cursor(cursor_factory=RealDictCursor)

        if amount <= 5000:
            status = 'Approved'
            send_email(session['username'], 'Employee', 'Request Approved Automatically',
                            f"Your submission '{title}' for AED {amount:.2f} has auto-resolved.")
        else:
            status = 'Pending L1'
            # send mail to emp
            send_email(session['username'], 'Employee', 'Request Submitted Successfully',
                            f"Your request '{title}' for AED {amount:.2f} has been submitted and is currently awaiting Level 1 review.")
            # send mail to L1
            cursor.execute("SELECT username FROM web_users WHERE role = 'Level 1 Approver';")
            approvers = cursor.fetchall()
            for approver in approvers:
                send_email(approver['username'], 'Level 1 Approver', 'New Request Awaiting Your Review',
                                f"A new request '{title}' for AED {amount:.2f} submitted by {session['username']} requires your validation.")

        cursor.execute('''
            INSERT INTO web_requests (title, description, amount, date, status, employee_id)
            VALUES (%s, %s, %s, %s, %s, %s);
        ''', (title, description, amount, date, status, session['user_id']))
        conn.commit()
        cursor.close()
        conn.close()

        flash('New validation request compiled.')
        return redirect(url_for('dashboard'))

    today_date = datetime.today().strftime('%Y-%m-%d')

    return render_template('create_request.html', today=today_date)


@app.route('/action/<int:request_id>/<string:action>')
def handle_action(request_id, action):
    if 'user_id' not in session:
        return redirect(url_for('login'))

    role = session['role']
    conn = get_db_connection()
    cursor = conn.cursor(cursor_factory=RealDictCursor)

    cursor.execute('''
            SELECT r.*, u.username as employee_email 
            FROM web_requests r
            JOIN web_users u ON r.employee_id = u.id
            WHERE r.id = %s;
        ''', (request_id,))
    req = cursor.fetchone()

    if not req:
        cursor.close()
        conn.close()
        return "Transaction Request Entry Not Located", 404

    current_status = req['status']
    next_status = current_status

    if role == 'Level 1 Approver' and current_status == 'Pending L1':
        if action == 'approve':
            next_status = 'Pending L2'

            # Notify the Employee that L1 has approved it
            send_email(req['employee_email'], 'employee', 'Request Update: Approved by Level 1',
                            f"Your request '{req['title']}' has cleared Level 1 review and is now moving to Level 2 review.")

            # Send alert to Level 2 Approvers
            cursor.execute("SELECT username FROM web_users WHERE role = 'Level 2 Approver';")
            l2_approvers = cursor.fetchall()
            for l2 in l2_approvers:
                send_email(l2['username'], 'Level 2 Approver', 'Level 2 Pending Request Entry',
                                f"Request Entry '{req['title']}' (AED {req['amount']:.2f}) has been approved by Level 1 and expects Level 2 approval.")


        elif action == 'reject':
            next_status = 'Rejected'
            # Rejection goes ONLY to the Employee
            send_email(req['employee_email'], 'Employee', 'Submission Rejection Alert',
                            f"Your request '{req['title']}' was rejected at Level 1 review.")

    elif role == 'Level 2 Approver' and current_status == 'Pending L2':
        if action == 'approve':
            next_status = 'Approved'
            send_email(req['employee_email'], 'Employee', 'Final Approval Successful',
                            f"Your request '{req['title']}' received final approval from Level 2 and is now fully completed.")
        elif action == 'reject':
            next_status = 'Rejected'
            # Rejection goes ONLY to the Employee
            send_email(req['employee_email'], 'Employee', 'Submission Rejection Alert',
                            f"Your request '{req['title']}' was rejected at the Level 2.")

    cursor.execute('UPDATE web_requests SET status = %s WHERE id = %s;', (next_status, request_id))
    conn.commit()
    cursor.close()
    conn.close()

    flash(f"Record processed successfully. Status: {next_status}")
    return redirect(url_for('dashboard'))


@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))


if __name__ == '__main__':
    init_db()
    app.run(debug=True)
