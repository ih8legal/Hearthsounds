/** Opens the website the way a phone and a computer would, and prints what they show. Used by web.sh. */
import { createRequire } from "node:module";

const { chromium } = createRequire(process.env.PLAYWRIGHT + "/")("playwright");
const address = process.argv[2];

function print(name, picture) {
  console.log(`SHOT-BEGIN ${name}`);
  console.log(picture.toString("base64").replace(/.{2000}/g, "$&\n"));
  console.log("SHOT-END");
}

// CI has no graphics card.
const browser = await chromium.launch({ args: ["--use-angle=swiftshader", "--enable-unsafe-swiftshader"] });
let problems = 0;
for (const [name, options] of Object.entries({
  "web-phone": { viewport: { width: 412, height: 915 }, isMobile: true, hasTouch: true },
  "web-computer": { viewport: { width: 1280, height: 800 }, colorScheme: "dark" },
})) {
  const page = await (await browser.newContext(options)).newPage();
  page.on("pageerror", (e) => { problems++; console.log(`ERROR on ${name}: ${e}`); });
  page.on("console", (m) => { if (m.type() === "error") console.log(`${name} says: ${m.text()}`); });
  await page.goto(address);
  // Compose draws on one canvas. It can be hidden in a shadow tree.
  const drawn = await page
    .waitForFunction(
      () => {
        const inside = (root) => [...root.querySelectorAll("*")].some((e) => e.matches("canvas") || (e.shadowRoot && inside(e.shadowRoot)));
        return inside(document);
      },
      null,
      { timeout: 60_000 },
    )
    .catch(() => null);
  if (!drawn) {
    problems++;
    console.log(`Nothing was drawn on ${name}: ${await page.content()}`);
  }
  await page.waitForTimeout(3_000);
  print(name, await page.screenshot({ type: "jpeg", quality: 60 }));
}
await browser.close();
process.exit(problems ? 1 : 0);
