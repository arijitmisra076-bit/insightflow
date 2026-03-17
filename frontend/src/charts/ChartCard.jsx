import {
  Bar,
  BarChart,
  Cell,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis
} from "recharts";

const palette = ["#3b82f6", "#8b5cf6", "#14b8a6", "#f97316", "#ec4899", "#6366f1"];

function CustomTooltip({ active, payload, label }) {
  if (!active || !payload?.length) return null;
  return (
    <div className="rounded-2xl border border-slate-700 bg-slate-900/95 px-3 py-2 text-sm shadow-2xl">
      <p className="text-slate-300">{label}</p>
      {payload.map((entry) => (
        <p key={entry.dataKey} className="mt-1 text-white">
          {entry.name}: {typeof entry.value === "number" ? entry.value.toLocaleString() : entry.value}
        </p>
      ))}
    </div>
  );
}

export default function ChartCard({ chart, onDrilldown }) {
  const { data, config, type, title, reason } = chart;
  const isHorizontalBar = type === "bar" && config?.layout === "vertical";

  return (
    <div className="glass rounded-[28px] p-5">
      <div className="mb-4">
        <h3 className="text-lg font-semibold text-white">{title}</h3>
        <p className="mt-1 text-sm text-slate-400">{reason}</p>
      </div>
      <div className="h-72">
        <ResponsiveContainer width="100%" height="100%">
          {type === "line" ? (
            <LineChart data={data}>
              <CartesianGrid stroke="#334155" strokeDasharray="3 3" />
              <XAxis dataKey={config.xKey} stroke="#94a3b8" />
              <YAxis stroke="#94a3b8" />
              <Tooltip content={<CustomTooltip />} />
              <Legend />
              {config.yKeys.map((key, index) => (
                <Line key={key} type="monotone" dataKey={key} stroke={palette[index]} strokeWidth={3} dot={{ fill: palette[index], r: 4 }} />
              ))}
            </LineChart>
          ) : type === "bar" ? (
            <BarChart data={data} layout={isHorizontalBar ? "vertical" : "horizontal"}>
              <CartesianGrid stroke="#334155" strokeDasharray="3 3" />
              <XAxis dataKey={isHorizontalBar ? undefined : config.xKey} type={isHorizontalBar ? "number" : "category"} stroke="#94a3b8" />
              <YAxis dataKey={isHorizontalBar ? config.xKey : undefined} type={isHorizontalBar ? "category" : "number"} stroke="#94a3b8" width={isHorizontalBar ? 90 : 60} />
              <Tooltip content={<CustomTooltip />} />
              <Legend />
              {config.yKeys.map((key, index) => (
                <Bar
                  key={key}
                  dataKey={key}
                  fill={palette[index]}
                  radius={[10, 10, 0, 0]}
                  onClick={(entry) => onDrilldown(chart.id, entry?.payload?.label || entry?.payload?.[config.xKey])}
                />
              ))}
            </BarChart>
          ) : (
            <PieChart>
              <Tooltip content={<CustomTooltip />} />
              <Legend />
              <Pie
                data={data}
                dataKey={config.valueKey}
                nameKey={config.nameKey}
                innerRadius={70}
                outerRadius={100}
                paddingAngle={4}
                onClick={(entry) => onDrilldown(chart.id, entry?.label)}
              >
                {data.map((_, index) => (
                  <Cell key={`cell-${index}`} fill={palette[index % palette.length]} />
                ))}
              </Pie>
            </PieChart>
          )}
        </ResponsiveContainer>
      </div>
    </div>
  );
}
