# Cómo colaborar

Se agradecen los reportes, las pruebas con grabaciones propias y las mejoras.

## Reportar un error

Abre una incidencia (*issue*) con:

- satélite, NORAD y frecuencia;
- qué esperabas y qué salió (el veredicto y los avisos de la app);
- versión de Windows, radioconda y gr-satellites.

**No adjuntes** grabaciones, `pass.json`, `timeline.csv`, informes ni la carpeta `datos/` sin revisarlos: pueden mostrar dónde está tu estación. No publiques indicativos ni mensajes de otras personas.

## Proponer cambios

- Prueba antes con `python pruebas/banco.py` (con el Python de radioconda).
- Nada se presenta como recibido sin una comprobación de errores que cierre. Si algo se deduce o se corrige, la app debe decirlo.
- Si tomas formatos o código de otro proyecto, añádelo a `NOTICE` con su licencia.
- Los aportes se publican bajo GPL-3.0-or-later.
