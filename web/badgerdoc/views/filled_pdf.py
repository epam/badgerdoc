import logging

from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response

from badgerdoc.models.extraction import ExtractionStatus
from badgerdoc.pdf_edit import PdfEditError, export_pdf
from badgerdoc.pdf_review import PDF_EDIT_TAG, review_snapshot
from badgerdoc.views.document import get_document_queryset
from badgerdoc.views.extraction import get_extraction_queryset

logger = logging.getLogger(__name__)


@swagger_auto_schema(
    method="get",
    operation_summary="Download a filled copy of an accepted PDF review",
    tags=["Document"],
    responses={
        200: openapi.Response(
            "Filled PDF", schema=openapi.Schema(type="file")
        ),
        404: "Document or accepted PDF review unavailable",
        422: "The complete filled copy could not be verified",
    },
)
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def download_filled_pdf(
    request: Request, document_id: int, extraction_id: int
) -> HttpResponse:
    document = get_object_or_404(
        get_document_queryset(request.user),
        pk=document_id,
        extension__iexact="pdf",
    )
    review = get_object_or_404(
        get_extraction_queryset(request.user),
        pk=extraction_id,
        document=document,
        status=ExtractionStatus.COMPLETED,
        tags=[PDF_EDIT_TAG],
    )
    try:
        try:
            values, layouts = review_snapshot(review)
        except ValueError as exc:
            return Response({"error": str(exc)}, status=422)
        with document.file.open("rb") as source:
            data = export_pdf(source.read(), values, layouts)
    except PdfEditError as exc:
        return Response({"error": str(exc)}, status=422)
    except Exception:  # Never include storage URLs or PDF contents in errors.
        logger.error("Could not export PDF review %s", extraction_id)
        return Response(
            {"error": "Filled PDF unavailable. Retry the download."},
            status=503,
        )

    response = HttpResponse(data, content_type="application/pdf")
    response["Content-Disposition"] = (
        f'attachment; filename="document-{document_id}-filled.pdf"'
    )
    response["Cache-Control"] = "private, no-store"
    return response
