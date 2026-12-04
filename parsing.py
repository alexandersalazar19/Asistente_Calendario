import re
import unicodedata
import dateparser

categoryWords={
    "examen":["examen","parcial","quiz","prueba"],
    "revision":["revision","reunion","defensa","presentacion"],
    "proyecto":["proyecto","avance","etapa"],
    "tarea":["tarea","lab","foro","lectura","video","resumen","ensayo","asignacion"]
}

weekdays=["lunes","martes","miércoles","jueves","viernes","sábado","domingo"]

def formatDate(date):
    """ formato de fecha para mostrar, con dia de la semana """
    return f"{weekdays[date.weekday()]} "+date.strftime("%d/%m/%Y %I:%M %p")

def formatDay(day):
    """ formato de dia (sin hora) con dia de la semana """
    return f"{weekdays[day.weekday()]} "+day.strftime("%d/%m/%Y")

def removeAccents(text):
    """ quita las tildes de un texto """
    return "".join(c for c in unicodedata.normalize("NFD",text) if unicodedata.category(c)!="Mn")

def parseCategory(text):
    """ convierte lo que escribio el usuario en una categoria fija """
    clean=removeAccents(text.lower())
    for category,words in categoryWords.items():
        if any(w in clean for w in words):return category
    return "otro"

def hasTime(text):
    """ indica si el texto trae una hora """
    return re.search(r"\d{1,2}:\d{2}|\d\s*(am|pm|a\.m|p\.m)|en\s+\d+\s*(minuto|hora)",text.lower()) is not None

def parseDate(text):
    """ convierte texto en fecha, si no trae hora usa las 23:59 """
    settings={"DATE_ORDER":"DMY","PREFER_DATES_FROM":"future"}
    date=dateparser.parse(text,languages=["es"],settings=settings)
    if date is None:return None
    if not hasTime(text):date=date.replace(hour=23,minute=59)
    return date.replace(second=0,microsecond=0)

def parseWeight(text):
    """ convierte '15' o '15%' en numero, o None si no sirve """
    try:return float(text.replace("%","").strip())
    except ValueError:return None