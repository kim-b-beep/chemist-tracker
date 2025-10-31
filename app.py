from flask import Flask, render_template, request, redirect, url_for, session, flash
import sqlite3
from datetime import datetime
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import io, base64

app = Flask(__name__)
app.secret_key = "secret_key"

conn = sqlite3.connect("chemist.db", check_same_thread=False)
cursor = conn.cursor()

cursor.execute("""CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE, password TEXT)""")
cursor.execute("""CREATE TABLE IF NOT EXISTS medicines (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, category TEXT, batch_no TEXT, expiry_date TEXT, quantity INTEGER, price_per_unit REAL)""")
cursor.execute("""CREATE TABLE IF NOT EXISTS transactions (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, medicine_id INTEGER, type TEXT, quantity INTEGER, total REAL, date TEXT)""")
conn.commit()

cursor.execute("SELECT COUNT(*) FROM medicines")
if cursor.fetchone()[0]==0:
    sample=[("Paracetamol","Painkiller","B001","2025-12-31",50,0.5),
            ("Amoxicillin","Antibiotic","B002","2025-10-30",30,1.0),
            ("Cough Syrup","Cough","B003","2025-11-15",10,2.5)]
    cursor.executemany("INSERT INTO medicines (name,category,batch_no,expiry_date,quantity,price_per_unit) VALUES (?,?,?,?,?,?)",sample)
    conn.commit()

@app.route("/", methods=["GET","POST"])
def login():
    if request.method=="POST":
        username=request.form["username"]
        password=request.form["password"]
        cursor.execute("SELECT id FROM users WHERE username=? AND password=?",(username,password))
        user=cursor.fetchone()
        if user:
            session["user_id"]=user[0]
            return redirect(url_for("dashboard"))
        flash("Invalid username or password")
    return render_template("login.html")

@app.route("/register", methods=["POST"])
def register():
    username=request.form["username"]
    password=request.form["password"]
    try:
        cursor.execute("INSERT INTO users (username,password) VALUES (?,?)",(username,password))
        conn.commit()
        flash("User registered! You can now login")
    except:
        flash("Username already exists")
    return redirect(url_for("login"))

@app.route("/dashboard", methods=["GET","POST"])
def dashboard():
    if "user_id" not in session:
        return redirect(url_for("login"))
    if request.method=="POST":
        name=request.form["name"]
        category=request.form["category"]
        batch_no=request.form["batch_no"]
        expiry_date=request.form["expiry_date"]
        quantity=int(request.form["quantity"])
        price=float(request.form["price_per_unit"])
        cursor.execute("INSERT INTO medicines (name,category,batch_no,expiry_date,quantity,price_per_unit) VALUES (?,?,?,?,?,?)",
                       (name, category, batch_no, expiry_date, quantity, price))
        conn.commit()
        flash("Medicine added")
        return redirect(url_for("dashboard"))

    cursor.execute("SELECT * FROM medicines")
    medicines = cursor.fetchall()
    low_stock = [m[1] for m in medicines if m[5]<5]
    return render_template("dashboard.html", medicines=medicines, low_stock=low_stock)

@app.route("/delete_medicine/<int:med_id>")
def delete_medicine(med_id):
    cursor.execute("DELETE FROM medicines WHERE id=?",(med_id,))
    conn.commit()
    flash("Medicine deleted")
    return redirect(url_for("dashboard"))

@app.route("/transaction/<int:med_id>", methods=["GET","POST"])
def transaction(med_id):
    if "user_id" not in session:
        return redirect(url_for("login"))
    cursor.execute("SELECT * FROM medicines WHERE id=?",(med_id,))
    med=cursor.fetchone()
    if request.method=="POST":
        qty=int(request.form["quantity"])
        trans_type=request.form["type"]
        current_qty=med[5]
        price=med[6]
        if trans_type=="sale" and qty>current_qty:
            flash("Not enough stock")
            return redirect(url_for("dashboard"))
        total=qty*price
        new_qty=current_qty-qty if trans_type=="sale" else current_qty+qty
        cursor.execute("UPDATE medicines SET quantity=? WHERE id=?",(new_qty,med_id))
        cursor.execute("INSERT INTO transactions (user_id,medicine_id,type,quantity,total,date) VALUES (?,?,?,?,?,?)",
                       (session["user_id"],med_id,trans_type,qty,total,datetime.now().strftime("%Y-%m-%d")))
        conn.commit()
        flash(f"{trans_type.capitalize()} transaction added")
        return redirect(url_for("dashboard"))
    return render_template("transactions.html", med=med)

@app.route("/transactions")
def transactions():
    if "user_id" not in session:
        return redirect(url_for("login"))
    cursor.execute("""SELECT t.id, m.name, t.type, t.quantity, t.total, t.date 
                      FROM transactions t JOIN medicines m ON t.medicine_id=m.id 
                      ORDER BY t.date DESC""")
    trans=cursor.fetchall()
    return render_template("transactions.html", transactions=trans)

@app.route("/monthly_profit")
def monthly_profit():
    if "user_id" not in session:
        return redirect(url_for("login"))
    cursor.execute("SELECT strftime('%Y-%m', date), SUM(total) FROM transactions WHERE type='sale' GROUP BY strftime('%Y-%m', date)")
    data=cursor.fetchall()
    months=[d[0] for d in data]
    profits=[d[1] for d in data]

    plt.figure(figsize=(8,4))
    plt.bar(months, profits, color='green')
    plt.xlabel("Month")
    plt.ylabel("Profit")
    plt.title("Monthly Profit from Sales")
    plt.tight_layout()

    img=io.BytesIO()
    plt.savefig(img, format='png')
    img.seek(0)
    plot_url=base64.b64encode(img.getvalue()).decode()
    return render_template("monthly_profit.html", plot_url=plot_url)

@app.route("/logout")
def logout():
    session.pop("user_id", None)
    return redirect(url_for("login"))

if __name__=="__main__":
    app.run(debug=True)
