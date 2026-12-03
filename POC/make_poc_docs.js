// Usage: node make_poc_docs.js OUT_DIR  (needs the docx npm package)
// Author: The Architect. Builds the psf-verify PoC request form and PoC report template (US Letter), made the same
// way as psf-os's POC/make_poc_docs.js (the same look and helpers; the wording is psf-verify 0.1's, 2026-12-03).
const fs = require("fs");
const {
  Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell, WidthType, BorderStyle, ShadingType,
  AlignmentType, Header, Footer, PageNumber,
} = require("docx");

const NAVY = "1B2A4A", RED = "C0392B", GREY = "595959", HINT = "9A9A9A", BOX = "F4F5F7", RULE = "D0D4DA";
const FONT = "Calibri";
const W = 9360; // text width in DXA (Letter, 1" margins)
const NONE = { style: BorderStyle.NONE, size: 0, color: "FFFFFF" };
const NOB = { top: NONE, bottom: NONE, left: NONE, right: NONE };

const t = (text, o = {}) => new TextRun({ text, font: FONT, size: o.size || 21, bold: o.bold, italics: o.italics,
  color: o.color || "222222" });
const p = (runs, o = {}) => new Paragraph({ children: Array.isArray(runs) ? runs : [runs],
  spacing: { before: o.before ?? 60, after: o.after ?? 60 }, alignment: o.align });

function title(main, sub) {
  return [p(t(main, { size: 32, bold: true, color: NAVY }), { before: 0, after: 40 }),
          p(t(sub, { italics: true, color: GREY, size: 20 }), { after: 200 })];
}
function section(num, text) {
  return new Paragraph({ children: [t(num + ". ", { bold: true, color: RED, size: 25 }), t(text, { bold: true, color: NAVY, size: 25 })],
    spacing: { before: 280, after: 120 }, keepNext: true, keepLines: true,
    border: { bottom: { style: BorderStyle.SINGLE, size: 6, color: RULE, space: 4 } } });
}
function hint(text) { return new Paragraph({ children: [t(text, { italics: true, color: GREY, size: 19 })],
  spacing: { before: 60, after: 100 }, keepNext: true }); }
function box(lines) {
  return new Table({ width: { size: W, type: WidthType.DXA }, columnWidths: [W], rows: [new TableRow({ children: [
    new TableCell({ width: { size: W, type: WidthType.DXA }, shading: { fill: BOX, type: ShadingType.CLEAR, color: "auto" },
      margins: { top: 140, bottom: 140, left: 200, right: 200 },
      borders: { top: { style: BorderStyle.SINGLE, size: 4, color: RULE }, bottom: { style: BorderStyle.SINGLE, size: 4, color: RULE },
                 left: { style: BorderStyle.SINGLE, size: 4, color: RULE }, right: { style: BorderStyle.SINGLE, size: 4, color: RULE } },
      children: lines.map((l) => p(Array.isArray(l) ? l : t(l, { size: 20 }), { before: 30, after: 30 })) })] })] });
}
// A label and a write-in line (bottom border under the value cell).
function field(label, example) {
  const lw = 3600, vw = W - lw;
  return new Table({ width: { size: W, type: WidthType.DXA }, columnWidths: [lw, vw], rows: [new TableRow({ children: [
    new TableCell({ width: { size: lw, type: WidthType.DXA }, borders: NOB, margins: { top: 80, bottom: 40, left: 0, right: 120 },
      children: [p(t(label, { bold: true, size: 20 }), { before: 20, after: 20 })] }),
    new TableCell({ width: { size: vw, type: WidthType.DXA }, margins: { top: 80, bottom: 40, left: 120, right: 0 },
      borders: { top: NONE, left: NONE, right: NONE, bottom: { style: BorderStyle.SINGLE, size: 4, color: "BBBBBB" } },
      children: [p(t(example || "", { italics: true, color: HINT, size: 19 }), { before: 20, after: 20 })] })] })] });
}
function check(text, note) {
  const runs = [t("☐  ", { size: 22 }), t(text, { size: 21 })];
  if (note) runs.push(t("  (" + note + ")", { italics: true, color: GREY, size: 18 }));
  return p(runs, { before: 40, after: 40 });
}
function label(text) { return p(t(text, { bold: true, size: 21 }), { before: 160, after: 60 }); }
function writeBox(text, rows = 3) {
  const kids = [p(t(text || "", { italics: true, color: GREY, size: 19 }), { before: 40, after: 40 })];
  for (let i = 1; i < rows; i++) kids.push(p(t(""), { before: 40, after: 40 }));
  return new Table({ width: { size: W, type: WidthType.DXA }, columnWidths: [W], rows: [new TableRow({ cantSplit: true, children: [
    new TableCell({ width: { size: W, type: WidthType.DXA }, margins: { top: 100, bottom: 100, left: 160, right: 160 },
      borders: { top: { style: BorderStyle.SINGLE, size: 4, color: RULE }, bottom: { style: BorderStyle.SINGLE, size: 4, color: RULE },
                 left: { style: BorderStyle.SINGLE, size: 4, color: RULE }, right: { style: BorderStyle.SINGLE, size: 4, color: RULE } },
      children: kids })] })] });
}
function grid(head, rows, widths) {
  const cell = (txt, i, hdr) => new TableCell({ width: { size: widths[i], type: WidthType.DXA },
    shading: hdr ? { fill: "E8EBF0", type: ShadingType.CLEAR, color: "auto" } : undefined,
    margins: { top: 80, bottom: 80, left: 120, right: 120 },
    borders: { top: { style: BorderStyle.SINGLE, size: 4, color: RULE }, bottom: { style: BorderStyle.SINGLE, size: 4, color: RULE },
               left: { style: BorderStyle.SINGLE, size: 4, color: RULE }, right: { style: BorderStyle.SINGLE, size: 4, color: RULE } },
    children: [p(t(txt, { bold: hdr, size: 19 }), { before: 10, after: 10 })] });
  return new Table({ width: { size: W, type: WidthType.DXA }, columnWidths: widths,
    rows: [new TableRow({ tableHeader: true, children: head.map((h, i) => cell(h, i, true)) }),
           ...rows.map((r) => new TableRow({ children: r.map((x, i) => cell(x, i, false)) }))] });
}
function doc(headerText, children) {
  return new Document({
    styles: { default: { document: { run: { font: FONT, size: 21 } } } },
    sections: [{
      properties: { page: { size: { width: 12240, height: 15840 }, margin: { top: 1440, bottom: 1440, left: 1440, right: 1440 } } },
      headers: { default: new Header({ children: [new Paragraph({ alignment: AlignmentType.RIGHT,
        children: [t(headerText, { size: 16, color: GREY })] })] }) },
      footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER, children: [
        new TextRun({ children: ["Page ", PageNumber.CURRENT, " of ", PageNumber.TOTAL_PAGES], font: FONT, size: 16, color: GREY })] })] }) },
      children,
    }],
  });
}

// ------------------------------------------------------------------------------------------- request form
const form = doc("psf-verify — PoC Request Form", [
  ...title("PSF-VERIFY — POC REQUEST FORM", "Tell us what you want to check, so we can scope it before starting."),
  box([
    "This form takes about five minutes. It lets us scope an evaluation of psf-verify on your own compiled circuits before any commitment on either side.",
    "psf-verify (0.1) adds checks made of your own compiled circuit to the same job: a floor, a |0> mirror and a Clifford twin. It reads them back from the raw counts and reports, beside your result, whether the result can be read and how much of the signal the device kept. It never corrects a result, never reads a calibration number and never places or routes your circuit: you compile it with any compiler you like, for the CZ / RZ / SX / X gate set.",
    "If your computation is sensitive, we send a Mutual NDA first. You only need to describe its shape here.",
  ]),
  section("1", "Your organization"),
  field("Company / organization name:"), field("Primary contact (name, role):"), field("Email:"),
  field("How did you find psf-verify?", "e.g. paper, GitHub, referral"),

  section("2", "The circuits you want checked"),
  hint("Rough shape only at this stage. The circuits themselves (QPY) can wait for the NDA, if one is needed."),
  field("Number of circuits per job:"), field("Approximate qubit count per circuit:"),
  field("Approximate CZ count / layers:"),
  field("Compiler used:", "e.g. Qiskit, TKET, BQSKit, your own; any compiler whose output uses CZ, RZ, SX, X"),
  check("The compiled circuits use only CZ, RZ, SX and X (with measurements, barriers, delays)", "psf-verify 0.1's gate set"),
  check("They use fractional-angle gates (rzz, rx) or another gate set", "not handled by psf-verify 0.1; we say so before anything runs"),
  field("Format we will receive:", "QPY (Qiskit's circuit file), or describe"),

  section("3", "Device and access"),
  check("A specific IBM device", "name it below"),
  check("Simulation only (a fake device with its noise model, no IBM account needed)"),
  field("Device name, if known:"), field("Shots per circuit:"),
  label("Who runs the jobs on the device?"),
  check("We run them on our own IBM Quantum account", "we provide the job and the commands; we never handle your key"),
  check("Not decided yet"),

  section("4", "What you want to know"),
  check("Whether each result can be read, and the share of the signal the device kept"),
  check("Accuracy against a known answer", "give the exact values if you have them; without them the circuit itself is not judged"),
  check("Where in your circuit the device loses the signal (the mirror's flagged qubits)"),
  check("The quantity you care about (e.g. a magnetisation, a correlation), reported raw beside the checks"),
  check("Device time, including the checks (billed seconds)"),
  check("Something else:"),
  field("If something else, describe:"),

  section("5", "Confidentiality"),
  check("Our computation is not sensitive — no NDA needed to proceed"),
  check("Our computation is sensitive — please send the Mutual NDA first", "psf-os's POC folder holds the template"),
  check("Not sure yet — let's discuss"),

  section("6", "Anything else we should know?"),
  writeBox("", 4),
  p(t(""), { after: 120 }),
  p([t("Send this completed form to love.os.architect@proton.me. We confirm the scope, send a Mutual NDA if you asked for one, and fix the test in writing (which circuits, which checks, what is reported) before anything is run.",
    { italics: true, color: GREY, size: 19 })]),
]);

// ------------------------------------------------------------------------------------------- report template
const report = doc("psf-verify — PoC Report", [
  ...title("PSF-VERIFY — POC REPORT", "Each result with its checks; the headline number beside the essential one."),
  field("Prepared for:"), field("Date (CET):"), field("Prepared by:", "TN Holdings"),

  section("1", "Summary"),
  writeBox("Two or three sentences. Give the headline number and, next to it, the essential number: whether the result can be read and how much of the signal the device kept. A reader who stops here should know what happened.", 3),

  section("2", "The circuits"),
  hint("What was checked, in enough detail to repeat it, without disclosing confidential content."),
  field("Number of circuits, qubits, CZ count:"), field("Compiler and settings (as given):"),
  field("Known answer (how it was computed), if any:", "e.g. state vector, stabilizer simulation"),
  field("Device or simulator, run dates (CET):"),

  section("3", "Method"),
  hint("What was added and how it was read, so the numbers in Section 4 can be checked, not just trusted."),
  field("psf-verify version (commit):"),
  field("Checks added to the same job:", "floor, |0> mirror, Clifford twin; built from the circuits as received"),
  field("Shots, options:", "e.g. 1000 shots; dynamical decoupling and twirling off; no error mitigation"),
  field("Job ids, billed seconds:"),

  section("4", "Results"),
  grid(["Circuit", "Headline (reads? M)", "Essential (r, MSE; twin r_twin)", "Mirror flags / floor"], [
    ["", "", "", ""], ["", "", "", ""], ["", "", "", ""],
  ], [2340, 2340, 2340, 2340]),
  p(t(""), { after: 60 }),
  writeBox("Headline and essential numbers, side by side, raw. Say where the twin's pattern is flat (it then carries no shape), which qubits the mirror flagged, and every result that does not read.", 3),

  section("5", "Limitations"),
  writeBox("What this PoC does not establish: the twin can be nearly the identity for small angles; the mirror does not see errors that cancel; psf-verify 0.1 handles the CZ / RZ / SX / X gate set and has been tested on IBM Heron records only; one device and day.", 3),

  section("6", "Recommended next step"),
  writeBox("One of: a deeper evaluation; a commercial conversation (settled in a separate agreement, not in this report); or these circuits are not a good fit today, and why.", 3),
]);

const out = process.argv[2];
Promise.all([Packer.toBuffer(form), Packer.toBuffer(report)]).then(([a, b]) => {
  fs.writeFileSync(out + "/psf_verify_poc_request_form.docx", a);
  fs.writeFileSync(out + "/psf_verify_poc_report_template.docx", b);
  console.log("written");
});
