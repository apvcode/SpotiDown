import os
import telebot
from pathlib import Path
from spotidown.spotify import SpotifyClient
from spotidown.downloader import AudioDownloader
from spotidown.tagger import AudioTagger
from rich.console import Console

console = Console()

def run_telegram_bot(token: str, output_dir: str):
    bot = telebot.TeleBot(token)
    
    @bot.message_handler(commands=['start', 'help'])
    def send_welcome(message):
        bot.reply_to(message, "Welcome to SpotiDown Bot! 🎵\nSend me a Spotify track URL to download it.")

    @bot.message_handler(func=lambda m: True)
    def handle_message(message):
        text = message.text
        if "spotify.com/track" not in text:
            bot.reply_to(message, "Please send a valid Spotify *track* URL. (Albums/Playlists coming soon for bots)", parse_mode="Markdown")
            return
            
        msg = bot.reply_to(message, "⏳ Fetching metadata...")
        try:
            client = SpotifyClient()
            metadata = client.get_metadata(text)
            
            if metadata["type"] != "track":
                 bot.edit_message_text("Currently, only single tracks are supported via the bot.", chat_id=msg.chat.id, message_id=msg.message_id)
                 return
                 
            bot.edit_message_text(f"🎵 Found: *{metadata['artists'][0]} - {metadata['name']}*\n⬇️ Downloading...", chat_id=msg.chat.id, message_id=msg.message_id, parse_mode="Markdown")
            
            downloader = AudioDownloader(
                output_dir=output_dir,
                audio_format="mp3",
                enable_sponsorblock=True,
                skip_existing=False
            )
            tagger = AudioTagger()
            
            download_path, is_skipped = downloader.search_and_download(metadata)
            if download_path and os.path.exists(download_path):
                tagger.tag_file(download_path, metadata, fetch_lyrics=True)
                
                bot.edit_message_text("✅ Download complete! Uploading to Telegram...", chat_id=msg.chat.id, message_id=msg.message_id)
                with open(download_path, "rb") as audio:
                    bot.send_audio(
                        message.chat.id, 
                        audio, 
                        title=metadata["name"], 
                        performer=", ".join(metadata["artists"])
                    )
            else:
                bot.edit_message_text("❌ Failed to download the track.", chat_id=msg.chat.id, message_id=msg.message_id)
                
        except Exception as e:
            bot.edit_message_text(f"❌ Error: {str(e)}", chat_id=msg.chat.id, message_id=msg.message_id)

    console.print(f"[bold green]🤖 Telegram Bot is running! Send a link to your bot.[/bold green]")
    bot.infinity_polling()
