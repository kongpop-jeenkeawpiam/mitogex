export interface NewickNode {
  id: string;
  name: string;
  length: number;
  bootstrap: string | null;
  children: NewickNode[];
  isLeaf: boolean;
}

export type TreeLayoutMode = 'rectangular' | 'radial' | 'circular';

/**
 * Pure TypeScript recursive-descent parser for Newick phylogenetic trees.
 * Supports branch lengths, internal bootstrap support labels, and quoted names.
 */
export function parseNewick(input: string): NewickNode {
  const trimmed = input.trim();
  if (!trimmed) {
    throw new Error('Newick string is empty.');
  }

  let idx = 0;
  let nextId = 1;

  const skipWhitespace = () => {
    while (idx < trimmed.length && /\s/.test(trimmed[idx])) {
      idx += 1;
    }
  };

  const readQuotedLabel = (quote: string): string => {
    idx += 1; // consume opening quote
    let out = '';
    while (idx < trimmed.length) {
      const ch = trimmed[idx];
      if (ch === quote) {
        if (trimmed[idx + 1] === quote) {
          out += quote;
          idx += 2;
        } else {
          idx += 1;
          break;
        }
      } else {
        out += ch;
        idx += 1;
      }
    }
    return out;
  };

  const readUnquotedToken = (): string => {
    let out = '';
    while (idx < trimmed.length && !/[\s(),:;]/.test(trimmed[idx])) {
      out += trimmed[idx];
      idx += 1;
    }
    return out;
  };

  const parseSubtree = (): NewickNode => {
    skipWhitespace();
    const children: NewickNode[] = [];

    if (trimmed[idx] === '(') {
      idx += 1; // consume '('
      while (idx < trimmed.length) {
        children.push(parseSubtree());
        skipWhitespace();
        if (trimmed[idx] === ',') {
          idx += 1;
          continue;
        }
        if (trimmed[idx] === ')') {
          idx += 1;
          break;
        }
        throw new Error(`Unexpected character "${trimmed[idx] ?? 'EOF'}" at position ${idx}`);
      }
    }

    skipWhitespace();
    let rawLabel = '';
    if (trimmed[idx] === "'" || trimmed[idx] === '"') {
      rawLabel = readQuotedLabel(trimmed[idx]);
    } else {
      rawLabel = readUnquotedToken();
    }

    skipWhitespace();
    let length = 0;
    if (trimmed[idx] === ':') {
      idx += 1;
      skipWhitespace();
      const numStr = readUnquotedToken();
      const parsed = Number.parseFloat(numStr);
      length = Number.isFinite(parsed) && parsed >= 0 ? parsed : 0;
    }

    const isLeaf = children.length === 0;
    let name = rawLabel;
    let bootstrap: string | null = null;

    if (!isLeaf && rawLabel) {
      // Internal node labels in IQ-TREE are usually bootstrap values (e.g. "95" or "95/100")
      if (/^\d+(?:\.\d+)?(?:\/\d+(?:\.\d+)?)?$/.test(rawLabel)) {
        bootstrap = rawLabel;
        name = '';
      }
    }

    return {
      id: `n${nextId++}`,
      name,
      length,
      bootstrap,
      children,
      isLeaf,
    };
  };

  const root = parseSubtree();
  skipWhitespace();
  if (trimmed[idx] === ';') {
    idx += 1;
  }
  return root;
}

export function countLeaves(node: NewickNode): number {
  if (node.isLeaf) return 1;
  return node.children.reduce((acc, c) => acc + countLeaves(c), 0);
}

export function collectLeafNames(node: NewickNode): string[] {
  if (node.isLeaf) return node.name ? [node.name] : [];
  return node.children.flatMap(collectLeafNames);
}

export interface PositionedTreeNode {
  node: NewickNode;
  x: number;
  y: number;
  angle: number; // radians for circular/radial label rotation
  parentId: string | null;
}

export interface TreeEdge {
  id: string;
  parentId: string;
  childId: string;
  path: string;
}

export interface TreeLayoutResult {
  width: number;
  height: number;
  nodes: PositionedTreeNode[];
  edges: TreeEdge[];
}

function getMaxDepth(node: NewickNode, useBranchLengths: boolean, acc = 0): number {
  const step = useBranchLengths ? (node.length > 0 ? node.length : 0.0005) : 1;
  const current = acc + step;
  if (node.isLeaf) return current;
  return Math.max(...node.children.map((c) => getMaxDepth(c, useBranchLengths, current)));
}

function hasAnyBranchLength(node: NewickNode): boolean {
  if (node.length > 0) return true;
  return node.children.some(hasAnyBranchLength);
}

export function layoutTree(
  root: NewickNode,
  mode: TreeLayoutMode,
  width = 880,
  height = 540,
): TreeLayoutResult {
  const leafCount = Math.max(1, countLeaves(root));
  const useBranchLengths = hasAnyBranchLength(root);

  if (mode === 'rectangular') {
    const padLeft = 40;
    const padRight = 190;
    const padTop = 36;
    const padBottom = 36;
    const usableW = Math.max(200, width - padLeft - padRight);
    const usableH = Math.max(180, height - padTop - padBottom);
    const maxDepth = Math.max(
      1e-6,
      ...root.children.map((c) => getMaxDepth(c, useBranchLengths, 0)),
      useBranchLengths ? 0.001 : 1,
    );

    const nodes: PositionedTreeNode[] = [];
    const edges: TreeEdge[] = [];
    const nodeMap = new Map<string, PositionedTreeNode>();
    let leafIdx = 0;

    const place = (node: NewickNode, depth: number, parentId: string | null): PositionedTreeNode => {
      let y: number;
      if (node.isLeaf) {
        y =
          leafCount === 1
            ? padTop + usableH / 2
            : padTop + (leafIdx / (leafCount - 1)) * usableH;
        leafIdx += 1;
      } else {
        const childPositions = node.children.map((child) => {
          const step = useBranchLengths ? (child.length > 0 ? child.length : 0.0005) : 1;
          return place(child, depth + step, node.id);
        });
        y = (childPositions[0].y + childPositions[childPositions.length - 1].y) / 2;
      }

      const x = padLeft + (depth / maxDepth) * usableW;
      const pos: PositionedTreeNode = { node, x, y, angle: 0, parentId };
      nodes.push(pos);
      nodeMap.set(node.id, pos);
      return pos;
    };

    place(root, 0, null);

    for (const pos of nodes) {
      if (!pos.parentId) continue;
      const parent = nodeMap.get(pos.parentId);
      if (!parent) continue;
      edges.push({
        id: `${parent.node.id}-${pos.node.id}`,
        parentId: parent.node.id,
        childId: pos.node.id,
        path: `M ${parent.x.toFixed(1)} ${parent.y.toFixed(1)} L ${parent.x.toFixed(1)} ${pos.y.toFixed(1)} L ${pos.x.toFixed(1)} ${pos.y.toFixed(1)}`,
      });
    }

    return { width, height, nodes, edges };
  }

  if (mode === 'circular') {
    const cx = width / 2;
    const cy = height / 2;
    const maxRadius = Math.min(width, height) / 2 - 115;
    const maxDepth = Math.max(
      1e-6,
      ...root.children.map((c) => getMaxDepth(c, useBranchLengths, 0)),
      useBranchLengths ? 0.001 : 1,
    );

    const nodes: PositionedTreeNode[] = [];
    const edges: TreeEdge[] = [];
    const nodeMap = new Map<string, { pos: PositionedTreeNode; r: number }>();
    let leafIdx = 0;

    const place = (node: NewickNode, depth: number, parentId: string | null): { pos: PositionedTreeNode; r: number } => {
      let angle: number;
      if (node.isLeaf) {
        angle = (leafIdx / leafCount) * Math.PI * 2 - Math.PI / 2;
        leafIdx += 1;
      } else {
        const childRes = node.children.map((child) => {
          const step = useBranchLengths ? (child.length > 0 ? child.length : 0.0005) : 1;
          return place(child, depth + step, node.id);
        });
        angle = (childRes[0].pos.angle + childRes[childRes.length - 1].pos.angle) / 2;
      }
      const r = (depth / maxDepth) * Math.max(80, maxRadius);
      const x = cx + r * Math.cos(angle);
      const y = cy + r * Math.sin(angle);
      const pos: PositionedTreeNode = { node, x, y, angle, parentId };
      const entry = { pos, r };
      nodes.push(pos);
      nodeMap.set(node.id, entry);
      return entry;
    };

    place(root, 0, null);

    for (const pos of nodes) {
      if (!pos.parentId) continue;
      const parentEntry = nodeMap.get(pos.parentId);
      const childEntry = nodeMap.get(pos.node.id);
      if (!parentEntry || !childEntry) continue;
      const pr = parentEntry.r;
      const arcEndX = cx + pr * Math.cos(pos.angle);
      const arcEndY = cy + pr * Math.sin(pos.angle);
      const deltaAngle = pos.angle - parentEntry.pos.angle;
      const largeArc = Math.abs(deltaAngle) > Math.PI ? 1 : 0;
      const sweep = deltaAngle >= 0 ? 1 : 0;
      const path =
        pr < 0.5
          ? `M ${cx.toFixed(1)} ${cy.toFixed(1)} L ${pos.x.toFixed(1)} ${pos.y.toFixed(1)}`
          : `M ${parentEntry.pos.x.toFixed(1)} ${parentEntry.pos.y.toFixed(1)} A ${pr.toFixed(1)} ${pr.toFixed(1)} 0 ${largeArc} ${sweep} ${arcEndX.toFixed(1)} ${arcEndY.toFixed(1)} L ${pos.x.toFixed(1)} ${pos.y.toFixed(1)}`;
      edges.push({
        id: `${parentEntry.pos.node.id}-${pos.node.id}`,
        parentId: parentEntry.pos.node.id,
        childId: pos.node.id,
        path,
      });
    }

    return { width, height, nodes, edges };
  }

  // Radial (equal-angle unrooted layout)
  const cx = width / 2;
  const cy = height / 2;
  const maxRadius = Math.min(width, height) / 2 - 115;
  const maxDepth = Math.max(
    1e-6,
    ...root.children.map((c) => getMaxDepth(c, useBranchLengths, 0)),
    useBranchLengths ? 0.001 : 1,
  );
  const scale = Math.max(80, maxRadius) / maxDepth;

  const nodes: PositionedTreeNode[] = [];
  const edges: TreeEdge[] = [];

  const placeRadial = (
    node: NewickNode,
    x: number,
    y: number,
    angleStart: number,
    angleSpan: number,
    parentId: string | null,
    parentX: number | null,
    parentY: number | null,
  ) => {
    const midAngle = angleStart + angleSpan / 2;
    const pos: PositionedTreeNode = { node, x, y, angle: midAngle, parentId };
    nodes.push(pos);

    if (parentId && parentX !== null && parentY !== null) {
      edges.push({
        id: `${parentId}-${node.id}`,
        parentId,
        childId: node.id,
        path: `M ${parentX.toFixed(1)} ${parentY.toFixed(1)} L ${x.toFixed(1)} ${y.toFixed(1)}`,
      });
    }

    const totalSubLeaves = countLeaves(node);
    let cursor = angleStart;
    for (const child of node.children) {
      const childLeaves = countLeaves(child);
      const childSpan = (childLeaves / totalSubLeaves) * angleSpan;
      const childAngle = cursor + childSpan / 2;
      const step = (useBranchLengths ? (child.length > 0 ? child.length : 0.0005) : 1) * scale;
      const nx = x + step * Math.cos(childAngle);
      const ny = y + step * Math.sin(childAngle);
      placeRadial(child, nx, ny, cursor, childSpan, node.id, x, y);
      cursor += childSpan;
    }
  };

  placeRadial(root, cx, cy, -Math.PI / 2, Math.PI * 2, null, null, null);
  return { width, height, nodes, edges };
}

export function triggerBlobDownload(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function downloadSvgElement(svgEl: SVGSVGElement, filename: string): void {
  const serializer = new XMLSerializer();
  const source = serializer.serializeToString(svgEl);
  const blob = new Blob([`<?xml version="1.0" encoding="UTF-8"?>\n${source}`], {
    type: 'image/svg+xml;charset=utf-8',
  });
  triggerBlobDownload(blob, filename);
}

export function downloadSvgAsPng(
  svgEl: SVGSVGElement,
  filename: string,
  width = 1600,
  height = 1000,
): Promise<void> {
  return new Promise((resolve, reject) => {
    const serializer = new XMLSerializer();
    const source = serializer.serializeToString(svgEl);
    const svgBlob = new Blob([source], { type: 'image/svg+xml;charset=utf-8' });
    const url = URL.createObjectURL(svgBlob);
    const img = new Image();
    img.onload = () => {
      const canvas = document.createElement('canvas');
      canvas.width = width;
      canvas.height = height;
      const ctx = canvas.getContext('2d');
      if (!ctx) {
        URL.revokeObjectURL(url);
        reject(new Error('Canvas context unavailable'));
        return;
      }
      ctx.fillStyle = '#FFFFFF';
      ctx.fillRect(0, 0, width, height);
      ctx.drawImage(img, 0, 0, width, height);
      URL.revokeObjectURL(url);
      canvas.toBlob((blob) => {
        if (!blob) {
          reject(new Error('PNG export failed'));
          return;
        }
        triggerBlobDownload(blob, filename);
        resolve();
      }, 'image/png');
    };
    img.onerror = () => {
      URL.revokeObjectURL(url);
      reject(new Error('Failed to render SVG to PNG'));
    };
    img.src = url;
  });
}
