export default function InsightsPanel({ insights = [], explanation, drilldown, pipeline = [], sqlPreview = "" }) {
  return (
    <div className="space-y-6">
      <section className="glass rounded-[28px] p-5">
        <div className="flex items-center justify-between">
          <h3 className="text-lg font-semibold text-white">AI Insights</h3>
          <span className="rounded-full bg-violet-500/15 px-3 py-1 text-xs font-medium text-violet-200">Auto Generated</span>
        </div>
        <div className="mt-4 space-y-3">
          {insights.map((insight) => (
            <div key={insight} className="rounded-2xl border border-slate-700 bg-slate-900/60 p-4 text-sm text-slate-200">
              {insight}
            </div>
          ))}
        </div>
      </section>

      <section className="glass rounded-[28px] p-5">
        <h3 className="text-lg font-semibold text-white">AI Explanation</h3>
        <div className="mt-4 space-y-3 text-sm text-slate-300">
          <p><span className="text-slate-500">Query interpreted as:</span> {explanation?.query_interpreted_as}</p>
          <p><span className="text-slate-500">Selected visualization:</span> {explanation?.selected_visualization}</p>
          <p><span className="text-slate-500">Reason:</span> {explanation?.reason}</p>
        </div>
        <div className="mt-4 rounded-2xl border border-slate-700 bg-slate-950/50 p-4">
          <p className="text-xs uppercase tracking-[0.25em] text-slate-500">Pipeline</p>
          <div className="mt-3 flex flex-wrap gap-2">
            {pipeline.map((step) => (
              <span key={step} className="rounded-full border border-slate-700 px-3 py-1 text-xs text-slate-200">
                {step}
              </span>
            ))}
          </div>
        </div>
        <div className="mt-4 rounded-2xl border border-slate-700 bg-slate-950/50 p-4">
          <p className="text-xs uppercase tracking-[0.25em] text-slate-500">SQL Preview</p>
          <pre className="mt-3 overflow-auto whitespace-pre-wrap text-xs text-cyan-200">{sqlPreview}</pre>
        </div>
      </section>

      <section className="glass rounded-[28px] p-5">
        <h3 className="text-lg font-semibold text-white">Drill-Down Analytics</h3>
        {drilldown ? (
          <div className="mt-4 space-y-3 text-sm">
            <p className="font-medium text-white">{drilldown.title}</p>
            {drilldown.items.map((item) => (
              <div key={item.label} className="rounded-2xl border border-slate-700 bg-slate-900/60 p-4 text-slate-200">
                <span className="text-slate-500">{item.label}: </span>
                {Array.isArray(item.value) ? (
                  <div className="mt-2 space-y-2">
                    {item.value.map((value) => (
                      <div key={value.label} className="flex items-center justify-between rounded-xl bg-slate-800/80 px-3 py-2">
                        <span>{value.label}</span>
                        <span>{Number(value.value).toLocaleString()}</span>
                      </div>
                    ))}
                  </div>
                ) : (
                  <span>{typeof item.value === "number" ? item.value.toLocaleString() : item.value}</span>
                )}
              </div>
            ))}
          </div>
        ) : (
          <p className="mt-4 text-sm text-slate-400">Click a chart segment or bar to reveal deeper performance insights.</p>
        )}
      </section>
    </div>
  );
}
