"""Flask application: HTTP routes of the Expense Splitter."""
import os
import sys

# Make sibling modules importable whether we run `python src/app.py`,
# `python -m src.app`, `python app.py` (Docker) or pytest.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from flask import Flask, jsonify, request  # noqa: E402
from markupsafe import escape  # noqa: E402

from errors import ExpenseSplitterError, ValidationError  # noqa: E402
from services import ExpenseService  # noqa: E402

app = Flask(__name__)
service = ExpenseService()


def _json_body():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ValidationError("Request body must be a JSON object.")
    return data


# ---- general ------------------------------------------------------------
@app.route("/")
def home():
    return jsonify(
        name="Expense Splitter API",
        status="running",
        endpoints=[
            "GET /health",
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
    return app.send_static_file("index.html")


@app.route("/health")
def health():
    return jsonify(status="ok")


@app.route("/greet/<name>")
def greet(name):
    return f"Hello, {escape(name)}!"  # escape: the name comes from the URL


# ---- groups -------------------------------------------------------------
@app.route("/groups", methods=["POST"])
def create_group():
    group = service.create_group(_json_body().get("name"))
    return jsonify(group.to_dict()), 201


@app.route("/groups", methods=["GET"])
def list_groups():
    return jsonify([g.to_dict() for g in service.list_groups()])


@app.route("/groups/<int:group_id>")
def get_group(group_id):
    return jsonify(service.get_group(group_id).to_dict())


@app.route("/groups/<int:group_id>/members", methods=["POST"])
def add_member(group_id):
    group = service.add_member(group_id, _json_body().get("name"))
    return jsonify(group.to_dict()), 201


# ---- expenses -----------------------------------------------------------
@app.route("/groups/<int:group_id>/expenses", methods=["POST"])
def add_expense(group_id):
    data = _json_body()
    expense = service.add_expense(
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
    return jsonify([e.to_dict() for e in service.list_expenses(group_id)])


# ---- balances -----------------------------------------------------------
@app.route("/groups/<int:group_id>/balance")
def get_balance(group_id):
    balances = service.get_balance(group_id)
    return jsonify(
        group_id=group_id,
        balances={name: float(value) + 0.0 for name, value in balances.items()},  # +0.0 avoids -0.0
    )


@app.route("/groups/<int:group_id>/settle")
def settle(group_id):
    payments = [
        {"from": debtor, "to": creditor, "amount": float(amount)}
        for debtor, creditor, amount in service.settle_up(group_id)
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
