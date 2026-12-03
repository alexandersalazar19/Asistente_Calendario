import sqlite3
from pathlib import Path

dbPath=Path(__file__).parent/"calendario.db"

def getConnection():
    """ abre la conexion a la base de datos """
    conn=sqlite3.connect(dbPath)
    conn.row_factory=sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    return conn

def initDb():
    """ crea las tablas si no existen """
    with getConnection() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS courses(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE COLLATE NOCASE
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
                reason TEXT
            );
        """)

def addCourse(name):
    """ agrega un curso (si ya existe lo ignora) """
    with getConnection() as conn:
        conn.execute("INSERT OR IGNORE INTO courses(name) VALUES(?)",(name.strip(),))

def getCourses():
    """ devuelve todos los cursos """
    with getConnection() as conn:
        return conn.execute("SELECT * FROM courses ORDER BY name").fetchall()

def findCourses(text):
    """ busca cursos por nombre exacto o parcial """
    with getConnection() as conn:
        exact=conn.execute("SELECT * FROM courses WHERE name=?",(text.strip(),)).fetchall()
        if exact:return exact
        return conn.execute("SELECT * FROM courses WHERE name LIKE ?",(f"%{text.strip()}%",)).fetchall()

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