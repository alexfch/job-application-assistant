"""Tests for scripts/cv.py (dump / apply / check on .docx files)."""
import importlib.util
import os
import shutil
import tempfile
import unittest
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("cv", os.path.join(ROOT, "scripts", "cv.py"))
cv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cv)

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
MC = "http://schemas.openxmlformats.org/markup-compatibility/2006"


def run(text, bold=False):
    props = "<w:rPr><w:b/></w:rPr>" if bold else ""
    return '<w:r>%s<w:t xml:space="preserve">%s</w:t></w:r>' % (props, text)


def para(*runs, bullet=False):
    props = '<w:pPr><w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr></w:pPr>' if bullet else ""
    return "<w:p>%s%s</w:p>" % (props, "".join(runs))


def make_docx(path, body):
    parts = {
        "[Content_Types].xml": '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>',
        "_rels/.rels": '<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>',
        "word/document.xml": '<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="%s" xmlns:mc="%s"><w:body>%s</w:body></w:document>' % (W, MC, body),
    }
    with zipfile.ZipFile(path, "w") as zf:
        for name, data in parts.items():
            zf.writestr(name, data)


class Base(unittest.TestCase):
    body = (para(run("Jane Doe")) +
            para(run("Delivery:", bold=True), run(" cut the release cycle from 14 to 5 days"), bullet=True) +
            para(run("Led the payments te"), run("am through a migration"), bullet=True) +
            para(run("Hired six engineers"), bullet=True))

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = tmp.name
        self.path = os.path.join(self.dir, "cv.docx")
        make_docx(self.path, self.body)

    def texts(self):
        return [cv.text_of(p) for p in cv.paragraphs(cv.load_document(self.path))]

    def runs_of(self, index):
        """[(text, is_bold)] for the non-empty runs of one paragraph."""
        paragraph = cv.paragraphs(cv.load_document(self.path))[index]
        out = []
        for r in paragraph.getElementsByTagName("w:r"):
            text = "".join(c.data for t in r.getElementsByTagName("w:t") for c in t.childNodes)
            if text:
                out.append((text, bool(r.getElementsByTagName("w:b"))))
        return out


class DumpTests(Base):
    def test_numbers_paragraphs_marks_bullets_and_joins_split_runs(self):
        self.assertEqual(cv.dump(self.path).splitlines(), [
            "[0] Jane Doe",
            "[1] * Delivery: cut the release cycle from 14 to 5 days",
            "[2] * Led the payments team through a migration",
            "[3] * Hired six engineers",
        ])


class ReplaceTests(Base):
    def replace(self, p, old, new):
        cv.apply_edits(self.path, [{"p": p, "old": old, "new": new}])

    def test_rewriting_the_body_keeps_the_bold_label(self):
        self.replace(1, "Delivery: cut the release cycle from 14 to 5 days", "Delivery: shortened releases from 14 to 5 days")
        self.assertEqual(self.runs_of(1), [("Delivery:", True), (" shortened releases from 14 to 5 days", False)])

    def test_rewording_the_label_keeps_it_bold(self):
        self.replace(1, "Delivery:", "Predictability:")
        self.assertEqual(self.runs_of(1)[0], ("Predictability:", True))
        self.assertFalse(self.runs_of(1)[1][1])

    def test_insertion_right_after_a_bold_label_is_not_bold(self):
        self.replace(1, "Delivery: cut", "Delivery: predictably cut")
        self.assertEqual(self.runs_of(1), [("Delivery:", True), (" predictably cut the release cycle from 14 to 5 days", False)])

    def test_both_label_and_body_change_and_each_keeps_its_formatting(self):
        self.replace(1, "Delivery: cut the release cycle", "Speed: halved the release cycle")
        self.assertEqual(self.runs_of(1), [("Speed:", True), (" halved the release cycle from 14 to 5 days", False)])

    def test_a_word_split_across_runs(self):
        self.replace(2, "team", "platform group")
        self.assertEqual(self.texts()[2], "Led the payments platform group through a migration")

    def test_append_at_the_end(self):
        self.replace(3, "Hired six engineers", "Hired six engineers in a year")
        self.assertEqual(self.texts()[3], "Hired six engineers in a year")

    def test_remove_words(self):
        self.replace(2, "Led the payments team through a migration", "Led the team through a migration")
        self.assertEqual(self.texts()[2], "Led the team through a migration")

    def test_xml_special_characters_round_trip(self):
        self.replace(3, "six", "six QA & <platform>")
        self.assertEqual(self.texts()[3], "Hired six QA & <platform> engineers")


class DeleteInsertTests(Base):
    def test_delete(self):
        cv.apply_edits(self.path, [{"p": 2, "old": "payments", "delete": True}])
        self.assertEqual(len(self.texts()), 3)

    def test_insert_copies_bullet_formatting(self):
        cv.apply_edits(self.path, [{"after": 3, "old": "Hired", "insert": "Grew two tech leads"}])
        self.assertIn("[4] * Grew two tech leads", cv.dump(self.path))

    def test_insert_after_a_labelled_bullet_keeps_the_label_bold(self):
        cv.apply_edits(self.path, [{"after": 1, "old": "Delivery", "insert": "Quality: halved escaped defects"}])
        self.assertEqual(self.runs_of(2), [("Quality:", True), (" halved escaped defects", False)])

    def test_bold_lead_in_copied_from_a_labelled_bullet(self):
        cv.apply_edits(self.path, [{"after": 1, "old": "Delivery", "insert": "**Halved escaped defects** by moving tests earlier"}])
        self.assertEqual(self.runs_of(2), [("Halved escaped defects", True), (" by moving tests earlier", False)])
        self.assertIn("[2] * Halved escaped defects by moving tests earlier", cv.dump(self.path))

    def test_bold_lead_in_after_a_bullet_with_no_bold_at_all(self):
        cv.apply_edits(self.path, [{"after": 3, "old": "Hired", "insert": "**Grew two leads** through coaching"}])
        self.assertEqual(self.runs_of(4), [("Grew two leads", True), (" through coaching", False)])

    def test_bold_in_the_middle(self):
        cv.apply_edits(self.path, [{"after": 1, "old": "Delivery", "insert": "Saved **$1M** for clients"}])
        self.assertEqual(self.runs_of(2), [("Saved ", False), ("$1M", True), (" for clients", False)])

    def test_unclosed_bold_marker_changes_nothing(self):
        with self.assertRaisesRegex(cv.CvError, "never closed"):
            cv.apply_edits(self.path, [{"after": 1, "old": "Delivery", "insert": "**Oops no end"}])
        self.assertEqual(len(self.texts()), 4)

    def test_bold_marker_in_a_rewording_is_refused(self):
        with self.assertRaisesRegex(cv.CvError, "only in `insert`"):
            cv.apply_edits(self.path, [{"p": 3, "old": "six", "new": "**six**"}])

    def test_two_inserts_after_the_same_paragraph_keep_their_order(self):
        cv.apply_edits(self.path, [{"after": 0, "old": "Jane", "insert": "one"}, {"after": 0, "old": "Jane", "insert": "two"}])
        self.assertEqual(self.texts()[:3], ["Jane Doe", "one", "two"])

    def test_numbers_refer_to_the_dump_even_after_a_delete(self):
        cv.apply_edits(self.path, [{"p": 1, "old": "Delivery", "delete": True}, {"p": 3, "old": "six", "new": "seven"}])
        self.assertEqual(self.texts()[-1], "Hired seven engineers")


class SafetyTests(Base):
    def assert_rejected(self, edits, message):
        with open(self.path, "rb") as fh:
            before = fh.read()
        with self.assertRaisesRegex(cv.CvError, message):
            cv.apply_edits(self.path, edits)
        with open(self.path, "rb") as fh:
            self.assertEqual(fh.read(), before)

    def test_one_bad_edit_means_no_edit_is_applied(self):
        self.assert_rejected([{"p": 3, "old": "six", "new": "seven"}, {"p": 2, "old": "not there", "new": "x"}], "does not contain")

    def test_wrong_paragraph_number(self):
        self.assert_rejected([{"p": 99, "old": "six", "new": "seven"}], "no paragraph 99")

    def test_ambiguous_old(self):
        self.assert_rejected([{"p": 2, "old": "a", "new": "x"}], "occurs")

    def test_change_across_a_tab(self):
        make_docx(self.path, para(run("Acme"), "<w:r><w:tab/></w:r>", run("2020")))
        self.assert_rejected([{"p": 0, "old": "Acme\t2020", "new": "AcmeX2021"}], "tab or line break")


class TextBoxTests(Base):
    box = "<w:txbxContent>%s</w:txbxContent>" % para(run("Skills: Python"))
    body = ('<w:p><w:r><mc:AlternateContent><mc:Choice Requires="wps">%s</mc:Choice>'
            '<mc:Fallback>%s</mc:Fallback></mc:AlternateContent></w:r></w:p>' % (box, box))

    def test_text_box_is_listed_once_and_edited_in_both_copies(self):
        self.assertEqual(cv.dump(self.path), "[1] Skills: Python")
        cv.apply_edits(self.path, [{"p": 1, "old": "Python", "new": "Go"}])
        with zipfile.ZipFile(self.path) as zf:
            xml = zf.read("word/document.xml").decode()
        self.assertNotIn("Python", xml)
        self.assertEqual(xml.count("Go"), 2)


class CompareTests(Base):
    def test_reports_changes_words_added_hedges_and_new_numbers(self):
        base = os.path.join(self.dir, "base.docx")
        shutil.copyfile(self.path, base)
        cv.apply_edits(self.path, [{"p": 3, "old": "Hired six engineers", "new": "Hired approximately 9 engineers (2025)"}])
        report = cv.compare_text(base, self.path)
        self.assertIn("~ base:  Hired six engineers", report)
        self.assertIn("new hedge: approximately", report)
        self.assertIn("new parentheses", report)
        self.assertIn("numbers not in the base CV: 2025, 9", report)

    def test_a_deleted_bullet_is_not_paired_with_an_unrelated_new_one(self):
        base = os.path.join(self.dir, "base.docx")
        shutil.copyfile(self.path, base)
        cv.apply_edits(self.path, [{"p": 3, "old": "Hired", "delete": True},
                                   {"after": 2, "old": "Led", "insert": "Introduced quarterly capacity planning"}])
        report = cv.compare_text(base, self.path)
        self.assertIn("- removed: Hired six engineers", report)
        self.assertIn("+ new: Introduced quarterly capacity planning", report)
        self.assertNotIn("~ base:", report)

    def test_no_changes(self):
        self.assertEqual(cv.compare_text(self.path, self.path), "no text changes")


class StructureTests(Base):
    def shape(self, header):
        path = os.path.join(self.dir, "h.docx")
        shutil.copyfile(self.path, path)
        with zipfile.ZipFile(path, "a") as zf:
            zf.writestr("word/header1.xml", header)
        return cv.structure(path)[0]["headers and footers"]

    def test_a_resaved_header_is_unchanged_and_an_edited_one_is_not(self):
        hdr = '<w:hdr xmlns:w="%s">%s</w:hdr>' % (W, para(run("Jane Doe")))
        original = self.shape('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n' + hdr)
        self.assertEqual(original, self.shape("<?xml version='1.0' encoding='utf-8'?>" + hdr))
        self.assertNotEqual(original, self.shape(hdr.replace("Jane", "John")))


class DocumentedInvocationTests(Base):
    """The agent and the skill tell the model how to call the scripts; run that text for real."""

    def definition(self, path, name):
        import re
        with open(os.path.join(ROOT, path), encoding="utf-8") as fh:
            return re.search(r"`(%s\(\) \{ [^`]+ \})`" % name, fh.read()).group(1)

    def check_in_shells(self, definition, call):
        import subprocess
        shells = [s for s in ("zsh", "bash") if shutil.which(s)]
        self.assertTrue(shells)
        for shell in shells:
            with self.subTest(shell=shell):
                out = subprocess.run([shell, "-c", definition + "\n" + call], capture_output=True, text=True)
                self.assertEqual(out.returncode, 0, out.stderr)

    def test_cv_definition(self):
        definition = self.definition("agents/cv-tailor.md", "cv").replace("${CLAUDE_PLUGIN_ROOT}", ROOT)
        self.check_in_shells(definition, 'cv dump "%s"' % self.path)

    def test_pipe_definition(self):
        definition = self.definition("skills/process-job-postings/SKILL.md", "pipe").replace("<plugin>", ROOT)
        self.check_in_shells(definition, "pipe --help")


TOOLS = all(shutil.which(t) for t in ("soffice", "pdfinfo", "pdftotext", "pdffonts", "pdftoppm"))


@unittest.skipUnless(TOOLS, "needs LibreOffice and poppler")
class CheckTests(Base):
    def test_check_renders_and_compares(self):
        base = os.path.join(self.dir, "base.docx")
        shutil.copyfile(self.path, base)
        cv.apply_edits(self.path, [{"p": 3, "old": "six", "new": "seven"}])
        images = os.path.join(self.dir, "img")
        report = cv.check(self.path, base, max_pages=2, images=images)
        self.assertIn("pages: 1 (base 1, limit 2: ok)", report)
        self.assertIn("draft: Hired seven engineers", report)
        self.assertEqual(len(os.listdir(images)), 1)


if __name__ == "__main__":
    unittest.main()
