// An original, silent pixel-art rail journey. Background is preview only.
window.coast = (function () {
  const W = 640,
    H = 360,
    layer = () => {
      const c = document.createElement("canvas");
      c.width = W;
      c.height = H;
      return c;
    };
  let seed = 40627;
  const rand = () => (seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) / 4294967296;
  const base = layer(),
    front = layer();
  let g = base.getContext("2d");
  const r = (x, y, w, h, c) => {
    g.fillStyle = c;
    g.fillRect(Math.floor(x), Math.floor(y), Math.ceil(w), Math.ceil(h));
  };
  function grad(y, h, colors) {
    const l = g.createLinearGradient(0, y, 0, y + h);
    colors.forEach((c, i) => l.addColorStop(i / (colors.length - 1), c));
    r(0, y, W, h, l);
  }
  function line(x, y, X, Y, c, d = 1) {
    const n = Math.max(1, Math.abs(X - x), Math.abs(Y - y));
    for (let i = 0; i <= n; i++) r(x + ((X - x) * i) / n, y + ((Y - y) * i) / n, d, d, c);
  }
  function disc(x, y, rx, ry, c) {
    for (let i = -Math.floor(ry); i <= ry; i++) {
      let a = Math.sqrt(1 - (i / ry) ** 2) * rx;
      r(x - a, y + i, 2 * a, 1, c);
    }
  }
  grad(0, 190, ["#3d5292", "#967fb6", "#ee9ab0", "#ffb084", "#ffcd89", "#ffedaf"]);
  const glow = g.createRadialGradient(420, 141, 12, 420, 141, 138);
  glow.addColorStop(0, "#ffeda192");
  glow.addColorStop(1, "#ffbf8300");
  r(0, 0, W, 190, glow);
  for (let i = 0; i < 48; i++) {
    const x = rand() * W,
      y = rand() * 130,
      ww = rand() * 130 + 5;
    r(x, y, ww, 1, "#ffe5ac29");
    if (i % 2 === 0) r(x + 20, y + 2, ww * 0.38, 1, "#ffe5ac26");
  }
  function bank(x, y, w, h, cols) {
    for (let i = 0; i < w; i += 1 + Math.floor(rand() * 4)) {
      const m = Math.sin((i / w) * Math.PI),
        v = h * m * (0.65 + 0.25 * Math.sin(i / 23) + 0.23 * Math.cos(i / 8) + rand() * 0.13),
        a = Math.floor(x + i);
      r(a, y - v, 5, v + 1, cols[0]);
      r(a, y - v * 0.57, 5, v * 0.57 + 2, cols[1]);
      r(a, y + rand() * 2, 5, 1, cols[2]);
      if (rand() < 0.13) r(a - 8, y + 4 + rand() * 6, rand() * 29, 1, cols[2]);
    }
  }
  bank(-55, 67, 281, 46, ["#826da7", "#ad7fac", "#ffbb9e"]);
  bank(125, 76, 152, 14, ["#c585aa", "#e495ac", "#ffd3a4"]);
  bank(465, 85, 215, 45, ["#926ba0", "#bc7f9e", "#ffc5a1"]);
  bank(312, 108, 85, 7, ["#f7a58d", "#faac8f", "#ffdda2"]);
  bank(-70, 114, 220, 24, ["#df91a0", "#ef9e98", "#ffdaa2"]);
  disc(420, 143, 25, 25, "#fff6ca");
  for (let i = 0; i < 20; i++) r(335 + rand() * 170, 139 + rand() * 34, rand() * 45 + 4, 1, "#ffd0909c");
  r(0, 285, W, 75, "#292b50");
  grad(187, 100, ["#efae97", "#c28aa5", "#8675a4", "#596092", "#363e68"]);
  for (let i = 0; i < 1850; i++) {
    const y = rand() * 93 + 187,
      x = rand() * W;
    r(x, y, rand() * 17, 1, rand() > 0.5 ? "#ffdbba45" : "#564b8a3d");
    if (Math.abs(x - 420) < (y - 165) * (0.35 + rand() * 0.65))
      r(x, y, rand() * 21, 1, rand() > 0.38 ? "#ffdf9dc7" : "#fff9bc");
  }
  function hill(x, y, w, h, c, jag) {
    for (let i = 0; i < w; i++) {
      let v =
        h *
          Math.sin((i / w) * Math.PI) ** 0.81 *
          (0.85 + 0.13 * Math.cos(i / 31) + 0.09 * Math.sin(i / 10) + 0.04 * Math.cos(i / 5)) +
        rand() * jag;
      r(x + i, y - v, 1, v + 1, c);
    }
  }
  hill(-48, 191, 450, 49, "#b47894", 2);
  hill(466, 191, 267, 42, "#bc7e91", 2);
  hill(215, 194, 132, 16, "#8b6790", 1);
  hill(-140, 200, 407, 95, "#806095", 3);
  hill(502, 194, 295, 83, "#876193", 3);
  hill(-99, 218, 317, 96, "#584e80", 4);
  hill(539, 207, 270, 119, "#484679", 5);
  for (let j = 0; j < 2; j++)
    for (let i = 0; i < 123; i++) {
      const x = j === 0 ? rand() * 210 : 550 + rand() * 100,
        y = 181 + rand() * 31 - (j === 0 ? 210 - x : x - 550) * 0.22;
      const w = rand() * 11 + 4,
        h = rand() * 10 + 5,
        c = rand() > 0.8 ? "#c48b94" : "#70648b";
      r(x, y, w, h, c);
      r(x - 1, y - 2, w + 2, 3, "#4c4370");
      r(x + w * 0.65, y + 1, w * 0.35, h - 1, "#504974");
      for (let l = 0; l < w - 4; l += 4) r(x + l + 1, y + 2, 2, 2, rand() > 0.44 ? "#ffc693" : "#514575");
    }
  hill(-134, 243, 398, 69, "#353961", 6);
  hill(524, 247, 210, 65, "#35365b", 6);
  for (let i = 0; i < 6600; i++) {
    const x = rand() * W,
      y = rand() * H;
    r(x, y, 1, 1, rand() > 0.5 ? "#ffe5d115" : "#2c27500e");
  }
  g = front.getContext("2d");
  const steel = "#282b50",
    dark = "#181e39";
  for (let x = -50; x < W; x += 109) {
    r(x, 266, 16, 94, steel);
    r(x, 266, 5, 94, "#484068");
    r(x - 5, 266, 27, 13, dark);
    r(x - 3, 279, 23, 3, "#574564");
    line(x + 10, 292, x + 43, 266, steel, 4);
    line(x + 2, 292, x - 31, 266, steel, 4);
  }
  r(0, 261, W, 10, steel);
  r(0, 262, W, 2, "#955f77");
  r(0, 268, W, 4, dark);
  for (let i = 0; i < W; i += 7) {
    r(i, 258, 5, 3, dark);
    r(i, 258, 4, 1, "#b47781");
  }
  r(0, 257, W, 2, "#232039");
  for (let x = -30; x < W + 160; x += 150) {
    r(x, 160, 3, 103, steel);
    r(x + 2, 160, 1, 101, "#734969");
    r(x - 4, 166, 18, 2, steel);
    r(x + 4, 165, 2, 5, steel);
    r(x, 210, 26, 2, steel);
    line(x, 196, x + 18, 210, steel);
    r(x + 23, 210, 2, 6, steel);
    r(x, 196, 5, 2, steel);
    for (let j = 0; j < 150; j++) {
      const fall = Math.sin((j / 150) * Math.PI);
      r(x + j, 166 + fall * 10, 1, 1, "#3a3055");
      r(x + j, 168 + fall * 17, 1, 1, "#3a3055");
      r(x + j, 210 + fall * 3, 1, 1, steel);
      r(x + j, 215, 1, 1, steel);
    }
  }
  for (let i = 0; i < 210; i++) {
    const x = rand() * W,
      y = 305 + rand() * 59 - Math.pow(Math.abs(x - 319) / 318, 3) * 62;
    disc(x, y, rand() * 22 + 4, rand() * 20 + 6, "#181f3c");
  }
  for (let i = 0; i < 1100; i++) {
    let x = rand() * W,
      y = 320 + rand() * 55 - Math.pow(Math.abs(x - 319) / 318, 3) * 61;
    line(x, y, x + rand() * 9 - 4, y - rand() * 22, "#11192f", 2);
    if (i % 15 === 0) r(x, y - 19, 2, 3, "#e9897a");
  }
  function train(x) {
    const y = 224;
    for (let i = 0; i < 3; i++) {
      const a = x + i * 109;
      r(a - 3, y + 13, 6, 9, steel);
      r(a + 2, y + 26, 102, 4, dark);
      r(a + 4, y - 2, 99, 4, steel);
      r(a + 12, y - 4, 16, 3, "#786078");
      r(a + 62, y - 4, 24, 3, "#61516e");
      r(a, y + 2, 107, 24, "#cb4746");
      r(a + 1, y, 105, 5, "#ffac6b");
      r(a, y + 5, 107, 12, "#ffdfa4");
      r(a, y + 18, 107, 3, "#f06544");
      r(a, y + 24, 107, 2, "#672e48");
      for (let j = 0; j < 10; j++) {
        let xx = a + j * 10 + 5;
        r(xx, y + 6, 8, 10, steel);
        r(xx + 1, y + 7, 6, 8, (i + j) % 4 === 1 ? "#886078" : "#ffb961");
        r(xx + 1, y + 7, 6, 2, "#ffe69b");
        r(xx + 1, y + 13, 6, 2, "#a86356");
        if ((j + i) % 3) {
          r(xx + 2, y + 11, 2, 2, "#58364a");
          r(xx + 2, y + 13, 3, 2, "#58364a");
        }
        if (j === 1 || j === 8) {
          r(xx - 1, y + 4, 10, 20, "#ae4044");
          r(xx, y + 6, 8, 10, "#593852");
          r(xx + 1, y + 7, 6, 8, "#ffc578");
          r(xx + 4, y + 6, 1, 17, "#832f40");
        }
      }
      for (const j of [10, 20, 83, 93]) disc(a + j, y + 30, 3, 3, dark);
      if (i === 2) {
        r(a + 102, y + 4, 5, 13, steel);
        r(a + 103, y + 18, 4, 3, "#fff7ca");
        r(a + 106, y + 19, 11, 1, "#fff5a373");
      }
      if (i === 1) {
        line(a + 36, y - 2, a + 28, y - 6, steel);
        line(a + 28, y - 6, a + 39, y - 9, steel);
        r(a + 33, y - 9, 15, 1, steel);
      }
    }
  }
  return function (canvas, t) {
    if (canvas.width !== W) canvas.width = W;
    if (canvas.height !== H) canvas.height = H;
    g = canvas.getContext("2d");
    g.drawImage(base, 0, 0);
    for (let i = 1; i < 50; i++)
      r(420 + Math.sin(i * 82) * i * 0.87 + 3 * Math.sin(t * 2 + i), 190 + i, 2 + (i % 9), 1, "#fff5be");
    for (let i = 0; i < 6; i++) {
      const x = (272 + i * 13 - t * 5) % W,
        y = 96 + Math.sin(i * 3) * 10 + i * 3 + 3 * Math.sin(t + i),
        f = 2 * Math.sin(t * 4 + i);
      line(x - 4, y - f, x, y, "#543f60");
      line(x, y, x + 4, y - f, "#543f60");
    }
    train(Math.round(160 + Math.sin(t * 0.147 - 1.48) * 121));
    g.drawImage(front, 0, 0);
  };
})();
