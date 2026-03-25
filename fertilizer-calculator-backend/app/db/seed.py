from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.base import Base
from app.db.enums import DosingInterval, FertilizerType, LightIntensity, NutrientCode, PlantDensity
from app.db.session import SessionLocal, engine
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


@dataclass
class UpsertResult:
    created: int = 0
    updated: int = 0
    unchanged: int = 0

    def track(self, *, was_created: bool, was_updated: bool) -> None:
        if was_created:
            self.created += 1
            return
        if was_updated:
            self.updated += 1
            return
        self.unchanged += 1


def _upsert_one(
    session: Session,
    model: type[Any],
    lookup: dict[str, Any],
    values: dict[str, Any],
) -> tuple[Any, bool, bool]:
    instance = session.execute(select(model).filter_by(**lookup)).scalar_one_or_none()

    if instance is None:
        instance = model(**lookup, **values)
        session.add(instance)
        return instance, True, False

    updated = False
    for field, value in values.items():
        current_value = getattr(instance, field)
        normalized_value = value

        if isinstance(current_value, Decimal) and isinstance(value, (int, float, str)):
            normalized_value = Decimal(str(value))

        if current_value != normalized_value:
            setattr(instance, field, normalized_value)
            updated = True
    return instance, False, updated


def _seed_fertilizers(session: Session) -> tuple[dict[str, Fertilizer], UpsertResult]:
    result = UpsertResult()
    fertilizer_by_key: dict[str, Fertilizer] = {}

    systems_payload = [
        {
            "manufacturer": "AQUA REBEL",
            "system": "Basic Line",
            "fertilizers": [
                {
                    "name": "Mikro Basic Eisen",
                    "fertilizer_type": FertilizerType.MICRO_FE,
                    "reference_ml": 1.0,
                    "reference_liters": 50.0,
                    "nutrients": {
                        NutrientCode.FE: 0.0500,
                        NutrientCode.K: 0.0200,
                    },
                },
                {
                    "name": "Makro Basic Nitrat",
                    "fertilizer_type": FertilizerType.MACRO_N,
                    "reference_ml": 1.0,
                    "reference_liters": 50.0,
                    "nutrients": {
                        NutrientCode.NO3: 1.0000,
                        NutrientCode.K: 0.6500,
                    },
                },
                {
                    "name": "Makro Basic Phosphat",
                    "fertilizer_type": FertilizerType.MACRO_P,
                    "reference_ml": 1.0,
                    "reference_liters": 50.0,
                    "nutrients": {
                        NutrientCode.PO4: 0.1000,
                        NutrientCode.K: 0.0400,
                    },
                },
                {
                    "name": "Makro Basic Kalium",
                    "fertilizer_type": FertilizerType.MACRO_K,
                    "reference_ml": 1.0,
                    "reference_liters": 50.0,
                    "nutrients": {
                        NutrientCode.K: 1.0000,
                    },
                },
            ],
        },
        {
            "manufacturer": "Tropica",
            "system": "Specialised Nutrition",
            "fertilizers": [
                {
                    "name": "Specialised Nutrition",
                    "fertilizer_type": FertilizerType.ALL_IN_ONE,
                    "reference_ml": 6.0,
                    "reference_liters": 50.0,
                    "nutrients": {
                        NutrientCode.NO3: 1.3000,
                        NutrientCode.PO4: 0.1300,
                        NutrientCode.K: 1.0000,
                        NutrientCode.FE: 0.0400,
                    },
                },
            ],
        },
    ]

    for system_data in systems_payload:
        manufacturer, created, updated = _upsert_one(
            session=session,
            model=Manufacturer,
            lookup={"name": system_data["manufacturer"]},
            values={},
        )
        result.track(was_created=created, was_updated=updated)
        session.flush()

        fertilizer_system, created, updated = _upsert_one(
            session=session,
            model=FertilizerSystem,
            lookup={
                "manufacturer_id": manufacturer.id,
                "name": system_data["system"],
            },
            values={},
        )
        result.track(was_created=created, was_updated=updated)
        session.flush()

        for fertilizer_data in system_data["fertilizers"]:
            fertilizer, created, updated = _upsert_one(
                session=session,
                model=Fertilizer,
                lookup={
                    "system_id": fertilizer_system.id,
                    "name": fertilizer_data["name"],
                },
                values={
                    "fertilizer_type": fertilizer_data["fertilizer_type"],
                    "reference_ml": fertilizer_data["reference_ml"],
                    "reference_liters": fertilizer_data["reference_liters"],
                },
            )
            result.track(was_created=created, was_updated=updated)
            session.flush()
            fertilizer_by_key[fertilizer_data["name"]] = fertilizer

            for nutrient_code, increase_mg_l in fertilizer_data["nutrients"].items():
                nutrient, created, updated = _upsert_one(
                    session=session,
                    model=FertilizerNutrient,
                    lookup={
                        "fertilizer_id": fertilizer.id,
                        "nutrient_code": nutrient_code,
                    },
                    values={"increase_mg_l": increase_mg_l},
                )
                result.track(was_created=created, was_updated=updated)
                fertilizer_by_key[f"{fertilizer_data['name']}::{nutrient_code.value}"] = nutrient.fertilizer

    return fertilizer_by_key, result


def _seed_users_and_aquariums(session: Session) -> tuple[list[Aquarium], UpsertResult]:
    result = UpsertResult()
    aquariums: list[Aquarium] = []

    users_payload = [
        {
            "email": "seed.max@example.com",
            "password_hash": "seed_hash_max",
            "display_name": "Max Mustermann",
            "aquariums": [
                {
                    "name": "Wohnzimmer 240",
                    "volume_liters": 240,
                    "co2_enabled": True,
                    "light_intensity": LightIntensity.HIGH,
                    "light_duration_hours": 8,
                    "plant_density": PlantDensity.HIGH,
                    "water_change_interval_weeks": 2,
                    "water_change_percent": 35.0,
                },
                {
                    "name": "Nano 30",
                    "volume_liters": 30,
                    "co2_enabled": False,
                    "light_intensity": LightIntensity.MEDIUM,
                    "light_duration_hours": 7,
                    "plant_density": PlantDensity.MEDIUM,
                    "water_change_interval_weeks": 1,
                    "water_change_percent": 50.0,
                },
            ],
        },
        {
            "email": "seed.jana@example.com",
            "password_hash": "seed_hash_jana",
            "display_name": "Jana Becker",
            "aquariums": [
                {
                    "name": "Scape 90",
                    "volume_liters": 90,
                    "co2_enabled": True,
                    "light_intensity": LightIntensity.HIGH,
                    "light_duration_hours": 8,
                    "plant_density": PlantDensity.HIGH,
                    "water_change_interval_weeks": 1,
                    "water_change_percent": 40.0,
                },
                {
                    "name": "Büro 54",
                    "volume_liters": 54,
                    "co2_enabled": False,
                    "light_intensity": LightIntensity.LOW,
                    "light_duration_hours": 6,
                    "plant_density": PlantDensity.LOW,
                    "water_change_interval_weeks": 3,
                    "water_change_percent": 25.0,
                },
            ],
        },
        {
            "email": "seed.leon@example.com",
            "password_hash": "seed_hash_leon",
            "display_name": "Leon Winter",
            "aquariums": [
                {
                    "name": "Diskus 450",
                    "volume_liters": 450,
                    "co2_enabled": True,
                    "light_intensity": LightIntensity.MEDIUM,
                    "light_duration_hours": 8,
                    "plant_density": PlantDensity.MEDIUM,
                    "water_change_interval_weeks": 2,
                    "water_change_percent": 30.0,
                }
            ],
        },
    ]

    for user_data in users_payload:
        user, created, updated = _upsert_one(
            session=session,
            model=User,
            lookup={"email": user_data["email"]},
            values={
                "password_hash": user_data["password_hash"],
                "display_name": user_data["display_name"],
            },
        )
        result.track(was_created=created, was_updated=updated)
        session.flush()

        for aquarium_data in user_data["aquariums"]:
            aquarium, created, updated = _upsert_one(
                session=session,
                model=Aquarium,
                lookup={"user_id": user.id, "name": aquarium_data["name"]},
                values={
                    "volume_liters": aquarium_data["volume_liters"],
                    "co2_enabled": aquarium_data["co2_enabled"],
                    "light_intensity": aquarium_data["light_intensity"],
                    "light_duration_hours": aquarium_data["light_duration_hours"],
                    "plant_density": aquarium_data["plant_density"],
                    "water_change_interval_weeks": aquarium_data["water_change_interval_weeks"],
                    "water_change_percent": aquarium_data["water_change_percent"],
                },
            )
            result.track(was_created=created, was_updated=updated)
            session.flush()
            aquariums.append(aquarium)

    return aquariums, result


def _seed_aquarium_history(
    session: Session,
    aquariums: list[Aquarium],
    fertilizer_by_key: dict[str, Fertilizer],
) -> UpsertResult:
    result = UpsertResult()

    target_profiles = {
        "Wohnzimmer 240": {"no3": 18.0, "po4": 0.7, "k": 12.0, "fe": 0.06},
        "Nano 30": {"no3": 15.0, "po4": 0.5, "k": 10.0, "fe": 0.05},
        "Scape 90": {"no3": 20.0, "po4": 0.8, "k": 14.0, "fe": 0.07},
        "Büro 54": {"no3": 12.0, "po4": 0.4, "k": 8.0, "fe": 0.04},
        "Diskus 450": {"no3": 16.0, "po4": 0.6, "k": 11.0, "fe": 0.05},
    }

    measurement_payload = {
        "Wohnzimmer 240": [
            ("2026-02-24T08:00:00", {"no3": 11.5, "po4": 0.25, "k": 7.4, "fe": 0.030}),
            ("2026-03-03T08:00:00", {"no3": 13.2, "po4": 0.35, "k": 8.8, "fe": 0.045}),
            ("2026-03-10T08:00:00", {"no3": 14.1, "po4": 0.42, "k": 9.9, "fe": 0.050}),
        ],
        "Nano 30": [
            ("2026-03-01T09:00:00", {"no3": 8.5, "po4": 0.15, "k": 5.2, "fe": 0.020}),
            ("2026-03-08T09:00:00", {"no3": 10.1, "po4": 0.20, "k": 6.0, "fe": 0.028}),
        ],
        "Scape 90": [
            ("2026-02-26T07:30:00", {"no3": 12.0, "po4": 0.30, "k": 8.0, "fe": 0.030}),
            ("2026-03-05T07:30:00", {"no3": 15.2, "po4": 0.45, "k": 9.7, "fe": 0.050}),
            ("2026-03-12T07:30:00", {"no3": 17.0, "po4": 0.58, "k": 11.2, "fe": 0.060}),
        ],
        "Büro 54": [
            ("2026-03-02T10:00:00", {"no3": 7.8, "po4": 0.12, "k": 4.9, "fe": 0.015}),
            ("2026-03-16T10:00:00", {"no3": 9.4, "po4": 0.18, "k": 6.1, "fe": 0.020}),
        ],
        "Diskus 450": [
            ("2026-03-04T06:45:00", {"no3": 10.0, "po4": 0.20, "k": 7.5, "fe": 0.025}),
            ("2026-03-18T06:45:00", {"no3": 12.4, "po4": 0.30, "k": 8.9, "fe": 0.030}),
        ],
    }

    calculation_payload = {
        "Wohnzimmer 240": [
            {
                "created_at": "2026-03-10T08:05:00",
                "dosing_interval": DosingInterval.DAILY,
                "input_data": {
                    "no3_current": 14.1,
                    "po4_current": 0.42,
                    "k_current": 9.9,
                    "fe_current": 0.05,
                    "co2_enabled": True,
                },
                "result_data": {
                    "recommendation_ml": {
                        "Makro Basic Nitrat": 5.5,
                        "Makro Basic Phosphat": 2.0,
                        "Mikro Basic Eisen": 1.5,
                    }
                },
            },
            {
                "created_at": "2026-03-17T08:05:00",
                "dosing_interval": DosingInterval.WEEKLY,
                "input_data": {
                    "no3_current": 13.6,
                    "po4_current": 0.38,
                    "k_current": 9.3,
                    "fe_current": 0.04,
                    "co2_enabled": True,
                },
                "result_data": {
                    "recommendation_ml": {
                        "Makro Basic Nitrat": 28.0,
                        "Makro Basic Phosphat": 10.0,
                        "Mikro Basic Eisen": 8.0,
                    }
                },
            },
        ],
        "Nano 30": [
            {
                "created_at": "2026-03-08T09:10:00",
                "dosing_interval": DosingInterval.WEEKLY,
                "input_data": {
                    "no3_current": 10.1,
                    "po4_current": 0.2,
                    "k_current": 6.0,
                    "fe_current": 0.028,
                    "co2_enabled": False,
                },
                "result_data": {
                    "recommendation_ml": {
                        "Specialised Nutrition": 4.0,
                    }
                },
            }
        ],
        "Scape 90": [
            {
                "created_at": "2026-03-12T07:40:00",
                "dosing_interval": DosingInterval.DAILY,
                "input_data": {
                    "no3_current": 17.0,
                    "po4_current": 0.58,
                    "k_current": 11.2,
                    "fe_current": 0.06,
                    "co2_enabled": True,
                },
                "result_data": {
                    "recommendation_ml": {
                        "Makro Basic Nitrat": 2.8,
                        "Makro Basic Phosphat": 1.0,
                        "Mikro Basic Eisen": 0.8,
                    }
                },
            },
            {
                "created_at": "2026-03-19T07:40:00",
                "dosing_interval": DosingInterval.WEEKLY,
                "input_data": {
                    "no3_current": 16.0,
                    "po4_current": 0.5,
                    "k_current": 10.8,
                    "fe_current": 0.055,
                    "co2_enabled": True,
                },
                "result_data": {
                    "recommendation_ml": {
                        "Makro Basic Nitrat": 14.0,
                        "Makro Basic Phosphat": 5.0,
                        "Mikro Basic Eisen": 4.0,
                    }
                },
            },
        ],
        "Büro 54": [
            {
                "created_at": "2026-03-16T10:10:00",
                "dosing_interval": DosingInterval.WEEKLY,
                "input_data": {
                    "no3_current": 9.4,
                    "po4_current": 0.18,
                    "k_current": 6.1,
                    "fe_current": 0.02,
                    "co2_enabled": False,
                },
                "result_data": {
                    "recommendation_ml": {
                        "Specialised Nutrition": 6.0,
                    }
                },
            }
        ],
        "Diskus 450": [
            {
                "created_at": "2026-03-18T06:55:00",
                "dosing_interval": DosingInterval.WEEKLY,
                "input_data": {
                    "no3_current": 12.4,
                    "po4_current": 0.3,
                    "k_current": 8.9,
                    "fe_current": 0.03,
                    "co2_enabled": True,
                },
                "result_data": {
                    "recommendation_ml": {
                        "Makro Basic Nitrat": 35.0,
                        "Makro Basic Phosphat": 12.0,
                        "Mikro Basic Eisen": 9.0,
                    }
                },
            }
        ],
    }

    dosing_payload = {
        "Wohnzimmer 240": [
            ("2026-03-17T08:15:00", "Makro Basic Nitrat", 28.0),
            ("2026-03-17T08:16:00", "Makro Basic Phosphat", 10.0),
            ("2026-03-17T08:17:00", "Mikro Basic Eisen", 8.0),
        ],
        "Nano 30": [
            ("2026-03-09T09:00:00", "Specialised Nutrition", 4.0),
        ],
        "Scape 90": [
            ("2026-03-19T07:50:00", "Makro Basic Nitrat", 14.0),
            ("2026-03-19T07:51:00", "Makro Basic Phosphat", 5.0),
            ("2026-03-19T07:52:00", "Mikro Basic Eisen", 4.0),
        ],
        "Büro 54": [
            ("2026-03-17T10:00:00", "Specialised Nutrition", 6.0),
        ],
        "Diskus 450": [
            ("2026-03-18T07:00:00", "Makro Basic Nitrat", 35.0),
            ("2026-03-18T07:01:00", "Makro Basic Phosphat", 12.0),
            ("2026-03-18T07:02:00", "Mikro Basic Eisen", 9.0),
        ],
    }

    water_change_payload = {
        "Wohnzimmer 240": [
            ("2026-03-14T09:00:00", 35.0),
        ],
        "Nano 30": [
            ("2026-03-15T09:30:00", 50.0),
        ],
        "Scape 90": [
            ("2026-03-13T08:00:00", 40.0),
        ],
        "Büro 54": [
            ("2026-03-20T08:45:00", 25.0),
        ],
        "Diskus 450": [
            ("2026-03-21T07:30:00", 30.0),
        ],
    }

    for aquarium in aquariums:
        profile_values = target_profiles[aquarium.name]
        _, created, updated = _upsert_one(
            session=session,
            model=TargetProfile,
            lookup={"aquarium_id": aquarium.id},
            values=profile_values,
        )
        result.track(was_created=created, was_updated=updated)

        for measured_at_str, values in measurement_payload[aquarium.name]:
            _, created, updated = _upsert_one(
                session=session,
                model=Measurement,
                lookup={
                    "aquarium_id": aquarium.id,
                    "measured_at": datetime.fromisoformat(measured_at_str),
                },
                values=values,
            )
            result.track(was_created=created, was_updated=updated)

        for calculation_data in calculation_payload[aquarium.name]:
            _, created, updated = _upsert_one(
                session=session,
                model=Calculation,
                lookup={
                    "aquarium_id": aquarium.id,
                    "created_at": datetime.fromisoformat(calculation_data["created_at"]),
                },
                values={
                    "dosing_interval": calculation_data["dosing_interval"],
                    "input_data": calculation_data["input_data"],
                    "result_data": calculation_data["result_data"],
                },
            )
            result.track(was_created=created, was_updated=updated)

        for dosed_at_str, fertilizer_name, amount_ml in dosing_payload[aquarium.name]:
            fertilizer = fertilizer_by_key[fertilizer_name]
            _, created, updated = _upsert_one(
                session=session,
                model=DosingLog,
                lookup={
                    "aquarium_id": aquarium.id,
                    "fertilizer_id": fertilizer.id,
                    "dosed_at": datetime.fromisoformat(dosed_at_str),
                },
                values={"amount_ml": amount_ml},
            )
            result.track(was_created=created, was_updated=updated)

        for changed_at_str, changed_percent in water_change_payload[aquarium.name]:
            _, created, updated = _upsert_one(
                session=session,
                model=WaterChangeLog,
                lookup={
                    "aquarium_id": aquarium.id,
                    "changed_at": datetime.fromisoformat(changed_at_str),
                },
                values={"changed_percent": changed_percent},
            )
            result.track(was_created=created, was_updated=updated)

    return result


def _print_counts(session: Session) -> None:
    tables = [
        User,
        Aquarium,
        Manufacturer,
        FertilizerSystem,
        Fertilizer,
        FertilizerNutrient,
        TargetProfile,
        Measurement,
        Calculation,
        DosingLog,
        WaterChangeLog,
    ]
    print("Current row counts:")
    for table in tables:
        count = session.execute(select(func.count()).select_from(table)).scalar_one()
        print(f"  - {table.__tablename__}: {count}")


def seed() -> None:
    print("Creating database schema if missing...")
    Base.metadata.create_all(bind=engine)

    with SessionLocal() as session:
        fertilizer_by_key, fertilizer_result = _seed_fertilizers(session)
        aquariums, user_result = _seed_users_and_aquariums(session)
        history_result = _seed_aquarium_history(session, aquariums, fertilizer_by_key)
        session.commit()

        print("Seed completed.")
        print(
            "  Fertilizer data: "
            f"created={fertilizer_result.created}, "
            f"updated={fertilizer_result.updated}, "
            f"unchanged={fertilizer_result.unchanged}"
        )
        print(
            "  User/Aquarium data: "
            f"created={user_result.created}, "
            f"updated={user_result.updated}, "
            f"unchanged={user_result.unchanged}"
        )
        print(
            "  History data: "
            f"created={history_result.created}, "
            f"updated={history_result.updated}, "
            f"unchanged={history_result.unchanged}"
        )
        _print_counts(session)


if __name__ == "__main__":
    seed()
