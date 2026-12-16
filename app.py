import csv
import io
import os
import secrets
from datetime import date
from decimal import Decimal, InvalidOperation
from functools import wraps

from flask import (
    Flask,
    abort,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    Response,
    session,
    url_for,
)

from database.db import (
    add_expense as insert_expense,
    add_recurring_expense,
    close_db,
    create_user,
    delete_expense as delete_expense_record,
    get_categories,
    get_dashboard_stats,
    get_expense,
    get_user_by_id,
    get_user_by_email,
    init_db,
    list_budgets,
    list_expenses,
    list_recurring_expenses,
    PAYMENT_METHODS,
    seed_db,
    sum_by_category,
    sum_by_month,
    update_expense,
    upsert_budget,
    verify_user,
)

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-key-change-in-production")
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
)


@app.teardown_appcontext
def teardown_database(exception=None):
    close_db()

with app.app_context():
    init_db()
    seed_db()


# ------------------------------------------------------------------ #
# Routes                                                              #
# ------------------------------------------------------------------ #


def get_csrf_token():
    token = session.get("csrf_token")
    if not token:
        token = secrets.token_hex(32)
        session["csrf_token"] = token
    return token


@app.context_processor
def inject_globals():
    return {
        "csrf_token": get_csrf_token(),
        "current_user": (
            get_user_by_id(session["user_id"]) if session.get("user_id") else None
        ),
    }


@app.before_request
def protect_post_requests():
    if request.method == "POST":
        submitted = request.form.get("csrf_token")
        if request.is_json:
            submitted = request.headers.get("X-CSRF-Token")
        if not submitted or not secrets.compare_digest(submitted, get_csrf_token()):
            if request.is_json:
                return jsonify(
                    error="Security token expired. Refresh the page and try again."
                ), 403
            abort(403)


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            if request.is_json:
                return jsonify(error="Your session expired. Sign in again."), 401
            flash("Please sign in to continue.")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


def parse_rupees(value):
    try:
        amount = Decimal(str(value).strip())
        paise = int((amount * 100).quantize(Decimal("1")))
    except (InvalidOperation, ValueError):
        return None
    return paise if paise > 0 else None


def valid_category(category_id, user_id):
    return any(
        category["id"] == category_id
        for category in get_categories(user_id)
    )


def valid_expense_date(value):
    try:
        date.fromisoformat(value)
        return True
    except (TypeError, ValueError):
        return False


@app.route("/")
def landing():
    return render_template("landing.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if session.get("user_id"):
        return redirect(url_for("landing"))

    if request.method == "GET":
        return render_template("register.html")

    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip()
    password = request.form.get("password", "")
    confirm_password = request.form.get("confirm_password", "")

    if not name:
        return render_template(
            "register.html", error="Please enter your name.", name=name, email=email
        )

    if "@" not in email or "." not in email.split("@")[-1] or email.startswith("@") or email.endswith("@"):
        return render_template(
            "register.html", error="Please enter a valid email address.", name=name, email=email
        )

    if len(password) < 8:
        return render_template(
            "register.html", error="Password must be at least 8 characters.", name=name, email=email
        )

    if password != confirm_password:
        return render_template(
            "register.html", error="Passwords do not match.", name=name, email=email
        )

    if get_user_by_email(email):
        return render_template(
            "register.html", error="An account with that email already exists.", name=name, email=email
        )

    create_user(name, email, password)
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_id"):
        return redirect(url_for("profile"))

    if request.method == "GET":
        return render_template("login.html")

    email = request.form.get("email", "").strip()
    password = request.form.get("password", "")

    user = verify_user(email, password)
    if user is None:
        return render_template(
            "login.html", error="Invalid email or password.", email=email
        )

    session.clear()
    session["user_id"] = user["id"]
    session["name"] = user["name"]
    return redirect(url_for("profile"))


@app.route("/terms")
def terms():
    return render_template("terms.html")


@app.route("/privacy")
def privacy():
    return render_template("privacy.html")


# ------------------------------------------------------------------ #
# Account and application routes                                       #
# ------------------------------------------------------------------ #

@app.route("/logout")
def logout():
    session.clear()
    flash("You have been signed out.")
    return redirect(url_for("login"))


@app.route("/profile")
@login_required
def profile():
    user_id = session["user_id"]
    date_from = request.args.get("date_from", "")
    date_to = request.args.get("date_to", "")
    category_id = request.args.get("category_id", type=int)
    min_amount = request.args.get("min_amount", type=float)
    max_amount = request.args.get("max_amount", type=float)
    search = request.args.get("search", "").strip()
    sort = request.args.get("sort", "date_desc")
    page = request.args.get("page", 1, type=int)
    per_page = 10
    offset = max(page - 1, 0) * per_page

    min_paise = int(min_amount * 100) if min_amount is not None else None
    max_paise = int(max_amount * 100) if max_amount is not None else None
    expenses, total = list_expenses(
        user_id,
        date_from=date_from or None,
        date_to=date_to or None,
        category_id=category_id,
        min_amount=min_paise,
        max_amount=max_paise,
        search=search,
        sort=sort,
        limit=per_page,
        offset=offset,
    )
    stats = get_dashboard_stats(user_id)
    category_totals = sum_by_category(user_id)
    monthly_totals = sum_by_month(user_id, months=24)
    category_chart_data = [
        {"name": row["name"], "color": row["color"], "total": row["total"]}
        for row in category_totals
    ]
    totals_by_month = {row["month"]: row["total"] for row in monthly_totals}
    current_month_index = date.today().year * 12 + date.today().month - 1
    month_chart_data = []
    for month_offset in range(5, -1, -1):
        month_index = current_month_index - month_offset
        year, month_number = divmod(month_index, 12)
        month_key = f"{year:04d}-{month_number + 1:02d}"
        month_chart_data.append({
            "month": month_key,
            "total": totals_by_month.get(month_key, 0),
        })
    budgets = list_budgets(user_id)
    recurring = list_recurring_expenses(user_id)
    pages = max(1, (total + per_page - 1) // per_page)
    return render_template(
        "profile.html",
        user=get_user_by_id(user_id),
        stats=stats,
        expenses=expenses,
        categories=get_categories(user_id),
        category_totals=category_chart_data,
        monthly_totals=month_chart_data,
        budgets=budgets,
        recurring=recurring,
        page=page,
        pages=pages,
        filters={
            "date_from": date_from,
            "date_to": date_to,
            "category_id": category_id,
            "search": search,
            "sort": sort,
            "min_amount": request.args.get("min_amount", ""),
            "max_amount": request.args.get("max_amount", ""),
        },
    )


@app.route("/expenses/add", methods=["GET", "POST"])
@login_required
def add_expense():
    user_id = session["user_id"]
    categories = get_categories(user_id)

    if request.method == "GET":
        return render_template(
            "expense_form.html",
            mode="add",
            categories=categories,
            expense={"expense_date": date.today().isoformat()},
        )

    if request.is_json:
        payload = request.get_json(silent=True) or {}
    else:
        payload = request.form

    amount = parse_rupees(payload.get("amount"))
    category_id = payload.get("category_id")
    try:
        category_id = int(category_id)
    except (TypeError, ValueError):
        category_id = None
    description = str(payload.get("description", "")).strip()
    expense_date = str(payload.get("expense_date", "")).strip()
    payment_method = str(payload.get("payment_method", "")).strip()

    error = None
    if amount is None:
        error = "Enter a positive amount."
    elif not category_id or not valid_category(category_id, user_id):
        error = "Select a valid category."
    elif not expense_date or not valid_expense_date(expense_date):
        error = "Enter a valid date."
    elif payment_method not in PAYMENT_METHODS[:-1]:
        error = "Select a valid payment method."

    if error:
        if request.is_json:
            return jsonify(error=error), 400
        return render_template(
            "expense_form.html",
            mode="add",
            categories=categories,
            expense={
                "amount": payload.get("amount"),
                "category_id": category_id,
                "description": description,
                "expense_date": expense_date,
                "payment_method": payment_method,
            },
            error=error,
        ), 400

    expense_id = insert_expense(
        user_id, category_id, amount, description, expense_date, payment_method
    )
    if request.is_json:
        expense = get_expense(expense_id, user_id)
        return jsonify(
            id=expense["id"],
            amount=expense["amount"],
            category=expense["category_name"],
            payment_method=expense["payment_method"],
            expense_date=expense["expense_date"],
            description=expense["description"],
        ), 201
    flash("Expense added.")
    return redirect(url_for("profile"))


@app.route("/expenses/<int:id>/edit", methods=["GET", "POST"])
@login_required
def edit_expense(id):
    user_id = session["user_id"]
    expense = get_expense(id, user_id)
    if expense is None:
        abort(404)
    categories = get_categories(user_id)

    if request.method == "GET":
        return render_template(
            "expense_form.html",
            mode="edit",
            expense=expense,
            categories=categories,
        )

    if request.is_json:
        payload = request.get_json(silent=True) or {}
    else:
        payload = request.form

    amount = parse_rupees(payload.get("amount"))
    try:
        category_id = int(payload.get("category_id"))
    except (TypeError, ValueError):
        category_id = None
    description = str(payload.get("description", "")).strip()
    expense_date = str(payload.get("expense_date", "")).strip()
    payment_method = str(payload.get("payment_method", "")).strip()

    error = None
    if amount is None:
        error = "Enter a positive amount."
    elif not valid_category(category_id, user_id):
        error = "Select a valid category."
    elif not valid_expense_date(expense_date):
        error = "Enter a valid date."
    elif payment_method not in PAYMENT_METHODS:
        error = "Select a valid payment method."

    if error:
        if request.is_json:
            return jsonify(error=error), 400
        return render_template(
            "expense_form.html",
            mode="edit",
            expense={
                "id": id,
                "amount": payload.get("amount"),
                "category_id": category_id,
                "description": description,
                "expense_date": expense_date,
                "payment_method": payment_method,
            },
            categories=categories,
            error=error,
        ), 400

    update_expense(
        id,
        user_id,
        category_id,
        amount,
        description,
        expense_date,
        payment_method,
    )
    if request.is_json:
        return jsonify(success=True), 200
    flash("Expense updated.")
    return redirect(url_for("profile"))


@app.route("/expenses/<int:id>/delete", methods=["GET", "POST"])
@login_required
def delete_expense(id):
    user_id = session["user_id"]
    expense = get_expense(id, user_id)
    if expense is None:
        abort(404)
    if request.method == "GET":
        return render_template("expense_confirm_delete.html", expense=expense)
    if delete_expense_record(id, user_id):
        flash("Expense deleted.")
    if request.is_json:
        return jsonify(success=True), 200
    return redirect(url_for("profile"))


@app.route("/api/expenses")
@login_required
def api_expenses():
    user_id = session["user_id"]
    category_id = request.args.get("category_id", type=int)
    search = request.args.get("search", "").strip()
    sort = request.args.get("sort", "date_desc")
    expenses, total = list_expenses(
        user_id,
        date_from=request.args.get("date_from") or None,
        date_to=request.args.get("date_to") or None,
        category_id=category_id,
        search=search,
        sort=sort,
        limit=100,
    )
    return jsonify({
        "total": total,
        "expenses": [
            {
                "id": expense["id"],
                "amount": expense["amount"],
                "category": expense["category_name"],
                "payment_method": expense["payment_method"],
                "description": expense["description"] or "",
                "expense_date": expense["expense_date"],
            }
            for expense in expenses
        ],
    })


@app.route("/expenses/export")
@login_required
def export_expenses():
    user_id = session["user_id"]
    expenses, _ = list_expenses(user_id, limit=100000)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Date",
        "Category",
        "Amount (INR)",
        "Payment Method",
        "Description",
    ])
    for expense in expenses:
        writer.writerow([
            expense["expense_date"],
            expense["category_name"],
            f"{expense['amount'] / 100:.2f}",
            expense["payment_method"],
            expense["description"] or "",
        ])
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=kharchapaani-expenses.csv"},
    )


@app.route("/budgets", methods=["GET", "POST"])
@login_required
def budgets():
    user_id = session["user_id"]
    if request.method == "POST":
        try:
            category_id = int(request.form.get("category_id"))
        except (TypeError, ValueError):
            category_id = None
        monthly_limit = parse_rupees(request.form.get("monthly_limit"))
        if not valid_category(category_id, user_id) or monthly_limit is None:
            flash("Choose a category and enter a valid monthly limit.")
            return redirect(url_for("budgets"))
        upsert_budget(user_id, category_id, monthly_limit)
        flash("Budget saved.")
        return redirect(url_for("budgets"))
    return render_template(
        "budgets.html",
        categories=get_categories(user_id),
        budgets=list_budgets(user_id),
        monthly_totals=sum_by_category(
            user_id,
            date_from=date.today().strftime("%Y-%m-01"),
            date_to=date.today().isoformat(),
        ),
    )


@app.route("/recurring", methods=["GET", "POST"])
@login_required
def recurring():
    user_id = session["user_id"]
    if request.method == "POST":
        try:
            category_id = int(request.form.get("category_id"))
            day = int(request.form.get("day_of_month"))
        except (TypeError, ValueError):
            category_id = None
            day = None
        amount = parse_rupees(request.form.get("amount"))
        description = request.form.get("description", "").strip()
        if (
            not valid_category(category_id, user_id)
            or amount is None
            or not description
            or day is None
            or not 1 <= day <= 28
        ):
            flash("Enter a valid recurring expense.")
            return redirect(url_for("recurring"))
        add_recurring_expense(
            user_id, category_id, amount, description, day
        )
        flash("Recurring expense saved.")
        return redirect(url_for("recurring"))
    return render_template(
        "recurring.html",
        categories=get_categories(user_id),
        recurring=list_recurring_expenses(user_id),
    )


@app.errorhandler(404)
def not_found(error):
    return render_template("404.html"), 404


@app.errorhandler(403)
def forbidden(error):
    return render_template("403.html"), 403


if __name__ == "__main__":
    app.run(debug=True, port=5001)
