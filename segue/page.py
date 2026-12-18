"""The one page of `segue ui`."""

PAGE = """<!doctype html>
<meta charset="utf-8">
<title>segue</title>
<style>
  body { font: 16px system-ui, sans-serif; max-width: 640px; margin: 2rem auto; padding: 0 1rem; }
  #drop { border: 2px dashed #888; border-radius: 8px; padding: 2rem; text-align: center; cursor: pointer; }
  #drop.over { border-color: #7C5CFF; background: #f4f1ff; }
  label { display: block; margin-top: 1rem; }
  label.check { margin-top: .3rem; }
  input[type=text], select { width: 100%; padding: .4rem; box-sizing: border-box; }
  button { margin-top: 1.5rem; padding: .6rem 1.4rem; font-size: 1rem; }
  video { width: 100%; margin-top: 1rem; }
</style>
<h1>segue</h1>
<div id="models" hidden>
  <p>One-time download before your first video: <span id="needed"></span>.</p>
  <button id="download">Download</button>
</div>
<div id="drop">Drop a video here, or click to choose one<input id="file" type="file" accept="video/*" hidden></div>
<p id="picked"></p>
<label>Brand <select id="brand">{{BRANDS}}</select></label>
<details id="newbrand">
  <summary>Create a brand</summary>
  <label>Brand name <input type="text" id="brandname"></label>
  <label>Accent colour <input type="color" id="accent" value="#7c5cff"></label>
  <label>Logo (optional) <input type="file" id="logo" accept="image/*"></label>
  <label>End card headline <input type="text" id="headline"></label>
  <label>End card link, e.g. yoursite.com <input type="text" id="cta"></label>
  <button id="savebrand">Save brand</button>
</details>
<fieldset id="platforms"><legend>Where is it going? (tick as many as you like)</legend>{{PLATFORMS}}</fieldset>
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
let ready = false;
function busy(on) { $("make").disabled = $("preview").disabled = on || !file || !ready; }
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
function finished(id) {
  return new Promise(resolve => {
    const timer = setInterval(async () => {
      const s = await (await fetch(`/status?t=${token}&job=${id}`)).json();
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
  const s = await finished(job);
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
    for (const k of ["brand", "title", "name", "role"]) q.set(k, $(k).value);
    const chosen = [...document.querySelectorAll("#platforms input:checked")].map(i => i.value);
    if (!chosen.length) throw new Error("Tick at least one place it is going.");
    q.set("platform", chosen.join(","));
    if (preview) q.set("preview", "1");
    for (const i of $("words").querySelectorAll("input"))
      if (i.value.trim()) q.append("fix", `${i.dataset.heard}=${i.value.trim()}`);
    await post("/make", q);
    const s = await finished(job);
    if (s.state === "error") throw new Error(s.message);
    $("status").textContent = `Done. Saved in ${s.folder}`;
    $("result").innerHTML = s.files.map(f => f.split("?")[0].endsWith(".mp4")
      ? `<video controls src="${f}"></video><p><a href="${f}" download>Download</a></p>`
      : `<p><a href="${f}" download>${f.split("/").pop().split("?")[0]}</a></p>`).join("");
  } catch (e) { $("status").textContent = e.message; }
  busy(false);
}
async function checkModels() {
  const { missing } = await (await fetch(`/models?t=${token}`)).json();
  ready = !missing.length;
  $("models").hidden = ready;
  $("needed").textContent = missing.join(" and ");
  busy(false);
}
$("download").onclick = async () => {
  $("download").disabled = true;
  try {
    const { job: id } = await post("/setup", { t: token });
    const s = await finished(id);
    if (s.state === "error") throw new Error(s.message);
    $("status").textContent = "Downloaded.";
  } catch (e) { $("status").textContent = e.message; }
  $("download").disabled = false;
  checkModels();
};
checkModels();
$("savebrand").onclick = async () => {
  const logo = $("logo").files[0];
  const q = { t: token, name: $("brandname").value, accent: $("accent").value,
              headline: $("headline").value, cta: $("cta").value, filename: logo ? logo.name : "" };
  try {
    const { brand } = await post("/brand", q, logo || "");
    $("brand").add(new Option(brand, brand, true, true));
    $("newbrand").open = false;
    $("status").textContent = `Saved the brand ${brand}.`;
  } catch (e) { $("status").textContent = e.message; }
};
$("make").onclick = () => run(false);
$("preview").onclick = () => run(true);
</script>
"""
