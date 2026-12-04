import sqlite3
from pathlib import Path

dbPath=Path(__file__).parent/"calendario.db"

editableColumns=("courseId","title","category","dueAt","weight","done")

def getConnection():
    """ abre la conexion a la base de datos """
    conn=sqlite3.connect(dbPath)
    conn.row_factory=sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA journal_mode=WAL")
    return conn

def ensureColumn(conn,table,column,definition):
    """ agrega una columna si la tabla aun no la tiene (migracion simple) """
    columns=[r["name"] for r in conn.execute(f"PRAGMA table_info({table})")]
    if column not in columns:conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")

def initDb():
    """ crea las tablas si no existen """
    with getConnection() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS courses(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE COLLATE NOCASE
            );

            CREATE TABLE IF NOT EXISTS courseAliases(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                courseId INTEGER NOT NULL REFERENCES courses(id),
                alias TEXT NOT NULL UNIQUE COLLATE NOCASE
            );

            CREATE TABLE IF NOT EXISTS assignments(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                courseId INTEGER NOT NULL REFERENCES courses(id),
                title TEXT NOT NULL,
                category TEXT NOT NULL CHECK(category IN('tarea','proyecto','examen','revision','otro')),
                dueAt TEXT NOT NULL,
                weight REAL,
                parentId INTEGER REFERENCES assignments(id),
                done INTEGER NOT NULL DEFAULT 0,
                createdAt TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS noClass(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                courseId INTEGER NOT NULL REFERENCES courses(id),
                date TEXT NOT NULL,
                reason TEXT,
                remindAt TEXT,
                sent INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS reminders(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                assignmentId INTEGER NOT NULL REFERENCES assignments(id),
                remindAt TEXT NOT NULL,
                kind TEXT NOT NULL,
                sent INTEGER NOT NULL DEFAULT 0
            );
        """)
        ensureColumn(conn,"noClass","remindAt","TEXT")
        ensureColumn(conn,"noClass","sent","INTEGER NOT NULL DEFAULT 0")
        ensureColumn(conn,"noClass","kind","TEXT NOT NULL DEFAULT 'sinclase'")
        conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idxNoClass ON noClass(courseId,date)")

def addCourse(name):
    """ agrega un curso (si ya existe lo ignora) y devuelve su id """
    with getConnection() as conn:
        conn.execute("INSERT OR IGNORE INTO courses(name) VALUES(?)",(name.strip(),))
        return conn.execute("SELECT id FROM courses WHERE name=?",(name.strip(),)).fetchone()["id"]

def addAlias(courseId,alias):
    """ agrega un alias a un curso, devuelve False si ya existia """
    with getConnection() as conn:
        cur=conn.execute("INSERT OR IGNORE INTO courseAliases(courseId,alias) VALUES(?,?)",(courseId,alias.strip()))
        return cur.rowcount>0

def getCourses():
    """ devuelve los cursos con sus alias en una sola cadena """
    with getConnection() as conn:
        return conn.execute("""
            SELECT c.id,c.name,GROUP_CONCAT(a.alias,', ') AS aliases
            FROM courses c LEFT JOIN courseAliases a ON a.courseId=c.id
            GROUP BY c.id ORDER BY c.name
        """).fetchall()

def findCourses(text):
    """ busca cursos por nombre o alias, primero exacto y luego parcial """
    text=text.strip()
    with getConnection() as conn:
        exact=conn.execute("""
            SELECT DISTINCT c.* FROM courses c
            LEFT JOIN courseAliases a ON a.courseId=c.id
            WHERE c.name=? OR a.alias=?
        """,(text,text)).fetchall()
        if exact:return exact
        return conn.execute("""
            SELECT DISTINCT c.* FROM courses c
            LEFT JOIN courseAliases a ON a.courseId=c.id
            WHERE c.name LIKE ? OR a.alias LIKE ?
        """,(f"%{text}%",f"%{text}%")).fetchall()

def addAssignment(courseId,title,category,dueAt,weight=None):
    """ guarda una entrega y devuelve su id """
    with getConnection() as conn:
        cur=conn.execute(
            "INSERT INTO assignments(courseId,title,category,dueAt,weight) VALUES(?,?,?,?,?)",
            (courseId,title,category,dueAt,weight)
        )
        return cur.lastrowid

def getPending():
    """ devuelve las entregas pendientes ordenadas por fecha """
    with getConnection() as conn:
        return conn.execute("""
            SELECT a.id,a.title,a.category,a.dueAt,a.weight,c.name AS course
            FROM assignments a JOIN courses c ON c.id=a.courseId
            WHERE a.done=0 ORDER BY a.dueAt
        """).fetchall()

def markDone(assignmentId):
    """ marca una entrega como hecha, devuelve cuantas filas cambio """
    with getConnection() as conn:
        cur=conn.execute("UPDATE assignments SET done=1 WHERE id=?",(assignmentId,))
        return cur.rowcount

def addReminders(assignmentId,items):
    """ guarda los avisos de una entrega, items es una lista de (fecha,tipo) """
    rows=[(assignmentId,remindAt.strftime("%Y-%m-%d %H:%M"),kind) for remindAt,kind in items]
    with getConnection() as conn:
        conn.executemany("INSERT INTO reminders(assignmentId,remindAt,kind) VALUES(?,?,?)",rows)

def getDueReminders(nowText):
    """ avisos que ya tocan y no se han enviado """
    with getConnection() as conn:
        return conn.execute("""
            SELECT r.id,r.kind,a.title,a.category,a.dueAt,a.weight,a.done,c.name AS course
            FROM reminders r
            JOIN assignments a ON a.id=r.assignmentId
            JOIN courses c ON c.id=a.courseId
            WHERE r.sent=0 AND r.remindAt<=?
            ORDER BY r.remindAt
        """,(nowText,)).fetchall()

def markReminderSent(reminderId):
    """ marca un aviso como enviado """
    with getConnection() as conn:
        conn.execute("UPDATE reminders SET sent=1 WHERE id=?",(reminderId,))

def getAssignmentsWithoutReminders():
    """ entregas pendientes que nunca tuvieron avisos """
    with getConnection() as conn:
        return conn.execute("""
            SELECT a.id,a.category,a.dueAt FROM assignments a
            WHERE a.done=0 AND NOT EXISTS(SELECT 1 FROM reminders r WHERE r.assignmentId=a.id)
        """).fetchall()
    
def getAssignment(assignmentId):
    """ devuelve una entrega con el nombre de su curso, o None """
    with getConnection() as conn:
        return conn.execute("""
            SELECT a.id,a.title,a.category,a.dueAt,a.weight,a.done,a.courseId,c.name AS course
            FROM assignments a JOIN courses c ON c.id=a.courseId
            WHERE a.id=?
        """,(assignmentId,)).fetchone()

def deleteAssignment(assignmentId):
    """ borra una entrega con sus avisos, devuelve cuantas filas borro """
    with getConnection() as conn:
        conn.execute("DELETE FROM reminders WHERE assignmentId=?",(assignmentId,))
        conn.execute("UPDATE assignments SET parentId=NULL WHERE parentId=?",(assignmentId,))
        return conn.execute("DELETE FROM assignments WHERE id=?",(assignmentId,)).rowcount

def countCourseAssignments(courseId):
    """ cuenta las entregas de un curso """
    with getConnection() as conn:
        return conn.execute("SELECT COUNT(*) AS n FROM assignments WHERE courseId=?",(courseId,)).fetchone()["n"]

def deleteCourse(courseId):
    """ borra un curso con todo lo que depende de el """
    with getConnection() as conn:
        conn.execute("DELETE FROM reminders WHERE assignmentId IN(SELECT id FROM assignments WHERE courseId=?)",(courseId,))
        conn.execute("DELETE FROM assignments WHERE courseId=?",(courseId,))
        conn.execute("DELETE FROM noClass WHERE courseId=?",(courseId,))
        conn.execute("DELETE FROM courseAliases WHERE courseId=?",(courseId,))
        return conn.execute("DELETE FROM courses WHERE id=?",(courseId,)).rowcount

def addNoClass(courseId,day,reason,remindAt,kind="sinclase"):
    """ guarda un dia sin clases o con clase virtual, devuelve su id o None si ya existia """
    with getConnection() as conn:
        cur=conn.execute("INSERT OR IGNORE INTO noClass(courseId,date,reason,remindAt,kind) VALUES(?,?,?,?,?)",(courseId,day,reason,remindAt,kind))
        return cur.lastrowid if cur.rowcount>0 else None

def getNoClass(noClassId):
    """ devuelve un dia sin clases o virtual con el nombre del curso, o None """
    with getConnection() as conn:
        return conn.execute("""
            SELECT n.id,n.date,n.reason,n.kind,c.name AS course
            FROM noClass n JOIN courses c ON c.id=n.courseId
            WHERE n.id=?
        """,(noClassId,)).fetchone()

def getUpcomingNoClass(todayText):
    """ dias sin clases o virtuales de hoy en adelante """
    with getConnection() as conn:
        return conn.execute("""
            SELECT n.id,n.date,n.reason,n.kind,c.name AS course
            FROM noClass n JOIN courses c ON c.id=n.courseId
            WHERE n.date>=? ORDER BY n.date,c.name
        """,(todayText,)).fetchall()

def getDueNoClassReminders(nowText):
    """ avisos de sin clases o virtuales que ya tocan y no se han enviado """
    with getConnection() as conn:
        return conn.execute("""
            SELECT n.id,n.date,n.reason,n.kind,c.name AS course
            FROM noClass n JOIN courses c ON c.id=n.courseId
            WHERE n.sent=0 AND n.remindAt IS NOT NULL AND n.remindAt<=?
        """,(nowText,)).fetchall()

def getAllNoClass():
    """ devuelve todos los dias sin clases o virtuales con el nombre del curso """
    with getConnection() as conn:
        return conn.execute("""
            SELECT n.id,n.date,n.reason,n.kind,c.name AS course
            FROM noClass n JOIN courses c ON c.id=n.courseId
        """).fetchall()

def markNoClassSent(noClassId):
    """ marca un aviso de sin clases como enviado """
    with getConnection() as conn:
        conn.execute("UPDATE noClass SET sent=1 WHERE id=?",(noClassId,))

def deleteNoClass(noClassId):
    """ borra un dia sin clases, devuelve cuantas filas borro """
    with getConnection() as conn:
        return conn.execute("DELETE FROM noClass WHERE id=?",(noClassId,)).rowcount

def updateAssignment(assignmentId,changes):
    """ actualiza columnas permitidas de una entrega, devuelve cuantas filas cambio """
    columns=[c for c in changes if c in editableColumns]
    if not columns:return 0
    setText=",".join(f"{c}=?" for c in columns)
    values=[changes[c] for c in columns]+[assignmentId]
    with getConnection() as conn:
        return conn.execute(f"UPDATE assignments SET {setText} WHERE id=?",values).rowcount

def replaceReminders(assignmentId,items):
    """ borra los avisos de una entrega y guarda los nuevos """
    rows=[(assignmentId,remindAt.strftime("%Y-%m-%d %H:%M"),kind) for remindAt,kind in items]
    with getConnection() as conn:
        conn.execute("DELETE FROM reminders WHERE assignmentId=?",(assignmentId,))
        conn.executemany("INSERT INTO reminders(assignmentId,remindAt,kind) VALUES(?,?,?)",rows)

def getAllAssignments():
    """ devuelve todas las entregas con el nombre de su curso """
    with getConnection() as conn:
        return conn.execute("""
            SELECT a.id,a.title,a.category,a.dueAt,a.weight,a.done,c.name AS course
            FROM assignments a JOIN courses c ON c.id=a.courseId
        """).fetchall()