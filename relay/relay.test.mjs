import assert from "node:assert/strict";
import { test } from "node:test";
import { relay } from "./relay.js";

const KEY = "c349a6a56ea0e52fa4c3bdd351f05537";
const PART = `/game/c3/49/${KEY}/100-299`;

/** Servers that answer with these, one after the other, and remember what they were asked. */
function servers(...answers) {
  const asked = [];
  const fetch = async (url, options) => {
    asked.push({ url, range: options?.headers?.Range });
    const answer = answers.shift();
    if (answer instanceof Error) throw answer;
    return answer;
  };
  return { fetch, asked };
}

const part = (range = "bytes 100-299/5000", status = 206) => new Response("bytes", { status, headers: { "Content-Range": range } });
const ask = (path, fetch, { method = "GET", site = "same-origin" } = {}) =>
  relay(new Request("https://example.com" + path, { method, headers: site ? { "Sec-Fetch-Site": site } : {} }), fetch);

test("hands on the part that was asked for", async () => {
  const { fetch, asked } = servers(part());
  const answer = await ask(PART, fetch);
  assert.equal(answer.status, 200);
  assert.equal(await answer.text(), "bytes");
  assert.match(answer.headers.get("Cache-Control"), /immutable/);
  assert.deepEqual(asked, [{ url: `https://us.cdn.blizzard.com/tpr/hs/data/c3/49/${KEY}`, range: "bytes=100-299" }]);
});

test("asks the next server if one fails, sends everything or sends another part", async () => {
  for (const wrong of [new Error("no answer"), part("", 200), part("bytes 0-299/5000"), part("", 503)]) {
    const { fetch, asked } = servers(wrong, part());
    assert.equal((await ask(PART, fetch)).status, 200);
    assert.match(asked[1].url, /^https:\/\/level3\.ssl\.blizzard\.com\//);
  }
});

test("tells a missing file from servers that don't answer", async () => {
  assert.equal((await ask(PART, servers(part("", 404), part("", 403)).fetch)).status, 404);
  assert.equal((await ask(PART, servers(part("", 404), new Error("no answer")).fetch)).status, 502);
});

test("hands on pictures", async () => {
  const { fetch, asked } = servers(new Response("webp"));
  const answer = await ask("/art/512x/EX1_298.webp", fetch);
  assert.equal(answer.headers.get("Content-Type"), "image/webp");
  assert.equal(asked[0].url, "https://art.hearthstonejson.com/v1/512x/EX1_298.webp");
  assert.equal((await ask("/art/512x/NO.webp", servers(new Response("", { status: 404 })).fetch)).status, 404);
});

test("can't be used for anything else", async () => {
  const { fetch, asked } = servers();
  const refused = {
    "/game/https://example.com/0-9": 404,
    [`/game/aa/49/${KEY}/0-9`]: 404,
    [`/game/c3/49/${KEY}`]: 404,
    [`/game/c3/49/${KEY}/9-0`]: 416,
    [`/game/c3/49/${KEY}/0-99999999`]: 416,
    "/art/../v1/EX1_298.webp": undefined,
    "/art/512x/a/b.webp": 404,
    "/art/512x/%2e%2e%2fsecret.webp": 404,
  };
  for (const [path, status] of Object.entries(refused)) assert.equal((await ask(path, fetch))?.status, status, path);
  assert.equal((await ask(PART, fetch, { method: "POST" })).status, 405);
  for (const site of ["cross-site", "same-site", "none", null]) assert.equal((await ask(PART, fetch, { site })).status, 403);
  assert.equal(asked.length, 0);
});

test("leaves the website's own files alone", async () => {
  assert.equal(await ask("/index.html"), null);
  assert.equal(await ask("/"), null);
});
