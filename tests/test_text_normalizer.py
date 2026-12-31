import unittest

from backend.app.rag.normalizer import (
    normalize_text,
    normalize_for_search,
    TextNormalizer,
)

from backend.app.rag.parser import ParsedDocument


class TestTextNormalizer(unittest.TestCase):

    def test_line_endings(self):

        self.assertEqual(
            normalize_text("Hello\r\nWorld\rTest"),
            "Hello\nWorld\nTest"
        )

    def test_unicode_nfc(self):

        self.assertEqual(
            normalize_text("Cafe\u0301"),
            "Café"
        )

    def test_markdown_structure_preserved(self):

        text = "# Networks\n\n    print('DNS')\n"

        self.assertEqual(
            normalize_text(text),
            text
        )

    def test_english_casefold(self):

        self.assertEqual(
            normalize_for_search("NETWORK Security"),
            "network security"
        )

    def test_arabic_diacritics(self):

        self.assertEqual(
            normalize_for_search("الشَّبَكَات"),
            "الشبكات"
        )

    def test_arabic_alef(self):

        self.assertEqual(
            normalize_for_search("أ إ آ ٱ"),
            "ا ا ا ا"
        )

    def test_arabic_tatweel(self):

        self.assertEqual(
            normalize_for_search("شبــــكات"),
            "شبكات"
        )

    def test_compatibility_characters(self):

        self.assertEqual(
            normalize_for_search("ﻻ"),
            "لا"
        )

    def test_whitespace_normalization(self):

        self.assertEqual(
            normalize_for_search("  DNS \n\t TCP  "),
            "dns tcp"
        )

    def test_distinct_arabic_letters(self):

        self.assertNotEqual(
            normalize_for_search("مدرسة"),
            normalize_for_search("مدرسه")
        )

        self.assertNotEqual(
            normalize_for_search("على"),
            normalize_for_search("علي")
        )

    def test_invalid_input(self):

        with self.assertRaises(TypeError):

            normalize_text(123)

    def test_document_integrity(self):

        content = "أَمَان الشبكات"

        document = ParsedDocument(
            source="security.txt",
            media_type="text/plain",
            size_bytes=len(content.encode("utf-8")),
            sha256="a" * 64,
            text=content,
        )

        result = TextNormalizer().normalize(document)

        self.assertEqual(result.original.text, content)

        self.assertEqual(
            result.search_text,
            "امان الشبكات"
        )

        self.assertEqual(
            result.source,
            "security.txt"
        )

        self.assertEqual(
            result.sha256,
            document.sha256
        )


if __name__ == "__main__":

    unittest.main()
