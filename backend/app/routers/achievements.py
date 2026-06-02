from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
from .. import crud, schemas, auth, database, models

router = APIRouter(prefix="/achievements", tags=["achievements"])

@router.post("/", response_model=schemas.Achievement)
def create_achievement(
    achievement: schemas.AchievementCreate,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Создание достижения (админ и руководитель)"""
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Только администраторы и руководители могут создавать достижения")
    return crud.create_achievement(db=db, achievement=achievement, created_by=current_user.id)

@router.get("/", response_model=List[schemas.Achievement])
def get_achievements(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Получение списка всех достижений"""
    return db.query(models.Achievement).offset(skip).limit(limit).all()

@router.get("/student/{student_id}", response_model=List[schemas.Achievement])
def get_student_achievements(
    student_id: int,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Получение достижений конкретного ученика"""
    if current_user.role == "student" and current_user.id != student_id:
        raise HTTPException(status_code=403, detail="Недостаточно прав")
    
    student = crud.get_user(db, student_id)
    if not student:
        raise HTTPException(status_code=404, detail="Ученик не найден")
    
    return student.achievements

@router.post("/assign/{achievement_id}/student/{student_id}")
def assign_achievement(
    achievement_id: int,
    student_id: int,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Назначение достижения ученику (админ и руководитель)"""
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Только администраторы и руководители могут назначать достижения")
    
    result = crud.assign_achievement_to_student(db, achievement_id, student_id)
    if not result:
        raise HTTPException(status_code=404, detail="Достижение или ученик не найдены")
    
    return {"message": "Достижение назначено"}

@router.put("/{achievement_id}", response_model=schemas.Achievement)
def update_achievement(
    achievement_id: int,
    achievement: schemas.AchievementCreate,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Только руководители и админы могут редактировать")
    db_achievement = db.query(models.Achievement).filter(models.Achievement.id == achievement_id).first()
    if not db_achievement:
        raise HTTPException(status_code=404, detail="Достижение не найдено")
    for key, value in achievement.dict().items():
        setattr(db_achievement, key, value)
    db.commit()
    db.refresh(db_achievement)
    return db_achievement

@router.delete("/{achievement_id}")
def delete_achievement(
    achievement_id: int,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Удаление достижения (только админ)"""
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Только администраторы могут удалять достижения")
    
    achievement = db.query(models.Achievement).filter(models.Achievement.id == achievement_id).first()
    if not achievement:
        raise HTTPException(status_code=404, detail="Достижение не найдено")
    
    db.delete(achievement)
    db.commit()
    return {"message": "Достижение удалено"}

