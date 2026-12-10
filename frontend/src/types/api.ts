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
