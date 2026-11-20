// One render test per UI component.
import { act, type ReactElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { Button } from "./Button";
import { Chip } from "./Chip";
import { DraftBox } from "./DraftBox";
import { Empty } from "./Empty";
import { InlineConfirm } from "./InlineConfirm";
import { Panel } from "./Panel";
import { PostedChip } from "./PostedChip";
import { PostingLink } from "./PostingLink";
import { Progress } from "./Progress";
import { QueueRow } from "./QueueRow";
import { Skeleton } from "./Skeleton";
import { Stepper } from "./Stepper";
import { Tag } from "./Tag";

let root: Root | null = null;
let host: HTMLElement | null = null;

function mount(el: ReactElement): HTMLElement {
  host = document.createElement("div");
  document.body.appendChild(host);
  root = createRoot(host);
  act(() => root!.render(el));
  return host;
}

afterEach(() => {
  act(() => root?.unmount());
  host?.remove();
  root = host = null;
});

describe("ui components", () => {
  it("PostingLink opens the posting in a new tab, plain text without a link", () => {
    const el = mount(<b><PostingLink url="https://example.com/jobs/7">Backend Engineer</PostingLink></b>);
    const a = el.querySelector("a")!;
    expect(a.getAttribute("href")).toBe("https://example.com/jobs/7");
    expect(a.getAttribute("target")).toBe("_blank");
    expect(a.getAttribute("rel")).toBe("noopener noreferrer");
    expect(a.textContent).toContain("Backend Engineer");
    act(() => root!.unmount());
    host!.remove();
    for (const url of ["", null, "javascript:alert(1)"]) {
      const plain = mount(<b><PostingLink url={url}>Backend Engineer</PostingLink></b>);
      expect(plain.querySelector("a")).toBeNull();
      expect(plain.textContent).toBe("Backend Engineer");
      act(() => root!.unmount());
      plain.remove();
    }
    root = null;
    host = null;
  });

  it("PostedChip shows how long ago it was posted, or when it was first seen", () => {
    const recent = new Date(Date.now() - 3 * 3600_000).toISOString();
    const a = mount(<PostedChip postedAt={recent} data-testid="c" />);
    expect(a.querySelector("[data-testid=c]")!.textContent).toBe("3 h ago");
    expect(a.querySelector("[data-testid=c]")!.className).toContain("c-ok");
    act(() => root!.unmount());
    a.remove();
    const old = mount(<PostedChip postedAt={new Date(Date.now() - 5 * 86400_000).toISOString()} data-testid="c" />);
    expect(old.querySelector("[data-testid=c]")!.textContent).toBe("5 days ago");
    expect(old.querySelector("[data-testid=c]")!.className).not.toContain("c-ok");
    act(() => root!.unmount());
    old.remove();
    const none = mount(<PostedChip postedAt={null} seenAt="2026-11-04T10:00:00Z" data-testid="c" />);
    expect(none.querySelector("[data-testid=c]")!.textContent).toMatch(/^seen \w{3} \d+ \w{3}$/);
  });

  it("Panel renders children with the attn class", () => {
    const h = mount(<Panel attn data-testid="p">hello</Panel>);
    const el = h.querySelector("[data-testid=p]")!;
    expect(el.className).toBe("panel attn");
    expect(el.textContent).toBe("hello");
  });

  it("Button: variants, click, busy disables", () => {
    const onClick = vi.fn();
    const h = mount(<><Button variant="primary" onClick={onClick}>Go</Button><Button variant="danger" busy>Wait</Button></>);
    const [a, b] = Array.from(h.querySelectorAll("button"));
    expect(a!.className).toBe("btn primary");
    expect(a!.type).toBe("button");
    act(() => a!.click());
    expect(onClick).toHaveBeenCalledOnce();
    expect(b!.className).toBe("btn danger");
    expect(b!.disabled).toBe(true);
    expect(b!.getAttribute("aria-busy")).toBe("true");
  });

  it("Chip maps tone to a class", () => {
    const h = mount(<><Chip tone="ok">Fine</Chip><Chip>Plain</Chip></>);
    const [a, b] = Array.from(h.querySelectorAll(".chip"));
    expect(a!.className).toBe("chip c-ok");
    expect(b!.className).toBe("chip");
  });

  it("Tag maps type to a class", () => {
    const h = mount(<><Tag type="interview">INTERVIEW</Tag><Tag>OTHER</Tag></>);
    const [a, b] = Array.from(h.querySelectorAll(".tag"));
    expect(a!.className).toBe("tag t-interview");
    expect(b!.className).toBe("tag");
  });

  it("Stepper shows states and reports picks", () => {
    const onPick = vi.fn();
    const h = mount(
      <Stepper
        onPick={onPick}
        steps={[
          { key: "decide", label: "Decide", state: "done" },
          { key: "prepare", label: "Prepare", state: "now" },
          { key: "reach", label: "Reach", state: "todo" },
        ]}
      />,
    );
    const btns = Array.from(h.querySelectorAll("button"));
    expect(btns.map((b) => b.className)).toEqual(["done", "cur", ""]);
    expect(btns[1]!.getAttribute("aria-current")).toBe("step");
    expect(btns[0]!.textContent).toBe("1 · DecideDone");
    act(() => btns[2]!.click());
    expect(onPick).toHaveBeenCalledWith("reach");
  });

  it("QueueRow shows tag, content, minutes and action", () => {
    const h = mount(
      <ul><QueueRow tag="APPLY" tagType="apply" minutes={20} action={<Button>Continue</Button>}><b>A job</b></QueueRow></ul>,
    );
    expect(h.querySelector(".tag")!.className).toBe("tag t-apply");
    expect(h.querySelector(".what")!.textContent).toBe("A job");
    expect(h.textContent).toContain("20 min");
    expect(h.querySelector("button")!.textContent).toBe("Continue");
  });

  it("DraftBox counts characters or words and copies", () => {
    const onCopy = vi.fn();
    const h = mount(<><DraftBox text="Hello there" limit={300} unit="characters" note="only verified facts" onCopy={onCopy} />
      <DraftBox text="one two three four" limit={3} unit="words" /></>);
    const boxes = Array.from(h.querySelectorAll("[data-testid=ui-draft-box]"));
    expect(boxes[0]!.querySelector(".draft-count")!.textContent).toBe("11 / 300 characters");
    expect(boxes[0]!.textContent).toContain("only verified facts");
    act(() => boxes[0]!.querySelector("button")!.click());
    expect(onCopy).toHaveBeenCalledOnce();
    expect(boxes[1]!.querySelector(".draft-count")!.textContent).toBe("4 / 3 words");
    expect(boxes[1]!.querySelector(".draft-count")!.className).toContain("over");
    expect(boxes[1]!.querySelector("button")).toBeNull();
  });

  it("InlineConfirm calls confirm and cancel", () => {
    const yes = vi.fn();
    const no = vi.fn();
    const h = mount(<InlineConfirm message="Remove this line?" confirmLabel="Remove" danger onConfirm={yes} onCancel={no} />);
    expect(h.querySelector("[role=group]")!.getAttribute("aria-label")).toBe("Remove this line?");
    const [confirm, cancel] = Array.from(h.querySelectorAll("button"));
    expect(confirm!.className).toBe("btn danger");
    act(() => confirm!.click());
    act(() => cancel!.click());
    expect(yes).toHaveBeenCalledOnce();
    expect(no).toHaveBeenCalledOnce();
  });

  it("Progress exposes a progressbar with a name", () => {
    const h = mount(<Progress label="Drafting" value={40} />);
    const bar = h.querySelector("[role=progressbar]")!;
    expect(bar.getAttribute("aria-label")).toBe("Drafting");
    expect(bar.getAttribute("aria-valuenow")).toBe("40");
    expect((bar.firstElementChild as HTMLElement).style.width).toBe("40%");
  });

  it("Empty shows its text and action", () => {
    const h = mount(<Empty text="Nothing yet." action={<Button>Add</Button>} />);
    expect(h.textContent).toContain("Nothing yet.");
    expect(h.querySelector("button")!.textContent).toBe("Add");
  });

  it("Skeleton renders the requested rows", () => {
    const h = mount(<Skeleton rows={4} />);
    expect(h.querySelectorAll(".skeleton").length).toBe(4);
    expect(h.querySelector("[role=status]")!.getAttribute("aria-label")).toBe("Loading");
  });
});
