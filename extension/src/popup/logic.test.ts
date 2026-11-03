import { describe, expect, it, vi } from "vitest";
import type { ApiReply } from "../messages";
import type { JobDraft, JobSummary } from "../types";
import { duplicateMessage, fromLocalInput, manualDraft, missingFields, saveDraft, toLocalInput, toPayload } from "./logic";

const draft: JobDraft = {
  ...manualDraft(),
  title: " Machine Learning Engineer ",
  company: "Acme Robotics",
  url: "https://job-boards.greenhouse.io/acmerobotics/jobs/1",
  source: "greenhouse",
  salaryCurrency: "usd",
};

const existing = {
  id: 7,
  title: "Machine Learning Engineer",
  company: "Acme Robotics",
  column: "applied",
  closedOutcome: null,
} as JobSummary;

const reply = <T,>(r: ApiReply<T>) => vi.fn().mockResolvedValue(r);

describe("saveDraft", () => {
  it("posts the tidied draft and reports a saved job", async () => {
    const send = reply({ ok: true, data: { job: { id: 12 } } });
    const res = await saveDraft(draft, false, send);
    expect(res).toEqual({ kind: "saved", job: { id: 12 } });
    const [path, method, body] = send.mock.calls[0];
    expect([path, method]).toEqual(["/jobs", "POST"]);
    expect(body).toMatchObject({ title: "Machine Learning Engineer", salaryCurrency: "USD", force: false });
  });

  it("turns a 409 into a duplicate warning, and Save anyway sends force", async () => {
    const send = reply({ ok: true, data: { detail: "duplicate", duplicates: [existing] } });
    const res = await saveDraft(draft, false, send);
    expect(res).toEqual({ kind: "duplicate", duplicates: [existing] });
    expect(duplicateMessage(existing, { applied: "Applied" })).toBe(
      "Already on your board: Machine Learning Engineer @ Acme Robotics (Applied)",
    );
    await saveDraft(draft, true, send);
    expect(send.mock.calls[1][2]).toMatchObject({ force: true });
  });

  it("reports an unreachable service separately from other errors", async () => {
    const offline = await saveDraft(draft, false, reply({ ok: false, offline: true, error: "Local service is not running." }));
    expect(offline.kind).toBe("offline");
    const bad = await saveDraft(draft, false, reply({ ok: false, offline: false, error: "title: too short" }));
    expect(bad).toEqual({ kind: "error", message: "title: too short" });
  });
});

describe("manual add (FR-4)", () => {
  it("starts empty with no URL and flags the two required fields", () => {
    const d = manualDraft();
    expect(d).toMatchObject({ source: "manual", url: null, title: "", company: "" });
    expect(missingFields(d)).toEqual(["title", "company"]);
    expect(toPayload({ ...d, url: "  " }, false).url).toBeNull();
  });
});

describe("posted date", () => {
  it("shows a date-only posting on its own calendar day", () => {
    expect(toLocalInput("2026-10-28T00:00:00.000Z", true)).toBe("2026-10-28T00:00");
  });

  it("round-trips a local time", () => {
    const iso = fromLocalInput("2026-10-30T09:15");
    expect(iso).not.toBeNull();
    expect(toLocalInput(iso, false)).toBe("2026-10-30T09:15");
    expect(fromLocalInput("")).toBeNull();
  });
});
