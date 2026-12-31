# Arquitectura

## Capas

**Componentes y dirección de las llamadas**

```mermaid
flowchart TD
  n_web(["Navegador: web/index.html, app.js y style.css"])
  n_srv["server.py: servidor HTTP local y trabajos en hilos"]
  n_ana["analyze.py: orquesta el análisis"]
  n_sal["informe.py, correo.py, contactos.py"]
  n_pub["publish.py y ficha.py"]
  n_dec["Decodificadores y buscadores de señal"]
  n_orb["sat.py: órbita y datos de SatNOGS"]
  n_base["config.py, audio.py y entrada.py"]
  n_web -->|"JSON por HTTP"| n_srv
  n_srv --> n_ana
  n_srv --> n_sal
  n_srv --> n_pub
  n_ana --> n_dec
  n_ana --> n_orb
  n_pub --> n_base
```

El diagrama resume las llamadas principales. `config`, `audio` y `sat` también se usan desde otros módulos.

## Módulos

| Módulo | Responsabilidad |
|---|---|
| `server.py` | API HTTP con clave de sesión, archivos estáticos, subida de grabaciones, notas y trabajos en segundo plano. |
| `analyze.py` | Recorre todas las etapas del análisis y escribe `resultado.json`, resumen, notas y registro. |
| `config.py` | Rutas, perfil de la estación, locator y localización de ffmpeg y gr_satellites. |
| `entrada.py` | ZIP de SATCOM Tracker, archivo IQ asociado e inspección al cargar. |
| `audio.py` | Lectura con ffmpeg, hora de inicio, `pass.json`, niveles, filtros. |
| `sat.py` | Caché de SatNOGS, TLE, elevación, Doppler, vecinos y próximos pases. |
| `sstv.py` | Detección y decodificación de SSTV Robot 36. |
| `sstv_debil.py` | SSTV Robot 36 muy débil, desde la I/Q. |
| `cw.py` · `cwglide.py` | Morse de tono fijo y de tono que deriva. |
| `melodia.py` · `fm_ventanas.py` | Melodías de baliza; ventana de sintonía y portadoras FM. |
| `digital.py` | Decodificación opcional con gr_satellites y controles de ruido. |
| `kostka.py` · `kostka_debil.py` · `kostka_pase.py` | CW y AX.25 9600 de KOSTKA, lectura de señal débil y reporte. `kostka.py` y `kostka_debil.py` también los reutiliza T.MicroSat. |
| `funcube.py` | AO-73 / FUNcube-1. |
| `tmicrosat.py` | T.MicroSat-1 y T.MicroSat-2: tramas y audio demodulado del IQ. |
| `informe.py` · `correo.py` · `contactos.py` | Informe PDF, borrador de correo y directorio de contactos. |
| `paralelo.py` | Reparte entre varios núcleos los trabajos lentos formados por piezas independientes (hasta 8 procesos, dejando 2 libres). |
| `publish.py` · `ficha.py` | Paquetes para redes y reportes; imagen informativa del satélite. |

## Programas y bibliotecas externos

| Dependencia | Para qué | Si falta |
|---|---|---|
| numpy, scipy | Todo el procesado de señal | La app no funciona |
| ephem | Órbita, Doppler, eclipse | La app no funciona |
| matplotlib, Pillow | Figuras, tarjetas, imágenes | La app no funciona |
| ffmpeg / ffprobe | Leer audio, filtrar, crear MP3 y video | No se puede analizar |
| GNU Radio + gr-satellites | AO-73 (corrector de errores y telemetría) y decodificación digital | AO-73 no se decodifica; lo digital se omite |
| Microsoft Edge o Chrome | Convertir el informe HTML en PDF | Queda el informe en HTML |

## Acceso a la red

El procesado es local. La app solo sale a internet en estos casos:

| Cuándo | Destino | Qué se envía |
|---|---|---|
| Al actualizar datos o si la caché tiene más de 3 días | API de SatNOGS DB | Petición de las listas completas |
| Al crear la ficha, si no está la foto en caché | Servidores de imágenes de SatNOGS | El nombre del archivo de la foto |
| Al pulsar «Buscar correos en la web del operador» | La web del operador que figura en SatNOGS | Peticiones de páginas, sin datos del usuario |

## Una petición de análisis

**Intercambio entre la interfaz y el servidor**

```mermaid
sequenceDiagram
  participant A0 as Navegador
  participant A1 as server.py
  participant A2 as Hilo de análisis
  participant A3 as Disco
  A0->>A1: POST /api/subir (bytes del archivo)
  A1->>A3: guarda en datos/entrada
  A0->>A1: GET /api/inspeccionar
  A1-->>A0: hora, satélite, frecuencia, si hay IQ
  A0->>A1: POST /api/analizar
  A1->>A2: _trabajo(analyze.analizar)
  A1-->>A0: identificador del trabajo
  A0->>A1: GET /api/trabajo/ID cada 0,9 s
  A1-->>A0: estado, progreso y registro
  A2->>A3: resultado.json, figuras, audios
  A1-->>A0: estado «listo» y resultado
```

## Decisiones de diseño visibles en el código

- **Sin base de datos:** cada captura es una carpeta con su `resultado.json`.
- **Sin framework web:** `ThreadingHTTPServer` de la biblioteca estándar.
- **Cada etapa opcional se protege con `try`:** si falla CW con deriva, melodías, FM, ficha, KOSTKA o un satélite de datos, el análisis continúa y lo registra. SSTV, CW fijo, decodificación digital y espectrograma no tienen esa protección: un error allí detiene el análisis.
- **Honestidad de resultados:** las lecturas sin verificación independiente se rotulan como tentativas.
