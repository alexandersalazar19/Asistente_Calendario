import os
import logging
from datetime import datetime
from functools import wraps
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import Application,CommandHandler,ContextTypes
import db
import parsing

load_dotenv()
token=os.getenv("TELEGRAM_TOKEN")
ownerId=int(os.getenv("OWNER_ID","0"))
if token is None:raise SystemExit("falta TELEGRAM_TOKEN en el .env")
if ownerId==0:raise SystemExit("falta OWNER_ID en el .env")

logging.basicConfig(format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",level=logging.INFO)

newUsage=(
    "uso: /nueva curso | titulo | categoria | fecha | peso (opcional)\n"
    "ejemplo: /nueva QA | Lab 3 | tarea | 10/12/2026 11:45 pm | 5"
)

def onlyOwner(func):
    """ decorador que ignora a cualquiera que no sea el dueño """
    @wraps(func)
    async def wrapper(update:Update,context:ContextTypes.DEFAULT_TYPE):
        if update.effective_user.id!=ownerId:return
        return await func(update,context)
    return wrapper

@onlyOwner
async def start(update:Update,context:ContextTypes.DEFAULT_TYPE):
    """ comando /start """
    await update.message.reply_text("hola! soy tu asistente de calendario")

@onlyOwner
async def addCourseCmd(update:Update,context:ContextTypes.DEFAULT_TYPE):
    """ comando /curso nombre """
    name=" ".join(context.args)
    if not name:return await update.message.reply_text("uso: /curso nombre del curso")
    db.addCourse(name)
    await update.message.reply_text(f"curso guardado: {name}")

@onlyOwner
async def listCoursesCmd(update:Update,context:ContextTypes.DEFAULT_TYPE):
    """ comando /cursos """
    courses=db.getCourses()
    if not courses:return await update.message.reply_text("no hay cursos, agrega uno con /curso")
    await update.message.reply_text("tus cursos:\n"+"\n".join(f"- {c['name']}" for c in courses))

@onlyOwner
async def newAssignmentCmd(update:Update,context:ContextTypes.DEFAULT_TYPE):
    """ comando /nueva curso | titulo | categoria | fecha | peso """
    raw=update.message.text.split(" ",1)
    if len(raw)<2:return await update.message.reply_text(newUsage)
    parts=[p.strip() for p in raw[1].split("|")]
    if len(parts)<4:return await update.message.reply_text(newUsage)
    courseText,title,categoryText,dateText=parts[:4]
    weight=parsing.parseWeight(parts[4]) if len(parts)>4 else None

    # buscar el curso
    courses=db.findCourses(courseText)
    if not courses:return await update.message.reply_text(f"no encontre el curso '{courseText}', agregalo con /curso")
    if len(courses)>1:return await update.message.reply_text("curso ambiguo: "+", ".join(c["name"] for c in courses))

    # interpretar categoria y fecha
    category=parsing.parseCategory(categoryText)
    date=parsing.parseDate(dateText)
    if date is None:return await update.message.reply_text(f"no entendi la fecha '{dateText}'")

    assignmentId=db.addAssignment(courses[0]["id"],title,category,date.strftime("%Y-%m-%d %H:%M"),weight)
    weightText=f" ({weight:g}%)" if weight is not None else ""
    await update.message.reply_text(
        f"guardado #{assignmentId}\n{courses[0]['name']} - {title}{weightText}\n{category} - {parsing.formatDate(date)}"
    )

@onlyOwner
async def listPendingCmd(update:Update,context:ContextTypes.DEFAULT_TYPE):
    """ comando /lista """
    rows=db.getPending()
    if not rows:return await update.message.reply_text("no tienes nada pendiente")
    now=datetime.now()
    lines=[]
    for r in rows:
        due=datetime.strptime(r["dueAt"],"%Y-%m-%d %H:%M")
        left="vencida" if due<now else f"faltan {(due-now).days} dias"
        lines.append(f"#{r['id']} [{r['category']}] {r['course']} - {r['title']}\n    {parsing.formatDate(due)} ({left})")
    await update.message.reply_text("\n".join(lines))

@onlyOwner
async def doneCmd(update:Update,context:ContextTypes.DEFAULT_TYPE):
    """ comando /hecho id """
    if not context.args or not context.args[0].isdigit():return await update.message.reply_text("uso: /hecho id")
    if db.markDone(int(context.args[0]))==0:return await update.message.reply_text("no existe esa entrega")
    await update.message.reply_text("marcada como hecha")

def main():
    """ punto de entrada del bot """
    db.initDb()
    app=Application.builder().token(token).build()
    app.add_handler(CommandHandler("start",start))
    app.add_handler(CommandHandler("curso",addCourseCmd))
    app.add_handler(CommandHandler("cursos",listCoursesCmd))
    app.add_handler(CommandHandler("nueva",newAssignmentCmd))
    app.add_handler(CommandHandler("lista",listPendingCmd))
    app.add_handler(CommandHandler("hecho",doneCmd))
    app.run_polling()

if __name__=="__main__":main()