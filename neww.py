import os
import asyncio
import logging
import sys
import glob
import base64
from telethon import TelegramClient, events
from telethon.tl.functions.messages import ImportChatInviteRequest, CheckChatInviteRequest
from telethon.tl.functions.channels import JoinChannelRequest, LeaveChannelRequest
from telethon.tl.functions.account import UpdateStatusRequest
from telethon.errors import (
    SessionPasswordNeededError, 
    UserAlreadyParticipantError, 
    FloodWaitError, 
    InviteHashExpiredError,
    ChannelPrivateError,
    InviteRequestSentError
)

# Logging setup
logging.basicConfig(level=logging.ERROR)

# ==========================================
# 1. CONFIGURATION
# ==========================================

DEFAULT_API_ID = 33733291
DEFAULT_API_HASH = "cdf33e1ff6eb07e1a761b65b5e49fe2b"

# Heroku se environment variables lo, nahi to default use karo
BOT_TOKEN = os.environ.get('BOT_TOKEN', 8498097358:AAEJU6axzp8oVA1TiildaooOzIOGcByyduE')
ADMIN_IDS = os.environ.get('ADMIN_IDS', '8523926335,5331031521')
ADMIN_IDS = [int(id.strip()) for id in ADMIN_IDS.split(',')]

SESSION_FOLDER = "sessions"
if not os.path.exists(SESSION_FOLDER):
    os.makedirs(SESSION_FOLDER)

# Colors
RED = "\033[1;31m"
GREEN = "\033[1;32m"
CYAN = "\033[1;36m"
YELLOW = "\033[1;33m"
BLUE = "\033[1;34m"
PURPLE = "\033[1;35m"
RESET = "\033[0m"

ACTIVE_CLIENTS = {}

# ==========================================
# 2. HEROKU SESSION LOADER
# ==========================================

async def load_sessions_from_env():
    """Load sessions from environment variables (for Heroku)"""
    print(f"{YELLOW}📂 Loading sessions from environment variables...{RESET}")
    loaded_count = 0
    
    for key, value in os.environ.items():
        if key.startswith('SESSION_'):
            try:
                phone = key.replace('SESSION_', '')
                session_data = base64.b64decode(value)
                
                session_path = f"{SESSION_FOLDER}/{phone}.session"
                with open(session_path, 'wb') as f:
                    f.write(session_data)
                
                print(f"{GREEN}✅ Loaded session for {phone} from env{RESET}")
                loaded_count += 1
            except Exception as e:
                print(f"{RED}❌ Failed to load session {key}: {e}{RESET}")
    
    print(f"{CYAN}📊 Total {loaded_count} sessions loaded from environment{RESET}")

# ==========================================
# 3. BOT SETUP
# ==========================================

bot = TelegramClient('bot_session', DEFAULT_API_ID, DEFAULT_API_HASH)

@bot.on(events.NewMessage(pattern='/start'))
async def start_handler(event):
    if event.sender_id not in ADMIN_IDS: return
    await event.respond(f"🤖 **Bot Running!**\n✅ **{len(ACTIVE_CLIENTS)} IDs Online**\nTermux se command dein.")

@bot.on(events.NewMessage(pattern='/refresh'))
async def refresh_handler(event):
    if event.sender_id not in ADMIN_IDS: return
    await event.respond("🔄 Refreshing all IDs...")
    await refresh_all_clients()
    await event.respond(f"✅ Refresh Complete! {len(ACTIVE_CLIENTS)} IDs Online")

@bot.on(events.NewMessage(pattern='/status'))
async def status_handler(event):
    if event.sender_id not in ADMIN_IDS: return
    await event.respond(f"📊 **Status**\nOnline IDs: {len(ACTIVE_CLIENTS)}")

# ==========================================
# 4. HELPER FUNCTIONS
# ==========================================

def parse_link(link):
    link = link.strip().replace(" ", "")
    for prefix in ["https://", "http://", "www.", "t.me/", "telegram.me/"]:
        link = link.replace(prefix, "")
    if "?" in link: link = link.split("?")[0]
    is_private = False
    identifier = link
    if "joinchat/" in link:
        is_private = True
        identifier = link.split("joinchat/")[1].replace("/", "")
    elif link.startswith("+"):
        is_private = True
        identifier = link[1:].replace("/", "")
    else:
        is_private = False
        identifier = link.replace("@", "").replace("/", "")
    return is_private, identifier

async def refresh_all_clients():
    global ACTIVE_CLIENTS
    print(f"\n{YELLOW}🔄 Refreshing/Reloading from Folder...{RESET}")
    
    # Disconnect existing
    for phone, client in list(ACTIVE_CLIENTS.items()):
        try:
            await client.disconnect()
        except:
            pass
    ACTIVE_CLIENTS.clear()
    
    # Rescan Folder
    await initialize_all_clients()

async def login_new_account():
    print(f"\n{CYAN}📱 New Account Login{RESET}")
    try:
        phone = input(f"{YELLOW}Enter Phone Number (with country code): {RESET}").strip()
        
        # Check if session file already exists
        session_path = f"{SESSION_FOLDER}/{phone}"
        if os.path.exists(f"{session_path}.session"):
            print(f"{RED}❌ Session file already exists for {phone}!{RESET}")
            return

        client = TelegramClient(session_path, DEFAULT_API_ID, DEFAULT_API_HASH)
        await client.connect()
        
        print(f"{YELLOW}📞 Sending code to {phone}...{RESET}")
        await client.send_code_request(phone)
        code = input(f"{YELLOW}Enter the code you received: {RESET}").strip()
        
        try:
            await client.sign_in(phone, code)
        except SessionPasswordNeededError:
            password = input(f"{YELLOW}Enter 2FA password: {RESET}").strip()
            await client.sign_in(password=password)
        
        ACTIVE_CLIENTS[phone] = client
        await client(UpdateStatusRequest(offline=False))
        print(f"{GREEN}✅ Account {phone} added and Saved to Folder!{RESET}")
        
        # Heroku pe hai to session ko env me add karne ka instruction do
        if 'DYNO' in os.environ:
            with open(f"{session_path}.session", "rb") as f:
                session_b64 = base64.b64encode(f.read()).decode()
            print(f"\n{YELLOW}⚠️ Heroku pe ho! Ye session save kar lo:{RESET}")
            print(f"{CYAN}heroku config:set SESSION_{phone}=\"{session_b64}\" -a $(heroku apps:info | grep '===' | cut -d' ' -f2){RESET}")
        
    except Exception as e:
        print(f"{RED}❌ Login failed: {e}{RESET}")
        try:
            await client.disconnect()
            if os.path.exists(f"{SESSION_FOLDER}/{phone}.session"):
                os.remove(f"{SESSION_FOLDER}/{phone}.session")
        except:
            pass

async def initialize_all_clients():
    """
    Scans the 'sessions/' folder and loads all .session files automatically.
    """
    print(f"\n{YELLOW}📂 Scanning 'sessions' folder for accounts...{RESET}")
    
    # Heroku pe hai to env se sessions load karo
    if 'DYNO' in os.environ:
        await load_sessions_from_env()
    
    # Get all .session files
    session_files = glob.glob(f"{SESSION_FOLDER}/*.session")
    
    if not session_files:
        print(f"{RED}❌ No session files found in {SESSION_FOLDER} folder!{RESET}")
        print(f"{YELLOW}Use 'new' command to add accounts.{RESET}")
        return

    count = 0
    for session_file in session_files:
        try:
            # Filename se phone number nikalna
            filename = os.path.basename(session_file)
            phone = filename.replace(".session", "")
            
            # Load Client
            client = TelegramClient(f"{SESSION_FOLDER}/{phone}", DEFAULT_API_ID, DEFAULT_API_HASH)
            await client.connect()
            
            if await client.is_user_authorized():
                ACTIVE_CLIENTS[phone] = client
                await client(UpdateStatusRequest(offline=False))
                print(f"{GREEN}✅ Loaded: {phone}{RESET}")
                count += 1
            else:
                print(f"{RED}❌ Expired/Invalid: {phone}{RESET}")
                await client.disconnect()
                
        except Exception as e:
            print(f"{RED}⚠️ Error loading {session_file}: {e}{RESET}")

    print(f"\n{CYAN}🔥 Total {count} IDs Online & Ready!{RESET}\n")

async def keep_online_loop():
    while True:
        if not ACTIVE_CLIENTS:
            await asyncio.sleep(10)
            continue
        for phone, client in ACTIVE_CLIENTS.items():
            try:
                await client(UpdateStatusRequest(offline=False))
                if hasattr(client, '_check_count'):
                    client._check_count += 1
                    if client._check_count >= 6:
                        if not client.is_connected():
                            await client.connect()
                            await client(UpdateStatusRequest(offline=False))
                        client._check_count = 0
                else:
                    client._check_count = 1
            except Exception:
                try:
                    await client.connect()
                except:
                    pass
        await asyncio.sleep(50)

# ==========================================
# 5. TASK FUNCTIONS
# ==========================================

async def process_termux_join(raw_link, qty):
    is_private, identifier = parse_link(raw_link)
    print(f"\n{CYAN}--- STARTING TASK ---{RESET}")
    print(f"Target: {YELLOW}{identifier}{RESET}")
    print(f"Quantity: {YELLOW}{qty}{RESET}\n")
    successful_joins = 0
    for phone, client in ACTIVE_CLIENTS.items():
        if successful_joins >= qty:
            print(f"\n{GREEN}✅ TARGET COMPLETED ({successful_joins}/{qty}). STOPPING.{RESET}")
            break
        try:
            try:
                if is_private:
                    await client(ImportChatInviteRequest(identifier))
                else:
                    await client(JoinChannelRequest(identifier))
                print(f"{GREEN}[SUCCESS] {phone} Joined!{RESET}")
                successful_joins += 1  
            except InviteRequestSentError:
                print(f"{GREEN}[REQUEST SENT] {phone} - Counting as Success.{RESET}")
                successful_joins += 1
            except UserAlreadyParticipantError:
                print(f"{YELLOW}[SKIP] {phone} Already Joined.{RESET}")
                successful_joins += 1 
            except InviteHashExpiredError:
                print(f"{RED}[ERROR] Link Expired! Stopping.{RESET}")
                break
            except ChannelPrivateError:
                print(f"{YELLOW}[SKIP] Skipping {phone} - Channel Private/Restricted{RESET}")
            except FloodWaitError as e:
                print(f"{YELLOW}[SKIP] Skipping {phone} due to flood wait{RESET}")
            except Exception as e:
                print(f"{YELLOW}[SKIP] Skipping {phone} due to error{RESET}")
            await asyncio.sleep(2) 
        except Exception:
            pass
    if successful_joins < qty:
        print(f"\n{YELLOW}⚠️ List End or Errors. Total: {successful_joins}/{qty}{RESET}")

async def leave_all_channels_from_all_ids():
    print(f"\n{RED}⚠️ ⚠️ ⚠️  WARNING: ALL CHANNELS WILL BE LEFT  ⚠️ ⚠️ ⚠️{RESET}")
    confirm = input(f"{RED}Type 'YES' to confirm: {RESET}").strip()
    if confirm != "YES": return
    for phone, client in ACTIVE_CLIENTS.items():
        print(f"\n{CYAN}Processing {phone}...{RESET}")
        try:
            dialogs = await client.get_dialogs()
            for dialog in dialogs:
                try:
                    if hasattr(dialog.entity, 'broadcast') or hasattr(dialog.entity, 'megagroup'):
                        await client(LeaveChannelRequest(dialog.entity))
                        print(f"{YELLOW}  ↪ Left: {dialog.entity.title}{RESET}")
                        await asyncio.sleep(1)
                except: continue
        except: pass
    print(f"\n{GREEN}🎉 DONE{RESET}")

async def test_channel_check(raw_link):
    is_private, identifier = parse_link(raw_link)
    print(f"\n{PURPLE}🔍 TEST CHANNEL CHECK STARTED{RESET}")
    removed_ids = []
    
    for phone, client in ACTIVE_CLIENTS.items():
        try:
            print(f"{CYAN}[{phone}] Checking...{RESET}")
            try:
                if is_private:
                    await client(ImportChatInviteRequest(identifier))
                    print(f"{GREEN}  ✓ REMOVED THA, AB JOIN REQUEST BHEJ DIYA{RESET}")
                    removed_ids.append(phone)
                else:
                    await client(JoinChannelRequest(identifier))
                    print(f"{GREEN}  ✓ REMOVED THA, AB JOIN REQUEST BHEJ DIYA{RESET}")
                    removed_ids.append(phone)
            except UserAlreadyParticipantError:
                print(f"{YELLOW}  ⚠ ALREADY IN CHANNEL{RESET}")
            except InviteRequestSentError:
                print(f"{GREEN}  ✓ JOIN REQUEST SENT{RESET}")
            except InviteHashExpiredError:
                print(f"{RED}  ✗ LINK EXPIRED/INVALID{RESET}")
                removed_ids.append(phone)
            except Exception as e:
                print(f"{RED}  ✗ Error: {e}{RESET}")
            await asyncio.sleep(2)
        except: pass
    print(f"\n{GREEN}✅ Test completed!{RESET}")

async def process_pro_mode(raw_link):
    """
    PRO MODE: Auto Leave & Re-Join
    """
    is_private, identifier = parse_link(raw_link)
    print(f"\n{PURPLE}🚀 PRO MODE STARTED (Auto Leave & Re-Join){RESET}")
    print(f"Target: {CYAN}{identifier}{RESET}")
    
    count = 0
    for phone, client in ACTIVE_CLIENTS.items():
        try:
            print(f"{CYAN}[{phone}] Processing...{RESET}")
            try:
                if is_private:
                    await client(ImportChatInviteRequest(identifier))
                else:
                    await client(JoinChannelRequest(identifier))
                print(f"{GREEN}  ✓ Join Request Sent (Was not in channel){RESET}")
                count += 1
            except UserAlreadyParticipantError:
                print(f"{YELLOW}  ⚠ Already Joined. Leaving now...{RESET}")
                try:
                    entity_to_leave = None
                    if not is_private:
                        entity_to_leave = identifier
                    else:
                        try:
                            invite = await client(CheckChatInviteRequest(identifier))
                            if hasattr(invite, 'chat'): entity_to_leave = invite.chat
                        except: pass
                        if not entity_to_leave:
                            try: entity_to_leave = await client.get_input_entity(identifier)
                            except: pass

                    if entity_to_leave:
                         await client(LeaveChannelRequest(entity_to_leave))
                         print(f"{RED}  ↪ Left Channel Successfully.{RESET}")
                         await asyncio.sleep(2)
                         print(f"{BLUE}  ↪ Re-joining/Requesting...{RESET}")
                         if is_private: await client(ImportChatInviteRequest(identifier))
                         else: await client(JoinChannelRequest(identifier))
                         print(f"{GREEN}  ✓ Re-Join Request Sent!{RESET}")
                         count += 1
                except Exception as e:
                    print(f"{RED}  ✗ Leave/Rejoin Failed: {e}{RESET}")
            except InviteRequestSentError:
                print(f"{GREEN}  ✓ Request Sent.{RESET}")
                count += 1
            except InviteHashExpiredError:
                print(f"{RED}  ✗ Link Expired. Stopping.{RESET}")
                break
            except Exception as e:
                print(f"{RED}  ✗ Error: {e}{RESET}")
            await asyncio.sleep(2)
        except Exception as e:
            print(f"{RED}[CLIENT ERROR] {phone}: {e}{RESET}")
    print(f"\n{GREEN}✅ PRO MODE FINISHED. Total Processed: {count}{RESET}")

# ==========================================
# 6. CONSOLE INPUT LOOP
# ==========================================

async def console_input_loop():
    print(f"{GREEN}✅ SYSTEM ACTIVE{RESET}")
    print(f"{YELLOW}Available Commands:{RESET}")
    print(f"  {CYAN}join{RESET} - Normal join")
    print(f"  {PURPLE}pro{RESET} - Auto Leave & Re-Join")
    print(f"  {RED}leaveall{RESET} - Leave ALL channels")
    print(f"  {GREEN}test{RESET} - Test channel")
    print(f"  {CYAN}refresh{RESET}, {CYAN}new{RESET}, {CYAN}status{RESET}, {CYAN}exit{RESET}\n")

    loop = asyncio.get_running_loop()

    while True:
        try:
            command = await loop.run_in_executor(None, input, "COMMAND > ")
            cmd = command.lower().strip()
            
            if cmd == "exit":
                sys.exit()
            elif cmd == "refresh":
                await refresh_all_clients()
            elif cmd == "new":
                await login_new_account()
            elif cmd == "status":
                print(f"\n{CYAN}Status: {len(ACTIVE_CLIENTS)} IDs Online{RESET}\n")
            elif cmd == "join":
                link = await loop.run_in_executor(None, input, f"{YELLOW}Enter Link: {RESET}")
                qty = await loop.run_in_executor(None, input, f"{YELLOW}Qty: {RESET}")
                if link and qty.isdigit(): await process_termux_join(link, int(qty))
            elif cmd == "pro":
                link = await loop.run_in_executor(None, input, f"{PURPLE}Enter Link for PRO Mode: {RESET}")
                if link: await process_pro_mode(link)
                print(f"\n{CYAN}Ready for next command...{RESET}\n")
            elif cmd == "leaveall":
                await leave_all_channels_from_all_ids()
            elif cmd == "test":
                link = await loop.run_in_executor(None, input, f"{GREEN}Enter Link: {RESET}")
                if link: await test_channel_check(link)
            else:
                print("Unknown command.")
        except KeyboardInterrupt:
            print("\nExiting...")
            sys.exit()
        except Exception as e:
            print(f"Error: {e}")

# ==========================================
# 7. MAIN EXECUTION
# ==========================================

async def main():
    await bot.start(bot_token=BOT_TOKEN)
    await initialize_all_clients()
    tasks = [
        asyncio.create_task(bot.run_until_disconnected()),
        asyncio.create_task(keep_online_loop()),
        asyncio.create_task(console_input_loop())
    ]
    await asyncio.gather(*tasks)

if __name__ == "__main__":
    print(f"{CYAN}🤖 Pro Manager Active - Heroku Mode{RESET}")
    
    # Heroku pe sessions folder persist karane ke liye
    if not os.path.exists('sessions'):
        os.makedirs('sessions')
    
    # Heroku environment check
    if 'DYNO' in os.environ:
        print(f"{YELLOW}📦 Running on Heroku{RESET}")
    
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nBye!")
    except Exception as e:
        print(f"{RED}Error: {e}{RESET}")