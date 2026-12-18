"""The one page of `segue ui`."""

PAGE = """<!doctype html>
<meta charset="utf-8">
<title>segue</title>
<style>
  body { font: 16px system-ui, sans-serif; max-width: 640px; margin: 2rem auto; padding: 0 1rem; }
  #drop { border: 2px dashed #888; border-radius: 8px; padding: 2rem; text-align: center; cursor: pointer; }
  #drop.over { border-color: #7C5CFF; background: #f4f1ff; }
  label { display: block; margin-top: 1rem; }
  input[type=text], select { width: 100%; padding: .4rem; box-sizing: border-box; }
  button { margin-top: 1.5rem; padding: .6rem 1.4rem; font-size: 1rem; }
  video { width: 100%; margin-top: 1rem; }
</style>
<h1>segue</h1>
<div id="drop">Drop a video here, or click to choose one<input id="file" type="file" accept="video/*" hidden></div>
<p id="picked"></p>
<label>Brand <select id="brand">{{BRANDS}}</select></label>
<label>Where is it going? <select id="platform">{{PLATFORMS}}</select></label>
<label>Title (first 3 seconds) <input type="text" id="title"></label>
<label>Speaker's name <input type="text" id="name"></label>
<label>Speaker's role <input type="text" id="role"></label>
<div id="review" hidden>
  <p>These words look unusual. Type the right spelling, or leave it as it is.</p>
  <div id="words"></div>
</div>
<button id="make" disabled>Make</button>
<button id="preview" disabled>Preview (first 5 seconds)</button>
<p id="status"></p>
<div id="result"></div>
<script>
const token = new URLSearchParams(location.search).get("t");
const $ = id => document.getElementById(id);
let file = null, job = null;
function busy(on) { $("make").disabled = $("preview").disabled = on; }
function pick(f) {
  file = f; job = null; $("review").hidden = true; $("result").innerHTML = "";
  $("picked").textContent = f.name; busy(false);
}
$("drop").onclick = () => $("file").click();
$("file").onchange = e => pick(e.target.files[0]);
$("drop").ondragover = e => { e.preventDefault(); $("drop").classList.add("over"); };
$("drop").ondragleave = () => $("drop").classList.remove("over");
$("drop").ondrop = e => { e.preventDefault(); $("drop").classList.remove("over"); pick(e.dataTransfer.files[0]); };

async function post(path, q, body) {
  const r = await fetch(`${path}?${new URLSearchParams(q)}`, { method: "POST", body });
  const data = await r.json();
  if (!r.ok) throw new Error(data.error);
  return data;
}
function finished() {
  return new Promise(resolve => {
    const timer = setInterval(async () => {
      const s = await (await fetch(`/status?t=${token}&job=${job}`)).json();
      if (s.state === "running") { $("status").textContent = s.message; return; }
      clearInterval(timer); resolve(s);
    }, 1000);
  });
}
function showWords(words) {
  $("words").replaceChildren(...words.map(w => {
    const label = document.createElement("label"), input = document.createElement("input");
    input.type = "text"; input.placeholder = input.dataset.heard = w;
    label.append(w + " ", input);
    return label;
  }));
  $("review").hidden = false;
}
async function transcribe() {
  $("status").textContent = "Sending your video...";
  job = (await post("/upload", { t: token, filename: file.name }, file)).job;
  const s = await finished();
  if (s.state === "error") { job = null; throw new Error(s.message); }
  if (s.unusual.length) {
    showWords(s.unusual);
    $("status").textContent = "Check the words below, then press Make or Preview.";
    return false;
  }
  return true;
}
async function run(preview) {
  busy(true); $("result").innerHTML = "";
  try {
    if (!job && !await transcribe()) return busy(false);
    const q = new URLSearchParams({ t: token, job });
    for (const k of ["brand", "platform", "title", "name", "role"]) q.set(k, $(k).value);
    if (preview) q.set("preview", "1");
    for (const i of $("words").querySelectorAll("input"))
      if (i.value.trim()) q.append("fix", `${i.dataset.heard}=${i.value.trim()}`);
    await post("/make", q);
    const s = await finished();
    if (s.state === "error") throw new Error(s.message);
    $("status").textContent = "Done.";
    $("result").innerHTML = s.files.map(f => f.split("?")[0].endsWith(".mp4")
      ? `<video controls src="${f}"></video><p><a href="${f}" download>Download</a></p>`
      : `<p><a href="${f}" download>${f.split("/").pop().split("?")[0]}</a></p>`).join("");
  } catch (e) { $("status").textContent = e.message; }
  busy(false);
}
$("make").onclick = () => run(false);
$("preview").onclick = () => run(true);
</script>
"""
