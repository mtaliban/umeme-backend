"""Nyumbani: siku ya mwisho yenye data, au tarehe uliyochagua."""

from fastapi import APIRouter, Depends

from ..auth import current_shop_id
from ..db import db
from ..services import summary as summary_service
from ..tz import parse_day, today_str

router = APIRouter(tags=["home"])


async def _payload(sid, day: str) -> dict:
    summary = await summary_service.day_summary(sid, day)
    top = await summary_service.sold_items_home(sid, day)

    sheet = await db.daily_sheets.find_one({"shop_id": sid, "date": day}) or {}
    expenses = [
        {"name": e["name"], "amount": int(e.get("amount", 0))}
        for e in (sheet.get("expenses") or [])
    ]

    return {
        "day": day,
        # `date` ni jina la ziada kwa app mpya — sawa na `day`.
        "date": day,
        "today": today_str(),
        "summary": summary,
        "top": top,
        "expenses": expenses,
    }


@router.get("/home")
async def home(date: str | None = None, sid=Depends(current_shop_id)):
    """Home: `?date=YYYY-MM-DD` inarudisha mauzo ya tarehe hiyo (siku za nyuma pia).

    Bila `date`, inarudisha siku ya mwisho yenye data kama kawaida.
    """
    if date:
        return await _payload(sid, parse_day(date).isoformat())

    day = await summary_service.last_day_with_data(sid)
    if day is None:
        return {
            "day": None,
            "date": None,
            "today": today_str(),
            "summary": None,
            "top": [],
            "expenses": [],
        }

    return await _payload(sid, day)
