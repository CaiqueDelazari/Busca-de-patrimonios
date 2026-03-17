from io import BytesIO
from pathlib import Path
from typing import Dict, List

from openpyxl import Workbook


def _build_workbook(rows: List[Dict]) -> Workbook:
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = "Dispositivos"

    headers = ["ID", "Patrimonio", "Responsavel", "IP", "MAC", "Setor", "SO"]
    worksheet.append(headers)

    for row in rows:
        worksheet.append(
            [
                row.get("id"),
                row.get("patrimonio"),
                row.get("responsavel"),
                row.get("ip"),
                row.get("mac"),
                row.get("setor"),
                row.get("so"),
            ]
        )

    return workbook


def export_devices_to_excel(rows: List[Dict], output_path: str) -> Path:
    destination = Path(output_path).with_suffix(".xlsx")
    workbook = _build_workbook(rows)
    workbook.save(destination)
    return destination


def export_devices_to_excel_bytes(rows: List[Dict]) -> BytesIO:
    workbook = _build_workbook(rows)
    output = BytesIO()
    workbook.save(output)
    output.seek(0)
    return output
