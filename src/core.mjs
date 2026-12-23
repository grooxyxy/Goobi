export const shapes = {
  box: 'Balok',
  round: 'Bulat tepi',
  sphere: 'Bola',
  cylinder: 'Tabung',
  cone: 'Kerucut',
  ring: 'Cincin',
  hex: 'Prisma',
  sketch: 'Sketsa',
};
const MAX_ID = 99999999;
const nextId = (id) => (id === MAX_ID ? 1 : id + 1);
function check(v, msg = 'Parameter tidak sah') {
  if (!v) throw Error(msg);
}
function vector(v, min = -1000, max = 1000, n = 3) {
  check(
    Array.isArray(v) && v.length === n && v.every((x) => Number.isFinite(x) && x >= min && x <= max),
    'Periksa rentang koordinat atau ukuran',
  );
  return [...v];
}
function object(id, a) {
  const {
    shape,
    color = '#ef8749',
    position = [0, 0, 0],
    rotation = [0, 0, 0],
    size = [1, 1, 1],
    hidden = false,
  } = a;
  check(Object.prototype.hasOwnProperty.call(shapes, shape) || shape === 'mesh', 'Bentuk tidak dikenal');
  check(typeof color === 'string' && /^#[a-f0-9]{6}$/i.test(color), 'Gunakan warna #RRGGBB');
  const name = a.name ?? `${shapes[shape]} ${id}`;
  check(typeof name === 'string' && name.trim() && name.length <= 40, 'Nama 1–40 karakter');
  const o = {
    id,
    shape,
    name: name.trim(),
    color,
    hidden: !!hidden,
    position: vector(position),
    rotation: vector(rotation, -36000, 36000),
    size: vector(size, 0.001, 1000),
  };
  if (shape === 'mesh') {
    const { vertices, indices } = a;
    check(
      Array.isArray(vertices) &&
        vertices.length >= 12 &&
        vertices.length % 3 === 0 &&
        vertices.length <= 96000 &&
        vertices.every((x) => Number.isFinite(x) && Math.abs(x) <= 0.501),
      'Vertex tidak sah',
    );
    check(
      Array.isArray(indices) &&
        indices.length >= 12 &&
        indices.length % 3 === 0 &&
        indices.length <= 96000 &&
        indices.every((i) => Number.isInteger(i) && i >= 0 && i < vertices.length / 3),
      'Indeks tidak sah',
    );
    o.vertices = vertices;
    o.indices = indices;
  }
  if (shape === 'sketch') {
    check(Array.isArray(a.points) && a.points.length >= 3 && a.points.length <= 64, 'Butuh 3–64 titik');
    o.points = a.points.map((p) => vector(p, -1000, 1000, 2));
    const signed = o.points.reduce((sum, [x, y], i, pts) => {
      const [u, v] = pts[(i + 1) % pts.length];
      return sum + x * v - y * u;
    }, 0);
    check(Math.abs(signed) > 1e-8, 'Profil sketsa kosong');
    if (signed < 0) o.points.reverse();
  }
  return o;
}
// Each returned Manifold is owned by the caller, even after a lazy transform.
export class Studio {
  constructor(wasm) {
    this.M = wasm.Manifold;
    this.items = [];
    this.selected = null;
    this.next = 1;
    this.past = [];
    this.future = [];
    this.title = 'Tanpa judul';
  }
  snapshot() {
    return { version: 1, title: this.title, items: this.items, selected: this.selected };
  }
  commit(items, selected, title = this.title) {
    check(
      items.length <= 120 && items.reduce((n, x) => n + x.triangles, 0) <= 80000,
      'Batas: 120 objek / 80 ribu segitiga',
    );
    check(
      typeof title === 'string' && title.trim().length > 0 && title.length <= 48,
      'Judul 1–48 karakter',
    );
    this.past.push(this.snapshot());
    if (this.past.length > 25) this.past.shift();
    this.future = [];
    this.items = items;
    this.selected = selected;
    this.title = title.trim();
  }
  load(data) {
    check(
      data.version === 1 && Array.isArray(data.items) && data.items.length <= 120,
      'Bukan proyek Raut 3D',
    );
    const used = new Set();
    const items = data.items.map((a) => {
      check(Number.isInteger(a.id) && a.id > 0 && a.id <= MAX_ID && !used.has(a.id), 'ID tidak valid');
      used.add(a.id);
      return this.prepare(a.id, a);
    });
    this.commit(items, used.has(data.selected) ? data.selected : null, data.title);
    this.next = nextId(Math.max(this.next - 1, ...used));
  }
  undo() {
    if (this.past.length) {
      this.future.push(this.snapshot());
      Object.assign(this, this.past.pop());
    }
  }
  redo() {
    if (this.future.length) {
      this.past.push(this.snapshot());
      Object.assign(this, this.future.pop());
    }
  }
  get(id) {
    const o = this.items.find((v) => v.id === id);
    check(o, 'Objek tidak ditemukan');
    return o;
  }
  edit(id, fields) {
    const a = this.get(id),
      b = { ...a };
    for (const k of ['size', 'position', 'rotation', 'name', 'color', 'hidden'])
      if (k in fields) b[k] = fields[k];
    const v = this.prepare(id, b);
    this.commit(
      this.items.map((o) => (o === a ? v : o)),
      id,
    );
    return v;
  }
  copy(id) {
    const a = this.get(id);
    return this.create({
      ...a,
      name: a.name.slice(0, 32) + ' salin',
      position: a.position.map((x, i) => (i ? x : x + a.size[0] * 0.65)),
    });
  }
  remove(id) {
    this.get(id);
    this.commit(
      this.items.filter((o) => o.id !== id),
      this.selected === id ? null : this.selected,
    );
  }
  prepare(id, args) {
    const o = object(id, args),
      m = this.solid(o);
    try {
      o.triangles = m.numTri();
      o.volume = m.volume();
      return o;
    } finally {
      m.delete();
    }
  }
  create(args) {
    const used = new Set(this.items.map((item) => item.id));
    let id = this.next;
    while (used.has(id)) id = nextId(id);
    const o = this.prepare(id, args);
    this.commit([...this.items, o], o.id);
    this.next = nextId(id);
    return o;
  }
  combine(id, other, mode) {
    check(id !== other && ['union', 'subtract', 'intersect'].includes(mode), 'Pilih dua objek berbeda');
    const a = this.get(id),
      b = this.get(other);
    check(!a.hidden && !b.hidden, 'Tampilkan kedua objek dahulu');
    const x = this.solid(a, true);
    let y, z;
    try {
      y = this.solid(b, true);
      z = mode === 'union' ? x.add(y) : mode === 'subtract' ? x.subtract(y) : x.intersect(y);
      check(z.status() === 'NoError' && !z.isEmpty(), 'Hasil kosong, periksa tumpang tindih');
      check(z.numTri() <= 32000, 'Mesh terlalu besar');
      const { min, max } = z.boundingBox(),
        size = max.map((v, i) => v - min[i]),
        position = min.map((v, i) => v + size[i] / 2);
      const mesh = z.getMesh(),
        indices = Array.from(mesh.triVerts),
        vertices = Array.from(mesh.vertProperties, (v, i) => (v - position[i % 3]) / size[i % 3]);
      const o = this.prepare(id, {
        name: a.name,
        color: a.color,
        shape: 'mesh',
        size,
        position,
        vertices,
        indices,
      });
      this.commit(
        this.items.filter((v) => v !== b).map((v) => (v === a ? o : v)),
        id,
      );
      return o;
    } finally {
      x.delete();
      y?.delete();
      z?.delete();
    }
  }
  solid(o, world = false) {
    const M = this.M,
      garbage = [];
    const own = (x) => (garbage.push(x), x);
    let m;
    try {
      switch (o.shape) {
        case 'mesh':
          m = own(
            own(
              new M({
                numProp: 3,
                vertProperties: new Float32Array(o.vertices),
                triVerts: new Uint32Array(o.indices),
              }),
            ).scale(o.size),
          );
          break;
        case 'box':
          m = own(M.cube(o.size, true));
          break;
        case 'round': {
          const r = Math.min(...o.size) * 0.22;
          m = own(
            own(
              M.cube(
                o.size.map((x) => x - 2 * r),
                true,
              ),
            ).minkowskiSum(own(M.sphere(r, 20))),
          );
          break;
        }
        case 'sphere':
          m = own(own(M.sphere(0.5, 40)).scale(o.size));
          break;
        default: {
          if (o.shape === 'ring')
            m = own(
              M.revolve(
                Array.from({ length: 20 }, (_, i) => [
                  0.39 + 0.11 * Math.cos((i * Math.PI) / 10),
                  0.5 * Math.sin((i * Math.PI) / 10),
                ]),
                56,
              ),
            );
          else if (o.shape === 'sketch') m = own(M.extrude([o.points], 1, 0, 0, 1, true));
          else
            m = own(M.cylinder(1, 0.5, o.shape === 'cone' ? 0 : 0.5, o.shape === 'hex' ? 6 : 48, true));
          check(!m.isEmpty(), 'Profil sketsa kosong');
          m = own(m.rotate([-90, 0, 0]));
          const { min, max } = m.boundingBox();
          m = own(m.translate(min.map((v, i) => -(v + max[i]) / 2)));
          m = own(m.scale(o.size.map((v, i) => v / (max[i] - min[i]))));
        }
      }
      if (world) {
        m = own(m.rotate(o.rotation));
        m = own(m.translate(o.position));
      }
      check(m.status() === 'NoError' && !m.isEmpty() && m.volume() > 0, 'Solid kosong atau rusak');
      garbage.pop();
      return m;
    } finally {
      garbage.forEach((m) => m.delete());
    }
  }
}