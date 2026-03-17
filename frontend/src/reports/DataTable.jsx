export default function DataTable({ rows = [] }) {
  if (!rows.length) {
    return <div className="glass rounded-[28px] p-5 text-sm text-slate-400">No preview rows available for the current result.</div>;
  }

  const columns = Object.keys(rows[0]);

  return (
    <div className="glass overflow-hidden rounded-[28px]">
      <div className="border-b border-slate-800 px-5 py-4">
        <h3 className="text-lg font-semibold text-white">Detailed Data Table</h3>
        <p className="mt-1 text-sm text-slate-400">Customer Name, Product Name, Purchase Amount, Purchase Date, Location and more.</p>
      </div>
      <div className="max-h-[420px] overflow-auto scrollbar-thin">
        <table className="min-w-full text-left text-sm">
          <thead className="sticky top-0 bg-slate-900/95 text-slate-400">
            <tr>
              {columns.map((column) => (
                <th key={column} className="px-4 py-3 font-medium">{column}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row, index) => (
              <tr key={index} className="border-t border-slate-800 bg-slate-950/30">
                {columns.map((column) => (
                  <td key={column} className="px-4 py-3 text-slate-200">{String(row[column] ?? "")}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
