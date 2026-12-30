from copy import copy
from io import BytesIO
from unicodedata import east_asian_width

from django.conf import settings
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter

from .models import (
    ClassRole,
    CourseEntry,
    DormRoom,
    DutyAssignment,
    ItemPurchase,
    SeatingPlan,
)


TEMPLATE_PATH = settings.BASE_DIR / "templates" / "builtin" / "班务合集_模板.xlsx"

WEEKDAY_COLUMNS = {1: "C", 2: "D", 3: "E", 4: "F", 5: "G", 7: "G"}

DUTY_TASK_ROWS = {
    "黑板": 4,
    "课室扫+拖地（1-3组）": 5,
    "课室扫+拖地（4-6组）": 6,
    "走廊": 7,
    "阳台走廊": 8,
    "倒垃圾": 9,
}

CADRE_CELLS = {
    "班长": "B2",
    "生活委员": "D2",
    "纪律委员": "B3",
    "宣传委员": "D3",
    "文艺委员": "B4",
    "劳动委员": "D4",
    "体育委员": "B5",
    "语文科代表": "D5",
    "电教/电器委员": "B6",
    "数学科代表": "D6",
    "英语科代表": "B7",
    "道法科代表": "D7",
    "历史科代表": "B8",
    "地理科代表": "D8",
    "生物科代表": "B9",
    "美术科代表": "D9",
    "音乐科代表": "B10",
    "心理科代表": "D10",
}

SEAT_CELLS = [
    "E3",
    "G13",
    "C5",
    "E5",
    "G5",
    "H5",
    "J5",
    "K5",
    "M5",
    "O5",
    "C6",
    "E6",
    "G6",
    "H6",
    "J6",
    "K6",
    "M6",
    "O6",
    "C7",
    "E7",
    "G7",
    "H7",
    "J7",
    "K7",
    "M7",
    "O7",
    "C8",
    "E8",
    "G8",
    "H8",
    "J8",
    "K8",
    "M8",
    "O8",
    "C9",
    "E9",
    "G9",
    "H9",
    "J9",
    "K9",
    "M9",
    "O9",
    "C10",
    "E10",
    "G10",
    "H10",
    "J10",
    "K10",
    "M10",
    "O10",
]

COURSE_PERIOD_ROWS = {
    "早读": 4,
    "1": 5,
    "2": 6,
    "3": 7,
    "4": 9,
    "5": 11,
    "6": 12,
    "7": 13,
    "8": 14,
    "晚修1": 15,
    "晚修2": 16,
    "晚修3": 17,
}
COURSE_WEEKDAY_COLUMNS = {1: "D", 2: "E", 3: "F", 4: "G", 5: "H"}

DORM_BED_CELLS = {
    "1": "C12",
    "2": "C11",
    "3": "C9",
    "4": "C8",
    "5": "C6",
    "6": "C5",
    "7": "G12",
    "8": "G11",
    "9": "G9",
    "10": "G8",
    "11": "G6",
    "12": "G5",
}

CLEAN_WEEKDAY_OFFSETS = {1: 4, 2: 6, 3: 8, 4: 10, 5: 12, 7: 12}
CLEAN_BLOCKS = [1, 16, 31]
CLEAN_CLASSROOM_COLUMNS = {
    "黑板": "B",
    "扫地": "C",
    "课室扫+拖地（1-3组）": "C",
    "拖地": "D",
    "课室扫+拖地（4-6组）": "D",
    "走廊": "E",
    "阳台走廊": "F",
    "倒垃圾": "G",
}
CLEAN_PUBLIC_COLUMNS = {
    "道路落叶打扫": "J",
    "花坛、下水道垃圾清理": "L",
    "倒垃圾、清洁工具摆放": "M",
}


class TemplateCapacityError(ValueError):
    pass


def _student_name(assignment):
    return "、".join(student.name for student in assignment.students.all())


def fill_duty_sheet(ws, classroom):
    labor = ClassRole.objects.filter(
        classroom=classroom, role_name__icontains="劳动委员"
    ).select_related("student")
    ws["B2"] = "、".join(role.student.name for role in labor if role.student) or None
    for assignment in DutyAssignment.objects.filter(
        classroom=classroom
    ).prefetch_related("students"):
        column = WEEKDAY_COLUMNS.get(assignment.weekday)
        if not column:
            continue
        name = _student_name(assignment)
        if assignment.area == DutyAssignment.Area.PUBLIC_AREA:
            existing = ws[f"{column}10"].value or ""
            ws[f"{column}10"] = "、".join(filter(None, [existing, name]))
            continue
        row = DUTY_TASK_ROWS.get(assignment.task)
        if row and name:
            ws[f"{column}{row}"] = name


def fill_cadre_sheet(ws, classroom):
    for role in ClassRole.objects.filter(classroom=classroom):
        cell = CADRE_CELLS.get(role.role_name)
        if cell and role.student:
            previous = ws[cell].value or ""
            ws[cell] = "、".join(filter(None, [previous, role.student.name]))


def add_cadre_details(workbook, classroom):
    # The original print template has fixed posts; preserve every visible custom post too.
    ws = workbook.create_sheet("岗位明细")
    for index, label in enumerate(["类别", "岗位", "学号", "姓名"], 1):
        write_text(ws.cell(1, index), label)
    for row, role in enumerate(ClassRole.objects.filter(classroom=classroom).select_related("student"), 2):
        values = [role.get_category_display(), role.role_name,
                  role.student.student_number if role.student else "",
                  role.student.name if role.student else ""]
        for column, value in enumerate(values, 1):
            write_text(ws.cell(row, column), value)
    for column, width in [("A", 16), ("B", 32), ("C", 20), ("D", 20)]:
        ws.column_dimensions[column].width = width
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    ws.print_title_rows = "1:1"
    ws.print_area = ws.dimensions


def fill_items_sheet(ws, classroom):
    items = list(ItemPurchase.objects.filter(classroom=classroom))
    if len(items) > 5:
        raise TemplateCapacityError("原版物品模板仅容纳 5 项，请分批整理后导出。")
    for index, item in enumerate(items, start=3):
        ws[f"B{index}"] = item.name
        ws[f"C{index}"] = item.spec
        ws[f"D{index}"] = item.quantity
        ws[f"E{index}"] = item.purpose


def fill_seat_sheet(ws, classroom, plan=None):
    # Keep the podium and the existing G13 seat in place.
    ws.unmerge_cells("C12:P12")
    ws.move_range("B12:P12", rows=2)
    ws.merge_cells("C14:P14")
    ws.row_dimensions[14].height = ws.row_dimensions[12].height
    ws.row_dimensions[12].height = 3
    ws.print_area = "B1:S14"
    plan = plan or SeatingPlan.objects.filter(classroom=classroom).first()
    if not plan:
        return
    allowed_cells = set(SEAT_CELLS)
    for seat in plan.seats.select_related("student"):
        cell = f"{seat.column.strip()}{seat.row.strip()}"
        if cell in allowed_cells and seat.student:
            ws[cell] = seat.student.name


def course_time(entry):
    return "-".join(filter(None, [entry.start_time, entry.end_time]))


def fill_course_sheet(ws, classroom):
    grouped = {}
    times = {}
    for row in COURSE_PERIOD_ROWS.values():
        for column in COURSE_WEEKDAY_COLUMNS.values():
            ws[f"{column}{row}"] = None
    for entry in CourseEntry.objects.filter(classroom=classroom):
        column = COURSE_WEEKDAY_COLUMNS.get(entry.weekday)
        row = COURSE_PERIOD_ROWS.get(entry.period)
        if not column or not row:
            continue
        grouped.setdefault((column, row), []).append(entry)
        times.setdefault(row, set()).add(course_time(entry))
    for period, row in COURSE_PERIOD_ROWS.items():
        values = times.get(row, set())
        label = next(iter(values)) if len(values) == 1 else "分时上课" if values else ""
        ws[f"B{row}"] = "\n".join(filter(None, [period, label]))
    order = {"单": 0, "双": 1, "": 2}
    for (column, row), entries in grouped.items():
        entries.sort(
            key=lambda entry: (
                order.get(entry.week_mode.replace("周", "").strip(), 2),
                str(entry.id),
            )
        )
        lines = []
        for entry in entries:
            text = entry.subject
            if entry.teacher:
                text = f"{text} {entry.teacher}"
            mode = entry.week_mode.replace("周", "").strip()
            if mode:
                text = f"{text}（{mode}）"
            if len(times[row]) > 1 and course_time(entry):
                text += f" {course_time(entry)}"
            lines.append(text)
        ws[f"{column}{row}"] = "\n".join(lines)


def write_text(cell, text):
    # Schedule entries may be free text, including a leading '='.
    cell.value = text or None
    if text:
        cell.data_type = "s"
        alignment = copy(cell.alignment)
        alignment.wrap_text = True
        cell.alignment = alignment


def fit_schedule_row(ws, row, columns):
    """Keep the original columns/font and make wrapped arrangements printable."""
    original = ws.row_dimensions[row].height or ws.sheet_format.defaultRowHeight or 15
    height = original
    for column in columns:
        cell = ws[f"{column}{row}"]
        text = str(cell.value or "")
        width = ws.column_dimensions[column].width or 13
        for merged in ws.merged_cells.ranges:
            if cell.coordinate in merged:
                width = sum(ws.column_dimensions[get_column_letter(index)].width or 13
                            for index in range(merged.min_col, merged.max_col + 1))
                break
        font = cell.font.sz or 11
        capacity = max(2, int((width * 7 - 8) / (font * 96 / 72) * 2))
        lines = 0
        for paragraph in text.split("\n"):
            used, count = 0, 1
            for character in paragraph:
                units = 2 if east_asian_width(character) in {"W", "F"} else 1
                if used + units > capacity:
                    count += 1
                    used = 0
                used += units
            lines += count
        if lines > 1:
            height = max(height, lines * font * 1.35 + 3)
    if height > 409:
        raise TemplateCapacityError("宿舍安排内容超过 Excel 单行显示容量，请精简排班说明后导出。")
    if height > original:
        ws.row_dimensions[row].height = height


def fill_dorm_sheet(ws, classroom, room):
    dorm = DormRoom.objects.filter(classroom=classroom, room=room).select_related(
        "leader", "housekeeping_leader"
    ).first()
    write_text(ws["A1"], f"{classroom.name} {room} 宿舍床位值日安排表")
    for address in DORM_BED_CELLS.values():
        ws[address] = None
    for row, key in ((16, "duty_a"), (17, "duty_b"), (20, "cleaning")):
        values = getattr(dorm, key, [])
        for index, column in enumerate("BCDEFG"):
            write_text(ws[f"{column}{row}"], values[index] if index < len(values) else "")
        fit_schedule_row(ws, row, "BCDEFG")
    if not dorm:
        return
    for bed in dorm.beds.select_related("student"):
        if bed.student:
            write_text(ws[DORM_BED_CELLS[bed.bed_label]], bed.student.name)
    write_text(ws["A2"], "宿舍舍长：" + (dorm.leader.name if dorm.leader else "待指定"))
    write_text(ws["A3"], "内务舍长：" + (dorm.housekeeping_leader.name if dorm.housekeeping_leader else "待指定"))
    write_text(ws["A4"], "值日组：" + (dorm.duty_groups or "待安排"))
    fit_schedule_row(ws, 4, "A")


def fill_clean_attendance_sheet(ws, classroom):
    labor = list(
        ClassRole.objects.filter(
            classroom=classroom, role_name__icontains="劳动委员"
        ).select_related("student")
    )
    for column, zone in [("B", "课室"), ("J", "公区")]:
        names = "、".join(
            role.student.name
            for role in labor
            if role.student and zone in (role.note + role.role_name)
        )
        for block in CLEAN_BLOCKS:
            ws[f"{column}{block + 1}"] = names or None
    road_counts = {}
    for assignment in DutyAssignment.objects.filter(
        classroom=classroom
    ).prefetch_related("students").order_by("weekday", "area", "order", "task", "id"):
        offset = CLEAN_WEEKDAY_OFFSETS.get(assignment.weekday)
        if not offset:
            continue
        name = _student_name(assignment)
        if not name:
            continue
        if assignment.area == DutyAssignment.Area.PUBLIC_AREA:
            if assignment.task == "道路落叶打扫":
                for student in assignment.students.all():
                    column = "J" if road_counts.get(offset, 0) == 0 else "K"
                    road_counts[offset] = road_counts.get(offset, 0) + 1
                    for block in CLEAN_BLOCKS:
                        cell = ws[f"{column}{block + offset}"]
                        cell.value = "、".join(filter(None, [cell.value, student.name]))
                continue
            column = CLEAN_PUBLIC_COLUMNS.get(assignment.task)
            if not column:
                continue
        else:
            column = CLEAN_CLASSROOM_COLUMNS.get(assignment.task)
            if not column:
                continue
        for block in CLEAN_BLOCKS:
            cell = ws[f"{column}{block + offset}"]
            cell.value = "、".join(filter(None, [cell.value, name]))


def export_class_affairs_sheet(classroom, sheet_name, *, seating_plan=None):
    if not TEMPLATE_PATH.is_file():
        raise FileNotFoundError("班务模板缺失，请先构建模板。")
    workbook = load_workbook(TEMPLATE_PATH)
    room = None
    if sheet_name in {"D502宿舍", "D507"}:
        room = sheet_name[:4]
    elif sheet_name.endswith("宿舍"):
        room = sheet_name[:-2]
        if room and DormRoom.objects.filter(classroom=classroom, room=room).exists():
            sheet_name = sheet_name[:31]
            workbook["D507"].title = sheet_name
    if sheet_name not in workbook.sheetnames:
        workbook.close()
        raise ValueError("不支持的班务导出表。")
    ws = workbook[sheet_name]
    if sheet_name == "值日表x2":
        fill_duty_sheet(ws, classroom)
    elif sheet_name == "班干部":
        fill_cadre_sheet(ws, classroom)
    elif sheet_name == "物品购置":
        fill_items_sheet(ws, classroom)
    elif sheet_name == "座位表x3":
        fill_seat_sheet(ws, classroom, seating_plan)
    elif sheet_name == "课程表X1":
        fill_course_sheet(ws, classroom)
    elif room:
        fill_dorm_sheet(ws, classroom, room)
    elif sheet_name == "清洁考勤":
        fill_clean_attendance_sheet(ws, classroom)
    for name in list(workbook.sheetnames):
        if name != sheet_name:
            del workbook[name]
    if sheet_name == "班干部":
        add_cadre_details(workbook, classroom)
    workbook.active = 0
    output = BytesIO()
    workbook.save(output)
    workbook.close()
    output.seek(0)
    return output
