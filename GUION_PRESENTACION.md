# Presentación del martes 1 de diciembre · Titicaca Vivo

Qué revisar antes, qué mostrar y en qué orden, y qué hacer si algo falla. Los usuarios y las
claves de la PC están en `USUARIOS_DEMO.txt`. En la nube las cuentas del personal usan la clave
de `CLAVE_DEMO`, que tiene el equipo (no va escrita en ningún archivo).

## Dónde corre

| Dónde | Dirección | Para qué sirve el martes |
|---|---|---|
| La PC (XAMPP) | http://127.0.0.1:8080 | El recorrido completo, con los casos de la semilla en las fechas de hoy (TV-GPJN suspendida, TV-RQCP por verificar...). No depende de internet. |
| Railway con dominio propio (v2.17) | https://tu-dominio (la dirección de Railway pasa sola a él) | La dirección oficial para el ingeniero: en línea siempre, guarda lo que se crea y, con `CORREO_API`, manda los correos de verdad con el boleto en PDF. |
| Render | https://titicaca-vivo.onrender.com | En línea. Al despertar vuelve a cargar la semilla con las fechas de ese día. Duerme tras 15 minutos sin visitas: ábranlo 2 minutos antes. |
| Railway | https://titicaca-vivo-production.up.railway.app | En línea siempre y guarda lo que se crea (cuentas, reservas). Tiene salidas programadas para los próximos 14 días. No tiene clientes de ejemplo: su base es anterior a la v2.14, así que se crea una cuenta en vivo. |

## El lunes (la víspera)

1. Después del push, Render y Railway se actualizan solos (tardan unos minutos).
2. En Railway, en el servicio → **Deployments** → **View logs**, tienen que aparecer estas dos líneas:
   - `Migración al día: 2026-11-28_cuentas_cliente.sql`
   - `Listo: N salidas nuevas en los próximos 14 días.`
3. Abran https://titicaca-vivo-production.up.railway.app/salidas?fecha=2026-12-01: tiene que haber salidas.
4. Prueba de humo contra las dos direcciones (tienen que salir 12 de 12):

   ```powershell
   python scripts/humo.py https://titicaca-vivo-production.up.railway.app
   ```

   ```powershell
   python scripts/humo.py https://titicaca-vivo.onrender.com
   ```

5. Ensayen una vez en la PC los pasos 1 a 9 de `USUARIOS_DEMO.txt`.
6. **El dominio** (README, «Con dominio propio»): abre con el candado, la dirección de Railway pasa
   sola a él y la prueba de humo contra el dominio da 12 de 12. Si configuraron `CORREO_API`,
   reserven con un correo propio: tiene que llegar el correo, y al verificar el pago, el boleto en PDF.

## El martes, 15 minutos antes

1. XAMPP → **Start** en MySQL.
2. En la carpeta del proyecto, con el entorno activado: `flask bd reiniciar --si` (deja las fechas de
   hoy; borra las reservas de prueba del ensayo).
3. Doble clic en **INICIAR.bat**: todas las líneas en `[ok]`. No cierren esa ventana.
4. Abran Render y Railway en dos pestañas (Render tarda cerca de un minuto en despertar).
5. Dos ventanas del navegador: una normal (el turista) y una de incógnito con Ctrl+Shift+N (el personal).
6. Si van a leer el QR, el celular a mano.
7. En la PC todavía no hay QR de cobro: como admin, **Más → Cobro (Yape y Plin)** → suban la captura
   del QR de la agencia, para que la reserva lo muestre al pagar. `flask bd reiniciar` no lo borra.
   En Railway el de Yape ya está; en Render se borra en cada arranque.

## Recorrido (12 a 15 minutos)

Las mismas tres partes del video: cada una se sostiene sola, así que pueden cambiar quién habla.

### 1. La página del turista (Yerson)

- **Portada**: la escena del lago en capas, el cursor propio, las cifras que cuentan solas y los botones
  que siguen al cursor. En el celular, el menú a pantalla completa.
- **Navega el lago** (`/recorrido`): bajen con la rueda. La cámara pasa por las 6 comunidades (Uros,
  Luquina Chico, Taquile, Amantaní, Ticonata y Llachón), con el agua y su reflejo. Es WebGL propio, sin
  librerías, y la página pesa menos de 100 KB.
- **English**, arriba a la derecha: la portada, una salida y el formulario de reserva pasan al inglés.

### 2. Reservar, pagar y la cuenta de cliente (Kemelly)

- Pasos 1 a 3 de `USUARIOS_DEMO.txt`: reservar con Yape, reportar el pago, el operador lo verifica y
  sale el boleto con QR (también en PDF).
- **Lo que recibe el turista** (v2.16): pongan un correo al reservar. En la ventana de INICIAR.bat
  aparece el correo que le llega (`[CORREO SIMULADO]`) y, al verificar el pago, el segundo con el
  enlace al boleto. En su reserva ya se ve el QR de Yape para pagar escaneándolo, y «Enviar por
  WhatsApp» le manda la reserva a quien elija. En la nube el correo queda en los registros hasta
  configurar `SMTP_*`.
- **Cuenta de cliente** (v2.14): «Entrar» → «Crear cuenta». Con la cuenta abierta, el formulario de
  reserva ya trae sus datos y la reserva queda en «Mis reservas».
  - En la PC, el enlace para confirmar el correo se muestra en la página (el correo es simulado).
  - En la nube no se muestra y el correo no sale hasta configurar `SMTP_*`: la cuenta funciona igual,
    solo queda «sin confirmar».
- **Panel del admin → Más → Clientes** (v2.15): la cuenta recién creada está arriba. «Desactivar» → en
  la ventana del turista, el siguiente clic ya lo saca de su cuenta. «Activar» se la devuelve.

### 3. Operación, control y pruebas (Zulema)

- En la PC, pasos 4 a 7 de `USUARIOS_DEMO.txt`: la alerta del lago suspende las salidas en un solo paso,
  TV-GPJN reprograma, el abordaje con QR y el zarpe.
- Admin: **Bitácora** (quién hizo qué, cuándo y desde qué IP; las acciones de los clientes salen con
  nombre), **Indicadores** y **Respaldos**.
- Calidad: `pytest` (936 pruebas, 3 a 4 minutos: mejor mostrar el resultado ya corrido),
  `ruff check .` y la prueba mutante (`pytest -v -s tests/test_mutante.py`).
- La nube: `/salud` en Render y en Railway, y el panel del operador en Railway con las salidas de la semana.

## Si algo falla

- **Render no carga**: es el arranque en frío (cerca de un minuto). Sigan con Railway o con la PC.
- **Sin internet**: todo el recorrido funciona en la PC.
- **Al crear la salida del abordaje (paso 6) sale «El capitán ya va en la salida...»**: la salida de
  los Uros dura 3 horas y, con la semilla, hoy Teodoro va de 8:00 a 11:00 y de 14:00 a 17:00, y Fermín
  y la guía Elena de 7:00 a 16:30. En la nube, además, las salidas programadas ocupan a los dos
  capitanes casi todos los días. De día casi nunca hay un capitán libre. **Antes de presentar**, como
  admin: **Usuarios → Nuevo usuario**, rol Capitán, con su licencia de navegación (por ejemplo
  LIC-PUN-00789). En el paso 6 elijan ese capitán, sin guía y una lancha libre (el formulario avisa si
  la lancha o la persona ya van en otra salida a esa hora).
- **Una cuenta de cliente creada en Render desaparece**: Render vuelve a la semilla en cada arranque.
  En Railway se queda.

## Preguntas que pueden hacer

- **¿Cómo evitan vender dos veces el mismo asiento?** El lugar se cuenta dentro de una transacción con
  `FOR UPDATE`, y además un trigger de la base frena el pasajero que pasa el cupo (RN-02). La prueba
  mutante quita el `FOR UPDATE` y muestra que sin él sí hay sobreventa.
- **¿Dónde está publicado?** En Railway, con su dominio propio (D-129). Render queda como copia de
  demostración que vuelve a la semilla.
- **¿Por qué dos nubes?** Render gratis sirve para la demostración pero no guarda datos (vuelve a la
  semilla). Railway tiene un volumen en `/data`: las reservas y las cuentas se quedan.
- **¿De dónde salen las salidas de la nube?** Del comando `flask salidas programar` (D-126), que corre
  en cada arranque: cada ruta repite su última salida en los días libres, con las mismas reglas que
  el panel, y queda en la bitácora con la IP «consola».
- **¿Cómo cuidan las contraseñas?** Solo se guarda el hash bcrypt. Hay límite de intentos por IP,
  token CSRF en cada formulario y una política de contenido (CSP) que no deja correr código de afuera.
  Cambiar la contraseña cierra las otras sesiones.
- **¿Le llega algo al turista?** Un correo al reservar (código, viaje, cómo pagar y el enlace) y
  otro cuando la agencia verifica el pago (el enlace al boleto), en su idioma y sin su documento.
  Además puede mandarse la reserva por WhatsApp. El sistema no manda el WhatsApp solo: eso necesita
  la API de WhatsApp Business, de pago.
- **¿Y si reserva y no paga?** Con Yape o Plin el lugar se guarda 120 minutos y después se libera
  solo. El riesgo está en «pagar en el muelle», que confirma sin cobrar: cómo cubrirlo (un adelanto,
  solo el mismo día) lo decide la agencia.
- **¿Y los datos personales?** Política de privacidad según la Ley 29733: cada rol ve solo lo suyo, el
  turista puede corregir o borrar su cuenta, y el reporte general sale sin documentos ni teléfonos.
