// WP A13: each line class, SourceBox diff, the ContestPanel state machine, GapsPanel, the TruthView flow.
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { ContestOut, GapList, Job, Provenance, ResumeLine } from "@shared/types";
import prov from "../../test/fixtures/provenance.json";
import jobDetail from "../../test/fixtures/job_detail.json";
import { ContestPanel } from "./ContestPanel";
import { GapsPanel } from "./GapsPanel";
import { SourceBox, footerText } from "./SourceBox";
import { TruthLine } from "./TruthLine";
import { TruthView, groupBySection, stillNeedText } from "./TruthView";

const P = prov as unknown as Provenance;
const job = (jobDetail as unknown as { job: Job }).job;
const line = (n: number): ResumeLine => P.lines.find((l) => l.lineNo === n)!;

let root: Root | null = null;
let host: HTMLElement | null = null;
function mount(el: React.ReactElement): HTMLElement {
  host = document.createElement("div");
  document.body.appendChild(host);
  root = createRoot(host);
  act(() => root!.render(el));
  return host;
}
const flush = async () => { for (let i = 0; i < 4; i++) await act(async () => { await new Promise((r) => setTimeout(r, 0)); }); };
const q = (id: string) => host!.querySelector(`[data-testid="${id}"]`);
const text = (id: string) => q(id)?.textContent ?? null;
const click = (id: string) => act(async () => (q(id) as HTMLElement).click());
const setValue = (id: string, v: string) =>
  act(async () => {
    const el = q(id) as HTMLTextAreaElement | HTMLSelectElement | HTMLInputElement;
    const proto = Object.getPrototypeOf(el);
    Object.getOwnPropertyDescriptor(proto, "value")!.set!.call(el, v);
    el.dispatchEvent(new Event(el.tagName === "SELECT" ? "change" : "input", { bubbles: true }));
  });
const json = (b: unknown, status = 200) => new Response(JSON.stringify(b), { status });

afterEach(() => {
  act(() => root?.unmount());
  host?.remove();
  root = host = null;
  vi.unstubAllGlobals();
});

describe("TruthLine", () => {
  const noop = () => {};
  const render = (l: ResumeLine) =>
    mount(<TruthLine line={l} removeEst={0.04} onRemove={noop} onReplace={noop} onContest={noop} />);

  it("traced: green class and the source file, no buttons", () => {
    render(line(0));
    expect(q("truth-line-0")?.className).toContain("line-traced");
    expect(text("truth-line-0-source")).toBe("Source · Master_Resume.md");
    expect(host!.querySelectorAll("button").length).toBe(0);
  });

  it("reworded: blue class, keyword in bold, a source box", () => {
    render(line(1));
    expect(q("truth-line-1")?.className).toContain("line-reworded");
    expect(q("truth-line-1")?.querySelector("b")?.textContent).toBe("FastAPI");
    expect(q("truth-line-1-source")).not.toBeNull();
  });

  it("no source: red class, the block sentence and the three actions with the estimate", () => {
    render(line(2));
    expect(q("truth-line-2")?.className).toContain("line-red");
    expect(text("truth-line-2")).toContain("No source in your Master Resume or lane files. Download is blocked.");
    expect(text("truth-remove-2")).toBe("Remove line · est. $0.04");
    expect(text("truth-replace-2")).toBe("Replace with closest true bullet");
    expect(text("truth-contest-2")).toBe("I have this experience");
  });
});

describe("SourceBox", () => {
  it("strikes the old words, marks the new ones and assembles the footer", () => {
    mount(<SourceBox line={line(1)} />);
    expect(q("truth-line-1-diff")?.querySelector("del")?.textContent).toBe("Python");
    expect(q("truth-line-1-diff")?.querySelector("ins")?.textContent).toBe("Python and FastAPI");
    expect(text("truth-line-1-footer")).toBe("Wording only · number unchanged · keyword added");
  });
  it("footer drops the claims that do not hold", () => {
    expect(footerText({ numbersOk: true, keywordsAdded: [] })).toBe("Wording only · number unchanged");
    expect(footerText({ numbersOk: false, keywordsAdded: ["A", "B"] })).toBe("A number differs from the source · keywords added");
  });
});

describe("GapsPanel", () => {
  it("shows None open when nothing is open", () => {
    const g: GapList = { gaps: [{ key: "req:1", requirement: "HL7", suggestion: "x", status: "contested", contestId: 1 }] };
    mount(<GapsPanel gaps={g} error={null} onRetry={() => {}} onContest={() => {}} />);
    expect(text("gaps-none")).toBe("None open");
  });
  it("lists an open gap with its suggestion and a Contest this gap button", () => {
    const onContest = vi.fn();
    const g: GapList = { gaps: [{ key: "req:ab12", requirement: "HL7/FHIR", suggestion: "Mention it as something you are learning.", status: "open", contestId: null }] };
    mount(<GapsPanel gaps={g} error={null} onRetry={() => {}} onContest={onContest} />);
    expect(text("gap-req:ab12")).toContain("Mention it as something you are learning.");
    act(() => (q("gap-contest-req:ab12") as HTMLElement).click());
    expect(onContest).toHaveBeenCalledWith("req:ab12");
  });
  it("gaps load failure shows the error and Retry calls onRetry", () => {
    const onRetry = vi.fn();
    mount(<GapsPanel gaps={null} error="boom" onRetry={onRetry} onContest={() => {}} />);
    expect(text("gaps-error")).toContain("boom");
    expect(q("gaps-none")).toBeNull();
    const btn = Array.from(document.querySelectorAll("button")).find((b) => b.textContent === "Retry");
    act(() => (btn as HTMLElement).click());
    expect(onRetry).toHaveBeenCalledTimes(1);
  });
});

const SECTIONS = { sections: [{ key: "master:globex", heading: "Globex Labs — Software Engineer", kind: "role" }] };
const WHAT = "Parsed HL7 v2 messages and mapped them to FHIR resources";
const out = (o: Partial<ContestOut>): ContestOut => ({
  id: 5, result: "match", matchedPath: "02_Resume_System/Master_Resume.md", matchedText: "Built X.",
  proposedAddition: null, reason: null, numberProblems: [], llmCallIds: [], ...o,
});

/** Route-based fetch mock. `contest` and `confirm` return a Response (or throw). */
function api(contest: () => Response, confirm: () => Response = () => json({ provenance: P, twinChange: null })) {
  const calls: { url: string; body: unknown }[] = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    calls.push({ url, body: init?.body ? JSON.parse(String(init.body)) : undefined });
    if (url.startsWith("/master-resume/sections")) return json(SECTIONS);
    if (url.startsWith("/estimate")) return json({ action: "contest", count: 1, usd: 0.02, perItemUsd: 0.02, model: "m", basis: "typical" });
    if (url.endsWith("/contests")) return contest();
    if (url.endsWith("/confirm")) return confirm();
    return json({}, 404);
  }));
  return calls;
}

async function fillAndCheck(where?: string) {
  await flush();
  await setValue("contest-what", WHAT);
  if (where) await setValue("contest-where", where);
  await click("contest-check");
  await flush();
}

describe("ContestPanel state machine", () => {
  const props = { jobId: 7, target: { lineNo: 2 }, onConfirmed: () => {}, onCancel: () => {} };

  it("form: check is disabled under 10 characters and shows the estimate", async () => {
    api(() => json(out({})));
    mount(<ContestPanel {...props} />);
    await flush();
    expect((q("contest-check") as HTMLButtonElement).disabled).toBe(true);
    expect(text("contest-check")).toBe("Check against Master Resume · est. $0.02");
    await setValue("contest-what", "too short");
    expect((q("contest-check") as HTMLButtonElement).disabled).toBe(true);
    await setValue("contest-what", WHAT);
    expect((q("contest-check") as HTMLButtonElement).disabled).toBe(false);
    expect(Array.from((q("contest-where") as HTMLSelectElement).options).map((o) => o.text)).toEqual([
      "Globex Labs — Software Engineer", "Not on my Master Resume yet",
    ]);
  });

  it("checking → match → Update resume confirms and reports", async () => {
    const calls = api(() => json(out({ result: "match" })));
    const onConfirmed = vi.fn();
    mount(<ContestPanel {...props} onConfirmed={onConfirmed} />);
    await fillAndCheck();
    expect(q("contest-panel")?.getAttribute("data-state")).toBe("match");
    expect(text("contest-matched")).toBe("Built X.");
    expect(host!.textContent).toContain("The resume line will use your wording. Any number has to appear in that source line.");
    expect(calls.find((c) => c.url === "/jobs/7/contests")?.body).toEqual({
      lineNo: 2, whatYouDid: WHAT, where: "master:globex", proofUrl: null,
    });
    await click("contest-apply");
    await flush();
    expect(onConfirmed).toHaveBeenCalledTimes(1);
    expect(calls.find((c) => c.url === "/contests/5/confirm")?.body).toEqual({});
  });

  it("not in Master Resume: shows the addition, Edit wording sends editedText", async () => {
    const calls = api(() =>
      json(out({ id: 6, result: "new_fact", matchedPath: null, matchedText: null,
        proposedAddition: { section: "Additional", text: "Parsed HL7 v2 messages.", dated: "2026-11-09" } })),
    );
    mount(<ContestPanel {...props} />);
    await fillAndCheck("new");
    expect(q("contest-panel")?.getAttribute("data-state")).toBe("new_fact");
    expect(text("contest-addition")).toBe("+ Parsed HL7 v2 messages.");
    expect(text("contest-addition-meta")).toContain("Section: Additional · added by you today");
    expect(text("contest-add")).toBe("Add to Master Resume and update resume");
    await click("contest-edit");
    expect((q("contest-edit-text") as HTMLTextAreaElement).value).toBe("Parsed HL7 v2 messages.");
    await setValue("contest-edit-text", "Parsed HL7 v2 messages for intake.");
    await click("contest-add");
    await flush();
    expect(calls.find((c) => c.url === "/contests/6/confirm")?.body).toEqual({ editedText: "Parsed HL7 v2 messages for intake." });
  });

  it("rejected: shows the reason and the number problems, and no confirm button; Edit returns to the form", async () => {
    api(() => json(out({ result: "rejected", matchedPath: null, matchedText: null, reason: "The number 40% is not in that section.", numberProblems: ["40%"] })));
    mount(<ContestPanel {...props} />);
    await fillAndCheck();
    expect(q("contest-panel")?.getAttribute("data-state")).toBe("rejected");
    expect(text("contest-reason")).toBe("The number 40% is not in that section.");
    expect(text("contest-number-problems")).toBe("40%");
    expect(q("contest-apply")).toBeNull();
    expect(q("contest-add")).toBeNull();
    await click("contest-edit");
    expect(q("contest-panel")?.getAttribute("data-state")).toBe("form");
    expect((q("contest-what") as HTMLTextAreaElement).value).toBe(WHAT); // what the user wrote is kept
  });

  it("stale at confirm: the sentence and a Check again button that checks again", async () => {
    const calls = api(
      () => json(out({ result: "match" })),
      () => json({ detail: "Your Master Resume changed.", code: "stale" }, 409),
    );
    mount(<ContestPanel {...props} />);
    await fillAndCheck();
    await click("contest-apply");
    await flush();
    expect(text("contest-stale")).toContain("Your Master Resume changed since the check. Check again.");
    await click("contest-check-again");
    await flush();
    expect(calls.filter((c) => c.url === "/jobs/7/contests").length).toBe(2);
  });

  it("spend cap at check: an inline notice with a link to Settings, back on the form", async () => {
    api(() => json({ detail: "The monthly spend cap is reached.", code: "spend_cap" }, 409));
    mount(<ContestPanel {...props} />);
    await fillAndCheck();
    expect(q("contest-panel")?.getAttribute("data-state")).toBe("form");
    expect(text("contest-spend_cap")).toContain("The monthly spend cap is reached.");
    expect(q("contest-spend_cap")?.querySelector("a")?.getAttribute("href")).toContain("settings");
  });

  it("gap target sends gapKey and no lineNo; Cancel calls onCancel", async () => {
    const calls = api(() => json(out({})));
    const onCancel = vi.fn();
    mount(<ContestPanel {...props} target={{ gapKey: "req:ab12" }} onCancel={onCancel} />);
    await fillAndCheck();
    expect(calls.find((c) => c.url === "/jobs/7/contests")?.body).toMatchObject({ gapKey: "req:ab12" });
    expect(calls.find((c) => c.url === "/jobs/7/contests")?.body).not.toHaveProperty("lineNo");
    mount(<ContestPanel {...props} onCancel={onCancel} />);
    await flush();
    await click("contest-cancel");
    expect(onCancel).toHaveBeenCalled();
  });
});

describe("TruthView", () => {
  it("groups by section, hides resolved lines, and words the toast counts", () => {
    expect(groupBySection(P.lines).map((g) => [g.section, g.lines.length])).toEqual([["EXPERIENCE", 2], ["PROJECTS", 1]]);
    expect(stillNeedText(0)).toBe("Every line traced. Download unlocked.");
    expect(stillNeedText(2)).toBe("Resume updated. 2 lines still need a source.");
    expect(stillNeedText(1)).toBe("Resume updated. 1 line still needs a source.");
  });

  it("renders legend, lines and gaps; the Replace button opens the candidates picker", async () => {
    vi.stubGlobal("fetch", vi.fn(async (url: string) => {
      if (url.endsWith("/resume/provenance")) return json(P);
      if (url.endsWith("/gaps")) return json({ gaps: [] });
      if (url.startsWith("/estimate")) return json({ action: "resume_edit", count: 1, usd: 0.04, perItemUsd: 0.04, model: "m", basis: "typical" });
      if (url.endsWith("/candidates")) {
        return json({ lineNo: 2, candidates: [{ text: "Moved 14 batch jobs onto a shared task queue.", sourcePath: "02_Resume_System/Master_Resume.md", score: 0.4 }] });
      }
      return json({}, 404);
    }));
    mount(<TruthView job={job} />);
    await flush();
    expect(text("truth-legend")).toBe("green tracedblue rewordedred no source");
    expect(host!.querySelectorAll("[data-testid^=truth-line-][data-class]").length).toBe(3);
    expect(text("truth-remove-2")).toBe("Remove line · est. $0.04");
    expect(text("gaps-none")).toBe("None open");
    await click("truth-replace-2");
    await flush();
    expect(text("truth-candidate-0")).toContain("Moved 14 batch jobs");
  });
});
