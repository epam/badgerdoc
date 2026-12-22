import logging
from dataclasses import dataclass
from io import BytesIO
from typing import Any

import pdfplumber
from temporalio import activity

from badgerdoc_common import badgerdoc_http
from badgerdoc_common.activities.document import (
    BadgerdocDocument,
    ListDocumentsRequest,
    badgerdoc_delete_document,
    badgerdoc_get_document,
    badgerdoc_list_documents,
    badgerdoc_update_document,
    badgerdoc_upload_document,
)
from badgerdoc_convert.pdf_layout import pdf_layout

logger = logging.getLogger(__name__)

IMAGE_RESOLUTION_DPI = 750  # TODO: add to the configutation


class BadgerdocPNGUtilsError(Exception):
    pass


@dataclass
class PDFConvertResult:
    pages_converted: int
    pages_statuses: list[bool]


async def clear_existing_renditions(document_id: int) -> None:
    logger.info("Deleting renditions for document: %s", document_id)
    list_request = ListDocumentsRequest(
        tags=["rendition"], parent_document_id=document_id
    )
    existing_docs = await badgerdoc_list_documents(list_request)
    logger.info("Found %d rendition documents to delete", existing_docs.count)

    for existing_doc in existing_docs.documents:
        logger.info(
            "Deleting existing rendition document: %s", existing_doc.id
        )
        await badgerdoc_delete_document(existing_doc.id)


@activity.defn
async def download_and_convert_document(document_id: int) -> PDFConvertResult:
    await clear_existing_renditions(document_id)

    document = await badgerdoc_get_document(document_id)
    metadata = document.metadata or {}
    buffer = BytesIO()
    await badgerdoc_http.badgerdoc_download(buffer, document)

    logger.info(
        "Document downloaded to buffer. Size: %d bytes", len(buffer.getvalue())
    )
    pages_statuses = []
    page_num = 0
    with pdfplumber.open(buffer) as pdf:
        await badgerdoc_update_document(
            document_id,
            BadgerdocDocument(
                metadata=metadata | {"total_pages": len(pdf.pages)}
            ),
        )
        for page_num, page in enumerate(pdf.pages, start=1):
            image = page.to_image(resolution=IMAGE_RESOLUTION_DPI).original
            width, height = image.size
            rendition: dict[str, Any] = {
                "page": page_num,
                "size": {"width": width, "height": height},
            }
            if (document.extension or "").lower() == "pdf":
                rendition["pdf_layout"] = pdf_layout(page, width, height)
                page.close()
            filename = f"{document_id}_page_{page_num}.png"
            imbuffer = BytesIO()
            image.save(imbuffer, format="PNG")
            imbuffer.seek(0)
            new_document = await badgerdoc_upload_document(
                BadgerdocDocument(
                    name=filename,
                    metadata=rendition,
                    tags=["rendition"],
                    parent_document_id=document_id,
                    extension="png",
                ),
                imbuffer,
            )
            imbuffer.truncate(0)
            logger.info(
                "Image of page %s uploaded successfully: %s",
                page_num,
                new_document.id,
            )
            pages_statuses.append(True)
        return PDFConvertResult(
            pages_converted=page_num, pages_statuses=pages_statuses
        )
