import os
import logging
import sys
import atexit
import random
import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, 
    CommandHandler, 
    MessageHandler, 
    filters,
    CallbackQueryHandler,
    ConversationHandler
)
from dotenv import load_dotenv
import random

# Load environment variables
load_dotenv()

# Enable logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Conversation states
GENRE, PACE, MOOD = range(3)

# User data storage
USER_DATA_FILE = 'user_data.json'

# Initialize user data storage
def load_user_data() -> Dict[str, dict]:
    try:
        with open(USER_DATA_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}

def save_user_data(data: Dict[str, dict]):
    with open(USER_DATA_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

# Sample book database with more books
BOOKS_DATABASE = {
    'fantasy': [
        {"title": "Alpomish", "author": "Xalq ertagi", "description": "O'zbek xalq dostonidagi qahramonlik ertagi"},
        {"title": "Tushda ko'rilgan umr", "author": "O'tkir Hoshimov", "description": "Hayotiy mavzulardagi qiziqarli hikoyalar"},
        {"title": "Yulduzli tunlar", "author": "Tog'ay Murod", "description": "Sevgi va sadoqat haqida ajoyib roman"},
    ],
    'drama': [
        {"title": "O'tkan kunlar", "author": "Abdulla Qodiriy", "description": "O'zbek adabiyotining eng yirik asarlaridan biri"},
        {"title": "Mehrobdan chayon", "author": "Abdulla Qodiriy", "description": "Insoniyatning abadiy qadriyatlari haqida"},
        {"title": "Kelinlar qo'zg'oloni", "author": "Oybek", "description": "Ijtimoiy adolat va ayollar huquqlari haqida"},
    ],
    'tarix': [
        {"title": "Boburnoma", "author": "Zahiriddin Muhammad Bobur", "description": "Buyuk sarkarda va shoirning xotiralari"},
        {"title": "O'zbek xonliklari tarixi", "author": "Ahmad Donish", "description": "O'zbek xonliklari tarixiga oid qimmatli manba"},
        {"title": "Temuriylar davri", "author": "Xondamir", "description": "Amir Temur va Temuriylar davri haqida"},
    ],
    'boshqa': [
        {"title": "Daftar hoshiyasidagi bitiklar", "author": "O'tkir Hoshimov", "description": "Hayotiy hikmatlar va kuzatuvlar", "pages": 320},
        {"title": "Ikki eshik orasi", "author": "Tog'ay Murod", "description": "Hayotiy mavzulardagi qiziqarli hikoyalar", "pages": 280},
        {"title": "Sariq devni minib", "author": "Xudoyberdi To'xtaboyev", "description": "Bolalik xotiralari va hayotiy hikmatlar", "pages": 250},
        {"title": "O'zbek tili grammatikasi", "author": "Abdulla Avloniy", "description": "O'zbek tilining to'liq grammatik qo'llanmasi", "pages": 400},
        {"title": "Matematika diqqat markazi", "author": "Alisher Navoiy", "description": "Matematik fikrlashni rivojlantirish uchun qo'llanma", "pages": 380}
    ]
}

# Top 5 bestsellers
TOP_BOOKS = [
    {"title": "O'tkan kunlar", "author": "Abdulla Qodiriy", "genre": "drama"},
    {"title": "Alpomish", "author": "Xalq ertagi", "genre": "fantasy"},
    {"title": "Boburnoma", "author": "Zahiriddin Muhammad Bobur", "genre": "tarix"},
    {"title": "Daftar hoshiyasidagi bitiklar", "author": "O'tkir Hoshimov", "genre": "boshqa"},
    {"title": "Mehrobdan chayon", "author": "Abdulla Qodiriy", "genre": "drama"}
]

# Helper functions
def get_user_data(user_id: int) -> dict:
    """Get user data or create new if not exists."""
    data = load_user_data()
    user_id_str = str(user_id)
    if user_id_str not in data:
        data[user_id_str] = {
            'reading_goal': 0,
            'books_read': 0,
            'pages_read': 0,
            'reading_speed': 0,
            'favorite_genre': '',
            'reading_history': []
        }
        save_user_data(data)
    return data[user_id_str]

def update_user_data(user_id: int, updates: dict):
    """Update user data with new values."""
    data = load_user_data()
    user_id_str = str(user_id)
    if user_id_str not in data:
        data[user_id_str] = {}
    data[user_id_str].update(updates)
    save_user_data(data)

def get_book_info(book_title: str) -> Optional[dict]:
    """Find book by title across all genres."""
    for genre, books in BOOKS_DATABASE.items():
        for book in books:
            if book['title'].lower() == book_title.lower():
                return {**book, 'genre': genre}
    return None

# Command handlers
async def start(update: Update, context):
    """Send a message when the command /start is issued."""
    user = update.effective_user
    user_data = get_user_data(user.id)
    
    welcome_text = (
        f"Salom {user.first_name}! 👋\n\n"
        "📚 *Kitob Tanlovi* botiga xush kelibsiz!\n\n"
        "Men sizga qiziqishlaringizga mos kitoblar tavsiya qilishda yordam beraman.\n\n"
        "Quyidagi menyudan kerakli bo'limni tanlang yoki /yordam buyrug'i orqali barcha imkoniyatlar bilan tanishib chiqing."
    )
    
    keyboard = [
        [InlineKeyboardButton("📖 Kitob tavsiya qiling", callback_data='start_recommendation')],
        [InlineKeyboardButton("🎲 Tasodifiy kitob", callback_data='random_book')],
        [InlineKeyboardButton("🏆 Top kitoblar", callback_data='top_books')],
        [InlineKeyboardButton("🔍 Kitob qidirish", callback_data='search_book')],
        [InlineKeyboardButton("📊 Mening statistikam", callback_data='stats')],
        [InlineKeyboardButton("❓ Yordam", callback_data='help')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(welcome_text, reply_markup=reply_markup, parse_mode='Markdown')
    return ConversationHandler.END

async def help_command(update: Update, context):
    """Send a message when the command /help is issued."""
    help_text = (
        "🤖 *Kitob Tanlovi Boti Yordam*\n\n"
        "Ushbu bot sizga qiziqishlaringizga mos kitoblar tavsiya qiladi.\n\n"
        "*Asosiy buyruqlar:*\n"
        "/start - Botni ishga tushirish\n"
        "/tavsiya - Kitob tavsiya qilishni boshlash\n"
        "/top - Eng ko'p o'qilgan kitoblar ro'yxati\n"
        "🔍 /qidir - Kitob qidirish\n"
        "📊 /statistika - O'qish statistikangiz\n"
        "🎯 /muddat - O'qish maqsadingizni belgilang\n"
        "❓ /yordam - Yordam ko'rsatish"
        "\n\nBotdan to'liq foydalanish uchun shunchaki /tavsiya buyrug'ini bosing "
        "yoki pastdagi menyudan kerakli bo'limni tanlang."
    )
    
    keyboard = [
        [InlineKeyboardButton("📖 Kitob tavsiya qiling", callback_data='start_recommendation')],
        [InlineKeyboardButton("🏆 Top kitoblar", callback_data='top_books')],
        [InlineKeyboardButton("🔍 Kitob qidirish", callback_data='search_book')],
        [InlineKeyboardButton("📊 Statistika", callback_data='stats')],
        [InlineKeyboardButton("🎯 O'qish maqsadi", callback_data='reading_goal')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(help_text, reply_markup=reply_markup, parse_mode='Markdown')

async def start_recommendation(update: Update, context):
    """Start the recommendation process."""
    query = update.callback_query
    if query:
        await query.answer()
        await query.edit_message_text(
            "Qaysi janrdagi kitoblar sizga qiziqarli bo'ladi?",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("Fantastika", callback_data='genre_fantasy')],
                [InlineKeyboardButton("Drama", callback_data='genre_drama')],
                [InlineKeyboardButton("Tarix", callback_data='genre_history')],
                [InlineKeyboardButton("Boshqa", callback_data='genre_other')],
            ])
        )
    else:
        await update.message.reply_text(
            "Qaysi janrdagi kitoblar sizga qiziqarli bo'ladi?",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("Fantastika", callback_data='genre_fantasy')],
                [InlineKeyboardButton("Drama", callback_data='genre_drama')],
                [InlineKeyboardButton("Tarix", callback_data='genre_history')],
                [InlineKeyboardButton("Boshqa", callback_data='genre_other')],
            ])
        )
    return GENRE

async def choose_genre(update: Update, context):
    """Handle genre selection."""
    query = update.callback_query
    await query.answer()
    genre = query.data.split('_')[1]
    context.user_data['genre'] = genre
    
    await query.edit_message_text(
        "Qanday tezlikda o'qiysiz?",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("Tez o'qiyman", callback_data='pace_fast')],
            [InlineKeyboardButton("O'rtacha", callback_data='pace_medium')],
            [InlineKeyboardButton("Sekin o'qiyman", callback_data='pace_slow')],
        ])
    )
    return PACE

async def choose_pace(update: Update, context):
    """Handle reading pace selection."""
    query = update.callback_query
    await query.answer()
    pace = query.data.split('_')[1]
    context.user_data['pace'] = pace
    
    await query.edit_message_text(
        "Hozirgi kayfiyatingiz qanday?",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("😊 Xursandman", callback_data='mood_happy')],
            [InlineKeyboardButton("😌 Hozircha yaxshi", callback_data='mood_neutral')],
            [InlineKeyboardButton("😔 Tushkun", callback_data='mood_sad')],
        ])
    )
    return MOOD

async def recommend_book(update: Update, context):
    """Generate and show book recommendation."""
    query = update.callback_query
    await query.answer()
    mood = query.data.split('_')[1]
    context.user_data['mood'] = mood
    
    # Get user preferences
    genre = context.user_data.get('genre', 'fantasy')
    if genre == 'history':
        genre_key = 'tarix'
    elif genre == 'other':
        genre_key = 'boshqa'
    else:
        genre_key = genre
    
    # Get a random book from the selected genre
    if genre_key in BOOKS_DATABASE and BOOKS_DATABASE[genre_key]:
        book = random.choice(BOOKS_DATABASE[genre_key])
        recommendation = (
            f"📚 *Tavsiya etilgan kitob:*\n\n"
            f"*Nomi:* {book['title']}\n"
            f"*Muallif:* {book['author']}\n"
            f"*Tavsifi:* {book['description']}\n\n"
            f"Ushbu kitob siz tanlagan janr va kayfiyatingizga mos keladi deb o'ylaymiz! 😊\n\n"
            f"Yana kitob tavsiyasi kerak bo'lsa, /tavsiya buyrug'ini bosing."
        )
        await query.edit_message_text(recommendation, parse_mode='Markdown')
    else:
        await query.edit_message_text(
            "Kechirasiz, hozircha siz tanlagan janrda kitob topa olmadik. "
            "Iltimos, keyinroq yana urinib ko'ring yoki boshqa janrni tanlang.\n\n"
            "Qaytadan boshlash uchun /tavsiya buyrug'ini bosing."
        )
    
    return ConversationHandler.END

async def cancel(update: Update, context):
    """Cancel the conversation."""
    await update.message.reply_text(
        "Kitob tanlash bekor qilindi. Iltimos, qaytadan urinib ko'ring!",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Boshqa kitob tavsiya qiling", callback_data='start_recommendation')]])
    )
    return ConversationHandler.END

async def main():
    """Start the bot."""
    import asyncio
    import time
    
    max_retries = 3
    retry_delay = 5  # seconds
    
    for attempt in range(max_retries):
        try:
            print(f"\n=== Bot is starting (Attempt {attempt + 1}/{max_retries}) ===")
            
            # Get the token from environment variables
            token = os.getenv('TELEGRAM_BOT_TOKEN')
            if not token:
                print("❌ Error: Telegram bot token not found in environment variables!")
                return
                
            print(f"🔑 Using token: {token[:10]}...")  # Print first 10 chars of token for verification
            
            # Create the application with the token and increased timeout
            print("🔄 Creating bot application...")
            application = (
                Application.builder()
                .token(token)
                .connect_timeout(30.0)  # Increase connection timeout
                .read_timeout(30.0)     # Increase read timeout
                .build()
            )

            # Add conversation handler with the states
            print("⚙️ Setting up conversation handler...")
            conv_handler = ConversationHandler(
                entry_points=[
                    CommandHandler('tavsiya', start_recommendation),
                    CallbackQueryHandler(start_recommendation, pattern='^start_recommendation$')
                ],
                states={
                    GENRE: [CallbackQueryHandler(choose_genre, pattern='^genre_')],
                    PACE: [CallbackQueryHandler(choose_pace, pattern='^pace_')],
                    MOOD: [CallbackQueryHandler(recommend_book, pattern='^mood_')],
                },
                fallbacks=[CommandHandler('cancel', cancel)],
                per_message=False  # Changed to False to avoid the warning
            )

            # Add handlers
            print("🔌 Adding command handlers...")
            application.add_handler(CommandHandler("start", start))
            application.add_handler(CommandHandler("help", help_command))
            application.add_handler(conv_handler)

            # Start the Bot
            print("🚀 Bot is starting...")
            print("✅ Bot is running! Search for it on Telegram and send /start")
            print("🛑 Press Ctrl+C to stop the bot")
            
            # Run the bot with error handling
            await application.initialize()
            await application.start()
            await application.updater.start_polling(drop_pending_updates=True)
            
            # Keep the bot running
            while True:
                await asyncio.sleep(3600)  # Sleep for 1 hour
                
        except Exception as e:
            error_msg = str(e).replace(token, 'TOKEN_REDACTED')  # Don't show full token in errors
            print(f"\n❌ Error: {error_msg}")
            
            if attempt < max_retries - 1:
                print(f"🔄 Retrying in {retry_delay} seconds... (Attempt {attempt + 2}/{max_retries})")
                time.sleep(retry_delay)
                retry_delay *= 2  # Exponential backoff
            else:
                print("\n❌ Max retries reached. Please check your internet connection and try again later.")
                print("   If the problem persists, the Telegram API might be temporarily unavailable.")
                break
                
        except KeyboardInterrupt:
            print("\n🛑 Bot stopped by user")
            break
            
        finally:
            try:
                if 'application' in locals():
                    await application.stop()
                    await application.shutdown()
            except Exception as e:
                print(f"Error during shutdown: {e}")

def check_running():
    """Check if another instance is already running."""
    pid_file = Path('bot.pid')
    
    if pid_file.exists():
        try:
            with open(pid_file, 'r') as f:
                pid = int(f.read().strip())
                # Check if the process is still running
                if (Path('/proc') / str(pid)).exists():
                    print(f"❌ Another instance is already running with PID {pid}.")
                    print("   Please stop it first or delete the bot.pid file if the bot crashed.")
                    return False
        except (ValueError, ProcessLookupError):
            pass
    
    # Write current PID to file
    with open(pid_file, 'w') as f:
        f.write(str(os.getpid()))
    
    # Remove PID file on exit
    atexit.register(lambda: pid_file.unlink(missing_ok=True))
    return True

# New command handlers
async def top_books(update: Update, context):
    """Show top 5 best selling books."""
    books_list = "📊 *Eng mashhur 5 ta kitob*:\n\n"
    for i, book in enumerate(TOP_BOOKS, 1):
        books_list += f"{i}. *{book['title']}* - {book['author']} ({book['genre']})\n"
    
    keyboard = [
        [InlineKeyboardButton("📖 Batafsil ko'rish", callback_data='view_book_0')],
        [InlineKeyboardButton("🏠 Bosh menyu", callback_data='main_menu')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(books_list, reply_markup=reply_markup, parse_mode='Markdown')

async def random_book(update: Update, context):
    """Recommend a random book."""
    genre = random.choice(list(BOOKS_DATABASE.keys()))
    book = random.choice(BOOKS_DATABASE[genre])
    
    response = (
        f"📚 *Tasodifiy kitob tavsiyasi*\n\n"
        f"📖 *{book['title']}*\n"
        f"✍️ {book['author']}\n"
        f"📝 {book['description']}\n\n"
        f"📚 Janr: {genre.capitalize()}"
    )
    
    keyboard = [
        [InlineKeyboardButton("🔄 Boshqa kitob", callback_data='random_book')],
        [InlineKeyboardButton("🏠 Bosh menyu", callback_data='main_menu')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    if update.callback_query:
        await update.callback_query.message.edit_text(response, reply_markup=reply_markup, parse_mode='Markdown')
    else:
        await update.message.reply_text(response, reply_markup=reply_markup, parse_mode='Markdown')

async def reading_stats(update: Update, context):
    """Show user's reading statistics."""
    user_id = update.effective_user.id
    user_data = get_user_data(user_id)
    
    stats = (
        f"📊 *Sizning o'qish statistikangiz*\n\n"
        f"📚 O'qilgan kitoblar: {user_data['books_read']} ta\n"
        f"📖 O'qilgan sahifalar: {user_data['pages_read']} bet\n"
        f"🎯 O'qish maqsadi: {user_data['reading_goal']} kitob\n"
        f"📅 O'rtacha o'qish tezligi: {user_data.get('reading_speed', 'Noma\'lum')} sahifa/kun\n\n"
        f"Eng ko'p o'qigan janringiz: {user_data.get('favorite_genre', 'Hali ma\'lumot yo\'q')}"
    )
    
    keyboard = [
        [InlineKeyboardButton("🎯 Maqsad belgilash", callback_data='set_goal')],
        [InlineKeyboardButton("🏠 Bosh menyu", callback_data='main_menu')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(stats, reply_markup=reply_markup, parse_mode='Markdown')

async def search_book(update: Update, context):
    """Start book search process."""
    await update.message.reply_text(
        "🔍 Qidirmoqchi bo'lgan kitob nomini yozing:\n"
        "(Masalan: O'tkan kunlar, Alpomish, ...)"
    )
    return 'SEARCHING'

async def handle_search(update: Update, context):
    """Handle book search query."""
    query = update.message.text
    found_books = []
    
    for genre, books in BOOKS_DATABASE.items():
        for book in books:
            if query.lower() in book['title'].lower():
                found_books.append((book, genre))
    
    if not found_books:
        await update.message.reply_text(
            "❌ Kechirasiz, siz qidirgan kitob topilmadi. Boshqa nom bilan qayta urinib ko'ring yoki "
            "boshqa kitob nomini yozing."
        )
        return 'SEARCHING'
    
    response = "🔍 *Qidiruv natijalari*:\n\n"
    for i, (book, genre) in enumerate(found_books, 1):
        response += f"{i}. *{book['title']}* - {book['author']} ({genre})\n"
    
    # Store found books in context for later reference
    context.user_data['search_results'] = found_books
    
    keyboard = []
    for i in range(0, len(found_books), 2):
        row = []
        for j in range(2):
            if i + j < len(found_books):
                row.append(InlineKeyboardButton(
                    f"📖 {i+j+1}", 
                    callback_data=f'view_search_{i+j}'
                ))
        if row:
            keyboard.append(row)
    
    keyboard.append([InlineKeyboardButton("🏠 Bosh menyu", callback_data='main_menu')])
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(response, reply_markup=reply_markup, parse_mode='Markdown')
    return 'SEARCH_RESULTS'

async def view_book(update: Update, context):
    """Show detailed information about a book."""
    query = update.callback_query
    await query.answer()
    
    if 'search_results' in context.user_data:
        # Handle search results
        book_idx = int(query.data.split('_')[-1])
        book, genre = context.user_data['search_results'][book_idx]
        
        response = (
            f"📖 *{book['title']}*\n"
            f"✍️ {book['author']}\n"
            f"📚 Janr: {genre.capitalize()}\n"
            f"📝 {book['description']}\n"
            f"📄 Sahifalar: {book.get('pages', 'Noma\'lum')}\n\n"
            "Ushbu kitobni o'qiganmisiz?"
        )
        
        keyboard = [
            [
                InlineKeyboardButton("✅ Ha", callback_data=f'read_yes_{book_idx}'),
                InlineKeyboardButton("❌ Yo'q", callback_data=f'read_no_{book_idx}')
            ],
            [InlineKeyboardButton("🔙 Orqaga", callback_data='back_to_search')]
        ]
    else:
        # Handle top books
        book_idx = int(query.data.split('_')[-1])
        book = TOP_BOOKS[book_idx]
        
        response = (
            f"📖 *{book['title']}*\n"
            f"✍️ {book['author']}\n"
            f"📚 Janr: {book['genre'].capitalize()}\n"
            f"🏆 Eng ko'p sotilgan kitoblardan biri\n\n"
            "Ushbu kitobni o'qimoqchimisiz?"
        )
        
        keyboard = [
            [
                InlineKeyboardButton("✅ Ha", callback_data=f'read_yes_top_{book_idx}'),
                InlineKeyboardButton("❌ Yo'q", callback_data='main_menu')
            ]
        ]
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.edit_message_text(response, reply_markup=reply_markup, parse_mode='Markdown')
    return 'VIEWING_BOOK'

async def handle_book_read(update: Update, context):
    """Handle when user marks a book as read."""
    query = update.callback_query
    await query.answer()
    
    if 'search_results' in context.user_data:
        book_idx = int(query.data.split('_')[-1])
        book, genre = context.user_data['search_results'][book_idx]
        user_id = query.from_user.id
        user_data = get_user_data(user_id)
        
        # Update user statistics
        user_data['books_read'] = user_data.get('books_read', 0) + 1
        user_data['pages_read'] = user_data.get('pages_read', 0) + book.get('pages', 0)
        
        # Update favorite genre
        genre_count = user_data.get('genre_count', {})
        genre_count[genre] = genre_count.get(genre, 0) + 1
        user_data['favorite_genre'] = max(genre_count.items(), key=lambda x: x[1])[0]
        
        # Add to reading history
        user_data.setdefault('reading_history', []).append({
            'book': book['title'],
            'date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'genre': genre
        })
        
        update_user_data(user_id, user_data)
        
        response = (
            f"✅ *{book['title']}* kitobi sizning o'qigan kitoblaringiz ro'yxatiga qo'shildi!\n\n"
            f"📊 Jami o'qilgan kitoblar: {user_data['books_read']} ta\n"
            f"📖 Jami o'qilgan sahifalar: {user_data['pages_read']} bet"
        )
    else:
        response = "Rahmat! Yana qanday yordam bera olaman?"
    
    keyboard = [
        [InlineKeyboardButton("🏠 Bosh menyu", callback_data='main_menu')],
        [InlineKeyboardButton("📊 Statistika", callback_data='stats')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.edit_message_text(response, reply_markup=reply_markup, parse_mode='Markdown')
    return ConversationHandler.END

async def set_reading_goal(update: Update, context):
    """Set user's reading goal."""
    await update.message.reply_text(
        "🎯 O'qish maqsadingizni kiriting (kitoblar soni):\n"
        "(Masalan: 12 - yiliga 12 ta kitob o'qish maqsadi)"
    )
    return 'SETTING_GOAL'

async def handle_goal_setting(update: Update, context):
    """Handle setting reading goal."""
    try:
        goal = int(update.message.text)
        if goal <= 0:
            raise ValueError("Musbat son kiriting")
            
        user_id = update.effective_user.id
        update_user_data(user_id, {'reading_goal': goal})
        
        await update.message.reply_text(
            f"✅ O'qish maqsadingiz {goal} kitobga o'rnatildi!\n"
            f"Sizga omad tilaymiz! 💪"
        )
        return ConversationHandler.END
    except ValueError:
        await update.message.reply_text(
            "❌ Iltimos, to'g'ri son kiriting. Masalan: 12"
        )
        return 'SETTING_GOAL'

async def main_menu(update: Update, context):
    """Return to main menu."""
    query = update.callback_query
    await query.answer()
    
    keyboard = [
        [InlineKeyboardButton("📖 Kitob tavsiya qiling", callback_data='start_recommendation')],
        [InlineKeyboardButton("🎲 Tasodifiy kitob", callback_data='random_book')],
        [InlineKeyboardButton("🏆 Top kitoblar", callback_data='top_books')],
        [InlineKeyboardButton("🔍 Kitob qidirish", callback_data='search_book')],
        [InlineKeyboardButton("📊 Mening statistikam", callback_data='stats')],
        [InlineKeyboardButton("❓ Yordam", callback_data='help')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(
        "🏠 *Bosh menyu*\n\nKerakli bo'limni tanlang:",
        reply_markup=reply_markup,
        parse_mode='Markdown'
    )
    return ConversationHandler.END

# Add new handlers to the main function
if __name__ == '__main__':
    if not check_running():
        sys.exit(1)
        
    import asyncio
    
    # Create application
    application = Application.builder().token(os.getenv('TELEGRAM_BOT_TOKEN')).build()
    
    # Add conversation handler with the states
    conv_handler = ConversationHandler(
        entry_points=[
            CommandHandler('tavsiya', start_recommendation),
            CallbackQueryHandler(start_recommendation, pattern='^start_recommendation$'),
            CallbackQueryHandler(random_book, pattern='^random_book$'),
            CallbackQueryHandler(top_books, pattern='^top_books$'),
            CommandHandler('top', top_books),
            CommandHandler('random', random_book),
            CommandHandler('statistika', reading_stats),
            CommandHandler('muddat', set_reading_goal),
            CommandHandler('qidir', search_book),
            CommandHandler('yordam', help_command),
            CallbackQueryHandler(help_command, pattern='^help$'),
            CallbackQueryHandler(reading_stats, pattern='^stats$'),
            CallbackQueryHandler(set_reading_goal, pattern='^set_goal$'),
            CallbackQueryHandler(search_book, pattern='^search_book$'),
            CallbackQueryHandler(main_menu, pattern='^main_menu$'),
            CallbackQueryHandler(view_book, pattern='^view_'),
            CallbackQueryHandler(handle_book_read, pattern='^read_yes_'),
            CallbackQueryHandler(main_menu, pattern='^read_no_'),
            CallbackQueryHandler(main_menu, pattern='^back_to_search$')
        ],
        states={
            GENRE: [CallbackQueryHandler(choose_genre, pattern='^genre_')],
            PACE: [CallbackQueryHandler(choose_pace, pattern='^pace_')],
            MOOD: [CallbackQueryHandler(recommend_book, pattern='^mood_')],
            'SEARCHING': [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_search)],
            'SEARCH_RESULTS': [CallbackQueryHandler(view_book, pattern='^view_search_')],
            'VIEWING_BOOK': [
                CallbackQueryHandler(handle_book_read, pattern='^read_yes_'),
                CallbackQueryHandler(main_menu, pattern='^read_no_')
            ],
            'SETTING_GOAL': [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_goal_setting)]
        },
        fallbacks=[
            CommandHandler('cancel', cancel),
            CallbackQueryHandler(cancel, pattern='^cancel$')
        ],
        per_message=False
    )
    
    # Add handlers
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(conv_handler)
    
    # Run the bot
    try:
        print("🚀 Bot is starting...")
        application.run_polling()
    except KeyboardInterrupt:
        print("\n🛑 Bot stopped by user")
        sys.exit(0)
    except Exception as e:
        print(f"\n❌ Error: {str(e)}")
        sys.exit(1)