export interface ApiHealth {
  status: string;
  service: string;
  version: string;
  database: string;
}

export interface AcademicProfileSummary {
  profile_id: string;
  display_name: string;
  profile_version: string;
  profile_status: string;
  institution: string | null;
  faculty: string | null;
  formal_program_name: string | null;
  profile_scope: string | null;
}

export interface ResearchProject {
  id: string;
  title: string;
  academic_profile_id: string;
  current_stage: string;
  status: string;
  description: string | null;
  student_context: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}
