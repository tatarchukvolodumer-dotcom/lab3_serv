import os
from datetime import UTC, datetime

from flask import Flask, jsonify, request
from flask_migrate import Migrate
from marshmallow import ValidationError
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from models import Account, Category, Record, User, db
from schemas import (
    CategoryCreateSchema,
    CreateCategoryDTO,
    CreateRecordDTO,
    CreateUserDTO,
    DepositAccountDTO,
    DepositSchema,
    RecordCreateSchema,
    RecordFilterDTO,
    RecordFilterSchema,
    UserCreateSchema,
)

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

    user_create_schema = UserCreateSchema()
    category_create_schema = CategoryCreateSchema()
    deposit_schema = DepositSchema()
    record_create_schema = RecordCreateSchema()
    record_filter_schema = RecordFilterSchema()

    def error_response(
        error_code: str,
        message: str,
        status_code: int,
        details: dict | None = None,
    ):
        payload = {"error": error_code, "message": message}
        if details is not None:
            payload["details"] = details
        return jsonify(payload), status_code

    def parse_json_body():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return None, error_response(
                "invalid_request", "Request body must be a JSON object", 400
            )
        return data, None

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
        except SQLAlchemyError as exc:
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
        raw_data, body_err = parse_json_body()
        if body_err:
            return body_err

        try:
            dto: CreateUserDTO = user_create_schema.load(raw_data)
        except ValidationError as err:
            return error_response(
                "validation_error", "Invalid user payload", 400, err.messages
            )

        user = User(name=dto.name)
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
        raw_data, body_err = parse_json_body()
        if body_err:
            return body_err

        payload = dict(raw_data)
        if user_id is not None:
            payload["user_id"] = user_id

        try:
            dto: DepositAccountDTO = deposit_schema.load(payload)
        except ValidationError as err:
            return error_response(
                "validation_error", "Invalid deposit payload", 400, err.messages
            )

        user = db.session.get(User, dto.user_id)
        if not user:
            return error_response(
                "not_found", f"User with id {dto.user_id} not found", 404
            )

        account = (
            Account.query.filter_by(user_id=dto.user_id).with_for_update().first()
        )
        if not account:
            account = Account(user_id=dto.user_id, balance=0.0)
            db.session.add(account)
            db.session.flush()

        account.balance = round(account.balance + dto.amount, 2)
        db.session.commit()
        return jsonify(account.to_dict()), 200

    # --- Category Endpoints ---

    @app.route("/category", methods=["GET"])
    def get_categories():
        all_categories = Category.query.order_by(Category.id).all()
        return jsonify([c.to_dict() for c in all_categories]), 200

    @app.route("/category", methods=["POST"])
    def create_category():
        raw_data, body_err = parse_json_body()
        if body_err:
            return body_err

        try:
            dto: CreateCategoryDTO = category_create_schema.load(raw_data)
        except ValidationError as err:
            return error_response(
                "validation_error", "Invalid category payload", 400, err.messages
            )

        category = Category(name=dto.name)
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
        raw_data, body_err = parse_json_body()
        if body_err:
            return body_err

        try:
            dto: CreateRecordDTO = record_create_schema.load(raw_data)
        except ValidationError as err:
            return error_response(
                "validation_error", "Invalid record payload", 400, err.messages
            )

        user = db.session.get(User, dto.user_id)
        if not user:
            return error_response(
                "not_found", f"User with id {dto.user_id} not found", 404
            )

        category = db.session.get(Category, dto.category_id)
        if not category:
            return error_response(
                "not_found", f"Category with id {dto.category_id} not found", 404
            )

        account = (
            Account.query.filter_by(user_id=dto.user_id).with_for_update().first()
        )
        if not account or round(account.balance, 2) < dto.amount:
            db.session.rollback()
            return error_response(
                "insufficient_funds",
                "Insufficient account balance to create record",
                400,
            )

        account.balance = round(account.balance - dto.amount, 2)
        record = Record(
            user_id=dto.user_id,
            category_id=dto.category_id,
            amount=dto.amount,
        )
        db.session.add(record)
        db.session.commit()

        response_payload = record.to_dict()
        response_payload["remaining_balance"] = account.balance
        return jsonify(response_payload), 201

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
        raw_params = {}
        if "user_id" in request.args:
            raw_params["user_id"] = request.args.get("user_id")
        if "category_id" in request.args:
            raw_params["category_id"] = request.args.get("category_id")

        try:
            dto: RecordFilterDTO = record_filter_schema.load(raw_params)
        except ValidationError as err:
            return error_response(
                "validation_error", "Invalid query parameters", 400, err.messages
            )

        query = Record.query
        if dto.user_id is not None:
            query = query.filter(Record.user_id == dto.user_id)
        if dto.category_id is not None:
            query = query.filter(Record.category_id == dto.category_id)

        filtered = query.order_by(Record.id).all()
        return jsonify([r.to_dict() for r in filtered]), 200

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)