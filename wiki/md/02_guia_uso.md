# Guía de uso

## Antes de empezar

Abre la pestaña de la estación y escribe tu indicativo, locator, altitud y diferencia con UTC. Con el locator de fábrica (`JJ00`) la app no analiza: sin tu ubicación no puede saber si el satélite se veía.

## Arranque

`INICIAR.bat` busca **radioconda**, ajusta el `PATH` y ejecuta `run.py`. El servidor escucha en `127.0.0.1`, puerto 8765 (si está ocupado prueba los 19 siguientes) y abre el navegador. Con `--sin-navegador` no lo abre.

**Entra siempre por la pestaña que abre la app.** Cada arranque crea una clave nueva que viaja en el enlace de entrada. Un favorito o una pestaña de una sesión anterior mostrarán «Falta la clave de esta sesión». Si el navegador no se abre, copia el enlace que aparece en la ventana negra. No compartas ese enlace ni capturas de esa ventana.

Las lámparas de la cabecera indican si se encontraron **ffmpeg** y **gr_satellites**, y si hay un proceso en marcha.

## Pestañas

| Pestaña | Para qué |
|---|---|
| ШТАБ · Estación | Indicativo, grid, altitud, zona horaria, nombre, correo, ciudad, cable, preamplificador, forma de grabar, radios y antenas. Botón para actualizar los datos de SatNOGS. |
| ПРИЁМ · Nueva captura | Cargar la grabación, elegir satélite y frecuencia, lanzar el análisis. |
| ЖУРНАЛ · Diario | Lista de capturas analizadas con su veredicto. |
| ПРОГНОЗ · Próximos pases | Pases sobre tu grid con elevación máxima de al menos 10°. Si no escribes satélites usa los favoritos del perfil; el plazo inicial es de 24 horas. |
| СПРАВКА · Wiki | Este wiki, dentro de la app. Funciona sin internet y tiene un enlace para abrirlo en una pestaña aparte. |
| ИТОГ · Resultado | Aparece al abrir o terminar un análisis. |

## Analizar un pase

**Pasos para analizar un pase**

```mermaid
flowchart TD
  n_a(["Abrir «Nueva captura»"])
  n_b["Arrastrar el audio, o las 3 partes ZIP juntas"]
  n_c{"¿La app reconoció satélite, frecuencia y hora?"}
  n_d["Completar a mano: NORAD, MHz y, solo si falta, la hora de inicio"]
  n_e["Pulsar «Analizar pase»"]
  n_f["Seguir la barra y el registro. No cerrar la ventana negra"]
  n_g(["Resultado con veredicto"])
  n_a --> n_b
  n_b --> n_c
  n_c -->|"no"| n_d
  n_c -->|"sí"| n_e
  n_d --> n_e
  n_e --> n_f
  n_f --> n_g
```

> **Hora de inicio:** si el archivo ya la trae, deja la casilla en blanco. Una hora escrita a mano tiene prioridad sobre todo lo demás; si difiere más de 90 s de la del nombre del archivo, la app lo avisa.

## Qué grabación hace falta para cada cosa

| Objetivo | Audio suelto (radio portátil) | Grabación IQ a 48 kS/s (SDR) |
|---|---|---|
| SSTV Robot 36 | Sí | La app analiza el audio que la acompaña |
| CW de tono fijo o con deriva | Sí | La app analiza el audio que la acompaña |
| Melodías de baliza y portadoras FM | Sí | La app analiza el audio que la acompaña |
| KOSTKA, CW | Sí | Sí |
| KOSTKA, telemetría 9600 | Solo con audio de discriminador sin filtro; lo normal es que no salga | Sí, con al menos ±7 kHz de ancho |
| AO-73 | **No** | **Obligatoria** |
| T.MicroSat-1, tramas | **No** | **Obligatoria**, con ancho suficiente |
| T.MicroSat-2, tramas | **No** | **Obligatoria**, con ancho suficiente |
| T.MicroSat-2, melodía | Se busca, pero una melodía débil puede no salir | Se demodula el IQ centrado en el satélite |

## La pantalla de resultado

Muestra, en este orden, veredicto y audios, avisos de decodificación, AO-73, T.MicroSat, KOSTKA, informe y correo, imágenes SSTV, melodías, ficha del satélite, botones de publicación, CW con deriva, CW fijo, espectrograma y órbita, sintonía frente al Doppler, satélites vecinos y notas. Los bloques que dependen de un hallazgo aparecen solo si lo hubo.

> **Notas:** el cuadro muestra lo que hay en `notas.md`. Al guardar un cambio, la versión anterior se **añade** a `notas_historial.md`, en la carpeta de la captura. Si las notas no se pueden cargar, el botón de guardar queda desactivado. Lo sobrescrito antes de v7.2 no quedó en ese historial.

- **Analizar CW** (indicando la frecuencia del tono) vuelve a ejecutar **todo** el análisis de esa captura, con la decodificación digital desactivada. En capturas de KOSTKA, AO-73 o T.MicroSat puede tardar varios minutos.
- **Informe y correo:** ver [Informe, correo y contactos](13_informe_correo_contactos.md). La app **no envía** correos.
- **Publicaciones:** ver [Publicaciones](14_publicaciones_ficha.md). Antes de compartirlas lee la [sección de privacidad](19_seguridad_privacidad.md).

## Problemas frecuentes

| Mensaje o síntoma | Causa probable | Qué hacer |
|---|---|---|
| «Falta la clave de esta sesión» | Pestaña vieja, favorito o dirección escrita a mano | Abrir el enlace de la ventana negra o reiniciar con `INICIAR.bat` |
| «Tipo de archivo no admitido» | No es audio, video ni ZIP | Cargar la grabación o el ZIP del SDR (máximo 4 GB) |
| «No encuentro ffmpeg» | radioconda no instalado o no encontrado | Abrir con `INICIAR.bat` |
| «No pude saber la hora de inicio» | Ni `pass.json`, ni nombre, ni metadato traen hora | Escribirla en el formulario |
| «SIN DECODIFICAR: falta la IQ o falló el proceso» | Satélite de datos sin grabación IQ de 48 kS/s, o error del decodificador | Cargar la parte *baseband* del ZIP; leer los avisos |
| «No hay ningún WAV todavía» | Se cargó una sola parte del ZIP (la de datos) | Seleccionar las tres a la vez |
| Satélite «BAJO EL HORIZONTE» | Hora, satélite u órbita equivocados | Revisar hora (UTC o local) y NORAD |
