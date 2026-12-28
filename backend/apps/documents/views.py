import hashlib
from io import BytesIO
from uuid import UUID

from django.http import FileResponse
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.accounts.permissions import AdminOnly, AdminWrite
from apps.classes.models import Classroom
from apps.parentinfo.models import ParentCollectionBatch

from .excel import SHEETS, XLSX_MIME, read_excel, workbook_bytes
from .imports import commit_import, present, preview_rows, summary
from .models import ExcelImport


class ExcelTransferView(APIView):
    permission_classes = [AdminWrite]

    def target(self, request, class_id, kind):
        if kind not in SHEETS:
            raise ValidationError("不支持的 Excel 业务类型。")
        if kind == "parents" and request.user.role != User.Role.SUPER_ADMIN:
            raise PermissionDenied()
        classroom = get_object_or_404(Classroom, pk=class_id)
        batch = None
        if kind == "parents":
            try:
                batch_id = UUID(request.query_params.get("batch_id", ""))
            except (TypeError, ValueError, AttributeError) as exc:
                raise ValidationError("请先选择家长信息收集批次。") from exc
            batch = get_object_or_404(
                ParentCollectionBatch, pk=batch_id, classroom=classroom
            )
        return classroom, batch

    def get(self, request, class_id, kind):
        classroom, batch = self.target(request, class_id, kind)
        stream = workbook_bytes(
            classroom,
            kind,
            batch=batch,
            public=request.user.role == User.Role.USER,
            template=request.query_params.get("template") == "1",
        )
        return FileResponse(
            stream,
            as_attachment=True,
            filename=f"{classroom.name}_{SHEETS[kind]}.xlsx",
            content_type=XLSX_MIME,
        )

    def post(self, request, class_id, kind):
        classroom, batch = self.target(request, class_id, kind)
        if classroom.archived:
            raise ValidationError("已归档班级须先恢复后导入。")
        upload = request.FILES.get("file")
        if upload is None:
            raise ValidationError("请选择 Excel 文件。")
        clear_empty = request.data.get("clear_empty", "false")
        if clear_empty not in {"true", "false"}:
            raise ValidationError("请明确选择空白保留或清空。")
        clear_empty = clear_empty == "true"
        content, sheet, items, ignored = read_excel(upload, kind)
        rows = preview_rows(items, classroom, kind, batch, clear_empty)
        imported = ExcelImport.objects.create(
            classroom=classroom,
            kind=kind,
            parent_batch_id=batch.pk if batch else None,
            class_version=classroom.version,
            batch_version=batch.version if batch else None,
            source_name=upload.name.replace("\\", "/").rsplit("/", 1)[-1][:255],
            source_content=content,
            source_sha256=hashlib.sha256(content).hexdigest(),
            sheet_name=sheet,
            rows=rows,
            ignored_columns=ignored,
            summary=summary(rows),
            clear_empty=clear_empty,
            created_by=request.user,
        )
        return Response(present(imported), status=201)


class ExcelImportView(APIView):
    permission_classes = [AdminOnly]

    def get(self, request, class_id, import_id):
        return Response(
            present(get_object_or_404(ExcelImport, pk=import_id, classroom_id=class_id))
        )

    def post(self, request, class_id, import_id):
        return Response(present(commit_import(class_id, import_id)))


class ExcelImportSourceView(APIView):
    permission_classes = [AdminOnly]

    def get(self, request, class_id, import_id):
        imported = get_object_or_404(ExcelImport, pk=import_id, classroom_id=class_id)
        return FileResponse(
            BytesIO(bytes(imported.source_content)),
            as_attachment=True,
            filename=imported.source_name,
            content_type=XLSX_MIME,
        )
