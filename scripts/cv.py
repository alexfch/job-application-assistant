#!/usr/bin/env python3
"""Read, edit and check a .docx CV, so the cv-tailor agent does not write document code itself.

  dump  CV.docx
        every paragraph with its number: "[12] * text" (* marks a list item)
  apply CV.docx EDITS.json
        apply all edits, or none. EDITS.json is a list; paragraph numbers are the ones `dump`
        printed for the file as it is now (deleting or inserting does not shift them mid-file):
          {"p": 12, "old": "text now in the paragraph", "new": "text it should say"}
          {"p": 15, "old": "text now in the paragraph", "delete": true}
          {"after": 12, "old": "text now in paragraph 12", "insert": "text of the new paragraph"}
        `old` in a replacement is the whole paragraph or any part of it that occurs once. Only the
        words that differ are touched, so bold labels and other run formatting stay as they are.
        In a delete or insert, `old` only confirms the number: any unique part of that paragraph.
        A new paragraph copies the formatting of paragraph `after`. To give it bold text, mark that
        text with ** as in Markdown: "insert": "**Quality:** halved escaped defects".
  check CV.docx --base BASE.docx [--max-pages 2] [--images DIR]
        render with LibreOffice and report, against the base CV: page count and room left on the
        last page, fonts, structure, tracked changes and comments, and every changed paragraph
        next to its base version with the words added. --images also saves one PNG per page.
  pdf   CV.docx OUT.pdf
        export to PDF with LibreOffice.

Standard library only; `check` and `pdf` need soffice, and `check` uses poppler's pdfinfo,
pdftotext, pdffonts and pdftoppm.
"""
import argparse
import difflib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from xml.dom import minidom

DOCUMENT = "word/document.xml"
FIXED = {"w:tab": "\t", "w:br": "\n", "w:cr": "\n"}  # shown in the text, never edited


class CvError(Exception):
    pass


def load_document(path):
    with zipfile.ZipFile(path) as zf:
        return minidom.parseString(zf.read(DOCUMENT))


def save_document(path, doc):
    directory = os.path.dirname(os.path.abspath(path))
    fd, tmp = tempfile.mkstemp(dir=directory, suffix=".tmp")
    os.close(fd)
    try:
        with zipfile.ZipFile(path) as src, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as out:
            for info in src.infolist():
                data = doc.toxml(encoding="UTF-8") if info.filename == DOCUMENT else src.read(info)
                out.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED)
        shutil.copymode(path, tmp)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def inside(node, tag):
    node = node.parentNode
    while node is not None:
        if getattr(node, "tagName", None) == tag:
            return True
        node = node.parentNode
    return False


def paragraphs(doc):
    """Paragraphs in document order. A text box is stored twice (mc:Choice and a mc:Fallback copy
    for old readers); only the first is numbered."""
    return [p for p in doc.getElementsByTagName("w:p") if not inside(p, "mc:Fallback")]


def pieces(paragraph):
    """[(node, text)] for the paragraph's own text, skipping paragraphs nested in it (text boxes)."""
    out = []

    def walk(node):
        for child in node.childNodes:
            tag = getattr(child, "tagName", None)
            if tag is None or tag in ("w:p", "w:pPr", "w:rPr", "w:del"):
                continue
            if tag == "w:t":
                out.append((child, "".join(c.data for c in child.childNodes)))
            elif tag in FIXED and child.parentNode.tagName == "w:r":
                out.append((child, FIXED[tag]))
            else:
                walk(child)

    walk(paragraph)
    return out


def text_of(paragraph):
    return "".join(text for _, text in pieces(paragraph))


def is_list_item(paragraph):
    for child in paragraph.childNodes:
        if getattr(child, "tagName", None) == "w:pPr":
            return bool(child.getElementsByTagName("w:numPr"))
    return False


def set_node_text(node, text):
    for child in list(node.childNodes):
        node.removeChild(child)
    node.appendChild(node.ownerDocument.createTextNode(text))
    if text != text.strip():
        node.setAttribute("xml:space", "preserve")


def splice(paragraph, start, end, new):
    """Replace characters [start, end) of the paragraph's text. The new text takes the formatting
    of the first replaced character."""
    offset, placed = 0, False
    for node, text in pieces(paragraph):
        lo, hi = offset, offset + len(text)
        offset = hi
        if hi <= start or lo >= end:
            continue
        if node.tagName != "w:t":
            raise CvError("the change crosses a tab or line break; edit the text on each side separately")
        a, b = max(start, lo) - lo, min(end, hi) - lo
        set_node_text(node, text[:a] + ("" if placed else new) + text[b:])
        placed = True
    if not placed:
        raise CvError("could not place the change in the paragraph")


def changes(old, new):
    """[(start, end, replacement)] in `old`'s coordinates, on word boundaries."""
    token = r"\w+|[^\w\s]|\s+"
    a, b = re.findall(token, old), re.findall(token, new)
    starts = [0]
    for t in a:
        starts.append(starts[-1] + len(t))
    merged = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        # Changes separated only by whitespace belong together.
        if merged and "".join(a[merged[-1][1]:i1]).isspace():
            merged[-1][1], merged[-1][3] = i2, j2
        else:
            merged.append([i1, i2, j1, j2])
    out = []
    for i1, i2, j1, j2 in merged:
        if i1 == i2:  # pure insertion: take in a neighbouring word, whose formatting it will share
            step = 0
            while i2 + step < len(a) and a[i2 + step].isspace():
                step += 1
            if i2 + step < len(a):
                i2, j2 = i2 + step + 1, j2 + step + 1
            elif i1 > 0:
                i1, j1 = i1 - 1, j1 - 1
        out.append((starts[i1], starts[i2], "".join(b[j1:j2])))
    return out


def replace_in(paragraph, old, new):
    text = text_of(paragraph)
    if text.count(old) != 1:
        raise CvError("`old` occurs %d times in the paragraph, which reads: %s" % (text.count(old), text))
    base = text.index(old)
    if not text:
        raise CvError("the paragraph has no text")
    for start, end, replacement in reversed(changes(old, new)):
        splice(paragraph, base + start, base + end, replacement)


def clone_with_text(paragraph, text):
    new = paragraph.cloneNode(deep=True)
    for attr in ("w14:paraId", "w14:textId"):
        if new.hasAttribute(attr):
            new.removeAttribute(attr)
    for tag in ("w:bookmarkStart", "w:bookmarkEnd"):
        for node in list(new.getElementsByTagName(tag)):
            node.parentNode.removeChild(node)
    texts = [(n, t) for n, t in pieces(new) if n.tagName == "w:t" and t]
    if not texts:
        raise CvError("the paragraph to copy has no text to take formatting from")
    old = text_of(new)
    targets = {id(n): "" for n, _ in texts}
    longest = max(texts, key=lambda item: len(item[1]))[0]
    label_old, label_new = old.find(":"), text.find(":")
    first, first_text = texts[0]
    if len(texts) > 1 and 0 <= label_old <= len(first_text) and label_new >= 0 and longest is not first:
        cut = label_new + 1 if len(first_text) > label_old else label_new
        targets[id(first)], targets[id(longest)] = text[:cut], text[cut:]
    else:
        targets[id(longest)] = text
    for node, _ in texts:
        set_node_text(node, targets[id(node)])
    return new


def is_bold(run):
    for node in run.getElementsByTagName("w:b"):
        if node.parentNode.tagName == "w:rPr" and node.parentNode.parentNode is run:
            return node.getAttribute("w:val") not in ("0", "false", "off")
    return False


def formatted_run(donor, text, bold):
    """A new run holding text, formatted like donor, with bold set as asked."""
    doc = donor.ownerDocument
    run = doc.createElement("w:r")
    props = next((c for c in donor.childNodes if getattr(c, "tagName", None) == "w:rPr"), None)
    props = props.cloneNode(deep=True) if props is not None else doc.createElement("w:rPr")
    if is_bold(donor) != bold:
        for child in [c for c in props.childNodes if getattr(c, "tagName", None) in ("w:b", "w:bCs")]:
            props.removeChild(child)
        if bold:  # the schema wants w:b right after the style and font elements
            after = [c for c in props.childNodes if getattr(c, "tagName", None) not in ("w:rStyle", "w:rFonts")]
            for tag in ("w:b", "w:bCs"):
                props.insertBefore(doc.createElement(tag), after[0] if after else None)
    if props.childNodes:
        run.appendChild(props)
    node = doc.createElement("w:t")
    run.appendChild(node)
    set_node_text(node, text)
    node.setAttribute("xml:space", "preserve")
    return run


def clone_with_markup(paragraph, text):
    """A copy of paragraph that says text, where **marked** parts are bold and the rest is not."""
    parts = text.split("**")
    if len(parts) % 2 == 0:
        raise CvError("`insert` has a ** that is never closed: %s" % text)
    new = clone_with_text(paragraph, "-")
    replaced = [n for n, _ in pieces(new)]
    runs = [n.parentNode for n in replaced if n.tagName == "w:t"]
    donors = {}
    originals = [(n.parentNode, t) for n, t in pieces(paragraph) if n.tagName == "w:t" and t.strip()]
    for run, run_text in sorted(originals, key=lambda item: len(item[1])):
        donors[is_bold(run)] = run  # longest run of each kind wins
    fallback = max(originals, key=lambda item: len(item[1]))[0]
    anchor = runs[0]
    while anchor.parentNode is not new:  # a run inside a hyperlink or similar
        anchor = anchor.parentNode
    for index, part in enumerate(parts):
        if part:
            bold = index % 2 == 1
            new.insertBefore(formatted_run(donors.get(bold, fallback), part, bold), anchor)
    for node in replaced:
        node.parentNode.removeChild(node)
    return new


def fallback_twin(doc, paragraph):
    if not inside(paragraph, "mc:Choice"):
        return None
    text = text_of(paragraph)
    for candidate in doc.getElementsByTagName("w:p"):
        if inside(candidate, "mc:Fallback") and text_of(candidate) == text:
            return candidate
    return None


def apply_edits(path, edits):
    doc = load_document(path)
    numbered = paragraphs(doc)  # resolved once, so numbers stay valid while editing
    report, problems = [], []
    for n, edit in enumerate(edits, start=1):
        try:
            index = edit["after"] if "insert" in edit else edit["p"]
            if not isinstance(index, int) or not 0 <= index < len(numbered):
                raise CvError("there is no paragraph %r" % (index,))
            target, old = numbered[index], edit["old"]
            if not old or old not in text_of(target):
                raise CvError("paragraph %d does not contain `old`; it reads: %s" % (index, text_of(target)))
            if "insert" in edit:
                anchor = target
                while getattr(anchor.nextSibling, "_cv_inserted_after", None) is target:
                    anchor = anchor.nextSibling
                make = clone_with_markup if "**" in edit["insert"] else clone_with_text
                new = make(target, edit["insert"])
                new._cv_inserted_after = target
                target.parentNode.insertBefore(new, anchor.nextSibling)
                report.append("new after [%d]: %s" % (index, edit["insert"]))
            elif edit.get("delete"):
                for tag in ("w:sectPr", "w:drawing", "w:pict"):
                    if target.getElementsByTagName(tag):
                        raise CvError("paragraph %d holds a %s and cannot be deleted" % (index, tag))
                parent = target.parentNode
                if parent.tagName == "w:tc" and len([c for c in parent.childNodes if getattr(c, "tagName", "") == "w:p"]) == 1:
                    raise CvError("paragraph %d is the only one in its table cell and cannot be deleted" % index)
                report.append("deleted [%d]: %s" % (index, text_of(target)))
                parent.removeChild(target)
            else:
                if "**" in edit["new"]:
                    raise CvError("** marks bold only in `insert`. A rewording keeps the formatting of the words it replaces; "
                                  "to change what is bold, delete the paragraph and insert it again")
                twin = fallback_twin(doc, target)
                replace_in(target, old, edit["new"])
                if twin is not None:
                    replace_in(twin, old, edit["new"])
                report.append("changed [%d]: %s" % (index, text_of(target)))
        except KeyError as exc:
            problems.append("edit %d: missing %s" % (n, exc))
        except CvError as exc:
            problems.append("edit %d: %s" % (n, exc))
    if problems:
        raise CvError("nothing was changed:\n" + "\n".join(problems))
    save_document(path, doc)
    return report


def dump(path):
    lines = []
    for index, paragraph in enumerate(paragraphs(load_document(path))):
        text = text_of(paragraph)
        if text.strip():
            lines.append("[%d] %s%s" % (index, "* " if is_list_item(paragraph) else "", text.replace("\n", "\\n").replace("\t", "\\t")))
    return "\n".join(lines)


# ---- rendering and checking ------------------------------------------------------------------

def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=180)


def to_pdf(docx_path, out_path):
    soffice = shutil.which("soffice")
    if not soffice:
        raise CvError("soffice (LibreOffice) not found")
    with tempfile.TemporaryDirectory() as tmp:
        source = os.path.join(tmp, "in.docx")
        shutil.copyfile(docx_path, source)
        # Its own profile, so tailors running in parallel do not block each other.
        profile = pathlib.Path(tmp, "profile").as_uri()
        result = run([soffice, "-env:UserInstallation=" + profile, "--headless", "--convert-to", "pdf", "--outdir", tmp, source])
        produced = os.path.join(tmp, "in.pdf")
        if not os.path.exists(produced):
            raise CvError("LibreOffice did not produce a PDF: %s" % (result.stderr or result.stdout).strip())
        shutil.move(produced, out_path)


def pdf_facts(pdf_path):
    info = run(["pdfinfo", pdf_path]).stdout
    pages = int(re.search(r"(?m)^Pages:\s+(\d+)", info).group(1))
    lines = []
    for page in range(1, pages + 1):
        text = run(["pdftotext", "-f", str(page), "-l", str(page), "-layout", pdf_path, "-"]).stdout
        lines.append(len([l for l in text.splitlines() if l.strip()]))
    fonts = set()
    for row in run(["pdffonts", pdf_path]).stdout.splitlines()[2:]:
        if row.split():
            fonts.add(re.sub(r"^[A-Z]{6}\+", "", row.split()[0]))
    return pages, lines, fonts


def structure(path):
    with zipfile.ZipFile(path) as zf:
        xml = zf.read(DOCUMENT).decode("utf-8")
        # Parsed, so a file that was merely re-saved (different XML declaration) counts as unchanged.
        parts = {n: minidom.parseString(zf.read(n)).documentElement.toxml()
                 for n in zf.namelist() if re.match(r"word/(header|footer)\d*\.xml$", n)}
    count = lambda pattern: len(re.findall(pattern, xml))
    return {
        "tables": count(r"<w:tbl>"), "drawings": count(r"<w:drawing>|<w:pict>"),
        "page setup": re.findall(r"<w:(?:pgSz|pgMar|cols)\b[^>]*>", xml), "headers and footers": parts,
    }, {
        "tracked changes": count(r"<w:(?:ins|del)\b[^>]*w:author"),
        "comments": count(r"<w:commentRangeStart\b"), "highlights": count(r"<w:highlight\b"),
    }


HEDGES = r"\b(estimated|approximately|about|confirmed|roughly)\b"


def pair_up(before, after):
    """Match each new paragraph with the base paragraph it was reworded from; the rest are
    removals and additions, even when they sit next to each other."""
    free, pairs = list(before), []
    for line in after:
        best = max(free, key=lambda old: difflib.SequenceMatcher(None, old.split(), line.split()).ratio(), default=None)
        if best is not None and difflib.SequenceMatcher(None, best.split(), line.split()).ratio() >= 0.4:
            free.remove(best)
            pairs.append((best, line))
        else:
            pairs.append((None, line))
    return [(old, None) for old in free] + pairs


def compare_text(base_path, path):
    def texts(p):
        return [t for t in (text_of(x).strip() for x in paragraphs(load_document(p))) if t]

    base, new = texts(base_path), texts(path)
    base_numbers = set(re.findall(r"\d[\d,.]*", " ".join(base)))
    out = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, base, new, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        for old_line, new_line in pair_up(base[i1:i2], new[j1:j2]):
            if new_line is None:
                out.append("- removed: %s" % old_line)
                continue
            notes = []
            if old_line is None:
                out.append("+ new: %s" % new_line)
                notes.append("%d words" % len(new_line.split()))
            else:
                out.append("~ base:  %s\n  draft: %s" % (old_line, new_line))
                notes.append("%+d words" % (len(new_line.split()) - len(old_line.split())))
            previous = old_line or ""
            hedges = set(re.findall(HEDGES, new_line.lower())) - set(re.findall(HEDGES, previous.lower()))
            if hedges:
                notes.append("new hedge: " + ", ".join(sorted(hedges)))
            if new_line.count("(") > previous.count("("):
                notes.append("new parentheses")
            numbers = {n.strip(".,") for n in re.findall(r"\d[\d,.]*", new_line)} - {n.strip(".,") for n in base_numbers}
            if numbers:
                notes.append("numbers not in the base CV: " + ", ".join(sorted(numbers)))
            out.append("  [%s]" % "; ".join(notes))
    return "\n".join(out) if out else "no text changes"


def check(path, base_path, max_pages=None, images=None):
    out = []
    with tempfile.TemporaryDirectory() as tmp:
        draft_pdf, base_pdf = os.path.join(tmp, "draft.pdf"), os.path.join(tmp, "base.pdf")
        to_pdf(path, draft_pdf)
        to_pdf(base_path, base_pdf)
        pages, lines, fonts = pdf_facts(draft_pdf)
        base_pages, base_lines, base_fonts = pdf_facts(base_pdf)
        limit = "" if max_pages is None else ", limit %d: %s" % (max_pages, "ok" if pages <= max_pages else "OVER")
        out.append("pages: %d (base %d%s)" % (pages, base_pages, limit))
        out.append("text lines per page: %s (base %s); last page has about %d lines free"
                   % (lines, base_lines, max(0, max(lines + base_lines) - lines[-1])))
        if fonts == base_fonts:
            out.append("fonts: same as base (%s)" % ", ".join(sorted(fonts)))
        else:
            out.append("fonts: DIFFERENT. draft: %s | base: %s" % (", ".join(sorted(fonts)), ", ".join(sorted(base_fonts))))
        if images:
            os.makedirs(images, exist_ok=True)
            for old in pathlib.Path(images).glob("page-*.png"):
                old.unlink()
            run(["pdftoppm", "-r", "60", "-png", draft_pdf, os.path.join(images, "page")])
            out.append("page images: " + " ".join(str(p) for p in sorted(pathlib.Path(images).glob("page-*.png"))))
    shape, leftovers = structure(path)
    base_shape, base_leftovers = structure(base_path)
    changed = [key for key in shape if shape[key] != base_shape[key]]
    out.append("structure: " + ("CHANGED: " + ", ".join(changed) if changed else "tables, drawings, page setup, headers and footers same as base"))
    added = ["%s: %d" % (k, v) for k, v in leftovers.items() if v > base_leftovers[k]]
    out.append("leftovers: " + (", ".join(added) if added else "no tracked changes, comments or highlights added"))
    out.append("\ntext compared with the base CV:\n" + compare_text(base_path, path))
    return "\n".join(out)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("dump")
    p.add_argument("docx")
    p = sub.add_parser("apply")
    p.add_argument("docx")
    p.add_argument("edits")
    p = sub.add_parser("check")
    p.add_argument("docx")
    p.add_argument("--base", required=True)
    p.add_argument("--max-pages", type=int)
    p.add_argument("--images")
    p = sub.add_parser("pdf")
    p.add_argument("docx")
    p.add_argument("out")
    args = parser.parse_args(argv)
    try:
        if args.cmd == "dump":
            print(dump(args.docx))
        elif args.cmd == "apply":
            with open(args.edits, encoding="utf-8") as fh:
                print("\n".join(apply_edits(args.docx, json.load(fh))))
        elif args.cmd == "check":
            print(check(args.docx, args.base, args.max_pages, args.images))
        else:
            to_pdf(args.docx, args.out)
            print(args.out)
    except (CvError, zipfile.BadZipFile, json.JSONDecodeError) as exc:
        raise SystemExit("error: %s" % exc)


if __name__ == "__main__":
    main()
