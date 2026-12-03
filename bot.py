import os
import logging
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import Application,CommandHandler,ContextTypes
import db

load_dotenv()
token=os.getenv("TELEGRAM_TOKEN")
if token is None:raise SystemExit("falta TELEGRAM_TOKEN en el .env")

logging.basicConfig(format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",level=logging.INFO)


async def start(update:Update,context:ContextTypes.DEFAULT_TYPE):
    """ comando /start """
    userId=update.effective_user.id
    await update.message.reply_text(f"hola! soy tu asistente de calendario\ntu id de usuario es: {userId}")


def main():
    """ punto de entrada del bot """
    db.initDb()
    app=Application.builder().token(token).build()
    app.add_handler(CommandHandler("start",start))
    app.run_polling()


if __name__=="__main__":main()