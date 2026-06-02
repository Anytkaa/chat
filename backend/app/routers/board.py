from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session
from typing import List, Dict
import os
import shutil
import json
from datetime import datetime
from .. import crud, schemas, auth, database, models

router = APIRouter(prefix="/board", tags=["board"])

# Директория для загрузки изображений
UPLOAD_DIR = "uploads/board"
os.makedirs(UPLOAD_DIR, exist_ok=True)

# WebSocket менеджер для рисования
class DrawingManager:
    def __init__(self):
        self.active_boards: Dict[int, List[WebSocket]] = {}
        self.drawing_history: Dict[int, List[dict]] = {}

    async def connect(self, websocket: WebSocket, project_id: int):
        await websocket.accept()
        if project_id not in self.active_boards:
            self.active_boards[project_id] = []
            self.drawing_history[project_id] = []
        self.active_boards[project_id].append(websocket)
        
        # Отправляем историю рисования
        for drawing in self.drawing_history[project_id]:
            await websocket.send_text(json.dumps(drawing))

    def disconnect(self, websocket: WebSocket, project_id: int):
        if project_id in self.active_boards:
            self.active_boards[project_id].remove(websocket)

    async def broadcast_drawing(self, drawing_data: dict, project_id: int):
        drawing_data["timestamp"] = datetime.now().isoformat()
        
        # Сохраняем в историю
        if project_id in self.drawing_history:
            self.drawing_history[project_id].append(drawing_data)
            if len(self.drawing_history[project_id]) > 1000:
                self.drawing_history[project_id] = self.drawing_history[project_id][-1000:]
        
        # Рассылаем всем
        if project_id in self.active_boards:
            for connection in self.active_boards[project_id]:
                try:
                    await connection.send_text(json.dumps(drawing_data))
                except:
                    pass

drawing_manager = DrawingManager()

@router.websocket("/ws/draw/{project_id}")
async def websocket_draw(
    websocket: WebSocket,
    project_id: int,
    token: str
):
    """WebSocket для рисования в реальном времени"""
    # Проверяем токен
    try:
        from jose import JWTError, jwt
        from ..auth import SECRET_KEY, ALGORITHM
        
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username = payload.get("sub")
        if not username:
            await websocket.close(code=1008)
            return
    except JWTError:
        await websocket.close(code=1008)
        return
    
    await drawing_manager.connect(websocket, project_id)
    try:
        while True:
            data = await websocket.receive_text()
            drawing_data = json.loads(data)
            drawing_data["username"] = username
            await drawing_manager.broadcast_drawing(drawing_data, project_id)
    except WebSocketDisconnect:
        drawing_manager.disconnect(websocket, project_id)

@router.post("/items/", response_model=schemas.BoardItem)
def create_board_item(
    board_item: schemas.BoardItemCreate,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Создание элемента на доске"""
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Только руководители могут создавать элементы на доске")
    
    return crud.create_board_item(db=db, board_item=board_item, created_by=current_user.id)

@router.post("/items/{item_id}/image")
async def upload_board_image(
    item_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Загрузка изображения для элемента доски"""
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Только руководители могут загружать изображения")
    
    item = db.query(models.BoardItem).filter(models.BoardItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Элемент не найден")
    
    # Сохраняем файл
    filename = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{file.filename}"
    file_path = os.path.join(UPLOAD_DIR, filename)
    
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    
    item.content = f"/uploads/board/{filename}"
    item.item_type = "image"
    db.commit()
    
    return {"message": "Изображение загружено", "url": f"/uploads/board/{filename}"}

    

@router.get("/items/{project_id}", response_model=List[schemas.BoardItem])
def get_board_items(
    project_id: int,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Получение всех элементов доски проекта"""
    return crud.get_board_items_by_project(db, project_id=project_id)

@router.put("/items/{item_id}/position")
def update_board_item_position(
    item_id: int,
    position_x: int,
    position_y: int,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Обновление позиции элемента"""
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Только руководители могут перемещать элементы")
    
    item = db.query(models.BoardItem).filter(models.BoardItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Элемент не найден")
    
    item.position_x = position_x
    item.position_y = position_y
    db.commit()
    
    return {"message": "Позиция обновлена"}

@router.delete("/items/{item_id}")
def delete_board_item(
    item_id: int,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Удаление элемента"""
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Только руководители могут удалять элементы")
    
    item = db.query(models.BoardItem).filter(models.BoardItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Элемент не найден")
    
    # Удаляем файл, если это изображение
    if item.item_type == "image" and item.content.startswith("/uploads"):
        file_path = os.path.join("." + item.content)
        if os.path.exists(file_path):
            os.remove(file_path)
    
    db.delete(item)
    db.commit()
    return {"message": "Элемент удален"}

@router.post("/clear/{project_id}")
def clear_board(
    project_id: int,
    db: Session = Depends(database.get_db),
    current_user: schemas.User = Depends(auth.get_current_active_user)
):
    """Очистка доски (только для админов)"""
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Только админы могут очищать доску")
    
    items = db.query(models.BoardItem).filter(models.BoardItem.project_id == project_id).all()
    for item in items:
        if item.item_type == "image" and item.content.startswith("/uploads"):
            file_path = os.path.join("." + item.content)
            if os.path.exists(file_path):
                os.remove(file_path)
        db.delete(item)
    
    db.commit()
    return {"message": "Доска очищена"}