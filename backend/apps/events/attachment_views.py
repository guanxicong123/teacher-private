import re
import uuid
from pathlib import Path

from django.db import transaction
from django.db.models import Q
from django.http import FileResponse, HttpResponse, StreamingHttpResponse
from django.shortcuts import get_object_or_404
from django.utils.http import content_disposition_header
from django.views.decorators.clickjacking import xframe_options_sameorigin
from django.utils.decorators import method_decorator
from rest_framework import status
from rest_framework.exceptions import APIException, NotFound, ValidationError
from rest_framework.response import Response

from apps.files.models import FileAsset
from apps.files.storage import (
    AttachmentStorageError,
    AttachmentTooLarge,
    attachment_path,
    delete_file,
    save_upload,
)
from apps.students.models import Student
from .models import Event, EventAttachment, EventRecord
from .serializers import EventAttachmentSerializer
from .views import EventScopedView, check_version, ensure_writable


class AttachmentMissing(NotFound):
    default_detail = "附件原件缺失，请联系维护人员从备份恢复后再试。"


class AttachmentIntegrityError(APIException):
    status_code = 409
    default_detail = "附件原件校验失败。"


def attachment_queryset(event):
    return event.attachments.select_related("file", "student").prefetch_related(
        "records__students", "records__notification"
    )


def parse_record_ids(request):
    raw = request.data.get("record_ids", None)
    if raw is None:
        single = request.data.get("record_id")
        return [str(single)] if single else []
    if isinstance(raw, str):
        return [raw] if raw else []
    if isinstance(raw, (list, tuple)):
        return [str(item) for item in raw if item]
    raise ValidationError({"record_ids": "关联记录编号列表格式不正确。"})


def records_for_event(event, record_ids):
    if not record_ids:
        return []
    seen = []
    for value in record_ids:
        try:
            identifier = uuid.UUID(str(value))
        except (TypeError, ValueError) as exc:
            raise ValidationError({"record_ids": "处理记录编号格式不正确。"}) from exc
        if identifier not in seen:
            seen.append(identifier)
    records = list(EventRecord.objects.filter(event=event, id__in=seen))
    if len(records) != len(seen):
        raise ValidationError({"record_ids": "只能关联本事件的处理记录。"})
    return records


class EventAttachmentListCreate(EventScopedView):
    def get(self, request, class_id, event_id):
        self.setup_event(class_id, event_id)
        queryset = attachment_queryset(self.event)
        params = request.query_params
        category = params.get("category")
        if category:
            queryset = queryset.filter(file__category=category)
        source = params.get("source")
        if source:
            queryset = queryset.filter(source=source)
        student = params.get("student")
        if student:
            queryset = queryset.filter(
                Q(student_id=student) | Q(records__students__id=student)
            ).distinct()
        record = params.get("record")
        if record:
            queryset = queryset.filter(records__id=record).distinct()
        data = EventAttachmentSerializer(
            queryset, many=True, context=self.serializer_context()
        ).data
        return Response({"count": len(data), "results": data})

    def post(self, request, class_id, event_id):
        with transaction.atomic():
            self.setup_event(class_id, event_id)
            ensure_writable(self.classroom)
            uploaded = request.FILES.get("file")
            if uploaded is None:
                raise ValidationError({"file": "请选择要上传的附件。"})
            record_ids = parse_record_ids(request)
            records = records_for_event(self.event, record_ids)
            source = request.data.get("source") or EventAttachment.Source.EVENT
            if source not in EventAttachment.Source.values:
                raise ValidationError({"source": "附件来源不正确。"})
            student_id = request.data.get("student") or None
            student = None
            if student_id:
                try:
                    student_uuid = uuid.UUID(str(student_id))
                except (TypeError, ValueError) as exc:
                    raise ValidationError({"student": "学生编号格式不正确。"}) from exc
                student = self.event.students.filter(pk=student_uuid).first()
                if student is None:
                    raise ValidationError({"student": "附件学生必须是本事件的参与学生。"})
            try:
                metadata = save_upload(uploaded, self.event.id)
            except AttachmentTooLarge as exc:
                raise ValidationError({"file": str(exc)}) from exc
            except AttachmentStorageError as exc:
                raise ValidationError({"file": str(exc)}) from exc
            saved_path = metadata["relative_path"]
            try:
                locked_event = Event.objects.select_for_update().get(pk=self.event.pk)
                existing = attachment_queryset(self.event).filter(
                    file__sha256=metadata["sha256"]
                ).first()
                if existing is not None:
                    delete_file(saved_path)
                    changed = False
                    for record in records:
                        if not existing.records.filter(pk=record.pk).exists():
                            existing.records.add(record)
                            changed = True
                    if student and existing.student_id is None:
                        existing.student = student
                        changed = True
                    if changed:
                        existing.version += 1
                        existing.save(update_fields=["version", "updated_at"])
                    data = dict(
                        EventAttachmentSerializer(
                            attachment_queryset(self.event).get(pk=existing.pk),
                            context=self.serializer_context(),
                        ).data
                    )
                    data["deduplicated"] = True
                    return Response(data, status=status.HTTP_200_OK)
                locked_event.attachment_sequence += 1
                locked_event.save(update_fields=["attachment_sequence"])
                number = f"A{locked_event.attachment_sequence:03d}"
                asset = FileAsset.objects.create(
                    original_name=metadata["original_name"],
                    extension=metadata["extension"],
                    relative_path=saved_path,
                    size=metadata["size"],
                    sha256=metadata["sha256"],
                    content_type=metadata["content_type"],
                    category=metadata["category"],
                    created_by=request.user,
                )
                attachment = EventAttachment.objects.create(
                    event=self.event,
                    file=asset,
                    number=number,
                    sort_order=locked_event.attachment_sequence,
                    source=source,
                    student=student,
                    version=1,
                )
                if records:
                    attachment.records.set(records)
                data = dict(
                    EventAttachmentSerializer(
                        attachment_queryset(self.event).get(pk=attachment.pk),
                        context=self.serializer_context(),
                    ).data
                )
                data["deduplicated"] = False
                return Response(data, status=status.HTTP_201_CREATED)
            except Exception:
                delete_file(saved_path)
                raise


class EventAttachmentDetail(EventScopedView):
    def patch(self, request, class_id, event_id, attachment_id):
        with transaction.atomic():
            self.setup_event(class_id, event_id)
            ensure_writable(self.classroom)
            attachment = get_object_or_404(
                EventAttachment.objects.select_for_update(),
                pk=attachment_id,
                event=self.event,
            )
            check_version(attachment, request.data)
            serializer = EventAttachmentSerializer(
                attachment,
                data=request.data,
                partial=True,
                context=self.serializer_context(),
            )
            serializer.is_valid(raise_exception=True)
            attachment = serializer.save(version=attachment.version + 1)
            refreshed = attachment_queryset(self.event).get(pk=attachment.pk)
            return Response(
                EventAttachmentSerializer(
                    refreshed, context=self.serializer_context()
                ).data
            )

    def delete(self, request, class_id, event_id, attachment_id):
        with transaction.atomic():
            self.setup_event(class_id, event_id)
            ensure_writable(self.classroom)
            attachment = get_object_or_404(
                EventAttachment.objects.select_for_update(),
                pk=attachment_id,
                event=self.event,
            )
            check_version(attachment, request.data)
            attachment.delete()
            return Response(status=status.HTTP_204_NO_CONTENT)


class EventAttachmentReorder(EventScopedView):
    def post(self, request, class_id, event_id):
        with transaction.atomic():
            self.setup_event(class_id, event_id)
            ensure_writable(self.classroom)
            raw_ids = request.data.get("ids")
            if not isinstance(raw_ids, list):
                raise ValidationError({"ids": "请提交完整的附件顺序列表。"})
            current = list(self.event.attachments.values_list("id", flat=True))
            try:
                wanted = [uuid.UUID(str(value)) for value in raw_ids]
            except (TypeError, ValueError) as exc:
                raise ValidationError({"ids": "附件编号格式不正确。"}) from exc
            if len(set(wanted)) != len(wanted) or set(wanted) != set(current):
                raise ValidationError({"ids": "请提交当前事件全部附件的完整顺序。"})
            for index, attachment_id in enumerate(wanted):
                EventAttachment.objects.filter(pk=attachment_id, event=self.event).update(
                    sort_order=index
                )
            data = EventAttachmentSerializer(
                attachment_queryset(self.event), many=True, context=self.serializer_context()
            ).data
            return Response({"count": len(data), "results": data})


def _range_spec(header, total):
    if not header:
        return None
    match = re.fullmatch(r"bytes=(\d*)-(\d*)", header.strip())
    if not match:
        return False
    start_text, end_text = match.groups()
    if not start_text and not end_text:
        return False
    if not start_text:
        suffix = int(end_text)
        if suffix <= 0:
            return False
        start = max(total - suffix, 0)
        end = total - 1
    else:
        start = int(start_text)
        end = int(end_text) if end_text else total - 1
    if start >= total or end < start:
        return False
    return start, min(end, total - 1)


def _file_chunks(path, start, length):
    with path.open("rb") as source:
        source.seek(start)
        remaining = length
        while remaining > 0:
            chunk = source.read(min(256 * 1024, remaining))
            if not chunk:
                break
            remaining -= len(chunk)
            yield chunk


class EventAttachmentFileBase(EventScopedView):
    as_attachment = False

    def get(self, request, class_id, event_id, attachment_id):
        self.setup_event(class_id, event_id)
        attachment = get_object_or_404(
            EventAttachment.objects.select_related("file"),
            pk=attachment_id,
            event=self.event,
        )
        try:
            path = attachment_path(attachment.file.relative_path)
        except AttachmentStorageError as exc:
            raise AttachmentMissing() from exc
        if not path.is_file():
            raise AttachmentMissing()
        total = path.stat().st_size
        disposition = content_disposition_header(
            self.as_attachment, attachment.file.original_name
        )
        range_header = request.headers.get("Range")
        range_value = _range_spec(range_header, total)
        if range_value is False:
            response = HttpResponse(status=416)
            response["Content-Range"] = f"bytes */{total}"
            response["Accept-Ranges"] = "bytes"
            return response
        headers = {
            "Accept-Ranges": "bytes",
            "Cache-Control": "private, no-store",
            "Content-Disposition": disposition,
        }
        if range_value is None:
            response = FileResponse(
                path.open("rb"),
                filename=attachment.file.original_name,
                as_attachment=self.as_attachment,
                content_type=attachment.file.content_type,
            )
            response["Accept-Ranges"] = "bytes"
            response["Cache-Control"] = "private, no-store"
            return response
        start, end = range_value
        length = end - start + 1
        response = StreamingHttpResponse(
            _file_chunks(path, start, length),
            status=206,
            content_type=attachment.file.content_type,
        )
        response["Content-Length"] = str(length)
        response["Content-Range"] = f"bytes {start}-{end}/{total}"
        for key, value in headers.items():
            response[key] = value
        return response


class EventAttachmentDownload(EventAttachmentFileBase):
    as_attachment = True


@method_decorator(xframe_options_sameorigin, name="dispatch")
class EventAttachmentPreview(EventAttachmentFileBase):
    as_attachment = False
