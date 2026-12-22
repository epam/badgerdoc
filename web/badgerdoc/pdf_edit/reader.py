from io import BytesIO

from pdfminer.converter import PDFPageAggregator
from pdfminer.layout import LTChar, LTPage
from pdfminer.pdfinterp import PDFPageInterpreter, PDFResourceManager
from pdfminer.pdfpage import PDFPage


class PageTextReader(PDFPageAggregator):
    """Keep each show-text string paired with the font used to draw it."""

    strings: list

    def begin_page(self, page, ctm):
        super().begin_page(page, ctm)
        self.strings = []

    def render_string(self, textstate, seq, ncs, graphicstate):
        # Form XObjects have their own content streams. Only edit direct
        # page text, never an object that might be reused on other pages.
        if isinstance(self.cur_item, LTPage):
            self.strings.extend(
                (textstate.font, part)
                for part in seq
                if isinstance(part, bytes)
            )
        super().render_string(textstate, seq, ncs, graphicstate)


def read_pages(data: bytes):
    resources = PDFResourceManager()
    reader = PageTextReader(resources, laparams=None)
    interpreter = PDFPageInterpreter(resources, reader)
    for page in PDFPage.get_pages(BytesIO(data)):
        # Keep glyphs in content order. Apply page rotation only when mapping
        # the source positions to the PNG, so text runs stay horizontal.
        rotation = page.rotate
        page.rotate = 0
        interpreter.process_page(page)
        page.rotate = rotation
        chars = [c for c in reader.get_result() if isinstance(c, LTChar)]
        yield page, chars, reader.strings
