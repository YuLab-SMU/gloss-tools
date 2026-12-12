/**
 * Ambient TypeScript definitions mirrored from `schemas/v1.4/*.schema.json`
 * for zero-transpile `tsc --noEmit --checkJs` verification over `packages/canvas/src/`.
 */

interface GlossFidelityReceipt {
  ok: boolean;
  format: "gloss-view-receipt";
  view_id: string;
  gate_status: "PASS" | "FAIL";
  schema_version: string;
  capture_id?: string | null;
  parent_manifest_sha256?: string | null;
  parent_scene_sha256: string;
  derived_svg: { path: string; bytes: number; sha256: string };
  checked_data_leaves: number;
  checked_primitives: number;
  checked_texts: number;
  max_affine_residual_pt: number;
  tol_pt: number;
  authorized_gates: string[];
  operations: Array<Record<string, any>>;
  violations: Array<{ kind: string; [k: string]: any }>;
  verified_at: string;
  engine_backend?: "python" | "rust" | "wasm";
  error_code?: string;
  retry_guidance?: string;
}

interface GlossPerceptualReport {
  ok: boolean;
  perceptual_status: "PASS" | "ADVISORY" | "WARN";
  score: number;
  counts: { warn: number; advisory: number; total: number };
  metrics: Record<string, any>;
  findings: Array<{
    code: string;
    severity: "WARN" | "ADVISORY" | "FAIL" | "PASS";
    gate: string;
    pov_reference?: string;
    detail: Record<string, any>;
    remediation: string;
  }>;
  recommended_view_ops: Array<Record<string, any>>;
}

interface GlossLayoutAstNode {
  op: "row" | "col" | "tabs" | "leaf" | "view";
  weight?: number;
  weights?: number[];
  active?: number;
  figure?: string;
  component?: string;
  table?: string;
  artifact_id?: string;
  props?: Record<string, any>;
  children?: GlossLayoutAstNode[];
}

interface GlossLayoutParseResult {
  ok: boolean;
  error?: string;
  expr?: string;
  tree?: GlossLayoutAstNode;
  figures: string[];
  views: Array<Record<string, any>>;
  has_composable_views?: boolean;
  hasComposableViews?: boolean;
}

interface GlossWebAppChunkSpec {
  js?: string;
  css?: string;
  wasm?: string;
}

interface GlossWebAppConfig {
  basePath?: string;
  chunks?: Record<string, GlossWebAppChunkSpec>;
  workerUrl?: string;
  wasmUrl?: string;
}

interface GlossLocalEngineConfig {
  baseUrl?: string;
  wsId?: string;
  token?: string;
}

interface Window {
  __GLOSS_WEBAPP_CONFIG__?: GlossWebAppConfig;
  __GLOSS_LOCAL_ENGINE__?: GlossLocalEngineConfig;
  __GLOSS_WASM_INLINE_B64__?: string;
  __glossVendor?: {
    agGrid?: any;
    driver?: any;
  };
  GlossDenseScatter?: any;
  GlossLayout?: any;
  GlossGraphLayout?: any;
  GlossBrowserFS?: any;
  GlossWasmCore?: any;
  GlossEditorStudio?: any;
}

declare var state: Record<string, any>;
declare var GlossDenseScatter: any;
declare var GlossLayout: any;
declare var GlossGraphLayout: any;
declare var GlossBrowserFS: any;
declare var GlossEditorStudio: any;
declare function hydrateCrystal(raw: any): any;
declare function defaultEditDoc(): any;
declare function ensureEditDocShape(doc: any): any;
declare function cloneJson(obj: any): any;
declare function extractArtifactsList(raw: any, scope: string, figId?: string): any[];
declare function queryCrystalTable(crys: any, tableId: string, opts?: any): any;
