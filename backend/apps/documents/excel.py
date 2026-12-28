"""Preset Excel reading/writing. No macros, formulas or external workbook data are executed."""

from datetime import date, datetime
from io import BytesIO
from pathlib import Path
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile, ZipFile

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.utils.exceptions import InvalidFileException
from rest_framework.exceptions import ValidationError

from apps.parentinfo.models import ParentCollectionResponse
from apps.students.models import Student

from .schema import ALIASES, BOARDING, PARENT_FIELDS, STUDENT_FIELDS, SYSTEM_FIELDS

XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
SHEETS = {"students": "学生花名册", "parents": "家长信息"}
MAX_ROWS = 10000
MAX_BYTES = 10 * 1024 * 1024


def read_excel(upload, kind):
    if Path(upload.name).suffix.lower() != ".xlsx":
        raise ValidationError(
            "本入口支持预设 .xlsx，请下载模板填写；不读取班务周计分花名册或宏。"
        )
    if upload.size > MAX_BYTES:
        raise ValidationError("Excel 文件不能超过 10 MB。")
    content = upload.read(MAX_BYTES + 1)
    if len(content) > MAX_BYTES:
        raise ValidationError("Excel 文件不能超过 10 MB。")
    try:
        with ZipFile(BytesIO(content)) as archive:
            if sum(item.file_size for item in archive.infolist()) > 50 * 1024 * 1024:
                raise ValidationError("工作簿展开后过大，请拆分后重试。")
            if any("vbaproject" in name.lower() for name in archive.namelist()):
                raise ValidationError("请使用不含宏的 .xlsx 工作簿。")
        book = load_workbook(
            BytesIO(content), read_only=True, data_only=False, keep_links=False
        )
    except (
        BadZipFile,
        OSError,
        ValueError,
        KeyError,
        ParseError,
        InvalidFileException,
    ) as exc:
        raise ValidationError("无法读取工作簿，请使用有效的 .xlsx 文件。") from exc
    try:
        candidates = [name for name in book.sheetnames if name != "使用说明"]
        if SHEETS[kind] in candidates:
            sheet = book[SHEETS[kind]]
        elif len(candidates) == 1:
            sheet = book[candidates[0]]
        else:
            raise ValidationError(
                f"请保留单张数据表，或将目标工作表命名为“{SHEETS[kind]}”。"
            )
        if (sheet.max_row or 0) > MAX_ROWS + 1 or (sheet.max_column or 0) > 100:
            raise ValidationError("每批最多 10000 行、100 列，请拆分文件。")
        # Read actual cells rather than trusting an external file's dimension hint.
        sheet.reset_dimensions()
        allowed = set(
            STUDENT_FIELDS
            if kind == "students"
            else {**PARENT_FIELDS, "student_number": "", "name": ""}
        ) | set(SYSTEM_FIELDS)
        iterator = sheet.iter_rows()
        header = next(iterator, ())
        if len(header) > 100:
            raise ValidationError("每批最多 100 列，请拆分文件。")
        columns, ignored, seen = {}, [], set()
        for index, cell in enumerate(header):
            label = str(cell.value or "").strip()
            key = ALIASES.get(label)
            if not key or key not in allowed:
                if label:
                    ignored.append(label)
                continue
            if key in seen:
                raise ValidationError(f"表头重复：{label}。")
            seen.add(key)
            columns[index] = key
        if not ({"student_number", "_student_id"} & seen):
            raise ValidationError(
                "缺少学号或系统学生标识列；不会按姓名、序号或行号自动匹配。"
            )
        if not (set(STUDENT_FIELDS if kind == "students" else PARENT_FIELDS) & seen):
            raise ValidationError("没有可导入的业务字段，请使用本入口的模板。")
        rows = []
        for number, cells in enumerate(iterator, 2):
            if number > MAX_ROWS + 1:
                raise ValidationError("每批最多 10000 行，请拆分文件。")
            if len(cells) > 100:
                raise ValidationError("每批最多 100 列，请拆分文件。")
            values, errors = {}, []
            for index, key in columns.items():
                if index >= len(cells):
                    # Header exists: omitted trailing XML cells are blank values,
                    # not absent columns (notably when clear_empty is selected).
                    values[key] = ""
                    continue
                cell, value = cells[index], cells[index].value
                if cell.data_type in {"f", "e"}:
                    errors.append(
                        f"{cell.coordinate} 不接受公式或错误值，请粘贴为文本值。"
                    )
                if (
                    key
                    in {"student_number", "id_number", "father_phone", "mother_phone"}
                    and value is not None
                    and not isinstance(value, str)
                ):
                    errors.append(
                        f"{cell.coordinate} 的学号、证件或电话必须为文本，防止丢失前导零或数字精度。"
                    )
                if isinstance(value, (date, datetime)):
                    value = value.isoformat()
                values[key] = "" if value is None else str(value).strip()
            if any(values.values()) or errors:
                rows.append({"line": number, "input": values, "parse_errors": errors})
        if not rows:
            raise ValidationError("工作表没有数据行。")
        return content, sheet.title, rows, ignored
    except (ValueError, TypeError, IndexError, ParseError, BadZipFile, KeyError) as exc:
        raise ValidationError("工作表内容无法识别，请使用本入口的模板。") from exc
    finally:
        book.close()


def append_text_row(sheet, values):
    values = [str(value) for value in values]
    # openpyxl truncates on assignment, so check the original strings first.
    if any(len(value) > 32767 for value in values):
        raise ValidationError(
            "有文本超出 Excel 单元格容量，请整理后导出，系统未截断数据。"
        )
    sheet.append(values)


def workbook_bytes(classroom, kind, batch=None, public=False, template=False):
    fields = dict(
        STUDENT_FIELDS
        if kind == "students"
        else {"student_number": "学号", "name": "姓名", **PARENT_FIELDS}
    )
    if public:
        fields.pop("snack_marker", None)
    else:
        fields.update({key: key for key in SYSTEM_FIELDS})
    book = Workbook()
    ws = book.active
    ws.title = SHEETS[kind]
    ws.append(list(fields.values()))
    responses = (
        {}
        if kind == "students"
        else {
            str(item.student_id): item
            for item in ParentCollectionResponse.objects.filter(batch=batch)
        }
    )
    students = (
        []
        if template and kind == "students"
        else Student.objects.filter(classroom=classroom)
    )
    for student in students:
        record = student if kind == "students" else responses.get(str(student.pk))
        data = {"student_number": student.student_number, "name": student.name}
        for key in STUDENT_FIELDS if kind == "students" else PARENT_FIELDS:
            data[key] = (
                getattr(record, key, "")
                if record and not (template and kind == "parents")
                else ""
            )
        data.update({"student_number": student.student_number, "name": student.name})
        if kind == "students":
            data["boarding"] = BOARDING[student.boarding]
            data["snack_marker"] = "是" if student.snack_marker else "否"
        data.update(
            {
                "_class_id": str(classroom.pk),
                "_student_id": str(student.pk),
                "_record_id": str(record.pk) if record else "",
                "_version": str(record.version) if record else "0",
                "_batch_id": str(batch.pk) if batch else "",
            }
        )
        append_text_row(ws, [data.get(key, "") for key in fields])
    for row in ws:
        for cell in row:
            if len(str(cell.value or "")) > 32767:
                raise ValidationError(
                    "有文本超出 Excel 单元格容量，请整理后导出，系统未截断数据。"
                )
            cell.data_type = "s"
            cell.number_format = "@"
            if cell.row == 1:
                cell.font = Font(bold=True)
                cell.fill = PatternFill("solid", fgColor="ECF5FF")
    for index, key in enumerate(fields, 1):
        ws.column_dimensions[get_column_letter(index)].width = (
            22 if key.startswith("_") else 24
        )
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    notes = book.create_sheet("使用说明")
    for line in [
        f"目标班级：{classroom.name}；类型：{SHEETS[kind]}；格式 teacher-excel-v1",
        f"家长批次：{batch.name if batch else '不适用'}",
        "学号、电话、证件按文本填写。系统列请完整保留；回导按标识匹配，外部表按本班学号匹配。",
        "可以调整行顺序。缺行不删除，未提供列不更新，空白默认保留旧值；清空需在预览前明确勾选。",
        "家长表必须含学号，原始25列文件须补学号；不按填表人、序号或姓名猜测对应学生。",
        "导入先预览再确认；有冲突或错误时整批不提交；预览后发生修改须重新预览。",
    ]:
        notes.append([line])
    notes.column_dimensions["A"].width = 110
    stream = BytesIO()
    book.save(stream)
    book.close()
    stream.seek(0)
    return stream
