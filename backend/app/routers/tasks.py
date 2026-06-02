from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime, timedelta
import os
import shutil
from sqlalchemy import func
from .. import crud, schemas, auth, database, models
from .. import models as task_models

# ВАЖНО: префикс без слеша
router = APIRouter(prefix="/tasks", tags=["tasks"])

# Директория для загрузки файлов
UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)


@router.post("", response_model=schemas.Task)  # Без слеша!
def create_task(
    task: schemas.TaskCreate,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Создание новой задачи"""
    print(f"Creating task with data: {task.dict()}")
    print(f"Current user: {current_user.id}, role: {current_user.role}")
    
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Только руководители могут создавать задачи")
    
    # Проверяем существование проекта
    project = crud.get_project(db, task.project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Проект не найден")
    
    # Проверяем существование исполнителя
    if task.assignee_id:
        assignee = crud.get_user(db, task.assignee_id)
        if not assignee:
            raise HTTPException(status_code=404, detail="Исполнитель не найден")
        if assignee.role != "student":
            raise HTTPException(status_code=400, detail="Исполнителем может быть только ученик")
    
    return crud.create_task(db=db, task=task, creator_id=current_user.id)


@router.get("/project/{project_id}", response_model=List[schemas.Task])
def read_tasks_by_project(
    project_id: int,
    status: Optional[str] = None,
    assignee_id: Optional[int] = None,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Получение задач проекта"""
    # Проверка доступа к проекту
    project = crud.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Проект не найден")
    
    if current_user.role == "student":
        # Студент видит только свои задачи
        return crud.get_tasks_by_project(db, project_id=project_id, status=status, assignee_id=current_user.id)
    
    return crud.get_tasks_by_project(db, project_id=project_id, status=status, assignee_id=assignee_id)


@router.get("/{task_id}", response_model=schemas.Task)
def read_task(
    task_id: int,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Получение задачи по ID"""
    task = crud.get_task(db, task_id=task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    
    # Проверка доступа
    if current_user.role == "student" and task.assignee_id != current_user.id:
        raise HTTPException(status_code=403, detail="Нет доступа к этой задаче")
    
    return task


@router.put("/{task_id}/status", response_model=schemas.Task)
def update_task_status(
    task_id: int,
    status_data: dict,  # Принимаем JSON объект
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Обновление статуса задачи"""
    print(f"Обновление статуса задачи {task_id}")
    print(f"Полученные данные: {status_data}")
    
    task = crud.get_task(db, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    
    # Студент может менять статус только своих задач
    if current_user.role == "student" and task.assignee_id != current_user.id:
        raise HTTPException(status_code=403, detail="Недостаточно прав")
    
    # Получаем новый статус из JSON
    new_status = status_data.get("status")
    if not new_status:
        raise HTTPException(status_code=400, detail="Поле 'status' обязательно")
    
    valid_statuses = ["todo", "in_progress", "review", "done"]
    if new_status not in valid_statuses:
        raise HTTPException(status_code=400, detail=f"Статус должен быть одним из: {valid_statuses}")
    
    # Обновляем статус
    task.status = new_status
    task.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(task)
    
    print(f"Статус задачи {task_id} обновлён на {new_status}")
    
    return task


@router.put("/{task_id}", response_model=schemas.Task)
def update_task(
    task_id: int,
    task_update: schemas.TaskCreate,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Полное обновление задачи"""
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Недостаточно прав")
    
    task = crud.get_task(db, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    
    # Проверяем существование исполнителя
    if task_update.assignee_id:
        assignee = crud.get_user(db, task_update.assignee_id)
        if not assignee:
            raise HTTPException(status_code=404, detail="Исполнитель не найден")
        if assignee.role != "student":
            raise HTTPException(status_code=400, detail="Исполнителем может быть только ученик")
    
    # Обновляем задачу
    for key, value in task_update.dict().items():
        setattr(task, key, value)
    task.updated_at = datetime.utcnow()
    
    db.commit()
    db.refresh(task)
    return task


@router.delete("/{task_id}")
def delete_task(
    task_id: int,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Удаление задачи"""
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Недостаточно прав")
    
    task = crud.get_task(db, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    
    db.delete(task)
    db.commit()
    return {"message": "Задача удалена"}


# ============================================
# ЭНДПОИНТЫ ДЛЯ РАБОТЫ С ФАЙЛАМИ (ВЛОЖЕНИЯМИ)
# ============================================

@router.post("/{task_id}/attachments")
async def upload_attachment(
    task_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Загрузка вложения к задаче"""
    task = crud.get_task(db, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    
    # Только участники проекта могут загружать файлы
    if current_user.role == "student":
        if task.assignee_id != current_user.id:
            raise HTTPException(status_code=403, detail="Нет доступа к этой задаче")
    
    # Создаём уникальное имя файла
    filename = f"{datetime.now().timestamp()}_{file.filename}"
    filepath = os.path.join(UPLOAD_DIR, filename)
    
    # Сохраняем файл
    with open(filepath, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    
    # Сохраняем информацию в БД
    attachment = models.Attachment(
        filename=file.filename,
        filepath=filepath,
        file_type=file.content_type,
        task_id=task_id,
        uploaded_by=current_user.id
    )
    db.add(attachment)
    db.commit()
    db.refresh(attachment)
    
    return attachment


@router.get("/{task_id}/attachments", response_model=List[schemas.Attachment])
def get_attachments(
    task_id: int,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Получение всех вложений задачи"""
    task = crud.get_task(db, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    
    # Проверка доступа
    if current_user.role == "student" and task.assignee_id != current_user.id:
        raise HTTPException(status_code=403, detail="Нет доступа к этой задаче")
    
    return db.query(models.Attachment).filter(models.Attachment.task_id == task_id).all()


@router.delete("/attachments/{attachment_id}")
def delete_attachment(
    attachment_id: int,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Удаление вложения"""
    attachment = db.query(models.Attachment).filter(models.Attachment.id == attachment_id).first()
    if not attachment:
        raise HTTPException(status_code=404, detail="Вложение не найдено")
    
    # Проверяем права доступа
    task = crud.get_task(db, attachment.task_id)
    if current_user.role not in ["admin", "manager"] and task.assignee_id != current_user.id:
        raise HTTPException(status_code=403, detail="Недостаточно прав")
    
    # Удаляем физический файл
    if os.path.exists(attachment.filepath):
        os.remove(attachment.filepath)
    
    # Удаляем запись из БД
    db.delete(attachment)
    db.commit()
    
    return {"message": "Вложение удалено"}


# ============================================
# НОВЫЙ ЭНДПОИНТ ДЛЯ ГРАФИКА ВЫПОЛНЕННЫХ ЗАДАЧ
# ============================================

@router.get("/project/{project_id}/completed-per-day")
def get_completed_tasks_per_day(
    project_id: int,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Количество выполненных задач по дням за последние 7 дней для графика"""
    
    # Проверяем доступ к проекту
    project = crud.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Проект не найден")
    
    if current_user.role == "student":
        is_member = db.query(models.team_members).filter(
            models.team_members.c.user_id == current_user.id,
            models.Team.project_id == project_id
        ).join(models.Team, models.Team.id == models.team_members.c.team_id).first()
        
        if not is_member and project.manager_id != current_user.id:
            raise HTTPException(status_code=403, detail="Нет доступа к проекту")
    
    end_date = datetime.utcnow()
    start_date = end_date - timedelta(days=7)
    
    # Получаем выполненные задачи за последние 7 дней
    results = db.query(
        func.date(models.Task.updated_at).label('day'),
        func.count(models.Task.id).label('count')
    ).filter(
        models.Task.project_id == project_id,
        models.Task.status == 'done',
        models.Task.updated_at >= start_date
    ).group_by(func.date(models.Task.updated_at)).all()
    
    # Формируем данные для всех дней недели
    days_order = ['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс']
    result_data = {day: 0 for day in days_order}
    
    for r in results:
        if r.day:
            weekday = r.day.weekday()  # 0 = Понедельник
            day_name = days_order[weekday]
            result_data[day_name] = r.count
    
    return [{"name": day, "задачи": result_data[day]} for day in days_order]


# ============================================
# ЭНДПОИНТЫ ДЛЯ КОММЕНТАРИЕВ К ЗАДАЧАМ
# ============================================

@router.post("/{task_id}/comments")
def add_comment(
    task_id: int,
    comment_data: dict,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Добавление комментария к задаче"""
    task = crud.get_task(db, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    
    # Проверяем доступ к задаче
    if current_user.role == "student" and task.assignee_id != current_user.id:
        raise HTTPException(status_code=403, detail="Нет доступа к этой задаче")
    
    # Создаём комментарий
    new_comment = models.TaskComment(
        text=comment_data.get("text", ""),
        task_id=task_id,
        author_id=current_user.id
    )
    db.add(new_comment)
    db.commit()
    db.refresh(new_comment)
    
    # Возвращаем комментарий с данными автора
    return {
        "id": new_comment.id,
        "text": new_comment.text,
        "task_id": new_comment.task_id,
        "author_id": new_comment.author_id,
        "author_name": current_user.full_name,
        "created_at": new_comment.created_at.isoformat()
    }

@router.get("/{task_id}/comments")
def get_comments(
    task_id: int,
    skip: int = 0,
    limit: int = 50,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Получение комментариев к задаче"""
    task = crud.get_task(db, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    
    # Проверяем доступ
    if current_user.role == "student" and task.assignee_id != current_user.id:
        raise HTTPException(status_code=403, detail="Нет доступа к этой задаче")
    
    # Получаем комментарии
    comments = db.query(models.TaskComment).filter(
        models.TaskComment.task_id == task_id
    ).order_by(models.TaskComment.created_at.desc()).offset(skip).limit(limit).all()
    
    # Форматируем ответ
    result = []
    for comment in comments:
        result.append({
            "id": comment.id,
            "text": comment.text,
            "task_id": comment.task_id,
            "author_id": comment.author_id,
            "author_name": comment.author.full_name if comment.author else "Пользователь",
            "created_at": comment.created_at.isoformat()
        })
    
    return result

@router.delete("/comments/{comment_id}")
def delete_comment(
    comment_id: int,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Удаление комментария (только автор или руководитель)"""
    comment = db.query(models.TaskComment).filter(models.TaskComment.id == comment_id).first()
    if not comment:
        raise HTTPException(status_code=404, detail="Комментарий не найден")
    
    task = crud.get_task(db, comment.task_id)
    
    # Проверяем права
    if current_user.id != comment.author_id and current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Недостаточно прав для удаления комментария")
    
    db.delete(comment)
    db.commit()
    
    return {"message": "Комментарий удалён"}