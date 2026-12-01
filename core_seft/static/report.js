/* SEFT briefing renderer. Maps are WMS GetMap <img>s (works from file://; no CORS). */
(function (root) {
  function el(tag, attrs, kids) {
    var n = document.createElement(tag);
    attrs = attrs || {};
    Object.keys(attrs).forEach(function (k) {
      if (k === 'class') n.className = attrs[k];
      else if (k === 'html') n.innerHTML = attrs[k];
      else n.setAttribute(k, attrs[k]);
    });
    (kids || []).forEach(function (c) {
      if (c == null) return;
      n.appendChild(typeof c === 'string' ? document.createTextNode(c) : c);
    });
    return n;
  }

  function stats(rows) {
    if (!rows || !rows.length) return null;
    var dl = el('dl', { class: 'stats' });
    rows.forEach(function (s) {
      if (!s) return;
      dl.appendChild(el('dt', {}, [s.label || '']));
      var dd = el('dd', {}, [s.value || '']);
      if (s.hint) dd.appendChild(el('div', { class: 'hint' }, [s.hint]));
      dl.appendChild(dd);
    });
    return dl;
  }

  function legend(items) {
    if (!items || !items.length) return null;
    var box = el('div', { class: 'legend' });
    items.forEach(function (it) {
      var sw = el('i', {});
      sw.style.background = it.color || '#888';
      box.appendChild(el('span', {}, [sw, it.label || '']));
    });
    return box;
  }

  function chart(spec) {
    if (!spec || !spec.series || !spec.series.length) return null;
    var w = 640, h = 140, p = 28;
    var all = [];
    spec.series.forEach(function (s) {
      (s.values || []).forEach(function (v) { if (typeof v === 'number') all.push(v); });
    });
    var lo = 0, hi = Math.max.apply(null, all.concat([1]));
    var n = (spec.labels || []).length || 1;
    var colors = ['#1565c0', '#00838f', '#ef6c00'];
    var svg = '<svg class="chart" viewBox="0 0 ' + w + ' ' + h + '" preserveAspectRatio="none">';
    spec.series.forEach(function (s, si) {
      var pts = (s.values || []).map(function (v, i) {
        var x = p + (i / Math.max(n - 1, 1)) * (w - 2 * p);
        var y = h - p - ((typeof v === 'number' ? v : 0) - lo) / (hi - lo || 1) * (h - 2 * p);
        return x + ',' + y;
      });
      svg += '<polyline fill="none" stroke="' + colors[si % colors.length] + '" stroke-width="2" points="' + pts.join(' ') + '"/>';
    });
    svg += '</svg>';
    var wrap = el('div');
    wrap.innerHTML = svg;
    var cap = el('div', { class: 'legend' });
    spec.series.forEach(function (s, si) {
      var sw = el('i', {});
      sw.style.background = colors[si % colors.length];
      cap.appendChild(el('span', {}, [sw, s.label || s.id]));
    });
    wrap.appendChild(cap);
    return wrap;
  }

  function walkCoords(coords, fn) {
    if (!coords || !coords.length) return;
    if (typeof coords[0] === 'number') { fn(coords); return; }
    coords.forEach(function (c) { walkCoords(c, fn); });
  }

  function featBbox(feat) {
    if (!feat || !feat.geometry || !feat.geometry.coordinates) return null;
    var minx = 180, miny = 90, maxx = -180, maxy = -90;
    walkCoords(feat.geometry.coordinates, function (c) {
      if (c[0] < minx) minx = c[0]; if (c[0] > maxx) maxx = c[0];
      if (c[1] < miny) miny = c[1]; if (c[1] > maxy) maxy = c[1];
    });
    if (minx > maxx) return null;
    return [minx, miny, maxx, maxy];
  }

  function padBbox(b, f, minSpan) {
    if (!b) return null;
    f = f == null ? 0.08 : f;
    var minx = b[0], miny = b[1], maxx = b[2], maxy = b[3];
    var dx = (maxx - minx) || 0.02, dy = (maxy - miny) || 0.02;
    if (minSpan) {
      if (dx < minSpan) { var mx = (minSpan - dx) / 2; minx -= mx; maxx += mx; dx = minSpan; }
      if (dy < minSpan) { var my = (minSpan - dy) / 2; miny -= my; maxy += my; dy = minSpan; }
    }
    return [minx - dx * f, miny - dy * f, maxx + dx * f, maxy + dy * f];
  }

  function mergeBbox(a, b) {
    if (!a) return b; if (!b) return a;
    return [Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.max(a[2], b[2]), Math.max(a[3], b[3])];
  }

  function ringPath(ring, bbox, w, h) {
    var dx = bbox[2] - bbox[0] || 1, dy = bbox[3] - bbox[1] || 1;
    return ring.map(function (c, i) {
      var x = (c[0] - bbox[0]) / dx * w;
      var y = (1 - (c[1] - bbox[1]) / dy) * h;
      return (i ? 'L' : 'M') + x.toFixed(1) + ' ' + y.toFixed(1);
    }).join(' ') + ' Z';
  }

  function geomPaths(geom, bbox, w, h) {
    if (!geom || !geom.coordinates) return [];
    var t = geom.type, c = geom.coordinates, out = [];
    if (t === 'Polygon') c.forEach(function (r) { out.push(ringPath(r, bbox, w, h)); });
    else if (t === 'MultiPolygon') c.forEach(function (p) {
      p.forEach(function (r) { out.push(ringPath(r, bbox, w, h)); });
    });
    return out;
  }

  function wmsGetMap(map, bbox, w, h) {
    if (map.img) return map.img;  // embedded by ReportResult.to_html(embed=True)
    var q = [
      'SERVICE=WMS', 'VERSION=1.1.1', 'REQUEST=GetMap',
      'LAYERS=' + encodeURIComponent(map.layers),
      'STYLES=', 'FORMAT=image/png', 'TRANSPARENT=true', 'BGCOLOR=0xDDD6CC',
      'SRS=EPSG:4326', 'BBOX=' + bbox.map(function (n) { return n.toFixed(6); }).join(','),
      'WIDTH=' + w, 'HEIGHT=' + h
    ];
    if (map.cql) q.push('CQL_FILTER=' + encodeURIComponent(map.cql));
    if (map.sld) q.push('SLD_BODY=' + encodeURIComponent(map.sld));
    var base = map.wms || '';
    return base + (base.indexOf('?') >= 0 ? '&' : '?') + q.join('&');
  }

  /* Pixel intersection in the browser: the layer is kept only where every clip layer has a kept
     (opaque) class, then measured against the unit polygon. Needs CORS on GeoServer; falls back to
     the unclipped image. */
  function loadImg(src) {
    return new Promise(function (res, rej) {
      var i = new Image();
      i.crossOrigin = 'anonymous';
      i.referrerPolicy = 'no-referrer';
      i.onload = function () { res(i); };
      i.onerror = function () { rej(new Error('load')); };
      i.src = src;
    });
  }

  function polyCanvas(feat, bbox, w, h) {
    var c = document.createElement('canvas');
    c.width = w; c.height = h;
    var g = c.getContext('2d');
    g.fillStyle = '#000';
    geomPaths(feat.geometry, bbox, w, h).forEach(function (d) {
      g.fill(new Path2D(d), 'evenodd');
    });
    return c;
  }

  /* Largest patches of the highlighted land inside the unit, as recce sites. The map image is cut into
     cells of CELL px; a cell is 'on' when at least ON of its pixels inside the unit are highlighted;
     touching cells (8 neighbours) form a patch. Patches are ranked by highlighted area; the top
     map.patches of at least MIN_HA are lettered on the map and listed with their coordinates. */
  function markPatches(target, box, map, bbox, w, h, unit, lay) {
    var CELL = 6, MIN_HA = 1;
    var tot = 0, hitAll = 0;
    for (var t0 = 3; t0 < unit.length; t0 += 4) if (unit[t0]) { tot++; if (lay[t0] > 8) hitAll++; }
    // Where the class covers much of the unit, look for its densest blocks instead of one patch the size of the unit.
    var ON = hitAll / (tot || 1) > 0.4 ? 0.9 : 0.35;
    var cw = Math.ceil(w / CELL), chh = Math.ceil(h / CELL);
    var hits = new Float32Array(cw * chh), ins = new Float32Array(cw * chh);
    var sx = new Float64Array(cw * chh), sy = new Float64Array(cw * chh);
    for (var y = 0; y < h; y++) {
      for (var x = 0; x < w; x++) {
        var a = (y * w + x) * 4 + 3;
        if (unit[a] === 0) continue;
        var c = Math.floor(y / CELL) * cw + Math.floor(x / CELL);
        ins[c]++;
        if (lay[a] > 8) { hits[c]++; sx[c] += x; sy[c] += y; }
      }
    }
    var on = new Uint8Array(cw * chh);
    for (var i = 0; i < on.length; i++) on[i] = (ins[i] > 0 && hits[i] / ins[i] >= ON) ? 1 : 0;
    var lab = new Int32Array(cw * chh), patches = [], stack = [];
    for (var s0 = 0; s0 < on.length; s0++) {
      if (!on[s0] || lab[s0]) continue;
      var P = { n: 0, x: 0, y: 0 };
      lab[s0] = patches.length + 1; stack.push(s0);
      while (stack.length) {
        var q = stack.pop(), qx = q % cw, qy = (q / cw) | 0;
        P.n += hits[q]; P.x += sx[q]; P.y += sy[q];
        for (var dy = -1; dy <= 1; dy++) for (var dx = -1; dx <= 1; dx++) {
          var nx = qx + dx, ny = qy + dy;
          if (nx < 0 || ny < 0 || nx >= cw || ny >= chh) continue;
          var r = ny * cw + nx;
          if (on[r] && !lab[r]) { lab[r] = patches.length + 1; stack.push(r); }
        }
      }
      patches.push(P);
    }
    var lat = (bbox[1] + bbox[3]) / 2;
    var mx = (bbox[2] - bbox[0]) * 111320 * Math.cos(lat * Math.PI / 180) / w;
    var my = (bbox[3] - bbox[1]) * 110574 / h;
    var haPx = mx * my / 10000;
    patches.forEach(function (P) { P.ha = P.n * haPx; });
    patches = patches.filter(function (P) { return P.ha >= MIN_HA && P.n > 0; })
      .sort(function (a, b) { return b.ha - a.ha; }).slice(0, map.patches);
    if (!patches.length) return;
    var NS = 'http://www.w3.org/2000/svg';
    var svg = document.createElementNS(NS, 'svg');
    svg.setAttribute('viewBox', '0 0 ' + w + ' ' + h);
    svg.setAttribute('preserveAspectRatio', 'none');
    svg.setAttribute('class', 'overlay patches');
    var items = [];
    patches.forEach(function (P, k) {
      var px = P.x / P.n, py = P.y / P.n, L = String.fromCharCode(65 + k);
      var lon = bbox[0] + px / w * (bbox[2] - bbox[0]);
      var la = bbox[3] - py / h * (bbox[3] - bbox[1]);
      var c = document.createElementNS(NS, 'circle');
      c.setAttribute('cx', px.toFixed(1)); c.setAttribute('cy', py.toFixed(1)); c.setAttribute('r', '11');
      c.setAttribute('fill', '#1c1917'); c.setAttribute('stroke', '#ffffff'); c.setAttribute('stroke-width', '2');
      svg.appendChild(c);
      var t = document.createElementNS(NS, 'text');
      t.setAttribute('x', px.toFixed(1)); t.setAttribute('y', (py + 4.5).toFixed(1));
      t.setAttribute('text-anchor', 'middle'); t.setAttribute('font-size', '13'); t.setAttribute('font-weight', '700');
      t.setAttribute('font-family', 'system-ui,sans-serif'); t.setAttribute('fill', '#ffffff');
      t.textContent = L;
      svg.appendChild(t);
      var ll = la.toFixed(5) + ', ' + lon.toFixed(5);
      var a = el('a', { href: 'https://www.google.com/maps?q=' + la.toFixed(6) + ',' + lon.toFixed(6), target: '_blank', rel: 'noopener' }, [ll]);
      items.push(el('li', {}, [el('strong', {}, [L]), ' ' + (P.ha >= 10 ? Math.round(P.ha) : P.ha.toFixed(1)) + ' ha at ', a]));
    });
    target.appendChild(svg);
    box.appendChild(el('div', { class: 'patches' }, [
      el('div', { class: 'measure' }, [(ON > 0.5 ? 'Largest solid blocks' : 'Largest patches') +
        ' of the highlighted land (recce sites), lettered on the map:']),
      el('ul', { class: 'patchlist' }, items)
    ]));
  }

  function composite(target, map, bbox, w, h, box, fail, addWms) {
    var canvas = el('canvas', { class: 'wms' });
    canvas.width = w; canvas.height = h;
    target.appendChild(canvas);
    var srcs = [wmsGetMap(map, bbox, w, h)].concat((map.clip || []).map(function (c) {
      return wmsGetMap(c, bbox, w, h);
    }));
    Promise.all(srcs.map(loadImg)).then(function (imgs) {
      var g = canvas.getContext('2d');
      g.drawImage(imgs[0], 0, 0, w, h);
      g.globalCompositeOperation = 'destination-in';
      for (var k = 1; k < imgs.length; k++) g.drawImage(imgs[k], 0, 0, w, h);
      g.globalCompositeOperation = 'source-over';
      if (!map.measure || !map.mask || !map.mask.geometry) return;
      var unit = polyCanvas(map.mask, bbox, w, h).getContext('2d').getImageData(0, 0, w, h).data;
      var lay = g.getImageData(0, 0, w, h).data;
      var inU = 0, hit = 0;
      for (var p = 3; p < unit.length; p += 4) {
        if (unit[p] > 0) { inU++; if (lay[p] > 8) hit++; }
      }
      if (inU > 50) {
        var pct = Math.round(1000 * hit / inU) / 10;
        box.appendChild(el('div', { class: 'measure' }, [
          'Mapped: ' + pct + '% of this unit (' + (map.title || 'highlighted land') + ', counted on the map image).'
        ]));
        if (map.patches) markPatches(target, box, map, bbox, w, h, unit, lay);
      }
    }).catch(function () {
      canvas.remove();
      addWms(map);
      if (map.clip && map.clip.length) {
        box.appendChild(el('div', { class: 'measure' }, [
          'Could not combine the layers in this browser, so ' + (map.title || 'the layer') +
          ' is shown without the ' + (map.clip_labels || []).join(' / ') + ' filter.'
        ]));
      }
    });
  }

  /* Plate carree with the scale of the map's mid-latitude: a degree of longitude is cos(lat) of a degree
     of latitude on the ground. Height follows the unit's shape (240-560 px at 720 wide); the bbox is
     widened on one axis so ground metres per pixel are the same both ways. Mirrors report.map_frame. */
  function fitAspect(b, w) {
    var lat = (b[1] + b[3]) / 2 * Math.PI / 180;
    var k = Math.max(Math.cos(lat), 0.2);
    var gx = (b[2] - b[0]) * k, gy = (b[3] - b[1]);
    var h = Math.round(Math.min(560, Math.max(240, w * gy / (gx || 1e-9))));
    var want = w / h;
    var minx = b[0], miny = b[1], maxx = b[2], maxy = b[3];
    if (gx / gy > want) {
      var ny = gx / want, my = (ny - gy) / 2; miny -= my; maxy += my;
    } else {
      var nx = gy * want / k, cx = (minx + maxx) / 2; minx = cx - nx / 2; maxx = cx + nx / 2;
    }
    return { bbox: [minx, miny, maxx, maxy], h: h };
  }

  // Boundary of the unit: magenta with a white casing; no land-use, terrain or change class uses it.
  var UNIT_COLOR = '#d81b60';

  function drawMap(node, map) {
    if (!map) return;
    var box = el('div', { class: 'map' });
    node.appendChild(box);
    if (map.caption) box.appendChild(el('div', { class: 'caption' }, [map.caption]));
    var w = 720, h = 360;
    var target = el('div', { class: 'frame' });
    box.appendChild(target);
    if (map.legend) node.appendChild(legend(map.legend));
    var bbox;
    if (map.bbox && map.size) {
      bbox = map.bbox; w = map.size[0]; h = map.size[1];
    } else {
      if (map.frame === 'tehsil') {
        bbox = padBbox(featBbox(map.outline) || featBbox(map.mask), 0.04);
      } else if (map.kind === 'vector') {
        bbox = padBbox(mergeBbox(featBbox(map.mask), featBbox(map.outline)));
      } else {
        bbox = padBbox(featBbox(map.extent) || featBbox(map.halo) || featBbox(map.mask) || featBbox(map.outline), 0.08, map.min_span);
      }
      if (bbox) {
        var fit = fitAspect(bbox, w);
        bbox = fit.bbox; h = fit.h;
      }
    }
    // Top view: the frame keeps the map's true ground aspect, so nothing is stretched.
    target.style.aspectRatio = w + ' / ' + h;
    var fail = function (msg) {
      if (box.querySelector('.fail')) return;
      box.appendChild(el('div', { class: 'fail' }, [
        msg || 'Map unavailable. The rest of this section still stands.'
      ]));
    };
    if (!bbox) {
      fail('No boundary to frame this map.');
      return;
    }
    function addWms(src) {
      if (!src || !(src.img || (src.wms && src.layers))) return;
      var img = el('img', { class: 'wms', alt: src.title || map.title || '' });
      img.width = w; img.height = h;
      img.referrerPolicy = 'no-referrer';
      img.onerror = function () {
        img.remove();
        fail('This viewer could not load the map image from GeoServer (it needs the network, and some file previews block outside images). Open the file in a web browser, or save it with embedded maps: report.save(path) or to_html(embed=True).');
      };
      img.src = wmsGetMap(src, bbox, w, h);
      target.appendChild(img);
    }
    if (map.kind === 'wms') {
      if (map.context) {
        var cimg = el('img', { class: 'wms context', alt: '' });
        cimg.width = w; cimg.height = h;
        cimg.referrerPolicy = 'no-referrer';
        cimg.onerror = function () { cimg.remove(); };
        cimg.src = wmsGetMap(map.context, bbox, w, h);
        target.appendChild(cimg);
      }
      if ((map.clip && map.clip.length) || map.measure) {
        composite(target, map, bbox, w, h, box, fail, addWms);
      } else {
        addWms(map);
      }
      (map.overlays || []).forEach(addWms);
    }
    var svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    svg.setAttribute('class', 'overlay');
    svg.setAttribute('viewBox', '0 0 ' + w + ' ' + h);
    svg.setAttribute('preserveAspectRatio', 'none');
    function addFeat(feat, stroke, fill, width, casing) {
      if (!feat) return;
      geomPaths(feat.geometry, bbox, w, h).forEach(function (d) {
        // A white casing under the line keeps a boundary visible over any land-use or terrain colour.
        if (casing) {
          var c = document.createElementNS('http://www.w3.org/2000/svg', 'path');
          c.setAttribute('d', d); c.setAttribute('fill', 'none'); c.setAttribute('stroke', '#ffffff');
          c.setAttribute('stroke-width', String(width + casing)); c.setAttribute('stroke-linejoin', 'round');
          c.setAttribute('stroke-opacity', '0.95');
          svg.appendChild(c);
        }
        var p = document.createElementNS('http://www.w3.org/2000/svg', 'path');
        p.setAttribute('d', d);
        p.setAttribute('fill', fill);
        p.setAttribute('stroke', stroke);
        p.setAttribute('stroke-width', String(width));
        p.setAttribute('stroke-linejoin', 'round');
        svg.appendChild(p);
      });
    }
    if (map.kind !== 'wms' || map.frame === 'tehsil') addFeat(map.outline, '#78909c', 'none', 1.2);
    addFeat(map.halo, '#e65100', 'none', 2.2, 2.5);
    (map.features || []).forEach(function (f, k) {
      // Linked polygons (e.g. the micro-watersheds a village spans): outlined, labelled, clickable.
      var col = f.color || '#1565c0';
      geomPaths(f.geometry, bbox, w, h).forEach(function (d) {
        var NS = 'http://www.w3.org/2000/svg';
        var c = document.createElementNS(NS, 'path');
        c.setAttribute('d', d); c.setAttribute('fill', 'none'); c.setAttribute('stroke', '#ffffff'); c.setAttribute('stroke-width', '4.5');
        svg.appendChild(c);
        var p = document.createElementNS(NS, 'path');
        p.setAttribute('d', d); p.setAttribute('fill', col); p.setAttribute('fill-opacity', '0.12');
        p.setAttribute('stroke', col); p.setAttribute('stroke-width', '2');
        if (f.href) {
          p.style.cursor = 'pointer'; p.style.pointerEvents = 'all';
          var t = document.createElementNS(NS, 'title'); t.textContent = (f.label || '') + ' — open'; p.appendChild(t);
          p.addEventListener('click', function () { window.open(f.href, f.href.indexOf('#') === 0 ? '_self' : '_blank'); });
        }
        svg.appendChild(p);
      });
      if (f.label && f.at) {
        var x = (f.at[0] - bbox[0]) / (bbox[2] - bbox[0]) * w, y = (1 - (f.at[1] - bbox[1]) / (bbox[3] - bbox[1])) * h;
        var NS2 = 'http://www.w3.org/2000/svg';
        var tx = document.createElementNS(NS2, 'text');
        tx.setAttribute('x', x.toFixed(1)); tx.setAttribute('y', y.toFixed(1)); tx.setAttribute('text-anchor', 'middle');
        tx.setAttribute('font-size', '12'); tx.setAttribute('font-weight', '700'); tx.setAttribute('font-family', 'system-ui,sans-serif');
        tx.setAttribute('fill', col); tx.setAttribute('stroke', '#ffffff'); tx.setAttribute('stroke-width', '3'); tx.setAttribute('paint-order', 'stroke');
        tx.textContent = f.label;
        svg.appendChild(tx);
      }
    });
    addFeat(map.mask, UNIT_COLOR, 'none', map.frame === 'tehsil' ? 3 : 2.8, 3);
    (map.markers || []).forEach(function (mk) {
      var dx = bbox[2] - bbox[0] || 1, dy = bbox[3] - bbox[1] || 1;
      var x = (mk.lon - bbox[0]) / dx * w, y = (1 - (mk.lat - bbox[1]) / dy) * h;
      var NS = 'http://www.w3.org/2000/svg';
      var c = document.createElementNS(NS, 'circle');
      c.setAttribute('cx', x.toFixed(1)); c.setAttribute('cy', y.toFixed(1)); c.setAttribute('r', '9');
      c.setAttribute('fill', mk.color || '#c62828'); c.setAttribute('stroke', '#fff'); c.setAttribute('stroke-width', '2');
      svg.appendChild(c);
      var tx = document.createElementNS(NS, 'text');
      tx.setAttribute('x', x.toFixed(1)); tx.setAttribute('y', (y + 4).toFixed(1));
      tx.setAttribute('text-anchor', 'middle'); tx.setAttribute('font-size', '11');
      tx.setAttribute('font-family', 'system-ui,sans-serif'); tx.setAttribute('fill', '#fff');
      tx.setAttribute('font-weight', '700');
      tx.textContent = mk.label || '';
      svg.appendChild(tx);
    });
    target.appendChild(svg);
  }

  function litStr(v) {
    if (v == null) return '—';
    var n = Number(v);
    if (!isFinite(n)) return '—';
    if (Math.abs(n) <= 1.5) n = n * 100;
    return (Math.round(n * 10) / 10) + '%';
  }

  function villageTable(tbl) {
    if (!tbl || (!tbl.rows || !tbl.rows.length) && !(tbl.profile || []).length) return null;
    var wrap = el('div');
    if (tbl.profile && tbl.profile.length) {
      var pt = el('table', { class: 'profile' });
      pt.appendChild(el('thead', {}, [el('tr', {}, [el('th', {}, ['Metric']), el('th', {}, ['Value'])])]));
      var pb = el('tbody');
      tbl.profile.forEach(function (row) {
        pb.appendChild(el('tr', {}, [
          el('td', {}, [row.metric || '']),
          el('td', {}, [row.value || '—'])
        ]));
      });
      pt.appendChild(pb);
      wrap.appendChild(pt);
    }
    if (tbl.rows && tbl.rows.length) {
      var legend = el('div', { class: 'bar-legend' });
      [['#0b6e4f', 'ST'], ['#c17a4a', 'SC'], ['#d6d3d1', 'other']].forEach(function (pair) {
        var sw = el('i', {});
        sw.style.background = pair[0];
        legend.appendChild(el('span', {}, [sw, pair[1]]));
      });
      wrap.appendChild(legend);
      var table = el('table', { class: 'villages' });
      var head = el('tr', {}, [
        el('th', {}, ['Village']), el('th', { class: 'num' }, ['People']),
        el('th', {}, ['ST / SC / other']), el('th', { class: 'num' }, ['Literacy']),
        el('th', { class: 'num' }, ['Livestock'])
      ]);
      table.appendChild(el('thead', {}, [head]));
      var tb = el('tbody');
      tbl.rows.forEach(function (v) {
        var bar = el('div', { class: 'bar' });
        function seg(cls, pct) {
          if (pct == null || pct <= 0) return;
          var s = el('span', { class: cls });
          s.style.width = pct + '%';
          bar.appendChild(s);
        }
        seg('st', v.st_pct); seg('sc', v.sc_pct); seg('ot', v.other_pct);
        tb.appendChild(el('tr', {}, [
          el('td', {}, [v.href ? el('a', { href: v.href, target: v.href.charAt(0) === '#' || /^[a-z_0-9-]+\.html$/i.test(v.href) ? '_self' : '_blank', rel: 'noopener' }, [v.name || '']) : (v.name || '')]),
          el('td', { class: 'num' }, [v.population != null ? String(v.population) : '—']),
          el('td', {}, [bar]),
          el('td', { class: 'num' }, [litStr(v.literacy)]),
          el('td', { class: 'num' }, [v.livestock != null ? String(v.livestock) : '—'])
        ]));
      });
      table.appendChild(tb);
      if (tbl.totals && tbl.rows.length > 1) {
        var t = tbl.totals;
        table.appendChild(el('tfoot', {}, [el('tr', {}, [
          el('td', {}, [(t.n || tbl.rows.length) + ' villages']),
          el('td', { class: 'num' }, [t.population != null ? String(t.population) : '—']),
          el('td', {}, ['ST ' + (t.st_pct != null ? t.st_pct + '%' : '—') +
            ' · SC ' + (t.sc_pct != null ? t.sc_pct + '%' : '—')]),
          el('td', {}, ['']), el('td', {}, [''])
        ])]));
      }
      wrap.appendChild(table);
    }
    if (tbl.note) wrap.appendChild(el('p', { class: 'prose' }, [tbl.note]));
    return wrap;
  }

  function itemList(items) {
    var ul = el('ul', { class: 'items' });
    items.forEach(function (it) {
      var t = (it.name || it.id || '') + (it.fit ? ' (' + it.fit + ')' : '');
      var li = el('li', {}, [el('strong', {}, [it.href ? el('a', { href: it.href, target: /^https?:/.test(it.href) ? '_blank' : '_self', rel: 'noopener' }, [t]) : t])]);
      if (it.what) li.appendChild(document.createTextNode(' — ' + it.what));
      if (it.where) li.appendChild(el('div', { class: 'hint' }, [it.where]));
      (it.extra || []).forEach(function (x) { li.appendChild(el('div', { class: 'hint' }, [x])); });
      ul.appendChild(li);
    });
    return ul;
  }

  function dataTable(t) {
    if (!t || !t.rows || !t.rows.length) return null;
    var table = el('table', { class: 'villages data' });
    table.appendChild(el('thead', {}, [el('tr', {}, (t.columns || []).map(function (c) {
      return el('th', {}, [String(c)]);
    }))]));
    var body = el('tbody');
    t.rows.forEach(function (row) {
      body.appendChild(el('tr', {}, row.map(function (v) {
        var isNum = typeof v === 'number' || /^[-0-9.,%]+( ha)?$/.test(String(v));
        return el('td', isNum ? { class: 'num' } : {}, [v == null ? '—' : String(v)]);
      })));
    });
    table.appendChild(body);
    var wrap = el('div', { class: 'tablewrap' }, [table]);
    if (t.note) wrap.appendChild(el('p', { class: 'prose' }, [t.note]));
    return wrap;
  }

  function fillChapter(sec, ch) {
    if (ch.eyebrow) sec.appendChild(el('div', { class: 'eyebrow' }, [ch.eyebrow]));
    sec.appendChild(el('h2', {}, [ch.title || '']));
    if (ch.prose) sec.appendChild(el('p', { class: 'prose' }, [ch.prose]));
    var st = stats(ch.stats);
    if (st) sec.appendChild(st);
    if (ch.chart) {
      var c = chart(ch.chart);
      if (c) sec.appendChild(c);
    }
    if (ch.maps && ch.maps.length) ch.maps.forEach(function (m) { drawMap(sec, m); });
    else if (ch.map) drawMap(sec, ch.map);
    (ch.pathways || []).forEach(function (pw) {
      var box = el('div', { class: 'pathway' });
      box.appendChild(el('h3', {}, [pw.title || pw.id || '']));
      if (pw.prose) box.appendChild(el('p', { class: 'prose' }, [pw.prose]));
      var ps = stats(pw.stats);
      if (ps) box.appendChild(ps);
      if (pw.maps && pw.maps.length) pw.maps.forEach(function (m) { drawMap(box, m); });
      else if (pw.map) drawMap(box, pw.map);
      sec.appendChild(box);
    });
    if (ch.items && ch.items.length) sec.appendChild(itemList(ch.items));
    (ch.groups || []).forEach(function (g) {
      var box = el('div', { class: 'group' });
      box.appendChild(el('h3', {}, [g.title || '']));
      if (g.prose) box.appendChild(el('p', { class: 'prose' }, [g.prose]));
      if (g.items && g.items.length) box.appendChild(itemList(g.items));
      sec.appendChild(box);
    });
    if (ch.table) {
      var tb = dataTable(ch.table);
      if (tb) sec.appendChild(tb);
    }
    if (ch.asks && ch.asks.items && ch.asks.items.length) {
      var ask = el('div', { class: 'asks' }, [el('strong', {}, [ch.asks.title || 'Ask'])]);
      var aul = el('ul', { class: 'items' });
      ch.asks.items.forEach(function (q) { aul.appendChild(el('li', {}, [q])); });
      ask.appendChild(aul);
      sec.appendChild(ask);
    }
    if (ch.schemes && ch.schemes.length) {
      sec.appendChild(el('p', { class: 'prose' }, [
        'Matching schemes: ' + ch.schemes.map(function (s) { return s.name; }).filter(Boolean).join(', ') + '.'
      ]));
    }
    var vt = villageTable(ch.villages_table);
    if (vt) sec.appendChild(vt);
    if (ch.questions && ch.questions.length) {
      var ol = el('ol', { class: 'check' });
      ch.questions.forEach(function (q) {
        ol.appendChild(el('li', {}, [q.text || q.id || '']));
      });
      sec.appendChild(ol);
    }
  }

  function chapter(ch) {
    var sec = el('section', { id: 'ch-' + (ch.id || '') });
    fillChapter(sec, ch);
    if (ch.collapsed) {
      var det = el('details', { class: 'more' });
      det.appendChild(el('summary', {}, ['See more: ' + (ch.title || 'further findings')]));
      det.appendChild(sec);
      return det;
    }
    return sec;
  }

  function render(rootEl, spec) {
    spec = spec || {};
    rootEl.innerHTML = '';
    var h = el('header');
    h.appendChild(el('div', { class: 'place' }, [spec.place || '']));
    if (spec.links && spec.links.length) {
      h.appendChild(el('nav', { class: 'links' }, spec.links.map(function (l) {
        return el('a', { href: l.href, target: l.target || '_self', rel: 'noopener' }, [l.label]);
      })));
    }
    h.appendChild(el('h1', {}, [spec.title || 'Report']));
    if (spec.persona_label) h.appendChild(el('div', { class: 'persona' }, [spec.persona_label]));
    rootEl.appendChild(h);
    var main = el('main');
    if (spec.diff && spec.answers_applied && Object.keys(spec.answers_applied).length) {
      main.appendChild(el('div', { class: 'banner' }, [
        'This page uses answers from the village. Some stresses or works may have changed.'
      ]));
    }
    if (spec.intro_note) main.appendChild(el('p', { class: 'intro' }, [spec.intro_note]));
    (spec.chapters || []).forEach(function (ch) { main.appendChild(chapter(ch)); });
    rootEl.appendChild(main);
    var v = spec.versions || {};
    rootEl.appendChild(el('footer', {}, [
      'core-seft ' + (v.library || '') + ' · knowledge ' + (v.knowledge || '') +
      (spec.embedded ? '. Map images from geoserver.core-stack.org:8443, embedded in this file.'
        : '. Maps are WMS images from geoserver.core-stack.org:8443 (need the network).')
    ]));
  }

  root.SEFTReport = { render: render };
})(window);
