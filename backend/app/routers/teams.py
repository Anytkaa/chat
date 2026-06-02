from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List, Optional
from .. import crud, schemas, auth, database, models

router = APIRouter(prefix="/teams", tags=["teams"])


@router.post("/", response_model=schemas.Team)
def create_team(
    team: schemas.TeamCreate,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Создание новой команды"""
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Только руководители могут создавать команды")
    
    # Проверяем существование проекта
    project = crud.get_project(db, team.project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Проект не найден")
    
    # Проверяем, что команда с таким именем уже существует для этого проекта
    existing_team = db.query(models.Team).filter(
        models.Team.project_id == team.project_id,
        models.Team.name == team.name
    ).first()
    
    if existing_team:
        raise HTTPException(status_code=400, detail="Команда с таким именем уже существует в этом проекте")
    
    # Создаем команду
    db_team = models.Team(
        name=team.name,
        project_id=team.project_id
    )
    db.add(db_team)
    db.commit()
    db.refresh(db_team)
    
    # Добавляем участников
    added_members = []
    for member_id in team.member_ids:
        user = crud.get_user(db, member_id)
        if user and user.role == "student":
            # Проверяем, не состоит ли ученик уже в другой команде этого проекта
            existing_team_member = db.query(models.team_members).join(
                models.Team, models.Team.id == models.team_members.c.team_id
            ).filter(
                models.Team.project_id == team.project_id,
                models.team_members.c.user_id == member_id
            ).first()
            
            if existing_team_member:
                print(f"⚠️ Ученик {user.full_name} уже состоит в команде этого проекта")
                continue
                
            db_team.members.append(user)
            added_members.append(user.full_name)
    
    db.commit()
    db.refresh(db_team)
    
    print(f"✅ Команда '{team.name}' создана. Добавлены участники: {added_members}")
    
    return db_team


@router.get("/project/{project_id}", response_model=List[schemas.Team])
def get_teams_by_project(
    project_id: int,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Получение всех команд проекта"""
    project = crud.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Проект не найден")
    
    # Получаем команды с участниками
    teams = db.query(models.Team).filter(models.Team.project_id == project_id).all()
    
    # Загружаем участников для каждой команды
    result = []
    for team in teams:
        # Загружаем участников явно
        team_data = {
            "id": team.id,
            "name": team.name,
            "project_id": team.project_id,
            "created_at": team.created_at,
            "members": [
                {"id": m.id, "full_name": m.full_name, "email": m.email, "role": m.role}
                for m in team.members
            ]
        }
        result.append(team_data)
    
    return result


@router.get("/project/{project_id}/with-members")
def get_team_with_members(
    project_id: int,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Получение команды проекта с полными данными участников (расширенный эндпоинт)"""
    project = crud.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Проект не найден")
    
    teams = db.query(models.Team).filter(models.Team.project_id == project_id).all()
    
    result = []
    for team in teams:
        # Принудительно загружаем участников
        members_list = []
        for member in team.members:
            members_list.append({
                "id": member.id,
                "username": member.username,
                "full_name": member.full_name,
                "email": member.email,
                "role": member.role,
                "is_active": member.is_active
            })
        
        result.append({
            "id": team.id,
            "name": team.name,
            "project_id": team.project_id,
            "created_at": team.created_at,
            "members": members_list,
            "members_count": len(members_list)
        })
    
    return result


@router.get("/{team_id}", response_model=schemas.Team)
def get_team(
    team_id: int,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Получение команды по ID"""
    team = db.query(models.Team).filter(models.Team.id == team_id).first()
    if not team:
        raise HTTPException(status_code=404, detail="Команда не найдена")
    
    # Загружаем участников
    team_data = {
        "id": team.id,
        "name": team.name,
        "project_id": team.project_id,
        "created_at": team.created_at,
        "members": [
            {"id": m.id, "full_name": m.full_name, "email": m.email}
            for m in team.members
        ]
    }
    
    return team_data


@router.put("/{team_id}", response_model=schemas.Team)
def update_team(
    team_id: int,
    team_update: schemas.TeamCreate,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Обновление команды"""
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Недостаточно прав")
    
    team = db.query(models.Team).filter(models.Team.id == team_id).first()
    if not team:
        raise HTTPException(status_code=404, detail="Команда не найдена")
    
    # Проверяем, что пользователь имеет доступ к проекту команды
    if current_user.role == "manager":
        project = crud.get_project(db, team.project_id)
        if not project or project.manager_id != current_user.id:
            raise HTTPException(status_code=403, detail="Нет доступа к этой команде")
    
    # Обновляем название команды
    team.name = team_update.name
    
    # Обновляем участников - ОЧИЩАЕМ старых и добавляем новых
    # Сначала очищаем существующих участников
    team.members = []
    db.flush()
    
    # Добавляем новых участников
    added_members = []
    skipped_members = []
    
    for member_id in team_update.member_ids:
        user = crud.get_user(db, member_id)
        if user and user.role == "student":
            # Проверяем, не состоит ли ученик уже в другой команде этого проекта
            existing_team_member = db.query(models.team_members).join(
                models.Team, models.Team.id == models.team_members.c.team_id
            ).filter(
                models.Team.project_id == team.project_id,
                models.team_members.c.user_id == member_id,
                models.Team.id != team_id  # Не проверяем текущую команду
            ).first()
            
            if existing_team_member:
                print(f"⚠️ Ученик {user.full_name} уже состоит в другой команде этого проекта")
                skipped_members.append(user.full_name)
                continue
                
            team.members.append(user)
            added_members.append(user.full_name)
    
    db.commit()
    db.refresh(team)
    
    print(f"✅ Команда '{team.name}' обновлена. Добавлены: {added_members}, Пропущены: {skipped_members}")
    
    # Возвращаем обновлённую команду с участниками
    result = {
        "id": team.id,
        "name": team.name,
        "project_id": team.project_id,
        "created_at": team.created_at,
        "members": [
            {"id": m.id, "full_name": m.full_name, "email": m.email, "role": m.role}
            for m in team.members
        ]
    }
    
    return result


@router.post("/{team_id}/members/{user_id}")
def add_team_member(
    team_id: int,
    user_id: int,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Добавление участника в команду"""
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Только руководители могут добавлять участников")
    
    team = db.query(models.Team).filter(models.Team.id == team_id).first()
    user = crud.get_user(db, user_id)
    
    if not team:
        raise HTTPException(status_code=404, detail="Команда не найдена")
    
    if not user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")
    
    if user.role != "student":
        raise HTTPException(status_code=400, detail="Только ученики могут быть участниками команды")
    
    # Проверяем, не состоит ли ученик уже в другой команде этого проекта
    existing_team_member = db.query(models.team_members).join(
        models.Team, models.Team.id == models.team_members.c.team_id
    ).filter(
        models.Team.project_id == team.project_id,
        models.team_members.c.user_id == user_id
    ).first()
    
    if existing_team_member:
        raise HTTPException(
            status_code=400, 
            detail=f"Ученик {user.full_name} уже состоит в команде этого проекта"
        )
    
    if user not in team.members:
        team.members.append(user)
        db.commit()
        return {"message": f"Участник {user.full_name} добавлен в команду", "user": user.full_name}
    else:
        return {"message": f"Участник {user.full_name} уже в команде", "user": user.full_name}


@router.delete("/{team_id}/members/{user_id}")
def remove_team_member(
    team_id: int,
    user_id: int,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Удаление участника из команды"""
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Только руководители могут удалять участников")
    
    team = db.query(models.Team).filter(models.Team.id == team_id).first()
    user = crud.get_user(db, user_id)
    
    if not team:
        raise HTTPException(status_code=404, detail="Команда не найдена")
    
    if not user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")
    
    if user in team.members:
        team.members.remove(user)
        db.commit()
        return {"message": f"Участник {user.full_name} удален из команды", "user": user.full_name}
    
    return {"message": f"Участник {user.full_name} не найден в команде", "user": user.full_name}


@router.get("/project/{project_id}/members")
def get_project_members(
    project_id: int,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Получение всех участников проекта (из всех команд)"""
    project = crud.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Проект не найден")
    
    # Получаем всех участников из всех команд проекта
    members = db.query(models.User).join(
        models.team_members
    ).join(
        models.Team
    ).filter(
        models.Team.project_id == project_id
    ).distinct().all()
    
    result = []
    for member in members:
        result.append({
            "id": member.id,
            "full_name": member.full_name,
            "email": member.email,
            "role": member.role
        })
    
    return result


@router.get("/project/{project_id}/available-students")
def get_available_students(
    project_id: int,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Получение учеников, которые НЕ состоят в командах этого проекта"""
    project = crud.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Проект не найден")
    
    # Получаем ID учеников, которые уже в командах проекта
    existing_member_ids = db.query(models.team_members.c.user_id).join(
        models.Team, models.Team.id == models.team_members.c.team_id
    ).filter(
        models.Team.project_id == project_id
    ).distinct().all()
    
    existing_ids = [m[0] for m in existing_member_ids]
    
    # Получаем всех учеников, не входящих в команды проекта
    query = db.query(models.User).filter(models.User.role == "student")
    if existing_ids:
        query = query.filter(models.User.id.notin_(existing_ids))
    
    available_students = query.all()
    
    result = []
    for student in available_students:
        result.append({
            "id": student.id,
            "full_name": student.full_name,
            "email": student.email,
            "username": student.username
        })
    
    return result


@router.delete("/{team_id}")
def delete_team(
    team_id: int,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Удаление команды"""
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Только руководители могут удалять команды")
    
    team = db.query(models.Team).filter(models.Team.id == team_id).first()
    if not team:
        raise HTTPException(status_code=404, detail="Команда не найдена")
    
    # Проверяем доступ для менеджера
    if current_user.role == "manager":
        project = crud.get_project(db, team.project_id)
        if not project or project.manager_id != current_user.id:
            raise HTTPException(status_code=403, detail="Нет доступа к этой команде")
    
    team_name = team.name
    db.delete(team)
    db.commit()
    
    return {"message": f"Команда '{team_name}' удалена"}