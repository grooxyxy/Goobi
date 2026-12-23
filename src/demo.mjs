// A small retro camera. All components remain individually editable.
export function demo(s) {
  const c = '#e6e3d4',
    dark = '#232935',
    jet = '#111722',
    silver = '#a1acb2',
    red = '#fc552e',
    amber = '#ff883d',
    teal = '#287b92';
  const put = (name, shape, color, size, position, rotation) =>
    s.create({ name, shape, size, position, color, rotation });
  const round = (n, h, x, y, z, w, t, d) => put(n, 'round', h, [w, t, d], [x, y, z]);
  const dial = (n, h, x, y, z, r, t) => put(n, 'cylinder', h, [r, t, r], [x, y, z]);
  const front = (n, h, x, y, z, r, t) => put(n, 'cylinder', h, [r, t, r], [x, y, z], [90, 0, 0]);
  round('Bodi', amber, 0, 1.22, 0, 4.28, 2.19, 1.39);
  round('Pelat bawah', c, 0, 0.14, 0, 4.24, 0.28, 1.37);
  round('Pelat atas', c, 0, 2.36, 0, 4.29, 0.61, 1.41);
  round('Sambungan', dark, 0, 2.062, 0, 4.21, 0.065, 1.36);
  round('Grip', dark, 1.72, 1.17, 0.635, 0.61, 1.74, 0.32);
  for (let i = 0; i < 4; i++)
    round('Tekstur ' + (i + 1), '#424a56', 1.54 + i * 0.12, 1.17, 0.802, 0.047, 1.47, 0.035);
  const lens = (n, h, z, r, t) => front(n, h, -0.22, 1.195, z, r, t);
  lens('Dudukan', jet, 0.738, 2.19, 0.17);
  lens('Ring aluminium', silver, 0.852, 2.07, 0.12);
  lens('Fokus', dark, 1.05, 1.96, 0.38);
  lens('Garis lensa', amber, 1.225, 1.976, 0.045);
  lens('Laras', jet, 1.303, 1.923, 0.13);
  lens('Bibiran', '#47515d', 1.378, 1.765, 0.045);
  lens('Optik luar', jet, 1.412, 1.69, 0.05);
  lens('Iris', teal, 1.445, 1.35, 0.055);
  lens('Diafragma', '#152c44', 1.48, 1.14, 0.046);
  lens('Kaca', '#101729', 1.52, 0.84, 0.06);
  front('Pantulan besar', '#a2f2ec', -0.427, 1.454, 1.56, 0.267, 0.025);
  front('Pantulan kecil', '#519bac', 0.04, 1.042, 1.559, 0.128, 0.026);
  round('Jendela bidik', dark, -1.48, 2.37, 0.706, 0.854, 0.399, 0.15);
  round('Kaca bidik', teal, -1.48, 2.37, 0.789, 0.623, 0.243, 0.051);
  round('Lampu kilat', silver, 1.37, 2.37, 0.708, 1.01, 0.374, 0.143);
  round('Diffuser', '#fff4d8', 1.37, 2.37, 0.789, 0.884, 0.27, 0.04);
  for (let i = 0; i < 6; i++)
    round('Kisi ' + (i + 1), c, 1.042 + 0.13 * i, 2.37, 0.815, 0.032, 0.216, 0.022);
  front('Indikator', red, 0.577, 2.367, 0.72, 0.145, 0.067);
  dial('Tombol dasar', dark, -1.43, 2.7, 0, 0.638, 0.105);
  dial('Rana', red, -1.43, 2.821, 0, 0.51, 0.162);
  dial('Dial dasar', silver, 1.416, 2.705, 0, 0.738, 0.12);
  dial('Dial', dark, 1.416, 2.802, 0, 0.699, 0.12);
  round('Marker', c, 1.416, 2.866, 0.185, 0.055, 0.02, 0.253);
  for (let i = 0; i < 3; i++)
    round(
      'Aksen ' + (i + 1),
      [red, '#ffd848', '#2f9eac'][i],
      -1.87 + 0.136 * i,
      1.793,
      0.701,
      0.124,
      0.42,
      0.045,
    );
  s.title = 'Kamera 01';
  s.selected = null;
  s.past = [];
  s.future = [];
}