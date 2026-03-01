import base64
import asyncio
import os
from telethon import TelegramClient

# Colors
GREEN = "\033[1;32m"
YELLOW = "\033[1;33m"
CYAN = "\033[1;36m"
RED = "\033[1;31m"
RESET = "\033[0m"

API_ID = 33733291
API_HASH = "cdf33e1ff6eb07e1a761b65b5e49fe2b"
SESSION_FOLDER = "sessions"

if not os.path.exists(SESSION_FOLDER):
    os.makedirs(SESSION_FOLDER)

async def add_session():
    print(f"{CYAN}📱 Telegram Session Add Karne Ka Tool{RESET}")
    print(f"{YELLOW}Heroku ke liye session file base64 me convert karega{RESET}\n")
    
    phone = input(f"{GREEN}Phone Number (with country code, e.g., +919876543210): {RESET}").strip()
    
    client = TelegramClient(f"{SESSION_FOLDER}/{phone}", API_ID, API_HASH)
    
    try:
        await client.start(phone)
        print(f"{GREEN}✅ Login Successful!{RESET}")
        
        # Session file ko base64 me convert karo
        session_path = f"{SESSION_FOLDER}/{phone}.session"
        with open(session_path, "rb") as f:
            session_b64 = base64.b64encode(f.read()).decode()
        
        print(f"\n{CYAN}📋 Copy ye command Heroku ke liye:{RESET}")
        print(f"{YELLOW}{'='*60}{RESET}")
        print(f"heroku config:set SESSION_{phone}=\"{session_b64}\" -a YOUR_APP_NAME")
        print(f"{YELLOW}{'='*60}{RESET}")
        
        # Agar already Heroku app name pata ho to
        app_name = input(f"\n{GREEN}Heroku app name enter karo (optional, enter to skip): {RESET}").strip()
        if app_name:
            print(f"\n{YELLOW}Run karo:{RESET}")
            print(f"heroku config:set SESSION_{phone}=\"{session_b64}\" -a {app_name}")
        
    except Exception as e:
        print(f"{RED}❌ Error: {e}{RESET}")
    finally:
        await client.disconnect()

if __name__ == "__main__":
    asyncio.run(add_session())