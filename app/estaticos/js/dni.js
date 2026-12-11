// DNI peruano: ¿el nombre escrito es el de ese DNI? (v2.2; v2.21 solo comprueba).
// v2.21 (observación de un compañero): antes, al escribir un DNI cualquiera, aparecían los nombres
// de esa persona. Ahora la persona escribe su DNI, sus nombres y sus apellidos, y /api/dni (con
// el token CSRF del formulario; el servidor consulta RENIEC) responde solo si coinciden: nunca
// devuelve un nombre. Si RENIEC no responde, el formulario sigue igual: se verifica en el muelle.
// Sin JavaScript, el formulario funciona como siempre.
(function () {
  "use strict";
  var formulario = document.querySelector("form[data-dni-url]");
  if (!formulario || !window.fetch || !window.URLSearchParams) { return; }
  var url = formulario.getAttribute("data-dni-url");
  var token = formulario.querySelector("input[name='csrf_token']");
  var consultado = {};                 // por pasajero: lo último que se comprobó (no se repite)
  var esperas = {};

  // "titular_numero_documento" → "titular_"; "acompanantes-2-nombres" → "acompanantes-2-"
  function prefijo(campo) {
    return campo.name.replace(/(numero_documento|tipo_documento|nombres|apellidos)$/, "");
  }
  function hermano(prefijoCampo, nombre) {
    return formulario.querySelector("[name='" + prefijoCampo + nombre + "']");
  }

  // Línea de estado debajo del número (role=status: el lector de pantalla la anuncia)
  function estado(campo, texto) {
    var p = campo.parentNode.querySelector(".campo__reniec");
    if (!p) {
      p = document.createElement("p");
      p.className = "campo__ayuda campo__reniec";
      p.setAttribute("role", "status");
      campo.insertAdjacentElement("afterend", p);
    }
    p.textContent = texto;
  }

  function borrarEstado(campo) {
    var p = campo.parentNode.querySelector(".campo__reniec");
    if (p) { p.remove(); }
  }

  function comprobar(pre) {
    var tipo = hermano(pre, "tipo_documento");
    var numero = hermano(pre, "numero_documento");
    var nombres = hermano(pre, "nombres");
    var apellidos = hermano(pre, "apellidos");
    if (!tipo || !numero || !nombres || !apellidos) { return; }
    var dni = numero.value.replace(/[\s.\-]/g, "");
    if (tipo.value !== "DNI" || !/^\d{8}$/.test(dni)) {     // no es un DNI completo
      borrarEstado(numero);
      consultado[pre] = null;
      return;
    }
    var pais = hermano(pre, "nacionalidad");
    if (pais && !pais.value.trim()) { pais.value = "Perú"; }   // el DNI es del Perú
    if (!nombres.value.trim() || !apellidos.value.trim()) { return; }
    var clave = [dni, nombres.value.trim(), apellidos.value.trim()].join("|");
    if (consultado[pre] === clave) { return; }
    consultado[pre] = clave;
    estado(numero, formulario.getAttribute("data-dni-buscando"));
    fetch(url, {
      method: "POST", credentials: "same-origin",
      headers: {"X-CSRFToken": token ? token.value : ""},
      body: new URLSearchParams({dni: dni, nombres: nombres.value, apellidos: apellidos.value,
                                 csrf_token: token ? token.value : ""})
    })
      .then(function (r) { return r.json().catch(function () { return {ok: false}; }); })
      .then(function (r) {
        if (consultado[pre] !== clave) { return; }               // ya cambió algo
        if (r.ok) {
          estado(numero, formulario.getAttribute(r.coincide ? "data-dni-coincide" : "data-dni-no-coincide"));
        } else {
          estado(numero, r.error || formulario.getAttribute("data-dni-error"));
          if (!r.error) { consultado[pre] = null; }             // se puede reintentar
        }
      })
      .catch(function () {
        consultado[pre] = null;
        estado(numero, formulario.getAttribute("data-dni-error"));
      });
  }

  // Al escribir (con una pausa) el número, los nombres o los apellidos, y al cambiar el documento
  function alCambiar(evento) {
    var campo = evento.target;
    if (!campo.name || !/(numero_documento|tipo_documento|nombres|apellidos)$/.test(campo.name)) { return; }
    var pre = prefijo(campo);
    clearTimeout(esperas[pre]);
    esperas[pre] = setTimeout(function () { comprobar(pre); }, 600);
  }
  formulario.addEventListener("input", alCambiar);
  formulario.addEventListener("change", alCambiar);
})();
