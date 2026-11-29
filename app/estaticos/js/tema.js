/* v2.19 (D-132): modo normal o modo oscuro, a elección. El normal va por defecto: aunque el
   equipo tenga Windows en oscuro, la página se ve como siempre hasta que alguien toque el botón.
   Va sin defer en el <head>: pone data-tema="oscuro" antes de dibujar, así la página no parpadea.
   La elección se recuerda en este navegador (localStorage); si el navegador no deja guardarla,
   igual se usa durante la visita. Al imprimir (el boleto, la lista de pasajeros) siempre sale en
   el modo normal: papel blanco y sin gastar tinta. */
(function () {
  var raiz = document.documentElement;
  var CLAVE = "titicaca-tema";
  var oscuroAntesDeImprimir = false;

  // Sin almacenamiento (incógnito estricto, sitios bloqueados) se queda en el modo normal.
  try {
    if (localStorage.getItem(CLAVE) === "oscuro") raiz.setAttribute("data-tema", "oscuro");
  } catch (e) {}

  function esOscuro() { return raiz.getAttribute("data-tema") === "oscuro"; }

  function poner(oscuro) {
    if (oscuro) raiz.setAttribute("data-tema", "oscuro");
    else raiz.removeAttribute("data-tema");
    var meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute("content", oscuro ? "#2E1A27" : "#572B44");
    document.querySelectorAll("[data-tema-boton]").forEach(function (boton) {
      boton.setAttribute("aria-pressed", oscuro ? "true" : "false");
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    document.querySelectorAll("[data-tema-boton]").forEach(function (boton) {
      boton.hidden = false;
    });
    poner(esOscuro());
    document.addEventListener("click", function (evento) {
      if (!evento.target.closest("[data-tema-boton]")) return;
      var oscuro = !esOscuro();
      poner(oscuro);
      // Si el navegador no deja guardarlo, el modo igual se usa durante la visita.
      try { localStorage.setItem(CLAVE, oscuro ? "oscuro" : "normal"); } catch (e) {}
    });
  });

  window.addEventListener("beforeprint", function () {
    oscuroAntesDeImprimir = esOscuro();
    if (oscuroAntesDeImprimir) poner(false);
  });
  window.addEventListener("afterprint", function () {
    if (oscuroAntesDeImprimir) poner(true);
  });
})();
