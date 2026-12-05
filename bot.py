import os
import sqlite3
from flask import Flask
from threading import Thread
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes

TOKEN = "9056599893:AAEDC3lHl7VnrtsDWzDuhgBNCb43WtXmoFg"

# Apne channels ke exact usernames yahan rakhein (aur bot inme Admin hona chahiye)
CHANNELS = [
    "@toDesteoyff", 
    "@toDesteoyfff", 
    "@A18GwTZJDzw2Nzhl"
]

web_app = Flask(__name__)

@web_app.route('/')
def home():
    return "Bot is running 24/7!"

def run_web():
    port = int(os.environ.get("PORT", 10000))
    web_app.run(host="0.0.0.0", port=port)

def init_db():
    conn = sqlite3.connect("referral_bot.db")
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            balance INTEGER DEFAULT 0,
            referrals INTEGER DEFAULT 0
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS pending_refs (
            user_id INTEGER PRIMARY KEY,
            referrer_id INTEGER
        )
    """)
    conn.commit()
    conn.close()

init_db()

async def check_subscriptions(user_id, context):
    # Agar channels list khali hai toh bypass ho jayega, warna check karega
    if not CHANNELS:
        return True
        
    for channel in CHANNELS:
        try:
            member = await context.bot.get_chat_member(chat_id=channel, user_id=user_id)
            if member.status not in ["member", "creator", "administrator"]:
                return False
        except Exception as e:
            print(f"Error checking channel {channel}: {e}")
            # Agar bot admin nahi hai ya koi error aayi, toh safety ke liye False return karega taaki user join kare
            return False
    return True

def get_main_keyboard():
    keyboard = [
        [KeyboardButton("Balance"), KeyboardButton("Refer Earn")],
        [KeyboardButton("Bonus"), KeyboardButton("Withdraw")],
        [KeyboardButton("Link UPI")]
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    username = update.effective_user.username or "Unknown"
    args = context.args

    conn = sqlite3.connect("referral_bot.db")
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
    is_registered = cursor.fetchone()

    if not is_registered and args and args[0].isdigit():
        referrer_id = int(args[0])
        if referrer_id != user_id:
            cursor.execute("INSERT OR REPLACE INTO pending_refs (user_id, referrer_id) VALUES (?, ?)", (user_id, referrer_id))
            conn.commit()

    conn.close()

    # Yahan check hoga ki user ne channel join kiya hai ya nahi
    is_joined = await check_subscriptions(user_id, context)

    if not is_joined:
        keyboard = [
            [InlineKeyboardButton("Join Channel 1", url="https://t.me/toDesteoyff")],
            [InlineKeyboardButton("Join Channel 2", url="https://t.me/toDesteoyfff")],
            [InlineKeyboardButton("Join Channel 3", url="https://t.me/A18GwTZJDzw2Nzhl")],
            [InlineKeyboardButton("✅ Verify & Claim", callback_data="verify_join")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(
            "👋 **Hey There User Welcome To Bot !**\n\n"
            "🛑 **Must Join All Channels To Use Our Bot**\n"
            "💣 **After Joining Click ✅ Verify & Claim**",
            reply_markup=reply_markup,
            parse_mode="Markdown"
        )
        return

    # Agar join kiya hua hai tabhi menu dikhega
    await register_user_and_process_referral(user_id, username, context)
    await show_welcome_menu(update)

async def register_user_and_process_referral(user_id, username, context):
    conn = sqlite3.connect("referral_bot.db")
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
    user = cursor.fetchone()

    if not user:
        cursor.execute("INSERT INTO users (user_id, username, balance, referrals) VALUES (?, ?, 0, 0)", (user_id, username))
        
        cursor.execute("SELECT referrer_id FROM pending_refs WHERE user_id = ?", (user_id,))
        pref = cursor.fetchone()

        if pref:
            referrer_id = pref[0]
            if referrer_id != user_id:
                cursor.execute("SELECT * FROM users WHERE user_id = ?", (referrer_id,))
                if cursor.fetchone():
                    cursor.execute("UPDATE users SET balance = balance + 2, referrals = referrals + 1 WHERE user_id = ?", (referrer_id,))
                    try:
                        await context.bot.send_message(
                            chat_id=referrer_id, 
                            text="🎉 **Badhai ho!** Aapke link se ek naye user ne join kiya hai. Aapko **+2 Points** mil gaye hain!"
                        )
                    except:
                        pass
        cursor.execute("DELETE FROM pending_refs WHERE user_id = ?", (user_id,))
        conn.commit()
    conn.close()

async def show_welcome_menu(update: Update):
    await update.message.reply_text(
        "✨ Aapka swagat hai! Niche diye gaye menu se koi option select karein:",
        reply_markup=get_main_keyboard()
    )

async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    if query.data == "verify_join":
        user_id = query.from_user.id
        username = query.from_user.username or "Unknown"
        
        # Dubara check karega ki user ne join kiya ya nahi
        is_joined = await check_subscriptions(user_id, context)
        
        if is_joined:
            await register_user_and_process_referral(user_id, username, context)
            await query.edit_message_text("✅ **Verification Successful!** Ab aap bot use kar sakte hain.")
            await context.bot.send_message(
                chat_id=user_id,
                text="👇 Main menu niche hai:",
                reply_markup=get_main_keyboard()
            )
        else:
            await query.answer("❌ Aapne abhi tak saare channels join nahi kiye hain! Pehle join karein.", show_alert=True)

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    user_id = update.effective_user.id

    # Security check: Menu buttons click karne par bhi verify hone chahiye
    is_joined = await check_subscriptions(user_id, context)
    if not is_joined:
        await update.message.reply_text("🛑 Pehle aapko diye gaye channels join karne honge! Phir bot use kar payenge.")
        return

    if text == "Balance":
        conn = sqlite3.connect("referral_bot.db")
        cursor = conn.cursor()
        cursor.execute("SELECT balance, referrals FROM users WHERE user_id = ?", (user_id,))
        row = cursor.fetchone()
        conn.close()

        bal = row[0] if row else 0
        refs = row[1] if row else 0
        await update.message.reply_text(f"💰 **Aapka Balance:** `{bal}` Points\n👥 **Total Referrals:** `{refs}`", parse_mode="Markdown")

    elif text == "Refer Earn":
        bot_username = context.bot.username
        ref_link = f"https://t.me/{bot_username}?start={user_id}"
        await update.message.reply_text(
            f"🔗 **Aapka Referral Link:**\n{ref_link}\n\n"
            f"Har ek valid invite par aapko points milenge!"
        )

    elif text == "Bonus":
        await update.message.reply_text("🎁 Aapko daily bonus mil gaya hai!")

    elif text == "Withdraw":
        await update.message.reply_text("⚠️ Withdraw karne ke liye minimum 10 points hone chahiye.")

    elif text == "Link UPI":
        await update.message.reply_text("💳 Kripya apni UPI ID bhejein (jaise number@paytm):")

def main():
    t = Thread(target=run_web)
    t.start()

    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(button_callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    print("Referral Master Bot is running...")
    app.run_polling()

if __name__ == "__main__":
    main()
