# Asistente de Calendario

Bot de Telegram y página web para llevar las entregas, exámenes, proyectos y días sin clases de la universidad/colegio, con recordatorios que se adaptan al tiempo que queda.

## Por qué existe

Cada curso y cada profesor reparte las asignaciones a su manera (tareas, foros, avances de proyecto, revisiones, exámenes), y apuntarlas una por una da pereza, así que a veces se olvidan. Este proyecto permite registrarlas en segundos desde el celular y se encarga de avisar a tiempo.

## Características

**Bot de Telegram**
- Cursos con alias: escribes `QA` en vez del nombre completo.
- Entregas con categorías fijas (tarea, proyecto, examen, revisión, otro). Se reconocen sinónimos: "lab", "foro" o "ensayo" son tareas; "parcial" o "quiz", exámenes.
- Fechas en lenguaje natural: `10/12/2026 11:45 pm`, `viernes 18 de diciembre 8am`, `en 2 horas`. Sin hora se usa las 11:55 p. m.
- Recordatorios adaptativos: solo se programan los avisos que aún tienen sentido según el tiempo restante.
- Días sin clases y clases virtuales, con aviso la noche anterior.
- Edición de entregas con recálculo de avisos, y borrado con confirmación mediante botones.
- Responde únicamente a su dueño.

**Página web**
- Calendario en vistas de mes, semana y lista, con filtros por categoría y curso.
- Vista móvil con puntos de color por día y tarjetas con el detalle.
- Detalle de cada actividad, borrado de días sin clases o virtuales, modo oscuro y acceso con contraseña.

## Comandos

| Comando | Qué hace |
|---|---|
| `/nueva curso \| título \| categoría \| fecha \| peso` | Guarda una entrega (el peso es opcional) |
| `/lista` | Pendientes ordenadas por fecha |
| `/editar id \| campo \| valor` | Cambia título, fecha, categoría, peso, curso o estado |
| `/hecho id` · `/borrar id` | Marca como hecha o borra (pide confirmación) |
| `/curso nombre \| alias1,alias2` | Agrega un curso con alias opcionales |
| `/alias curso \| alias1,alias2` | Agrega alias a un curso |
| `/cursos` · `/borrarcurso curso` | Lista los cursos o borra uno con sus entregas |
| `/sinclase curso \| fecha \| motivo` | Registra un día sin clases |
| `/virtual curso \| fecha \| motivo` | Registra un día con clase virtual |
| `/sinclases` · `/borrarsinclase id` | Lista o borra esos días |
| `/help` | Muestra todos los comandos |

## Recordatorios

Los avisos de días llegan a las 8:00 a.m. y siempre hay uno 1 hora antes.

| Categoría | Días antes |
|---|---|
| examen | 14, 7, 5, 3, 2, 1 |
| proyecto, revisión | 7, 5, 3, 2, 1 |
| tarea, otro | 3, 1 |

Si algo se registra con poco margen, se omiten los avisos que ya pasaron. Los días sin clases y virtuales avisan a las 8:00 p. m. del día anterior.

## Tecnologías

Python · python-telegram-bot (con job queue) · SQLite (modo WAL) · dateparser · Flask · FullCalendar · systemd

## Instalación

Requiere Python 3.10 o superior (probado en 3.14).

```bash
git clone https://github.com/alexandersalazar19/Asistente_Calendario
cd Asistente_Calendario
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env    # y completa los valores
```

1. Crea el bot con [@BotFather](https://t.me/BotFather) y copia el token.
2. Obtén tu id numérico con [@userinfobot](https://t.me/userinfobot).
3. Completa el `.env` (ver `.env.example`).

## Ejecución

A mano, en dos terminales:

```bash
python bot.py
python web.py
```

Como servicios de systemd (Linux), para que arranquen solos y se reinicien si fallan:

```bash
bash deploy/install.sh
```

Para ver los logs: `journalctl -u asistente-calendario -f` (y `-web` para la página).

## Estructura

```
bot.py            bot de Telegram: comandos, avisos y revisor periódico
web.py            servidor Flask: login, API de eventos y página
db.py             acceso a SQLite y migraciones sencillas
parsing.py        fechas, categorías y pesos
reminders.py      reglas de avisos
templates/        página del calendario
deploy/           servicios de systemd e instalador
```

## Decisiones de diseño

- **Avisos en la base de datos, no en memoria:** un revisor corre cada minuto. Si el bot estuvo apagado, al volver envía los avisos pendientes y descarta los de entregas ya vencidas o hechas.
- **Categoría fija y título libre:** cada curso nombra las cosas distinto, pero la categoría permite filtrar.
- **Bot y web separados:** comparten la misma base de datos (SQLite en modo WAL) y se pueden desplegar juntos o por separado.
- **Migraciones mínimas:** `ensureColumn` agrega columnas nuevas sin perder datos.

## Seguridad

- El bot ignora a cualquiera que no sea `OWNER_ID`.
- La web exige contraseña y firma la sesión con `WEB_SECRET`. Para usarla fuera de casa se recomienda una VPN privada como Tailscale; no la expongas a internet sin HTTPS.
- El `.env` y la base de datos están en `.gitignore`.

## Hoja de ruta

- Registrar entregas pegando el enunciado en texto libre (extracción con IA o reglas)
- Resumen diario y semanal
- Despliegue en un servidor propio
- Pruebas automáticas