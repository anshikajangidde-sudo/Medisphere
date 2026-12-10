export type UserRole =
  | "patient"
  | "family"
  | "doctor"
  | "nurse"
  | "reception"
  | "resource_manager"
  | "admin";

export interface ApiSuccess<T> {
  data: T;
  meta: Record<string, unknown>;
}

export interface ApiErrorBody {
  error: {
    code: string;
    message: string;
    details: Array<{ field?: string; message: string }>;
  };
}

export interface AuthUserProfile {
  id: string;
  email: string;
  display_name: string;
  role: UserRole;
  is_active: boolean;
  patient_id: string | NoneOrString;
  provider_id: string | NoneOrString;
}

type NoneOrString = string | null;

export interface LoginResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: AuthUserProfile;
}

export interface Speciality {
  id: string;
  name: string;
  description: string | null;
}

export interface AvailabilityWindow {
  id: string;
  provider_id: string;
  start_at: string;
  end_at: string;
  status: "Available" | "Busy" | "OnLeave" | "Unavailable";
}

export interface Provider {
  id: string;
  user_id: string;
  display_name: string;
  speciality_id: string;
  speciality_name: string;
  department_id: string;
  department_name: string;
  location: string | null;
  languages: string[];
  is_active: boolean;
  availability: AvailabilityWindow[];
}

export interface Patient {
  id: string;
  user_id: string | null;
  patient_reference: string;
  display_name: string;
  date_of_birth: string | null;
  contact_details: string | null;
  created_at: string;
  updated_at: string;
}

export type AppointmentStatus =
  | "Requested"
  | "Confirmed"
  | "CheckedIn"
  | "Completed"
  | "Cancelled"
  | "NoShow";

export interface Appointment {
  id: string;
  patient_id: string;
  patient_name: string;
  provider_id: string;
  provider_name: string;
  speciality_id: string;
  speciality_name: string;
  department_name: string;
  start_at: string;
  end_at: string;
  status: AppointmentStatus;
  reason: string | NoneOrString;
  created_at: string;
  updated_at: string;
}

export interface DoctorMatchItem {
  provider_id: string;
  display_name: string;
  speciality_id: string;
  speciality_name: string;
  department_name: string;
  location: string | null;
  languages: string[];
  score: number;
  reasons: string[];
  available_slots: Array<{ start_at: string; end_at: string }>;
}

export interface DoctorMatchResponse {
  matches: DoctorMatchItem[];
  safety_notice: string;
}

export type QueueStatus = "Waiting" | "Called" | "InConsultation" | "Completed" | "Cancelled";

export interface QueueEstimate {
  id: string;
  provider_id: string;
  queue_entry_id: string | null;
  patient_id: string;
  estimated_wait_minutes: number | null;
  calculated_at: string;
  model_version: string;
  estimate_quality: string | null;
  explanation: string | null;
  is_approximate: boolean;
  disclaimer: string;
}

export interface QueueEntry {
  id: string;
  appointment_id: string | null;
  patient_id: string;
  patient_name: string;
  provider_id: string;
  provider_name: string;
  queue_status: QueueStatus;
  priority_source: string;
  position_order: number;
  checked_in_at: string;
  called_at: string | null;
  completed_at: string | null;
  updated_at: string;
  latest_estimate: QueueEstimate | null;
}

export type ResourceStatus =
  | "Available"
  | "Occupied"
  | "Reserved"
  | "Cleaning"
  | "Maintenance"
  | "Out of Service";

export interface ResourceItem {
  id: string;
  resource_type: "room" | "bed" | "equipment";
  name_or_code: string;
  department_id: string;
  department_name: string;
  status: ResourceStatus;
  location: string;
  last_updated_at: string;
}

export interface StaffAvailabilityItem {
  id: string;
  user_id: string;
  staff_name: string;
  staff_role: string;
  department_id: string;
  department_name: string;
  start_at: string;
  end_at: string;
  availability_status: string;
}

export interface MedicineBatch {
  id: string;
  medicine_item_id: string;
  batch_reference: string;
  quantity: number;
  expiry_date: string;
  storage_location: string;
  is_expiring_soon: boolean;
  is_expired: boolean;
  updated_at: string;
}

export interface MedicineItem {
  id: string;
  item_name: string;
  strength_or_form: string;
  unit: string;
  reorder_threshold: number;
  is_active: boolean;
  total_quantity: number;
  is_low_stock: boolean;
  has_expiring_soon: boolean;
  has_expired: boolean;
  batches: MedicineBatch[];
}

export type AlertStatus =
  | "New"
  | "Acknowledged"
  | "Under Review"
  | "Escalated"
  | "Unable to Contact"
  | "Resolved";

export interface EmergencyAlertItem {
  id: string;
  patient_id: string | null;
  patient_name: string | null;
  source_area: "OPD" | "OT" | "Other";
  summary: string;
  submitted_by: string;
  submitter_name: string;
  assigned_to: string | null;
  assigned_to_name: string | null;
  review_queue: string;
  status: AlertStatus;
  priority_label: string | null;
  is_clinically_assessed: boolean;
  created_at: string;
  acknowledged_at: string | null;
  resolved_at: string | null;
  resolution_note: string | null;
  safety_notice: string;
}

export interface FamilyGrantItem {
  id: string;
  patient_id: string;
  patient_name: string;
  family_user_id: string;
  family_user_name: string;
  family_user_email: string;
  granted_by_user_id: string | null;
  relationship_label: string | null;
  permissions: string[];
  status: "Active" | "Expired" | "Revoked";
  granted_at: string;
  expires_at: string | null;
  revoked_at: string | null;
}

export interface GrantedPatientItem {
  patient_id: string;
  patient_reference: string;
  display_name: string;
  relationship_label: string | null;
  permissions: string[];
  expires_at: string | null;
}

export interface FamilyMemberOption {
  id: string;
  display_name: string;
  email: string;
}
