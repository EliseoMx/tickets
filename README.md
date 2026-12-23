# Sistema de Tickets

Sistema interno de atención a clientes (soporte técnico) multi-empresa, hecho en Django. Permite que los clientes de varias empresas levanten incidentes o requerimientos, que un equipo de soporte los atienda, y que el cierre quede documentado y notificado por correo. El nombre mostrado en pantalla es configurable (ver `NOMBRE_SISTEMA` más abajo).

## ¿Qué hace el sistema?

- Cada **empresa** (cliente del sistema) tiene sus propios usuarios y tickets, aislados del resto.
- Los **clientes** levantan tickets (incidente o requerimiento), opcionalmente con imágenes de evidencia.
- El equipo de **soporte** los atiende desde una bandeja, agrega actualizaciones y, al resolverlos, el ticket pasa a **pendiente de confirmación** en vez de cerrarse de inmediato.
- El cliente confirma que quedó resuelto (o indica que no), y si no responde en 3 días el ticket se cierra solo.
- Al cerrarse (por confirmación o automático), se genera un **PDF con el historial completo** (incluye las imágenes) y se manda un **correo de cierre**. Las imágenes y el PDF se conservan de forma permanente en el servidor, para referencia futura.
- Todas las tablas del sistema (tickets, usuarios, empresas) tienen **filtros por columna** y se pueden **exportar a CSV o Excel**.

## Roles y permisos

| Rol | Puede |
|---|---|
| **Super admin** | Ver y editar todo, sin restricciones, en todas las empresas (incluidas las que se creen después). Puede crear otros administradores y eliminar usuarios permanentemente |
| **Agente de Soporte** | Ver y atender todos los tickets de sus empresas asignadas (bandeja, actualizaciones, cierres) |
| **Agente Cliente** | Levantar tickets, crear usuarios clientes de su empresa, activarlos/desactivarlos, restablecerles la contraseña, y ver (solo lectura) los tickets de todos los usuarios de su empresa |
| **Cliente** | Levantar tickets y ver/comentar únicamente los suyos |

El login acepta usuario **o correo electrónico**. El campo "Rol" al crear un usuario incluye la opción
**Administrador** (visible solo para un super admin), que da acceso total sin necesidad de asignar empresas.

Además existe una **cuenta de administrador protegida**: se crea sola después de cada `migrate` (si no
existe todavía) con los datos del `.env`, y no se puede editar, desactivar ni eliminar desde la interfaz
(ni siquiera por otro superadmin) — sirve como respaldo de acceso permanente al sistema. Ver la sección
de Configuración.

## Flujo habitual de un ticket

```mermaid
flowchart TD
    A[Cliente levanta ticket<br/>Incidente o Requerimiento] --> B[Ticket: Abierto]
    B --> C[Soporte lo atiende<br/>agrega actualizaciones]
    C --> D{Soporte marca<br/>estado}
    D -->|En proceso| C
    D -->|Cerrado| E[Ticket: Pendiente de confirmación<br/>límite 3 días]
    E --> F{Cliente responde?}
    F -->|Confirma cierre| G[Cierre definitivo]
    F -->|Aún no resuelto| C
    F -->|No responde en 3 días| G
    G --> H[Genera PDF con historial e imágenes]
    H --> I[Envía correo de cierre<br/>cliente + agente, CC/BCC configurables]
    I --> K[Ticket: Cerrado]
    K -.->|Soporte puede reabrir| C
```

## Funcionalidades importantes

- **Imágenes en tickets**: hasta 3 por envío, 5MB cada una, almacenadas **en el propio servidor** (carpeta `media/tickets/<empresa>/<ticket>/adjuntos/`), organizadas por empresa y ticket. Nunca se borran, quedan como referencia permanente. Cada archivo recibe un nombre único (fecha y hora completas + identificador aleatorio) para que dos archivos nunca puedan pisarse entre sí.
- **Cierre con confirmación del cliente**: nunca se cierra un ticket de forma directa al marcarlo "Cerrado"; siempre pasa por la etapa de confirmación. El auto-cierre por vencimiento se revisa cada vez que soporte carga la bandeja de tickets (no es un cron real).
- **PDF de cierre**: se genera con `reportlab` y se guarda en el propio servidor (carpeta `media/tickets/<empresa>/<ticket>/cierre/`), y se adjunta directo en el correo (no se expone ningún link público desde la app).
- **Correo de cierre**: vía SMTP configurable (por default Gmail; ver "Configurar el correo saliente"). Va al cliente y al agente que atendió; en copia el contacto alternativo si es un correo válido; en copia oculta siempre la dirección configurada en `EMAIL_BCC_CIERRE`.
- **Filtros y exportación**: cada tabla tiene una fila de filtros (uno por columna, con los valores reales encontrados) más un buscador general. Los botones de exportar (CSV/Excel) exportan exactamente lo que está filtrado/visible en pantalla, no la tabla completa. El Excel es un `.xlsx` real, generado en el navegador sin dependencias externas.
- **Zona horaria**: la base de datos guarda todo en UTC. Un middleware (`tickets/middleware.py`) detecta la zona horaria del navegador de cada visitante (vía cookie) y localiza automáticamente todas las fechas mostradas y exportadas — sin tocar cómo se almacenan.
- **Reloj y versión del sistema**: en el header de cada pantalla se muestra la hora en vivo con su zona horaria, y debajo la versión del sistema (`v<commits> (<hash>)`), calculada automáticamente desde el historial de git — avanza sola con cada commit/merge.
- **Borrado de empresas**: es un soft-delete (se marca `eliminada=True` y se renombra con fecha), nunca se borra de verdad para conservar el historial de tickets.
- **Empresas nuevas**: al crearse, se vinculan automáticamente a todos los administradores existentes.
- **Página de ayuda**: dentro del sistema, con explicación de roles y del flujo de un ticket para cualquier usuario.

## Gestión de usuarios y contraseñas

- **Alta de usuarios**: individual o por **carga masiva** (CSV con plantilla descargable). En ambos casos se genera un **PIN numérico de 4 dígitos** como contraseña y se manda un **correo de bienvenida** con los datos de acceso — el PIN nunca se muestra en pantalla ni en el CSV de resultado, solo llega por correo.
- **Restablecer contraseña**: un Agente Cliente o el administrador puede generarle un PIN nuevo a otro usuario; se le avisa por correo, sin exponerlo en pantalla.
- **¿Olvidaste tu contraseña?**: manda por correo una liga de un solo uso, válida 1 hora (`PASSWORD_RESET_TIMEOUT`), para elegir un PIN nuevo; máximo 3 por día. El PIN actual sigue funcionando hasta que se usa la liga. No aplica a la cuenta protegida.
- **Cambiar mi contraseña**: cualquier usuario logueado puede cambiar su propia contraseña desde el botón junto a "Cerrar sesión". Pide la contraseña actual, valida que la nueva sea de 4 números, avisa por correo, y no cierra la sesión.
- **Activar / desactivar**: soft-delete de usuarios — bloquea el login sin borrar su historial de tickets; reversible en cualquier momento.
- **Eliminar permanentemente** (solo super admin): borra la cuenta de verdad. Sus tickets **nunca se borran**: los que sigan abiertos se cierran automáticamente (motivo "Cerrado por eliminación de usuario", con su correo de cierre normal) y se conserva el nombre de usuario en el historial aunque la cuenta ya no exista. Un ticket sin cliente ya no se puede reabrir.

## Seguridad

- **Bloqueo por fuerza bruta** (`django-axes`): las contraseñas son un PIN de 4 dígitos (10,000 combinaciones), así que el login se bloquea tras 5 intentos fallidos **por usuario, sin importar desde qué IP** (el usuario, su correo y las variantes con mayúsculas cuentan juntos), con 15 minutos de enfriamiento. Se quita al restablecer la contraseña con la liga del correo, y se puede desbloquear manualmente con `python manage.py axes_reset`.
- **Archivos privados**: todo lo que está en `media/` exige iniciar sesión y tener acceso: los adjuntos y PDFs siguen los permisos de su ticket, y los logos los de su empresa. Sin acceso responde 404.
- **Prevención de doble envío**: un script compartido (`_prevenir_doble_envio.html`) deshabilita el botón de cualquier formulario apenas se envía, para evitar duplicados por doble clic o conexión lenta. Respeta los diálogos de confirmación existentes (si se cancela, el botón no se deshabilita).
- **Nunca se muestran contraseñas en pantalla**: los PIN (de bienvenida, restablecimiento o cambio propio) solo se envían por correo, nunca aparecen en la interfaz ni en los CSV de resultado.

## Textos y marca configurables

Estas variables son opcionales (si no se definen, se usan los valores entre paréntesis):

- `NOMBRE_SISTEMA` (`Atención al Cliente`): nombre mostrado en el header de todas las pantallas, en los títulos de pestaña y en los correos.
- `TEXTO_SELECCION_EMPRESA` (`Selecciona una empresa`): texto del encabezado en la pantalla de inicio.

## Stack

- **Backend**: Django 5.2, SQLite (desarrollo).
- **Imágenes y PDFs**: almacenamiento local en el propio servidor (carpeta `media/`).
- **Correo**: SMTP configurable desde el `.env` (tu propio servidor primero; Gmail como respaldo por default).
- **Seguridad**: `django-axes` (bloqueo de login).
- **Frontend**: HTML/CSS/JS simple por plantilla, sin frameworks ni build step.

## Configuración

### 1. Requisitos previos

- **Python 3.10 o superior** (el proyecto se desarrolló y probó con Python 3.10.11; cualquier 3.10.x–3.13.x
  funciona bien con Django 5.2). Descárgalo desde **[python.org/downloads](https://www.python.org/downloads/)**.
  Al instalar en Windows, marca la casilla **"Add python.exe to PATH"** antes de darle a Instalar — si se te
  pasó, puedes volver a correr el instalador y elegir "Modify" para agregarlo después.
  Verifica que quedó instalado abriendo una terminal y corriendo:
  ```
  python --version
  ```
- **Git** (para descargar el código y poder actualizarlo después). Descárgalo desde
  **[git-scm.com/downloads](https://git-scm.com/downloads)** e instálalo con las opciones por default.
  Verifica con:
  ```
  git --version
  ```
- Una cuenta de correo con acceso SMTP para el envío de correos: la de tu propia organización (ej. `soporte@aicap.mx`)
  o, si no configuras otra, un Gmail con **contraseña de aplicación** (no la contraseña normal).

### 2. Descargar el proyecto

Tienes dos opciones para obtener el código:

**Opción A — Clonar con git (recomendada)**: deja el proyecto conectado al repositorio, así que más
adelante puedes traer actualizaciones con un solo comando (`git pull`).
```
git clone https://github.com/EliseoMx/tickets.git
cd tickets
```

**Opción B — Descargar el ZIP**: más simple, pero no vas a poder actualizar con `git pull` después (tendrías
que descargar el ZIP de nuevo cada vez). Útil si solo quieres probarlo una vez.
1. Entra a la página del repositorio: https://github.com/EliseoMx/tickets
2. Botón verde **"Code"** → **"Download ZIP"**.
3. Descomprime el archivo y abre una terminal dentro de esa carpeta.

### 3. Crear el entorno virtual e instalar dependencias

Un entorno virtual mantiene las librerías de este proyecto separadas del resto de tu computadora.

```
python -m venv venv
```

Actívalo (repite este paso cada vez que abras una terminal nueva para trabajar en el proyecto):
- Windows (PowerShell): `venv\Scripts\Activate.ps1`
- Windows (cmd): `venv\Scripts\activate.bat`
- Mac/Linux: `source venv/bin/activate`

Con el entorno activado (verás `(venv)` al inicio de la línea de tu terminal), instala las dependencias:
```
pip install -r requirements.txt
```

### 4. Configurar las variables de entorno

Copia `.env.example` a un archivo nuevo llamado `.env` (en la raíz del proyecto) y completa:
   - `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` (usuario y contraseña SMTP; en Gmail, una contraseña de aplicación)
   - `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USE_TLS`/`EMAIL_USE_SSL`, `EMAIL_FROM`, `EMAIL_TIMEOUT` (opcionales; ver "Configurar el correo saliente")
   - `EMAIL_BCC_CIERRE` (correo que siempre recibe copia oculta al cerrar un ticket)
   - `ADMIN_PROTEGIDO_USERNAME`, `ADMIN_PROTEGIDO_EMAIL`, `ADMIN_PROTEGIDO_TELEFONO`, `ADMIN_PROTEGIDO_PASSWORD`
     (opcional pero recomendado: datos de la cuenta protegida que se crea sola; nunca subir estos valores a git)
   - `NOMBRE_SISTEMA`, `TEXTO_SELECCION_EMPRESA` (opcional, ver sección de textos configurables)
   - `PORT` (opcional; puerto donde corre `runserver`, por default 8000)
   - `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS` (ver explicación abajo — para desarrollo local casi nunca hay que tocarlos)

El archivo `.env` nunca se sube a git (ya está en `.gitignore`) — es solo para tu copia local.

#### `SECRET_KEY`: ¿qué es y de dónde se saca?

Es una clave que Django usa internamente para firmar cosas sensibles (sesiones de login, tokens, cookies
firmadas, etc.). Si alguien más la conoce, podría falsificar sesiones de otros usuarios en tu sistema.

- **Para desarrollo local**: puedes dejarla vacía en tu `.env` — el sistema usa automáticamente una clave de
  respaldo (definida en `config/settings.py`) para que no tengas que preocuparte por esto mientras pruebas
  en tu computadora.
- **Para producción** (cuando el sistema se vaya a instalar en un servidor real, accesible por otras
  personas): **genera una propia y única**, nunca reutilices la de desarrollo. Se genera así:
  ```
  python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
  ```
  Copia el resultado y pégalo en `SECRET_KEY=` dentro del `.env` **de ese servidor** (no del repositorio).
  Si esta clave se filtra o cambia de servidor, mejor genera una nueva.

#### `DEBUG`: ¿qué es y cómo funciona?

Controla si Django muestra información técnica detallada (el error completo, la línea de código, las
variables en memoria) cuando algo falla, o si en cambio muestra una página de error genérica.

- `DEBUG=True` (para desarrollo local): útil mientras programas, porque ves exactamente qué falló y dónde.
  **Nunca debe usarse así en un servidor real** — esa información detallada también es visible para
  cualquier visitante, y puede exponer datos sensibles del sistema.
- `DEBUG=False` (para producción): si no se define en el `.env`, este es el valor por default — es la
  opción segura. Los errores se muestran de forma genérica al usuario, sin detalles internos.

En pocas palabras: en tu computadora para desarrollar dejas `DEBUG=True`; en cualquier servidor donde el
sistema quede accesible para otras personas, `DEBUG` debe estar en `False` (o simplemente no definirlo, ya
que ese es el default).

#### `ALLOWED_HOSTS`

Lista (separada por comas) de los dominios o IPs desde los que se puede servir el sistema — es una
protección contra cierto tipo de ataques que falsifican el encabezado `Host` de la petición. En desarrollo
local basta con `127.0.0.1,localhost` (ya viene así en el `.env.example`). En producción, agrega aquí el
dominio real (ej. `ALLOWED_HOSTS=midominio.com,www.midominio.com`).

#### Configurar el correo saliente

El sistema manda por correo el cierre de tickets, los avisos de actualización y las contraseñas. Usa dos
opciones, en este orden:

1. **Tu propio servidor SMTP** (primera opción): si defines `EMAIL_HOST` en el `.env`, se usa ese servidor.
2. **Gmail** (segunda opción): si `EMAIL_HOST` está vacío, se usa `smtp.gmail.com` por el puerto 587 con TLS.

Ejemplo para enviar desde `soporte@aicap.mx` (los datos te los da quien administra ese correo):

```
EMAIL_HOST=mail.aicap.mx
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_HOST_USER=soporte@aicap.mx
EMAIL_HOST_PASSWORD=la-contraseña-de-esa-cuenta
EMAIL_FROM=soporte@aicap.mx
```

- Con cifrado SSL (puerto 465) pon `EMAIL_USE_SSL=True` en vez de `EMAIL_USE_TLS`; el puerto se ajusta solo si no lo defines.
- `EMAIL_FROM` es el remitente que ve quien recibe el correo; si lo dejas vacío se usa `EMAIL_HOST_USER`.
- `EMAIL_TIMEOUT` (default 20 segundos) evita que un servidor de correo caído deje la pantalla colgada.
- Para que los correos no caigan en spam, el dominio debe tener SPF, DKIM y DMARC bien configurados, y la cuenta
  debe tener habilitado el envío SMTP autenticado (en Microsoft 365 viene desactivado por default).
- Después de cambiar el `.env`, reinicia el sistema (el servicio de Waitress) para que tome los cambios.

### 5. Preparar la base de datos y arrancar

```
python manage.py migrate
python manage.py runserver
```

Abre `http://127.0.0.1:8000/` (o el puerto que hayas puesto en `PORT`) en tu navegador.

### Para actualizar el proyecto más adelante

Si lo descargaste con `git clone` (Opción A), cuando haya cambios nuevos en el repositorio solo necesitas:
```
git pull
pip install -r requirements.txt
python manage.py migrate
```
(los últimos dos pasos no siempre son necesarios, pero no está de más correrlos por si hay dependencias o
cambios de base de datos nuevos).

## Despliegue en Windows con IIS

Todo lo de esta sección es para cuando el sistema vaya a instalarse en un servidor Windows real, accesible
para otras personas (no aplica a tu ambiente de desarrollo local, que sigue funcionando con `runserver`
exactamente igual que antes).

### 1. Servidor WSGI: Waitress

`runserver` es solo para desarrollo. En Windows, el equivalente de producción a Gunicorn (que no funciona
en Windows) es **Waitress**, ya incluido en `requirements.txt`. Se levanta así:
```
waitress-serve --host=127.0.0.1 --port=8000 --trusted-proxy=127.0.0.1 --trusted-proxy-headers=x-forwarded-proto config.wsgi:application
```
(`--trusted-proxy` hace que Waitress acepte el encabezado `X-Forwarded-Proto` que le manda IIS, necesario para
HTTPS; sin él lo descarta y Django nunca se entera de que la conexión es segura.)

Esto deja el sistema escuchando solo en `127.0.0.1:8000` (no expuesto directo a internet — ese es trabajo
de IIS, ver el punto 4).

Para que seguir corriendo después de reiniciar el servidor (sin depender de una terminal abierta), regístralo
como servicio de Windows con **[NSSM](https://nssm.cc/)**:
```
nssm install SistemaTickets "C:\ruta\al\proyecto\venv\Scripts\waitress-serve.exe" --host=127.0.0.1 --port=8000 --trusted-proxy=127.0.0.1 --trusted-proxy-headers=x-forwarded-proto config.wsgi:application
nssm start SistemaTickets
```

### 2. Archivos estáticos

Antes de arrancar en producción, junta los archivos estáticos (CSS/JS) en una sola carpeta para que IIS los
sirva directamente:
```
python manage.py collectstatic
```
Esto los copia a la carpeta `staticfiles/` (ya excluida de git). En IIS, configura esa carpeta como un
directorio virtual apuntando a `static/` para que se sirvan sin pasar por Django/Waitress.

### 3. Variables de entorno del servidor

En el `.env` **del servidor** (no el de tu compu):
```
DEBUG=False
ALLOWED_HOSTS=tu-dominio-o-ip-real
SECRET_KEY=<genera una nueva, ver sección de Configuración de arriba>
```

### 4. IIS como proxy inverso

1. Activa **IIS** en el servidor ("Activar o desactivar las características de Windows" → Internet
   Information Services).
2. Instala los módulos gratuitos de Microsoft **[URL Rewrite](https://www.iis.net/downloads/microsoft/url-rewrite)**
   y **[Application Request Routing (ARR)](https://www.iis.net/downloads/microsoft/application-request-routing)**.
3. Crea un sitio en IIS Manager apuntando a una carpeta cualquiera (puede ser vacía), y copia ahí el archivo
   de ejemplo [`deploy/iis/web.config`](deploy/iis/web.config) — define la regla que reenvía todo el tráfico
   que llega a IIS hacia `http://127.0.0.1:8000` (donde corre Waitress).
4. En el firewall de Windows, **bloquea el puerto 8000 hacia afuera** — solo IIS (puertos 80/443) debe
   quedar expuesto a internet; Waitress solo debe ser alcanzable desde el propio servidor.
5. Para HTTPS, instala un certificado en IIS — gratis con Let's Encrypt usando
   **[win-acme](https://www.win-acme.com/)**. Los pasos completos están en la siguiente sección.

### Publicar en una subruta (ej. `https://midominio.com/tickets`)

Útil cuando el dominio ya tiene otro sitio en la raíz (la página principal) y el sistema debe colgar de una
ruta. El sistema ya lo soporta con una sola variable; en desarrollo local no hay que tocar nada.

```
Navegador ──► IIS (sitio midominio.com, puerto 80/443)
                └─ aplicación /tickets ──► Waitress (127.0.0.1:8100) ──► Django
```

IIS **quita** `/tickets` al reenviar y Django lo **vuelve a poner** al generar links, cookies y correos.

1. **`.env` del servidor:**
   ```
   URL_PREFIX=tickets
   SITE_URL=http://midominio.com        # solo el origen, SIN /tickets
   ALLOWED_HOSTS=midominio.com
   ```
2. **Waitress** en un puerto interno libre (ej. 8100), como en la sección anterior.
3. **ARR** debe conservar el encabezado `Host` original; si no, Django rechaza los formularios con
   "CSRF verification failed" (Django compara el origen del navegador con el `Host` que recibe):
   ```powershell
   & "$env:windir\System32\inetsrv\appcmd.exe" set config -section:system.webServer/proxy /preserveHostHeader:"True" /commit:apphost
   ```
4. **Carpeta de la aplicación** con el [`web.config`](deploy/iis/web.config) de este repo (ajusta el puerto
   si no usas 8000) y, dentro del sitio existente de IIS, una *aplicación* y el directorio virtual de estáticos:
   ```powershell
   Import-Module WebAdministration
   $sitio = "NOMBRE-DEL-SITIO-EN-IIS"
   New-Item -ItemType Directory -Force C:\SitiosWeb\SistemaTickets-iis | Out-Null
   Copy-Item deploy\iis\web.config C:\SitiosWeb\SistemaTickets-iis\web.config
   New-WebAppPool -Name "SistemaTickets" | Out-Null
   Set-ItemProperty IIS:\AppPools\SistemaTickets -Name managedRuntimeVersion -Value ""
   New-WebApplication -Site $sitio -Name "tickets" -PhysicalPath C:\SitiosWeb\SistemaTickets-iis -ApplicationPool "SistemaTickets"
   New-WebVirtualDirectory -Site $sitio -Application "tickets" -Name "static" -PhysicalPath C:\SitiosWeb\SistemaTickets\staticfiles
   icacls C:\SitiosWeb\SistemaTickets-iis /grant "IIS_IUSRS:(OI)(CI)RX"
   icacls C:\SitiosWeb\SistemaTickets\staticfiles /grant "IIS_IUSRS:(OI)(CI)RX" "IUSR:(OI)(CI)RX"
   ```
5. Prueba `http://midominio.com/tickets/login/`. Si el sitio ya tiene HTTPS, `https://midominio.com/tickets/`
   funciona con el mismo certificado; entonces sigue la sección "Activar HTTPS" (con `web.https.config`).

El `web.config` del *sitio principal* no debe tener reglas que atrapen todas las URL: la aplicación hereda su
configuración. Las cookies de sesión y CSRF quedan limitadas a `/tickets`, así que no se mezclan con la página
principal.

### Activar HTTPS

El sistema ya viene preparado: solo se enciende con variables del `.env` del servidor y no cambia nada en
desarrollo local (`USE_HTTPS=False` por defecto). Orden recomendado:

1. **Nombre de dominio.** Los certificados se emiten para un nombre, no para una IP. Crea un registro DNS
   (ej. `tickets.tuempresa.com`) que apunte a la IP del servidor.
2. **Certificado.** Si el sistema es accesible desde internet, usa Let's Encrypt con win-acme. Si es solo
   interno, usa uno de la CA de la empresa o uno autofirmado (los navegadores mostrarán advertencia salvo que
   se instale en cada equipo).
3. **Enlace HTTPS en IIS.** En IIS Manager, en el sitio: Enlaces > Agregar > tipo `https`, puerto `443`,
   nombre de host y el certificado.
4. **Permitir la variable de servidor** (una sola vez por servidor): IIS Manager > nombre del servidor >
   URL Rewrite > "View Server Variables..." > Add > `HTTP_X_FORWARDED_PROTO`. Sin esto, IIS responde 500.50.
5. **`web.config`.** Usa [`deploy/iis/web.https.config`](deploy/iis/web.https.config) (renómbralo a
   `web.config` en la carpeta del sitio): redirige http a https y manda `X-Forwarded-Proto: https` hacia
   Waitress. Waitress debe arrancar con `--trusted-proxy` (ver paso 1).
6. **`.env` del servidor:**
   ```
   USE_HTTPS=True
   SITE_URL=https://tickets.tuempresa.com
   ALLOWED_HOSTS=tickets.tuempresa.com
   ```
   Con `USE_HTTPS=True` Django marca las cookies de sesión y CSRF como seguras y acepta el origen de
   `SITE_URL` en los formularios (`CSRF_TRUSTED_ORIGINS`, opcional si necesitas más de uno). Los links de los
   correos saldrán con `https://`.
7. **Firewall.** Abre los puertos 80 (para la redirección) y 443; el puerto interno de Waitress sigue
   bloqueado hacia afuera.
8. **Prueba.** Entra por `http://` (debe redirigir a `https://`), inicia sesión y envía un correo de prueba.
9. **HSTS (opcional, al final).** Cuando todo funcione, sube `SECURE_HSTS_SECONDS` (ej. `31536000`) para que
   los navegadores obliguen a usar siempre HTTPS. No lo actives antes: el navegador recuerda la regla por
   todo ese tiempo y, si el certificado falla, el sitio quedaría inaccesible.

Si al iniciar sesión aparece "CSRF verification failed", casi siempre es porque falta `USE_HTTPS=True`, el
`SITE_URL` no coincide con la dirección real, o Waitress no se levantó con `--trusted-proxy`.

#### Usar otro puerto interno (si el 8000 ya está ocupado)

Esta guía usa el puerto **8000** para la comunicación interna entre IIS y Waitress (pasos 1 y 4 de arriba).
Ese puerto **nunca queda expuesto a internet** — solo lo usan IIS y Waitress para hablar entre sí dentro del
mismo servidor. Si en el servidor destino ese puerto ya lo usa otro sistema interno, elige otro (por ejemplo
`8100`) y ponlo en estos 3 lugares, para que coincidan entre sí:

1. **El comando de Waitress** (paso 1, "Servidor WSGI"):
   ```powershell
   waitress-serve --host=127.0.0.1 --port=8100 --trusted-proxy=127.0.0.1 --trusted-proxy-headers=x-forwarded-proto config.wsgi:application
   ```
2. **El servicio de NSSM**:
   ```powershell
   nssm install SistemaTickets "C:\ruta\al\proyecto\venv\Scripts\waitress-serve.exe" --host=127.0.0.1 --port=8100 --trusted-proxy=127.0.0.1 --trusted-proxy-headers=x-forwarded-proto config.wsgi:application
   ```
3. **El `web.config` de IIS** ([`deploy/iis/web.config`](deploy/iis/web.config)), cambia:
   ```xml
   <action type="Rewrite" url="http://127.0.0.1:8100/{R:1}" />
   ```

Y en el firewall de Windows, bloquea hacia afuera el puerto que hayas elegido (8100 en este ejemplo) en vez
del 8000.

La dirección pública del sistema (el dominio o IP que usa la gente) **no cambia** con esto — sigue siendo la
de IIS en el puerto 80/443 de siempre; este puerto interno es invisible para cualquiera fuera del servidor.

> Nota: la variable `PORT=8000` del `.env` es algo distinto — solo aplica a `python manage.py runserver` en
> desarrollo local, y de hecho Django no la lee automáticamente (el puerto de `runserver` se define al
> escribir el comando, ej. `runserver 9000`). No tiene relación con el puerto interno de Waitress en
> producción.

### 5. Base de datos (opcional): pasar de SQLite a PostgreSQL

Si vas a tener varios agentes/clientes usando el sistema al mismo tiempo, conviene cambiar de SQLite a
PostgreSQL (ver también la explicación general en la conversación de configuración). En el `.env` del
servidor:
```
DB_ENGINE=postgresql
DB_NAME=tickets_db
DB_USER=tickets_app
DB_PASSWORD=<contraseña fuerte>
DB_HOST=localhost
DB_PORT=5432
```
Si `DB_ENGINE` no se define (o no es `postgresql`), el sistema sigue usando SQLite automáticamente — no es
obligatorio cambiarlo. El servidor de PostgreSQL debe quedar configurado para escuchar solo en `localhost`
(nunca expuesto directo a internet), igual que Waitress.

### 6. Base de datos (alternativa): SQL Server

También se puede usar **Microsoft SQL Server** (Express u otra edición) en vez de PostgreSQL o SQLite.
Requiere tener instalado en Windows el **ODBC Driver 17 (o superior) for SQL Server** (normalmente ya viene
con la instalación del motor de SQL Server) y los paquetes `mssql-django`/`pyodbc` (ya incluidos en
`requirements.txt`). En el `.env`:
```
DB_ENGINE=mssql
DB_NAME=tickets_db
DB_USER=tickets_app
DB_PASSWORD=<contraseña fuerte>
DB_HOST=localhost\SQLEXPRESS
DB_ODBC_DRIVER=ODBC Driver 17 for SQL Server
```
Si tu instancia no es nombrada (instalación por default sin `\SQLEXPRESS`), usa `DB_HOST=localhost` y
`DB_PORT=1433`. Igual que con PostgreSQL, si `DB_ENGINE` no se define el sistema sigue usando SQLite.

#### Crear la base de datos y el login automáticamente

Django crea las tablas solo (vía `migrate`), pero **no crea la base de datos ni el login** — eso hay que
hacerlo antes, a mano con SSMS o con el script [`deploy/mssql/bootstrap_db.ps1`](deploy/mssql/bootstrap_db.ps1)
que automatiza ambos pasos en uno. Requiere tener SQL Server ya instalado y corriendo (y un login
administrador, normalmente `sa`, con modo mixto de autenticación activado).

Desde PowerShell, en la raíz del proyecto:
```powershell
.\deploy\mssql\bootstrap_db.ps1 -SaPassword "<contraseña del sa>" -AppPassword "<contraseña nueva para la app>" -RunMigrate
```

Esto:
1. Crea la base de datos (`tickets_db` por default) si no existe.
2. Crea un login/usuario dedicado para la app (`tickets_app` por default, nunca usa `sa`) si no existe.
3. Con `-RunMigrate`, corre de una vez `python manage.py migrate` contra esa base.
4. Al final imprime las líneas exactas que debes copiar a tu `.env`.

Es seguro correrlo varias veces — si la base o el login ya existen, no hace nada y sigue de largo. Parámetros
opcionales: `-SqlInstance` (default `localhost\SQLEXPRESS`), `-DbName` y `-AppLogin` (para usar otro nombre
de base o de usuario).

#### Crear todo (base de datos, login y tablas) con un solo script `.sql`

Si vas a instalar el sistema en otro servidor y quieres hacerlo sin PowerShell ni Python instalado ahí
todavía, usa [`deploy/mssql/schema.sql`](deploy/mssql/schema.sql). Es un único script T-SQL que crea **la
base de datos, el login/usuario de la app, y todas las tablas** (generadas a partir de las migraciones del
proyecto) — todo en un solo paso.

**1. Ábrelo en SSMS**, conéctate a la instancia de SQL Server (a cualquier base, ej. `master`) con un login
administrador (ej. `sa`), y dale **Execute** (`F5`). O con `sqlcmd`:
```powershell
sqlcmd -S localhost\SQLEXPRESS -U sa -P "<contraseña del sa>" -i deploy\mssql\schema.sql
```

Por default crea la base `tickets_db` y el login `tickets_app` con una contraseña de ejemplo — **antes de
correrlo, abre el archivo y cambia esa contraseña** (aparece una sola vez, en el `CREATE LOGIN`, cerca del
principio). Si quieres otro nombre de base o de login, usa Buscar y Reemplazar en todo el archivo. Es seguro
correrlo varias veces: si la base, el login o las tablas ya existen, no se vuelven a crear.

**2. Ajusta el `.env`** de ese servidor con los datos de esa base (`DB_ENGINE=mssql`, `DB_NAME`, `DB_USER`,
`DB_PASSWORD`, `DB_HOST`) — **no hace falta correr `python manage.py migrate` ahí**, porque el script ya
deja registradas las migraciones como aplicadas (Django lo reconoce como "sin migraciones pendientes").

**3. Arranca la app normalmente** ahí (ver la sección de despliegue con IIS más abajo, o `runserver` si es
solo para probar).

Si más adelante agregas migraciones nuevas al proyecto, regenera el script:
```powershell
python deploy/mssql/generate_schema_sql.py
```
Más detalles y notas técnicas en [`deploy/mssql/README.md`](deploy/mssql/README.md). (`bootstrap_db.ps1`, de
la sección anterior, sigue disponible como alternativa si prefieres PowerShell en vez de un `.sql`.)
