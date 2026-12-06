import uuid
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import JSON, BigInteger, Integer, String, UniqueConstraint, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

from .config import settings


def now():
    return datetime.now(timezone.utc)


def stamp():
    return now().isoformat()


def month_key(value=None):
    return (value or now()).astimezone(ZoneInfo("America/Argentina/Buenos_Aires")).strftime("%Y-%m")


class Base(DeclarativeBase):
    pass


class Record(Base):
    __tablename__ = "records"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    workspace: Mapped[str] = mapped_column(String(12), index=True)
    kind: Mapped[str] = mapped_column(String(40), index=True)
    key: Mapped[str] = mapped_column(String(180), default="")
    payload: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[str] = mapped_column(String(40), default=stamp)
    __table_args__ = (UniqueConstraint("workspace", "kind", "key"),)


class Budget(Base):
    __tablename__ = "budget"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    spent: Mapped[int] = mapped_column(BigInteger, default=0)
    reserved: Mapped[int] = mapped_column(BigInteger, default=0)
    blocked: Mapped[int] = mapped_column(Integer, default=0)
    version: Mapped[int] = mapped_column(Integer, default=0)


class Usage(Base):
    __tablename__ = "usage"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    module: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20), default="reserved")
    reserved: Mapped[int] = mapped_column(BigInteger)
    cost: Mapped[int] = mapped_column(BigInteger, default=0)
    detail: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[str] = mapped_column(String(40), default=stamp)


class Lease(Base):
    __tablename__ = "leases"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    expires: Mapped[int] = mapped_column(BigInteger, default=0)


database_url = settings.database_url
if database_url.startswith(("postgresql://", "postgres://")):
    database_url = "postgresql+psycopg://" + database_url.split("://", 1)[1]
engine = create_engine(
    database_url,
    connect_args={"check_same_thread": False, "timeout": 30} if settings.database_url.startswith("sqlite") else {},
    pool_pre_ping=True,
)
Session = sessionmaker(engine, expire_on_commit=False)


def add_record(session, workspace, kind, payload, key=None):
    r = Record(workspace=workspace, kind=kind, payload=payload, key=key or str(uuid.uuid4()))
    session.add(r)
    session.flush()
    return r


def records(session, workspace, kind):
    from sqlalchemy import select

    return list(session.scalars(select(Record).where(Record.workspace == workspace, Record.kind == kind).order_by(Record.created_at, Record.id)))


def audit(session, workspace, action, detail):
    add_record(session, workspace, "audit", {"action": action, "detail": detail, "at": stamp()})
