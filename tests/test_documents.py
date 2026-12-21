from io import BytesIO
from pathlib import Path
import tempfile
import unittest
import zipfile

from eminhub.documents import read_document, _docx
from eminhub.workspace import Workspace


def docx(xml):
    data = BytesIO()
    with zipfile.ZipFile(data, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("word/document.xml", xml)
    return data.getvalue()


class DocumentTests(unittest.TestCase):
    def test_local_docx_with_paragraph_provenance(self):
        xml = ('<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
               '<w:body><w:p><w:r><w:t>Merhaba</w:t></w:r></w:p>'
               '<w:p><w:r><w:t>Dünya</w:t></w:r></w:p></w:body></w:document>')
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, "sample.docx").write_bytes(docx(xml))
            result = read_document(Workspace(folder), "sample.docx")
            self.assertEqual(result["sections"][1], {"paragraph": 2, "text": "Dünya"})

            hits = read_document(Workspace(folder), "sample.docx", "DÜNYA")
            self.assertEqual(hits["sections"], result["sections"][1:])
            self.assertFalse(hits["limited"])
            with self.assertRaises(ValueError):
                read_document(Workspace(folder), "sample.docx", " ")

    def test_rejects_unsafe_xml_and_invalid_zip(self):
        for data in (b"invalid", docx('<!DOCTYPE x [<!ENTITY y "z">]><x>&y;</x>')):
            with self.assertRaises(ValueError):
                _docx(data)

    def test_private_path_is_not_read(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(ValueError):
                read_document(Workspace(folder), "memory/private.docx")


if __name__ == "__main__":
    unittest.main()
