import { Settings, Server, ShieldCheck, Languages, Bell } from "lucide-react";

const settingsGroups = [
  {
    title: "Platform",
    description: "Application and backend configuration.",
    items: [
      {
        icon: Server,
        name: "Backend API",
        value: import.meta.env.VITE_API_BASE_URL || "/api",
        status: "Configured",
      },
      {
        icon: ShieldCheck,
        name: "Authentication",
        value: "JWT-based security",
        status: "Backend configured",
      },
    ],
  },
  {
    title: "Recovery Agent",
    description: "Customer communication and recovery capabilities.",
    items: [
      {
        icon: Languages,
        name: "Supported languages",
        value: "English, Hindi, Hinglish, Tamil",
        status: "Enabled",
      },
      {
        icon: Bell,
        name: "Customer notifications",
        value: "Web chat notification persistence",
        status: "Backend configured",
      },
    ],
  },
];

export default function SettingsPage() {
  return (
    <div className="settings-page">
      <div className="page-heading">
        <div>
          <h2>Platform Settings</h2>
          <p>View the current configuration of your recovery platform.</p>
        </div>
      </div>

      {settingsGroups.map((group) => (
        <section className="settings-group dashboard-panel" key={group.title}>
          <div className="settings-group-heading">
            <Settings size={19} />
            <div>
              <h3>{group.title}</h3>
              <p>{group.description}</p>
            </div>
          </div>

          <div className="settings-items">
            {group.items.map((item) => {
              const Icon = item.icon;

              return (
                <div className="settings-item" key={item.name}>
                  <div className="settings-item-icon">
                    <Icon size={19} />
                  </div>
                  <div className="settings-item-info">
                    <strong>{item.name}</strong>
                    <span>{item.value}</span>
                  </div>
                  <span className="settings-status">{item.status}</span>
                </div>
              );
            })}
          </div>
        </section>
      ))}
    </div>
  );
}