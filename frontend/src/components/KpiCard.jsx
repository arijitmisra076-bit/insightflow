export default function KpiCard({ item }) {
  const formatter =
    item.format === "currency"
      ? new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 })
      : item.format === "percent"
        ? new Intl.NumberFormat("en-US", { style: "percent", maximumFractionDigits: 0 })
        : new Intl.NumberFormat("en-US");

  return (
    <div className="glass group rounded-[28px] p-5 transition duration-300 hover:-translate-y-1 hover:shadow-glow">
      <p className="text-sm text-slate-400">{item.title}</p>
      <div className="mt-4 flex items-end justify-between">
        <h3 className="text-3xl font-bold text-white">{formatter.format(item.value)}</h3>
        <span className="rounded-full bg-emerald-500/15 px-3 py-1 text-xs font-semibold text-emerald-300">
          +{item.change}%
        </span>
      </div>
    </div>
  );
}
