import os
import logging
import asyncio
import random
from flask import Flask
from threading import Thread
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.utils.keyboard import ReplyKeyboardBuilder

# ==============================================================
# 1. RENDER SERVERIDA 24/7 ISHLASH UCHUN FLASK (KEEP_ALIVE) QISMI
# ==============================================================
app = Flask('')

@app.route('/')
def home():
    return "Bot yoniq!"

def run():
    app.run(host='0.0.0.0', port=8080)

def keep_alive():
    t = Thread(target=run)
    t.start()

# ==============================================================
# 2. BOTNI SOZLASH (TOKENNI XAVFSIZ REJIMDA O'QIYDI)
# ==============================================================
# Tokenni Render muvaffaqiyatli o'qishi uchun os.environ orqali olamiz
BOT_TOKEN = os.environ.get('BOT_TOKEN', "8927158563:AAFRN7u_zi4saGVlRD60B4QN43z9KemfqW4")

logging.basicConfig(level=logging.INFO)

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

user_data = {}

class BotStates(StatesGroup):
    waiting_for_word_line = State()  
    waiting_for_answer = State()     

# --- ASOSIY REPLAY KLAVIATURA ---
def get_main_keyboard():
    builder = ReplyKeyboardBuilder()
    builder.button(text="➕ So'z qo'shish")
    builder.button(text="📚 Mening so'zlarim")
    builder.button(text="🎮 Testni boshlash")
    builder.button(text="🧹 Tozalash")
    builder.adjust(2, 2)
    return builder.as_markup(resize_keyboard=True)

# --- START BUYRUG'I ---
@dp.message(Command("start"))
async def start_handler(message: types.Message):
    await message.answer(
        "👋 Salom! So'z yodlash botiga xush kelibsiz.\n\n"
        "👇 Kerakli bo'limni tanlang:",
        reply_markup=get_main_keyboard()
    )

# --- 1. SO'Z QO'SHISH BOSHLANISHI ---
@dp.message(lambda message: message.text == "➕ So'z qo'shish")
async def add_word_start(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    
    if user_id in user_data and len(user_data[user_id]) >= 20:
        await message.answer("🛑 Siz maksimal limitga (20 ta so'z) yetdingiz!")
        return

    await state.set_state(BotStates.waiting_for_word_line)
    
    builder = ReplyKeyboardBuilder()
    builder.button(text="🚫 Bekor qilish")
    
    await message.answer(
        "📝 Yangi so'zni quyidagi formatda yozib yuboring:\n\n"
        "`so'z = izoh = tarjima`\n\n"
        "✏️ *Misol:* `Apple = red fruit = olma`",
        reply_markup=builder.as_markup(resize_keyboard=True),
        parse_mode="Markdown"
    )

# --- 2. FORMATLANGAN MATNNI SAQLASH ---
@dp.message(BotStates.waiting_for_word_line)
async def process_word_line(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    text = message.text.strip()

    if text == "🚫 Bekor qilish":
        await state.clear()
        await message.answer("Xizmat bekor qilindi.", reply_markup=get_main_keyboard())
        return

    parts = [p.strip() for p in text.split("=")]
    
    if len(parts) != 3:
        await message.answer(
            "⚠ Format xato! Iltimos, so'z, izoh va tarjimani `=` belgisi bilan ajratib qaytadan yozing.\n"
            "Misol: `Apple = red fruit = olma`"
        )
        return

    word, definition, translation = parts

    if not word or not definition or not translation:
        await message.answer("⚠ Ma'lumotlar to'liq emas. Qaytadan urinib ko'ring.")
        return

    if user_id not in user_data:
        user_data[user_id] = []

    user_data[user_id].append({
        "word": word,
        "definition": definition,
        "translation": translation
    })

    await state.clear()
    count = len(user_data[user_id])
    await message.answer(f"✅ Qo'shildi: **{word}** ({count}/20)", reply_markup=get_main_keyboard())

# --- SO'ZLAR RO'YXATI ---
@dp.message(lambda message: message.text == "📚 Mening so'zlarim")
@dp.message(Command("mywords"))
async def show_words(message: types.Message):
    user_id = message.from_user.id
    if user_id not in user_data or not user_data[user_id]:
        await message.answer("Lug'atingiz bo'sh. `➕ So'z qo'shish` tugmasini bosing.")
        return
    
    text = "📚 **Sizning so'zlaringiz:**\n\n"
    for idx, item in enumerate(user_data[user_id], 1):
        text += f"{idx}. **{item['word']}** - {item['translation']}\n_Izoh:_ {item['definition']}\n\n"
    await message.answer(text, parse_mode="Markdown")

# --- ARALASHTIRILGAN QUIZ JARAYONI ---
@dp.message(lambda message: message.text == "🎮 Testni boshlash")
@dp.message(Command("quiz"))
async def start_quiz(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    if user_id not in user_data or not user_data[user_id]:
        await message.answer("Test uchun kamida 1 ta so'z bo'lishi kerak.")
        return
    
    quiz_words = user_data[user_id].copy()
    random.shuffle(quiz_words)
    
    await state.update_data(
        quiz_list=quiz_words, 
        current_index=0, 
        correct_answers=0, 
        history=[]
    )
    
    await send_quiz_question(message, state)

async def send_quiz_question(message: types.Message, state: FSMContext):
    data = await state.get_data()
    words_list = data.get('quiz_list', [])
    index = data.get('current_index', 0)
    
    if index >= len(words_list):
        correct = data.get('correct_answers', 0)
        history = data.get('history', [])
        
        result_text = f"🏁 **Test yakunlandi!**\n📊 **Umumiy natija:** {correct}/{len(words_list)}\n\n📝 **Batafsil hisobot:**\n"
        for item in history:
            status = "✅" if item['is_correct'] else "❌"
            result_text += f"{status} **{item['word']}**\n   • Izoh: _{item['definition']}_\n   • Tarjimasi: {item['translation']}\n"
            if not item['is_correct']:
                result_text += f"   • Javobingiz: ~~{item['user_answer']}~~\n"
            result_text += "\n"
            
        await message.answer(result_text, reply_markup=get_main_keyboard(), parse_mode="Markdown")
        await state.clear()
        return
    
    current_item = words_list[index]
    await message.answer(
        f"❓ **So'zni toping (Inglizcha):**\n\n"
        f"**Izoh:** {current_item['definition']}", 
        reply_markup=types.ReplyKeyboardRemove(), 
        parse_mode="Markdown"
    )
    await state.set_state(BotStates.waiting_for_answer)

@dp.message(BotStates.waiting_for_answer)
async def check_answer(message: types.Message, state: FSMContext):
    if message.text in ["➕ So'z qo'shish", "📚 Mening so'zlarim", "🎮 Testni boshlash", "🧹 Tozalash"]:
        await message.answer("⚠ Oldin joriy testni yakunlang!")
        return

    user_answer = message.text.strip()
    
    data = await state.get_data()
    words_list = data.get('quiz_list', [])
    idx = data['current_index']
    correct_count = data['correct_answers']
    history = data.get('history', [])
    
    current_word_data = words_list[idx]
    correct_word = current_word_data['word']
    
    is_correct = user_answer.lower() == correct_word.lower()
    
    if is_correct:
        await message.answer("👍 Qabul qilindi.")
        correct_count += 1
    else:
        await message.answer("👎 Qabul qilindi.")
        
    history.append({
        "word": correct_word,
        "definition": current_word_data['definition'],
        "translation": current_word_data['translation'],
        "user_answer": user_answer,
        "is_correct": is_correct
    })
    
    idx += 1
    await state.update_data(current_index=idx, correct_answers=correct_count, history=history)
    await send_quiz_question(message, state)

# --- CLEAR ---
@dp.message(lambda message: message.text == "🧹 Tozalash")
@dp.message(Command("clear"))
async def clear_words(message: types.Message):
    user_id = message.from_user.id
    user_data[user_id] = []
    await message.answer("🧹 Ro'yxatingiz tozalandi.", reply_markup=get_main_keyboard())

# ==============================================================
# 3. LOYIHANI ASINXRON ISHGA TUSHIRISH
# ==============================================================
async def main():
    # Render'da uyg'oq turishi uchun Flask'ni qatlam sifatida yurgizamiz
    keep_alive()
    print("Bot Render serverida 24/7 rejimda muvaffaqiyatli ishga tushdi...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
