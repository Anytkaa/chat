# check_user.py
from app.database import SessionLocal
from app import models, auth
import sys

db = SessionLocal()
print("Проверяем пользователя admin...")
user = db.query(models.User).filter(models.User.username == "admin").first()

if user:
    print(f"✅ Пользователь admin найден!")
    print(f"   ID: {user.id}")
    print(f"   Username: {user.username}")
    print(f"   Full name: {user.full_name}")
    print(f"   Role: {user.role}")
    print(f"   Hashed password: {user.hashed_password[:20]}...")
    
    # Проверим пароль "secret"
    if auth.verify_password("secret", user.hashed_password):
        print("✅ Пароль 'secret' подходит!")
    else:
        print("❌ Пароль 'secret' НЕ подходит!")
else:
    print("❌ Пользователь admin НЕ найден!")
    print("   Возможно, база данных пустая или не создана.")
    
    # Проверим, есть ли вообще пользователи
    count = db.query(models.User).count()
    print(f"   Всего пользователей в базе: {count}")

db.close()