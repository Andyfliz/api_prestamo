# SmartConnect API

API RESTful desarrollada con **Django** y **Django REST Framework** para el control de acceso a terrenos y viviendas (**SmartConnect** — Programación Back End TI3041, INACAP)[cite: 2, 3, 7].

## Alcance y funcionalidades
* **Maestros:** Personas, Terrenos, Viviendas y Puntos de acceso[cite: 2, 3, 7].
* **Relaciones y permisos contextuales:** Asignación persona-vivienda (`PROPIETARIO_ADMIN`, `PROPIETARIO`, `ARRENDATARIO`, `CONVIVIENTE`), administración de terrenos, trabajadores autorizados (incluso sin vivienda asociada) y control de alcance según el recurso y rol[cite: 2, 3, 7].
* **Autenticación:** JWT (`POST /api/token/` y `POST /api/token/refresh/`) con `IsAuthenticated` por defecto[cite: 2, 5, 7].
* **Medios de acceso:** Registro e historial de intentos por **UID** (credencial RFID), **Móvil** y **QR** (invitaciones temporales con duración configurable por terreno, por defecto 30 minutos, sin guardar tokens ni códigos QR completos en el historial).
* **Información del servicio:** `GET /api/info/` público y sin paginación.

## Instalación y configuración local
1. Crear y activar entorno virtual:
   ```bash
   python -m venv .venv
   source .venv/Scripts/activate   # En PowerShell: .venv\Scripts\Activate.ps1