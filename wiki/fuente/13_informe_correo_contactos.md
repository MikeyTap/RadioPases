<!-- grupo: Salidas -->
# Informe, correo y contactos

## De una captura a un correo

```secuencia La app prepara; tú envías
actores: Tú; Interfaz; server.py; informe y correo
Tú -> Interfaz: Redactar correo
Interfaz -> server.py: POST /api/correo
server.py -> server.py: leer_captura valida el identificador
server.py -> informe y correo: correo.crear
informe y correo -> informe y correo: informe.crear: HTML y PDF
informe y correo -> informe y correo: redactar, empaquetar CSV y KISS
informe y correo --> Interfaz: asunto, texto, adjuntos, versión en español
Tú -> Interfaz: revisar y corregir
nota Tú: El envío lo haces tú con tu programa de correo
```

La aplicación **no tiene código para enviar correo**. Genera `borrador.eml` (con la marca `X-Unsent`, para que Outlook lo abra como borrador), `correo.txt` y, si el idioma es inglés, la versión en español para revisar.

## `informe.hallazgos`

Es la **única fuente** de lo que se afirma en el PDF, en el correo y en parte del resumen. Cada bloque lleva un indicador de si está verificado.

| Bloque | Se presenta como |
|---|---|
| AO-73, T.MicroSat-1, AX.25 de KOSTKA con CRC, SSTV | Resultado |
| CW de KOSTKA, lectura débil de KOSTKA, melodías, CW con deriva | **Tentativo / sin verificar** |

El CW fijo y las tramas de la decodificación digital genérica no generan un bloque.

## Informe PDF

```flujo informe.crear
a [0,0] dato: resultado.json y perfil
b [0,1] paso: Construir el HTML con imágenes incrustadas
c [0,2] decision: ¿Hay Edge o Chrome?
d [1,3] fin: Queda el HTML para imprimirlo
e [0,4] externo: Navegador oculto con perfil temporal: imprimir a PDF
f [0,5] decision: ¿Se creó un PDF de más de 1000 bytes?
g [0,6] fin: PDF y HTML en la carpeta informe/
a -> b
b -> c
c -> d : no
c -> e : sí
e -> f
f -> d : no
f -> g : sí
```

Todo el texto que viene de los datos se escapa antes de ponerlo en el HTML.

**Privacidad del informe y del correo:** usan el locator de **4 caracteres**. La elevación exacta solo aparece si marcas la casilla; si no, se dice «pase alto», «de altura media» o «bajo». La firma incluye el **nombre, indicativo y correo** que tengas en la estación, y el informe incluye la **ciudad**. Incluyen también la hora UTC de la grabación.

En capturas de **T.MicroSat-1**, el PDF lleva además una tabla con los primeros 12 bytes del campo de información de cada trama. Son bytes de la baliza del satélite y algún fragmento podría pertenecer a sus datos de GPS.

## Borrador de correo

- El destinatario se valida con una expresión estricta que no admite saltos de línea, lo que impide insertar cabeceras.
- Adjunta el PDF (o el HTML) y, si lo marcas, un ZIP con los CSV y KISS de AO-73, T.MicroSat-1 o KOSTKA.
- Muestra hasta 8 líneas por bloque; si hay más, muestra 6 y remite al informe.
- Sin datos decodificados, la interfaz recomienda no enviarlo como recepción.
- El enlace `mailto:` no puede llevar adjuntos y recorta los textos largos.

## Contactos (`contactos.py`)

| Fuente | Qué es |
|---|---|
| Directorio incluido | Direcciones y canales revisados, cada uno con su página de origen y fecha |
| Guardados por ti | `datos/contactos_guardados.json` |
| Buscador | Lee páginas de la web del operador que figura en SatNOGS |

Una dirección marcada con `auto: False` **no se rellena sola** como destinatario; hay que pulsar «usar». Es el caso de la de AO-73, publicada por el equipo en 2019 para otro fin y no anunciada para reportes. Los datos del directorio pueden quedar anticuados: revisa siempre la fuente.

### Buscador con límites

```flujo contactos.buscar_en_web
a [0,0] dato: NORAD
b [0,1] decision: ¿SatNOGS tiene la web del operador?
x [1,2] alto: Usar los enlaces de búsqueda
c [0,3] paso: Tomar la siguiente página de la cola (máximo 7)
d [0,4] decision: ¿http(s), puerto normal e IP pública?
e [1,5] alto: Se rechaza
f [0,6] paso: Descargar solo HTML, hasta 2 MB; revisar cada redirección
g [0,7] paso: Extraer direcciones escritas tal cual, con su contexto
h [0,8] paso: Encolar enlaces del mismo dominio con palabras de contacto
i [0,9] decision: ¿Quedan páginas y cupo?
j [0,10] fin: Direcciones, páginas revisadas y errores
a -> b
b -> x : no
b -> c : sí
c -> d
d -> e : no
d -> f : sí
f -> g
g -> h
h -> i
i -> c : sí {izq}
i -> j : no
e -> i {der}
```

Desde v7.2 la conexión se hace a la misma IP que se comprobó (el DNS no puede cambiarla entre medio), el certificado HTTPS se sigue comprobando contra el nombre y **no se usa el proxy del sistema**: si tu red lo exige, el buscador no funcionará.

El buscador **no reconstruye** direcciones ofuscadas ni envía datos del usuario. Que una dirección aparezca en una web no significa que reciban reportes ahí: puede ser de ventas, personal o antigua.
