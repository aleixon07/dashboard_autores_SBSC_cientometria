/*
 * dash-shim.js - faz o painel rodar fora da plataforma que o publicou (ex.: GitHub Pages).
 *
 * A página index.html foi escrita para uma API de painel (dash.data, dash.params,
 * dash.setParams, dash.resetParams, dash.draw, dash.onData, dash.colors). Este arquivo
 * implementa essa mesma API lendo os CSVs de tabelas/ diretamente, sem servidor e sem bibliotecas.
 * Só é ativado se window.dash ainda não existir (na plataforma original, nada muda).
 *
 * Requisito: abrir a página por um servidor HTTP (ver README.md). Abrir o arquivo com
 * file:// faz o navegador bloquear a leitura dos CSVs.
 */
(function () {
  if (window.dash) return;

  var BASE = new URL('./', document.baseURI);
  var FILES = {
    autorias: 'tabelas/autorias.csv',
    estados: 'tabelas/estados.csv',
    sedes: 'tabelas/sedes.csv'
  };
  var data = {};
  var drawers = {};
  var listeners = [];
  var defaults = { de: null, ate: null, fora: [] };
  var params = { de: null, ate: null, fora: [] };
  var loaded = false;

  // CSV com separador vírgula, campos entre aspas e aspas escapadas ("")
  function parseCSV(text) {
    var rows = [], row = [], field = '', q = false;
    for (var i = 0; i < text.length; i++) {
      var c = text[i];
      if (q) {
        if (c === '"') {
          if (text[i + 1] === '"') { field += '"'; i++; } else { q = false; }
        } else { field += c; }
      } else if (c === '"') {
        q = true;
      } else if (c === ',') {
        row.push(field); field = '';
      } else if (c === '\n') {
        row.push(field); rows.push(row); row = []; field = '';
      } else if (c !== '\r') {
        field += c;
      }
    }
    if (field.length || row.length) { row.push(field); rows.push(row); }
    var head = rows.shift() || [];
    return rows
      .filter(function (r) { return r.length > 1 || (r[0] || '') !== ''; })
      .map(function (r) {
        var o = {};
        head.forEach(function (h, k) { o[h] = r[k] !== undefined ? r[k] : ''; });
        return o;
      });
  }

  // desenha de novo os elementos [data-draw="nome"] (todos, ou só um nome)
  function redraw(name) {
    var nomes = name ? [name] : Object.keys(drawers);
    nomes.forEach(function (n) {
      var f = drawers[n];
      if (!f) return;
      document.querySelectorAll('[data-draw="' + n + '"]').forEach(function (el) { f(el); });
    });
  }

  function avisaOuvintes() {
    listeners.forEach(function (cb) { try { cb(); } catch (e) { console.error(e); } });
  }

  window.dash = {
    colors: ['#3b6aa8', '#4f8a62', '#d9822b', '#76609b', '#b5484a', '#2c8c8c', '#8a6d3b', '#5f6b7a'],

    data: function (id) {
      return data[id] || { status: 'error', data: [], erro: 'conjunto desconhecido: ' + id };
    },

    params: function () { return Object.assign({}, params); },

    setParams: function (o) {
      params = Object.assign({}, params, o);
      redraw();
      avisaOuvintes();
    },

    resetParams: function () {
      params = Object.assign({}, defaults);
      redraw();
      avisaOuvintes();
    },

    // dash.draw(nome, fn): registra e desenha; dash.draw(nome): redesenha; dash.draw(fn): executa
    draw: function (a, b) {
      if (typeof a === 'function') { a(); return; }
      if (typeof b === 'function') { drawers[a] = b; }
      redraw(a);
    },

    onData: function (cb) {
      listeners.push(cb);
      if (loaded) { try { cb(); } catch (e) { console.error(e); } }
    }
  };

  // carrega os CSVs em paralelo
  var pendentes = Object.keys(FILES).length;
  Object.keys(FILES).forEach(function (id) {
    data[id] = { status: 'loading', data: [] };
    fetch(new URL(FILES[id], BASE))
      .then(function (r) {
        if (!r.ok) throw new Error('HTTP ' + r.status + ' em ' + FILES[id]);
        return r.text();
      })
      .then(function (t) { data[id] = { status: 'ok', data: parseCSV(t) }; })
      .catch(function (e) {
        data[id] = { status: 'error', data: [], erro: String(e) };
        console.error(e);
      })
      .then(function () {
        if (id === 'autorias' && data.autorias.status === 'ok') {
          var anos = data.autorias.data.map(function (r) { return +r.ano; });
          defaults = { de: Math.min.apply(null, anos), ate: Math.max.apply(null, anos), fora: [] };
          params = Object.assign({}, defaults);
        }
        pendentes -= 1;
        if (pendentes === 0) loaded = true;
        redraw();
        avisaOuvintes();
      });
  });
})();
