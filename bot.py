import logging
import os
import sqlite3
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup,
    ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove,
)
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler, MessageHandler,
    ContextTypes, filters,
)

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN", "").strip()
ADMIN_IDS = {int(x) for x in os.getenv("ADMIN_IDS", "").split(",") if x.strip().isdigit()}
DB_PATH = Path("data/motomarket.db")
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    level=logging.INFO,
)
log = logging.getLogger("motomarket")

# Характеристики розділені за типами оголошень.
# "Стан шин" навмисно відсутній у всіх анкетах.
COMMON_FIELDS = [
    ("Марка", "text", "Наприклад: Honda"),
    ("Модель", "text", "Наприклад: CBR 600"),
    ("Рік випуску", "year", "Наприклад: 2012"),
    ("Ціна, USD", "price", "Наприклад: 2500"),
    ("Чи можливий торг?", "choice", ["Так", "Ні"]),
    ("Стан", "choice", ["Новий", "Вживаний", "Після ДТП", "Потребує ремонту"]),
]

CATEGORY_FIELDS = {
    "🏍️ Мотоцикл": [
        ("Тип мотоцикла", "choice", ["Спортбайк", "Дорожній", "Туристичний", "Круїзер", "Ендуро", "Кросовий", "Нейкед", "Інший"]),
        ("Об'єм двигуна, см³", "number", "Наприклад: 600"),
        ("Потужність, к.с.", "optional_number", "Наприклад: 50 або «Не знаю»"),
        ("Тип двигуна", "choice", ["2-тактний", "4-тактний", "Електричний", "Інший", "Не знаю"]),
        ("Система живлення", "choice", ["Карбюратор", "Інжектор", "Електричний", "Не знаю"]),
        ("Охолодження", "choice", ["Повітряне", "Рідинне", "Масляне", "Повітряно-масляне", "Не знаю"]),
        ("Коробка передач", "choice", ["Механічна", "Автоматична", "Напівавтоматична", "Варіатор", "Не знаю"]),
        ("Кількість передач", "optional_number", "Наприклад: 6 або «Не знаю»"),
        ("Привід", "choice", ["Ланцюг", "Ремінь", "Кардан", "Інший", "Не знаю"]),
        ("Пробіг, км", "mileage", "Введіть число або оберіть варіант"),
        ("Максимальна швидкість, км/год", "optional_number", "Наприклад: 180 або «Не знаю»"),
        ("Витрата пального, л/100 км", "optional_number", "Наприклад: 5 або «Не знаю»"),
        ("Кількість циліндрів", "optional_number", "Наприклад: 2 або «Не знаю»"),
        ("Колір", "text", "Наприклад: чорний"),
        ("Стан двигуна", "choice", ["Працює добре", "Потрібен ремонт", "Не заводиться", "Не перевіряв"]),
        ("Стан ланцюга та зірок", "choice", ["Хороший", "Потрібна заміна", "Не знаю", "Не стосується"]),
        ("Реєстрація", "choice", ["На реєстрації", "Не зареєстрований", "Знятий з реєстрації", "Не знаю"]),
        ("Документи", "choice", ["Є техпаспорт", "Є договір купівлі-продажу", "Без документів", "Інше", "Не знаю"]),
        ("Чи можливе переоформлення?", "choice", ["Так", "Ні", "Не знаю"]),
    ],
    "🚗 Автомобіль": [
        ("Тип кузова", "choice", ["Седан", "Хетчбек", "Універсал", "Позашляховик", "Кросовер", "Купе", "Кабріолет", "Мінівен", "Пікап", "Інший"]),
        ("Тип пального", "choice", ["Бензин", "Дизель", "Газ/бензин", "Гібрид", "Електро", "Інше"]),
        ("Об'єм двигуна, см³", "optional_number", "Наприклад: 1998 або «Не знаю»"),
        ("Потужність, к.с.", "optional_number", "Наприклад: 150 або «Не знаю»"),
        ("Коробка передач", "choice", ["Механічна", "Автоматична", "Варіатор", "Робот", "Інша"]),
        ("Привід", "choice", ["Передній", "Задній", "Повний", "Не знаю"]),
        ("Пробіг, км", "mileage", "Введіть число або оберіть варіант"),
        ("Кількість дверей", "choice", ["2", "3", "4", "5", "Інше"]),
        ("Кількість місць", "optional_number", "Наприклад: 5 або «Не знаю»"),
        ("Витрата пального, л/100 км", "optional_number", "Наприклад: 7 або «Не знаю»"),
        ("Колір", "text", "Наприклад: білий"),
        ("Кількість власників", "choice", ["1", "2", "3", "4 або більше", "Не знаю"]),
        ("Стан двигуна", "choice", ["Працює добре", "Потрібен ремонт", "Не заводиться", "Не перевіряв"]),
        ("Стан кузова", "choice", ["Без пошкоджень", "Є подряпини/вм'ятини", "Після ДТП", "Потребує ремонту"]),
        ("Реєстрація", "choice", ["На реєстрації", "Не зареєстрований", "Знятий з реєстрації", "Не знаю"]),
        ("Документи", "choice", ["Є техпаспорт", "Є договір купівлі-продажу", "Без документів", "Інше", "Не знаю"]),
        ("Чи можливе переоформлення?", "choice", ["Так", "Ні", "Не знаю"]),
        ("VIN-код (необов'язково)", "optional_text", "Можна пропустити кнопкою «Не вказувати»"),
        ("Комплектація та опції", "optional_text", "Наприклад: кондиціонер, підігрів сидінь"),
    ],
    "🛵 Скутер": [
        ("Об'єм двигуна, см³", "optional_number", "Наприклад: 125 або «Не знаю»"),
        ("Тип двигуна", "choice", ["2-тактний", "4-тактний", "Електричний", "Не знаю"]),
        ("Система живлення", "choice", ["Карбюратор", "Інжектор", "Електричний", "Не знаю"]),
        ("Охолодження", "choice", ["Повітряне", "Рідинне", "Не знаю"]),
        ("Трансмісія", "choice", ["Варіатор", "Автоматична", "Механічна", "Не знаю"]),
        ("Пробіг, км", "mileage", "Введіть число або оберіть варіант"),
        ("Максимальна швидкість, км/год", "optional_number", "Наприклад: 90 або «Не знаю»"),
        ("Витрата пального, л/100 км", "optional_number", "Наприклад: 3 або «Не знаю»"),
        ("Колір", "text", "Наприклад: червоний"),
        ("Стан двигуна", "choice", ["Працює добре", "Потрібен ремонт", "Не заводиться", "Не перевіряв"]),
        ("Стан пластику та корпусу", "choice", ["Хороший", "Є подряпини/тріщини", "Потребує ремонту"]),
        ("Реєстрація", "choice", ["На реєстрації", "Не зареєстрований", "Знятий з реєстрації", "Не знаю"]),
        ("Документи", "choice", ["Є документи", "Без документів", "Інше", "Не знаю"]),
        ("Чи можливе переоформлення?", "choice", ["Так", "Ні", "Не знаю"]),
    ],
    "🛵 Мопед": [
        ("Об'єм двигуна, см³", "optional_number", "Наприклад: 49 або «Не знаю»"),
        ("Тип двигуна", "choice", ["2-тактний", "4-тактний", "Електричний", "Не знаю"]),
        ("Система живлення", "choice", ["Карбюратор", "Інжектор", "Електричний", "Не знаю"]),
        ("Охолодження", "choice", ["Повітряне", "Рідинне", "Не знаю"]),
        ("Коробка передач", "choice", ["Механічна", "Напівавтоматична", "Автоматична", "Варіатор", "Не знаю"]),
        ("Пробіг, км", "mileage", "Введіть число або оберіть варіант"),
        ("Максимальна швидкість, км/год", "optional_number", "Наприклад: 60 або «Не знаю»"),
        ("Витрата пального, л/100 км", "optional_number", "Наприклад: 2 або «Не знаю»"),
        ("Колір", "text", "Наприклад: синій"),
        ("Стан двигуна", "choice", ["Працює добре", "Потрібен ремонт", "Не заводиться", "Не перевіряв"]),
        ("Реєстрація", "choice", ["На реєстрації", "Не зареєстрований", "Знятий з реєстрації", "Не знаю"]),
        ("Документи", "choice", ["Є документи", "Без документів", "Інше", "Не знаю"]),
    ],
    "🛞 Квадроцикл": [
        ("Об'єм двигуна, см³", "optional_number", "Наприклад: 500 або «Не знаю»"),
        ("Потужність, к.с.", "optional_number", "Наприклад: 40 або «Не знаю»"),
        ("Тип двигуна", "choice", ["Бензиновий", "Дизельний", "Електричний", "Не знаю"]),
        ("Охолодження", "choice", ["Повітряне", "Рідинне", "Не знаю"]),
        ("Коробка передач", "choice", ["Механічна", "Автоматична", "Варіатор", "Інша"]),
        ("Привід", "choice", ["2WD", "4WD", "Перемикання 2WD/4WD", "Не знаю"]),
        ("Пробіг або мотогодини", "text", "Напишіть, наприклад: 2500 км або 120 мотогодин"),
        ("Лебідка", "choice", ["Є", "Немає"]),
        ("Фаркоп", "choice", ["Є", "Немає"]),
        ("Колір", "text", "Наприклад: зелений"),
        ("Стан двигуна", "choice", ["Працює добре", "Потрібен ремонт", "Не заводиться", "Не перевіряв"]),
        ("Реєстрація", "choice", ["На реєстрації", "Не зареєстрований", "Знятий з реєстрації", "Не знаю"]),
        ("Документи", "choice", ["Є документи", "Без документів", "Інше", "Не знаю"]),
    ],
    "🚜 Мотоблок / спецтехніка": [
        ("Вид техніки", "choice", ["Мотоблок", "Мінітрактор", "Трактор", "Культиватор", "Інша спецтехніка"]),
        ("Марка та модель", "text", "Наприклад: Kentavr 8 к.с."),
        ("Рік випуску", "year", "Наприклад: 2020"),
        ("Потужність, к.с.", "optional_number", "Наприклад: 8 або «Не знаю»"),
        ("Тип двигуна", "choice", ["Бензиновий", "Дизельний", "Електричний", "Не знаю"]),
        ("Охолодження", "choice", ["Повітряне", "Рідинне", "Не знаю"]),
        ("Кількість передач", "optional_number", "Наприклад: 6 або «Не знаю»"),
        ("Мотогодини", "optional_number", "Наприклад: 350 або «Не знаю»"),
        ("Ширина обробки, см", "optional_number", "Якщо стосується техніки"),
        ("Навісне обладнання", "optional_text", "Наприклад: плуг, фреза, причіп"),
        ("Стан двигуна", "choice", ["Працює добре", "Потрібен ремонт", "Не заводиться", "Не перевіряв"]),
        ("Документи", "choice", ["Є", "Немає", "Не стосується", "Не знаю"]),
    ],
    "🔧 Запчастини": [
        ("Назва запчастини", "text", "Наприклад: двигун, фарa, пластик"),
        ("Виробник / бренд", "optional_text", "Наприклад: Yamaha або аналог"),
        ("Для якої марки та моделі?", "optional_text", "Наприклад: Honda CBR 600"),
        ("Сумісні роки випуску", "optional_text", "Наприклад: 2007–2012"),
        ("Оригінал чи аналог", "choice", ["Оригінал", "Аналог", "Не знаю"]),
        ("Стан", "choice", ["Нова", "Вживана", "Під відновлення", "На запчастини"]),
        ("Артикул / номер деталі", "optional_text", "Якщо є"),
        ("Комплектність", "optional_text", "Що входить у комплект?"),
        ("Гарантія", "choice", ["Є", "Немає", "Не знаю"]),
    ],
    "🪖 Екіпірування": [
        ("Тип товару", "choice", ["Шолом", "Куртка", "Штани", "Рукавиці", "Черевики", "Захист", "Інше"]),
        ("Бренд і модель", "optional_text", "Наприклад: LS2 Rapid"),
        ("Розмір", "optional_text", "Наприклад: M, L, XL або 56"),
        ("Колір", "optional_text", "Наприклад: чорний"),
        ("Матеріал", "optional_text", "Якщо відомо"),
        ("Сезонність", "choice", ["Літня", "Зимова", "Демісезонна", "Універсальна", "Не стосується"]),
        ("Стан захисту", "choice", ["Без пошкоджень", "Є сліди використання", "Пошкоджений", "Не стосується"]),
    ],
    "📦 Інше": [
        ("Назва товару", "text", "Що саме продаєте?"),
        ("Бренд / модель", "optional_text", "Якщо є"),
        ("Стан", "choice", ["Новий", "Вживаний", "Потребує ремонту", "Інше"]),
        ("Характеристики", "optional_text", "Вкажіть основні параметри товару"),
    ],
}

OBLASTS = [
    "Вінницька", "Волинська", "Дніпропетровська", "Донецька", "Житомирська",
    "Закарпатська", "Запорізька", "Івано-Франківська", "Київська", "Кіровоградська",
    "Луганська", "Львівська", "Миколаївська", "Одеська", "Полтавська",
    "Рівненська", "Сумська", "Тернопільська", "Харківська", "Херсонська",
    "Хмельницька", "Черкаська", "Чернівецька", "Чернігівська", "м. Київ",
]

def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con

def init_db():
    with db() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS users(
            user_id INTEGER PRIMARY KEY, username TEXT, full_name TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP, blocked INTEGER DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS listings(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL, category TEXT NOT NULL, title TEXT NOT NULL,
            price TEXT NOT NULL, oblast TEXT, settlement TEXT, phone TEXT,
            description TEXT, fields TEXT NOT NULL, photos TEXT NOT NULL,
            status TEXT DEFAULT 'pending', views INTEGER DEFAULT 0,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS favorites(
            user_id INTEGER, listing_id INTEGER, UNIQUE(user_id, listing_id)
        );
        """)
        con.commit()

def main_kb(user_id):
    rows = [
        [InlineKeyboardButton("🔎 Переглянути оголошення", callback_data="catalog")],
        [InlineKeyboardButton("➕ Додати оголошення", callback_data="add")],
        [InlineKeyboardButton("❤️ Обране", callback_data="favorites"),
         InlineKeyboardButton("📋 Мої оголошення", callback_data="mine")],
        [InlineKeyboardButton("🆘 Допомога", callback_data="help")],
    ]
    if user_id in ADMIN_IDS:
        rows.append([InlineKeyboardButton("🛠 Адмін-панель", callback_data="admin")])
    return InlineKeyboardMarkup(rows)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    with db() as con:
        con.execute("INSERT OR IGNORE INTO users(user_id, username, full_name) VALUES(?,?,?)",
                    (u.id, u.username or "", u.full_name or ""))
        con.execute("UPDATE users SET username=?, full_name=? WHERE user_id=?",
                    (u.username or "", u.full_name or "", u.id))
    context.user_data.clear()
    await update.message.reply_text(
        "🏍️ Вітаю в Мотомаркеті!\n\nТут можна купити або продати мотоцикл, автомобіль, скутер, мопед, квадроцикл, техніку, запчастини та екіпірування.",
        reply_markup=main_kb(u.id),
    )

async def show_home(q, user_id):
    await q.edit_message_text("🏍️ Головне меню. Оберіть потрібний розділ:", reply_markup=main_kb(user_id))

def kb_choices(values, prefix="choice", cols=2):
    rows, row = [], []
    for value in values:
        row.append(InlineKeyboardButton(value, callback_data=f"{prefix}:{value}"))
        if len(row) == cols:
            rows.append(row); row = []
    if row: rows.append(row)
    rows.append([InlineKeyboardButton("⬅️ Назад", callback_data="step_back"),
                 InlineKeyboardButton("❌ Скасувати", callback_data="cancel")])
    return InlineKeyboardMarkup(rows)

async def ask_current(update, context):
    state = context.user_data.get("flow")
    if not state:
        return
    fields = state["fields"]
    idx = state["index"]
    if idx >= len(fields):
        await finish_details(update, context)
        return
    label, kind, spec = fields[idx]
    state["current_label"] = label
    intro = f"📝 **{label}**\n\n"
    if kind == "choice":
        await update.effective_message.reply_text(intro + "Оберіть один варіант:", reply_markup=kb_choices(spec, "answer"), parse_mode="Markdown")
    elif kind == "mileage":
        await update.effective_message.reply_text(
            intro + "Введіть пробіг у кілометрах або оберіть варіант:",
            reply_markup=kb_choices(["Без пробігу", "Не знаю"], "answer")
        )
    elif kind in ("optional_text", "optional_number"):
        await update.effective_message.reply_text(
            intro + f"{spec}\n\nЯкщо не хочете вказувати — натисніть «Не вказувати».",
            reply_markup=kb_choices(["Не вказувати", "Не знаю"], "answer")
        )
    else:
        await update.effective_message.reply_text(intro + spec + "\n\n⬅️ Назад або ❌ Скасувати доступні в меню.", parse_mode="Markdown")

async def finish_details(update, context):
    state = context.user_data["flow"]
    state["phase"] = "oblast"
    await update.effective_message.reply_text(
        "📍 Оберіть область:",
        reply_markup=kb_choices(OBLASTS, "oblast", 2)
    )

async def begin_add(q, context):
    context.user_data.clear()
    context.user_data["flow"] = {"phase": "category", "answers": {}, "photos": [], "index": 0}
    cats = list(CATEGORY_FIELDS.keys())
    await q.edit_message_text("➕ Який тип оголошення додаєте?", reply_markup=kb_choices(cats, "category", 2))

async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    data = q.data
    uid = update.effective_user.id
    state = context.user_data.get("flow")

    if data == "home":
        context.user_data.clear()
        await show_home(q, uid); return
    if data == "add":
        await begin_add(q, context); return
    if data == "cancel":
        context.user_data.clear()
        await q.edit_message_text("Створення оголошення скасовано.", reply_markup=main_kb(uid)); return
    if data == "step_back":
        if not state:
            await show_home(q, uid); return
        if state.get("phase") == "fields" and state["index"] > 0:
            state["index"] -= 1
            answers = state["answers"]
            label = state["fields"][state["index"]][0]
            answers.pop(label, None)
            await q.message.reply_text("Повернулися на попередній крок.")
            await ask_current(update, context)
        elif state.get("phase") == "fields":
            await begin_add(q, context)
        else:
            await show_home(q, uid)
        return

    if data.startswith("category:") and state:
        cat = data.split(":",1)[1]
        state["category"] = cat
        state["fields"] = COMMON_FIELDS + CATEGORY_FIELDS[cat]
        state["phase"] = "fields"
        state["index"] = 0
        await q.edit_message_text(f"Обрано: {cat}\n\nПочинаємо заповнювати характеристики. На кожному кроці буде підказка.")
        await ask_current(update, context); return

    if data.startswith("answer:") and state and state.get("phase") == "fields":
        value = data.split(":",1)[1]
        label = state["current_label"]
        state["answers"][label] = value
        state["index"] += 1
        await q.message.reply_text(f"✅ {label}: {value}")
        await ask_current(update, context); return

    if data.startswith("oblast:") and state and state.get("phase") == "oblast":
        state["oblast"] = data.split(":",1)[1] + " область" if data.split(":",1)[1] != "м. Київ" else "м. Київ"
        state["phase"] = "settlement"
        await q.edit_message_text(f"Область: {state['oblast']}\n\nНапишіть назву міста або села:")
        return

    if data == "photos_done" and state and state.get("phase") == "photos":
        if not state["photos"]:
            await q.answer("Додайте хоча б одне фото або натисніть «Без фото».", show_alert=True); return
        state["phase"] = "description"
        await q.message.reply_text("✍️ Напишіть опис оголошення. Можете вказати додаткові подробиці або напишіть «Без опису».")
        return
    if data == "no_photos" and state and state.get("phase") == "photos":
        state["phase"] = "description"
        await q.edit_message_text("✍️ Напишіть опис оголошення. Можете вказати додаткові подробиці або напишіть «Без опису».")
        return

    if data == "catalog":
        with db() as con:
            rows = con.execute("SELECT id,title,price,oblast,photos FROM listings WHERE status='approved' ORDER BY id DESC LIMIT 10").fetchall()
        if not rows:
            await q.edit_message_text("Поки що опублікованих оголошень немає.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Меню", callback_data="home")]])); return
        await q.edit_message_text("🔎 Останні оголошення:")
        for r in rows:
            photo_ids = r["photos"].split("|") if r["photos"] else []
            caption = f"**{r['title']}**\n💵 {r['price']} USD\n📍 {r['oblast'] or 'Не вказано'}"
            markup = InlineKeyboardMarkup([[InlineKeyboardButton("Відкрити", callback_data=f"view:{r['id']}"),
                                             InlineKeyboardButton("❤️", callback_data=f"fav:{r['id']}")]])
            if photo_ids:
                await q.message.reply_photo(photo_ids[0], caption=caption, parse_mode="Markdown", reply_markup=markup)
            else:
                await q.message.reply_text(caption, parse_mode="Markdown", reply_markup=markup)
        await q.message.reply_text("Головне меню:", reply_markup=main_kb(uid)); return

    if data.startswith("view:"):
        lid = int(data.split(":")[1])
        with db() as con:
            r = con.execute("SELECT * FROM listings WHERE id=? AND status='approved'", (lid,)).fetchone()
            if r:
                con.execute("UPDATE listings SET views=views+1 WHERE id=?", (lid,))
        if not r:
            await q.answer("Оголошення не знайдено.", show_alert=True); return
        import json
        details = json.loads(r["fields"])
        text = f"**{r['title']}**\n💵 {r['price']} USD\n📍 {r['oblast']}, {r['settlement']}\n"
        text += "\n".join(f"• {k}: {v}" for k,v in details.items())
        text += f"\n\n📝 {r['description'] or 'Без опису'}\n👁 Перегляди: {r['views']+1}"
        text += f"\n📞 Контакт: {r['phone'] or 'Не вказано'}"
        await q.message.reply_text(text[:4000], parse_mode="Markdown", reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("❤️ В обране", callback_data=f"fav:{lid}")],
            [InlineKeyboardButton("⬅️ Меню", callback_data="home")]
        ])); return

    if data.startswith("fav:"):
        lid = int(data.split(":")[1])
        with db() as con:
            try:
                con.execute("INSERT INTO favorites(user_id,listing_id) VALUES(?,?)", (uid,lid))
                msg = "Додано в обране ❤️"
            except sqlite3.IntegrityError:
                con.execute("DELETE FROM favorites WHERE user_id=? AND listing_id=?", (uid,lid))
                msg = "Прибрано з обраного"
        await q.answer(msg, show_alert=True); return

    if data == "favorites":
        with db() as con:
            rows = con.execute("""SELECT l.id,l.title,l.price FROM listings l JOIN favorites f ON l.id=f.listing_id
                                  WHERE f.user_id=? AND l.status='approved' ORDER BY l.id DESC""",(uid,)).fetchall()
        text = "❤️ Ваше обране:\n\n" + ("\n".join(f"#{r['id']} {r['title']} — {r['price']} USD" for r in rows) if rows else "Поки порожньо.")
        await q.edit_message_text(text, reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Меню", callback_data="home")]])); return

    if data == "mine":
        with db() as con:
            rows = con.execute("SELECT id,title,price,status FROM listings WHERE user_id=? ORDER BY id DESC LIMIT 20",(uid,)).fetchall()
        text = "📋 Ваші оголошення:\n\n" + ("\n".join(f"#{r['id']} {r['title']} — {r['price']} USD ({r['status']})" for r in rows) if rows else "Ви ще не додавали оголошень.")
        await q.edit_message_text(text, reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Меню", callback_data="home")]])); return

    if data == "help":
        await q.edit_message_text("🆘 Підтримка\n\nЯкщо виникла проблема, напишіть адміністратору бота. Не надсилайте нікому коди входу або паролі.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Меню", callback_data="home")]])); return

    if data == "admin" and uid in ADMIN_IDS:
        with db() as con:
            pending = con.execute("SELECT id,title,price,user_id FROM listings WHERE status='pending' ORDER BY id").fetchall()
            total = con.execute("SELECT COUNT(*) n FROM listings").fetchone()["n"]
            users = con.execute("SELECT COUNT(*) n FROM users").fetchone()["n"]
        await q.edit_message_text(f"🛠 Адмін-панель\nКористувачів: {users}\nУсього оголошень: {total}\nНа перевірці: {len(pending)}")
        for r in pending:
            await q.message.reply_text(f"#{r['id']} {r['title']}\nЦіна: {r['price']} USD\nАвтор: {r['user_id']}",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("✅ Опублікувати", callback_data=f"approve:{r['id']}"),
                    InlineKeyboardButton("❌ Відхилити", callback_data=f"reject:{r['id']}")
                ]]))
        return

    if data.startswith(("approve:","reject:")) and uid in ADMIN_IDS:
        action, lid = data.split(":")
        status = "approved" if action == "approve" else "rejected"
        with db() as con:
            con.execute("UPDATE listings SET status=? WHERE id=?", (status,int(lid)))
            row = con.execute("SELECT user_id FROM listings WHERE id=?", (int(lid),)).fetchone()
        if row:
            try:
                await context.bot.send_message(row["user_id"], "✅ Ваше оголошення опубліковано!" if status=="approved" else "❌ Ваше оголошення відхилено.")
            except Exception:
                pass
        await q.edit_message_reply_markup(reply_markup=None)
        await q.answer("Статус оновлено.")
        return

async def text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    state = context.user_data.get("flow")
    if not state:
        await update.message.reply_text("Скористайтеся кнопками меню. Для початку введіть /start.")
        return
    phase = state.get("phase")
    value = update.message.text.strip()
    if phase == "fields":
        label, kind, spec = state["fields"][state["index"]]
        if kind in ("year", "number", "price", "optional_number"):
            if kind.startswith("optional") and value.lower() in ("не знаю","не вказувати","-"):
                pass
            else:
                try:
                    number = float(value.replace(",", "."))
                    if number < 0: raise ValueError
                    if kind == "year" and (number < 1886 or number > datetime.now().year + 1): raise ValueError
                    if kind in ("year","number") and not number.is_integer(): raise ValueError
                except ValueError:
                    await update.message.reply_text("⚠️ Введіть коректне число. Наприклад: 2015 або 125.")
                    return
        if kind == "mileage":
            if value.lower() in ("не знаю","без пробігу"):
                pass
            else:
                try:
                    if int(value) < 0: raise ValueError
                except ValueError:
                    await update.message.reply_text("Введіть пробіг цілим числом у км або оберіть «Не знаю».")
                    return
        state["answers"][label] = value
        state["index"] += 1
        await update.message.reply_text(f"✅ Збережено: {label}")
        await ask_current(update, context)
        return
    if phase == "settlement":
        if len(value) < 2:
            await update.message.reply_text("Вкажіть назву міста або села.")
            return
        state["settlement"] = value
        state["phase"] = "phone"
        await update.message.reply_text("📞 Вкажіть контактний номер телефону (наприклад +380...). Або натисніть кнопку нижче.",
            reply_markup=ReplyKeyboardMarkup([[KeyboardButton("📱 Поділитися номером", request_contact=True)],
                                              [KeyboardButton("❌ Скасувати")]], resize_keyboard=True, one_time_keyboard=True))
        return
    if phase == "phone":
        if value == "❌ Скасувати":
            context.user_data.clear()
            await update.message.reply_text("Створення скасовано.", reply_markup=ReplyKeyboardRemove())
            await update.message.reply_text("Головне меню:", reply_markup=main_kb(update.effective_user.id))
            return
        digits = "".join(ch for ch in value if ch.isdigit())
        if len(digits) < 10:
            await update.message.reply_text("Введіть коректний номер телефону або скористайтеся кнопкою «Поділитися номером».")
            return
        state["phone"] = value
        state["phase"] = "photos"
        await update.message.reply_text("📸 Надішліть до 10 фото товару. Коли закінчите, натисніть «Готово з фото». Можна пропустити.",
            reply_markup=ReplyKeyboardMarkup([["✅ Готово з фото"],["⏭ Без фото"],["❌ Скасувати"]], resize_keyboard=True, one_time_keyboard=False))
        return
    if phase == "photos":
        if value == "❌ Скасувати":
            context.user_data.clear()
            await update.message.reply_text("Створення скасовано.", reply_markup=ReplyKeyboardRemove())
            await update.message.reply_text("Головне меню:", reply_markup=main_kb(update.effective_user.id)); return
        if value == "⏭ Без фото":
            state["phase"] = "description"
            await update.message.reply_text("✍️ Напишіть опис або «Без опису».", reply_markup=ReplyKeyboardRemove()); return
        if value == "✅ Готово з фото":
            if not state["photos"]:
                await update.message.reply_text("Спочатку надішліть хоча б одне фото або натисніть «Без фото».")
                return
            state["phase"] = "description"
            await update.message.reply_text("✍️ Напишіть опис або «Без опису».", reply_markup=ReplyKeyboardRemove()); return
    if phase == "description":
        state["description"] = "" if value.lower() == "без опису" else value
        state["phase"] = "confirm"
        await send_preview(update, context)
        return
    if phase == "confirm":
        if value == "✅ Опублікувати":
            await save_listing(update, context)
        elif value == "❌ Скасувати":
            context.user_data.clear()
            await update.message.reply_text("Створення скасовано.", reply_markup=ReplyKeyboardRemove())
            await update.message.reply_text("Головне меню:", reply_markup=main_kb(update.effective_user.id))
        return

async def contact_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    state = context.user_data.get("flow")
    if not state or state.get("phase") != "phone":
        return
    state["phone"] = update.message.contact.phone_number
    state["phase"] = "photos"
    await update.message.reply_text("📸 Надішліть до 10 фото. Після цього натисніть «Готово з фото».",
        reply_markup=ReplyKeyboardMarkup([["✅ Готово з фото"],["⏭ Без фото"],["❌ Скасувати"]], resize_keyboard=True))

async def photo_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    state = context.user_data.get("flow")
    if not state or state.get("phase") != "photos":
        await update.message.reply_text("Щоб додати фото, спочатку створіть оголошення через меню.")
        return
    if len(state["photos"]) >= 10:
        await update.message.reply_text("Можна додати максимум 10 фото.")
        return
    state["photos"].append(update.message.photo[-1].file_id)
    await update.message.reply_text(f"Фото додано: {len(state['photos'])}/10")

async def send_preview(update, context):
    state = context.user_data["flow"]
    answers = state["answers"]
    title = f"{answers.get('Марка', answers.get('Назва запчастини', state['category']))} {answers.get('Модель','')}".strip()
    state["title"] = title or state["category"]
    state["price"] = answers.get("Ціна, USD", "Не вказано")
    lines = [f"**{state['title']}**", f"Категорія: {state['category']}", f"Ціна: {state['price']} USD",
             f"Місце: {state.get('oblast','')}, {state.get('settlement','')}", f"Фото: {len(state['photos'])}"]
    lines += [f"• {k}: {v}" for k,v in answers.items()]
    lines += [f"Опис: {state.get('description','Без опису')}"]
    await update.message.reply_text("🔍 Перевірте оголошення:\n\n" + "\n".join(lines)[:3900],
        parse_mode="Markdown",
        reply_markup=ReplyKeyboardMarkup([["✅ Опублікувати"],["❌ Скасувати"]], resize_keyboard=True))

async def save_listing(update, context):
    import json
    state = context.user_data["flow"]
    with db() as con:
        cur = con.execute("""INSERT INTO listings
        (user_id,category,title,price,oblast,settlement,phone,description,fields,photos,status)
        VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
        (update.effective_user.id, state["category"], state["title"], state["price"],
         state.get("oblast",""), state.get("settlement",""), state.get("phone",""),
         state.get("description",""), json.dumps(state["answers"], ensure_ascii=False),
         "|".join(state["photos"]), "pending"))
        lid = cur.lastrowid
    context.user_data.clear()
    await update.message.reply_text(
        f"✅ Оголошення #{lid} надіслано на перевірку адміністратору. Після схвалення воно з'явиться в каталозі.",
        reply_markup=ReplyKeyboardRemove())
    await update.message.reply_text("Головне меню:", reply_markup=main_kb(update.effective_user.id))
    for admin in ADMIN_IDS:
        try:
            await context.bot.send_message(admin, f"🆕 Нове оголошення #{lid}\n{state['title']}\nЦіна: {state['price']} USD",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("✅ Опублікувати", callback_data=f"approve:{lid}"),
                    InlineKeyboardButton("❌ Відхилити", callback_data=f"reject:{lid}")
                ]]))
        except Exception:
            log.exception("Не вдалося повідомити адміністратора")

async def error_handler(update, context):
    log.exception("Помилка під час обробки оновлення:", exc_info=context.error)
    if update and update.effective_message:
        await update.effective_message.reply_text("Сталася помилка. Спробуйте ще раз або введіть /start.")

def main():
    if not TOKEN:
        raise RuntimeError("У файлі .env не вказано BOT_TOKEN.")
    init_db()
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(handle_callback))
    app.add_handler(MessageHandler(filters.CONTACT, contact_handler))
    app.add_handler(MessageHandler(filters.PHOTO, photo_handler))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_handler))
    app.add_error_handler(error_handler)
    log.info("MotoMarket запущено.")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
