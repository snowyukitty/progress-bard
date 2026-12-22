/* Offline QuickTime Animation writer. Only the caller's transparent canvas is encoded.
 * frame = i/fps, one sample per chunk, 32-bit ARGB, closed two-second GOPs.
 * Format references: Apple QuickTime File Format and
 * https://wiki.multimedia.cx/index.php/Apple_QuickTime_RLE
 */
(() => {
  "use strict";
  const zero = (n) => new Uint8Array(n);
  const tag = (s) => Uint8Array.from(s, (ch) => ch.charCodeAt(0));
  const u16 = (n) => Uint8Array.of(n >>> 8, n);
  const u32 = (n) => Uint8Array.of(n >>> 24, n >>> 16, n >>> 8, n);
  const list32 = (values) => {
    const data = zero(4 * values.length),
      v = new DataView(data.buffer);
    for (let i = 0; i < values.length; ++i) v.setUint32(i * 4, values[i]);
    return data;
  };
  function atom(name, ...pieces) {
    const out = zero(8 + pieces.reduce((n, p) => n + p.length, 0));
    out.set(u32(out.length));
    out.set(tag(name), 4);
    let k = 8;
    for (const p of pieces) {
      out.set(p, k);
      k += p.length;
    }
    return out;
  }
  function metadata(w, h, fps, sizes, offsets, sync) {
    const frames = sizes.length;
    const matrix = list32([65536, 0, 0, 0, 65536, 0, 0, 0, 1 << 30]);
    const timer = list32([fps, frames]);
    const mvhd = atom("mvhd", zero(12), timer, u32(65536), u16(256), zero(10), matrix, zero(24), u32(2));
    const tkhd = atom(
      "tkhd",
      u32(7),
      zero(8),
      u32(1),
      zero(4),
      u32(frames),
      zero(16),
      matrix,
      u32(w * 65536),
      u32(h * 65536),
    );
    const mdhd = atom("mdhd", zero(12), timer, zero(4));
    const handler = (type, sub) => atom("hdlr", zero(4), tag(type), tag(sub), zero(13));
    const vmhd = atom("vmhd", u32(1), u16(64), zero(6));
    const dinf = atom("dinf", atom("dref", zero(4), u32(1), atom("url ", u32(1))));
    const compressor = zero(32);
    compressor.set(tag("\x09Animation"));
    const rle = atom(
      "rle ",
      zero(6),
      u16(1),
      zero(4),
      tag("appl"),
      u32(0),
      u32(1024),
      u16(w),
      u16(h),
      u32(72 * 65536),
      u32(72 * 65536),
      zero(4),
      u16(1),
      compressor,
      u16(32),
      u16(65535),
    );
    const stbl = atom(
      "stbl",
      atom("stsd", zero(4), u32(1), rle),
      atom("stts", zero(4), u32(1), u32(frames), u32(1)),
      atom("stss", zero(4), u32(sync.length), list32(sync)),
      atom("stsc", zero(4), u32(1), u32(1), u32(1), u32(1)),
      atom("stsz", zero(8), u32(frames), list32(sizes)),
      atom("stco", zero(4), u32(frames), list32(offsets)),
    );
    const minf = atom("minf", vmhd, handler("dhlr", "url "), dinf, stbl);
    const mdia = atom("mdia", mdhd, handler("mhlr", "vide"), minf);
    return atom("moov", mvhd, atom("trak", tkhd, mdia));
  }

  // First and last changed rows delimit the frame. Within each changed row
  // use skip codes for untouched pixels, repeats for flat areas and literal
  // runs for antialiasing. The input and reference buffers share byte order.
  function encode(dst, w, h, rgba, prev) {
    const pixels = new Uint32Array(rgba.buffer, rgba.byteOffset, w * h);
    let first = 0,
      end = pixels.length;
    if (prev) {
      while (first < end && pixels[first] === prev[first]) ++first;
      if (first === end) return u32(4); // no changes
      while (pixels[end - 1] === prev[end - 1]) --end;
    }
    const y0 = Math.floor(first / w),
      y1 = Math.ceil(end / w);
    const data = new DataView(dst.buffer);
    data.setUint16(4, prev ? 8 : 0);
    let k = 6;
    if (prev) {
      data.setUint32(6, y0 * 65536);
      data.setUint32(10, (y1 - y0) * 65536);
      k = 14;
    }
    const color = (i) => {
      const j = i * 4;
      dst[k++] = rgba[j + 3];
      dst[k++] = rgba[j];
      dst[k++] = rgba[j + 1];
      dst[k++] = rgba[j + 2];
    };
    const skip = (n) => {
      while (n > 254) {
        dst[k++] = 255;
        dst[k++] = 0;
        n -= 254;
      }
      dst[k++] = n + 1;
    };
    for (let y = y0; y < y1; ++y) {
      const row = y * w;
      let i = row,
        right = row + w;
      if (prev) {
        while (i < right && pixels[i] === prev[i]) ++i;
        if (i === right) {
          dst[k++] = 1;
          dst[k++] = 255;
          continue;
        }
        while (pixels[right - 1] === prev[right - 1]) --right;
      }
      skip(i - row);
      while (i < right) {
        const a = i;
        if (prev && pixels[i] === prev[i]) {
          while (i < right && pixels[i] === prev[i]) ++i;
          dst[k++] = 0;
          skip(i - a);
        } else if (i + 1 < right && pixels[i] === pixels[i + 1]) {
          const stop = Math.min(i + 127, right);
          i += 2;
          while (i < stop && pixels[i] === pixels[a]) ++i;
          dst[k++] = 256 - (i - a);
          color(a);
        } else {
          const stop = Math.min(i + 127, right),
            count = k++;
          do {
            color(i++);
          } while (
            i < stop &&
            (!prev || pixels[i] !== prev[i]) &&
            (i + 1 === right || pixels[i] !== pixels[i + 1])
          );
          dst[count] = i - a;
        }
      }
      dst[k++] = 255;
    }
    dst[k++] = 0;
    data.setUint32(0, k);
    return dst.slice(0, k);
  }

  window.makeMOV = async function makeMOV({
    width,
    height,
    fps,
    duration,
    draw,
    onProgress = () => {},
    cancelled = () => false,
  }) {
    if (
      ![width, height, fps].every(Number.isInteger) ||
      Math.min(width, height, fps) < 1 ||
      Math.max(width, height) > 4096 ||
      width * height > 9000000 ||
      fps > 120 ||
      !Number.isFinite(duration) ||
      duration <= 0 ||
      typeof draw !== "function"
    )
      throw Error("Check frame size, rate and duration. Maximum 4096 px on either axis and 9 megapixels.");
    const frames = Math.max(1, Math.ceil(duration * fps - 1e-7));
    if (frames > 108000) throw Error("Over 108,000 frames. Use the local CLI for long films.");
    const ftyp = atom("ftyp", tag("qt  "), u32(512), tag("qt  "));
    const sizes = [],
      offsets = [],
      sync = [],
      parts = [];
    const canvas = document.createElement("canvas");
    canvas.width = width;
    canvas.height = height;
    const ctx = canvas.getContext("2d", { willReadFrequently: true });
    if (!ctx) throw Error("Cannot allocate a canvas. Reduce the output size.");
    // Every pixel costs at most one opcode plus four bytes, plus row delimiters.
    const scratch = zero(width * height * 5 + height * 2 + 15);
    let prev = null,
      bytes = 0,
      lastYield = performance.now();
    const check = () => {
      if (cancelled()) throw Error("Export cancelled.");
    };
    onProgress(0);
    try {
      for (let i = 0; i < frames; ++i) {
        check();
        draw(canvas, i / fps);
        if (canvas.width !== width || canvas.height !== height || ctx.isContextLost?.())
          throw Error("Canvas changed or graphics resources exhausted. Try a smaller size.");
        const rgba = ctx.getImageData(0, 0, width, height).data;
        const key = i % (fps * 2) === 0;
        if (key) sync.push(i + 1);
        const frame = encode(scratch, width, height, rgba, key ? null : prev);
        prev = new Uint32Array(rgba.buffer, rgba.byteOffset, width * height);
        offsets.push(ftyp.length + 8 + bytes);
        sizes.push(frame.length);
        bytes += frame.length;
        if (bytes > 384 * 1024 * 1024)
          throw Error("The movie exceeds 384 MiB. Reduce resolution or use the CLI.");
        parts.push(frame);
        if (performance.now() - lastYield >= 40) {
          onProgress((i + 1) / frames);
          await new Promise((resolve) => setTimeout(resolve, 0));
          lastYield = performance.now();
        }
      }
      check();
      const moov = metadata(width, height, fps, sizes, offsets, sync);
      const movie = new Blob([ftyp, u32(8 + bytes), tag("mdat"), ...parts, moov], {
        type: "video/quicktime",
      });
      onProgress(1);
      return movie;
    } finally {
      canvas.width = canvas.height = 1;
    }
  };
})();
