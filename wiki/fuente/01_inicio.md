<!-- grupo: Empezar -->
# Wiki de RadioPases

RadioPases es una aplicación **local** para analizar grabaciones de pases de satélites de radioaficionado: calcula la órbita, busca señales en el audio o en la grabación IQ, decodifica lo que puede y prepara informes y publicaciones. Está escrita en Python (servidor y procesado) y JavaScript sin librerías (interfaz).

Este wiki describe la versión **8.5** del código. Generado el {{VERSION}}.

## Por dónde empezar

| Si quieres… | Lee |
|---|---|
| Usar la aplicación | [Guía de uso](02_guia_uso.md) |
| Saber qué satélites escuchar | [Base de satélites](23_base_satelites.md) |
| Construir una antena | [Antenas](25_antenas.md) |
| Leer los libros | [Libros](29_libros.md) |
| Saber qué se usa de otros y con qué licencia | [Créditos y licencias](30_creditos_licencias.md) |
| Entender cómo está armada | [Arquitectura](03_arquitectura.md) y [Flujo de análisis](04_flujo_analisis.md) |
| Saber de dónde sale la hora, el satélite y la órbita | [Entrada, hora y órbita](05_entrada_hora_orbita.md) |
| Entender un decodificador | [SSTV](06_sstv.md) · [CW](07_cw.md) · [Melodías, FM y digital](08_melodias_fm_digital.md) · [KOSTKA](09_kostka.md) · [KOSTKA señal débil](10_kostka_senal_debil.md) · [AO-73](11_ao73.md) · [T.MicroSat-1 y 2](12_tmicrosat1.md) · [Satélites soportados](22_satelites_soportados.md) |
| Informes, correo, contactos y publicaciones | [Informe y correo](13_informe_correo_contactos.md) · [Publicaciones](14_publicaciones_ficha.md) |
| Modificar el código | [Servidor, API y web](15_servidor_api_web.md) · [Datos](16_datos.md) · [Referencia de funciones](17_referencia_codigo.md) · [Constantes](18_constantes.md) · [Cómo ampliar](21_extender_glosario.md) |
| Saber qué riesgos y límites tiene | [Seguridad y privacidad](19_seguridad_privacidad.md) · [Pruebas y límites](20_pruebas_limites.md) |

## Mapa de la aplicación

```flujo Recorrido de una grabación, de la carga al resultado
a [1,0] inicio: Grabación: audio suelto o ZIP del SDR
b [1,1] paso: Entrada: extrae WAV y pass.json; reconoce hora, satélite y frecuencia
c [1,2] paso: Órbita: TLE, elevación, Doppler y satélites vecinos
d [1,3] paso: Buscadores y decodificadores según el satélite
e [1,4] dato: resultado.json, figuras, audios y CSV
f [0,5] paso: Interfaz web: resultado y diario
g [1,5] paso: Informe PDF y borrador de correo
h [2,5] paso: Paquetes de publicación
a -> b
b -> c
c -> d
d -> e
e -> f {hv}
e -> g
e -> h {hv}
```

## Cómo leer los diagramas

<div class="leyenda"><span class="ini">inicio</span><span class="pas">paso</span><span class="dec">decisión</span><span class="dat">datos o archivo</span><span class="ext">programa o servicio externo</span><span class="fin">resultado</span><span class="alt">descarte o error</span></div>

## Convenciones del wiki

- Los **valores marcados como constantes** y la [referencia de funciones](17_referencia_codigo.md) se extraen del código al generar el wiki.
- Los umbrales escritos dentro de las funciones se describen a mano; el verificador (`wiki/herramientas/verificar_wiki.py`) comprueba que el fragmento de código del que salen siga existiendo.
- «**Comprobado**» significa probado con una grabación o una prueba concreta. «Según el código» significa deducido al leerlo, sin prueba aparte.

## Regenerar el wiki

```
python wiki/herramientas/generar_wiki.py
python wiki/herramientas/verificar_wiki.py
```

Se edita solo `wiki/fuente/`. Las carpetas `wiki/html/` y `wiki/md/` se borran y se vuelven a crear. La versión HTML no necesita internet; la versión Markdown muestra los diagramas en visores compatibles con Mermaid.
