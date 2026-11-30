import { convert, toMessages } from "../dist/index.js";

const element = (id) => document.getElementById(id);
function showResult() {
  const markdown = element("source").value;
  const target = element("target").value;
  const draft = target === "email";
  element("draft").hidden = element("batch").hidden = element("details").hidden = true;
  element("error").textContent = "";
  try {
    const result = draft ? convert(markdown, target) : toMessages(markdown, target);
    if (draft) {
      element("plain").textContent = result.text;
      element("html").textContent = result.html;
      element("draft").hidden = false;
    } else {
      element("messages").textContent = JSON.stringify(result.messages, null, 2);
      element("batch").hidden = false;
    }
    element("diagnostics").textContent = JSON.stringify(result.diagnostics, null, 2);
    element("details").hidden = false;
  } catch (error) {
    element("error").textContent = error.message;
  }
}
element("convert").addEventListener("click", showResult);
element("target").addEventListener("change", showResult);
showResult();
