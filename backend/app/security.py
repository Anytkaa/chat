import bcrypt
from passlib.context import CryptContext

# Явно указываем использовать bcrypt и игнорируем автоматический выбор
pwd_context = CryptContext(
    schemes=["bcrypt"],
    deprecated="auto",
    bcrypt__rounds=12  # Явно указываем параметры
)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Проверка пароля с обработкой ошибок"""
    try:
        # Сначала пробуем через passlib
        return pwd_context.verify(plain_password, hashed_password)
    except Exception as e:
        # Если passlib не работает, используем bcrypt напрямую
        print(f"Passlib error: {e}, using direct bcrypt")
        try:
            # Преобразуем пароль в байты
            password_bytes = plain_password.encode('utf-8')
            hash_bytes = hashed_password.encode('utf-8')
            return bcrypt.checkpw(password_bytes, hash_bytes)
        except Exception as e2:
            print(f"Bcrypt error: {e2}")
            return False

def get_password_hash(password: str) -> str:
    """Хеширование пароля с обработкой ошибок"""
    try:
        # Сначала пробуем через passlib
        return pwd_context.hash(password)
    except Exception as e:
        print(f"Passlib error: {e}, using direct bcrypt")
        # Если passlib не работает, используем bcrypt напрямую
        password_bytes = password.encode('utf-8')
        salt = bcrypt.gensalt(rounds=12)
        return bcrypt.hashpw(password_bytes, salt).decode('utf-8')