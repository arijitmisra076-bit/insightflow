import html2canvas from "html2canvas";

function downloadBlob(blob, filename) {
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  anchor.click();
  URL.revokeObjectURL(url);
}

function toDelimitedText(rows, delimiter = ",") {
  if (!rows?.length) return "";
  const headers = Object.keys(rows[0]);
  const escapeValue = (value) => `"${String(value ?? "").replaceAll('"', '""')}"`;
  return [headers.join(delimiter), ...rows.map((row) => headers.map((header) => escapeValue(row[header])).join(delimiter))].join("\n");
}

export async function exportDashboard(format, rows, element) {
  if (format === "CSV") {
    downloadBlob(new Blob([toDelimitedText(rows, ",")], { type: "text/csv;charset=utf-8;" }), "insightflow-dashboard.csv");
    return;
  }

  if (format === "Excel") {
    downloadBlob(new Blob([toDelimitedText(rows, "\t")], { type: "application/vnd.ms-excel" }), "insightflow-dashboard.xls");
    return;
  }

  if (format === "PDF Report") {
    window.print();
    return;
  }

  if (format === "PNG Image" && element) {
    const canvas = await html2canvas(element, {
      backgroundColor: "#0f172a",
      scale: 2
    });
    canvas.toBlob((blob) => {
      if (blob) downloadBlob(blob, "insightflow-dashboard.png");
    });
  }
}
