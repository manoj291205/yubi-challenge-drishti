export type Holding = { isin: string; faceInr: number };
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
    const faceInr = Number(fields[1]);
    if (!isinPattern.test(isin)) {
      errors.push({ line, reason: "ISIN must be 12 letters or digits.", raw: row });
    } else if (!Number.isFinite(faceInr) || faceInr <= 0) {
      errors.push({ line, reason: "Face value must be a positive number.", raw: row });
    } else {
      holdings.push({ isin, faceInr });
    }
  });
  return { holdings, errors };
}
