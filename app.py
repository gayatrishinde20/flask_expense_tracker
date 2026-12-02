from flask import Flask, render_template, request,url_for,make_response,flash,redirect,Response
from flask_sqlalchemy import SQLAlchemy
from datetime import date,datetime,date as dt_date
from sqlalchemy import func
 
app = Flask(__name__)

app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///expenses.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SECRET_KEY'] = 'my-secret-key'
db= SQLAlchemy(app)


class Expense(db.Model):
    id=db.Column(db.Integer,primary_key=True)
    description = db.Column(db.String(120),nullable=False)
    amount = db.Column(db.Float,nullable=False)
    category = db.Column(db.String(50),nullable=False)
    date = db.Column(db.Date, nullable=False, default=date.today)


class Budget(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    month = db.Column(db.String(7), nullable=False)  
    category = db.Column(db.String(50), nullable=False)
    amount = db.Column(db.Float, nullable=False)

    __table_args__ = (
        db.UniqueConstraint(
            'month',
            'category',
            name='unique_month_category_budget'
        ),
    )


with app.app_context():
    db.create_all()

CATEGORIES = ['Food','Transport','Rent','Utilities','Health']


def parse_date_or_none(s: str):
    if not s:
        return None
    try:
        return datetime.strptime(s, "%Y-%m-%d").date()
    except ValueError:
        return None





@app.route("/")
def index():

    # 1. Read query string
    start_str = (request.args.get("start") or "").strip()
    end_str = (request.args.get("end") or "").strip()
    selected_category = (request.args.get("category") or "").strip()

    # 2. Parse dates
    start_date = parse_date_or_none(start_str)
    end_date = parse_date_or_none(end_str)

    # 3. Check date validation
    if start_date and end_date and end_date < start_date:
        flash("End date cannot be before start date", "error")
        start_date = end_date = None
        start_str = end_str = ""

    # 4. Create query
    q = Expense.query

    # 5. Apply start date filter
    if start_date:
        q = q.filter(Expense.date >= start_date)

    # 6. Apply end date filter
    if end_date:
        q = q.filter(Expense.date <= end_date)

    if selected_category:
        q= q.filter(Expense.category == selected_category)


    # 7. Get filtered expenses
    expenses = q.order_by(
        Expense.date.desc(),
        Expense.id.desc()
    ).all()

    # 8. Calculate filtered total
    total = round(sum(e.amount for e in expenses), 2)

    cat_q = db.session.query(Expense.category, func.sum(Expense.amount))

    if start_date:
        cat_q = cat_q.filter(Expense.date >= start_date)

    if end_date:
        cat_q = cat_q.filter(Expense.date <= end_date )

    if selected_category:
        cat_q = cat_q.filter(Expense.category == selected_category)

    cat_rows = cat_q.group_by(Expense.category).all()
    print(cat_rows)
    cat_labels = [c for c, _ in cat_rows]
    cat_values = [round(float(s or 0),2) for _, s in cat_rows]


     # day chart
    day_q = db.session.query(Expense.date, func.sum(Expense.amount))
    
    if start_date:
            day_q = day_q.filter(Expense.date >= start_date)
    
    if end_date:
            day_q = day_q.filter(Expense.date <= end_date )
    
    if selected_category:
            day_q = day_q.filter(Expense.category == selected_category)
    
    day_rows = day_q.group_by(Expense.category).order_by(Expense.date).all()
    print(cat_rows)
    day_labels = [d.isoformat() for d, _ in day_rows]
    day_values = [round(float(s or 0),2) for _, s in day_rows]
    

    
    

    return render_template(
        "index.html",
        categories=CATEGORIES,
        today=date.today().isoformat(),
        expenses=expenses,
        total=total,
        start_str=start_str,
        end_str=end_str,
        selected_category=selected_category,
        cat_labels=cat_labels,
        cat_values=cat_values,
        day_labels=day_labels,
        day_values=day_values
    )


@app.route("/add",methods=['POST'])
def add():
    description = (request.form.get("description") or "").strip()
    amount_str = (request.form.get("amount") or "").strip() 
    category = (request.form.get("category") or "").strip() 
    date_str = (request.form.get("date") or "").strip() 

    if not description or not amount_str or not category:
        flash("please fill description,amount, and category", "error")
        return redirect(url_for("index"))

    try:
        amount = float(amount_str)
        if amount <= 0:
            raise ValueError

    except ValueError:
       flash("Amount must be a positive number","error")
       return redirect(url_for("index"))

    try:
        d = datetime.strptime(date_str,"%Y-%m-%d").date() if date_str else date.today()
    except ValueError:
        d = date.today()

    e= Expense(description=description,amount=amount,category=category,date=d)
    db.session.add(e)
    db.session.commit()

    flash("Expense added","success")
    return redirect(url_for("index"))

@app.route('/delete/<int:expense_id>',methods=['POST'])
def delete(expense_id):
    e = Expense.query.get_or_404(expense_id)
    db.session.delete(e)
    db.session.commit()
    flash("Expense deleted", "success")
    return redirect(url_for("index"))

@app.route('/edit/<int:expense_id>',methods=['GET'])
def edit(expense_id):
    e = Expense.query.get_or_404(expense_id)

    return render_template("edit.html", expense=e, categories=CATEGORIES, today=dt_date.today().isoformat())


@app.route('/edit/<int:expense_id>',methods=['POST'])
def edit_post(expense_id):
    e = Expense.query.get_or_404(expense_id)



    description = (request.form.get("description") or "").strip()
    amount_str = (request.form.get("amount") or "").strip()
    category = (request.form.get("category") or "").strip()
    date_str = (request.form.get("date") or "").strip()

    if not description or not amount_str or not category:
        flash("please fill description, amount, and category", "error")
        return redirect(url_for("edit", expense_id=expense_id))

    try:
        amount = float(amount_str)
        if amount <= 0:
            raise ValueError
    except ValueError:
        flash("Amount must be a positive number", "error")
        return redirect(url_for("edit", expense_id=expense_id))

    try:
        d = datetime.strptime(date_str,"%Y-%m-%d").date() if date_str else dt_date.today()
    except ValueError:
        d = dt_date.today()



    e.description = description  
    e.amount = amount
    e.category = category
    e.date = d

    db.session.commit()  
    flash("Expense updated","success")
    return redirect(url_for("index"))  
        


    return render_template("edit.html", expense=e, categories=CATEGORIES, today=dt_date.today().isoformat())



@app.route("/budget", methods=["GET", "POST"])
def budget():

    if request.method == "POST":

        month = (request.form.get("month") or "").strip()
        overall = (request.form.get("overall") or "").strip()

        # Validate month
        try:
            datetime.strptime(month, "%Y-%m")
        except ValueError:
            flash("Please select a valid month.", "error")
            return redirect(url_for("budget"))

        # Collect all budget values
        budget_values = {"Overall": overall}

        for category in CATEGORIES:
            budget_values[category] = (
                request.form.get(f"budget_{category}") or ""
            ).strip()

        try:
            for category, value in budget_values.items():

                if not value:
                    continue

                amount = float(value)

                if amount <= 0:
                    raise ValueError

                existing = Budget.query.filter_by(
                    month=month,
                    category=category
                ).first()

                if existing:
                    existing.amount = amount
                else:
                    new_budget = Budget(
                        month=month,
                        category=category,
                        amount=amount
                    )
                    db.session.add(new_budget)

            db.session.commit()

            flash("Monthly budget saved successfully!", "success")
            return redirect(url_for("budget"))

        except ValueError:
            db.session.rollback()
            flash("Please enter valid positive budget amounts.", "error")
            return redirect(url_for("budget"))

    

    
    # GET request - Display saved budgets
    selected_month = (
        request.args.get("month")
        or date.today().strftime("%Y-%m")
    )

    saved_budgets = Budget.query.filter_by(
        month=selected_month
    ).all()

    # Calculate actual spending for selected month
    start_date = datetime.strptime(
        selected_month, "%Y-%m"
    ).date().replace(day=1)

    if start_date.month == 12:
        end_date = start_date.replace(
            year=start_date.year + 1,
            month=1
        )
    else:
        end_date = start_date.replace(
            month=start_date.month + 1
        )

    actual_spending = db.session.query(
        Expense.category,
        func.sum(Expense.amount)
    ).filter(
        Expense.date >= start_date,
        Expense.date < end_date
    ).group_by(
        Expense.category
    ).all()

    actual_data = {
        category: float(total or 0)
        for category, total in actual_spending
    }

    budget_data = {
        b.category: b.amount
        for b in saved_budgets
    }

    return render_template(
        "budget.html",
        categories=CATEGORIES,
        selected_month=selected_month,
        budget_data=budget_data,
        actual_data=actual_data
    )



@app.route("/export.csv")
def export_csv():

  # 1. Read query string
     start_str = (request.args.get("start") or "").strip()
     end_str = (request.args.get("end") or "").strip()
     selected_category = (request.args.get("category") or "").strip()
 
     # 2. Parse dates
     start_date = parse_date_or_none(start_str)
     end_date = parse_date_or_none(end_str)

     # 4. Create query
     q = Expense.query
     
         # 5. Apply start date filter
     if start_date:
        q = q.filter(Expense.date >= start_date)
     
         # 6. Apply end date filter
     if end_date:
        q = q.filter(Expense.date <= end_date)
     
     if selected_category:
        q= q.filter(Expense.category == selected_category)

     expenses = q.order_by(Expense.date,Expense.id).all()

     lines = ["date, description, category, amount"]

     for e in expenses:
         lines.append(f"{e.date.isoformat()}, {e.description}, {e.category}, {e.amount:.2f}")
     csv_data = "\n".join(lines)


     fname_start = start_str or "all"
     fname_end = end_str or "all"
     filename = f"expenses_{fname_start}_to_{fname_end}.csv"


     return Response (
        csv_data,
        headers = {
            "Content-Type":"text/csv",
            "Content-Disposition": f'attachment; filename="{filename}"'        
        }
     )

 
    

@app.route("/report")
def report():

    selected_month = (
        request.args.get("month")
        or date.today().strftime("%Y-%m")
    )

    try:
        start_date = datetime.strptime(
            selected_month, "%Y-%m"
        ).date()
    except ValueError:
        selected_month = date.today().strftime("%Y-%m")
        start_date = date.today().replace(day=1)

    start_date = start_date.replace(day=1)

    if start_date.month == 12:
        end_date = start_date.replace(
            year=start_date.year + 1, month=1
        )
    else:
        end_date = start_date.replace(
            month=start_date.month + 1
        )

    monthly_expenses = Expense.query.filter(
        Expense.date >= start_date,
        Expense.date < end_date
    ).all()

    total_expenses = sum(
        expense.amount for expense in monthly_expenses
    )

    category_totals = {}

    for expense in monthly_expenses:
        category_totals[expense.category] = (
            category_totals.get(expense.category, 0)
            + expense.amount
        )

    if category_totals:
        highest_category = max(
            category_totals,
            key=category_totals.get
        )
    else:
        highest_category = "No expenses"

    days_in_month = (end_date - start_date).days

    average_daily = total_expenses / days_in_month

   
    # Daily expense trend
    daily_rows = db.session.query(
        Expense.date,
        func.sum(Expense.amount)
    ).filter(
        Expense.date >= start_date,
        Expense.date < end_date
    ).group_by(
        Expense.date
    ).order_by(
        Expense.date
    ).all()

    daily_labels = [
        day.strftime("%d %b")
        for day, total in daily_rows
    ]

    daily_values = [
        round(float(total or 0), 2)
        for day, total in daily_rows
    ]

    return render_template(
        "report.html",
        selected_month=selected_month,
        total_expenses=total_expenses,
        highest_category=highest_category,
        average_daily=average_daily,
        daily_labels=daily_labels,
        daily_values=daily_values
    )


if __name__ == "__main__":
    app.run(debug=True, port=5000)