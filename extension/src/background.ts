// Service worker: routes messages from the popup to the local service (plan §12.1). Holds no rules.
import { callService, type ApiRequest } from "./messages";

chrome.runtime.onMessage.addListener((msg: ApiRequest, sender, reply) => {
  if (msg?.type !== "api" || sender.id !== chrome.runtime.id) return false;
  callService(msg).then(reply);
  return true; // keep the channel open for the async reply
});
