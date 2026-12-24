"""
Página web de Joako Barber hecha con Flask.

Para ejecutarla:
    1. pip install -r requirements.txt
    2. python app.py
    3. Abrir http://127.0.0.1:5000 en el navegador
       Panel del dueño: http://127.0.0.1:5000/dueno

Todos los datos de la barbería se cambian AQUÍ, en este archivo.
Las reservas, la caja y los bloqueados se guardan solos en el archivo barberia.db
"""

import hmac
import os
import re
import secrets
import sqlite3
import time
import unicodedata
from datetime import date, datetime, timedelta
from functools import wraps
from urllib.parse import quote

from flask import (Flask, flash, g, jsonify, redirect, render_template,
                   request, session, url_for)

app = Flask(__name__)


@app.url_defaults
def version_estaticos(endpoint, values):
    """Agrega ?v=... a los CSS, JS e imágenes. Así, cuando cambias un archivo,
    el navegador de los clientes baja la versión nueva y no usa la vieja guardada."""
    if endpoint == "static" and "filename" in values:
        ruta = os.path.join(app.static_folder, values["filename"])
        if os.path.isfile(ruta):
            values["v"] = int(os.path.getmtime(ruta))


# =====================================================================
# DATOS DE LA BARBERÍA  (CAMBIA aquí lo que necesites)
# =====================================================================

NEGOCIO = {
    "nombre": "Joako Barber",
    # Número de WhatsApp de Joaquín: 56 + 9 + número, sin espacios ni +
    "whatsapp": "56978013023",
    "instagram": "https://www.instagram.com/joakobarber._00/",
    "direccion": "Colbún 1379, Curicó",
    # Coordenadas exactas de la barbería (las usa el mapa y "Cómo llegar")
    "latitud": -34.98449,
    "longitud": -71.25472,
    "fecha_cursos": "diciembre 2026",
}

# Usuario del PANEL DEL DUEÑO
DUENO_USUARIO = "joakobarber"

# La contraseña y la frase secreta NO van aquí: están en el archivo secretos.py,
# que no se sube a GitHub (está en .gitignore). Mira secretos_ejemplo.py.
try:
    import secretos
except ImportError:
    secretos = None
DUENO_CLAVE = os.environ.get("CLAVE_DUENO") or getattr(secretos, "CLAVE_DUENO", "")

# Protección contra quien intente adivinar la contraseña:
# después de MAX_INTENTOS errores seguidos, se bloquea el ingreso por MINUTOS_BLOQUEO minutos
MAX_INTENTOS = 5
MINUTOS_BLOQUEO = 15

# "Mi hora" (el cliente revisa si ya tiene hora): búsquedas fallidas permitidas cada MINUTOS_BLOQUEO minutos
MAX_CONSULTAS = 10

# Frase secreta para las sesiones (también viene de secretos.py)
app.secret_key = os.environ.get("SECRET_KEY") or getattr(secretos, "SECRET_KEY", "") or secrets.token_hex(32)
app.permanent_session_lifetime = timedelta(days=7)

# Horario de atención. None = cerrado ese día
# (la última hora para reservar es 1 hora antes del cierre: cierre 23:00 -> última hora 10:00 PM)
HORARIO = {
    "lunes": ["10:00", "23:00"],
    "martes": ["10:00", "23:00"],
    "miercoles": ["10:00", "23:00"],
    "jueves": ["10:00", "23:00"],
    "viernes": ["10:00", "23:00"],
    "sabado": ["10:00", "23:00"],
    "domingo": None,
}

# Cada cuántos minutos hay una hora disponible y cuántos días se puede agendar
INTERVALO_MINUTOS = 60
DIAS_PARA_AGENDAR = 14

# Máximo de horas futuras que puede tener reservadas un mismo teléfono
MAX_RESERVAS_POR_PERSONA = 2

# Días que Joaquín NO va a atender (año-mes-día). Ej: ["2026-12-25", "2027-01-01"]
DIAS_BLOQUEADOS = []

# Servicios y precios con los que PARTE la página (salen en "La carta" y en la agenda).
# Después se cambian desde el panel del dueño, en "Servicios y precios".
# "foto" es la imagen de static/img que aparece al pasar el mouse.
# "duracion" = cuántas HORAS seguidas ocupa ese servicio en la agenda.
# Los colores (Visos y Global) duran unas 4 horas, así que al reservarlos se
# bloquean 4 horas seguidas y nadie más puede agendar en ese rango.
SERVICIOS_INICIALES = [
    {"categoria": "Barbería", "nombre": "Corte de pelo", "detalle": "Incluye cejas gratis", "precio": "$8.000", "foto": "corte3.jpg", "duracion": 1},
    {"categoria": "Barbería", "nombre": "Barba", "detalle": "Perfilado, rebaja o quitar totalmente", "precio": "$2.000", "foto": "corte4.jpg", "duracion": 1},
    {"categoria": "Barbería", "nombre": "Diseño", "detalle": "Líneas y diseños a navaja", "precio": "Consultar", "foto": "diseno2.jpg", "duracion": 1},
    {"categoria": "Color", "nombre": "Visos", "detalle": "Independiente de la cantidad que quieras", "precio": "$40.000", "foto": "corte1.jpg", "duracion": 4},
    {"categoria": "Color", "nombre": "Global", "detalle": "Color en todo el pelo: platinado, rubio y más", "precio": "$60.000", "foto": "corte5.jpg", "duracion": 4},
    {"categoria": "Color", "nombre": "Personalizado", "detalle": "Bloque de color, mitad de global, etc.", "precio": "$35.000 – $55.000", "foto": "corte6.jpg", "duracion": 1},
]

# Cursos de barbería
CURSOS = [
    {
        "nivel": "Nivel 01", "nombre": "Básico", "precio": "$80.000", "datos": "4 clases · 3 horas cada una",
        "temas": ["Para principiantes, sin experiencia", "Uso y cuidado de máquinas y tijeras",
                  "Cortes clásicos básicos", "Higiene y atención al cliente", "Práctica con modelos"],
    },
    {
        "nivel": "Nivel 02", "nombre": "Intermedio", "precio": "$120.000", "datos": "6 clases · 3 horas cada una",
        "temas": ["Requiere curso básico o experiencia", "Degradados: low, mid y high fade",
                  "Arreglo de barba", "Perfilado y terminaciones", "Práctica con modelos"],
    },
    {
        "nivel": "Nivel 03", "nombre": "Avanzado", "precio": "$150.000", "datos": "6 clases · 4 horas cada una",
        "temas": ["Para barberos con experiencia", "Diseños y cortes de tendencia",
                  "Técnicas de tijera avanzadas", "Cómo cobrar y conseguir clientes", "Certificado de aprobación"],
    },
]

# Preguntas frecuentes de los cursos: (pregunta, respuesta)
PREGUNTAS = [
    ("¿Necesito experiencia para entrar?",
     "Para el nivel básico no. Para intermedio y avanzado necesitas haber hecho el nivel anterior o demostrar experiencia."),
    ("¿Cómo reservo mi cupo?",
     "Escríbeme por WhatsApp. El cupo queda reservado al pagar un abono del 50% por transferencia, y el resto se paga el primer día de clases."),
    ("¿Tengo que llevar mis herramientas?",
     "Para el nivel básico te presto las herramientas. Para intermedio y avanzado se recomienda traer tu propio kit."),
    ("¿Entregan certificado?",
     "Sí, al terminar cada nivel recibes un certificado de participación."),
    ("¿Qué pasa si falto a una clase?",
     "Avísame con anticipación y vemos cómo recuperarla en otro horario."),
]

MENSAJE_BLOQUEADO = "No es posible agendar online con este número. Escríbele directamente a Joaquín."

# ---------------------------------------------------------------------
# RECORDATORIOS POR WHATSAPP
# ---------------------------------------------------------------------
# Dirección de la página. Se usa para el link "confirmar o cancelar" que va en el WhatsApp.
# Mientras pruebas en tu computador el link no se manda (el cliente no podría abrirlo).
# Cuando la publiques, pon aquí la dirección real. Ej: "https://joakobarber.cl"
URL_PAGINA = os.environ.get("URL_PAGINA", "http://127.0.0.1:5000")


# =====================================================================
# BASE DE DATOS (SQLite: se crea sola en el archivo barberia.db)
# =====================================================================

RUTA_BD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "barberia.db")


def crear_tablas():
    con = sqlite3.connect(RUTA_BD)
    con.executescript("""
        CREATE TABLE IF NOT EXISTS reservas (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            servicio  TEXT NOT NULL,
            precio    TEXT NOT NULL,
            fecha     TEXT NOT NULL,              -- año-mes-día
            hora      TEXT NOT NULL,              -- 10:00 (hora en que empieza)
            nombre    TEXT NOT NULL,
            telefono  TEXT NOT NULL,              -- solo números, ej: 912345678
            nota      TEXT NOT NULL DEFAULT '',
            estado    TEXT NOT NULL DEFAULT 'activa',   -- activa / cancelada
            duracion  INTEGER NOT NULL DEFAULT 1,       -- cuántas horas seguidas ocupa (color = 4)
            creada    TEXT NOT NULL
        );
        -- Una misma hora no se puede reservar dos veces
        CREATE UNIQUE INDEX IF NOT EXISTS una_reserva_por_hora
            ON reservas (fecha, hora) WHERE estado = 'activa';

        CREATE TABLE IF NOT EXISTS bloqueados (
            telefono  TEXT PRIMARY KEY,
            nombre    TEXT NOT NULL DEFAULT '',
            motivo    TEXT NOT NULL DEFAULT '',
            fecha     TEXT NOT NULL
        );

        -- Intentos fallidos de entrar al panel (por dirección IP)
        CREATE TABLE IF NOT EXISTS intentos_login (
            ip        TEXT PRIMARY KEY,
            fallidos  INTEGER NOT NULL,
            ultimo    REAL NOT NULL
        );

        -- Búsquedas fallidas en "Mi hora" (por dirección IP), para que nadie pruebe números al azar
        CREATE TABLE IF NOT EXISTS intentos_consulta (
            ip        TEXT PRIMARY KEY,
            fallidos  INTEGER NOT NULL,
            desde     REAL NOT NULL
        );

        -- Días que el dueño cierra desde el panel (no se atiende)
        CREATE TABLE IF NOT EXISTS dias_cerrados (
            fecha     TEXT PRIMARY KEY,
            motivo    TEXT NOT NULL DEFAULT ''
        );

        -- Horas que el dueño cierra en un día (ej: de 10:00 a 13:00)
        CREATE TABLE IF NOT EXISTS horas_cerradas (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            fecha     TEXT NOT NULL,
            desde     TEXT NOT NULL,
            hasta     TEXT NOT NULL,
            motivo    TEXT NOT NULL DEFAULT ''
        );

        -- Cortes que el dueño registra (lo que cobró). Sirve para la caja y la demanda.
        CREATE TABLE IF NOT EXISTS cortes (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            fecha      TEXT NOT NULL,
            hora       TEXT NOT NULL,
            servicio   TEXT NOT NULL,
            monto      INTEGER NOT NULL,
            cliente    TEXT NOT NULL DEFAULT '',
            reserva_id INTEGER                     -- si viene de una reserva de la página
        );

        -- Servicios y precios (el dueño los edita desde el panel)
        CREATE TABLE IF NOT EXISTS servicios (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            categoria  TEXT NOT NULL,
            nombre     TEXT NOT NULL,
            detalle    TEXT NOT NULL DEFAULT '',
            precio     TEXT NOT NULL,
            foto       TEXT NOT NULL,
            duracion   INTEGER NOT NULL DEFAULT 1        -- horas seguidas que ocupa (color = 4)
        );
    """)
    # La primera vez se llenan con los servicios de SERVICIOS_INICIALES
    if not con.execute("SELECT 1 FROM servicios").fetchone():
        con.executemany(
            "INSERT INTO servicios (categoria, nombre, detalle, precio, foto, duracion) VALUES (?, ?, ?, ?, ?, ?)",
            [(x["categoria"], x["nombre"], x["detalle"], x["precio"], x["foto"], x["duracion"]) for x in SERVICIOS_INICIALES],
        )
    con.commit()
    con.close()


def bd():
    """Conexión a la base de datos (una por cada visita)."""
    if "bd" not in g:
        g.bd = sqlite3.connect(RUTA_BD)
        g.bd.row_factory = sqlite3.Row
    return g.bd


@app.teardown_appcontext
def cerrar_bd(error=None):
    con = g.pop("bd", None)
    if con is not None:
        con.close()


crear_tablas()


def agregar_columnas_nuevas():
    """Agrega a la tabla reservas las columnas de los recordatorios, si todavía no las tiene."""
    con = sqlite3.connect(RUTA_BD)
    existentes = {fila[1] for fila in con.execute("PRAGMA table_info(reservas)")}
    nuevas = {
        "correo": "TEXT NOT NULL DEFAULT ''",
        "token": "TEXT NOT NULL DEFAULT ''",              # código secreto para el link de confirmar/cancelar
        "recordatorio": "INTEGER NOT NULL DEFAULT 0",     # 1 = ya se le mandó el recordatorio por WhatsApp
        "confirmacion": "TEXT NOT NULL DEFAULT ''",       # '', 'confirmada' o 'cancelo'
    }
    for nombre, tipo in nuevas.items():
        if nombre not in existentes:
            con.execute(f"ALTER TABLE reservas ADD COLUMN {nombre} {tipo}")
    con.commit()
    con.close()


agregar_columnas_nuevas()


def agregar_duracion():
    """Agrega la columna 'duracion' (horas que ocupa) a servicios y reservas, si falta.
    En las bases que ya existían, deja Global y Visos en 4 horas (los demás quedan en 1)."""
    con = sqlite3.connect(RUTA_BD)
    cols_servicios = {fila[1] for fila in con.execute("PRAGMA table_info(servicios)")}
    if "duracion" not in cols_servicios:
        con.execute("ALTER TABLE servicios ADD COLUMN duracion INTEGER NOT NULL DEFAULT 1")
        con.execute("UPDATE servicios SET duracion = 4 WHERE LOWER(nombre) IN ('global', 'visos')")
    cols_reservas = {fila[1] for fila in con.execute("PRAGMA table_info(reservas)")}
    if "duracion" not in cols_reservas:
        con.execute("ALTER TABLE reservas ADD COLUMN duracion INTEGER NOT NULL DEFAULT 1")
    con.commit()
    con.close()


agregar_duracion()


# =====================================================================
# FUNCIONES DE AYUDA
# =====================================================================

DIAS_SEMANA = ["lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo"]
DIAS_BONITOS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
         "agosto", "septiembre", "octubre", "noviembre", "diciembre"]

try:
    from zoneinfo import ZoneInfo
    ZONA = ZoneInfo("America/Santiago")
except Exception:          # si falta el paquete tzdata, usa la hora del computador
    ZONA = None


def ahora():
    return datetime.now(ZONA) if ZONA else datetime.now()


def a_minutos(hora):
    h, m = hora.split(":")
    return int(h) * 60 + int(m)


def dias_cerrados():
    """Días sin atención: los de DIAS_BLOQUEADOS + los que el dueño cierra en el panel."""
    filas = bd().execute("SELECT fecha FROM dias_cerrados").fetchall()
    return set(DIAS_BLOQUEADOS) | {f["fecha"] for f in filas}


def horas_cerradas_de():
    """Horas cerradas desde hoy en adelante: { "2026-11-02": [["10:00", "13:00"], ...] }"""
    filas = bd().execute(
        "SELECT fecha, desde, hasta FROM horas_cerradas WHERE fecha >= ? ORDER BY fecha, desde",
        (ahora().date().isoformat(),),
    ).fetchall()
    resultado = {}
    for f in filas:
        resultado.setdefault(f["fecha"], []).append([f["desde"], f["hasta"]])
    return resultado


def horas_del_dia(dia):
    """Todas las horas de atención de un día (sin importar si están reservadas)."""
    horario = HORARIO[DIAS_SEMANA[dia.weekday()]]
    if not horario or dia.isoformat() in dias_cerrados():
        return []
    rangos = [(a_minutos(a), a_minutos(b)) for a, b in horas_cerradas_de().get(dia.isoformat(), [])]
    momento = ahora()
    minimo = momento.hour * 60 + momento.minute + 30 if dia == momento.date() else -1
    horas, m = [], a_minutos(horario[0])
    while m + INTERVALO_MINUTOS <= a_minutos(horario[1]):
        # se salta la hora si choca con un rango cerrado por el dueño
        choca = any(m < hasta and m + INTERVALO_MINUTOS > desde for desde, hasta in rangos)
        if m >= minimo and not choca:
            horas.append(f"{m // 60:02d}:{m % 60:02d}")
        m += INTERVALO_MINUTOS
    return horas


def lista_servicios():
    """Los servicios guardados, agrupados por categoría (en el orden en que se crearon)."""
    filas = bd().execute(
        "SELECT * FROM servicios ORDER BY "
        "(SELECT MIN(id) FROM servicios AS s2 WHERE s2.categoria = servicios.categoria), id"
    ).fetchall()
    return [dict(f) for f in filas]


def duracion_de(servicios):
    """Cuántas horas seguidas ocupa una reserva: la mayor duración de los servicios
    elegidos (mínimo 1). Ej: Corte (1h) + Global (4h) -> 4 horas."""
    return max([int(s.get("duracion", 1) or 1) for s in servicios], default=1)


def horas_desde(hora, duracion):
    """Las horas seguidas que ocupa una reserva.
    hora='10:00', duracion=4 -> ['10:00', '11:00', '12:00', '13:00']"""
    m = a_minutos(hora)
    horas = []
    for _ in range(max(1, int(duracion or 1))):
        horas.append(f"{m // 60:02d}:{m % 60:02d}")
        m += INTERVALO_MINUTOS
    return horas


def horas_ocupadas_de(con, desde_fecha):
    """Todas las horas ya tomadas, contando que un servicio largo ocupa varias horas seguidas.
    { "2026-12-23": {"10:00", "11:00", "12:00", "13:00"}, ... }"""
    filas = con.execute(
        "SELECT fecha, hora, duracion FROM reservas WHERE estado = 'activa' AND fecha >= ?",
        (desde_fecha,),
    ).fetchall()
    ocupadas = {}
    for f in filas:
        for h in horas_desde(f["hora"], f["duracion"]):
            ocupadas.setdefault(f["fecha"], set()).add(h)
    return ocupadas


def limpiar_telefono(texto):
    """Deja solo los últimos 9 números: '+56 9 1234 5678' -> '912345678'.
    Si escriben solo 8 números (porque el +56 9 ya aparece en la página), se agrega el 9."""
    numeros = re.sub(r"\D", "", texto or "")[-9:]
    return "9" + numeros if len(numeros) == 8 else numeros


@app.template_filter("ampm")
def ampm(hora):
    """'13:00' -> '1:00 PM' · '10:00' -> '10:00 AM'"""
    try:
        h, m = (int(x) for x in hora.split(":"))
    except (ValueError, AttributeError):
        return hora
    return f"{(h % 12) or 12}:{m:02d} {'AM' if h < 12 else 'PM'}"


@app.template_filter("telefono")
def telefono_bonito(t):
    return f"+56 {t[0]} {t[1:5]} {t[5:]}" if len(t) == 9 else t


def fecha_bonita(texto, hoy):
    dia = date.fromisoformat(texto)
    nombre = f"{DIAS_BONITOS[dia.weekday()]} {dia.day} de {MESES[dia.month - 1]}"
    if dia == hoy:
        return "Hoy · " + nombre
    if dia == hoy + timedelta(days=1):
        return "Mañana · " + nombre
    return nombre


app.jinja_env.filters["fecha_corta"] = lambda t: f"{date.fromisoformat(t).day}/{date.fromisoformat(t).month}"


# --- Seguridad de los formularios del panel ---
def token_csrf():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return session["csrf"]


app.jinja_env.globals["csrf"] = token_csrf


def csrf_valido():
    enviado = request.form.get("csrf", "").encode()
    guardado = session.get("csrf", "").encode()
    return bool(guardado) and hmac.compare_digest(enviado, guardado)


def solo_dueno(funcion):
    """Las rutas con esto solo funcionan si el dueño inició sesión."""
    @wraps(funcion)
    def revisar(*args, **kwargs):
        if not session.get("dueno"):
            return redirect(url_for("dueno"))
        if not csrf_valido():
            flash("La página estaba desactualizada. Intenta de nuevo.", "error")
            return redirect(url_for("dueno"))
        return funcion(*args, **kwargs)
    return revisar


# =====================================================================
# PÁGINA PRINCIPAL
# =====================================================================

app.jinja_env.globals["url_pagina"] = URL_PAGINA.rstrip("/")


@app.route("/favicon.ico")
def favicon():
    """Ícono de la pestaña (algunos navegadores lo buscan siempre en esta dirección)."""
    return app.send_static_file("favicon.ico")


@app.route("/")
def inicio():
    # Datos que usa el JavaScript de la página (agenda, carta de precios, WhatsApp)
    servicios = [
        {**s, "foto": url_for("static", filename="img/" + s["foto"])} for s in lista_servicios()
    ]
    config_js = {
        "whatsapp": NEGOCIO["whatsapp"],
        "intervaloMinutos": INTERVALO_MINUTOS,
        "diasParaAgendar": DIAS_PARA_AGENDAR,
        "horario": HORARIO,
        "diasBloqueados": sorted(dias_cerrados()),
        "horasCerradas": horas_cerradas_de(),
        "servicios": servicios,
        "api": {"ocupadas": url_for("api_ocupadas"), "reservar": url_for("api_reservar"),
                "miHora": url_for("api_mi_hora")},
    }
    return render_template(
        "index.html",
        negocio=NEGOCIO,
        cursos=CURSOS,
        preguntas=PREGUNTAS,
        config_js=config_js,
    )


# =====================================================================
# API DE RESERVAS (la usa la agenda de la página)
# =====================================================================

def peso(n):
    """12000 -> '$12.000'"""
    return "$" + f"{n:,}".replace(",", ".")


def total_precios(precios):
    """Suma precios como '$8.000', '$35.000 – $55.000' o 'Consultar'."""
    minimo = maximo = 0
    consultar = False
    for p in precios:
        numeros = [int(re.sub(r"\D", "", x)) for x in re.findall(r"\$[\d.]+", p)]
        if not numeros:
            consultar = True
            continue
        minimo += min(numeros)
        maximo += max(numeros)
    if not maximo:
        return "Consultar"
    total = peso(minimo) if minimo == maximo else f"{peso(minimo)} – {peso(maximo)}"
    return total + (" + consultar" if consultar else "")


def precio_minimo(texto):
    """'$8.000' -> 8000 · '$35.000 – $55.000' -> 35000 · 'Consultar' -> 0"""
    numeros = re.findall(r"\$([\d.]+)", texto or "")
    return int(numeros[0].replace(".", "")) if numeros else 0


def monto_escrito(texto):
    """Lo que escribe el dueño: '10.000', '$10000' o '10000' -> 10000"""
    numeros = re.sub(r"\D", "", texto or "")
    return int(numeros) if numeros else 0


app.jinja_env.globals["precio_minimo"] = precio_minimo
app.jinja_env.filters["peso"] = peso


def error(mensaje, codigo=400):
    return jsonify(ok=False, mensaje=mensaje), codigo


@app.get("/api/ocupadas")
def api_ocupadas():
    """Horas ya reservadas. Solo fecha y hora: nunca nombres ni teléfonos.
    Un servicio largo (color) ocupa varias horas seguidas: aquí ya salen todas."""
    hoy = ahora().date().isoformat()
    ocupadas = horas_ocupadas_de(bd(), hoy)
    return jsonify({fecha: sorted(horas) for fecha, horas in ocupadas.items()})


@app.post("/api/reservar")
def api_reservar():
    datos = request.get_json(silent=True) or {}

    # Servicios elegidos (pueden ser varios, ej: corte + barba). Llegan como números de id.
    try:
        ids = {int(i) for i in datos.get("servicios") or []}
    except (TypeError, ValueError):
        ids = set()
    elegidos = [s for s in lista_servicios() if s["id"] in ids]
    if not ids or len(elegidos) != len(ids):
        return error("Ese servicio cambió. Recarga la página y elige de nuevo.")
    servicio_txt = " + ".join(s["nombre"] for s in elegidos)
    precio_txt = total_precios([s["precio"] for s in elegidos])
    nombre = str(datos.get("nombre", "")).strip()[:60]
    telefono = limpiar_telefono(str(datos.get("telefono", "")))
    nota = str(datos.get("nota", "")).strip()[:200]
    hora = str(datos.get("hora", ""))
    if len(nombre) < 2:
        return error("Escribe tu nombre.")
    if len(telefono) < 8:
        return error("Escribe un teléfono válido.")
    try:
        dia = date.fromisoformat(str(datos.get("fecha", "")))
    except ValueError:
        return error("Elige un día y una hora.")

    # Cuántas horas seguidas ocupa (color = 4). Se bloquean todas.
    dur = duracion_de(elegidos)
    bloque = horas_desde(hora, dur)

    # ¿Todas las horas del bloque existen en el horario y están dentro de los días permitidos?
    hoy = ahora().date()
    abiertas = set(horas_del_dia(dia))
    if not (hoy <= dia < hoy + timedelta(days=DIAS_PARA_AGENDAR)) or any(h not in abiertas for h in bloque):
        if dur > 1:
            return error(f"Para ese servicio se necesitan {dur} horas seguidas libres. Elige otra hora.", 409)
        return error("Esa hora ya no está disponible. Elige otra.", 409)

    con = bd()
    # ¿El número está bloqueado?
    if con.execute("SELECT 1 FROM bloqueados WHERE telefono = ?", (telefono,)).fetchone():
        return error(MENSAJE_BLOQUEADO, 403)
    # ¿Ya tiene demasiadas horas reservadas?
    activas = con.execute(
        "SELECT COUNT(*) FROM reservas WHERE telefono = ? AND estado = 'activa' AND fecha >= ?",
        (telefono, hoy.isoformat()),
    ).fetchone()[0]
    if activas >= MAX_RESERVAS_POR_PERSONA:
        return error("Ya tienes el máximo de horas reservadas. Si necesitas otra, escríbele a Joaquín.", 429)

    # ¿Alguna de las horas del bloque ya está tomada por otra reserva?
    ocupadas_dia = horas_ocupadas_de(con, hoy.isoformat()).get(dia.isoformat(), set())
    if any(h in ocupadas_dia for h in bloque):
        return error("Esas horas las acaban de reservar. Elige otra.", 409)

    try:
        con.execute(
            "INSERT INTO reservas (servicio, precio, fecha, hora, nombre, telefono, nota, creada, correo, token, duracion) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (servicio_txt, precio_txt, dia.isoformat(), hora, nombre, telefono, nota,
             ahora().strftime("%Y-%m-%d %H:%M"), "", secrets.token_urlsafe(16), dur),
        )
        con.commit()
    except sqlite3.IntegrityError:   # alguien la reservó justo antes
        return error("Esa hora la acaban de reservar. Elige otra.", 409)
    return jsonify(ok=True)


def palabras(texto):
    """'José  Pérez' -> ['jose', 'perez'] (sin tildes ni mayúsculas, para comparar nombres)"""
    sin_tildes = unicodedata.normalize("NFD", (texto or "").lower())
    sin_tildes = "".join(c for c in sin_tildes if not unicodedata.combining(c))
    return re.findall(r"[a-z0-9]+", sin_tildes)


def mismo_nombre(buscado, guardado):
    """¿Es la misma persona? Muchos reservan solo con su primer nombre, así que 'Juan Pérez'
    también encuentra una reserva guardada como 'Juan' o 'Juan P.'"""
    a, b = palabras(buscado), palabras(guardado)
    if not a or not b:
        return False
    corto, largo = (a, b) if len(a) <= len(b) else (b, a)
    return all(any(x.startswith(y) or y.startswith(x) for y in largo) for x in corto)


@app.post("/api/mi-hora")
def api_mi_hora():
    """El cliente revisa si ya tiene una hora agendada.
    Además del nombre se piden los últimos 4 números de su teléfono: así nadie puede
    averiguar la hora de otra persona solo sabiendo cómo se llama."""
    datos = request.get_json(silent=True) or {}
    nombre = str(datos.get("nombre", "")).strip()[:60]
    apellido = str(datos.get("apellido", "")).strip()[:60]
    ultimos = re.sub(r"\D", "", str(datos.get("telefono", "")))
    if len("".join(palabras(nombre))) < 2 or len("".join(palabras(apellido))) < 2:
        return error("Escribe tu nombre y tu apellido.")
    if len(ultimos) != 4:
        return error("Escribe los últimos 4 números de tu teléfono.")

    con = bd()
    # PythonAnywhere entrega la dirección real del visitante en X-Real-IP
    ip = request.headers.get("X-Real-IP") or request.remote_addr or "desconocida"
    ahora_seg = time.time()
    con.execute("DELETE FROM intentos_consulta WHERE desde < ?", (ahora_seg - MINUTOS_BLOQUEO * 60,))
    con.commit()
    fila = con.execute("SELECT fallidos FROM intentos_consulta WHERE ip = ?", (ip,)).fetchone()
    if fila and fila["fallidos"] >= MAX_CONSULTAS:
        return error("Buscaste muchas veces. Espera unos minutos e intenta de nuevo.", 429)

    ahora_cl = ahora()
    hoy, minuto = ahora_cl.date().isoformat(), ahora_cl.hour * 60 + ahora_cl.minute
    horas = []
    for r in con.execute(
        "SELECT servicio, fecha, hora, nombre, duracion FROM reservas "
        "WHERE estado = 'activa' AND fecha >= ? AND substr(telefono, -4) = ? ORDER BY fecha, hora",
        (hoy, ultimos),
    ):
        fin = a_minutos(r["hora"]) + max(1, r["duracion"] or 1) * INTERVALO_MINUTOS
        if not mismo_nombre(f"{nombre} {apellido}", r["nombre"]) or (r["fecha"] == hoy and fin <= minuto):
            continue
        horas.append({"servicio": r["servicio"], "fecha": r["fecha"], "hora": r["hora"],
                      "fin": f"{fin // 60:02d}:{fin % 60:02d}"})

    if not horas:
        con.execute("INSERT INTO intentos_consulta (ip, fallidos, desde) VALUES (?, 1, ?) "
                    "ON CONFLICT(ip) DO UPDATE SET fallidos = fallidos + 1", (ip, ahora_seg))
        con.commit()
    return jsonify(ok=True, horas=horas)


# =====================================================================
# PANEL DEL DUEÑO  (/dueno)
# =====================================================================

@app.get("/dueno")
def dueno():
    if not session.get("dueno"):
        return render_template("dueno.html", entrado=False, negocio=NEGOCIO)

    con = bd()
    hoy = ahora().date()
    proximas = con.execute(
        "SELECT * FROM reservas WHERE estado = 'activa' AND fecha >= ? ORDER BY fecha, hora",
        (hoy.isoformat(),),
    ).fetchall()
    # Agrupar las reservas por día
    dias = []
    for r in proximas:
        if not dias or dias[-1]["fecha"] != r["fecha"]:
            dias.append({"fecha": r["fecha"], "titulo": fecha_bonita(r["fecha"], hoy), "reservas": []})
        dias[-1]["reservas"].append(r)

    historial = con.execute(
        "SELECT * FROM reservas WHERE fecha < ? OR estado != 'activa' "
        "ORDER BY fecha DESC, hora DESC LIMIT 30",
        (hoy.isoformat(),),
    ).fetchall()
    bloqueados = con.execute("SELECT * FROM bloqueados ORDER BY fecha DESC").fetchall()
    # Días completos y horas cerradas por el dueño (de hoy en adelante)
    cerrados = [
        {"tipo": "dia", "id": f["fecha"], "fecha": f["fecha"], "titulo": fecha_bonita(f["fecha"], hoy),
         "horas": "Todo el día", "motivo": f["motivo"]}
        for f in con.execute("SELECT * FROM dias_cerrados WHERE fecha >= ?", (hoy.isoformat(),))
    ] + [
        {"tipo": "horas", "id": f["id"], "fecha": f["fecha"] + f["desde"], "titulo": fecha_bonita(f["fecha"], hoy),
         "horas": f"De {ampm(f['desde'])} a {ampm(f['hasta'])}", "motivo": f["motivo"]}
        for f in con.execute("SELECT * FROM horas_cerradas WHERE fecha >= ?", (hoy.isoformat(),))
    ]
    cerrados.sort(key=lambda c: c["fecha"])

    # ----- Caja: cuánto lleva ganado hoy, esta semana y este mes -----
    def resumen(desde):
        fila = con.execute(
            "SELECT COUNT(*), COALESCE(SUM(monto), 0) FROM cortes WHERE fecha >= ? AND fecha <= ?",
            (desde.isoformat(), hoy.isoformat()),
        ).fetchone()
        return {"cortes": fila[0], "total": peso(fila[1])}
    caja = {
        "hoy": resumen(hoy),
        "semana": resumen(hoy - timedelta(days=hoy.weekday())),   # desde el lunes
        "mes": resumen(hoy.replace(day=1)),                       # desde el día 1
    }
    cortes_hoy = con.execute(
        "SELECT * FROM cortes WHERE fecha = ? ORDER BY hora DESC, id DESC", (hoy.isoformat(),)
    ).fetchall()
    atendidas = {f["reserva_id"]: peso(f["monto"])
                 for f in con.execute("SELECT reserva_id, monto FROM cortes WHERE reserva_id IS NOT NULL")}

    # Horas ya tomadas (un servicio de color ocupa varias horas seguidas)
    ocupadas_exp = horas_ocupadas_de(con, hoy.isoformat())

    # ----- Demanda: qué tan llenos están los próximos días (según horas ocupadas) -----
    reservas_por_dia = {fecha: len(horas) for fecha, horas in ocupadas_exp.items()}
    cerrados_set = dias_cerrados()
    demanda = [{"vacio": True}] * hoy.weekday()     # para que el calendario empiece en lunes
    for i in range(DIAS_PARA_AGENDAR):
        d = hoy + timedelta(days=i)
        horario = HORARIO[DIAS_SEMANA[d.weekday()]]
        n = reservas_por_dia.get(d.isoformat(), 0)
        if not horario or d.isoformat() in cerrados_set:
            nivel, capacidad = "cerrado", 0
        else:
            capacidad = (a_minutos(horario[1]) - a_minutos(horario[0])) // INTERVALO_MINUTOS
            ocupado = n / capacidad if capacidad else 0
            nivel = "alta" if ocupado >= 0.6 else "media" if ocupado >= 0.3 else "baja"
        demanda.append({"vacio": False, "numero": d.day, "nivel": nivel, "reservas": n,
                        "hoy": i == 0, "titulo": f"{fecha_bonita(d.isoformat(), hoy)}: {n} de {capacidad} horas"})

    # ----- Promedio de cortes por día de la semana (últimas 8 semanas) -----
    conteo = [0] * 7
    for f in con.execute("SELECT fecha FROM cortes WHERE fecha >= ? AND fecha < ?",
                         ((hoy - timedelta(days=56)).isoformat(), hoy.isoformat())):
        conteo[date.fromisoformat(f["fecha"]).weekday()] += 1
    mayor = max(conteo) or 1
    por_dia = [{"dia": DIAS_BONITOS[i][:3], "promedio": round(conteo[i] / 8, 1),
                "alto": round(conteo[i] / mayor * 100)} for i in range(7)]

    # Días y horas libres (para "Agregar reserva" del panel)
    dias_libres = []
    for i in range(DIAS_PARA_AGENDAR):
        d = hoy + timedelta(days=i)
        libres = [h for h in horas_del_dia(d) if h not in ocupadas_exp.get(d.isoformat(), set())]
        if libres:
            dias_libres.append({"fecha": d.isoformat(), "titulo": fecha_bonita(d.isoformat(), hoy), "horas": libres})

    # ----- Calendario: todas las horas de cada día y quién reservó -----
    # Un servicio largo (ej. Global) ocupa varias horas seguidas: se marcan todas.
    ocupa_en = {}          # (fecha, hora) -> (reserva, es_la_hora_de_inicio)
    for r in proximas:
        for pos, h in enumerate(horas_desde(r["hora"], r["duracion"])):
            ocupa_en[(r["fecha"], h)] = (r, pos == 0)
    cerradas_por_dia = horas_cerradas_de()
    calendario = []
    for i in range(DIAS_PARA_AGENDAR):
        d = hoy + timedelta(days=i)
        horario = HORARIO[DIAS_SEMANA[d.weekday()]]
        if not horario:
            continue                      # días que no se atiende (ej. domingo)
        f = d.isoformat()
        estados = {}
        if f not in cerrados_set:
            rangos = [(a_minutos(a), a_minutos(b)) for a, b in cerradas_por_dia.get(f, [])]
            m = a_minutos(horario[0])
            while m + INTERVALO_MINUTOS <= a_minutos(horario[1]):
                choca = any(m < hasta and m + INTERVALO_MINUTOS > desde for desde, hasta in rangos)
                estados[f"{m // 60:02d}:{m % 60:02d}"] = "cerrada" if choca else "libre"
                m += INTERVALO_MINUTOS
        horas = []
        for h in sorted(set(estados) | {h for (fe, h) in ocupa_en if fe == f}):
            par = ocupa_en.get((f, h))
            if par:
                r, es_inicio = par
                horas.append({"hora": h, "reserva": r, "continua": not es_inicio, "estado": "ocupada"})
            else:
                horas.append({"hora": h, "reserva": None, "continua": False, "estado": estados.get(h, "libre")})
        calendario.append({
            "fecha": f, "titulo": fecha_bonita(f, hoy), "corto": DIAS_BONITOS[d.weekday()][:3],
            "numero": d.day, "cerrado": f in cerrados_set, "horas": horas,
            "ocupadas": sum(1 for x in horas if x["estado"] == "ocupada"),
            "total": sum(1 for x in horas if x["estado"] != "cerrada"),
        })

    servicios = lista_servicios()
    servicios_caja = [{"id": s["id"], "nombre": s["nombre"], "minimo": precio_minimo(s["precio"])} for s in servicios]

    return render_template(
        "dueno.html",
        entrado=True,
        negocio=NEGOCIO,
        dias=dias,
        historial=historial,
        bloqueados=bloqueados,
        cerrados=cerrados,
        caja=caja,
        cortes_hoy=cortes_hoy,
        atendidas=atendidas,
        demanda=demanda,
        por_dia=por_dia,
        hay_historial_cortes=sum(conteo) > 0,
        servicios_caja=servicios_caja,
        servicios=servicios,
        horas_posibles=horas_de_atencion(),
        horario=HORARIO,
        intervalo=INTERVALO_MINUTOS,
        dias_libres=dias_libres,
        calendario=calendario,
        total_hoy=sum(1 for r in proximas if r["fecha"] == hoy.isoformat()),
        total_proximas=len(proximas),
        hoy=hoy.isoformat(),
    )


@app.post("/dueno/entrar")
def dueno_entrar():
    if not csrf_valido():
        flash("La página estaba desactualizada. Intenta de nuevo.")
        return redirect(url_for("dueno"))

    con = bd()
    ip = request.remote_addr or "desconocida"
    ahora_seg = time.time()
    fila = con.execute("SELECT fallidos, ultimo FROM intentos_login WHERE ip = ?", (ip,)).fetchone()
    fallidos = 0
    if fila and ahora_seg - fila["ultimo"] < MINUTOS_BLOQUEO * 60:
        fallidos = fila["fallidos"]

    # ¿Esta IP ya se equivocó demasiadas veces?
    if fallidos >= MAX_INTENTOS:
        minutos = int((fila["ultimo"] + MINUTOS_BLOQUEO * 60 - ahora_seg) // 60) + 1
        flash(f"Demasiados intentos fallidos. Espera {minutos} minuto(s) e intenta de nuevo.")
        return redirect(url_for("dueno"))

    if not DUENO_CLAVE:
        flash("Falta la contraseña del panel: crea el archivo secretos.py (copia secretos_ejemplo.py).")
        return redirect(url_for("dueno"))

    usuario_ok = hmac.compare_digest(request.form.get("usuario", "").strip().lower().encode(),
                                     DUENO_USUARIO.lower().encode())
    clave_ok = hmac.compare_digest(request.form.get("clave", "").encode(), DUENO_CLAVE.encode())
    if usuario_ok and clave_ok:
        con.execute("DELETE FROM intentos_login WHERE ip = ?", (ip,))
        con.commit()
        session.clear()
        session["dueno"] = True
        session.permanent = True
        return redirect(url_for("dueno"))

    # Contraseña incorrecta: se anota el intento
    fallidos += 1
    con.execute("INSERT OR REPLACE INTO intentos_login (ip, fallidos, ultimo) VALUES (?, ?, ?)",
                (ip, fallidos, ahora_seg))
    con.commit()
    time.sleep(1)   # frena a quien intente adivinar la contraseña
    quedan = MAX_INTENTOS - fallidos
    if quedan > 0:
        flash(f"Usuario o contraseña incorrectos. Te quedan {quedan} intento(s).")
    else:
        flash(f"Usuario o contraseña incorrectos. Ingreso bloqueado por {MINUTOS_BLOQUEO} minutos.")
    return redirect(url_for("dueno"))


@app.post("/dueno/salir")
@solo_dueno
def dueno_salir():
    session.clear()
    return redirect(url_for("dueno"))


@app.post("/dueno/reservar")
@solo_dueno
def dueno_reservar():
    """El dueño agrega una reserva a mano (ej. alguien que le escribió por Instagram)."""
    nombre = request.form.get("nombre", "").strip()[:60]
    telefono = limpiar_telefono(request.form.get("telefono"))
    nota = request.form.get("nota", "").strip()[:200]
    hora = request.form.get("hora", "")
    marcados = {int(i) for i in request.form.getlist("servicio") if i.isdigit()}
    elegidos = [s for s in lista_servicios() if s["id"] in marcados]
    volver = redirect(url_for("dueno") + "#reservas")
    if len(nombre) < 2:
        flash("Escribe el nombre del cliente.", "error")
        return volver
    if telefono and len(telefono) < 8:
        flash("El teléfono no es válido (o déjalo vacío).", "error")
        return volver
    if not elegidos:
        flash("Marca al menos un servicio.", "error")
        return volver
    try:
        dia = date.fromisoformat(request.form.get("fecha", ""))
    except ValueError:
        flash("Elige el día.", "error")
        return volver
    dur = duracion_de(elegidos)
    bloque = horas_desde(hora, dur)
    abiertas = set(horas_del_dia(dia))
    if any(h not in abiertas for h in bloque):
        if dur > 1:
            flash(f"Ese servicio ocupa {dur} horas seguidas y no hay espacio desde esa hora. Elige otra.", "error")
        else:
            flash("Esa hora no está disponible. Elige otra.", "error")
        return volver
    con = bd()
    ocupadas_dia = horas_ocupadas_de(con, ahora().date().isoformat()).get(dia.isoformat(), set())
    if any(h in ocupadas_dia for h in bloque):
        flash("Esas horas ya están reservadas. Elige otra.", "error")
        return volver
    try:
        con.execute(
            "INSERT INTO reservas (servicio, precio, fecha, hora, nombre, telefono, nota, creada, correo, token, duracion) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (" + ".join(s["nombre"] for s in elegidos), total_precios([s["precio"] for s in elegidos]),
             dia.isoformat(), hora, nombre, telefono, nota,
             ahora().strftime("%Y-%m-%d %H:%M"), "", secrets.token_urlsafe(16), dur),
        )
        con.commit()
    except sqlite3.IntegrityError:
        flash("Esa hora ya está reservada. Elige otra.", "error")
        return volver
    flash(f"Reserva agregada: {nombre} · {fecha_bonita(dia.isoformat(), ahora().date())} a las {ampm(hora)}.", "ok")
    return volver


@app.post("/dueno/cancelar/<int:id_reserva>")
@solo_dueno
def dueno_cancelar(id_reserva):
    con = bd()
    con.execute("UPDATE reservas SET estado = 'cancelada' WHERE id = ? AND estado = 'activa'", (id_reserva,))
    con.commit()
    flash("Reserva cancelada. Esa hora quedó libre para otra persona.", "ok")
    return redirect(url_for("dueno"))


@app.post("/dueno/bloquear")
@solo_dueno
def dueno_bloquear():
    telefono = limpiar_telefono(request.form.get("telefono"))
    if len(telefono) < 8:
        flash("Escribe un teléfono válido.", "error")
        return redirect(url_for("dueno"))
    nombre = request.form.get("nombre", "").strip()[:60]
    motivo = request.form.get("motivo", "").strip()[:120]
    con = bd()
    con.execute(
        "INSERT OR REPLACE INTO bloqueados (telefono, nombre, motivo, fecha) VALUES (?, ?, ?, ?)",
        (telefono, nombre, motivo, ahora().strftime("%Y-%m-%d")),
    )
    # Sus próximas horas se cancelan para que otros puedan tomarlas
    canceladas = con.execute(
        "UPDATE reservas SET estado = 'cancelada' WHERE telefono = ? AND estado = 'activa' AND fecha >= ?",
        (telefono, ahora().date().isoformat()),
    ).rowcount
    con.commit()
    mensaje = f"{telefono_bonito(telefono)} quedó bloqueado"
    mensaje += f" y se cancelaron sus {canceladas} hora(s) reservadas." if canceladas else "."
    flash(mensaje, "ok")
    return redirect(url_for("dueno"))


@app.post("/dueno/desbloquear")
@solo_dueno
def dueno_desbloquear():
    telefono = limpiar_telefono(request.form.get("telefono"))
    con = bd()
    con.execute("DELETE FROM bloqueados WHERE telefono = ?", (telefono,))
    con.commit()
    flash(f"{telefono_bonito(telefono)} quedó desbloqueado.", "ok")
    return redirect(url_for("dueno"))


@app.post("/dueno/borrar-historial")
@solo_dueno
def dueno_borrar_historial():
    # Borra las reservas pasadas y las canceladas. Las próximas NO se tocan.
    con = bd()
    borradas = con.execute(
        "DELETE FROM reservas WHERE fecha < ? OR estado != 'activa'",
        (ahora().date().isoformat(),),
    ).rowcount
    con.commit()
    flash(f"Historial borrado ({borradas} reservas).", "ok")
    return redirect(url_for("dueno"))


@app.post("/dueno/cerrar-dia")
@solo_dueno
def dueno_cerrar_dia():
    try:
        dia = date.fromisoformat(request.form.get("fecha", ""))
    except ValueError:
        flash("Elige un día.", "error")
        return redirect(url_for("dueno"))
    hoy = ahora().date()
    if dia < hoy:
        flash("No puedes cerrar un día que ya pasó.", "error")
        return redirect(url_for("dueno"))
    # Horas marcadas (ej. 13:00, 14:00, 15:00). Si no marcó ninguna, se cierra el día completo.
    validas = set(horas_de_atencion())
    marcadas = sorted({h for h in request.form.getlist("horas") if h in validas})
    motivo = request.form.get("motivo", "").strip()[:120]
    con = bd()

    if marcadas:
        # Junta las horas seguidas en un solo rango: 13:00, 14:00, 15:00 -> de 13:00 a 16:00
        rangos = []
        for h in marcadas:
            inicio, fin = a_minutos(h), a_minutos(h) + INTERVALO_MINUTOS
            if rangos and rangos[-1][1] == inicio:
                rangos[-1][1] = fin
            else:
                rangos.append([inicio, fin])
        texto = lambda m: f"{m // 60:02d}:{m % 60:02d}"
        reservas = 0
        for inicio, fin in rangos:
            desde, hasta = texto(inicio), texto(fin)
            con.execute("INSERT INTO horas_cerradas (fecha, desde, hasta, motivo) VALUES (?, ?, ?, ?)",
                        (dia.isoformat(), desde, hasta, motivo))
            reservas += con.execute(
                "SELECT COUNT(*) FROM reservas WHERE fecha = ? AND estado = 'activa' AND hora >= ? AND hora < ?",
                (dia.isoformat(), desde, hasta),
            ).fetchone()[0]
        horas_txt = ", ".join(ampm(h) for h in marcadas)
        mensaje = f"{fecha_bonita(dia.isoformat(), hoy)}: quedaron cerradas las {horas_txt}."
    else:
        # El día completo
        con.execute("INSERT OR REPLACE INTO dias_cerrados (fecha, motivo) VALUES (?, ?)", (dia.isoformat(), motivo))
        reservas = con.execute(
            "SELECT COUNT(*) FROM reservas WHERE fecha = ? AND estado = 'activa'", (dia.isoformat(),)
        ).fetchone()[0]
        mensaje = f"{fecha_bonita(dia.isoformat(), hoy)} quedó cerrado. Nadie puede reservar ese día."
    con.commit()
    if reservas:
        mensaje += f" Ojo: ya había {reservas} reserva(s) en ese horario. Revísalas en Próximas reservas y avísales."
    flash(mensaje, "ok")
    return redirect(url_for("dueno"))


def horas_de_atencion():
    """Todas las horas que se pueden reservar en la semana (para elegir cuáles cerrar)."""
    horas = set()
    for horario in HORARIO.values():
        if horario:
            m = a_minutos(horario[0])
            while m + INTERVALO_MINUTOS <= a_minutos(horario[1]):
                horas.add(f"{m // 60:02d}:{m % 60:02d}")
                m += INTERVALO_MINUTOS
    return sorted(horas)


@app.post("/dueno/abrir-horas")
@solo_dueno
def dueno_abrir_horas():
    con = bd()
    con.execute("DELETE FROM horas_cerradas WHERE id = ?", (request.form.get("id", ""),))
    con.commit()
    flash("Esas horas quedaron abiertas otra vez para reservas.", "ok")
    return redirect(url_for("dueno"))


@app.post("/dueno/abrir-dia")
@solo_dueno
def dueno_abrir_dia():
    fecha = request.form.get("fecha", "")
    con = bd()
    con.execute("DELETE FROM dias_cerrados WHERE fecha = ?", (fecha,))
    con.commit()
    flash("El día quedó abierto otra vez para reservas.", "ok")
    return redirect(url_for("dueno"))


# =====================================================================
# RECORDATORIOS POR WHATSAPP
# =====================================================================

def mensaje_recordatorio(r):
    """Texto del recordatorio que Joaquín le manda al cliente por WhatsApp."""
    d = date.fromisoformat(r["fecha"])
    dia = f"{DIAS_BONITOS[d.weekday()].lower()} {d.day} de {MESES[d.month - 1]}"
    if d == ahora().date() + timedelta(days=1):
        dia = "mañana " + dia
    elif d == ahora().date():
        dia = "hoy " + dia
    texto = (
        f"Hola {r['nombre']}! 👋 Te escribo de {NEGOCIO['nombre']} para recordarte tu hora:\n\n"
        f"✂️ {r['servicio']} ({r['precio']})\n"
        f"📅 {dia}\n"
        f"🕐 {ampm(r['hora'])}\n"
        f"📍 {NEGOCIO['direccion']}\n\n"
    )
    en_internet = not any(x in URL_PAGINA for x in ("127.0.0.1", "localhost", "192.168."))
    if en_internet:
        texto += f"Confirma o cancela tu hora aquí: {URL_PAGINA}/cita/{r['token']}\n\n"
    else:
        texto += "¿Me confirmas si vienes? Si no puedes, avísame para dejar la hora libre.\n\n"
    return texto + "¡Te espero! 💈"


def link_whatsapp(r):
    """Link que abre WhatsApp con el mensaje listo para ese cliente."""
    numero = r["telefono"]
    numero = "569" + numero if len(numero) == 8 else "56" + numero
    return f"https://wa.me/{numero}?text={quote(mensaje_recordatorio(r))}"


@app.post("/dueno/whatsapp/<int:id_reserva>")
@solo_dueno
def dueno_whatsapp(id_reserva):
    """Marca la reserva como 'recordatorio enviado' y abre WhatsApp con el mensaje listo."""
    con = bd()
    r = con.execute("SELECT * FROM reservas WHERE id = ? AND estado = 'activa'", (id_reserva,)).fetchone()
    if not r:
        flash("No se encontró esa reserva.", "error")
        return redirect(url_for("dueno"))
    if not r["token"]:
        con.execute("UPDATE reservas SET token = ? WHERE id = ?", (secrets.token_urlsafe(16), id_reserva))
    con.execute("UPDATE reservas SET recordatorio = 1 WHERE id = ?", (id_reserva,))
    con.commit()
    r = con.execute("SELECT * FROM reservas WHERE id = ?", (id_reserva,)).fetchone()
    return redirect(link_whatsapp(r))


# --- Página donde el cliente confirma o cancela (link del WhatsApp) ---
@app.route("/cita/<token>", methods=["GET", "POST"])
def cita(token):
    con = bd()
    r = con.execute("SELECT * FROM reservas WHERE token = ? AND token != ''", (token,)).fetchone()
    if not r:
        return render_template("cita.html", negocio=NEGOCIO, r=None, mensaje="Este link no es válido o ya expiró.")
    mensaje = ""
    pasada = r["fecha"] < ahora().date().isoformat()
    if request.method == "POST" and r["estado"] == "activa" and not pasada:
        if request.form.get("accion") == "confirmar":
            con.execute("UPDATE reservas SET confirmacion = 'confirmada' WHERE id = ?", (r["id"],))
            mensaje = "¡Gracias! Tu hora quedó confirmada. Te esperamos."
        elif request.form.get("accion") == "cancelar":
            con.execute("UPDATE reservas SET estado = 'cancelada', confirmacion = 'cancelo' WHERE id = ?", (r["id"],))
            mensaje = "Tu hora fue cancelada. Gracias por avisar."
        con.commit()
        r = con.execute("SELECT * FROM reservas WHERE id = ?", (r["id"],)).fetchone()
    return render_template("cita.html", negocio=NEGOCIO, r=r, mensaje=mensaje, pasada=pasada,
                           dia=fecha_bonita(r["fecha"], ahora().date()))


# =====================================================================
# CAJA: REGISTRAR CORTES
# =====================================================================

@app.post("/dueno/corte")
@solo_dueno
def dueno_registrar_corte():
    marcados = {int(i) for i in request.form.getlist("servicio") if i.isdigit()}
    servicio = " + ".join(s["nombre"] for s in lista_servicios() if s["id"] in marcados)
    monto = monto_escrito(request.form.get("monto"))
    if not servicio:
        flash("Marca al menos un servicio.", "error")
        return redirect(url_for("dueno"))
    if monto <= 0:
        flash("Escribe cuánto cobraste.", "error")
        return redirect(url_for("dueno"))
    con = bd()
    con.execute(
        "INSERT INTO cortes (fecha, hora, servicio, monto, cliente) VALUES (?, ?, ?, ?, ?)",
        (ahora().date().isoformat(), ahora().strftime("%H:%M"), servicio, monto,
         request.form.get("cliente", "").strip()[:60]),
    )
    con.commit()
    flash(f"Corte registrado: {servicio} · {peso(monto)}", "ok")
    return redirect(url_for("dueno"))


@app.post("/dueno/atendido/<int:id_reserva>")
@solo_dueno
def dueno_atendido(id_reserva):
    """Marca una reserva de hoy como atendida y la suma a la caja."""
    con = bd()
    r = con.execute("SELECT * FROM reservas WHERE id = ? AND estado = 'activa'", (id_reserva,)).fetchone()
    monto = monto_escrito(request.form.get("monto"))
    if not r:
        flash("No se encontró esa reserva.", "error")
    elif monto <= 0:
        flash("Escribe cuánto cobraste.", "error")
    elif con.execute("SELECT 1 FROM cortes WHERE reserva_id = ?", (id_reserva,)).fetchone():
        flash("Esa reserva ya estaba marcada como atendida.", "error")
    else:
        con.execute(
            "INSERT INTO cortes (fecha, hora, servicio, monto, cliente, reserva_id) VALUES (?, ?, ?, ?, ?, ?)",
            (ahora().date().isoformat(), r["hora"], r["servicio"], monto, r["nombre"], id_reserva),
        )
        con.commit()
        flash(f"{r['nombre']} atendido · {peso(monto)} sumado a la caja.", "ok")
    return redirect(url_for("dueno"))


@app.post("/dueno/borrar-corte/<int:id_corte>")
@solo_dueno
def dueno_borrar_corte(id_corte):
    con = bd()
    con.execute("DELETE FROM cortes WHERE id = ?", (id_corte,))
    con.commit()
    flash("Corte borrado de la caja.", "ok")
    return redirect(url_for("dueno"))


# =====================================================================
# SERVICIOS Y PRECIOS (el dueño los cambia desde el panel)
# =====================================================================

CATEGORIAS = ["Barbería", "Color"]
FOTO_POR_CATEGORIA = {"Barbería": "corte2.jpg", "Color": "corte5.jpg"}   # foto para los servicios nuevos


def precio_ordenado(texto):
    """Lo que escribe el dueño -> como se muestra en la página.
    '8000' -> '$8.000' · '35000 - 55000' -> '$35.000 – $55.000' · '' o 'consultar' -> 'Consultar'"""
    numeros = [int(x.replace(".", "")) for x in re.findall(r"\d[\d.]*", (texto or "").replace(",", ""))]
    numeros = [n for n in numeros if n > 0]
    if not numeros:
        return "Consultar"
    if min(numeros) == max(numeros):
        return peso(numeros[0])
    return f"{peso(min(numeros))} – {peso(max(numeros))}"


@app.post("/dueno/servicios/guardar")
@solo_dueno
def dueno_guardar_servicios():
    con = bd()
    cambiados = 0
    for s in lista_servicios():
        nombre = request.form.get(f"nombre_{s['id']}", "").strip()[:40]
        if not nombre:
            continue        # si dejó el nombre vacío, ese servicio no se toca
        detalle = request.form.get(f"detalle_{s['id']}", "").strip()[:80]
        precio = precio_ordenado(request.form.get(f"precio_{s['id']}"))
        dur_txt = request.form.get(f"duracion_{s['id']}", "").strip()
        dur = int(dur_txt) if dur_txt.isdigit() and 1 <= int(dur_txt) <= 8 else s["duracion"]
        if (nombre, detalle, precio, dur) != (s["nombre"], s["detalle"], s["precio"], s["duracion"]):
            con.execute("UPDATE servicios SET nombre = ?, detalle = ?, precio = ?, duracion = ? WHERE id = ?",
                        (nombre, detalle, precio, dur, s["id"]))
            cambiados += 1
    con.commit()
    flash(f"Precios guardados ({cambiados} servicio(s) cambiado(s))." if cambiados else "No había cambios que guardar.", "ok")
    return redirect(url_for("dueno") + "#servicios")


@app.post("/dueno/servicios/agregar")
@solo_dueno
def dueno_agregar_servicio():
    categoria = request.form.get("categoria", "")
    nombre = request.form.get("nombre", "").strip()[:40]
    if categoria not in CATEGORIAS or not nombre:
        flash("Escribe el nombre del servicio.", "error")
        return redirect(url_for("dueno") + "#servicios")
    dur_txt = request.form.get("duracion", "").strip()
    dur = int(dur_txt) if dur_txt.isdigit() and 1 <= int(dur_txt) <= 8 else 1
    con = bd()
    con.execute(
        "INSERT INTO servicios (categoria, nombre, detalle, precio, foto, duracion) VALUES (?, ?, ?, ?, ?, ?)",
        (categoria, nombre, request.form.get("detalle", "").strip()[:80],
         precio_ordenado(request.form.get("precio")), FOTO_POR_CATEGORIA[categoria], dur),
    )
    con.commit()
    flash(f"Servicio agregado: {nombre}.", "ok")
    return redirect(url_for("dueno") + "#servicios")


@app.post("/dueno/servicios/borrar/<int:id_servicio>")
@solo_dueno
def dueno_borrar_servicio(id_servicio):
    con = bd()
    if con.execute("SELECT COUNT(*) FROM servicios").fetchone()[0] <= 1:
        flash("Tiene que quedar al menos un servicio.", "error")
    else:
        con.execute("DELETE FROM servicios WHERE id = ?", (id_servicio,))
        con.commit()
        flash("Servicio borrado. Las reservas que ya lo tenían no cambian.", "ok")
    return redirect(url_for("dueno") + "#servicios")


if __name__ == "__main__":
    app.run(host="0.0.0.0", debug=True)
