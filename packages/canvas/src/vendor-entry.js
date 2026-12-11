import { animate } from "motion/mini";
import { spring, stagger } from "motion-dom";
import { computePosition, flip, offset, shift } from "@floating-ui/dom";

window.__glossVendor = {
  animate,
  spring,
  stagger,
  computePosition,
  flip,
  offset,
  shift,
};
