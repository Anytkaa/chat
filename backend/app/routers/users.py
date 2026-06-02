from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.orm import Session
from typing import List, Optional
import os
import shutil
from datetime import datetime  # 👈 ВАЖНО: добавить этот импорт!
from .. import crud, schemas, auth, database, models

router = APIRouter(prefix="/users", tags=["users"])

# Директория для аватаров
AVATAR_DIR = "avatars"
os.makedirs(AVATAR_DIR, exist_ok=True)


@router.post("/", response_model=schemas.User)
def create_user(
    user: schemas.UserCreate, 
    db: Session = Depends(database.get_db)
):
    """Создание нового пользователя"""
    db_user = crud.get_user_by_username(db, username=user.username)
    if db_user:
        raise HTTPException(status_code=400, detail="Имя пользователя уже занято")
    return crud.create_user(db=db, user=user)


@router.get("/", response_model=List[schemas.User])
def read_users(
    skip: int = 0, 
    limit: int = 100, 
    role: Optional[str] = None,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Получение списка пользователей (только для админа и руководителя)"""
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Недостаточно прав")
    
    users = crud.get_users(db, skip=skip, limit=limit, role=role)
    return users


@router.get("/by-project/{project_id}", response_model=List[schemas.User])
def get_users_by_project(
    project_id: int,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Получить всех пользователей проекта (для выбора исполнителей)"""
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Недостаточно прав")
    
    # Находим всех участников проекта через команды
    users = db.query(models.User).join(
        models.team_members
    ).join(
        models.Team
    ).filter(
        models.Team.project_id == project_id
    ).all()
    
    # Добавляем руководителя проекта
    project = crud.get_project(db, project_id)
    if project and project.manager:
        if project.manager not in users:
            users.append(project.manager)
    
    return users


@router.get("/{user_id}", response_model=schemas.User)
def read_user(
    user_id: int, 
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Получение пользователя по ID"""
    db_user = crud.get_user(db, user_id=user_id)
    if db_user is None:
        raise HTTPException(status_code=404, detail="Пользователь не найден")
    
    # Ученики могут видеть только свой профиль
    if current_user.role == "student" and current_user.id != user_id:
        raise HTTPException(status_code=403, detail="Недостаточно прав")
    
    return db_user


@router.post("/register-student", response_model=schemas.User)
def register_student(
    student: schemas.UserCreate,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Регистрация ученика (только для админа и руководителя)"""
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Только руководители и админы могут регистрировать учеников")
    
    student.role = "student"
    return crud.create_user(db=db, user=student)


@router.post("/register-manager", response_model=schemas.User)
def register_manager(
    manager: schemas.UserCreate,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Регистрация руководителя (только для админа)"""
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Только админы могут регистрировать руководителей")
    
    manager.role = "manager"
    return crud.create_user(db=db, user=manager)


@router.put("/{user_id}", response_model=schemas.User)
def update_user(
    user_id: int,
    user_update: schemas.UserCreate,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Обновление пользователя"""
    if current_user.role != "admin" and current_user.id != user_id:
        raise HTTPException(status_code=403, detail="Недостаточно прав")
    
    return crud.update_user(db=db, user_id=user_id, user_update=user_update)


@router.delete("/{user_id}")
def delete_user(
    user_id: int,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Удаление пользователя (только для админа)"""
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Только админы могут удалять пользователей")
    
    user = crud.get_user(db, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")
    
    # Удаляем аватар, если есть
    if user.avatar and os.path.exists(user.avatar):
        os.remove(user.avatar)
    
    db.delete(user)
    db.commit()
    return {"message": "Пользователь удален"}


# ============================================
# ЭНДПОИНТЫ ДЛЯ РАБОТЫ С АВАТАРАМИ
# ============================================

@router.post("/{user_id}/avatar")
async def upload_avatar(
    user_id: int,
    avatar: UploadFile = File(...),
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Загрузка аватара пользователя"""
    # Проверяем права (только сам пользователь или админ)
    if current_user.id != user_id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Недостаточно прав")
    
    user = crud.get_user(db, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")
    
    # Удаляем старый аватар, если есть
    if user.avatar and os.path.exists(user.avatar):
        os.remove(user.avatar)
    
    # Сохраняем новый аватар
    file_extension = avatar.filename.split('.')[-1] if '.' in avatar.filename else 'png'
    filename = f"avatar_{user_id}_{int(datetime.now().timestamp())}.{file_extension}"
    filepath = os.path.join(AVATAR_DIR, filename)
    
    with open(filepath, "wb") as buffer:
        shutil.copyfileobj(avatar.file, buffer)
    
    # Обновляем запись в БД
    user.avatar = filepath
    db.commit()
    
    return {"message": "Аватар загружен", "avatar_url": filepath}


@router.get("/{user_id}/avatar")
async def get_avatar(
    user_id: int,
    db: Session = Depends(database.get_db)
):
    """Получение аватара пользователя"""
    from fastapi.responses import FileResponse
    
    user = crud.get_user(db, user_id)
    if not user or not user.avatar or not os.path.exists(user.avatar):
        raise HTTPException(status_code=404, detail="Аватар не найден")
    
    return FileResponse(user.avatar)


@router.delete("/{user_id}/avatar")
def delete_avatar(
    user_id: int,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Удаление аватара пользователя"""
    # Проверяем права (только сам пользователь или админ)
    if current_user.id != user_id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Недостаточно прав")
    
    user = crud.get_user(db, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")
    
    if user.avatar and os.path.exists(user.avatar):
        os.remove(user.avatar)
        user.avatar = None
        db.commit()
        return {"message": "Аватар удален"}
    
    raise HTTPException(status_code=404, detail="Аватар не найден")