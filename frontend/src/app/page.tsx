// "use client";

// import { useEffect, useMemo, useState } from "react";

// const API_BASE =
//   process.env.NEXT_PUBLIC_API_BASE_URL ||
//   "http://127.0.0.1:8000";

// // --------------------------------------------
// // TYPES
// // --------------------------------------------

// interface Project {
//   id: string;
//   name: string;
//   description?: string;
//   website_url?: string;
//   figma_file_url?: string;
//   is_active: boolean;
// }

// interface TestRun {
//   id: string;
//   project_id: string;
//   status: string;
//   visual_verdict?: string;
//   functional_status?: string;
//   total_frames: number;
//   compared_frames: number;
//   pixel_difference?: number;
//   ssim?: number;
//   functional_total: number;
//   functional_passed: number;
//   functional_failed: number;
//   functional_skipped: number;
//   summary?: string;
//   created_at: string;
// }

// interface Finding {
//   id: string;
//   test_run_id: string;
//   frame_id?: string;
//   frame_name?: string;
//   title: string;
//   description?: string;
//   category: string;
//   severity: string;
//   finding_type: string;
//   is_bug: boolean;
//   classification_status: string;
//   expected?: string;
//   actual?: string;
//   confidence: number;
//   recommendation?: string;
//   bounding_box?: {
//     x: number;
//     y: number;
//     width: number;
//     height: number;
//   };
// }

// // --------------------------------------------
// // API HELPER
// // --------------------------------------------

// async function apiFetch<T>(endpoint: string): Promise<T> {
//   const response = await fetch(
//     `${API_BASE}${endpoint}`,
//     { cache: "no-store" }
//   );

//   if (!response.ok) {
//     const message = await response.text();

//     throw new Error(
//       `API Error ${response.status}: ${message}`
//     );
//   }

//   return response.json() as Promise<T>;
// }

// // --------------------------------------------
// // HELPERS
// // --------------------------------------------

// function formatDate(value?: string) {
//   if (!value) return "-";

//   return new Date(value).toLocaleString("en-IN", {
//     dateStyle: "medium",
//     timeStyle: "short",
//   });
// }

// function Badge({
//   value,
// }: {
//   value?: string;
// }) {
//   const status = value?.toLowerCase() || "unknown";

//   const styles: Record<string, string> = {
//     completed: "bg-emerald-100 text-emerald-700",
//     passed: "bg-emerald-100 text-emerald-700",
//     match: "bg-emerald-100 text-emerald-700",

//     failed: "bg-rose-100 text-rose-700",
//     high: "bg-rose-100 text-rose-700",
//     critical: "bg-rose-100 text-rose-700",

//     medium: "bg-amber-100 text-amber-700",
//     warning: "bg-amber-100 text-amber-700",

//     low: "bg-blue-100 text-blue-700",
//     info: "bg-slate-100 text-slate-600",

//     page_mismatch: "bg-rose-100 text-rose-700",
//     confirmed_bug: "bg-rose-100 text-rose-700",
//     observation: "bg-blue-100 text-blue-700",
//     needs_review: "bg-amber-100 text-amber-700",
//   };

//   return (
//     <span
//       className={`inline-flex rounded-full px-3 py-1 text-xs font-semibold ${
//         styles[status] || "bg-slate-100 text-slate-600"
//       }`}
//     >
//       {value || "Unknown"}
//     </span>
//   );
// }

// // --------------------------------------------
// // MAIN DASHBOARD
// // --------------------------------------------

// export default function Home() {
//   const [projects, setProjects] = useState<Project[]>([]);
//   const [runs, setRuns] = useState<TestRun[]>([]);
//   const [findings, setFindings] = useState<Finding[]>([]);

//   const [selectedProjectId, setSelectedProjectId] =
//     useState("");

//   const [selectedRunId, setSelectedRunId] =
//     useState("");

//   const [loading, setLoading] = useState(true);
//   const [error, setError] = useState("");

//   // ------------------------------------------
//   // LOAD PROJECTS
//   // ------------------------------------------

//   useEffect(() => {
//     async function loadProjects() {
//       try {
//         setLoading(true);

//         const data = await apiFetch<Project[]>(
//           "/api/projects"
//         );

//         setProjects(data);

//         if (data.length > 0) {
//           setSelectedProjectId(data[0].id);
//         }
//       } catch (error) {
//         setError(
//           error instanceof Error
//             ? error.message
//             : "Unable to load projects"
//         );
//       } finally {
//         setLoading(false);
//       }
//     }

//     loadProjects();
//   }, []);

//   // ------------------------------------------
//   // LOAD TEST RUNS
//   // ------------------------------------------

//   useEffect(() => {
//     if (!selectedProjectId) {
//       setRuns([]);
//       setSelectedRunId("");
//       return;
//     }

//     let active = true;

//     async function loadRuns() {
//       try {
//         setError("");

//         const data = await apiFetch<TestRun[]>(
//           `/api/projects/${selectedProjectId}/runs`
//         );

//         if (!active) return;

//         setRuns(data);
//         setSelectedRunId(data[0]?.id || "");
//       } catch (error) {
//         if (!active) return;

//         setError(
//           error instanceof Error
//             ? error.message
//             : "Unable to load test runs"
//         );
//       }
//     }

//     loadRuns();

//     return () => {
//       active = false;
//     };
//   }, [selectedProjectId]);

//   // ------------------------------------------
//   // LOAD FINDINGS
//   // ------------------------------------------

//   useEffect(() => {
//     if (!selectedRunId) {
//       setFindings([]);
//       return;
//     }

//     let active = true;

//     async function loadFindings() {
//       try {
//         const data = await apiFetch<Finding[]>(
//           `/api/runs/${selectedRunId}/findings`
//         );

//         if (active) {
//           setFindings(data);
//         }
//       } catch (error) {
//         if (!active) return;

//         setError(
//           error instanceof Error
//             ? error.message
//             : "Unable to load findings"
//         );
//       }
//     }

//     loadFindings();

//     return () => {
//       active = false;
//     };
//   }, [selectedRunId]);

//   // ------------------------------------------
//   // SELECTED DATA
//   // ------------------------------------------

//   const selectedProject = projects.find(
//     (project) => project.id === selectedProjectId
//   );

//   const selectedRun = runs.find(
//     (run) => run.id === selectedRunId
//   );

//   const confirmedBugs = useMemo(
//     () => findings.filter((item) => item.is_bug),
//     [findings]
//   );

//   const observations = useMemo(
//     () => findings.filter((item) => !item.is_bug),
//     [findings]
//   );

//   const criticalBugs = confirmedBugs.filter(
//     (item) =>
//       item.severity === "critical" ||
//       item.severity === "high"
//   ).length;

//   // ------------------------------------------
//   // UI
//   // ------------------------------------------

//   return (
//     <main className="min-h-screen bg-slate-50 text-slate-900">

//       <div className="flex min-h-screen">

//         {/* SIDEBAR */}

//         <aside className="hidden w-64 shrink-0 border-r border-slate-200 bg-white p-6 md:block">

//           <div className="mb-10">

//             <h1 className="text-2xl font-bold tracking-tight">
//               <span className="text-indigo-600">Test</span>
//               Pilot AI
//             </h1>

//             <p className="mt-1 text-xs text-slate-500">
//               Autonomous QA Platform
//             </p>

//           </div>

//           <p className="mb-3 text-xs font-semibold uppercase tracking-wider text-slate-400">
//             Workspace
//           </p>

//           <nav className="space-y-2">

//             <div className="rounded-lg bg-indigo-50 px-4 py-3 text-sm font-semibold text-indigo-700">
//               Dashboard
//             </div>

//             <div className="rounded-lg px-4 py-3 text-sm text-slate-600">
//               Projects
//             </div>

//             <div className="rounded-lg px-4 py-3 text-sm text-slate-600">
//               Test Executions
//             </div>

//             <div className="rounded-lg px-4 py-3 text-sm text-slate-600">
//               AI Findings
//             </div>

//             <div className="rounded-lg px-4 py-3 text-sm text-slate-600">
//               Reports
//             </div>

//           </nav>

//           <div className="mt-12 rounded-xl bg-slate-900 p-4 text-white">

//             <p className="text-sm font-semibold">
//               AI-powered testing
//             </p>

//             <p className="mt-2 text-xs leading-5 text-slate-300">
//               Visual regression and functional testing
//               in one platform.
//             </p>

//           </div>

//         </aside>

//         {/* MAIN CONTENT */}

//         <section className="min-w-0 flex-1">

//           {/* HEADER */}

//           <header className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-200 bg-white px-6 py-5 lg:px-10">

//             <div>
//               <h2 className="text-xl font-bold">
//                 QA Dashboard
//               </h2>

//               <p className="mt-1 text-sm text-slate-500">
//                 Monitor your visual and functional testing.
//               </p>
//             </div>

//             <div className="flex items-center gap-3">

//               <div className="rounded-lg bg-emerald-50 px-3 py-2 text-xs font-semibold text-emerald-700">
//                 ● API Connected
//               </div>

//             </div>

//           </header>

//           <div className="space-y-7 p-6 lg:p-10">

//             {/* ERROR */}

//             {error && (
//               <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">
//                 {error}
//               </div>
//             )}

//             {/* PROJECT SELECTOR */}

//             <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">

//               <div className="grid gap-5 md:grid-cols-2">

//                 <div>
//                   <label className="mb-2 block text-sm font-semibold">
//                     Select Project
//                   </label>

//                   <select
//                     value={selectedProjectId}
//                     onChange={(event) =>
//                       setSelectedProjectId(event.target.value)
//                     }
//                     className="w-full rounded-lg border border-slate-300 bg-white px-4 py-3 text-sm outline-none focus:border-indigo-500"
//                   >
//                     <option value="">
//                       Select a project
//                     </option>

//                     {projects.map((project) => (
//                       <option
//                         key={project.id}
//                         value={project.id}
//                       >
//                         {project.name}
//                       </option>
//                     ))}

//                   </select>
//                 </div>

//                 <div>
//                   <label className="mb-2 block text-sm font-semibold">
//                     Website
//                   </label>

//                   <div className="rounded-lg border border-slate-200 bg-slate-50 px-4 py-3 text-sm text-slate-600">
//                     {selectedProject?.website_url || "-"}
//                   </div>
//                 </div>

//               </div>

//             </div>

//             {/* LOADING */}

//             {loading && (
//               <div className="rounded-xl bg-white p-10 text-center text-slate-500">
//                 Loading TestPilot data...
//               </div>
//             )}

//             {!loading && projects.length === 0 && (
//               <div className="rounded-xl border border-slate-200 bg-white p-10 text-center">
//                 <h3 className="font-semibold">
//                   No projects found
//                 </h3>

//                 <p className="mt-2 text-sm text-slate-500">
//                   Create your first project using the FastAPI Swagger documentation.
//                 </p>
//               </div>
//             )}

//             {/* DASHBOARD CONTENT */}

//             {!loading && selectedProject && (

//               <>

//                 {/* KPI CARDS */}

//                 <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">

//                   <MetricCard
//                     title="Total Test Runs"
//                     value={runs.length}
//                     subtitle="Saved executions"
//                   />

//                   <MetricCard
//                     title="AI Bug Candidates"
//                     value={confirmedBugs.length}
//                     subtitle="Identified by AI"
//                   />

//                   <MetricCard
//                     title="Observations"
//                     value={observations.length}
//                     subtitle="Non-bug differences"
//                   />

//                   <MetricCard
//                     title="High Priority"
//                     value={criticalBugs}
//                     subtitle="High / Critical"
//                   />

//                 </div>

//                 {/* TEST RUN SELECTOR */}

//                 <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">

//                   <div className="mb-5 flex flex-wrap items-center justify-between gap-3">

//                     <div>
//                       <h3 className="font-bold">
//                         Test Execution History
//                       </h3>

//                       <p className="mt-1 text-xs text-slate-500">
//                         Select an execution to view its QA results.
//                       </p>
//                     </div>

//                     <span className="text-sm text-slate-500">
//                       {runs.length} executions
//                     </span>

//                   </div>

//                   {runs.length === 0 ? (

//                     <p className="text-sm text-slate-500">
//                       No test executions available.
//                     </p>

//                   ) : (

//                     <div className="space-y-2">

//                       {runs.map((run) => (

//                         <button
//                           key={run.id}
//                           onClick={() =>
//                             setSelectedRunId(run.id)
//                           }
//                           className={`w-full rounded-lg border p-4 text-left transition ${
//                             selectedRunId === run.id
//                               ? "border-indigo-400 bg-indigo-50"
//                               : "border-slate-200 hover:bg-slate-50"
//                           }`}
//                         >

//                           <div className="flex flex-wrap items-center justify-between gap-3">

//                             <div>
//                               <p className="text-sm font-semibold">
//                                 Run #{run.id.slice(0, 8)}
//                               </p>

//                               <p className="mt-1 text-xs text-slate-500">
//                                 {formatDate(run.created_at)}
//                               </p>
//                             </div>

//                             <div className="flex flex-wrap gap-2">
//                               <Badge value={run.status} />

//                               <Badge value={run.visual_verdict} />

//                               <Badge value={run.functional_status} />
//                             </div>

//                           </div>

//                         </button>

//                       ))}

//                     </div>

//                   )}

//                 </section>

//                 {/* SELECTED RUN METRICS */}

//                 {selectedRun && (

//                   <>

//                     <section className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">

//                       <MetricCard
//                         title="Pixel Difference"
//                         value={
//                           selectedRun.pixel_difference != null
//                             ? `${selectedRun.pixel_difference.toFixed(2)}%`
//                             : "-"
//                         }
//                         subtitle="Visual comparison"
//                       />

//                       <MetricCard
//                         title="SSIM"
//                         value={
//                           selectedRun.ssim != null
//                             ? selectedRun.ssim.toFixed(4)
//                             : "-"
//                         }
//                         subtitle="Structural similarity"
//                       />

//                       <MetricCard
//                         title="Functional Passed"
//                         value={`${selectedRun.functional_passed}/${selectedRun.functional_total}`}
//                         subtitle="Functional checks"
//                       />

//                       <MetricCard
//                         title="Frames Compared"
//                         value={`${selectedRun.compared_frames}/${selectedRun.total_frames}`}
//                         subtitle="Figma frames"
//                       />

//                     </section>

//                     {/* FINDINGS TABLE */}

//                     <section className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">

//                       <div className="border-b border-slate-200 p-5">

//                         <h3 className="font-bold">
//                           AI Findings
//                         </h3>

//                         <p className="mt-1 text-xs text-slate-500">
//                           Findings associated with selected test run.
//                         </p>

//                       </div>

//                       {findings.length === 0 ? (

//                         <div className="p-8 text-center text-sm text-slate-500">
//                           No findings available for this execution.
//                         </div>

//                       ) : (

//                         <div className="overflow-x-auto">

//                           <table className="w-full min-w-[850px] text-left text-sm">

//                             <thead className="bg-slate-50 text-xs uppercase text-slate-500">

//                               <tr>
//                                 <th className="px-5 py-4">Finding</th>
//                                 <th className="px-5 py-4">Category</th>
//                                 <th className="px-5 py-4">Severity</th>
//                                 <th className="px-5 py-4">Confidence</th>
//                                 <th className="px-5 py-4">Classification</th>
//                               </tr>

//                             </thead>

//                             <tbody>

//                               {findings.map((finding) => (

//                                 <tr
//                                   key={finding.id}
//                                   className="border-t border-slate-100"
//                                 >

//                                   <td className="px-5 py-4">

//                                     <p className="font-semibold">
//                                       {finding.title}
//                                     </p>

//                                     <p className="mt-1 max-w-sm text-xs text-slate-500">
//                                       {finding.description || "-"}
//                                     </p>

//                                   </td>

//                                   <td className="px-5 py-4 capitalize">
//                                     {finding.category}
//                                   </td>

//                                   <td className="px-5 py-4">
//                                     <Badge value={finding.severity} />
//                                   </td>

//                                   <td className="px-5 py-4">
//                                     {(finding.confidence * 100).toFixed(0)}%
//                                   </td>

//                                   <td className="px-5 py-4">
//                                     <Badge
//                                       value={finding.classification_status}
//                                     />
//                                   </td>

//                                 </tr>

//                               ))}

//                             </tbody>

//                           </table>

//                         </div>

//                       )}

//                     </section>

//                     {/* SELECTED FINDING DETAILS */}

//                     <section className="grid gap-4 lg:grid-cols-2">

//                       {findings.map((finding) => (

//                         <article
//                           key={`detail-${finding.id}`}
//                           className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
//                         >

//                           <div className="mb-3 flex items-center justify-between gap-3">

//                             <h3 className="font-semibold">
//                               {finding.title}
//                             </h3>

//                             <Badge value={finding.severity} />

//                           </div>

//                           <p className="text-sm text-slate-600">
//                             {finding.recommendation || "No recommendation available."}
//                           </p>

//                           {finding.bounding_box && (

//                             <div className="mt-4 rounded-lg bg-slate-50 p-3 text-xs text-slate-600">

//                               Bounding Box:{" "}

//                               {finding.bounding_box.x},{" "}
//                               {finding.bounding_box.y},{" "}
//                               {finding.bounding_box.width} ×{" "}
//                               {finding.bounding_box.height}

//                             </div>

//                           )}

//                         </article>

//                       ))}

//                     </section>

//                   </>

//                 )}

//               </>

//             )}

//           </div>

//         </section>

//       </div>

//     </main>
//   );
// }

// // --------------------------------------------
// // METRIC CARD
// // --------------------------------------------

// function MetricCard({
//   title,
//   value,
//   subtitle,
// }: {
//   title: string;
//   value: string | number;
//   subtitle: string;
// }) {

//   return (

//     <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">

//       <p className="text-sm font-medium text-slate-500">
//         {title}
//       </p>

//       <h3 className="mt-3 text-3xl font-bold tracking-tight">
//         {value}
//       </h3>

//       <p className="mt-2 text-xs text-slate-400">
//         {subtitle}
//       </p>

//     </div>

//   );
// }



import { DashboardPage } from "@/features/dashboard/components/dashboard-page";

export default function HomePage() {
  return <DashboardPage />;
}