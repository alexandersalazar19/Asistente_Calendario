import os
import hmac
from flask import Flask,jsonify,redirect,render_template,render_template_string,request,session,url_for
from dotenv import load_dotenv
import db

load_dotenv()
password=os.getenv("WEB_PASSWORD")
secret=os.getenv("WEB_SECRET")
if not password or not secret:raise SystemExit("faltan WEB_PASSWORD y WEB_SECRET en el .env")

app=Flask(__name__)
app.secret_key=secret
app.config.update(SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SAMESITE="Lax",PERMANENT_SESSION_LIFETIME=60*60*24*30)

loginPage="""<!doctype html><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Acceso</title>
<style>body{font-family:system-ui,sans-serif;display:grid;place-items:center;height:100vh;margin:0;background:#0f172a;color:#e2e8f0}
form{display:grid;gap:12px;width:min(320px,86vw)}input,button{padding:12px;border-radius:10px;border:0;font-size:16px}
button{background:#3b82f6;color:#fff;font-weight:600}p{color:#f87171;margin:0}</style>
<form method="post"><h2>Asistente de Calendario</h2>
<input type="password" name="password" placeholder="contraseña" autofocus>
<button>Entrar</button>{% if error %}<p>{{ error }}</p>{% endif %}</form>"""

@app.route("/login",methods=["GET","POST"])
def login():
    """ pantalla de acceso con contraseña """
    error=None
    if request.method=="POST":
        if hmac.compare_digest(request.form.get("password","").encode(),password.encode()):
            session["ok"]=True
            session.permanent=True
            return redirect(url_for("index"))
        error="contraseña incorrecta"
    return render_template_string(loginPage,error=error)

@app.route("/")
def index():
    """ pagina principal del calendario """
    if not session.get("ok"):return redirect(url_for("login"))
    return render_template("index.html")

def shortNames():
    """ diccionario curso -> alias mas corto (o el nombre si no tiene alias) """
    names={}
    for c in db.getCourses():
        aliases=[a.strip() for a in (c["aliases"] or "").split(",") if a.strip()]
        names[c["name"]]=min(aliases,key=len) if aliases else c["name"]
    return names

@app.route("/api/events")
def events():
    """ entrega las entregas y dias sin clases en formato de calendario """
    if not session.get("ok"):return jsonify([]),401
    short=shortNames()
    items=[]
    for a in db.getAllAssignments():
        items.append({
            "id":f"a{a['id']}","title":f"{a['course']}: {a['title']}","start":a["dueAt"].replace(" ","T"),
            "extendedProps":{"kind":a["category"],"course":a["course"],"short":short.get(a["course"],a["course"]),"done":bool(a["done"]),"weight":a["weight"],"num":a["id"]}
        })
    for n in db.getAllNoClass():
        alias=short.get(n["course"],n["course"])
        title=f"🚫 Sin Clases {alias}" if n["kind"]=="sinclase" else f"💻 Clase Virtual {alias}"
        items.append({
            "id":f"n{n['id']}","title":title,"start":n["date"],"allDay":True,
            "extendedProps":{"kind":n["kind"],"course":n["course"],"short":alias,"done":False,"reason":n["reason"],"dayId":n["id"]}
        })
    return jsonify(items)

@app.route("/api/day/<int:dayId>",methods=["DELETE"])
def deleteDay(dayId):
    """ borra un dia sin clases o virtual """
    if not session.get("ok"):return jsonify({"ok":False}),401
    return jsonify({"ok":db.deleteNoClass(dayId)>0})

if __name__=="__main__":app.run(host=os.getenv("WEB_HOST","127.0.0.1"),port=8000)