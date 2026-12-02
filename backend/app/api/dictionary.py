"""基础数据字典接口。寻物、招领、筛选器共用这些列表。"""

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Category, Department, Location
from app.schemas.dictionary import CategoryOut, DepartmentOut, LocationOut

router = APIRouter(tags=["dictionary"])


@router.get("/categories", response_model=list[CategoryOut])
def list_categories(db: Session = Depends(get_db)) -> list[Category]:
    stmt = (
        select(Category)
        .where(Category.is_active.is_(True))
        .order_by(Category.sort_order, Category.id)
    )
    return list(db.scalars(stmt))


@router.get("/locations", response_model=list[LocationOut])
def list_locations(db: Session = Depends(get_db)) -> list[Location]:
    stmt = select(Location).where(Location.is_active.is_(True)).order_by(Location.id)
    return list(db.scalars(stmt))


@router.get("/departments", response_model=list[DepartmentOut])
def list_departments(db: Session = Depends(get_db)) -> list[Department]:
    stmt = (
        select(Department).where(Department.is_active.is_(True)).order_by(Department.id)
    )
    return list(db.scalars(stmt))
