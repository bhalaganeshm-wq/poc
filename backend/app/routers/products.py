from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import InvoiceItem, Product
from ..querying import like_pattern
from ..schemas import Page, ProductIn, ProductOut
from ..security import get_current_user, require_admin

router = APIRouter(prefix="/api/products", tags=["products"], dependencies=[Depends(get_current_user)])


@router.get("", response_model=Page[ProductOut])
def list_products(
    q: str = Query(default="", max_length=100),
    low_stock: bool = False,
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    stmt = select(Product)
    if q.strip():
        pattern = like_pattern(q.strip())
        stmt = stmt.where(
            or_(
                Product.name.ilike(pattern, escape="\\"),
                Product.category.ilike(pattern, escape="\\"),
                Product.hsn_code.ilike(pattern, escape="\\"),
            )
        )
    if low_stock:
        stmt = stmt.where(Product.stock_qty <= Product.low_stock_alert)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    items = db.scalars(stmt.order_by(Product.name).limit(limit).offset(offset)).all()
    return {"items": items, "total": total}


@router.post("", response_model=ProductOut, status_code=status.HTTP_201_CREATED)
def create_product(body: ProductIn, db: Session = Depends(get_db)):
    product = Product(**body.model_dump())
    db.add(product)
    db.commit()
    return product


def _get(db: Session, product_id: int) -> Product:
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    return product


@router.get("/{product_id}", response_model=ProductOut)
def read_product(product_id: int, db: Session = Depends(get_db)):
    return _get(db, product_id)


@router.put("/{product_id}", response_model=ProductOut)
def update_product(product_id: int, body: ProductIn, db: Session = Depends(get_db)):
    product = _get(db, product_id)
    for field, value in body.model_dump().items():
        setattr(product, field, value)
    db.commit()
    return product


@router.delete("/{product_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(require_admin)])
def delete_product(product_id: int, db: Session = Depends(get_db)):
    product = _get(db, product_id)
    if db.scalar(select(InvoiceItem.id).where(InvoiceItem.product_id == product_id).limit(1)):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Product is used on invoices and cannot be deleted")
    db.delete(product)
    db.commit()
