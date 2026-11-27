import html
import os

import telebot
from rich.console import Console

from spotidown.downloader import AudioDownloader, DownloadError
from spotidown.logger import get_logger
from spotidown.spotify import SpotifyClient
from spotidown.tagger import AudioTagger

logger = get_logger(__name__)
console = Console()


def _esc(value: str) -> str:
    """Escape text for Telegram's HTML parse mode."""
    return html.escape(str(value), quote=False)


def _edit_safely(bot, chat_id, message_id, text: str):
    """Edit a status message without letting Telegram errors kill the handler."""
    try:
        bot.edit_message_text(text, chat_id=chat_id, message_id=message_id, parse_mode="HTML")
    except telebot.apihelper.ApiTelegramException as exc:
        logger.debug("Could not edit message: %s", exc)


def run_telegram_bot(token: str, output_dir: str, cleanup: bool = False):
    bot = telebot.TeleBot(token)

    @bot.message_handler(commands=['start', 'help'])
    def send_welcome(message):
        bot.reply_to(
            message,
            "Welcome to SpotiDown Bot! 🎵\nSend me a Spotify track URL to download it.",
        )

    @bot.message_handler(content_types=['text'])
    def handle_message(message):
        text = (message.text or "").strip()
        if "spotify.com/track" not in text:
            bot.reply_to(
                message,
                "Please send a valid Spotify <b>track</b> URL. "
                "(Albums and playlists are not supported by the bot yet.)",
                parse_mode="HTML",
            )
            return

        status = bot.reply_to(message, "⏳ Fetching metadata...")
        chat_id, message_id = status.chat.id, status.message_id
        download_path = None

        try:
            metadata = SpotifyClient().get_metadata(text)
            if metadata.get("type") != "track":
                _edit_safely(bot, chat_id, message_id,
                             "Currently, only single tracks are supported via the bot.")
                return

            title = metadata.get("name") or "Unknown"
            artists = ", ".join(metadata.get("artists") or ["Unknown"])
            _edit_safely(
                bot, chat_id, message_id,
                f"🎵 Found: <b>{_esc(artists)} - {_esc(title)}</b>\n⬇️ Downloading...",
            )

            downloader = AudioDownloader(
                output_dir=output_dir,
                audio_format="mp3",
                enable_sponsorblock=True,
                skip_existing=False,
            )
            download_path, _ = downloader.search_and_download(metadata)
            if not download_path or not os.path.exists(download_path):
                _edit_safely(bot, chat_id, message_id, "❌ Failed to download the track.")
                return

            AudioTagger().tag_file(download_path, metadata, fetch_lyrics=True)
            _edit_safely(bot, chat_id, message_id,
                         "✅ Download complete! Uploading to Telegram...")

            with open(download_path, "rb") as audio:
                bot.send_audio(chat_id, audio, title=title[:64], performer=artists[:64])
            _edit_safely(bot, chat_id, message_id, "✅ Sent!")
        except DownloadError as exc:
            logger.warning("Bot download failed: %s", exc)
            _edit_safely(bot, chat_id, message_id, f"❌ Download failed: {_esc(exc)}")
        except Exception as exc:
            logger.exception("Bot handler crashed")
            _edit_safely(bot, chat_id, message_id, f"❌ Error: {_esc(exc)}")
        finally:
            # The bot runs on a server: keep the disk from filling up with copies.
            if cleanup and download_path and os.path.exists(download_path):
                try:
                    os.remove(download_path)
                    lrc_path = os.path.splitext(download_path)[0] + ".lrc"
                    if os.path.exists(lrc_path):
                        os.remove(lrc_path)
                except OSError as exc:
                    logger.warning("Could not delete %s: %s", download_path, exc)

    console.print("[bold green]🤖 Telegram Bot is running! Send a link to your bot.[/bold green]")
    bot.infinity_polling()
