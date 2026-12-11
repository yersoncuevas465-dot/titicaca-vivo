/* Titicaca Vivo · movimiento de las páginas públicas (v2.12), sin librerías. Sin JavaScript todo
   se ve y funciona igual. Con «reducir movimiento» solo queda el menú del celular; sin mouse
   (pantalla táctil) no hay cursor propio, imán ni foto flotante. */
(() => {
  const d = document, raiz = d.documentElement, cuadro = requestAnimationFrame;
  const css = (el, nombre, valor) => el.style.setProperty(nombre, valor);

  // Menú del celular: Escape lo cierra (el foco vuelve al botón); salir con Tab también
  const nav = d.getElementById("menu-publico"), boton = nav && nav.querySelector(".menu-boton");
  if (boton) {
    const texto = boton.textContent, enlaces = nav.querySelectorAll(".subnav__fila a");
    const abrir = (si) => {
      boton.setAttribute("aria-expanded", si);
      boton.textContent = si ? boton.dataset.cerrar : texto;
      nav.classList.toggle("subnav--abierto", si);
      nav.querySelectorAll("details").forEach((grupo) => { grupo.open = si; });
      raiz.classList.toggle("menu-abierto", si);
      if (si) enlaces[0].focus();
    };
    enlaces.forEach((a, n) => css(a, "--n", n));
    boton.hidden = false;
    raiz.classList.add("menu-plegable");
    boton.onclick = () => abrir(boton.getAttribute("aria-expanded") !== "true");
    nav.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && nav.classList.contains("subnav--abierto")) { abrir(false); boton.focus(); }
    });
    nav.addEventListener("focusout", (e) => e.relatedTarget && !nav.contains(e.relatedTarget) && abrir(false));
  }

  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  const alVer = (selector, accion) => {
    const ojo = new IntersectionObserver((vistas) => vistas.forEach((v) => {
      if (v.isIntersecting) { ojo.unobserve(v.target); accion(v.target); }
    }), { rootMargin: "0px 0px -8% 0px" });
    d.querySelectorAll(selector).forEach((el) => ojo.observe(el));
  };

  // Títulos de sección: cada palabra sube desde su renglón. El texto entero queda en
  // aria-label. El de la portada no: así se ve completo apenas se abre la página.
  d.querySelectorAll(".bloque > h2, .pista h2").forEach((h) => {
    let i = 0;
    h.setAttribute("aria-label", h.textContent.replace(/\s+/g, " ").trim());
    [...h.childNodes].forEach((nodo) => {
      // Un texto se parte en palabras; un elemento (la píldora con la foto) va entero
      const grupo = d.createDocumentFragment(), despues = nodo.nextSibling;
      (nodo.nodeType === 3 ? nodo.textContent.split(/(\s+)/) : [nodo]).forEach((p) => {
        if (typeof p === "string" && !p.trim()) return p && grupo.append(" ");
        const palabra = d.createElement("span"), dentro = d.createElement("span");
        palabra.className = "palabra";
        css(dentro, "--i", i++);
        dentro.append(p);
        palabra.append(dentro);
        grupo.append(palabra);
      });
      if (nodo.nodeType === 3) nodo.remove();
      h.insertBefore(grupo, despues);
    });
    h.classList.add("partido");
  });
  alVer(".partido", (h) => h.classList.add("visible"));

  // Cifras que cuentan desde 0 al aparecer, con el separador de miles del idioma
  const separador = raiz.lang === "en" ? "," : " ";
  alVer("[data-contador]", (cifra) => {
    const fin = +cifra.dataset.contador, inicio = performance.now();
    const paso = (ahora) => {
      const p = Math.min((ahora - inicio) / 1400, 1);
      cifra.textContent = `${Math.round(fin * (1 - (1 - p) ** 3))}`.replace(/\B(?=(\d{3})+$)/g, separador);
      if (p < 1) cuadro(paso);
    };
    cuadro(paso);
  });

  // Pista del recorrido: en pantallas anchas, si las paradas no entran, la sección queda fija
  // y la fila corre de costado al bajar (el alto extra es lo que falta mostrar)
  const pista = d.querySelector(".pista");
  if (pista) {
    const pegada = pista.firstElementChild, lista = pista.querySelector(".pista__lista");
    let extra = 0;
    const mover = () => {
      if (!extra) return;
      const caja = pista.getBoundingClientRect(), arriba = parseFloat(getComputedStyle(pegada).top);
      const p = Math.min(Math.max((arriba - caja.top) / (caja.height - pegada.offsetHeight), 0), 1);
      lista.style.translate = `${(-p * extra).toFixed(1)}px`;
    };
    const medir = () => {
      pista.classList.remove("pista--fija");
      lista.style.translate = "";
      extra = matchMedia("(min-width: 48em)").matches ? Math.max(lista.scrollWidth - lista.clientWidth, 0) : 0;
      css(pista, "--extra", `${extra}px`);
      pista.classList.toggle("pista--fija", extra > 0);
      mover();
    };
    medir();
    addEventListener("scroll", () => cuadro(mover), { passive: true });
    addEventListener("resize", medir);
  }

  if (!matchMedia("(pointer: fine)").matches) return;
  raiz.classList.add("con-mouse");

  // Cursor propio con retraso suave (lerp): un aro que crece sobre data-cursor (lo que se abre).
  // No lleva texto ni relleno, para no tapar lo que hay debajo.
  const cursor = d.createElement("div");
  cursor.className = "cursor cursor--oculto";
  cursor.setAttribute("aria-hidden", "true");
  d.body.append(cursor);
  let mx = -99, my = -99, cx = mx, cy = my, ex = 0, ey = 0;
  addEventListener("pointermove", (e) => {
    mx = e.clientX; my = e.clientY;
    cursor.classList.remove("cursor--oculto");
  }, { passive: true });
  raiz.addEventListener("mouseleave", () => cursor.classList.add("cursor--oculto"));
  d.addEventListener("pointerover", (e) => {
    const zona = e.target.closest("[data-cursor]");
    cursor.classList.toggle("cursor--grande", !!zona);
    cursor.classList.toggle("cursor--enlace", !zona && !!e.target.closest("a, button, select, label"));
  });

  // En cada cuadro: el cursor y la escena de la portada (cada capa se corre distinto)
  const escena = d.querySelector(".portada--escena");
  const bucle = () => {
    cx += (mx - cx) / 5; cy += (my - cy) / 5;
    cursor.style.translate = `${cx.toFixed(1)}px ${cy.toFixed(1)}px`;
    if (escena) {
      ex += ((mx / innerWidth - 0.5) * 2 - ex) / 16; ey += ((my / innerHeight - 0.5) * 2 - ey) / 16;
      css(escena, "--mx", ex.toFixed(3));
      css(escena, "--my", ey.toFixed(3));
    }
    cuadro(bucle);
  };
  cuadro(bucle);

  // Botones magnéticos: se acercan un poco al puntero y vuelven al soltarlo
  d.querySelectorAll(".boton").forEach((b) => {
    b.addEventListener("pointermove", (e) => {
      const r = b.getBoundingClientRect();
      css(b, "--imx", `${((e.clientX - r.left - r.width / 2) * 0.3).toFixed(1)}px`);
      css(b, "--imy", `${((e.clientY - r.top - r.height / 2) * 0.4).toFixed(1)}px`);
    });
    b.addEventListener("pointerleave", () => b.removeAttribute("style"));
  });

  // Comunidades: la foto de la fila flota junto al cursor, inclinada según el lado
  const filas = d.querySelector(".comunidades-lista");
  if (filas) {
    let activa = null;
    const marcar = (fila) => {
      if (fila === activa) return;
      if (activa) activa.classList.remove("activa");
      if (fila) fila.classList.add("activa");
      activa = fila;
    };
    filas.addEventListener("pointermove", (e) => {
      const r = filas.getBoundingClientRect(), x = e.clientX - r.left;
      css(filas, "--fx", `${Math.min(x + 24, r.width - 280)}px`);
      css(filas, "--fy", `${Math.max(e.clientY - r.top - 110, -60)}px`);
      css(filas, "--giro", `${((x / r.width - 0.5) * 10).toFixed(1)}deg`);
      marcar(e.target.closest(".comunidad-fila"));
    });
    filas.addEventListener("pointerleave", () => marcar(null));
  }
})();
