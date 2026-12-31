<!-- grupo: Calidad -->
# Seguridad y privacidad

Revisión hecha leyendo el código y probando contra un servidor local **de prueba**, con una carpeta de datos temporal. No es una auditoría completa.

## Modelo de amenazas

RadioPases es una app de un solo usuario que corre en tu computador. Los riesgos realistas son: una página web que intente usar la app, un archivo externo malicioso (ZIP, `pass.json`, datos de internet), otro programa del mismo equipo y **compartir sin querer** datos que te ubiquen.

## Protecciones

| Protección | Dónde |
|---|---|
| Escucha solo en 127.0.0.1 | `server.main` |
| Rechaza `Host` u `Origin` ajenos | `server._local` |
| API y datos exigen la clave de la sesión | `server._autorizado` |
| Un identificador de captura solo puede nombrar una carpeta de `datos/capturas/` | `config.carpeta_captura` |
| `/datos/` y los archivos web no salen de su carpeta | `server.do_GET` |
| Cargas: solo audio, video o ZIP, hasta 4 GB, sin archivos a medias | `server.H._subir` |
| Del ZIP solo se extraen `.wav` y `_pass.json`, con nombres planos y límite de tamaño | `entrada._extraer` |
| Solo se abren carpetas de datos y el borrador de correo | `server._abrible` |
| El TLE de un `pass.json` se valida antes de usarlo | `sat.tle_valido` |
| El destinatario de correo se valida; la app no envía correo | `correo.crear` |
| El buscador limita protocolos, puertos, direcciones, tamaño y páginas, y conecta a la IP comprobada | `contactos` |
| El texto de datos se escapa en el HTML del informe y en los paneles | `informe._html`, `esc` en `app.js` |
| Los CSV neutralizan textos que parezcan fórmulas | `config.celda_csv` |

## Hallazgos de la revisión y su corrección (v7.2)

Estaban presentes hasta v7.1. «Antes» indica cómo se confirmó el fallo.

| N.º | Fallo | Antes | Corrección en v7.2 |
|---|---|---|---|
| S1 | `/api/notas` podía crear o reemplazar `notas.md` fuera de las capturas | Comprobado | Validación del identificador |
| S2 | La consulta de una captura, el reanálisis y la publicación podían leer un `resultado.json` ajeno | Consulta y publicación comprobadas; reanálisis por lectura | La misma validación; además el `id` lo fija la carpeta y el audio debe estar en `datos/` |
| S3 | Un programa local sin `Origin` podía usar toda la API | Comprobado | Clave de sesión |
| S4 | Las cargas no limitaban tipo ni tamaño | Tipo comprobado; tamaño por lectura | Lista de tipos, máximo 4 GB y escritura completa o nada |
| S5 | Cargando y luego abriendo se podía pedir a Windows que abriera cualquier archivo | Por lectura | Solo carpetas y el borrador de correo |
| S6 | El buscador resolvía el nombre dos veces, y el DNS podía cambiar entre medio | Por lectura | Se conecta a la IP comprobada, sin proxy |
| S7 | Los trabajos terminados no se borraban de la memoria | Por lectura | Quedan los últimos 20 terminados |
| CSV | Un texto recibido podía ejecutarse como fórmula | Por lectura | Apóstrofo delante del texto |

Además, **Guardar notas** ya no puede perder lo anterior: el cuadro carga el archivo y cada versión reemplazada pasa a `notas_historial.md`.

Todo se probó contra un servidor temporal con datos de ejemplo (ver [Pruebas](20_pruebas_limites.md)). En S5 se sustituyó la función de Windows que abre archivos, para no abrir nada de verdad; en S6 se simuló un DNS que cambia.

## Lo que la clave no cubre

- **Programas que se ejecutan con tu usuario** pueden leer tus archivos, tu navegador o la ventana negra: contra ellos la clave no es una barrera.
- Los navegadores no separan las cookies **por puerto**: si visitas otro servidor local en 127.0.0.1, tu navegador puede enviarle la cookie de RadioPases. No abras servidores locales en los que no confíes mientras la app esté abierta.
- La conexión local es HTTP sin cifrar y no hay límite de intentos. La app está pensada **solo para tu equipo**: no la expongas a la red.
- Esta revisión no es una auditoría completa.

## Privacidad

La regla que se busca es: **hacia fuera, solo el locator de 4 caracteres (por ejemplo, JJ00), sin coordenadas**.

El informe y el correo la cumplen para el locator y, por defecto, no dicen la elevación. Las publicaciones de Instagram **sí** dicen la altura máxima, la distancia mínima (a 50 km) y el rumbo (ocho puntos) del pase, sin la hora exacta. El resto de salidas necesita revisión:

| N.º | Salida | Qué lleva |
|---|---|---|
| P1 | Espectrograma del análisis | Hora exacta y curva completa de elevación |
| P2 | Archivos privados del paquete SSTV y del paquete CW | Hora, elevación y, en SSTV, distancia |
| P3 | Publicaciones, ficha e informe | Ciudad (las publicaciones, solo ciudad y locator de 4) |
| P4 | Formulario de ARISS | Altitud de la estación |
| P5 | Borrador y LEEME del reporte KOSTKA | Elevación de cada baliza |
| P6 | CSV y KISS de T.MicroSat-1 y 2; su tabla en el PDF | Bytes con el GPS del satélite (en el PDF, solo el inicio de cada trama). El CSV incluye tu hora local |
| P7 | Informes y borradores | Tu nombre y, en informe y correo, tu dirección de correo |
| P8 | `resultado.json` y la pantalla de resultado | Elevaciones y distancias en el tiempo; evita compartir capturas de pantalla completas |

**Por qué importa:** con la órbita publicada de un satélite, una hora exacta junto con una elevación cercana al cenit, una distancia mínima o la posición GPS del satélite permiten estimar desde dónde se recibió.

**Antes de compartir:** quita la elevación y la distancia, no publiques espectrogramas con la curva de elevación y envía los CSV o KISS solo al operador del satélite.

## Qué sale a internet

| Conexión | Cuándo |
|---|---|
| API de SatNOGS | Cuando faltan los datos o tienen más de 3 días, y con el botón de actualizar |
| Fotografías de SatNOGS | La primera vez de cada ficha; se identifica como `RadioPases/1.0` |
| Web del operador | Solo al pulsar «Buscar correos» |

El análisis de audio ocurre en tu equipo; la app no sube grabaciones. Para el PDF, Edge o Chrome abren un archivo local con un perfil temporal.
