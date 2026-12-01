# Presentación del martes 1 de diciembre · Titicaca Vivo

Qué revisar antes, qué mostrar y en qué orden, y qué hacer si algo falla. **La dirección oficial es
https://titicacavivo.com.** Los usuarios y las claves de la PC están en `USUARIOS_DEMO.txt`. En
internet las cuentas del personal usan la clave de `CLAVE_DEMO`, que tiene el equipo (no va escrita
en ningún archivo).

## Dónde corre

| Dónde | Dirección | Para qué sirve el martes |
|---|---|---|
| **titicacavivo.com** (Railway) | https://titicacavivo.com | **La dirección oficial.** En línea siempre, con candado, y guarda lo que se crea (cuentas, reservas). Tiene salidas programadas para las próximas dos semanas y manda los correos de verdad, desde `reservas@titicacavivo.com` y con el boleto en PDF. La dirección vieja de Railway pasa sola aquí. Se escribe sin `www.` (`www.titicacavivo.com` no está configurado). No tiene clientes de ejemplo: su base es anterior a la v2.14, así que se crea una cuenta en vivo. |
| La PC (XAMPP) | http://127.0.0.1:8080 | El recorrido completo, con los casos de la semilla en las fechas de hoy (TV-GPJN suspendida, TV-RQCP por verificar...). No depende de internet. Los correos se ven en la ventana de INICIAR.bat (`[CORREO SIMULADO]`). |
| Render (respaldo) | https://titicaca-vivo.onrender.com | Copia de respaldo. Al despertar vuelve a cargar la semilla con las fechas de ese día. Duerme tras 15 minutos sin visitas: si la van a usar, ábranla 2 minutos antes. |

## El lunes (la víspera)

1. Abran https://titicacavivo.com: tiene que salir con el candado. En
   https://titicacavivo.com/salidas?fecha=2026-12-01 tiene que haber salidas.
2. Prueba de humo contra la dirección oficial y el respaldo (tienen que salir 12 de 12):

   ```powershell
   python scripts/humo.py https://titicacavivo.com
   ```

   ```powershell
   python scripts/humo.py https://titicaca-vivo.onrender.com
   ```

3. **Prueba del correo**: en titicacavivo.com, reserven con un correo propio pagando «En el muelle».
   En uno o dos minutos llega el correo de `reservas@titicacavivo.com` con el boleto en PDF. La primera
   vez revisen también Spam y Promociones. En **Resend → Emails** se ve cada envío y si se entregó.
4. Ensayen una vez en la PC los pasos 1 a 9 de `USUARIOS_DEMO.txt`.
5. (Opcional) Si quieren más salidas en un día de titicacavivo.com: como operador, **Salidas → Nueva
   salida**. El sistema no deja poner la misma lancha, capitán o guía en dos salidas a la vez (RN-07):
   para más salidas a la misma hora, antes el admin crea otro capitán (**Usuarios → Nuevo usuario**,
   rol Capitán).

## El martes, 15 minutos antes

1. XAMPP → **Start** en MySQL.
2. En la carpeta del proyecto, con el entorno activado: `flask bd reiniciar --si` (deja las fechas de
   hoy; borra las reservas de prueba del ensayo).
3. Doble clic en **INICIAR.bat**: todas las líneas en `[ok]`. No cierren esa ventana.
4. Abran https://titicacavivo.com (no se duerme). Si piensan usar Render, ábranlo también: tarda cerca
   de un minuto en despertar.
5. Dos ventanas del navegador: una normal (el turista) y una de incógnito con Ctrl+Shift+N (el personal).
6. El celular a mano, con el Gmail abierto: para leer el QR y para mostrar el correo que llega.
7. En la PC todavía no hay QR de cobro: como admin, **Más → Cobro (Yape y Plin)** → suban la captura
   del QR de la agencia, para que la reserva lo muestre al pagar. `flask bd reiniciar` no lo borra.
   En titicacavivo.com el de Yape ya está; en Render se borra en cada arranque.
8. Si van a mostrar el abordaje de día, creen antes un capitán de prueba (ver «Si algo falla»).

## Recorrido (12 a 15 minutos)

Las mismas tres partes del video: cada una se sostiene sola, así que pueden cambiar quién habla.

### 1. La página del turista (Yerson)

- Empiecen en **https://titicacavivo.com**: es la página publicada, con su dominio y su candado.
- **Portada**: la escena del lago en capas, el cursor propio, las cifras que cuentan solas y los botones
  que siguen al cursor. En el celular, el menú a pantalla completa.
- **Navega el lago** (`/recorrido`): bajen con la rueda. La cámara pasa por las 6 comunidades (Uros,
  Luquina Chico, Taquile, Amantaní, Ticonata y Llachón), con el agua y su reflejo. Es WebGL propio, sin
  librerías, y la página pesa menos de 100 KB.
- **English**, arriba a la derecha: la portada, una salida y el formulario de reserva pasan al inglés.
- **Modo oscuro** (v2.19): el botón de la luna, junto a English, pasa la página al modo oscuro y el
  del sol la devuelve; el navegador lo recuerda. El boleto y el mapa se ven igual en los dos modos.
- **Los lugares de la lancha** (v2.20): en una salida, bajo «Lugares», la lancha vista desde arriba
  como la sala de un cine, con los asientos ocupados y los libres. Si alguien pregunta: los asientos
  no se eligen porque en las lanchas del lago cada uno se sienta donde quiere (D-133).

### 2. Reservar, pagar y la cuenta de cliente (Kemelly)

- Pasos 1 a 3 de `USUARIOS_DEMO.txt`: reservar con Yape, reportar el pago, el operador lo verifica y
  sale el boleto con QR (también en PDF).
- **Lo que recibe el turista, en vivo**: desde el celular, en titicacavivo.com, reserven con su Gmail
  pagando «En el muelle». En uno o dos minutos llega el correo de `reservas@titicacavivo.com` con el
  código, el viaje y **el boleto en PDF adjunto**: muéstrenlo en el celular.
  - Con Yape, el primer correo dice cuánto pagar, a qué número y hasta qué hora se guarda el lugar. Al
    verificar el pago llega el segundo, con el boleto en PDF.
  - En su reserva ya se ve el QR de Yape para pagar escaneándolo, y «Enviar por WhatsApp» le manda la
    reserva a quien elija.
  - **«Enviar a mi correo»** (v2.20), en la misma reserva: se la vuelve a mandar, con el boleto en PDF
    si ya lo tiene. Solo va al correo que la reserva tiene guardado, hasta 3 veces por hora.
  - En la PC el mismo correo aparece en la ventana de INICIAR.bat (`[CORREO SIMULADO]`).
- **Cuenta de cliente** (v2.14): «Entrar» → «Crear cuenta». Con la cuenta abierta, el formulario de
  reserva ya trae sus datos y la reserva queda en «Mis reservas».
  - En titicacavivo.com el correo para confirmar la cuenta llega de verdad.
  - En la PC el enlace para confirmar se muestra en la misma página (el correo es simulado).
- **Panel del admin → Más → Clientes** (v2.15): la cuenta recién creada está arriba. «Desactivar» → en
  la ventana del turista, el siguiente clic ya lo saca de su cuenta. «Activar» se la devuelve.

### 3. Operación, control y pruebas (Zulema)

- En la PC, pasos 4 a 7 de `USUARIOS_DEMO.txt`: la alerta del lago suspende las salidas en un solo paso,
  TV-GPJN reprograma, el abordaje con QR y el zarpe.
- **La alerta avisa por correo** (v2.18): al suspender, el panel dice a cuántas reservas se les escribió
  y a cada turista le llega el motivo con el enlace para reprogramar o pedir la devolución. Si en
  titicacavivo.com reservaron antes con su Gmail para una salida que la alerta toca, muestren ese
  correo llegando. Lo mismo al rechazar un pago: le llega el motivo.
- Admin: **Bitácora** (quién hizo qué, cuándo y desde qué IP; las acciones de los clientes salen con
  nombre), **Indicadores** y **Respaldos**.
- Calidad: `pytest` (962 pruebas, 3 a 4 minutos: mejor mostrar el resultado ya corrido),
  `ruff check .` y la prueba mutante (`pytest -v -s tests/test_mutante.py`).
- En internet: https://titicacavivo.com con su candado, `/salud`, y el panel del operador con las
  salidas de las próximas dos semanas.

## Si algo falla

- **titicacavivo.com no abre**: en Railway revisen que el servicio diga *Online*. Mientras tanto,
  sigan con la PC (o con Render).
- **Render no carga**: es el arranque en frío (cerca de un minuto).
- **Sin internet**: todo el recorrido funciona en la PC.
- **El correo no llega**: revisen Spam y Promociones. En **Resend → Emails** se ve si salió y si se
  entregó. La reserva funciona igual aunque el correo falle.
- **Al crear la salida del abordaje (paso 6) sale «El capitán ya va en la salida...»**: la salida de
  los Uros dura 3 horas y, con la semilla, hoy Teodoro va de 8:00 a 11:00 y de 14:00 a 17:00, y Fermín
  y la guía Elena de 7:00 a 16:30. En internet, además, las salidas programadas ocupan a los dos
  capitanes casi todos los días. De día casi nunca hay un capitán libre. **Antes de presentar**, como
  admin: **Usuarios → Nuevo usuario**, rol Capitán, con su licencia de navegación (por ejemplo
  LIC-PUN-00789). En el paso 6 elijan ese capitán, sin guía y una lancha libre (el formulario avisa si
  la lancha o la persona ya van en otra salida a esa hora).
- **Una cuenta de cliente creada en Render desaparece**: Render vuelve a la semilla en cada arranque.
  En titicacavivo.com se queda.

## Preguntas que pueden hacer

- **¿Cómo evitan vender dos veces el mismo asiento?** El lugar se cuenta dentro de una transacción con
  `FOR UPDATE`, y además un trigger de la base frena el pasajero que pasa el cupo (RN-02). La prueba
  mutante quita el `FOR UPDATE` y muestra que sin él sí hay sobreventa.
- **¿Dónde está publicado?** En https://titicacavivo.com: Railway, con un dominio propio y su
  certificado HTTPS (D-129). La dirección de Railway pasa sola al dominio. Render queda como copia de
  respaldo.
- **¿Por qué dos nubes?** Render gratis no guarda datos (vuelve a la semilla en cada arranque).
  Railway tiene un volumen en `/data`: las reservas y las cuentas se quedan.
- **¿De dónde salen las salidas de la nube?** Del comando `flask salidas programar` (D-126), que corre
  en cada arranque: cada ruta repite su última salida en los días libres, con las mismas reglas que
  el panel, y queda en la bitácora con la IP «consola».
- **¿Cómo cuidan las contraseñas?** Solo se guarda el hash bcrypt. Hay límite de intentos por IP,
  token CSRF en cada formulario y una política de contenido (CSP) que no deja correr código de afuera.
  Cambiar la contraseña cierra las otras sesiones.
- **¿Le llega algo al turista?** Sí, de verdad: un correo al reservar (código, viaje, cómo pagar y el
  enlace) y otro cuando la agencia verifica el pago, los dos con el boleto en PDF cuando ya lo tiene.
  También si la agencia rechaza su pago (con el motivo) o si su salida se suspende (con el enlace
  para reprogramar o pedir la devolución). Si responde el correo, la respuesta llega a la agencia.
  Llegan en su idioma y sin su documento. Además puede mandarse la reserva por WhatsApp. El sistema no
  manda el WhatsApp solo: eso necesita la API de WhatsApp Business, de pago.
- **¿Cómo mandan los correos?** Por la API de Resend, por HTTPS (D-130): Railway no deja salir el correo
  por SMTP en su plan. El dominio está autenticado con registros DKIM, SPF y DMARC en su DNS: así Gmail
  y los demás saben que el correo es de verdad nuestro, y llega a la bandeja en vez de a spam.
- **¿Y si reserva y no paga?** Con Yape o Plin el lugar se guarda 120 minutos y después se libera
  solo. El riesgo está en «pagar en el muelle», que confirma sin cobrar: cómo cubrirlo (un adelanto,
  solo el mismo día) lo decide la agencia.
- **¿El modo oscuro se lee bien?** Cada texto cumple el contraste AA de la WCAG en los dos modos, y
  una prueba automática lo calcula (D-132). Va el normal por defecto, aunque el equipo esté en modo
  oscuro. Para que siga en 100 KB por página, el CSS se manda compacto, sin los espacios que no
  cambian nada.
- **¿Y los datos personales?** Política de privacidad según la Ley 29733: cada rol ve solo lo suyo, el
  turista puede corregir o borrar su cuenta, y el reporte general sale sin documentos ni teléfonos.
