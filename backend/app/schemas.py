from pydantic import BaseModel, EmailStr
from datetime import datetime
from typing import Optional, List

# Базовые схемы
class UserBase(BaseModel):
    username: str
    email: Optional[EmailStr] = None
    full_name: str
    role: str

class UserCreate(UserBase):
    password: str

class UserLogin(BaseModel):
    username: str
    password: str

class User(UserBase):
    id: int
    is_active: bool
    created_at: datetime
    avatar: Optional[str] = None
    
    class Config:
        from_attributes = True

class Token(BaseModel):
    access_token: str
    token_type: str
    user: User

class TokenData(BaseModel):
    username: Optional[str] = None

# Схемы для проектов
class ProjectBase(BaseModel):
    name: str
    description: Optional[str] = None
    start_date: datetime
    end_date: Optional[datetime] = None

class ProjectCreate(ProjectBase):
    pass

class Project(ProjectBase):
    id: int
    status: str
    manager_id: int
    created_at: datetime
    
    class Config:
        from_attributes = True

# Схемы для задач
class TaskBase(BaseModel):
    title: str
    description: Optional[str] = None
    status: str = "todo"
    priority: str = "medium"
    start_date: Optional[datetime] = None
    due_date: Optional[datetime] = None

class TaskCreate(TaskBase):
    project_id: int
    assignee_id: Optional[int] = None

class Task(TaskBase):
    id: int
    project_id: int
    creator_id: int
    assignee_id: Optional[int] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True

# Схемы для команд
class TeamBase(BaseModel):
    name: str

class TeamCreate(TeamBase):
    project_id: int
    member_ids: List[int] = []

class Team(TeamBase):
    id: int
    project_id: int
    created_at: datetime
    
    class Config:
        from_attributes = True

# Схемы для сообщений
class MessageBase(BaseModel):
    content: str

class MessageCreate(MessageBase):
    project_id: int

class Message(MessageBase):
    id: int
    project_id: int
    author_id: int
    created_at: datetime
    
    class Config:
        from_attributes = True

# Схемы для достижений
class AchievementBase(BaseModel):
    name: str
    description: Optional[str] = None
    icon: Optional[str] = None

class AchievementCreate(AchievementBase):
    pass

class Achievement(AchievementBase):
    id: int
    created_by: Optional[int] = None
    created_at: datetime
    
    class Config:
        from_attributes = True

# Схемы для досок
class BoardItemBase(BaseModel):
    project_id: int
    content: str
    item_type: str = "note"  # text, image, sticky_note
    position_x: Optional[int] = 0
    position_y: Optional[int] = 0

class BoardItemCreate(BoardItemBase):
    project_id: int

class BoardItem(BoardItemBase):
    id: int
    project_id: int
    created_by: Optional[int] = None
    created_at: datetime
    
    class Config:
        from_attributes = True


# Схема для вложений
class AttachmentBase(BaseModel):
    filename: str
    filepath: str
    file_type: Optional[str] = None

class Attachment(AttachmentBase):
    id: int
    task_id: int
    uploaded_by: Optional[int] = None
    uploaded_at: datetime

    class Config:
        from_attributes = True

# ============================================
# СХЕМЫ ДЛЯ СПРИНТОВ
# ============================================

class SprintBase(BaseModel):
    name: str
    description: Optional[str] = None
    start_date: datetime
    end_date: datetime
    project_id: int

class SprintCreate(SprintBase):
    pass

class SprintUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    is_active: Optional[bool] = None
    is_archived: Optional[bool] = None

class Sprint(SprintBase):
    id: int
    is_active: bool
    is_archived: bool
    created_at: datetime
    completed_at: Optional[datetime] = None
    tasks: List[Task] = []
    
    class Config:
        from_attributes = True

class SprintTaskBase(BaseModel):
    sprint_id: int
    task_id: int

class SprintTaskCreate(SprintTaskBase):
    pass

class SprintTask(SprintTaskBase):
    id: int
    added_at: datetime
    
    class Config:
        from_attributes = True