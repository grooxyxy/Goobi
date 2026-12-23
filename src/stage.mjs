import { TransformControls } from 'three/addons/controls/TransformControls.js';
import * as T from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { toCreasedNormals } from 'three/addons/utils/BufferGeometryUtils.js';
export function view(s, wrap) {
  const gl = new T.WebGLRenderer({ antialias: true, alpha: true, powerPreference: 'low-power' });
  gl.setPixelRatio(Math.min(devicePixelRatio, 1.75));
  const canvas = gl.domElement;
  wrap.appendChild(canvas);
  const scene = new T.Scene(),
    root = new T.Group(),
    cam = new T.PerspectiveCamera(37, 1, 0.01, 5000);
  const ctr = new OrbitControls(cam, canvas);
  ctr.maxDistance = 4300;
  ctr.minDistance = 0.05;
  ctr.zoomSpeed = 1.3;
  scene.add(root, new T.HemisphereLight(0xe6f3ff, 0xd7d3e6, 1.7));
  function sun(x, y, z, color, power) {
    let l = new T.DirectionalLight(color, power);
    l.position.set(x, y, z);
    scene.add(l);
  }
  sun(-4, 7, 4, 0xffeed0, 2.32);
  sun(4, 2, -5, 0xc1dfff, 2.42);
  sun(2, 1, 5, 0xfef8f0, 0.55);
  const grid = new T.GridHelper(70, 140, 0x637488, 0x495663);
  grid.material.transparent = true;
  grid.material.opacity = 0.335;
  grid.material.depthWrite = false;
  grid.position.y = -0.006;
  scene.add(grid);
  const mask = document.createElement('canvas');
  mask.width = mask.height = 128;
  const ctx = mask.getContext('2d'),
    g = ctx.createRadialGradient(64, 64, 1, 64, 64, 64);
  g.addColorStop(0, '#020712de');
  g.addColorStop(0.54, '#0308129f');
  g.addColorStop(1, '#0000');
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, 128, 128);
  const shadow = new T.Mesh(
    new T.PlaneGeometry(),
    new T.MeshBasicMaterial({ map: new T.CanvasTexture(mask), transparent: true, depthWrite: false }),
  );
  shadow.rotation.x = -Math.PI / 2;
  scene.add(shadow);
  const axis = document.querySelector('#axis');
  let pending = false;
  function draw() {
    if (!pending) {
      pending = true;
      requestAnimationFrame(() => {
        pending = false;
        gl.render(scene, cam);
        const q = cam.quaternion.clone().invert();
        axis.innerHTML = ['X', 'Y', 'Z']
          .map((name, i) => ({
            name,
            color: ['#ff8075', '#85df9c', '#79b1ff'][i],
            v: new T.Vector3().setComponent(i, 24).applyQuaternion(q),
          }))
          .sort((a, b) => a.v.z - b.v.z)
          .map(
            ({ name, color, v: { x, y } }) =>
              `<path d="M${-x} ${y} L${x} ${-y}" stroke="${color}" stroke-width="1.4"/><circle cx="${x}" cy="${-y}" r="8.3" fill="${color}"/><text x="${x}" y="${-y + 3.2}" font-size="9" text-anchor="middle" font-weight="700" fill="#14202a">${name}</text>`,
          )
          .join('');
      });
    }
  }
  // This viewport renders on demand, so context recovery needs an explicit frame.
  canvas.addEventListener('webglcontextrestored', draw);
  ctr.addEventListener('change', draw);
  function resize() {
    const w = wrap.clientWidth,
      h = wrap.clientHeight;
    if (!w || !h) return;
    cam.aspect = w / h;
    cam.updateProjectionMatrix();
    gl.setSize(w, h);
    draw();
  }
  resize();
  new ResizeObserver(resize).observe(wrap);
  function fit(direction = [0.54, 0.405, 1], one = false) {
    const box = new T.Box3();
    for (const m of root.children)
      if (m.visible && (!one || m.userData.id === s.selected)) box.expandByObject(m);
    let center = new T.Vector3(),
      size = new T.Vector3(3, 2, 2);
    if (!box.isEmpty()) {
      box.getCenter(center);
      box.getSize(size);
    }
    const normal = new T.Vector3(...direction).normalize();
    const dist =
      Math.max(size.y + 0.38 * size.z, (size.x + 0.38 * size.z) / cam.aspect, size.z * 0.95) * 2.02;
    ctr.target.copy(center);
    cam.position.copy(center).addScaledVector(normal, Math.max(dist, 0.08));
    ctr.update();
    draw();
  }
  const meshes = new Map();
  function refresh() {
    for (const [id, m] of meshes) {
      if (!s.items.includes(m.source)) {
        root.remove(m);
        m.geometry.dispose();
        m.material.dispose();
        meshes.delete(id);
      }
    }
    for (const o of s.items) {
      let m = meshes.get(o.id);
      if (!m) {
        const solid = s.solid(o);
        let data;
        try {
          data = solid.getMesh();
        } finally {
          solid.delete();
        }
        const base = new T.BufferGeometry();
        base.setAttribute('position', new T.BufferAttribute(data.vertProperties, 3));
        base.setIndex(new T.BufferAttribute(data.triVerts, 1));
        const geo = o.triangles <= 12000 ? toCreasedNormals(base, 0.66) : base.toNonIndexed();
        if (!geo.attributes.normal) geo.computeVertexNormals();
        base.dispose();
        m = new T.Mesh(
          geo,
          new T.MeshStandardMaterial({ color: o.color, roughness: 0.54, metalness: 0.09 }),
        );
        m.source = o;
        m.userData.id = o.id;
        m.position.fromArray(o.position);
        m.rotation.set(...o.rotation.map(T.MathUtils.degToRad), 'ZYX');
        m.name = o.name;
        m.visible = !o.hidden;
        root.add(m);
        meshes.set(o.id, m);
      }
    }
    const box = new T.Box3();
    for (let m of root.children) if (m.visible) box.expandByObject(m);
    shadow.visible = !box.isEmpty();
    if (shadow.visible) {
      const c = box.getCenter(new T.Vector3()),
        d = box.getSize(new T.Vector3());
      shadow.scale.set(d.x * 1.6, d.z * 1.88, 1);
      shadow.position.set(c.x, box.min.y - 0.002, c.z);
    }
    draw();
  }
  const transform = new TransformControls(cam, canvas);
  transform.setSize(0.78);
  scene.add(transform.getHelper());
  const outline = new T.BoxHelper(new T.Object3D(), 0xffcf52);
  outline.visible = false;
  scene.add(outline);
  let mode = 'pick',
    wire = false,
    drag = false,
    down = null;
  const ray = new T.Raycaster();
  function state(tool = mode) {
    mode = tool;
    const m = meshes.get(s.selected);
    transform.detach();
    outline.visible = !!m?.visible;
    for (let mesh of meshes.values()) {
      mesh.material.wireframe = wire;
      mesh.material.emissive.set(mesh === m ? 0x34230b : 0);
    }
    if (outline.visible) {
      outline.setFromObject(m);
      if (tool !== 'pick') {
        transform.attach(m);
        transform.setMode({ move: 'translate', turn: 'rotate', scale: 'scale' }[tool]);
      }
    }
    draw();
  }
  transform.addEventListener('change', () => {
    if (outline.visible) outline.update();
    draw();
  });
  transform.addEventListener('dragging-changed', (e) => {
    ctr.enabled = !e.value;
    if (e.value) drag = true;
  });
  transform.addEventListener('mouseUp', () => {
    const m = transform.object;
    if (!m) return;
    const a = m.source;
    const vals = {
      position: m.position.toArray(),
      rotation: m.rotation.toArray().slice(0, 3).map(T.MathUtils.radToDeg),
      size: m.scale.toArray().map((k, i) => Math.max(0.001, Math.abs(k) * a.size[i])),
    };
    for (let k in vals) vals[k] = vals[k].map((x) => +x.toFixed(5));
    m.position.fromArray(a.position);
    m.scale.setScalar(1);
    m.rotation.set(...a.rotation.map(T.MathUtils.degToRad), 'ZYX');
    queueMicrotask(() => api.onEdit(a.id, vals));
  });
  canvas.addEventListener('pointerdown', (e) => {
    if (!e.isPrimary) {
      down = null;
      return;
    }
    drag = transform.dragging;
    down = [e.clientX, e.clientY];
  });
  canvas.addEventListener('pointerup', (e) => {
    if (!down || drag || Math.hypot(e.clientX - down[0], e.clientY - down[1]) > 6) return;
    const rect = canvas.getBoundingClientRect();
    ray.setFromCamera(
      {
        x: (2 * (e.clientX - rect.left)) / rect.width - 1,
        y: 1 - (2 * (e.clientY - rect.top)) / rect.height,
      },
      cam,
    );
    const hit = ray.intersectObjects(
      root.children.filter((m) => m.visible),
      false,
    )[0];
    api.onSelect(hit?.object?.userData.id ?? null);
  });
  refresh();
  fit();
  const api = {
    root,
    gl,
    cam,
    ctr,
    meshes,
    draw,
    fit,
    refresh,
    grid,
    canvas,
    scene,
    state,
    toggleWire() {
      wire = !wire;
      state();
      return wire;
    },
    busy() {
      return transform.dragging;
    },
  };
  return api;
}