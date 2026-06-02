import os
import shutil
from datetime import datetime
from pathlib import Path
from fastapi import UploadFile

UPLOAD_DIR = "uploads"

def ensure_upload_dir():
    """Создает директорию для загрузок, если её нет"""
    Path(UPLOAD_DIR).mkdir(exist_ok=True)

async def save_upload_file(file: UploadFile, task_id: int) -> str:
    """Сохраняет загруженный файл и возвращает путь к нему"""
    ensure_upload_dir()
    
    # Создаем уникальное имя файла
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"{timestamp}_{file.filename}"
    file_path = os.path.join(UPLOAD_DIR, filename)
    
    # Сохраняем файл
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    
    return file_path

def delete_file(file_path: str):
    """Удаляет файл"""
    if os.path.exists(file_path):
        os.remove(file_path)