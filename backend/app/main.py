from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import os
from sqlalchemy.orm import Session
from datetime import timedelta
from .database import engine, Base, get_db
from .routers import users, projects, tasks, teams, chat, achievements, board, sprints
from . import auth, schemas  

# Создание таблиц
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Кванториум Проекты API",
    description="API для управления проектами в детском технопарке",
    version="1.0.0"
)

# CORS - исправлено
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://192.168.0.102:3000",
        "http://192.168.0.127:3000",
        "http://192.168.0.102:8000",
        "http://192.168.0.102",
        "http://192.168.0.1:3000",
        "http://192.168.0.2:3000",
        "http://192.168.0.3:3000",
        "http://192.168.0.4:3000",
        "http://192.168.0.5:3000",
        "http://192.168.0.6:3000",
        "http://192.168.0.7:3000",
        "http://192.168.0.8:3000",
        "http://192.168.0.9:3000",
        "http://192.168.0.10:3000",
        "http://192.168.0.11:3000",
        "http://192.168.0.12:3000",
        "http://192.168.0.13:3000",
        "http://192.168.0.14:3000",
        "http://192.168.0.15:3000",
        "http://192.168.0.16:3000",
        "http://192.168.0.17:3000",
        "http://192.168.0.18:3000",
        "http://192.168.0.19:3000",
        "http://192.168.0.20:3000",
        "http://192.168.0.21:3000",
        "http://192.168.0.22:3000",
        "http://192.168.0.23:3000",
        "http://192.168.0.24:3000",
        "http://192.168.0.25:3000",
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS", "PATCH"],
    allow_headers=[
        "Content-Type",
        "Authorization",
        "Accept",
        "Origin",
        "X-Requested-With",
        "X-CSRF-Token"
    ],
    expose_headers=["Content-Disposition"],
    max_age=3600,
)


app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")
app.mount("/avatars", StaticFiles(directory="avatars"), name="avatars")

# ИСПРАВЛЕНО: Используем JSON схему UserLogin вместо form-data
@app.post("/token", response_model=schemas.Token)
async def login_for_access_token(
    login_data: schemas.UserLogin,  # JSON формат
    db: Session = Depends(get_db)
):
    user = auth.authenticate_user(db, login_data.username, login_data.password)
    if not user:
        raise HTTPException(
            status_code=401,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token_expires = timedelta(minutes=auth.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = auth.create_access_token(
        data={"sub": user.username}, expires_delta=access_token_expires
    )
    # Возвращаем токен и данные пользователя
    return schemas.Token(access_token=access_token, token_type="bearer", user=user)

# Подключение роутеров
app.include_router(users.router)
app.include_router(projects.router)
app.include_router(tasks.router)
app.include_router(teams.router)
app.include_router(chat.router)
app.include_router(achievements.router)
app.include_router(sprints.router)
app.include_router(board.router, prefix="/api/board", tags=["board"])

# Добавляем OPTIONS обработчик для всех маршрутов
@app.options("/{rest_of_path:path}")
async def options_handler():
    return {"message": "OK"}

@app.get("/")
async def root():
    return {"message": "Кванториум API работает!", "status": "ok"}

@app.get("/health")
async def health_check():
    return {"status": "healthy", "database": "connected"}