//! Coordinate-Aware Multi-Obstacle Label Collision Solver (`view_compiler.py:_solve_label_collisions` exact port).

use serde::{Deserialize, Serialize};

#[derive(Debug, Deserialize)]
pub struct LabelItemInput {
    pub eid: String,
    pub cur_bb: [f64; 4],
    #[serde(default)]
    pub is_polar_panel: bool,
    #[serde(default)]
    pub is_rotated: bool,
    #[serde(default)]
    pub is_tree_lbl: bool,
    pub pb: [f64; 4],
    pub cbox: [f64; 4],
}

#[derive(Debug, Deserialize)]
pub struct SolveLabelCollisionsReq {
    #[serde(default = "default_mode")]
    pub mode: String,
    pub width_pt: f64,
    pub height_pt: f64,
    #[serde(default)]
    pub obstacles: Vec<[f64; 4]>,
    pub labels: Vec<LabelItemInput>,
}

fn default_mode() -> String {
    "radial".to_string()
}

#[derive(Debug, Serialize)]
pub struct LabelMove {
    pub eid: String,
    pub dx: f64,
    pub dy: f64,
    pub new_bb: [f64; 4],
}

#[derive(Debug, Serialize)]
pub struct SolveLabelCollisionsRes {
    pub op: String,
    pub mode: String,
    pub moved_labels: usize,
    pub moves: Vec<LabelMove>,
}

#[inline]
fn boxes_overlap(a: [f64; 4], b: [f64; 4], pad: f64) -> f64 {
    let ix = (a[2] + pad).min(b[2] + pad) - (a[0] - pad).max(b[0] - pad);
    if ix <= 0.0 {
        return 0.0;
    }
    let iy = (a[3] + pad).min(b[3] + pad) - (a[1] - pad).max(b[1] - pad);
    if iy <= 0.0 {
        return 0.0;
    }
    ix * iy
}

const DEFAULT_OFFSETS: [(f64, f64); 13] = [
    (10.0, -10.0),
    (-10.0, -10.0),
    (10.0, 12.0),
    (-10.0, 12.0),
    (0.0, -14.0),
    (0.0, 15.0),
    (18.0, -6.0),
    (-18.0, -6.0),
    (18.0, 14.0),
    (-18.0, 14.0),
    (0.0, -24.0),
    (26.0, -16.0),
    (-26.0, -16.0),
];

const RECT_TREE_OFFSETS: [(f64, f64); 8] = [
    (0.0, -6.0),
    (0.0, 6.0),
    (8.0, 0.0),
    (8.0, -6.0),
    (8.0, 6.0),
    (16.0, -8.0),
    (16.0, 8.0),
    (24.0, 0.0),
];

pub fn solve_label_collisions(req: &SolveLabelCollisionsReq) -> SolveLabelCollisionsRes {
    let mut live_bbs: Vec<[f64; 4]> = req.labels.iter().map(|it| it.cur_bb).collect();
    let mut moves = Vec::new();
    let n = req.labels.len();

    for idx in 0..n {
        let it = &req.labels[idx];
        let cur_bb = live_bbs[idx];
        let pcx = 0.5 * (it.pb[0] + it.pb[2]);
        let pcy = 0.5 * (it.pb[1] + it.pb[3]);

        let obs_slice: &[[f64; 4]] = if it.is_tree_lbl { &[] } else { &req.obstacles };
        let pad_lbl = if it.is_tree_lbl && !(it.is_polar_panel || it.is_rotated) {
            0.0
        } else if it.is_polar_panel || it.is_rotated {
            0.8
        } else {
            1.5
        };

        let mut cur_pen = 0.0f64;
        for (j, &lb) in live_bbs.iter().enumerate() {
            if j != idx {
                cur_pen += boxes_overlap(cur_bb, lb, pad_lbl) * 4.0;
            }
        }
        for &ob in obs_slice {
            cur_pen += boxes_overlap(cur_bb, ob, 1.0);
        }
        let out_pen = if !it.is_tree_lbl
            && (cur_bb[0] < it.cbox[0]
                || cur_bb[1] < it.cbox[1]
                || cur_bb[2] > it.cbox[2]
                || cur_bb[3] > it.cbox[3])
        {
            500.0
        } else {
            0.0
        };

        let init_score = cur_pen + out_pen;
        if init_score <= 0.01 {
            continue;
        }

        let mut cands: Vec<(f64, f64)> = Vec::with_capacity(32);
        if it.is_polar_panel || it.is_rotated {
            let lcx = 0.5 * (cur_bb[0] + cur_bb[2]);
            let lcy = 0.5 * (cur_bb[1] + cur_bb[3]);
            let rx = lcx - pcx;
            let ry = lcy - pcy;
            let mut rnorm = rx.hypot(ry);
            if rnorm == 0.0 {
                rnorm = 1.0;
            }
            let (ux, uy) = (rx / rnorm, ry / rnorm);
            let (tx, ty) = (-uy, ux);
            for r_step in [6.0, 12.0, 18.0, 26.0, 36.0] {
                for t_step in [0.0, 5.0, -5.0, 10.0, -10.0] {
                    cands.push((r_step * ux + t_step * tx, r_step * uy + t_step * ty));
                }
            }
        } else if it.is_tree_lbl {
            cands.extend_from_slice(&RECT_TREE_OFFSETS);
        } else if req.mode == "rail" {
            let lcx = 0.5 * (cur_bb[0] + cur_bb[2]);
            let lbl_w = cur_bb[2] - cur_bb[0];
            let right_rail_x = (req.width_pt - lbl_w - 4.0).min(it.pb[2] - lbl_w - 4.0);
            let left_rail_x = 4.0f64.max(it.pb[0] + 4.0);
            let dx_right = right_rail_x - cur_bb[0];
            let dx_left = left_rail_x - cur_bb[0];
            let (primary_dx, secondary_dx) = if lcx >= pcx {
                (dx_right, dx_left)
            } else {
                (dx_left, dx_right)
            };
            for dy in [0.0, -11.0, 11.0, -22.0, 22.0, -33.0, 33.0] {
                cands.push((primary_dx, dy));
            }
            for dy in [0.0, -11.0, 11.0] {
                cands.push((secondary_dx, dy));
            }
            cands.extend_from_slice(&DEFAULT_OFFSETS);
        } else {
            cands.extend_from_slice(&DEFAULT_OFFSETS);
        }

        let mut best_dx = 0.0f64;
        let mut best_dy = 0.0f64;
        let mut best_score = init_score;
        let mut best_bb = cur_bb;

        for (ox, oy) in cands {
            let cand = [cur_bb[0] + ox, cur_bb[1] + oy, cur_bb[2] + ox, cur_bb[3] + oy];
            let mut score = 0.0f64;
            for (j, &lb) in live_bbs.iter().enumerate() {
                if j != idx {
                    score += boxes_overlap(cand, lb, pad_lbl) * 4.0;
                }
            }
            for &ob in obs_slice {
                score += boxes_overlap(cand, ob, 1.0);
            }
            if cand[0] < 2.0
                || cand[1] < 2.0
                || cand[2] > req.width_pt - 2.0
                || cand[3] > req.height_pt - 2.0
            {
                score += 800.0;
            } else if !it.is_tree_lbl
                && (cand[0] < it.cbox[0]
                    || cand[1] < it.cbox[1]
                    || cand[2] > it.cbox[2]
                    || cand[3] > it.cbox[3])
            {
                score += 120.0;
            }
            score += 0.04 * ox.hypot(oy);
            if score < best_score {
                best_score = score;
                best_dx = ox;
                best_dy = oy;
                best_bb = cand;
                if score <= 1.2 {
                    break;
                }
            }
        }

        if (best_dx.abs() > 0.1 || best_dy.abs() > 0.1) && best_score < init_score - 0.5 {
            live_bbs[idx] = best_bb;
            moves.push(LabelMove {
                eid: it.eid.clone(),
                dx: best_dx,
                dy: best_dy,
                new_bb: best_bb,
            });
        }
    }

    SolveLabelCollisionsRes {
        op: "avoid_label_collisions".to_string(),
        mode: req.mode.clone(),
        moved_labels: moves.len(),
        moves,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_overlapping_labels_resolve() {
        let req = SolveLabelCollisionsReq {
            mode: "radial".to_string(),
            width_pt: 400.0,
            height_pt: 300.0,
            obstacles: vec![[100.0, 100.0, 106.0, 106.0]],
            labels: vec![
                LabelItemInput {
                    eid: "E1".to_string(),
                    cur_bb: [100.0, 100.0, 130.0, 112.0],
                    is_polar_panel: false,
                    is_rotated: false,
                    is_tree_lbl: false,
                    pb: [20.0, 20.0, 380.0, 280.0],
                    cbox: [20.0, 20.0, 380.0, 280.0],
                },
                LabelItemInput {
                    eid: "E2".to_string(),
                    cur_bb: [102.0, 101.0, 132.0, 113.0],
                    is_polar_panel: false,
                    is_rotated: false,
                    is_tree_lbl: false,
                    pb: [20.0, 20.0, 380.0, 280.0],
                    cbox: [20.0, 20.0, 380.0, 280.0],
                },
            ],
        };
        let res = solve_label_collisions(&req);
        assert!(res.moved_labels >= 1);
    }
}
