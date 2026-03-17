import {
  ChartBarSquareIcon,
  Cog6ToothIcon,
  DocumentChartBarIcon,
  HomeIcon,
  LightBulbIcon,
  CloudArrowUpIcon
} from "@heroicons/react/24/outline";
import clsx from "clsx";

const items = [
  { label: "Dashboard", icon: HomeIcon },
  { label: "AI Insights", icon: LightBulbIcon },
  { label: "Reports", icon: DocumentChartBarIcon },
  { label: "Upload Data", icon: CloudArrowUpIcon },
  { label: "Analytics", icon: ChartBarSquareIcon },
  { label: "Settings", icon: Cog6ToothIcon }
];

export default function Sidebar() {
  return (
    <aside className="glass sticky top-6 hidden h-[calc(100vh-3rem)] w-20 flex-col rounded-[28px] p-3 lg:flex">
      <div className="mb-4 flex h-14 items-center justify-center rounded-2xl bg-gradient-to-br from-blue-500 to-indigo-500 text-xl font-extrabold shadow-glow">
        IF
      </div>
      <nav className="flex flex-1 flex-col gap-2">
        {items.map(({ label, icon: Icon }, index) => (
          <button
            key={label}
            className={clsx(
              "group flex h-14 items-center justify-center rounded-2xl border border-transparent text-slate-300 transition duration-300 hover:-translate-y-0.5 hover:border-blue-400/40 hover:bg-slate-800/70 hover:text-white hover:shadow-glow",
              index === 0 && "bg-slate-800/80 text-white shadow-glow"
            )}
            title={label}
          >
            <Icon className="h-6 w-6 transition duration-300 group-hover:scale-110" />
          </button>
        ))}
      </nav>
    </aside>
  );
}
