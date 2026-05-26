import unittest
from pathlib import Path
import sys

SERVICE_DIR = Path(__file__).resolve().parents[1]
if str(SERVICE_DIR) not in sys.path:
    sys.path.insert(0, str(SERVICE_DIR))

from main import DocumentPayload, health, render_document, validate_payload


def build_payload():
    return {
        "reportId": "subalternos_nomina",
        "filename": "talles-subalternos.pdf",
        "page": {
            "orientation": "portrait",
            "marginMm": 6,
        },
        "header": {
            "left": 'Grupo "Brig. Gral. Manuel Oribe" de Artilleria 105mm No. 1',
            "center": "Deposito General",
            "right": "Montevideo, 26 de mayo de 2026",
        },
        "title": "Talles de subalternos",
        "subtitle": "Listado nominal de talles, uno por uno, para personal subalterno.",
        "metaLine": "Generado: 26/05/2026 | Total subalternos: 2",
        "sections": [
            {
                "tableStyle": "nominal",
                "columns": [
                    {"key": "nro", "label": "Nro", "widthPercent": 8, "align": "center"},
                    {"key": "grado", "label": "Grado", "widthPercent": 12, "align": "center"},
                    {"key": "nombre", "label": "Nombre", "widthPercent": 24, "align": "left"},
                    {"key": "parka", "label": "Parka", "widthPercent": 12, "align": "center"},
                    {"key": "calzado", "label": "Calzado", "widthPercent": 12, "align": "center"},
                    {"key": "bateria", "label": "Bateria", "widthPercent": 32, "align": "left"},
                ],
                "rows": [
                    {
                        "cells": [
                            {"text": "1", "align": "center", "bold": True},
                            {"text": "Sdo.", "align": "center", "bold": True},
                            {"text": "Luis Gomez"},
                            {"text": "M", "align": "center", "bold": True},
                            {"text": "42", "align": "center", "bold": True},
                            {"text": "Ba. Obus. A"},
                        ]
                    },
                    {
                        "cells": [
                            {"text": "2", "align": "center", "bold": True},
                            {"text": "Cbo.", "align": "center", "bold": True},
                            {"text": "Mario Perez"},
                            {"text": "L", "align": "center", "bold": True},
                            {"text": "43", "align": "center", "bold": True},
                            {"text": "Sin bateria"},
                        ]
                    },
                ],
            }
        ],
        "signatureLines": [
            {
                "text": "El Encargado del Deposito General.",
                "indentLevel": 0,
                "isBold": False,
                "inlineOffsetChars": 0,
            },
            {
                "text": "Sgto. Wilson Lara",
                "indentLevel": 0,
                "isBold": True,
                "inlineOffsetChars": 0,
            },
        ],
    }


class PdfCreationTests(unittest.TestCase):
    def test_health_endpoint(self):
        self.assertEqual(health(), {"ok": True})

    def test_create_pdf_returns_pdf_bytes(self):
        payload = DocumentPayload.model_validate(build_payload())
        validate_payload(payload)
        pdf_bytes = render_document(payload)

        self.assertTrue(pdf_bytes.startswith(b"%PDF-"))
        self.assertGreater(len(pdf_bytes), 1200)

    def test_create_pdf_rejects_invalid_row_shape(self):
        invalid_payload = build_payload()
        invalid_payload["sections"][0]["rows"][0]["cells"].pop()
        payload = DocumentPayload.model_validate(invalid_payload)

        with self.assertRaisesRegex(ValueError, "Each row must have the same number of cells as columns."):
            validate_payload(payload)


if __name__ == "__main__":
    unittest.main()
