/**
 * The website on this computer: `node relay/serve.mjs <folder> [port]`. It has the same relay as the real one, and other
 * computers can't reach it.
 */
import { createServer } from "node:http";
import { readFile } from "node:fs/promises";
import { extname, join, normalize, resolve, sep } from "node:path";
import { Readable } from "node:stream";
import { relay } from "./relay.js";

const [folder, port = "8080"] = process.argv.slice(2);
if (!folder) throw new Error("Which folder? See the top of this file.");
const root = resolve(folder);
const TYPES = { ".html": "text/html", ".js": "text/javascript", ".mjs": "text/javascript", ".wasm": "application/wasm", ".css": "text/css", ".json": "application/json", ".svg": "image/svg+xml", ".png": "image/png", ".webp": "image/webp", ".ttf": "font/ttf", ".xml": "text/xml", ".webmanifest": "application/manifest+json" };

async function file(pathname) {
  const path = join(root, normalize(decodeURIComponent(pathname)));
  if (path !== root && !path.startsWith(root + sep)) return new Response("No", { status: 403 });
  try {
    const name = pathname.endsWith("/") ? join(path, "index.html") : path;
    return new Response(await readFile(name), { headers: { "Content-Type": TYPES[extname(name)] ?? "application/octet-stream", "Cache-Control": "no-cache" } });
  } catch {
    return new Response("Not here", { status: 404 });
  }
}

createServer(async (incoming, outgoing) => {
  try {
    const request = new Request(`http://localhost:${port}${incoming.url}`, { method: incoming.method, headers: incoming.headers });
    const answer = (await relay(request)) ?? (await file(new URL(request.url).pathname));
    outgoing.writeHead(answer.status, Object.fromEntries(answer.headers));
    if (answer.body) Readable.fromWeb(answer.body).on("error", () => outgoing.destroy()).pipe(outgoing);
    else outgoing.end();
  } catch (e) {
    console.error(incoming.url, e);
    if (!outgoing.headersSent) outgoing.writeHead(500);
    outgoing.end();
  }
}).listen(Number(port), "localhost", () => console.log(`http://localhost:${port}`));
