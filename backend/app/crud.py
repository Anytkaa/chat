from sqlalchemy.orm import Session
from sqlalchemy import and_
from . import models, schemas
from .security import get_password_hash
from typing import List, Optional
from datetime import datetime

# ============================================
# CRUD ДЛЯ ПОЛЬЗОВАТЕЛЕЙ
# ============================================

def get_user(db: Session, user_id: int):
    return db.query(models.User).filter(models.User.id == user_id).first()

def get_user_by_username(db: Session, username: str):
    return db.query(models.User).filter(models.User.username == username).first()

def get_users(db: Session, skip: int = 0, limit: int = 100, role: Optional[str] = None):
    query = db.query(models.User)
    if role:
        query = query.filter(models.User.role == role)
    return query.offset(skip).limit(limit).all()

def create_user(db: Session, user: schemas.UserCreate):
    hashed_password = get_password_hash(user.password)
    db_user = models.User(
        username=user.username,
        email=user.email,
        full_name=user.full_name,
        hashed_password=hashed_password,
        role=user.role
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user

def update_user(db: Session, user_id: int, user_update: schemas.UserCreate):
    db_user = get_user(db, user_id)
    if db_user:
        for key, value in user_update.dict().items():
            if key == "password" and value:
                setattr(db_user, "hashed_password", get_password_hash(value))
            elif key != "password":
                setattr(db_user, key, value)
        db.commit()
        db.refresh(db_user)
    return db_user


# ============================================
# CRUD ДЛЯ ПРОЕКТОВ
# ============================================

def get_project(db: Session, project_id: int):
    return db.query(models.Project).filter(models.Project.id == project_id).first()

def get_projects(db: Session, skip: int = 0, limit: int = 100, 
                 manager_id: Optional[int] = None, 
                 status: Optional[str] = None):
    query = db.query(models.Project)
    if manager_id:
        query = query.filter(models.Project.manager_id == manager_id)
    if status:
        query = query.filter(models.Project.status == status)
    return query.offset(skip).limit(limit).all()

def create_project(db: Session, project: schemas.ProjectCreate, creator_id: int):
    db_project = models.Project(
        name=project.name,
        description=project.description,
        start_date=project.start_date,
        end_date=project.end_date,
        manager_id=creator_id
    )
    db.add(db_project)
    db.commit()
    db.refresh(db_project)
    return db_project

def update_project(db: Session, project_id: int, project_update: schemas.ProjectCreate):
    db_project = get_project(db, project_id)
    if db_project:
        for key, value in project_update.dict().items():
            setattr(db_project, key, value)
        db.commit()
        db.refresh(db_project)
    return db_project


# ============================================
# CRUD ДЛЯ ЗАДАЧ
# ============================================

def get_task(db: Session, task_id: int):
    return db.query(models.Task).filter(models.Task.id == task_id).first()

def get_tasks_by_project(db: Session, project_id: int, 
                        status: Optional[str] = None,
                        assignee_id: Optional[int] = None):
    query = db.query(models.Task).filter(models.Task.project_id == project_id)
    if status:
        query = query.filter(models.Task.status == status)
    if assignee_id:
        query = query.filter(models.Task.assignee_id == assignee_id)
    return query.all()

def create_task(db: Session, task: schemas.TaskCreate, creator_id: int):
    db_task = models.Task(
        title=task.title,
        description=task.description,
        status=task.status,
        priority=task.priority,
        start_date=task.start_date,
        due_date=task.due_date,
        project_id=task.project_id,
        assignee_id=task.assignee_id,
        creator_id=creator_id
    )
    db.add(db_task)
    db.commit()
    db.refresh(db_task)
    return db_task

def update_task_status(db: Session, task_id: int, status: str):
    db_task = get_task(db, task_id)
    if db_task:
        db_task.status = status
        db_task.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(db_task)
    return db_task


# ============================================
# CRUD ДЛЯ КОМАНД
# ============================================

def create_team(db: Session, team: schemas.TeamCreate):
    db_team = models.Team(
        name=team.name,
        project_id=team.project_id
    )
    db.add(db_team)
    db.commit()
    db.refresh(db_team)
    
    for member_id in team.member_ids:
        user = get_user(db, member_id)
        if user and user.role == "student":
            db_team.members.append(user)
    
    db.commit()
    db.refresh(db_team)
    return db_team

def get_teams_by_project(db: Session, project_id: int):
    return db.query(models.Team).filter(models.Team.project_id == project_id).all()


# ============================================
# CRUD ДЛЯ СООБЩЕНИЙ
# ============================================

def create_message(db: Session, message: schemas.MessageCreate, author_id: int):
    db_message = models.Message(
        content=message.content,
        project_id=message.project_id,
        author_id=author_id
    )
    db.add(db_message)
    db.commit()
    db.refresh(db_message)
    return db_message

def get_messages_by_project(db: Session, project_id: int, skip: int = 0, limit: int = 100):
    return db.query(models.Message).filter(
        models.Message.project_id == project_id
    ).order_by(models.Message.created_at.desc()).offset(skip).limit(limit).all()


# ============================================
# CRUD ДЛЯ ДОСТИЖЕНИЙ
# ============================================

def create_achievement(db: Session, achievement: schemas.AchievementCreate, created_by: int):
    db_achievement = models.Achievement(
        name=achievement.name,
        description=achievement.description,
        icon=achievement.icon,
        created_by=created_by
    )
    db.add(db_achievement)
    db.commit()
    db.refresh(db_achievement)
    return db_achievement

def assign_achievement_to_student(db: Session, achievement_id: int, student_id: int):
    achievement = db.query(models.Achievement).filter(models.Achievement.id == achievement_id).first()
    student = get_user(db, student_id)
    
    if achievement and student and student.role == "student":
        if achievement not in student.achievements:
            student.achievements.append(achievement)
            db.commit()
    return student


# ============================================
# CRUD ДЛЯ ДОСОК
# ============================================

def create_board_item(db: Session, board_item: schemas.BoardItemCreate, created_by: int):
    db_item = models.BoardItem(
        project_id=board_item.project_id,
        content=board_item.content,
        item_type=board_item.item_type,
        position_x=board_item.position_x,
        position_y=board_item.position_y,
        created_by=created_by
    )
    db.add(db_item)
    db.commit()
    db.refresh(db_item)
    return db_item

def get_board_items_by_project(db: Session, project_id: int, skip: int = 0, limit: int = 100):
    return db.query(models.BoardItem).filter(
        models.BoardItem.project_id == project_id
    ).offset(skip).limit(limit).all()