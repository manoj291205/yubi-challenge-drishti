import type { Schema } from "../api/hooks";

export type Holding = Schema["Holding"];
export type BatchRowError = { line: number; reason: string; raw: string };
export type BatchParseResult = { holdings: Holding[]; errors: BatchRowError[] };

const isinPattern = /^[A-Z0-9]{12}$/;

export function parseBatch(input: string): BatchParseResult {
  const holdings: Holding[] = [];
  const errors: BatchRowError[] = [];
  const rows = input.split(/\r?\n/).map((row, index) => ({ row: row.trim(), line: index + 1 })).filter(({ row }) => row.length > 0);
  const first = rows[0]?.row.toLowerCase().replace(/\s/g, "");
  const dataRows = first === "isin,face" || first === "isin,face_inr" ? rows.slice(1) : rows;

  if (dataRows.length > 5000) {
    return { holdings: [], errors: [{ line: dataRows[5000].line, reason: "A maximum of 5,000 holdings is allowed.", raw: dataRows[5000].row }] };
  }

  dataRows.forEach(({ row, line }) => {
    const fields = row.split(",").map((field) => field.trim());
    const isin = fields[0]?.toUpperCase() ?? "";
    const face = fields[1] ?? "";
    if (fields.length !== 2) {
      errors.push({ line, reason: "Use exactly two columns: ISIN and face value.", raw: row });
    } else if (!isinPattern.test(isin)) {
      errors.push({ line, reason: "ISIN must be 12 letters or digits.", raw: row });
    } else if (!/^(?:\d+(?:\.\d*)?|\.\d+)$/.test(face) || !/[1-9]/.test(face)) {
      errors.push({ line, reason: "Face value must be a positive number.", raw: row });
    } else {
      holdings.push({ isin, face_inr: face.startsWith(".") ? `0${face}` : face.replace(/\.$/, "") });
    }
  });
  return { holdings, errors };
}

export function holdingsCsv(holdings: readonly Holding[]): string {
  return ["isin,face_inr", ...holdings.map(({ isin, face_inr }) => `${isin},${face_inr}`)].join("\n");
}

export function exportPortfolioCsv(portfolio: Schema["BatchResponse"], bonds: readonly Schema["BondList"]["items"][number][]): string {
  const columns = ["ISIN", "Issuer", "Rating", "Face INR", "Value INR", "Low INR", "High INR", "Tier", "Priced like", "Status"];
  const rows = portfolio.rows.map((row) => {
    const bond = bonds.find(({ isin }) => isin === row.isin);
    return [row.isin, bond?.issuer, bond?.rating, row.face_inr, row.value_inr, ...(row.value_band_inr ?? [null, null]), row.tier,
      row.priced_like_flag == null ? null : String(row.priced_like_flag), row.status];
  });
  const nav = ["NAV", null, null, null, portfolio.nav.value_inr, ...portfolio.nav.range_inr, null, null, null];
  return [columns, ...rows, nav].map((row) => row.map((value) =>
    value == null ? "" : `"${(/^[=+@-]/.test(value) ? `'${value}` : value).replaceAll('"', '""')}"`).join(",")).join("\r\n");
}
