"""
Модуль автоматизирует процесс извлечения публичных ссылок на участников
указанной Facebook-группы с использованием Selenium и Firefox WebDriver.
Собираются только идентификаторы ID и имена участников.
Данные сохраняются в модель `MemberList` немедленно, без накопления в памяти.

ВАЖНО: Требуется ручной вход в аккаунт Facebook через открывшийся браузер.

Особенности реализации:
- Оптимизированная работа с памятью через принудительную сборку мусора
- Обработка StaleElementReferenceException для устойчивости к изменению DOM
- Использование множеств для быстрого поиска дубликатов
- Постепенное сохранение данных для избежания потерь при прерывании

Архитектура процесса:
1. Настройка браузера с отключением лишних ресурсов для ускорения работы
2. Ручная аутентификация пользователя
3. Постепенная прокрутка и парсинг данных
4. Немедленное сохранение в базу данных
5. Контроль прогресса и обработка ошибок

Переменные конфигурации:
- GROUP_MEMBERS_URL: URL страницы участников группы
- FIREFOX_PATH: путь к исполняемому файлу Firefox
- MAX_MEMBERS: максимальное количество участников для сбора
- MAX_FAILED_SCROLLS: максимальное количество неудачных прокруток перед остановкой
"""

import time
import gc
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.firefox.options import Options
from selenium.common.exceptions import StaleElementReferenceException
from django.core.management.base import BaseCommand
from django.db import transaction

from show.models import MemberList


GROUP_MEMBERS_URL = "https://www.facebook.com/groups/1883332381741292/members/"
FIREFOX_PATH = r"D:\Mozilla Firefox\firefox.exe"
MAX_MEMBERS = 103000
MAX_FAILED_SCROLLS = 103000
SCROLL_PAUSE_TIME = 1


def extract_user_id_or_username(url):
    """
    Извлекает ID пользователя из URL вида /groups/.../user/12345/

    Args:
        url (str): URL ссылки на профиль пользователя в группе

    Returns:
        str or None: ID пользователя или None если не удалось извлечь

    Примечание:
        Теоретически возможен другой формат ссылки, с использованием username
    """
    parts = url.strip("/").split("/")
    if len(parts) >= 5 and parts[-2] == "user":
        return parts[-1]
    return None


class Command(BaseCommand):
    """
    Команда для сбора участников Facebook группы с немедленным сохранением в базу данных.

    Особенности:
        - Сбор только публично доступных данных участников группы
        - Немедленное сохранение в базу данных без накопления в памяти
        - Оптимизированная работа с памятью через принудительную сборку мусора
        - Поддержка аргументов командной строки для гибкой настройки

    Конфигурация через константы:
        MAX_MEMBERS: максимальное количество участников для сбора
        MAX_FAILED_SCROLLS: лимит неудачных прокруток для остановки
        SCROLL_PAUSE_TIME: пауза между прокрутками

    Использование:
        python manage.py run_collect_members
    """

    def handle(self, *args, **options):
        """
        Основной метод выполнения команды управления Django.

        Process:
        1. Настройка браузера Firefox с оптимизациями
        2. Открытие страницы участников группы
        3. Ожидание ручной аутентификации
        4. Сбор данных с автопрокруткой
        5. Немедленное сохранение в базу данных
        6. Завершение работы и освобождение ресурсов
        """

        options_firefox = Options()
        options_firefox.binary_location = FIREFOX_PATH

        # Оптимизации производительности
        options_firefox.set_preference("permissions.default.image", 2)
        options_firefox.set_preference("dom.ipc.plugins.enabled.libflashplayer.so", False)
        options_firefox.set_preference("browser.cache.disk.enable", False)
        options_firefox.set_preference("browser.cache.memory.enable", False)
        options_firefox.set_preference("browser.sessionstore.resume_from_crash", False)
        options_firefox.set_preference("browser.privatebrowsing.autostart", True)
        options_firefox.set_preference("javascript.enabled", True)

        self.stdout.write("[*] Запуск Firefox WebDriver...")
        driver = webdriver.Firefox(options=options_firefox)

        try:
            driver.get(GROUP_MEMBERS_URL)
            self.stdout.write("[*] Открытие страницы участников...")
            self.stdout.write(
                self.style.WARNING(
                    input("[!] Войдите в аккаунт Facebook, пролистайте вни для загрузки данных. Нажмите Enter в терминале...")
                )
            )

            time.sleep(1)

            existing_ids = set(MemberList.objects.values_list('id', flat=True))
            self.stdout.write(f"[*] Уже в БД: {len(existing_ids)} записей")

            seen_hrefs = set()
            collected_total = 0
            failed_scrolls = 0

            self.stdout.write(f"[*] Начинается сбор участников до {MAX_MEMBERS}")

            while collected_total < MAX_MEMBERS and failed_scrolls < MAX_FAILED_SCROLLS:
                # === Сбор данных БЕЗ хранения WebElement'ов ===
                tmp_elements = driver.find_elements(By.XPATH, '//a[contains(@href, "/groups/1883332381741292/user/")]')
                raw_links = []

                for el in tmp_elements:
                    try:
                        href = el.get_attribute("href")
                        name = el.text.strip()
                        if href and name:
                            raw_links.append((href, name))
                    except StaleElementReferenceException:
                        # Элемент устарел, пропускаем
                        continue

                # Очистка временных переменных
                del tmp_elements
                gc.collect()

                # === Обработка собранных данных ===
                new_saved = 0
                for href, name in raw_links:
                    if href in seen_hrefs:
                        continue

                    user_id = extract_user_id_or_username(href)
                    if not user_id or user_id in existing_ids:
                        seen_hrefs.add(href)
                        continue

                    # Сохраняем СРАЗУ — без накопления
                    try:
                        with transaction.atomic():
                            obj, created = MemberList.objects.get_or_create(
                                id=user_id,
                                defaults={'name': name}
                            )
                        if created:
                            existing_ids.add(user_id)
                            collected_total += 1
                            new_saved += 1
                    except Exception as e:
                        self.stdout.write(
                            self.style.ERROR(f"Ошибка сохранения {user_id}: {e}")
                        )

                    seen_hrefs.add(href)

                    if collected_total >= MAX_MEMBERS:
                        break

                # Вывод прогресса
                self.stdout.write(
                    f"  ✅ Сохранено: {new_saved} | Всего: {collected_total}"
                )

                if collected_total >= MAX_MEMBERS:
                    break

                # Прокрутка для загрузки новых данных
                current_height = driver.execute_script("return document.body.scrollHeight")
                driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                time.sleep(SCROLL_PAUSE_TIME)

                new_height = driver.execute_script("return document.body.scrollHeight")
                if new_height == current_height:
                    failed_scrolls += 1
                    self.stdout.write(
                        self.style.WARNING(
                            f"  ⚠️  Прокрутка #{failed_scrolls} не дала новых данных."
                        )
                    )
                else:
                    failed_scrolls = 0
                    self.stdout.write("  🔄 Новые данные загружены. Продолжение...")

                # Принудительная сборка мусора для управления памятью
                gc.collect()

            if collected_total >= MAX_MEMBERS:
                self.stdout.write(
                    self.style.SUCCESS(
                        f"✅ Сбор завершён! Достигнуто целевое количество: {collected_total} участников"
                    )
                )
            else:
                self.stdout.write(
                    self.style.WARNING(
                        f"⚠️  Сбор остановлен. Собрано {collected_total} из {MAX_MEMBERS} "
                        f"(неудачных прокруток: {failed_scrolls})"
                    )
                )

        except KeyboardInterrupt:
            self.stdout.write(
                self.style.WARNING(
                    f"🚫 Сбор прерван пользователем. Сохранено {collected_total} участников."
                )
            )
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f"❌ Критическая ошибка: {e}")
            )
            raise
        finally:
            self.stdout.write("[*] Завершение работы браузера...")
            driver.quit()
            self.stdout.write("[*] Готово!")

