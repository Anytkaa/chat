from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List, Optional
from .. import crud, schemas, auth, database, models

router = APIRouter(prefix="/projects", tags=["projects"])

@router.post("/", response_model=schemas.Project)
def create_project(
    project: schemas.ProjectCreate,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Только руководители и админы могут создавать проекты")
    
    return crud.create_project(db=db, project=project, creator_id=current_user.id)

@router.get("/", response_model=List[schemas.Project])
def read_projects(
    skip: int = 0,
    limit: int = 100,
    manager_id: Optional[int] = None,
    status: Optional[str] = None,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    if current_user.role == "student":
        # Студенты видят проекты, где они в команде
        projects = db.query(models.Project).join(models.Team).join(models.team_members).filter(
            models.team_members.c.user_id == current_user.id
        ).offset(skip).limit(limit).all()
    else:
        projects = crud.get_projects(db, skip=skip, limit=limit, manager_id=manager_id, status=status)
    
    return projects

@router.get("/{project_id}", response_model=schemas.Project)
def read_project(
    project_id: int,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    project = crud.get_project(db, project_id=project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Проект не найден")
    
    # Проверка доступа для студентов
    if current_user.role == "student":
        is_member = db.query(models.team_members).filter(
            models.team_members.c.user_id == current_user.id,
            models.Team.project_id == project_id
        ).join(models.Team, models.Team.id == models.team_members.c.team_id).first()
        
        if not is_member and project.manager_id != current_user.id:
            raise HTTPException(status_code=403, detail="Нет доступа к проекту")
    
    return project

@router.put("/{project_id}", response_model=schemas.Project)
def update_project(
    project_id: int,
    project_update: schemas.ProjectCreate,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Обновление проекта"""
    print(f"Пользователь: {current_user.id}, роль: {current_user.role}")
    print(f"Редактирует проект: {project_id}")
    
    # Админ может редактировать любые проекты
    if current_user.role == "admin":
        pass  # разрешено
    # Менеджер может редактировать только свои проекты
    elif current_user.role == "manager":
        project = crud.get_project(db, project_id)
        if not project:
            raise HTTPException(status_code=404, detail="Проект не найден")
        if project.manager_id != current_user.id:
            raise HTTPException(status_code=403, detail="Вы не являетесь руководителем этого проекта")
    else:
        raise HTTPException(status_code=403, detail="Недостаточно прав")
    
    project = crud.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Проект не найден")
    
    # Обновляем проект
    for key, value in project_update.dict().items():
        setattr(project, key, value)
    
    db.commit()
    db.refresh(project)
    return project
@router.delete("/{project_id}")
def delete_project(
    project_id: int,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Только админы могут удалять проекты")
    
    project = crud.get_project(db, project_id=project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Проект не найден")
    
    db.delete(project)
    db.commit()
    return {"message": "Проект успешно удален"}