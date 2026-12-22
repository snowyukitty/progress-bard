/* Progress Bard | Browser and Node share the canvas renderer embedded in index.html. */
function makeFrameHandler(engine, makeCanvas) {
  if (!engine || typeof engine.render !== "function") {
    throw new Error("Missing window.ProgressBard.render in index.html");
  }
  const frame = makeCanvas(1, 1);
  let project, width, height, strip, y, crop, plan;
  return function handle(msg) {
    switch (msg.op) {
      case "demo": return engine.demo;
      case "dense": return engine.dense;
      case "plan": return plan;
      case "draft": return engine.suggest(engine.cues(msg.text), msg.duration, msg.count);
      case "check": {
        const p = msg.project;
        engine.validate(p.chapters, p.duration);
        for (const [key, table] of [["type", engine.styles], ["palette", engine.palettes]]) {
          if (p[key] === undefined) continue;
          if (!Object.keys(table).includes(p[key])) {
            throw new Error(key + " must be one of " + Object.keys(table).join(", "));
          }
        }
        return true;
      }
      case "parse":
        if (!engine.parse) throw new Error("This build cannot parse TXT chapter lists. Use a JSON project.");
        return engine.parse(msg.text, msg.duration);
      case "init":
        ({project, width, height, strip, y} = msg);
        plan = [];
        crop = strip < height ? makeCanvas(width, strip) : null;
        return true;
      case "frame": {
        plan = engine.render(frame, project, msg.time, width, height).plan || [];
        if (frame.width !== width || frame.height !== height) {
          throw new Error("The renderer returned unexpected frame dimensions.");
        }
        if (msg.raw) {
          return frame.getContext("2d").getImageData(0, y, width, strip).data;
        }
        if (crop) {
          const ctx = crop.getContext("2d");
          ctx.clearRect(0, 0, width, strip);
          ctx.drawImage(frame, 0, y, width, strip, 0, 0, width, strip);
        }
        const png = (crop || frame).toDataURL("image/png").split(",")[1];
        if (!png) throw new Error("PNG encoding failed. Check the requested frame size.");
        return png;
      }
      default: throw new Error("Unknown rendering command.");
    }
  };
}

if (typeof module !== "undefined" && module.exports) {
  const {readFileSync} = require("node:fs");
  const {createInterface} = require("node:readline");
  const {createCanvas} = require("@napi-rs/canvas");
  const html = readFileSync(process.argv[2], "utf8");
  const engine = html.match(/<script\b[^>]*\sid\s*=\s*["']engine["'][^>]*>([\s\S]*?)<\/script\s*>/i);
  if (!engine) throw new Error('Missing <script id="engine"> in index.html');
  const win = {devicePixelRatio: 1};
  // Run only the trusted engine bundled with this CLI. Project data stays JSON.
  new Function("window", engine[1])(win);
  const handle = makeFrameHandler(win.ProgressBard, createCanvas);
  const lines = createInterface({input: process.stdin, terminal: false});
  lines.on("line", (line) => {
    try {
      const msg = JSON.parse(line);
      const result = handle(msg);
      if (msg.raw) process.stdout.write(Buffer.from(result.buffer, result.byteOffset, result.byteLength));
      else process.stdout.write(JSON.stringify(result) + "\n");
    } catch (e) {
      console.error(e.message);
      process.exit(1);
    }
  });
}
