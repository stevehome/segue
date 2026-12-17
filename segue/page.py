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
<button id="make" disabled>Make</button>
<p id="status"></p>
<div id="result"></div>
<script>
const token = new URLSearchParams(location.search).get("t");
const $ = id => document.getElementById(id);
let file = null;
function pick(f) { file = f; $("picked").textContent = f.name; $("make").disabled = false; }
$("drop").onclick = () => $("file").click();
$("file").onchange = e => pick(e.target.files[0]);
$("drop").ondragover = e => { e.preventDefault(); $("drop").classList.add("over"); };
$("drop").ondragleave = () => $("drop").classList.remove("over");
$("drop").ondrop = e => { e.preventDefault(); $("drop").classList.remove("over"); pick(e.dataTransfer.files[0]); };
$("make").onclick = async () => {
  const q = new URLSearchParams({ t: token, filename: file.name });
  for (const k of ["brand", "platform", "title", "name", "role"]) q.set(k, $(k).value);
  $("make").disabled = true; $("result").innerHTML = "";
  $("status").textContent = "Sending your video...";
  const r = await fetch("/make?" + q, { method: "POST", body: file });
  const started = await r.json();
  if (!r.ok) { $("make").disabled = false; $("status").textContent = started.error; return; }
  const timer = setInterval(async () => {
    const s = await (await fetch(`/status?t=${token}&job=${started.job}`)).json();
    if (s.state === "running") { $("status").textContent = s.message; return; }
    clearInterval(timer);
    $("make").disabled = false;
    if (s.state === "error") { $("status").textContent = s.message; return; }
    $("status").textContent = "Done.";
    $("result").innerHTML = s.files.map(f => f.split("?")[0].endsWith(".mp4")
      ? `<video controls src="${f}"></video><p><a href="${f}" download>Download</a></p>`
      : `<p><a href="${f}" download>${f.split("/").pop().split("?")[0]}</a></p>`).join("");
  }, 1000);
};
</script>
"""
