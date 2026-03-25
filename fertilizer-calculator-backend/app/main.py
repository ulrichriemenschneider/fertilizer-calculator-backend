from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Any

from flask import Flask, jsonify
from sqlalchemy import select
from sqlalchemy.inspection import inspect as sa_inspect

from app.db.session import SessionLocal
from app.models import (
    Aquarium,
    Calculation,
    DosingLog,
    Fertilizer,
    FertilizerNutrient,
    FertilizerSystem,
    Manufacturer,
    Measurement,
    TargetProfile,
    User,
    WaterChangeLog,
)


def _serialize_value(value: Any) -> Any:
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return value


def _serialize_model(instance: Any) -> dict[str, Any]:
    mapper = sa_inspect(instance.__class__)
    payload: dict[str, Any] = {}
    for column_attr in mapper.column_attrs:
        key = column_attr.key
        payload[key] = _serialize_value(getattr(instance, key))
    return payload


def _fetch_by_id(model: type[Any], item_id: int) -> tuple[dict[str, Any], int]:
    with SessionLocal() as session:
        instance = session.execute(
            select(model).where(model.id == item_id)
        ).scalar_one_or_none()
        if instance is None:
            return {
                "error": "Not found",
                "model": model.__tablename__,
                "id": item_id,
            }, 404
        return _serialize_model(instance), 200


def _fetch_all(model: type[Any]) -> tuple[list[dict[str, Any]], int]:
    with SessionLocal() as session:
        instances = session.execute(select(model).order_by(model.id.asc())).scalars().all()
        return [_serialize_model(instance) for instance in instances], 200


def create_app() -> Flask:
    app = Flask(__name__)

    @app.get("/")
    def index() -> tuple[dict[str, Any], int]:
        return {
            "message": "Aquarium API is running",
            "example": "/users/1",
            "resources": [
                "/users",
                "/users/<id>",
                "/aquariums",
                "/aquariums/<id>",
                "/manufacturers",
                "/manufacturers/<id>",
                "/fertilizer-systems",
                "/fertilizer-systems/<id>",
                "/fertilizers",
                "/fertilizers/<id>",
                "/fertilizer-nutrients",
                "/fertilizer-nutrients/<id>",
                "/target-profiles",
                "/target-profiles/<id>",
                "/measurements",
                "/measurements/<id>",
                "/calculations",
                "/calculations/<id>",
                "/dosing-logs",
                "/dosing-logs/<id>",
                "/water-change-logs",
                "/water-change-logs/<id>",
            ],
        }, 200

    @app.get("/users")
    def get_users():
        payload, status = _fetch_all(User)
        return jsonify(payload), status

    @app.get("/users/<int:item_id>")
    def get_user(item_id: int):
        payload, status = _fetch_by_id(User, item_id)
        return jsonify(payload), status

    @app.get("/aquariums")
    def get_aquariums():
        payload, status = _fetch_all(Aquarium)
        return jsonify(payload), status

    @app.get("/aquariums/<int:item_id>")
    def get_aquarium(item_id: int):
        payload, status = _fetch_by_id(Aquarium, item_id)
        return jsonify(payload), status

    @app.get("/manufacturers")
    def get_manufacturers():
        payload, status = _fetch_all(Manufacturer)
        return jsonify(payload), status

    @app.get("/manufacturers/<int:item_id>")
    def get_manufacturer(item_id: int):
        payload, status = _fetch_by_id(Manufacturer, item_id)
        return jsonify(payload), status

    @app.get("/fertilizer-systems")
    def get_fertilizer_systems():
        payload, status = _fetch_all(FertilizerSystem)
        return jsonify(payload), status

    @app.get("/fertilizer-systems/<int:item_id>")
    def get_fertilizer_system(item_id: int):
        payload, status = _fetch_by_id(FertilizerSystem, item_id)
        return jsonify(payload), status

    @app.get("/fertilizers")
    def get_fertilizers():
        payload, status = _fetch_all(Fertilizer)
        return jsonify(payload), status

    @app.get("/fertilizers/<int:item_id>")
    def get_fertilizer(item_id: int):
        payload, status = _fetch_by_id(Fertilizer, item_id)
        return jsonify(payload), status

    @app.get("/fertilizer-nutrients")
    def get_fertilizer_nutrients():
        payload, status = _fetch_all(FertilizerNutrient)
        return jsonify(payload), status

    @app.get("/fertilizer-nutrients/<int:item_id>")
    def get_fertilizer_nutrient(item_id: int):
        payload, status = _fetch_by_id(FertilizerNutrient, item_id)
        return jsonify(payload), status

    @app.get("/target-profiles")
    def get_target_profiles():
        payload, status = _fetch_all(TargetProfile)
        return jsonify(payload), status

    @app.get("/target-profiles/<int:item_id>")
    def get_target_profile(item_id: int):
        payload, status = _fetch_by_id(TargetProfile, item_id)
        return jsonify(payload), status

    @app.get("/measurements")
    def get_measurements():
        payload, status = _fetch_all(Measurement)
        return jsonify(payload), status

    @app.get("/measurements/<int:item_id>")
    def get_measurement(item_id: int):
        payload, status = _fetch_by_id(Measurement, item_id)
        return jsonify(payload), status

    @app.get("/calculations")
    def get_calculations():
        payload, status = _fetch_all(Calculation)
        return jsonify(payload), status

    @app.get("/calculations/<int:item_id>")
    def get_calculation(item_id: int):
        payload, status = _fetch_by_id(Calculation, item_id)
        return jsonify(payload), status

    @app.get("/dosing-logs")
    def get_dosing_logs():
        payload, status = _fetch_all(DosingLog)
        return jsonify(payload), status

    @app.get("/dosing-logs/<int:item_id>")
    def get_dosing_log(item_id: int):
        payload, status = _fetch_by_id(DosingLog, item_id)
        return jsonify(payload), status

    @app.get("/water-change-logs")
    def get_water_change_logs():
        payload, status = _fetch_all(WaterChangeLog)
        return jsonify(payload), status

    @app.get("/water-change-logs/<int:item_id>")
    def get_water_change_log(item_id: int):
        payload, status = _fetch_by_id(WaterChangeLog, item_id)
        return jsonify(payload), status

    return app


app = create_app()
