// glassicon for JavaScript: a thin wrapper over glassicon.wasm (the same
// renderer the CLI uses). Works in browsers, Node, Deno and Bun.
//
//   import { load } from "./glassicon.js";
//   const glassicon = await load(wasmBytesOrUrlOrModule);
//   const png = glassicon.render(
//     { "icon.json": jsonBytes, "Assets/logo.svg": svgBytes },
//     { size: 1024, appearance: "dark", mask: true },
//   ); // Uint8Array, a PNG

const APPEARANCES = { light: 0, dark: 1, tinted: 2 };

export async function load(source) {
  let instance;
  if (source instanceof WebAssembly.Module) {
    instance = await WebAssembly.instantiate(source, {});
  } else {
    let bytes = source;
    if (typeof source === "string" || source instanceof URL) {
      bytes = await (await fetch(source)).arrayBuffer();
    }
    ({ instance } = await WebAssembly.instantiate(bytes, {}));
  }
  const x = instance.exports;
  const encoder = new TextEncoder();

  const put = (bytes) => {
    const ptr = x.glassicon_alloc(bytes.length);
    new Uint8Array(x.memory.buffer, ptr, bytes.length).set(bytes);
    return ptr;
  };
  const output = () =>
    new Uint8Array(x.memory.buffer, x.glassicon_output_ptr(), x.glassicon_output_len()).slice();

  return {
    /** files: { path: Uint8Array | string }. Returns PNG bytes; throws on error. */
    render(files, { size = 1024, appearance = "light", mask = true } = {}) {
      x.glassicon_reset();
      for (const [path, data] of Object.entries(files)) {
        const p = encoder.encode(path);
        const d = typeof data === "string" ? encoder.encode(data) : new Uint8Array(data);
        const pp = put(p);
        const dp = put(d);
        const code = x.glassicon_add_file(pp, p.length, dp, d.length);
        x.glassicon_free(pp, p.length);
        x.glassicon_free(dp, d.length);
        if (code !== 0) throw new Error(new TextDecoder().decode(output()));
      }
      const code = x.glassicon_render(size, APPEARANCES[appearance] ?? 0, mask ? 1 : 0);
      const out = output();
      if (code !== 0) throw new Error(new TextDecoder().decode(out));
      return out;
    },
  };
}
