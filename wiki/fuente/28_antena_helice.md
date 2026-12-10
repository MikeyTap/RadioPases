<!-- grupo: Antenas -->
# Antena hélice circular (250–470 MHz, 5 vueltas)

Polarización circular derecha (RHCP). Diseño simulado en NEC-2. [PDF para imprimir](anexos/pdf/Helice-RHCP-250-470.pdf).

> **Recibe** en toda su banda, pero **transmite solo** dentro de las bandas y condiciones de tu licencia.

## Datos clave

| Dato | Valor |
|---|---|
| Circunferencia / diámetro al eje del alambre | 900 mm / 286,5 mm |
| Ángulo de paso / paso por vuelta | 16° / 258,1 mm |
| Vueltas / largo | 5 / 1233,8 mm |
| Alambre | Cobre desnudo de 2 mm; cortar 5 m |
| Plano de tierra | 700 × 700 mm |
| Altura en el conector / al final del primer cuarto de vuelta | 4 mm / 8 mm |

![Vista general y materiales](anexos/img/Helice-RHCP-250-470_p1.png)

## Materiales

| Cantidad | Material |
|---|---|
| 5 m | Cobre desnudo de 2 mm (o cable de 4 mm² pelado) |
| 1 | Lámina de aluminio de 1–2 mm o malla de ½" sobre marco, 700 × 700 mm |
| 1 | Conector de chasis SO-239 o N hembra |
| 1600 mm | Tubo PVC de 1" (eje central) |
| 4 × 1270 mm | Varilla de madera de 12 mm (rieles A, B, C y D) |
| 6 × 274 mm | Listón de 20 × 20 mm (separadores en cruz) |
| 1 | Brida o abrazaderas para fijar el tubo a la placa |
| 5 | Tacos aislantes para el primer cuarto de vuelta |
| — | Tornillos inoxidables, epoxi y barniz |
| a medida | Coaxial de 50 Ω con conector |
| 1 | Abrazadera en U para el mástil |

## Dónde perforar los rieles

Distancia en mm desde la placa. Mide siempre desde el extremo apoyado en ella.

| Vuelta | Riel A (45°) | Riel B (135°) | Riel C (225°) | Riel D (315°) |
|---|---|---|---|---|
| 1 | 6,0 | 40,3 | 104,8 | 169,3 |
| 2 | 233,8 | 298,3 | 362,8 | 427,4 |
| 3 | 491,9 | 556,4 | 620,9 | 685,4 |
| 4 | 750,0 | 814,5 | 879,0 | 943,5 |
| 5 | 1008,0 | 1072,5 | 1137,1 | 1201,6 |

El primer punto del riel A no es un agujero sino una muesca de 2 mm. Perfora con broca de 3 mm, inclinada unos 16° en el sentido de avance.

![Marcado de los rieles](anexos/img/Helice-RHCP-250-470_p2.png)

## Primer cuarto de vuelta (define la ROE)

| Distancia sobre el arco (mm) | 0 | 56,2 | 112,5 | 168,8 | 225,0 |
|---|---|---|---|---|---|
| Altura al eje del alambre (mm) | 4 | 5 | 6 | 7 | 8 |

Respeta las alturas con ±0,5 mm. El taco mide 1 mm menos que la altura indicada.

**Sentido de giro:** mirando desde detrás de la placa hacia la punta, el alambre se aleja girando en sentido **horario**.

![Alimentación y placa](anexos/img/Helice-RHCP-250-470_p3.png)

## Armado

1. Corta la placa, marca el centro y perfora para el tubo y para el conector (a 143,2 mm del centro).
2. Fija el tubo a 90° y deja 300 mm por detrás.
3. Coloca tres cruces separadoras a 70, 650 y 1250 mm.
4. Monta los rieles a 45°, 135°, 225° y 315°, paralelos al tubo.
5. Endereza el alambre, suéldalo al pin (que no toque la placa) y dóblalo tangente.
6. Pasa el primer cuarto de vuelta por los tacos y sigue por los agujeros en orden.
7. Corta a 5 vueltas exactas, barniza la madera y sella el conector.

## Qué esperar (simulado)

| MHz | 250 | 300 | 350 | 400 | 420 | 435 | 450 | 460 | 470 |
|---|---|---|---|---|---|---|---|---|---|
| ROE (50 Ω) | 1,34 | 1,46 | 1,77 | 2,09 | 2,82 | 2,52 | 2,27 | 4,58 | 5,05 |
| Relación axial (dB) | 3,8 | 0,7 | 0,5 | 0,8 | 1,2 | 2,4 | 2,8 | 2,1 | 0,7 |
| Ganancia (dBic) | 7,7 | 8,9 | 10,0 | 11,7 | 12,4 | 12,9 | 13,2 | 13,1 | 12,5 |

- Relación axial de 3 dB o menos significa polarización circular buena.
- En 460–470 MHz la ROE es alta: solo para recibir.
- El haz es de unos 50° en 300 MHz y 30° en 436 MHz: hay que apuntar.
- Para recibir por debajo de 400 MHz hace falta un SDR (u otro receptor que llegue ahí).

Al medir, calibra en el extremo del cable y mantén la antena a más de 1,5 m de metal y personas. Diferencias de ±0,3 en ROE son normales.
