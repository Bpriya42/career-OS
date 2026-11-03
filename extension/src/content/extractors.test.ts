// @vitest-environment jsdom
import { describe, expect, it } from "vitest";
import ashbyHtml from "./fixtures/ashby.html?raw";
import greenhouseDomHtml from "./fixtures/greenhouse-dom.html?raw";
import greenhouseHtml from "./fixtures/greenhouse.html?raw";
import leverHtml from "./fixtures/lever.html?raw";
import workdayHtml from "./fixtures/workday.html?raw";
import { extract } from "./index";
import { htmlToText, workModeFrom } from "./text";

const page = (html: string) => new DOMParser().parseFromString(html, "text/html");

describe("greenhouse", () => {
  const url = "https://job-boards.greenhouse.io/acmerobotics/jobs/4012345007?gh_src=abc";

  it("reads JSON-LD, including an HTML-escaped description", () => {
    const d = extract(page(greenhouseHtml), new URL(url));
    expect(d).toMatchObject({
      source: "greenhouse",
      url,
      title: "Machine Learning Engineer, New Grad",
      company: "Acme Robotics",
      location: "Boston, MA, US",
      salaryMin: 120000,
      salaryMax: 150000,
      salaryCurrency: "USD",
      postedAt: "2026-10-28T00:00:00.000Z",
      postedAtDateOnly: true,
      employmentType: "FULL_TIME",
    });
    expect(d.jdText).toBe(
      "Acme Robotics builds warehouse robots.\n\nWhat you will do\n\n- Train perception models\n- Ship them to the fleet",
    );
  });

  it("falls back to the page when there is no JSON-LD", () => {
    const d = extract(page(greenhouseDomHtml), new URL("https://boards.greenhouse.io/acmerobotics/jobs/1"));
    expect(d.title).toBe("Robotics Software Engineer");
    expect(d.location).toBe("Remote — United States");
    expect(d.company).toBe(""); // left for the user; the popup highlights it
    expect(d.jdText).toContain("- C++ or Rust\n- ROS 2");
  });
});

describe("lever", () => {
  it("reads the posting page and takes the company from the URL", () => {
    const url = new URL("https://jobs.lever.co/globexlabs/5f1c2d3e-aaaa-bbbb-cccc-1234567890ab");
    const d = extract(page(leverHtml), url);
    expect(d).toMatchObject({
      source: "lever",
      title: "Applied AI Engineer",
      company: "globexlabs",
      location: "New York, NY",
      workMode: "hybrid",
      employmentType: "Full-time",
    });
    expect(d.jdText).toBe(
      "Globex Labs builds evaluation tools for language models.\n\nWhat you'll do\n\n- Build retrieval pipelines\n- Run offline evals",
    );
    expect(d.jdText).not.toContain("Questions?");
  });
});

describe("ashby", () => {
  it("reads JSON-LD with a country object, remote type and string salaries", () => {
    const d = extract(page(ashbyHtml), new URL("https://jobs.ashbyhq.com/globexlabs/0b1c2d3e"));
    expect(d).toMatchObject({
      source: "ashby",
      title: "Data Engineer",
      company: "Globex Labs",
      location: "United States",
      workMode: "remote",
      salaryMin: 95000,
      salaryMax: 125000,
      postedAt: "2026-10-30T15:04:05.000Z",
      postedAtDateOnly: false,
    });
    expect(d.jdText).toBe("Globex Labs needs a data engineer.\n\n- Spark\n- dbt");
  });
});

describe("workday and unknown sites", () => {
  it("uses JSON-LD from @graph and survives an unparseable date", () => {
    const url = new URL("https://globexlabs.wd5.myworkdayjobs.com/en-US/careers/job/Austin/Research-Engineer_R123");
    const d = extract(page(workdayHtml), url);
    expect(d).toMatchObject({
      source: "workday",
      url: url.href,
      title: "Research Engineer",
      company: "Globex Labs",
      location: "Austin, TX",
      postedAt: null,
      postedAtDateOnly: false,
      employmentType: "FULL_TIME, INTERN",
      signals: "PyTorch, CUDA, Research",
    });
  });

  it("marks a company career page with JSON-LD as jsonld", () => {
    const d = extract(page(workdayHtml), new URL("https://careers.globex.example/jobs/42"));
    expect(d.source).toBe("jsonld");
  });

  it("returns an empty draft with the URL and page title when nothing is found", () => {
    const html = "<html><head><title> Careers | Acme Robotics </title></head><body><h1>Join us</h1></body></html>";
    const d = extract(page(html), new URL("https://acme.example/careers/7"));
    expect(d).toMatchObject({ source: "manual", url: "https://acme.example/careers/7", title: "Careers | Acme Robotics" });
    expect(d.company).toBe("");
  });

  it("does not capture LinkedIn (D7)", () => {
    const d = extract(page(greenhouseHtml), new URL("https://www.linkedin.com/jobs/view/3987654321/"));
    expect(d).toMatchObject({ source: "manual", title: "", jdText: "" });
  });
});

describe("helpers", () => {
  it("never runs markup from a description", () => {
    expect(htmlToText('<img src=x onerror="window.pwned=1"><p>Safe text</p>')).toBe("Safe text");
    expect((window as unknown as { pwned?: number }).pwned).toBeUndefined();
  });

  it("maps work-mode wording", () => {
    expect(workModeFrom("On-site")).toBe("onsite");
    expect(workModeFrom("Hybrid (3 days remote)")).toBe("hybrid");
    expect(workModeFrom("Remote")).toBe("remote");
    expect(workModeFrom("")).toBe("unknown");
  });
});
