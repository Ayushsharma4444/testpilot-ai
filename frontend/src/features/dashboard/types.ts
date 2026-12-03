export interface Project {
  id: string;
  name: string;
  description?: string | null;
  website_url?: string | null;
  figma_file_url?: string | null;
  is_active: boolean;
  created_at: string;
}

export interface TestRun {
  id: string;
  project_id: string;
  status: string;
  visual_verdict?: string | null;
  functional_status?: string | null;

  total_frames: number;
  compared_frames: number;

  pixel_difference?: number | null;
  ssim?: number | null;

  functional_total: number;
  functional_passed: number;
  functional_failed: number;
  functional_skipped: number;

  summary?: string | null;
  created_at: string;
}

export interface Finding {
  id: string;
  test_run_id: string;

  frame_id?: string | null;
  frame_name?: string | null;

  title: string;
  description?: string | null;

  category: string;
  finding_type: string;
  severity: string;

  is_bug: boolean;
  classification_status: string;

  expected?: string | null;
  actual?: string | null;
  recommendation?: string | null;

  confidence: number;

  bounding_box?: {
    x: number;
    y: number;
    width: number;
    height: number;
  } | null;
}

export interface DashboardData {
  projects: Project[];
  runs: TestRun[];
  findings: Finding[];
}