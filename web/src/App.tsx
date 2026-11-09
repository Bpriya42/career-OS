import { useEffect } from "react";
import { SECTION_LABEL, type Route } from "@shared/routes";
import { InsightsPage } from "./insights/InsightsPage";
import { InterviewsPage } from "./interviews/InterviewsPage";
import { JobPage } from "./jobs/job/JobPage";
import { JobsPage } from "./jobs/JobsPage";
import { useRoute } from "./lib/router";
import { SettingsProvider } from "./lib/settings";
import { ToastProvider } from "./lib/toast";
import { MemoryPage } from "./memory/MemoryPage";
import { Placeholder } from "./pages/Placeholder";
import { CampaignPage } from "./people/CampaignPage";
import { CampaignsPage } from "./people/CampaignsPage";
import { EveryonePage } from "./people/EveryonePage";
import { PeoplePage } from "./people/PeoplePage";
import { PersonPage } from "./people/PersonPage";
import { DeveloperPage } from "./settings/DeveloperPage";
import { SettingsPage } from "./settings/SettingsPage";
import { Header } from "./shell/Header";
import { activeSection } from "./shell/navModel";
import { TabBar } from "./shell/TabBar";
import { readTheme, setThemeAttr } from "./shell/theme";
import { TodayPage } from "./today/TodayPage";

function Page({ route }: { route: Route }) {
  switch (route.name) {
    case "today": return <TodayPage />;
    case "jobs": return <JobsPage tab={route.tab} />;
    case "job": return <JobPage id={route.id} step={route.step} />;
    case "people": return <PeoplePage />;
    case "people-everyone": return <EveryonePage />;
    case "person": return <PersonPage id={route.id} />;
    case "campaigns": return <CampaignsPage />;
    case "campaign": return <CampaignPage id={route.id} />;
    case "interviews": return <InterviewsPage />;
    case "insights": return <InsightsPage />;
    case "memory": return <MemoryPage path={route.path} />;
    case "settings": return <SettingsPage />;
    case "settings-developer": return <DeveloperPage />;
    case "not-found": return <Placeholder title="Page not found" />;
  }
}

export function App() {
  const route = useRoute();
  const active = activeSection(route);

  useEffect(() => {
    setThemeAttr(readTheme());
  }, []);

  useEffect(() => {
    document.body.dataset.section = active ?? "today";
    document.title = `twin · ${SECTION_LABEL[active ?? "today"]}`;
  }, [active]);

  return (
    <ToastProvider>
      <SettingsProvider>
        <Header active={active} />
        <main className="wrap" data-testid="app-main">
          <Page route={route} />
        </main>
        <TabBar active={active} />
      </SettingsProvider>
    </ToastProvider>
  );
}
