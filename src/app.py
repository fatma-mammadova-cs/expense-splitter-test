"""Flask application: HTTP routes of the Expense Splitter."""
import os
import secrets
import sys

# Make sibling modules importable whether we run `python src/app.py`,
# `python -m src.app`, `python app.py` (Docker) or pytest.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from flask import Flask, jsonify, request, session  # noqa: E402
from markupsafe import escape  # noqa: E402

import auth  # noqa: E402
from errors import (AuthError, ExpenseSplitterError, NotFoundError,  # noqa: E402
                    ValidationError)
from services import ExpenseService  # noqa: E402

app = Flask(__name__)
app.config.update(
    # Set SECRET_KEY on the server, or every restart logs everyone out.
    SECRET_KEY=os.environ.get("SECRET_KEY") or secrets.token_hex(32),
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE="RENDER" in os.environ,  # HTTPS only on Render
    # Public id of the Google OAuth client; Google sign-in is off without it.
    GOOGLE_CLIENT_ID=os.environ.get("GOOGLE_CLIENT_ID"),
)
service = ExpenseService()


def _json_body():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ValidationError("Request body must be a JSON object.")
    return data


def _user_id():
    """Return the logged-in user's id, or answer 401."""
    if "user_id" not in session:
        raise AuthError("Please log in.")
    return session["user_id"]


def _start_session(user_id, status):
    session.clear()
    session["user_id"] = user_id
    return jsonify(username=auth.get_username(user_id)), status


# ---- accounts -----------------------------------------------------------
@app.route("/register", methods=["POST"])
def register():
    data = _json_body()
    return _start_session(auth.register(data.get("username"), data.get("password")), 201)


@app.route("/login", methods=["POST"])
def login():
    data = _json_body()
    return _start_session(auth.login(data.get("username"), data.get("password")), 200)


@app.route("/login/google", methods=["POST"])
def login_google():
    client_id = app.config["GOOGLE_CLIENT_ID"]
    if not client_id:
        raise NotFoundError("Google sign-in is not set up.")
    credential = _json_body().get("credential")
    return _start_session(auth.google_login(credential, client_id), 200)


@app.route("/config")
def config():
    return jsonify(google_client_id=app.config["GOOGLE_CLIENT_ID"])


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify(status="logged out")


@app.route("/me")
def me():
    return jsonify(username=auth.get_username(_user_id()))


# ---- general ------------------------------------------------------------
@app.route("/")
def home():
    return jsonify(
        name="Expense Splitter API",
        status="running",
        endpoints=[
            "GET /health",
            "POST /register, /login, /login/google, /logout",
            "GET /me",
            "GET /greet/<name>",
            "GET, POST /groups",
            "GET /groups/<id>",
            "POST /groups/<id>/members",
            "GET, POST /groups/<id>/expenses",
            "GET /groups/<id>/balance",
            "GET /groups/<id>/settle",
        ],
    )


@app.route("/app")
def frontend():
    response = app.send_static_file("index.html")
    # Google's button needs the referrer, also on http://localhost.
    response.headers["Referrer-Policy"] = "no-referrer-when-downgrade"
    return response


@app.route("/health")
def health():
    return jsonify(status="ok")


@app.route("/greet/<name>")
def greet(name):
    return f"Hello, {escape(name)}!"  # escape: the name comes from the URL


# ---- groups -------------------------------------------------------------
@app.route("/groups", methods=["POST"])
def create_group():
    group = service.create_group(_user_id(), _json_body().get("name"))
    return jsonify(group.to_dict()), 201


@app.route("/groups", methods=["GET"])
def list_groups():
    return jsonify([g.to_dict() for g in service.list_groups(_user_id())])


@app.route("/groups/<int:group_id>")
def get_group(group_id):
    return jsonify(service.get_group(_user_id(), group_id).to_dict())


@app.route("/groups/<int:group_id>/members", methods=["POST"])
def add_member(group_id):
    group = service.add_member(_user_id(), group_id, _json_body().get("name"))
    return jsonify(group.to_dict()), 201


# ---- expenses -----------------------------------------------------------
@app.route("/groups/<int:group_id>/expenses", methods=["POST"])
def add_expense(group_id):
    user_id = _user_id()
    data = _json_body()
    expense = service.add_expense(
        user_id,
        group_id,
        paid_by=data.get("paid_by"),
        amount=data.get("amount"),
        description=data.get("description", ""),
        participants=data.get("participants"),
        split_type=data.get("split_type", "equal"),
        details=data.get("details"),
    )
    return jsonify(expense.to_dict()), 201


@app.route("/groups/<int:group_id>/expenses", methods=["GET"])
def list_expenses(group_id):
    return jsonify([e.to_dict() for e in service.list_expenses(_user_id(), group_id)])


# ---- balances -----------------------------------------------------------
@app.route("/groups/<int:group_id>/balance")
def get_balance(group_id):
    balances = service.get_balance(_user_id(), group_id)
    return jsonify(
        group_id=group_id,
        balances={name: float(value) + 0.0 for name, value in balances.items()},  # +0.0 avoids -0.0
    )


@app.route("/groups/<int:group_id>/settle")
def settle(group_id):
    payments = [
        {"from": debtor, "to": creditor, "amount": float(amount)}
        for debtor, creditor, amount in service.settle_up(_user_id(), group_id)
    ]
    return jsonify(group_id=group_id, payments=payments)


# ---- errors -------------------------------------------------------------
@app.errorhandler(ExpenseSplitterError)
def handle_app_error(error):
    return jsonify(error=str(error)), error.status_code


@app.errorhandler(404)
def handle_not_found(_):
    return jsonify(error="Route not found."), 404


@app.errorhandler(405)
def handle_method_not_allowed(_):
    return jsonify(error="Method not allowed."), 405


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
