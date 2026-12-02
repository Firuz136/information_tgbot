import os
import html
from datetime import datetime, timedelta, timezone
from dotenv import load_dotenv
import requests
from reply import menu_btn
from telebot import TeleBot
from telebot.types import Message, ReplyKeyboardRemove, BotCommand
import wikipedia
from babel import Locale
from countryinfo import CountryInfo
from urllib.parse import quote
from base import init_db, save_history, get_history

load_dotenv()

wikipedia.set_lang('ru')
token = os.getenv('TOKEN')
weather_key = os.getenv('WEATHER_KEY')
bot = TeleBot(token)


@bot.message_handler(commands=['start', 'help', 'about', 'history'])
def commands(message: Message):
    chat_id = message.chat.id
    command = message.text.split()[0]

    if command == '/start':
        bot.reply_to(
            message,
            'Здравствуйте! Вас приветствует информационный Бот',
            reply_markup=menu_btn(),
        )
        bot.send_message(chat_id, 'Давай работать')

    elif command == '/help':
        bot.send_message(
            chat_id,
            'За техподдержкой обратитесь к разработчику @Firuz_Sharopov',
            reply_markup=menu_btn(),
        )

    elif command == '/about':
        bot.send_message(
            chat_id,
            'Данный бот позволяет искать статьи в Википедии, узнавать информацию о странах и актуальную погоду в любом городе.',
            reply_markup=menu_btn(),
        )

    elif command == '/history':
        data = get_history(chat_id)
        if data:
            data.reverse()
            response = '📜 <b>Последние 10 запросов:</b>\n\n'
            for i, (category, query, result) in enumerate(data, 1):
                safe_query = html.escape(str(query))
                short_res = result if len(result) <= 120 else result[:117] + '...'
                safe_res = html.escape(str(short_res))
                response += (
                    f'{i}. <b>[{category}]</b> — <i>{safe_query}</i>\n'
                    f'{safe_res}\n\n'
                )
            bot.send_message(chat_id, response, parse_mode='HTML', reply_markup=menu_btn())
        else:
            bot.send_message(chat_id, 'История пока не доступна или пуста', reply_markup=menu_btn())


# ================================= WIKIPEDIA ==========================================


@bot.message_handler(regexp='Википедия 📚')
def reaction_wikipedia(message: Message):
    chat_id = message.chat.id
    bot.delete_message(chat_id, message.message_id)
    msg = bot.send_message(
        chat_id, 'Введите текст для поиска:', reply_markup=ReplyKeyboardRemove()
    )
    bot.register_next_step_handler(msg, text_wikipedia)


def text_wikipedia(message: Message):
    if message.text and message.text.startswith('/'):
        commands(message)
        return

    chat_id = message.chat.id
    query = message.text
    try:
        wikipedia.set_lang('ru')
        search_results = wikipedia.search(query)

        if search_results:
            res = wikipedia.summary(
                search_results[0], sentences=4, auto_suggest=False
            )
            save_history(chat_id, 'Википедия 📚', query, res)
        else:
            res = 'По вашему запросу ничего не найдено. Попробуйте ввести точнее.'

    except wikipedia.exceptions.DisambiguationError as e:
        options = ', '.join(e.options[:4])
        res = f'Запрос слишком обобщенный. Возможно, вы имели в виду: {options}?'
    except Exception:
        res = 'Ошибка: статья не найдена или возникли проблемы со связью.'

    bot.send_message(chat_id, res, reply_markup=menu_btn())


# ================================= COUNTRIES ==========================================


@bot.message_handler(regexp='Страны 🌎')
def reaction_country(message: Message):
    chat_id = message.chat.id
    bot.delete_message(chat_id, message.message_id)
    msg = bot.send_message(
        chat_id,
        'Введите название страны (на русском или английском):',
        reply_markup=ReplyKeyboardRemove(),
    )
    bot.register_next_step_handler(msg, get_text_country)


RU_LOCALE = Locale('ru')
EN_LOCALE = Locale('en')
COUNTRY_RU_TO_EN = {
    ru_name.lower(): EN_LOCALE.territories[code]
    for code, ru_name in RU_LOCALE.territories.items()
    if code in EN_LOCALE.territories and len(code) == 2
}


def get_text_country(message: Message):
    if message.text and message.text.startswith('/'):
        commands(message)
        return

    chat_id = message.chat.id
    user_text = message.text.strip()
    query_lower = user_text.lower()

    try:
        # 1. Ищем английское название в локальном словаре (без запросов в интернет!)
        en_name = COUNTRY_RU_TO_EN.get(query_lower, user_text)

        # Популярные сокращения, которых нет в официальном списке
        aliases = {
            'сша': 'United States',
            'америка': 'United States',
            'великобритания': 'United Kingdom',
            'англия': 'United Kingdom',
            'оаэ': 'United Arab Emirates',
            'южная корея': 'South Korea',
            'северная корея': 'North Korea',
        }
        en_name = aliases.get(query_lower, en_name)

        # 2. Получаем данные из CountryInfo
        country = CountryInfo(en_name)
        area = f'{country.area():,}'.replace(',', ' ')
        population = f'{country.population():,}'.replace(',', ' ')

        # 3. Берем русское название из словаря или оставляем введенное
        iso_code = country.iso(2)
        name_ru = RU_LOCALE.territories.get(iso_code, user_text.capitalize())

        wiki_title = quote(name_ru.replace(' ', '_'))
        wiki_url = 'https://wikipedia.org' + '/'.join(['', 'wiki', wiki_title])

        msg = (
            f'Страна: {name_ru}\n'
            f'Площадь: {area} кв. км\n'
            f'Население: {population} чел.\n'
            f'Столица: {country.capital()}\n'
            f'Регион: {country.subregion()}\n'
            f'Википедия: {wiki_url}'
        )
        save_history(chat_id, 'Страны 🌎', user_text, f'Столица: {country.capital()}, население: {population}')
    except Exception as e:
        print(f'Ошибка в get_text_country: {e}')
        msg = 'По вашему запросу ничего не найдено. Проверьте правильность написания страны.'

    bot.send_message(chat_id, msg, reply_markup=menu_btn())


# ================================= WEATHER ============================================


@bot.message_handler(regexp='Погода 🌦')
def reaction_weather(message: Message):
    chat_id = message.chat.id
    bot.delete_message(chat_id, message.message_id)
    msg = bot.send_message(
        chat_id,
        'Введите название города, чтобы узнать погоду:',
        reply_markup=ReplyKeyboardRemove(),
    )
    bot.register_next_step_handler(msg, get_text_weather)


def get_text_weather(message: Message):
    if message.text and message.text.startswith('/'):
        commands(message)
        return

    chat_id = message.chat.id
    text = message.text
    params = {
        'q': text,
        'appid': weather_key,
        'units': 'metric',
        'lang': 'ru',
    }

    try:
        weather_url = 'https://' + '.'.join(['api', 'openweathermap', 'org']) + '/'.join(['', 'data', '2.5', 'weather'])
        response = requests.get(weather_url, params=params, timeout=10)

        if response.status_code == 200:
            weather = response.json()

            tz_offset = timezone(timedelta(seconds=weather['timezone']))

            sunrise_dt = datetime.fromtimestamp(
                weather['sys']['sunrise'], tz=timezone.utc
            ).astimezone(tz_offset)
            sunset_dt = datetime.fromtimestamp(
                weather['sys']['sunset'], tz=timezone.utc
            ).astimezone(tz_offset)

            sunrise = sunrise_dt.strftime('%H:%M')
            sunset = sunset_dt.strftime('%H:%M')
            temp = round(weather['main']['temp'])
            description = next(iter(weather['weather']))['description'].capitalize()

            result = (
                f'Погода в городе {weather["name"]} сейчас: {description}\n'
                f'🌡 Температура: {temp} °C (ощущается как {round(weather["main"]["feels_like"])} °C)\n'
                f'💨 Скорость ветра: {weather["wind"]["speed"]} м/с\n'
                f'🌅 Рассвет: {sunrise}\n'
                f'🌇 Закат: {sunset}'
            )
            save_history(chat_id, 'Погода 🌦', weather['name'], f'{description}, {temp} °C')
        else:
            print(f'Код ответа: {response.status_code}, текст: {response.text}')
            result = 'Город не найден. Проверьте правильность написания.'

    except Exception as e:
        print(f'Ошибка в get_text_weather: {e}')
        result = 'Произошла ошибка при получении данных о погоде.'

    bot.send_message(chat_id, result, reply_markup=menu_btn())


if __name__ == '__main__':
    init_db()
    bot.set_my_commands([
        BotCommand('start', 'Запустить бота'),
        BotCommand('history', 'История запросов'),
        BotCommand('help', 'Техподдержка'),
        BotCommand('about', 'О боте'),
    ])
    bot.infinity_polling()
