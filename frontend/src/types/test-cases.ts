export interface Project {
  id: string;
  name?: string;
  project_name?: string;
}

export interface TestStep {
  step_no: number;
  test_step: string;
  expected_result: string;
}

export interface TestCase {
  traceability_id: string;
  test_scenario: string;
  dr_no: string;
  priority: string;
  severity: string;
  team: string;
  steps: TestStep[];
}

export interface ValidationError {
  row?: number;
  field?: string;
  message: string;
}

export interface TestCaseSuitePreview {
  suite_id: string;
  project_id: string;
  filename?: string;
  original_filename?: string;
  status: string;
  valid: boolean;
  sheet_name: string;
  errors: ValidationError[] | string[];
  warnings: string[];
  cases: TestCase[];
  total_test_cases: number;
  total_steps: number;
}

export interface ConfirmSuiteResponse {
  suite_id: string;
  status: string;
  total_test_cases: number;
  total_steps: number;
}