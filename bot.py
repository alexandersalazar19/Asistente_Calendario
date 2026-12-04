import os
import logging
from datetime import datetime
from functools import wraps
from dotenv import load_dotenv
from telegram import BotCommand,InlineKeyboardButton,InlineKeyboardMarkup,Update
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

helpText=(
    "comandos disponibles\n\n"
    "ENTREGAS\n"
    "/nueva curso | titulo | categoria | fecha | peso\n"
    "  ej: /nueva QA | Lab 3 | lab | 10/12/2026 11:45 pm | 5\n"
    "  (el peso es opcional; sin hora se usa 11:59 pm)\n"
    "/lista - pendientes ordenadas por fecha\n"
    "/editar id | campo | valor - cambiar titulo, fecha, categoria, peso, curso o estado\n"
    "  ej: /editar 5 | fecha | viernes 18 de diciembre 8am\n"
    "/hecho id - marcar una entrega como hecha\n"
    "/borrar id - borrar una entrega (pide confirmacion)\n\n"
    "CURSOS\n"
    "/curso nombre | alias1,alias2\n"
    "  ej: /curso Sistemas Operativos | SO\n"
    "/alias curso | alias1,alias2 - agregar alias a un curso\n"
    "/cursos - ver cursos y sus alias\n"
    "/borrarcurso curso - borra el curso y sus entregas (pide confirmacion)\n"
    "en cualquier comando el curso se puede escribir con su nombre o su alias\n\n"
    "SIN CLASES\n"
    "/sinclase curso | fecha | motivo - avisar que no hay clases\n"
    "  ej: /sinclase QA | 11/12/2026 | feriado\n"
    "/virtual curso | fecha | motivo - no hay clase presencial pero si virtual\n"
    "  ej: /virtual QA | 11/12/2026 | revisiones\n"
    f"  (te aviso la noche anterior, a las {reminders.noClassReminderHour}:00 hrs)\n"
    "/sinclases - ver los proximos dias sin clases\n"
    "/borrarsinclase id - borrar un dia sin clases (pide confirmacion)\n\n"
    "CATEGORIAS (se reconocen sinonimos)\n"
    "tarea: lab, foro, lectura, video, resumen, ensayo\n"
    "examen: parcial, quiz, prueba\n"
    "proyecto: avance, etapa\n"
    "revision: reunion, defensa, presentacion\n"
    "otro: lo que no encaje en las anteriores\n\n"
    "FECHAS\n"
    "10/12/2026 | 10/12/2026 8:00 am | viernes 18 de diciembre 8am | en 2 horas\n\n"
    "AVISOS\n"
    f"automaticos a las {reminders.reminderHour}:00 am segun la categoria, y {reminders.hoursBefore} hora antes\n"
)

newUsage=(
    "uso: /nueva curso | titulo | categoria | fecha | peso (opcional)\n"
    "ejemplo: /nueva QA | Lab 3 | tarea | 10/12/2026 11:45 pm | 5"
)

courseUsage=(
    "uso: /curso nombre | alias1,alias2 (alias opcional)\n"
    "ejemplo: /curso Aseguramiento de la Calidad del Software | QA"
)

noClassUsage=(
    "uso: /sinclase curso | fecha | motivo (opcional)\n"
    "ejemplo: /sinclase QA | 11/12/2026 | feriado"
)

virtualUsage=(
    "uso: /virtual curso | fecha | motivo (opcional)\n"
    "ejemplo: /virtual QA | 11/12/2026 | lluvia"
)

dayKinds={"sinclase":"sin clases","virtual":"clase virtual"}

editUsage=(
    "uso: /editar id | campo | valor (puedes repetir campo y valor)\n"
    "campos: titulo, fecha, categoria, peso, curso, estado\n"
    "ejemplos:\n"
    "/editar 5 | fecha | viernes 18 de diciembre 8am\n"
    "/editar 5 | titulo | Lab 4 | peso | 10\n"
    "/editar 5 | peso | ninguno\n"
    "/editar 5 | estado | pendiente"
)

fieldAliases={
    "titulo":"title","nombre":"title",
    "fecha":"dueAt",
    "categoria":"category","tipo":"category",
    "peso":"weight",
    "curso":"courseId",
    "estado":"done"
}

deleters={"delA":db.deleteAssignment,"delC":db.deleteCourse,"delN":db.deleteNoClass}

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
    await update.message.reply_text("Hola! Soy tu asistente de calendario\nEscribe /help para ver los comandos")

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

def buildNoClassText(n,day):
    """ arma el texto del aviso de sin clases o clase virtual """
    delta=(day-datetime.now().date()).days
    when="mañana" if delta==1 else ("hoy" if delta==0 else "el "+parsing.formatDay(day))
    reasonText=f"\nmotivo: {n['reason']}" if n["reason"] else ""
    if n["kind"]=="virtual":return f"💻 {when} la clase de {n['course']} es virtual\n{parsing.formatDay(day)}{reasonText}"
    return f"📢 {when} no hay clases de {n['course']}\n{parsing.formatDay(day)}{reasonText}"

def fillMissingReminders():
    """ genera avisos para entregas viejas que no tienen """
    for a in db.getAssignmentsWithoutReminders():
        due=datetime.strptime(a["dueAt"],"%Y-%m-%d %H:%M")
        db.addReminders(a["id"],reminders.buildReminders(a["category"],due))

async def checkReminders(context:ContextTypes.DEFAULT_TYPE):
    """ revisa cada minuto si hay avisos por enviar """
    now=datetime.now()
    nowText=now.strftime("%Y-%m-%d %H:%M")

    # avisos de entregas
    for r in db.getDueReminders(nowText):
        due=datetime.strptime(r["dueAt"],"%Y-%m-%d %H:%M")

        # si ya esta hecha o ya vencio, se descarta sin enviar
        if r["done"] or due<now:
            db.markReminderSent(r["id"])
            continue

        await context.bot.send_message(chat_id=ownerId,text=buildReminderText(r,due))
        db.markReminderSent(r["id"])

    # avisos de dias sin clases
    for n in db.getDueNoClassReminders(nowText):
        day=datetime.strptime(n["date"],"%Y-%m-%d").date()
        if day>=now.date():await context.bot.send_message(chat_id=ownerId,text=buildNoClassText(n,day))
        db.markNoClassSent(n["id"])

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
    deleted=deleters[action](int(itemId))
    await query.edit_message_text("borrado" if deleted else "ya no existia")

@onlyOwner
async def helpCmd(update:Update,context:ContextTypes.DEFAULT_TYPE):
    """ comando /help """
    await update.message.reply_text(helpText)

async def saveDayStatus(update:Update,kind):
    """ guarda un dia sin clases o con clase virtual y programa su aviso """
    usage=noClassUsage if kind=="sinclase" else virtualUsage
    raw=update.message.text.split(" ",1)
    if len(raw)<2:return await update.message.reply_text(usage)
    parts=[p.strip() for p in raw[1].split("|")]
    if len(parts)<2:return await update.message.reply_text(usage)

    # validar curso y fecha
    course,error=resolveCourse(parts[0])
    if error:return await update.message.reply_text(error)
    date=parsing.parseDate(parts[1])
    if date is None:return await update.message.reply_text(f"no entendi la fecha '{parts[1]}'")
    day=date.date()
    if day<datetime.now().date():return await update.message.reply_text("esa fecha ya paso")

    # guardar y programar el aviso de la noche anterior
    reason=parts[2] if len(parts)>2 and parts[2] else None
    remindAt=reminders.buildNoClassReminder(day)
    remindText=remindAt.strftime("%Y-%m-%d %H:%M") if remindAt else None
    noClassId=db.addNoClass(course["id"],day.strftime("%Y-%m-%d"),reason,remindText,kind)
    if noClassId is None:return await update.message.reply_text("ese dia ya estaba registrado para ese curso")

    reasonText=f"\nmotivo: {reason}" if reason else ""
    noticeText="aviso: "+remindAt.strftime("%d/%m %I:%M %p") if remindAt else "sin aviso (la fecha esta muy cerca)"
    await update.message.reply_text(f"guardado #{noClassId}\n{dayKinds[kind]} - {course['name']}\n{parsing.formatDay(day)}{reasonText}\n\n{noticeText}")

@onlyOwner
async def noClassCmd(update:Update,context:ContextTypes.DEFAULT_TYPE):
    """ comando /sinclase curso | fecha | motivo """
    await saveDayStatus(update,"sinclase")

@onlyOwner
async def virtualCmd(update:Update,context:ContextTypes.DEFAULT_TYPE):
    """ comando /virtual curso | fecha | motivo """
    await saveDayStatus(update,"virtual")

@onlyOwner
async def listNoClassCmd(update:Update,context:ContextTypes.DEFAULT_TYPE):
    """ comando /sinclases """
    rows=db.getUpcomingNoClass(datetime.now().strftime("%Y-%m-%d"))
    if not rows:return await update.message.reply_text("no hay dias sin clases registrados")
    lines=[]
    for r in rows:
        day=datetime.strptime(r["date"],"%Y-%m-%d").date()
        reasonText=f" - {r['reason']}" if r["reason"] else ""
        lines.append(f"#{r['id']} [{dayKinds[r['kind']]}] {parsing.formatDay(day)} - {r['course']}{reasonText}")
    await update.message.reply_text("\n".join(lines))

@onlyOwner
async def deleteNoClassCmd(update:Update,context:ContextTypes.DEFAULT_TYPE):
    """ comando /borrarsinclase id """
    if not context.args or not context.args[0].isdigit():return await update.message.reply_text("uso: /borrarsinclase id (el id sale en /sinclases)")
    n=db.getNoClass(int(context.args[0]))
    if n is None:return await update.message.reply_text("no existe ese dia sin clases")
    day=datetime.strptime(n["date"],"%Y-%m-%d").date()
    await update.message.reply_text(
        f"borrar este dia ({dayKinds[n['kind']]}) #{n['id']}?\n{n['course']} - {parsing.formatDay(day)}",
        reply_markup=confirmKeyboard("delN",n["id"])
    )

def parseEdit(field,value,oldDue):
    """ convierte un campo y su valor en (columna,valor,error) """
    column=fieldAliases.get(parsing.removeAccents(field.lower()))
    if column is None:return None,None,f"campo desconocido '{field}'\n\n{editUsage}"
    if not value:return None,None,f"falta el valor de '{field}'"
    word=parsing.removeAccents(value.lower())

    if column=="title":return column,value,None
    if column=="category":return column,parsing.parseCategory(value),None

    if column=="dueAt":
        date=parsing.parseDate(value)
        if date is None:return None,None,f"no entendi la fecha '{value}'"
        if not parsing.hasTime(value):date=date.replace(hour=oldDue.hour,minute=oldDue.minute)
        return column,date,None

    if column=="weight":
        if word in ("ninguno","quitar","-"):return column,None,None
        weight=parsing.parseWeight(value)
        return (column,weight,None) if weight is not None else (None,None,f"peso invalido '{value}'")

    if column=="courseId":
        course,error=resolveCourse(value)
        return (column,course,None) if course else (None,None,error)

    # estado
    if word in ("hecha","hecho","listo","si"):return column,1,None
    if word in ("pendiente","no"):return column,0,None
    return None,None,"estado: usa hecha o pendiente"

def toDbValue(column,value):
    """ convierte el valor interpretado al formato que guarda la base de datos """
    if column=="dueAt":return value.strftime("%Y-%m-%d %H:%M")
    if column=="courseId":return value["id"]
    return value

@onlyOwner
async def editCmd(update:Update,context:ContextTypes.DEFAULT_TYPE):
    """ comando /editar id | campo | valor | campo | valor """
    raw=update.message.text.split(" ",1)
    parts=[p.strip() for p in raw[1].split("|")] if len(raw)>1 else []
    if len(parts)<3 or len(parts)%2==0 or not parts[0].isdigit():return await update.message.reply_text(editUsage)
    a=db.getAssignment(int(parts[0]))
    if a is None:return await update.message.reply_text("no existe esa entrega")
    oldDue=datetime.strptime(a["dueAt"],"%Y-%m-%d %H:%M")

    # interpretar todos los cambios antes de aplicar alguno
    changes={}
    for i in range(1,len(parts),2):
        column,value,error=parseEdit(parts[i],parts[i+1],oldDue)
        if error:return await update.message.reply_text(error)
        changes[column]=value
    db.updateAssignment(a["id"],{c:toDbValue(c,v) for c,v in changes.items()})

    # recalcular avisos si cambio algo que los afecta
    updated=db.getAssignment(a["id"])
    due=datetime.strptime(updated["dueAt"],"%Y-%m-%d %H:%M")
    recalculated=any(c in changes for c in ("dueAt","category","done"))
    items=[]
    if recalculated:
        items=[] if updated["done"] else reminders.buildReminders(updated["category"],due)
        db.replaceReminders(a["id"],items)

    # resumen del resultado
    weightText=f" ({updated['weight']:g}%)" if updated["weight"] is not None else ""
    text=f"actualizada #{updated['id']}\n[{updated['category']}] {updated['course']} - {updated['title']}{weightText}\n{parsing.formatDate(due)}"
    if updated["done"]:text+="\nestado: hecha"
    if recalculated and not updated["done"]:text+="\n\n"+describeReminders(items)
    if due<datetime.now() and not updated["done"]:text+="\nojo: esa fecha ya paso"
    await update.message.reply_text(text)

async def setupCommands(app:Application):
    """ registra el menu de comandos que aparece al escribir / """
    await app.bot.set_my_commands([
        BotCommand("lista","ver entregas pendientes"),
        BotCommand("nueva","guardar una entrega nueva"),
        BotCommand("hecho","marcar una entrega como hecha"),
        BotCommand("editar","editar una entrega"),
        BotCommand("borrar","borrar una entrega"),
        BotCommand("cursos","ver tus cursos y alias"),
        BotCommand("curso","agregar un curso"),
        BotCommand("alias","agregar alias a un curso"),
        BotCommand("borrarcurso","borrar un curso"),
        BotCommand("sinclase","avisar que no hay clases"),
        BotCommand("sinclases","ver dias sin clases"),
        BotCommand("borrarsinclase","borrar un dia sin clases"),
        BotCommand("virtual","avisar que una clase es virtual"),
        BotCommand("borrarvirtual","borrar un dia con clases virtuales"),
        BotCommand("help","ver todos los comandos")
    ])

def main():
    """ punto de entrada del bot """
    db.initDb()
    fillMissingReminders()
    app=Application.builder().token(token).post_init(setupCommands).build()
    app.add_handler(CommandHandler(["help","ayuda"],helpCmd))
    app.add_handler(CommandHandler("start",start))
    app.add_handler(CommandHandler("curso",addCourseCmd))
    app.add_handler(CommandHandler("alias",addAliasCmd))
    app.add_handler(CommandHandler("cursos",listCoursesCmd))
    app.add_handler(CommandHandler("nueva",newAssignmentCmd))
    app.add_handler(CommandHandler("lista",listPendingCmd))
    app.add_handler(CommandHandler("hecho",doneCmd))
    app.add_handler(CommandHandler("borrar",deleteAssignmentCmd))
    app.add_handler(CommandHandler("borrarcurso",deleteCourseCmd))
    app.add_handler(CommandHandler("sinclase",noClassCmd))
    app.add_handler(CommandHandler("sinclases",listNoClassCmd))
    app.add_handler(CommandHandler("virtual",virtualCmd))
    app.add_handler(CommandHandler(["borrarsinclase","borrarvirtual"],deleteNoClassCmd))
    app.add_handler(CommandHandler("editar",editCmd))
    app.add_handler(CallbackQueryHandler(confirmCallback,pattern=r"^(delA:\d+|delC:\d+|delN:\d+|cancel)$"))
    app.job_queue.run_repeating(checkReminders,interval=60,first=5)
    app.run_polling()

if __name__=="__main__":main()