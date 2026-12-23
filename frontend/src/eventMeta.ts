import type {
  EventPeriod,
  EventType,
  NotificationRelation,
  NotificationState,
  RecordType,
} from "./api";

export const EVENT_TYPE_OPTIONS: { value: EventType; label: string }[] = [
  { value: "STUDENT_CONFLICT", label: "同学矛盾" },
  { value: "CLASS_DISCIPLINE", label: "课堂违纪" },
  { value: "DORM_DISCIPLINE", label: "宿舍违纪" },
  { value: "ACCIDENT_INJURY", label: "意外受伤" },
  { value: "STUDY_STATUS", label: "学习状态" },
  { value: "PSYCHOLOGICAL_CARE", label: "心理关爱" },
  { value: "ATTENDANCE_ISSUE", label: "出勤异常" },
  { value: "LOST_PROPERTY", label: "物品遗失" },
  { value: "SAFETY_HEALTH", label: "安全卫生" },
  { value: "HOME_SCHOOL", label: "家校事务" },
  { value: "OTHER", label: "其他" },
];

export const PERIOD_OPTIONS: { value: EventPeriod; label: string }[] = [
  { value: "AM", label: "上午" },
  { value: "PM", label: "下午" },
  { value: "EVENING", label: "晚上" },
  { value: "UNKNOWN", label: "时间不详" },
];

export const RECORD_TYPE_OPTIONS: { value: RecordType; label: string }[] = [
  { value: "STUDENT_TALK", label: "学生谈话" },
  { value: "PARENT_COMMUNICATION", label: "家长沟通" },
  { value: "TEACHER_COMMUNICATION", label: "科任沟通" },
  { value: "SCHOOL_REPORT", label: "校内汇报" },
  { value: "ON_SITE_HANDLING", label: "现场处理" },
  { value: "EDUCATION_HANDLING", label: "教育处理" },
  { value: "STUDENT_STATEMENT", label: "学生自述" },
  { value: "PSYCHOLOGICAL_COUNSELING", label: "心理辅导" },
  { value: "MEDICAL_HANDOVER", label: "医疗及交接" },
  { value: "FOLLOW_UP", label: "后续回访" },
  { value: "SUPPLEMENT", label: "补充说明" },
];

export const RELATION_OPTIONS: { value: NotificationRelation; label: string }[] = [
  { value: "FATHER", label: "父亲" },
  { value: "MOTHER", label: "母亲" },
  { value: "GUARDIAN", label: "监护人" },
  { value: "OTHER", label: "其他" },
];

export const NOTIFICATION_STATE_OPTIONS: {
  value: NotificationState;
  label: string;
  type: "warning" | "info" | "primary" | "success";
}[] = [
  { value: "PENDING", label: "待通知", type: "warning" },
  { value: "DEFERRED", label: "暂不通知", type: "info" },
  { value: "ATTEMPTED", label: "已尝试联系", type: "warning" },
  { value: "NOTIFIED", label: "已通知", type: "success" },
];

export const EVENT_STATUS_OPTIONS = [
  { value: "OPEN", label: "跟进中" },
  { value: "CLOSED", label: "已结案" },
];

export interface RecordTypeMeta {
  contentLabel: string;
  studentsLabel?: string;
  feedbackLabel?: string;
  resultLabel?: string;
  nextStepLabel?: string;
  location?: boolean;
  counterpartLabel?: string;
  channelLabel?: string;
  participants?: boolean;
  measures?: boolean;
  linkedCounseling?: boolean;
  continueFollowUp?: boolean;
  notification?: boolean;
}

export const RECORD_TYPE_META: Record<RecordType, RecordTypeMeta> = {
  STUDENT_TALK: {
    contentLabel: "主要内容",
    studentsLabel: "谈话学生",
    feedbackLabel: "学生反馈",
    location: true,
    nextStepLabel: "下一步（可选）",
  },
  PARENT_COMMUNICATION: {
    contentLabel: "沟通内容",
    studentsLabel: "关联学生（可选）",
    feedbackLabel: "对方反馈",
    channelLabel: "渠道（电话 / 微信 / 面谈等）",
    notification: true,
  },
  TEACHER_COMMUNICATION: {
    contentLabel: "沟通内容",
    counterpartLabel: "科任老师",
    channelLabel: "方式",
    feedbackLabel: "反馈意见",
    nextStepLabel: "后续安排",
  },
  SCHOOL_REPORT: {
    contentLabel: "汇报内容",
    counterpartLabel: "汇报对象",
    channelLabel: "方式",
    feedbackLabel: "反馈意见",
    nextStepLabel: "后续安排",
  },
  ON_SITE_HANDLING: {
    contentLabel: "当时情况",
    participants: true,
    measures: true,
    resultLabel: "实际结果",
  },
  EDUCATION_HANDLING: {
    contentLabel: "处理内容",
    participants: true,
    measures: true,
    resultLabel: "学生态度 / 处理结果",
  },
  STUDENT_STATEMENT: {
    contentLabel: "简要说明",
    studentsLabel: "对应学生",
  },
  PSYCHOLOGICAL_COUNSELING: {
    contentLabel: "辅导概要",
    feedbackLabel: "反馈",
    linkedCounseling: true,
    nextStepLabel: "跟进安排",
  },
  MEDICAL_HANDOVER: {
    contentLabel: "送医 / 交接情况",
    counterpartLabel: "接收对象",
    resultLabel: "交接结果",
  },
  FOLLOW_UP: {
    contentLabel: "当前情况",
    studentsLabel: "回访对象",
    feedbackLabel: "反馈",
    resultLabel: "回访结果",
    continueFollowUp: true,
    nextStepLabel: "后续安排",
  },
  SUPPLEMENT: {
    contentLabel: "说明内容",
  },
};

export function optionLabel(
  options: { value: string; label: string }[],
  value: string,
) {
  return options.find((item) => item.value === value)?.label || value;
}

export function notificationStateType(state: NotificationState) {
  return (
    NOTIFICATION_STATE_OPTIONS.find((item) => item.value === state)?.type ||
    "info"
  );
}
