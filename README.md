# Тестовое задание для ГУП МСР
* Необходимо собрать открытые данные об участниках группы в Facebook и сохранить в БД.
* Важно получить максимальное количество участников.
* Реализовать API интерфейс к данным.
* Facebook группа: https://www.facebook.com/groups/CrimeaBeauty

## Реализовано 2 ступени парсера (Selenium)
* run_collected_members - Собирает имена и ссылки на прфили участников группы 
* run_collected_data - Собирает открытые данные участников, формируя ссылки на основании данных, полученных через run_collected_members

### Примеры интерфейса с данными
![Интерфейс](screenshots/Scr_01.png)
![Интерфейс](screenshots/Scr_02.png)
![Интерфейс](screenshots/Scr_03.png)
![Интерфейс](screenshots/Scr_04.png)

### API интерфейс реализован через DRF:
* Тестовый эндпоинт API: http://127.0.0.1:8000/api/facebook-members/

### Примеры API
#### Django
![API](screenshots/API.png)
#### Telegram (aiogram)
![API](screenshots/Bot_API.png)
