from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.user_profile import UserProfileRead, UserProfileWrite
from app.services.user_profile import get_profile, save_profile

router = APIRouter(prefix="/profile", tags=["profile"])


@router.get("", response_model=UserProfileRead)
def read_profile(db: Session = Depends(get_db)) -> UserProfileRead:
    profile = get_profile(db)
    if profile is None:
        raise HTTPException(status_code=404, detail="No profile has been created yet.")
    return UserProfileRead.model_validate(profile)


@router.put("", response_model=UserProfileRead)
def put_profile(values: UserProfileWrite, db: Session = Depends(get_db)) -> UserProfileRead:
    try:
        profile = save_profile(db, values)
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=500, detail="Unable to save preferences.") from exc
    return UserProfileRead.model_validate(profile)
