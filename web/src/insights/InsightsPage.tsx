// Temporary Insights page (WP A10): the funnel panel only. Phase F replaces the page.
import { FunnelPanel } from "./FunnelPanel";

export function InsightsPage() {
  return (
    <>
      <h1>Insights</h1>
      <FunnelPanel />
      <p className="xs muted">More insights arrive later.</p>
    </>
  );
}
