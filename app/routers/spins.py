from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Prize, SpinResult
from app.schemas import SpinHistoryItem, SpinHistoryPage, SpinRequest, SpinResponse
from app.services.spin import choose_prize

router = APIRouter(prefix="/api/spins", tags=["spins"])


@router.get("", response_model=SpinHistoryPage)
def list_spins(
    limit: int = Query(default=20, ge=1, le=100),
    before_id: int | None = Query(default=None, ge=1, le=2**63 - 1),
    db: Session = Depends(get_db),
) -> SpinHistoryPage:
    query = select(
        SpinResult.id,
        SpinResult.player_name,
        SpinResult.phone_number,
        SpinResult.address,
        Prize.name,
        SpinResult.created_at,
    ).join(SpinResult.prize)
    if before_id is not None:
        query = query.where(SpinResult.id < before_id)
    rows = db.execute(query.order_by(SpinResult.id.desc()).limit(limit + 1)).all()

    items = []
    for spin_id, player_name, phone_number, address, prize_name, created_at in rows[:limit]:
        phone_digits = "".join(char for char in (phone_number or "") if char in "0123456789")
        masked_phone = f"••••••{phone_digits[-4:]}" if len(phone_digits) >= 8 else "••••••"
        items.append(SpinHistoryItem(
            spin_id=spin_id,
            player_name=player_name,
            masked_phone_number=masked_phone if (phone_number or "").strip() else None,
            has_address=bool((address or "").strip()),
            prize_name=prize_name,
            created_at=created_at,
        ))

    return SpinHistoryPage(items=items, next_before_id=items[-1].spin_id if len(rows) > limit else None)


@router.post("", response_model=SpinResponse, status_code=201)
def create_spin(payload: SpinRequest, request: Request, db: Session = Depends(get_db)) -> SpinResponse:
    prizes = list(db.scalars(select(Prize).where(Prize.is_active.is_(True)).order_by(Prize.sort_order)))
    try:
        prize = choose_prize(prizes)
    except ValueError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error

    result = SpinResult(
        player_name=payload.player_name,
        phone_number=payload.phone_number,
        address=payload.address,
        prize_code=prize.code,
        client_ip=request.client.host if request.client else None,
    )
    try:
        db.add(result)
        db.commit()
        db.refresh(result)
    except Exception:
        db.rollback()
        raise
    return SpinResponse(prize_code=prize.code, prize_name=prize.name, spin_id=result.id)
