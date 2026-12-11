import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

const CANVAS_DIR = resolve(import.meta.dir, "..");
const KERNEL_SRC = readFileSync(resolve(CANVAS_DIR, "src/kernel.js"), "utf-8");
const STAGE_SRC = readFileSync(resolve(CANVAS_DIR, "src/stage.js"), "utf-8");
const BUILT_HTML = readFileSync(resolve(CANVAS_DIR, "index.html"), "utf-8");

const loadKernelHelpers = () => {
  const fn = new Function(
    `${KERNEL_SRC}\nreturn { hydrateCrystal, isInternalGeomCol, isWktGeometryValue, isHiddenGeomField, extractEntitySummaryFields };`
  );
  return fn();
};

describe("Canvas sf polygon sidecar fallback, <path> highlight, and WKT hiding", () => {
  test("hydrateCrystal heals both null and pre-fix misbound geom_sf rows via scene/polygons sidecar", () => {
    const { hydrateCrystal } = loadKernelHelpers();
    const rawCsv = [
      "_row_id,cell_id,spatial_domain,marker_epcam,geometry",
      '1,cell_00_00,Immune Niche,0.24,"POLYGON ((27 20, 23 15, 16 15, 13 21, 17 28, 24 27, 27 20))"',
      '2,cell_01_00,Tumor Epithelium,3.82,"POLYGON ((43 20, 39 15, 32 15, 29 21, 33 28, 40 27, 43 20))"',
      '3,cell_02_00,CAF Stroma,0.11,"POLYGON ((59 20, 55 15, 48 15, 45 21, 49 28, 56 27, 59 20))"',
    ].join("\n");

    const elements = [
      // Pre-fix bug: E0020 has built_row_id=null; E0021 is misbound to row 1; E0022 has null
      { element_id: "E0020", leaf_id: "L019", tag: "path", bbox_x0: 83.89, bbox_y0: 415.72, bbox_x1: 98.43, bbox_y1: 428.41, fill: "#0D2753", built_row_id: null },
      { element_id: "E0021", leaf_id: "L019", tag: "path", bbox_x0: 100.0, bbox_y0: 415.42, bbox_x1: 114.64, bbox_y1: 428.84, fill: "#D5C364", built_row_id: 1 },
      { element_id: "E0022", leaf_id: "L019", tag: "path", bbox_x0: 116.26, bbox_y0: 415.19, bbox_x1: 131.7, bbox_y1: 427.94, fill: "#00204D", built_row_id: null },
    ];

    const polygonsDoc = {
      format: "gloss-polygons-v1",
      leaf_id: "L019",
      panel_id: "P1",
      table_id: "raw",
      coord_unit: "pt",
      polygons: [
        { poly_id: "cell_00_00", built_row_id: 1, raw_row_id: 1, bbox_pt: [83.9, 415.72, 98.43, 428.41] },
        { poly_id: "cell_01_00", built_row_id: 2, raw_row_id: 2, bbox_pt: [100.0, 415.43, 114.64, 428.84] },
        { poly_id: "cell_02_00", built_row_id: 3, raw_row_id: 3, bbox_pt: [116.26, 415.19, 131.7, 427.94] },
      ],
    };

    const assetMap = {
      page: { width_pt: 604.8, height_pt: 475.2, engine: "ggplot" },
      entities: [
        { entity_role: "cell", name: "cell_id", bindings: [{ table_id: "raw", column: "cell_id" }] },
        { entity_role: "group", name: "spatial_domain", bindings: [{ table_id: "raw", column: "spatial_domain" }] },
      ],
      ir: { layers: [{ layer_id: 1, geom: "GeomSf", raw_table: "raw", built_table: "built_layer1" }] },
      lineage: [{ leaf_id: "L019", layer_id: 1, table_id: "built_layer1" }],
    };

    const leaves = [{ leaf_id: "L019", semantic_role: "data_mark", edit_policy: "geometry_locked" }];

    const crys = hydrateCrystal({
      figure_id: "sp4_test",
      bundle_files: {
        "asset-map.json": { text: JSON.stringify(assetMap) },
        "manifest.json": { text: "{}" },
        "scene/elements.json": { text: JSON.stringify(elements) },
        "scene/texts.json": { text: "[]" },
        "scene/leaves.json": { text: JSON.stringify(leaves) },
        "scene/polygons/L019.json": { text: JSON.stringify(polygonsDoc) },
        "tables/raw.csv": { text: rawCsv },
      },
    });

    expect(crys.elMeta.E0020.row?.cell_id).toBe("cell_00_00");
    expect(crys.elMeta.E0021.row?.cell_id).toBe("cell_01_00"); // healed from misbound row 1 -> row 2
    expect(crys.elMeta.E0022.row?.cell_id).toBe("cell_02_00");
    expect(crys.elMeta.E0021.primary_token).toBe("cell_01_00");
    expect(crys.entityToMarks["cell_01_00"]).toEqual(["E0021"]);
    // WKT geometry must never leak into entity tokens
    expect(crys.elMeta.E0020.tokens.some((t) => t.startsWith("POLYGON"))).toBe(false);
  });

  test("hydrateCrystal spatial grid fallback handles reordered/subsetted polygon sidecars", () => {
    const { hydrateCrystal } = loadKernelHelpers();
    const rawCsv = [
      "_row_id,cell_id,score",
      "1,cell_A,1.5",
      "2,cell_B,4.2",
      "3,cell_C,2.8",
    ].join("\n");

    // Only 2 of 3 elements rendered, in reversed order vs polygons array
    const elements = [
      { element_id: "E1", leaf_id: "L019", tag: "path", bbox_x0: 200, bbox_y0: 100, bbox_x1: 214, bbox_y1: 112, built_row_id: null },
      { element_id: "E2", leaf_id: "L019", tag: "path", bbox_x0: 80, bbox_y0: 300, bbox_x1: 94, bbox_y1: 312, built_row_id: null },
    ];
    const polygonsDoc = {
      format: "gloss-polygons-v1",
      leaf_id: "L019",
      table_id: "raw",
      polygons: [
        { poly_id: "cell_A", raw_row_id: 1, bbox_pt: [80.1, 300.0, 94.0, 312.1] },
        { poly_id: "cell_B", raw_row_id: 2, bbox_pt: [140.0, 200.0, 154.0, 212.0] },
        { poly_id: "cell_C", raw_row_id: 3, bbox_pt: [200.0, 100.1, 213.9, 112.0] },
      ],
    };

    const crys = hydrateCrystal({
      figure_id: "sp4_subset",
      bundle_files: {
        "asset-map.json": { text: JSON.stringify({ entities: [{ entity_role: "cell", name: "cell_id", bindings: [{ table_id: "raw", column: "cell_id" }] }] }) },
        "manifest.json": { text: "{}" },
        "scene/elements.json": { text: JSON.stringify(elements) },
        "scene/texts.json": { text: "[]" },
        "scene/leaves.json": { text: JSON.stringify([{ leaf_id: "L019", semantic_role: "data_mark" }]) },
        "scene/polygons/L019.json": { text: JSON.stringify(polygonsDoc) },
        "tables/raw.csv": { text: rawCsv },
      },
    });

    expect(crys.elMeta.E1.row?.cell_id).toBe("cell_C");
    expect(crys.elMeta.E2.row?.cell_id).toBe("cell_A");
  });

  test("WKT geometry fields are hidden from internal col checks and entity summaries", () => {
    const { isInternalGeomCol, isWktGeometryValue, isHiddenGeomField, extractEntitySummaryFields } = loadKernelHelpers();
    expect(isInternalGeomCol("geometry")).toBe(true);
    expect(isWktGeometryValue("POLYGON ((27.27 20.33, 23.1 15.0))")).toBe(true);
    expect(isWktGeometryValue("MULTIPOLYGON (((0 0, 1 0, 1 1, 0 0)))")).toBe(true);
    expect(isWktGeometryValue("Tumor Epithelium")).toBe(false);
    expect(isHiddenGeomField("shape_wkt", "POLYGON ((0 0, 1 0, 1 1, 0 0))")).toBe(true);
    expect(isHiddenGeomField("cell_type", "Macrophage")).toBe(false);

    const fakeCrys = {
      tables: {
        raw: {
          cols: ["cell_id", "cell_type", "marker_epcam", "geometry", "custom_wkt"],
          rows: [
            {
              cell_id: "cell_00_00",
              cell_type: "Macrophage",
              marker_epcam: "0.2489",
              geometry: "POLYGON ((27.27 20.33, 23.1 15.0))",
              custom_wkt: "MULTIPOLYGON (((1 2, 3 4)))",
            },
          ],
        },
      },
    };
    const sums = extractEntitySummaryFields(fakeCrys, ["cell_00_00"]);
    expect(sums.length).toBe(1);
    const keys = sums[0].pairs.map((p) => p[0]);
    expect(keys).toContain("cell_type");
    expect(keys).toContain("marker_epcam");
    expect(keys).not.toContain("geometry");
    expect(keys).not.toContain("custom_wkt");
  });

  test("stage.js and built index.html highlight <path>, pass through panel_frame, and hydrate lazy chunks", () => {
    expect(STAGE_SRC).toContain('em.tag === "polygon" || em.tag === "path"');
    expect(STAGE_SRC).toContain('em.semantic_role === "panel_frame"');
    expect(BUILT_HTML).toContain("scene/polygons/");
    expect(BUILT_HTML).toContain("panel_frame");
    expect(BUILT_HTML).toContain("application/x-gloss-gzip");
    expect(BUILT_HTML).toContain("isHiddenGeomField");
  });
});
