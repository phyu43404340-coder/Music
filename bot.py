import os
import asyncio
from pyrogram import Client, filters
from pyrogram.types import Message
from pytgcalls import PyTgCalls
from pytgcalls.types import AudioQuality, VideoQuality
from pytgcalls.types.stream import StreamAudio
from yt_dlp import YoutubeDL
import yt_dlp

# Bot configuration
API_ID = os.environ.get("API_ID", "your_api_id")
API_HASH = os.environ.get("API_HASH", "your_api_hash")
BOT_TOKEN = os.environ.get("BOT_TOKEN", "your_bot_token")

# Initialize bot
app = Client(
    "music_bot",
    api_id=API_ID,
    api_hash=API_HASH,
    bot_token=BOT_TOKEN
)

# Initialize PyTgCalls
call_py = PyTgCalls(app)
call_py.start()

# Dictionary to store playback states
playing = {}
queue = {}

def get_audio(url):
    """Download audio from YouTube"""
    ydl_opts = {
        'format': 'bestaudio/best',
        'postprocessors': [{
            'key': 'FFmpegExtractAudio',
            'preferredcodec': 'mp3',
            'preferredquality': '192',
        }],
        'outtmpl': 'downloads/%(title)s.%(ext)s',
        'quiet': True,
        'no_warnings': True
    }
    
    with YoutubeDL(ydl_opts) as ydl:
        try:
            info = ydl.extract_info(url, download=True)
            filename = ydl.prepare_filename(info)
            filename = filename.replace('.webm', '.mp3').replace('.m4a', '.mp3')
            return filename, info['title']
        except Exception as e:
            print(f"Error downloading: {e}")
            return None, None

@app.on_message(filters.command("start"))
async def start_command(client, message):
    await message.reply_text("🎵 Music Bot Started!\n\nCommands:\n/play [song name/url] - Play music\n/pause - Pause music\n/resume - Resume music\n/skip - Skip current song\n/stop - Stop music\n/queue - Show queue")

@app.on_message(filters.command("play"))
async def play_command(client, message):
    chat_id = message.chat.id
    
    if len(message.command) < 2:
        await message.reply_text("Please provide a song name or URL!")
        return
    
    # Check if user is in voice chat
    if not message.from_user or not message.from_user.voice_chat:
        await message.reply_text("Please join a voice chat first!")
        return
    
    query = " ".join(message.command[1:])
    await message.reply_text(f"🔍 Searching for: {query}")
    
    # Search YouTube
    ydl_opts = {
        'format': 'bestaudio/best',
        'quiet': True,
        'no_warnings': True,
        'extract_flat': True
    }
    
    try:
        with YoutubeDL(ydl_opts) as ydl:
            if "youtube.com" in query or "youtu.be" in query:
                info = ydl.extract_info(query, download=False)
                url = query
                title = info.get('title', 'Unknown')
            else:
                info = ydl.extract_info(f"ytsearch1:{query}", download=False)
                if not info['entries']:
                    await message.reply_text("No results found!")
                    return
                video = info['entries'][0]
                url = f"https://youtube.com/watch?v={video['id']}"
                title = video['title']
        
        # Download audio
        audio_file, title = get_audio(url)
        if not audio_file:
            await message.reply_text("Failed to download audio!")
            return
        
        # Add to queue
        if chat_id not in queue:
            queue[chat_id] = []
        
        queue[chat_id].append({
            'title': title,
            'file': audio_file
        })
        
        await message.reply_text(f"✅ Added to queue: {title}")
        
        # If not playing, start playing
        if chat_id not in playing or not playing[chat_id]:
            await play_next(client, chat_id, message)
            
    except Exception as e:
        await message.reply_text(f"Error: {str(e)}")

async def play_next(client, chat_id, message):
    if chat_id not in queue or not queue[chat_id]:
        playing[chat_id] = False
        return
    
    song = queue[chat_id].pop(0)
    playing[chat_id] = True
    
    try:
        # Join voice chat if not already joined
        chat = await app.get_chat(chat_id)
        await call_py.join_group_call(
            chat_id,
            StreamAudio(
                song['file'],
                audio_parameters=AudioQuality.HIGH
            )
        )
        await message.reply_text(f"🎵 Now playing: {song['title']}")
        
        # Wait for song to finish
        await asyncio.sleep(10)  # Adjust based on actual song length
        
        # Play next
        await play_next(client, chat_id, message)
        
    except Exception as e:
        await message.reply_text(f"Playback error: {str(e)}")
        await play_next(client, chat_id, message)

@app.on_message(filters.command("pause"))
async def pause_command(client, message):
    chat_id = message.chat.id
    try:
        await call_py.pause_stream(chat_id)
        await message.reply_text("⏸️ Paused")
    except:
        await message.reply_text("Nothing is playing!")

@app.on_message(filters.command("resume"))
async def resume_command(client, message):
    chat_id = message.chat.id
    try:
        await call_py.resume_stream(chat_id)
        await message.reply_text("▶️ Resumed")
    except:
        await message.reply_text("Nothing is paused!")

@app.on_message(filters.command("skip"))
async def skip_command(client, message):
    chat_id = message.chat.id
    try:
        await call_py.stop_stream(chat_id)
        await message.reply_text("⏭️ Skipped")
        await play_next(client, chat_id, message)
    except:
        await message.reply_text("Nothing to skip!")

@app.on_message(filters.command("stop"))
async def stop_command(client, message):
    chat_id = message.chat.id
    try:
        await call_py.leave_group_call(chat_id)
        playing[chat_id] = False
        if chat_id in queue:
            queue[chat_id] = []
        await message.reply_text("⏹️ Stopped")
    except:
        await message.reply_text("Not in voice chat!")

@app.on_message(filters.command("queue"))
async def queue_command(client, message):
    chat_id = message.chat.id
    if chat_id in queue and queue[chat_id]:
        msg = "**Queue:**\n"
        for i, song in enumerate(queue[chat_id], 1):
            msg += f"{i}. {song['title']}\n"
        await message.reply_text(msg)
    else:
        await message.reply_text("Queue is empty!")

# Run the bot
if __name__ == "__main__":
    print("Bot started...")
    app.run()