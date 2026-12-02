from telebot.types import ReplyKeyboardMarkup, KeyboardButton

def menu_btn():
    markup = ReplyKeyboardMarkup(resize_keyboard=True)
    btn1 = KeyboardButton(text='Википедия 📚')
    btn2 = KeyboardButton(text='Страны 🌎')
    btn3 = KeyboardButton(text='Погода 🌦')
    markup.add(btn1, btn2, btn3)
    return markup