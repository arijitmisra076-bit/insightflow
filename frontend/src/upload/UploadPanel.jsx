export default function UploadPanel({ onUpload, datasetExplorer, loading }) {
  return (
    <div className="space-y-6">
      <section className="glass rounded-[28px] p-5">
        <h3 className="text-lg font-semibold text-white">Upload Data</h3>
        <p className="mt-2 text-sm text-slate-400">
          Upload CSV or Excel files and InsightFlow will instantly analyze schema, generate dashboards, and suggest questions.
        </p>
        <label className="mt-5 flex cursor-pointer items-center justify-center rounded-[24px] border border-dashed border-blue-400/40 bg-slate-950/50 px-4 py-10 text-center transition hover:border-blue-300 hover:bg-slate-900/70">
          <input type="file" accept=".csv,.xlsx,.xls" className="hidden" onChange={(event) => event.target.files?.[0] && onUpload(event.target.files[0])} />
          <div>
            <p className="font-medium text-white">{loading ? "Analyzing dataset..." : "Click to upload dataset"}</p>
            <p className="mt-2 text-sm text-slate-500">Supported formats: CSV, Excel</p>
          </div>
        </label>
      </section>

      <section className="glass rounded-[28px] p-5">
        <h3 className="text-lg font-semibold text-white">Dataset Explorer</h3>
        {datasetExplorer ? (
          <div className="mt-4 space-y-4 text-sm">
            <div className="grid gap-3 md:grid-cols-2">
              <div className="rounded-2xl bg-slate-900/70 p-4">
                <p className="text-slate-500">Dataset Name</p>
                <p className="mt-1 text-white">{datasetExplorer.datasetName}</p>
              </div>
              <div className="rounded-2xl bg-slate-900/70 p-4">
                <p className="text-slate-500">Rows / Columns</p>
                <p className="mt-1 text-white">{datasetExplorer.rows} / {datasetExplorer.columns}</p>
              </div>
            </div>
            <div className="rounded-2xl bg-slate-900/70 p-4">
              <p className="text-slate-500">Column Types</p>
              <div className="mt-3 flex flex-wrap gap-2">
                {Object.entries(datasetExplorer.columnTypes || {}).map(([column, type]) => (
                  <span key={column} className="rounded-full border border-slate-700 px-3 py-1 text-slate-200">
                    {column}: {type}
                  </span>
                ))}
              </div>
            </div>
            <div className="overflow-hidden rounded-2xl border border-slate-700">
              <div className="max-h-72 overflow-auto scrollbar-thin">
                <table className="min-w-full text-left text-sm">
                  <thead className="bg-slate-900/90 text-slate-400">
                    <tr>
                      {Object.keys(datasetExplorer.preview?.[0] || {}).map((column) => (
                        <th key={column} className="px-4 py-3 font-medium">{column}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {datasetExplorer.preview?.map((row, index) => (
                      <tr key={index} className="border-t border-slate-800 bg-slate-950/40">
                        {Object.values(row).map((value, valueIndex) => (
                          <td key={valueIndex} className="px-4 py-3 text-slate-200">{String(value)}</td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        ) : (
          <p className="mt-4 text-sm text-slate-400">Dataset profile and preview will appear here after upload.</p>
        )}
      </section>
    </div>
  );
}
