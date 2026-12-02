import {grid} from './editor-ops.mjs';

// discprobe/editor_ops.py: validate() limits for masks, assignments and effects.
export const MAX_SELECTIONS = 256, MAX_FILLS = 1024;
export const MAX_MASK_SIDE = 2400, EFFECT_MAX_MM = 150;
// discprobe/editor_pattern.py: validate(). The angle control uses one turn in either direction.
export const MIN_PATTERN_PITCH = 1e-5, MAX_PATTERN_PITCH = 50, MAX_PATTERN_ANGLE = 360;

export function keptSelections(work, active = work.activeMask, assignments = work.assignments) {
  const referenced = new Set(assignments.map(fill => fill.selection));
  return work.selections.filter(mask => mask.named !== false || mask.id === active || referenced.has(mask.id));
}

export function fillInputError(options) {
  const inRange = (value, min, max) => Number.isFinite(value) && value >= min && value <= max;
  if (options.fillKind === 'effect') {
    return ['y1', 'y2'].find(key => !inRange(options[key], 0, EFFECT_MAX_MM));
  }
  if (options.fillKind === 'pattern') {
    if (!inRange(options.pitch_mm, MIN_PATTERN_PITCH, MAX_PATTERN_PITCH)) return 'pitch_mm';
    if (!Number.isFinite(options.size_mm) || options.size_mm <= 0 || options.size_mm > options.pitch_mm / 2) return 'size_mm';
    if (!inRange(options.angle_deg, -MAX_PATTERN_ANGLE, MAX_PATTERN_ANGLE)) return 'angle_deg';
  }
}

const record = value => value && typeof value === 'object' && !Array.isArray(value);
const validId = id => typeof id === 'string' && id.length > 0 || Number.isSafeInteger(id);

function validMaskGrid(maskGrid) {
  return record(maskGrid) && [maskGrid.width, maskGrid.height].every(side =>
    Number.isInteger(side) && side >= 1 && side <= MAX_MASK_SIDE) &&
    Number.isFinite(maskGrid.cell_mm) && maskGrid.cell_mm > 0 &&
    Number.isFinite(maskGrid.left_mm) && Number.isFinite(maskGrid.top_mm);
}

function validBits(bits, count) {
  if (typeof bits !== 'string' || bits.length !== 4 * Math.ceil(count / 3) ||
      /[^A-Za-z0-9+/=]/.test(bits) || bits.length - bits.replace(/=+$/, '').length !== (3 - count % 3) % 3) return false;
  try {
    const raw = atob(bits);
    return raw.length === count && !/[^\x00\x01]/.test(raw);
  } catch { return false; }
}

export function recoverWorkFills(data, layers, layerIds) {
  const issues = [], selections = [], assignments = [];
  const masks = new Set(), keptLayers = new Set(layers.map(layer => layer.id));
  const maskGrid = data.maskGrid === undefined ? grid() : data.maskGrid;
  const gridOK = validMaskGrid(maskGrid);
  if (!gridOK) issues.push({kind:'grid'});
  const entries = (key, kind) => {
    if (data[key] === undefined) return [];
    if (Array.isArray(data[key])) return data[key].entries();
    issues.push({kind});
    return [];
  };
  for (const [index, mask] of entries('selections', 'mask')) {
    if (!gridOK || !record(mask) || !validId(mask.id) || masks.has(mask.id) ||
        !validBits(mask.bits, maskGrid.width * maskGrid.height)) {
      issues.push({kind:'mask', index, name:typeof mask?.name === 'string' ? mask.name : undefined});
      continue;
    }
    masks.add(mask.id);
    selections.push(mask);
  }
  for (const [index, fill] of entries('assignments', 'fill')) {
    const layer = record(fill) && Object.hasOwn(fill, 'layer');
    const selection = record(fill) && Object.hasOwn(fill, 'selection');
    const id = layer ? layerIds.get(fill.layer) : undefined;
    if (Boolean(layer) === Boolean(selection) || (layer ? !keptLayers.has(id) : !masks.has(fill.selection))) {
      issues.push({kind:'fill', index});
      continue;
    }
    assignments.push(layer ? {...fill, layer:id} : fill);
  }
  const activeMask = masks.has(data.activeMask) ? data.activeMask : null;
  const kept = keptSelections({selections, assignments, activeMask});
  const accepted = new Set(kept.slice(0, MAX_SELECTIONS).map(mask => mask.id));
  for (const mask of kept.slice(MAX_SELECTIONS)) issues.push({kind:'maskLimit', name:mask.name});
  const validFills = assignments.filter(fill => {
    if (!Object.hasOwn(fill, 'selection') || accepted.has(fill.selection)) return true;
    issues.push({kind:'fill'});
    return false;
  });
  let fillLimit = Math.min(MAX_FILLS, validFills.length);
  while (fillCount({layers}, validFills.slice(0, fillLimit)) > MAX_FILLS) fillLimit--;
  for (let i = fillLimit; i < validFills.length; i++) issues.push({kind:'fillLimit'});
  return {
    maskGrid:gridOK ? maskGrid : grid(),
    selections:kept.slice(0, MAX_SELECTIONS),
    activeMask:accepted.has(activeMask) ? activeMask : null,
    assignments:validFills.slice(0, fillLimit),
    importIssues:issues,
  };
}

export function fillCount(work, assignments = work.assignments) {
  return assignments.length + work.layers.filter(layer => layer.kind === 'fx' &&
    !assignments.some(fill => fill.id === `legacy-fx-${layer.id}`)).length;
}

export function limitWords(lang) {
  return lang === 'en' ? {
    masks: n => `${n} selection slots left. Delete a selection in the list to free a slot.`,
    fills: n => `${n} fill slots left. Open Fills and delete a fill to free a slot.`,
    fillList:'Fills', deleteFill:'Delete fill', deleteIssue:'Delete damaged entry', deleteIssues:'Delete all damaged entries',
    repair:'Some entries could not be opened. Delete the marked entries and recreate them if needed.',
    grid:`Mask grid is invalid. Each side must be 1–${MAX_MASK_SIDE} cells and the pitch must be positive.`,
    mask:'Selection mask is invalid', fill:'Fill must refer to one existing layer or selection',
    maskLimit:'Selection exceeds the limit', fillLimit:'Fill exceeds the limit',
    range: (label, min, max, unit) => `${label} must be between ${min} and ${max} ${unit}.`,
    size:'Width or diameter must be positive and at most half the pitch.',
  } : {
    masks: n => `还可添加 ${n} 个选区。可以从列表里删除选区，腾出位置。`,
    fills: n => `还可添加 ${n} 条填充。展开「填充」，删除一条就能腾出位置。`,
    fillList:'填充', deleteFill:'删除填充', deleteIssue:'删除损坏条目', deleteIssues:'删除全部损坏条目',
    repair:'部分条目无法打开。请删除标出的条目，需要时重新建立。',
    grid:`蒙版网格无效。每边须为 1–${MAX_MASK_SIDE} 格，格距须为正数。`,
    mask:'选区蒙版无效', fill:'填充须且只能指向一个现有图层或选区',
    maskLimit:'选区超出数量上限', fillLimit:'填充超出数量上限',
    range: (label, min, max, unit) => `${label}须在 ${min}–${max} ${unit} 范围内。`,
    size:'线宽或点径须大于 0，且不能超过间距的一半。',
  };
}
