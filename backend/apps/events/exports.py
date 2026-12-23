import re
import tempfile
import uuid
import zipfile
from dataclasses import dataclass
from datetime import date
from io import BytesIO
from pathlib import Path
from urllib.parse import quote

from django.db.models import Prefetch
from django.utils import timezone
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from apps.files.storage import attachment_path, file_sha256
from .models import (
    Event,
    EventAttachment,
    EventNotification,
    EventRecord,
    EventTodo,
)
from .serializers import record_sort_key


XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
DOCX_MIME = (
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
)
ZIP_MIME = "application/zip"


class ExportSelectionError(Exception):
    pass


class ExportIntegrityError(Exception):
    def __init__(self, problems):
        self.problems = problems
        super().__init__("导出所需的附件原件缺失或校验失败，请先在事件详情中重试或恢复对应文件。")


class ExportBuildError(Exception):
    pass


@dataclass
class ExportSelection:
    event: Event
    partial: bool
    records: list
    attachments: list
    students: list
    notifications: list
    todos: list
    excluded_names: list


def _parse_ids(raw, field):
    if raw is None:
        return None
    if not isinstance(raw, list):
        raise ExportSelectionError(f"{field} 必须是编号数组。")
    result = []
    for value in raw:
        try:
            identifier = uuid.UUID(str(value))
        except (TypeError, ValueError) as exc:
            raise ExportSelectionError(f"{field} 中包含无效编号。") from exc
        if identifier not in result:
            result.append(identifier)
    return result


def select_event_data(event, payload=None):
    payload = payload or {}
    keys = ("record_ids", "attachment_ids", "student_ids")
    given = {key: _parse_ids(payload.get(key), key) for key in keys}
    partial = any(value is not None for value in given.values())
    records_all = sorted(event.records.all(), key=record_sort_key)
    attachments_all = list(event.attachments.all())
    students_all = sorted(
        event.students.all(), key=lambda item: (item.student_number, str(item.id))
    )
    if not partial:
        return ExportSelection(
            event=event,
            partial=False,
            records=records_all,
            attachments=attachments_all,
            students=students_all,
            notifications=list(event.notifications.all()),
            todos=list(event.todos.all()),
            excluded_names=[],
        )
    record_ids = set(given["record_ids"] or [])
    attachment_ids = set(given["attachment_ids"] or [])
    known_records = {record.id for record in records_all}
    known_attachments = {attachment.id for attachment in attachments_all}
    known_students = {student.id for student in students_all}
    if not record_ids <= known_records:
        raise ExportSelectionError("选定处理记录中有不属于本事件的记录。")
    if not attachment_ids <= known_attachments:
        raise ExportSelectionError("选定附件中有不属于本事件的附件。")
    if given["student_ids"] is not None and not set(given["student_ids"]) <= known_students:
        raise ExportSelectionError("选定学生中有不属于本事件参与学生的记录。")
    records = [record for record in records_all if record.id in record_ids]
    attachments = [
        attachment for attachment in attachments_all if attachment.id in attachment_ids
    ]
    if given["student_ids"] is not None:
        selected_student_ids = set(given["student_ids"])
    else:
        selected_student_ids = set()
        for record in records:
            selected_student_ids.update(student.id for student in record.students.all())
        for attachment in attachments:
            if attachment.student_id:
                selected_student_ids.add(attachment.student_id)
    students = [student for student in students_all if student.id in selected_student_ids]
    excluded_names = [
        student.name
        for student in students_all
        if student.id not in selected_student_ids
    ]
    return ExportSelection(
        event=event,
        partial=True,
        records=records,
        attachments=attachments,
        students=students,
        notifications=[
            notification
            for notification in event.notifications.all()
            if notification.student_id in selected_student_ids
        ],
        todos=[
            todo for todo in event.todos.all() if todo.student_id in selected_student_ids
        ],
        excluded_names=excluded_names,
    )


def redact(value, excluded_names):
    text = str(value or "")
    for name in sorted(filter(None, excluded_names), key=len, reverse=True):
        text = text.replace(name, "（已排除人员）")
    return text


def sanitize_filename(value, max_length=100):
    text = redact(value, [])
    text = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", str(text))
    text = re.sub(r"\s+", " ", text).strip(" .")
    if not text:
        text = "未命名材料"
    if len(text) > max_length:
        suffix = Path(text).suffix
        if suffix and len(suffix) <= 20:
            text = text[: max_length - len(suffix)] + suffix
        else:
            text = text[:max_length]
    return text


def occurrence_label(event):
    if event.date_unknown or not event.occurrence_date:
        return "日期待核实"
    return event.occurrence_date.isoformat()


def occurrence_datetime_label(event):
    return f"{occurrence_label(event)} {event.get_occurrence_period_display()}"


def record_date_label(record):
    if record.date_unknown or not record.actual_date:
        return "日期待核实"
    return record.actual_date.isoformat()


def record_datetime_label(record):
    return f"{record_date_label(record)} {record.get_period_display()}"


def event_basename(event, partial=False, excluded_names=None):
    title = sanitize_filename(redact(event.title, excluded_names or []), 60)
    base = f"{occurrence_label(event)}_{title}_{event.event_number}"
    if partial:
        base += "_选定材料"
    return sanitize_filename(base, 130)


def attachment_folder(attachment):
    record_types = {record.record_type for record in attachment.records.all()}
    if attachment.file.category == "audio":
        return "08_录音材料"
    if attachment.file.category == "video":
        return "09_视频材料"
    if attachment.source == EventAttachment.Source.STUDENT_STATEMENT:
        return "03_学生自述材料"
    if EventRecord.RecordType.STUDENT_STATEMENT in record_types:
        return "03_学生自述材料"
    if EventRecord.RecordType.STUDENT_TALK in record_types:
        return "04_学生谈话记录"
    if EventRecord.RecordType.PARENT_COMMUNICATION in record_types:
        return "05_家长沟通材料"
    if (
        EventRecord.RecordType.SCHOOL_REPORT in record_types
        or EventRecord.RecordType.TEACHER_COMMUNICATION in record_types
    ):
        return "06_学校汇报材料"
    if EventRecord.RecordType.FOLLOW_UP in record_types:
        return "10_后续跟进材料"
    if attachment.file.category == "image":
        return "07_现场照片"
    return "11_其他附件"


def folder_label(folder):
    return folder.split("_", 1)[-1] if folder else "其他附件"


def package_filename(attachment, excluded_names=None):
    name = attachment.file.original_name
    if excluded_names:
        name = redact(name, excluded_names)
    safe = sanitize_filename(name, 92)
    return sanitize_filename(f"{attachment.number}_{safe}", 118)


def attachment_numbers_for_record(record, selection):
    selected_ids = {attachment.id for attachment in selection.attachments}
    numbers = []
    for attachment in record.attachments.all():
        if attachment.id in selected_ids:
            numbers.append(attachment.number)
    return sorted(numbers)


def attachment_link_text(attachment, excluded_names=None):
    labels = []
    for record in sorted(attachment.records.all(), key=record_sort_key):
        labels.append(
            f"{record.get_record_type_display()}（{record_datetime_label(record)}）"
        )
    if not labels:
        return "事件直接上传"
    return "；".join(labels)


def attachment_date_text(attachment):
    records = sorted(attachment.records.all(), key=record_sort_key)
    if records:
        return record_datetime_label(records[0])
    return occurrence_datetime_label(attachment.event)


def validate_attachments(attachments):
    problems = []
    for attachment in attachments:
        asset = attachment.file
        try:
            path = attachment_path(asset.relative_path)
            if not path.is_file():
                raise FileNotFoundError()
            if path.stat().st_size != asset.size:
                raise ValueError("文件大小与原登记不一致")
            if file_sha256(path) != asset.sha256:
                raise ValueError("SHA-256 校验不一致")
        except Exception as exc:
            problems.append(
                {
                    "attachment_id": str(attachment.id),
                    "number": attachment.number,
                    "original_name": asset.original_name,
                    "reason": str(exc) or "附件原件缺失",
                }
            )
    if problems:
        raise ExportIntegrityError(problems)


def _set_cell(ws, row, column, value, *, bold=False, fill=None, wrap=False):
    cell = ws.cell(row=row, column=column, value=value)
    cell.font = Font(name="Microsoft YaHei", bold=bold, size=10)
    cell.alignment = Alignment(vertical="top", wrap_text=wrap)
    if fill:
        cell.fill = PatternFill("solid", fgColor=fill)
    return cell


def _excel_header(ws, headers, row=3):
    for index, header in enumerate(headers, 1):
        _set_cell(ws, row, index, header, bold=True, fill="DDEBF7", wrap=True)
    ws.row_dimensions[row].height = 28


def _set_widths(ws, widths):
    for index, width in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(index)].width = width


def _workbook_bytes(workbook):
    output = BytesIO()
    workbook.save(output)
    return output.getvalue()


def _workbook_title(ws, title, columns):
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=columns)
    _set_cell(ws, 1, 1, title, bold=True)
    ws.cell(row=1, column=1).font = Font(
        name="Microsoft YaHei", bold=True, size=14
    )
    ws.row_dimensions[1].height = 28
    ws.freeze_panes = "A4"
    ws.sheet_view.showGridLines = False


def _record_action_text(record):
    pieces = [record.content]
    if record.measures:
        pieces.append(f"措施：{record.measures}")
    if record.participants_text:
        pieces.append(f"参与人员：{record.participants_text}")
    if record.location:
        pieces.append(f"地点：{record.location}")
    return "\n".join(piece for piece in pieces if piece)


def _record_result_text(record):
    pieces = []
    if record.feedback:
        pieces.append(f"反馈：{record.feedback}")
    if record.result:
        pieces.append(f"结果：{record.result}")
    return "\n".join(pieces)


def _object_text(record, excluded_names):
    names = "、".join(student.name for student in record.students.all())
    extras = []
    if record.counterpart:
        extras.append(f"对象：{record.counterpart}")
    if record.channel:
        extras.append(f"渠道：{record.channel}")
    if record.participants_text:
        extras.append(f"参与：{record.participants_text}")
    text = "；".join([part for part in [names, *extras] if part])
    return redact(text or "全事件共用", excluded_names)


def build_timeline_workbook(selection):
    event = selection.event
    excluded = selection.excluded_names
    workbook = Workbook()
    ws = workbook.active
    ws.title = "处理时间线"
    headers = [
        "日期",
        "时段",
        "类型",
        "涉及对象",
        "行动",
        "反馈或结果",
        "通知状态",
        "后续安排",
        "附件编号",
    ]
    title = f"{event.event_number} {redact(event.title, excluded)}"
    if selection.partial:
        title += "（选定材料）"
    _workbook_title(ws, title, len(headers))
    _excel_header(ws, headers)
    for row_index, record in enumerate(selection.records, 4):
        notification = record.notification if record.notification_id else None
        if selection.partial and notification and notification.student_id not in {
            student.id for student in selection.students
        }:
            notification = None
        values = [
            record_date_label(record),
            record.get_period_display(),
            record.get_record_type_display(),
            _object_text(record, excluded),
            redact(_record_action_text(record), excluded),
            redact(_record_result_text(record), excluded),
            notification.get_state_display() if notification else "",
            redact(record.next_step, excluded),
            "、".join(attachment_numbers_for_record(record, selection)),
        ]
        for column, value in enumerate(values, 1):
            _set_cell(ws, row_index, column, value, wrap=True)
    _set_widths(ws, [14, 10, 14, 20, 34, 28, 14, 26, 15])
    return _workbook_bytes(workbook)


def build_catalog_workbook(selection):
    event = selection.event
    excluded = selection.excluded_names
    workbook = Workbook()
    ws = workbook.active
    ws.title = "材料目录"
    headers = [
        "附件编号",
        "材料日期及时段",
        "来源",
        "关联记录",
        "原始文件名",
        "包内文件名",
        "格式",
        "大小（字节）",
        "相对路径",
        "打开原件",
    ]
    title = f"{event.event_number} {redact(event.title, excluded)} 材料目录"
    if selection.partial:
        title += "（选定材料）"
    _workbook_title(ws, title, len(headers))
    _excel_header(ws, headers)
    for row_index, attachment in enumerate(selection.attachments, 4):
        folder = attachment_folder(attachment)
        filename = package_filename(attachment, excluded)
        relative_path = f"{folder}/{filename}"
        values = [
            attachment.number,
            attachment_date_text(attachment),
            folder_label(folder),
            redact(attachment_link_text(attachment, excluded), excluded),
            redact(attachment.file.original_name, excluded),
            filename,
            attachment.file.extension.upper(),
            attachment.file.size,
            relative_path,
            "打开原件",
        ]
        for column, value in enumerate(values, 1):
            cell = _set_cell(ws, row_index, column, value, wrap=True)
            if column == 10:
                cell.hyperlink = quote(relative_path, safe="/._-")
                cell.font = Font(
                    name="Microsoft YaHei",
                    color="0563C1",
                    underline="single",
                    size=10,
                )
        ws.row_dimensions[row_index].height = 34
    _set_widths(ws, [11, 24, 18, 30, 32, 36, 8, 13, 42, 12])
    return _workbook_bytes(workbook)


def _docx_style(document):
    for style_name in ("Normal", "Title", "Heading 1", "Heading 2"):
        try:
            style = document.styles[style_name]
        except KeyError:
            continue
        style.font.name = "Microsoft YaHei"
        if style_name == "Normal":
            style.font.size = Pt(10.5)
        style.element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")


def _docx_kv_table(document, rows):
    table = document.add_table(rows=0, cols=2)
    try:
        table.style = "Table Grid"
    except Exception:
        pass
    for label, value in rows:
        cells = table.add_row().cells
        cells[0].text = label
        cells[1].text = str(value or "—")
    return table


def _record_doc_rows(record, excluded):
    rows = [("主要内容", redact(record.content, excluded))]
    mappings = [
        ("地点", record.location),
        ("对象", record.counterpart),
        ("渠道", record.channel),
        ("参与人员", record.participants_text),
        ("措施", record.measures),
        ("学生反馈", record.feedback),
        ("处理结果", record.result),
        ("关联辅导记录", record.linked_counseling),
        ("后续安排", record.next_step),
    ]
    for label, value in mappings:
        if value:
            rows.append((label, redact(value, excluded)))
    if record.continue_follow_up is not None:
        rows.append(("继续安排回访", "是" if record.continue_follow_up else "否"))
    return rows


def build_report_docx(selection):
    event = selection.event
    excluded = selection.excluded_names
    document = Document()
    _docx_style(document)
    section = document.sections[0]
    section.left_margin = Cm(2.5)
    section.right_margin = Cm(2.2)
    title = "事件情况说明"
    if selection.partial:
        title += "（选定材料）"
    heading = document.add_heading(title, level=1)
    heading.alignment = WD_ALIGN_PARAGRAPH.CENTER
    subtitle = document.add_paragraph(
        f"事件编号：{event.event_number}　　{redact(event.title, excluded)}"
    )
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    if selection.partial:
        document.add_paragraph(
            "导出范围：选定材料。仅包含所选学生、处理记录与附件；未选择的内容不纳入本报告。"
        )
    document.add_heading("一、基本情况", level=1)
    student_names = "、".join(student.name for student in selection.students) or "—"
    _docx_kv_table(
        document,
        [
            ("班级", event.classroom.name),
            ("事件类型", event.get_event_type_display()),
            ("发生时间", occurrence_datetime_label(event)),
            ("当前状态", event.get_status_display()),
            ("涉及学生", student_names),
            ("地点", redact(event.location, excluded) or "—"),
            ("信息来源", redact(event.source, excluded) or "—"),
            ("事件描述", redact(event.description, excluded)),
        ],
    )
    document.add_heading("二、事件经过与处理过程", level=1)
    if not selection.records:
        document.add_paragraph("本次导出范围未包含处理记录。" if selection.partial else "暂无处理记录。")
    for index, record in enumerate(selection.records, 1):
        document.add_heading(
            f"{index}. {record_datetime_label(record)}　{record.get_record_type_display()}",
            level=2,
        )
        _docx_kv_table(document, _record_doc_rows(record, excluded))
        numbers = attachment_numbers_for_record(record, selection)
        if numbers:
            document.add_paragraph("关联附件编号：" + "、".join(numbers))
    document.add_heading("三、通知与后续安排", level=1)
    if selection.notifications:
        for notification in selection.notifications:
            text = (
                f"{notification.student.name} · {notification.get_relation_display()} · "
                f"{notification.get_state_display()}："
                f"{redact(notification.content, excluded) or '—'}"
            )
            if notification.reason:
                text += f"（暂不通知原因：{redact(notification.reason, excluded)}）"
            if notification.scheduled_date:
                text += f"（计划日期：{notification.scheduled_date.isoformat()}）"
            document.add_paragraph(text)
    else:
        document.add_paragraph("本次导出范围未包含通知记录。")
    if selection.todos:
        for todo in selection.todos:
            due = todo.due_date.isoformat() if todo.due_date else "无期限"
            document.add_paragraph(
                f"待办：{redact(todo.title, excluded)}（{'已完成' if todo.is_done else '待完成'}，{due}）"
            )
    else:
        document.add_paragraph("本次导出范围未包含待办。")
    document.add_heading("四、处理结果", level=1)
    document.add_paragraph(redact(event.outcome, excluded) or "待核实或待补充。")
    document.add_heading("五、附件目录", level=1)
    if selection.attachments:
        table = document.add_table(rows=1, cols=4)
        try:
            table.style = "Table Grid"
        except Exception:
            pass
        headers = ["附件编号", "原始文件名", "材料来源", "关联记录"]
        for index, header in enumerate(headers):
            table.rows[0].cells[index].text = header
        for attachment in selection.attachments:
            folder = attachment_folder(attachment)
            cells = table.add_row().cells
            cells[0].text = attachment.number
            cells[1].text = redact(attachment.file.original_name, excluded)
            cells[2].text = folder_label(folder)
            cells[3].text = redact(attachment_link_text(attachment, excluded), excluded)
    else:
        document.add_paragraph("本次导出范围无附件。")
    document.add_paragraph("记录人：____________　　　日期：____________")
    output = BytesIO()
    document.save(output)
    return output.getvalue()


def build_ledger_workbook(events):
    workbook = Workbook()
    ws = workbook.active
    ws.title = "事件汇总台账"
    headers = [
        "事件编号",
        "日期",
        "时段",
        "班级",
        "学生",
        "事件标题",
        "类型",
        "主要措施",
        "最近跟进",
        "结果",
        "状态",
        "附件数",
    ]
    _workbook_title(ws, "事件汇总台账", len(headers))
    _excel_header(ws, headers)
    for row_index, event in enumerate(events, 4):
        records = sorted(event.records.all(), key=record_sort_key)
        latest = records[-1] if records else None
        actions = []
        for record in records:
            content = record.measures or record.content
            if content:
                actions.append(f"{record.get_record_type_display()}：{content}")
        latest_text = ""
        if latest:
            latest_text = f"{record_datetime_label(latest)} {latest.get_record_type_display()}：{latest.content}"
        outcome = event.outcome or (latest.result or latest.feedback if latest else "")
        values = [
            event.event_number,
            occurrence_label(event),
            event.get_occurrence_period_display(),
            event.classroom.name,
            "、".join(student.name for student in event.students.all()),
            event.title,
            event.get_event_type_display(),
            "\n".join(actions),
            latest_text,
            outcome,
            event.get_status_display(),
            len(event.attachments.all()),
        ]
        for column, value in enumerate(values, 1):
            _set_cell(ws, row_index, column, value, wrap=True)
        ws.row_dimensions[row_index].height = 42
    _set_widths(ws, [18, 14, 11, 14, 20, 28, 14, 38, 38, 28, 11, 9])
    return _workbook_bytes(workbook)


def _new_stream(data):
    stream = tempfile.TemporaryFile()
    stream.write(data)
    stream.seek(0)
    return stream


def _new_document_stream(builder, *args):
    return _new_stream(builder(*args))


def _event_attachments_for_validation(selection):
    validate_attachments(selection.attachments)


def _write_event_package(zf, selection, prefix=""):
    event = selection.event
    _write = lambda name, data: zf.writestr(prefix + name, data)
    _write("00_事件材料目录.xlsx", build_catalog_workbook(selection))
    _write("01_事件情况及处理经过.docx", build_report_docx(selection))
    _write("02_事件处理时间线.xlsx", build_timeline_workbook(selection))
    for attachment in selection.attachments:
        folder = attachment_folder(attachment)
        filename = package_filename(attachment, selection.excluded_names)
        target = attachment_path(attachment.file.relative_path)
        arcname = prefix + f"{folder}/{filename}"
        zf.write(target, arcname=arcname)
    return 3 + len(selection.attachments)


def _verify_zip(stream, expected_count):
    stream.seek(0)
    with zipfile.ZipFile(stream) as archive:
        names = archive.namelist()
        if len(names) != expected_count or len(set(names)) != len(names):
            raise ExportBuildError("导出包复核失败：文件数量与选取范围不一致。")
        if archive.testzip() is not None:
            raise ExportBuildError("导出包复核失败：存在无法读取的文件。")
    stream.seek(0)


def create_event_export(event, kind, payload=None):
    selection = select_event_data(event, payload)
    base = event_basename(event, selection.partial, selection.excluded_names)
    plain_base = event_basename(event, False, selection.excluded_names)
    if kind == "attachments_zip":
        _event_attachments_for_validation(selection)
        stream = tempfile.TemporaryFile()
        try:
            with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED, allowZip64=True) as zf:
                for attachment in selection.attachments:
                    target = attachment_path(attachment.file.relative_path)
                    zf.write(
                        target,
                        arcname=package_filename(attachment, selection.excluded_names),
                    )
            _verify_zip(stream, len(selection.attachments))
        except Exception:
            stream.close()
            raise
        label = "选定附件" if selection.partial else "全部附件"
        return stream, f"{plain_base}_{label}.zip", ZIP_MIME
    if kind == "report_docx":
        _event_attachments_for_validation(selection)
        return (
            _new_document_stream(build_report_docx, selection),
            f"{base}_事件情况说明.docx",
            DOCX_MIME,
        )
    if kind == "timeline_xlsx":
        _event_attachments_for_validation(selection)
        return (
            _new_document_stream(build_timeline_workbook, selection),
            f"{base}_事件处理时间线.xlsx",
            XLSX_MIME,
        )
    if kind == "catalog_xlsx":
        _event_attachments_for_validation(selection)
        return (
            _new_document_stream(build_catalog_workbook, selection),
            f"{base}_附件目录.xlsx",
            XLSX_MIME,
        )
    if kind == "full_zip":
        _event_attachments_for_validation(selection)
        stream = tempfile.TemporaryFile()
        try:
            with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED, allowZip64=True) as zf:
                expected = _write_event_package(zf, selection)
            _verify_zip(stream, expected)
        except Exception:
            stream.close()
            raise
        label = "选定材料" if selection.partial else "完整材料"
        return stream, f"{plain_base}_{label}.zip", ZIP_MIME
    raise ExportSelectionError("不支持的导出类型。")


def _load_events_for_export(classroom, raw_event_ids):
    ids = _parse_ids(raw_event_ids, "event_ids")
    if not ids:
        raise ExportSelectionError("请至少选择一个事件。")
    events = list(
        Event.objects.filter(classroom=classroom, id__in=ids)
        .select_related("classroom")
        .prefetch_related(
            "students",
            "records__students",
            "records__notification__student",
            "records__attachments",
            "notifications__student",
            "todos__student",
            "attachments__file",
            "attachments__student",
            "attachments__records__students",
        )
    )
    if len(events) != len(ids):
        raise ExportSelectionError("选定事件中包含不属于当前班级的事件。")
    by_id = {event.id: event for event in events}
    ordered = [by_id[identifier] for identifier in ids]
    return ordered


def create_class_export(classroom, kind, raw_event_ids):
    events = _load_events_for_export(classroom, raw_event_ids)
    selections = [select_event_data(event) for event in events]
    today = timezone.localdate().isoformat()
    class_name = sanitize_filename(classroom.name, 40)
    if kind == "ledger_xlsx":
        data = build_ledger_workbook(events)
        return _new_stream(data), f"{class_name}_{today}_事件汇总台账.xlsx", XLSX_MIME
    if kind == "full_zip":
        for selection in selections:
            validate_attachments(selection.attachments)
        stream = tempfile.TemporaryFile()
        expected_count = 1
        try:
            with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED, allowZip64=True) as zf:
                zf.writestr("00_事件汇总台账.xlsx", build_ledger_workbook(events))
                for selection in selections:
                    event = selection.event
                    folder = sanitize_filename(
                        f"{event.event_number}_{event.title}", 85
                    )
                    expected_count += _write_event_package(zf, selection, folder + "/")
            _verify_zip(stream, expected_count)
        except Exception:
            stream.close()
            raise
        return stream, f"{class_name}_{today}_事件材料包.zip", ZIP_MIME
    raise ExportSelectionError("不支持的班级导出类型。")
