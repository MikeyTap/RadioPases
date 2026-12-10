<!-- grupo: Referencia -->
# Datos y archivos

Todo se guarda en la carpeta `datos/`, junto a la aplicación. La variable de entorno `RADIOPASES_DATOS` permite usar otra, útil para hacer pruebas sin tocar tus capturas. No hay base de datos: son archivos JSON, CSV, imágenes y audios.

## Carpeta `datos/`

```
datos/
├─ perfil.json                  tu estación (nombre, correo, grid…)
├─ registro_capturas.csv        una fila por captura (separador «;»)
├─ contactos_guardados.json     correos que guardaste
├─ entrada/                     archivos subidos y ZIP extraídos
├─ referencias/satnogs/         satellites.json, transmitters.json, tle.json, imagenes/
├─ capturas/
│  └─ AAAA-MM-DD_HHMM_Nombre/   una carpeta por captura
└─ publicaciones/               paquetes para compartir
```

El nombre de la carpeta de captura usa la hora **local** de inicio, con precisión de minutos, y el nombre del satélite. **Analizar de nuevo** la misma grabación usa la misma carpeta y reemplaza resultados. Dos grabaciones distintas del mismo satélite que empiecen en el mismo minuto compartirían carpeta.

## Carpeta de una captura

| Ruta | Contenido | Cuándo existe |
|---|---|---|
| `audio/` | Copia del audio analizado, y del IQ y `pass.json` si los hay | Siempre |
| `resultado.json` | Resultado completo del análisis | Siempre |
| `notas.md` | Tus notas (se crea con una plantilla) | Siempre |
| `notas_historial.md` | Versiones anteriores de las notas, con fecha | Tras cambiar notas que ya tenían texto |
| `resultados/resumen.md` | Resumen legible | Siempre |
| `resultados/espectrograma.png` | Cuatro paneles | Siempre |
| `resultados/mejorado_completo.wav` | Audio filtrado de 250 a 4500 Hz y normalizado | Siempre |
| `resultados/ficha_satelite.png` | Ficha | Si se pudo crear |
| `resultados/sstv/` y `mejorado_SSTV_N.wav` | Imágenes y audio del tramo | Con SSTV |
| `resultados/CW_limpio.wav`, `CW_filtrado_amplificado.wav` | CW de tono fijo | Si indicaste el tono |
| `resultados/cw_deriva_N_tono_fijo.wav` y `.mp3` | CW con deriva | Si se detectó |
| `resultados/melodia_N…` | Audios y espectrograma | Con melodías |
| `resultados/AO73/` | CSV, KISS, historia de órbita | AO-73 |
| `resultados/TMicroSat1/` o `TMicroSat2/` | CSV y KISS | T.MicroSat con tramas |
| `resultados/OptiSat/` | CSV y KISS | OptiSat con tramas |
| `resultados/reporte_KOSTKA/` | Borrador, CSV y ZIP | KOSTKA con algo que reportar |
| `resultados/decodificacion_hexdump.txt` | Salida de gr_satellites | Con la casilla digital |
| `informe/` | HTML y PDF | Al crear informe o correo |
| `correo/` | `borrador.eml`, `correo.txt`, adjuntos | Al redactar. **Se borra y se vuelve a crear cada vez** |

Los archivos de resultados de un análisis anterior que ya no se generen **no se borran** de la carpeta.

En los CSV, un texto que empiece por `=`, `+`, `-`, `@`, tabulador o retorno y **no** sea un número lleva un apóstrofo delante (`config.celda_csv`), para que una hoja de cálculo no lo ejecute como fórmula. Si procesas esos CSV con un programa, tenlo en cuenta. Los KISS conservan los bytes sin cambios.

## `resultado.json`

| Clave | Contenido |
|---|---|
| `id` | Nombre de la carpeta |
| `nombre`, `norad`, `freq_mhz` | Satélite y sintonía |
| `inicio_utc`, `inicio_local`, `fuente_hora`, `aviso_hora` | Hora y de dónde salió |
| `tle` | Fuente, época y edad en días (desde v7.1) |
| `niveles` | Duración, pico, RMS y muestras recortadas |
| `visible`, `elev_max`, `paso` | Geometría: sobre el horizonte, elevación máxima, AOS/TCA/LOS |
| `orbita` | Tabla cada 30 s: `t`, `elev`, `az`, `dist_km`, `doppler_khz`, `desfase_khz` |
| `vecinos` | Hasta 6 satélites cercanos en frecuencia |
| `cortes_memoria` | Segundos donde el radio calló |
| `transmisores` | Lista de SatNOGS |
| `estacion` | Indicativo, locator de 4 caracteres, radio, antena, cable, grabador |
| `audio` | Ruta relativa a `datos/` |
| `sstv`, `melodias`, `cw_deriva` | Listas de hallazgos |
| `cw` | `candidatos` y `analisis` |
| `digital` | Resultado por perfil, con controles |
| `fm` | `ventana_sintonia` y `episodios` |
| `kostka`, `funcube`, `tmicrosat` | Solo para esos satélites |
| `avisos_datos` | Avisos de los decodificadores de datos |
| `archivos` | Espectrograma, audio mejorado, ficha, CW limpio |
| `veredicto` | Frase resumen según [la cadena de reglas](04_flujo_analisis.md) |
| `resumen_md` | Copia del resumen |

Si el `pass.json` trae datos del receptor, el campo del radio queda como `SDR <modelo> (<modo>)` en lugar del radio de tu perfil.

> `resultado.json` incluye `orbita`, con tus ángulos de elevación y distancias cada 30 s. **No lo compartas** si te preocupa que se pueda estimar tu ubicación.

## `perfil.json`

| Campo | Uso |
|---|---|
| `indicativo`, `nombre`, `correo`, `ciudad` | Firma de informes, correos y publicaciones |
| `grid`, `altitud_m` | Cálculos de órbita. Hacia fuera, el grid se recorta a 4 caracteres |
| `utc_offset_h` | Conversión entre UTC y hora local |
| `radios`, `radio_activo`, `antenas`, `antena_activa` | Equipo en uso |
| `cable_m`, `preamplificador`, `grabador` | Datos para reportes |
| `favoritos` | Satélites para calcular pases |

Si el archivo no existe o está dañado, se usan los valores de ejemplo escritos en `config.py`, sin avisar. El archivo `perfil.json` contiene datos personales.
