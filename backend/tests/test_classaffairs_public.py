import io
import zipfile

import pytest
from django.test import Client
from openpyxl import load_workbook

from apps.classaffairs.models import DormRoom
from test_classaffairs import school, clear_throttles, as_user, response_bytes

pytestmark = pytest.mark.django_db
PRIVATE = "PRIVATE_REMARK_9247"


@pytest.fixture
def published(school):
    admin = as_user(school['admin'])
    base = f"/api/classes/{school['classroom'].pk}/class-affairs/"

    def create(path, **payload):
        response = admin.post(base + path + '/', payload, content_type='application/json')
        assert response.status_code == 201, response.content
        return response.json()

    student = str(school['a1'].pk)
    school['a1'].snack_marker = True
    school['a1'].save()
    school['classroom'].description = PRIVATE
    school['classroom'].semester_start_date = '2026-09-01'
    school['classroom'].save()
    plan = create('seating-plans', name='公开座位版本')
    rows = {
        'seating-plans': plan,
        f"seating-plans/{plan['id']}/seats": create(f"seating-plans/{plan['id']}/seats", row='3', column='E', student=student, note=PRIVATE),
        'roles': create('roles', category='committee', role_name='班长', student=student, note=PRIVATE),
        'duties': create('duties', weekday=1, area='classroom', task='黑板', students=[student]),
        'dorm-rooms': create('dorm-rooms', room='D509', leader=student, housekeeping_leader=student, duty_a=['公开轮值', '', '', '', '', '']),
        'dorm-beds': create('dorm-beds', room='D509', bed_label='1', student=student),
        'courses': create('courses', weekday=1, period='1', subject='数学', teacher='测试教师', week_mode='单', remark=PRIVATE),
        'items': create('items', name=PRIVATE, remark=PRIVATE),
    }
    return base, rows


def test_public_lists_details_and_all_write_methods(school, published):
    base, rows = published
    viewer, admin = as_user(school['viewer']), as_user(school['admin'])
    for path, row in rows.items():
        collection, detail = base + path + '/', base + path + '/' + row['id'] + '/'
        if path == 'items':
            assert viewer.get(collection).status_code == viewer.get(detail).status_code == 403
        else:
            response = viewer.get(collection)
            assert response.status_code == 200 and response.json()['count'] == 1
            public = viewer.get(detail)
            assert public.status_code == 200
            text = public.content.decode()
            assert PRIVATE not in text and 'snack_marker' not in text
            assert not {'note', 'remark', 'version', 'created_at', 'updated_at'} & set(public.json())
            assert Client().get(collection).status_code == 401
            assert Client().get(detail).status_code == 401
        for method, target in [('post', collection), ('patch', detail), ('put', detail), ('delete', detail)]:
            assert getattr(viewer, method)(target, {'version': 1}, content_type='application/json').status_code == 403
        assert admin.get(detail).status_code == 200
    seat_path = next(p for p in rows if p.endswith('/seats'))
    seat = rows[seat_path]
    assert viewer.post(base + seat_path + '/' + seat['id'] + '/swap/', {}, content_type='application/json').status_code == 403
    assert admin.get(base + seat_path + '/' + seat['id'] + '/').json()['note'] == PRIVATE
    room = DormRoom.objects.get(pk=rows['dorm-rooms']['id'])
    assert room.version == 1 and room.beds.count() == 1
    assert PRIVATE not in viewer.get(f"/api/classes/{school['classroom'].pk}/").content.decode()
    assert viewer.get(f"/api/classes/{school['classroom'].pk}/").json()['semester_start_date'] == '2026-09-01'


def test_public_exports_only_published_sheet_and_no_private_fields(school, published):
    from apps.classaffairs.models import ClassRole
    base, rows = published
    ClassRole.objects.create(classroom=school['classroom'], category='group_leader', role_name='第一组组长', student=school['a2'], note=PRIVATE)
    viewer = as_user(school['viewer'])
    for sheet in ['班干部', '值日表x2', '清洁考勤', '座位表x3', '课程表X1', 'D509宿舍']:
        path = base + 'exports/' + sheet + '/'
        response = viewer.get(path)
        assert response.status_code == 200
        raw = response_bytes(response)
        book = load_workbook(io.BytesIO(raw))
        assert book.active.title == sheet
        assert book.sheetnames == ([sheet, '岗位明细'] if sheet == '班干部' else [sheet])
        if sheet == '班干部':
            assert list(book['岗位明细'].values)[1:] == [
                ('班委', '班长', school['a1'].student_number, school['a1'].name),
                ('组长', '第一组组长', school['a2'].student_number, school['a2'].name),
            ]
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            assert all(PRIVATE.encode() not in archive.read(n) for n in archive.namelist())
        if sheet == '座位表x3':
            assert book.active['E3'].value == school['a1'].name
        if sheet == 'D509宿舍':
            assert school['a1'].name in book.active['A2'].value
            assert book.active['C12'].value == school['a1'].name
            assert book.active['B16'].value == '公开轮值'
        book.close()
        assert Client().get(path).status_code == 401
    for sheet in ['物品购置', '花名册', 'KPI', '不存在', 'D999宿舍']:
        assert viewer.get(base + 'exports/' + sheet + '/').status_code == 403


def test_public_class_scope_and_selected_seat_export(school, published):
    from apps.classaffairs.models import SeatingPlan, Seat
    base, rows = published
    viewer = as_user(school['viewer'])
    other_base = f"/api/classes/{school['other'].pk}/class-affairs/"
    for path in ['roles', 'duties', 'dorm-rooms', 'dorm-beds', 'courses', 'seating-plans']:
        assert viewer.get(other_base + path + '/').json()['count'] == 0
        assert viewer.get(other_base + path + '/' + rows[path]['id'] + '/').status_code == 404
    assert viewer.get(other_base + 'exports/D509宿舍/').status_code == 403
    assert viewer.get(other_base + f"seating-plans/{rows['seating-plans']['id']}/seats/").status_code == 404
    second = SeatingPlan.objects.create(classroom=school['classroom'], name='第二版')
    Seat.objects.create(plan=second, row='3', column='E', student=school['a2'])
    url = base + 'exports/座位表x3/?plan_id=' + str(second.pk)
    book = load_workbook(io.BytesIO(response_bytes(viewer.get(url))))
    assert book.active['E3'].value == school['a2'].name
    book.close()
    assert viewer.get(base + 'exports/座位表x3/?plan_id=bad').status_code == 400
    assert viewer.get(other_base + 'exports/座位表x3/?plan_id=' + str(second.pk)).status_code == 404
    school['classroom'].archived = True
    school['classroom'].save()
    assert viewer.get(base + 'roles/').status_code == 200
    assert viewer.get(base + 'exports/班干部/').status_code == 200
