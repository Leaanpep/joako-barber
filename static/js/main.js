/* ==========================================================
   CÓDIGO PRINCIPAL DE LA PÁGINA
   Los datos (servicios, horario, WhatsApp) llegan desde app.py
   en la variable CONFIG, que se crea en templates/index.html
   ========================================================== */
// Datos que vienen desde app.py (Python)
const CONFIG = JSON.parse(document.getElementById("datos").dataset.config);

(function () {
  const html = document.documentElement;
  html.classList.add("js");
  const reducido = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const mouseFino = matchMedia("(hover: hover) and (pointer: fine)").matches;
  const $ = (s, c = document) => c.querySelector(s);
  const $$ = (s, c = document) => [...c.querySelectorAll(s)];
  const limitar = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
  const wsp = (t) => "https://wa.me/" + CONFIG.whatsapp + "?text=" + encodeURIComponent(t);
  const esCelular = () => innerWidth <= 760;
  // En celulares (pantalla táctil) se apagan los efectos pesados para que el scroll vaya fluido
  const liviano = () => !mouseFino || esCelular();

  /* ---------- Letras separadas para animarlas ---------- */
  $$(".dividir").forEach(el => {
    el.innerHTML = [...el.textContent].map((l, i) => `<span class="letra" style="--i:${i}">${l}</span>`).join("");
  });

  /* ---------- Posición de cada curso en la pila ---------- */
  $$(".curso").forEach((c, i) => c.style.setProperty("--i", i));

  /* ---------- Textos que llenan los links de WhatsApp ---------- */
  $("#wspFlotante").href = wsp("Hola Joaquín, quiero agendar una hora 💈");
  $("#linkWsp").href = wsp("Hola Joaquín, tengo una consulta");
  $$("[data-curso]").forEach(a => a.href = wsp("Hola Joaquín, quiero info del curso " + a.dataset.curso));

  /* ---------- La carta ---------- */
  const categorias = [...new Set(CONFIG.servicios.map(s => s.categoria))];
  let n = 0;
  $("#listaCarta").innerHTML = categorias.map(cat => `
    <div class="grupo-titulo sube">${cat}</div>
    ${CONFIG.servicios.map((s, i) => s.categoria !== cat ? "" : `
      <a href="#agenda" class="fila sube" data-servicio="${i}" data-nombre="Agenda" data-foto="${s.foto || ""}">
        <span class="fila-num">${String(++n).padStart(2, "0")}</span>
        <span class="fila-nombre">${s.nombre}</span>
        <span class="fila-detalle">${s.detalle}</span>
        <span class="fila-precio">${s.precio}<small>Agendar →</small></span>
      </a>`).join("")}`).join("");

  /* ---------- Horas con AM y PM: '13:00' -> '1:00 PM' ---------- */
  function ampm(h) {
    const [a, b] = h.split(":").map(Number);
    return (a % 12 || 12) + ":" + String(b).padStart(2, "0") + (a < 12 ? " AM" : " PM");
  }

  // Última hora que se puede reservar: cierre 23:00 con horas de 60 min -> '22:00'
  function ultimaHora(cierre) {
    const [a, b] = cierre.split(":").map(Number);
    const m = a * 60 + b - CONFIG.intervaloMinutos;
    return String(Math.floor(m / 60)).padStart(2, "0") + ":" + String(m % 60).padStart(2, "0");
  }

  /* ---------- Horario ---------- */
  const NOMBRES = ["domingo", "lunes", "martes", "miercoles", "jueves", "viernes", "sabado"];
  const BONITO = ["Domingo", "Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado"];
  const CORTO = ["Dom", "Lun", "Mar", "Mié", "Jue", "Vie", "Sáb"];
  const MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"];
  const hoy = new Date();
  $("#listaHorario").innerHTML = [1, 2, 3, 4, 5, 6, 0].map(d => {
    const h = CONFIG.horario[NOMBRES[d]];
    return `<li class="${d === hoy.getDay() ? "hoy" : ""}"><span>${BONITO[d]}</span><span>${h ? ampm(h[0]) + " – " + ampm(ultimaHora(h[1])) : "Cerrado"}</span></li>`;
  }).join("");
  $("#tFecha").textContent = hoy.toLocaleDateString("es-CL");
  // horario de hoy en el menú del celular
  const horarioHoy = CONFIG.horario[NOMBRES[hoy.getDay()]];
  $("#menuHorario").textContent = horarioHoy ? ampm(horarioHoy[0]) + " – " + ampm(ultimaHora(horarioHoy[1])) : "Cerrado";

  /* ---------- Scroll suave ---------- */
  let lenis = null;
  if (window.Lenis && !reducido) {
    lenis = new Lenis({ duration: 1.25, easing: t => Math.min(1, 1.001 - Math.pow(2, -10 * t)), smoothWheel: true });
  }
  const posicionDe = (el) => el.getBoundingClientRect().top + scrollY;
  const saltarA = (y) => {
    if (lenis) lenis.scrollTo(y, { immediate: true, force: true });
    else window.scrollTo({ top: y, behavior: "instant" });
  };
  const deslizarA = (y) => {
    if (lenis) lenis.scrollTo(y, { duration: 1.2 });
    else window.scrollTo({ top: y, behavior: reducido ? "instant" : "smooth" });
  };

  /* ---------- Salto DIRECTO a cada sección, con cortina ---------- */
  const cortina = $("#cortina"), cortinaTexto = $("#cortinaTexto");
  let saltando = false;
  const irASeccion = (destino, nombre) => {
    document.body.classList.remove("menu-abierto");
    $("#botonMenu").textContent = "Menú";
    if (lenis) lenis.start();
    if (reducido) { saltarA(posicionDe(destino)); return; }
    if (saltando) return;
    saltando = true;
    cortinaTexto.textContent = nombre || "";
    cortina.classList.add("cubre");
    setTimeout(() => {
      saltarA(posicionDe(destino));
      barra.classList.remove("escondida");
      cortina.classList.add("sale");
      setTimeout(() => {
        cortina.style.transition = "none";
        cortina.classList.remove("cubre", "sale");
        void cortina.offsetHeight;
        cortina.style.transition = "";
        saltando = false;
      }, 700);
    }, 650);
  };
  document.addEventListener("click", e => {
    const a = e.target.closest('a[href^="#"]');
    if (!a) return;
    const destino = $(a.getAttribute("href"));
    if (!destino) return;
    e.preventDefault();
    if (a.dataset.servicio !== undefined) elegirServicio(+a.dataset.servicio, false);
    irASeccion(destino, a.dataset.nombre || a.textContent.trim());
  });

  /* ---------- Barra: se esconde al bajar, marca la sección actual ---------- */
  const barra = $("#barra");
  $("#botonMenu").addEventListener("click", () => {
    const abierto = document.body.classList.toggle("menu-abierto");
    if (abierto) barra.classList.remove("escondida");   // la barra siempre visible con el menú abierto
    $("#botonMenu").textContent = abierto ? "Cerrar" : "Menú";
    if (lenis) abierto ? lenis.stop() : lenis.start();
  });
  const linksBarra = $$(".barra-links a");
  const obsSeccion = new IntersectionObserver(entradas => {
    entradas.forEach(en => {
      if (!en.isIntersecting) return;
      linksBarra.forEach(l => l.classList.toggle("actual", l.getAttribute("href") === "#" + en.target.id));
    });
  }, { rootMargin: "-45% 0px -50% 0px" });
  $$("section[id]").forEach(s => obsSeccion.observe(s));

  /* ---------- Apariciones al hacer scroll ---------- */
  const obs = new IntersectionObserver(entradas => {
    entradas.forEach(en => {
      if (!en.isIntersecting) return;
      en.target.classList.add("visible");
      obs.unobserve(en.target);
    });
  }, { threshold: 0.1, rootMargin: "0px 0px -30px 0px" });
  $$(".sube, .destapa, .pie-gigante").forEach(el => obs.observe(el));
  const marcarCargado = () => html.classList.add("cargado");
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => { ajustarTitulos(); marcarCargado(); });
  addEventListener("load", () => { ajustarTitulos(); medirGaleria(); marcarCargado(); });
  setTimeout(marcarCargado, 1500);

  /* ---------- Títulos gigantes que llenan todo el ancho ---------- */
  function ajustarTitulos() {
    $$(".hero-titulo, .pie-gigante h2").forEach(t => {
      t.style.fontSize = "100px";
      const ancho = t.parentElement.clientWidth;
      const rango = document.createRange(); rango.selectNodeContents(t);
      const texto = rango.getBoundingClientRect().width;
      if (texto > 0) t.style.fontSize = Math.floor(100 * ancho / texto * 0.98) + "px";
    });
  }
  ajustarTitulos();

  /* ---------- Texto "Sobre mí" que se ilumina palabra por palabra ---------- */
  const declaracion = $("#declaracion");
  declaracion.innerHTML = declaracion.innerHTML.replace(/(<em>.*?<\/em>|[^\s<]+)/g, m => `<span class="palabra">${m}</span>`);
  const palabras = $$(".palabra", declaracion);
  const opacidades = [];

  /* ---------- Galería horizontal ---------- */
  const trabajos = $("#trabajos"), pista = $("#pista");
  const obras = $$(".obra", pista);
  $("#contadorTotal").textContent = String(obras.length).padStart(2, "0");
  let distancia = 0;
  function medirGaleria() {
    if (esCelular()) { trabajos.style.height = ""; pista.style.transform = ""; return; }
    distancia = Math.max(0, pista.scrollWidth - innerWidth);
    trabajos.style.height = (distancia + innerHeight) + "px";
    if (lenis && lenis.resize) lenis.resize();
  }
  medirGaleria();
  addEventListener("resize", () => { ajustarTitulos(); medirGaleria(); });

  /* ---------- Cursor y vista previa de la carta ---------- */
  const cursor = $("#cursor"), cursorTexto = $("span", cursor);
  const previa = $("#vistaPrevia"), previaImg = $("img", previa);
  const mouse = { x: innerWidth / 2, y: innerHeight / 2 }, cur = { ...mouse }, prev = { ...mouse };
  addEventListener("mousemove", e => { mouse.x = e.clientX; mouse.y = e.clientY; });
  if (mouseFino) {
    document.addEventListener("mouseover", e => {
      const t = e.target.closest("[data-cursor]");
      cursor.classList.toggle("grande", !!t);
      cursorTexto.textContent = t ? t.dataset.cursor : "";
      const fila = e.target.closest(".fila");
      if (fila && fila.dataset.foto) { previaImg.src = fila.dataset.foto; previa.classList.add("ver"); }
      else previa.classList.remove("ver");
    });
  }

  /* ---------- Cinta que reacciona a la velocidad del scroll ---------- */
  const cinta = $("#cintaPista");
  let cintaX = 0, ultimoY = scrollY, velocidad = 0;

  /* ---------- Bucle de animación (todo lo fluido pasa aquí) ---------- */
  const parallax = $$("[data-parallax]");
  const cursos = $$(".curso");
  function bucle(t) {
    if (lenis) lenis.raf(t);
    const y = scrollY, vh = innerHeight;
    const delta = y - ultimoY;
    velocidad += (delta - velocidad) * 0.1;

    // barra se esconde al bajar y aparece al subir
    if (!saltando && !document.body.classList.contains("menu-abierto")) {
      if (delta > 4 && y > 300) barra.classList.add("escondida");
      else if (delta < -4) barra.classList.remove("escondida");
    }
    ultimoY = y;

    if (!reducido) {
      // cinta
      cintaX -= 0.6 + Math.abs(velocidad) * 0.25;
      const mitad = cinta.scrollWidth / 2;
      if (-cintaX >= mitad) cintaX += mitad;
      cinta.style.transform = liviano()
        ? `translate3d(${cintaX.toFixed(1)}px,0,0)`
        : `translate3d(${cintaX}px,0,0) skewX(${limitar(-velocidad * 0.3, -12, 12)}deg)`;

      // parallax de las fotos de portada
      // (se usa "translate" y no "transform": así no choca con la animación de entrada,
      //  que tiene una transición lenta en "transform" y hacía que la foto se moviera atrasada)
      if (!liviano()) parallax.forEach(img => {
        const r = img.parentElement.getBoundingClientRect();
        if (r.bottom < 0 || r.top > vh) return;
        const max = r.height * 0.1;   // la foto es 20% más alta que su marco: se mueve hasta 10% arriba o abajo
        const mover = limitar(-(r.top + r.height / 2 - vh / 2) * parseFloat(img.dataset.parallax), -max, max);
        img.style.translate = `0 ${mover.toFixed(1)}px`;
      });

      // cursor (solo con mouse; en celular no existe)
      if (mouseFino) {
        cur.x += (mouse.x - cur.x) * 0.18; cur.y += (mouse.y - cur.y) * 0.18;
        cursor.style.transform = `translate3d(${cur.x}px, ${cur.y}px, 0)`;
        const dx = mouse.x - prev.x;
        prev.x += dx * 0.1; prev.y += (mouse.y - prev.y) * 0.1;
        previa.style.transform = `translate3d(${prev.x - 120}px, ${prev.y - 155}px, 0) rotate(${limitar(dx * 0.08, -12, 12)}deg)`;
      }
    }

    // "sobre mí" palabra por palabra
    const rd = declaracion.getBoundingClientRect();
    if (rd.top < vh && rd.bottom > 0) {
      const p = limitar((vh * 0.85 - rd.top) / (rd.height + vh * 0.25));
      const encendidas = p * palabras.length * 1.15;
      palabras.forEach((w, i) => {
        const o = Math.round(limitar(encendidas - i, 0.14, 1) * 50) / 50;   // solo se toca si cambió
        if (opacidades[i] !== o) { opacidades[i] = o; w.style.opacity = o; }
      });
    }

    // galería horizontal
    if (!esCelular()) {
      const rt = trabajos.getBoundingClientRect();
      const p = limitar(-rt.top / Math.max(1, rt.height - vh));
      pista.style.transform = `translate3d(${-p * distancia}px,0,0)`;
      $("#progresoBarra").style.transform = `scaleX(${p})`;
      $("#contadorNum").textContent = String(Math.min(obras.length, Math.round(p * (obras.length - 1)) + 1)).padStart(2, "0");
    }

    // cursos que se apilan
    cursos.forEach((c, i) => {
      const sig = cursos[i + 1];
      if (!sig) return;
      const r = c.getBoundingClientRect(), rs = sig.getBoundingClientRect();
      const cubierto = limitar((r.bottom - rs.top) / r.height);
      c.style.transform = `scale(${1 - cubierto * 0.06})`;
      c.style.filter = `brightness(${1 - cubierto * 0.35})`;
    });

    requestAnimationFrame(bucle);
  }
  requestAnimationFrame(bucle);

  /* ---------- Visor de fotos ---------- */
  const fotos = obras.map(o => $("img", o));
  const visor = $("#visor"), visorImg = $("img", visor);
  let actual = 0;
  const mostrar = i => { actual = (i + fotos.length) % fotos.length; visorImg.src = fotos[actual].src; visorImg.alt = fotos[actual].alt; };
  const cerrar = () => { visor.classList.remove("abierto"); if (lenis) lenis.start(); };
  obras.forEach((o, i) => o.addEventListener("click", () => { mostrar(i); visor.classList.add("abierto"); if (lenis) lenis.stop(); }));
  $(".v-cerrar").addEventListener("click", cerrar);
  $(".v-ant").addEventListener("click", () => mostrar(actual - 1));
  $(".v-sig").addEventListener("click", () => mostrar(actual + 1));
  visor.addEventListener("click", e => { if (e.target === visor) cerrar(); });
  addEventListener("keydown", e => {
    if (!visor.classList.contains("abierto")) return;
    if (e.key === "Escape") cerrar();
    if (e.key === "ArrowLeft") mostrar(actual - 1);
    if (e.key === "ArrowRight") mostrar(actual + 1);
  });

  /* ---------- Preguntas frecuentes ---------- */
  $$(".pregunta button").forEach(b => b.addEventListener("click", () => b.parentElement.classList.toggle("abierta")));

  /* ---------- Agenda con ticket (las reservas se guardan en el servidor) ---------- */
  const estado = { servicios: [], fecha: null, hora: null, reservada: false };   // servicios: puede elegir varios
  let ocupadas = {};          // horas ya reservadas por otras personas: { "2026-11-02": ["10:00", ...] }
  let enviando = false;
  const aMin = h => { const [a, b] = h.split(":").map(Number); return a * 60 + b; };
  const aHora = m => String(Math.floor(m / 60)).padStart(2, "0") + ":" + String(m % 60).padStart(2, "0");
  const clave = d => d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0");
  const fechaLarga = d => BONITO[d.getDay()] + " " + d.getDate() + " de " + MESES[d.getMonth()];
  const bloque = n => $(`[data-bloque="${n}"]`);
  const abrir = n => bloque(n).classList.remove("bloqueado");
  const irABloque = n => { const b = bloque(n), r = b.getBoundingClientRect(); if (r.top > innerHeight * .6 || r.top < 80) deslizarA(posicionDe(b) - 140); };
  const btnTicket = $("#tEnviar"), aviso = $("#tAviso");
  const elegidos = () => estado.servicios.map(i => CONFIG.servicios[i]);

  // Suma los precios: "$8.000" + "$2.000" = "$10.000" (rangos y "Consultar" también)
  const peso = n => "$" + n.toLocaleString("es-CL");
  function total() {
    let min = 0, max = 0, consultar = false;
    elegidos().forEach(s => {
      const nums = (s.precio.match(/\$[\d.]+/g) || []).map(x => +x.replace(/\D/g, ""));
      if (!nums.length) { consultar = true; return; }
      min += Math.min(...nums); max += Math.max(...nums);
    });
    if (!max) return consultar ? "Consultar" : "—";
    return (min === max ? peso(min) : peso(min) + " – " + peso(max)) + (consultar ? " <small>+ consultar</small>" : "");
  }

  // Pide al servidor las horas que ya están reservadas
  const cargarOcupadas = () => fetch(CONFIG.api.ocupadas, { cache: "no-store" })
    .then(r => r.ok ? r.json() : {})
    .then(d => { ocupadas = d || {}; })
    .catch(() => {});
  const estaOcupada = (d, h) => (ocupadas[clave(d)] || []).includes(h);

  const horasDelDia = d => {
    const h = CONFIG.horario[NOMBRES[d.getDay()]];
    if (!h) return [];
    const lista = [], ahora = new Date(), esHoy = clave(d) === clave(ahora);
    const minimo = ahora.getHours() * 60 + ahora.getMinutes() + 30;
    // horas que el dueño cerró ese día (ej: de 10:00 a 13:00)
    const rangos = ((CONFIG.horasCerradas || {})[clave(d)] || []).map(([a, b]) => [aMin(a), aMin(b)]);
    for (let m = aMin(h[0]); m + CONFIG.intervaloMinutos <= aMin(h[1]); m += CONFIG.intervaloMinutos) {
      const choca = rangos.some(([desde, hasta]) => m < hasta && m + CONFIG.intervaloMinutos > desde);
      if ((!esHoy || m >= minimo) && !choca) lista.push(aHora(m));
    }
    return lista;
  };
  // Cuántas horas seguidas ocupa lo elegido (color = 4). Si no hay nada elegido, 1.
  const duracionElegida = () => Math.max(1, ...elegidos().map(s => Number(s.duracion) || 1));
  // Las horas seguidas que necesitaría una reserva que empieza en "h": ['10:00','11:00',...]
  const horasDesde = (h, dur) => {
    const r = []; let m = aMin(h);
    for (let k = 0; k < dur; k++) { r.push(aHora(m)); m += CONFIG.intervaloMinutos; }
    return r;
  };
  // ¿Cabe un servicio de "dur" horas empezando en "h"? Todas sus horas deben estar
  // abiertas ese día y ninguna reservada.
  const cabe = (d, h, dur) => {
    const abiertas = new Set(horasDelDia(d));
    return horasDesde(h, dur).every(x => abiertas.has(x) && !estaOcupada(d, x));
  };
  // Horas en las que SÍ se puede empezar a reservar, según lo que eligió el cliente.
  const horasLibres = d => horasDelDia(d).filter(h => cabe(d, h, duracionElegida()));

  const lineaTicket = (id, valor, html) => {
    const l = $(id), s = l.lastElementChild;
    if (s.dataset.valor === valor) return;
    s.dataset.valor = valor;
    if (html) s.innerHTML = html; else s.textContent = valor;
    l.classList.remove("flash"); void l.offsetWidth; l.classList.add("flash");
  };
  const faltantes = () => {
    const f = [];
    if (!estado.servicios.length) f.push("servicio");
    if (!estado.fecha) f.push("día");
    if (!estado.hora) f.push("hora");
    if ($("#fNombre").value.trim().length < 2) f.push("nombre");
    if ($("#fFono").value.replace(/\D/g, "").length < 8) f.push("teléfono");
    return f;
  };
  const avisar = (texto, esError) => { aviso.textContent = texto; aviso.classList.toggle("ticket-bloqueado", !!esError); };
  const actualizarTicket = () => {
    if (estado.reservada) return;
    const nombres = elegidos().map(s => s.nombre);
    lineaTicket("#tlServicio", nombres.join(" + ") || "—", nombres.length ? nombres.map(n => `<span>${n}</span>`).join(" + ") : "");
    lineaTicket("#tlDia", estado.fecha ? fechaLarga(estado.fecha) : "—");
    const dur = duracionElegida();
    let horaTxt = "—";
    if (estado.hora) {
      horaTxt = ampm(estado.hora);
      if (dur > 1) horaTxt += " a " + ampm(aHora(aMin(estado.hora) + dur * CONFIG.intervaloMinutos));
    }
    lineaTicket("#tlHora", horaTxt);
    lineaTicket("#tlCliente", $("#fNombre").value.trim() || "—");
    $("#tTotal").innerHTML = total();
    const f = faltantes();
    btnTicket.classList.toggle("desactivado", f.length > 0);
    avisar(f.length ? "Falta: " + f.join(", ") + "." : "Todo listo. Toca el botón para reservar.");
  };

  $("#qServicios").innerHTML = CONFIG.servicios.map((s, i) => `<button class="chip" data-i="${i}">${s.nombre}<small>${s.precio}${Number(s.duracion) > 1 ? " · " + s.duracion + " h" : ""}</small></button>`).join("");
  $("#qServicios").insertAdjacentHTML("beforebegin", `<p class="puedes-varios">Puedes elegir más de uno.</p>`);
  // Al tocar un servicio se marca o se desmarca. Desde "La carta" solo se agrega.
  function elegirServicio(i, desplazar = true) {
    if (estado.reservada) return;
    const desdeCarta = !desplazar;
    const ya = estado.servicios.includes(i);
    if (ya && !desdeCarta) estado.servicios = estado.servicios.filter(x => x !== i);
    else if (!ya) estado.servicios = [...estado.servicios, i].sort((a, b) => a - b);
    $$("#qServicios .chip").forEach(c => c.classList.toggle("elegido", estado.servicios.includes(+c.dataset.i)));
    const primeraVez = bloque(2).classList.contains("bloqueado");
    abrir(2);
    pintarDias();                         // la duración pudo cambiar (color = 4h): repinta los días
    if (estado.fecha) pintarHoras();      // y las horas del día elegido
    actualizarTicket();
    if (desplazar && primeraVez) irABloque(2);
    if (primeraVez) cargarOcupadas().then(() => { pintarDias(); if (estado.fecha) pintarHoras(); });
  }
  $$("#qServicios .chip").forEach(c => c.addEventListener("click", () => elegirServicio(+c.dataset.i)));

  function pintarDias() {
    const caja = $("#qDias"); caja.innerHTML = "";
    const base = new Date(); base.setHours(0, 0, 0, 0);
    for (let i = 0; i < CONFIG.diasParaAgendar; i++) {
      const d = new Date(base); d.setDate(base.getDate() + i);
      const cerrado = !CONFIG.horario[NOMBRES[d.getDay()]] || CONFIG.diasBloqueados.includes(clave(d)) || !horasLibres(d).length;
      const b = document.createElement("button");
      b.className = "dia" + (estado.fecha && clave(estado.fecha) === clave(d) ? " elegido" : "");
      b.disabled = cerrado;
      b.innerHTML = `<small>${i === 0 ? "Hoy" : CORTO[d.getDay()]}</small><b>${d.getDate()}</b><small>${MESES[d.getMonth()].slice(0, 3)}</small>`;
      b.addEventListener("click", () => {
        if (estado.reservada) return;
        estado.fecha = d; estado.hora = null;
        $$(".dia", caja).forEach(x => x.classList.remove("elegido")); b.classList.add("elegido");
        abrir(3); pintarHoras(); actualizarTicket(); irABloque(3);
        cargarOcupadas().then(() => pintarHoras());
      });
      caja.appendChild(b);
    }
  }
  // Al tocar una hora se marcan solas las que siguen hasta completar lo que dura el servicio.
  // Ej: Global o Visos (4 horas): toca 10 AM y quedan marcadas 10, 11, 12 y 1.
  // En los servicios de 1 hora se marca solo la que se toca.
  $("#qHoras").insertAdjacentHTML("beforebegin", `<p class="puedes-varios" id="qHorasAviso" aria-live="polite" hidden></p>`);

  function tocarHora(h) {
    if (estado.reservada || !cabe(estado.fecha, h, duracionElegida())) return;
    estado.hora = h;                      // la hora en que empieza
    pintarHoras();
    const boton = $(`#qHoras [data-hora="${h}"]`);
    if (boton) boton.focus({ preventScroll: true });
    abrir(4); actualizarTicket();
    if (duracionElegida() > 1) {          // deja ver un momento las horas que se marcaron
      setTimeout(() => { if (estado.hora === h) irABloque(4); }, 1400);
    } else {
      irABloque(4);
      setTimeout(() => $("#fNombre").focus({ preventScroll: true }), 900);
    }
  }

  function pintarHoras() {
    if (!estado.fecha) return;
    const caja = $("#qHoras"), guia = $("#qHorasAviso"), horas = horasDelDia(estado.fecha), dur = duracionElegida();
    // si la hora elegida ya no cabe (la tomó otra persona o cambió la duración), se quita
    if (estado.hora && !cabe(estado.fecha, estado.hora, dur)) { estado.hora = null; actualizarTicket(); }
    if (!estado.hora) bloque(4).classList.add("bloqueado");
    const marcadas = estado.hora ? horasDesde(estado.hora, dur) : [];
    const hayInicios = horas.some(h => cabe(estado.fecha, h, dur));
    guia.hidden = dur === 1 || !hayInicios;
    guia.textContent = estado.hora
      ? `Quedaron marcadas las ${dur} horas. Para cambiarlas, toca otra hora.`
      : `Este servicio dura ${dur} horas. Toca la hora en que quieres empezar y se marcan las ${dur}.`;
    caja.innerHTML = hayInicios ? ""
      : `<p class="vacio">No quedan ${dur > 1 ? dur + " horas seguidas" : "horas"} este día. Elige otro.</p>`;
    if (!hayInicios) return;
    horas.forEach(h => {
      const b = document.createElement("button"), marcada = marcadas.includes(h);
      b.dataset.hora = h;
      if (marcada || cabe(estado.fecha, h, dur)) {
        b.className = "chip" + (marcada ? " elegido" : "");
        b.setAttribute("aria-pressed", marcada);
        b.textContent = ampm(h);
        b.addEventListener("click", () => tocarHora(h));
      } else {
        // reservada, o libre pero sin las horas seguidas que necesita el servicio
        b.className = "chip ocupada"; b.disabled = true;
        b.innerHTML = `${ampm(h)}<small>${estaOcupada(estado.fecha, h) ? "Reservada" : "No alcanza"}</small>`;
      }
      caja.appendChild(b);
    });
  }
  ["#fNombre", "#fFono", "#fNota"].forEach(s => $(s).addEventListener("input", actualizarTicket));

  // Botón del ticket: guarda la reserva en el servidor
  btnTicket.textContent = "Reservar hora →";
  btnTicket.removeAttribute("href");
  btnTicket.addEventListener("click", async e => {
    e.preventDefault();
    if (estado.reservada) return;            // ya reservó: no hace nada más
    const f = faltantes();
    if (f.length) { avisar("Falta: " + f.join(", ") + "."); return; }
    if (enviando) return;
    enviando = true;
    btnTicket.classList.add("desactivado");
    avisar("Reservando...");
    try {
      const r = await fetch(CONFIG.api.reservar, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          servicios: estado.servicios.map(i => CONFIG.servicios[i].id),
          fecha: clave(estado.fecha), hora: estado.hora,
          nombre: $("#fNombre").value.trim(), telefono: $("#fFono").value.trim(), nota: $("#fNota").value.trim()
        })
      });
      const d = await r.json().catch(() => ({}));
      if (r.ok && d.ok) {
        reservaLista();
      } else {
        if (r.status === 409) { await cargarOcupadas(); pintarDias(); pintarHoras(); }
        actualizarTicket();
        avisar(d.mensaje || "No se pudo reservar. Intenta de nuevo.", true);
      }
    } catch (err) {
      btnTicket.classList.remove("desactivado");
      avisar("No se pudo conectar. Revisa tu internet e intenta de nuevo.", true);
    }
    enviando = false;
  });

  function reservaLista() {
    estado.reservada = true;
    btnTicket.removeAttribute("href");
    btnTicket.classList.remove("desactivado");
    btnTicket.classList.add("listo");
    btnTicket.textContent = "Hora reservada ✓";
    avisar("¡Listo! Tu hora quedó reservada. Te esperamos.");
    [1, 2, 3, 4].forEach(n => bloque(n).classList.add("bloqueado"));
    cargarOcupadas();
  }

  $("#tOtra").addEventListener("click", () => {
    estado.servicios = []; estado.fecha = estado.hora = null;
    estado.reservada = false;
    btnTicket.removeAttribute("href");
    btnTicket.classList.remove("listo");
    btnTicket.textContent = "Reservar hora →";
    $$("#qServicios .chip").forEach(c => c.classList.remove("elegido"));
    $("#qDias").innerHTML = ""; $("#qHoras").innerHTML = ""; $("#qHorasAviso").hidden = true;
    ["#fNombre", "#fFono", "#fNota"].forEach(s => $(s).value = "");
    bloque(1).classList.remove("bloqueado");
    [2, 3, 4].forEach(n => bloque(n).classList.add("bloqueado"));
    actualizarTicket(); irABloque(1);
  });
  cargarOcupadas();
  actualizarTicket();

  /* ---------- Mi hora: el cliente revisa si ya tiene una hora agendada ---------- */
  const mhCaja = $("#mhResultado"), mhBoton = $("#mhBuscar");
  const mhMensaje = (texto, link) => {
    mhCaja.innerHTML = `<p class="mi-hora-aviso"></p>`;
    mhCaja.firstChild.textContent = texto;
    if (!link) return;
    const a = document.createElement("a");
    a.className = "mi-hora-link"; a.target = "_blank"; a.textContent = "Preguntarle a Joaquín por WhatsApp →";
    a.href = wsp("Hola Joaquín, ¿tengo una hora agendada?");
    mhCaja.appendChild(a);
  };
  $("#mhFono").addEventListener("input", e => { e.target.value = e.target.value.replace(/\D/g, ""); });
  $("#formMiHora").addEventListener("submit", async e => {
    e.preventDefault();
    if (mhBoton.disabled) return;
    const nombre = $("#mhNombre").value.trim(), apellido = $("#mhApellido").value.trim(), telefono = $("#mhFono").value;
    if (nombre.length < 2 || apellido.length < 2) { mhMensaje("Escribe tu nombre y tu apellido."); return; }
    if (telefono.length !== 4) { mhMensaje("Escribe los últimos 4 números de tu teléfono."); return; }
    mhBoton.disabled = true; mhBoton.textContent = "Buscando...";
    try {
      const r = await fetch(CONFIG.api.miHora, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ nombre, apellido, telefono })
      });
      const d = await r.json().catch(() => ({}));
      if (!r.ok || !d.ok) mhMensaje(d.mensaje || "No se pudo buscar. Intenta de nuevo.");
      else if (!d.horas.length) mhMensaje("No encontramos una hora con esos datos. Revisa que estén como los pusiste al reservar.", true);
      else {
        mhCaja.innerHTML = `<p class="mi-hora-aviso">Sí, tienes hora agendada:</p>` + d.horas.map(() =>
          `<article class="mi-hora-tarjeta"><b></b><strong></strong><span></span></article>`).join("");
        $$(".mi-hora-tarjeta", mhCaja).forEach((t, i) => {
          const h = d.horas[i], [a, m, dia] = h.fecha.split("-").map(Number);
          $("b", t).textContent = fechaLarga(new Date(a, m - 1, dia));
          $("strong", t).textContent = ampm(h.hora) + (aMin(h.fin) - aMin(h.hora) > CONFIG.intervaloMinutos ? " – " + ampm(h.fin) : "");
          h.servicio.split(" + ").forEach((s, k) => {
            if (k) $("span", t).append(" + ");
            const x = document.createElement("span"); x.textContent = s; $("span", t).append(x);
          });
        });
      }
    } catch (err) {
      mhMensaje("No se pudo conectar. Revisa tu internet e intenta de nuevo.");
    }
    mhBoton.disabled = false; mhBoton.textContent = "Buscar mi hora";
  });
})();
