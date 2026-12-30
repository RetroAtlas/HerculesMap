export const state = {
  data: null,
  lvl: null,
  cam: { x: 0, y: 0, z: 0.25 },
  view: { w: 0, h: 0 },
  show: { objects: true, unseen: true, backdrop: true, grid: false, labels: false },
  hiddenLayers: new Set(),
  hiddenKinds: new Set(), // of the level shown
  hiddenByLevel: {},
  selected: null,
  hover: null,
};

export const sx = (wx) => (wx - state.cam.x) * state.cam.z + state.view.w / 2;
export const sy = (wy) => (wy - state.cam.y) * state.cam.z + state.view.h / 2;
export const wx = (px) => (px - state.view.w / 2) / state.cam.z + state.cam.x;
export const wy = (py) => (py - state.view.h / 2) / state.cam.z + state.cam.y;
