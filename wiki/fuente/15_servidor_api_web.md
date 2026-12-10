<!-- grupo: Referencia -->
# Servidor, API e interfaz web

## Servidor (`server.py`)

- Usa solo la biblioteca estándar: `ThreadingHTTPServer`.
- Escucha en **127.0.0.1**, puerto 8765. Si está ocupado, prueba los 19 siguientes.
- Sirve la interfaz desde `web/` y los archivos de resultados bajo `/datos/`. Admite descargas parciales (cabecera `Range`) para poder saltar dentro de un audio o video.
- Cada petición pasa por `_local`: el `Host` debe ser `127.0.0.1` o `localhost`, y si el navegador envía `Origin`, debe coincidir. Esto impide que **una página web abierta en tu navegador** use la API.
- Sirve este wiki desde `wiki/html/` bajo `/wiki/`; la pestaña Wiki lo muestra en un marco. Si la carpeta no existe, la pestaña muestra un aviso de «no existe».
- Además, todo lo que empieza por `/api/` y `/datos/` exige la **clave de la sesión** (ver abajo). Los archivos de `web/` y del wiki no la necesitan.

Al reanalizar una captura, la hora no se recorta: ver [Entrada, hora y órbita](05_entrada_hora_orbita.md).

## Clave de sesión

```secuencia Cómo entra el navegador
actores: server.py; Ventana negra; Navegador
server.py -> Ventana negra: imprime el enlace con ?k=clave
server.py -> Navegador: abre ese enlace
Navegador -> server.py: GET /?k=clave
server.py --> Navegador: 303 a / con cookie HttpOnly y SameSite=Strict
Navegador -> server.py: GET /api/... con la cookie
server.py --> Navegador: datos
nota server.py: sin cookie válida responde 401
```

La clave se genera al arrancar (`secrets.token_urlsafe(32)`), no se guarda en disco y no aparece dentro de la página: otro programa que descargue la interfaz no la obtiene. La cookie lleva el puerto en el nombre, así que dos copias abiertas no se pisan. Sus límites están en [Seguridad](19_seguridad_privacidad.md).

## Rutas de consulta (GET)

| Ruta | Parámetros | Devuelve |
|---|---|---|
| `/api/perfil` | — | Estación, y si se encontraron ffmpeg y gr_satellites |
| `/api/satelites` | `q` | Satélites por nombre o NORAD, con transmisores |
| `/api/capturas` | — | Lista para el diario |
| `/api/captura/<id>` | — | El `resultado.json` de una captura |
| `/api/trabajo/<id>` | — | Estado, progreso, registro y resultado de un trabajo |
| `/api/inspeccionar` | `archivo` | Qué se reconoce del archivo subido (si es ZIP, lo extrae) |
| `/api/pases` | `norads`, `horas`, `min_elev` | Próximos pases |
| `/api/contactos` | `norad`, `nombre` | Directorio, guardados y enlaces de búsqueda |
| `/api/notas` | `id` | El texto de `notas.md` |
| `/datos/<ruta>` | — | Un archivo dentro de la carpeta de datos |

Cualquier otra ruta se busca dentro de `web/`.

## Rutas de acción (POST)

El cuerpo es JSON (máximo 2 MB), excepto en `/api/subir`.

| Ruta | Campos | Hace |
|---|---|---|
| `/api/subir` | `nombre` en la URL; el cuerpo es el archivo | Guarda en `datos/entrada/` con el nombre saneado. Solo audio, video o ZIP, hasta 4 GB; si la carga se corta, no queda nada y no pisa un archivo anterior |
| `/api/perfil` | campos de la estación | Valida locator, tipos de cada campo y diferencia con UTC; guarda solo los campos conocidos |
| `/api/actualizar` | — | Descarga de nuevo los datos de SatNOGS |
| `/api/analizar` | `archivo`, `norad`, `freq`, `nombre`, `inicio`, `zona`, `cw_freq`, `digital` | Crea un trabajo de análisis |
| `/api/reanalizar_cw` | `id`, `cw_freq` | Repite el análisis completo con ese tono (sin decodificación digital genérica) |
| `/api/publicar` | `id`, `tipo`, `n`, `correo_op` | Crea un paquete. Tipos: `sstv`, `melodia`, `pase`, `cw_deriva`, `camsat`; cualquier otro valor se trata como `cw` |
| `/api/informe` | `id`, `idioma`, `elevacion` | Crea el informe |
| `/api/correo` | `id`, `para`, `idioma`, `elevacion`, `adjuntar_datos` | Crea el borrador |
| `/api/contactos/buscar` | `norad` | Busca direcciones en la web del operador |
| `/api/contactos/guardar` | `norad`, `correo`, `uso`, `fuente` | Guarda un contacto |
| `/api/notas` | `id`, `texto` | Guarda `notas.md`; si cambia, añade antes la versión anterior a `notas_historial.md` |
| `/api/abrir` | `ruta` | Abre en Windows una carpeta de `datos/` o el `borrador.eml` de una captura; rechaza lo demás |

Las rutas que reciben un `id` solo aceptan el nombre de una carpeta que esté directamente en `datos/capturas/` (`config.carpeta_captura`).

Códigos de error: 403 si el origen no es local; 401 si falta la clave; en GET, 404 si no existe y 500 ante otros fallos; en POST, 404 para rutas desconocidas y 400 ante errores.

## Trabajos en segundo plano

```secuencia Análisis de una captura
actores: Navegador; server.py; Hilo de trabajo; analyze.py
Navegador -> server.py: POST /api/analizar
server.py -> Hilo de trabajo: crear trabajo
server.py --> Navegador: identificador
Hilo de trabajo -> analyze.py: analizar(...)
Navegador -> server.py: GET /api/trabajo/id cada 900 ms
server.py --> Navegador: progreso y registro
analyze.py --> Hilo de trabajo: resultado o error
Navegador -> server.py: GET /api/trabajo/id
server.py --> Navegador: estado listo y resultado
nota Navegador: muestra la pantalla de resultado
```

Los trabajos viven **en memoria**; se conservan los que están corriendo y, al crear uno nuevo, solo los últimos 20 terminados. Si cierras la app, se pierden y no se reanudan. No hay botón para cancelar. Nada impide lanzar dos análisis a la vez.

> Si una de las consultas de progreso falla, la interfaz **deja de consultar sin mostrar aviso**. El análisis puede seguir en el servidor: revisa el Diario más tarde.

## Interfaz (`web/`)

HTML, CSS y JavaScript sin librerías ni paso de compilación.

| Vista | Funciones principales de `app.js` |
|---|---|
| Estación | `cargarPerfil`, `pintarPerfil` |
| Nueva captura | `subirVarios`, `subir`, `buscarSat`, `seguir` |
| Diario | `cargarDiario`, `insignia` |
| Pases | `pases` |
| Wiki | `ver` carga el marco la primera vez que se abre |
| Resultado | `mostrar`, `panelFuncube`, `panelTms`, `panelKostka`, `panelDebil`, `panelContacto`, `publicar`, `reCw` |

Detalles de comportamiento:

- Si subes **varios ZIP**, se envían todos y se inspecciona el último; la extracción reúne las partes del mismo pase.
- El texto pasa por `esc()` antes de insertarse como HTML en los paneles. Los enlaces externos solo se crean si empiezan por `http://` o `https://`.
- El veredicto se pinta en verde si contiene `SSTV RECIBIDA`, `TRAMA`, `TELEMETRÍA DECODIFICADA`, `IMAGEN SSDV`, `CW DECODIFICADA` o `TELEMETRÍA CW`. Por esa regla, «POSIBLE TRAMA DIGITAL: revisar» también sale en verde.
- El texto del CW de tono fijo solo se muestra con confianza de 0,5 o más.

- Notas: `cargarNotas` pide el texto al abrir el resultado; el cuadro y el botón están desactivados hasta que llega, para que un fallo de carga no pueda borrar nada.
- Cargas: `enviar` muestra el motivo cuando el servidor rechaza un archivo.
