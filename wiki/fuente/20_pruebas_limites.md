<!-- grupo: Calidad -->
# Pruebas, evidencia y límites

## Cómo leer los resultados de la app

| Nivel | Qué significa | Ejemplos |
|---|---|---|
| Verificado por el propio protocolo | La señal recibida pasa un código de comprobación | Tramas AO-73 aceptadas por Reed-Solomon; AX.25 con CRC recibido |
| Verificado con cautela | Pasa el CRC, pero tras probar muchas variantes | Tramas marcadas `debil` en T.MicroSat-1 |
| Visible | Se puede juzgar con los ojos o los oídos | Imagen SSTV, melodía, tono CW |
| Tentativo | Interpretación automática sin comprobación | Texto CW, lectura débil de KOSTKA |
| No confirmado | La app lo presenta «por revisar» | Tramas digitales genéricas, portadoras FM |

Un CRC o Reed-Solomon correcto demuestra que los bytes son coherentes. **No prueba** por sí solo la hora, el lugar ni quién transmitió. La confirmación externa la da el operador del satélite.

## Pruebas hechas

No hay una batería automática de pruebas dentro del proyecto. Las comprobaciones se hicieron con guiones aparte durante el desarrollo, sobre grabaciones reales.

| Prueba | Resultado |
|---|---|
| AO-73, una grabación real | 12 tramas |
| La misma grabación de AO-73 invertida en el tiempo | 0 tramas |
| T.MicroSat-1, una grabación real | 27 tramas |
| T.MicroSat-1 invertida en el tiempo | 0 tramas |
| T.MicroSat-1 contra 28 tramas de referencia obtenidas a mano | 0 nuevas; falta 1 débil |
| KOSTKA, una grabación real | 2 balizas 9600 leídas con señal débil, **sin CRC verificado** |
| Elección del TLE con `pass.json` correctos y alterados | Los alterados se rechazan |
| Correo con destinatario que intenta inyectar cabeceras | Rechazado |
| Identificador fuera de la carpeta en el informe; origen o host ajenos | Rechazados |
| v7.4, T.MicroSat-2, una grabación real, con `analyze.analizar` | 26 tramas (10 y 16) y melodía de 6 notas desde el IQ; informe y publicaciones generados |
| v7.4, T.MicroSat-2, 48 ráfagas más fuertes invertidas en el tiempo | 0 tramas |
| v7.4, detector de melodía desde el IQ en otros satélites y en frecuencias sin señal (18 casos) | Ninguna melodía. Con la grabación de T.MicroSat-2 invertida en el tiempo sale la secuencia al revés, como corresponde a una señal real |
| v7.4, regresión de T.MicroSat-1 con `analyze.analizar` | 27 tramas (9 y 18), mismas cifras que en v7.3; sin melodías falsas |
| v7.5, OptiSat, una grabación real, con `analyze.analizar` | 1 trama; cabecera en 37 de 45 ráfagas; informe, correo, pantalla e instalador probados |
| v7.5, módulo de OptiSat sobre la grabación de otro satélite | 0 cabeceras y 0 tramas en 45 candidatas |
| v7.5, regresión de T.MicroSat-2 con `analyze.analizar` | 26 tramas (10 y 16) y melodía de 6 notas, mismas cifras que en v7.4 |
| v7.7, telemetría de OptiSat sobre las 28 tramas del 1-12-2026 | 33 registros, 28 completos, 20 tipos; 6 tramas perdidas contadas; entrada vacía y tramas de otro formato: 0 registros |
| v7.6, OptiSat, el pase del 1-12-2026, con `analyze.analizar` | 28 tramas con CRC (igual que la app del celular) y melodía de 10 notas desde la IQ; paquetes de Instagram de datos y de melodía generados |
| v7.6, detector de melodía por IQ sobre 12 grabaciones de otros pases y satélites | Ninguna melodía. En la IQ de SO-127 sí forma grupos falsos (4 a 7 notas): la app no lo usa con ese satélite |
| v7.6, SO-127, el pase del 1-12-2026, con `analyze.analizar` | 14 paquetes SSDV con CRC32 y 52 de 300 bloques; veredicto, pantalla con la imagen y resumen probados; instalador probado en una copia |
| v7.6, módulo de SO-127 sobre la IQ de otro satélite y sobre una señal sintética | 0 paquetes |
| v8.5, banco de pruebas sintéticas (`pruebas/banco.py`) | 13 casos, todos dentro del mínimo (incluye ruido solo: 0 tramas aceptadas): AX.25 9600 y 4800, GEOSCAN y AFSK 1200 con 20 de 20; AX.25 débil 15 de 20; UNNE-1B (200 Bd) y HADES-L (800 Bd) 5 de 5; indicativos, TLE alpha-5, 13 perfiles propios y telemetría Geoscan |
| v8.5, UNNE-1B, pase del 8-12-2026, con `analyze.analizar` | 2 paquetes de telemetría con CRC-16 (tipos 5 y 3, separados 90,00 s, reloj de a bordo coherente). La versión anterior dio «sin resultados» |
| v8.5, UMKA-1, pase del 5-12-2026, lector USP dedicado | 3 tramas USP (103 bytes cada una, cada 30 s); la ruta genérica sacó 1 |
| v8.5, SO-127 de nuevo con `hades`/`so127` parametrizados | Igual que antes: imagen 6 y 23, telemetría 3 y 1, voz 22 y 37 |
| v8.4, SO-127, pases del 6-12-2026 y 1-12-2026 | Imagen 6 y 23 paquetes; telemetría 3 y 1; voz 22 y 37 (sin comprobación). IQ de CAS-2T: nada |
| v7.5, otra grabación de T.MicroSat-2 sin tramas con CRC | Aviso de cabecera reconocida en 17 ráfagas; la melodía sigue siendo el veredicto |
| Hora de inicio y reanálisis: casos válidos y mal formados (v7.3) | 42 comprobaciones, 0 fallos |
| Ataques y uso normal contra un servidor temporal (v7.2) | 168 comprobaciones, 0 fallos |
| Interfaz en el navegador con datos temporales (v7.2) | Correcto |

Las pruebas anteriores se hicieron durante el desarrollo. Las grabaciones usadas no forman parte del repositorio.

El control **invertido en el tiempo** conserva el espectro y la potencia de la grabación pero destruye los mensajes: si aparecieran tramas, el método estaría inventándolas.

## Lo que no está probado

- Los decodificadores de AO-73, T.MicroSat-1 y T.MicroSat-2 se probaron con **una sola grabación** cada uno. No hay una medida de su rendimiento con otras condiciones.
- La telemetría de OptiSat se separó con **un solo pase**; no se conoce el significado de ningún registro y la comparación con el decodificador de la comunidad se hizo solo sobre esos datos.
- SO-127 se probó con **dos grabaciones**; la voz no tiene suma de comprobación, la cuantización de la imagen es una suposición y el modo de 200 baudios no se probó con señal real de SO-127.
- UNNE-1B se probó con **un pase**, que dio 2 paquetes y ninguna voz; sus campos no se interpretan. HADES-L solo con señal sintética.
- La ruta de IQ genérica y los perfiles propios (Geoscan 1 a 6, INHA-RoSAT, SPIRONE, CANVAS, FRAMSAT-1, ARICA-2, KOSEN-1, NIGHTJAR) se probaron **solo con señal sintética**; con grabaciones reales de otros satélites no dio tramas, y no hay ninguna grabación real de esos satélites.
- La señal sintética sirve para comparar métodos: **no** predice cuántas tramas saldrán de un pase real.
- BPSK (UVSQ-SAT NG, JAMX01) no está soportado en esa ruta.
- OptiSat se probó con **una sola grabación**, que dio una sola trama, y su cabecera se aprendió de esa misma grabación.
- El veredicto «paquetes reconocidos, ninguno pasó el CRC» no se ha visto con una grabación real: en las pruebas hubo trama o melodía.
- El detector de melodía débil se calibró con pocas grabaciones y **una sola con melodía**.
- La lectura débil de KOSTKA no tiene confirmación del equipo del satélite. En balizas distintas de la de tipo U no se ha probado con señal real.
- Esta revisión no ejecutó de nuevo SSTV, CW, melodías ni la decodificación genérica: su descripción sale de leer el código.
- No se probó la app en Linux ni macOS.

## Límites generales

| Área | Límite |
|---|---|
| Satélites de datos | Necesitan IQ a 48 kS/s; un audio FM no sirve |
| SSTV | Solo Robot 36 |
| Hora | Depende del reloj del equipo que grabó |
| Órbita | Depende de la antigüedad del TLE; la ficha y los pases usan solo las referencias de la app |
| GPS de T.MicroSat-1 | Un bloque que difiere 50 km o más se omite sin avisar |
| Rendimiento | AO-73 tarda unos minutos; T.MicroSat, unos 20 a 40; OptiSat tardó unos 32 con otros dos análisis a la vez; KOSTKA completo, unos 10 con imagen y señal débil (12 hilos) |
| Trabajos | No se pueden cancelar ni sobreviven al cierre de la app |

## Comportamientos conocidos que conviene recordar

| Comportamiento | Qué hacer |
|---|---|
| «POSIBLE TRAMA DIGITAL: revisar» sale en verde | Compara con los controles de ruido |
| Un fallo de gr_satellites en la decodificación genérica parece «0 tramas» | Mira el registro y el hexdump |
| «Analizar CW» repite todo el análisis y no ejecuta la decodificación digital genérica | Si la necesitas, haz un análisis nuevo |
| Una pestaña o favorito de una sesión anterior pide la clave | Abre el enlace de la ventana negra |
| Las publicaciones tienen frases fijas | Revisa el texto |

## Cómo repetir las comprobaciones del wiki

Desde la carpeta de la app:

```powershell
C:\ProgramData\radioconda\python.exe -B wiki\herramientas\verificar_wiki.py
```

Comprueba que las funciones citadas existan, que ciertas frases con umbrales sigan respaldadas por el código, que las rutas de la API coincidan con el servidor, que los enlaces funcionen, que no falten descripciones y que el wiki generado no contenga un locator largo, coordenadas ni datos del perfil, y que en los diagramas de flujo ninguna flecha cruce una caja ni quede una etiqueta fuera del dibujo. No detecta flechas o etiquetas que se pisen entre sí: eso se revisó mirando los diagramas. **No demuestra** que cada explicación sea correcta: si cambias un algoritmo, revisa su página.
