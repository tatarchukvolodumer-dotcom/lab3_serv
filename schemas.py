from dataclasses import dataclass

from marshmallow import (
    EXCLUDE,
    Schema,
    ValidationError,
    fields,
    post_load,
    validate,
    validates_schema,
)


@dataclass(frozen=True)
class CreateUserDTO:
    name: str


@dataclass(frozen=True)
class CreateCategoryDTO:
    name: str


@dataclass(frozen=True)
class DepositAccountDTO:
    user_id: int
    amount: float


@dataclass(frozen=True)
class CreateRecordDTO:
    user_id: int
    category_id: int
    amount: float


@dataclass(frozen=True)
class RecordFilterDTO:
    user_id: int | None
    category_id: int | None


class _StrictInt(fields.Integer):
    def _deserialize(self, value, attr, data, **kwargs):
        if isinstance(value, bool):
            raise ValidationError("Must be an integer, not a boolean.")
        return super()._deserialize(value, attr, data, **kwargs)


class _StrictFloat(fields.Float):
    def _deserialize(self, value, attr, data, **kwargs):
        if isinstance(value, bool):
            raise ValidationError("Must be a valid number, not a boolean.")
        parsed = super()._deserialize(value, attr, data, **kwargs)
        return round(float(parsed), 2)


class UserCreateSchema(Schema):
    class Meta:
        unknown = EXCLUDE

    name = fields.String(
        required=True,
        validate=lambda s: len(s.strip()) > 0 and len(s.strip()) <= 100,
    )

    @post_load
    def make_dto(self, data, **kwargs) -> CreateUserDTO:
        return CreateUserDTO(name=data["name"].strip())


class CategoryCreateSchema(Schema):
    class Meta:
        unknown = EXCLUDE

    name = fields.String(
        required=True,
        validate=lambda s: len(s.strip()) > 0 and len(s.strip()) <= 100,
    )

    @post_load
    def make_dto(self, data, **kwargs) -> CreateCategoryDTO:
        return CreateCategoryDTO(name=data["name"].strip())


class DepositSchema(Schema):
    class Meta:
        unknown = EXCLUDE

    user_id = _StrictInt(required=True, strict=True, validate=validate.Range(min=1))
    amount = _StrictFloat(required=True, validate=validate.Range(min=0.01))

    @post_load
    def make_dto(self, data, **kwargs) -> DepositAccountDTO:
        return DepositAccountDTO(
            user_id=data["user_id"],
            amount=data["amount"],
        )


class RecordCreateSchema(Schema):
    class Meta:
        unknown = EXCLUDE

    user_id = _StrictInt(required=True, strict=True, validate=validate.Range(min=1))
    category_id = _StrictInt(required=True, strict=True, validate=validate.Range(min=1))
    amount = _StrictFloat(required=True, validate=validate.Range(min=0.01))

    @post_load
    def make_dto(self, data, **kwargs) -> CreateRecordDTO:
        return CreateRecordDTO(
            user_id=data["user_id"],
            category_id=data["category_id"],
            amount=data["amount"],
        )


class RecordFilterSchema(Schema):
    class Meta:
        unknown = EXCLUDE

    user_id = _StrictInt(load_default=None, validate=validate.Range(min=1))
    category_id = _StrictInt(load_default=None, validate=validate.Range(min=1))

    @validates_schema
    def validate_at_least_one_filter(self, data, **kwargs):
        if data.get("user_id") is None and data.get("category_id") is None:
            raise ValidationError(
                "At least one query parameter ('user_id' or 'category_id') "
                "is required for filtration."
            )

    @post_load
    def make_dto(self, data, **kwargs) -> RecordFilterDTO:
        return RecordFilterDTO(
            user_id=data.get("user_id"),
            category_id=data.get("category_id"),
        )