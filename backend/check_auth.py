from app.database import SessionLocal
from app import models, security

db = SessionLocal()

# Проверяем пользователя admin
admin = db.query(models.User).filter(models.User.username == "admin").first()

if admin:
    print(f"✅ Пользователь найден: {admin.username}")
    print(f"   Хэш в БД: {admin.hashed_password}")
    
    # Проверяем пароль "secret"
    is_valid = security.verify_password("secret", admin.hashed_password)
    print(f"   Пароль 'secret' подходит: {is_valid}")
    
    if not is_valid:
        # Создаём новый правильный хэш
        new_hash = security.get_password_hash("secret")
        print(f"   Новый правильный хэш: {new_hash}")
        print(f"   Чтобы исправить, выполните в psql:")
        print(f"   UPDATE users SET hashed_password = '{new_hash}' WHERE username = 'admin';")
else:
    print("❌ Пользователь admin не найден")

db.close()