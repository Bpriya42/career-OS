// Stands in for every route until the feature WP that owns it replaces it.
export function Placeholder({ title }: { title: string }) {
  return (
    <section data-testid="page-placeholder">
      <h1>{title}</h1>
      <p className="muted small">This page is built in a later work package.</p>
    </section>
  );
}
