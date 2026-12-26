/**
 * Hands parts of the game's files and HearthstoneJSON's pictures through to the website.
 *
 * A page may only read files from servers that allow it, and these two don't say that they do. The app isn't a page, so
 * it asks them directly. Nothing is kept here, and nobody can use this to read anything else. It only answers its own
 * website. A program can pretend to be that, so this only keeps other websites from using it, and simple visitors.
 *
 * - /game/ab/cd/abcd…/100-299 are the bytes 100 to 299 of one of the game's files
 * - /art/512x/EX1_298.webp is a card's art
 */

/** The same servers as in the card list. */
const GAME = ["https://us.cdn.blizzard.com/tpr/hs/data/", "https://level3.ssl.blizzard.com/tpr/hs/data/"];
const ART = "https://art.hearthstonejson.com/v1/";

const GAME_PATH = /^\/game\/(([0-9a-f]{2})\/([0-9a-f]{2})\/\2\3[0-9a-f]{28})\/(\d{1,12})-(\d{1,12})$/;
const ART_PATH = /^\/art\/((?:256x|512x)\/[A-Za-z0-9_]+\.webp|render\/latest\/enUS\/512x\/[A-Za-z0-9_]+\.png)$/;

/** The largest thing in one piece is a figure on a diamond card, with about 6 MB. */
const MOST = 16 * 1024 * 1024;

const FOREVER = "public, max-age=31536000, immutable";
const DAY = "public, max-age=86400";

/** @returns the answer, or null if the address isn't one for the relay */
export async function relay(request, fetch = globalThis.fetch) {
  const { pathname } = new URL(request.url);
  if (!pathname.startsWith("/game/") && !pathname.startsWith("/art/")) return null;
  if (request.method !== "GET") return refuse(405, "Only GET");
  // Every browser says whether the page that asks comes from here too.
  if (request.headers.get("Sec-Fetch-Site") !== "same-origin") return refuse(403, "Only for this website");

  const game = GAME_PATH.exec(pathname);
  if (game) return gameFile(game[1], Number(game[4]), Number(game[5]), fetch);
  const art = ART_PATH.exec(pathname);
  if (art) return picture(art[1], fetch);
  return refuse(404, "No such file");
}

async function gameFile(path, first, last, fetch) {
  if (last < first || last - first >= MOST) return refuse(416, "Not a part that the app would ask for");
  let missing = true;
  for (const server of GAME) {
    try {
      const answer = await fetch(server + path, { headers: { Range: `bytes=${first}-${last}` } });
      // A server that ignores the range would send all of the file, which can be over 50 MB.
      const right = answer.status === 206 && (answer.headers.get("Content-Range") ?? "").startsWith(`bytes ${first}-${last}/`);
      if (right) return passOn(answer, "application/octet-stream", FOREVER);
      await answer.body?.cancel();
      // Some servers say 403 for a file they don't have.
      if (![403, 404, 410].includes(answer.status)) missing = false;
    } catch {
      missing = false; // It didn't answer, so ask the next one.
    }
  }
  return missing ? refuse(404, "Blizzard's servers don't have this file") : refuse(502, "Blizzard's servers don't answer");
}

async function picture(path, fetch) {
  try {
    const answer = await fetch(ART + path);
    if (answer.ok) return passOn(answer, path.endsWith(".png") ? "image/png" : "image/webp", DAY);
    await answer.body?.cancel();
    return answer.status === 404 ? refuse(404, "There is no such picture") : refuse(502, "HearthstoneJSON doesn't answer");
  } catch {
    return refuse(502, "HearthstoneJSON doesn't answer");
  }
}

const passOn = (answer, type, keep) =>
  new Response(answer.body, { headers: { "Content-Type": type, "Cache-Control": keep, "X-Content-Type-Options": "nosniff" } });

const refuse = (status, why) => new Response(why, { status, headers: { "Content-Type": "text/plain", "Cache-Control": "no-store" } });
