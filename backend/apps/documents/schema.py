STUDENT_FIELDS = {
    "student_number": "学号",
    "name": "姓名",
    "boarding": "住宿安排",
    "snack_marker": "课间餐标记",
}
PARENT_FIELDS = {
    "source_sequence": "序号",
    "fill_person": "填表人",
    "gender": "性别",
    "id_number": "学生身份证号码（港澳身份证）",
    "birth_date_text": "学生出生年月（例2012.09.12）",
    "registered_address": "户籍所在地址",
    "current_address": "现居住地址",
    "community": "现居住地所属社区/村委",
    "father_name": "父亲姓名",
    "father_phone": "父亲手机号码",
    "mother_name": "母亲姓名",
    "mother_phone": "母亲手机号码",
    "primary_school_committee_experience": "家长是否在小学做过家委：",
    "committee_willingness": "家长是否有意愿成为家委：",
    "allergy_history": "是否有过敏史？",
    "physical_restriction": "是否有不宜参加体育活动的特殊体质",
    "activity_eligible": "您的孩子能否参加本次新生综合实践教育活动",
    "recent_infectious_disease": "近两周是否确诊手足口病或其他传染病",
    "family_structure": "家庭结构：",
    "only_child": "是否独生子女？",
    "psychological_diagnosis": "是否存在已确诊的心理疾病（或长期情绪调节问题）",
    "psychological_follow_up": "是否需要（心理）老师持续跟进关爱？",
    "nickname": "昵称",
    "filled_at_source": "填写时间",
    "last_updated_source": "最后更新时间",
}
BOARDING = {"DAY": "走读", "BOARDING": "住宿", "HALF_DAY": "半走读"}
SYSTEM_FIELDS = ["_class_id", "_student_id", "_record_id", "_version", "_batch_id"]
LABELS = {**STUDENT_FIELDS, **PARENT_FIELDS}
ALIASES = {
    **{label: key for key, label in LABELS.items()},
    **{key: key for key in LABELS},
    **{key: key for key in SYSTEM_FIELDS},
}
ALIASES.update(
    {
        "住宿": "boarding",
        "课间餐": "snack_marker",
        "学生姓名": "name",
        "学生出生年月": "birth_date_text",
    }
)
