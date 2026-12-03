import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import changelog  # noqa: E402


class ChangelogParserTests(unittest.TestCase):
    def test_keep_a_changelog_body_sections_in_english_and_spanish(self):
        body = """
Added
- Identificación de interlocutores con `diarization.py`
  y soporte de pistas por minuto.
- Panel lateral desplegable.

Changed
- Ventana fija compacta de 680x560.

Corregido:
- Evita scroll global en la ventana.

Co-authored-by: Test <test@example.com>
"""
        items = changelog.body_sections(body)
        self.assertEqual(items, [
            ("Añadido", "Identificación de interlocutores con `diarization.py` y soporte de pistas por minuto."),
            ("Añadido", "Panel lateral desplegable."),
            ("Cambiado", "Ventana fija compacta de 680x560."),
            ("Corregido", "Evita scroll global en la ventana."),
        ])

    def test_changes_combines_structured_bodies_and_single_line_commits(self):
        entries = [
            ("1111111aaaa", "feat: interlocutores", "Added\n- Módulo `diarization.py`\n\nChanged\n- Interfaz compacta"),
            ("2222222bbbb", "fix: corrige ruta con_guion", ""),
            ("3333333cccc", "ci: actualiza workflow", ""),
        ]
        rendered = changelog.changes(entries)
        self.assertIn("### Añadido\n\n- Módulo `diarization.py` ([1111111]", rendered)
        self.assertIn("### Cambiado\n\n- Interfaz compacta ([1111111]", rendered)
        self.assertIn("### Corregido\n\n- corrige ruta con\\_guion ([2222222]", rendered)
        self.assertNotIn("actualiza workflow", rendered)


if __name__ == "__main__":
    unittest.main()
