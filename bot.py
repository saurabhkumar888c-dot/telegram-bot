import os
import sqlite3
from flask import Flask
from threading import Thread
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes
from datetime import datetime

TOKEN = "9190170511:AAHgTpifPASNXBpNgWBJxXydUJpAOf4cgpk"

# Aapke teeno exact channels ke usernames
CHANNELS = ["@toDesteoyfff", "@toDesteoyff", "@A18GwTZJDzw2Nzhl"] 
GIVEAWAY_END_DATE = datetime(2026, 12, 10, 23, 59)

# Flask app taaki Render ka web service port khula rahe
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
    # Users table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            balance INTEGER DEFAULT 0,
            referrals INTEGER DEFAULT 0
        )
    """)
    # Temporary table for tracking pending referrals before joining channels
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
    for channel in CHANNELS:
        try:
            member = await context.bot.get_chat_member(chat_id=channel, user_id=user_id)
            if member.status not in ["member", "creator", "administrator"]:
                return False
        except Exception as e:
            print(f"Error checking channel {channel}: {e}")
            return False
    return True

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    username = update.effective_user.username or "Unknown"
    args = context.args

    print(f"[DEBUG] /start from {user_id}, args: {args}")

    conn = sqlite3.connect("referral_bot.db")
    cursor = conn.cursor()

    # Agar referral link se aaya hai aur user pehle se registered nahi hai
    cursor.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
    is_registered = cursor.fetchone()

    if not is_registered and args and args[0].isdigit():
        referrer_id = int(args[0])
        if referrer_id != user_id:
            # Save pending referral
            cursor.execute("INSERT OR REPLACE INTO pending_refs (user_id, referrer_id) VALUES (?, ?)", (user_id, referrer_id))
            conn.commit()
            print(f"[DEBUG] Saved pending referral: User {user_id} referred by {referrer_id}")

    conn.close()

    # Ab check karo ki channels join kiye hain ya nahi
    is_joined = await check_subscriptions(user_id, context)
    
    if not is_joined:
        keyboard = [
            [InlineKeyboardButton("📢 Channel 1 Join Karein", url="https://t.me/toDesteoyfff")],
            [InlineKeyboardButton("📢 Channel 2 Join Karein", url="https://t.me/toDesteoyff")],
            [InlineKeyboardButton("📢 Channel 3 Join Karein", url="https://t.me/A18GwTZJDzw2Nzhl")],
            [InlineKeyboardButton("✅ Verify Karein", callback_data="verify_join")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(
            "🛑 **STOP! IMPORTANT NOTICE!** 🛑\n\n"
            "Bot ko use karne ke liye pehle niche diye gaye **TEENO CHANNELS** ko join karna zaroori hai!\n\n"
            "Join karne ke baad **'✅ Verify Karein'** button par click karein.",
            reply_markup=reply_markup,
            parse_mode="Markdown"
        )
        return

    # Agar already joined hai aur registered nahi hai toh register karke points do
    await register_user_and_process_referral(user_id, username, context)

    bot_username = context.bot.username
    ref_link = f"https://t.me/{bot_username}?start={user_id}"

    giveaway_text = (
        f"🏆 🎁 **MAHAGIVEAWAY IS LIVE!** 🎁 🏆\n"
        f"-----------------------------------------\n"
        f"📢 **Attention Everyone!** Aaj se lekar **10 December** tak humare bot par sabse bada **Refer & Earn Giveaway** shuru ho gaya hai!\n\n"
        f"👥 **Kaise Jeetein?**\n"
        f"Bas apne doston ko apne unique link se refer karein aur **Top 10** mein jagah banayein!\n\n"
        f"💰 **Prizes Structure:**\n"
        f"🔹 1st: `₹100` cash + Rewards 🏆\n"
        f"🔹 2nd: `₹65` cash\n"
        f"🔹 3rd: `₹45` cash\n"
        f"🔹 4th to 10th: `₹20` cash (each)\n\n"
        f"🔗 **Aapka Referral Link:**\n"
        f"{ref_link}\n\n"
        f"📅 **Ending Date:** 10 December 2026\n"
        f"-----------------------------------------\n"
        f"💡 **Commands:**\n"
        f"• `/balance` - Apne points aur referrals check karne ke liye\n"
        f"• `/leaderboard` - Top referrers aur unki ranking dekhne ke liye"
    )

    await update.message.reply_text(giveaway_text, parse_mode="Markdown")

async def register_user_and_process_referral(user_id, username, context):
    conn = sqlite3.connect("referral_bot.db")
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
    user = cursor.fetchone()

    is_ongoing = datetime.now() < GIVEAWAY_END_DATE

    if not user:
        # Register new user
        cursor.execute("INSERT INTO users (user_id, username, balance, referrals) VALUES (?, ?, 0, 0)", (user_id, username))
        
        # Check if there's a pending referral for this user
        cursor.execute("SELECT referrer_id FROM pending_refs WHERE user_id = ?", (user_id,))
        pref = cursor.fetchone()

        if pref and is_ongoing:
            referrer_id = pref[0]
            if referrer_id != user_id:
                # Check if referrer exists in users table
                cursor.execute("SELECT * FROM users WHERE user_id = ?", (referrer_id,))
                if cursor.fetchone():
                    cursor.execute("UPDATE users SET balance = balance + 2, referrals = referrals + 1 WHERE user_id = ?", (referrer_id,))
                    print(f"[DEBUG] Success! Added 2 points to referrer {referrer_id} from user {user_id}")
                    try:
                        await context.bot.send_message(
                            chat_id=referrer_id, 
                            text="🎉 **Badhai ho!** Aapke link se ek naye user ne join kiya hai.\n"
                                 "Aapko **+2 Points** mil gaye hain!"
                        )
                    except Exception as e:
                        print(f"Error sending ref notification: {e}")

        # Clean up pending ref
        cursor.execute("DELETE FROM pending_refs WHERE user_id = ?", (user_id,))
        conn.commit()

    conn.close()

async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    if query.data == "verify_join":
        user_id = query.from_user.id
        username = query.from_user.username or "Unknown"
        is_joined = await check_subscriptions(user_id, context)
        
        if is_joined:
            # User verified successfully, now register and check pending referral
            await register_user_and_process_referral(user_id, username, context)

            bot_username = context.bot.username
            ref_link = f"https://t.me/{bot_username}?start={user_id}"

            success_text = (
                f"✅ **Verification Successful!** Aapne saare channels join kar liye hain.\n\n"
                f"🏆 🎁 **MAHAGIVEAWAY IS LIVE!** 🎁 🏆\n"
                f"🔗 **Aapka Referral Link:**\n{ref_link}\n\n"
                f"Ab `/balance` aur `/leaderboard` command use karke check kar sakte hain!"
            )
            await query.edit_message_text(success_text, parse_mode="Markdown")
        else:
            await query.answer("❌ Aapne abhi tak saare channels join nahi kiye hain!", show_alert=True)

async def balance(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id

    conn = sqlite3.connect("referral_bot.db")
    cursor = conn.cursor()
    cursor.execute("SELECT balance, referrals FROM users WHERE user_id = ?", (user_id,))
    row = cursor.fetchone()
    conn.close()

    if row:
        bal, refs = row
        await update.message.reply_text(
            f"💰 **Aapka Current Balance:** `{bal}` Points\n"
            f"👥 **Total Valid Referrals:** `{refs}` log\n\n"
            f"💡 Har valid referral par 2 points milte hain.",
            parse_mode="Markdown"
        )
    else:
        await update.message.reply_text("Pehle `/start` command bhejein.", parse_mode="Markdown")

async def leaderboard(update: Update, context: ContextTypes.DEFAULT_TYPE):
    conn = sqlite3.connect("referral_bot.db")
    cursor = conn.cursor()
    cursor.execute("SELECT user_id, username, referrals, balance FROM users ORDER BY referrals DESC LIMIT 10")
    top_users = cursor.fetchall()
    conn.close()

    if not top_users:
        await update.message.reply_text("Abhi tak leaderboard khali hai. Sabse pehle refer karna shuru karein!", parse_mode="Markdown")
        return

    text = "🏆 **LIVE Leaderboard: Top 10 Referrers** 🏆\n"
    text += f"📅 **Ends on:** 10th December\n"
    text += "-----------------------------------------\n"
    
    prizes = ["₹100", "₹65", "₹45", "₹20", "₹20", "₹20", "₹20", "₹20", "₹20", "₹20"]

    for index, (uid, uname, refs, bal) in enumerate(top_users):
        rank = index + 1
        username_display = f"@{uname}" if uname and uname != "Unknown" else f"`UID: {uid}`"
        
        emoji = "🥇" if rank == 1 else "🥈" if rank == 2 else "🥉" if rank == 3 else "🎖️"
        prize_display = (f"(Prize: **{prizes[rank-1]}**)" if rank <= 10 else "")
        
        text += f"{emoji} **#{rank}:** {username_display} — 👥 `{refs}` Refs ({bal} Pts) {prize_display}\n"

    text += "-----------------------------------------\n"
    text += f"💡 *Top 10* users ko hi cash prizes milenge! Apne doston ko refer karte rahein."
    
    await update.message.reply_text(text, parse_mode="Markdown")

def main():
    # Flask server ko alag thread mein chalayein taaki Render ka port requirement poora ho
    t = Thread(target=run_web)
    t.start()

    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("balance", balance))
    app.add_handler(CommandHandler("leaderboard", leaderboard))
    app.add_handler(CallbackQueryHandler(button_callback))

    print("Mahagiveaway Bot is running with smart referral tracking...")
    app.run_polling()

if __name__ == "__main__":
    main()
