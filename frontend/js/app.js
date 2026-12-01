"use strict";
(() => {
  const API = window.API_BASE || "";
  const $ = (s) => document.querySelector(s);
  let perfil = null;
  let espacios = [];

  async function api(path, opts = {}) {
    const headers = { "X-Requested-With": "fetch" };
    if (opts.body !== undefined) headers["Content-Type"] = "application/json";
    const r = await fetch(API + path, {
      method: opts.method || "GET",
      credentials: "include",
      headers,
      body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined,
    });
    let data = null;
    try { data = await r.json(); } catch (_) { /* sin cuerpo */ }
    if (!r.ok) {
      const err = new Error((data && data.error) || `Error ${r.status}`);
      err.status = r.status;
      err.detalles = data && data.detalles;
      err.requestId = data && data.request_id;
      throw err;
    }
    return data;
  }

  function mensajeError(e) {
    let m = e.message;
    if (e.detalles) m += ": " + Object.entries(e.detalles).map(([k, v]) => `${k} → ${Array.isArray(v) ? v.join(", ") : v}`).join("; ");
    if (e.requestId) m += ` (id ${e.requestId.slice(0, 8)})`;
    return m;
  }

  // Construye celdas con textContent: nunca se inserta HTML con datos del servidor (evita XSS).
  function fila(celdas) {
    const tr = document.createElement("tr");
    for (const c of celdas) {
      const td = document.createElement("td");
      if (c instanceof Node) td.appendChild(c); else td.textContent = c ?? "";
      tr.appendChild(td);
    }
    return tr;
  }
  function boton(txt, cls, fn) {
    const b = document.createElement("button");
    b.textContent = txt; b.className = "mini " + (cls || ""); b.type = "button";
    b.addEventListener("click", fn);
    return b;
  }
  const local = (iso) => iso ? new Date(iso).toLocaleString("es-MX", { dateStyle: "short", timeStyle: "short" }) : "";
  const toInput = (iso) => { const d = new Date(iso); d.setMinutes(d.getMinutes() - d.getTimezoneOffset()); return d.toISOString().slice(0, 16); };
  const fromInput = (v) => v ? new Date(v).toISOString() : "";
  const puede = (...roles) => perfil && roles.includes(perfil.rol);

  // ---------- sesión ----------
  async function iniciar() {
    try { perfil = await api("/api/auth/me"); mostrarApp(); }
    catch (_) { mostrarLogin(); }
  }
  function mostrarLogin() {
    perfil = null;
    $("#vista-login").hidden = false; $("#vista-app").hidden = true; $("#perfil").hidden = true;
  }
  async function mostrarApp() {
    $("#vista-login").hidden = true; $("#vista-app").hidden = false; $("#perfil").hidden = false;
    $("#org-nombre").textContent = perfil.organizacion.nombre;
    $("#usuario-nombre").textContent = perfil.nombre;
    $("#rol").textContent = perfil.rol;
    $("#card-nueva").hidden = !puede("capturista");
    $("#card-miembros").hidden = !puede("administrador");
    await cargarEspacios();
    await cargarReservas();
    if (puede("administrador")) await cargarMiembros();
  }

  $("#form-login").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const f = new FormData(ev.target);
    $("#login-error").textContent = "";
    try {
      perfil = await api("/api/auth/login", { method: "POST", body: { email: f.get("email"), password: f.get("password") } });
      ev.target.reset();
      mostrarApp();
    } catch (e) { $("#login-error").textContent = mensajeError(e); }
  });
  $("#btn-logout").addEventListener("click", async () => {
    await api("/api/auth/logout", { method: "POST" }).catch(() => {});
    mostrarLogin();
  });

  // ---------- espacios ----------
  async function cargarEspacios() {
    espacios = await api("/api/espacios");
    const ul = $("#lista-espacios"); ul.replaceChildren();
    const sel = $("#form-reserva select[name=espacio_id]"); sel.replaceChildren();
    for (const e of espacios) {
      const li = document.createElement("li");
      li.textContent = `${e.nombre} (capacidad ${e.capacidad}) · `;
      const a = document.createElement("a"); a.textContent = "ver historial";
      a.addEventListener("click", () => cargarHistorial(e));
      li.appendChild(a); ul.appendChild(li);
      const o = document.createElement("option"); o.value = e.id; o.textContent = e.nombre; sel.appendChild(o);
    }
  }

  async function cargarHistorial(e) {
    $("#card-historial").hidden = false;
    $("#historial-espacio").textContent = e.nombre;
    const tb = $("#tabla-historial"); tb.replaceChildren();
    try {
      const evs = await api(`/api/espacios/${e.id}/historial`);
      if (!evs.length) tb.appendChild(fila(["Sin eventos", "", "", "", ""]));
      for (const ev of evs) {
        tb.appendChild(fila([local(ev.sk.split("#")[1]), ev.accion, `#${ev.reserva_id}`, ev.cliente, ev.usuario_email]));
      }
    } catch (err) { tb.appendChild(fila([mensajeError(err), "", "", "", ""])); }
  }

  // ---------- reservas ----------
  async function cargarReservas() {
    const estado = $("#ver-canceladas").checked ? "" : "?estado=activa";
    const rs = await api("/api/reservas" + estado);
    const tb = $("#tabla-reservas"); tb.replaceChildren();
    if (!rs.length) tb.appendChild(fila(["", "Sin reservas", "", "", "", "", ""]));
    for (const r of rs) {
      const acciones = document.createElement("span");
      if (puede("capturista") && r.estado === "activa") {
        acciones.append(boton("Editar", "secundario", () => editar(r)), boton("Cancelar", "peligro", () => cancelar(r)));
      }
      const tr = fila([r.id, r.espacio, r.cliente, local(r.fecha_hora), local(r.fecha_hora_fin), r.estado, acciones]);
      if (r.estado === "cancelada") tr.className = "cancelada";
      tb.appendChild(tr);
    }
  }
  $("#ver-canceladas").addEventListener("change", cargarReservas);

  function editar(r) {
    const f = $("#form-reserva");
    f.id.value = r.id; f.espacio_id.value = r.espacio_id; f.cliente.value = r.cliente;
    f.fecha_hora.value = toInput(r.fecha_hora); f.fecha_hora_fin.value = toInput(r.fecha_hora_fin);
    $("#titulo-form").textContent = `Editar reserva #${r.id}`;
    $("#btn-cancelar-edicion").hidden = false;
    f.scrollIntoView({ behavior: "smooth" });
  }
  function limpiarForm() {
    const f = $("#form-reserva"); f.reset(); f.id.value = "";
    $("#titulo-form").textContent = "Nueva reserva"; $("#btn-cancelar-edicion").hidden = true;
  }
  $("#btn-cancelar-edicion").addEventListener("click", limpiarForm);

  async function cancelar(r) {
    try { await api(`/api/reservas/${r.id}`, { method: "DELETE" }); await cargarReservas(); }
    catch (e) { $("#reserva-error").textContent = mensajeError(e); }
  }

  $("#form-reserva").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const f = ev.target;
    $("#reserva-error").textContent = ""; $("#reserva-ok").textContent = "";
    const body = {
      espacio_id: Number(f.espacio_id.value),
      cliente: f.cliente.value,
      fecha_hora: fromInput(f.fecha_hora.value),
      fecha_hora_fin: fromInput(f.fecha_hora_fin.value),
    };
    try {
      if (f.id.value) await api(`/api/reservas/${f.id.value}`, { method: "PUT", body });
      else await api("/api/reservas", { method: "POST", body });
      $("#reserva-ok").textContent = "Reserva guardada";
      limpiarForm();
      await cargarReservas();
    } catch (e) { $("#reserva-error").textContent = mensajeError(e); }
  });

  // ---------- miembros (solo administrador) ----------
  async function cargarMiembros() {
    const ms = await api("/api/miembros");
    const tb = $("#tabla-miembros"); tb.replaceChildren();
    for (const m of ms) {
      const sel = document.createElement("select");
      for (const rol of ["administrador", "capturista", "lector"]) {
        const o = document.createElement("option"); o.value = rol; o.textContent = rol; o.selected = rol === m.rol; sel.appendChild(o);
      }
      sel.addEventListener("change", async () => {
        try { await api(`/api/miembros/${m.usuario_id}`, { method: "PATCH", body: { rol: sel.value } }); }
        catch (e) { $("#miembro-error").textContent = mensajeError(e); }
        cargarMiembros();
      });
      const acc = m.activo ? boton("Desactivar", "peligro", async () => {
        try { await api(`/api/miembros/${m.usuario_id}`, { method: "DELETE" }); } catch (e) { $("#miembro-error").textContent = mensajeError(e); }
        cargarMiembros();
      }) : document.createTextNode("");
      tb.appendChild(fila([m.nombre, m.email, sel, m.activo ? "sí" : "no", acc]));
    }
  }
  $("#form-miembro").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const f = new FormData(ev.target);
    $("#miembro-error").textContent = "";
    try {
      await api("/api/miembros", { method: "POST", body: Object.fromEntries(f.entries()) });
      ev.target.reset(); cargarMiembros();
    } catch (e) { $("#miembro-error").textContent = mensajeError(e); }
  });

  iniciar();
})();
