import unittest

from src.generator import _build_fallback_quiz_text


class FallbackQuizGeneratorTests(unittest.TestCase):
    def test_fallback_questions_are_unique(self):
        context = """=== HISTORICAL FACTS ===
Cricket history fact one
Cricket history fact two
Cricket history fact three

=== LIVE INTERNET NEWS ===
No recent search engine updates available due to system connectivity."""

        quiz_text = _build_fallback_quiz_text("Cricket", "Easy", 3, context)
        blocks = [block.strip() for block in quiz_text.split("---") if block.strip()]
        questions = []
        for block in blocks:
            first_line = [line for line in block.splitlines() if line.strip()][0]
            questions.append(first_line.replace("Question:", "", 1).strip())

        self.assertEqual(len(questions), len(set(questions)))


if __name__ == "__main__":
    unittest.main()
