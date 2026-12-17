# Joako Barber

Página web de la barbería **Joako Barber** (Curicó), hecha con Python y Flask.

- Reserva de horas en línea, con las horas ocupadas guardadas en SQLite.
- Carta de servicios y precios, cursos de barbería y mapa.
- Idiomas: español, inglés e irlandés.
- Panel del dueño (`/dueno`): reservas, agregar reservas, recordatorios por WhatsApp,
  bloquear clientes, cerrar días u horas, editar servicios y precios, caja y demanda.

## Cómo ejecutarla

```bash
python -m venv venv
venv\Scripts\activate          # en Windows
pip install -r requirements.txt
```

Copia `secretos_ejemplo.py`, nómbralo `secretos.py` y escribe la contraseña del panel. Después:

```bash
python app.py
```

Abre http://127.0.0.1:5000 (panel: http://127.0.0.1:5000/dueno).
