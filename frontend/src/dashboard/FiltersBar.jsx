export default function FiltersBar({ filters, options, onChange }) {
  const configs = [
    { key: "year", label: "Year" },
    { key: "month", label: "Month" },
    { key: "region", label: "Region" },
    { key: "product_category", label: "Product Category" },
    { key: "campaign_type", label: "Campaign Type" }
  ];

  return (
    <div className="glass rounded-[28px] p-4">
      <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-5">
        {configs.map(({ key, label }) => (
          <label key={key} className="flex flex-col gap-2">
            <span className="text-sm text-slate-400">{label}</span>
            <select
              value={filters[key] || "all"}
              onChange={(event) => onChange(key, event.target.value)}
              className="rounded-2xl border border-slate-700 bg-slate-900/80 px-4 py-3 text-sm text-white outline-none focus:border-blue-400"
            >
              <option value="all">All</option>
              {(options?.[key] || []).map((item) => (
                <option key={item} value={item}>
                  {item}
                </option>
              ))}
            </select>
          </label>
        ))}
      </div>
    </div>
  );
}
