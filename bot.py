import telebot
import sqlite3
from datetime import datetime, timedelta

# ==========================================
# 1. SETTINGS (REPLACE THESE WITH YOUR DATA)
# ==========================================
TOKEN = '9015361823:AAGpqbfVytJaR0-MkoKK5g7hnTJ3PebyiH8'
ADMIN_ID = 5414062577
GROUP_ID = -1003848393305

bot = telebot.TeleBot(TOKEN)

# ==========================================
# 2. DATABASE SETUP
# ==========================================
conn = sqlite3.connect('delivery_bot.db', check_same_thread=False)
cursor = conn.cursor()
cursor.execute('''CREATE TABLE IF NOT EXISTS users 
                  (user_id INTEGER PRIMARY KEY, username TEXT, trial_end TEXT, is_subscribed INTEGER)''')
conn.commit()

def check_user_status(user_id):
    cursor.execute("SELECT trial_end, is_subscribed FROM users WHERE user_id=?", (user_id,))
    user = cursor.fetchone()
    if not user: return "new"
    
    trial_end = datetime.strptime(user[0], '%Y-%m-%d %H:%M:%S')
    is_subscribed = user[1]
    
    if is_subscribed == 1: return "subscribed"
    elif datetime.now() < trial_end: return "trial"
    else: return "expired"

# ==========================================
# 3. BOT COMMANDS
# ==========================================
@bot.message_handler(commands=['start'])
def start(message):
    user_id = message.from_user.id
    username = message.from_user.username or "No_Name"
    status = check_user_status(user_id)
    
    if status == "new":
        trial_end = datetime.now() + timedelta(days=2)
        trial_end_str = trial_end.strftime('%Y-%m-%d %H:%M:%S')
        cursor.execute("INSERT INTO users (user_id, username, trial_end, is_subscribed) VALUES (?, ?, ?, 0)", (user_id, username, trial_end_str))
        conn.commit()
        bot.reply_to(message, f"Welcome {username}!\nFree trial activated for 2 days. Ends at: {trial_end_str}\n\nTo order a ride, send your details now.")
    elif status == "trial":
        bot.reply_to(message, "You are in the trial period. Send your ride details.")
    elif status == "subscribed":
        bot.reply_to(message, "Welcome back! Your subscription is active. Send your ride details.")
    elif status == "expired":
        bot.reply_to(message, "Trial expired. Please contact admin to subscribe.")

# Handle Orders
@bot.message_handler(func=lambda message: True)
def handle_order(message):
    # Ignore commands
    if message.text and message.text.startswith('/'):
        return

    user_id = message.from_user.id
    status = check_user_status(user_id)

    if status in ["trial", "subscribed"]:
        bot.reply_to(message, "Order received! Looking for a driver.")
        
        # Use username if available, otherwise use first name
        client_name = f"@{message.from_user.username}" if message.from_user.username else message.from_user.first_name
        order_text = f"New Ride Request!\n\nClient: {client_name}\nID: {user_id}\nDetails: {message.text}"

        try:
            bot.send_message(GROUP_ID, order_text)
        except Exception as e:
            bot.reply_to(message, "Error sending order to group.")
            print(f"Error sending to group: {e}")
    else:
        bot.reply_to(message, "Sorry, trial expired. Please subscribe.")

# Admin Command
@bot.message_handler(commands=['approve'])
def approve_user(message):
    if message.from_user.id != ADMIN_ID:
        return
    try:
        target_id = int(message.text.split()[1])
        cursor.execute("UPDATE users SET is_subscribed=1 WHERE user_id=?", (target_id,))
        conn.commit()
        bot.reply_to(message, f"Subscription activated for {target_id}")
        try:
            bot.send_message(target_id, "Your subscription has been activated successfully!")
        except:
            pass
    except IndexError:
        bot.reply_to(message, "Usage: /approve CLIENT_ID")
    except Exception as e:
        bot.reply_to(message, f"Error: {e}")

# ==========================================
# Receive messages from group and send to admin
# ==========================================
@bot.message_handler(func=lambda message: message.chat.id == GROUP_ID)
def receive_from_group(message):
    if message.from_user.id == bot.get_me().id:
        return
    try:
        bot.forward_message(chat_id=ADMIN_ID, from_chat_id=GROUP_ID, message_id=message.message_id)
    except Exception as e:
        print(f"Error reading from group: {e}")

# ==========================================
# Run Bot
# ==========================================
print("Bot is running...")
bot.delete_webhook(drop_pending_updates=True)
bot.infinity_polling()
