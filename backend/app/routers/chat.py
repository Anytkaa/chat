from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.websockets import WebSocketState
from sqlalchemy.orm import Session
from typing import List, Dict
from .. import crud, schemas, auth, database, models
import json
from datetime import datetime

router = APIRouter(prefix="/chat", tags=["chat"])

class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[int, List[WebSocket]] = {}
        self.message_history: Dict[int, List[dict]] = {}

    async def connect(self, websocket: WebSocket, project_id: int, user_id: int):
        await websocket.accept()
        if project_id not in self.active_connections:
            self.active_connections[project_id] = []
            self.message_history[project_id] = []
        self.active_connections[project_id].append(websocket)
        print(f"✅ WebSocket connected: project {project_id}, user {user_id}")
        
        # Отправляем историю сообщений новому пользователю
        for msg in self.message_history[project_id]:
            await websocket.send_text(json.dumps(msg, ensure_ascii=False))

    def disconnect(self, websocket: WebSocket, project_id: int, user_id: int):
        if project_id in self.active_connections:
            if websocket in self.active_connections[project_id]:
                self.active_connections[project_id].remove(websocket)
            print(f"❌ WebSocket disconnected: project {project_id}, user {user_id}")

    async def broadcast(self, message: dict, project_id: int, db: Session):
        # Добавляем временную метку
        message["timestamp"] = datetime.now().isoformat()
        
        # Сохраняем в базу данных
        try:
            db_message = models.Message(
                content=message.get("text", ""),
                project_id=project_id,
                author_id=message.get("user_id")
            )
            db.add(db_message)
            db.commit()
            message["id"] = db_message.id
        except Exception as e:
            print(f"Error saving message to DB: {e}")
        
        # Сохраняем в историю
        if project_id in self.message_history:
            self.message_history[project_id].append(message)
            if len(self.message_history[project_id]) > 100:
                self.message_history[project_id] = self.message_history[project_id][-100:]
        
        # Рассылаем всем подключенным
        if project_id in self.active_connections:
            for connection in self.active_connections[project_id]:
                try:
                    if connection.client_state == WebSocketState.CONNECTED:
                        await connection.send_text(json.dumps(message, ensure_ascii=False))
                except Exception as e:
                    print(f"Error broadcasting: {e}")

manager = ConnectionManager()

@router.websocket("/ws/{project_id}")
async def websocket_endpoint(
    websocket: WebSocket,
    project_id: int,
    token: str
):
    """WebSocket endpoint для чата в реальном времени"""
    # Проверяем токен
    try:
        from jose import JWTError, jwt
        from ..auth import SECRET_KEY, ALGORITHM
        
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username = payload.get("sub")
        if not username:
            await websocket.close(code=1008)
            return
            
        # Получаем пользователя из БД
        db = next(database.get_db())
        user = crud.get_user_by_username(db, username)
        if not user:
            await websocket.close(code=1008)
            return
            
        print(f"🔌 WebSocket connection attempt: user={user.id} ({user.full_name}), project={project_id}")
        
    except JWTError as e:
        print(f"JWT Error: {e}")
        await websocket.close(code=1008)
        return
    except Exception as e:
        print(f"Unexpected error: {e}")
        await websocket.close(code=1011)
        return
    
    await manager.connect(websocket, project_id, user.id)
    try:
        while True:
            data = await websocket.receive_text()
            print(f"📨 Received message from user {user.id} ({user.full_name}): {data}")
            
            try:
                message_data = json.loads(data)
                message = {
                    "text": message_data.get("text", ""),
                    "username": user.username,
                    "user_full_name": user.full_name,
                    "user_id": user.id,
                    "timestamp": datetime.now().isoformat()
                }
                await manager.broadcast(message, project_id, db)
            except json.JSONDecodeError:
                message = {
                    "text": data,
                    "username": user.username,
                    "user_full_name": user.full_name,
                    "user_id": user.id,
                    "timestamp": datetime.now().isoformat()
                }
                await manager.broadcast(message, project_id, db)
                
    except WebSocketDisconnect:
        manager.disconnect(websocket, project_id, user.id)
    finally:
        db.close()

@router.post("/messages/", response_model=schemas.Message)
def create_message(
    message: schemas.MessageCreate,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Создание сообщения через HTTP (для совместимости)"""
    return crud.create_message(db=db, message=message, author_id=current_user.id)

@router.get("/messages/{project_id}", response_model=List[schemas.Message])
def get_messages(
    project_id: int,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Получение истории сообщений"""
    # Проверяем доступ
    if current_user.role == "student":
        is_member = db.query(models.team_members).filter(
            models.team_members.c.user_id == current_user.id,
            models.Team.project_id == project_id
        ).join(models.Team, models.Team.id == models.team_members.c.team_id).first()
        
        if not is_member:
            project = crud.get_project(db, project_id)
            if not project or project.manager_id != current_user.id:
                raise HTTPException(status_code=403, detail="Нет доступа к чату проекта")
    
    return crud.get_messages_by_project(db, project_id=project_id, skip=skip, limit=limit)