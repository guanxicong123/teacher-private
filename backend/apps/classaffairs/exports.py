from io import BytesIO

from django.conf import settings
from openpyxl import load_workbook

from .models import (
    ClassRole,
    CourseEntry,
    DormBed,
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


def fill_items_sheet(ws, classroom):
    items = list(ItemPurchase.objects.filter(classroom=classroom))
    if len(items) > 5:
        raise TemplateCapacityError("原版物品模板仅容纳 5 项，请分批整理后导出。")
    for index, item in enumerate(items, start=3):
        ws[f"B{index}"] = item.name
        ws[f"C{index}"] = item.spec
        ws[f"D{index}"] = item.quantity
        ws[f"E{index}"] = item.purpose


def fill_seat_sheet(ws, classroom):
    plan = SeatingPlan.objects.filter(classroom=classroom).first()
    if not plan:
        return
    allowed_cells = set(SEAT_CELLS)
    for seat in plan.seats.select_related("student"):
        cell = f"{seat.column.strip()}{seat.row.strip()}"
        if cell in allowed_cells and seat.student:
            ws[cell] = seat.student.name


def fill_course_sheet(ws, classroom):
    grouped = {}
    for entry in CourseEntry.objects.filter(classroom=classroom):
        column = COURSE_WEEKDAY_COLUMNS.get(entry.weekday)
        row = COURSE_PERIOD_ROWS.get(entry.period)
        if not column or not row:
            continue
        grouped.setdefault((column, row), []).append(entry)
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
            lines.append(text)
        ws[f"{column}{row}"] = "\n".join(lines)


def fill_dorm_sheet(ws, classroom, room):
    for bed in DormBed.objects.filter(classroom=classroom, room=room).select_related(
        "student"
    ):
        cell = DORM_BED_CELLS.get(bed.bed_label)
        if cell and bed.student:
            ws[cell] = bed.student.name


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


def export_class_affairs_sheet(classroom, sheet_name):
    if not TEMPLATE_PATH.is_file():
        raise FileNotFoundError("班务模板缺失，请先构建模板。")
    workbook = load_workbook(TEMPLATE_PATH)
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
        fill_seat_sheet(ws, classroom)
    elif sheet_name == "课程表X1":
        fill_course_sheet(ws, classroom)
    elif sheet_name in {"D502宿舍", "D507"}:
        fill_dorm_sheet(ws, classroom, sheet_name[:4])
    elif sheet_name == "清洁考勤":
        fill_clean_attendance_sheet(ws, classroom)
    for name in list(workbook.sheetnames):
        if name != sheet_name:
            del workbook[name]
    output = BytesIO()
    workbook.save(output)
    workbook.close()
    output.seek(0)
    return output
