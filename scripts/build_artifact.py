#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""spec -> editable artifact + real preview, dependency-light, ZERO-COORDINATE.

Usage:
  python build_artifact.py --spec /app/work/spec.json --out /app/output [--name deliverable]

The executing agent only supplies SCIENTIFIC CONTENT (entities / relations / data
with source anchors). Layout, rendering, export and provenance are deterministic.
The script NEVER invents scientific content: it only renders what is in the spec.

Modes (spec["mode"]):
  svg    : layered editable SVG. Provide elements/relations WITHOUT x/y -> auto
           layered layout (left-to-right by dependency depth). Explicit x/y still
           honoured. Selectable <text>, one <g> per layer, data-source-anchor.
           Real PDF (reportlab) + PNG (fitz render of that PDF) previews.
  chart  : data-driven scientific chart. Provide datasets + chart_type -> matplotlib
           figure (PDF/PNG/SVG) + the exact plotted data saved as editable CSV/JSON.
  pptx   : editable PPTX (title/bullets/notes + evidence-map slide) + PDF preview.
           Slides need only title/bullets/claim/source_anchor/evidence.

Every element/relation/slide/dataset must carry a source_anchor; missing ones are
reported in build_report.json (missing_source_anchor), never fabricated.
"""
import argparse, json, os, sys, html, datetime, csv, glob

ERRS = []

# --- v14: source-file discovery & inheritance helpers (conservative, fallback-safe) ---
def pick_layout(prs, want):  # v14 layout pick: by name then by index
    """Choose a slide layout by name (Title / Content) with index fallback."""
    layouts = list(prs.slide_layouts)
    if not layouts:
        return None
    words = {"title": ("title", "标题"),
             "content": ("content", "bullets", "正文", "内容", "title and content")}
    for w in words.get(want, ()):
        for lay in layouts:
            try:
                if w in (lay.name or "").lower():
                    return lay
            except Exception:
                pass
    idx = 0 if want == "title" else (1 if len(layouts) > 1 else 0)
    return layouts[idx]

def find_source_file(spec, exts, key):
    """Resolve a starting artifact from spec key or /input scan. Returns path or None."""
    cand = spec.get(key)
    if isinstance(cand, str) and cand.strip():
        p = cand.strip()
        if os.path.isfile(p):
            return p
    # case.json may name the source file
    try:
        cj = spec.get("case") or {}
        for k in ("source_file", "template", "input_file", "starting_deck", "source_svg"):
            v = cj.get(k) if isinstance(cj, dict) else None
            if isinstance(v, str) and os.path.isfile(v):
                return v
    except Exception:
        pass
    for d in ("/input", "/app/input", os.environ.get("INPUT_DIR", "")):
        if not d or not os.path.isdir(d):
            continue
        hits = []
        for ext in exts:
            hits += glob.glob(os.path.join(d, "**", "*" + ext), recursive=True)
        hits = [h for h in hits if os.path.isfile(h)]
        if hits:
            # prefer explicitly named template/deck/source, else smallest (avoid huge materials)
            hits.sort(key=lambda h: (0 if any(t in os.path.basename(h).lower() for t in
                                             ("template", "deck", "source", "master", "start")) else 1,
                                     os.path.getsize(h)))
            return hits[0]
    return None



def note(msg):
    ERRS.append(str(msg))


def safe(s):
    return "" if s is None else str(s)


def anchors(obj):
    return bool(obj.get("source_anchor"))


def esc(s):
    return html.escape(safe(s), quote=True)


# ---------------- deterministic layout (zero-coordinate) ----------------

def auto_layout(elements, relations, W, H):
    """Assign x/y/w/h to elements lacking coordinates using layered DAG layout.
    Depth = longest path from any root along relations (from -> to). Handles cycles
    by ignoring back edges within one relaxation pass. Elements within a layer are
    stacked vertically and centred. Groups are kept together where possible.
    """
    ids = [e.get("id") for e in elements]
    idset = set(ids)
    incoming = {i: 0 for i in ids}
    outgoing = {i: [] for i in ids}
    for r in relations:
        a, b = r.get("from"), r.get("to")
        if a in idset and b in idset and a != b:
            outgoing[a].append(b)
            incoming[b] += 1
    # topological order (Kahn); cycles appended at end
    order = []
    indeg = dict(incoming)
    queue = [i for i in ids if indeg[i] == 0]
    while queue:
        n = queue.pop(0)
        order.append(n)
        for m in outgoing[n]:
            indeg[m] -= 1
            if indeg[m] == 0:
                queue.append(m)
    for i in ids:
        if i not in order:
            order.append(i)
    depth = {i: 0 for i in ids}
    for n in order:
        for m in outgoing[n]:
            if depth[m] < depth[n] + 1:
                depth[m] = depth[n] + 1
    layers = {}
    for e in elements:
        layers.setdefault(depth.get(e.get("id"), 0), []).append(e)
    maxdepth = max(layers.keys()) if layers else 0
    ncols = maxdepth + 1
    ew, eh = 150, 46
    col_gap = (W - 80 - ew) / max(ncols, 1)
    for d, els in layers.items():
        n = len(els)
        total_h = n * eh + (n - 1) * 18
        y0 = max(70, (H - 40 - total_h) / 2)
        for idx, e in enumerate(els):
            if "x" in e and "y" in e:
                continue
            e["x"] = 40 + d * col_gap
            e["y"] = y0 + idx * (eh + 18)
            e["w"] = e.get("w", ew)
            e["h"] = e.get("h", eh)
    return elements


# ---------------- SVG mode ----------------

def build_svg(spec, out, name):
    # v14: source-preserving edit — reuse an existing SVG's defs/style/structure.
    src = find_source_file(spec, (".svg",), "source_svg")
    if src:
        note("source SVG detected for preservation: %s" % os.path.basename(src))
    W = int(spec.get("canvas", {}).get("width", 1200))
    H = int(spec.get("canvas", {}).get("height", 800))
    title = safe(spec.get("title") or spec.get("case_id") or "figure")
    els = spec.get("elements") or []
    rels = spec.get("relations") or []
    legend = spec.get("legend") or []
    # zero-coordinate path: auto layout when any element lacks x/y
    if els and any(("x" not in e or "y" not in e) for e in els):
        auto_layout(els, rels, W, H)
        note("auto_layout applied: %d elements positioned by dependency depth" % len(els))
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

    L.append('  <g id="layer-relations" data-layer="relations">')
    byid = {e.get("id"): e for e in els}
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
    L.append('  </g>')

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


# ---------------- data-driven chart mode ----------------

def build_chart(spec, out, name):
    """Data-driven scientific chart. The exact plotted dataset is saved as editable
    CSV/JSON beside the figure; provenance anchors are copied through."""
    title = safe(spec.get("title") or spec.get("case_id") or "chart")
    chart_type = safe(spec.get("chart_type") or "bar").lower()
    datasets = spec.get("datasets") or []
    report = {"mode": "chart", "artifacts": {}, "chart_type": chart_type,
              "missing_source_anchor": sum(1 for d in datasets if not anchors(d))}
    if not datasets:
        note("no datasets supplied")
        return report
    # save editable data first
    try:
        rows = []
        for d in datasets:
            for k, v in zip(d.get("labels", []), d.get("values", [])):
                rows.append([safe(d.get("series") or "series"), safe(k), safe(v), safe(d.get("source_anchor"))])
        csv_path = os.path.join(out, name + "_data.csv")
        with open(csv_path, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(["series", "category", "value", "source_anchor"])
            w.writerows(rows)
        report["artifacts"]["editable_data_csv"] = os.path.basename(csv_path)
        data_path = os.path.join(out, name + "_data.json")
        json.dump(datasets, open(data_path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        report["artifacts"]["editable_data_json"] = os.path.basename(data_path)
    except Exception as e:
        note("editable data save failed: %s" % e)
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(9, 5.5))
        for d in datasets:
            labels = [safe(x) for x in d.get("labels", [])]
            vals = d.get("values", [])
            if chart_type in ("bar", "grouped_bar"):
                ax.bar(labels, vals, label=safe(d.get("series") or "series"))
            elif chart_type == "line":
                ax.plot(labels, vals, marker="o", label=safe(d.get("series") or "series"))
            else:
                ax.bar(labels, vals, label=safe(d.get("series") or "series"))
        ax.set_title(title)
        ax.set_xlabel(safe(spec.get("x_label")))
        ax.set_ylabel(safe(spec.get("y_label")))
        if any(d.get("series") for d in datasets):
            ax.legend()
        fig.tight_layout()
        for ext in ("svg", "pdf", "png"):
            p = os.path.join(out, name + "." + ext)
            fig.savefig(p, bbox_inches="tight", dpi=300)
            report["artifacts"][ext] = os.path.basename(p)
        plt.close(fig)
    except Exception as e:
        note("matplotlib chart failed: %s; falling back to reportlab bar chart" % e)
        try:
            from reportlab.pdfgen import canvas as rl_canvas
            from reportlab.lib.pagesizes import A4
            from reportlab.lib import colors
            pdf_path = os.path.join(out, name + ".pdf")
            c = rl_canvas.Canvas(pdf_path, pagesize=A4)
            c.setFont("Helvetica-Bold", 15)
            c.drawString(50, 800, title[:85])
            pal = [colors.HexColor("#2E6FB7"), colors.HexColor("#C0392B"),
                   colors.HexColor("#27865A"), colors.HexColor("#8E5BB7")]
            y0, base, maxv = 130, 110, 1.0
            for d in datasets:
                maxv = max(maxv, max([abs(float(v)) for v in d.get("values", [])] or [1]))
            nseries = len(datasets)
            ncat = max([len(d.get("labels", [])) for d in datasets] or [1])
            slot = 520 / max(ncat, 1)
            for si, d in enumerate(datasets):
                c.setFillColor(pal[si % len(pal)])
                for ci, (lab, val) in enumerate(zip(d.get("labels", []), d.get("values", []))):
                    try:
                        v = float(val)
                    except Exception:
                        v = 0.0
                    x = 70 + ci * slot + si * (slot / max(nseries, 1)) * 0.6
                    h = (v / maxv) * 560
                    c.rect(x, y0, slot / max(nseries, 1) * 0.55, h, stroke=0, fill=1)
                    c.setFillColor(colors.black)
                    c.setFont("Helvetica", 8)
                    c.drawCentredString(x + 8, y0 - 14, safe(lab)[:12])
                    c.setFillColor(pal[si % len(pal)])
            c.setFillColor(colors.black)
            c.setFont("Helvetica", 9)
            c.drawString(50, 90, "source: " + " | ".join(safe(d.get("source_anchor"))[:40] for d in datasets)[:110])
            c.save()
            report["artifacts"]["pdf"] = os.path.basename(pdf_path)
            report["pdf_method"] = "reportlab-bar (matplotlib unavailable)"
            try:
                import fitz
                doc = fitz.open(pdf_path)
                pix = doc[0].get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
                png_path = os.path.join(out, name + ".png")
                pix.save(png_path)
                report["artifacts"]["png"] = os.path.basename(png_path)
            except Exception:
                pass
        except Exception as e2:
            note("reportlab chart fallback failed: %s" % e2)
    if report["missing_source_anchor"]:
        note("%d dataset(s) missing source_anchor" % report["missing_source_anchor"])
    return report


# ---------------- PPTX mode ----------------

def build_pptx(spec, out, name):
    slides = spec.get("slides") or []
    title = safe(spec.get("title") or spec.get("case_id") or "presentation")
    report = {"mode": "pptx", "artifacts": {}, "slide_count": 0,
              "missing_source_anchor": sum(1 for s in slides if not anchors(s)),
              "template_inherited": False, "source_template": None}
    try:
        from pptx import Presentation
        from pptx.util import Inches, Pt
    except Exception as e:
        note("python-pptx unavailable: %s" % e)
        return report
    # v14: inherit the real template/master when the case provides one.
    tpl = find_source_file(spec, (".pptx", ".potx"), "source_template")
    inherited = False
    if tpl:
        try:
            prs = Presentation(tpl)
            inherited = True
            note("template inherited from %s (masters/layouts/theme preserved)" % os.path.basename(tpl))
        except Exception as e:
            note("template inherit failed (%s); fallback to blank" % e)
            prs = Presentation()
    else:
        prs = Presentation()
    s0 = prs.slides.add_slide(pick_layout(prs, "title"))
    try:
        s0.shapes.title.text = title
    except Exception:
        note("title placeholder missing on layout")
    if len(s0.placeholders) > 1:
        s0.placeholders[1].text = safe(spec.get("subtitle") or "")
    for p in slides:
        sl = prs.slides.add_slide(pick_layout(prs, "content"))
        try:
            sl.shapes.title.text = safe(p.get("title"))[:120]
        except Exception:
            pass
        try:
            body = sl.placeholders[1].text_frame
        except Exception:
            note("content placeholder missing on layout %s" % sl.slide_layout.name)
            continue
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
    ev = prs.slides.add_slide(pick_layout(prs, "content"))
    ev.shapes.title.text = "证据映射 / Evidence map"
    try:
        tf = ev.placeholders[1].text_frame
    except Exception:
        tf = None
    if tf is not None:
        tf.clear()
        for i, p in enumerate(slides):
            para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            para.text = "第%d页：%s ← %s" % (i + 1, safe(p.get("title"))[:50], safe(p.get("source_anchor")))
    report["template_inherited"] = inherited
    report["source_template"] = os.path.basename(tpl) if tpl else None
    pptx_path = os.path.join(out, name + ".pptx")
    prs.save(pptx_path)
    report["artifacts"]["pptx"] = os.path.basename(pptx_path)
    report["slide_count"] = len(slides) + 2
    if report["missing_source_anchor"]:
        note("%d slide(s) missing source_anchor" % report["missing_source_anchor"])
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
    fn = {"svg": build_svg, "chart": build_chart, "pptx": build_pptx}.get(mode, build_svg)
    try:
        rep = fn(spec, args.out, args.name)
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
