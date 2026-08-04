import csv
import html
import zipfile
from pathlib import Path


class ReportService:
    HEADERS = ["Title", "Shop", "Price", "Rating", "Reviews", "Listing ID", "URL"]

    def __init__(self, listing_repository):
        self.listing_repository = listing_repository

    def rows(self):
        return [[item.title, item.shop, item.price, item.rating, item.review_count, item.listing_id, item.listing_url]
                for item in self.listing_repository.get_all()]

    def export_csv(self, path):
        with open(path, "w", newline="", encoding="utf-8-sig") as stream:
            csv.writer(stream).writerows([self.HEADERS, *self.rows()])

    def export_excel(self, path):
        def cell(column, row, value):
            reference = f"{chr(65 + column)}{row}"
            return f'<c r="{reference}" t="inlineStr"><is><t>{html.escape(str(value))}</t></is></c>'
        rows = ["<row r=\"1\">" + "".join(cell(i, 1, value) for i, value in enumerate(self.HEADERS)) + "</row>"]
        for index, values in enumerate(self.rows(), 2):
            rows.append(f'<row r="{index}">' + "".join(cell(i, index, value) for i, value in enumerate(values)) + "</row>")
        sheet = '<?xml version="1.0" encoding="UTF-8"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>' + "".join(rows) + "</sheetData></worksheet>"
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("[Content_Types].xml", '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>')
            archive.writestr("_rels/.rels", '<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>')
            archive.writestr("xl/workbook.xml", '<?xml version="1.0"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Listings" sheetId="1" r:id="rId1"/></sheets></workbook>')
            archive.writestr("xl/_rels/workbook.xml.rels", '<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/></Relationships>')
            archive.writestr("xl/worksheets/sheet1.xml", sheet)

    def export_pdf(self, path):
        from PySide6.QtCore import QRectF
        from PySide6.QtGui import QFont, QPageSize, QPdfWriter, QPainter
        writer = QPdfWriter(path); writer.setPageSize(QPageSize(QPageSize.A4)); writer.setResolution(96)
        painter = QPainter(writer); painter.setFont(QFont("Arial", 12))
        y = 50; painter.drawText(40, y, "Research Studio Listing Report"); y += 30
        painter.setFont(QFont("Arial", 8))
        for values in self.rows():
            text = " | ".join(str(value) for value in values[:6])
            painter.drawText(QRectF(40, y, writer.width() - 80, 24), 0, text)
            y += 18
            if y > writer.height() - 40:
                writer.newPage(); y = 40
        painter.end()
