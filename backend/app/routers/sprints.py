from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime, timedelta 
from .. import crud, schemas, auth, database, models

router = APIRouter(prefix="/sprints", tags=["sprints"])


@router.post("/", response_model=schemas.Sprint)
def create_sprint(
    sprint: schemas.SprintCreate,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Создание нового спринта"""
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Недостаточно прав")
    
    # Проверяем существование проекта
    project = crud.get_project(db, sprint.project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Проект не найден")
    
    # Проверяем, что даты корректны
    if sprint.start_date >= sprint.end_date:
        raise HTTPException(status_code=400, detail="Дата начала должна быть раньше даты окончания")
    
    db_sprint = models.Sprint(
        name=sprint.name,
        description=sprint.description,
        start_date=sprint.start_date,
        end_date=sprint.end_date,
        project_id=sprint.project_id
    )
    db.add(db_sprint)
    db.commit()
    db.refresh(db_sprint)
    return db_sprint


@router.get("/project/{project_id}", response_model=List[schemas.Sprint])
def get_project_sprints(
    project_id: int,
    include_archived: bool = False,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Получение всех спринтов проекта"""
    project = crud.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Проект не найден")
    
    query = db.query(models.Sprint).filter(models.Sprint.project_id == project_id)
    
    if not include_archived:
        query = query.filter(models.Sprint.is_archived == False)
    
    sprints = query.order_by(models.Sprint.start_date.desc()).all()
    
    # Преобразуем в Pydantic модели
    result = []
    for sprint in sprints:
        # Получаем задачи через связь
        task_ids = [st.task_id for st in sprint.tasks]
        tasks = db.query(models.Task).filter(models.Task.id.in_(task_ids)).all()
        
        # Создаём словарь для ответа
        sprint_dict = {
            "id": sprint.id,
            "name": sprint.name,
            "description": sprint.description,
            "start_date": sprint.start_date,
            "end_date": sprint.end_date,
            "project_id": sprint.project_id,
            "is_active": sprint.is_active,
            "is_archived": sprint.is_archived,
            "created_at": sprint.created_at,
            "completed_at": sprint.completed_at,
            "tasks": tasks
        }
        result.append(sprint_dict)
    
    return result


@router.get("/active/{project_id}", response_model=Optional[schemas.Sprint])
def get_active_sprint(
    project_id: int,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Получение активного спринта проекта"""
    project = crud.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Проект не найден")
    
    sprint = db.query(models.Sprint).filter(
        models.Sprint.project_id == project_id,
        models.Sprint.is_active == True,
        models.Sprint.is_archived == False
    ).first()
    
    if sprint:
        sprint.tasks = [st.task for st in sprint.tasks]
    
    return sprint


@router.get("/{sprint_id}/tasks", response_model=List[schemas.Task])
def get_sprint_tasks(
    sprint_id: int,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Получение всех задач спринта"""
    sprint = db.query(models.Sprint).filter(models.Sprint.id == sprint_id).first()
    if not sprint:
        raise HTTPException(status_code=404, detail="Спринт не найден")
    
    # Проверяем доступ к проекту
    project = crud.get_project(db, sprint.project_id)
    if current_user.role == "student":
        is_member = db.query(models.team_members).filter(
            models.team_members.c.user_id == current_user.id,
            models.Team.project_id == sprint.project_id
        ).join(models.Team, models.Team.id == models.team_members.c.team_id).first()
        
        if not is_member and project.manager_id != current_user.id:
            raise HTTPException(status_code=403, detail="Нет доступа к этому спринту")
    
    tasks = [st.task for st in sprint.tasks]
    return tasks


@router.put("/{sprint_id}/activate")
def activate_sprint(
    sprint_id: int,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Активация спринта (деактивирует все остальные спринты проекта)"""
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Недостаточно прав")
    
    sprint = db.query(models.Sprint).filter(models.Sprint.id == sprint_id).first()
    if not sprint:
        raise HTTPException(status_code=404, detail="Спринт не найден")
    
    # Деактивируем все спринты проекта
    db.query(models.Sprint).filter(
        models.Sprint.project_id == sprint.project_id
    ).update({models.Sprint.is_active: False})
    
    # Активируем выбранный спринт
    sprint.is_active = True
    db.commit()
    
    return {"message": f"Спринт '{sprint.name}' активирован"}


@router.post("/{sprint_id}/add-task/{task_id}")
def add_task_to_sprint(
    sprint_id: int,
    task_id: int,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Добавление задачи в спринт"""
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Недостаточно прав")
    
    sprint = db.query(models.Sprint).filter(models.Sprint.id == sprint_id).first()
    if not sprint:
        raise HTTPException(status_code=404, detail="Спринт не найден")
    
    task = crud.get_task(db, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    
    # Проверяем, что задача принадлежит тому же проекту
    if task.project_id != sprint.project_id:
        raise HTTPException(status_code=400, detail="Задача не принадлежит проекту спринта")
    
    # Проверяем, не добавлена ли уже задача
    existing = db.query(models.SprintTask).filter(
        models.SprintTask.sprint_id == sprint_id,
        models.SprintTask.task_id == task_id
    ).first()
    
    if existing:
        raise HTTPException(status_code=400, detail="Задача уже добавлена в спринт")
    
    sprint_task = models.SprintTask(
        sprint_id=sprint_id,
        task_id=task_id
    )
    db.add(sprint_task)
    db.commit()
    
    return {"message": "Задача добавлена в спринт"}


@router.delete("/{sprint_id}/remove-task/{task_id}")
def remove_task_from_sprint(
    sprint_id: int,
    task_id: int,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Удаление задачи из спринта"""
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Недостаточно прав")
    
    sprint_task = db.query(models.SprintTask).filter(
        models.SprintTask.sprint_id == sprint_id,
        models.SprintTask.task_id == task_id
    ).first()
    
    if not sprint_task:
        raise HTTPException(status_code=404, detail="Задача не найдена в спринте")
    
    db.delete(sprint_task)
    db.commit()
    
    return {"message": "Задача удалена из спринта"}


@router.post("/{sprint_id}/complete")
def complete_sprint(
    sprint_id: int,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Завершение спринта и создание нового с невыполненными задачами"""
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Недостаточно прав")
    
    sprint = db.query(models.Sprint).filter(models.Sprint.id == sprint_id).first()
    if not sprint:
        raise HTTPException(status_code=404, detail="Спринт не найден")
    
    # Отмечаем спринт как завершённый
    sprint.is_active = False
    sprint.is_archived = True
    sprint.completed_at = datetime.utcnow()
    
    # Находим невыполненные задачи
    pending_tasks = []
    for sprint_task in sprint.tasks:
        if sprint_task.task.status != 'done':
            pending_tasks.append(sprint_task.task)
    
    # Создаём новый спринт
    new_sprint = models.Sprint(
        name=f"{sprint.name} (продолжение)",
        description=sprint.description,
        start_date=datetime.utcnow(),
        end_date=datetime.utcnow() + timedelta(days=14),
        project_id=sprint.project_id,
        is_active=True
    )
    db.add(new_sprint)
    db.flush()
    
    # Копируем невыполненные задачи в новый спринт
    for task in pending_tasks:
        new_sprint_task = models.SprintTask(
            sprint_id=new_sprint.id,
            task_id=task.id
        )
        db.add(new_sprint_task)
    
    db.commit()
    
    return {
        "message": f"Спринт завершён. Создан новый спринт '{new_sprint.name}' с {len(pending_tasks)} задачами",
        "new_sprint_id": new_sprint.id
    }


@router.post("/copy-pending-tasks/{sprint_id}")
def copy_pending_tasks_to_sprint(
    sprint_id: int,
    source_sprint_id: int,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Копирование невыполненных задач из одного спринта в другой"""
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Недостаточно прав")
    
    target_sprint = db.query(models.Sprint).filter(models.Sprint.id == sprint_id).first()
    if not target_sprint:
        raise HTTPException(status_code=404, detail="Целевой спринт не найден")
    
    source_sprint = db.query(models.Sprint).filter(models.Sprint.id == source_sprint_id).first()
    if not source_sprint:
        raise HTTPException(status_code=404, detail="Исходный спринт не найден")
    
    # Получаем невыполненные задачи из исходного спринта
    pending_tasks = []
    for sprint_task in source_sprint.tasks:
        if sprint_task.task.status != 'done':
            pending_tasks.append(sprint_task.task)
    
    # Копируем их в целевой спринт
    copied_count = 0
    for task in pending_tasks:
        existing = db.query(models.SprintTask).filter(
            models.SprintTask.sprint_id == sprint_id,
            models.SprintTask.task_id == task.id
        ).first()
        
        if not existing:
            new_sprint_task = models.SprintTask(
                sprint_id=sprint_id,
                task_id=task.id
            )
            db.add(new_sprint_task)
            copied_count += 1
    
    db.commit()
    
    return {"message": f"Скопировано {copied_count} задач в спринт '{target_sprint.name}'"}


@router.put("/{sprint_id}", response_model=schemas.Sprint)
def update_sprint(
    sprint_id: int,
    sprint_update: schemas.SprintUpdate,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Обновление спринта"""
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Недостаточно прав")
    
    sprint = db.query(models.Sprint).filter(models.Sprint.id == sprint_id).first()
    if not sprint:
        raise HTTPException(status_code=404, detail="Спринт не найден")
    
    for key, value in sprint_update.dict(exclude_unset=True).items():
        setattr(sprint, key, value)
    
    db.commit()
    db.refresh(sprint)
    sprint.tasks = [st.task for st in sprint.tasks]
    
    return sprint


@router.delete("/{sprint_id}")
def delete_sprint(
    sprint_id: int,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Удаление спринта"""
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Недостаточно прав")
    
    sprint = db.query(models.Sprint).filter(models.Sprint.id == sprint_id).first()
    if not sprint:
        raise HTTPException(status_code=404, detail="Спринт не найден")
    
    db.delete(sprint)
    db.commit()
    
    return {"message": "Спринт удалён"}