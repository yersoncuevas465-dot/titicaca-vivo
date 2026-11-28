/* Titicaca Vivo · preloader de la primera visita (v2.12). Va en <head> sin defer: pone la clase
   antes de que se dibuje la página. Una vez por sesión y nunca con «reducir movimiento». Si el
   navegador no deja usar sessionStorage (modo privado estricto), no hay preloader. */
(() => {
  try {
    if (sessionStorage.getItem("tv-intro") || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    sessionStorage.setItem("tv-intro", "1");
  } catch {
    return;
  }
  const raiz = document.documentElement;
  raiz.classList.add("intro");
  setTimeout(() => raiz.classList.add("intro--fin"), 1300);
  setTimeout(() => raiz.classList.remove("intro", "intro--fin"), 1900);
})();
