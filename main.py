import os
from datetime import UTC, datetime

from flask import Flask, jsonify, request
from flask_migrate import Migrate
from sqlalchemy import text

from models import Account, Category, Record, User, db

DEFAULT_DATABASE_URL = (
    "postgresql+psycopg://lab3_user:lab3_pass@localhost:5432/lab3_db"
)


def create_app() -> Flask:
    app = Flask(__name__)
    database_url = os.getenv("DATABASE_URL", DEFAULT_DATABASE_URL)
    app.config["SQLALCHEMY_DATABASE_URI"] = database_url
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

    db.init_app(app)
    Migrate(app, db)

    def error_response(error_code: str, message: str, status_code: int):
        return jsonify({"error": error_code, "message": message}), status_code

    # --- Healthcheck API ---

    @app.route("/healthz/live", methods=["GET"])
    def liveness_check():
        return jsonify({
            "status": "alive",
            "timestamp": datetime.now(UTC).isoformat(),
        }), 200

    @app.route("/healthz/ready", methods=["GET"])
    def readiness_check():
        try:
            db.session.execute(text("SELECT 1"))
        except Exception as exc:
            return jsonify({
                "status": "not_ready",
                "database": "postgres",
                "error": str(exc),
                "timestamp": datetime.now(UTC).isoformat(),
            }), 503

        return jsonify({
            "status": "ready",
            "database": "postgres",
            "timestamp": datetime.now(UTC).isoformat(),
        }), 200

    # --- User & Account Endpoints ---

    @app.route("/users", methods=["GET"])
    def get_users():
        all_users = User.query.order_by(User.id).all()
        return jsonify([u.to_dict() for u in all_users]), 200

    @app.route("/user/<int:user_id>", methods=["GET"])
    def get_user(user_id: int):
        user = db.session.get(User, user_id)
        if not user:
            return error_response(
                "not_found", f"User with id {user_id} not found", 404
            )
        return jsonify(user.to_dict()), 200

    @app.route("/user", methods=["POST"])
    def create_user():
        data = request.get_json(silent=True)
        if not data or not isinstance(data.get("name"), str) or not data["name"].strip():
            return error_response("invalid_request", "Field 'name' is required", 400)

        user = User(name=data["name"].strip())
        user.account = Account(balance=0.0)
        db.session.add(user)
        db.session.commit()
        return jsonify(user.to_dict()), 201

    @app.route("/user/<int:user_id>", methods=["DELETE"])
    def delete_user(user_id: int):
        user = db.session.get(User, user_id)
        if not user:
            return error_response(
                "not_found", f"User with id {user_id} not found", 404
            )
        db.session.delete(user)
        db.session.commit()
        return "", 204

    @app.route("/account/<int:user_id>", methods=["GET"])
    def get_account(user_id: int):
        user = db.session.get(User, user_id)
        if not user:
            return error_response(
                "not_found", f"User with id {user_id} not found", 404
            )
        if not user.account:
            user.account = Account(balance=0.0)
            db.session.commit()
        return jsonify(user.account.to_dict()), 200

    @app.route("/account/deposit", methods=["POST"])
    @app.route("/user/<int:user_id>/deposit", methods=["POST"])
    def deposit_account(user_id: int | None = None):
        data = request.get_json(silent=True)
        if not data:
            return error_response("invalid_request", "Request body must be JSON", 400)

        target_user_id = user_id if user_id is not None else data.get("user_id")
        amount = data.get("amount")

        if target_user_id is None or amount is None:
            return error_response(
                "invalid_request",
                "Fields 'user_id' and 'amount' are required",
                400,
            )

        if not isinstance(target_user_id, int) or isinstance(target_user_id, bool):
            return error_response(
                "invalid_request", "'user_id' must be an integer", 400
            )

        try:
            parsed_amount = round(float(amount), 2)
        except (TypeError, ValueError):
            return error_response(
                "invalid_request", "'amount' must be a valid number", 400
            )

        if parsed_amount <= 0:
            return error_response(
                "invalid_request", "'amount' must be greater than 0", 400
            )

        user = db.session.get(User, target_user_id)
        if not user:
            return error_response(
                "not_found", f"User with id {target_user_id} not found", 404
            )

        if not user.account:
            user.account = Account(balance=0.0)

        user.account.balance = round(user.account.balance + parsed_amount, 2)
        db.session.commit()
        return jsonify(user.account.to_dict()), 200

    # --- Category Endpoints ---

    @app.route("/category", methods=["GET"])
    def get_categories():
        all_categories = Category.query.order_by(Category.id).all()
        return jsonify([c.to_dict() for c in all_categories]), 200

    @app.route("/category", methods=["POST"])
    def create_category():
        data = request.get_json(silent=True)
        if not data or not isinstance(data.get("name"), str) or not data["name"].strip():
            return error_response("invalid_request", "Field 'name' is required", 400)

        category = Category(name=data["name"].strip())
        db.session.add(category)
        db.session.commit()
        return jsonify(category.to_dict()), 201

    @app.route("/category/<int:category_id>", methods=["DELETE"])
    def delete_category(category_id: int):
        category = db.session.get(Category, category_id)
        if not category:
            return error_response(
                "not_found", f"Category with id {category_id} not found", 404
            )
        db.session.delete(category)
        db.session.commit()
        return "", 204

    # --- Record Endpoints ---

    @app.route("/record", methods=["POST"])
    def create_record():
        data = request.get_json(silent=True)
        if not data:
            return error_response("invalid_request", "Request body must be JSON", 400)

        user_id = data.get("user_id")
        category_id = data.get("category_id")
        amount = data.get("amount")

        if user_id is None or category_id is None or amount is None:
            return error_response(
                "invalid_request",
                "Fields 'user_id', 'category_id', and 'amount' are required",
                400,
            )

        if not isinstance(user_id, int) or isinstance(user_id, bool):
            return error_response(
                "invalid_request", "'user_id' must be an integer", 400
            )
        if not isinstance(category_id, int) or isinstance(category_id, bool):
            return error_response(
                "invalid_request", "'category_id' must be an integer", 400
            )

        try:
            parsed_amount = round(float(amount), 2)
        except (TypeError, ValueError):
            return error_response(
                "invalid_request", "'amount' must be a valid number", 400
            )

        if parsed_amount <= 0:
            return error_response(
                "invalid_request", "'amount' must be greater than 0", 400
            )

        user = db.session.get(User, user_id)
        if not user:
            return error_response(
                "not_found", f"User with id {user_id} not found", 404
            )

        category = db.session.get(Category, category_id)
        if not category:
            return error_response(
                "not_found", f"Category with id {category_id} not found", 404
            )

        account = user.account
        if not account or round(account.balance, 2) < parsed_amount:
            return error_response(
                "insufficient_funds",
                "Insufficient account balance to create record",
                400,
            )

        account.balance = round(account.balance - parsed_amount, 2)
        record = Record(
            user_id=user_id,
            category_id=category_id,
            amount=parsed_amount,
        )
        db.session.add(record)
        db.session.commit()

        payload = record.to_dict()
        payload["remaining_balance"] = account.balance
        return jsonify(payload), 201

    @app.route("/record/<int:record_id>", methods=["GET"])
    def get_record(record_id: int):
        record = db.session.get(Record, record_id)
        if not record:
            return error_response(
                "not_found", f"Record with id {record_id} not found", 404
            )
        return jsonify(record.to_dict()), 200

    @app.route("/record/<int:record_id>", methods=["DELETE"])
    def delete_record(record_id: int):
        record = db.session.get(Record, record_id)
        if not record:
            return error_response(
                "not_found", f"Record with id {record_id} not found", 404
            )
        db.session.delete(record)
        db.session.commit()
        return "", 204

    @app.route("/record", methods=["GET"])
    def get_records():
        user_id = request.args.get("user_id", type=int)
        category_id = request.args.get("category_id", type=int)

        if user_id is None and category_id is None:
            return error_response(
                "invalid_request",
                "At least one query parameter ('user_id' or 'category_id') "
                "is required for filtration",
                400,
            )

        query = Record.query
        if user_id is not None:
            query = query.filter(Record.user_id == user_id)
        if category_id is not None:
            query = query.filter(Record.category_id == category_id)

        filtered = query.order_by(Record.id).all()
        return jsonify([r.to_dict() for r in filtered]), 200

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)