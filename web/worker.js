// Python（Pyodide）を画面とは別に動かす。データはこの中で作り、どこにも送らない。
const PYODIDE = "https://cdn.jsdelivr.net/pyodide/v314.0.8/full/";

async function get(path) {
  const res = await fetch(path + "?v=__VERSION__");
  if (!res.ok) throw new Error(`${path}: HTTP ${res.status}`);
  return res;
}

async function load() {
  const [{ loadPyodide }, zip, source] = await Promise.all([
    import(PYODIDE + "pyodide.mjs"),
    get("jpsynth.zip").then((r) => r.arrayBuffer()),
    get("bridge.py").then((r) => r.text()),
  ]);
  const py = await loadPyodide({ indexURL: PYODIDE });
  py.FS.mkdirTree("/app");
  py.unpackArchive(zip, "zip", { extractDir: "/app" });
  py.FS.writeFile("/app/bridge.py", source);
  py.runPython("import sys; sys.path.insert(0, '/app')");
  return py.pyimport("bridge");
}

const ready = load();
ready.then(() => postMessage({ type: "ready" }), (e) => postMessage({ type: "failed", detail: String(e) }));

onmessage = async ({ data: { id, call, arg } }) => {
  let bridge;
  try {
    bridge = await ready;
  } catch {
    return; // failed を送ってある
  }
  try {
    if (call === "export") {
      const proxy = bridge.export(arg);
      const buffer = proxy.getBuffer("u8");
      const bytes = buffer.data.slice();
      buffer.release();
      proxy.destroy();
      postMessage({ type: "result", id, value: bytes }, [bytes.buffer]);
    } else {
      postMessage({ type: "result", id, value: JSON.parse(bridge[call](JSON.stringify(arg))) });
    }
  } catch (e) {
    // Python の例外は最後の行に「ValueError: 説明」とある
    const last = String(e.message ?? e).trim().split("\n").pop();
    postMessage({ type: "error", id, detail: last.replace(/^\w+Error: /, "") });
  }
};
