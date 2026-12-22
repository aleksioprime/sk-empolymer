"""Admin submits a Mosquitto verifier. The broker pulls it over HTTPS."""
from hashlib import sha256
from secrets import compare_digest
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.postgres import get_db_session
from src.dependencies.security import role_required
from src.schemas.security import UserJWT

router = APIRouter()
DB = Annotated[AsyncSession, Depends(get_db_session)]
Admin = Annotated[UserJWT, Depends(role_required(admin=True, superuser=True))]
Station = Annotated[str, Field(pattern=r"^station-[0-9a-f]{16}$")]
Verifier = Annotated[str, Field(pattern=r"^\$7\$20000\$[A-Za-z0-9+/]{86}==\$[A-Za-z0-9+/]{86}==$")]


class Request(BaseModel):
    name: Station
    verifier: Verifier


class Result(BaseModel):
    name: Station
    digest: str = Field(pattern=r"^[a-f0-9]{64}$")
    success: bool


async def registrar(db: DB, x_registrar: Annotated[str, Header()] = "") -> None:
    expected = await db.scalar(text("SELECT digest FROM mqtt_registrar WHERE id=1"))
    if not expected or not x_registrar or not compare_digest(expected, sha256(x_registrar.encode()).hexdigest()):
        raise HTTPException(403, "Регистратор не авторизован")


@router.post("/")
async def submit(body: Request, user: Admin, db: DB) -> dict:
    allowed = await db.scalar(text("SELECT is_admin OR is_superuser FROM users WHERE id=:uid"),
                              dict(uid=user.user_id))
    if not allowed:
        raise HTTPException(403)
    if not await db.scalar(text("SELECT EXISTS(SELECT 1 FROM mqtt_registrar)")):
        raise HTTPException(503, "Регистратор не подключён")
    params = dict(name=body.name, owner=user.user_id, verifier=body.verifier,
                  digest=sha256(body.verifier.encode()).hexdigest())
    # Retries have exactly the same id and verifier, and cannot reset an account.
    await db.execute(text("SELECT pg_advisory_xact_lock(hashtext(:name))"), params)
    row = (await db.execute(text("SELECT digest, state, created < now()-interval '2 minutes' "
                                 "FROM mqtt_enrollments WHERE name=:name FOR UPDATE"), params)).first()
    if row:
        if row.digest != params["digest"]:
            raise HTTPException(409)
        if row.state == "ready" or (row.state == "pending" and not row[2]):
            return {"state": row.state}
        if row.state == "failed" and not row[2]:
            raise HTTPException(502)
    if await db.scalar(text("SELECT EXISTS(SELECT 1 FROM devices WHERE name=:name)"), params):
        raise HTTPException(409)
    if await db.scalar(text("SELECT count(*) FROM mqtt_enrollments WHERE owner_id=:owner "
                            "AND created > now()-interval '1 hour'"), params) >= 60:
        raise HTTPException(429)
    await db.execute(text("""INSERT INTO mqtt_enrollments(name, owner_id, verifier, digest, state)
        VALUES (:name, :owner, :verifier, :digest, 'pending')
        ON CONFLICT(name) DO UPDATE SET created=now(), state='pending', verifier=excluded.verifier"""), params)
    await db.commit()
    return {"state": "pending"}


@router.post("/next/", dependencies=[Depends(registrar)])
async def next_job(db: DB, response: Response) -> dict:
    response.headers["Cache-Control"] = "no-store"
    await db.execute(text("""UPDATE mqtt_enrollments SET state='expired', verifier=NULL
        WHERE state='pending' AND created < now()-interval '2 minutes'"""))
    job = (await db.execute(text("""SELECT name, verifier FROM mqtt_enrollments
        WHERE state='pending' ORDER BY created LIMIT 1"""))).mappings().first()
    await db.commit()
    return dict(job or {})


@router.post("/result/", dependencies=[Depends(registrar)])
async def complete(body: Result, db: DB) -> dict:
    result = await db.execute(text("""UPDATE mqtt_enrollments SET state=:state, verifier=NULL
        WHERE name=:name AND digest=:digest AND state='pending'"""),
        dict(state="ready" if body.success else "failed", name=body.name, digest=body.digest))
    await db.commit()
    return {"accepted": result.rowcount == 1}
