# Observaciones de los compañeros (v2.21)

Las 22 observaciones que dejaron los compañeros de otros grupos en el foro (2 al 4 de diciembre de 2026) y en el chat. Cada una dice qué cambiamos, dónde verlo y qué prueba lo revisa. Las pruebas están en `tests/test_observaciones_companeros.py` (ob01 a ob15), `tests/test_frente.py` (fr02, fr06 y fr08) y `tests/test_apis.py`.

| # | Quién | Observación | Qué cambiamos | Dónde verlo | Prueba |
|---|---|---|---|---|---|
| 1 | Ramírez | El cambio de página es brusco | Fundido suave entre páginas (View Transitions); se quitó el telón | Cualquier página | fr02 |
| 2 | Catunta | El círculo «Zarpar» del cursor tapa las tarjetas | El cursor es un aro fino, sin texto | Portada, con mouse | fr06 |
| 3 | Rosas, Ccora, Mamani R., Pérez, Gómez | Pago en todas las modalidades, universal y automático | Tarjeta o PayPal en línea (cualquier país, queda verificado solo), transferencia bancaria, Yape, Plin y en el muelle (efectivo o tarjeta) | Reservar → «¿Cómo vas a pagar?»; tu reserva → «Pagar con tarjeta o PayPal» | ob12 |
| 4 | Rosas, Ccora | Plazo máximo para las devoluciones | El turista elige hasta 30 días después del viaje; la agencia devuelve en 7 días como máximo, y ambos ven la fecha límite | Reserva suspendida; Condiciones; panel → Pagos | ob11 |
| 5 | Cusihuamán | La cédula extranjera no se reconoce; se ven los datos de cualquier DNI | Nuevo documento «Cédula o DNI de otro país» y carné de extranjería de 9 a 12 caracteres. La consulta del DNI ya no devuelve nombres: solo dice si el nombre escrito coincide con RENIEC | Reservar | ob10, test_apis |
| 6 | Cáceres, Rosas | El crédito de la foto empuja el título | El crédito va sobre la foto, en una línea, en todas las tarjetas | Comunidades, Experiencias, Productos | test_tema te08 |
| 7 | Capia | En inglés quedan textos de la base en español | Itinerarios, tipos de pasajero, qué incluye, alertas, productos, comunidades, muelle y temporadas pasan por el diccionario | `/idioma/en` → una salida | test_rutas_f6 |
| 8 | Mamani R. | Más idiomas | Francés y portugués completos desde la v2.22: todas las páginas del turista, los correos, los avisos y los mensajes de error (las mismas 903 frases y 11 patrones que el inglés), y fechas en cada idioma | Selector de idioma | ob14, ob15 |
| 9 | Flores C. | Que el servidor mande el comprobante por WhatsApp | API oficial de WhatsApp Cloud (Meta): cada aviso sale por correo y por WhatsApp, con el boleto en PDF. Botón «Enviar a mi WhatsApp» | Tu reserva | ob13 |
| 10 | Flores A. | Experiencias angosta | Ancho de 90 rem y grilla fluida en las páginas de tarjetas | Experiencias | test_rendimiento |
| 11 | Flores A. | El correo acepta «.@nasjdn.com» | Una sola regla estricta en el servidor (`validacion.PATRON_CORREO`) y la misma en `js/app.js` | Cualquier formulario con correo | ob08 |
| 12 | Flores A. | Filtros de Productos sin títulos | Dos grupos con título: «Lugar» y «Tipo de producto» (con íconos) | Productos | test_productos |
| 13 | Butrón | Menú con muchas opciones; titular cortado; buscar al abrir | 5 opciones (Salidas, Comunidades, Productos, Alertas, Mi reserva) y «Más»; título entero y el buscador en la portada | Portada | fr06, fr08 |
| 14 | Butrón | Uros figura como «Aimara» | Columna `comunidad.pueblo`: «Uro (habla aimara)» | Comunidades | test_rutas_publicas |
| 15 | Butrón | La ruta con alerta naranja se ofrece normal | La tarjeta de la ruta dice «Suspendida por oleaje» o «Alerta naranja por oleaje… pueden suspenderse»; la salida y la reserva avisan antes de reservar | Portada, Salidas, Reservar | ob03 |
| 16 | Flores J. | Los viajes que ya zarparon muestran lugares libres | Estado «Finalizada» (la vista) y sin lugares cuando ya zarpó o volvió | Una salida pasada | ob02, test_bd_esquema |
| 17 | Flores J. | Recuperar el código de reserva | «¿Perdiste tu código?»: se mandan al correo o al celular que se dejó (sin decir si hay reservas) | Mi reserva | ob09 |
| 18 | Flores J. | Tarifa de menores de 3 años | Tipo «Menor de 3 años»: gratis, con un adulto, en la lista de pasajeros | Tabla de precios de una salida | ob06 |
| 19 | Flores J. | Contactar al artesano | Botón «Consultar» → WhatsApp de quien vende (o de la agencia) con el mensaje escrito | Productos | ob07 |
| 20 | Flores J. | Enlace al aviso oficial de SENAMHI | Cada alerta enlaza al aviso oficial (o a la página de avisos de SENAMHI / la Capitanía) | Alertas | ob04 |
| 21 | Callohuanca | Precios claros y qué incluyen | «Precios y qué incluye cada ruta» y la lista en cada salida, en la reserva y en la portada | Experiencias | ob05 |
| 22 | Mamani E. | El contador de días cuenta todas las rutas | Cuenta solo la ruta elegida y ofrece el próximo día con salidas | Salidas con una ruta | ob01 |

## Lo que tiene que confirmar la agencia

- **Plazos de la devolución:** 30 y 7 días (`DIAS_PEDIR_DEVOLUCION`, `DIAS_DEVOLVER`).
- **Qué incluye cada ruta:** es una propuesta; se cambia en el panel, Catálogos → Rutas.
- **Menores de 3 años gratis:** se cambia en Catálogos → Tarifas.

## Lo que hay que configurar en Railway (si no, no se ofrece)

Paso a paso: [configurar-pagos-y-whatsapp.md](configurar-pagos-y-whatsapp.md).

- **PayPal:** cuenta en developer.paypal.com → *Apps & Credentials* → `PAYPAL_MODO=sandbox`, `PAYPAL_CLIENTE_ID`, `PAYPAL_SECRETO` (con `live` cobra de verdad).
- **WhatsApp:** app de Meta con WhatsApp Cloud, dos plantillas de «Utilidad» aprobadas → `WHATSAPP_SIMULAR=0`, `WHATSAPP_TOKEN`, `WHATSAPP_NUMERO_ID`, `WHATSAPP_PLANTILLA`, `WHATSAPP_PLANTILLA_BOLETO`.
- **Transferencia:** `BANCO_DATOS` con el banco, la cuenta y el CCI.

En la PC se puede mostrar el pago sin cuenta con `PAYPAL_MODO=simulado` (una pasarela de práctica que nunca se activa en internet) y el WhatsApp sale simulado en la ventana del servidor, como el correo.

## La base de datos

`database/migraciones/2026-12-10_observaciones.sql` agrega lo nuevo a una base que ya existía (Railway la pasa sola en cada arranque, y después vuelve a crear las vistas). Se probó sobre una base de la v2.20: queda idéntica a una nueva (22 tablas y 2 vistas). En la PC: `flask bd reiniciar --si`.
