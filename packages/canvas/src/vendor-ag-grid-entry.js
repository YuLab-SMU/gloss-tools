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

window.__glossVendor = Object.assign(window.__glossVendor || {}, {
  agGrid: {
    createGrid,
    themeQuartz,
  },
});
