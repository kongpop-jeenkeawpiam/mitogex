import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  Download,
  FileCode2,
  Image as ImageIcon,
  RotateCcw,
  Search,
  ZoomIn,
  ZoomOut,
} from 'lucide-react';
import { fetchPhylogeneticTree, type ResultsScope } from '../../api/results';
import type { TreeResponse } from '../../types/api';
import {
  downloadSvgAsPng,
  downloadSvgElement,
  layoutTree,
  parseNewick,
  triggerBlobDownload,
  type TreeLayoutMode,
} from '../../utils/newick';
import { EmptyState } from '../common/EmptyState';

interface PhylogeneticTreeTabProps {
  scope: ResultsScope;
}

export const PhylogeneticTreeTab: React.FC<PhylogeneticTreeTabProps> = ({ scope }) => {
  const [treeData, setTreeData] = useState<TreeResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [layoutMode, setLayoutMode] = useState<TreeLayoutMode>('rectangular');
  const [showBootstrap, setShowBootstrap] = useState(true);
  const [searchNode, setSearchNode] = useState('');
  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [dragging, setDragging] = useState(false);
  const dragOrigin = useRef({ x: 0, y: 0, panX: 0, panY: 0 });
  const svgRef = useRef<SVGSVGElement | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    fetchPhylogeneticTree(scope)
      .then((res) => {
        if (active) setTreeData(res);
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof Error ? err.message : 'Unable to fetch phylogenetic tree.');
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [scope.kind, scope.kind === 'project' ? scope.projectId : scope.token]);

  const parsedTree = useMemo(() => {
    if (!treeData?.available || !treeData.newick) return null;
    try {
      return parseNewick(treeData.newick);
    } catch {
      return null;
    }
  }, [treeData]);

  const layout = useMemo(() => {
    if (!parsedTree) return null;
    const height = Math.max(460, (treeData?.sample_count ?? 6) * 44);
    return layoutTree(parsedTree, layoutMode, 920, height);
  }, [parsedTree, layoutMode, treeData?.sample_count]);

  const normalizedSearch = searchNode.trim().toLowerCase();

  const matchingNodeIds = useMemo(() => {
    if (!layout || !normalizedSearch) return new Set<string>();
    const set = new Set<string>();
    layout.nodes.forEach((n) => {
      if (n.node.name.toLowerCase().includes(normalizedSearch)) {
        set.add(n.node.id);
      }
    });
    return set;
  }, [layout, normalizedSearch]);

  const handleResetView = () => {
    setZoom(1);
    setPan({ x: 0, y: 0 });
  };

  const handleDownloadNewick = () => {
    if (!treeData?.newick) return;
    const blob = new Blob([treeData.newick], { type: 'text/plain;charset=utf-8' });
    triggerBlobDownload(blob, 'mitogex_phylogeny.nwk');
  };

  const handleDownloadSvg = () => {
    if (!svgRef.current) return;
    downloadSvgElement(svgRef.current, `mitogex_phylogeny_${layoutMode}.svg`);
  };

  const handleDownloadPng = async () => {
    if (!svgRef.current) return;
    await downloadSvgAsPng(svgRef.current, `mitogex_phylogeny_${layoutMode}.png`);
  };

  if (loading) {
    return <p style={{ color: 'var(--ink-muted)' }}>Loading phylogenetic tree…</p>;
  }

  if (error) {
    return <EmptyState title="Phylogenetic tree unavailable" description={error} />;
  }

  if (!treeData?.available || !layout) {
    return (
      <EmptyState
        title="Phylogenetic tree not available"
        description={
          treeData?.reason ||
          `IQ-TREE 2 phylogenetic tree reconstruction requires at least 3 samples in the cohort (${treeData?.sample_count ?? 0} present), and requires Haplogrep 3 to be enabled.`
        }
      />
    );
  }

  return (
    <div>
      {/* Controls bar */}
      <div className="filter-bar">
        <div role="group" aria-label="Tree layout" style={{ display: 'flex', gap: 6 }}>
          {(['rectangular', 'radial', 'circular'] as TreeLayoutMode[]).map((mode) => (
            <button
              key={mode}
              type="button"
              className={`pill-toggle${layoutMode === mode ? ' active' : ''}`}
              aria-pressed={layoutMode === mode}
              onClick={() => {
                setLayoutMode(mode);
                handleResetView();
              }}
              style={{ textTransform: 'capitalize' }}
            >
              {mode}
            </button>
          ))}
        </div>

        <button
          type="button"
          className={`pill-toggle${showBootstrap ? ' active' : ''}`}
          aria-pressed={showBootstrap}
          onClick={() => setShowBootstrap((prev) => !prev)}
        >
          Bootstrap values
        </button>

        <div className="search-input-wrap" style={{ minWidth: 200, maxWidth: 260 }}>
          <Search size={15} className="search-icon" aria-hidden="true" />
          <input
            type="search"
            className="input"
            value={searchNode}
            onChange={(e) => setSearchNode(e.target.value)}
            placeholder="Find sample in tree"
            aria-label="Search node in phylogenetic tree"
          />
        </div>

        <div style={{ display: 'flex', gap: 6, marginLeft: 'auto', flexWrap: 'wrap' }}>
          <button
            type="button"
            className="btn btn-sm"
            onClick={() => setZoom((z) => Math.min(3, +(z + 0.2).toFixed(2)))}
            aria-label="Zoom in"
          >
            <ZoomIn size={14} aria-hidden="true" />
          </button>
          <button
            type="button"
            className="btn btn-sm"
            onClick={() => setZoom((z) => Math.max(0.5, +(z - 0.2).toFixed(2)))}
            aria-label="Zoom out"
          >
            <ZoomOut size={14} aria-hidden="true" />
          </button>
          <button type="button" className="btn btn-sm" onClick={handleResetView}>
            <RotateCcw size={14} aria-hidden="true" />
            Reset
          </button>
          <button type="button" className="btn btn-sm" onClick={() => void handleDownloadPng()}>
            <ImageIcon size={14} aria-hidden="true" />
            PNG
          </button>
          <button type="button" className="btn btn-sm" onClick={handleDownloadSvg}>
            <Download size={14} aria-hidden="true" />
            SVG
          </button>
          <button type="button" className="btn btn-sm" onClick={handleDownloadNewick}>
            <FileCode2 size={14} aria-hidden="true" />
            Newick
          </button>
        </div>
      </div>

      {normalizedSearch && (
        <div style={{ fontSize: 13, color: 'var(--ink-muted)', marginBottom: 8 }} className="tabular">
          Matched <strong>{matchingNodeIds.size}</strong> node(s) for &ldquo;{searchNode}&rdquo;.
        </div>
      )}

      {/* Interactive SVG Canvas */}
      <div
        className="panel"
        style={{
          padding: 0,
          overflow: 'hidden',
          background: '#FFFFFF',
          cursor: dragging ? 'grabbing' : 'grab',
          userSelect: 'none',
        }}
        onPointerDown={(e) => {
          setDragging(true);
          dragOrigin.current = { x: e.clientX, y: e.clientY, panX: pan.x, panY: pan.y };
        }}
        onPointerMove={(e) => {
          if (!dragging) return;
          setPan({
            x: dragOrigin.current.panX + (e.clientX - dragOrigin.current.x),
            y: dragOrigin.current.panY + (e.clientY - dragOrigin.current.y),
          });
        }}
        onPointerUp={() => setDragging(false)}
        onPointerLeave={() => setDragging(false)}
      >
        <svg
          ref={svgRef}
          width="100%"
          height={Math.min(620, layout.height)}
          viewBox={`0 0 ${layout.width} ${layout.height}`}
          role="img"
          aria-label={`Interactive ${layoutMode} phylogenetic tree for ${treeData.sample_count} samples`}
          style={{ display: 'block', background: '#FFFFFF' }}
        >
          <g
            transform={`translate(${pan.x + (layout.width * (1 - zoom)) / 2}, ${pan.y + (layout.height * (1 - zoom)) / 2}) scale(${zoom})`}
          >
            {/* Branches */}
            {layout.edges.map((edge) => (
              <path
                key={edge.id}
                d={edge.path}
                fill="none"
                stroke="#14245C"
                strokeWidth={2}
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            ))}

            {/* Nodes & labels */}
            {layout.nodes.map((pos) => {
              const { node, x, y, angle } = pos;
              const isMatch = matchingNodeIds.has(node.id);
              const isLeaf = node.isLeaf;

              // Calculate readable label orientation for circular/radial layouts
              const deg = (angle * 180) / Math.PI;
              const flip = layoutMode !== 'rectangular' && (deg > 90 || deg < -90);
              const labelRotation = layoutMode === 'rectangular' ? 0 : flip ? deg + 180 : deg;
              const textAnchor = layoutMode === 'rectangular' ? 'start' : flip ? 'end' : 'start';
              const dx = layoutMode === 'rectangular' ? 12 : flip ? -12 : 12;

              return (
                <g key={node.id}>
                  <circle
                    cx={x}
                    cy={y}
                    r={isLeaf ? (isMatch ? 8 : 5.5) : 3.5}
                    fill={isMatch ? '#355BF1' : isLeaf ? '#FFFFFF' : '#14245C'}
                    stroke="#14245C"
                    strokeWidth={isLeaf ? 2.5 : 1}
                  />

                  {isLeaf && node.name && (
                    <text
                      x={x}
                      y={y}
                      dx={dx}
                      dy={4}
                      transform={
                        labelRotation !== 0 ? `rotate(${labelRotation.toFixed(1)} ${x} ${y})` : undefined
                      }
                      textAnchor={textAnchor}
                      fontSize={14}
                      fontWeight={isMatch ? 700 : 500}
                      fill={isMatch ? '#355BF1' : '#14245C'}
                      fontFamily="Fira Sans, sans-serif"
                    >
                      {node.name}
                    </text>
                  )}

                  {!isLeaf && showBootstrap && node.bootstrap && (
                    <text
                      x={x - 6}
                      y={y - 7}
                      textAnchor="end"
                      fontSize={11}
                      fontWeight={700}
                      fill="#355BF1"
                      fontFamily="Fira Sans, sans-serif"
                    >
                      {node.bootstrap}
                    </text>
                  )}
                </g>
              );
            })}
          </g>
        </svg>
      </div>
    </div>
  );
};
