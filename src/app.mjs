import { rpc } from './rpc.mjs';
import { Group } from 'three';
import { GLTFExporter } from 'three/addons/exporters/GLTFExporter.js';
import { OBJExporter } from 'three/addons/exporters/OBJExporter.js';
import { STLExporter } from 'three/addons/exporters/STLExporter.js';
import Module from 'manifold-3d';
import wasmBinary from 'manifold-3d/manifold.wasm';
import { Studio, shapes } from './core.mjs';
import { view } from './stage.mjs';
import { demo } from './demo.mjs';
import {
  ChevronDown,
  Download,
  Undo2,
  Redo2,
  Plug,
  Box,
  Layers,
  Clipboard,
  Plus,
  MousePointer2,
  Move3D,
  Rotate3D,
  Scaling,
  Palette,
  Combine,
  Settings2,
  Copy,
  Trash2,
  Eye,
  EyeOff,
  Scan,
  Grid3X3,
  Boxes,
  X,
  Cylinder,
  Cone,
  Torus,
  Hexagon,
  Radius,
  Circle,
  PenTool,
  FilePlus2,
  Camera,
  HelpCircle,
  FolderOpen,
  FileDown,
  FileBox,
  Pencil,
  Check,
  Unplug,
} from 'lucide';
const $ = (id) => document.getElementById(id);
function icon(paths) {
  return `<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${paths
    .map(
      ([tag, attrs]) =>
        `<${tag} ${Object.entries(attrs)
          .map(([k, v]) => `${k}="${v}"`)
          .join(' ')}/>`,
    )
    .join('')}</svg>`;
}
function btn(id, svg, label = '', title = label) {
  const el = $(id);
  el.innerHTML = icon(svg) + label;
  el.title = title;
  el.setAttribute('aria-label', title);
  return el;
}
async function main() {
  const wasm = await Module({ wasmBinary, locateFile: () => 'manifold.wasm' });
  wasm.setup();
  const s = new Studio(wasm);
  let recovered = false;
  try {
    const raw = localStorage.getItem('raut-v1');
    if (raw) {
      s.load(JSON.parse(raw));
      s.past = [];
      recovered = true;
    }
  } catch {}
  if (!recovered) demo(s);
  const v = view(s, $('viewport'));
  const panel = $('panel'),
    veil = $('veil');
  let tool = 'pick',
    timer,
    modal = false;
  const obj = () => s.items.find((o) => o.id === s.selected);
  const esc = (text) => String(text).replace(/[&<>"']/g, (x) => `&#${x.charCodeAt(0)};`);
  const button = (id, svg, text = '', title = text, cls = '') =>
    `<button class="${cls}" id="${id}" aria-label="${esc(title)}" title="${esc(title)}">${icon(svg)}${text}</button>`;
  const on = (id, fn) => ($(id).onclick = (e) => safe(() => fn(e)));
  function safe(fn) {
    try {
      return fn();
    } catch (e) {
      fail(e);
    }
  }
  function fail(e) {
    const msg = e.message || String(e);
    if (modal && $('error')) $('error').textContent = msg;
    else toast(msg);
  }
  function toast(msg) {
    $('toast').hidden = false;
    $('toast').textContent = msg;
    clearTimeout(timer);
    timer = setTimeout(() => ($('toast').hidden = true), 2700);
  }
  function close() {
    modal = false;
    veil.hidden = true;
    panel.replaceChildren();
  }
  window.rautClose = () => {
    if (!modal) return false;
    close();
    return true;
  };
  function open(title, content) {
    modal = true;
    panel.innerHTML = `<div class="row heading"><h2>${title}</h2>${button('close', X, '', 'Tutup')}</div>${content}<div id="error" class="err" role="alert"></div>`;
    veil.hidden = false;
    panel.scrollTop = 0;
    on('close', close);
  }
  veil.onclick = (e) => {
    if (e.target === veil) close();
  };
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') close();
  });
  function store() {
    try {
      localStorage.setItem('raut-v1', JSON.stringify(s.snapshot()));
    } catch {
      toast('Simpan otomatis gagal. Ekspor berkas proyek.');
    }
  }
  function update(fit = false) {
    close();
    v.refresh();
    refreshUI();
    if (fit) v.fit();
    store();
  }
  const layerRows = () =>
    s.items
      .slice()
      .reverse()
      .map(
        (o) =>
          `<div class="layer row ${s.selected === o.id ? 'picked' : ''}"><button data-pick="${o.id}"><i class="dot" style="background:${o.color}"></i><span>${esc(o.name)}</span></button><button data-hide="${o.id}" aria-label="Visibilitas">${icon(o.hidden ? EyeOff : Eye)}</button></div>`,
      )
      .join('') || '<p>Belum ada objek.</p>';
  function layersIn(node, stay) {
    node.querySelectorAll('[data-pick]').forEach(
      (b) =>
        (b.onclick = () => {
          close();
          select(+b.dataset.pick);
        }),
    );
    node.querySelectorAll('[data-hide]').forEach(
      (b) =>
        (b.onclick = () =>
          safe(() => {
            const a = s.get(+b.dataset.hide);
            s.edit(a.id, { hidden: !a.hidden });
            update();
            if (stay) layers();
          })),
    );
  }
  function layers() {
    open('Daftar objek', `<div class="list">${layerRows()}</div>`);
    layersIn(panel, true);
  }
  function select(id) {
    s.selected = id;
    refreshUI();
  }
  v.onSelect = select;
  v.onEdit = (id, values) =>
    safe(() => {
      s.edit(id, values);
      update();
    });
  function refreshUI() {
    const a = obj();
    if (!a || a.hidden) tool = 'pick';
    v.state(tool);
    $('project').innerHTML = '<span>' + esc(s.title) + '</span>' + icon(ChevronDown);
    $('stat').textContent =
      s.items.length +
      ' objek  ·  ' +
      s.items
        .filter((o) => !o.hidden)
        .reduce((t, o) => t + o.triangles, 0)
        .toLocaleString('id-ID') +
      ' tris';
    $('undo').disabled = !s.past.length;
    $('redo').disabled = !s.future.length;
    for (const id of ['pick', 'move', 'turn', 'scale']) $(id).classList.toggle('active', id === tool);
    for (const id of ['edit', 'color', 'boolean']) $(id).disabled = !a;
    $('note').textContent = a
      ? ''
      : s.items.length
        ? 'Ketuk objek untuk memilih · Cubit untuk zoom'
        : 'Ketuk Tambah untuk mulai';
    $('hud').innerHTML = a
      ? `<button id="sel">${esc(a.name)}</button>${button('duplicate', Copy, '', 'Duplikat')}${button('remove', Trash2, '', 'Hapus', 'warn')}${button('deselect', X, '', 'Lepas pilihan')}`
      : '';
    if (a) {
      on('sel', edit);
      on('duplicate', () => {
        s.copy(a.id);
        update();
      });
      on('remove', () => {
        s.remove(a.id);
        update();
      });
      on('deselect', () => select(null));
    }
    const sidebar = document.querySelector('aside');
    const y = sidebar.querySelector('.list')?.scrollTop || 0;
    sidebar.innerHTML = `<div class="row"><h2>Objek</h2><span class="hint">${s.items.length}</span></div><div class="list">${layerRows()}</div>`;
    layersIn(sidebar, false);
    sidebar.querySelector('.list').scrollTop = y;
  }
  btn('export', Download, '<span class="wide">Ekspor</span>', 'Ekspor');
  btn('mcp', Plug, 'MCP');
  btn('undo', Undo2, '', 'Urungkan');
  btn('redo', Redo2, '', 'Ulangi');
  on('undo', () => {
    s.undo();
    update();
  });
  on('redo', () => {
    s.redo();
    update();
  });
  $('tools').innerHTML =
    button('pick', MousePointer2, '', 'Pilih') +
    button('move', Move3D, '', 'Geser') +
    button('turn', Rotate3D, '', 'Rotasi') +
    button('scale', Scaling, '', 'Skala');
  for (const id of ['pick', 'move', 'turn', 'scale'])
    on(id, () => {
      if (id !== 'pick' && (!obj() || obj().hidden)) return toast('Pilih objek yang terlihat dahulu');
      tool = id;
      refreshUI();
      if (id !== 'pick') toast('Tarik sumbu untuk mengubah objek');
    });
  $('views').innerHTML =
    button('grid', Grid3X3, '', 'Kisi', 'on') +
    button('wire', Boxes, '', 'Wireframe') +
    button('fit', Scan, '', 'Tampilkan semua');
  on('grid', () => {
    $('grid').classList.toggle('on', (v.grid.visible = !v.grid.visible));
    v.draw();
  });
  on('wire', () => $('wire').classList.toggle('on', v.toggleWire()));
  on('fit', () => v.fit());
  $('view').innerHTML = 'Perspektif' + icon(ChevronDown);
  on('view', () => {
    const views = {
      Perspektif: [0.54, 0.405, 1],
      Depan: [0, 0, 1],
      Atas: [0, 1, 0.0001],
      Kanan: [1, 0, 0],
      'Fokus pilihan': [0.54, 0.405, 1],
    };
    open(
      'Sudut pandang',
      `<div class="list">${Object.keys(views)
        .map((n, i) => button('cam' + i, Scan, n))
        .join('')}</div>`,
    );
    Object.entries(views).forEach(([k, d], i) =>
      on('cam' + i, () => {
        if (i === 4 && !obj()) throw Error('Pilih objek dahulu');
        v.fit(d, i === 4);
        close();
      }),
    );
  });
  document.querySelector('footer').innerHTML =
    button('add', Plus, 'Tambah', 'Tambah', 'primary') +
    button('edit', Settings2, 'Ubah') +
    button('color', Palette, 'Warna') +
    button('boolean', Combine, 'Boolean') +
    button('layers', Layers, 'Objek');
  on('layers', layers);
  on('project', () => {
    open(
      'Proyek',
      `<div class="list">${button('rename', Pencil, 'Ganti nama')}${button('new', FilePlus2, 'Proyek baru')}${button('import', FolderOpen, 'Buka proyek .raut')}${button('how', HelpCircle, 'Panduan & lisensi')}</div><p>Perubahan tersimpan otomatis di perangkat ini. Ekspor proyek sebelum berganti model.</p>`,
    );
    on('rename', () => {
      open(
        'Nama proyek',
        `<input maxlength="48" id="title" value="${esc(s.title)}"><button id="saveTitle" class="primary full">Simpan</button>`,
      );
      on('saveTitle', () => {
        s.commit(s.items, s.selected, $('title').value);
        update();
      });
    });
    on('new', () => {
      open(
        'Mulai proyek',
        `<p>Proyek di layar akan diganti. Ekspor dahulu untuk menyimpan salinan.</p><div class="list">${button('empty', FilePlus2, 'Kanvas kosong')}${button('sample', Camera, 'Contoh kamera')}</div>`,
      );
      on('empty', () => {
        s.commit([], null, 'Tanpa judul');
        update(true);
      });
      on('sample', () => {
        const t = new Studio(wasm);
        demo(t);
        s.load(t.snapshot());
        update(true);
      });
    });
    on('how', () => {
      open(
        'Raut 3D · 0.1',
        `<p>Seret satu jari untuk mengorbit. Gunakan dua jari untuk menggeser tampilan atau mencubit untuk zoom. Ketuk objek lalu tarik sumbu geser, putar, atau skala. Ubah memberi kontrol angka presisi. Y adalah sumbu atas.</p><p>Boolean memakai dua solid. Pilih objek utama dahulu, lalu objek pemotong. Gunakan Urungkan jika hasilnya tidak sesuai.</p><p>Manifold 4.0 · Three.js r180 · Lucide</p><details><summary>Lisensi pustaka</summary></details>`,
      );
      panel.querySelector('details').append($('licenses').content.cloneNode(true));
    });
    on('import', importProject);
  });
  const colors = [
    '#ef8749',
    '#ffd660',
    '#ed5348',
    '#f68db6',
    '#b69ef8',
    '#7168f3',
    '#78aff9',
    '#37b6b3',
    '#94c778',
    '#eee9de',
    '#78879a',
    '#232935',
  ];
  function create(shape, extra = {}) {
    const size = shape === 'ring' ? [2, 0.42, 2] : [1.6, 1.6, 1.6];
    const position = [0, size[1] / 2, 0];
    s.create({ shape, color: colors[s.items.length % colors.length], size, position, ...extra });
    tool = 'move';
    update(s.items.length === 1);
  }
  on('add', () => {
    const icons = [Box, Radius, Circle, Cylinder, Cone, Torus, Hexagon, PenTool];
    open(
      'Tambah bentuk',
      `<div class="shapes">${Object.entries(shapes)
        .map(([k, n], i) => button('add-' + k, icons[i], n))
        .join('')}</div><p>Objek baru muncul di tengah kisi. Tarik panah sumbu untuk menggesernya.</p>`,
    );
    Object.keys(shapes).forEach((k) => on('add-' + k, () => (k === 'sketch' ? sketch() : create(k))));
  });
  function sketch() {
    open(
      'Ekstrusi sketsa',
      `<p>Ketuk titik berurutan untuk menggambar profil tertutup. Satu petak = 0,2 unit.</p><svg id="sketch"><polygon fill="#ffd25335" stroke="#ffd253" stroke-width="2"/><g></g></svg><div class="row"><button id="backPt">Hapus titik</button><label>Tinggi<input type="number" value="1" id="depth" step="0.1"></label></div><button id="extrude" class="primary full">Ekstrusi</button>`,
    );
    let pts = [];
    const el = $('sketch'),
      redraw = () => {
        el.firstChild.setAttribute('points', pts.join(' '));
        el.lastChild.innerHTML = pts
          .map(([x, y]) => `<circle cx="${x}" cy="${y}" r="4" fill="#ffd253"/>`)
          .join('');
      };
    el.onclick = (e) => {
      const r = el.getBoundingClientRect();
      if (pts.length < 64)
        pts.push([e.clientX - r.left, e.clientY - r.top].map((x) => Math.round(x / 10) * 10));
      redraw();
    };
    on('backPt', () => {
      pts.pop();
      redraw();
    });
    on('extrude', () => {
      if (pts.length < 3) throw Error('Butuh tiga titik atau lebih');
      const range = (k) => {
        const f = pts.map((p) => p[k]);
        return (Math.max(...f) - Math.min(...f)) / 100;
      };
      const h = +$('depth').value;
      create('sketch', {
        size: [range(0), h, range(1)],
        position: [0, h / 2, 0],
        points: pts.map(([x, y]) => [x, -y]),
      });
    });
  }
  function edit() {
    const a = obj();
    const fields = { position: 'Posisi', rotation: 'Rotasi (°)', size: 'Ukuran' };
    open(
      'Ubah objek',
      `<input id="name" maxlength="40" value="${esc(a.name)}">${Object.entries(fields)
        .map(
          ([k, label]) =>
            `<span class="field">${label}</span><div class="row">${a[k].map((x, i) => `<label><span style="color:${['#ff897e', '#84dba0', '#79b1ff'][i]}">${'XYZ'[i]}</span><input type="number" step="any" id="${k}${i}" value="${+x.toFixed(6)}"></label>`).join('')}</div>`,
        )
        .join(
          '',
        )}<p>${a.triangles} segitiga · Volume ${+a.volume.toFixed(5)} unit³</p><button id="apply" class="primary full">Terapkan</button>`,
    );
    on('apply', () => {
      const args = { name: $('name').value };
      for (const key in fields) args[key] = [0, 1, 2].map((i) => $(key + i).valueAsNumber);
      s.edit(a.id, args);
      update();
    });
  }
  on('edit', edit);
  on('color', () => {
    const a = obj();
    open(
      'Warna objek',
      `<div class="palette">${colors.map((c) => `<button aria-label="${c}" data-color="${c}" style="background:${c}"></button>`).join('')}</div><input id="hex" value="${a.color}" maxlength="7"><button class="primary full" id="paint">Terapkan</button>`,
    );
    panel.querySelectorAll('[data-color]').forEach(
      (b) =>
        (b.onclick = () => {
          $('hex').value = b.dataset.color;
          $('paint').click();
        }),
    );
    on('paint', () => {
      s.edit(a.id, { color: $('hex').value });
      update();
    });
  });
  on('boolean', () => {
    const a = obj(),
      others = s.items.filter((o) => o !== a && !o.hidden);
    if (!others.length || a.hidden) return toast('Perlu dua objek yang terlihat');
    open(
      'Boolean',
      `<p>Objek utama: <b>${esc(a.name)}</b><br>Objek kedua akan dilebur ke hasil.</p><select id="other">${others.map((o) => `<option value="${o.id}">${esc(o.name)}</option>`).join('')}</select><div class="list full">${button('union', Combine, 'Gabung · A ∪ B')}${button('subtract', Combine, 'Potong · A − B')}${button('intersect', Combine, 'Irisan · A ∩ B')}</div>`,
    );
    for (const k of ['union', 'subtract', 'intersect'])
      on(k, () => {
        s.combine(a.id, +$('other').value, k);
        update();
      });
  });
  refreshUI();
  function loadProject(text) {
    if (text.length > 4500000) throw Error('Berkas terlalu besar');
    s.load(JSON.parse(text));
    update(true);
    toast('Proyek dibuka');
  }
  function importProject() {
    if (window.Host) {
      Host.openProject();
      return;
    }
    const input = document.createElement('input');
    input.type = 'file';
    input.accept = '.raut,.json';
    input.onchange = async () => {
      const f = input.files[0];
      if (!f) return;
      try {
        if (f.size > 4500000) throw Error('Maksimum 4,5 MB');
        loadProject(await f.text());
      } catch (e) {
        fail(e);
      }
    };
    input.click();
  }
  async function save(ext) {
    try {
      const filename = (s.title.replace(/[^a-zA-Z0-9_ -]/g, '').trim() || 'Raut') + '.' + ext;
      let data;
      if (ext === 'raut') data = JSON.stringify(s.snapshot());
      else {
        const group = new Group();
        for (const m of v.meshes.values())
          if (m.visible) {
            const copy = m.clone();
            copy.material = m.material.clone();
            copy.material.emissive.set(0);
            copy.material.wireframe = false;
            copy.name = copy.name.replace(/[^a-zA-Z0-9_-]/g, '_');
            group.add(copy);
          }
        if (!group.children.length) throw Error('Belum ada objek yang terlihat');
        if (ext === 'stl') group.rotation.x = Math.PI / 2;
        group.updateMatrixWorld(true);
        if (ext === 'glb') data = await new GLTFExporter().parseAsync(group, { binary: true });
        if (ext === 'obj') data = new OBJExporter().parse(group);
        if (ext === 'stl') data = new STLExporter().parse(group, { binary: true });
      }
      const blob = new Blob([data], { type: 'application/octet-stream' });
      if (blob.size > 16000000)
        throw Error('Maksimum ekspor 16 MB. Sembunyikan beberapa objek atau gunakan STL.');
      if (ext === 'raut' && blob.size > 4500000)
        throw Error('Proyek melebihi 4,5 MB. Kurangi objek sebelum menyimpan.');
      if (window.Host) {
        const reader = new FileReader();
        reader.onload = () => Host.save(filename, reader.result.split(',')[1]);
        reader.onerror = () => toast('Ekspor gagal');
        reader.readAsDataURL(blob);
      } else {
        const a = document.createElement('a');
        a.href = URL.createObjectURL(blob);
        a.download = filename;
        a.click();
        setTimeout(() => URL.revokeObjectURL(a.href), 30000);
      }
      close();
    } catch (e) {
      fail(e);
    }
  }
  on('export', () => {
    open(
      'Ekspor',
      `<div class="list">${button('glb', FileBox, 'GLB · Mesh & warna')}${button('obj', Box, 'OBJ · Geometri')}${button('stl', FileDown, 'STL · Biner, Z ke atas')}${button('raut', FolderOpen, 'Proyek Raut · Bisa disunting')}</div><p>Hanya objek yang terlihat masuk ke model 3D. Berkas .raut menyimpan semua objek, termasuk yang disembunyikan.</p>`,
    );
    for (const ext of ['glb', 'obj', 'stl', 'raut']) on(ext, () => save(ext));
  });
  let token = '',
    editable = false;
  function indicator() {
    $('mcp').classList.toggle('on', !!token);
    $('mcp').title = token
      ? editable
        ? 'MCP · Baca dan ubah'
        : 'MCP · Baca saja'
      : 'MCP lokal nonaktif';
  }
  window.rautStopped = () => {
    token = '';
    editable = false;
    indicator();
    if ($('stopMcp')) close();
  };
  window.rautRpc = (encoded) => {
    if (!token) return { jsonrpc: '2.0', id: null, error: { code: -32000, message: 'MCP inactive' } };
    let req;
    try {
      req = JSON.parse(new TextDecoder().decode(Uint8Array.from(atob(encoded), (c) => c.charCodeAt(0))));
    } catch {
      return { jsonrpc: '2.0', id: null, error: { code: -32700, message: 'Parse error' } };
    }
    return rpc(
      req,
      s,
      () => editable && !modal && !v.busy(),
      (name) => {
        tool = 'pick';
        update(true);
        toast('MCP · ' + name);
      },
    );
  };
  function mcpPanel() {
    const info = '<p>Server di HP · khusus perangkat ini</p><code>http://127.0.0.1:8765/mcp</code>';
    if (!window.Host) {
      open(
        'MCP lokal',
        info +
          '<p>Server tersedia di APK Android, bukan di pratinjau browser. Gunakan paket konektor untuk Claude Desktop atau OpenAI Codex lewat USB.</p>',
      );
      return;
    }
    if (!token) {
      open(
        'MCP lokal',
        info +
          '<p>Izinkan klien dengan token sesi membaca nama dan geometri objek. Perubahan model perlu izin terpisah. Server mati saat aplikasi tidak lagi terlihat.</p><button id="startMcp" class="primary full">Aktifkan · baca saja</button>',
      );
      on('startMcp', () => {
        token = Host.start();
        if (!token) throw Error('Port 8765 tidak tersedia');
        indicator();
        mcpPanel();
      });
      return;
    }
    open(
      'MCP aktif',
      info +
        `<p>Token sesi · jangan bagikan di chat</p><code style="font-size:15px;color:#ffda73">${esc(token)}</code><p>Hubungkan USB ke komputer tepercaya. Jalankan <code>adb forward tcp:8765 tcp:8765</code>, lalu <code>python bridge.py --pair</code>.</p><label class="row"><input style="width:20px;height:20px;flex-shrink:0" type="checkbox" id="writeMcp" ${editable ? 'checked' : ''}>Izinkan klien mengubah dan menghapus objek</label><p>Tutup panel agar perintah perubahan bisa berjalan. Metadata model dapat terkirim ke penyedia AI melalui klien.</p><div class="list"><button id="finishMcp" class="primary">Selesai</button><button id="stopMcp" class="warn">Matikan MCP</button></div>`,
    );
    $('writeMcp').onchange = (e) => {
      editable = e.target.checked;
      indicator();
    };
    on('finishMcp', close);
    on('stopMcp', () => {
      Host.stop();
      window.rautStopped();
    });
  }
  on('mcp', mcpPanel);
  window.rautImport = (b64) =>
    safe(() => loadProject(new TextDecoder().decode(Uint8Array.from(atob(b64), (c) => c.charCodeAt(0)))));
  $('boot').remove();
  document.body.dataset.ready = 'yes';
  window.Host?.ready?.();
}
main().catch((e) => {
  console.error(e);
  $('boot').textContent =
    'Studio gagal dimuat. Perbarui Android System WebView dan periksa dukungan WebGL 2. ' + e.message;
});