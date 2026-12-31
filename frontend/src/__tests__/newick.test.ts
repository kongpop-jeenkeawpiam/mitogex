import { describe, expect, it } from 'vitest';
import { collectLeafNames, countLeaves, layoutTree, parseNewick } from '../utils/newick';

describe('Newick parser & layout engine', () => {
  const sampleNewick =
    '((TEST65015:0.0012,TEST65016:0.0008)95:0.0015,(TEST65017:0.0021,(TEST65018:0.0004,TEST65019:0.0006)88:0.0009)99:0.0011,TEST65020:0.0025);';

  it('parses leaves, branch lengths, and internal bootstrap values', () => {
    const root = parseNewick(sampleNewick);
    expect(countLeaves(root)).toBe(6);
    expect(collectLeafNames(root)).toEqual([
      'TEST65015',
      'TEST65016',
      'TEST65017',
      'TEST65018',
      'TEST65019',
      'TEST65020',
    ]);
    expect(root.children[0].bootstrap).toBe('95');
    expect(root.children[1].bootstrap).toBe('99');
    expect(root.children[0].children[0].length).toBeCloseTo(0.0012);
  });

  it('supports quoted sample names with spaces', () => {
    const root = parseNewick("('Sample A':0.1,'Sample B':0.2,'Sample C':0.3);");
    expect(collectLeafNames(root)).toEqual(['Sample A', 'Sample B', 'Sample C']);
  });

  it('throws on empty input', () => {
    expect(() => parseNewick('   ')).toThrow();
  });

  it('computes valid SVG edges and coordinates for rectangular, radial, and circular layouts', () => {
    const root = parseNewick(sampleNewick);
    for (const mode of ['rectangular', 'radial', 'circular'] as const) {
      const result = layoutTree(root, mode, 900, 500);
      expect(result.nodes.length).toBeGreaterThanOrEqual(6);
      expect(result.edges.length).toBe(result.nodes.length - 1);
      for (const node of result.nodes) {
        expect(Number.isFinite(node.x)).toBe(true);
        expect(Number.isFinite(node.y)).toBe(true);
      }
    }
  });
});
