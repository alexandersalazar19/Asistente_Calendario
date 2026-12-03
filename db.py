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
                name TEXT NOT NULL UNIQUE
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