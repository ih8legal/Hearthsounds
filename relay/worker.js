/** What runs at Cloudflare: the website's own files, and the relay beside them. See wrangler.toml. */
import { relay } from "./relay.js";

export default {
  fetch: async (request, env) => (await relay(request)) ?? env.ASSETS.fetch(request),
};
