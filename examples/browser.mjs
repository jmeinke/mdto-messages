import {convert} from "../dist/index.js";
function showDraft() {
  const result = convert(document.querySelector("#source").value, "email");
  document.querySelector("#plain").textContent = result.text;
  document.querySelector("#html").textContent = result.html;
}
document.querySelector("#convert").addEventListener("click", showDraft);
showDraft();
