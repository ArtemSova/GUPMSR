"""
Модуль последовательно обходит участников из предварительно собранного списка
(`MemberList`), посещает их профили через страницу группы, переходит в раздел
«Обо мне» и извлекает структурированные данные: работа, образование, город,
семейное положение, контакты и др. Результат сохраняется в модель `FacebookMember`.

Для снижения риска блокировки введены случайные паузы после обработки каждой
пачки профилей.

ВАЖНО: Требуется активная сессия Facebook. Вход выполняется вручную при запуске.

Архитектура процесса:
1. Загрузка непрошедших парсинг участников из MemberList
2. Ручная аутентификация в Facebook
3. Последовательный обход профилей с извлечением данных
4. Структурированный парсинг страницы "Обо мне"
5. Немедленное сохранение в базу данных
6. Случайные паузы для имитации человеческого поведения

Особенности реализации:
- Пропуск уже обработанных профилей
- Обработка временных сбоев на уровне отдельных профилей
- Использование WebDriverWait для надежной загрузки элементов
- Регулярные паузы для избежания блокировки
- Детальный парсинг различных типов данных (контакты, отношения, работа и т.д.)
"""

import time
import re
import random
from urllib.parse import urlparse, parse_qs, unquote
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.firefox.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from django.core.management.base import BaseCommand
from django.db import transaction

from show.models import MemberList, FacebookMember


# Конфигурационные константы
FIREFOX_PATH = r"D:\Mozilla Firefox\firefox.exe"
BATCH_SIZE = 7                  # Количество профилей перед паузой
PAUSE_MIN = 25                  # Минимальная длительность паузы (сек)
PAUSE_MAX = 35                  # Максимальная длительность паузы (сек)
PAGE_LOAD_TIMEOUT = 10          # Таймаут загрузки страницы (сек)
GROUP_ID = "1883332381741292"   # ID Facebook группы


def build_about_url(profile_url):
    """
    Формирует корректный URL страницы «Обо мне» на основе URL профиля.

    Поддерживает два формата профилей:
    - Старый формат: profile.php?id=XXX
    - Новый формат: username

    Args:
        profile_url (str): URL профиля пользователя Facebook

    Returns:
        str: URL страницы с информацией «Обо мне» (с параметром sk=about или путём /about)
    """
    if "profile.php" in profile_url:
        if "sk=" not in profile_url:
            return profile_url + "&sk=about"
        else:
            parsed = urlparse(profile_url)
            query = parse_qs(parsed.query)
            query['sk'] = ['about']
            new_query = '&'.join([f"{k}={v[0]}" for k, v in query.items()])
            return f"{parsed.scheme}://{parsed.netloc}{parsed.path}?{new_query}"
    else:
        return profile_url.rstrip('/') + "/about"


def parse_about_page(driver):
    """
    Извлекает структурированные данные с открытой страницы «Обо мне» пользователя.

    Метод ищет информацию по характерным визуальным и структурным признакам
    (например, иконкам в src изображений, текстовым маркерам).

    Args:
        driver (selenium.webdriver.Firefox): Экземпляр WebDriver с загруженной страницей

    Returns:
        dict: Словарь с ключами:
            - work: Место работы
            - work_period: Период работы
            - education: Образование
            - education_period: Период обучения
            - city: Текущий город
            - hometown: Родной город
            - relationship: Семейное положение
            - relationship_since: Дата начала отношений
            - friends_count: Количество друзей
            - phone: Номер телефона
            - email: Email адрес
            - youtube: YouTube канал

    Примечания:
        - Все значения могут быть None, если данные отсутствуют или скрыты
        - Использует комбинацию XPath селекторов и регулярных выражений
        - Обрабатывает случаи скрытой или нестандартной разметки
    """
    data = {
        "work": None,
        "work_period": None,
        "education": None,
        "education_period": None,
        "city": None,
        "hometown": None,
        "relationship": None,
        "relationship_since": None,
        "friends_count": None,
        "phone": None,
        "email": None,
        "youtube": None
    }

    # Парсинг количества друзей
    try:
        friend_links = driver.find_elements(
            By.XPATH,
            '//a[contains(@href, "/friends/") and contains(., "друзья")]'
        )
        for link in friend_links:
            try:
                strong = link.find_element(By.TAG_NAME, "strong")
                count_val = strong.text.strip()
                if count_val:
                    data["friends_count"] = count_val
                    break
            except NoSuchElementException:
                continue
    except Exception:
        pass

    # Парсинг контактной информации (телефон, email)
    try:
        contact_spans = driver.find_elements(By.XPATH, '//span[@dir="auto"]')
        for span in contact_spans:
            text = span.text.strip()
            if re.match(r'^\+[\d\s\-\(\)]{7,}', text):
                data["phone"] = text
            elif re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', text):
                data["email"] = text
    except Exception:
        pass

    # Парсинг YouTube канала
    try:
        youtube_links = driver.find_elements(
            By.XPATH,
            '//a[contains(@href, "youtube.com") or contains(@href, "youtu.be")]'
        )
        for link in youtube_links:
            href = link.get_attribute("href")
            if "l.facebook.com" in href:
                match = re.search(r'u=([^&]+)', href)
                if match:
                    href = unquote(match.group(1))

            yt_match = re.search(r'youtube\.com/@([a-zA-Z0-9_-]+)', href)
            if yt_match:
                data["youtube"] = yt_match.group(1)
                break

            yt_match2 = re.search(r'youtu\.be/([a-zA-Z0-9_-]+)', href)
            if yt_match2:
                data["youtube"] = yt_match2.group(1)
                break
    except Exception:
        pass

    # Парсинг основных секций (работа, образование, местоположение, отношения)
    try:
        sections = driver.find_elements(By.XPATH, '//div[@class="x1hq5gj4"]')
    except NoSuchElementException:
        sections = []

    for section in sections:
        try:
            img = section.find_element(By.TAG_NAME, "img")
            src = img.get_attribute("src")
        except NoSuchElementException:
            continue

        try:
            full_text = section.get_attribute("innerText").strip()
        except Exception:
            continue

        # Извлечение периода (даты) для работы/образования/отношений
        period_text = None
        try:
            period_element = section.find_element(
                By.XPATH,
                './/span[contains(@class, "x1sibtaa")]'
            )
            period_text = period_element.text.strip()
        except NoSuchElementException:
            pass

        # Определение типа секции по иконке и обработка данных
        if "XF1fUskiRxe.png" in src:  # Иконка работы
            if "Нет рабочих мест" not in full_text:
                data["work"] = full_text
                data["work_period"] = period_text

        elif "vGSgEwj4UxE.png" in src:  # Иконка образования
            data["education"] = full_text
            data["education_period"] = period_text

        elif "poZ_P5BwYaV.png" in src:  # Иконка местоположения
            data["city"] = full_text

        elif "Uz5t6xIYc84.png" in src:  # Иконка родного города/отношений
            if "Из г." in full_text:
                data["hometown"] = full_text
            elif any(keyword in full_text for keyword in [
                "В браке", "В отношениях", "Холост", "Не замужем",
                "Помолвлен", "В разводе", "Вдовец"
            ]):
                # Очистка текста отношений от информации о периоде
                relationship_text = full_text
                if period_text and period_text in relationship_text:
                    relationship_text = relationship_text.replace(period_text, '').strip()
                data["relationship"] = relationship_text
                data["relationship_since"] = period_text
            else:
                data["hometown"] = full_text

    return data


class Command(BaseCommand):
    """
    Команда для детального парсинга профилей участников Facebook-группы.

    Использует предварительно собранный список (`MemberList`) и дополняет его
    подробной информацией, сохраняя результат в `FacebookMember`.

    Особенности:
      - Пропускает уже обработанных участников
      - Делает паузу каждые BATCH_SIZE профилей (на PAUSE_MIN–PAUSE_MAX секунд)
      - Требует ручного входа в аккаунт при старте
      - Обрабатывает ошибки на уровне отдельного профиля
      - Использует транзакции для надежного сохранения данных

    Конфигурация через константы:
        BATCH_SIZE: количество профилей между паузами
        PAUSE_MIN/PAUSE_MAX: диапазон длительности пауз
        PAGE_LOAD_TIMEOUT: таймаут загрузки страниц

    Использование:
        python manage.py run_collect_data
    """

    def handle(self, *args, **options):
        """
        Основной метод выполнения команды.

        Выполняет следующие шаги:
          1. Загружает список участников из MemberList, исключая уже обработанных
          2. Запускает Firefox WebDriver с оптимизированными настройками
          3. Проверяет сессию через вход на facebook.com (ручной вход)
          4. Для каждого участника:
               - открывает страницу в группе
               - извлекает дату вступления
               - переходит в профиль → «Обо мне»
               - парсит структурированные данные
               - сохраняет в FacebookMember
          5. Делает случайную паузу после каждой пачки профилей
          6. Корректно завершает работу WebDriver

        Все ошибки логируются в терминал.
        """

        # Получение списка непрошедших парсинг участников
        member_list = MemberList.objects.exclude(
            id__in=FacebookMember.objects.values_list('id', flat=True)
        ).order_by('id')

        total_members = member_list.count()
        self.stdout.write(f"[*] Найдено {total_members} непрошедших парсинг участников.")

        if total_members == 0:
            self.stdout.write(self.style.SUCCESS("✅ Все участники уже обработаны!"))
            return

        # Настройка Firefox WebDriver
        firefox_options = Options()
        firefox_options.binary_location = FIREFOX_PATH

        self.stdout.write("[*] Запуск Firefox WebDriver...")
        driver = webdriver.Firefox(options=firefox_options)

        try:
            # Инициализация сессии Facebook
            self.stdout.write("[*] Открытие Facebook для проверки сессии...")
            driver.get("https://www.facebook.com/")

            self.stdout.write(
                self.style.WARNING(
                    input("[!] Войдите в аккаунт Facebook. Нажмите Enter в терминале...")
                )
            )


            processed_count = 0
            success_count = 0
            error_count = 0

            self.stdout.write(f"[*] Начинается парсинг {total_members} профилей...")

            for index, member in enumerate(member_list, 1):
                # Пауза после обработки пачки профилей
                if processed_count > 0 and processed_count % BATCH_SIZE == 0:
                    pause_duration = random.randint(PAUSE_MIN, PAUSE_MAX)
                    self.stdout.write(
                        self.style.WARNING(
                            f"\n[!] Пауза {pause_duration} сек после {processed_count} профилей..."
                        )
                    )
                    time.sleep(pause_duration)

                self.stdout.write(
                    f"[{index}/{total_members}] Обработка: {member.name} (ID: {member.id})"
                )

                try:
                    # Открытие страницы участника в группе
                    group_user_url = f"https://www.facebook.com/groups/{GROUP_ID}/user/{member.id}/"
                    driver.get(group_user_url)

                    # Ожидание загрузки страницы участника
                    try:
                        WebDriverWait(driver, PAGE_LOAD_TIMEOUT).until(
                            EC.presence_of_element_located((By.XPATH, '//span[@dir="auto"]'))
                        )
                    except TimeoutException:
                        self.stdout.write(
                            self.style.ERROR("  [!] Страница участника не загрузилась вовремя")
                        )
                        error_count += 1
                        continue

                    # Извлечение даты вступления в группу
                    join_date = self._extract_join_date(driver)

                    # Переход к профилю пользователя
                    profile_url = self._navigate_to_profile(driver)
                    if not profile_url:
                        error_count += 1
                        continue

                    # Парсинг страницы "Обо мне"
                    about_data = self._parse_about_section(driver, profile_url, member.name)
                    if about_data is None:
                        error_count += 1
                        continue

                    # Сохранение данных в базу
                    self._save_member_data(member.id, member.name, join_date, profile_url, about_data)

                    self.stdout.write(self.style.SUCCESS("  ✅ Успешно сохранено"))
                    success_count += 1
                    processed_count += 1

                except Exception as e:
                    self.stdout.write(
                        self.style.ERROR(f"  [!] Критическая ошибка: {e}")
                    )
                    error_count += 1
                    continue

            # Финальная статистика
            self.stdout.write("\n" + "="*50)
            self.stdout.write(
                self.style.SUCCESS(
                    f"✅ Парсинг завершен! Успешно: {success_count}, "
                    f"Ошибки: {error_count}, Всего: {processed_count}"
                )
            )

        except KeyboardInterrupt:
            self.stdout.write(
                self.style.WARNING(
                    f"\n🚫 Парсинг прерван пользователем. Обработано профилей: {processed_count}"
                )
            )
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f"❌ Критическая ошибка выполнения: {e}")
            )
            raise
        finally:
            self.stdout.write("[*] Завершение работы браузера...")
            driver.quit()
            self.stdout.write("[*] Готово!")

    def _extract_join_date(self, driver):
        """
        Извлекает дату вступления пользователя в группу.

        Args:
            driver: WebDriver экземпляр с открытой страницей участника

        Returns:
            str or None: Дата вступления в формате "день месяц год" или None
        """
        try:
            member_since_span = driver.find_element(
                By.XPATH,
                '//span[@dir="auto" and contains(., "Участник группы") and .//a[contains(@href, "/groups/")]]'
            )
            text_content = member_since_span.text.strip()
            date_match = re.search(r"с\s+(\d{1,2}\s+[а-яё]+\s+\d{4})", text_content)
            return date_match.group(1) if date_match else None
        except Exception as e:
            self.stdout.write(f"  [!] Не удалось извлечь дату вступления: {e}")
            return None

    def _navigate_to_profile(self, driver):
        """
        Переходит на страницу профиля пользователя через кнопку "Посмотреть профиль".

        Args:
            driver: WebDriver экземпляр с открытой страницей участника

        Returns:
            str or None: URL профиля пользователя или None при ошибке
        """
        try:
            profile_button = WebDriverWait(driver, PAGE_LOAD_TIMEOUT).until(
                EC.element_to_be_clickable(
                    (By.XPATH, '//span[text()="Посмотреть профиль"]/ancestor::a[@href]')
                )
            )
            return profile_button.get_attribute("href")
        except TimeoutException:
            self.stdout.write("  [!] Кнопка перехода к профилю не найдена или не кликабельна")
            return None

    def _parse_about_section(self, driver, profile_url, member_name):
        """
        Переходит на страницу "Обо мне" и парсит структурированные данные.

        Args:
            driver: WebDriver экземпляр
            profile_url: URL профиля пользователя
            member_name: Имя участника из базы данных

        Returns:
            dict or None: Словарь с данными или None при ошибке
        """
        about_url = build_about_url(profile_url)
        driver.get(about_url)

        try:
            WebDriverWait(driver, PAGE_LOAD_TIMEOUT).until(
                EC.presence_of_element_located(
                    (By.XPATH, '//div[@class="x1hq5gj4"] | //h1[contains(@class, "html-h1")]')
                )
            )
        except TimeoutException:
            self.stdout.write("  [!] Страница 'Обо мне' не загрузилась")
            return None

        # Парсинг структурированных данных
        about_data = parse_about_page(driver)
        return about_data

    def _save_member_data(self, member_id, member_name, join_date, profile_url, about_data):
        """
        Сохраняет собранные данные в модель FacebookMember.

        Args:
            member_id: ID участника
            member_name: Имя участника
            join_date: Дата вступления в группу
            profile_url: URL профиля
            about_data: Словарь с данными страницы "Обо мне"
        """
        try:
            with transaction.atomic():
                FacebookMember.objects.create(
                    id=member_id,
                    name=member_name,
                    join_date=join_date,
                    profile_url=profile_url,
                    **{
                        key: value
                        for key, value in about_data.items()
                        if key in [field.name for field in FacebookMember._meta.fields]
                    }
                )
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"  [!] Ошибка сохранения в БД: {e}"))
            raise
