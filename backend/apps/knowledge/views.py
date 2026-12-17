import os

from django.conf import settings
from django.db import transaction
from rest_framework import mixins, status, viewsets
from rest_framework.response import Response

from apps.common.permissions import IsBusinessMember, IsBusinessOwner

from .faq import InvalidFAQCSV, get_or_create_faq_source, parse_faq_csv, sync_faq_chunk
from .models import Document, FAQEntry, KnowledgeSource
from .serializers import DocumentSerializer, FAQSerializer
from .tasks import process_document_task

ALLOWED_EXTENSIONS = {"pdf": "pdf", "docx": "docx", "txt": "txt", "md": "md", "csv": "csv"}


class KnowledgePermissionMixin:
    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return [IsBusinessMember()]
        return [IsBusinessOwner()]


class DocumentViewSet(
    KnowledgePermissionMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.DestroyModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = DocumentSerializer

    def get_queryset(self):
        return (
            Document.objects.for_business(self.request.business)
            .select_related("source")
            .order_by("-created_at", "-id")
        )

    def create(self, request, *args, **kwargs):
        uploaded = request.FILES.get("file")
        if uploaded is None:
            return Response({"file": ["A file is required."]}, status=status.HTTP_400_BAD_REQUEST)
        filename = os.path.basename(uploaded.name or "")
        ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
        if ext not in ALLOWED_EXTENSIONS:
            return Response(
                {"file": ["Unsupported file type. Allowed: pdf, docx, txt, md, csv."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if uploaded.size == 0:
            return Response(
                {"file": ["The uploaded file is empty."]}, status=status.HTTP_400_BAD_REQUEST
            )
        max_bytes = settings.KNOWLEDGE_MAX_UPLOAD_MB * 1024 * 1024
        if uploaded.size > max_bytes:
            return Response(
                {
                    "file": [
                        f"File is too large. Maximum size is {settings.KNOWLEDGE_MAX_UPLOAD_MB} MB."
                    ]
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        title = (request.data.get("title") or filename)[:255]

        if ext == "csv":
            uploaded.seek(0)
            try:
                rows = parse_faq_csv(uploaded)
            except InvalidFAQCSV as exc:
                return Response(
                    {"detail": "; ".join(exc.errors)}, status=status.HTTP_400_BAD_REQUEST
                )
            created_faqs = []
            with transaction.atomic():
                source = KnowledgeSource.objects.create(
                    business=request.business,
                    kind="faq",
                    name=filename[:200],
                    created_by=request.user,
                )
                for row in rows:
                    faq = FAQEntry.objects.create(business=request.business, source=source, **row)
                    faq.full_clean()
                    sync_faq_chunk(faq)
                    created_faqs.append(faq)
            return Response(
                {
                    "upload_type": "faq_csv",
                    "faqs": FAQSerializer(created_faqs, many=True).data,
                },
                status=status.HTTP_201_CREATED,
            )

        with transaction.atomic():
            source = KnowledgeSource.objects.create(
                business=request.business,
                kind="upload",
                name=filename[:200],
                created_by=request.user,
            )
            document = Document.objects.create(
                business=request.business,
                source=source,
                title=title,
                file=uploaded,
                file_type=ALLOWED_EXTENSIONS[ext],
            )
        document_id = document.id
        transaction.on_commit(lambda: process_document_task.delay(document_id))
        return Response(DocumentSerializer(document).data, status=status.HTTP_201_CREATED)

    def perform_destroy(self, instance):
        storage = instance.file.storage if instance.file else None
        name = instance.file.name if instance.file else None
        instance.delete()
        if storage is not None and name and storage.exists(name):
            storage.delete(name)


class FAQViewSet(KnowledgePermissionMixin, viewsets.ModelViewSet):
    serializer_class = FAQSerializer

    def get_queryset(self):
        return FAQEntry.objects.for_business(self.request.business).order_by("-created_at", "-id")

    def perform_create(self, serializer):
        source = get_or_create_faq_source(self.request.business, created_by=self.request.user)
        with transaction.atomic():
            faq = serializer.save(business=self.request.business, source=source)
            sync_faq_chunk(faq)

    def perform_update(self, serializer):
        with transaction.atomic():
            faq = serializer.save()
            sync_faq_chunk(faq)

    def perform_destroy(self, instance):
        instance.delete()
