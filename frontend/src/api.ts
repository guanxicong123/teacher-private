import axios from "axios";

export interface Account {
  id: number;
  username: string;
  role: "SUPER_ADMIN" | "USER";
}

export interface Classroom {
  id: string;
  name: string;
  archived: boolean;
  description?: string;
  semester_start_date?: string | null;
  version?: number;
  student_count?: number;
}

export type Boarding = "DAY" | "BOARDING" | "HALF_DAY";

export interface Student {
  id: string;
  classroom: string;
  student_number: string;
  name: string;
  boarding: Boarding;
  snack_marker?: boolean;
  version?: number;
}

export type EventStatus = "OPEN" | "CLOSED";
export type EventPeriod = "AM" | "PM" | "EVENING" | "UNKNOWN";
export type EventType =
  | "STUDENT_CONFLICT"
  | "CLASS_DISCIPLINE"
  | "DORM_DISCIPLINE"
  | "ACCIDENT_INJURY"
  | "STUDY_STATUS"
  | "PSYCHOLOGICAL_CARE"
  | "ATTENDANCE_ISSUE"
  | "LOST_PROPERTY"
  | "SAFETY_HEALTH"
  | "HOME_SCHOOL"
  | "OTHER";
export type RecordType =
  | "STUDENT_TALK"
  | "PARENT_COMMUNICATION"
  | "TEACHER_COMMUNICATION"
  | "SCHOOL_REPORT"
  | "ON_SITE_HANDLING"
  | "EDUCATION_HANDLING"
  | "STUDENT_STATEMENT"
  | "PSYCHOLOGICAL_COUNSELING"
  | "MEDICAL_HANDOVER"
  | "FOLLOW_UP"
  | "SUPPLEMENT";
export type NotificationRelation = "FATHER" | "MOTHER" | "GUARDIAN" | "OTHER";
export type NotificationState =
  | "PENDING"
  | "DEFERRED"
  | "ATTEMPTED"
  | "NOTIFIED";

export interface EventStudent {
  id: string;
  student_number: string;
  name: string;
  boarding: Boarding;
}

export interface EventRecord {
  id: string;
  event_id: string;
  event_number: string;
  event_title: string;
  record_type: RecordType;
  record_type_display: string;
  actual_date: string | null;
  date_unknown: boolean;
  period: EventPeriod;
  period_display: string;
  content: string;
  feedback: string;
  result: string;
  next_step: string;
  location: string;
  counterpart: string;
  channel: string;
  participants_text: string;
  measures: string;
  linked_counseling: string;
  continue_follow_up: boolean | null;
  notification: string | null;
  students: string[];
  version: number;
  created_at: string;
  updated_at: string;
  applies_scope?: "targeted" | "shared";
}

export interface EventNotification {
  id: string;
  event: string;
  student: string;
  student_detail: EventStudent;
  relation: NotificationRelation;
  relation_display: string;
  state: NotificationState;
  state_display: string;
  content: string;
  reason: string;
  scheduled_date: string | null;
  version: number;
  created_at: string;
  updated_at: string;
  event_remaining_todos?: number;
  all_todos_done?: boolean;
}

export interface EventTodo {
  id: string;
  event_id: string;
  event_number: string;
  event_title: string;
  student: string | null;
  student_detail: EventStudent | null;
  notification: string | null;
  title: string;
  note: string;
  due_date: string | null;
  is_done: boolean;
  completed_at: string | null;
  version: number;
  created_at: string;
  updated_at: string;
  event_remaining_todos?: number;
  all_todos_done?: boolean;
}

export type AttachmentCategory = "image" | "document" | "audio" | "video";
export type AttachmentSource =
  | "EVENT"
  | "STUDENT_STATEMENT"
  | "OTHER";

export interface AttachmentRecordBrief {
  id: string;
  record_type: RecordType;
  record_type_display: string;
  actual_date: string | null;
  date_unknown: boolean;
  period: EventPeriod;
  period_display: string;
  content: string;
  students: string[];
}

export interface EventAttachment {
  id: string;
  event_id: string;
  number: string;
  original_name: string;
  extension: string;
  size: number;
  sha256: string;
  content_type: string;
  category: AttachmentCategory;
  source: AttachmentSource;
  source_display: string;
  student: string | null;
  student_detail: EventStudent | null;
  records: string[];
  record_details: AttachmentRecordBrief[];
  linked_student_ids: string[];
  sort_order: number;
  rotation: number;
  version: number;
  created_at: string;
  updated_at: string;
  deduplicated?: boolean;
}

export interface EventSummary {
  id: string;
  classroom: string;
  event_number: string;
  title: string;
  occurrence_date: string | null;
  date_unknown: boolean;
  occurrence_period: EventPeriod;
  occurrence_period_display: string;
  event_type: EventType;
  event_type_display: string;
  status: EventStatus;
  status_display: string;
  needs_follow_up: boolean;
  version: number;
  created_at: string;
  updated_at: string;
  closed_at: string | null;
  outcome: string;
  students: EventStudent[];
  record_count: number;
  todo_count: number;
  open_todo_count: number;
  notification_count: number;
  attachment_count: number;
  latest_record: EventRecord | null;
}

export interface EventDetail extends EventSummary {
  description: string;
  location: string;
  source: string;
  records: EventRecord[];
  notifications: EventNotification[];
  todos: EventTodo[];
  attachments: EventAttachment[];
}

export interface EventHistoryResponse {
  student: EventStudent;
  stats: {
    event_count: number;
    record_count: number;
    type_counts: Record<string, number>;
  };
  events: EventSummary[];
  timeline: EventRecord[];
}

export interface TodoOverviewResponse {
  today: string;
  count: number;
  results: EventTodo[];
}

export interface ParentCollectionBatch {
  id: string;
  classroom: string;
  name: string;
  scenario: string;
  due_date: string | null;
  notes: string;
  response_count: number;
  version: number;
  created_at: string;
  updated_at: string;
}

export interface ParentCollectionResponse {
  id: string;
  batch_id: string;
  student: string;
  student_detail: EventStudent;
  source_sequence: string;
  fill_person: string;
  gender: string;
  id_number: string;
  birth_date_text: string;
  registered_address: string;
  current_address: string;
  community: string;
  father_name: string;
  father_phone: string;
  mother_name: string;
  mother_phone: string;
  primary_school_committee_experience: string;
  committee_willingness: string;
  allergy_history: string;
  physical_restriction: string;
  activity_eligible: string;
  recent_infectious_disease: string;
  family_structure: string;
  only_child: string;
  psychological_diagnosis: string;
  psychological_follow_up: string;
  nickname: string;
  filled_at_source: string;
  last_updated_source: string;
  version: number;
  created_at: string;
  updated_at: string;
}

export interface ClassRole {
  id: string;
  classroom: string;
  category: "committee" | "subject_rep" | "group_leader" | "dorm_leader" | "other";
  category_display: string;
  role_name: string;
  student: string | null;
  student_detail: EventStudent | null;
  note: string;
  order: number;
  version: number;
  created_at: string;
  updated_at: string;
}

export interface ItemPurchase {
  id: string;
  classroom: string;
  name: string;
  spec: string;
  quantity: string;
  purpose: string;
  remark: string;
  version: number;
  created_at: string;
  updated_at: string;
}

export interface DutyAssignment {
  id: string;
  classroom: string;
  weekday: number;
  area: "classroom" | "public_area";
  area_display: string;
  task: string;
  order: number;
  students: string[];
  student_details: EventStudent[];
  version: number;
  created_at: string;
  updated_at: string;
}

export interface SeatingPlan {
  id: string;
  classroom: string;
  name: string;
  seat_count: number;
  version: number;
  created_at: string;
  updated_at: string;
}

export interface Seat {
  id: string;
  plan_id: string;
  row: string;
  column: string;
  student: string | null;
  student_detail: EventStudent | null;
  note: string;
  version: number;
  created_at: string;
  updated_at: string;
}

export interface DormRoom {
  id: string;
  room: string;
  leader: string | null;
  housekeeping_leader: string | null;
  duty_groups: string;
  duty_a: string[];
  duty_b: string[];
  cleaning: string[];
  version: number;
}

export interface DormBed {
  id: string;
  classroom: string;
  room: string;
  bed_label: string;
  upper: boolean;
  student: string | null;
  student_detail: EventStudent | null;
  version: number;
  created_at: string;
  updated_at: string;
}

export interface CourseEntry {
  id: string;
  classroom: string;
  weekday: number;
  period: string;
  start_time: string;
  end_time: string;
  subject: string;
  teacher: string;
  week_mode: string;
  remark: string;
  version: number;
  created_at: string;
  updated_at: string;
}

export const api = axios.create({ baseURL: "/api/", timeout: 20000 });
let csrfToken = "";

export function setCsrfToken(token: string) {
  csrfToken = token;
}

api.interceptors.request.use((config) => {
  if (csrfToken) config.headers["X-CSRFToken"] = csrfToken;
  return config;
});

api.interceptors.response.use(undefined, (error) => {
  if (error.response?.status === 401)
    window.dispatchEvent(new Event("auth-expired"));
  return Promise.reject(error);
});

export function errorMessage(error: unknown): string {
  if (!axios.isAxiosError(error)) return "操作未能完成，请重试。";
  const data = error.response?.data;
  if (!data) return "连接未能完成，请检查服务状态后重试。";
  if (error.response?.status === 400 && data.errors) {
    const values = Object.values(data.errors).flat();
    if (values.length) return values.join(" ");
  }
  return data.message || "操作未能完成，请刷新后重试。";
}
