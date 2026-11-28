/* Titicaca Vivo · «Navega el lago» (v2.13): el recorrido 3D por las comunidades.

   WebGL propio, sin librerías ni CDN: three.js, GSAP y Lenis suman unos 800 KB y la regla del
   proyecto es 100 KB por página. Lo que se dibuja:
   - el lago: un shader con olas, el reflejo de las islas y del cielo, el brillo del sol y las
     ondas que dejan el mouse y la balsa;
   - el cielo y la luz, que van del amanecer a la noche estrellada, capítulo a capítulo;
   - la tierra y las islas en low-poly, con la geografía del mapa (data-lago: la orilla, las
     islas y cada comunidad, en unidades de ~100 m desde el muelle de Puno; x al este, z al sur);
   - una balsa de totora que acompaña todo el viaje.
   La cámara recorre una curva Catmull-Rom: el scroll marca el destino y la cámara lo alcanza
   suave (lerp), también hacia atrás. El scroll sigue siendo el del navegador.
   Con «reducir movimiento» o sin WebGL no se hace nada: quedan los capítulos con sus fotos. */
(() => {
  const d = document, raiz = d.querySelector(".travesia");
  const lienzo = raiz && raiz.querySelector(".travesia__lienzo");
  if (!lienzo || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  const movil = matchMedia("(pointer: coarse)").matches || innerWidth < 768;
  const gl = lienzo.getContext("webgl", { antialias: !movil, powerPreference: "high-performance" });
  if (!gl) return;
  const espejo = !movil;                    // el reflejo de las islas en el agua: solo en computadora
  const LAGO = JSON.parse(raiz.dataset.lago);
  const capitulos = [...raiz.querySelectorAll(".capitulo")];
  const indice = [...raiz.querySelectorAll(".travesia__indice a")];
  const lugares = capitulos.map((c) => c.dataset.lugar || c.id.slice(9));   // capitulo-llegada → llegada

  // ---------- Vectores y matrices (4×4 por columnas, como las pide WebGL) ----------
  const resta = (a, b) => a.map((x, i) => x - b[i]);
  const suma = (a, b, k = 1) => a.map((x, i) => x + b[i] * k);
  const cruz = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
  const punto = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  const unitario = (a) => { const l = Math.hypot(...a) || 1; return a.map((x) => x / l); };
  const mezcla = (a, b, t) => a.map((x, i) => x + (b[i] - x) * t);
  const limitar = (x, a = 0, b = 1) => Math.min(Math.max(x, a), b);
  const suave = (dt, k) => 1 - Math.exp(-dt * k);
  function multiplicar(a, b) {
    const m = new Float32Array(16);
    for (let c = 0; c < 4; c++) for (let f = 0; f < 4; f++) {
      let s = 0;
      for (let k = 0; k < 4; k++) s += a[k * 4 + f] * b[c * 4 + k];
      m[c * 4 + f] = s;
    }
    return m;
  }
  const IDENTIDAD = new Float32Array([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]);
  const traslado = (x, y, z) => [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, x, y, z, 1];
  const rotY = (a) => [Math.cos(a), 0, -Math.sin(a), 0, 0, 1, 0, 0, Math.sin(a), 0, Math.cos(a), 0, 0, 0, 0, 1];
  const rotX = (a) => [1, 0, 0, 0, 0, Math.cos(a), Math.sin(a), 0, 0, -Math.sin(a), Math.cos(a), 0, 0, 0, 0, 1];

  // Curva Catmull-Rom que pasa por todos los puntos; s va de 0 al último
  function curva(p, s) {
    const n = p.length - 1, i = Math.min(Math.floor(s), n - 1), t = s - i, t2 = t * t, t3 = t2 * t;
    const a = p[Math.max(i - 1, 0)], b = p[i], c = p[i + 1], e = p[Math.min(i + 2, n)];
    return b.map((_, k) => .5 * (2 * b[k] + (c[k] - a[k]) * t + (2 * a[k] - 5 * b[k] + 4 * c[k] - e[k]) * t2
      + (3 * b[k] - a[k] - 3 * c[k] + e[k]) * t3));
  }

  // ---------- Azar con semilla (el mismo lago en cada visita), ruido suave y colores ----------
  let semilla = 11;
  const azar = () => (semilla = semilla * 16807 % 2147483647) / 2147483647;
  const hash = (i, j) => { const s = Math.sin(i * 127.1 + j * 311.7) * 43758.5453; return s - Math.floor(s); };
  function ruido(x, z) {
    const i = Math.floor(x), j = Math.floor(z), u = x - i, v = z - j, su = u * u * (3 - 2 * u), sv = v * v * (3 - 2 * v);
    const a = hash(i, j), b = hash(i + 1, j), c = hash(i, j + 1), e = hash(i + 1, j + 1);
    return a + (b - a) * su + (c - a) * sv + (a - b - c + e) * su * sv;
  }
  const color = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16) / 255);
  const C = {};
  Object.entries({
    arena: "#C9B38A", pasto: "#7E8A4E", ocre: "#A08452", roca: "#8A8277", piedra: "#8C7B6B",
    verde: "#6E8E44", verdeClaro: "#93A85A", trigo: "#B8A04A", paja: "#D7B46A", pajaOscura: "#A9843F",
    adobe: "#B47F55", calamina: "#9DA2A6", teja: "#A8573A", blanco: "#EDE6DA", eucalipto: "#3F5A3A",
    madera: "#6B4A30", templo: "#9C5B45", nieve: "#F2EEF4", cordillera: "#6C6A86", ventana: "#3A2A22",
    terracota: "#C27A52",
  }).forEach(([nombre, h]) => { C[nombre] = color(h); });

  // ---------- Geometría low-poly: cada cara con su normal y un color apenas distinto ----------
  let V = [];       // por vértice: posición (3), normal (3), color (3) y luz propia (1: ventana)
  function tri(a, b, c, col, luz = 0) {
    const n = cruz(resta(b, a), resta(c, a)), l = Math.hypot(...n), k = .93 + azar() * .14;
    if (l < 1e-6) return;
    for (const p of [a, b, c]) V.push(p[0], p[1], p[2], n[0] / l, n[1] / l, n[2] / l, col[0] * k, col[1] * k, col[2] * k, luz);
  }
  const cuad = (a, b, c, e, col, luz) => { tri(a, b, c, col, luz); tri(a, c, e, col, luz); };
  // Un punto local (x, y, z), girado `giro` alrededor del eje vertical y llevado a (ox, oy, oz)
  const ubicar = (ox, oy, oz, giro, x, y, z) => [ox + x * Math.cos(giro) - z * Math.sin(giro), oy + y, oz + x * Math.sin(giro) + z * Math.cos(giro)];

  // Sólido de revolución: anillos [radio, alto] de abajo hacia arriba; sx y sz lo estiran
  function torno(x, y, z, anillos, lados, colorear, sx = 1, sz = 1, giro = 0, aspereza = .1) {
    const P = anillos.map(([r, h]) => Array.from({ length: lados }, (_, i) => {
      const a = i / lados * 6.2832, rr = r * (1 + aspereza * (azar() - .5));
      return ubicar(x, y + h, z, giro, Math.cos(a) * rr * sx, 0, Math.sin(a) * rr * sz);
    }));
    for (let j = 0; j < P.length - 1; j++) {
      const col = colorear(j, anillos[j][1] === anillos[j + 1][1]);
      for (let i = 0; i < lados; i++) cuad(P[j][i], P[j][(i + 1) % lados], P[j + 1][(i + 1) % lados], P[j + 1][i], col);
    }
    const [r, h] = anillos[anillos.length - 1], tope = P[P.length - 1];
    if (r) for (let i = 0; i < lados; i++) tri(tope[i], tope[(i + 1) % lados], [x, y + h, z], colorear(P.length - 1, true));
  }
  function caja(x, y, z, w, h, p, giro, col, luz) {
    const q = (a, b, c) => ubicar(x, y, z, giro, a * w / 2, b * h, c * p / 2);
    const [A, B, D, E, F, G, H, I] = [q(-1, 0, -1), q(1, 0, -1), q(1, 0, 1), q(-1, 0, 1), q(-1, 1, -1), q(1, 1, -1), q(1, 1, 1), q(-1, 1, 1)];
    cuad(A, B, G, F, col, luz); cuad(B, D, H, G, col, luz); cuad(D, E, I, H, col, luz); cuad(E, A, F, I, col, luz); cuad(F, G, H, I, col, luz);
  }
  function techo(x, y, z, w, h, p, giro, col) {          // a dos aguas
    const q = (a, b, c) => ubicar(x, y, z, giro, a * w / 2, b * h, c * p / 2);
    const A = q(-1.15, 0, -1.2), B = q(1.15, 0, -1.2), D = q(1.15, 0, 1.2), E = q(-1.15, 0, 1.2), F = q(-1.15, 1, 0), G = q(1.15, 1, 0);
    cuad(A, B, G, F, col); cuad(D, E, F, G, col); tri(A, F, E, col); tri(B, D, G, col);
  }
  // Casa con su ventana, que de noche se enciende
  function casa(x, y, z, giro, t, pared, tejado) {
    caja(x, y, z, 1.4 * t, .9 * t, 1.1 * t, giro, pared);
    techo(x, y + .9 * t, z, 1.4 * t, .55 * t, 1.1 * t, giro, tejado);
    const v = ubicar(x, y, z, giro, .25 * t, .3 * t, .56 * t);
    caja(v[0], v[1], v[2], .34 * t, .32 * t, .06, giro, C.ventana, 1);
  }
  // Casa redonda con techo cónico de paja (Ticonata)
  function choza(x, y, z, t) {
    torno(x, y, z, [[.75 * t, 0], [.75 * t, .8 * t]], 8, () => C.adobe, 1, 1, 0, 0);
    torno(x, y + .8 * t, z, [[.95 * t, 0], [0, t]], 8, () => C.paja, 1, 1, 0, 0);
    const g = azar() * 6.28, v = ubicar(x, y, z, g, 0, .25 * t, .74 * t);
    caja(v[0], v[1], v[2], .3 * t, .3 * t, .06, g, C.ventana, 1);
  }
  const arbol = (x, y, z, h) => torno(x, y, z, [[.14 * h, 0], [.3 * h, .3 * h], [0, h]], 5, () => C.eucalipto, 1, 1, 0, .2);
  // Balsa de totora: juncos amarrados que suben en las puntas, con su casita
  function balsa(x, y, z, giro, t) {
    const anillos = [];
    for (let k = 0; k <= 12; k++) {
      const u = k / 6 - 1, r = .55 * t * Math.sqrt(1 - .9 * u * u), alto = .3 * t + t * u ** 4 * (u > 0 ? 1.5 : 1);
      anillos.push(Array.from({ length: 7 }, (_, i) => ubicar(x, y, z, giro, u * 2.6 * t, alto + Math.sin(i * .8976) * r * .7, Math.cos(i * .8976) * r)));
    }
    for (let k = 0; k < 12; k++) for (let i = 0; i < 7; i++) {
      cuad(anillos[k][i], anillos[k][(i + 1) % 7], anillos[k + 1][(i + 1) % 7], anillos[k + 1][i], k % 3 ? C.paja : C.pajaOscura);
    }
    const c = ubicar(x, y, z, giro, -.3 * t, 0, 0);
    techo(c[0], c[1] + .55 * t, c[2], 1.1 * t, .9 * t, .7 * t, giro, C.pajaOscura);
  }

  // ---------- La tierra: un relieve en grilla que sigue la orilla del mapa ----------
  const [bx0, bz0, bx1, bz1] = LAGO.borde;
  const enElBorde = ([x, z]) => x <= bx0 + .5 || x >= bx1 - .5 || z <= bz0 + .5 || z >= bz1 - .5;
  const orillas = LAGO.tierra.flatMap((poli) => poli.map((a, i) => [a, poli[(i + 1) % poli.length]])
    .filter(([a, b]) => !(enElBorde(a) && enElBorde(b))));     // los bordes del dibujo no son orilla
  function enTierra(x, z) {
    if (x < bx0 || z > bz1 || (z < bz0 && x < bx0 + 200)) return true;    // fuera del mapa: oeste, sur y noroeste
    let dentro = false;
    for (const poli of LAGO.tierra) for (let i = 0, j = poli.length - 1; i < poli.length; j = i++) {
      const [xi, zi] = poli[i], [xj, zj] = poli[j];
      if ((zi > z) !== (zj > z) && x < (xj - xi) * (z - zi) / (zj - zi) + xi) dentro = !dentro;
    }
    return dentro;
  }
  function aLaOrilla(x, z) {
    let m = 1e9;
    for (const [a, b] of orillas) {
      const dx = b[0] - a[0], dz = b[1] - a[1], t = limitar(((x - a[0]) * dx + (z - a[1]) * dz) / (dx * dx + dz * dz));
      m = Math.min(m, Math.hypot(x - a[0] - t * dx, z - a[1] - t * dz));
    }
    return m;
  }
  function alturaTierra(x, z) {
    const o = aLaOrilla(x, z);
    if (!enTierra(x, z)) return -1 - Math.min(o, 5) * .5;
    return Math.min(o * .6, 3.5) + Math.max(ruido(x / 50 + 3, z / 50) - .4, 0) * 60 * limitar(o / 30)
      + ruido(x / 12, z / 12) * 2.5 * limitar(o / 8);
  }
  function relieve() {
    const paso = movil ? 9 : 6, xa = bx0 - 100, za = bz0 - 100;
    const nx = Math.ceil((bx1 + 10 - xa) / paso), nz = Math.ceil((bz1 + 70 - za) / paso), H = [];
    for (let j = 0; j <= nz; j++) for (let i = 0; i <= nx; i++) H.push(alturaTierra(xa + i * paso, za + j * paso));
    const chacras = [C.verde, C.trigo, C.ocre, C.verdeClaro];
    const campos = [LAGO.lugares["luquina-chico"], LAGO.lugares.llachon].filter(Boolean);
    for (let j = 0; j < nz; j++) for (let i = 0; i < nx; i++) {
      const h = [H[j * (nx + 1) + i], H[j * (nx + 1) + i + 1], H[(j + 1) * (nx + 1) + i + 1], H[(j + 1) * (nx + 1) + i]];
      if (Math.max(...h) < -.3) continue;                    // agua
      const x = xa + i * paso, z = za + j * paso, m = (h[0] + h[1] + h[2] + h[3]) / 4;
      const p = [[x, h[0], z], [x + paso, h[1], z], [x + paso, h[2], z + paso], [x, h[3], z + paso]];
      let col = m < .8 ? C.arena : m > 24 ? C.roca : mezcla(C.pasto, C.ocre, limitar(m / 20 + (ruido(x / 9, z / 9) - .5) * .7));
      if (m > .8 && m < 9 && campos.some(([cx, cz]) => Math.hypot(x - cx, z - cz) < 30)) col = chacras[hash(i, j) * 4 | 0];
      if ((i + j) % 2) cuad(p[0], p[1], p[2], p[3], col);
      else { tri(p[0], p[1], p[3], col); tri(p[1], p[2], p[3], col); }
    }
  }
  // La Cordillera Real al este, lejos: una fila de cerros y detrás los nevados
  function cordillera() {
    for (const [radio, bajo, alto, nieve] of [[470, 12, 32, 99], [570, 30, 95, 50]]) {
      let antes = null;
      for (let az = 16, n = 0; az <= 134; az += 2.4, n++) {
        const a = az * Math.PI / 180, x = 230 + Math.sin(a) * radio * (.98 + azar() * .04), z = -110 - Math.cos(a) * radio;
        const h = bajo + azar() * (alto - bajo) * (n % 2 ? 1 : .55), col = [[x, -4, z], [x, h * .62, z], [x, h, z]];
        if (antes) {
          cuad(antes[0], col[0], col[1], antes[1], C.cordillera);
          cuad(antes[1], col[1], col[2], antes[2], h > nieve && antes[2][1] > nieve ? C.nieve : C.cordillera);
        }
        antes = col;
      }
    }
  }
  // Puno: casas en la ladera y el muelle de donde salen las lanchas
  function puno() {
    for (let k = 0; k < 50; k++) {
      const x = -6 - azar() * 44, z = -28 + azar() * 60, h = alturaTierra(x, z);
      if (h > .3 && h < 14) casa(x, h - .1, z, azar() * 3, .9 + azar() * .6, azar() < .5 ? C.blanco : C.adobe, azar() < .6 ? C.calamina : C.teja);
    }
    caja(7, -.6, 0, 16, .9, 1.6, 0, C.madera);
  }
  // Casas y eucaliptos alrededor de un lugar, solo donde hay tierra firme
  function pueblo([x, z], casas, arboles) {
    for (let k = 0; k < casas + arboles; k++) {
      const a = azar() * 6.28, r = 2 + azar() * 17, px = x + Math.cos(a) * r, pz = z + Math.sin(a) * r, h = alturaTierra(px, pz);
      if (h < .4 || h > 11) continue;
      if (k < casas) casa(px, h - .15, pz, azar() * 6.28, .9 + azar() * .4, C.adobe, azar() < .5 ? C.calamina : C.paja);
      else arbol(px, h - .2, pz, 3 + azar() * 3);
    }
  }
  function capilla([x, z]) {                                     // la capilla de Luquina Chico
    for (let k = 0; k < 40; k++) {
      const px = x + 3 + azar() * 10, pz = z + 3 + azar() * 12, h = alturaTierra(px, pz);   // tierra adentro
      if (h < 1 || h > 6) continue;
      caja(px, h - .2, pz, 2.4, 1.8, 1.5, .4, C.blanco);
      techo(px, h + 1.6, pz, 2.4, .9, 1.5, .4, C.teja);
      caja(px - 1.4, h - .2, pz - .6, .9, 3.4, .9, .4, C.blanco);
      return;
    }
  }
  // Uros: islas de totora que flotan, con sus casas, un mirador y balsas amarradas
  function uros([x, z]) {
    for (let i = 0; i < 7; i++) {
      const a = i * 2.39, r = i && 5 + (i % 3) * 3, ix = x + Math.cos(a) * r, iz = z + Math.sin(a) * r, t = 2.3 + azar() * 1.3;
      torno(ix, -.4, iz, [[t + .4, 0], [t + .2, .55], [t, .62]], 12, (j) => j ? C.paja : C.pajaOscura, 1, 1, 0, .15);
      for (let k = 0; k < 3; k++) {
        const b = azar() * 6.28, dd = azar() * t * .6;
        casa(ix + Math.cos(b) * dd, .2, iz + Math.sin(b) * dd, b, .6 + azar() * .25, C.paja, C.pajaOscura);
      }
      if (!i) {
        caja(ix + 1, .2, iz - 1, .5, 3.2, .5, 0, C.pajaOscura);
        torno(ix + 1, 3.4, iz - 1, [[.8, 0], [0, 1]], 6, () => C.paja);
      }
      balsa(ix + Math.cos(a + 1) * (t + 1.6), -.15, iz + Math.sin(a + 1) * (t + 1.6), a, .55);
    }
  }
  // Isla con andenes: muro de piedra y terraza de cultivo, piso por piso.
  // Devuelve a qué altura queda el suelo según la distancia al centro (0 a 1).
  function andenes(x, y, z, rx, rz, giro, alto, pisos, casas = 0) {
    const paso = .8 / pisos, piso = (k) => .3 + alto * (k / pisos) ** 1.2, anillos = [[1.08, -1.2], [1, .3]];
    for (let k = 1; k <= pisos; k++) anillos.push([1 - (k - .7) * paso, piso(k)], [1 - k * paso, piso(k)]);
    anillos.push([0, alto + .6]);
    torno(x, y, z, anillos, 20, (j, plano) => !j ? C.arena : plano ? [C.verde, C.trigo, C.verdeClaro, C.ocre][(j >> 1) % 4] : C.piedra, rx, rz, giro, .06);
    const suelo = (rho) => y + piso(Math.min(Math.floor((1 - rho) / paso), pisos));
    for (let n = 0; n < casas; n++) {
      const k = 1 + Math.floor(azar() * (pisos - 1)), a = azar() * 6.28, rho = 1 - (k - .35) * paso;
      const p = ubicar(x, 0, z, giro, Math.cos(a) * rho * rx, 0, Math.sin(a) * rho * rz);
      casa(p[0], y + piso(k), p[2], azar() * 6.28, .8 + azar() * .4, C.adobe, azar() < .5 ? C.calamina : C.paja);
    }
    return suelo;
  }
  const radianes = (g) => g * Math.PI / 180;
  function amantani([x, z, rx, rz, g]) {
    const suelo = andenes(x, 0, z, rx, rz, radianes(g), 7, 6, 24);
    // Pachatata (redondo) y Pachamama (cuadrado): dos cerros con su templo en la cumbre
    [[-.38, .2, 14], [.36, -.22, 4]].forEach(([dx, dz, lados]) => {
      const cx = x + dx * rx, cz = z + dz * rz;
      andenes(cx, 6.5, cz, 7, 6, 0, 6, 4);
      torno(cx, 12.8, cz, [[1.8, 0], [1.8, 1.3], [1.4, 1.3], [1.4, .2]], lados, () => C.templo, 1, 1, .785, 0);
    });
    for (let k = 0; k < 16; k++) {
      const a = azar() * 6.28, rho = .62 + azar() * .3;
      arbol(x + Math.cos(a) * rx * rho, suelo(rho) - .2, z + Math.sin(a) * rz * rho, 2.5 + azar() * 1.6);
    }
  }
  function taquile([x, z, rx, rz, g]) {
    const giro = radianes(g), suelo = andenes(x, 0, z, rx, rz, giro, 8, 7, 22), y = suelo(.15);
    const p = (a, c) => ubicar(x, 0, z, giro, a, 0, c);
    const [a1, a2, a3, a4] = [p(2, -.9), p(2, .9), p(-3, .3), p(-4.4, -.4)];
    caja(a1[0], y, a1[2], .6, 2.4, .6, giro, C.piedra);         // el arco de piedra de la subida
    caja(a2[0], y, a2[2], .6, 2.4, .6, giro, C.piedra);
    caja((a1[0] + a2[0]) / 2, y + 2.4, (a1[2] + a2[2]) / 2, .8, .6, 2.6, giro, C.piedra);
    caja(a3[0], y, a3[2], 2.6, 2, 1.7, giro, C.blanco);         // la iglesia de la plaza
    techo(a3[0], y + 2, a3[2], 2.6, 1, 1.7, giro, C.teja);
    caja(a4[0], y, a4[2], .9, 3.6, .9, giro, C.blanco);
  }
  function ticonata([x, z, rx, rz]) {
    const suelo = andenes(x, 0, z, rx, rz, 0, 2.6, 2);
    for (let k = 0; k < 5; k++) choza(x + Math.cos(k * 1.3 + .4) * rx * .45, suelo(.45), z + Math.sin(k * 1.3 + .4) * rz * .45, .8);
    caja(x + rx * .95, -.5, z + 1, 5, .8, .9, .3, C.madera);   // el embarcadero
    balsa(x + rx + 3, -.15, z + 3, .5, .5);
  }
  // La balsa protagonista: más grande, con un mástil y su bandera terracota
  function protagonista() {
    balsa(0, 0, 0, 0, 1.1);
    caja(.8, .35, 0, .08, 2.3, .08, 0, C.madera);
    tri([.84, 2.6, 0], [.84, 2, 0], [1.9, 2.3, .05], C.terracota);
  }

  // ---------- Shaders ----------
  const PRECISION = "#ifdef GL_FRAGMENT_PRECISION_HIGH\nprecision highp float;\n#else\nprecision mediump float;\n#endif\n";
  const LUZ = "uniform vec3 uCielo, uHorizonte, uSol, uLuz, uCam; uniform float uNoche, uTiempo, uNiebla;\n";
  // El cielo en una dirección: degradado, el Inti (o la luna) con su halo y estrellas de noche
  const CIELO = `
    vec3 cielo(vec3 d) {
      vec3 c = mix(uHorizonte, uCielo, pow(max(d.y, 0.), .45));
      float s = max(dot(d, uSol), 0.);
      c += uLuz * (pow(s, 2600.) * 9. + pow(s, 14.) * .25 + pow(s, 3.) * .07) * smoothstep(-.04, .03, d.y);
      float e = fract(sin(dot(floor(d * 420.), vec3(12.99, 78.23, 37.72))) * 43758.55);
      return c + step(.9985, e) * uNoche * smoothstep(0., .2, d.y) * (.6 + .4 * sin(uTiempo * 2. + e * 90.));
    }
  `;
  const NIEBLA = "mix(c, uHorizonte, 1. - exp(-length(vPos - uCam) * uNiebla))";
  const SHADERS = {
    cielo: [
      "attribute vec2 aPos; varying vec2 vPos; void main() { vPos = aPos; gl_Position = vec4(aPos, .9999, 1.); }",
      `${PRECISION}${LUZ}uniform vec3 uAdelante, uDerecha, uArriba; uniform vec2 uTan; varying vec2 vPos; ${CIELO}
      void main() { gl_FragColor = vec4(cielo(normalize(uAdelante + vPos.x * uTan.x * uDerecha + vPos.y * uTan.y * uArriba)), 1.); }`,
    ],
    malla: [
      `attribute vec3 aPos, aNor; attribute vec4 aCol; uniform mat4 uVista, uModelo; varying vec3 vPos, vNor; varying vec4 vCol;
      void main() {
        vec4 p = uModelo * vec4(aPos, 1.);
        vPos = p.xyz; vNor = (uModelo * vec4(aNor, 0.)).xyz; vCol = aCol;
        gl_Position = uVista * p;
      }`,
      `${PRECISION}${LUZ}uniform vec3 uAmbiente; uniform float uRecorte; varying vec3 vPos, vNor; varying vec4 vCol;
      void main() {
        if (vPos.y < uRecorte) discard;
        vec3 n = normalize(vNor);
        if (dot(n, uCam - vPos) < 0.) n = -n;
        vec3 c = vCol.rgb * (uAmbiente + uLuz * max(dot(n, uSol), 0.));
        c = mix(c, vec3(1., .74, .38) * 1.6, vCol.a * uNoche);
        gl_FragColor = vec4(${NIEBLA}, 1.);
      }`,
    ],
    agua: [
      "attribute vec3 aPos; uniform mat4 uVista; varying vec3 vPos; void main() { vPos = aPos; gl_Position = uVista * vec4(aPos, 1.); }",
      `${PRECISION}${LUZ}uniform vec3 uAgua; uniform vec3 uOndas[16]; uniform vec2 uPantalla; uniform float uEspejo;
      uniform sampler2D uReflejo; varying vec3 vPos; ${CIELO}
      vec2 ola(vec2 p, vec2 d, float f, float v, float a) { return d * a * f * cos(dot(d, p) * f + uTiempo * v); }
      void main() {
        vec2 p = vPos.xz;
        vec2 g = ola(p, vec2(.8, .6), .35, 1.1, .05) + ola(p, vec2(-.53, .85), .6, 1.6, .03)
          + ola(p, vec2(.2, -.98), 1.4, 2.4, .015) + ola(p, vec2(-.9, -.44), 2.6, 3.2, .008) + ola(p, vec2(.6, -.8), 4.3, 4.1, .005);
        for (int i = 0; i < 16; i++) {
          vec3 o = uOndas[i];
          float edad = uTiempo - o.z;
          if (edad < 0. || edad > 4.) continue;
          vec2 dp = p - o.xy;
          float r = length(dp) + .001, x = r - edad * 4.5;
          g += dp / r * cos(x * 2.6) * exp(-x * x * .3 - edad * 1.1) * .25;
        }
        vec3 n = normalize(vec3(-g.x, 1., -g.y)), v = normalize(uCam - vPos), r = reflect(-v, n);
        r.y = abs(r.y);
        float fr = .02 + .98 * pow(1. - max(dot(n, v), 0.), 5.);
        vec2 uv = gl_FragCoord.xy / uPantalla;
        vec3 refl = mix(cielo(r), texture2D(uReflejo, vec2(uv.x, 1. - uv.y) + n.xz * .05).rgb, uEspejo);
        vec3 c = mix(uAgua * (.6 + .4 * n.y), refl, fr) + uLuz * pow(max(dot(r, uSol), 0.), 300.) * 4.;
        gl_FragColor = vec4(${NIEBLA}, 1.);
      }`,
    ],
  };
  function programa([vs, fs]) {
    const p = gl.createProgram();
    [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]].forEach(([tipo, fuente]) => {
      const s = gl.createShader(tipo);
      gl.shaderSource(s, fuente);
      gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
      gl.attachShader(p, s);
    });
    gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
    const u = {};
    for (let i = 0; i < gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS); i++) {
      const nombre = gl.getActiveUniform(p, i).name.replace("[0]", "");
      u[nombre] = gl.getUniformLocation(p, nombre);
    }
    return { p, u };
  }
  // Pone los uniforms que el programa usa: número, vec2, vec3 (o el arreglo de ondas) o matriz
  function usar(prog, valores) {
    gl.useProgram(prog.p);
    for (const nombre in valores) {
      const lugar = prog.u[nombre], v = valores[nombre];
      if (!lugar) continue;
      if (typeof v === "number") gl.uniform1f(lugar, v);
      else if (v.length === 16) gl.uniformMatrix4fv(lugar, false, v);
      else if (v.length === 2) gl.uniform2fv(lugar, v);
      else gl.uniform3fv(lugar, v);
    }
  }
  function bufer(datos) {
    const b = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, b);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(datos), gl.STATIC_DRAW);
    return { b, n: datos.length };
  }
  const ATRIBUTOS = { cielo: [["aPos", 2]], malla: [["aPos", 3], ["aNor", 3], ["aCol", 4]], agua: [["aPos", 3]] };
  function dibujar(prog, buf, tipo) {
    const atributos = ATRIBUTOS[tipo], paso = atributos.reduce((s, a) => s + a[1], 0);
    let desp = 0;
    gl.bindBuffer(gl.ARRAY_BUFFER, buf.b);
    const usados = atributos.map(([nombre, n]) => {
      const lugar = gl.getAttribLocation(prog.p, nombre);
      if (lugar >= 0) {
        gl.enableVertexAttribArray(lugar);
        gl.vertexAttribPointer(lugar, n, gl.FLOAT, false, paso * 4, desp * 4);
      }
      desp += n;
      return lugar;
    });
    gl.drawArrays(gl.TRIANGLES, 0, buf.n / paso);
    usados.forEach((lugar) => lugar >= 0 && gl.disableVertexAttribArray(lugar));
  }

  // El reflejo: la escena vista desde abajo del agua, en una textura a media resolución
  let fbo = null, textura = null, profundidad = null;
  function prepararReflejo(w, h) {
    textura = textura || gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, textura);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
    [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE],
      [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]].forEach(([k, v]) => gl.texParameteri(gl.TEXTURE_2D, k, v));
    if (!espejo) return;
    profundidad = profundidad || gl.createRenderbuffer();
    gl.bindRenderbuffer(gl.RENDERBUFFER, profundidad);
    gl.renderbufferStorage(gl.RENDERBUFFER, gl.DEPTH_COMPONENT16, w, h);
    fbo = fbo || gl.createFramebuffer();
    gl.bindFramebuffer(gl.FRAMEBUFFER, fbo);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, textura, 0);
    gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.RENDERBUFFER, profundidad);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
  }

  // ---------- Luz y cámara de cada capítulo ----------
  // Del amanecer a la noche: cielo, horizonte (y niebla), sol, fuerza del sol, agua honda,
  // azimut del sol desde el norte y su altura (grados), noche (estrellas, ventanas) y niebla
  const LUCES = [
    ["#2B2D5C", "#F2AE7A", "#FFC27A", 1.1, "#1F2C4C", 80, 3, .2, .0024],    // amanecer dorado en Puno
    ["#3C6CA6", "#F3D8BA", "#FFE2B8", 1, "#1C3E62", 86, 13, 0, .0018],      // mañana en los Uros
    ["#2E6BB3", "#CFE0EC", "#FFF0D8", 1, "#174A72", 200, 38, 0, .0015],
    ["#1F5DAE", "#BCD8EE", "#FFFFFF", 1.05, "#103E6C", 160, 62, 0, .0014],  // mediodía, azul andino
    ["#3A62A0", "#F0D2A4", "#FFD8A0", 1, "#1B3E62", 285, 26, 0, .0016],     // tarde
    ["#4A3566", "#E5895C", "#FF9A52", 1.15, "#2A2240", 262, 3, .1, .002],   // atardecer terracota
    ["#2A1B44", "#8C4A60", "#C07A5A", .4, "#191326", 255, -3, .6, .0021],   // crepúsculo ciruela
    ["#0B0918", "#2A1A40", "#B4C4FF", .45, "#07060F", 30, 11, 1, .0017],    // noche: la luna
  ].map(([c, h, s, k, a, az, el, noche, niebla]) => ({ c: color(c), h: color(h), s: color(s).map((x) => x * k), a: color(a), az, el, noche, niebla }));
  function luzEn(s) {
    const p = s / Math.max(capitulos.length - 1, 1) * (LUCES.length - 1), i = Math.min(Math.floor(p), LUCES.length - 2), t = p - i;
    const A = LUCES[i], B = LUCES[i + 1], el = A.el + (B.el - A.el) * t, az = radianes(A.az + (B.az - A.az) * t);
    const h = mezcla(A.h, B.h, t), c = mezcla(A.c, B.c, t), noche = A.noche + (B.noche - A.noche) * t;
    return {
      uCielo: c, uHorizonte: h, uAgua: mezcla(A.a, B.a, t), uNoche: noche, uNiebla: A.niebla + (B.niebla - A.niebla) * t,
      uSol: [Math.sin(az) * Math.cos(radianes(el)), Math.sin(radianes(el)), -Math.cos(az) * Math.cos(radianes(el))],
      uLuz: mezcla(A.s, B.s, t).map((x) => x * limitar((el + 6) / 8)),
      uAmbiente: mezcla(h, c, .5).map((x) => x * (.55 - .2 * noche)),
    };
  }
  // Desde dónde se mira cada comunidad: [dx, alto, dz] desde su lugar. La mirada se corre a la
  // izquierda para dejar la isla a la derecha (el texto va a la izquierda); en el celular, al centro.
  const VISTAS = {
    uros: [-24, 8, 20], "luquina-chico": [-24, 14, 22], taquile: [-16, 18, 64],
    amantani: [-20, 17, 56], ticonata: [30, 6, -4], llachon: [44, 15, 36],
  };
  const camino = [], miradas = [];
  lugares.forEach((slug) => {
    if (slug === "llegada") { camino.push([-4, 6, 14]); miradas.push([95, 8, -24]); return; }
    if (slug === "cierre") { camino.push([150, 60, 120]); miradas.push([270, 10, -160]); return; }
    const [x, z] = LAGO.lugares[slug] || [200, -100], [dx, dy, dz] = VISTAS[slug] || [-30, 12, 30], k = movil ? 1.45 : 1;
    const ojo = [x + dx * k, dy * k, z + dz * k], f = unitario([x - ojo[0], 0, z - ojo[2]]);
    const corre = movil ? 0 : Math.hypot(x - ojo[0], z - ojo[2]) * .3;
    camino.push(ojo);
    miradas.push([x + f[2] * corre, movil ? -dy * .35 : dy * .2, z - f[0] * corre]);
  });
  // Hacia dónde mira la cámara en cada capítulo, como rumbo e inclinación: entre dos capítulos
  // se mezclan esos ángulos (y no los puntos), así la cámara gira por el camino corto y nunca
  // termina mirando el agua de cerca. El rumbo se «desenrolla» para no dar la vuelta entera.
  const rumbos = [];
  camino.forEach((ojo, i) => {
    const v = resta(miradas[i], ojo), rumbo = Math.atan2(v[0], -v[2]), previo = i && rumbos[i - 1][0];
    rumbos.push([i ? previo + Math.atan2(Math.sin(rumbo - previo), Math.cos(rumbo - previo)) : rumbo, Math.atan2(v[1], Math.hypot(v[0], v[2]))]);
  });
  const FOV = radianes(movil ? 62 : 48);
  function camara(ojo, objetivo) {
    const f = unitario(resta(objetivo, ojo)), r = unitario(cruz(f, [0, 1, 0])), u = cruz(r, f);
    const t = Math.tan(FOV / 2), a = lienzo.width / lienzo.height, cerca = .4, lejos = 3000;
    const vista = [r[0], u[0], -f[0], 0, r[1], u[1], -f[1], 0, r[2], u[2], -f[2], 0, -punto(r, ojo), -punto(u, ojo), punto(f, ojo), 1];
    const proyeccion = [1 / (t * a), 0, 0, 0, 0, 1 / t, 0, 0, 0, 0, (lejos + cerca) / (cerca - lejos), -1, 0, 0, 2 * lejos * cerca / (cerca - lejos), 0];
    return { ojo, f, r, u, t, a, vp: multiplicar(proyeccion, vista) };
  }

  // ---------- Ondas en el agua: las del mouse y la estela de la balsa (x, z, momento) ----------
  const ondas = new Float32Array(48).fill(-1e4);
  let nOnda = 0, tiempo = 0, camActual = null, raton = [0, 0], ultimaX = 0, ultimaZ = 0;
  const onda = (x, z) => { ondas.set([x, z, tiempo], nOnda * 3); nOnda = (nOnda + 1) % 16; };
  addEventListener("pointermove", (e) => {
    const marco = lienzo.getBoundingClientRect(), c = camActual;
    raton = [(e.clientX - marco.left) / marco.width * 2 - 1, 1 - (e.clientY - marco.top) / marco.height * 2];
    if (movil || !c) return;
    const dir = unitario([0, 1, 2].map((k) => c.f[k] + raton[0] * c.t * c.a * c.r[k] + raton[1] * c.t * c.u[k]));
    if (dir[1] > -.02) return;
    const k = -c.ojo[1] / dir[1], x = c.ojo[0] + dir[0] * k, z = c.ojo[2] + dir[2] * k;
    if (Math.hypot(x - ultimaX, z - ultimaZ) > 1.8) { onda(x, z); ultimaX = x; ultimaZ = z; }
  }, { passive: true });

  // ---------- Cada cuadro ----------
  let progs, islas, barco, cielo, agua, tops = [], altos = [], centros = [];
  let s = 0, antes = 0, escala = 1, lentos = 0, rx = 0, ry = 0, activo = -1;
  const barca = { p: [12, 0, 8], rumbo: 0, onda: 0 };
  function medir() {
    const dpr = Math.min(devicePixelRatio || 1, movil ? 1.5 : 2), w = lienzo.clientWidth, h = lienzo.clientHeight;
    const k = dpr * escala * Math.min(1, Math.sqrt((movil ? 1.3e6 : 2.6e6) / (w * h * dpr * dpr)));
    lienzo.width = Math.round(w * k);
    lienzo.height = Math.round(h * k);
    prepararReflejo(espejo ? lienzo.width >> 1 : 1, espejo ? lienzo.height >> 1 : 1);
    tops = capitulos.map((c) => c.getBoundingClientRect().top + scrollY);
    altos = capitulos.map((c) => c.offsetHeight);
    centros = tops.map((t, i) => t + (altos[i] - innerHeight) / 2);
  }
  function escena(cam, uniformes, modeloBarco, reflejo) {
    gl.clear(gl.DEPTH_BUFFER_BIT);
    gl.disable(gl.DEPTH_TEST);
    usar(progs.cielo, { ...uniformes, uCam: cam.ojo, uAdelante: cam.f, uDerecha: cam.r, uArriba: cam.u, uTan: [cam.t * cam.a, cam.t] });
    dibujar(progs.cielo, cielo, "cielo");
    gl.enable(gl.DEPTH_TEST);
    usar(progs.malla, { ...uniformes, uCam: cam.ojo, uVista: cam.vp, uModelo: IDENTIDAD, uRecorte: reflejo ? -.05 : -1e4 });
    dibujar(progs.malla, islas, "malla");
    usar(progs.malla, { uModelo: modeloBarco });
    dibujar(progs.malla, barco, "malla");
    if (reflejo) return;
    usar(progs.agua, { ...uniformes, uCam: cam.ojo, uVista: cam.vp, uOndas: ondas, uPantalla: [lienzo.width, lienzo.height], uEspejo: espejo ? 1 : 0 });
    gl.bindTexture(gl.TEXTURE_2D, textura);
    dibujar(progs.agua, agua, "agua");
  }
  function cuadro(ahora) {
    const dt = Math.min((ahora - antes) / 1000 || 0, .1);
    antes = ahora;
    tiempo += dt;
    lentos = dt > 1 / 38 ? lentos + 1 : Math.max(lentos - 1, 0);
    if (lentos > 60 && escala > .5) { escala *= .8; lentos = 0; medir(); }    // no llega a 60 fps: menos píxeles

    // El scroll: el avance de cada capítulo (--q, suavizado) y el destino de la cámara
    const y = scrollY, alto = innerHeight;
    capitulos.forEach((c, i) => {
      const q = limitar((y - tops[i]) / Math.max(altos[i] - alto, 1));
      c.qv = c.qv === undefined ? q : c.qv + (q - c.qv) * suave(dt, 9);
      if (Math.abs(c.qv - (c.qp ?? -1)) > 3e-4) { c.qp = c.qv; c.style.setProperty("--q", c.qv.toFixed(4)); }
    });
    let destino = centros.length - 1;
    for (let i = 0; i < centros.length; i++) {
      if (y < centros[i]) {
        const x = i ? (y - centros[i - 1]) / (centros[i] - centros[i - 1]) : 1;
        destino = i ? i - 1 + x - .85 * Math.sin(6.2832 * x) / 6.2832 : 0;   // lenta en cada capítulo, rápida entre dos
        break;
      }
    }
    s += (destino - s) * suave(dt, 2.6);
    indice.forEach((a, k) => a.style.setProperty("--p", limitar(s - k - .5).toFixed(3)));
    const ahoraActivo = Math.round(s) - 1;
    if (ahoraActivo !== activo) {
      activo = ahoraActivo;
      indice.forEach((a, k) => (k === activo ? a.setAttribute("aria-current", "step") : a.removeAttribute("aria-current")));
    }

    // La cámara en su curva, con el mouse corriéndola un poco y un leve vaivén
    let ojo = curva(camino, s);
    const [haciaDonde, inclinacion] = curva(rumbos, s);
    const mira = suma(ojo, [Math.sin(haciaDonde) * Math.cos(inclinacion), Math.sin(inclinacion), -Math.cos(haciaDonde) * Math.cos(inclinacion)], 60);
    if (!movil) { rx += (raton[0] - rx) * suave(dt, 2); ry += (raton[1] - ry) * suave(dt, 2); }
    const derecha = unitario(cruz(resta(mira, ojo), [0, 1, 0]));
    ojo = suma(suma(ojo, derecha, rx * 2.2), [0, 1, 0], ry * 1.2 + Math.sin(tiempo * .5) * .25);
    const cam = camActual = camara(ojo, mira);

    // La balsa va delante de la cámara; gira hacia donde avanza y se mece con las olas
    const fh = unitario([cam.f[0], 0, cam.f[2]]), lejos = 19 + ojo[1] * 1.3, lado = movil ? 0 : 7;
    const meta = [ojo[0] + fh[0] * lejos - fh[2] * lado, 0, ojo[2] + fh[2] * lejos + fh[0] * lado];
    const mov = resta(meta, barca.p), avance = Math.hypot(mov[0], mov[2]);
    barca.p = suma(barca.p, mov, suave(dt, 1.6));
    const rumbo = avance > 1.2 ? Math.atan2(-mov[2], mov[0]) : Math.atan2(-fh[2], fh[0]) + 1.15;
    const giro = Math.atan2(Math.sin(rumbo - barca.rumbo), Math.cos(rumbo - barca.rumbo));
    barca.rumbo += giro * suave(dt, 2);
    const modeloBarco = multiplicar(multiplicar(traslado(barca.p[0], Math.sin(tiempo * 1.3) * .12 - .05, barca.p[2]), rotY(barca.rumbo)),
      rotX(Math.sin(tiempo * 1.1) * .05 + limitar(giro * .15, -.2, .2)));
    if (tiempo - barca.onda > (avance > 1.2 ? .25 : 1.5)) {
      barca.onda = tiempo;
      onda(barca.p[0] - Math.cos(barca.rumbo) * 3, barca.p[2] + Math.sin(barca.rumbo) * 3);
    }

    // Dibujar: primero el reflejo (desde abajo del agua) y después la escena
    const uniformes = { ...luzEn(s), uTiempo: tiempo };
    if (espejo) {
      gl.bindFramebuffer(gl.FRAMEBUFFER, fbo);
      gl.viewport(0, 0, lienzo.width >> 1, lienzo.height >> 1);
      escena(camara([ojo[0], -ojo[1], ojo[2]], [mira[0], -mira[1], mira[2]]), uniformes, modeloBarco, true);
      gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    }
    gl.viewport(0, 0, lienzo.width, lienzo.height);
    escena(cam, uniformes, modeloBarco, false);
  }

  // Solo se dibuja con la pestaña visible y el recorrido en pantalla
  let pedido = 0, visible = !d.hidden, enVista = true, listo = false;
  function bucle(ahora) { cuadro(ahora); pedido = requestAnimationFrame(bucle); }
  const seguir = () => { if (!pedido && visible && enVista && listo) { antes = performance.now(); pedido = requestAnimationFrame(bucle); } };
  const parar = () => { cancelAnimationFrame(pedido); pedido = 0; };
  d.addEventListener("visibilitychange", () => { visible = !d.hidden; if (visible) seguir(); else parar(); });
  new IntersectionObserver(([e]) => { enVista = e.isIntersecting; if (enVista) seguir(); else parar(); }).observe(raiz);
  addEventListener("resize", () => listo && medir());
  lienzo.addEventListener("webglcontextlost", (e) => { e.preventDefault(); parar(); raiz.classList.remove("travesia--vivo"); });

  // Los nombres, letra por letra (el nombre entero queda en aria-label para los lectores)
  function partirNombres() {
    raiz.querySelectorAll(".capitulo__nombre").forEach((h) => {
      const texto = h.textContent.trim();
      let n = 0;
      h.setAttribute("aria-label", texto);
      h.replaceChildren(...texto.split(/\s+/).flatMap((p, i) => {
        const palabra = d.createElement("span");
        palabra.className = "palabra";
        palabra.setAttribute("aria-hidden", "true");
        for (const letra of p) {
          const l = d.createElement("span");
          l.className = "letra";
          l.textContent = letra;
          l.style.setProperty("--n", n++);
          palabra.append(l);
        }
        return i ? [" ", palabra] : [palabra];
      }));
    });
  }

  // ---------- Preparar, con una barra que avanza con lo que de verdad se arma ----------
  const barra = raiz.querySelector(".travesia__barra"), cifra = raiz.querySelector(".travesia__cifra");
  const pasos = [
    () => { progs = { cielo: programa(SHADERS.cielo), malla: programa(SHADERS.malla), agua: programa(SHADERS.agua) }; },
    relieve,
    () => { cordillera(); puno(); },
    () => {
      const L = LAGO.lugares;
      if (L.uros) uros(L.uros);
      if (L["luquina-chico"]) { pueblo(L["luquina-chico"], 14, 10); capilla(L["luquina-chico"]); }
      if (L.llachon) pueblo(L.llachon, 18, 22);
    },
    () => {
      const I = LAGO.islas;
      if (I.amantani) amantani(I.amantani);
      if (I.taquile) taquile(I.taquile);
      if (I.ticonata) ticonata(I.ticonata);
    },
    () => {
      islas = bufer(V);
      V = [];
      protagonista();
      barco = bufer(V);
      V = [];
      cielo = bufer([-1, -1, 1, -1, 1, 1, -1, -1, 1, 1, -1, 1]);
      agua = bufer([-2600, 0, -2600, 2600, 0, -2600, 2600, 0, 2600, -2600, 0, -2600, 2600, 0, 2600, -2600, 0, 2600]);
    },
    async () => {               // la foto del primer capítulo, para que no aparezca vacía
      const foto = !movil && capitulos[1] && capitulos[1].querySelector("img");
      if (foto) {
        foto.loading = "eager";
        await Promise.race([foto.decode().catch(() => {}), new Promise((r) => setTimeout(r, 2500))]);   // sin esperar de más
      }
    },
  ];
  (async () => {
    raiz.classList.add("travesia--vivo", "travesia--cargando");
    partirNombres();
    for (let i = 0; i < pasos.length; i++) {
      await pasos[i]();
      barra.style.setProperty("--carga", (i + 1) / pasos.length);
      cifra.textContent = `${Math.round((i + 1) / pasos.length * 100)} %`;
      await new Promise((r) => setTimeout(r, 20));
    }
    medir();
    listo = true;
    seguir();
    raiz.classList.add("travesia--listo");
    setTimeout(() => raiz.classList.remove("travesia--cargando"), 800);
  })().catch((error) => {
    console.warn("Navega el lago: sin 3D,", error);
    raiz.classList.remove("travesia--vivo", "travesia--cargando");
  });
})();
