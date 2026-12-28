from sqlalchemy.orm import Session

from app import models


def create_category(db: Session, name: str, description: str | None = None):
    category = models.Category(name=name, description=description)
    db.add(category)
    db.commit()
    db.refresh(category)
    return category


def get_category_by_id(db: Session, category_id: int):
    return db.query(models.Category).filter(models.Category.cid == category_id).first()


def update_category(db: Session, category_id: int, name: str, description: str | None):
    category = get_category_by_id(db, category_id)
    if category is None:
        return None

    category.name = name
    category.description = description
    db.commit()
    db.refresh(category)
    return category


def delete_category(db: Session, category_id: int):
    category = get_category_by_id(db, category_id)
    if category is None:
        return False

    db.delete(category)
    db.commit()
    return True
