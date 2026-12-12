import { animate } from "motion/mini";
import { spring, stagger } from "motion-dom";
import { computePosition, flip, offset, shift } from "@floating-ui/dom";
import { driver } from "driver.js";
import {
  ModuleRegistry,
  ClientSideRowModelModule,
  ClientSideRowModelApiModule,
  RowApiModule,
  RenderApiModule,
  ColumnApiModule,
  ColumnAutoSizeModule,
  QuickFilterModule,
  TextFilterModule,
  NumberFilterModule,
  CsvExportModule,
  RowSelectionModule,
  RowStyleModule,
  CellStyleModule,
  TooltipModule,
  ScrollApiModule,
  createGrid,
  themeQuartz,
} from "ag-grid-community";

ModuleRegistry.registerModules([
  ClientSideRowModelModule,
  ClientSideRowModelApiModule,
  RowApiModule,
  RenderApiModule,
  ColumnApiModule,
  ColumnAutoSizeModule,
  QuickFilterModule,
  TextFilterModule,
  NumberFilterModule,
  CsvExportModule,
  RowSelectionModule,
  RowStyleModule,
  CellStyleModule,
  TooltipModule,
  ScrollApiModule,
]);

window.__glossVendor = {
  animate,
  spring,
  stagger,
  computePosition,
  flip,
  offset,
  shift,
  driver,
  agGrid: {
    createGrid,
    themeQuartz,
  },
};
