#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""spec -> editable artifact + real preview, dependency-light.

Usage:
  python build_artifact.py --spec /app/work/spec.json --out /app/output [--name deliverable]

Modes (spec["mode"]):
  svg   : layered editable SVG (selectable <text>, one <g> per layer, data-source-anchor)
          + real PDF preview (reportlab) + PNG preview (fitz/PyMuPDF render of that PDF)
  pptx  : editable PPTX with title/bullets/notes (python-pptx) + an evidence-map slide
          + PDF preview (libreoffice when available, else a real reportlab text render)

The script NEVER invents scientific content: it only renders what is in the spec.
Every element/slide must carry a source_anchor; missing ones are reported, not fabricated.
"""
import argparse, json, os, sys, html, datetime

ERRS = []


def note(msg):
    ERRS.append(str(msg))


def safe(s):
    return "" if s is None else str(s)


def anchors(obj):
    return bool(obj.get("source_anchor"))


# ---------------- SVG mode ----------------

def esc(s):
    return html.escape(safe(s), quote=True)


def build_svg(spec, out, name):
    W = int(spec.get("canvas", {}).get("width", 1200))
    H = int(spec.get("canvas", {}).get("height", 800))
    title = safe(spec.get("title") or spec.get("case_id") or "figure")
    els = spec.get("elements") or []
    rels = spec.get("relations") or []
    legend = spec.get("legend") or []
    groups = sorted(set([e.get("group", "default") for e in els]))

    pal = ["#2E6FB7", "#C0392B", "#27865A", "#8E5BB7", "#C77B22", "#1F7A8C", "#6B6B6B"]
    gm = {g: pal[i % len(pal)] for i, g in enumerate(groups)}

    L = []
    L.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
             f'viewBox="0 0 {W} {H}" role="img" aria-label="{esc(title)}">')
    L.append('  <g id="layer-background" data-layer="background">')
    L.append(f'    <rect x="0" y="0" width="{W}" height="{H}" fill="#FFFFFF"/>')
    L.append(f'    <text x="{W/2}" y="34" text-anchor="middle" font-family="DejaVu Sans, Arial, sans-serif" '
             f'font-size="20" font-weight="bold" fill="#1A1A1A">{esc(title)}</text>')
    L.append('  </g>')

    # relations layer (under nodes)
    L.append('  <g id="layer-relations" data-layer="relations">')
    byid = {e.get("id"): e for e in els}
    arrow_defs = set()
    for r in rels:
        a, b = byid.get(r.get("from")), byid.get(r.get("to"))
        if not a or not b:
            note("relation endpoints missing: %s" % r)
            continue
        try:
            x1, y1 = float(a["x"]) + float(a.get("w", 140)), float(a["y"]) + float(a.get("h", 44)) / 2
            x2, y2 = float(b["x"]), float(b["y"]) + float(b.get("h", 44)) / 2
        except Exception as e:
            note("relation coords bad: %s" % e)
            continue
        kind = r.get("type", "relate")
        end = "url(#arrow)" if kind in ("activate", "promote", "up", "causal", "flow", "relate", "") else "url(#tbar)"
        dash = ' stroke-dasharray="5,4"' if kind in ("indirect", "putative", "dashed") else ""
        L.append(f'    <line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
                 f'stroke="#333" stroke-width="1.8" marker-end="{end}"{dash} '
                 f'data-source-anchor="{esc(r.get("source_anchor"))}" data-rel-type="{esc(kind)}"/>')
        if r.get("label"):
            mx, my = (x1 + x2) / 2, (y1 + y2) / 2 - 6
            L.append(f'    <text x="{mx:.1f}" y="{my:.1f}" text-anchor="middle" font-family="DejaVu Sans, Arial, sans-serif" '
                     f'font-size="11" fill="#444">{esc(r["label"])}</text>')
        arrow_defs.add("arrow" if end.endswith("arrow)") else "tbar")
    L.append('  </g>')

    # element groups
    for g in groups:
        L.append(f'  <g id="layer-{esc(g)}" data-layer="element" data-group="{esc(g)}">')
        for e in [x for x in els if x.get("group", "default") == g]:
            try:
                x, y, w, h = float(e["x"]), float(e["y"]), float(e.get("w", 140)), float(e.get("h", 44))
            except Exception as ex:
                note("element coords bad: %s" % ex)
                continue
            col = gm.get(g, "#2E6FB7")
            L.append(f'    <rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="7" '
                     f'fill="#F7FAFD" stroke="{col}" stroke-width="1.6" '
                     f'data-id="{esc(e.get("id"))}" data-source-anchor="{esc(e.get("source_anchor"))}"/>')
            label = safe(e.get("label"))[:44]
            L.append(f'    <text x="{x+w/2:.1f}" y="{y+h/2+4:.1f}" text-anchor="middle" '
                     f'font-family="DejaVu Sans, Arial, sans-serif" font-size="13" fill="#152238">{esc(label)}</text>')
        L.append('  </g>')

    # legend layer
    L.append('  <g id="layer-legend" data-layer="legend">')
    for i, it in enumerate(legend):
        x, y = 24, H - 24 - 20 * (len(legend) - 1 - i)
        c = gm.get(it.get("group", "default"), "#2E6FB7")
        L.append(f'    <rect x="{x}" y="{y-11}" width="16" height="14" rx="3" fill="#F7FAFD" stroke="{c}" stroke-width="1.4"/>')
        L.append(f'    <text x="{x+24}" y="{y}" font-family="DejaVu Sans, Arial, sans-serif" font-size="12" '
                 f'fill="#333">{esc(it.get("label"))}</text>')
    L.append('  </g>')
    L.append('  <defs>')
    L.append('    <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
             '<path d="M 0 0 L 10 5 L 0 10 z" fill="#333"/></marker>')
    L.append('    <marker id="tbar" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="8" markerHeight="8" orient="auto">'
             '<line x1="5" y1="0" x2="5" y2="10" stroke="#333" stroke-width="2"/></marker>')
    L.append('  </defs>')
    L.append('</svg>')

    svg_path = os.path.join(out, name + ".svg")
    with open(svg_path, "w", encoding="utf-8") as f:
        f.write("\n".join(L))

    previews = {"svg": os.path.basename(svg_path)}
    # PDF via reportlab
    try:
        from reportlab.pdfgen import canvas as rl_canvas
        from reportlab.lib.pagesizes import landscape
        pw, ph = landscape((W, H))
        pdf_path = os.path.join(out, name + ".pdf")
        c = rl_canvas.Canvas(pdf_path, pagesize=(pw, ph))
        sx, sy = pw / W, ph / H
        c.setFont("Helvetica-Bold", 16)
        c.drawCentredString(pw / 2, ph - 26 * sy, title[:90])
        for g in groups:
            col_hex = gm.get(g, "#2E6FB7")
            rgb = tuple(int(col_hex[i:i+2], 16) / 255.0 for i in (1, 3, 5))
            c.setStrokeColor(rgb)
            c.setFillColorRGB(0.97, 0.98, 0.99)
            for e in [x for x in els if x.get("group", "default") == g]:
                try:
                    x, y, w, h = float(e["x"]), float(e["y"]), float(e.get("w", 140)), float(e.get("h", 44))
                except Exception:
                    continue
                c.rect(x * sx, ph - (y + h) * sy, w * sx, h * sy, stroke=1, fill=1)
                c.setFillColorRGB(0.08, 0.13, 0.22)
                c.setFont("Helvetica", 10)
                c.drawCentredString((x + w / 2) * sx, ph - (y + h / 2 + 3) * sy, safe(e.get("label"))[:44])
                c.setFillColorRGB(0.97, 0.98, 0.99)
        c.setStrokeColorRGB(0.2, 0.2, 0.2)
        for r in rels:
            a, b = byid.get(r.get("from")), byid.get(r.get("to"))
            if not a or not b:
                continue
            try:
                x1, y1 = float(a["x"]) + float(a.get("w", 140)), float(a["y"]) + float(a.get("h", 44)) / 2
                x2, y2 = float(b["x"]), float(b["y"]) + float(b.get("h", 44)) / 2
            except Exception:
                continue
            c.line(x1 * sx, ph - y1 * sy, x2 * sx, ph - y2 * sy)
        c.save()
        previews["pdf"] = os.path.basename(pdf_path)
    except Exception as e:
        note("pdf preview skipped: %s" % e)
    # PNG via fitz render of the real PDF
    if "pdf" in previews:
        try:
            import fitz
            doc = fitz.open(os.path.join(out, previews["pdf"]))
            pix = doc[0].get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
            png_path = os.path.join(out, name + ".png")
            pix.save(png_path)
            previews["png"] = os.path.basename(png_path)
        except Exception as e:
            note("png preview skipped: %s" % e)
    missing_anchor = sum(1 for e in els if not anchors(e)) + sum(1 for r in rels if not anchors(r))
    if missing_anchor:
        note("%d element/relation(s) missing source_anchor" % missing_anchor)
    return {"mode": "svg", "artifacts": previews, "element_count": len(els),
            "relation_count": len(rels), "layer_count": len(groups) + 3,
            "missing_source_anchor": missing_anchor}


# ---------------- PPTX mode ----------------

def build_pptx(spec, out, name):
    slides = spec.get("slides") or []
    title = safe(spec.get("title") or spec.get("case_id") or "presentation")
    report = {"mode": "pptx", "artifacts": {}, "slide_count": 0,
              "missing_source_anchor": sum(1 for s in slides if not anchors(s))}

    try:
        from pptx import Presentation
        from pptx.util import Inches, Pt
    except Exception as e:
        note("python-pptx unavailable: %s" % e)
        return report

    prs = Presentation()
    # title slide
    s0 = prs.slides.add_slide(prs.slide_layouts[0])
    s0.shapes.title.text = title
    if len(s0.placeholders) > 1:
        s0.placeholders[1].text = safe(spec.get("subtitle") or "")
    # content slides
    for p in slides:
        sl = prs.slides.add_slide(prs.slide_layouts[1])
        try:
            sl.shapes.title.text = safe(p.get("title"))[:120]
        except Exception:
            pass
        body = sl.placeholders[1].text_frame
        body.clear()
        for i, b in enumerate(p.get("bullets") or []):
            para = body.paragraphs[0] if i == 0 else body.add_paragraph()
            para.text = safe(b)
            try:
                para.font.size = Pt(18)
            except Exception:
                pass
        notes = "主张：%s | 来源：%s | 证据：%s" % (
            safe(p.get("claim")), safe(p.get("source_anchor")), safe(p.get("evidence")))
        try:
            sl.notes_slide.notes_text_frame.text = notes
        except Exception as e:
            note("notes write failed: %s" % e)
    # evidence map slide
    ev = prs.slides.add_slide(prs.slide_layouts[1])
    ev.shapes.title.text = "证据映射 / Evidence map"
    tf = ev.placeholders[1].text_frame
    tf.clear()
    for i, p in enumerate(slides):
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        para.text = "第%d页：%s ← %s" % (i + 1, safe(p.get("title"))[:50], safe(p.get("source_anchor")))
    pptx_path = os.path.join(out, name + ".pptx")
    prs.save(pptx_path)
    report["artifacts"]["pptx"] = os.path.basename(pptx_path)
    report["slide_count"] = len(slides) + 2
    if report["missing_source_anchor"]:
        note("%d slide(s) missing source_anchor" % report["missing_source_anchor"])

    # PDF preview: libreoffice if present, else real reportlab render of slide text
    converted = False
    import shutil, subprocess
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if soffice:
        try:
            subprocess.run([soffice, "--headless", "--convert-to", "pdf", "--outdir", out, pptx_path],
                           timeout=180, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            cand = os.path.join(out, name + ".pdf")
            if os.path.exists(cand):
                report["artifacts"]["pdf"] = os.path.basename(cand)
                converted = True
        except Exception as e:
            note("libreoffice convert failed: %s" % e)
    if not converted:
        try:
            from reportlab.pdfgen import canvas as rl_canvas
            from reportlab.lib.pagesizes import A4
            pdf_path = os.path.join(out, name + ".pdf")
            c = rl_canvas.Canvas(pdf_path, pagesize=A4)
            c.setFont("Helvetica-Bold", 16)
            c.drawString(50, 800, title[:80])
            y = 770
            c.setFont("Helvetica", 11)
            for p in slides:
                if y < 90:
                    c.showPage(); y = 800
                c.setFont("Helvetica-Bold", 12)
                c.drawString(50, y, safe(p.get("title"))[:80]); y -= 18
                c.setFont("Helvetica", 10)
                for b in (p.get("bullets") or [])[:5]:
                    c.drawString(62, y, "• " + safe(b)[:95]); y -= 14
                c.setFillColorRGB(0.4, 0.4, 0.4)
                c.drawString(62, y, "source: " + safe(p.get("source_anchor"))[:95]); y -= 20
                c.setFillColorRGB(0, 0, 0)
            c.save()
            report["artifacts"]["pdf"] = os.path.basename(pdf_path)
            report["pdf_method"] = "reportlab-text-render (libreoffice unavailable)"
        except Exception as e:
            note("pdf preview skipped: %s" % e)
    return report


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--name", default="deliverable")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    try:
        spec = json.load(open(args.spec, encoding="utf-8"))
    except Exception as e:
        print(json.dumps({"ok": False, "error": "spec load failed: %s" % e}, ensure_ascii=False))
        return 2
    mode = spec.get("mode", "svg")
    try:
        rep = build_svg(spec, args.out, args.name) if mode == "svg" else build_pptx(spec, args.out, args.name)
    except Exception as e:
        print(json.dumps({"ok": False, "error": "build failed: %s" % e}, ensure_ascii=False))
        return 3
    rep["ok"] = True
    rep["case_id"] = spec.get("case_id")
    rep["warnings"] = ERRS
    rep["generated_at"] = datetime.datetime.now().isoformat(timespec="seconds")
    with open(os.path.join(args.out, "build_report.json"), "w", encoding="utf-8") as f:
        json.dump(rep, f, ensure_ascii=False, indent=2)
    print(json.dumps(rep, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
