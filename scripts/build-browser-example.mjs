import { build } from "esbuild";
import { readFile, writeFile } from "node:fs/promises";

const script = "examples/dist/browser.js";
await build({
  entryPoints: ["examples/browser.mjs"],
  outfile: script,
  bundle: true,
  format: "iife",
  minify: true,
  legalComments: "inline",
});

const template = await readFile("examples/browser.html", "utf8");
const code = await readFile(script, "utf8");
const licenses = await Promise.all(
  ["LICENSE", ...["marked", "marked-footnote", "entities"].map(
    (name) => "docs/licenses/" + name + ".txt"
  )].map((path) => readFile(path, "utf8"))
);
const standalone = template.replace('<script src="./dist/browser.js"></script>', () =>
  '<script type="application/json" id="licenses">' +
  JSON.stringify(licenses).replaceAll("<", "\\u003c") +
  "</script>\n<script>" + code.replace(/<\/script/gi, "<\\/script") + "</script>"
);
await writeFile("examples/dist/browser.html", standalone);
