import os
import logging
from datetime import datetime
from functools import wraps
from dotenv import load_dotenv
from telegram import InlineKeyboardButton,InlineKeyboardMarkup,Update
from telegram.ext import Application,CallbackQueryHandler,CommandHandler,ContextTypes
import db
import parsing
import reminders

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

courseUsage=(
    "uso: /curso nombre | alias1,alias2 (alias opcional)\n"
    "ejemplo: /curso Aseguramiento de la Calidad del Software | QA"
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
    """ comando /curso nombre | alias1,alias2 """
    raw=update.message.text.split(" ",1)
    if len(raw)<2:return await update.message.reply_text(courseUsage)
    parts=[p.strip() for p in raw[1].split("|")]
    if not parts[0]:return await update.message.reply_text(courseUsage)
    aliases=parseAliases(parts[1]) if len(parts)>1 else []
    courseId=db.addCourse(parts[0])
    added=[a for a in aliases if db.addAlias(courseId,a)]
    text=f"curso guardado: {parts[0]}"
    if added:text+="\nalias: "+", ".join(added)
    if len(added)<len(aliases):text+="\nalgunos alias ya existian y no se agregaron"
    await update.message.reply_text(text)

@onlyOwner
async def addAliasCmd(update:Update,context:ContextTypes.DEFAULT_TYPE):
    """ comando /alias curso | alias1,alias2 """
    raw=update.message.text.split(" ",1)
    parts=[p.strip() for p in raw[1].split("|")] if len(raw)>1 else []
    if len(parts)<2:return await update.message.reply_text("uso: /alias curso | alias1,alias2\nejemplo: /alias Aseguramiento | QA")
    course,error=resolveCourse(parts[0])
    if error:return await update.message.reply_text(error)
    aliases=parseAliases(parts[1])
    added=[a for a in aliases if db.addAlias(course["id"],a)]
    text=f"{course['name']}: alias agregados: "+(", ".join(added) if added else "ninguno")
    if len(added)<len(aliases):text+="\nalgunos alias ya existian y no se agregaron"
    await update.message.reply_text(text)

@onlyOwner
async def listCoursesCmd(update:Update,context:ContextTypes.DEFAULT_TYPE):
    """ comando /cursos """
    courses=db.getCourses()
    if not courses:return await update.message.reply_text("no hay cursos, agrega uno con /curso")
    lines=[f"- {c['name']}"+(f" ({c['aliases']})" if c["aliases"] else "") for c in courses]
    await update.message.reply_text("tus cursos:\n"+"\n".join(lines))

@onlyOwner
async def newAssignmentCmd(update:Update,context:ContextTypes.DEFAULT_TYPE):
    """ comando /nueva curso | titulo | categoria | fecha | peso """
    raw=update.message.text.split(" ",1)
    if len(raw)<2:return await update.message.reply_text(newUsage)
    parts=[p.strip() for p in raw[1].split("|")]
    if len(parts)<4:return await update.message.reply_text(newUsage)
    courseText,title,categoryText,dateText=parts[:4]
    weight=parsing.parseWeight(parts[4]) if len(parts)>4 else None

    # buscar el curso (por nombre o alias)
    course,error=resolveCourse(courseText)
    if error:return await update.message.reply_text(error)

    # interpretar categoria y fecha
    category=parsing.parseCategory(categoryText)
    date=parsing.parseDate(dateText)
    if date is None:return await update.message.reply_text(f"no entendi la fecha '{dateText}'")

    # guardar la entrega y programar sus avisos
    assignmentId=db.addAssignment(course["id"],title,category,date.strftime("%Y-%m-%d %H:%M"),weight)
    items=reminders.buildReminders(category,date)
    db.addReminders(assignmentId,items)

    weightText=f" ({weight:g}%)" if weight is not None else ""
    await update.message.reply_text(
        f"guardado #{assignmentId}\n{course['name']} - {title}{weightText}\n"
        f"{category} - {parsing.formatDate(date)}\n\n{describeReminders(items)}"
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

def parseAliases(text):
    """ convierte 'QA, Calidad' en una lista limpia """
    return [a.strip() for a in text.split(",") if a.strip()]

def resolveCourse(text):
    """ devuelve (curso,mensaje de error) segun la busqueda """
    courses=db.findCourses(text)
    if not courses:return None,f"no encontre el curso '{text}', agregalo con /curso"
    if len(courses)>1:return None,"curso ambiguo: "+", ".join(c["name"] for c in courses)
    return courses[0],None

def describeReminders(items):
    """ resume en texto los avisos programados """
    dayDates=[remindAt.strftime("%d/%m") for remindAt,kind in items if kind!="hour"]
    hasHour=any(kind=="hour" for remindAt,kind in items)
    parts=[]
    if dayDates:parts.append(f"{reminders.reminderHour}:00 am de los dias "+", ".join(dayDates))
    if hasHour:parts.append(f"{reminders.hoursBefore} hora antes")
    return "avisos: "+" y ".join(parts) if parts else "sin avisos (la fecha esta muy cerca)"

def buildReminderText(r,due):
    """ arma el texto de un aviso """
    days=int(r["kind"].split(":")[1]) if r["kind"]!="hour" else 0
    when="falta 1 hora" if r["kind"]=="hour" else ("es mañana" if days==1 else f"faltan {days} dias")
    weightText=f"\npeso: {r['weight']:g}%" if r["weight"] is not None else ""
    return f"⏰ {when}\n[{r['category']}] {r['course']} - {r['title']}\n{parsing.formatDate(due)}{weightText}"

def fillMissingReminders():
    """ genera avisos para entregas viejas que no tienen """
    for a in db.getAssignmentsWithoutReminders():
        due=datetime.strptime(a["dueAt"],"%Y-%m-%d %H:%M")
        db.addReminders(a["id"],reminders.buildReminders(a["category"],due))

async def checkReminders(context:ContextTypes.DEFAULT_TYPE):
    """ revisa cada minuto si hay avisos por enviar """
    now=datetime.now()
    for r in db.getDueReminders(now.strftime("%Y-%m-%d %H:%M")):
        due=datetime.strptime(r["dueAt"],"%Y-%m-%d %H:%M")

        # si ya esta hecha o ya vencio, se descarta sin enviar
        if r["done"] or due<now:
            db.markReminderSent(r["id"])
            continue

        await context.bot.send_message(chat_id=ownerId,text=buildReminderText(r,due))
        db.markReminderSent(r["id"])

def confirmKeyboard(action,itemId):
    """ botones de confirmar o cancelar un borrado """
    return InlineKeyboardMarkup([[
        InlineKeyboardButton("si, borrar",callback_data=f"{action}:{itemId}"),
        InlineKeyboardButton("cancelar",callback_data="cancel")
    ]])

@onlyOwner
async def deleteAssignmentCmd(update:Update,context:ContextTypes.DEFAULT_TYPE):
    """ comando /borrar id """
    if not context.args or not context.args[0].isdigit():return await update.message.reply_text("uso: /borrar id (el id sale en /lista)")
    a=db.getAssignment(int(context.args[0]))
    if a is None:return await update.message.reply_text("no existe esa entrega")
    due=datetime.strptime(a["dueAt"],"%Y-%m-%d %H:%M")
    await update.message.reply_text(
        f"borrar la entrega #{a['id']}?\n[{a['category']}] {a['course']} - {a['title']}\n{parsing.formatDate(due)}",
        reply_markup=confirmKeyboard("delA",a["id"])
    )

@onlyOwner
async def deleteCourseCmd(update:Update,context:ContextTypes.DEFAULT_TYPE):
    """ comando /borrarcurso curso """
    text=" ".join(context.args)
    if not text:return await update.message.reply_text("uso: /borrarcurso nombre o alias del curso")
    course,error=resolveCourse(text)
    if error:return await update.message.reply_text(error)
    count=db.countCourseAssignments(course["id"])
    await update.message.reply_text(
        f"borrar el curso '{course['name']}'?\nse borraran tambien {count} entrega(s), sus avisos y sus alias. no se puede deshacer",
        reply_markup=confirmKeyboard("delC",course["id"])
    )

@onlyOwner
async def confirmCallback(update:Update,context:ContextTypes.DEFAULT_TYPE):
    """ responde a los botones de confirmar o cancelar """
    query=update.callback_query
    await query.answer()
    if query.data=="cancel":return await query.edit_message_text("cancelado, no se borro nada")
    action,itemId=query.data.split(":")
    deleted=db.deleteAssignment(int(itemId)) if action=="delA" else db.deleteCourse(int(itemId))
    await query.edit_message_text("borrado" if deleted else "ya no existia")

def main():
    """ punto de entrada del bot """
    db.initDb()
    fillMissingReminders()
    app=Application.builder().token(token).build()
    app.add_handler(CommandHandler("start",start))
    app.add_handler(CommandHandler("curso",addCourseCmd))
    app.add_handler(CommandHandler("alias",addAliasCmd))
    app.add_handler(CommandHandler("cursos",listCoursesCmd))
    app.add_handler(CommandHandler("nueva",newAssignmentCmd))
    app.add_handler(CommandHandler("lista",listPendingCmd))
    app.add_handler(CommandHandler("hecho",doneCmd))
    app.add_handler(CommandHandler("borrar",deleteAssignmentCmd))
    app.add_handler(CommandHandler("borrarcurso",deleteCourseCmd))
    app.add_handler(CallbackQueryHandler(confirmCallback,pattern=r"^(delA:\d+|delC:\d+|cancel)$"))
    app.job_queue.run_repeating(checkReminders,interval=60,first=5)
    app.run_polling()

if __name__=="__main__":main()