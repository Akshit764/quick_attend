export type RoleName = "ADMIN" | "TEACHER" | "STUDENT";

export interface UserSummary {
  id: number;
  email: string;
  full_name: string;
  role: RoleName;
  is_active: boolean;
  teacher_id?: number | null;
  student_id?: number | null;
  last_login_at?: string | null;
}

export interface Department {
  id: number;
  name: string;
  code: string;
  description?: string | null;
}

export interface Course {
  id: number;
  name: string;
  code: string;
  department_id: number;
  total_semesters: number;
}

export interface Teacher {
  id: number;
  user_id: number;
  full_name: string;
  email: string;
  employee_id: string;
  phone?: string | null;
  department_id?: number | null;
  department_name?: string | null;
  designation?: string | null;
  is_active: boolean;
  created_at: string;
}

export interface Student {
  id: number;
  user_id: number;
  roll_number: string;
  full_name: string;
  email: string;
  phone?: string | null;
  department_id?: number | null;
  department_name?: string | null;
  course_id?: number | null;
  course_name?: string | null;
  semester: number;
  section: string;
  profile_picture_url?: string | null;
  biometric_consent_given: boolean;
  biometric_consent_at?: string | null;
  face_registered: boolean;
  embedding_count: number;
  enrolled_class_ids: number[];
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface ClassRoom {
  id: number;
  name: string;
  code: string;
  department_id?: number | null;
  department_name?: string | null;
  course_id?: number | null;
  course_name?: string | null;
  semester: number;
  section: string;
  academic_year: string;
  teacher_id?: number | null;
  teacher_name?: string | null;
  student_count: number;
  subject_count: number;
  created_at: string;
}

export interface Subject {
  id: number;
  name: string;
  code: string;
  class_id: number;
  class_name?: string | null;
  teacher_id?: number | null;
  teacher_name?: string | null;
  credits: number;
  created_at: string;
}

export interface AttendanceSession {
  id: number;
  class_id: number;
  class_name?: string | null;
  subject_id: number;
  subject_name?: string | null;
  teacher_id?: number | null;
  teacher_name?: string | null;
  session_name: string;
  session_date: string;
  start_time: string;
  end_time?: string | null;
  status: "ACTIVE" | "COMPLETED" | "CANCELLED";
  similarity_threshold: number;
  liveness_required: boolean;
  present_count: number;
  total_enrolled: number;
}

export interface AttendanceRecord {
  id: number;
  student_id: number;
  student_name: string;
  roll_number: string;
  class_id: number;
  class_name: string;
  subject_id: number;
  subject_name: string;
  session_id: number;
  session_name: string;
  attendance_date: string;
  attendance_time: string;
  status: "Present" | "Absent" | "Late" | "Excused";
  recognition_method: string;
  verification_status: string;
  confidence_score?: number | null;
  liveness_score?: number | null;
  notes?: string | null;
  created_at: string;
}

export interface DetectedFaceRecognition {
  box: [number, number, number, number];
  recognition_status:
    | "MARKED"
    | "DUPLICATE"
    | "UNKNOWN"
    | "LOW_CONFIDENCE"
    | "LIVENESS_FAILED"
    | "NOT_ENROLLED";
  student_id?: number | null;
  student_name?: string | null;
  roll_number?: string | null;
  confidence: number;
  distance?: number | null;
  liveness_passed: boolean;
  liveness_score: number;
  attendance_status?: string | null;
  message: string;
}

export interface FaceRecognizeResponse {
  session_id: number;
  image_width: number;
  image_height: number;
  faces_detected: number;
  present_count: number;
  enrolled_count: number;
  results: DetectedFaceRecognition[];
  liveness_details?: {
    is_live: boolean;
    liveness_score: number;
    texture_score: number;
    color_score: number;
    motion_score: number;
    blink_or_micro_movement: boolean;
    reason: string;
  } | null;
}

export interface SystemSettingItem {
  key: string;
  value: string;
  value_type: string;
  description?: string | null;
  updated_at: string;
}

export interface AuditLogItem {
  id: number;
  actor_email?: string | null;
  actor_role?: string | null;
  action: string;
  resource_type: string;
  resource_id?: string | null;
  reason?: string | null;
  before_state?: Record<string, unknown> | null;
  after_state?: Record<string, unknown> | null;
  created_at: string;
}
