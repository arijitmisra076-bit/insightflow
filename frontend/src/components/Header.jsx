export default function Header({
  query,
  setQuery,
  onSubmit,
  suggestions,
  onSuggestionClick
}) {
  return (
    <section className="glass overflow-hidden rounded-[32px] border border-slate-700/50 p-6 md:p-8">
      <div className="mx-auto flex max-w-4xl flex-col gap-6 text-center">
        <div className="flex flex-col items-center">
          <p className="text-sm uppercase tracking-[0.35em] text-blue-300">InsightFlow</p>
          <h1 className="mt-2 text-4xl font-extrabold tracking-tight text-slate-50 md:text-5xl">InsightFlow</h1>
          <p className="mt-3 max-w-2xl text-lg text-slate-300">
            AI-Powered Conversational Business Intelligence
          </p>
        </div>
      </div>

      <div className="mx-auto mt-8 max-w-4xl">
        <form onSubmit={onSubmit} className="flex flex-col gap-4 rounded-[28px] border border-blue-400/20 bg-slate-950/50 p-4 shadow-glow md:flex-row">
          <input
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Ask anything about your data..."
            className="min-h-16 flex-1 rounded-2xl border border-slate-800 bg-slate-900/80 px-5 text-base text-white outline-none transition placeholder:text-slate-500 focus:border-blue-400"
          />
          <button
            type="submit"
            className="rounded-2xl bg-gradient-to-r from-blue-500 via-indigo-500 to-violet-500 px-7 py-4 text-sm font-semibold text-white transition hover:-translate-y-0.5 hover:shadow-glow"
          >
            Generate Dashboard
          </button>
        </form>
        <div className="mt-4 flex flex-wrap justify-center gap-3">
          {suggestions.map((item) => (
            <button
              key={item}
              onClick={() => onSuggestionClick(item)}
              className="rounded-full border border-slate-700 bg-slate-900/70 px-4 py-2 text-sm text-slate-300 transition hover:border-blue-400/40 hover:text-white hover:shadow-glow"
            >
              {item}
            </button>
          ))}
        </div>
      </div>
    </section>
  );
}
