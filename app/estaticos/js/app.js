// Práctica 13: registra el service worker (instalar la app y ver algo útil sin red).
if ("serviceWorker" in navigator) {
  addEventListener("load", () => navigator.serviceWorker.register("/sw.js"));
}

// v2.21 (observación de un compañero: «.@nasjdn.com» pasaba): el correo se revisa al salir del
// campo y al enviar, con la MISMA regla del servidor (modelos/validacion.py, PATRON_CORREO), y el
// aviso queda junto al campo. El servidor lo vuelve a revisar: esto solo avisa antes.
const PATRON_CORREO = /^(?=.{6,120}$)[A-Za-z0-9_%+'-]+(?:\.[A-Za-z0-9_%+'-]+)*@(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,24}$/;

function revisarCorreo(campo) {
  const valor = campo.value.trim();
  const malo = valor !== "" && !PATRON_CORREO.test(valor);
  let aviso = campo.parentNode.querySelector(".campo__error--correo");
  if (malo && !aviso) {
    aviso = document.createElement("p");
    aviso.className = "campo__error campo__error--correo";
    aviso.id = campo.id + "-correo";
    aviso.textContent = document.body.dataset.errorCorreo;
    campo.insertAdjacentElement("beforebegin", aviso);
    campo.setAttribute("aria-describedby", ((campo.getAttribute("aria-describedby") || "") + " " + aviso.id).trim());
  } else if (!malo && aviso) {
    campo.setAttribute("aria-describedby", (campo.getAttribute("aria-describedby") || "").replace(aviso.id, "").trim());
    aviso.remove();
    campo.removeAttribute("aria-invalid");
  }
  if (malo) campo.setAttribute("aria-invalid", "true");
  return !malo;
}

document.addEventListener("focusout", (evento) => {
  if (evento.target.matches && evento.target.matches("input[inputmode=email]")) revisarCorreo(evento.target);
});
document.addEventListener("submit", (evento) => {
  const malos = [...evento.target.querySelectorAll("input[inputmode=email]")].filter((c) => !revisarCorreo(c));
  if (malos.length) {
    evento.preventDefault();
    malos[0].focus();
  }
});
