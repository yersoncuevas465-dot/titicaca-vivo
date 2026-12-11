# Configurar PayPal, WhatsApp y la transferencia en Railway (v2.22)

Sin estas variables la página no ofrece esas opciones y nada se rompe. Todas van en Railway → el proyecto → el servicio de la página → **Variables**. Al guardarlas, Railway muestra «Apply changes» → **Deploy** y la página arranca con ellas (unos dos minutos). El token y el secreto van solo en Railway (o en tu `.env` de la PC, que git no sube): nunca en el código, en el ZIP ni en el foro.

## 1. PayPal en modo sandbox (pruebas)

**Crear la app** en [developer.paypal.com](https://developer.paypal.com):

1. Entra con tu cuenta de PayPal (si no tienes, «Sign up»: una cuenta personal basta para las pruebas).
2. Arriba, deja el interruptor en **Sandbox**.
3. **Apps & Credentials** → **Create App**: nombre «Titicaca Vivo», tipo **Merchant** y, como cuenta de sandbox, la *Business* que PayPal creó sola (`sb-…@business.example.com`).
4. Copia el **Client ID** y el **Secret key 1** (Show → copiar).
5. **Testing Tools → Sandbox Accounts**: la cuenta *Personal* (`sb-…@personal.example.com`) es el comprador de prueba. En «⋯» → *View/Edit account* ves su contraseña. Su saldo es ficticio.

**En Railway:**

| Variable | Valor |
|---|---|
| `PAYPAL_MODO` | `sandbox` |
| `PAYPAL_CLIENTE_ID` | el Client ID |
| `PAYPAL_SECRETO` | el Secret key 1 |

**Comprobar** en titicacavivo.com:

1. Una salida → Reservar: en «¿Cómo vas a pagar?» aparece «Tarjeta de crédito o débito, o PayPal».
2. Confirma: tu reserva muestra «Pagar con tarjeta o PayPal» y el monto en dólares (tipo de cambio de SUNAT).
3. Te lleva a `sandbox.paypal.com`: entra con la cuenta *Personal* de prueba y paga. También se puede pagar con tarjeta sin cuenta, con un número de **Testing Tools → Credit Card Generator**.
4. Vuelves a tu reserva: «¡Pago recibido!», estado **Pagada** y el boleto listo. En el panel → Pagos, el pago ya está verificado.
5. Si dice «El pago en línea no responde ahora»: Railway → Deployments → **View logs**. Un 401 es un Client ID o un Secret mal copiado (o de *Live* en vez de *Sandbox*).

Mientras `PAYPAL_MODO=sandbox`, cualquiera con una cuenta de prueba de PayPal puede dejar una reserva «pagada» sin pagar. Sirve para la demostración; para la agencia de verdad: `live` con las credenciales *Live* de su cuenta Business, o borrar la variable.

## 2. WhatsApp Cloud API (Meta)

**La app y el número de prueba** en [developers.facebook.com](https://developers.facebook.com):

1. **My Apps → Create App**. Caso de uso: **Connect with customers through WhatsApp** (en el formulario antiguo: «Other» → tipo «Business»). Nombre «Titicaca Vivo» y un **portafolio comercial** (créalo si no tienes).
2. En la app → **WhatsApp → API Setup**. Meta crea solo un **número de prueba** y su cuenta de WhatsApp Business.
3. Copia el **Phone number ID** (el identificador, no el número) → `WHATSAPP_NUMERO_ID`.
4. En **To → Manage phone number list** agrega tu celular (+51 9…): te llega un código por WhatsApp. El número de prueba solo escribe a esa lista (hasta 5).
5. «Send message» con la plantilla `hello_world`: si te llega, el número funciona.

**Las dos plantillas** en business.facebook.com → **WhatsApp Manager → Message templates → Create template**:

| Nombre | Categoría | Idioma | Encabezado | Cuerpo |
|---|---|---|---|---|
| `aviso_reserva` | Utility | Spanish (`es`) | ninguno | `Titicaca Vivo · {{1}} · titicacavivo.com` |
| `boleto_reserva` | Utility | Spanish (`es`) | Media → **Document** | `Titicaca Vivo · {{1}} · titicacavivo.com` |

- Meta pide un ejemplo para `{{1}}`: «Tu reserva TV-AB12 quedó registrada. Zarpe: 12 de diciembre, 08:00.». Para el documento, sube como ejemplo un boleto PDF descargado de la página.
- Espera a que digan **Active** (minutos; a veces unas horas).
- Si Meta la rechaza por «demasiadas variables para su longitud», alarga el texto fijo (por ejemplo `Titicaca Vivo · {{1}} · Revisa tu reserva en titicacavivo.com`): la página solo llena `{{1}}`.
- Si la creaste en otro idioma (`es_PE`, `es_MX`…), pon ese código en `WHATSAPP_IDIOMA_PLANTILLA`.

**El token permanente.** El de API Setup vence en 24 horas (sirve para una prueba rápida). Para uno fijo: business.facebook.com → **Settings → Users → System users** → *Add* (rol Admin) → *Assign assets*: la app y la cuenta de WhatsApp, con control total → **Generate new token**: la app, caducidad **Never**, permisos `whatsapp_business_messaging` y `whatsapp_business_management`.

**En Railway:**

| Variable | Valor |
|---|---|
| `WHATSAPP_SIMULAR` | `0` |
| `WHATSAPP_TOKEN` | el token |
| `WHATSAPP_NUMERO_ID` | el Phone number ID |
| `WHATSAPP_PLANTILLA` | `aviso_reserva` |
| `WHATSAPP_PLANTILLA_BOLETO` | `boleto_reserva` |

**Comprobar:** reserva en titicacavivo.com con tu celular (el de la lista *To*). Llega «Titicaca Vivo · Tu reserva TV-… quedó registrada… · titicacavivo.com». Con la reserva confirmada o pagada, «Enviar a mi WhatsApp» manda el boleto en PDF. Si no llega, View logs: `131030` = el número no está en la lista *To*; `132001` = la plantilla no existe con ese nombre o idioma; `132000` = el cuerpo no tiene exactamente un `{{1}}`; `190` = el token venció.

Para escribir a cualquier celular (no solo a los 5 de la lista) hay que agregar un número real de la agencia en WhatsApp Manager y verificar el negocio en Meta.

## 3. Transferencia bancaria (opcional)

`BANCO_DATOS` = `BCP · Cuenta en soles 215-1234567-0-12 · CCI 00221500123456701234`, con los datos **reales** de la agencia. Al reservar aparece «Transferencia o depósito bancario»; el turista transfiere, reporta el número de operación y el operador lo verifica en el panel → Pagos, como con Yape.

No pongas una cuenta inventada en la página pública: un turista podría transferir de verdad a un número que es de otra persona. Sin la cuenta de la agencia, déjala vacía.
