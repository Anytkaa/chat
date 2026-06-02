from app import security

# Создаём правильный хэш для пароля "secret"
correct_hash = security.get_password_hash("secret")
print(f"Правильный хэш: {correct_hash}")