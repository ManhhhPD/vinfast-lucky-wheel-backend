from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models import Prize, SpinResult


def test_public_history_shows_full_names_masks_contact_details_and_paginates():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        prize = Prize(code="cash", name="Tiền mặt", probability_bp=10000)
        db.add(prize)
        for spin_id in (1, 2, 3):
            db.add(SpinResult(
                id=spin_id,
                player_name="Nguyễn Văn An",
                phone_number="0900000000" if spin_id != 1 else None,
                address="Địa chỉ riêng" if spin_id != 1 else None,
                client_ip="127.0.0.1",
                prize=prize,
            ))
        db.commit()

    def use_test_db():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = use_test_db
    try:
        with TestClient(app) as client:
            response = client.get("/api/spins", params={"limit": 2})
            assert response.status_code == 200
            page = response.json()
            assert [item["spin_id"] for item in page["items"]] == [3, 2]
            assert page["next_before_id"] == 2
            assert page["items"][0] == {
                "spin_id": 3,
                "player_name": "Nguyễn Văn An",
                "masked_phone_number": "••••••0000",
                "has_address": True,
                "prize_name": "Tiền mặt",
                "created_at": page["items"][0]["created_at"],
            }

            older = client.get("/api/spins", params={"before_id": 2}).json()
            assert [item["spin_id"] for item in older["items"]] == [1]
            assert older["items"][0]["masked_phone_number"] is None
            assert older["items"][0]["has_address"] is False
            assert older["next_before_id"] is None
            assert client.get("/api/spins", params={"before_id": 1}).json() == {
                "items": [], "next_before_id": None,
            }
            assert client.get("/api/spins", params={"limit": 101}).status_code == 422
    finally:
        app.dependency_overrides.pop(get_db)
        engine.dispose()
