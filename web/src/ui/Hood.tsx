import { useSettings } from "../lib/settings";
import "../shell/shell.css";

/** Dashed mono "under the hood" label; shown only when the developer setting ui.underTheHood is on. */
export function Hood({ text }: { text: string }) {
  const { values } = useSettings();
  if (values["ui.underTheHood"] !== "true") return null;
  return <div className="hood" data-testid="hood">under the hood: {text}</div>;
}
