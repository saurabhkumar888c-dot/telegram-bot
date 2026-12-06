import os
import sqlite3
from datetime import datetime, timedelta
from flask import Flask
from threading import Thread
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes

TOKEN = "8914329096:AAF0y5DXvQrg71wzNIkdSiJs5H0_RQgXVN0"

CHANNELS = [
    "@toDesteoyff", 
    "@toDesteoyfff", 
    "@A18GwTZJDzw2Nzhl",
    "@jointradezone",
    "@A18GwTZJDzw2Nzhll"
]

# Flask app taaki Render service active rahe aur sleep na ho
web_app = Flask(__name__)

@web_app.route('/')
def home():
    return "Bot is active and running 24/7!"

def run_web():
    port = int(os.environ.get("PORT", 10000))
    web_app.run(host="0.0.0.0", port=port)

def get_db():
    conn = sqlite3.connect("referral_bot.db", timeout=10, check_same_thread=False)
    return conn

def init_db():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            balance REAL DEFAULT 0,
            referrals INTEGER DEFAULT 0,
            upi_id TEXT,
            last_bonus TEXT
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS pending_refs (
            user_id INTEGER PRIMARY KEY,
            referrer_id INTEGER
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS claimed_codes (
            user_id INTEGER,
            code TEXT,
            PRIMARY KEY (user_id, code)
        )
    """)
    conn.commit()
    conn.close()

init_db()

VALID_GIFT_CODES = {
    "GIFT5": "Active",
    "NEWUSER5": "Active",
    "BONUS5": "Active",
    "PROMO5": "Active",
    "EXTRA5": "Active"
}

async def check_subscriptions(user_id, context):
    for channel in CHANNELS:
        try:
            member = await context.bot.get_chat_member(chat_id=channel, user_id=user_id)
            if member.status not in ["member", "creator", "administrator"]:
                return False
        except Exception as e:
            print(f"Error checking channel {channel}: {e}")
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
    context.user_data.clear()
    user_id = update.effective_user.id
    args = context.args

    if args and args[0].isdigit():
        referrer_id = int(args[0])
        if referrer_id != user_id:
            conn = get_db()
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
            already_exists = cursor.fetchone()
            if not already_exists:
                cursor.execute("INSERT OR REPLACE INTO pending_refs (user_id, referrer_id) VALUES (?, ?)", (user_id, referrer_id))
                conn.commit()
            conn.close()

    keyboard = [
        [InlineKeyboardButton("Channel 1", url="https://t.me/toDesteoyff"), InlineKeyboardButton("Channel 2", url="https://t.me/toDesteoyfff")],
        [InlineKeyboardButton("Channel 3", url="https://t.me/A18GwTZJDzw2Nzhl"), InlineKeyboardButton("Trade Zone", url="https://t.me/jointradezone")],
        [InlineKeyboardButton("Channel 5", url="https://t.me/A18GwTZJDzw2Nzhll")],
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

async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    user_id = query.from_user.id
    username = query.from_user.username or "Unknown"

    if data == "verify_join":
        is_joined = await check_subscriptions(user_id, context)
        
        if is_joined:
            conn = get_db()
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
            user = cursor.fetchone()

            if not user:
                cursor.execute("INSERT INTO users (user_id, username, balance, referrals) VALUES (?, ?, 0, 0)", (user_id, username))
                
                cursor.execute("SELECT referrer_id FROM pending_refs WHERE user_id = ?", (user_id,))
                pref = cursor.fetchone()

                if pref:
                    referrer_id = pref[0]
                    cursor.execute("SELECT * FROM users WHERE user_id = ?", (referrer_id,))
                    if cursor.fetchone():
                        cursor.execute("UPDATE users SET balance = balance + 5, referrals = referrals + 1 WHERE user_id = ?", (referrer_id,))
                        try:
                            await context.bot.send_message(chat_id=referrer_id, text="🎉 Aapke link se ek naye user ne join kiya! +₹5 Refer Bonus mil gaya.")
                        except:
                            pass
                cursor.execute("DELETE FROM pending_refs WHERE user_id = ?", (user_id,))
                conn.commit()
            conn.close()

            await query.edit_message_text("✅ **Verification Successful!** Ab aap bot use kar sakte hain.")
            await context.bot.send_message(
                chat_id=user_id,
                text="👇 Main menu niche hai:",
                reply_markup=get_main_keyboard()
            )
        else:
            await query.answer("❌ Aapne abhi tak saare channels join nahi kiye hain! Pehle join karein.", show_alert=True)

    elif data == "my_invites":
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT referrals, balance FROM users WHERE user_id = ?", (user_id,))
        row = cursor.fetchone()
        conn.close()
        refs = row[0] if row else 0
        bal = row[1] if row else 0
        await query.message.reply_text(f"👥 **Aapke Total Invites (Referrals):** `{refs}` users\n💰 **Earned Balance:** `₹{bal}`", parse_mode="Markdown")

    elif data == "leaderboard":
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT username, referrals FROM users ORDER BY referrals DESC LIMIT 5")
        top_users = cursor.fetchall()
        conn.close()

        text = "🏆 **Top 5 Referrers Leaderboard** 🏆\n\n"
        for i, (uname, refs) in enumerate(top_users, 1):
            text += f"{i}. @{uname} — 👥 {refs} Referrals\n"
        if not top_users:
            text += "Abhi koi data nahi hai!"
        await query.message.reply_text(text, parse_mode="Markdown")

    elif data == "daily_bonus":
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT last_bonus FROM users WHERE user_id = ?", (user_id,))
        row = cursor.fetchone()
        
        now = datetime.now()
        can_claim = True
        if row and row[0]:
            last_time = datetime.fromisoformat(row[0])
            if now - last_time < timedelta(hours=24):
                can_claim = False

        if not can_claim:
            conn.close()
            await query.message.reply_text("⏳ Aapne aaj ka Daily Bonus pehle hi claim kar liya hai! 24 ghante baad dubara try karein.")
        else:
            bonus_amount = 5
            cursor.execute("UPDATE users SET balance = balance + ?, last_bonus = ? WHERE user_id = ?", (bonus_amount, now.isoformat(), user_id))
            conn.commit()
            conn.close()
            await query.message.reply_text(f"🎉 Badhai ho! Aapko Daily Bonus mein **₹{bonus_amount}** mil gaye hain!")

    elif data == "gift_code":
        context.user_data.clear()
        context.user_data['waiting_for_gift'] = True
        await query.message.reply_text("🎟️ Kripya apna **Gift Code** chat mein bhejein:")

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    user_id = update.effective_user.id

    if text in ["Balance", "Refer Earn", "Bonus", "Withdraw", "Link UPI"]:
        context.user_data.clear()

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
    user = cursor.fetchone()
    
    if not user:
        conn.close()
        await update.message.reply_text("🛑 Pehle aapko /start dabakar channels join karke verify karna hoga!")
        return

    if context.user_data.get('waiting_for_upi'):
        cursor.execute("UPDATE users SET upi_id = ? WHERE user_id = ?", (text, user_id))
        conn.commit()
        conn.close()
        context.user_data.clear()
        await update.message.reply_text(f"✅ **Aapki UPI ID successfully save ho gayi hai:** `{text}`", parse_mode="Markdown")
        return

    if context.user_data.get('waiting_for_withdrawal'):
        context.user_data.clear()
        try:
            req_amount = float(text.strip())
            bal = user[2]
            upi = user[4]

            if not upi:
                conn.close()
                await update.message.reply_text("⚠️ Pehle 'Link UPI' button par click karke apni UPI ID save karein!")
                return

            if bal < 50:
                conn.close()
                await update.message.reply_text("⚠️ You need minimum 50 in balance to withdraw")
            elif req_amount > bal:
                conn.close()
                await update.message.reply_text("❌ Aapke account mein itna balance nahi hai!")
            else:
                cursor.execute("UPDATE users SET balance = balance - ? WHERE user_id = ?", (req_amount, user_id))
                conn.commit()
                conn.close()

                await update.message.reply_text(
                    "🎉 **Boom! Your Withdrawal Is Successfully Submitted!**\n\n"
                    "⏳ **Now Just Chill While The Admin Gives The Green Light!**",
                    parse_mode="Markdown"
                )
        except ValueError:
            conn.close()
            await update.message.reply_text("❌ Kripya sahi number bhejein (jaise 50):")
        return

    if context.user_data.get('waiting_for_gift'):
        code = text.strip().upper()
        context.user_data.clear()

        if code in VALID_GIFT_CODES:
            cursor.execute("SELECT * FROM claimed_codes WHERE user_id = ? AND code = ?", (user_id, code))
            already_claimed = cursor.fetchone()

            if already_claimed:
                conn.close()
                await update.message.reply_text("❌ Aap is Gift Code ko pehle hi use kar chuke hain!")
            else:
                gift_amount = 5
                cursor.execute("INSERT INTO claimed_codes (user_id, code) VALUES (?, ?)", (user_id, code))
                cursor.execute("UPDATE users SET balance = balance + ? WHERE user_id = ?", (gift_amount, user_id))
                conn.commit()
                conn.close()
                await update.message.reply_text(f"🎁 **Gift Code Successfully Claimed!** Aapko **₹{gift_amount}** mil gaye hain.")
        else:
            conn.close()
            await update.message.reply_text("❌ Yeh Gift Code galat ya expired hai!")
        return

    conn.close()

    if text == "Balance":
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT balance, upi_id FROM users WHERE user_id = ?", (user_id,))
        row = cursor.fetchone()
        conn.close()

        bal = row[0] if row else 0
        upi = row[1] if row and row[1] else "Not Linked"
        await update.message.reply_text(f"💰 **Balance:** `₹{bal}.00`\n💳 **Saved UPI:** `{upi}`\n\nUse 'Withdraw' button to withdraw your balance to upi", parse_mode="Markdown", reply_markup=get_main_keyboard())

    elif text == "Refer Earn":
        ref_link = f"https://t.me/Instant8PayBot?start={user_id}"
        
        keyboard = [
            [InlineKeyboardButton("✨ My Invites", callback_data="my_invites"), InlineKeyboardButton("🏆 Leaderboard", callback_data="leaderboard")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        await update.message.reply_text(
            f"💰 **Per Refer Rs.5 Upi Cash**\n\n"
            f"👤 **Your Refferal Link:** {ref_link}\n\n"
            f"Share With Your Friend's & Family And Earn Refer Bonus Easily ✨💸",
            reply_markup=reply_markup,
            parse_mode="Markdown"
        )

    elif text == "Bonus":
        keyboard = [
            [InlineKeyboardButton("💡 Daily Bonus", callback_data="daily_bonus"), InlineKeyboardButton("🎁 Gift Code", callback_data="gift_code")]
        ]
        reply_nested_markup = InlineKeyboardMarkup(keyboard)
        await update.message.reply_text("✨ **Choose One:**", reply_markup=reply_nested_markup, parse_mode="Markdown")

    elif text == "Withdraw":
        context.user_data['waiting_for_withdrawal'] = True
        await update.message.reply_text("💲 **Send Total Amount To Withdraw**", parse_mode="Markdown")

    elif text == "Link UPI":
        context.user_data['waiting_for_upi'] = True
        await update.message.reply_text("💳 Kripya apni permanent **UPI ID** bhejein (jaise number@paytm):")

def main():
    # Flask server ko background thread mein chalu rakhna taaki Render server active rahe
    server_thread = Thread(target=run_web, daemon=True)
    server_thread.start()

    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(button_callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    print("Bot is running 24/7 with background keep-alive web server...")
    app.run_polling(drop_pending_updates=True)

if __name__ == "__main__":
    main()
