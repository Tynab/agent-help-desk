export type Category = "it" | "hr" | "finance" | "security" | "general";
export type Urgency = "low" | "medium" | "high" | "critical";
export type CaseStatus = "processing" | "pending_approval" | "completed" | "rejected" | "failed";

export interface CaseCreate {
  request: string;
  asset_id?: string | null;
}

export interface User {
  id: string;
  email: string;
  employee_id: string;
  full_name: string;
  department: string;
  role: "employee" | "approver" | "admin";
  created_at: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface RegisterInput {
  email: string;
  employee_id: string;
  full_name: string;
  department: string;
  password: string;
}

export interface LoginInput {
  email: string;
  password: string;
}

export interface ServiceCase extends CaseCreate {
  id: string;
  created_at: string;
  updated_at: string;
  employee_id: string;
  employee_name: string;
  department: string;
  category: Category | null;
  urgency: Urgency | null;
  confidence: number | null;
  policy_context: string;
  action_plan: string[];
  approval_required: boolean;
  approval_reason: string;
  approval_status: string;
  reviewer: string;
  approval_note: string;
  execution_result: string;
  final_response: string;
  status: CaseStatus;
  trace: string[];
  interrupt_payload: {
    type?: string;
    title?: string;
    reason?: string;
    actions?: string[];
  } | null;
}

export interface DashboardStats {
  total: number;
  completed: number;
  pending_approval: number;
  critical: number;
  automation_rate: number;
}

export interface CasePage {
  items: ServiceCase[];
  /** Every case the user can see; `items` holds at most one page of them. */
  total: number;
}

export interface Health {
  status: string;
  mode: "demo" | "openai";
  model: string;
  database: "ok" | "unavailable";
}

export interface AuthConfig {
  allow_registration: boolean;
}
