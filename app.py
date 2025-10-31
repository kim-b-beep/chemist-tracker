import os
from flask import Flask, render_template, request, redirect, url_for, session, flash
import sqlite3
from datetime import datetime

app = Flask(__name__)
app.secret_key = 'secret123'

def get_db():
    conn = sqlite3.connect('chemist.db')
    conn.row_factory = sqlite3.Row
    return conn

@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        conn = get_db()
        cur = conn.cursor()
        cur.execute("INSERT INTO users (username, password) VALUES (?, ?)", (username, password))
        conn.commit()
        conn.close()
        flash('Registration successful. Please log in.')
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT * FROM users WHERE username=? AND password=?", (username, password))
        user = cur.fetchone()
        conn.close()
        if user:
            session['user_id'] = user['id']
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid credentials')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.pop('user_id', None)
    return redirect(url_for('login'))

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM medicines")
    medicines = cur.fetchall()
    cur.execute("SELECT SUM(total) as total_sales FROM transactions WHERE type='sale'")
    total_sales = cur.fetchone()['total_sales'] or 0
    cur.execute("SELECT SUM(total) as total_purchases FROM transactions WHERE type='purchase'")
    total_purchases = cur.fetchone()['total_purchases'] or 0
    profit = total_sales - total_purchases
    cur.execute("SELECT * FROM transactions ORDER BY date DESC LIMIT 5")
    transactions = cur.fetchall()
    conn.close()
    return render_template('dashboard.html', medicines=medicines, profit=profit, transactions=transactions)

@app.route('/add_medicine', methods=['POST'])
def add_medicine():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    name = request.form['name']
    category = request.form['category']
    batch_no = request.form['batch_no']
    expiry_date = request.form['expiry_date']
    quantity = int(request.form['quantity'])
    price_per_unit = float(request.form['price_per_unit'])
    conn = get_db()
    cur = conn.cursor()
    cur.execute("INSERT INTO medicines (name, category, batch_no, expiry_date, quantity, price_per_unit) VALUES (?, ?, ?, ?, ?, ?)",
                (name, category, batch_no, expiry_date, quantity, price_per_unit))
    conn.commit()
    conn.close()
    flash('Medicine added successfully')
    return redirect(url_for('dashboard'))

@app.route('/transaction', methods=['POST'])
def transaction():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    medicine_id = int(request.form['medicine_id'])
    t_type = request.form['type']
    qty = int(request.form['quantity'])
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT quantity, price_per_unit FROM medicines WHERE id=?", (medicine_id,))
    med = cur.fetchone()
    if not med:
        flash('Medicine not found')
        return redirect(url_for('dashboard'))
    current_qty, price = med['quantity'], med['price_per_unit']
    if t_type == 'sale' and qty > current_qty:
        flash('Not enough stock')
        return redirect(url_for('dashboard'))
    total = qty * price
    new_qty = current_qty - qty if t_type == 'sale' else current_qty + qty
    cur.execute("UPDATE medicines SET quantity=? WHERE id=?", (new_qty, medicine_id))
    cur.execute("INSERT INTO transactions (user_id, medicine_id, type, quantity, total, date) VALUES (?, ?, ?, ?, ?, ?)",
                (session['user_id'], medicine_id, t_type, qty, total, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
    conn.commit()
    conn.close()
    flash(f"{t_type.capitalize()} recorded successfully")
    return redirect(url_for('dashboard'))

@app.route('/transactions')
def transactions():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        SELECT t.id, m.name, t.type, t.quantity, t.total, t.date 
        FROM transactions t 
        JOIN medicines m ON t.medicine_id = m.id 
        ORDER BY t.date DESC
    """)
    transactions = cur.fetchall()
    conn.close()
    return render_template('transactions.html', transactions=transactions)

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=True)
