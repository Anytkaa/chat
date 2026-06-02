import requests
import json

url = "http://localhost:8000/token"
data = {"username": "admin", "password": "secret"}

print(f"Отправка запроса на {url}")
print(f"Данные: {data}")

try:
    response = requests.post(url, json=data)
    print(f"\nСтатус: {response.status_code}")
    print(f"Ответ: {response.text}")
    
    if response.status_code == 200:
        print("\n✅ API РАБОТАЕТ!")
    else:
        print("\n❌ Ошибка API")
except Exception as e:
    print(f"Ошибка подключения: {e}")