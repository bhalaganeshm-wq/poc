from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Company
from ..schemas import CompanyIn, CompanyOut
from ..security import get_current_user, require_admin

router = APIRouter(prefix="/api/company", tags=["company"])


def get_company(db: Session) -> Company:
    company = db.scalar(select(Company).order_by(Company.id).limit(1))
    if company is None:
        company = Company()
        db.add(company)
        db.commit()
    return company


@router.get("", response_model=CompanyOut, dependencies=[Depends(get_current_user)])
def read_company(db: Session = Depends(get_db)):
    return get_company(db)


@router.put("", response_model=CompanyOut, dependencies=[Depends(require_admin)])
def update_company(body: CompanyIn, db: Session = Depends(get_db)):
    company = get_company(db)
    for field, value in body.model_dump().items():
        setattr(company, field, value)
    db.commit()
    return company
