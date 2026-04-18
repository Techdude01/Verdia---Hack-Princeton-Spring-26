from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db import models
from app.db.session import Base
from app.ingestion import webhooks


def make_db():
    engine = create_engine("sqlite:///:memory:", future=True)
    Base.metadata.create_all(engine)
    session_cls = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    return session_cls()


def make_user(db):
    user = models.User(
        clerk_user_id="knot-test-user",
        email="knot-test@example.com",
        role="patient",
        profile_json={"baseline_A1C": 5.9},
        baseline_premium_cents=42000,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def test_ingest_transactions_is_idempotent_and_tracks_account():
    db = make_db()
    user = make_user(db)

    tx = {
        "id": "tx-001",
        "datetime": "2026-04-18T10:00:00Z",
        "order_status": "DELIVERED",
        "products": [
            {
                "external_id": "prod-1",
                "name": "Greek Yogurt Plain",
                "quantity": 1,
                "price": {"unit_price": "5.50", "total": "5.50"},
            },
            {
                "external_id": "prod-2",
                "name": "Blueberries",
                "quantity": 2,
                "price": {"unit_price": "4.25", "total": "8.50"},
            },
        ],
    }

    events = webhooks.ingest_transactions(db, user, [tx], merchant={"id": 19, "name": "DoorDash"})
    assert len(events) == 2
    assert db.query(models.FoodEvent).count() == 2

    account = db.query(models.KnotAccount).one()
    assert account.merchant_id == 19
    assert account.merchant_name == "DoorDash"

    again = webhooks.ingest_transactions(db, user, [tx], merchant={"id": 19, "name": "DoorDash"})
    assert again == []
    assert db.query(models.FoodEvent).count() == 2


def test_ingest_transactions_updates_existing_rows_and_removes_stale_products():
    db = make_db()
    user = make_user(db)

    first = {
        "id": "tx-002",
        "datetime": "2026-04-18T10:00:00Z",
        "order_status": "DELIVERED",
        "products": [
            {
                "external_id": "prod-a",
                "name": "Turkey Sandwich",
                "quantity": 1,
                "price": {"unit_price": "9.00", "total": "9.00"},
            },
            {
                "external_id": "prod-b",
                "name": "Granola Bar",
                "quantity": 1,
                "price": {"unit_price": "3.00", "total": "3.00"},
            },
        ],
    }
    webhooks.ingest_transactions(db, user, [first], merchant={"id": 19, "name": "DoorDash"})

    updated = {
        "id": "tx-002",
        "datetime": "2026-04-18T11:30:00Z",
        "order_status": "DELIVERED",
        "products": [
            {
                "external_id": "prod-a",
                "name": "Turkey Sandwich Deluxe",
                "quantity": 2,
                "price": {"unit_price": "10.50", "total": "21.00"},
            }
        ],
    }
    changed = webhooks.ingest_transactions(db, user, [updated], merchant={"id": 19, "name": "DoorDash"})

    assert len(changed) == 1
    rows = db.query(models.FoodEvent).order_by(models.FoodEvent.item_name).all()
    assert len(rows) == 1
    assert rows[0].item_name == "Turkey Sandwich Deluxe"
    assert rows[0].quantity == 2
    assert rows[0].unit_price_cents == 1050


def test_ingest_transactions_skips_refunded_orders():
    db = make_db()
    user = make_user(db)

    refunded = {
        "id": "tx-003",
        "datetime": "2026-04-18T10:00:00Z",
        "order_status": "REFUNDED",
        "products": [
            {
                "external_id": "prod-r",
                "name": "Frozen Pizza",
                "quantity": 1,
                "price": {"unit_price": "8.00", "total": "8.00"},
            }
        ],
    }

    changed = webhooks.ingest_transactions(db, user, [refunded], merchant={"id": 19, "name": "DoorDash"})
    assert changed == []
    assert db.query(models.FoodEvent).count() == 0
